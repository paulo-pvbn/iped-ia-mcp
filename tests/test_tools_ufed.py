import asyncio

import pytest

from iped_mcp.tools import context as ctx
from iped_mcp.tools import ufed
from iped_mcp.webapi import Registry, WebApi
from tests.fake_iped import FakeIped

HTML = """<html><body><table>
<tr><th>Name</th><th>Value</th><th>Extraction</th></tr>
<tr><td rowspan="2">IMEI</td><td>356000000000001</td><td>Lógica</td></tr>
<tr><td>356000000000002</td><td>Física</td></tr>
<tr><td>Model</td><td>  Galaxy
   S10 </td><td></td></tr>
<tr><td>só uma célula</td></tr>
<tr></tr>
</table></body></html>"""


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def fake(tmp_path, monkeypatch):
    monkeypatch.setenv("IPED_MCP_EXPORT_DIR", str(tmp_path / "export"))
    f = FakeIped()
    f.add("CEL", 1, name="Device Information", contentType=ufed.DEVICE_INFO_TYPE, content=HTML.encode("utf-8"))
    f.add("CEL", 2, name="contato.vcf", path="/CEL/c", category="Contacts", ufed__Source="WhatsApp", ufed__EntryName="Nome", ufed__EntryValue="Ana")
    f.add("CEL", 3, name="msg", ufed__Source="Telegram", modified="2024-01-01")
    f.add("CEL", 4, name="outra", ufed__Source="Signal")
    f.add("PC", 9, name="doc.txt")
    ctx.use_registry(Registry({"e": WebApi("http://x", transport=f.transport(), backoff=0)}))
    yield f
    ctx.use_registry(None)


# ------------------------------------------------------------------------------------------- device_rows
def test_device_rows_header_three_and_two_cell_rows():
    assert ufed.device_rows(HTML) == [
        {"name": "IMEI", "value": "356000000000001", "extraction": "Lógica"},
        {"name": "IMEI", "value": "356000000000002", "extraction": "Física"},
        {"name": "Model", "value": "Galaxy S10"},
    ]


def test_device_rows_empty():
    assert ufed.device_rows("") == []
    assert ufed.device_rows("<table><tr><th>só cabeçalho</th></tr></table>") == []


# ------------------------------------------------------------------------------------------- device_info
def test_device_info(fake):
    out = run(ufed.device_info("CEL"))
    assert out["source_id"] == "CEL"
    assert len(out["devices"]) == 1
    dev = out["devices"][0]
    assert dev["doc_id"] == 1
    assert dev["fields"][0] == {"name": "IMEI", "value": "356000000000001", "extraction": "Lógica"}


def test_device_info_source_without_item(fake):
    out = run(ufed.device_info("PC"))
    assert out["devices"] == [] and "UFED" in out["note"]


# -------------------------------------------------------------------------------------------- ufed_search
def test_ufed_search_without_attribute_lists_fields(fake):
    out = run(ufed.ufed_search("CEL"))
    assert "ufed:EntryName" in out["searchable"] and "ufed:SHA256" in out["searchable"]
    assert out["not_searchable"] == ["ufed:local_path", "ufed:labels"]


def test_ufed_search_rejects_not_indexed(fake):
    for attr in ("local_path", "ufed:labels"):
        with pytest.raises(ValueError, match="não é indexado"):
            run(ufed.ufed_search("CEL", attr, "x"))
    assert not any("/search" in c for c in fake.calls)


def test_ufed_search_single_value(fake):
    out = run(ufed.ufed_search("CEL", "ufed:Source", "WhatsApp"))
    assert out["query"] == "ufed\\:Source:WhatsApp"
    assert out["total"] == 1 and out["truncated"] is False
    item = out["items"][0]
    assert item["doc_id"] == 2 and item["ufed:Source"] == "WhatsApp" and item["name"] == "contato.vcf"
    for dropped in ("path", "category"):
        assert dropped not in item


def test_ufed_search_values_or(fake):
    out = run(ufed.ufed_search("CEL", "Source", value="WhatsApp", values=["Telegram", ""]))
    assert out["query"] == "(ufed\\:Source:WhatsApp OR ufed\\:Source:Telegram)"
    assert sorted(i["doc_id"] for i in out["items"]) == [2, 3]


def test_ufed_search_value_with_space_is_quoted(fake):
    out = run(ufed.ufed_search("CEL", "Source", "Whats App"))
    assert out["query"] == 'ufed\\:Source:"Whats App"' and out["total"] == 0


def test_ufed_search_any_value_filters_and_limit(fake):
    out = run(ufed.ufed_search("CEL", "Source", limit=1))
    assert out["query"] == "ufed\\:Source:*" and out["total"] == 3 and out["truncated"] is True
    assert len(out["items"]) == 1
    out = run(ufed.ufed_search("CEL", "Source", filters=["name:msg"]))
    assert out["query"] == "(ufed\\:Source:*) AND (name:msg)"
    assert [i["doc_id"] for i in out["items"]] == [3]


def test_ufed_search_entry_name_brings_entry_value(fake):
    out = run(ufed.ufed_search("CEL", "EntryName", "Nome"))
    assert out["items"] == [{"doc_id": 2, "name": "contato.vcf", "ufed:EntryName": "Nome", "ufed:EntryValue": "Ana"}]
