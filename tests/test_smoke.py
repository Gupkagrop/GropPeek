"""Базовый smoke-тест пакета и модуля захвата."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from grop_peek import APP_NAME, __version__
from grop_peek import capture as capture_mod
from grop_peek.capture import (
    _pick_monitor,
    capture_active_window,
    safe_delete_file,
    safe_delete_files,
    save_image_bytes,
)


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


def test_save_image_bytes_writes_and_deletes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "saved.png"
    monkeypatch.setattr(capture_mod, "create_temp_screenshot_path", lambda: target)

    result = save_image_bytes(b"\x89PNG\r\n\x1a\npayload")
    assert result == target
    assert target.read_bytes() == b"\x89PNG\r\n\x1a\npayload"

    safe_delete_files([target, tmp_path / "missing.png"])
    assert not target.exists()


def test_save_image_bytes_rejects_empty() -> None:
    with pytest.raises(ValueError):
        save_image_bytes(b"")


def test_capture_active_window_uses_dwm_and_validates_size(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "platform", "win32")

    def fake_dwm_attr(hwnd: int, attr: int, rect_ptr: Any, size: int) -> int:
        assert hwnd == 1234
        assert attr == 9
        rect = rect_ptr._obj
        rect.left = 100
        rect.top = 200
        rect.right = 500
        rect.bottom = 600
        return 0

    fake_user32 = MagicMock()
    fake_user32.GetForegroundWindow.return_value = 1234
    fake_dwmapi = MagicMock()
    fake_dwmapi.DwmGetWindowAttribute.side_effect = fake_dwm_attr

    fake_windll = MagicMock()
    fake_windll.user32 = fake_user32
    fake_windll.dwmapi = fake_dwmapi
    monkeypatch.setattr(ctypes, "windll", fake_windll, raising=False)

    captured: list[tuple[int, int, int, int]] = []
    expected_path = tmp_path / "win.png"

    def fake_capture_region(left: int, top: int, width: int, height: int) -> Path:
        captured.append((left, top, width, height))
        return expected_path

    monkeypatch.setattr(capture_mod, "capture_region", fake_capture_region)

    assert capture_active_window() == expected_path
    assert captured == [(100, 200, 400, 400)]


def test_capture_active_window_falls_back_to_get_window_rect_and_rejects_tiny(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "win32")

    def fake_get_window_rect(hwnd: int, rect_ptr: Any) -> int:
        rect = rect_ptr._obj
        rect.left = 0
        rect.top = 0
        rect.right = 10
        rect.bottom = 10
        return 1

    fake_user32 = MagicMock()
    fake_user32.GetForegroundWindow.return_value = 5678
    fake_user32.GetWindowRect.side_effect = fake_get_window_rect
    fake_dwmapi = MagicMock()
    fake_dwmapi.DwmGetWindowAttribute.return_value = 1

    fake_windll = MagicMock()
    fake_windll.user32 = fake_user32
    fake_windll.dwmapi = fake_dwmapi
    monkeypatch.setattr(ctypes, "windll", fake_windll, raising=False)

    with pytest.raises(RuntimeError):
        capture_active_window()
