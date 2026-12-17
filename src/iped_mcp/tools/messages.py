"""Ferramentas de mensageiros: triagem, conversa com um número, busca, exportação e foto de perfil.

Usa os campos comuns que o parser de WhatsApp do IPED e o leitor de UFED preenchem
(``Communication:*``, ``Message-Body``, ``Conversation:*``), o que cobre as duas origens.

A VALIDAR (no caso fictício, antes do release; nada abaixo foi conferido num caso real):
- Valores de ``Communication:Direction``: o código do IPED grava "Outgoing"/"Incoming"
  (ConversationConstants); não sabemos se a Web API devolve traduzido. Sem direção, usamos
  ``ufed:fromOwner=true`` como "enviada".
- Formato de ``Communication:From``/``To`` vindo da Web API: no WhatsApp do IPED é
  "Nome (+5561999990000)" e há subcampos ``:id`` (JID ``...@s.whatsapp.net``, ``@g.us`` em grupo,
  ``@lid`` sem telefone) e ``:phoneNumber``; no UFED antigo é "Nome(identificador)". Comparamos
  só os dígitos do telefone (sufixo de pelo menos 8 dígitos, para tolerar falta do DDI).
- Data da mensagem: ``Communication:Date`` (com ``created`` e ``ufed:TimeStamp`` de reserva),
  supondo texto ISO 8601. Fuso: usamos o que vier; não convertemos.
- Tipos de mensagem procurados: ``message/x-whatsapp-message``, ``message/x-whatsapp-attachment``,
  ``application/x-ufed-instantmessage`` e ``message/x-chat-message``. Outros apps lidos por
  parsers próprios do IPED podem usar tipos que não estão aqui.
- Qual app no UFED: lemos ``ufed:Source`` (ex. "WhatsApp"); no parser do IPED, ``accountType``.
- Anexos: ``linkedItems`` guarda uma consulta Lucene (``sha-256:<hash>``, ``hash:<hash>`` ou
  ``name:"..." AND ...``); a transcrição fica em ``audio:transcription`` do item de áudio. O tipo do
  anexo vem de ``mediaMime`` ou do marcador "! AUDIO_MESSAGE" etc. que o IPED põe no corpo.
- Foto de perfil: o IPED grava o avatar em ``thumbnailBase64`` nos itens de conta e contato do
  WhatsApp; não sabemos se a Web API expõe esse campo nem se a rota ``thumb`` devolve o avatar.
  Tentamos os dois.
- Itens de conta do dono: ``application/x-whatsapp-account`` e ``application/x-ufed-useraccount``
  (campos ``userAccount``, ``phoneNumber``, ``userName``), mais ``Conversation:Account`` dos chats.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from pydantic import Field

from iped_mcp.textmatch import plain, snippet, terms_of
from iped_mcp.tools import context as ctx
from iped_mcp.webapi import ItemUnavailable, WebApiError, safe_filename

MESSAGE_TYPES = (
    "message/x-whatsapp-message",
    "message/x-whatsapp-attachment",
    "application/x-ufed-instantmessage",
    "message/x-chat-message",
)
CALL_TYPES = ("call/x-whatsapp-call", "application/x-ufed-call")
ACCOUNT_TYPES = ("application/x-whatsapp-account", "application/x-ufed-useraccount")
CONTACT_TYPES = (
    "contact/x-whatsapp-contact",
    "application/x-ufed-contact",
    *ACCOUNT_TYPES,
)
OUTGOING = {"outgoing", "sent", "enviada", "saida", "saída"}
INCOMING = {"incoming", "received", "recebida", "entrada"}
BATCH = 500
TYPE_MARK = (
    "! "  # o parser de WhatsApp do IPED põe "! AUDIO_MESSAGE" etc. quando não há texto
)
KIND_BY_MARK = {
    "AUDIO": "audio", "IMAGE": "image", "VIDEO": "video", "GIF": "video", "STICKER": "image", "DOC": "document",
    "CONTACT": "contact", "LOCATION": "location", "SHARE_LOCATION": "location", "CALL": "call",
}  # fmt: skip
KINDS = (
    "text",
    "audio",
    "image",
    "video",
    "document",
    "contact",
    "location",
    "call",
    "system",
    "other",
)


def _scan_query() -> str:
    return " OR ".join(f'contentType:"{t}"' for t in MESSAGE_TYPES)


# ------------------------------------------------------------------------------------------------- números
_JID = re.compile(r"([\w.+-]+)@([\w.-]+)")
_PHONEISH = re.compile(r"\+?\d[\d\s().-]{6,}\d")


def digits(text: str | None) -> str:
    return re.sub(r"\D", "", text or "")


def phone_keys(text: str | None) -> set[str]:
    """Telefones (só dígitos, 8 ou mais) que aparecem num texto de participante. JID de grupo/lid fica de fora."""
    if not text:
        return set()
    found: set[str] = set()
    rest = text
    for local, domain in _JID.findall(text):
        if domain.lower() in ("s.whatsapp.net", "c.us"):
            d = digits(local)
            if len(d) >= 8:
                found.add(d)
        rest = rest.replace(f"{local}@{domain}", " ")
    for m in _PHONEISH.findall(rest):
        d = digits(m)
        if len(d) >= 8:
            found.add(d)
    return found


def id_keys(text: str | None) -> set[str]:
    """Identificadores não telefônicos (JID de grupo, @lid, usuário) em minúsculas."""
    return {f"{a}@{b}".lower() for a, b in _JID.findall(text or "")}


def same_phone(a: str, b: str) -> bool:
    """Mesmo telefone: iguais, ou um termina com o outro e o menor tem pelo menos 8 dígitos (DDI/DDD ausente)."""
    if not a or not b:
        return False
    short, long_ = sorted((a, b), key=len)
    return len(short) >= 8 and long_.endswith(short)


@dataclass
class Party:
    label: str = ""
    phones: set[str] = field(default_factory=set)
    ids: set[str] = field(default_factory=set)

    def key(self) -> str:
        if self.phones:
            return "+" + max(self.phones, key=len)
        if self.ids:
            return min(self.ids)
        return self.label.strip().lower()

    def matches(self, wanted: str) -> bool:
        want_digits = digits(wanted)
        if "@" in wanted and wanted.lower() in self.ids:
            return True
        if len(want_digits) >= 8 and any(
            same_phone(want_digits, p) for p in self.phones
        ):
            return True
        if not want_digits or len(want_digits) < 8:
            w = plain(wanted).strip()
            return bool(w) and w in plain(self.label)
        return False


def party(props: dict[str, list[str]], prefix: str) -> Party:
    labels = props.get(prefix) or []
    sub = [
        *(props.get(prefix + ":id") or []),
        *(props.get(prefix + ":phoneNumber") or []),
    ]
    p = Party(label=labels[0] if labels else (sub[0] if sub else ""))
    for text in (*labels, *sub):
        p.phones |= phone_keys(text)
        p.ids |= {
            i for i in id_keys(text) if not i.endswith(("@s.whatsapp.net", "@c.us"))
        }
    return p


# ------------------------------------------------------------------------------------------------- datas
def parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y"):
            try:
                dt = datetime.strptime(value.strip(), fmt).replace(tzinfo=UTC)
                break
            except ValueError:
                continue
        else:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def window_bound(value: str | None, end: bool = False) -> datetime | None:
    """``start``/``end`` do usuário. Data sem hora em ``end`` vale até o fim do dia."""
    if not value:
        return None
    dt = parse_date(value)
    if dt is None:
        raise ValueError(
            f"Data inválida: {value!r}. Use AAAA-MM-DD ou AAAA-MM-DDTHH:MM:SS."
        )
    if end and len(value.strip()) <= 10:
        dt = dt + timedelta(days=1) - timedelta(microseconds=1)
    return dt


def bucket(dt: datetime, granularity: str) -> str:
    if granularity == "day":
        return dt.strftime("%Y-%m-%d")
    if granularity == "week":
        y, w, _ = dt.isocalendar()
        return f"{y}-W{w:02d}"
    return dt.strftime("%Y-%m")


# ------------------------------------------------------------------------------------------------ mensagens
@dataclass(eq=False)
class Msg:
    doc_id: int
    date: datetime | None
    date_raw: str | None
    direction: str | None  # "sent", "received" ou None
    sender: Party
    receiver: Party
    group: bool
    body: str
    kind: str
    content_type: str
    linked: list[str]
    app: str | None
    transcription: str | None

    @property
    def counterpart(self) -> Party:
        """Com quem é a conversa: o grupo, ou o outro lado (destinatário se enviada, remetente se recebida)."""
        if self.group or self.direction == "sent":
            return self.receiver
        if self.direction == "received":
            return self.sender
        return self.receiver if self.receiver.label else self.sender

    def brief(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "doc_id": self.doc_id,
            "date": self.date_raw,
            "direction": self.direction,
            "kind": self.kind,
        }
        if self.sender.label:
            out["from"] = self.sender.label
        if self.body:
            out["text"] = self.body[:300] + ("…" if len(self.body) > 300 else "")
        return {k: v for k, v in out.items() if v not in (None, "")}


def _first(props: dict[str, list[str]], *names: str) -> str | None:
    for n in names:
        v = ctx.first(props, n)
        if v not in (None, ""):
            return v
    return None


def _direction(props: dict[str, list[str]]) -> str | None:
    raw = plain(_first(props, "Communication:Direction") or "").strip()
    if raw in OUTGOING:
        return "sent"
    if raw in INCOMING:
        return "received"
    owner = (_first(props, "ufed:fromOwner") or "").lower()
    if owner == "true":
        return "sent"
    if owner == "false":
        return "received"
    return None


def _kind(props: dict[str, list[str]], ctype: str, marks: list[str]) -> str:
    if ctype in CALL_TYPES:
        return "call"
    if (_first(props, "Communication:isSystemMessage") or "").lower() == "true":
        return "system"
    mime = (_first(props, "mediaMime") or "").lower()
    if mime:
        top = mime.split("/")[0]
        if top in ("audio", "image", "video"):
            return top
        return "document"
    for mark in marks:
        name = mark.upper().replace("VIEW_ONCE_", "")
        for prefix, kind in KIND_BY_MARK.items():
            if name.startswith(prefix):
                return kind
        return "other"
    if props.get("linkedItems"):
        return "document"
    return "text"


def to_msg(doc_id: int, props: dict[str, list[str]]) -> Msg:
    ctype = (_first(props, "contentType") or "").lower()
    bodies = props.get("Message-Body") or []
    marks = [b[len(TYPE_MARK) :].strip() for b in bodies if b.startswith(TYPE_MARK)]
    text = "\n".join(b for b in bodies if b and not b.startswith(TYPE_MARK))
    date_raw = _first(props, "Communication:Date", "ufed:TimeStamp", "created")
    group = (_first(props, "Communication:isGroupMessage") or "").lower() == "true"
    return Msg(
        doc_id=doc_id,
        date=parse_date(date_raw),
        date_raw=date_raw,
        direction=_direction(props),
        sender=party(props, "Communication:From"),
        receiver=party(props, "Communication:To"),
        group=group,
        body=text,
        kind=_kind(props, ctype, marks),
        content_type=ctype,
        linked=list(props.get("linkedItems") or []),
        app=_first(props, "ufed:Source", "accountType"),
        transcription=_first(props, "audio:transcription"),
    )


@dataclass
class Scan:
    messages: list[Msg]
    found: int
    partial: bool


_scan_cache: dict[tuple[int, str, int], tuple[float, object, Scan]] = {}


async def fetch_props(
    source_id: str, ids: list[int]
) -> dict[int, dict[str, list[str]]]:
    """Propriedades em lotes de ~500 (rota ``docs/batch`` ou paralelo, conforme o IPED)."""
    client = await ctx.api(source_id)
    chunks = [ids[i : i + BATCH] for i in range(0, len(ids), BATCH)]
    results = await ctx.gather_limited(
        (client.items(source_id, c) for c in chunks), limit=4
    )
    out: dict[int, dict[str, list[str]]] = {}
    for res in results:
        if isinstance(res, BaseException):
            raise res
        out.update({i: d["properties"] for i, d in res.items()})
    return out


async def scan(source_id: str) -> Scan:
    """Todas as mensagens da fonte (até IPED_MCP_CHAT_MAX_ITEMS), já normalizadas. Cache curto por fonte."""
    cap = ctx.env_int("IPED_MCP_CHAT_MAX_ITEMS", 20000)
    ttl = ctx.env_int("IPED_MCP_CHAT_CACHE_S", 300, minimum=0)
    reg = ctx.registry()
    key = (id(reg), source_id, cap)
    hit = _scan_cache.get(key)
    if hit and hit[1] is reg and time.monotonic() - hit[0] < ttl:
        return hit[2]
    client = await ctx.api(source_id)
    ids = await client.search(_scan_query(), source_id)
    partial = len(ids) > cap
    wanted = ids[:cap]
    props = await fetch_props(source_id, wanted)
    msgs = [to_msg(i, props[i]) for i in wanted if i in props]
    msgs.sort(
        key=lambda m: (
            m.date is None,
            m.date or datetime.min.replace(tzinfo=UTC),
            m.doc_id,
        )
    )
    result = Scan(msgs, len(ids), partial)
    _scan_cache.clear()  # guarda só a última fonte: evita crescer sem limite
    _scan_cache[key] = (time.monotonic(), reg, result)
    return result


def _meta(source_id: str, sc: Scan) -> dict[str, Any]:
    out: dict[str, Any] = {"source_id": source_id, "messages_scanned": len(sc.messages)}
    if sc.partial:
        out["partial"] = (
            f"Só as primeiras {len(sc.messages)} de {sc.found} mensagens foram analisadas "
            "(limite IPED_MCP_CHAT_MAX_ITEMS). Contagens e períodos podem estar incompletos."
        )
    return out


def _period(msgs: list[Msg]) -> dict[str, str] | None:
    dated = [m for m in msgs if m.date]
    if not dated:
        return None
    return {"first": dated[0].date_raw or "", "last": dated[-1].date_raw or ""}


def _conversations(msgs: list[Msg]) -> dict[str, list[Msg]]:
    groups: dict[str, list[Msg]] = defaultdict(list)
    for m in msgs:
        groups[m.counterpart.key() or "(desconhecido)"].append(m)
    return groups


def _conv_summary(key: str, msgs: list[Msg]) -> dict[str, Any]:
    labels = Counter(m.counterpart.label for m in msgs if m.counterpart.label)
    out: dict[str, Any] = {
        "conversation": key,
        "label": labels.most_common(1)[0][0] if labels else key,
        "messages": len(msgs),
        "sent": sum(m.direction == "sent" for m in msgs),
        "received": sum(m.direction == "received" for m in msgs),
        "group": any(m.group for m in msgs),
    }
    period = _period(msgs)
    if period:
        out.update(period)
    return out


def _matching(msgs: list[Msg], number: str) -> list[Msg]:
    return [m for m in msgs if m.counterpart.matches(number)]


# ------------------------------------------------------------------------------------------------ ferramentas
async def owner_accounts(source_id: str, msgs: list[Msg]) -> list[dict[str, Any]]:
    """Contas do dono: itens de conta do app e, de reserva, o remetente mais comum das mensagens enviadas."""
    client = await ctx.api(source_id)
    out: list[dict[str, Any]] = []
    try:
        ids = await client.search(
            " OR ".join(f'contentType:"{t}"' for t in ACCOUNT_TYPES), source_id
        )
        props = await fetch_props(source_id, ids[:50])
    except WebApiError:
        props = {}
    for i, p in props.items():
        acc = {k: v for k, v in {
            "doc_id": i,
            "name": _first(p, "userName", "name"),
            "phone": _first(p, "phoneNumber"),
            "account": _first(p, "userAccount"),
            "app": _first(p, "accountType", "ufed:Source", "contentType"),
        }.items() if v not in (None, "")}  # fmt: skip
        out.append(acc)
    senders = Counter(
        m.sender.key() for m in msgs if m.direction == "sent" and m.sender.key()
    )
    labels = {m.sender.key(): m.sender.label for m in msgs if m.direction == "sent"}
    for key, n in senders.most_common(3):
        out.append(
            {"from_messages": key, "label": labels.get(key, key), "sent_messages": n}
        )
    return out


async def chat_overview(source_id: str, top: int = 10) -> dict[str, Any]:
    sc = await scan(source_id)
    msgs = sc.messages
    out = _meta(source_id, sc)
    out["owner_accounts"] = await owner_accounts(source_id, msgs)
    out["total_messages"] = len(msgs)
    period = _period(msgs)
    if period:
        out["period"] = period
    out["per_month"] = dict(
        sorted(Counter(bucket(m.date, "month") for m in msgs if m.date).items())
    )
    undated = sum(m.date is None for m in msgs)
    if undated:
        out["undated"] = undated
    apps = Counter(m.app for m in msgs if m.app)
    if apps:
        out["apps"] = dict(apps.most_common())
    convs = _conversations(msgs)
    out["conversations"] = len(convs)
    ranked = sorted(convs.items(), key=lambda kv: -len(kv[1]))[: max(1, top)]
    out["top"] = [_conv_summary(k, v) for k, v in ranked]
    if not msgs:
        out["note"] = (
            "Nenhuma mensagem de mensageiro encontrada nesta fonte (WhatsApp do IPED ou UFED)."
        )
    return out


async def chat_conversation(
    source_id: str,
    number: str,
    granularity: Literal["day", "week", "month"] = "month",
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    lo, hi = window_bound(start), window_bound(end, end=True)
    sc = await scan(source_id)
    msgs = _matching(sc.messages, number)
    out = _meta(source_id, sc)
    out["number"] = number
    if not msgs:
        out["total"] = 0
        out["note"] = (
            "Nenhuma conversa com esse número/nome. Confira o formato (só dígitos já basta) ou use chat_overview."
        )
        return out
    keys = Counter(m.counterpart.key() for m in msgs)
    out["conversations"] = [
        _conv_summary(k, [m for m in msgs if m.counterpart.key() == k])
        for k, _ in keys.most_common()
    ]
    out["total"] = len(msgs)
    out["sent"] = sum(m.direction == "sent" for m in msgs)
    out["received"] = sum(m.direction == "received" for m in msgs)
    period = _period(msgs)
    if period:
        out["period"] = period
    out["granularity"] = granularity
    out["distribution"] = dict(
        sorted(Counter(bucket(m.date, granularity) for m in msgs if m.date).items())
    )
    mine = {m.doc_id for m in msgs}
    in_groups = [
        m
        for m in sc.messages
        if m.group and m.doc_id not in mine and m.sender.matches(number)
    ]
    if in_groups:
        out["sent_in_groups"] = len(in_groups)
    if lo or hi:
        win = [
            m
            for m in msgs
            if m.date and (lo is None or m.date >= lo) and (hi is None or m.date <= hi)
        ]
        out["window"] = {
            "start": start,
            "end": end,
            "total": len(win),
            "sent": sum(m.direction == "sent" for m in win),
            "received": sum(m.direction == "received" for m in win),
            "by_kind": {k: n for k, n in Counter(m.kind for m in win).most_common()},
            "ids": [m.doc_id for m in win[:200]],
            "truncated": len(win) > 200,
        }
    return out


@dataclass
class Hit:
    msg: Msg
    where: str  # body, transcription ou attachment_text
    snippet: str
    attachment: int | None = None

    def row(self) -> dict[str, Any]:
        out = {**self.msg.brief(), "where": self.where, "snippet": self.snippet}
        out.pop("text", None)
        if self.attachment is not None:
            out["attachment_doc_id"] = self.attachment
        return out


def _hash_keys(query: str) -> set[str]:
    """Hashes citados numa consulta de ``linkedItems`` (``sha-256:x``, ``hash:x``, ``md5:x``)."""
    return {
        h.lower()
        for h in re.findall(
            r"(?:sha-?256|sha-?1|md5|hash|edonkey)\\?:\(?\"?([0-9a-fA-F]{16,})", query
        )
    }


async def chat_search(
    source_id: str, term: str, top: int = 10, per_chat: int = 3
) -> dict[str, Any]:
    patterns = terms_of(term)
    if not patterns:
        raise ValueError("Termo vazio: informe palavras ou uma frase.")
    sc = await scan(source_id)
    hits: dict[
        int, Hit
    ] = {}  # doc_id da mensagem -> acerto (corpo tem prioridade sobre anexo)
    for m in sc.messages:
        for where, text in (("body", m.body), ("transcription", m.transcription or "")):
            snip = snippet(text, patterns, 80)
            if snip:
                hits.setdefault(m.doc_id, Hit(m, where, snip))
                break
    # anexos (áudio transcrito, documentos): busca no índice e liga ao item de mensagem pelo linkedItems
    client = await ctx.api(source_id)
    by_hash: dict[str, list[Msg]] = defaultdict(list)
    with_links = [m for m in sc.messages if m.linked]
    for m in with_links:
        for q in m.linked:
            for h in _hash_keys(q):
                by_hash[h].append(m)
    attachment_note = None
    if with_links:
        try:
            found = await client.search(term, source_id)
        except WebApiError as exc:
            found, attachment_note = [], f"Busca nos anexos falhou: {exc}"
        msg_ids = {m.doc_id for m in sc.messages}
        others = [i for i in found if i not in msg_ids][:2000]
        props = await fetch_props(source_id, others) if others else {}
        for i, p in props.items():
            owners: list[Msg] = []
            for name in ("sha-256", "hash", "md5", "sha-1"):
                for h in p.get(name) or []:
                    owners += by_hash.get(h.lower(), [])
            if not owners:
                fname = _first(p, "name")
                owners = [
                    m for m in with_links if fname and any(fname in q for q in m.linked)
                ]
            if not owners:
                continue
            trans = _first(p, "audio:transcription")
            where = "transcription" if trans else "attachment_text"
            snip = snippet(trans or "", patterns, 80)
            if not snip:
                text, _ = await ctx.read_text(source_id, i)
                snip = snippet(text, patterns, 80)
            for m in owners:
                hits.setdefault(m.doc_id, Hit(m, where, snip, i))
    grouped: dict[str, list[Hit]] = defaultdict(list)
    for h in hits.values():
        grouped[h.msg.counterpart.key() or "(desconhecido)"].append(h)
    ranked = sorted(grouped.items(), key=lambda kv: -len(kv[1]))
    out = _meta(source_id, sc)
    out.update({"term": term, "total_hits": len(hits), "conversations": len(grouped)})
    rows = []
    for key, items in ranked[: max(1, top)]:
        items.sort(key=lambda h: (h.msg.date is None, h.msg.date_raw or ""))
        labels = Counter(
            h.msg.counterpart.label for h in items if h.msg.counterpart.label
        )
        rows.append({
            "conversation": key,
            "label": labels.most_common(1)[0][0] if labels else key,
            "hits": len(items),
            "by_where": dict(Counter(h.where for h in items)),
            "examples": [h.row() for h in items[: max(0, per_chat)]],
        })  # fmt: skip
    out["top"] = rows
    if attachment_note:
        out["warning"] = attachment_note
    out["note"] = (
        "Snippets are previews: open the message or attachment with item_text before citing it."
    )
    return out


async def _attachment(source_id: str, query: str) -> dict[str, Any] | None:
    client = await ctx.api(source_id)
    try:
        ids = await client.search(query, source_id)
    except WebApiError:
        return None
    if not ids:
        return None
    props = (await fetch_props(source_id, ids[:1])).get(ids[0])
    if props is None:
        return {"doc_id": ids[0]}
    out = {k: v for k, v in {
        "doc_id": ids[0],
        "name": _first(props, "name"),
        "contentType": _first(props, "contentType"),
        "transcription": _first(props, "audio:transcription"),
    }.items() if v not in (None, "")}  # fmt: skip
    return out


async def chat_export(
    source_id: str,
    number: str,
    start: str | None = None,
    end: str | None = None,
    limit: int = 5000,
) -> dict[str, Any]:
    lo, hi = window_bound(start), window_bound(end, end=True)
    sc = await scan(source_id)
    msgs = [
        m
        for m in _matching(sc.messages, number)
        if (lo is None and hi is None)
        or (m.date and (lo is None or m.date >= lo) and (hi is None or m.date <= hi))
    ]
    out = _meta(source_id, sc)
    out["number"] = number
    if not msgs:
        out["exported"] = 0
        out["note"] = "Nenhuma mensagem dessa conversa no período pedido."
        return out
    limit = max(1, limit)
    chosen = msgs[:limit]
    queries = list(dict.fromkeys(q for m in chosen for q in m.linked))
    resolved = await ctx.gather_limited(
        (_attachment(source_id, q) for q in queries), limit=8
    )
    att = {q: r for q, r in zip(queries, resolved) if isinstance(r, dict)}
    rows = []
    for m in chosen:
        row: dict[str, Any] = {
            "doc_id": m.doc_id,
            "date": m.date_raw,
            "direction": m.direction,
            "from": m.sender.label or None,
            "to": m.receiver.label or None,
            "kind": m.kind,
            "text": m.body or None,
        }
        attachments = [att[q] for q in m.linked if q in att]
        trans = m.transcription or next(
            (a.get("transcription") for a in attachments if a.get("transcription")),
            None,
        )
        if trans:
            row["transcription"] = trans
        if attachments:
            row["attachments"] = attachments
        elif m.linked:
            row["attachments_not_found"] = m.linked
        rows.append({k: v for k, v in row.items() if v is not None})
    counterpart = Counter(m.counterpart.key() for m in chosen).most_common(1)[0][0]
    payload = {
        "source_id": source_id,
        "conversation": counterpart,
        "query_number": number,
        "start": start,
        "end": end,
        "exported_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "partial_scan": sc.partial,
        "messages": rows,
    }
    folder = ctx.export_dir(source_id, "conversas")
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    target = folder / safe_filename(
        f"conversa_{digits(counterpart) or counterpart}_{stamp}.json"
    )
    data = json.dumps(payload, ensure_ascii=False, indent=1).encode("utf-8")
    target.write_bytes(data)
    out.update({
        "conversation": counterpart,
        "exported": len(rows),
        "matching": len(msgs),
        "truncated": len(msgs) > limit,
        "arquivo": str(target),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    })  # fmt: skip
    return out


async def chat_photo(source_id: str, number: str) -> dict[str, Any]:
    client = await ctx.api(source_id)
    query = " OR ".join(f'contentType:"{t}"' for t in CONTACT_TYPES)
    ids = await client.search(query, source_id)
    cap = ctx.env_int("IPED_MCP_CHAT_MAX_ITEMS", 20000)
    props = await fetch_props(source_id, ids[:cap])
    wanted = digits(number)
    matches = []
    for i, p in props.items():
        texts = [
            *(p.get("phoneNumber") or []),
            *(p.get("userAccount") or []),
            *(p.get("name") or []),
            *(p.get("userName") or []),
        ]
        phones = set().union(*(phone_keys(t) for t in texts)) if texts else set()
        if len(wanted) >= 8 and any(same_phone(wanted, ph) for ph in phones):
            matches.append(i)
    out: dict[str, Any] = {
        "source_id": source_id,
        "number": number,
        "contacts_found": matches,
    }
    if not matches:
        out["note"] = "Nenhum contato ou conta com esse número nesta fonte."
        return out
    folder = ctx.export_dir(source_id, "fotos")
    saved, missing = [], []
    for i in matches:
        p = props[i]
        b64 = _first(p, "thumbnailBase64")
        if b64:
            try:
                data = base64.b64decode(b64, validate=False)
            except (binascii.Error, ValueError):
                data = b""
            if data:
                target = folder / safe_filename(f"{i}_foto_{wanted}.jpg")
                target.write_bytes(data)
                saved.append(
                    {
                        "doc_id": i,
                        "origin": "thumbnailBase64",
                        "arquivo": str(target),
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                    }
                )
                continue
        try:
            res = await client.save_content(source_id, i, folder, "thumb")
            saved.append({"doc_id": i, "origin": "thumb", **res})
        except ItemUnavailable:
            missing.append(i)
    out["photos"] = saved
    if missing:
        out["without_photo"] = missing
    if not saved:
        out["note"] = "O contato existe, mas o caso não tem foto de perfil para ele."
    return out


REFERENCE = """# Mensageiros no IPED: campos e consultas

