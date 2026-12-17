"""Transforma termos escolhidos pelo modelo em consultas Lucene tolerantes (sem acento, com radical)."""

from __future__ import annotations

import re

from iped_mcp.textmatch import plain

MIN_STEM = 6  # palavras menores ficam inteiras: radical curto demais traz ruído
_ENDINGS = ("oes", "aes", "ais", "eis", "os", "as", "es", "o", "a", "e", "s")


def stem(word: str) -> str:
    """Radical simples para português: tira a terminação de flexão mais comum e põe ``*``."""
    if len(word) < MIN_STEM or not word.isalpha():
        return word
    for end in _ENDINGS:
        if word.endswith(end) and len(word) - len(end) >= MIN_STEM - 1:
            return word[: -len(end)] + "*"
    return word


def term_query(term: str, expand: bool = True) -> str:
    """Consulta para um termo.

    - frase (com espaço ou entre aspas) → ``"frase sem acento"``;
    - curinga do usuário (``*``/``?``) é respeitado;
    - palavra longa ganha radical quando ``expand``.
    """
    raw = term.strip()
    if not raw:
        return ""
    quoted = raw.startswith('"') and raw.endswith('"') and len(raw) > 1
    words = plain(raw.strip('"')).split()
    words = [re.sub(r"[^\w*?-]", "", w) for w in words]
    words = [w for w in words if w]
    if not words:
        return ""
    if quoted or len(words) > 1:
        return '"' + " ".join(words) + '"'
    word = words[0]
    if "*" in word or "?" in word or not expand:
        return word
    return stem(word)
