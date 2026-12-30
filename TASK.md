# Project Living State Tracker (TASK.md)

> [!NOTE]
> **Назначение файла:** Живой журнал состояния проекта GropPeek для сквозной памяти между сессиями Antigravity и Codex.

## 1. Project Health & Stage
- **Current Phase:** MVP Complete & Published
- **Status:** Green (`ruff`, `mypy --strict`, `pytest`, `--smoke-test`)
- **Last Updated:** 2026-12-30 12:41
- **Active Branch:** `main`

## 2. Completed Milestones
- Согласованы все требования в рамках `/grill-me` (захват, оверлей, параллельный запуск, пресеты, модели, хоткей, история, автозапуск, публичный репозиторий `Gupkagrop/GropPeek`).
- Инициализирован проект на Python 3.14 + `uv` + PySide6 6.12.1 + `mss` 10.2.0 и проектный харнесс (`AGENTS.md`, `TASK.md`, `.gitignore`, `.antigravityignore`, `.repomixignore`, `.env.example`, `LICENSE`, `README.md`).
- Реализованы модули ядра (`config`, `history`, `capture`, `cli_runner`, `hotkey`, `autostart`) и UI (`theme`, `overlay`, `region_selector`, `settings_dialog`, `tray`, `app`).
- Написаны и пройдены 23 теста (`pytest`), статическая проверка (`mypy --strict`, `ruff check`, `ruff format --check`) и smoke-запуск (`uv run grop-peek --smoke-test`).

## 3. Active Task (Current Focus)
- **Feature:** Аудит `.gitignore`/секретов и публикация `Gupkagrop/GropPeek` на GitHub
- **Target Files:**
  - `src/grop_peek/`
  - `tests/`
  - `README.md`
- **Expected Outcome:** Публичный репозиторий `https://github.com/Gupkagrop/GropPeek` с описанием, топиками, MIT LICENSE и зелёным `main`.
- **Last Actual Check:** `ruff`, `mypy --strict` (20 файлов), `pytest` (23 passed in 0.07s), `uv run grop-peek --smoke-test` — 0 ошибок (после переноса длинной строки в `app.py` выполняется повторная проверка `ruff`).
- **Still to Verify:** Живой end-to-end вызов `agy` и `codex` на реальном скриншоте (по желанию пользователя), метаданные GitHub-репозитория.
- **Verification Plan:** `uv run ruff check src tests; uv run ruff format --check src tests; uv run mypy src tests; uv run pytest -x; uv run grop-peek --smoke-test`

## 4. Next Immediate Steps (Backlog)
- [ ] Проверить живой захват экрана и реальные ответы `gemini-helium-medium` и `gpt-6.1-terra` в интерактивном запуске `uv run grop-peek`.
- [ ] При необходимости добавить сборку в единый `.exe` (PyInstaller) и глобальную кнопку отмены.

## 5. Architectural Decisions & Blockers
- **Decisions Log:**
  - `2026-12-30`: Выбран стек Python 3.14 + `uv` + PySide6 + `mss` + Win32 `RegisterHotKey`.
  - `2026-12-30`: Модели по умолчанию: `agy` → `gemini-helium-medium` (`medium`), `codex` → `gpt-6.1-terra` (`medium`).
  - `2026-12-30`: `codex exec` вызывается с `-` (промпт через `stdin`), `--ephemeral`, `-s read-only`, `-o <tmp>` — без искажения кириллицы и переносов строк в `cmd.exe`.
  - `2026-12-30`: `agy` вызывается с `--print`, `--disable-slash-commands`, `--add-dir <temp_dir>`, `--output-format text`; постобработка удаляет префикс `"Субагент"` и извлекает строку `Ответ: ...`.
- **Known Blockers / Warnings:**
  - Нет.
