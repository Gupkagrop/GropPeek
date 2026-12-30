"""Юнит-тесты загрузки, валидации и атомарного сохранения конфигурации."""

from __future__ import annotations

from pathlib import Path

import pytest

from grop_peek.config import (
    VALID_CAPTURE_MODES,
    VALID_EFFORT_LEVELS,
    VALID_EXECUTION_MODES,
    VALID_JUDGE_PROVIDERS,
    VALID_OUTPUT_FORMATS,
    VALID_OVERLAY_POSITIONS,
    VALID_PRESET_EXECUTION_MODES,
    CliProviderConfig,
    PromptPreset,
    Settings,
    default_presets,
    get_history_path,
    load_settings,
    resolve_execution_mode,
    save_settings,
    settings_from_dict,
)


def test_default_models_and_hotkey() -> None:
    cfg = Settings()
    assert cfg.hotkey == "Ctrl+Alt+Q"
    assert cfg.capture_mode == "fullscreen"
    assert cfg.agy.model == "gemini-helium-medium"
    assert cfg.agy.effort == "medium"
    assert cfg.codex.model == "gpt-6.1-terra"
    assert cfg.codex.effort == "medium"
    assert len(cfg.presets) >= 4


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    target = tmp_path / "settings.json"
    original = Settings(
        hotkey="Ctrl+Shift+A",
        capture_mode="region",
        overlay_position="cursor",
        overlay_opacity=0.8,
        auto_hide_seconds=20,
        autostart=True,
        active_preset_id="custom",
        agy=CliProviderConfig(
            enabled=True, model="gemini-helium-low", effort="low", timeout_seconds=30
        ),
        codex=CliProviderConfig(
            enabled=False, model="gpt-6.1-terra", effort="high", timeout_seconds=90
        ),
        presets=[PromptPreset(id="custom", name="Свой", prompt="Ответ: коротко.")],
    )
    save_settings(original, target)
    loaded = load_settings(target)
    assert loaded == original
    assert loaded.get_active_preset().id == "custom"


def test_load_corrupted_json_returns_defaults(tmp_path: Path) -> None:
    target = tmp_path / "settings.json"
    target.write_text("{broken json", encoding="utf-8")
    loaded = load_settings(target)
    assert loaded.hotkey == "Ctrl+Alt+Q"
    assert loaded.agy.model == "gemini-helium-medium"


def test_settings_from_dict_clamps_and_falls_back() -> None:
    parsed = settings_from_dict(
        {
            "capture_mode": "invalid",
            "overlay_position": "nowhere",
            "overlay_opacity": 5.0,
            "auto_hide_seconds": -10,
            "agy": {"effort": "extreme", "timeout_seconds": 999},
            "presets": [],
        }
    )
    assert parsed.capture_mode == "fullscreen"
    assert parsed.overlay_position == "top_right"
    assert parsed.overlay_opacity == 1.0
    assert parsed.auto_hide_seconds == 0
    assert parsed.agy.effort == "medium"
    assert parsed.agy.timeout_seconds == 300
    assert len(parsed.presets) >= 1


def test_valid_constants_and_default_presets() -> None:
    assert VALID_CAPTURE_MODES == ("fullscreen", "region", "window")
    assert VALID_OVERLAY_POSITIONS == (
        "top_right",
        "top_left",
        "bottom_right",
        "bottom_left",
        "cursor",
    )
    assert VALID_EFFORT_LEVELS == ("low", "medium", "high", "xhigh")
    assert VALID_OUTPUT_FORMATS == ("short", "detailed", "raw")
    assert VALID_EXECUTION_MODES == ("parallel", "race", "fallback", "agy_only", "codex_only")
    assert VALID_PRESET_EXECUTION_MODES == (
        "default",
        "parallel",
        "race",
        "fallback",
        "agy_only",
        "codex_only",
    )
    assert VALID_JUDGE_PROVIDERS == ("agy", "codex")

    presets = default_presets()
    assert [p.id for p in presets] == ["answer", "quiz", "code", "explain", "translate", "ocr"]
    by_id = {p.id: p for p in presets}
    assert by_id["answer"].name == "Краткий ответ"
    assert by_id["answer"].output_format == "short"
    assert by_id["quiz"].name == "Тест / Вопрос"
    assert by_id["quiz"].output_format == "short"
    assert by_id["code"].name == "Код / Ошибка"
    assert by_id["code"].output_format == "detailed"
    assert by_id["explain"].name == "Объясни подробно"
    assert by_id["explain"].output_format == "detailed"
    assert by_id["translate"].name == "Перевод"
    assert by_id["translate"].output_format == "raw"
    assert by_id["translate"].auto_copy is False
    assert by_id["ocr"].name == "OCR / Текст"
    assert by_id["ocr"].output_format == "raw"
    assert by_id["ocr"].auto_copy is True


