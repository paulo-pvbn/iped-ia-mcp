"""Versão anterior (sem cache) de fit_messages, guardada só para provar que a versão com cache dá o mesmo resultado."""

from __future__ import annotations

from typing import Any

from iped_mcp.ollama_guard import (
    ANSWER_RESERVE,
    LEVELS,
    MARK,
    OMITTED,
    _message_tokens,
    estimate_tokens,
)


def fit_messages_reference(
    messages: list[dict[str, Any]], num_ctx: int, tools: list[dict[str, Any]] | None = None, ratio: float = 1.0
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Ajusta `messages` para caber em `num_ctx`. Devolve (mensagens, contagens). `num_ctx<=0` não mexe.

    `ratio` multiplica a estimativa de tokens (1.0 = padrão; sobe quando o Ollama mostrou que contou mais).

    Ordem: (1) encurta resultados de ferramentas, dos mais antigos aos mais novos, em níveis cada vez menores;
    (2) descarta turnos inteiros anteriores à última pergunta; (3) omite o conteúdo dos resultados que sobrarem.
    O prompt de sistema e a última pergunta do usuário nunca são removidos nem alterados.
    """
    tools_tokens = int(estimate_tokens(tools) * ratio) if tools else 0
    limit = max(0, num_ctx - ANSWER_RESERVE - tools_tokens)
    info = {"tokens": 0, "limit": limit, "tools": tools_tokens, "shortened": 0, "dropped": 0, "omitted": 0}
    out = [dict(m) for m in messages]

    def total() -> int:
        return int(sum(_message_tokens(m) for m in out) * ratio)

    info["tokens"] = total()
    if num_ctx <= 0 or info["tokens"] <= limit:
        info["after"] = info["tokens"]
        return messages, info

    last_user = max((i for i, m in enumerate(out) if m.get("role") == "user"), default=-1)
    tool_idx = [i for i, m in enumerate(out) if m.get("role") == "tool" and isinstance(m.get("content"), str)]
    shortened: set[int] = set()
    for cap in LEVELS:  # 1) encurta, dos antigos aos novos
        for i in tool_idx:
            if total() <= limit:
                break
            content = out[i]["content"]
            if len(content) > cap and not content.endswith(OMITTED):
                out[i]["content"] = content[:cap] + MARK
                shortened.add(i)
        if total() <= limit:
            break
    info["shortened"] = len(shortened)

    def blocks() -> list[tuple[int, int]]:  # turnos descartáveis antes da última pergunta (sem o sistema)
        found, i = [], 1 if out and out[0].get("role") == "system" else 0
        while i < last_user:
            j = i + 1
            if out[i].get("tool_calls"):
                while j < last_user and out[j].get("role") == "tool":
                    j += 1
            found.append((i, j))
            i = j
        return found

    while total() > limit and last_user > 0:  # 2) turnos antigos
        found = blocks()
        if not found:
            break
        a, b = found[0]
        del out[a:b]
        last_user -= b - a
        info["dropped"] += b - a
    for i, m in enumerate(out):  # 3) o que ainda estourar: omite os resultados, do mais antigo ao mais novo
        if total() <= limit:
            break
        if m.get("role") == "tool" and i > last_user >= 0 and m.get("content") != OMITTED:
            m["content"] = OMITTED
            info["omitted"] += 1
    info["after"] = total()
    return out, info


