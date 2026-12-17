"""Web API do IPED de mentira, para testar sem Java nem caso real.

Implementa as rotas do pacote ``iped.engine.webapi`` sobre dados em memória e entrega um
``httpx2.MockTransport``. A busca entende o suficiente para os testes:

- ``*:*`` devolve tudo;
- ``campo:valor`` (com ``\\:`` no nome do campo) compara com as propriedades (``*`` no fim = prefixo);
- palavras soltas procuram no nome e no texto, sem acento e sem caixa (``*`` no fim = prefixo);
- cláusulas unidas por espaço ou AND precisam casar todas; OR entre parênteses casa qualquer uma.
Consultas registradas em ``answers`` têm prioridade; as de ``reject`` respondem HTTP 500.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from urllib.parse import unquote

import httpx2 as httpx


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


@dataclass
class Item:
    props: dict[str, list[str]]
    text: str = ""
    content: bytes = b""
    thumb: bytes = b""


@dataclass
class FakeIped:
    sources: dict[str, dict[int, Item]] = field(default_factory=dict)
    paths: dict[str, str] = field(default_factory=dict)
    bookmarks: dict[str, dict[str, list[int]]] = field(default_factory=dict)
    answers: dict[str, list[int]] = field(default_factory=dict)
    reject: set[str] = field(default_factory=set)
    batch: bool = True
    calls: list[str] = field(default_factory=list)

    def add(self, source: str, doc_id: int, text: str = "", content: bytes = b"", thumb: bytes = b"", **props) -> None:
        clean = {k.replace("__", ":"): (v if isinstance(v, list) else [str(v)]) for k, v in props.items()}
        self.sources.setdefault(source, {})[doc_id] = Item(clean, text, content, thumb)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    # ---------------------------------------------------------------------------------------------- rotas
    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.raw_path.decode().split("?")[0]
        parts = [unquote(p) for p in path.strip("/").split("/")]
        self.calls.append(f"{request.method} {path}")
        m = request.method
        if parts == ["sources"] and m == "GET":
            return self._ok({"data": [{"id": s, "path": self.paths.get(s, f"/casos/{s}")} for s in self.sources]})
        if parts == ["search"] and m == "GET":
            return self._search(request.url.params.get("q", ""), request.url.params.get("sourceID", ""))
        if parts[:1] == ["sources"] and len(parts) >= 4 and parts[2] == "docs":
            return self._docs(request, parts[1], parts[3:])
        if parts[:1] == ["bookmarks"]:
            return self._bookmarks(request, parts[1:])
        return httpx.Response(404)

    @staticmethod
    def _ok(payload) -> httpx.Response:
        return httpx.Response(200, json=payload)

    def _search(self, q: str, source: str) -> httpx.Response:
        if q in self.reject or q.count("(") != q.count(")") or q.count('"') % 2:
            return httpx.Response(500)
        srcs = [source] if source else list(self.sources)
        data = []
        for s in srcs:
            if q in self.answers:
                ids = list(self.answers[q])
            else:
                ids = [i for i, it in self.sources.get(s, {}).items() if self._match(q, it)]
            data.append({"source": s, "ids": ids})
        return self._ok({"data": data})

    def _match(self, q: str, item: Item) -> bool:
        q = q.strip()
        if q in ("*:*", ""):
            return True
        q = re.sub(r"\s+AND\s+", " ", q)
        # grupos (a OR b) primeiro
        for group in re.findall(r"\(([^()]*)\)", q):
            options = [o.strip() for o in re.split(r"\s+OR\s+", group) if o.strip()]
            if not any(self._match(o, item) for o in options):
                return False
        q = re.sub(r"\([^()]*\)", " ", q)
        if " OR " in q:
            return any(self._match(o, item) for o in q.split(" OR "))
        for clause in re.findall(r'"[^"]*"|\S+', q):
            if not self._clause(clause, item):
                return False
        return True

    def _clause(self, clause: str, item: Item) -> bool:
        neg = clause.startswith("-")
        clause = clause.lstrip("-+")
        m = re.match(r"^((?:[\w-]|\\:)+):(.+)$", clause)
        if m:
            name = m.group(1).replace("\\:", ":")
            value = m.group(2).strip('"')
            values = item.props.get(name, [])
            hit = any(fold(v).startswith(fold(value[:-1])) if value.endswith("*") else fold(v) == fold(value) for v in values)
        else:
            word = fold(clause.strip('"'))
            hay = fold(" ".join(item.props.get("name", [])) + " " + item.text)
            hit = (re.search(r"\b" + re.escape(word[:-1]), hay) is not None) if word.endswith("*") else word in hay
        return hit != neg

    def _docs(self, request: httpx.Request, source: str, rest: list[str]) -> httpx.Response:
        items = self.sources.get(source)
        if items is None:
            return httpx.Response(500)
        if rest == ["batch"] and request.method == "POST":
            if not self.batch:
                return httpx.Response(404)
            ids = json.loads(request.content)
            return self._ok({"data": [self._props(source, i) for i in ids if i in items]})
        doc_id = int(rest[0])
        item = items.get(doc_id)
        if item is None:
            return httpx.Response(500)
        if len(rest) == 1:
            return self._ok(self._props(source, doc_id))
        kind = rest[1]
        if kind == "text":
            return httpx.Response(200, content=item.text.encode("utf-8"))
        if kind == "content":
            name = item.props.get("name", ["arquivo"])[0]
            return httpx.Response(200, content=item.content, headers={"Content-Disposition": f'attachment; filename="{name}"'})
        if kind == "thumb":
            return httpx.Response(200, content=item.thumb)
        return httpx.Response(404)

    def _props(self, source: str, doc_id: int) -> dict:
        item = self.sources[source][doc_id]
        marks = [b for b, groups in self.bookmarks.items() if doc_id in groups.get(source, [])]
        return {"source": source, "id": doc_id, "luceneId": doc_id, "properties": item.props, "bookmarks": marks, "selected": False}

    def _bookmarks(self, request: httpx.Request, rest: list[str]) -> httpx.Response:
        m = request.method
        if not rest and m == "GET":
            return self._ok({"data": list(self.bookmarks)})
        name = rest[0]
        if len(rest) == 1:
            if m == "GET":
                groups = self.bookmarks.get(name, {})
                return self._ok({"data": [{"source": s, "ids": ids} for s, ids in groups.items()]})
            if m == "POST":
                self.bookmarks.setdefault(name, {})
                return httpx.Response(200)
            if m == "DELETE":
                self.bookmarks.pop(name, None)
                return httpx.Response(200)
        if len(rest) == 2 and m == "PUT" and rest[1] in ("add", "remove"):
            groups = self.bookmarks.setdefault(name, {})
            for d in json.loads(request.content):
                ids = groups.setdefault(d["source"], [])
                if rest[1] == "add" and d["id"] not in ids:
                    ids.append(d["id"])
                if rest[1] == "remove" and d["id"] in ids:
                    ids.remove(d["id"])
            return httpx.Response(200)
        if len(rest) == 3 and rest[1] == "rename" and m == "PUT":
            self.bookmarks[rest[2]] = self.bookmarks.pop(name, {})
            return httpx.Response(200)
        return httpx.Response(404)
