# Project Operational Guidelines (AGENTS.md)

> [!NOTE]
> **Назначение файла:** Компактная проектная карта ($\le 80$ строк) для Antigravity и Codex: точные команды сенсоров, границы слоёв, грабли и правила перед коммитом.

## 1. Project & Stack
- **Project:** GropPeek (`Gupkagrop/GropPeek`)
- **Platform & Stack:** Windows 11 desktop tray utility, Python 3.14, PySide6 (Qt 6), `mss`, Win32 `RegisterHotKey`
- **Package Manager:** `uv` (`pyproject.toml` + `uv.lock`)

## 2. Exact Commands (Deterministic Sensors)
- **Install:** `uv sync`
- **Run app:** `uv run grop-peek` (or `uv run python -m grop_peek`)
- **Build .exe:** `uv sync --group build` then `uv run python scripts/build_exe.py`
- **Targeted Test:** `uv run pytest tests/test_cli_runner.py -x`
- **Full Test:** `uv run pytest -x`
- **Lint & Format:** `uv run ruff check src tests` and `uv run ruff format --check src tests`
- **Typecheck:** `uv run mypy src tests`

## 3. Architecture Boundaries & Docs Map
- **Layers (forward-only):** `config` / `history` -> `capture` / `cli_runner` / `autostart` / `hotkey` / `consensus` -> `ui` -> `app`
- No Qt imports in `config.py`, `history.py`, `capture.py`, `cli_runner.py`, `autostart.py`, or `consensus.py`.
- **UI & Build:** `ui/` holds `effects`, `overlay`, `tray`, `settings_dialog`, `region_selector`, `action_palette`, `clipboard_input`, `multi_shot_bar`, `history_dialog`, `theme`; `scripts/build_exe.py` builds Windows `.exe`.
- **Local Skills:** `.agents/skills/modern-python`, `.agents/skills/python-pro`.
- **State & Docs:** `TASK.md`, `README.md`, `.env.example`.

## 4. Session Orientation
1. Run `git status` and `git log -n 5 --oneline`.
2. Read `TASK.md`.
3. Use targeted search (`rg` / `Select-String`) and sliced reads.

## 5. Gotchas, Ratchet & Do-Not-Touch
- **Windows CLI resolution:** `codex` resolves to `.ps1`/`.cmd` in npm global dir; prefer `codex.cmd` or `shutil.which` with `CREATE_NO_WINDOW`.
- **`agy` CLI prefix & `--print`:** `agy --print` consumes the immediately following argument as its prompt — always place `"--print", full_prompt` last. Also strip any leading `"Субагент"` prefix when extracting `Ответ: ...`.
- **Temp screenshots:** Keep session PNGs alive while the overlay is open (follow-up, judge, `+ Скрин`), and delete via `safe_delete_files` on dismiss, new capture, or `shutdown()`.
- **Subprocess pipe drain:** Never poll `proc.poll()` on piped subprocesses without draining `stdout`/`stderr` (Windows ~4 KB pipe buffer deadlocks); use `proc.communicate(input=..., timeout=...)` in a cancel/deadline loop.
- **Qt DIP vs `mss` physical px:** `QCursor.pos()` and Qt geometries use DIPs; use `get_cursor_physical_pos()` for `capture_active_monitor()` and `logical_rect_to_physical()` in `RegionSelector`.
- **Frozen autostart:** `autostart.build_launch_command()` must check `sys.frozen` and omit `-m grop_peek` for PyInstaller `.exe`.
- **Do-Not-Touch:** `uv.lock` (edit only via `uv add`/`uv remove`).

## 6. Pre-Commit Gate
- Run `uv run ruff check src tests`, `uv run mypy src tests`, and `uv run pytest -x`.
- Update `TASK.md` and commit with a Russian Conventional Commit (`feat: ...`, `fix: ...`).
