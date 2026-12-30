"""Базовый smoke-тест пакета и модуля захвата."""

from __future__ import annotations

from pathlib import Path

from grop_peek import APP_NAME, __version__
from grop_peek.capture import _pick_monitor, safe_delete_file


def test_package_metadata() -> None:
    assert APP_NAME == "GropPeek"
    assert __version__ == "0.1.0"


def test_pick_monitor_selects_cursor_screen() -> None:
    monitors = [
        {"left": 0, "top": 0, "width": 3840, "height": 1080},
        {"left": 0, "top": 0, "width": 1920, "height": 1080},
        {"left": 1920, "top": 0, "width": 1920, "height": 1080},
    ]
    assert _pick_monitor(monitors, (2100, 300)) == monitors[2]
    assert _pick_monitor(monitors, (100, 100)) == monitors[1]
    assert _pick_monitor(monitors, (-500, -500)) == monitors[1]


def test_safe_delete_file(tmp_path: Path) -> None:
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"png")
    safe_delete_file(shot)
    assert not shot.exists()
    safe_delete_file(shot)
