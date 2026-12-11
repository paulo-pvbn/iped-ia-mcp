"""Utilitários compartilhados de montagem de queries Lucene."""

from __future__ import annotations

_SPECIAL_CHARS = set(' +-&&|!(){}[]^"~?:\\/')


def quote_value(value: str) -> str:
    """Aspa o valor se contiver caracteres especiais do Lucene."""
    if any(ch in _SPECIAL_CHARS for ch in value):
        return '"' + value.replace('"', '\\"') + '"'
    return value


_NS_FIELD = __import__("re").compile(r"(?<![\\\w])([A-Za-z_][\w-]*):(?=[A-Za-z_][\w.-]*:)")


def escape_field_colons(query: str) -> str:
    """Escapa o ':' dentro do nome de campo (audio:transcription:x -> audio\\:transcription:x).

    O IPED responde HTTP 500 a nomes como `audio:transcription` sem escape. Trechos entre aspas ficam como estão.
    """
    parts = query.split('"')
    for i in range(0, len(parts), 2):  # índices pares estão fora de aspas
        prev = None
        while prev != parts[i]:
            prev = parts[i]
            parts[i] = _NS_FIELD.sub(lambda m: m.group(1) + "\\:", parts[i])
    return '"'.join(parts)
