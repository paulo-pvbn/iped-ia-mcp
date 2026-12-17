"""Ferramentas de mensageiros sobre a Web API falsa (WhatsApp do IPED e UFED)."""

from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path

import pytest

from iped_mcp.tools import context as ctx
from iped_mcp.tools import messages as msg
from iped_mcp.webapi import Registry, WebApi
from tests.fake_iped import FakeIped

WA = "message/x-whatsapp-message"
WA_ATT = "message/x-whatsapp-attachment"
UFED = "application/x-ufed-instantmessage"
OWNER = "Dono (+5511900000000)"
ANA = "Ana (+5511999990000)"


def run(coro):
    return asyncio.run(coro)


def build_case() -> FakeIped:
    fake = FakeIped()
    add = fake.add
    add("e", 1, contentType="application/x-whatsapp-account", userName="Dono", phoneNumber="+5511900000000",
        userAccount="5511900000000@s.whatsapp.net", accountType="WhatsApp")  # fmt: skip
    # conversa com Ana (WhatsApp do IPED)
    add("e", 10, text="oi ana", contentType=WA, Communication__Direction="Outgoing", Communication__From=OWNER,
        Communication__To=ANA, Communication__To__id="5511999990000@s.whatsapp.net",
        Communication__Date="2023-01-05T10:00:00Z", Message_Body="oi ana")  # fmt: skip
    add("e", 11, text="vamos ao pix amanhã", contentType=WA, Communication__Direction="Incoming", Communication__From=ANA,
        Communication__To=OWNER, Communication__Date="2023-01-20T11:00:00Z", Message_Body="vamos ao pix amanhã")  # fmt: skip
    add("e", 12, contentType=WA_ATT, Communication__Direction="Incoming", Communication__From=ANA,
        Communication__To=OWNER, Communication__Date="2023-02-03T09:00:00Z", Message_Body="! AUDIO_MESSAGE",
        mediaMime="audio/ogg", linkedItems="sha-256:abcdef0123456789abcdef")  # fmt: skip
    add("e", 13, contentType=WA_ATT, Communication__Direction="Outgoing", Communication__From=OWNER,
        Communication__To=ANA, Communication__Date="2023-02-04T09:00:00Z", Message_Body=["! DOC_MESSAGE", "contrato"],
        mediaMime="application/pdf", linkedItems="sha-256:fedcba9876543210fedcba")  # fmt: skip
    # o áudio e o documento anexados
    add(
        "e",
        50,
        text="o depósito do dinheiro sai sexta",
        name="audio.opus",
        contentType="audio/ogg",
        **{
            "sha-256": "abcdef0123456789abcdef",
            "audio__transcription": "o depósito do dinheiro sai sexta",
        },
    )
    add("e", 51, text="contrato de compra, valor em dinheiro vivo", name="contrato.pdf", contentType="application/pdf",
        **{"sha-256": "fedcba9876543210fedcba"})  # fmt: skip
    # grupo, onde Ana também escreve
    add("e", 20, contentType=WA, Communication__Direction="Incoming", Communication__From=ANA,
        Communication__To="Família", Communication__To__id="120363000000@g.us", Communication__isGroupMessage="true",
        Communication__Date="2023-03-01T08:00:00Z", Message_Body="bom dia")  # fmt: skip
    # UFED: Bruno, formato "Nome(identificador)", sem direção mas com ufed:fromOwner
    add("e", 30, contentType=UFED, Communication__From="Bruno(+55 (21) 98888-7777)", Communication__To="Dono",
        ufed__fromOwner="false", Communication__Date="2023-03-10T12:00:00Z", Message_Body="cadê o pix?",
        ufed__Source="WhatsApp")  # fmt: skip
    add("e", 31, contentType=UFED, Communication__From="Dono", Communication__To="Bruno(+55 (21) 98888-7777)",
        ufed__fromOwner="true", Communication__Date="2023-03-11T12:00:00Z", Message_Body="já mandei",
        ufed__Source="WhatsApp")  # fmt: skip
    # contato com foto
    jpg = base64.b64encode(b"\xff\xd8fotoana").decode()
    add("e", 60, contentType="contact/x-whatsapp-contact", name="Ana", phoneNumber="+5511999990000",
        userAccount="5511999990000@s.whatsapp.net", thumbnailBase64=jpg)  # fmt: skip
    add("e", 61, contentType="application/x-ufed-contact", name="Bruno", phoneNumber="+55 21 98888-7777",
        thumb=b"\xff\xd8thumbbruno")  # fmt: skip
    return fake


