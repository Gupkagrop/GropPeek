"""Скрипт воспроизводимой сборки исполняемого файла GropPeek через PyInstaller."""

from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENTRYPOINT = PROJECT_ROOT / "src" / "grop_peek" / "__main__.py"
ICON_PATH = PROJECT_ROOT / "assets" / "grop_peek.ico"
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_DIR = PROJECT_ROOT / "build" / "pyinstaller"
APP_NAME = "GropPeek"
SMOKE_TIMEOUT_SECONDS = 20

EXCLUDED_PYSIDE6_MODULES: tuple[str, ...] = (
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtQuick",
    "PySide6.QtQml",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtDesigner",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
)


@dataclass(frozen=True)
class BuildOptions:
    """Параметры запуска сборки исполняемого файла."""

    onedir: bool
    skip_smoke: bool


def parse_args(argv: Sequence[str] | None = None) -> BuildOptions:
    """Разбирает аргументы командной строки."""
    parser = argparse.ArgumentParser(
        description="Сборка GropPeek.exe через PyInstaller с исключением лишних модулей PySide6.",
    )
    parser.add_argument(
        "--onedir",
        action="store_true",
        help="Собрать каталог вместо одного файла (--onedir) для более быстрого запуска.",
    )
    parser.add_argument(
        "--skip-smoke",
        action="store_true",
        help="Пропустить запуск --smoke-test после завершения сборки.",
    )
    args = parser.parse_args(argv)
    return BuildOptions(
        onedir=bool(args.onedir),
        skip_smoke=bool(args.skip_smoke),
    )


def build_pyinstaller_command(onedir: bool) -> list[str]:
    """Формирует список аргументов для запуска PyInstaller."""
    bundle_flag = "--onedir" if onedir else "--onefile"
    command: list[str] = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconsole",
        bundle_flag,
        "--name",
        APP_NAME,
        "--clean",
        "--noconfirm",
        "--paths",
        str(PROJECT_ROOT / "src"),
        "--distpath",
        str(DIST_DIR),
        "--workpath",
        str(BUILD_DIR),
        "--specpath",
        str(BUILD_DIR),
        "--hidden-import",
        "mss.windows",
        "--collect-submodules",
        "mss",
    ]
    for module in EXCLUDED_PYSIDE6_MODULES:
        command.extend(("--exclude-module", module))
    if ICON_PATH.is_file():
        command.extend(("--icon", str(ICON_PATH)))
    command.append(str(ENTRYPOINT))
    return command


def resolve_executable_path(onedir: bool) -> Path:
    """Возвращает ожидаемый путь к собранному исполняемому файлу."""
    exe_name = f"{APP_NAME}.exe" if sys.platform == "win32" else APP_NAME
    if onedir:
        return DIST_DIR / APP_NAME / exe_name
    return DIST_DIR / exe_name


def run_smoke_test(exe_path: Path, timeout_seconds: int = SMOKE_TIMEOUT_SECONDS) -> int:
    """Запускает smoke-тест собранного исполняемого файла."""
    print(f"Запуск smoke-теста: {exe_path} --smoke-test (таймаут {timeout_seconds} с)...")
    try:
        completed = subprocess.run(
            [str(exe_path), "--smoke-test"],
            cwd=PROJECT_ROOT,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print(
            f"Ошибка: smoke-тест не завершился за {timeout_seconds} с.",
            file=sys.stderr,
        )
        return 1

    print(f"Smoke-тест завершился с кодом выхода: {completed.returncode}")
    return completed.returncode


def main(argv: Sequence[str] | None = None) -> int:
    """Точка входа скрипта сборки исполняемого файла."""
    options = parse_args(argv)

    if importlib.util.find_spec("PyInstaller") is None:
        print(
            "PyInstaller не установлен в текущем окружении. Выполните: uv sync --group build",
            file=sys.stderr,
        )
        return 1

    if not ENTRYPOINT.is_file():
        print(f"Ошибка: не найдена точка входа {ENTRYPOINT}.", file=sys.stderr)
        return 1

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    command = build_pyinstaller_command(onedir=options.onedir)
    print("Запуск сборки PyInstaller...")
    build_result = subprocess.run(command, cwd=PROJECT_ROOT, check=False)
    if build_result.returncode != 0:
        print(
            f"Ошибка: сборка PyInstaller завершилась с кодом {build_result.returncode}.",
            file=sys.stderr,
        )
        return build_result.returncode

    exe_path = resolve_executable_path(onedir=options.onedir)
    if not exe_path.is_file():
        print(f"Ошибка: не найден собранный файл {exe_path}.", file=sys.stderr)
        return 1

    size_mb = exe_path.stat().st_size / (1024 * 1024)
    print(f"Сборка готова: {exe_path} ({size_mb:.2f} МБ)")

    if options.skip_smoke:
        print("Smoke-тест пропущен (--skip-smoke).")
        return 0

    return run_smoke_test(exe_path)


if __name__ == "__main__":
    raise SystemExit(main())
