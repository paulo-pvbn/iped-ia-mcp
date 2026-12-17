import json
import random

from iped_mcp.ollama_guard import fit_messages
from tests._fit_reference import fit_messages_reference


def _chat(rng: random.Random, turns: int, big: int) -> list[dict]:
    msgs: list[dict] = [{"role": "system", "content": "s" * rng.randint(100, 3000)}]
    for t in range(turns):
        msgs.append({"role": "user", "content": f"pergunta {t} " + "x" * rng.randint(5, 300)})
        for k in range(rng.randint(0, 4)):
            msgs.append({"role": "assistant", "content": "", "tool_calls": [{"id": f"c{t}{k}", "function": {"name": "search", "arguments": json.dumps({"query": "q" * rng.randint(3, 80)})}}]})
            msgs.append({"role": "tool", "content": "r" * rng.randint(50, big), "tool_call_id": f"c{t}{k}"})
        msgs.append({"role": "assistant", "content": "resposta " + "y" * rng.randint(20, 2000)})
    msgs.append({"role": "user", "content": "última pergunta " + "z" * rng.randint(5, 400)})
    return msgs


def test_cache_gives_same_result_as_reference():
    rng = random.Random(7)
    for case in range(120):
        msgs = _chat(rng, rng.randint(1, 12), rng.choice([500, 4000, 30000]))
        ctx = rng.choice([4096, 8192, 16384, 32768, 131072])
        ratio = rng.choice([1.0, 1.25, 1.8])
        tools = [{"type": "function", "function": {"name": "t", "description": "d" * rng.randint(10, 3000)}}] if case % 2 else None
        new, ni = fit_messages(msgs, ctx, tools, ratio)
        old, oi = fit_messages_reference(msgs, ctx, tools, ratio)
        assert new == old
        assert ni == oi
