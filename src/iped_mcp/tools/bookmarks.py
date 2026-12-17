"""Marcadores do IPED: listar, ver itens, criar, acrescentar, exportar e (destrutivas) tirar, renomear e apagar.

Marcadores pertencem a uma Web API (um servidor); cada ferramenta recebe ``source_id`` para escolher o servidor e
os itens são ``doc_id`` dessa fonte. Com ``IPED_MCP_BOOKMARK_PREFIX`` configurado, só os marcadores com o prefixo
aceitam escrita: os do perito ficam só para leitura.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field

from iped_mcp.tools import context as ctx
from iped_mcp.webapi import WebApi, WebApiError

DESTRUCTIVE = ("bookmark_remove", "bookmark_rename", "bookmark_delete")

MAX_IDS_FILE = 5 * 1024 * 1024  # bytes
WRITE_CHUNK = 5000  # ids por chamada de add/remove
INFO_CHUNK = 500  # ids por lote de propriedades
MAX_REPORTED = 50  # linhas desconhecidas / MD5 não resolvidos listados na resposta

_MD5 = re.compile(r"^[0-9a-fA-F]{32}$")


class BookmarkError(ValueError):
    """Erro de uso dos marcadores, com mensagem que diz ao modelo o que fazer."""


# ------------------------------------------------------------------------------------------------- prefixo
def prefix() -> str:
    return os.environ.get("IPED_MCP_BOOKMARK_PREFIX", "").strip()


def ai_name(name: str) -> str:
    """Nome final de um marcador criado pela IA.

    Tira espaços das pontas; sem prefixo configurado, devolve igual; nome que já começa com o prefixo (qualquer
    caixa) fica como está; o formato antigo ``IA: x`` vira ``[IA] x``; o resto ganha ``<prefixo> <nome>``.
    """
    clean = (name or "").strip()
    p = prefix()
    if not p:
        return clean
    if clean.lower().startswith(p.lower()):
        return clean
    bare = p.strip("[](){}<> ").strip()
    if bare and bare != p:
        legacy = re.match(
            rf"^{re.escape(bare)}\s*:\s*(.*)$", clean, re.IGNORECASE | re.DOTALL
        )
        if legacy:
            return f"{p} {legacy.group(1).strip()}".strip()
    return f"{p} {clean}".strip()


def is_ai(name: str) -> bool:
    p = prefix()
    return bool(p) and name.strip().lower().startswith(p.lower())


def _check_writable(name: str) -> None:
    p = prefix()
    if p and not is_ai(name):
        raise BookmarkError(
            f"O marcador {name!r} é do perito e é só leitura. Crie o seu com bookmark_create "
            f"(o nome ganha o prefixo {p!r}) e grave nele."
        )


def _clean_new_name(name: str) -> str:
    final = ai_name(name)
    if not final or (prefix() and final.lower() == prefix().lower()):
        raise BookmarkError("Informe um nome para o marcador.")
    return final


async def _resolve(client: WebApi, name: str) -> str:
    """Nome exato do marcador existente: aceita o nome com ou sem o prefixo, e ignora caixa se for único."""
    names = await client.bookmarks()
    clean = (name or "").strip()
    for cand in (clean, ai_name(clean)):
        if cand in names:
            return cand
    by_case = [n for n in names if n.lower() in (clean.lower(), ai_name(clean).lower())]
    if len(by_case) == 1:
        return by_case[0]
    raise BookmarkError(
        f"O marcador {clean!r} não existe neste servidor. Use bookmarks_list para ver os nomes."
    )


def _dedup(ids: list[int]) -> list[int]:
    return list(dict.fromkeys(int(i) for i in ids))


# ----------------------------------------------------------------------------------------- entrada de itens
def _read_ids_file(ids_file: str) -> list[str]:
    path = Path(ids_file).expanduser()
    if not path.exists():
        raise BookmarkError(f"Arquivo de ids não encontrado: {ids_file}")
    if not path.is_file():
        raise BookmarkError(
            f"{ids_file} não é um arquivo comum (informe um .txt com um id ou MD5 por linha)."
        )
    if path.stat().st_size > MAX_IDS_FILE:
        raise BookmarkError(
            f"Arquivo de ids grande demais (limite {MAX_IDS_FILE // (1024 * 1024)} MB): {ids_file}"
        )
    return path.read_text(encoding="utf-8-sig", errors="replace").splitlines()


async def _collect(
    client: WebApi,
    source_id: str,
    doc_ids: list[int] | None = None,
    query: str | None = None,
    limit: int = 1000,
    ids_file: str | None = None,
) -> dict[str, Any]:
    """Junta os ids pedidos (doc_ids, consulta, arquivo). Ids digitados são conferidos na fonte."""
    report: dict[str, Any] = {}
    typed: list[int] = [int(i) for i in doc_ids or []]
    trusted: list[int] = []  # vieram de busca: já existem na fonte

    if query and query.strip():
        found = await client.search(query, source_id)
        limit = max(1, limit)
        trusted.extend(found[:limit])
        report["query_total"] = len(found)
        if len(found) > limit:
            report["query_truncated"] = True

    if ids_file:
        lines = _read_ids_file(ids_file)
        unknown: list[str] = []
        md5s: list[str] = []
        for raw in lines:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.isdigit():
                typed.append(int(line))
            elif _MD5.match(line):
                md5s.append(line.lower())
            else:
                unknown.append(line)
        md5s = list(dict.fromkeys(md5s))
        results = await ctx.gather_limited(
            (client.search(f"md5:{h}", source_id) for h in md5s), limit=8
        )
        unresolved = []
        for h, res in zip(md5s, results):
            if isinstance(res, BaseException) or not res:
                unresolved.append(h)
            else:
                trusted.extend(res)
        report["file_lines_unknown"] = len(unknown)
        if unknown:
            report["unknown_lines"] = unknown[:MAX_REPORTED]
        report["md5_resolved"] = len(md5s) - len(unresolved)
        if unresolved:
            report["unresolved_md5"] = unresolved[:MAX_REPORTED]
            report["unresolved_md5_count"] = len(unresolved)

    typed = _dedup(typed)
    trusted_set = set(trusted)
    to_check = [i for i in typed if i not in trusted_set]
    missing: list[int] = []
    if to_check:
        found_items = await client.items(source_id, to_check)
        missing = [i for i in to_check if i not in found_items]
    if missing:
        report["missing_ids"] = missing[:MAX_REPORTED]
        report["missing_count"] = len(missing)
    missing_set = set(missing)
    report["ids"] = _dedup([i for i in [*typed, *trusted] if i not in missing_set])
    return report


def _require_input(doc_ids, query, ids_file) -> None:
    if not doc_ids and not (query and query.strip()) and not ids_file:
        raise BookmarkError("Informe os itens: doc_ids, query ou ids_file.")


async def _write(
    client: WebApi, op: str, name: str, source_id: str, ids: list[int]
) -> None:
    call = client.bookmark_add if op == "add" else client.bookmark_remove
    for start in range(0, len(ids), WRITE_CHUNK):
        await call(name, source_id, ids[start : start + WRITE_CHUNK])


def _public(report: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in report.items() if k != "ids"}


# ------------------------------------------------------------------------------------------------- leitura
async def bookmarks_list(source_id: str) -> dict[str, Any]:
    client = await ctx.api(source_id)
    names = await client.bookmarks()
    groups = await ctx.gather_limited(
        (client.bookmark_items(n) for n in names), limit=8
    )
    rows = []
    for name, res in zip(names, groups):
        row: dict[str, Any] = {"name": name, "is_ai": is_ai(name)}
        if isinstance(res, BaseException):
            row["error"] = (
                str(res) if isinstance(res, WebApiError) else type(res).__name__
            )
        else:
            row["items"] = len(res.get(source_id, []))
            total = sum(len(v) for v in res.values())
            if total != row["items"]:
                row["items_all_sources"] = total
        rows.append(row)
    out: dict[str, Any] = {
        "source_id": source_id,
        "bookmarks": rows,
        "total": len(rows),
    }
    if prefix():
        out["ai_prefix"] = prefix()
        out["note"] = (
            "Only bookmarks with is_ai=true accept writes; the examiner's bookmarks are read-only."
        )
    return out


async def bookmark_items(
    source_id: str, name: str, limit: int = 100, offset: int = 0, details: bool = False
) -> dict[str, Any]:
    client = await ctx.api(source_id)
    real = await _resolve(client, name)
    groups = await client.bookmark_items(real)
    ids = groups.get(source_id, [])
    offset, limit = max(0, offset), max(1, limit)
    page = ids[offset : offset + limit]
    end = offset + len(page)
    out: dict[str, Any] = {
        "source_id": source_id,
        "bookmark": real,
        "is_ai": is_ai(real),
        "total": len(ids),
        "offset": offset,
        "ids": page,
        "next_offset": end if end < len(ids) else None,
    }
    others = {s: len(v) for s, v in groups.items() if s != source_id and v}
    if others:
        out["other_sources"] = others
    if details and page:
        out["items"] = await ctx.briefs(source_id, page)
    return out


# ------------------------------------------------------------------------------------------------- escrita
async def bookmark_create(
    source_id: str,
    name: str,
    doc_ids: list[int] | None = None,
    query: str | None = None,
    limit: int = 1000,
    ids_file: str | None = None,
) -> dict[str, Any]:
    client = await ctx.api(source_id)
    final = _clean_new_name(name)
    existing = await client.bookmarks()
    if final in existing or final.lower() in (n.lower() for n in existing):
        raise BookmarkError(
            f"O marcador {final!r} já existe. Use bookmark_add para acrescentar itens."
        )
    report: dict[str, Any] = {"ids": []}
    if doc_ids or (query and query.strip()) or ids_file:
        report = await _collect(client, source_id, doc_ids, query, limit, ids_file)
    await client.bookmark_create(final)
    ids = report["ids"]
    if ids:
        await _write(client, "add", final, source_id, ids)
    return {
        "source_id": source_id,
        "bookmark": final,
        "created": True,
        "added": len(ids),
        **_public(report),
    }


async def bookmark_add(
    source_id: str,
    name: str,
    doc_ids: list[int] | None = None,
    query: str | None = None,
    limit: int = 1000,
    ids_file: str | None = None,
) -> dict[str, Any]:
    _require_input(doc_ids, query, ids_file)
    client = await ctx.api(source_id)
    real = await _resolve(client, name)
    _check_writable(real)
    report = await _collect(client, source_id, doc_ids, query, limit, ids_file)
    current = set((await client.bookmark_items(real)).get(source_id, []))
    new = [i for i in report["ids"] if i not in current]
    if new:
        await _write(client, "add", real, source_id, new)
    return {
        "source_id": source_id,
        "bookmark": real,
        "added": len(new),
        "already_present": len(report["ids"]) - len(new),
        **_public(report),
    }


async def bookmark_remove(
    source_id: str,
    name: str,
    doc_ids: list[int] | None = None,
    ids_file: str | None = None,
) -> dict[str, Any]:
    _require_input(doc_ids, None, ids_file)
    client = await ctx.api(source_id)
    real = await _resolve(client, name)
    _check_writable(real)
    report = await _collect(client, source_id, doc_ids, None, 0, ids_file)
    current = set((await client.bookmark_items(real)).get(source_id, []))
    gone = [i for i in report["ids"] if i in current]
    if gone:
        await _write(client, "remove", real, source_id, gone)
    return {
        "source_id": source_id,
        "bookmark": real,
        "removed": len(gone),
        "not_in_bookmark": len(report["ids"]) - len(gone),
        **_public(report),
    }


async def bookmark_rename(source_id: str, name: str, new_name: str) -> dict[str, Any]:
    client = await ctx.api(source_id)
    real = await _resolve(client, name)
    _check_writable(real)
    final = _clean_new_name(new_name)
    if final == real:
        return {
            "source_id": source_id,
            "bookmark": real,
            "renamed": False,
            "note": "Same name; nothing changed.",
        }
    existing = await client.bookmarks()
    if final in existing:
        raise BookmarkError(
            f"Já existe um marcador chamado {final!r}. Escolha outro nome."
        )
    await client.bookmark_rename(real, final)
    return {
        "source_id": source_id,
        "old_name": real,
        "bookmark": final,
        "renamed": True,
    }


async def bookmark_delete(source_id: str, name: str) -> dict[str, Any]:
    client = await ctx.api(source_id)
    real = await _resolve(client, name)
    _check_writable(real)
    groups = await client.bookmark_items(real)
    await client.bookmark_delete(real)
    return {
        "source_id": source_id,
        "bookmark": real,
        "deleted": True,
        "items_unmarked": sum(len(v) for v in groups.values()),
        "note": "Only the bookmark was deleted; the items stay in the case.",
    }


# ----------------------------------------------------------------------------------------------- exportação
def _write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


async def bookmark_export(
    source_id: str, name: str, kind: Literal["files", "info"] = "files"
) -> dict[str, Any]:
    client = await ctx.api(source_id)
    real = await _resolve(client, name)
    ids = (await client.bookmark_items(real)).get(source_id, [])
    folder = ctx.export_dir(source_id, "marcadores", real)
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    header = {"bookmark": real, "source_id": source_id, "generated_at": stamp}
    manifest_path = folder / "manifesto.json"

    if kind == "info":
        props: dict[int, dict[str, Any]] = {}
        failed_batches = 0
        for start in range(0, len(ids), INFO_CHUNK):
            try:
                props.update(
                    await client.items(source_id, ids[start : start + INFO_CHUNK])
                )
            except WebApiError:
                failed_batches += 1
        rows = []
        for i in ids:
            item = props.get(i)
            if item is None:
                rows.append({"doc_id": i, "error": "item indisponível"})
            else:
                rows.append(
                    {
                        "doc_id": i,
                        "properties": item["properties"],
                        "bookmarks": item["bookmarks"],
                    }
                )
        info_path = folder / "propriedades.json"
        _write_json(info_path, {**header, "items": rows})
        missing = sum(1 for r in rows if "error" in r)
        _write_json(
            manifest_path,
            {
                **header,
                "kind": "info",
                "files": [
                    {
                        "path": str(info_path),
                        "bytes": info_path.stat().st_size,
                        "sha256": _sha256(info_path),
                    }
                ],
            },
        )
        out: dict[str, Any] = {
            "source_id": source_id,
            "bookmark": real,
            "kind": "info",
            "folder": str(folder),
            "info_file": str(info_path),
            "manifest": str(manifest_path),
            "items": len(ids),
            "exported": len(ids) - missing,
            "failed": missing,
        }
        if failed_batches:
            out["failed_batches"] = failed_batches
        return out

    async def one(doc_id: int) -> dict[str, Any]:
        try:
            saved = await client.save_content(source_id, doc_id, folder, "content")
        except (WebApiError, OSError) as exc:
            return {"doc_id": doc_id, "error": str(exc) or type(exc).__name__}
        return {
            "doc_id": doc_id,
            "path": saved["arquivo"],
            "bytes": saved["bytes"],
            "sha256": saved["sha256"],
        }

    results = await ctx.gather_limited((one(i) for i in ids), limit=8)
    entries = [
        r if isinstance(r, dict) else {"doc_id": i, "error": type(r).__name__}
        for i, r in zip(ids, results)
    ]
    failed = [e for e in entries if "error" in e]
    _write_json(manifest_path, {**header, "kind": "files", "items": entries})
    out = {
        "source_id": source_id,
        "bookmark": real,
        "kind": "files",
        "folder": str(folder),
        "manifest": str(manifest_path),
        "items": len(ids),
        "saved": len(entries) - len(failed),
        "failed": len(failed),
    }
    if failed:
        out["errors"] = failed[:MAX_REPORTED]
    return out


# --------------------------------------------------------------------------------------------------- registro
SourceId = Annotated[
    str, Field(description="Exact source_id from list_sources (picks the IPED server)")
]
BookmarkName = Annotated[
    str,
    Field(description="Bookmark name as shown by bookmarks_list (AI prefix optional)"),
]
DocIds = Annotated[
    list[int] | None, Field(description="Item ids (doc_id) of this source")
]
Query = Annotated[
    str | None, Field(description="Lucene query; its hits (up to `limit`) are used")
]
Limit = Annotated[
    int, Field(ge=1, le=100000, description="Max hits taken from `query`")
]
IdsFile = Annotated[
    str | None,
    Field(description="Path to a .txt with one doc id or MD5 per line (# = comment)"),
]


def register(mcp) -> None:
    ro = {"readOnlyHint": True, "openWorldHint": False}
    write = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}
    destructive = {
        "readOnlyHint": False,
        "destructiveHint": True,
        "openWorldHint": False,
    }

    @mcp.tool(
        name="bookmarks_list",
        description="List the bookmarks of the source's server with item count and is_ai flag.",
        annotations=ro,
    )
    async def _bookmarks_list(source_id: SourceId) -> dict[str, Any]:
        return await bookmarks_list(source_id)

    @mcp.tool(
        name="bookmark_items",
        description="Item ids in a bookmark for this source, paginated. details=true adds name, path, type and dates.",
        annotations=ro,
    )
    async def _bookmark_items(
        source_id: SourceId,
        name: BookmarkName,
        limit: Annotated[int, Field(ge=1, le=5000, description="Ids per page")] = 100,
        offset: Annotated[int, Field(ge=0)] = 0,
        details: Annotated[
            bool, Field(description="Add a short summary of each item")
        ] = False,
    ) -> dict[str, Any]:
        return await bookmark_items(source_id, name, limit, offset, details)

    @mcp.tool(
        name="bookmark_create",
        description="Create a bookmark (the AI prefix is added) and optionally fill it from doc_ids, a query or an ids file. Returns the final name.",
        annotations=write,
    )
    async def _bookmark_create(
        source_id: SourceId,
        name: Annotated[str, Field(description="New bookmark name")],
        doc_ids: DocIds = None,
        query: Query = None,
        limit: Limit = 1000,
        ids_file: IdsFile = None,
    ) -> dict[str, Any]:
        return await bookmark_create(source_id, name, doc_ids, query, limit, ids_file)

    @mcp.tool(
        name="bookmark_add",
        description="Add items to an AI bookmark from doc_ids, a query or an ids file. Reports added, unknown lines and unresolved MD5s.",
        annotations=write,
    )
    async def _bookmark_add(
        source_id: SourceId,
        name: BookmarkName,
        doc_ids: DocIds = None,
        query: Query = None,
        limit: Limit = 1000,
        ids_file: IdsFile = None,
    ) -> dict[str, Any]:
        return await bookmark_add(source_id, name, doc_ids, query, limit, ids_file)

    @mcp.tool(
        name="bookmark_export",
        description="Export a bookmark's items: kind=files saves the files, kind=info writes one JSON with their properties. Always with a SHA-256 manifest.",
        annotations=write,
    )
    async def _bookmark_export(
        source_id: SourceId,
        name: BookmarkName,
        kind: Annotated[
            Literal["files", "info"],
            Field(description="files = original files; info = properties JSON"),
        ] = "files",
    ) -> dict[str, Any]:
        return await bookmark_export(source_id, name, kind)

    @mcp.tool(
        name="bookmark_remove",
        description="Remove items (doc_ids or ids file) from an AI bookmark.",
        annotations=destructive,
    )
    async def _bookmark_remove(
        source_id: SourceId,
        name: BookmarkName,
        doc_ids: DocIds = None,
        ids_file: IdsFile = None,
    ) -> dict[str, Any]:
        return await bookmark_remove(source_id, name, doc_ids, ids_file)

    @mcp.tool(
        name="bookmark_rename",
        description="Rename an AI bookmark (the new name gets the AI prefix).",
        annotations=destructive,
    )
    async def _bookmark_rename(
        source_id: SourceId,
        name: BookmarkName,
        new_name: Annotated[str, Field(description="New name")],
    ) -> dict[str, Any]:
        return await bookmark_rename(source_id, name, new_name)

    @mcp.tool(
        name="bookmark_delete",
        description="Delete an AI bookmark (the items stay in the case).",
        annotations=destructive,
    )
    async def _bookmark_delete(
        source_id: SourceId, name: BookmarkName
    ) -> dict[str, Any]:
        return await bookmark_delete(source_id, name)


__all__ = [
    "DESTRUCTIVE",
    "BookmarkError",
    "ai_name",
    "bookmark_add",
    "bookmark_create",
    "bookmark_delete",
    "bookmark_export",
    "bookmark_items",
    "bookmark_remove",
    "bookmark_rename",
    "bookmarks_list",
    "is_ai",
    "prefix",
    "register",
]
