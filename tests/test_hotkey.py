"""Юнит-тесты разбора, нормализации, конфликтов и Win32-операций хоткеев."""

from __future__ import annotations

import ctypes
import sys
from unittest.mock import MagicMock

import pytest

from grop_peek.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    find_hotkey_conflicts,
    normalize_hotkey,
    parse_hotkey,
    set_window_exclude_from_capture,
    validate_hotkey,
)


def test_parse_ctrl_alt_q() -> None:
    mods, vk = parse_hotkey("Ctrl+Alt+Q")
    assert mods == (MOD_CONTROL | MOD_ALT)
    assert vk == ord("Q")


def test_parse_shift_f9() -> None:
    mods, vk = parse_hotkey("Shift+F9")
    assert mods == MOD_SHIFT
    assert vk == 0x70 + 8


@pytest.mark.parametrize("bad", ["", "Ctrl+Alt", "Ctrl+A+B", "Ctrl+UnknownKey", "Ctrl+F25"])
def test_validate_hotkey_rejects_invalid(bad: str) -> None:
    assert validate_hotkey(bad) is not None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("alt + control + q", "Ctrl+Alt+Q"),
        ("Win+Shift+Alt+Ctrl+f9", "Ctrl+Alt+Shift+Win+F9"),
        ("meta+return", "Win+Enter"),
        ("shift+prtsc", "Shift+PrintScreen"),
        ("Ctrl+ctrl+a", "Ctrl+A"),
    ],
)
def test_normalize_hotkey_canonical_order(raw: str, expected: str) -> None:
    assert normalize_hotkey(raw) == expected


def test_find_hotkey_conflicts_ignores_empty_and_invalid() -> None:
    bindings = {
        "fullscreen": "Alt+Ctrl+Q",
        "region": "ctrl+alt+q",
        "window": "",
        "text_ask": "Ctrl+BadKey",
        "quick_ask": "Ctrl+Shift+Space",
    }
    assert find_hotkey_conflicts(bindings) == [("fullscreen", "region", "Ctrl+Alt+Q")]


def test_set_window_exclude_from_capture_win32_and_non_win32(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_user32 = MagicMock()
    fake_user32.SetWindowDisplayAffinity.return_value = 1
    fake_windll = MagicMock()
    fake_windll.user32 = fake_user32
    monkeypatch.setattr(ctypes, "windll", fake_windll, raising=False)

    monkeypatch.setattr(sys, "platform", "win32")
    assert set_window_exclude_from_capture(99, True) is True
    fake_user32.SetWindowDisplayAffinity.assert_called_with(99, 0x11)

    assert set_window_exclude_from_capture(99, False) is True
    fake_user32.SetWindowDisplayAffinity.assert_called_with(99, 0x00)

    assert set_window_exclude_from_capture(0, True) is False

    fake_user32.SetWindowDisplayAffinity.side_effect = OSError("fail")
    assert set_window_exclude_from_capture(99, True) is False

    monkeypatch.setattr(sys, "platform", "linux")
    assert set_window_exclude_from_capture(99, True) is False