Tipos (contentType):
- WhatsApp (parser do IPED): message/x-whatsapp-message, message/x-whatsapp-attachment (mensagem com anexo),
  application/x-whatsapp-chat (conversa), application/x-whatsapp-account (conta do dono),
  contact/x-whatsapp-contact, call/x-whatsapp-call.
- UFED: application/x-ufed-instantmessage, application/x-ufed-chat, application/x-ufed-useraccount,
  application/x-ufed-contact, application/x-ufed-call, application/x-ufed-sms. App em ufed:Source.

Campos da mensagem:
- Communication:From / Communication:To (com subcampos :id, :name, :phoneNumber, :username)
- Communication:Direction (Outgoing / Incoming), Communication:Date, Communication:isGroupMessage,
  Communication:isSystemMessage, Communication:isEdited
- Message-Body (texto; "! AUDIO_MESSAGE" etc. quando só há mídia), mediaName, mediaMime, mediaSize
- linkedItems: consulta que acha o arquivo anexado (ex. sha-256:<hash>); áudio transcrito em audio:transcription
- parentId: id do item da conversa

Campos da conversa: Conversation:id, Conversation:Name, Conversation:Type (OneOnOne, Group, Broadcast),
Conversation:Account, Conversation:Participants, Conversation:Admins, Conversation:MessagesCount.
Conta/contato: userName, phoneNumber, userAccount, accountType, thumbnailBase64 (avatar).

