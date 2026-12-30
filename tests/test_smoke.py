"""Базовый smoke-тест пакета и модуля захвата."""

from __future__ import annotations

import ctypes
import os
import sys
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import mss
import pytest

from grop_peek import APP_NAME, __version__
from grop_peek import capture as capture_mod
from grop_peek.capture import (
    _pick_monitor,
    capture_active_monitor,
    capture_active_window,
    capture_region,
    clamp_region_to_bounds,
    cleanup_stale_screenshots,
    get_cursor_physical_pos,
    safe_delete_file,
    safe_delete_files,
    save_image_bytes,
)


def test_package_metadata() -> None:
    assert APP_NAME == "GropPeek"
    assert __version__ == "0.3.0"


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


def test_get_cursor_physical_pos_win32_and_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    fallback = (12, 34)
    monkeypatch.setattr(sys, "platform", "linux")
    assert get_cursor_physical_pos(fallback) == fallback

    monkeypatch.setattr(sys, "platform", "win32")

    def fake_get_cursor_pos(point_ptr: Any) -> int:
        point = point_ptr._obj
        point.x = 1925
        point.y = 410
        return 1

    fake_user32 = MagicMock()
    fake_user32.GetCursorPos.side_effect = fake_get_cursor_pos
    fake_windll = MagicMock()
    fake_windll.user32 = fake_user32
    monkeypatch.setattr(ctypes, "windll", fake_windll, raising=False)
    assert get_cursor_physical_pos(fallback) == (1925, 410)

    fake_user32.GetCursorPos.side_effect = None
    fake_user32.GetCursorPos.return_value = 0
    assert get_cursor_physical_pos(fallback) == fallback


def test_clamp_region_to_bounds_clamps_negative_and_overflow() -> None:
    bounds = {"left": -1920, "top": 0, "width": 3840, "height": 1080}
    assert clamp_region_to_bounds(-2000, -50, 500, 400, bounds) == (-1920, 0, 420, 350)
    assert clamp_region_to_bounds(1700, 900, 500, 400, bounds) == (1700, 900, 220, 180)


def test_clamp_region_to_bounds_rejects_too_small() -> None:
    bounds = {"left": 0, "top": 0, "width": 1920, "height": 1080}
    with pytest.raises(RuntimeError):
        clamp_region_to_bounds(-500, 100, 505, 200, bounds)
    with pytest.raises(RuntimeError):
        clamp_region_to_bounds(2000, 100, 300, 200, bounds)


def test_capture_active_window_clamps_against_virtual_bounds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(capture_mod, "_get_active_window_bounds", lambda: (-10, 50, 1950, 1080))
    monkeypatch.setattr(
        capture_mod,
        "_get_virtual_screen_bounds",
        lambda: {"left": 0, "top": 0, "width": 1920, "height": 1080},
    )
    captured: list[tuple[int, int, int, int]] = []
    expected_path = tmp_path / "clamped.png"

    def fake_capture_region(left: int, top: int, width: int, height: int) -> Path:
        captured.append((left, top, width, height))
        return expected_path

    monkeypatch.setattr(capture_mod, "capture_region", fake_capture_region)
    assert capture_active_window() == expected_path
    assert captured == [(0, 50, 1920, 1030)]


def test_capture_active_window_handles_virtual_bounds_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(capture_mod, "_get_active_window_bounds", lambda: (100, 120, 400, 300))

    class BrokenMSS:
        def __enter__(self) -> BrokenMSS:
            raise OSError("display unavailable")

        def __exit__(self, *args: object) -> None:
            return None

    monkeypatch.setattr(mss, "MSS", BrokenMSS)
    expected_path = tmp_path / "fallback.png"
    captured: list[tuple[int, int, int, int]] = []

    def fake_capture_region(left: int, top: int, width: int, height: int) -> Path:
        captured.append((left, top, width, height))
        return expected_path

    monkeypatch.setattr(capture_mod, "capture_region", fake_capture_region)
    assert capture_active_window() == expected_path
    assert captured == [(100, 120, 400, 300)]


def test_capture_uses_mss_class(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    used_regions: list[dict[str, int]] = []

    class FakeShot:
        rgb = b"\x00\x00\x00"
        size = (1, 1)

    class FakeMSS:
        monitors = [
            {"left": 0, "top": 0, "width": 1920, "height": 1080},
            {"left": 0, "top": 0, "width": 1920, "height": 1080},
        ]

        def __enter__(self) -> FakeMSS:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def grab(self, region: dict[str, int]) -> FakeShot:
            used_regions.append(region)
            return FakeShot()

    monkeypatch.setattr(mss, "MSS", FakeMSS)
    monkeypatch.setattr(
        mss,
        "mss",
        lambda: (_ for _ in ()).throw(AssertionError("Deprecated mss.mss() called")),
    )
    monkeypatch.setattr(
        capture_mod, "create_temp_screenshot_path", lambda: tmp_path / "shot_test.png"
    )
    monkeypatch.setattr(
        mss.tools, "to_png", lambda rgb, size, output: Path(output).write_bytes(b"ok")
    )

    assert capture_region(10, 20, 30, 40) == tmp_path / "shot_test.png"
    assert capture_active_monitor((50, 50)) == tmp_path / "shot_test.png"
    assert used_regions[0] == {"left": 10, "top": 20, "width": 30, "height": 40}
    assert used_regions[1] == {"left": 0, "top": 0, "width": 1920, "height": 1080}


def test_cleanup_stale_screenshots_deletes_only_old_shots(tmp_path: Path) -> None:
    stale = tmp_path / "shot_old.png"
    fresh = tmp_path / "shot_fresh.png"
    other = tmp_path / "keep_old.png"
    stale.write_bytes(b"old")
    fresh.write_bytes(b"fresh")
    other.write_bytes(b"other")

    old_mtime = time.time() - 7200
    os.utime(stale, (old_mtime, old_mtime))
    os.utime(other, (old_mtime, old_mtime))

    deleted = cleanup_stale_screenshots(max_age_seconds=3600, temp_dir=tmp_path)
    assert deleted == 1
    assert not stale.exists()
    assert fresh.exists()
    assert other.exists()
    assert cleanup_stale_screenshots(max_age_seconds=3600, temp_dir=tmp_path / "missing") == 0
