"""Ferramentas de expressões regulares (campos ``Regex:<TIPO>`` que o IPED grava ao processar o caso)."""

from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field

from iped_mcp.tools import context as ctx

PREFIX = "Regex:"
# Nomes da configuração padrão do IPED (RegexConfig.txt); a do próprio caso tem prioridade.
DEFAULT_TYPES = (
    "EMAIL", "URL", "IP_V4", "IP_V6", "MAC_ADDRESS", "MONEY", "CREDIT_CARD", "SWIFT", "PHONE",
    "CRYPTOCOIN_BITCOIN_ADDRESS", "CRYPTOCOIN_ETHEREUM", "CRYPTOCOIN_MONERO", "CRYPTOCOIN_LITECOIN",
    "CRYPTOCOIN_TRON", "CRYPTOCOIN_RIPPLE", "CRYPTOCOIN_DOGECOIN", "CRYPTOCOIN_DASH", "CRYPTOCOIN_BITCOIN_CASH_CASHADDR",
    "CRYPTO_POSSIBLE_SEED_PHRASE_EN", "CRYPTO_POSSIBLE_SEED_PHRASE_PT",
    "BR_CPF", "BR_CNPJ", "BR_PISPASEP", "BR_CNH", "BR_TITULO_ELEITOR", "BR_BOLETO", "BR_BANK_ACCOUNT",
    "BR_CAR_PLATE", "BR_RENAVAM", "BR_CHAVE_DANFE",
)  # fmt: skip
_CONFIG_LINE = re.compile(r"^\s*([A-Za-z0-9_]+)\s*(?:,[^=]*)?=")
_SETTINGS = {"formatRegexMatches"}


def type_name(attribute: str) -> str:
    """Aceita ``CPF``, ``BR_CPF`` ou ``Regex:BR_CPF``; devolve o nome do tipo."""
    name = attribute.strip()
    if name.lower().startswith(PREFIX.lower()):
        name = name[len(PREFIX) :]
    return name


def types_from_config(case_path: str | None) -> list[str]:
    """Tipos declarados no RegexConfig.txt do caso (``<caso>/iped/conf``), se o arquivo existir aqui."""
    if not case_path:
        return []
    for candidate in (Path(case_path) / "iped" / "conf" / "RegexConfig.txt", Path(case_path) / "conf" / "RegexConfig.txt"):
        try:
            lines = candidate.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        names = []
        for line in lines:
            if line.lstrip().startswith("#"):
                continue
            m = _CONFIG_LINE.match(line)
            if m and m.group(1) not in _SETTINGS:
                names.append(m.group(1))
        return names
    return []


async def regex_types(source_id: str) -> dict[str, Any]:
    reg = ctx.registry()
    sources = {s["source_id"]: s.get("pasta") for s in await reg.list_sources()}
    configured = types_from_config(sources.get(source_id))
    names = list(dict.fromkeys([*configured, *DEFAULT_TYPES]))
    client = await ctx.api(source_id)

    async def count(name: str) -> int:
        return len(await client.search(f"{ctx.field(PREFIX + name)}:*", source_id))

    results = await ctx.gather_limited((count(n) for n in names), limit=6)
    found = {n: r for n, r in zip(names, results) if isinstance(r, int) and r > 0}
    failed = [n for n, r in zip(names, results) if isinstance(r, BaseException)]
    out: dict[str, Any] = {
        "source_id": source_id,
        "types": [{"attribute": PREFIX + n, "items": c} for n, c in sorted(found.items(), key=lambda kv: -kv[1])],
        "checked": len(names),
        "from_case_config": bool(configured),
    }
    if failed:
        out["failed"] = failed
    return out


async def _collect(source_id: str, name: str, max_items: int) -> tuple[dict[str, list[int]], int, bool]:
    """Valor → itens em que aparece. Lê as propriedades em lote, até ``max_items`` itens."""
    client = await ctx.api(source_id)
    field = PREFIX + name
    ids = await client.search(f"{ctx.field(field)}:*", source_id)
    partial = len(ids) > max_items
    by_value: dict[str, list[int]] = defaultdict(list)
    step = 500
    for start in range(0, min(len(ids), max_items), step):
        chunk = ids[start : min(start + step, max_items)]
        found = await client.items(source_id, chunk)
        for doc_id in chunk:
            for value in dict.fromkeys(found.get(doc_id, {}).get("properties", {}).get(field, [])):
                by_value[value].append(doc_id)
    return by_value, len(ids), partial


async def regex_values(source_id: str, attribute: str, top: int = 20, csv_export: bool = False) -> dict[str, Any]:
    name = type_name(attribute)
    max_items = ctx.env_int("IPED_MCP_REGEX_MAX_ITEMS", 20000)
    by_value, total_items, partial = await _collect(source_id, name, max_items)
    ranking = Counter({v: len(ids) for v, ids in by_value.items()})
    out: dict[str, Any] = {
        "source_id": source_id,
        "attribute": PREFIX + name,
        "items": total_items,
        "distinct_values": len(ranking),
        "top": [{"value": v, "items": n} for v, n in ranking.most_common(max(1, top))],
    }
    if partial:
        out["partial"] = f"Only the first {max_items} items were read; counts are a lower bound."
    if csv_export:
        folder = ctx.export_dir(source_id, "regex")
        target = folder / f"{name}.csv"
        with target.open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["valor", "itens", "doc_ids"])
            for value, n in ranking.most_common():
                w.writerow([value, n, " ".join(map(str, by_value[value]))])
        out["csv"] = str(target)
    return out


async def regex_items(source_id: str, attribute: str, value: str, limit: int = 50) -> dict[str, Any]:
    name = type_name(attribute)
    client = await ctx.api(source_id)
    ids = await client.search(f"{ctx.field(PREFIX + name)}:{ctx.lucene_value(value)}", source_id)
    limit = max(1, limit)
    return {
        "source_id": source_id,
        "attribute": PREFIX + name,
        "value": value,
        "total": len(ids),
        "items": await ctx.briefs(source_id, ids[:limit]),
        "truncated": len(ids) > limit,
    }


# no nível do módulo: com ``from __future__ import annotations`` o FastMCP resolve os tipos pelo nome global
Src = Annotated[str, Field(description="Exact source_id from list_sources")]
Attr = Annotated[str, Field(description="Regex type, e.g. BR_CPF or Regex:EMAIL")]


def register(mcp) -> None:
    ro = {"readOnlyHint": True, "openWorldHint": False}

    @mcp.tool(name="regex_types", description="Which Regex:* types (CPF, CNPJ, e-mail, URL, phone, crypto…) have hits in a source, with item counts.", annotations=ro)
    async def _types(source_id: Src) -> dict[str, Any]:
        return await regex_types(source_id)

    @mcp.tool(name="regex_values", description="Most frequent values of one Regex type, with distinct and item totals; csv=true saves the full table.", annotations=ro)
    async def _values(
        source_id: Src, attribute: Attr, top: Annotated[int, Field(ge=1, le=200)] = 20, csv: bool = False
    ) -> dict[str, Any]:
        return await regex_values(source_id, attribute, top, csv)

    @mcp.tool(name="regex_items", description="Items where one value of a Regex type appears.", annotations=ro)
    async def _items(
        source_id: Src, attribute: Attr, value: str, limit: Annotated[int, Field(ge=1, le=500)] = 50
    ) -> dict[str, Any]:
        return await regex_items(source_id, attribute, value, limit)
