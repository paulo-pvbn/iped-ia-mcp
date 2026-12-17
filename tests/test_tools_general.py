import asyncio
import hashlib
import os

import httpx2 as httpx
import pytest

from iped_mcp.tools import context as ctx
from iped_mcp.tools import general
from iped_mcp.webapi import ItemUnavailable, QueryRejected, Registry, WebApi
from tests.fake_iped import FakeIped


def run(coro):
    return asyncio.run(coro)


def make_case() -> FakeIped:
    f = FakeIped()
    f.add("A", 1, text="Ontem o túnel ficou pronto, disse ele.", name="plano.txt", path="/A/plano.txt", category="Documents", size="38")
    f.add("A", 2, text="nada a ver", name="lista.txt", content=b"conteudo bruto", category="Documents")
    f.add("A", 3, name="foto.jpg", thumb=b"\xff\xd8jpg", category="Images", contentType="image/jpeg")
    f.add("A", 4, text="o tunel de novo", name="outro.txt", category="Images", Communication__From="ana", extra="x")
    f.add("B", 9, text="túnel em outra fonte", name="b.txt")
    f.bookmarks["Relevante"] = {"A": [1]}
    return f


@pytest.fixture
def fake(tmp_path, monkeypatch):
    monkeypatch.setenv("IPED_MCP_EXPORT_DIR", str(tmp_path / "export"))
    f = make_case()
    ctx.use_registry(Registry({"e": WebApi("http://x", transport=f.transport(), backoff=0)}))
    yield f
    ctx.use_registry(None)


def text_calls(fake: FakeIped) -> int:
    return sum(1 for c in fake.calls if c.endswith("/text"))


# ------------------------------------------------------------------------------------------ list_sources
def test_list_sources(fake):
    out = run(general.list_sources())
    assert out["sources"] == [{"source_id": "A", "pasta": "/casos/A"}, {"source_id": "B", "pasta": "/casos/B"}]
    assert "warnings" not in out


def test_list_sources_reports_offline_server(fake, tmp_path):
    def down(request):
        raise httpx.ConnectError("recusado")

    reg = Registry(
        {
            "e": WebApi("http://x", transport=fake.transport(), backoff=0),
            "morto": WebApi("http://y", transport=httpx.MockTransport(down), backoff=0, attempts=1),
        }
    )
    ctx.use_registry(reg)
    out = run(general.list_sources())
    assert [s["source_id"] for s in out["sources"]] == ["A", "B"]
    assert len(out["warnings"]) == 1 and "morto" in out["warnings"][0]


# ------------------------------------------------------------------------------------------------ search
def test_search_with_preview(fake):
    out = run(general.search("túnel", "A"))
    assert out["source_id"] == "A" and out["query"] == "túnel"
    assert out["total"] == 2 and out["ids"] == [1, 4] and out["truncated"] is False
    assert [h["doc_id"] for h in out["hits"]] == [1, 4]
    first = out["hits"][0]
    assert first["name"] == "plano.txt" and first["path"] == "/A/plano.txt" and first["category"] == "Documents"
    assert "túnel" in first["snippet"]
    assert "tunel" in out["hits"][1]["snippet"]
    assert "item_text" in out["note"]


def test_search_preview_zero_has_no_hits(fake):
    out = run(general.search("túnel", "A", preview=0))
    assert out["ids"] == [1, 4]
    assert "hits" not in out and "note" not in out
    assert text_calls(fake) == 0


def test_search_limit_truncates_and_caps_preview(fake):
    out = run(general.search("*:*", "A", limit=2, preview=8))
    assert out["total"] == 4 and out["ids"] == [1, 2] and out["truncated"] is True
    assert [h["doc_id"] for h in out["hits"]] == [1, 2]
    # *:* não tem palavra: sem trecho e sem baixar texto
    assert all("snippet" not in h for h in out["hits"])
    assert text_calls(fake) == 0


def test_search_filters_are_anded(fake):
    out = run(general.search("túnel", "A", filters=["category:Images", "  ", ""]))
    assert out["query"] == "(túnel) AND (category:Images)"
    assert out["ids"] == [4]