def _fix_message_body(fake: FakeIped) -> None:
    """``Message-Body`` tem hífen: o atalho ``__`` do FakeIped só troca por ``:``."""
    for item in fake.sources["e"].values():
        if "Message_Body" in item.props:
            item.props["Message-Body"] = item.props.pop("Message_Body")


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setenv("IPED_MCP_EXPORT_DIR", str(tmp_path))
    monkeypatch.delenv("IPED_MCP_CHAT_MAX_ITEMS", raising=False)
    f = build_case()
    _fix_message_body(f)
    ctx.use_registry(
        Registry({"e": WebApi("http://x", transport=f.transport(), backoff=0)})
    )
    yield f
    ctx.use_registry(None)
    msg._scan_cache.clear()


# --------------------------------------------------------------------------------------------- unidades
def test_phone_keys_normalize_formats():
    assert msg.phone_keys("+55 (11) 99999-0000") == {"5511999990000"}
    assert msg.phone_keys("5511999990000@s.whatsapp.net") == {"5511999990000"}
    assert msg.phone_keys("Maria (+5561999990000)") == {"5561999990000"}
    assert msg.phone_keys("120363000000@g.us") == set()
    assert msg.phone_keys("Maria (@maria.s)") == set()


def test_same_phone_tolerates_missing_country_code():
    assert msg.same_phone("5511999990000", "11999990000")
    assert msg.same_phone("5511999990000", "5511999990000")
    assert not msg.same_phone("5511999990000", "0000")
    assert not msg.same_phone("5511999990000", "5511999990001")


def test_to_msg_reads_ipeds_type_mark_and_caption():
    m = msg.to_msg(
        1,
        {
            "contentType": [WA_ATT],
            "Message-Body": ["! DOC_MESSAGE", "contrato"],
            "Communication:Direction": ["Outgoing"],
        },
    )
    assert m.kind == "document" and m.body == "contrato" and m.direction == "sent"
    m = msg.to_msg(2, {"contentType": [WA], "Message-Body": ["! AUDIO_MESSAGE"]})
    assert m.kind == "audio" and m.body == ""


def test_window_end_date_is_inclusive():
    end = msg.window_bound("2023-01-31", end=True)
    assert end.day == 31 and end.hour == 23
    with pytest.raises(ValueError):
        msg.window_bound("ontem")


# ------------------------------------------------------------------------------------------- ferramentas
def test_overview(fake):
    out = run(msg.chat_overview("e"))
    assert out["total_messages"] == 7
    assert "partial" not in out
    assert out["period"] == {
        "first": "2023-01-05T10:00:00Z",
        "last": "2023-03-11T12:00:00Z",
    }
    assert out["per_month"] == {"2023-01": 2, "2023-02": 2, "2023-03": 3}
    assert out["conversations"] == 3
    top = out["top"][0]
    assert (
        top["conversation"] == "+5511999990000"
        and top["messages"] == 4
        and top["sent"] == 2
        and top["received"] == 2
    )
    accounts = out["owner_accounts"]
    assert accounts[0]["doc_id"] == 1 and accounts[0]["phone"] == "+5511900000000"
    assert any(a.get("from_messages") == "+5511900000000" for a in accounts)
    assert out["apps"] == {"WhatsApp": 2}


def test_overview_partial_when_capped(fake, monkeypatch):
    monkeypatch.setenv("IPED_MCP_CHAT_MAX_ITEMS", "3")
    out = run(msg.chat_overview("e"))
    assert out["messages_scanned"] == 3
    assert "7" in out["partial"]


def test_overview_batches_properties(fake):
    run(msg.chat_overview("e"))
    assert any(c.endswith("/docs/batch") for c in fake.calls)
    assert not any(c.startswith("GET /sources/e/docs/") for c in fake.calls)


def test_conversation_matches_any_number_format(fake):
    for number in (
        "+55 (11) 99999-0000",
        "5511999990000@s.whatsapp.net",
        "11999990000",
        "Ana",
    ):
        out = run(msg.chat_conversation("e", number))
        assert out["total"] == 4, number
        assert out["sent"] == 2 and out["received"] == 2
        assert out["distribution"] == {"2023-01": 2, "2023-02": 2}
        assert out["sent_in_groups"] == 1


def test_conversation_window_by_kind(fake):
    out = run(
        msg.chat_conversation(
            "e",
            "5511999990000",
            granularity="day",
            start="2023-02-01",
            end="2023-02-04",
        )
    )
    assert out["distribution"]["2023-02-04"] == 1
    win = out["window"]
    assert win["total"] == 2 and win["by_kind"] == {"audio": 1, "document": 1}
    assert win["ids"] == [12, 13]


