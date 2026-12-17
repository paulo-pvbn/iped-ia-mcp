import asyncio
import hashlib
import json
from pathlib import Path

import pytest
from fastmcp import Client, FastMCP

from iped_mcp.tools import bookmarks as bm
from iped_mcp.tools import context as ctx
from iped_mcp.webapi import Registry, WebApi
from tests.fake_iped import FakeIped

MD5_A = "0123456789abcdef0123456789abcdef"
MD5_MISSING = "ffffffffffffffffffffffffffffffff"


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setenv("IPED_MCP_EXPORT_DIR", str(tmp_path / "export"))
    monkeypatch.setenv("IPED_MCP_BOOKMARK_PREFIX", "[IA]")
    f = FakeIped()
    f.add("e", 1, text="túnel", name="plano.txt", content=b"plano", md5=MD5_A)
    f.add("e", 2, text="nada", name="lista.txt", content=b"lista")
    f.add("e", 3, text="túnel de novo", name="mapa.pdf", content=b"%PDF")
    f.add("e", 4, name="foto.jpg", content=b"\xff\xd8")
    f.add("o", 1, name="outra.txt")
    f.bookmarks["Perito"] = {"e": [1, 2], "o": [1]}
    f.bookmarks["[IA] Achados"] = {"e": [3]}
    ctx.use_registry(
        Registry({"e": WebApi("http://x", transport=f.transport(), backoff=0)})
    )
    yield f
    ctx.use_registry(None)


# ------------------------------------------------------------------------------------------------ ai_name
def test_ai_name_rules(monkeypatch):
    monkeypatch.delenv("IPED_MCP_BOOKMARK_PREFIX", raising=False)
    assert bm.ai_name("  Fotos ") == "Fotos"
    monkeypatch.setenv("IPED_MCP_BOOKMARK_PREFIX", "[IA]")
    assert bm.ai_name(" Fotos ") == "[IA] Fotos"
    assert bm.ai_name("[IA] Fotos") == "[IA] Fotos"
    assert bm.ai_name("[ia] Fotos") == "[ia] Fotos"
    assert bm.ai_name("IA: Fotos") == "[IA] Fotos"
    assert bm.ai_name("ia:Fotos") == "[IA] Fotos"
    assert bm.ai_name("IAgo") == "[IA] IAgo"
    assert bm.is_ai("[IA] x") and not bm.is_ai("Perito")


def test_is_ai_false_without_prefix(monkeypatch):
    monkeypatch.delenv("IPED_MCP_BOOKMARK_PREFIX", raising=False)
    assert not bm.is_ai("[IA] x")


# ------------------------------------------------------------------------------------------------ leitura
def test_bookmarks_list_counts_and_flags(fake):
    out = run(bm.bookmarks_list("e"))
    rows = {r["name"]: r for r in out["bookmarks"]}
    assert rows["Perito"]["items"] == 2 and rows["Perito"]["items_all_sources"] == 3
    assert rows["Perito"]["is_ai"] is False
    assert rows["[IA] Achados"] == {"name": "[IA] Achados", "is_ai": True, "items": 1}
    assert out["ai_prefix"] == "[IA]"


def test_bookmark_items_pages_and_details(fake):
    fake.bookmarks["Perito"]["e"] = [1, 2, 3, 4]
    out = run(bm.bookmark_items("e", "Perito", limit=3))
    assert out["ids"] == [1, 2, 3] and out["next_offset"] == 3 and out["total"] == 4
    assert out["other_sources"] == {"o": 1}
    out = run(bm.bookmark_items("e", "Perito", limit=3, offset=3, details=True))
    assert out["ids"] == [4] and out["next_offset"] is None
    assert out["items"][0]["doc_id"] == 4 and out["items"][0]["name"] == "foto.jpg"


def test_bookmark_items_accepts_name_without_prefix(fake):
    out = run(bm.bookmark_items("e", "Achados"))
    assert out["bookmark"] == "[IA] Achados" and out["ids"] == [3]


def test_unknown_bookmark_error(fake):
    with pytest.raises(bm.BookmarkError, match="não existe"):
        run(bm.bookmark_items("e", "Inexistente"))


# ------------------------------------------------------------------------------------------------ escrita
def test_create_with_prefix_and_items(fake):
    out = run(bm.bookmark_create("e", "Suspeitos", doc_ids=[2, 99], query="tunel"))
    assert out["bookmark"] == "[IA] Suspeitos"
    assert fake.bookmarks["[IA] Suspeitos"]["e"] == [2, 1, 3]
    assert out["added"] == 3 and out["missing_ids"] == [99] and out["query_total"] == 2


def test_create_query_respects_limit(fake):
    out = run(bm.bookmark_create("e", "Tudo", query="*:*", limit=2))
    assert out["added"] == 2 and out["query_total"] == 4
    assert out["query_truncated"] is True


def test_create_existing_is_refused(fake):
    with pytest.raises(bm.BookmarkError, match="já existe"):
        run(bm.bookmark_create("e", "Achados"))


def test_create_empty(fake):
    out = run(bm.bookmark_create("e", "Vazio"))
    assert out["added"] == 0 and fake.bookmarks["[IA] Vazio"] == {}


def test_add_from_file_with_md5_and_bad_lines(fake, tmp_path):
    ids = tmp_path / "ids.txt"
    ids.write_text(
        f"# comentário\n\n4\n{MD5_A.upper()}\n{MD5_MISSING}\nlixo\n3\n",
        encoding="utf-8",
    )
    out = run(bm.bookmark_add("e", "Achados", ids_file=str(ids)))
    assert fake.bookmarks["[IA] Achados"]["e"] == [3, 4, 1]
    assert out["added"] == 2 and out["already_present"] == 1
    assert out["unknown_lines"] == ["lixo"] and out["unresolved_md5"] == [MD5_MISSING]
    assert out["md5_resolved"] == 1


