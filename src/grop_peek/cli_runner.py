"""Запуск agy CLI и codex CLI, отмена по таймауту и нормализация ответов."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Literal

from grop_peek.config import CliProviderConfig
from grop_peek.history import ProviderResult

ProviderName = Literal["agy", "codex"]

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_SUBAGENT_PREFIX_RE = re.compile(r"^\s*субагент[\s,.:;\-–—]*", re.IGNORECASE)
_ANSWER_LINE_RE = re.compile(r"(?im)^\s*(?:[*_`>\-]+\s*)?(ответ\s*:\s*.+?)\s*$")
_ANSWER_ANY_RE = re.compile(r"(?i)(ответ\s*:\s*[^\r\n]+)")
_POLL_INTERVAL_SEC = 0.1


def _windows_creation_flags() -> int:
    if sys.platform == "win32":
        return int(getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return 0


def resolve_agy_binary() -> str | None:
    """Находит исполняемый файл agy CLI."""
    override = os.environ.get("GROP_PEEK_AGY_PATH", "").strip()
    if override and Path(override).exists():
        return override
    return shutil.which("agy")


def resolve_codex_binary() -> str | None:
    """Находит исполняемый файл codex CLI (предпочитая .cmd на Windows)."""
    override = os.environ.get("GROP_PEEK_CODEX_PATH", "").strip()
    if override and Path(override).exists():
        return override
    if sys.platform == "win32":
        cmd = shutil.which("codex.cmd")
        if cmd:
            return cmd
    return shutil.which("codex")


def build_image_prompt(user_prompt: str, image_path: Path, include_path: bool) -> str:
    """Собирает итоговый промпт с требованием формата `Ответ: ...`."""
    base = user_prompt.strip()
    if "ответ:" not in base.lower():
        base = f"{base}\nОтвечай строго одной строкой в формате: Ответ: <краткий ответ>."
    if include_path:
        posix_path = image_path.resolve().as_posix()
        return f"Изучи изображение по пути {posix_path}.\n{base}"
    return base


def build_agy_command(
    binary: str,
    image_path: Path,
    prompt: str,
    config: CliProviderConfig,
) -> list[str]:
    """Формирует аргументы запуска `agy` (`--print` должен идти строго перед промптом)."""
    full_prompt = build_image_prompt(prompt, image_path, include_path=True)
    return [
        binary,
        "--model",
        config.model,
        "--effort",
        config.effort,
        "--disable-slash-commands",
        "--add-dir",
        str(image_path.resolve().parent),
        "--print-timeout",
        f"{config.timeout_seconds}s",
        "--output-format",
        "text",
        "--print",
        full_prompt,
    ]


def build_codex_command(
    binary: str,
    image_path: Path,
    output_path: Path,
    config: CliProviderConfig,
) -> list[str]:
    """Формирует аргументы запуска `codex exec` (промпт передаётся через stdin `-`)."""
    return [
        binary,
        "exec",
        "-m",
        config.model,
        "-c",
        f'model_reasoning_effort="{config.effort}"',
        "-s",
        "read-only",
        "--ephemeral",
        "--skip-git-repo-check",
        "--color",
        "never",
        "-i",
        str(image_path.resolve()),
        "-o",
        str(output_path),
        "-",
    ]


def normalize_answer(raw_text: str) -> str:
    """Очищает вывод CLI и приводит ответ к компактному формату `Ответ: ...`."""
    cleaned = _ANSI_RE.sub("", raw_text).strip()
    if not cleaned:
        return "Ответ: (пустой ответ)"

    cleaned = _SUBAGENT_PREFIX_RE.sub("", cleaned).strip()
    match_line = _ANSWER_LINE_RE.search(cleaned)
    if match_line:
        candidate = match_line.group(1).strip().strip("*_`")
        return re.sub(r"^ответ\s*:\s*", "Ответ: ", candidate, flags=re.IGNORECASE)

    match_any = _ANSWER_ANY_RE.search(cleaned)
    if match_any:
        candidate = match_any.group(1).strip().strip("*_`")
        return re.sub(r"^ответ\s*:\s*", "Ответ: ", candidate, flags=re.IGNORECASE)

    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    summary = " ".join(lines)
    if len(summary) > 260:
        summary = summary[:257].rstrip() + "…"
    return f"Ответ: {summary}"


def _terminate_process(proc: subprocess.Popen[str]) -> None:
    """Завершает процесс (на Windows вместе с дочерними процессами)."""
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_windows_creation_flags(),
            check=False,
        )
        return
    proc.terminate()
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()


def _wait_process(
    proc: subprocess.Popen[str],
    timeout_seconds: int,
    cancel_event: threading.Event | None,
) -> tuple[str, str, str | None]:
    deadline = time.monotonic() + max(5, timeout_seconds)
    while proc.poll() is None:
        if cancel_event is not None and cancel_event.is_set():
            _terminate_process(proc)
            proc.communicate()
            return "", "", "Запрос отменён"
        if time.monotonic() >= deadline:
            _terminate_process(proc)
            proc.communicate()
            return "", "", f"Таймаут ({timeout_seconds} с)"
        time.sleep(_POLL_INTERVAL_SEC)
    stdout, stderr = proc.communicate()
    return stdout or "", stderr or "", None


def _extract_error(returncode: int, stderr: str, stdout: str) -> str:
    detail = stderr.strip() or stdout.strip() or f"Код выхода {returncode}"
    detail = _ANSI_RE.sub("", detail)
    first_line = detail.splitlines()[0].strip()
    if len(first_line) > 160:
        return first_line[:157] + "…"
    return first_line


def run_provider(
    provider: ProviderName,
    image_path: Path,
    prompt: str,
    config: CliProviderConfig,
    cancel_event: threading.Event | None = None,
) -> ProviderResult:
    """Выполняет запрос к agy или codex и возвращает нормализованный результат."""
    started = time.monotonic()
    binary = resolve_agy_binary() if provider == "agy" else resolve_codex_binary()
    if not binary:
        return ProviderResult(
            provider=provider,
            model=config.model,
            ok=False,
            text="",
            duration_ms=0,
            error=f"{provider} CLI не найден в PATH",
        )

    codex_out: Path | None = None
    stdin_payload: str | None = None
    try:
        if provider == "agy":
            cmd = build_agy_command(binary, image_path, prompt, config)
        else:
            fd, out_name = tempfile.mkstemp(prefix="grop_peek_codex_", suffix=".txt")
            os.close(fd)
            codex_out = Path(out_name)
            cmd = build_codex_command(binary, image_path, codex_out, config)
            stdin_payload = build_image_prompt(prompt, image_path, include_path=False)

        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE if stdin_payload is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_windows_creation_flags(),
        )
        if stdin_payload is not None and proc.stdin is not None:
            try:
                proc.stdin.write(stdin_payload)
            finally:
                proc.stdin.close()
        stdout, stderr, wait_error = _wait_process(proc, config.timeout_seconds, cancel_event)
        elapsed_ms = int((time.monotonic() - started) * 1000)

        if wait_error is not None:
            return ProviderResult(provider, config.model, False, "", elapsed_ms, wait_error)

        if proc.returncode != 0:
            return ProviderResult(
                provider,
                config.model,
                False,
                "",
                elapsed_ms,
                _extract_error(proc.returncode, stderr, stdout),
            )

        raw = stdout
        if codex_out is not None and codex_out.exists():
            file_text = codex_out.read_text(encoding="utf-8", errors="replace").strip()
            if file_text:
                raw = file_text

        return ProviderResult(
            provider=provider,
            model=config.model,
            ok=True,
            text=normalize_answer(raw),
            duration_ms=elapsed_ms,
        )
    except OSError as exc:
        elapsed_ms = int((time.monotonic() - started) * 1000)
        return ProviderResult(provider, config.model, False, "", elapsed_ms, str(exc))
    finally:
        if codex_out is not None:
            codex_out.unlink(missing_ok=True)
