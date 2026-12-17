"""Erros da conversa com a Web API do IPED, já com a mensagem que o modelo e o perito vão ler."""

from __future__ import annotations


class WebApiError(RuntimeError):
    """Falha genérica ao falar com uma Web API do IPED."""


class ServerUnreachable(WebApiError):
    """O servidor não respondeu (fora do ar, porta errada, tempo esgotado)."""


class QueryRejected(WebApiError):
    """O IPED respondeu, mas recusou a consulta (HTTP 500 na busca: sintaxe Lucene)."""

    def __init__(self, query: str):
        self.query = query
        super().__init__(
            f"O IPED recusou a consulta {query!r}. Confira aspas, parênteses e nomes de campo; "
            "simplifique a busca e tente de novo."
        )


class ItemUnavailable(WebApiError):
    """O item pedido não existe ou não pôde ser lido."""

    def __init__(self, source: str, doc_id: int, status: int | None = None):
        self.source, self.doc_id, self.status = source, doc_id, status
        detail = f" (HTTP {status})" if status else ""
        super().__init__(f"O item {doc_id} da fonte {source!r} não está disponível{detail}.")


class UnknownSource(WebApiError):
    """``source_id`` que nenhum servidor conhece."""

    def __init__(self, source: str, known: list[str]):
        self.source, self.known = source, known
        hint = ", ".join(known) if known else "nenhuma (o IPED está rodando?)"
        super().__init__(f"Fonte {source!r} não existe. Fontes disponíveis: {hint}. Use list_sources.")


class DuplicateSource(WebApiError):
    """O mesmo id de fonte aparece em dois servidores."""
