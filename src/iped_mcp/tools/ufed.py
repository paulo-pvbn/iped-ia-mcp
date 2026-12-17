"""Ferramentas para extrações de celular lidas do relatório UFED (campos ``ufed:``)."""

from __future__ import annotations

from html.parser import HTMLParser
from typing import Annotated, Any

from pydantic import Field

from iped_mcp.tools import context as ctx

DEVICE_INFO_TYPE = "application/x-ufed-deviceinfo"
SEARCHABLE = (
    "EntryName", "EntryValue", "EntryCategory", "Source", "extractionName", "Name", "URL", "ChangeTime",
    "decoding_confidence", "isrelated", "fs", "MD5", "SHA256",
)  # fmt: skip
NOT_SEARCHABLE = ("local_path", "labels")


class _Rows(HTMLParser):
    """Linhas de tabela HTML como listas de células (texto limpo)."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def device_rows(html: str) -> list[dict[str, str]]:
    """Pares nome/valor da tabela "Device Info" que o IPED gera; nomes repetidos (rowspan) herdam o anterior."""
    parser = _Rows()
    parser.feed(html)
    out: list[dict[str, str]] = []
    last_name = ""
    for cells in parser.rows[1:]:  # a primeira linha é o cabeçalho
        if len(cells) >= 3:
            last_name, value, extraction = cells[0], cells[1], cells[2]
        elif len(cells) == 2:
            value, extraction = cells
        else:
            continue
        row = {"name": last_name, "value": value}
        if extraction:
            row["extraction"] = extraction
        out.append(row)
    return out


async def device_info(source_id: str) -> dict[str, Any]:
    client = await ctx.api(source_id)
    ids = await client.search(f'contentType:"{DEVICE_INFO_TYPE}"', source_id)
    if not ids:
        return {"source_id": source_id, "devices": [], "note": "This source has no UFED Device Info item (not a UFED extraction?)."}
    devices = []
    for doc_id in ids[:5]:
        html = (await client.raw(source_id, doc_id, max_bytes=2_000_000)).decode("utf-8", errors="ignore")
        devices.append({"doc_id": doc_id, "fields": device_rows(html)})
    return {"source_id": source_id, "devices": devices}


def _attr(attribute: str) -> str:
    name = attribute.strip()
    return name[5:] if name.lower().startswith("ufed:") else name


async def ufed_search(
    source_id: str,
    attribute: str | None = None,
    value: str | None = None,
    values: list[str] | None = None,
    filters: list[str] | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    if not attribute:
        return {"searchable": [f"ufed:{n}" for n in SEARCHABLE], "not_searchable": [f"ufed:{n}" for n in NOT_SEARCHABLE]}
    name = _attr(attribute)
    if name in NOT_SEARCHABLE:
        raise ValueError(f"ufed:{name} não é indexado pelo IPED e não pode ser buscado. Use um destes: {', '.join(SEARCHABLE)}.")
    wanted = [v for v in ([value] if value else []) + list(values or []) if v]
    fld = ctx.field(f"ufed:{name}")
    if not wanted:
        query = f"{fld}:*"
    else:
        query = " OR ".join(f"{fld}:{ctx.lucene_value(v)}" for v in wanted)
        query = f"({query})" if len(wanted) > 1 else query
    query = ctx.combine(query, filters)
    client = await ctx.api(source_id)
    ids = await client.search(query, source_id)
    limit = max(1, limit)
    extra = [f"ufed:{name}"] + (["ufed:EntryValue"] if name == "EntryName" else [])
    rows = await ctx.briefs(source_id, ids[:limit], extra)
    for r in rows:  # resumo enxuto: id, nome e o campo buscado
        for k in ("path", "size", "created", "category", "contentType"):
            r.pop(k, None)
    return {"source_id": source_id, "query": query, "total": len(ids), "items": rows, "truncated": len(ids) > limit}


# no nível do módulo: com ``from __future__ import annotations`` o FastMCP resolve os tipos pelo nome global
Src = Annotated[str, Field(description="Exact source_id from list_sources")]


def register(mcp) -> None:
    ro = {"readOnlyHint": True, "openWorldHint": False}

    @mcp.tool(name="device_info", description="Phone data from a UFED extraction: IMEI, ICCID, IMSI, MSISDN, model, OS, accounts.", annotations=ro)
    async def _device(source_id: Src) -> dict[str, Any]:
        return await device_info(source_id)

    @mcp.tool(
        name="ufed_search",
        description="Search items by a ufed: attribute (value or values). Without attribute, lists searchable attributes.",
        annotations=ro,
    )
    async def _search(
        source_id: Src,
        attribute: Annotated[str | None, Field(description="e.g. EntryName, Source, extractionName")] = None,
        value: str | None = None,
        values: Annotated[list[str] | None, Field(description="Several values (OR)")] = None,
        filters: Annotated[list[str] | None, Field(description="Extra Lucene clauses (AND)")] = None,
        limit: Annotated[int, Field(ge=1, le=500)] = 50,
    ) -> dict[str, Any]:
        return await ufed_search(source_id, attribute, value, values, filters, limit)
