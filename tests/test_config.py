"""Юнит-тесты загрузки, валидации и атомарного сохранения конфигурации."""

from __future__ import annotations

from pathlib import Path

from grop_peek.config import (
    CliProviderConfig,
    PromptPreset,
    Settings,
    load_settings,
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
