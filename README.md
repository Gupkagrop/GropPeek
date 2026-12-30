<div align="center">

# 👁️ GropPeek

**Мгновенный захват экрана, окна или текста по хоткею с ответами от `agy` CLI и `codex` CLI в плавающем оверлее**

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/UI-PySide6_(Qt_6)-41CD52?logo=qt&logoColor=white)
![Windows](https://img.shields.io/badge/Platform-Windows_11-0078D4?logo=windows&logoColor=white)
![uv](https://img.shields.io/badge/Package_Manager-uv-DE5FE9)
![License](https://img.shields.io/badge/License-MIT-blue)

</div>

## ✨ Возможности (v0.4)

- **Строгий полупрозрачный тактильный интерфейс («Matte Smoked Instrument»):** нейтральное матово-дымчатое стекло с мягкой тенью, тонкими фасками, графитовыми карточками, углублёнными полями ввода, монохромными клавишами-акцентами, сдержанными индикаторами `StatusJewel`, серебристым индикатором `GlassShimmerBar`, векторными иконками, тёмным DWM-хромом Win11 и тихими плавными анимациями.

- **Пять источников ввода:** весь текущий монитор, произвольная область, активное окно (`DwmGetWindowAttribute`), серия до 5 кадров (`MultiShotBar` / `+ Скрин`) и выделенный текст или изображение из буфера обмена (`Ctrl+C` + восстановление буфера).
- **Быстрая палитра действий (`ActionPalette`):** всплывающее меню возле курсора для выбора источника, пресета, собственного вопроса и режима выполнения; повторный запуск приложения будит открытый экземпляр через IPC и открывает палитру.
- **HiDPI и надёжность захвата:** корректный пересчёт Qt DIP в физические пиксели `mss` на смешанных DPI, обрезка границ окна по виртуальному экрану и автоочистка устаревших временных PNG при старте.
- **Режимы выполнения (`execution_mode`):**
  - `parallel` — одновременный запуск `agy` и `codex` с проверкой согласованности (`consensus`);
  - `race` — возврат первого успешного ответа с отменой и пометкой второго провайдера;
  - `fallback` — автоматический переход ко второму провайдеру при ошибке первого;
  - `agy_only` / `codex_only` — запуск только одного выбранного провайдера.
- **Консенсус и режим судьи:** автоматическая сверка кратких ответов провайдеров и кнопка запуска нейтрального судьи (`judge_provider`) для проверки расхождений.
- **Уточняющие вопросы (follow-up):** продолжение диалога прямо в оверлее с сохранением контекста и текущих скриншотов до закрытия окна; `+ Скрин` сохраняет ответы и фокусирует поле ввода (лимит 5 кадров).
- **Форматы вывода:** `short` (`Ответ: ...`), `detailed` (Markdown с блоками кода и безопасными `http`/`https`-ссылками) и `raw` (чистый текст/перевод/OCR без лишних пояснений), плюс авто-`detailed` для пользовательского вопроса и опция `auto_copy`.
- **Персистентная история (`history.json`):** сохранение до 200 записей на диск, слияние с диском при включении `persist_history`, окно `HistoryDialog` с поиском, фильтром по пресетам, повторным открытием в оверлее (без follow-up/`+ Скрин`) и экспортом в Markdown.
- **Приватность и удобство:** режим скрытия оверлея от захвата экрана (`SetWindowDisplayAffinity`), персональные хоткеи пресетов, автоудаление временных PNG-файлов и корректный автозапуск Windows (включая frozen `.exe`).

## ⌨️ Горячие клавиши по умолчанию

| Действие | Комбинация | Описание |
| :--- | :--- | :--- |
| Основной захват | `Ctrl+Alt+Q` | Снимок по выбранному в настройках режиму (`fullscreen` / `region` / `window`) |
| Быстрая палитра | `Ctrl+Alt+Space` | Открывает `ActionPalette` возле курсора |
| Текст / Буфер обмена | `Ctrl+Alt+E` | Копирует выделенный текст (`Ctrl+C`) или читает картинку/текст из буфера |
| Показать / скрыть оверлей | `Ctrl+Alt+H` | Скрывает открытый оверлей или повторно показывает последний ответ |
| Хоткеи пресетов | Настраиваются | Индивидуальная комбинация для быстрого запуска конкретного пресета |

## 🛠️ Стек технологий

- **Язык и менеджер:** Python 3.14, `uv`
- **Интерфейс:** PySide6 (Qt 6) — трей, оверлей, палитра действий, панель серии, диалог истории, настройки
- **Захват и Win32 API:** `mss`, `RegisterHotKey`, `SetWindowDisplayAffinity`, `SendInput`, `DwmGetWindowAttribute`
- **Сборка и проверки:** PyInstaller, `pytest`, `ruff`, `mypy --strict`

## 🚀 Быстрый старт

### Требования

- Windows 10/11
- Установленные и авторизованные `agy` CLI и/или `codex` CLI в `PATH`
- [`uv`](https://docs.astral.sh/uv/)

### Установка и запуск

Двойным кликом по [GropPeek.bat](GropPeek.bat) или из терминала:

```powershell
uv sync
uv run grop-peek
```

Или через модуль:

```powershell
uv run python -m grop_peek
```

### Сборка единого `.exe` (PyInstaller)

```powershell
uv sync --group build
uv run python scripts/build_exe.py
```

Скрипт соберёт `dist\GropPeek.exe` с исключением неиспользуемых модулей PySide6 и автоматически выполнит `--smoke-test` (поддерживаются флаги `--onedir` и `--skip-smoke`).

### Проверки качества

```powershell
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy src tests
uv run pytest -x
uv run grop-peek --smoke-test
```

## 📁 Структура проекта

```text
GropPeek/
├── src/grop_peek/
│   ├── app.py                  # Single-instance, мульти-хоткеи, сессии и оркестрация CLI
│   ├── autostart.py            # Автозапуск Windows (HKCU Run)
│   ├── capture.py              # Захват монитора, области и окна, автоудаление PNG
│   ├── cli_runner.py           # Запуск agy / codex CLI, follow-up, форматы вывода
│   ├── config.py               # Настройки, пресеты, режимы выполнения и settings.json
│   ├── consensus.py            # Сравнение ответов провайдеров и промпт судьи
│   ├── history.py              # Кольцевая история, поиск, экспорт и history.json
│   ├── hotkey.py               # Парсинг, конфликты, RegisterHotKey и WDA-скрытие
│   └── ui/
│       ├── action_palette.py   # Быстрая палитра действий возле курсора
│       ├── clipboard_input.py  # Захват выделенного текста (Ctrl+C) и буфера обмена
│       ├── effects.py          # Стеклянная отрисовка, Win11 DWM и анимации Qt
│       ├── history_dialog.py   # Диалог поиска, просмотра и экспорта истории
│       ├── multi_shot_bar.py   # Панель серийного захвата кадров
│       ├── overlay.py          # Оверлей с Markdown, консенсусом, судьёй и follow-up
│       ├── region_selector.py  # Мультимониторное выделение области
│       ├── settings_dialog.py  # Настройки провайдеров, хоткеев, пресетов и истории
│       ├── theme.py            # Тактильная тема и векторные иконки
│       └── tray.py             # Иконка и меню системного трея
├── scripts/
│   └── build_exe.py            # Воспроизводимая сборка GropPeek.exe через PyInstaller
├── tests/                      # Юнит- и smoke-тесты
├── AGENTS.md                   # Карта проекта для ИИ-агентов
├── TASK.md                     # Текущий статус и журнал решений
└── pyproject.toml
```

## ⚙️ Конфигурация и данные

Настройки и история сохраняются в `%APPDATA%\GropPeek\settings.json` и `%APPDATA%\GropPeek\history.json` (каталог можно переопределить через `GROP_PEEK_CONFIG_DIR`, а пути к CLI — через `GROP_PEEK_AGY_PATH` и `GROP_PEEK_CODEX_PATH`, см. [.env.example](.env.example)).

## 📄 Лицензия

Проект распространяется под лицензией [MIT](LICENSE).