Consultas úteis (escape o ":" do nome do campo):
- contentType:"message/x-whatsapp-message" AND Communication\\:Direction:Outgoing
- Communication\\:From\\:phoneNumber:"+5561999990000"
- audio\\:transcription:pix
- Conversation\\:Type:Group

Os valores exatos variam com a versão do IPED e a origem (parser próprio ou UFED): confira com item_info.
"""


def reference() -> str:
    return REFERENCE


SourceId = Annotated[str, Field(description="Exact source_id from list_sources")]
Number = Annotated[
    str,
    Field(
        description="Phone (any format, digits are compared), JID, group id or contact name"
    ),
]
Start = Annotated[
    str | None, Field(description="Window start, YYYY-MM-DD or ISO datetime")
]
End = Annotated[
    str | None, Field(description="Window end (inclusive), YYYY-MM-DD or ISO datetime")
]


def register(mcp) -> None:
    ro = {"readOnlyHint": True, "openWorldHint": False}
    writes = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}

    mcp.resource(
        "iped://referencia/mensagens",
        name="referencia_mensagens",
        description="Messenger fields and useful queries (WhatsApp and UFED) in IPED.",
        mime_type="text/markdown",
    )(reference)

    @mcp.tool(
        name="chat_overview",
        description="Messenger triage (WhatsApp/UFED): owner accounts, total messages, period, per-month series and top conversations.",
        annotations=ro,
    )
    async def _overview(
        source_id: SourceId,
        top: Annotated[
            int, Field(ge=1, le=100, description="Conversations listed")
        ] = 10,
    ) -> dict[str, Any]:
        return await chat_overview(source_id, top)

    @mcp.tool(
        name="chat_conversation",
        description="One conversation with a number: volume, period, sent vs received, distribution by day/week/month. With start/end, the window split by kind.",
        annotations=ro,
    )
    async def _conversation(
        source_id: SourceId,
        number: Number,
        granularity: Literal["day", "week", "month"] = "month",
        start: Start = None,
        end: End = None,
    ) -> dict[str, Any]:
        return await chat_conversation(source_id, number, granularity, start, end)

    @mcp.tool(
        name="chat_search",
        description="Find a term in message bodies, audio transcriptions and attached documents; results grouped by conversation.",
        annotations=ro,
    )
    async def _search(
        source_id: SourceId,
        term: Annotated[
            str,
            Field(
                description='Words or "phrase"; accents and case ignored, * for prefix'
            ),
        ],
        top: Annotated[
            int, Field(ge=1, le=100, description="Conversations listed")
        ] = 10,
        per_chat: Annotated[
            int, Field(ge=0, le=20, description="Example hits per conversation")
        ] = 3,
    ) -> dict[str, Any]:
        return await chat_search(source_id, term, top, per_chat)

    @mcp.tool(
        name="chat_export",
        description="Save one conversation as JSON (date, direction, author, text, transcription, attachment) to the export folder; returns path and SHA-256.",
        annotations=writes,
    )
    async def _export(
        source_id: SourceId,
        number: Number,
        start: Start = None,
        end: End = None,
        limit: Annotated[
            int, Field(ge=1, le=100000, description="Max messages written")
        ] = 5000,
    ) -> dict[str, Any]:
        return await chat_export(source_id, number, start, end, limit)

    @mcp.tool(
        name="chat_photo",
        description="Save the profile photo of a number (contact or account avatar), if the case has one.",
        annotations=writes,
    )
    async def _photo(source_id: SourceId, number: Number) -> dict[str, Any]:
        return await chat_photo(source_id, number)


__all__ = [
    "chat_conversation", "chat_export", "chat_overview", "chat_photo", "chat_search", "phone_keys", "reference",
    "register", "same_phone", "scan", "to_msg",
]  # fmt: skip
