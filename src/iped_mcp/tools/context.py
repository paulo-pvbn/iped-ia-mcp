"""Estado compartilhado pelas ferramentas: registro de fontes, cache de texto, pasta de exportação e resumos."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from iped_mcp.webapi import Registry, TextCache, WebApi

_registry: Registry | None = None
text_cache = TextCache()

BRIEF_FIELDS = ("name", "path", "contentType", "size", "modified", "created", "category")


def registry() -> Registry:
    global _registry
    if _registry is None:
        _registry = Registry.from_env()
    return _registry


def use_registry(reg: Registry | None) -> None:
    """Troca o registro (testes, ou o servidor ao iniciar). Limpa o cache de texto."""
    global _registry
    _registry = reg
    text_cache.clear()


async def api(source_id: str) -> WebApi:
    return await registry().api_for(source_id)


def env_int(name: str, default: int, minimum: int = 1) -> int:
    try:
        return max(minimum, int(os.environ.get(name, "") or default))
    except ValueError:
        return default


def export_root() -> Path:
    """Pasta onde as ferramentas gravam arquivos (o modelo não escolhe caminhos fora dela)."""
    configured = os.environ.get("IPED_MCP_EXPORT_DIR", "").strip()
    root = Path(configured) if configured else Path.home() / "iped-ia-mcp" / "exportacoes"
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def export_dir(*parts: str) -> Path:
    """Subpasta de exportação; nomes vindos do modelo são limpos e nunca saem da raiz."""
    from iped_mcp.webapi import safe_filename

    root = export_root()
    target = root.joinpath(*(safe_filename(p, 80) for p in parts if p)).resolve()
    if root != target and root not in target.parents:
        raise ValueError("Pasta de exportação inválida.")
    target.mkdir(parents=True, exist_ok=True)
    return target


async def read_text(source_id: str, doc_id: int) -> tuple[str, bool]:
    """Texto do item (com cache). ``cortado=True`` quando passou do teto IPED_MCP_TEXT_CAP (bytes)."""
    hit = text_cache.get(source_id, doc_id)
    if hit is not None:
        return hit
    client = await api(source_id)
    text, cut = await client.text(source_id, doc_id, max_bytes=env_int("IPED_MCP_TEXT_CAP", 8_000_000))
    text_cache.put(source_id, doc_id, text, cut)
    return text, cut


def first(props: dict[str, list[str]], name: str) -> str | None:
    values = props.get(name) or []
    return values[0] if values else None


def brief(doc_id: int, props: dict[str, list[str]], extra: Iterable[str] = ()) -> dict[str, Any]:
    """Resumo curto de um item, só com os campos que existem."""
    out: dict[str, Any] = {"doc_id": doc_id}
    for name in (*BRIEF_FIELDS, *extra):
        value = first(props, name)
        if value not in (None, ""):
            out[name] = value
    return out


async def briefs(source_id: str, ids: list[int], extra: Iterable[str] = ()) -> list[dict[str, Any]]:
    client = await api(source_id)
    found = await client.items(source_id, ids)
    extra = tuple(extra)
    return [brief(i, found[i]["properties"], extra) if i in found else {"doc_id": i, "error": "item indisponível"} for i in ids]


async def gather_limited(coros: Iterable, limit: int = 8) -> list:
    gate = asyncio.Semaphore(limit)

    async def run(c):
        async with gate:
            return await c

    return await asyncio.gather(*(run(c) for c in coros), return_exceptions=True)


def lucene_value(value: str) -> str:
    """Valor para ``campo:valor``: entre aspas se tiver espaço ou caractere especial do Lucene."""
    if value and all(ch.isalnum() or ch in "._@*?" for ch in value):
        return value
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def field(name: str) -> str:
    """Nome de campo com ``:`` escapado (``Regex:EMAIL`` → ``Regex\\:EMAIL``)."""
    return name.replace(":", "\\:")


def combine(query: str, filters: list[str] | None) -> str:
    extra = [f.strip() for f in (filters or []) if f and f.strip()]
    if not extra:
        return query
    return " AND ".join(f"({q})" for q in [query, *extra])
