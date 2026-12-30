"""Разбор, валидация и регистрация глобальных хоткеев Windows (RegisterHotKey)."""

from __future__ import annotations

import ctypes
import sys

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312

_MOD_MAP: dict[str, int] = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "win": MOD_WIN,
    "meta": MOD_WIN,
    "super": MOD_WIN,
}

_SPECIAL_VK: dict[str, int] = {
    "space": 0x20,
    "enter": 0x0D,
    "return": 0x0D,
    "tab": 0x09,
    "esc": 0x1B,
    "escape": 0x1B,
    "backspace": 0x08,
    "insert": 0x2D,
    "ins": 0x2D,
    "delete": 0x2E,
    "del": 0x2E,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pgup": 0x21,
    "pagedown": 0x22,
    "pgdn": 0x22,
    "printscreen": 0x2C,
    "prtsc": 0x2C,
    "up": 0x26,
    "down": 0x28,
    "left": 0x25,
    "right": 0x27,
}


def _parse_key_token(token: str) -> int:
    lower = token.lower()
    if lower in _SPECIAL_VK:
        return _SPECIAL_VK[lower]
    if lower.startswith("f") and lower[1:].isdigit():
        number = int(lower[1:])
        if 1 <= number <= 24:
            return 0x70 + (number - 1)
    if len(token) == 1 and token.isascii() and token.isalnum():
        return ord(token.upper())
    raise ValueError(f"Неизвестная клавиша: {token}")


def parse_hotkey(spec: str) -> tuple[int, int]:
    """Преобразует строку вида `Ctrl+Alt+Q` в пару `(modifiers, vk)`."""
    tokens = [part.strip() for part in spec.split("+") if part.strip()]
    if not tokens:
        raise ValueError("Пустая комбинация клавиш")

    modifiers = 0
    key_vk: int | None = None
    for token in tokens:
        lower = token.lower()
        if lower in _MOD_MAP:
            modifiers |= _MOD_MAP[lower]
            continue
        if key_vk is not None:
            raise ValueError(f"Указано больше одной основной клавиши: {spec}")
        key_vk = _parse_key_token(token)

    if key_vk is None:
        raise ValueError("Нужно указать основную клавишу (например, Q или F9)")
    return modifiers, key_vk


def validate_hotkey(spec: str) -> str | None:
    """Возвращает текст ошибки на русском языке или None, если хоткей валиден."""
    try:
        parse_hotkey(spec)
    except ValueError as exc:
        return str(exc)
    return None


def register_windows_hotkey(hwnd: int, hotkey_id: int, spec: str) -> bool:
    """Регистрирует глобальный хоткей в Windows через RegisterHotKey."""
    if sys.platform != "win32":
        return False
    modifiers, vk = parse_hotkey(spec)
    user32 = ctypes.windll.user32
    ok = user32.RegisterHotKey(hwnd, hotkey_id, modifiers | MOD_NOREPEAT, vk)
    return bool(ok)


def unregister_windows_hotkey(hwnd: int, hotkey_id: int) -> None:
    """Снимает регистрацию глобального хоткея в Windows."""
    if sys.platform != "win32":
        return
    ctypes.windll.user32.UnregisterHotKey(hwnd, hotkey_id)
