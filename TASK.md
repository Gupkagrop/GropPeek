# Project Living State Tracker (TASK.md)

> [!NOTE]
> **Назначение файла:** Живой журнал состояния проекта GropPeek для сквозной памяти между сессиями Antigravity и Codex.

## 1. Project Health & Stage
- **Current Phase:** GropPeek v0.2 — Orchestration & Docs (`app-wire`)
- **Status:** Wave 1 merged; Wave 2 (`app-wire` + `ui-upgrade`) in integration
- **Last Updated:** 2026-12-30
- **Active Branch:** `swarm-app-wire-0bf40684`

## 2. Completed Milestones
- **v0.1 MVP:** Реализованы базовые модули ядра и UI, 23 теста, публикация в `Gupkagrop/GropPeek`.
- **v0.2 Wave 1 (merged):**
  - Расширены `config.py`, `history.py` (`history.json`, поиск, удаление, экспорт Markdown) и добавлен `consensus.py`.
  - Расширены `capture.py` (активное окно, `save_image_bytes`), `hotkey.py` (конфликты, WDA-скрытие) и `cli_runner.py` (`RequestPayload`, `ConversationTurn`, форматы `short`/`detailed`/`raw`).
  - Добавлены виджеты `clipboard_input.py`, `action_palette.py`, `multi_shot_bar.py`, `history_dialog.py`.
  - Добавлен скрипт сборки `scripts/build_exe.py` и зависимость `pyinstaller` в группу `build`.
- **v0.2 Wave 2 (`app-wire`):**
  - Обновлён `src/grop_peek/app.py`: мульти-хоткеи, персистентная история, `_ActiveSession` с сохранением PNG до закрытия оверлея, режимы `parallel`/`race`/`fallback`/`agy_only`/`codex_only`, `auto_copy`, консенсус, судья, follow-up, серия снимков и `+ Скрин`, `ActionPalette`, буфер обмена, `HistoryDialog`, WDA-переключатель.
  - Актуализированы `AGENTS.md` ($\le 80$ строк), `README.md` и `TASK.md`.

## 3. Active Task (Current Focus)
- **Feature:** Интеграция Wave 2 (`ui-upgrade` + `app-wire`) и финальная проверка v0.2
- **Target Files:**
  - `src/grop_peek/app.py`
  - `AGENTS.md`
  - `README.md`
  - `TASK.md`
- **Expected Outcome:** Полная оркестрация GropPeek v0.2, готовая к слиянию с обновлёнными `overlay.py`, `settings_dialog.py` и `tray.py`.
- **Last Actual Check:** `ruff check`, `ruff format --check`, `py_compile` на `src/grop_peek/app.py` и проверка длины `AGENTS.md`.
- **Still to Verify:** Полные `uv run mypy src tests`, `uv run pytest -x`, `uv run grop-peek --smoke-test` и сборка `uv run python scripts/build_exe.py` после слияния `ui-upgrade` + `app-wire`.
- **Verification Plan:** `uv run ruff check src tests; uv run ruff format --check src tests; uv run mypy src tests; uv run pytest -x; uv run grop-peek --smoke-test`

## 4. Next Immediate Steps (Backlog)
- [ ] Слить `ui-upgrade` и `app-wire` в общую ветку и прогнать полный прогон датчиков (`ruff`, `mypy`, `pytest`, `--smoke-test`).
- [ ] Выполнить тестовую сборку `dist/GropPeek.exe` через `uv run python scripts/build_exe.py`.

## 5. Architectural Decisions & Blockers
- **Decisions Log:**
  - `2026-12-30`: Выбран стек Python 3.14 + `uv` + PySide6 + `mss` + Win32 `RegisterHotKey`.
  - `2026-12-30`: Модели по умолчанию: `agy` → `gemini-helium-medium` (`medium`), `codex` → `gpt-6.1-terra` (`medium`).
  - `2026-12-30`: `codex exec` вызывается с `-` (промпт через `stdin`), `--ephemeral`, `-s read-only`, `-o <tmp>` — без искажения кириллицы и переносов строк в `cmd.exe`.
  - `2026-12-30`: `agy` вызывается с `--print`, `--disable-slash-commands`, `--add-dir <temp_dir>`, `--output-format text`; постобработка удаляет префикс `"Субагент"`.
  - `2026-12-30`: Временные PNG-файлы сессии хранятся на диске, пока открыт оверлей (для follow-up, судьи и `+ Скрин`), и удаляются через `safe_delete_files` при закрытии оверлея, новом захвате или `shutdown()`.
- **Known Blockers / Warnings:**
  - Полная проверка `mypy` на `app.py` возможна после слияния с веткой `ui-upgrade` (контракты `AnswerOverlay`, `SettingsDialog`, `TrayController`).
