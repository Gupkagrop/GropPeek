"""Юнит-тесты формирования команды автозапуска Windows."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from grop_peek.autostart import build_launch_command


def test_build_launch_command_frozen_exe(monkeypatch: pytest.MonkeyPatch) -> None:
    exe_path = r"C:\Apps\GropPeek\GropPeek.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", exe_path)

    command = build_launch_command()
    assert command == f'"{Path(exe_path)}"'
    assert "-m grop_peek" not in command


def test_build_launch_command_prefers_pythonw(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    python_exe = tmp_path / "python.exe"
    pythonw_exe = tmp_path / "pythonw.exe"
    python_exe.write_bytes(b"")
    pythonw_exe.write_bytes(b"")

    monkeypatch.setattr(sys, "frozen", False, raising=False)
    monkeypatch.setattr(sys, "executable", str(python_exe))

    assert build_launch_command() == f'"{pythonw_exe}" -m grop_peek'


def test_build_launch_command_falls_back_to_python(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    python_exe = tmp_path / "python.exe"
    python_exe.write_bytes(b"")

    monkeypatch.setattr(sys, "frozen", False, raising=False)
    monkeypatch.setattr(sys, "executable", str(python_exe))

    assert build_launch_command() == f'"{python_exe}" -m grop_peek'
