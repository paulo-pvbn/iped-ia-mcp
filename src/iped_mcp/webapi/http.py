"""Cliente assíncrono de UMA instância da Web API do IPED.

Rotas conforme o pacote ``iped.engine.webapi`` do IPED (sepinf-inc/IPED). Cada método devolve dados já
simplificados (listas e dicionários do Python) e traduz falhas em ``webapi.errors``.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx2 as httpx

from iped_mcp.lucene import escape_field_colons
from iped_mcp.webapi.errors import (
    ItemUnavailable,
    QueryRejected,
    ServerUnreachable,
    WebApiError,
)

RETRY_STATUS = {502, 503, 504}
_FILENAME = re.compile(r'filename="?([^";]+)"?')


def _seg(value: str) -> str:
    """Um pedaço de caminho de URL (nomes de marcador podem ter espaço, barra, colchetes)."""
    return quote(value, safe="")


class WebApi:
    """Uma Web API do IPED (um processo Java, uma ou mais fontes)."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 60.0,
        attempts: int = 3,
        backoff: float = 0.5,
        max_connections: int = 32,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.attempts = max(1, attempts)
        self.backoff = backoff
        self.max_connections = max_connections
        self._batch_supported: bool | None = None
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout, connect=5.0),
            limits=httpx.Limits(max_connections=max_connections, max_keepalive_connections=max_connections),
            transport=transport,
            trust_env=False,  # sempre local: proxy do sistema não deve interceptar
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    # ------------------------------------------------------------------------------------------- transporte
    async def _send(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        """Faz a chamada repetindo em falha de rede ou 502/503/504; outros status voltam para quem chamou."""
        last: Exception | None = None
        for attempt in range(self.attempts):
            try:
                response = await self._client.request(method, path, **kwargs)
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                last = exc
            else:
                if response.status_code not in RETRY_STATUS:
                    return response
                last = WebApiError(f"HTTP {response.status_code}")
            if attempt + 1 < self.attempts:
                await asyncio.sleep(self.backoff * 2**attempt)
        raise ServerUnreachable(f"A Web API do IPED em {self.base_url} não respondeu ({last}).") from last

    async def _json(self, method: str, path: str, **kwargs: Any) -> Any:
        response = await self._send(method, path, **kwargs)
        if response.status_code >= 400:
            raise WebApiError(f"{method} {path}: HTTP {response.status_code}")
        return response.json() if response.content else None

    @staticmethod
    def _data(payload: Any) -> list:
        if isinstance(payload, dict):
            return list(payload.get("data") or [])
        return list(payload or [])

    # ----------------------------------------------------------------------------------------------- fontes
    async def sources(self) -> list[dict[str, str]]:
        return [{"id": s.get("id"), "path": s.get("path")} for s in self._data(await self._json("GET", "/sources"))]

    # ------------------------------------------------------------------------------------------------ busca
    async def search(self, query: str, source: str) -> list[int]:
        """Ids dos itens da fonte que casam com a consulta Lucene (na ordem do IPED)."""
        q = escape_field_colons(query)
        response = await self._send("GET", "/search", params={"q": q, "sourceID": source})
        if response.status_code == 500:
            raise QueryRejected(query)
        if response.status_code >= 400:
            raise WebApiError(f"busca: HTTP {response.status_code}")
        ids: list[int] = []
        for group in self._data(response.json()):
            if group.get("source") in (None, source):
                ids.extend(int(i) for i in group.get("ids") or [])
        return ids

    # ------------------------------------------------------------------------------------------------ itens
    async def item(self, source: str, doc_id: int) -> dict[str, Any]:
        """Propriedades, marcadores e seleção de um item."""
        response = await self._send("GET", f"/sources/{_seg(source)}/docs/{int(doc_id)}")
        if response.status_code >= 400:
            raise ItemUnavailable(source, doc_id, response.status_code)
        return _item(response.json())

    async def items(self, source: str, ids: Iterable[int], workers: int | None = None) -> dict[int, dict[str, Any]]:
        """Vários itens de uma vez. Usa a rota em lote do IPED quando existe; senão, chamadas em paralelo.

        Itens que falham ficam de fora do resultado (quem chamou compara com os ids pedidos).
        """
        wanted = list(dict.fromkeys(int(i) for i in ids))
        if not wanted:
            return {}
        if self._batch_supported is not False:
            response = await self._send("POST", f"/sources/{_seg(source)}/docs/batch", json=wanted)
            if response.status_code < 400:
                self._batch_supported = True
                found = (_item(d) for d in self._data(response.json()))
                return {d["id"]: d for d in found if d["id"] in set(wanted)}
            if response.status_code in (404, 405):
                self._batch_supported = False  # IPED mais antigo, sem a rota
            else:
                raise WebApiError(f"lote de itens: HTTP {response.status_code}")
        limit = asyncio.Semaphore(workers or self.max_connections)

        async def one(doc_id: int) -> dict[str, Any] | None:
            async with limit:
                try:
                    return await self.item(source, doc_id)
                except ItemUnavailable:
                    return None

        results = await asyncio.gather(*(one(i) for i in wanted))
        return {d["id"]: d for d in results if d is not None}

    async def text(self, source: str, doc_id: int, max_bytes: int | None = None) -> tuple[str, bool]:
        """Texto extraído pelo IPED. Com ``max_bytes``, para de ler ali (devolve ``cortado=True``)."""
        path = f"/sources/{_seg(source)}/docs/{int(doc_id)}/text"
        for attempt in range(self.attempts):
            try:
                async with self._client.stream("GET", path) as response:
                    if response.status_code >= 400:
                        raise ItemUnavailable(source, doc_id, response.status_code)
                    chunks: list[bytes] = []
                    size, cut = 0, False
                    async for chunk in response.aiter_bytes():
                        chunks.append(chunk)
                        size += len(chunk)
                        if max_bytes is not None and size >= max_bytes:
                            cut = True
                            break
                    raw = b"".join(chunks)
                    if max_bytes is not None:
                        raw = raw[:max_bytes]
                    return raw.decode("utf-8", errors="ignore"), cut
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                if attempt + 1 >= self.attempts:
                    raise ServerUnreachable(f"A Web API do IPED em {self.base_url} não respondeu ({exc}).") from exc
                await asyncio.sleep(self.backoff * 2**attempt)
        raise AssertionError("inalcançável")

    async def raw(self, source: str, doc_id: int, max_bytes: int = 5_000_000) -> bytes:
        """Bytes do arquivo original (até ``max_bytes``), para itens pequenos como tabelas HTML do IPED."""
        async with self._client.stream("GET", f"/sources/{_seg(source)}/docs/{int(doc_id)}/content") as response:
            if response.status_code >= 400:
                raise ItemUnavailable(source, doc_id, response.status_code)
            data = bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data) >= max_bytes:
                    break
        return bytes(data[:max_bytes])

    async def save_content(self, source: str, doc_id: int, folder: Path, kind: str = "content") -> dict[str, Any]:
        """Grava o arquivo bruto (``content``) ou a miniatura (``thumb``) em ``folder``.

        Devolve caminho, tamanho e SHA-256 do que foi gravado. O nome é o do IPED, prefixado pelo id.
        """
        path = f"/sources/{_seg(source)}/docs/{int(doc_id)}/{kind}"
        folder.mkdir(parents=True, exist_ok=True)
        async with self._client.stream("GET", path) as response:
            if response.status_code >= 400:
                raise ItemUnavailable(source, doc_id, response.status_code)
            match = _FILENAME.search(response.headers.get("content-disposition", ""))
            original = match.group(1) if match else ("miniatura.jpg" if kind == "thumb" else "arquivo")
            target = folder / safe_filename(f"{doc_id}_{original}")
            digest, size = hashlib.sha256(), 0
            with target.open("wb") as fh:
                async for chunk in response.aiter_bytes():
                    fh.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
        if kind == "thumb" and size == 0:
            target.unlink(missing_ok=True)
            raise ItemUnavailable(source, doc_id)
        return {"arquivo": str(target), "bytes": size, "sha256": digest.hexdigest()}

    # ------------------------------------------------------------------------------------------- marcadores
    async def bookmarks(self) -> list[str]:
        return [str(b) for b in self._data(await self._json("GET", "/bookmarks"))]

    async def bookmark_items(self, name: str) -> dict[str, list[int]]:
        groups = self._data(await self._json("GET", f"/bookmarks/{_seg(name)}"))
        out: dict[str, list[int]] = {}
        for g in groups:
            out.setdefault(str(g.get("source")), []).extend(int(i) for i in g.get("ids") or [])
        return out

    async def bookmark_create(self, name: str) -> None:
        await self._json("POST", f"/bookmarks/{_seg(name)}")

    async def bookmark_delete(self, name: str) -> None:
        await self._json("DELETE", f"/bookmarks/{_seg(name)}")

    async def bookmark_rename(self, old: str, new: str) -> None:
        await self._json("PUT", f"/bookmarks/{_seg(old)}/rename/{_seg(new)}")

    async def bookmark_add(self, name: str, source: str, ids: Iterable[int]) -> None:
        await self._json("PUT", f"/bookmarks/{_seg(name)}/add", json=[{"source": source, "id": int(i)} for i in ids])

    async def bookmark_remove(self, name: str, source: str, ids: Iterable[int]) -> None:
        await self._json("PUT", f"/bookmarks/{_seg(name)}/remove", json=[{"source": source, "id": int(i)} for i in ids])


def _item(raw: dict[str, Any]) -> dict[str, Any]:
    props = raw.get("properties") or {}
    return {
        "source": raw.get("source"),
        "id": int(raw.get("id")),
        "properties": {k: list(v) if isinstance(v, list | tuple) else [v] for k, v in props.items()},
        "bookmarks": list(raw.get("bookmarks") or []),
        "selected": bool(raw.get("selected")),
    }


_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(name: str, limit: int = 150) -> str:
    """Nome de arquivo aceito no Windows e no Linux (sem caminho, sem caracteres proibidos)."""
    clean = _UNSAFE.sub("_", name).strip(" .") or "arquivo"
    if len(clean) > limit:
        stem, dot, ext = clean.rpartition(".")
        clean = (stem[: limit - len(ext) - 1] + dot + ext) if dot and len(ext) < 10 else clean[:limit]
    return clean