def test_conversation_ufed_without_direction_field(fake):
    out = run(msg.chat_conversation("e", "+55 21 98888-7777"))
    assert out["total"] == 2 and out["sent"] == 1 and out["received"] == 1


def test_conversation_group_by_id(fake):
    out = run(msg.chat_conversation("e", "120363000000@g.us"))
    assert out["total"] == 1 and out["conversations"][0]["group"] is True


def test_conversation_not_found(fake):
    out = run(msg.chat_conversation("e", "+1 555 0100 2000"))
    assert out["total"] == 0 and "note" in out


def test_search_body_transcription_and_document(fake):
    out = run(msg.chat_search("e", "pix"))
    assert out["total_hits"] == 2 and out["conversations"] == 2
    out = run(msg.chat_search("e", "dinheiro"))
    assert out["total_hits"] == 2
    row = out["top"][0]
    assert row["conversation"] == "+5511999990000"
    assert row["by_where"] == {"transcription": 1, "attachment_text": 1}
    ex = {e["doc_id"]: e for e in row["examples"]}
    assert ex[12]["attachment_doc_id"] == 50 and "dinheiro" in ex[12]["snippet"]
    assert ex[13]["attachment_doc_id"] == 51


def test_search_accent_insensitive(fake):
    out = run(msg.chat_search("e", "amanha"))
    assert out["total_hits"] == 1 and out["top"][0]["examples"][0]["where"] == "body"


def test_search_empty_term(fake):
    with pytest.raises(ValueError):
        run(msg.chat_search("e", "  "))


def test_export_writes_json_with_attachments(fake, tmp_path):
    out = run(msg.chat_export("e", "+55 11 99999-0000"))
    assert out["exported"] == 4 and not out["truncated"]
    path = Path(out["arquivo"])
    assert tmp_path in path.parents
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = {r["doc_id"]: r for r in data["messages"]}
    assert rows[10]["direction"] == "sent" and rows[10]["text"] == "oi ana"
    assert rows[12]["transcription"] == "o depósito do dinheiro sai sexta"
    assert rows[12]["attachments"][0]["doc_id"] == 50
    assert rows[13]["attachments"][0]["name"] == "contrato.pdf"
    import hashlib

    assert out["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()


def test_export_window_and_limit(fake):
    out = run(
        msg.chat_export(
            "e", "5511999990000", start="2023-01-01", end="2023-01-31", limit=1
        )
    )
    assert out["matching"] == 2 and out["exported"] == 1 and out["truncated"]
    out = run(msg.chat_export("e", "5511999990000", start="2024-01-01"))
    assert out["exported"] == 0


def test_photo_from_base64_and_thumb(fake, tmp_path):
    out = run(msg.chat_photo("e", "11 99999-0000"))
    assert out["contacts_found"] == [60]
    photo = out["photos"][0]
    assert (
        photo["origin"] == "thumbnailBase64"
        and Path(photo["arquivo"]).read_bytes() == b"\xff\xd8fotoana"
    )
    out = run(msg.chat_photo("e", "+5521988887777"))
    assert out["photos"][0]["origin"] == "thumb" and out["photos"][0]["doc_id"] == 61


def test_photo_none(fake):
    out = run(msg.chat_photo("e", "+1 555 0100 2000"))
    assert out["contacts_found"] == [] and "note" in out


def test_no_messages(monkeypatch, tmp_path):
    monkeypatch.setenv("IPED_MCP_EXPORT_DIR", str(tmp_path))
    f = FakeIped()
    f.add("e", 1, name="x.txt")
    ctx.use_registry(
        Registry({"e": WebApi("http://x", transport=f.transport(), backoff=0)})
    )
    try:
        out = run(msg.chat_overview("e"))
        assert out["total_messages"] == 0 and "note" in out
    finally:
        ctx.use_registry(None)
        msg._scan_cache.clear()


def test_register_tools_and_resource():
    from fastmcp import FastMCP

    mcp = FastMCP("t")
    msg.register(mcp)

    async def listing():
        tools = {t.name for t in await mcp.list_tools()}
        resources = {str(r.uri) for r in await mcp.list_resources()}
        return tools, resources

    tools, resources = run(listing())
    assert {
        "chat_overview",
        "chat_conversation",
        "chat_search",
        "chat_export",
        "chat_photo",
    } <= tools
    assert "iped://referencia/mensagens" in resources
    assert "Communication:From" in msg.reference()
