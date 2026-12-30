<div align="center">

# 👁️ GropPeek

**Мгновенный скриншот по хоткею с краткими ответами от `agy` CLI и `codex` CLI в компактном оверлее**

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/UI-PySide6_(Qt_6)-41CD52?logo=qt&logoColor=white)
![Windows](https://img.shields.io/badge/Platform-Windows_11-0078D4?logo=windows&logoColor=white)
![uv](https://img.shields.io/badge/Package_Manager-uv-DE5FE9)
![License](https://img.shields.io/badge/License-MIT-blue)

</div>

## ✨ Возможности

- **Два режима захвата:** весь текущий монитор или интерактивное выделение области мышью (переключается в настройках и в меню трея).
- **Параллельный запуск `agy` CLI и `codex` CLI:** оба запроса уходят одновременно, каждый провайдер можно включать/выключать отдельно.
- **Формат `Ответ: ...`:** промпты и постобработка очищают ANSI-коды, служебные префиксы и сводят результат к краткому ответу.
- **Плавающий оверлей без перехвата фокуса:** полупрозрачное окно поверх всех окон, отображение прогресса, кнопка копирования ответа и автозакрытие по таймеру.
- **Модели и пресеты:** по умолчанию настроены `gemini-helium-medium` (`medium`) и `gpt-6.1-terra` (`medium`); доступны редактируемые пресеты промптов в настройках и меню трея.
- **Гигиена и удобство:** хоткей по умолчанию `Ctrl+Alt+Q`, автоматическое удаление временных скриншотов после ответа, история последних 10 ответов в памяти и опциональный автозапуск Windows.

## 🛠️ Стек технологий

- **Язык и менеджер:** Python 3.14, `uv`
- **Интерфейс:** PySide6 (Qt 6) — системный трей, оверлей, селектор области, окно настроек
- **Захват и хоткеи:** `mss`, Win32 `RegisterHotKey` (`ctypes`)
- **Проверки качества:** `pytest`, `ruff`, `mypy`

## 🚀 Быстрый старт

### Требования

- Windows 10/11
- Установленные и авторизованные `agy` CLI и/или `codex` CLI в `PATH`
- [`uv`](https://docs.astral.sh/uv/)

### Установка и запуск

Двойным кликом по [GropPeek.bat](GropPeek.bat) (запускается в фоне без окна консоли; при первом запуске сам выполнит `uv sync`, если `.venv` ещё не создан) или из терминала:

```powershell
uv sync
uv run grop-peek
```

Или через модуль:

```powershell
uv run python -m grop_peek
```

### Проверки

```powershell
uv run ruff check src tests
uv run ruff format --check src tests
uv run mypy src tests
uv run pytest -x
```

## 📁 Структура проекта

```text
GropPeek/
├── src/grop_peek/
│   ├── app.py              # Single-instance, хоткей, оркестрация CLI и трея
│   ├── autostart.py        # Автозапуск Windows (HKCU Run)
│   ├── capture.py          # Захват монитора/области (mss) и автоудаление PNG
│   ├── cli_runner.py       # Вызов agy / codex CLI, таймауты, нормализация ответа
│   ├── config.py           # Настройки, пресеты и атомарное сохранение JSON
│   ├── history.py          # История последних 10 ответов в памяти
│   ├── hotkey.py           # Парсинг и регистрация глобального хоткея Windows
│   └── ui/
│       ├── overlay.py      # Плавающий оверлей без перехвата фокуса
│       ├── region_selector.py  # Мультимониторное выделение области
│       ├── settings_dialog.py  # Настройки (хоткей, модели, пресеты)
│       ├── theme.py        # Тёмная тема и программная иконка
│       └── tray.py         # Иконка и меню системного трея
├── tests/                  # Юнит- и smoke-тесты
├── AGENTS.md               # Карта проекта для ИИ-агентов
├── TASK.md                 # Текущий статус и журнал решений
└── pyproject.toml
```

## ⚙️ Конфигурация

Настройки сохраняются в `%APPDATA%\GropPeek\settings.json`. Переопределить пути к CLI или каталогу конфигурации можно через переменные окружения (см. [.env.example](.env.example)).

## 📄 Лицензия

Проект распространяется под лицензией [MIT](LICENSE).
