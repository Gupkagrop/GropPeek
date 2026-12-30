"""Конфигурация приложения, пресеты промптов и атомарное хранение в JSON."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

CaptureMode = Literal["fullscreen", "region"]
OverlayPosition = Literal["top_right", "top_left", "bottom_right", "bottom_left", "cursor"]
EffortLevel = Literal["low", "medium", "high", "xhigh"]

VALID_CAPTURE_MODES: tuple[CaptureMode, ...] = ("fullscreen", "region")
VALID_OVERLAY_POSITIONS: tuple[OverlayPosition, ...] = (
    "top_right",
    "top_left",
    "bottom_right",
    "bottom_left",
    "cursor",
)
VALID_EFFORT_LEVELS: tuple[EffortLevel, ...] = ("low", "medium", "high", "xhigh")


@dataclass(frozen=True)
class PromptPreset:
    """Именованный пресет инструкции для анализа скриншота."""

    id: str
    name: str
    prompt: str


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
        ),
        PromptPreset(
            id="quiz",
            name="Тест / Вопрос",
            prompt=(
                "Определи правильный вариант или ответ на вопрос со скриншота. "
                "Верни строго одну строку в формате: Ответ: <номер/буква и краткий текст>."
            ),
        ),
        PromptPreset(
            id="code",
            name="Код / Ошибка",
            prompt=(
                "Найди суть ошибки или решение задачи по коду на скриншоте. "
                "Ответь очень кратко в формате: Ответ: <причина или фикс>."
            ),
        ),
        PromptPreset(
            id="translate",
            name="Перевод",
            prompt=(
                "Переведи основной текст со скриншота на русский язык. "
                "Ответь кратко в формате: Ответ: <перевод>."
            ),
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


def _parse_effort(raw: object, fallback: EffortLevel) -> EffortLevel:
    if isinstance(raw, str) and raw in VALID_EFFORT_LEVELS:
        return raw
    return fallback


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
    timeout = raw.get("timeout_seconds", fallback.timeout_seconds)
    parsed_timeout = int(timeout) if isinstance(timeout, (int, float)) else fallback.timeout_seconds
    return CliProviderConfig(
        enabled=bool(enabled),
        model=str(model).strip() or fallback.model,
        effort=_parse_effort(raw.get("effort"), fallback.effort),
        timeout_seconds=max(5, min(300, parsed_timeout)),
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
        if preset_id and name and prompt:
            result.append(PromptPreset(id=preset_id, name=name, prompt=prompt))
    return result or default_presets()


def settings_from_dict(data: dict[str, object]) -> Settings:
    """Собирает валидированный объект Settings из словаря JSON."""
    defaults = Settings()
    capture_raw = data.get("capture_mode")
    capture_mode: CaptureMode = (
        capture_raw
        if isinstance(capture_raw, str) and capture_raw in VALID_CAPTURE_MODES
        else defaults.capture_mode
    )
    pos_raw = data.get("overlay_position")
    overlay_position: OverlayPosition = (
        pos_raw
        if isinstance(pos_raw, str) and pos_raw in VALID_OVERLAY_POSITIONS
        else defaults.overlay_position
    )
    opacity_raw = data.get("overlay_opacity", defaults.overlay_opacity)
    opacity = (
        float(opacity_raw) if isinstance(opacity_raw, (int, float)) else defaults.overlay_opacity
    )
    hide_raw = data.get("auto_hide_seconds", defaults.auto_hide_seconds)
    auto_hide = int(hide_raw) if isinstance(hide_raw, (int, float)) else defaults.auto_hide_seconds
    presets = _parse_presets(data.get("presets"))
    active_id = str(data.get("active_preset_id", defaults.active_preset_id)).strip()
    if all(p.id != active_id for p in presets):
        active_id = presets[0].id
    hotkey = str(data.get("hotkey", defaults.hotkey)).strip() or defaults.hotkey

    return Settings(
        hotkey=hotkey,
        capture_mode=capture_mode,
        overlay_position=overlay_position,
        overlay_opacity=max(0.4, min(1.0, opacity)),
        auto_hide_seconds=max(0, min(120, auto_hide)),
        autostart=bool(data.get("autostart", defaults.autostart)),
        active_preset_id=active_id,
        agy=_parse_provider(data.get("agy"), defaults.agy),
        codex=_parse_provider(data.get("codex"), defaults.codex),
        presets=presets,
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
