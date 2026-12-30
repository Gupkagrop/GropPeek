# Project Living State Tracker (TASK.md)

> [!NOTE]
> **Назначение файла:** Живой журнал состояния проекта GropPeek для сквозной памяти между сессиями Antigravity и Codex.

## 1. Project Health & Stage
- **Current Phase:** v0.4 Complete, Verified & Packaged
- **Status:** Green (`ruff`, `mypy --strict`, `pytest` 98/98, `grop-peek --smoke-test`, `GropPeek.exe` 46.13 MB, smoke OK)
- **Last Updated:** 2026-12-30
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

- **v0.3 (Wave 1 + Wave 2 + Wave 3 fix):**
  - Wave 1 (`779f90d`, `97e2bf5`, `c3de18c`, `b085b56`): `autostart.py` (`sys.frozen`), `capture.py` (`mss.MSS()`, `get_cursor_physical_pos`, `clamp_region_to_bounds`, `cleanup_stale_screenshots`), `config.py` (миграция v0.1), `history.py` (`merge_from_disk`), `consensus.py`, `cli_runner.py`, HiDPI `RegionSelector`, `overlay.py` (`update_source_and_focus_followup`, `mark_provider_cancelled`, безопасные `http`/`https`-ссылки), сохранение буфера в `clipboard_input.py`, правки `history_dialog.py` и `settings_dialog.py`, версия `0.3.0`, локальный скил `pytest-coverage` (`458933e`).
  - Wave 2 (`562a364`): `output_format` в `_ActiveSession` (авто-`detailed` для `custom_prompt`), IPC wake-up `OPEN_PALETTE` через `QLocalServer`, `cleanup_stale_screenshots()` при старте, `get_cursor_physical_pos()` для `capture_active_monitor`, задержка 90 мс для буфера, отмена провайдеров в `race`, лимит 5 кадров в `+ Скрин` с сохранением ответов и фокусом follow-up, скрытие follow-up/`+ Скрин` для истории, `merge_from_disk()` при включении `persist_history`, удаление избыточного `load()`.
  - Wave 3 (`1dd6bbc`, по находкам `v03-verifier`): сброс `_hovered = False` в `hideEvent()`/`show_loading()`/`dismiss()`, проверка `isValid()` + `host()` в `is_safe_external_url()`, per-socket `buffer`/`triggered` (лимит 256 байт) в `_attach_socket()`, YAML frontmatter на строке 1 в `.agents/skills/pytest-coverage/SKILL.md`.

- **v0.4 (строгий матово-дымчатый тактильный UI «Matte Smoked Instrument»):**
  - `ui/effects.py`: `SHADOW_MARGIN = 12`, `apply_win11_dark_titlebar()` (Win11 DWM dark mode + round corners + slate border), `paint_glass_shell()` (6-step ambient shadow, smoked glass gradient, atmospheric refraction, specular sheen, inner bevel rim), `paint_tactile_card()` (micro-shadow, bevel, luminous arrival sweep), `GlassEntranceAnimator` (`windowOpacity` + internal `float_offset` без изменения `pos()`), `GlassShimmerBar` (aurora shimmer bar, автоостановка в `hideEvent`), `StatusJewel` (физический стеклянный LED с пульсацией только в `loading`/`judge`).
  - `ui/theme.py`: тактильные QSS-токены (`TACTILE_BTN_QSS`, `TACTILE_PRIMARY_BTN_QSS`, `TACTILE_PILL_BTN_QSS`, `TACTILE_ICON_BTN_QSS`, `TACTILE_INPUT_QSS`, `TACTILE_COMBO_QSS`, `TACTILE_SCROLLBAR_QSS`, `TRAY_MENU_QSS`), обновлённая `DIALOG_QSS` (глянцевый ползунок, выпуклые кнопки, углублённые поля) и программные векторные иконки (`build_app_icon`, `build_pin_icon`, `build_close_icon`, `build_send_icon`, `build_copy_icon`, `build_plus_frame_icon`, `build_judge_icon`).
  - `ui/overlay.py`: 2-строчная шапка (нулевое обрезание русских бейджей), `widget.hide()` + `setParent(None)` в `_clear_cards`/`_clear_judge_card` (устранено фантомное наложение), `StatusJewel`, световой свайп прибытия ответа, `GlassShimmerBar`, ручка перетаскивания, векторные иконки.
  - `ui/action_palette.py`, `ui/multi_shot_bar.py`, `ui/region_selector.py`, `ui/settings_dialog.py`, `ui/history_dialog.py`, `ui/tray.py`: единый полупрозрачный тактильный стиль, плавные появления, пульсация счётчика серии, угловые L-скобы и стеклянная пилюля размеров в селекторе, Win11 DWM chrome для диалогов и дымчатое меню трея.
  - Тесты (`tests/test_ui_widgets.py`): проверки аниматоров, остановки циклов, DWM-гардов, векторных иконок и offscreen `grab()`-рендера всех окон.
  - Hardening (`tests/conftest.py`, `ui/effects.py`, `app.py`): единая session-фикстура `qapp` с очисткой top-level виджетов и `DeferredDelete` (устранено падение PySide6/shiboken6 при выходе из pytest), `ctypes.wintypes.HWND` + пропуск `offscreen` в `apply_win11_dark_titlebar()` и `removeNativeEventFilter()` в `shutdown()`.
  - Полировка стиля (`Matte Smoked Instrument`): убран неоново-голубой глянец и ореолы; переход на нейтральное матово-дымчатое графитовое стекло, тонкие 1px фаски, платиновые монохромные CTA-клавиши, серебристый `GlassShimmerBar` (3 px), приглушённые `StatusJewel` (10×10) и строгий видоискатель `RegionSelector`.
  - Иконка `.exe` (`assets/grop_peek.ico`, `scripts/build_exe.py`): сгенерирована Nano Banana в стиле `Matte Smoked Instrument`, вырезана с прозрачными скруглёнными углами в мультиразмерный ICO (16/24/32/48/64/256 px) и подключена через `--icon`.

## 3. Active Task (Current Focus)
- **Feature:** Релиз GropPeek v0.4.0 завершён, проверен тестами, визуальным рендером и пересборкой `.exe`.
- **Review Commit:** `1dd6bbc`
- **Last Actual Check:** 2026-12-30 — `ruff check`, `ruff format --check` (30 files), `mypy --strict` (30 files), `pytest -x` (93 passed), `uv run grop-peek --smoke-test` (exit 0), read-only миграция реального `%APPDATA%\GropPeek\settings.json` (6 пресетов, сохранены `region`/`cursor`/`low`/`gemini-helium`/`gpt-6.1-terra`), `dist/GropPeek.exe` (46.11 MB, `--smoke-test` exit 0), `AGENTS.md` (43 строки).
- **Still to Verify:** Ручной интерактивный прогон хоткеев и UI на реальном рабочем столе (если понадобится пользователю).

## 4. Next Immediate Steps (Backlog)
- [ ] Опционально: добавить переключатель маскирования чувствительного буфера в `history.json`.

## 5. Architectural Decisions & Blockers
- **Decisions Log:**
  - `2026-12-30`: История хранится в атомарном `history.json` без SQLite (проще, переносимее, мгновенный поиск в памяти).
  - `2026-12-30`: Устранён deadlock пайпов Windows (>4 КБ) в `cli_runner._wait_process` — зафиксировано в `AGENTS.md` и тестом на 120 КБ.
  - `2026-12-30`: Сборка `.exe` вынесена в PEP 735 группу `build` (`pyinstaller>=6.22.3`).
- **Known Blockers / Warnings:**
  - Нет.
