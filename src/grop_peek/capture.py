"""Захват экрана, области и активного окна во временные PNG-файлы с безопасной очисткой."""

from __future__ import annotations

import contextlib
import ctypes
import ctypes.wintypes
import sys
import tempfile
import time
import uuid
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import mss
import mss.tools

TEMP_DIR_NAME = "grop_peek"
_DWMWA_EXTENDED_FRAME_BOUNDS = 9
_MIN_WINDOW_SIZE_PX = 10


def create_temp_screenshot_path() -> Path:
    """Создаёт уникальный путь для временного скриншота."""
    temp_dir = Path(tempfile.gettempdir()) / TEMP_DIR_NAME
    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir / f"shot_{uuid.uuid4().hex}.png"


def _pick_monitor(monitors: list[dict[str, int]], cursor_pos: tuple[int, int]) -> dict[str, int]:
    """Выбирает монитор, в котором находится курсор, иначе основной."""
    x, y = cursor_pos
    for mon in monitors[1:]:
        left = mon["left"]
        top = mon["top"]
        if left <= x < left + mon["width"] and top <= y < top + mon["height"]:
            return mon
    return monitors[1] if len(monitors) > 1 else monitors[0]


def _save_grab(sct: Any, region: dict[str, int], target: Path) -> Path:
    shot = sct.grab(region)
    mss.tools.to_png(shot.rgb, shot.size, output=str(target))
    return target


def get_cursor_physical_pos(fallback: tuple[int, int]) -> tuple[int, int]:
    """Возвращает физические координаты курсора Windows; при ошибке — fallback."""
    if sys.platform != "win32":
        return fallback
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return fallback
    point = ctypes.wintypes.POINT()
    try:
        if windll.user32.GetCursorPos(ctypes.byref(point)):
            return int(point.x), int(point.y)
    except OSError, AttributeError:
        return fallback
    return fallback


def clamp_region_to_bounds(
    left: int,
    top: int,
    width: int,
    height: int,
    bounds: dict[str, int],
) -> tuple[int, int, int, int]:
    """Обрезает область захвата по границам виртуального рабочего стола."""
    min_left = bounds["left"]
    min_top = bounds["top"]
    max_right = min_left + bounds["width"]
    max_bottom = min_top + bounds["height"]

    clamped_left = max(left, min_left)
    clamped_top = max(top, min_top)
    clamped_right = min(left + width, max_right)
    clamped_bottom = min(top + height, max_bottom)
    clamped_width = clamped_right - clamped_left
    clamped_height = clamped_bottom - clamped_top
    if clamped_width <= _MIN_WINDOW_SIZE_PX or clamped_height <= _MIN_WINDOW_SIZE_PX:
        raise RuntimeError("Активное окно слишком мало или находится за пределами экрана.")
    return clamped_left, clamped_top, clamped_width, clamped_height


def _get_virtual_screen_bounds() -> dict[str, int] | None:
    """Возвращает границы виртуального рабочего стола через mss.MSS().monitors[0]."""
    try:
        with mss.MSS() as sct:
            monitors = list(sct.monitors)
            if not monitors:
                return None
            mon = monitors[0]
            return {
                "left": int(mon["left"]),
                "top": int(mon["top"]),
                "width": int(mon["width"]),
                "height": int(mon["height"]),
            }
    except OSError, RuntimeError, AttributeError, KeyError, ValueError, TypeError:
        return None


def capture_active_monitor(cursor_pos: tuple[int, int]) -> Path:
    """Делает скриншот монитора, на котором сейчас расположен курсор."""
    target = create_temp_screenshot_path()
    with mss.MSS() as sct:
        monitor = _pick_monitor(list(sct.monitors), cursor_pos)
        return _save_grab(sct, monitor, target)


def capture_region(left: int, top: int, width: int, height: int) -> Path:
    """Делает скриншот заданной прямоугольной области."""
    if width <= 0 or height <= 0:
        raise ValueError("Ширина и высота области должны быть положительными.")
    target = create_temp_screenshot_path()
    region = {"left": left, "top": top, "width": width, "height": height}
    with mss.MSS() as sct:
        return _save_grab(sct, region, target)


def _get_active_window_bounds() -> tuple[int, int, int, int]:
    """Возвращает `(left, top, width, height)` активного окна Windows."""
    if sys.platform != "win32":
        raise RuntimeError("Захват активного окна поддерживается только в Windows.")
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        raise RuntimeError("Win32 API недоступен.")

    user32 = windll.user32
    hwnd = int(user32.GetForegroundWindow())
    if not hwnd:
        raise RuntimeError("Не удалось определить активное окно.")

    rect = ctypes.wintypes.RECT()
    hr = -1
    dwmapi = getattr(windll, "dwmapi", None)
    if dwmapi is not None:
        try:
            hr = int(
                dwmapi.DwmGetWindowAttribute(
                    hwnd,
                    _DWMWA_EXTENDED_FRAME_BOUNDS,
                    ctypes.byref(rect),
                    ctypes.sizeof(rect),
                )
            )
        except OSError, AttributeError:
            hr = -1

    if hr != 0 and not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        raise RuntimeError("Не удалось получить границы активного окна.")

    left = int(rect.left)
    top = int(rect.top)
    width = int(rect.right - rect.left)
    height = int(rect.bottom - rect.top)
    if width <= _MIN_WINDOW_SIZE_PX or height <= _MIN_WINDOW_SIZE_PX:
        raise RuntimeError("Активное окно слишком мало для захвата.")
    return left, top, width, height


def capture_active_window() -> Path:
    """Делает скриншот текущего активного окна Windows."""
    left, top, width, height = _get_active_window_bounds()
    bounds = _get_virtual_screen_bounds()
    if bounds is not None:
        left, top, width, height = clamp_region_to_bounds(left, top, width, height, bounds)
    return capture_region(left, top, width, height)


def save_image_bytes(png_bytes: bytes) -> Path:
    """Сохраняет непустые байты изображения во временный PNG-файл."""
    if not png_bytes:
        raise ValueError("Данные изображения не должны быть пустыми.")
    target = create_temp_screenshot_path()
    target.write_bytes(png_bytes)
    return target


def safe_delete_file(path: Path | None) -> None:
    """Тихо удаляет временный файл, если он существует."""
    if path is None:
        return
    with contextlib.suppress(OSError):
        path.unlink(missing_ok=True)


def safe_delete_files(paths: Iterable[Path | None]) -> None:
    """Тихо удаляет набор временных файлов."""
    for path in paths:
        safe_delete_file(path)


def cleanup_stale_screenshots(
    max_age_seconds: int = 3600,
    temp_dir: Path | None = None,
) -> int:
    """Удаляет временные файлы shot_*.png старше max_age_seconds и возвращает число удалённых."""
    target_dir = temp_dir if temp_dir is not None else Path(tempfile.gettempdir()) / TEMP_DIR_NAME
    if not target_dir.exists():
        return 0
    cutoff = time.time() - max(0, max_age_seconds)
    deleted = 0
    for path in target_dir.glob("shot_*.png"):
        with contextlib.suppress(OSError):
            if path.is_file() and path.stat().st_mtime < cutoff:
                path.unlink()
                deleted += 1
    return deleted
