"""Юнит-тесты разбора и валидации глобальных горячих клавиш."""

from __future__ import annotations

import pytest

from grop_peek.hotkey import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    parse_hotkey,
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
