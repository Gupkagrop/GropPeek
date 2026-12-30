"""Юнит-тесты сборки команд CLI и нормализации ответов в формат `Ответ: ...`."""

from __future__ import annotations

from pathlib import Path

from grop_peek.cli_runner import (
    build_agy_command,
    build_codex_command,
    build_image_prompt,
    normalize_answer,
)
from grop_peek.config import CliProviderConfig


def test_normalize_answer_strips_subagent_and_extracts_line() -> None:
    raw = "Субагент\n\nЯ проанализировал экран.\nОтвет: Вариант B (42)\nСпасибо!"
    assert normalize_answer(raw) == "Ответ: Вариант B (42)"


def test_normalize_answer_strips_ansi_and_markdown() -> None:
    raw = "\x1b[32m**ответ: синяя кнопка**\x1b[0m"
    assert normalize_answer(raw) == "Ответ: синяя кнопка"


def test_normalize_answer_wraps_plain_response() -> None:
    assert normalize_answer("Субагент 42") == "Ответ: 42"


def test_normalize_answer_handles_empty() -> None:
    assert normalize_answer("   \n\t  ") == "Ответ: (пустой ответ)"


def test_build_image_prompt_enforces_format() -> None:
    prompt = build_image_prompt("Что на картинке?", Path("C:/tmp/shot.png"), include_path=True)
    assert "shot.png" in prompt
    assert "Ответ:" in prompt


def test_build_agy_command_contains_model_effort_and_add_dir(tmp_path: Path) -> None:
    shot = tmp_path / "shot.png"
    cfg = CliProviderConfig(
        enabled=True, model="gemini-helium-medium", effort="medium", timeout_seconds=45
    )
    cmd = build_agy_command("agy.exe", shot, "Тест", cfg)
    assert cmd[0] == "agy.exe"
    assert "--print" in cmd
    print_idx = cmd.index("--print")
    assert print_idx == len(cmd) - 2
    assert not cmd[print_idx + 1].startswith("-")
    assert "shot.png" in cmd[print_idx + 1]
    assert "gemini-helium-medium" in cmd
    assert "medium" in cmd
    assert "--add-dir" in cmd
    assert str(tmp_path.resolve()) in cmd
    assert "45s" in cmd


def test_build_codex_command_uses_stdin_and_ephemeral(tmp_path: Path) -> None:
    shot = tmp_path / "shot.png"
    out = tmp_path / "out.txt"
    cfg = CliProviderConfig(
        enabled=True, model="gpt-6.1-terra", effort="medium", timeout_seconds=60
    )
    cmd = build_codex_command("codex.cmd", shot, out, cfg)
    assert cmd[:2] == ["codex.cmd", "exec"]
    assert "gpt-6.1-terra" in cmd
    assert 'model_reasoning_effort="medium"' in cmd
    assert "--ephemeral" in cmd
    assert "--skip-git-repo-check" in cmd
    assert "-i" in cmd
    assert "-o" in cmd
    assert cmd[-1] == "-"
