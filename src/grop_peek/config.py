"""Конфигурация приложения, пресеты промптов и атомарное хранение в JSON."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

CaptureMode = Literal["fullscreen", "region", "window"]
OverlayPosition = Literal["top_right", "top_left", "bottom_right", "bottom_left", "cursor"]
EffortLevel = Literal["low", "medium", "high", "xhigh"]
OutputFormat = Literal["short", "detailed", "raw"]
ExecutionMode = Literal["parallel", "race", "fallback", "agy_only", "codex_only"]
PresetExecutionMode = Literal["default", "parallel", "race", "fallback", "agy_only", "codex_only"]
JudgeProvider = Literal["agy", "codex"]

VALID_CAPTURE_MODES: tuple[CaptureMode, ...] = ("fullscreen", "region", "window")
VALID_OVERLAY_POSITIONS: tuple[OverlayPosition, ...] = (
    "top_right",
    "top_left",
    "bottom_right",
    "bottom_left",
    "cursor",
)
VALID_EFFORT_LEVELS: tuple[EffortLevel, ...] = ("low", "medium", "high", "xhigh")
VALID_OUTPUT_FORMATS: tuple[OutputFormat, ...] = ("short", "detailed", "raw")
VALID_EXECUTION_MODES: tuple[ExecutionMode, ...] = (
    "parallel",
    "race",
    "fallback",
    "agy_only",
    "codex_only",
)
VALID_PRESET_EXECUTION_MODES: tuple[PresetExecutionMode, ...] = (
    "default",
    "parallel",
    "race",
    "fallback",
    "agy_only",
    "codex_only",
)
VALID_JUDGE_PROVIDERS: tuple[JudgeProvider, ...] = ("agy", "codex")

_LEGACY_V01_PROMPTS: dict[str, str] = {
    "code": (
        "Найди суть ошибки или решение задачи по коду на скриншоте. "
        "Ответь очень кратко в формате: Ответ: <причина или фикс>."
    ),
    "translate": (
        "Переведи основной текст со скриншота на русский язык. "
        "Ответь кратко в формате: Ответ: <перевод>."
    ),
}


@dataclass(frozen=True)
class PromptPreset:
    """Именованный пресет инструкции для анализа скриншота."""

    id: str
    name: str
    prompt: str
    output_format: OutputFormat = "short"
    execution_mode: PresetExecutionMode = "default"
    auto_copy: bool = False
    hotkey: str = ""


@dataclass
class CliProviderConfig:
    """Настройки отдельного CLI-провайдера (agy или codex)."""

    enabled: bool
    model: str
    effort: EffortLevel = "medium"
    timeout_seconds: int = 60


def default_presets() -> list[PromptPreset]:
    """Возвращает встроенный набор пресетов промптов."""
    return [
        PromptPreset(
            id="answer",
            name="Краткий ответ",
            prompt=(
                "Посмотри на скриншот и дай максимально краткий точный ответ. "
                "Отвечай строго одной строкой в формате: Ответ: <твой ответ>."
            ),
            output_format="short",
        ),
        PromptPreset(
            id="quiz",
            name="Тест / Вопрос",
            prompt=(
                "Определи правильный вариант или ответ на вопрос со скриншота. "
                "Верни строго одну строку в формате: Ответ: <номер/буква и краткий текст>."
            ),
            output_format="short",
        ),
        PromptPreset(
            id="code",
            name="Код / Ошибка",
            prompt=(
                "Найди причину ошибки или решение задачи по коду на скриншоте. "
                "Объясни кратко и структурированно, при необходимости приведи исправление."
            ),
            output_format="detailed",
        ),
        PromptPreset(
            id="explain",
            name="Объясни подробно",
            prompt=(
                "Подробно и структурированно объясни содержимое скриншота: "
                "ключевые идеи, детали и выводы."
            ),
            output_format="detailed",
        ),
        PromptPreset(
            id="translate",
            name="Перевод",
            prompt=(
                "Переведи основной текст со скриншота на русский язык. "
                "Верни только готовый перевод без пояснений."
            ),
            output_format="raw",
            auto_copy=False,
        ),
        PromptPreset(
            id="ocr",
            name="OCR / Текст",
            prompt=(
                "Точно распознай и перепиши весь видимый текст, код или таблицу со скриншота "
                "без лишних комментариев."
            ),
            output_format="raw",
            auto_copy=True,
        ),
    ]


@dataclass
class Settings:
    """Полные пользовательские настройки GropPeek."""

    hotkey: str = "Ctrl+Alt+Q"
    capture_mode: CaptureMode = "fullscreen"
    overlay_position: OverlayPosition = "top_right"
    overlay_opacity: float = 0.92
    auto_hide_seconds: int = 12
    autostart: bool = False
    active_preset_id: str = "answer"
    agy: CliProviderConfig = field(
        default_factory=lambda: CliProviderConfig(
            enabled=True,
            model="gemini-helium-medium",
            effort="medium",
            timeout_seconds=60,
        )
    )
    codex: CliProviderConfig = field(
        default_factory=lambda: CliProviderConfig(
            enabled=True,
            model="gpt-6.1-terra",
            effort="medium",
            timeout_seconds=60,
        )
    )
    presets: list[PromptPreset] = field(default_factory=default_presets)
    palette_hotkey: str = "Ctrl+Alt+Space"
    clipboard_hotkey: str = "Ctrl+Alt+E"
    toggle_overlay_hotkey: str = "Ctrl+Alt+H"
    execution_mode: ExecutionMode = "parallel"
    judge_provider: JudgeProvider = "agy"
    exclude_from_capture: bool = False
    persist_history: bool = True
    history_limit: int = 200

    def get_active_preset(self) -> PromptPreset:
        """Возвращает активный пресет или первый доступный."""
        for preset in self.presets:
            if preset.id == self.active_preset_id:
                return preset
        if self.presets:
            return self.presets[0]
        return default_presets()[0]


def get_config_dir() -> Path:
    """Определяет каталог хранения настроек с поддержкой GROP_PEEK_CONFIG_DIR."""
    override = os.environ.get("GROP_PEEK_CONFIG_DIR", "").strip()
    if override:
        return Path(override)
    appdata = os.environ.get("APPDATA", "").strip()
    if appdata:
        return Path(appdata) / "GropPeek"
    return Path.home() / ".config" / "grop-peek"


def get_config_path() -> Path:
    """Возвращает путь к файлу settings.json."""
    return get_config_dir() / "settings.json"


def get_history_path() -> Path:
    """Возвращает путь к файлу history.json."""
    return get_config_dir() / "history.json"


def resolve_execution_mode(settings: Settings, preset: PromptPreset) -> ExecutionMode:
    """Определяет итоговый режим выполнения для пресета с учётом глобальной настройки."""
    if preset.execution_mode != "default":
        return preset.execution_mode
    return settings.execution_mode


def _parse_choice[T: str](raw: object, valid: tuple[T, ...], fallback: T) -> T:
    if isinstance(raw, str):
        for option in valid:
            if raw == option:
                return option
    return fallback


def _parse_int(raw: object, fallback: int, min_value: int, max_value: int) -> int:
    # В Python bool наследует int, поэтому отсекаем логические значения явно.
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return fallback
    return max(min_value, min(max_value, int(raw)))


def _parse_hotkey_string(raw: object, fallback: str, allow_empty: bool = False) -> str:
    if not isinstance(raw, str):
        return fallback
    cleaned = raw.strip()
    if not cleaned and not allow_empty:
        return fallback
    return cleaned


def _parse_provider(raw: object, fallback: CliProviderConfig) -> CliProviderConfig:
    if not isinstance(raw, dict):
        return CliProviderConfig(
            enabled=fallback.enabled,
            model=fallback.model,
            effort=fallback.effort,
            timeout_seconds=fallback.timeout_seconds,
        )
    enabled = raw.get("enabled", fallback.enabled)
    model = raw.get("model", fallback.model)
    return CliProviderConfig(
        enabled=bool(enabled),
        model=str(model).strip() or fallback.model,
        effort=_parse_choice(raw.get("effort"), VALID_EFFORT_LEVELS, fallback.effort),
        timeout_seconds=_parse_int(raw.get("timeout_seconds"), fallback.timeout_seconds, 5, 300),
    )


def _parse_presets(raw: object) -> list[PromptPreset]:
    if not isinstance(raw, list):
        return default_presets()
    result: list[PromptPreset] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        preset_id = str(item.get("id", "")).strip()
        name = str(item.get("name", "")).strip()
        prompt = str(item.get("prompt", "")).strip()
        if not (preset_id and name and prompt):
            continue
        # Мягкая миграция пресета "code": если формат не задан, включаем detailed.
        default_format: OutputFormat = "detailed" if preset_id == "code" else "short"
        raw_format = item.get("output_format") if "output_format" in item else None
        output_format = _parse_choice(raw_format, VALID_OUTPUT_FORMATS, default_format)
        execution_mode = _parse_choice(
            item.get("execution_mode"), VALID_PRESET_EXECUTION_MODES, "default"
        )
        auto_copy = bool(item.get("auto_copy", False))
        hotkey = _parse_hotkey_string(item.get("hotkey"), "", allow_empty=True)
        result.append(
            PromptPreset(
                id=preset_id,
                name=name,
                prompt=prompt,
                output_format=output_format,
                execution_mode=execution_mode,
                auto_copy=auto_copy,
                hotkey=hotkey,
            )
        )
    return result or default_presets()


def _is_legacy_v01_config(data: dict[str, object]) -> bool:
    """Определяет чистый конфиг формата v0.1 для миграции встроенных пресетов."""
    raw_presets = data.get("presets")
    if not isinstance(raw_presets, list):
        return False
    if "execution_mode" in data or "palette_hotkey" in data or "persist_history" in data:
        return False
    return all(isinstance(item, dict) and "output_format" not in item for item in raw_presets)


def _migrate_legacy_v01_presets(presets: list[PromptPreset]) -> list[PromptPreset]:
    """Обновляет нетронутые v0.1 пресеты code/translate и добавляет explain/ocr."""
    defaults_by_id = {preset.id: preset for preset in default_presets()}
    migrated: list[PromptPreset] = []
    for preset in presets:
        legacy_prompt = _LEGACY_V01_PROMPTS.get(preset.id)
        if legacy_prompt is not None and preset.prompt == legacy_prompt:
            migrated.append(defaults_by_id[preset.id])
        else:
            migrated.append(preset)

    existing_ids = {preset.id for preset in migrated}
    for builtin_id in ("explain", "ocr"):
        if builtin_id not in existing_ids:
            migrated.append(defaults_by_id[builtin_id])
    return migrated


def settings_from_dict(data: dict[str, object]) -> Settings:
    """Собирает валидированный объект Settings из словаря JSON."""
    defaults = Settings()
    capture_mode = _parse_choice(
        data.get("capture_mode"), VALID_CAPTURE_MODES, defaults.capture_mode
    )
    overlay_position = _parse_choice(
        data.get("overlay_position"), VALID_OVERLAY_POSITIONS, defaults.overlay_position
    )
    opacity_raw = data.get("overlay_opacity", defaults.overlay_opacity)
    opacity = (
        float(opacity_raw)
        if isinstance(opacity_raw, (int, float)) and not isinstance(opacity_raw, bool)
        else defaults.overlay_opacity
    )
    auto_hide = _parse_int(data.get("auto_hide_seconds"), defaults.auto_hide_seconds, 0, 120)
    presets = _parse_presets(data.get("presets"))
    if _is_legacy_v01_config(data):
        presets = _migrate_legacy_v01_presets(presets)
    active_id = str(data.get("active_preset_id", defaults.active_preset_id)).strip()
    if all(p.id != active_id for p in presets):
        active_id = presets[0].id
    hotkey = _parse_hotkey_string(data.get("hotkey"), defaults.hotkey, allow_empty=False)
    palette_hotkey = _parse_hotkey_string(
        data.get("palette_hotkey"), defaults.palette_hotkey, allow_empty=True
    )
    clipboard_hotkey = _parse_hotkey_string(
        data.get("clipboard_hotkey"), defaults.clipboard_hotkey, allow_empty=True
    )
    toggle_overlay_hotkey = _parse_hotkey_string(
        data.get("toggle_overlay_hotkey"), defaults.toggle_overlay_hotkey, allow_empty=True
    )
    execution_mode = _parse_choice(
        data.get("execution_mode"), VALID_EXECUTION_MODES, defaults.execution_mode
    )
    judge_provider = _parse_choice(
        data.get("judge_provider"), VALID_JUDGE_PROVIDERS, defaults.judge_provider
    )
    history_limit = _parse_int(data.get("history_limit"), defaults.history_limit, 10, 1000)

    return Settings(
        hotkey=hotkey,
        capture_mode=capture_mode,
        overlay_position=overlay_position,
        overlay_opacity=max(0.4, min(1.0, opacity)),
        auto_hide_seconds=auto_hide,
        autostart=bool(data.get("autostart", defaults.autostart)),
        active_preset_id=active_id,
        agy=_parse_provider(data.get("agy"), defaults.agy),
        codex=_parse_provider(data.get("codex"), defaults.codex),
        presets=presets,
        palette_hotkey=palette_hotkey,
        clipboard_hotkey=clipboard_hotkey,
        toggle_overlay_hotkey=toggle_overlay_hotkey,
        execution_mode=execution_mode,
        judge_provider=judge_provider,
        exclude_from_capture=bool(data.get("exclude_from_capture", defaults.exclude_from_capture)),
        persist_history=bool(data.get("persist_history", defaults.persist_history)),
        history_limit=history_limit,
    )


def load_settings(path: Path | None = None) -> Settings:
    """Загружает настройки с диска; при ошибке возвращает значения по умолчанию."""
    target = path or get_config_path()
    if not target.exists():
        return Settings()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except OSError, json.JSONDecodeError:
        return Settings()
    if not isinstance(raw, dict):
        return Settings()
    return settings_from_dict(raw)


def save_settings(settings: Settings, path: Path | None = None) -> None:
    """Атомарно сохраняет настройки в UTF-8 JSON без BOM."""
    target = path or get_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(asdict(settings), ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
        os.replace(tmp_path, target)
    except OSError:
        tmp_path.unlink(missing_ok=True)
        raise
