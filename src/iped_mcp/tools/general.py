"""Ferramentas gerais: fontes, busca, busca por vários termos, propriedades, texto e exportação de itens."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from iped_mcp import terms as terms_mod
from iped_mcp.textmatch import snippet, terms_of
from iped_mcp.tools import context as ctx
from iped_mcp.webapi import ItemUnavailable, QueryRejected, WebApiError

SourceId = Annotated[str, Field(description="Exact source_id from list_sources")]
DocId = Annotated[int, Field(description="Item id (doc_id) returned by a search")]
Filters = Annotated[list[str] | None, Field(description="Extra Lucene clauses joined with AND, e.g. ['category:Images']")]

DEFAULT_INFO_FIELDS = (
    "name", "path", "contentType", "type", "size", "created", "modified", "accessed", "category", "deleted",
    "carved", "hash", "md5", "sha-256", "parentId",
    "Communication:From", "Communication:To", "Communication:Direction", "Message-Subject",
)  # fmt: skip


async def list_sources() -> dict[str, Any]:
    reg = ctx.registry()
    sources = await reg.list_sources()
    out: dict[str, Any] = {"sources": sources}
    if reg.warnings:
        out["warnings"] = reg.warnings
    return out


async def search(query: str, source_id: str, limit: int = 50, filters: list[str] | None = None, preview: int = 8) -> dict[str, Any]:
    full = ctx.combine(query, filters)
    client = await ctx.api(source_id)
    ids = await client.search(full, source_id)
    limit = max(1, limit)
    out: dict[str, Any] = {"source_id": source_id, "query": full, "total": len(ids), "ids": ids[:limit], "truncated": len(ids) > limit}
    if preview > 0 and ids:
        out["hits"] = await previews(source_id, ids[: min(preview, limit)], query)
        out["note"] = "Snippets are previews, not reading: open the item with item_text before citing it."
    return out


async def previews(source_id: str, ids: list[int], query: str) -> list[dict[str, Any]]:
    """Resumo + trecho de cada item; item que falha vira ``{"doc_id", "error"}``."""
    patterns = terms_of(query)
    client = await ctx.api(source_id)
    try:
        found = await client.items(source_id, ids)
    except WebApiError as exc:
        return [{"doc_id": i, "error": str(exc)} for i in ids]
    texts = await ctx.gather_limited(ctx.read_text(source_id, i) for i in ids if i in found) if patterns else []
    text_of = dict(zip([i for i in ids if i in found], texts))
    hits = []
    for i in ids:
        if i not in found:
            hits.append({"doc_id": i, "error": "item indisponível"})
            continue
        hit = ctx.brief(i, found[i]["properties"])
        result = text_of.get(i)
        if isinstance(result, tuple):
            snip = snippet(result[0], patterns)
            if snip:
                hit["snippet"] = snip
        hits.append(hit)
    return hits


async def search_terms(
    source_id: str, terms: list[str], expand: bool = True, per_term: int = 5, filters: list[str] | None = None
) -> dict[str, Any]:
    seen: dict[str, str] = {}
    for t in terms:
        q = terms_mod.term_query(str(t), expand)
        if q and q not in seen.values():
            seen[str(t)] = q
    client = await ctx.api(source_id)

    async def one(q: str) -> list[int]:
        return await client.search(ctx.combine(q, filters), source_id)

    results = await ctx.gather_limited((one(q) for q in seen.values()), limit=6)
    rows, with_hits, without, failed = [], [], [], []
    for (term, q), res in zip(seen.items(), results):
        if isinstance(res, BaseException):
            failed.append(term)
            rows.append({"term": term, "query": q, "error": str(res) if isinstance(res, WebApiError) else type(res).__name__})
            continue
        (with_hits if res else without).append(term)
        rows.append({"term": term, "query": q, "total": len(res), "ids": res[: max(0, per_term)]})
    out: dict[str, Any] = {
        "source_id": source_id,
        "results": rows,
        "terms_with_hits": with_hits,
        "terms_without_hits": without,
        "terms_failed": failed,
        "note": "Zero hits for a term is not proof of absence: try spellings, synonyms and other fields.",
    }
    ok_queries = [r["query"] for r in rows if r.get("total")]
    if len(ok_queries) > 1:
        try:
            union = await one(" OR ".join(f"({q})" for q in ok_queries))
        except WebApiError as exc:  # a união falhar não apaga os resultados por termo
            out["union"] = {"error": str(exc)}
        else:
            out["union"] = {"total": len(union), "ids": union[: max(per_term * 4, 20)]}
    return out


async def item_info(source_id: str, doc_id: int, fields: list[str] | None = None, all: bool = False) -> dict[str, Any]:  # noqa: A002
    client = await ctx.api(source_id)
    item = await client.item(source_id, doc_id)
    props = item["properties"]
    if all:
        chosen = props
    else:
        names = fields or [n for n in DEFAULT_INFO_FIELDS if n in props]
        chosen = {n: props[n] for n in names if n in props}
    shown = {k: (v[0] if len(v) == 1 else v) for k, v in chosen.items()}
    out: dict[str, Any] = {"source_id": source_id, "doc_id": doc_id, "properties": shown}
    if item["bookmarks"]:
        out["bookmarks"] = item["bookmarks"]
    if fields:
        missing = [n for n in fields if n not in props]
        if missing:
            out["missing_fields"] = missing
    if not all:
        out["other_fields"] = len(props) - len(chosen)
    return out


async def item_text(source_id: str, doc_id: int, offset: int = 0, max_chars: int | None = None) -> dict[str, Any]:
    size = max(200, max_chars or ctx.env_int("IPED_MCP_TEXT_CHARS", 4000))
    text, cut = await ctx.read_text(source_id, doc_id)
    offset = max(0, offset)
    part = text[offset : offset + size]
    end = offset + len(part)
    out: dict[str, Any] = {
        "source_id": source_id,
        "doc_id": doc_id,
        "offset": offset,
        "text": part,
        "total_chars": len(text),
        "next_offset": end if end < len(text) else None,
    }
    if not text:
        out["note"] = "No extracted text (binary file, image without OCR, or audio without transcription)."
    if cut:
        out["capped"] = "Text longer than the configured limit; the end of the item was not loaded."
    return out


async def item_export(source_id: str, doc_id: int, kind: Literal["file", "thumb"] = "file") -> dict[str, Any]:
    client = await ctx.api(source_id)
    folder = ctx.export_dir(source_id, "itens")
    try:
        saved = await client.save_content(source_id, doc_id, folder, "thumb" if kind == "thumb" else "content")
    except ItemUnavailable as exc:
        if kind == "thumb":
            raise ItemUnavailable(source_id, doc_id) from exc
        raise
    return {"source_id": source_id, "doc_id": doc_id, "kind": kind, **saved}


def register(mcp) -> None:
    ro = {"readOnlyHint": True, "openWorldHint": False}
    mcp.tool(name="list_sources", description="List the case sources (phones, computers, cloud) and their source_id. Call first.", annotations=ro)(list_sources)

    @mcp.tool(
        name="search",
        description="Lucene search in one source. Returns total, ids and, for the first `preview` hits, name, path, date and a text snippet.",
        annotations=ro,
    )
    async def _search(
        query: Annotated[str, Field(description="Lucene query: words, \"phrases\", field:value, AND/OR/NOT, * and ?")],
        source_id: SourceId,
        limit: Annotated[int, Field(ge=1, le=1000, description="Max ids returned")] = 50,
        filters: Filters = None,
        preview: Annotated[int, Field(ge=0, le=30, description="Hits with snippet (0 = ids only)")] = 8,
    ) -> dict[str, Any]:
        return await search(query, source_id, limit, filters, preview)

    @mcp.tool(
        name="search_terms",
        description="Run several terms at once, each as its own search (accents ignored, long words stemmed). Reports hits per term and their union.",
        annotations=ro,
    )
    async def _search_terms(
        source_id: SourceId,
        terms: Annotated[list[str], Field(min_length=1, max_length=30, description="Words, names, numbers or phrases")],
        expand: Annotated[bool, Field(description="Stem long words (relatório → relatori*)")] = True,
        per_term: Annotated[int, Field(ge=0, le=50, description="Ids shown per term")] = 5,
        filters: Filters = None,
    ) -> dict[str, Any]:
        return await search_terms(source_id, terms, expand, per_term, filters)

    @mcp.tool(name="item_info", description="Properties of one item (curated set; `fields` to pick, `all` for everything).", annotations=ro)
    async def _item_info(
        source_id: SourceId,
        doc_id: DocId,
        fields: Annotated[list[str] | None, Field(description="Property names to return")] = None,
        all: Annotated[bool, Field(description="Return every property")] = False,  # noqa: A002
    ) -> dict[str, Any]:
        return await item_info(source_id, doc_id, fields, all)

    @mcp.tool(name="item_text", description="Extracted text of one item, in slices. Use next_offset to continue.", annotations=ro)
    async def _item_text(
        source_id: SourceId,
        doc_id: DocId,
        offset: Annotated[int, Field(ge=0)] = 0,
        max_chars: Annotated[int | None, Field(ge=200, le=50000, description="Slice size")] = None,
    ) -> dict[str, Any]:
        return await item_text(source_id, doc_id, offset, max_chars)

    @mcp.tool(
        name="item_export",
        description="Save the original file (kind=file) or its thumbnail (kind=thumb) to the export folder; returns path and SHA-256.",
        annotations={"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
    )
    async def _item_export(source_id: SourceId, doc_id: DocId, kind: Literal["file", "thumb"] = "file") -> dict[str, Any]:
        return await item_export(source_id, doc_id, kind)


__all__ = ["QueryRejected", "item_export", "item_info", "item_text", "list_sources", "previews", "register", "search", "search_terms"]
