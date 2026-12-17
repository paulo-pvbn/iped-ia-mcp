"""Trechos de texto em volta das palavras de uma consulta Lucene, sem depender de acentos ou caixa."""

from __future__ import annotations

import re
import unicodedata

_OPERATORS = {"and", "or", "not", "to"}
_TOKEN = re.compile(r'"([^"]*)"|(\S+)')


def plain(text: str) -> str:
    """Minúsculas sem acento, com o MESMO comprimento do original (posições continuam valendo)."""
    out = []
    for ch in text:
        kept = "".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c)).lower()
        out.append(kept[:1] or " ")
    return "".join(out)


def terms_of(query: str) -> list[re.Pattern[str]]:
    """Padrões de busca tirados da consulta: palavras e frases, sem operadores, filtros nem exclusões."""
    found: list[re.Pattern[str]] = []
    for phrase, word in _TOKEN.findall(query):
        raw = phrase if phrase else word
        if not phrase:
            if raw.startswith("-") or raw.upper() in ("AND", "OR", "NOT"):
                continue
            if re.match(r"^[\w\\-]+(\\:[\w-]+)*:", raw):  # campo:valor é filtro, não texto
                continue
            raw = re.sub(r"[()+]|[~^][\d.]*$|@\d+$", "", raw).strip()
        words = plain(raw).split()
        if not words or (len(words) == 1 and words[0] in _OPERATORS):
            continue
        parts = []
        for w in words:
            w = re.sub(r"[^\w*?]", "", w)
            if not w.strip("*?"):
                continue
            esc = re.escape(w).replace(r"\*", r"\w*").replace(r"\?", r"\w")
            parts.append(esc)
        if parts:
            found.append(re.compile(r"(?<!\w)" + r"\W+".join(parts) + (r"" if words[-1].endswith("*") else r"(?!\w)")))
    return found


def snippet(text: str, patterns: list[re.Pattern[str]], width: int = 120) -> str:
    """``width`` caracteres de cada lado da primeira ocorrência; ``…`` onde cortou. Vazio se nada casar."""
    if not text or not patterns:
        return ""
    folded = plain(text)
    best: re.Match[str] | None = None
    for pat in patterns:
        m = pat.search(folded)
        if m and (best is None or m.start() < best.start()):
            best = m
    if best is None:
        return ""
    start, end = max(0, best.start() - width), min(len(text), best.end() + width)
    body = " ".join(text[start:end].split())
    return ("…" if start > 0 else "") + body + ("…" if end < len(text) else "")
