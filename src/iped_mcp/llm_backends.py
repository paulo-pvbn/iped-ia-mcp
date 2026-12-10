"""Motores de IA locais: Strata (prioritário) e Ollama (alternativa).

O Strata (https://github.com/Niko1221/Strata) expõe uma API compatível com OpenAI em ``127.0.0.1:8080/v1``.
O Ollama usa a API própria em ``127.0.0.1:11434``. Tudo aqui fala só com este computador.

Escolha (`motor_ia` na configuração, ou ``--motor``):
- ``auto`` (padrão): Strata se responder com pelo menos um modelo; senão Ollama, como antes.
- ``strata``: só o Strata.
- ``ollama``: só o Ollama, mesmo com o Strata aberto.

Não validado contra o Strata real: o formato de ``/v1/models`` é o padrão OpenAI; a janela de contexto é lida
de campos que alguns servidores informam e, sem eles, fica em ``STRATA_DEFAULT_CTX``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from iped_mcp.localnet import open_local

STRATA_URL = "http://127.0.0.1:8080"  # `strata launch` (terminal)
STRATA_APP_URL = "http://127.0.0.1:47831"  # aplicativo de janela (a tela API do Strata mostra esta URL base)
STRATA_URLS = (STRATA_URL, STRATA_APP_URL)
OLLAMA_URL = "http://127.0.0.1:11434"
STRATA_INSTALL_URL = "https://github.com/Niko1221/Strata"
STRATA_DEFAULT_CTX = 131072  # janela padrão informada pelo usuário (128k); o que o servidor informar em /v1/models prevalece
STRATA_KEY = "strata-local"  # o Strata só local não pede chave; o Open WebUI exige algum valor no campo
PROBE_TIMEOUT = 3.0
MODES = ("auto", "strata", "ollama")
MODE_LABELS = {"auto": "Automático (Strata primeiro, senão Ollama)", "strata": "Somente Strata", "ollama": "Somente Ollama"}
NONE_MESSAGE = (
    "Nenhum motor de IA respondeu neste computador: o Strata não está aberto (ou está sem modelo carregado) "
    "e o Ollama não está aberto ou não tem modelo baixado. Abra o Strata ou o Ollama e tente de novo."
)
STRATA_ONLY_MESSAGE = (
    "O motor escolhido é o Strata, mas ele não respondeu com nenhum modelo em {url}. Carregue um modelo no Strata. "
    "Abra o Strata (ou rode 'strata launch' e confira com 'strata launch --status') e tente de novo, "
    "ou escolha 'Automático' na etapa IA para usar o Ollama."
)


@dataclass
class Backend:
    name: str  # "strata" ou "ollama"
    url: str
    models: list[str] = field(default_factory=list)
    ctx: int = 0  # janela de contexto informada pelo servidor (0 = desconhecida)

    @property
    def label(self) -> str:
        return "Strata" if self.name == "strata" else "Ollama"


def normalize_mode(value: object) -> str:
    text = str(value or "").strip().lower()
    return text if text in MODES else "auto"


def _get_json(url: str, timeout: float) -> Any:
    import urllib.request

    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with open_local(req, timeout) as resp:
        return json.loads(resp.read() or b"null")


def _ctx_from(entry: dict[str, Any]) -> int:
    for key in ("context_length", "max_model_len", "context_window", "n_ctx"):
        value = entry.get(key)
        if isinstance(value, int) and value > 0:
            return value
    meta = entry.get("meta")
    if isinstance(meta, dict):
        for key in ("n_ctx", "n_ctx_train"):
            value = meta.get(key)
            if isinstance(value, int) and value > 0:
                return value
    return 0


def detect_strata(url: str | None = None, timeout: float = PROBE_TIMEOUT) -> Backend | None:
    """Strata no ar com modelo: ``GET /v1/models`` (formato OpenAI). ``None`` se não responder ou não listar modelo.

    Sem `url`, tenta o endereço do terminal (8080) e o do aplicativo de janela (47831).
    """
    if url is None:
        return next((found for u in STRATA_URLS if (found := detect_strata(u, timeout))), None)
    try:
        data = _get_json(url.rstrip("/") + "/v1/models", timeout)
    except Exception:  # noqa: BLE001
        return None
    entries = data.get("data") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return None
    entries = [e for e in entries if isinstance(e, dict) and e.get("id")]
    if not entries:
        return None
    ctx = max((_ctx_from(e) for e in entries), default=0)
    return Backend("strata", url.rstrip("/"), [str(e["id"]) for e in entries], ctx)


def detect_ollama(url: str = OLLAMA_URL, timeout: float = PROBE_TIMEOUT) -> Backend | None:
    """Ollama no ar com modelo baixado: ``GET /api/tags``. ``None`` se não responder ou não tiver modelo."""
    try:
        data = _get_json(url.rstrip("/") + "/api/tags", timeout)
    except Exception:  # noqa: BLE001
        return None
    models = [str(m.get("name")) for m in (data or {}).get("models", []) if isinstance(m, dict) and m.get("name")] if isinstance(data, dict) else []
    return Backend("ollama", url.rstrip("/"), models) if models else None


def choose(
    mode: object,
    strata: Callable[[], Backend | None],
    ollama: Callable[[], Backend | None],
) -> tuple[Backend | None, str]:
    """Escolhe o motor. ``strata``/``ollama`` são as sondagens (chamadas só se preciso). Devolve (motor, erro em português)."""
    mode = normalize_mode(mode)
    if mode in ("auto", "strata"):
        found = strata()
        if found is not None:
            return found, ""
        if mode == "strata":
            return None, STRATA_ONLY_MESSAGE.format(url=" e ".join(STRATA_URLS))
    found = ollama()
    if found is not None:
        return found, ""
    return None, NONE_MESSAGE


def openai_env(openai_url: str, key: str = STRATA_KEY) -> dict[str, str]:
    """Variáveis do Open WebUI para a conexão compatível com OpenAI (o Strata, pela guarda de contexto)."""
    return {"ENABLE_OPENAI_API": "True", "OPENAI_API_BASE_URLS": openai_url, "OPENAI_API_KEYS": key}


def status_text(found: Backend | None) -> str:
    """Linha curta para a janela: Strata detectado ou não."""
    if found is None:
        return f"Strata: não encontrado (ou sem modelo carregado) em 8080 nem em 47831. Para instalar: {STRATA_INSTALL_URL}"
    return f"Strata: detectado ({len(found.models)} modelo(s): {', '.join(found.models[:3])})."
