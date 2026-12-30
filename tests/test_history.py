"""Юнит-тесты кольцевого буфера истории ответов."""

from __future__ import annotations

import re
from pathlib import Path

from grop_peek.history import HistoryEntry, HistoryStore, ProviderResult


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


def test_history_persistence_roundtrip_delete_and_clear(tmp_path: Path) -> None:
    history_path = tmp_path / "history.json"
    store = HistoryStore(max_items=50, path=history_path, persist=True)
    first = store.add(
        "Код / Ошибка",
        "region",
        [
            ProviderResult("agy", "gemini-helium-medium", True, "Ответ: TypeError", 120),
            ProviderResult("codex", "gpt-6.1-terra", False, "", 300, error="Таймаут CLI"),
        ],
        source_kind="image",
        input_preview="traceback snippet",
        output_format="detailed",
    )
    second = store.add(
        "Перевод",
        "clipboard",
        [ProviderResult("agy", "gemini-helium-medium", True, "Привет мир", 80)],
        source_kind="text",
        input_preview="Hello world",
        output_format="raw",
    )

    assert len(first.id) >= 8
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", first.created_at)
    assert history_path.exists()
    raw_bytes = history_path.read_bytes()
    assert not raw_bytes.startswith(b"\xef\xbb\xbf")

    reloaded = HistoryStore(max_items=50, path=history_path, persist=True)
    reloaded.load()
    items = reloaded.items()
    assert [e.id for e in items] == [second.id, first.id]
    assert items[1].results[1].error == "Таймаут CLI"
    assert items[1].source_kind == "image"
    assert items[1].output_format == "detailed"
    assert reloaded.recent(1) == [items[0]]

    assert reloaded.delete("non-existent") is False
    assert reloaded.delete(first.id) is True
    after_delete = HistoryStore(max_items=50, path=history_path, persist=True)
    assert [e.id for e in after_delete.items()] == [second.id]

    after_delete.clear()
    after_clear = HistoryStore(max_items=50, path=history_path, persist=True)
    assert after_clear.items() == []


def test_history_corrupt_or_non_list_json_falls_back_cleanly(tmp_path: Path) -> None:
    corrupt_path = tmp_path / "corrupt.json"
    corrupt_path.write_text("{not valid json", encoding="utf-8")
    store_corrupt = HistoryStore(max_items=10, path=corrupt_path, persist=True)
    assert store_corrupt.items() == []

    obj_path = tmp_path / "obj.json"
    obj_path.write_text('{"unexpected": true}', encoding="utf-8")
    store_obj = HistoryStore(max_items=10, path=obj_path, persist=True)
    assert store_obj.items() == []


def test_history_search_configure_and_export_markdown(tmp_path: Path) -> None:
    store = HistoryStore(max_items=10)
    e1 = store.add(
        "Краткий ответ",
        "fullscreen",
        [ProviderResult("agy", "gemini-helium-medium", True, "Ответ: Мадрид", 95)],
        source_kind="screenshot",
        input_preview="screen1",
    )
    e2 = store.add(
        "Код / Ошибка",
        "region",
        [ProviderResult("codex", "gpt-6.1-terra", False, "", 200, error="SyntaxError line 4")],
        source_kind="window",
        input_preview="def broken():",
        output_format="detailed",
    )

    assert store.search(query="мадрид") == [e1]
    assert store.search(query="syntaxerror") == [e2]
    assert store.search(query="gpt-6.1-terra") == [e2]
    assert store.search(query="broken") == [e2]
    assert store.search(query="window") == [e2]
    assert store.search(query=e1.created_at[:10]) == [e2, e1]
    assert store.search(preset_name="код / ошибка") == [e2]
    assert store.search(query="мадрид", preset_name="Код / Ошибка") == []

    # configure сохраняет самые новые записи при уменьшении max_items
    store.configure(max_items=1, persist=True, path=tmp_path / "configured.json")
    assert store.items() == [e2]

    md = store.export_markdown([e1, e2])
    assert "Краткий ответ" in md
    assert "Ответ: Мадрид" in md
    assert "SyntaxError line 4" in md
    assert isinstance(e1, HistoryEntry)

    empty_md = store.export_markdown([])
    assert "История" in empty_md


def test_merge_from_disk_order_dedup_and_limit(tmp_path: Path) -> None:
    import json

    history_path = tmp_path / "history.json"
    disk_payload = [
        {
            "id": "shared",
            "timestamp": "10:00:00",
            "preset_name": "С диска старый",
            "capture_mode": "fullscreen",
            "results": [],
        },
        {
            "id": "disk-1",
            "timestamp": "09:59:00",
            "preset_name": "Диск 1",
            "capture_mode": "fullscreen",
            "results": [],
        },
        {
            "id": "disk-2",
            "timestamp": "09:58:00",
            "preset_name": "Диск 2",
            "capture_mode": "fullscreen",
            "results": [],
        },
    ]
    history_path.write_text(json.dumps(disk_payload, ensure_ascii=False), encoding="utf-8")

    store = HistoryStore(max_items=3, path=history_path, persist=True)
    # Очистим только память через имитацию несинхронного состояния: добавим новую запись
    # и проверим, что после подмены содержимого диска приоритет у памяти.
    store.clear()
    mem_first = store.add("В памяти 1", "region", [])
    # Заменяем файл на диске данными, включающими дубликат mem_first.id
    disk_payload[0]["id"] = mem_first.id
    history_path.write_text(json.dumps(disk_payload, ensure_ascii=False), encoding="utf-8")

    store.merge_from_disk()
    items = store.items()
    assert [e.id for e in items] == [mem_first.id, "disk-1", "disk-2"]
    assert items[0].preset_name == "В памяти 1"

    saved_raw = json.loads(history_path.read_text(encoding="utf-8"))
    assert [item["id"] for item in saved_raw] == [mem_first.id, "disk-1", "disk-2"]

    # Проверяем усечение по max_items при добавлении ещё одной записи с диска
    mem_second = store.add("В памяти 2", "region", [])
    store.merge_from_disk()
    assert len(store.items()) == 3
    assert store.items()[0].id == mem_second.id


def test_merge_from_disk_handles_missing_and_corrupt_file(tmp_path: Path) -> None:
    missing_path = tmp_path / "missing.json"
    store = HistoryStore(max_items=10, path=missing_path, persist=False)
    entry = store.add("Запись", "fullscreen", [])
    store.merge_from_disk()
    assert [e.id for e in store.items()] == [entry.id]
    assert not missing_path.exists()

    corrupt_path = tmp_path / "corrupt.json"
    corrupt_path.write_text("{broken json", encoding="utf-8")
    store_corrupt = HistoryStore(max_items=10, path=corrupt_path, persist=True)
    kept = store_corrupt.add("Живая запись", "region", [])
    corrupt_path.write_text("{broken again", encoding="utf-8")
    store_corrupt.merge_from_disk()
    assert [e.id for e in store_corrupt.items()] == [kept.id]
    assert "Живая запись" in corrupt_path.read_text(encoding="utf-8")