def test_search_no_hits(fake):
    out = run(general.search("inexistente", "A"))
    assert out["total"] == 0 and out["ids"] == [] and "hits" not in out


def test_search_rejected_query(fake):
    with pytest.raises(QueryRejected):
        run(general.search('"aberta', "A"))


def test_previews_item_failure_does_not_break_list(fake):
    hits = run(general.previews("A", [1, 99], "túnel"))
    assert hits[0]["doc_id"] == 1 and "snippet" in hits[0]
    assert hits[1] == {"doc_id": 99, "error": "item indisponível"}


# ------------------------------------------------------------------------------------------ search_terms
def test_search_terms_rows_and_lists(fake):
    fake.answers["tunel"] = [1, 4]  # o fake não entende o radical; resposta fixa
    out = run(general.search_terms("A", ["Túnel", "Ônibus", "túnel"], per_term=1))
    assert [r["term"] for r in out["results"]] == ["Túnel", "Ônibus"]  # "túnel" repete a consulta
    first = out["results"][0]
    assert first == {"term": "Túnel", "query": "tunel", "total": 2, "ids": [1]}
    assert out["results"][1]["total"] == 0
    assert out["terms_with_hits"] == ["Túnel"] and out["terms_without_hits"] == ["Ônibus"] and out["terms_failed"] == []
    assert "not proof of absence" in out["note"]
    assert "union" not in out  # só um termo com resultado


def test_search_terms_stems_long_words(fake):
    out = run(general.search_terms("A", ["Relatório"]))
    assert out["results"][0]["query"] == "relatori*"
    out = run(general.search_terms("A", ["Relatório"], expand=False))
    assert out["results"][0]["query"] == "relatorio"


def test_search_terms_failed_and_union(fake):
    fake.reject.add("ruim")
    fake.answers["(tunel) OR (nada)"] = [1, 4, 2]  # o fake não faz OR entre grupos
    out = run(general.search_terms("A", ["tunel", "nada", "ruim"]))
    assert out["terms_failed"] == ["ruim"]
    bad = next(r for r in out["results"] if r["term"] == "ruim")
    assert "recusou" in bad["error"]
    assert out["terms_with_hits"] == ["tunel", "nada"]
    assert out["union"] == {"total": 3, "ids": [1, 4, 2]}


def test_search_terms_union_failure_keeps_rows(fake):
    fake.reject.add("(tunel) OR (nada)")
    out = run(general.search_terms("A", ["tunel", "nada"]))
    assert out["terms_with_hits"] == ["tunel", "nada"]
    assert "error" in out["union"]


def test_search_terms_filters(fake):
    out = run(general.search_terms("A", ["tunel"], filters=["category:Images"]))
    assert out["results"][0]["ids"] == [4]


# --------------------------------------------------------------------------------------------- item_info
def test_item_info_default(fake):
    out = run(general.item_info("A", 1))
    assert out["source_id"] == "A" and out["doc_id"] == 1
    assert out["properties"] == {"name": "plano.txt", "path": "/A/plano.txt", "size": "38", "category": "Documents"}
    assert out["bookmarks"] == ["Relevante"]
    assert out["other_fields"] == 0
    assert "missing_fields" not in out


def test_item_info_communication_fields_and_other_count(fake):
    out = run(general.item_info("A", 4))
    assert out["properties"]["Communication:From"] == "ana"
    assert out["other_fields"] == 1  # "extra"
    assert "bookmarks" not in out


def test_item_info_fields_and_missing(fake):
    out = run(general.item_info("A", 4, fields=["extra", "nao_existe"]))
    assert out["properties"] == {"extra": "x"}
    assert out["missing_fields"] == ["nao_existe"]


def test_item_info_all(fake):
    out = run(general.item_info("A", 4, all=True))
    assert out["properties"]["extra"] == "x" and len(out["properties"]) == 4
    assert "other_fields" not in out


def test_item_info_unavailable(fake):
    with pytest.raises(ItemUnavailable):
        run(general.item_info("A", 99))


