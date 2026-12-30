"""Юнит-тесты кольцевого буфера истории ответов."""

from __future__ import annotations

from grop_peek.history import HistoryStore, ProviderResult


def test_history_keeps_latest_first_and_respects_limit() -> None:
    store = HistoryStore(max_items=2)
    for idx in range(3):
        store.add(
            preset_name="Краткий ответ",
            capture_mode="fullscreen",
            results=[ProviderResult("agy", "gemini-helium-medium", True, f"Ответ: {idx}", 100)],
        )
    items = store.items()
    assert len(items) == 2
    assert items[0].results[0].text == "Ответ: 2"
    assert items[1].results[0].text == "Ответ: 1"
    assert "Ответ: 2" in items[0].summary()


def test_history_clear() -> None:
    store = HistoryStore(max_items=10)
    store.add("Тест", "region", [])
    store.clear()
    assert store.items() == []