def test_v02_settings_defaults_roundtrip_and_history_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = Settings()
    assert cfg.palette_hotkey == "Ctrl+Alt+Space"
    assert cfg.clipboard_hotkey == "Ctrl+Alt+E"
    assert cfg.toggle_overlay_hotkey == "Ctrl+Alt+H"
    assert cfg.execution_mode == "parallel"
    assert cfg.judge_provider == "agy"
    assert cfg.exclude_from_capture is False
    assert cfg.persist_history is True
    assert cfg.history_limit == 200

    # Проверка get_history_path с переопределением GROP_PEEK_CONFIG_DIR
    monkeypatch.setenv("GROP_PEEK_CONFIG_DIR", str(tmp_path))
    assert get_history_path() == tmp_path / "history.json"

    target = tmp_path / "settings.json"
    custom = Settings(
        capture_mode="window",
        palette_hotkey="Ctrl+Shift+Space",
        clipboard_hotkey="Ctrl+Shift+E",
        toggle_overlay_hotkey="Ctrl+Shift+H",
        execution_mode="race",
        judge_provider="codex",
        exclude_from_capture=True,
        persist_history=False,
        history_limit=500,
        presets=[
            PromptPreset(
                id="p1",
                name="Свой",
                prompt="Текст",
                output_format="detailed",
                execution_mode="codex_only",
                auto_copy=True,
                hotkey="Ctrl+1",
            )
        ],
        active_preset_id="p1",
    )
    save_settings(custom, target)
    assert load_settings(target) == custom


def test_resolve_execution_mode_and_soft_migration() -> None:
    settings = Settings(execution_mode="fallback")
    preset_default = PromptPreset(id="a", name="A", prompt="P", execution_mode="default")
    preset_override = PromptPreset(id="b", name="B", prompt="P", execution_mode="race")
    assert resolve_execution_mode(settings, preset_default) == "fallback"
    assert resolve_execution_mode(settings, preset_override) == "race"

    # Мягкая миграция старого settings.json: пресеты пользователя сохраняются,
    # а у code без output_format выставляется detailed
    migrated = settings_from_dict(
        {
            "hotkey": "Ctrl+Alt+Q",
            "execution_mode": "invalid_mode",
            "judge_provider": "unknown",
            "history_limit": 5000,
            "presets": [
                {"id": "answer", "name": "Краткий ответ", "prompt": "Кратко"},
                {"id": "code", "name": "Код / Ошибка", "prompt": "Разбери"},
                {
                    "id": "code",
                    "name": "Код v2",
                    "prompt": "Разбери",
                    "output_format": "short",
                },
            ],
        }
    )
    assert migrated.execution_mode == "parallel"
    assert migrated.judge_provider == "agy"
    assert migrated.history_limit == 1000
    assert migrated.palette_hotkey == "Ctrl+Alt+Space"
    assert migrated.presets[0].output_format == "short"
    assert migrated.presets[0].execution_mode == "default"
    assert migrated.presets[0].auto_copy is False
    assert migrated.presets[0].hotkey == ""
    assert migrated.presets[1].output_format == "detailed"
    assert migrated.presets[2].output_format == "short"

    # Нижняя граница history_limit = 10 и защита от bool
    low_limit = settings_from_dict({"history_limit": 2})
    assert low_limit.history_limit == 10
    bool_limit = settings_from_dict({"history_limit": True})
    assert bool_limit.history_limit == 200


def test_legacy_v01_config_migrates_untouched_presets_and_appends_missing() -> None:
    legacy_data: dict[str, object] = {
        "hotkey": "Ctrl+Alt+Q",
        "capture_mode": "fullscreen",
        "presets": [
            {"id": "answer", "name": "Краткий ответ", "prompt": "Дай короткий ответ."},
            {"id": "quiz", "name": "Тест / Вопрос", "prompt": "Выбери вариант."},
            {
                "id": "code",
                "name": "Код / Ошибка",
                "prompt": (
                    "Найди суть ошибки или решение задачи по коду на скриншоте. "
                    "Ответь очень кратко в формате: Ответ: <причина или фикс>."
                ),
            },
            {
                "id": "translate",
                "name": "Перевод",
                "prompt": (
                    "Переведи основной текст со скриншота на русский язык. "
                    "Ответь кратко в формате: Ответ: <перевод>."
                ),
            },
        ],
    }
    migrated = settings_from_dict(legacy_data)
    by_id = {p.id: p for p in migrated.presets}
    defaults_by_id = {p.id: p for p in default_presets()}

    assert [p.id for p in migrated.presets] == [
        "answer",
        "quiz",
        "code",
        "translate",
        "explain",
        "ocr",
    ]
    assert by_id["code"] == defaults_by_id["code"]
    assert by_id["translate"] == defaults_by_id["translate"]
    assert by_id["explain"] == defaults_by_id["explain"]
    assert by_id["ocr"] == defaults_by_id["ocr"]
    assert by_id["answer"].prompt == "Дай короткий ответ."
    assert by_id["quiz"].prompt == "Выбери вариант."


def test_legacy_v01_config_preserves_custom_prompts() -> None:
    legacy_data: dict[str, object] = {
        "hotkey": "Ctrl+Alt+Q",
        "presets": [
            {"id": "code", "name": "Мой код", "prompt": "Мой кастомный промпт кода."},
            {"id": "translate", "name": "Мой перевод", "prompt": "Переводи на английский."},
        ],
    }
    migrated = settings_from_dict(legacy_data)
    by_id = {p.id: p for p in migrated.presets}

    assert by_id["code"].prompt == "Мой кастомный промпт кода."
    assert by_id["code"].output_format == "detailed"
    assert by_id["translate"].prompt == "Переводи на английский."
    assert "explain" in by_id
    assert "ocr" in by_id
