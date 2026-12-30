# Project Living State Tracker (TASK.md)

> [!NOTE]
> **Назначение файла:** Живой журнал состояния проекта GropPeek для сквозной памяти между сессиями Antigravity и Codex.

## 1. Project Health & Stage
- **Current Phase:** v0.2 Complete, Verified & Packaged
- **Status:** Green (`ruff`, `mypy --strict`, `pytest` 55/55, live E2E `agy`+`codex`, `GropPeek.exe` 46.09 MB)
- **Last Updated:** 2026-12-30 13:26
- **Active Branch:** `main`

## 2. Completed Milestones
- **v0.1:** MVP захвата экрана/области, параллельного запуска `agy` + `codex`, нормализации `Ответ: ...`, оверлея, трея, настроек, `GropPeek.bat`, харнесса и публикации `Gupkagrop/GropPeek`.
- **Локальные скилы:** Установлены и зафиксированы в `.agents/skills/` проверенные `modern-python` (`trailofbits/skills@c8b88217`) и `python-pro` (`jeffallan/claude-skills@2a775921`).
- **v0.2 (через `/swarm`):**
  - `config.py`: форматы `short` / `detailed` / `raw`, режимы `parallel` / `race` / `fallback` / `agy_only` / `codex_only`, 6 пресетов (добавлены `Объясни подробно` и `OCR / Текст`), 4 глобальных хоткея + хоткеи пресетов, `exclude_from_capture`, `persist_history`, мягкая миграция `settings.json`.
  - `history.py`: атомарный `%APPDATA%\GropPeek\history.json` (без SQLite, только текст, лимит 200), поиск, фильтр, удаление, экспорт в Markdown.
  - `consensus.py`: локальная оценка согласия `match` / `mismatch` / `unknown` и промпт судье.
  - `capture.py`: захват активного окна через Win32 DWM bounds (`DWMWA_EXTENDED_FRAME_BOUNDS`), байты из буфера обмена, очистка серий PNG.
  - `hotkey.py`: нормализация, поиск конфликтов и `SetWindowDisplayAffinity` (`WDA_EXCLUDEFROMCAPTURE`).
  - `cli_runner.py`: `RequestPayload` (0..5 изображений, `<input_data>` защита от prompt injection, follow-up история, `short`/`detailed`/`raw`), неблокирующая дренировка пайпов (`proc.communicate(input=..., timeout=0.1)`), очистка футера `Применённые скилы:`, лимит 20 000 символов для `agy` argv.
  - `ui/`: новые `clipboard_input.py`, `action_palette.py`, `multi_shot_bar.py`, `history_dialog.py`; обновлённые `overlay.py` (Markdown, копирование кода, drag, Pin, follow-up, судья, `WDA_EXCLUDEFROMCAPTURE`), `settings_dialog.py` (4 вкладки), `tray.py`, `theme.py`.
  - `app.py`: мульти-хоткеи, `race`/`fallback`/`parallel`/одиночный режимы, автокопирование, `_ActiveSession` с сохранением PNG до закрытия оверлея и безопасной отложенной очисткой (`_deferred_cleanup`), фолбэк провайдера-судьи, защита `history.add` от `OSError`.
  - `scripts/build_exe.py`: сборка автономного `dist/GropPeek.exe` (PyInstaller `--noconsole --onefile`, 46.09 MB).

## 3. Active Task (Current Focus)
- **Feature:** Релиз GropPeek v0.2 завершён и прошёл кросс-модельную верификацию (`Claude Sonnet 5.5 (High)`).
- **Review Commit:** `88eb69e`
- **Last Actual Check:** 2026-12-30 — `ruff check`, `ruff format --check` (27 files), `mypy --strict` (27 files), `pytest -x` (55 passed), `uv run grop-peek --smoke-test` (exit 0), живые E2E (`agy short`, `codex short`, `agy detailed`), `dist/GropPeek.exe` (46.09 MB, `--smoke-test` exit 0).
- **Still to Verify:** Ручной интерактивный прогон хоткеев и UI на реальном рабочем столе (если понадобится пользователю).

## 4. Next Immediate Steps (Backlog)
- [ ] Опционально: при включении `persist_history` в настройках аккуратно сливать in-memory историю с существующим `history.json` вместо перезаписи.
- [ ] Опционально: добавить переключатель маскирования чувствительного буфера в `history.json`.

## 5. Architectural Decisions & Blockers
- **Decisions Log:**
  - `2026-12-30`: История хранится в атомарном `history.json` без SQLite (проще, переносимее, мгновенный поиск в памяти).
  - `2026-12-30`: Устранён deadlock пайпов Windows (>4 КБ) в `cli_runner._wait_process` — зафиксировано в `AGENTS.md` и тестом на 120 КБ.
  - `2026-12-30`: Сборка `.exe` вынесена в PEP 735 группу `build` (`pyinstaller>=6.22.3`).
- **Known Blockers / Warnings:**
  - Нет.
