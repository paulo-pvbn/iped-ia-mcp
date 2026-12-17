"""Cache em memória do texto extraído: ler um item em fatias não baixa o texto inteiro a cada fatia."""

from __future__ import annotations

import time
from collections import OrderedDict


class TextCache:
    """Guarda textos por (fonte, item) com validade e teto total de caracteres (sai o mais antigo)."""

    def __init__(self, ttl: float = 600.0, max_chars: int = 64_000_000):
        self.ttl, self.max_chars = ttl, max_chars
        self._items: OrderedDict[tuple[str, int], tuple[float, str, bool]] = OrderedDict()
        self._chars = 0

    def get(self, source: str, doc_id: int) -> tuple[str, bool] | None:
        key = (source, int(doc_id))
        entry = self._items.get(key)
        if entry is None:
            return None
        stamp, text, cut = entry
        if time.monotonic() - stamp > self.ttl:
            self._drop(key)
            return None
        self._items.move_to_end(key)
        return text, cut

    def put(self, source: str, doc_id: int, text: str, cut: bool) -> None:
        key = (source, int(doc_id))
        self._drop(key)
        if len(text) > self.max_chars:
            return
        self._items[key] = (time.monotonic(), text, cut)
        self._chars += len(text)
        while self._chars > self.max_chars and self._items:
            self._drop(next(iter(self._items)))

    def clear(self) -> None:
        self._items.clear()
        self._chars = 0

    def _drop(self, key: tuple[str, int]) -> None:
        entry = self._items.pop(key, None)
        if entry is not None:
            self._chars -= len(entry[1])
