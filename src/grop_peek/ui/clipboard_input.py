"""Захват выделенного текста через Ctrl+C или чтение текущего буфера обмена."""

from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass
from typing import Literal

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QClipboard, QGuiApplication, QImage, QImageWriter

ClipboardKind = Literal["text", "image", "empty"]

_INPUT_KEYBOARD = 1
_KEYEVENTF_KEYUP = 0x0002
_VK_SHIFT = 0x10
_VK_CONTROL = 0x11
_VK_MENU = 0x12
_VK_LWIN = 0x5B
_VK_RWIN = 0x5C
_VK_LSHIFT = 0xA0
_VK_RSHIFT = 0xA1
_VK_LCONTROL = 0xA2
_VK_RCONTROL = 0xA3
_VK_LMENU = 0xA4
_VK_RMENU = 0xA5
_VK_C = 0x43

_ALL_MODIFIER_VKS: tuple[int, ...] = (
    _VK_SHIFT,
    _VK_LSHIFT,
    _VK_RSHIFT,
    _VK_CONTROL,
    _VK_LCONTROL,
    _VK_RCONTROL,
    _VK_MENU,
    _VK_LMENU,
    _VK_RMENU,
    _VK_LWIN,
    _VK_RWIN,
)
_NON_CTRL_MODIFIERS: tuple[int, ...] = (
    _VK_SHIFT,
    _VK_LSHIFT,
    _VK_RSHIFT,
    _VK_MENU,
    _VK_LMENU,
    _VK_RMENU,
    _VK_LWIN,
    _VK_RWIN,
)


@dataclass(frozen=True)
class ClipboardCaptureResult:
    """Результат захвата выделенного текста или содержимого буфера обмена."""

    kind: ClipboardKind
    text: str = ""
    image_bytes: bytes = b""


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", _MOUSEINPUT),
        ("ki", _KEYBDINPUT),
        ("hi", _HARDWAREINPUT),
    ]


class _INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", _INPUT_UNION),
    ]


def _qimage_to_png_bytes(image: QImage) -> bytes:
    """Конвертирует QImage в байты PNG через QBuffer."""
    if image.isNull():
        return b""
    byte_array = QByteArray()
    buffer = QBuffer(byte_array)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        return b""
    try:
        writer = QImageWriter(buffer, QByteArray(b"PNG"))
        if not writer.write(image):
            return b""
        return bytes(byte_array.data())
    finally:
        buffer.close()


def _snapshot_clipboard(clipboard: QClipboard) -> tuple[str, QImage, bool]:
    """Снимает текущее текстовое или графическое содержимое буфера обмена."""
    text = ""
    image = QImage()
    has_other_formats = False
    try:
        text = clipboard.text() or ""
    except Exception:
        text = ""
    if not text:
        try:
            candidate = clipboard.image()
            if not candidate.isNull():
                image = candidate
        except Exception:
            image = QImage()
    if not text and image.isNull():
        try:
            mime = clipboard.mimeData()
            has_other_formats = bool(mime is not None and mime.formats())
        except Exception:
            has_other_formats = False
    return text, image, has_other_formats


def _restore_clipboard(
    clipboard: QClipboard,
    prev_text: str,
    prev_image: QImage,
    preserve_unknown: bool = False,
) -> None:
    """Восстанавливает прежнее содержимое буфера обмена."""
    try:
        if not prev_image.isNull():
            clipboard.setImage(prev_image)
        elif prev_text:
            clipboard.setText(prev_text)
        elif not preserve_unknown:
            clipboard.clear()
    except Exception:
        return


def _snapshot_result(prev_text: str, prev_image: QImage) -> ClipboardCaptureResult:
    """Преобразует сохранённый снимок буфера в ClipboardCaptureResult."""
    if prev_text:
        return ClipboardCaptureResult(kind="text", text=prev_text)
    if not prev_image.isNull():
        png_bytes = _qimage_to_png_bytes(prev_image)
        if png_bytes:
            return ClipboardCaptureResult(kind="image", image_bytes=png_bytes)
    return ClipboardCaptureResult(kind="empty")


def _make_key_input(vk: int, flags: int = 0) -> _INPUT:
    return _INPUT(
        type=_INPUT_KEYBOARD,
        union=_INPUT_UNION(
            ki=_KEYBDINPUT(
                wVk=vk,
                wScan=0,
                dwFlags=flags,
                time=0,
                dwExtraInfo=0,
            )
        ),
    )


def _send_inputs(user32: ctypes.WinDLL, events: list[_INPUT]) -> bool:
    if not events:
        return True
    arr = (_INPUT * len(events))(*events)
    sent = int(user32.SendInput(len(events), arr, ctypes.sizeof(_INPUT)))
    return sent == len(events)


def _wait_and_release_modifiers(user32: ctypes.WinDLL) -> None:
    """Коротко ждёт отпускания клавиш-модификаторов хоткея перед отправкой Ctrl+C."""
    deadline = time.monotonic() + 0.25
    while time.monotonic() < deadline:
        if all((int(user32.GetAsyncKeyState(vk)) & 0x8000) == 0 for vk in _ALL_MODIFIER_VKS):
            return
        time.sleep(0.01)

    release_events = [
        _make_key_input(vk, _KEYEVENTF_KEYUP)
        for vk in _NON_CTRL_MODIFIERS
        if (int(user32.GetAsyncKeyState(vk)) & 0x8000) != 0
    ]
    if release_events:
        _send_inputs(user32, release_events)
        time.sleep(0.015)


def _send_ctrl_c_win32(user32: ctypes.WinDLL) -> bool:
    """Отправляет синтетическое нажатие Ctrl+C через Win32 SendInput."""
    _wait_and_release_modifiers(user32)
    events = [
        _make_key_input(_VK_CONTROL, 0),
        _make_key_input(_VK_C, 0),
        _make_key_input(_VK_C, _KEYEVENTF_KEYUP),
        _make_key_input(_VK_CONTROL, _KEYEVENTF_KEYUP),
    ]
    return _send_inputs(user32, events)


def capture_selection_or_clipboard() -> ClipboardCaptureResult:
    """Пробует скопировать выделенный текст через Ctrl+C или возвращает текущий буфер."""
    clipboard = QGuiApplication.clipboard()
    if clipboard is None:
        return ClipboardCaptureResult(kind="empty")

    prev_text, prev_image, has_other_formats = _snapshot_clipboard(clipboard)

    if sys.platform == "win32":
        try:
            windll = getattr(ctypes, "windll", None)
            if windll is not None:
                user32 = windll.user32
                initial_seq = int(user32.GetClipboardSequenceNumber())
                if _send_ctrl_c_win32(user32):
                    last_seq = initial_seq
                    deadline = time.monotonic() + 0.18
                    while time.monotonic() < deadline:
                        time.sleep(0.015)
                        last_seq = int(user32.GetClipboardSequenceNumber())
                        if last_seq != initial_seq:
                            try:
                                selected_text = clipboard.text() or ""
                            except Exception:
                                selected_text = ""
                            if selected_text:
                                _restore_clipboard(
                                    clipboard,
                                    prev_text,
                                    prev_image,
                                    preserve_unknown=has_other_formats,
                                )
                                return ClipboardCaptureResult(kind="text", text=selected_text)
                    if last_seq != initial_seq:
                        _restore_clipboard(
                            clipboard,
                            prev_text,
                            prev_image,
                            preserve_unknown=has_other_formats,
                        )
        except Exception:
            pass

    return _snapshot_result(prev_text, prev_image)
