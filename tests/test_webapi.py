import asyncio

import httpx2 as httpx
import pytest

from iped_mcp.webapi import (
    ConfigError,
    DuplicateSource,
    ItemUnavailable,
    QueryRejected,
    Registry,
    ServerUnreachable,
    TextCache,
    UnknownSource,
    WebApi,
    endpoints_from_env,
    safe_filename,
)
from tests.fake_iped import FakeIped


def run(coro):
    return asyncio.run(coro)


def fake_case() -> FakeIped:
    f = FakeIped()
    f.add("A", 1, text="o túnel ficou pronto", name="plano.txt")
    f.add("A", 2, text="nada", name="lista.txt", content=b"abc")
    f.add("A", 3, name="foto.jpg", thumb=b"\xff\xd8jpg")
    return f


def api(fake: FakeIped, **kw) -> WebApi:
    return WebApi("http://iped:1234", transport=fake.transport(), backoff=0, **kw)


def test_endpoints_from_env_variants():
    assert endpoints_from_env({}) == {"default": "http://127.0.0.1:1234"}
    assert endpoints_from_env({"IPED_URL": "http://h:1"}) == {"default": "http://h:1"}
    assert endpoints_from_env({"IPED_ENDPOINTS": "a=http://h:1, b=http://h:2"}) == {"a": "http://h:1", "b": "http://h:2"}
    assert endpoints_from_env({"IPED_ENDPOINTS": "http://h:1"}) == {"ep1": "http://h:1"}
    for bad in ({"IPED_URL": "http://h", "IPED_ENDPOINTS": "a=http://h"}, {"IPED_ENDPOINTS": "a=ftp://x"}, {"IPED_ENDPOINTS": "a=http://x,a=http://y"}):
        with pytest.raises(ConfigError):
            endpoints_from_env(bad)


def test_search_escapes_field_names_and_flattens_ids():
    f = fake_case()
    f.answers["audio\\:transcription:tunel"] = [1, 3]
    assert run(api(f).search("audio:transcription:tunel", "A")) == [1, 3]
    assert run(api(f).search("tunel", "A")) == [1]


def test_search_rejected_query_raises_clear_error():
    with pytest.raises(QueryRejected, match="recusou"):
        run(api(fake_case()).search('"aberta', "A"))


def test_items_uses_batch_and_falls_back_when_missing():
    f = fake_case()
    got = run(api(f).items("A", [1, 2, 99, 1]))
    assert sorted(got) == [1, 2] and got[1]["properties"]["name"] == ["plano.txt"]
    assert sum("batch" in c for c in f.calls) == 1
    f.batch, f.calls = False, []
    client = api(f)
    got = run(client.items("A", [1, 2, 99]))
    assert sorted(got) == [1, 2] and client._batch_supported is False


def test_item_missing_raises_item_unavailable():
    with pytest.raises(ItemUnavailable):
        run(api(fake_case()).item("A", 42))


def test_text_whole_and_cut():
    client = api(fake_case())
    assert run(client.text("A", 1)) == ("o túnel ficou pronto", False)
    text, cut = run(client.text("A", 1, max_bytes=4))
    assert cut and text.startswith("o t")


def test_save_content_and_thumb_with_hash(tmp_path):
    client = api(fake_case())
    out = run(client.save_content("A", 2, tmp_path))
    assert out["bytes"] == 3 and out["arquivo"].endswith("2_lista.txt")
    assert out["sha256"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert run(client.save_content("A", 3, tmp_path, kind="thumb"))["bytes"] == 5
    with pytest.raises(ItemUnavailable):
        run(client.save_content("A", 1, tmp_path, kind="thumb"))  # sem miniatura


def test_bookmark_round_trip_with_odd_names():
    f = fake_case()
    client = api(f)
    name = "[IA] frete/PY 50%"

    async def go():
        await client.bookmark_create(name)
        await client.bookmark_add(name, "A", [1, 2])
        await client.bookmark_remove(name, "A", [2])
        await client.bookmark_rename(name, "[IA] novo")
        return await client.bookmarks(), await client.bookmark_items("[IA] novo")

    names, items = run(go())
    assert names == ["[IA] novo"] and items == {"A": [1]}


def test_network_failure_retries_then_reports_unreachable():
    tries = []

    def down(request):
        tries.append(1)
        raise httpx.ConnectError("recusado", request=request)

    client = WebApi("http://iped:1", transport=httpx.MockTransport(down), backoff=0, attempts=3)
    with pytest.raises(ServerUnreachable):
        run(client.sources())
    assert len(tries) == 3


def test_registry_routes_sources_and_rejects_duplicates():
    one, two = FakeIped(), FakeIped()
    one.add("A", 1, name="x")
    two.add("B", 1, name="y")
    reg = Registry({"e1": api(one), "e2": api(two)})
    run(reg.refresh())
    assert run(reg.api_for("B")) is reg.endpoints["e2"].api
    assert [s["source_id"] for s in run(reg.list_sources())] == ["A", "B"]
    with pytest.raises(UnknownSource, match="A, B"):
        run(reg.api_for("main"))
    two.add("A", 9, name="z")
    with pytest.raises(DuplicateSource):
        run(reg.refresh())


def test_registry_survives_offline_server_and_rediscovers_late_source():
    def down(request):
        raise httpx.ConnectError("recusado", request=request)

    live = FakeIped()
    live.add("A", 1, name="x")
    reg = Registry({"ok": api(live), "off": WebApi("http://off:1", transport=httpx.MockTransport(down), backoff=0, attempts=1)})
    warnings = run(reg.refresh())
    assert any("off" in w for w in warnings) and reg.known_sources() == ["A"]
    live.add("C", 1, name="tarde")
    reg._last_refresh = float("-inf")  # já passou o intervalo mínimo
    assert run(reg.api_for("C")) is reg.endpoints["ok"].api


def test_registry_all_offline_warns():
    def down(request):
        raise httpx.ConnectError("recusado", request=request)

    reg = Registry({"x": WebApi("http://off:1", transport=httpx.MockTransport(down), backoff=0, attempts=1)})
    assert any("Nenhuma" in w for w in run(reg.refresh()))
    with pytest.raises(UnknownSource):
        run(reg.api_for("A"))


def test_text_cache_expires_and_respects_budget():
    cache = TextCache(ttl=60, max_chars=10)
    cache.put("A", 1, "12345", False)
    cache.put("A", 2, "67890", True)
    assert cache.get("A", 1) == ("12345", False)
    cache.put("A", 3, "abc", False)  # estoura: sai o menos usado (2)
    assert cache.get("A", 2) is None and cache.get("A", 3) == ("abc", False)
    cache.put("A", 4, "x" * 11, False)  # maior que o teto: não guarda
    assert cache.get("A", 4) is None
    cache.ttl = -1
    assert cache.get("A", 1) is None


def test_safe_filename():
    assert safe_filename('a/b\\c:"d"?.txt') == "a_b_c__d__.txt"
    assert safe_filename("...") == "arquivo"
    long = safe_filename("x" * 300 + ".pdf")
    assert len(long) == 150 and long.endswith(".pdf")
