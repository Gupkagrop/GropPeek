"""Хранилище истории последних ответов в памяти."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ProviderResult:
    """Результат одного запроса к CLI-провайдеру."""

    provider: str
    model: str
    ok: bool
    text: str
    duration_ms: int
    error: str | None = None


@dataclass(frozen=True)
class HistoryEntry:
    """Одна запись истории скриншот-запросов (хранится только в памяти)."""

    timestamp: str
    preset_name: str
    capture_mode: str
    results: tuple[ProviderResult, ...]

    def summary(self, max_len: int = 72) -> str:
        """Короткая строка для отображения в меню трея."""
        parts = [f"{r.provider}: {r.text}" for r in self.results if r.ok]
        body = " | ".join(parts) if parts else "Ошибка"
        label = f"[{self.timestamp}] {body}"
        if len(label) <= max_len:
            return label
        return label[: max_len - 1] + "…"


class HistoryStore:
    """Ограниченный кольцевой буфер последних записей."""

    def __init__(self, max_items: int = 10) -> None:
        self._items: deque[HistoryEntry] = deque(maxlen=max(1, max_items))

    def add(
        self,
        preset_name: str,
        capture_mode: str,
        results: list[ProviderResult] | tuple[ProviderResult, ...],
    ) -> HistoryEntry:
        """Добавляет новую запись в начало истории."""
        entry = HistoryEntry(
            timestamp=datetime.now().strftime("%H:%M:%S"),
            preset_name=preset_name,
            capture_mode=capture_mode,
            results=tuple(results),
        )
        self._items.appendleft(entry)
        return entry

    def items(self) -> list[HistoryEntry]:
        """Возвращает копию списка записей от новых к старым."""
        return list(self._items)

    def clear(self) -> None:
        """Очищает историю в памяти."""
        self._items.clear()
