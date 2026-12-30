"""Управление автозапуском GropPeek в Windows (HKCU Run)."""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

from grop_peek import APP_NAME

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


def build_launch_command() -> str:
    """Формирует команду запуска: для frozen .exe без `-m grop_peek`, иначе через pythonw."""
    executable = Path(sys.executable)
    if getattr(sys, "frozen", False):
        return f'"{executable}"'
    pythonw = executable.with_name("pythonw.exe")
    runner = pythonw if pythonw.exists() else executable
    return f'"{runner}" -m grop_peek'


def is_autostart_enabled(app_name: str = APP_NAME) -> bool:
    """Проверяет, добавлен ли GropPeek в автозагрузку текущего пользователя."""
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, app_name)
            return bool(str(value).strip())
    except OSError:
        return False


def set_autostart(
    enabled: bool,
    command: str | None = None,
    app_name: str = APP_NAME,
) -> bool:
    """Включает или выключает запись автозапуска в реестре HKCU."""
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(
                    key, app_name, 0, winreg.REG_SZ, command or build_launch_command()
                )
            else:
                with contextlib.suppress(FileNotFoundError):
                    winreg.DeleteValue(key, app_name)
        return True
    except OSError:
        return False
