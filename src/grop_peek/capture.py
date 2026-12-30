"""Захват экрана и области во временные PNG-файлы с безопасной очисткой."""

from __future__ import annotations

import contextlib
import tempfile
import uuid
from pathlib import Path
from typing import Any

import mss
import mss.tools

TEMP_DIR_NAME = "grop_peek"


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


def capture_active_monitor(cursor_pos: tuple[int, int]) -> Path:
    """Делает скриншот монитора, на котором сейчас расположен курсор."""
    target = create_temp_screenshot_path()
    with mss.mss() as sct:
        monitor = _pick_monitor(list(sct.monitors), cursor_pos)
        return _save_grab(sct, monitor, target)


def capture_region(left: int, top: int, width: int, height: int) -> Path:
    """Делает скриншот заданной прямоугольной области."""
    if width <= 0 or height <= 0:
        raise ValueError("Ширина и высота области должны быть положительными.")
    target = create_temp_screenshot_path()
    region = {"left": left, "top": top, "width": width, "height": height}
    with mss.mss() as sct:
        return _save_grab(sct, region, target)


def safe_delete_file(path: Path | None) -> None:
    """Тихо удаляет временный файл, если он существует."""
    if path is None:
        return
    with contextlib.suppress(OSError):
        path.unlink(missing_ok=True)