# --------------------------------------------------------------------------------------------- item_text
def test_item_text_slices(fake, monkeypatch):
    fake.add("A", 7, text="x" * 450, name="longo.txt")
    a = run(general.item_text("A", 7, max_chars=200))
    assert a["text"] == "x" * 200 and a["total_chars"] == 450 and a["next_offset"] == 200 and a["offset"] == 0
    b = run(general.item_text("A", 7, offset=400, max_chars=200))
    assert len(b["text"]) == 50 and b["next_offset"] is None
    # max_chars abaixo de 200 sobe para 200; padrão vem do ambiente
    assert len(run(general.item_text("A", 7, max_chars=10))["text"]) == 200
    monkeypatch.setenv("IPED_MCP_TEXT_CHARS", "300")
    assert run(general.item_text("A", 7))["next_offset"] == 300


def test_item_text_uses_cache(fake):
    run(general.item_text("A", 1))
    run(general.item_text("A", 1, offset=5))
    assert text_calls(fake) == 1


def test_item_text_empty_note(fake):
    out = run(general.item_text("A", 3))
    assert out["text"] == "" and out["total_chars"] == 0 and out["next_offset"] is None
    assert "No extracted text" in out["note"]


def test_item_text_capped(fake, monkeypatch):
    monkeypatch.setenv("IPED_MCP_TEXT_CAP", "5")
    out = run(general.item_text("A", 1))
    assert out["total_chars"] == 5 and "capped" in out


# ------------------------------------------------------------------------------------------- item_export
def test_item_export_file_with_sha256(fake, tmp_path):
    out = run(general.item_export("A", 2))
    path = out["arquivo"]
    root = (tmp_path / "export").resolve()
    assert os.path.commonpath([path, str(root)]) == str(root)
    assert path.endswith("2_lista.txt")
    with open(path, "rb") as fh:
        data = fh.read()
    assert data == b"conteudo bruto"
    assert out["bytes"] == len(data) and out["sha256"] == hashlib.sha256(data).hexdigest()
    assert out["kind"] == "file" and out["doc_id"] == 2


def test_item_export_thumb(fake, tmp_path):
    out = run(general.item_export("A", 3, kind="thumb"))
    with open(out["arquivo"], "rb") as fh:
        assert fh.read() == b"\xff\xd8jpg"
    assert out["sha256"] == hashlib.sha256(b"\xff\xd8jpg").hexdigest() and out["kind"] == "thumb"


def test_item_export_missing_thumb(fake):
    with pytest.raises(ItemUnavailable):
        run(general.item_export("A", 1, kind="thumb"))


# -------------------------------------------------------------------------------------------- export_dir
def test_export_dir_names_cannot_escape(fake, tmp_path):
    root = ctx.export_root()
    for parts in (("..", "x"), ("../../etc",), ("/abs/path",), ("a\\..\\..\\b",)):
        target = ctx.export_dir(*parts)
        assert target == root or root in target.parents


def test_export_dir_refuses_link_out_of_root(fake, tmp_path):
    root = ctx.export_root()
    outside = tmp_path / "fora"
    outside.mkdir()
    (root / "atalho").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError):
        ctx.export_dir("atalho")


# ------------------------------------------------------------------------------------- registro no MCP
TOOL_NAMES = {
    "list_sources", "search", "search_terms", "item_info", "item_text", "item_export",
    "regex_types", "regex_values", "regex_items", "device_info", "ufed_search",
}  # fmt: skip


def test_register_tools_and_call_search_end_to_end(fake):
    from fastmcp import Client, FastMCP

    from iped_mcp.tools import patterns, ufed

    mcp = FastMCP("t")
    for module in (general, patterns, ufed):
        module.register(mcp)

    async def scenario():
        async with Client(mcp) as client:
            tools = {t.name: t for t in await client.list_tools()}
            result = await client.call_tool("search", {"query": "túnel", "source_id": "A", "filters": ["category:Documents"]})
            return tools, result

    tools, result = run(scenario())
    assert TOOL_NAMES <= set(tools)
    assert tools["search"].annotations.read_only_hint is True
    assert tools["item_export"].annotations.read_only_hint is False
    data = result.structured_content
    assert data["ids"] == [1] and data["total"] == 1
    assert data["hits"][0]["name"] == "plano.txt" and "túnel" in data["hits"][0]["snippet"]