def test_add_requires_input(fake):
    with pytest.raises(bm.BookmarkError, match="doc_ids"):
        run(bm.bookmark_add("e", "Achados"))


def test_add_refuses_examiner_bookmark(fake):
    with pytest.raises(bm.BookmarkError, match="só leitura") as err:
        run(bm.bookmark_add("e", "Perito", doc_ids=[3]))
    assert "bookmark_create" in str(err.value)
    assert fake.bookmarks["Perito"]["e"] == [1, 2]


def test_writes_allowed_everywhere_without_prefix(fake, monkeypatch):
    monkeypatch.delenv("IPED_MCP_BOOKMARK_PREFIX")
    out = run(bm.bookmark_add("e", "Perito", doc_ids=[3]))
    assert out["added"] == 1 and fake.bookmarks["Perito"]["e"] == [1, 2, 3]


@pytest.mark.parametrize("bad", ["missing", "dir", "big"])
def test_ids_file_validation(fake, tmp_path, monkeypatch, bad):
    path = tmp_path / "x"
    if bad == "dir":
        path.mkdir()
    elif bad == "big":
        monkeypatch.setattr(bm, "MAX_IDS_FILE", 10)
        path.write_text("1\n" * 20)
    with pytest.raises(bm.BookmarkError):
        run(bm.bookmark_add("e", "Achados", ids_file=str(path)))


def test_remove(fake):
    out = run(bm.bookmark_remove("e", "Achados", doc_ids=[3, 4]))
    assert out["removed"] == 1 and out["not_in_bookmark"] == 1
    assert fake.bookmarks["[IA] Achados"]["e"] == []


def test_remove_refuses_examiner_bookmark(fake):
    with pytest.raises(bm.BookmarkError, match="só leitura"):
        run(bm.bookmark_remove("e", "Perito", doc_ids=[1]))


def test_rename(fake):
    out = run(bm.bookmark_rename("e", "[IA] Achados", "Relevantes"))
    assert out["bookmark"] == "[IA] Relevantes"
    assert "[IA] Relevantes" in fake.bookmarks and "[IA] Achados" not in fake.bookmarks
    with pytest.raises(bm.BookmarkError, match="só leitura"):
        run(bm.bookmark_rename("e", "Perito", "x"))


def test_rename_target_exists(fake):
    fake.bookmarks["[IA] Outro"] = {}
    with pytest.raises(bm.BookmarkError, match="Já existe"):
        run(bm.bookmark_rename("e", "Achados", "Outro"))


def test_delete(fake):
    out = run(bm.bookmark_delete("e", "Achados"))
    assert out["deleted"] and out["items_unmarked"] == 1
    assert "[IA] Achados" not in fake.bookmarks
    with pytest.raises(bm.BookmarkError, match="só leitura"):
        run(bm.bookmark_delete("e", "Perito"))
    assert "Perito" in fake.bookmarks


# --------------------------------------------------------------------------------------------- exportação
def test_export_files_with_manifest_and_item_errors(fake):
    fake.bookmarks["Perito"]["e"] = [1, 2, 77]
    out = run(bm.bookmark_export("e", "Perito", "files"))
    assert out["saved"] == 2 and out["failed"] == 1 and out["errors"][0]["doc_id"] == 77
    manifest = json.loads(Path(out["manifest"]).read_text(encoding="utf-8"))
    assert manifest["bookmark"] == "Perito" and len(manifest["items"]) == 3
    first = manifest["items"][0]
    assert (
        first["bytes"] == 5 and first["sha256"] == hashlib.sha256(b"plano").hexdigest()
    )
    assert Path(first["path"]).read_bytes() == b"plano"
    root = Path(ctx.export_root())
    assert root in Path(out["folder"]).parents


def test_export_info(fake):
    out = run(bm.bookmark_export("e", "Perito", "info"))
    data = json.loads(Path(out["info_file"]).read_text(encoding="utf-8"))
    assert [r["doc_id"] for r in data["items"]] == [1, 2]
    assert data["items"][0]["properties"]["name"] == ["plano.txt"]
    manifest = json.loads(Path(out["manifest"]).read_text(encoding="utf-8"))
    assert (
        manifest["files"][0]["sha256"]
        == hashlib.sha256(Path(out["info_file"]).read_bytes()).hexdigest()
    )
    assert out["exported"] == 2 and out["failed"] == 0


def test_export_info_without_batch_route(fake):
    fake.batch = False
    out = run(bm.bookmark_export("e", "Perito", "info"))
    assert out["exported"] == 2


# ----------------------------------------------------------------------------------------------- registro
def test_register_exposes_all_tools_with_annotations(fake):
    mcp = FastMCP("t")
    bm.register(mcp)

    async def go():
        async with Client(mcp) as c:
            tools = {t.name: t for t in await c.list_tools()}
            res = await c.call_tool("bookmarks_list", {"source_id": "e"})
            return tools, res

    tools, res = run(go())
    assert set(tools) == {
        "bookmarks_list", "bookmark_items", "bookmark_create", "bookmark_add", "bookmark_export",
        "bookmark_remove", "bookmark_rename", "bookmark_delete",
    }  # fmt: skip
    for name in bm.DESTRUCTIVE:
        assert tools[name].annotations.destructive_hint is True
    assert tools["bookmarks_list"].annotations.read_only_hint is True
    assert not tools["bookmark_add"].annotations.destructive_hint
    assert res.data["total"] == 2
