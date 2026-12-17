"""Registro de fontes: junta várias Web APIs do IPED e encontra o servidor de cada ``source_id``.

O modelo só enxerga fontes. Os servidores (endpoints) ficam escondidos aqui: ``api_for("caso1")`` devolve o
cliente certo. Configuração por ambiente:

- ``IPED_ENDPOINTS=ep1=http://127.0.0.1:1234,ep2=http://127.0.0.1:1235`` (vários servidores), ou
- ``IPED_URL=http://127.0.0.1:1234`` (um servidor). As duas juntas são erro.
"""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from iped_mcp.webapi.errors import (
    DuplicateSource,
    ServerUnreachable,
    UnknownSource,
    WebApiError,
)
from iped_mcp.webapi.http import WebApi

DEFAULT_URL = "http://127.0.0.1:1234"
PROBE_TIMEOUT = 5.0
REFRESH_COOLDOWN = 10.0  # segundos entre reconsultas provocadas por fonte desconhecida


class ConfigError(ValueError):
    pass


def endpoints_from_env(env: Mapping[str, str] | None = None) -> dict[str, str]:
    """``{nome: url}`` a partir de IPED_ENDPOINTS ou IPED_URL."""
    e = os.environ if env is None else env
    many = (e.get("IPED_ENDPOINTS") or "").strip()
    one = (e.get("IPED_URL") or "").strip()
    if many and one:
        raise ConfigError("Use IPED_ENDPOINTS ou IPED_URL, não as duas.")
    if not many:
        return {"default": one or DEFAULT_URL}
    found: dict[str, str] = {}
    for n, part in enumerate(p.strip() for p in many.split(",")):
        if not part:
            continue
        name, sep, url = part.partition("=")
        if not sep:  # só a URL: nomeia na ordem
            name, url = f"ep{n + 1}", part
        name, url = name.strip(), url.strip()
        if not url.startswith(("http://", "https://")):
            raise ConfigError(f"IPED_ENDPOINTS: {part!r} não é nome=http://host:porta")
        if name in found:
            raise ConfigError(f"IPED_ENDPOINTS: nome repetido {name!r}")
        found[name] = url
    if not found:
        raise ConfigError("IPED_ENDPOINTS está vazio.")
    return found


@dataclass
class Endpoint:
    name: str
    api: WebApi
    online: bool = False
    error: str | None = None
    sources: list[dict[str, str]] = field(default_factory=list)


class Registry:
    def __init__(self, endpoints: Mapping[str, WebApi]):
        self.endpoints = {name: Endpoint(name, api) for name, api in endpoints.items()}
        self._owner: dict[str, Endpoint] = {}
        self._lock = asyncio.Lock()
        self._last_refresh = float("-inf")
        self.warnings: list[str] = []

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None, make_api: Callable[[str], WebApi] | None = None) -> Registry:
        e = os.environ if env is None else env
        workers = max(1, int(e.get("IPED_MCP_WORKERS", "32") or 32))
        factory = make_api or (lambda url: WebApi(url, max_connections=workers))
        return cls({name: factory(url) for name, url in endpoints_from_env(e).items()})

    async def aclose(self) -> None:
        for ep in self.endpoints.values():
            await ep.api.aclose()

    # ------------------------------------------------------------------------------------------- descoberta
    async def refresh(self) -> list[str]:
        """Consulta todos os servidores em paralelo e remonta o mapa fonte → servidor.

        Id repetido entre servidores levanta ``DuplicateSource``. Servidor fora do ar vira aviso.
        """
        async with self._lock:
            await asyncio.gather(*(self._probe(ep) for ep in self.endpoints.values()))
            owner: dict[str, Endpoint] = {}
            for ep in self.endpoints.values():
                for src in ep.sources:
                    sid = str(src["id"])
                    if sid in owner:
                        raise DuplicateSource(
                            f"A fonte {sid!r} aparece em dois servidores ({owner[sid].name} e {ep.name}); "
                            "os ids de fonte precisam ser únicos."
                        )
                    owner[sid] = ep
            self._owner = owner
            self._last_refresh = time.monotonic()
            self.warnings = [f"Servidor {ep.name} ({ep.api.base_url}) fora do ar: {ep.error}" for ep in self.endpoints.values() if not ep.online]
            if self.endpoints and not any(ep.online for ep in self.endpoints.values()):
                self.warnings.append("Nenhuma Web API do IPED respondeu. As ferramentas vão falhar até o IPED subir.")
            return self.warnings

    async def _probe(self, ep: Endpoint) -> None:
        try:
            ep.sources = await asyncio.wait_for(ep.api.sources(), PROBE_TIMEOUT)
            ep.online, ep.error = True, None
        except (WebApiError, TimeoutError, OSError) as exc:
            ep.sources, ep.online, ep.error = [], False, str(exc) or type(exc).__name__

    # --------------------------------------------------------------------------------------------- consulta
    def known_sources(self) -> list[str]:
        return list(self._owner)

    async def list_sources(self) -> list[dict[str, object]]:
        await self.refresh()
        return [
            {"source_id": sid, "pasta": next((s.get("path") for s in ep.sources if str(s["id"]) == sid), None)}
            for sid, ep in self._owner.items()
        ]

    async def api_for(self, source_id: str) -> WebApi:
        """Cliente do servidor que tem a fonte. Fonte desconhecida provoca uma reconsulta (o caso pode ter subido depois)."""
        sid = str(source_id).strip()
        ep = self._owner.get(sid)
        if ep is None and (not self._owner or time.monotonic() - self._last_refresh >= REFRESH_COOLDOWN):
            await self.refresh()
            ep = self._owner.get(sid)
        if ep is None:
            raise UnknownSource(sid, self.known_sources())
        if not ep.online:
            raise ServerUnreachable(f"A fonte {sid!r} está num servidor do IPED que não responde.")
        return ep.api

    def same_server(self, a: str, b: str) -> bool:
        return self._owner.get(a) is not None and self._owner.get(a) is self._owner.get(b)
