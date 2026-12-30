"""Главный контроллер GropPeek: single-instance, мульти-хоткеи, сессии и CLI."""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes
import logging
import sys
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import (
    QAbstractNativeEventFilter,
    QByteArray,
    QObject,
    QTimer,
    Signal,
)
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QWidget

from grop_peek import APP_NAME
from grop_peek.autostart import set_autostart
from grop_peek.capture import (
    capture_active_monitor,
    capture_active_window,
    capture_region,
    cleanup_stale_screenshots,
    get_cursor_physical_pos,
    safe_delete_file,
    safe_delete_files,
    save_image_bytes,
)
from grop_peek.cli_runner import (
    ConversationTurn,
    ProviderName,
    RequestPayload,
    run_provider_request,
)
from grop_peek.config import (
    VALID_EXECUTION_MODES,
    VALID_OUTPUT_FORMATS,
    CaptureMode,
    CliProviderConfig,
    ExecutionMode,
    OutputFormat,
    PromptPreset,
    Settings,
    get_history_path,
    load_settings,
    resolve_execution_mode,
    save_settings,
)
from grop_peek.consensus import build_judge_prompt, evaluate_consensus
from grop_peek.history import HistoryEntry, HistoryStore, ProviderResult
from grop_peek.hotkey import (
    WM_HOTKEY,
    register_windows_hotkey,
    unregister_windows_hotkey,
    validate_hotkey,
)
from grop_peek.ui.action_palette import ActionPalette
from grop_peek.ui.clipboard_input import capture_selection_or_clipboard
from grop_peek.ui.history_dialog import HistoryDialog
from grop_peek.ui.multi_shot_bar import MultiShotBar
from grop_peek.ui.overlay import AnswerOverlay
from grop_peek.ui.region_selector import RegionSelector
from grop_peek.ui.settings_dialog import SettingsDialog
from grop_peek.ui.theme import build_app_icon
from grop_peek.ui.tray import TrayController

_HOTKEY_DEFAULT_ID = 0x4750
_HOTKEY_PALETTE_ID = 0x4751
_HOTKEY_CLIPBOARD_ID = 0x4752
_HOTKEY_TOGGLE_ID = 0x4753
_HOTKEY_PRESET_BASE_ID = 0x4800

_INSTANCE_SOCKET = "grop_peek_single_instance_v1"
_WAKE_OPEN_PALETTE = b"OPEN_PALETTE\n"
_MAX_MULTI_SHOTS = 5
_LOGGER = logging.getLogger(__name__)

_SOURCE_LABELS: dict[str, str] = {
    "fullscreen": "Экран",
    "region": "Область",
    "window": "Окно",
    "multi": "Серия",
    "text": "Текст",
    "clipboard": "Буфер",
    "clipboard_image": "Буфер",
}


@dataclass
class _ActiveSession:
    """Состояние активной сессии анализа (скриншоты/текст, ответы и диалог)."""

    preset: PromptPreset
    source_kind: str
    source_label: str
    execution_mode: ExecutionMode
    output_format: OutputFormat
    last_question: str
    image_paths: list[Path] = field(default_factory=list)
    text_input: str = ""
    input_preview: str = ""
    turns: list[ConversationTurn] = field(default_factory=list)
    results: dict[str, ProviderResult] = field(default_factory=dict)
    judge_running: bool = False


@dataclass(frozen=True)
class _PendingCaptureConfig:
    """Параметры запуска следующей сессии анализа."""

    preset: PromptPreset
    custom_prompt: str = ""
    execution_mode_override: ExecutionMode | None = None


class _WinHotkeyFilter(QAbstractNativeEventFilter):
    """Перехватывает WM_HOTKEY в цикле событий Qt на Windows для набора хоткеев."""

    def __init__(self, handlers: dict[int, Callable[[], None]] | None = None) -> None:
        super().__init__()
        self._handlers: dict[int, Callable[[], None]] = dict(handlers) if handlers else {}

    def set_handlers(self, handlers: dict[int, Callable[[], None]]) -> None:
        """Обновляет карту обработчиков `hotkey_id -> callback`."""
        self._handlers = dict(handlers)

    def nativeEventFilter(
        self,
        event_type: QByteArray | bytes | bytearray | memoryview[int],
        message: object,
    ) -> tuple[bool, int]:
        if sys.platform != "win32":
            return False, 0
        raw_type = event_type.data() if isinstance(event_type, QByteArray) else bytes(event_type)
        if raw_type not in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            return False, 0
        addr = int(message)  # type: ignore[call-overload]
        msg = ctypes.wintypes.MSG.from_address(addr)
        if msg.message == WM_HOTKEY:
            callback = self._handlers.get(int(msg.wParam))
            if callback is not None:
                callback()
                return True, 0
        return False, 0


def _hotkey_signature(
    settings: Settings,
) -> tuple[str, str, str, str, tuple[tuple[str, str], ...]]:
    """Возвращает слепок всех настроенных хоткеев для отслеживания изменений."""
    return (
        settings.hotkey,
        settings.palette_hotkey,
        settings.clipboard_hotkey,
        settings.toggle_overlay_hotkey,
        tuple((preset.id, preset.hotkey) for preset in settings.presets),
    )


class GropPeekController(QObject):
    """Связывает трей, хоткеи, захват экрана/буфера, CLI-воркеры и оверлей."""

    provider_finished = Signal(int, object)
    judge_finished = Signal(int, object)

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self._app = app
        self._settings: Settings = load_settings()
        self._history = HistoryStore(
            max_items=self._settings.history_limit,
            path=get_history_path(),
            persist=self._settings.persist_history,
        )

        self._run_generation = 0
        self._judge_generation = 0
        self._run_finalized = False
        self._cancel_event: threading.Event | None = None
        self._judge_cancel_event: threading.Event | None = None
        self._pending_count = 0
        self._active_providers: list[tuple[ProviderName, CliProviderConfig]] = []
        self._fallback_queue: list[tuple[ProviderName, CliProviderConfig]] = []
        self._active_payload: RequestPayload | None = None
        self._session: _ActiveSession | None = None

        self._pending_capture: _PendingCaptureConfig | None = None
        self._selector_purpose: str = "single"
        self._multi_shot_paths: list[Path] = []
        self._multi_shot_config: _PendingCaptureConfig | None = None
        self._deferred_cleanup: set[Path] = set()

        self._registered_hotkey_ids: list[int] = []

        self._hwnd_host = QWidget()
        self._hwnd_host.setWindowTitle(f"{APP_NAME}HotkeyHost")
        self._hwnd_id = int(self._hwnd_host.winId())

        self._overlay = AnswerOverlay()
        self._overlay.set_exclude_from_capture(self._settings.exclude_from_capture)
        self._selector = RegionSelector()
        self._palette = ActionPalette()
        self._multi_bar = MultiShotBar()
        self._tray = TrayController(self._settings)
        self._tray.refresh(self._settings, self._history.items())

        self._hotkey_filter = _WinHotkeyFilter()
        self._app.installNativeEventFilter(self._hotkey_filter)

        self._wire_signals()
        self._register_hotkeys(notify_on_fail=True)
        self._tray.show()

    def _wire_signals(self) -> None:
        self.provider_finished.connect(self._on_provider_finished)
        self.judge_finished.connect(self._on_judge_finished)

        self._selector.selected.connect(self._on_region_selected)
        self._selector.cancelled.connect(self._on_region_cancelled)

        self._palette.submitted.connect(self._on_palette_submitted)

        self._multi_bar.capture_requested.connect(self._on_multi_shot_capture_requested)
        self._multi_bar.submit_requested.connect(self._on_multi_shot_submitted)
        self._multi_bar.cancelled.connect(self._on_multi_shot_cancelled)

        self._tray.capture_default_requested.connect(self.trigger_default_capture)
        self._tray.capture_fullscreen_requested.connect(lambda: self._start_capture("fullscreen"))
        self._tray.capture_region_requested.connect(lambda: self._start_capture("region"))
        self._tray.capture_window_requested.connect(
            lambda: QTimer.singleShot(80, lambda: self._start_capture("window"))
        )
        self._tray.multi_shot_requested.connect(self.start_multi_shot)
        self._tray.palette_requested.connect(self.open_palette)
        self._tray.clipboard_requested.connect(
            lambda: QTimer.singleShot(90, self.capture_clipboard)
        )
        self._tray.preset_selected.connect(self._on_preset_selected)
        self._tray.history_selected.connect(self._on_history_selected)
        self._tray.history_search_requested.connect(self._open_history_dialog)
        self._tray.history_cleared.connect(self._on_history_cleared)
        self._tray.exclude_capture_toggled.connect(self._on_exclude_capture_toggled)
        self._tray.settings_requested.connect(self._open_settings)
        self._tray.quit_requested.connect(self.shutdown)

        self._overlay.dismissed.connect(self._on_overlay_dismissed)
        self._overlay.followup_requested.connect(self._on_followup_requested)
        self._overlay.judge_requested.connect(self._on_judge_requested)
        self._overlay.add_shot_requested.connect(self._on_add_shot_requested)

    def _unregister_all_hotkeys(self) -> None:
        for hotkey_id in self._registered_hotkey_ids:
            unregister_windows_hotkey(self._hwnd_id, hotkey_id)
        self._registered_hotkey_ids.clear()
        self._hotkey_filter.set_handlers({})

    def _register_hotkeys(self, notify_on_fail: bool = False) -> None:
        self._unregister_all_hotkeys()

        bindings: list[tuple[int, str, str, Callable[[], None]]] = [
            (
                _HOTKEY_DEFAULT_ID,
                "Основной захват",
                self._settings.hotkey,
                self.trigger_default_capture,
            ),
        ]
        if self._settings.palette_hotkey.strip():
            bindings.append(
                (
                    _HOTKEY_PALETTE_ID,
                    "Быстрая палитра",
                    self._settings.palette_hotkey,
                    self.open_palette,
                )
            )
        if self._settings.clipboard_hotkey.strip():
            bindings.append(
                (
                    _HOTKEY_CLIPBOARD_ID,
                    "Текст / Буфер обмена",
                    self._settings.clipboard_hotkey,
                    self.capture_clipboard,
                )
            )
        if self._settings.toggle_overlay_hotkey.strip():
            bindings.append(
                (
                    _HOTKEY_TOGGLE_ID,
                    "Показать/скрыть оверлей",
                    self._settings.toggle_overlay_hotkey,
                    self.toggle_overlay,
                )
            )

        for idx, preset in enumerate(self._settings.presets):
            spec = preset.hotkey.strip()
            if not spec or validate_hotkey(spec) is not None:
                continue
            bindings.append(
                (
                    _HOTKEY_PRESET_BASE_ID + idx,
                    f"Пресет «{preset.name}»",
                    spec,
                    self._make_preset_hotkey_callback(preset.id),
                )
            )

        handlers: dict[int, Callable[[], None]] = {}
        failed: list[str] = []
        for hotkey_id, label, spec, callback in bindings:
            if validate_hotkey(spec) is not None:
                failed.append(f"{label} ({spec})")
                continue
            if register_windows_hotkey(self._hwnd_id, hotkey_id, spec):
                self._registered_hotkey_ids.append(hotkey_id)
                handlers[hotkey_id] = callback
            else:
                failed.append(f"{label} ({spec})")

        self._hotkey_filter.set_handlers(handlers)
        if failed and notify_on_fail:
            self._tray.showMessage(
                APP_NAME,
                f"Не удалось зарегистрировать хоткеи: {', '.join(failed)}.",
                QSystemTrayIcon.MessageIcon.Warning,
                4500,
            )

    def _make_preset_hotkey_callback(self, preset_id: str) -> Callable[[], None]:
        def _callback() -> None:
            self._trigger_preset_capture(preset_id)

        return _callback

    def _find_preset(self, preset_id: str) -> PromptPreset:
        for preset in self._settings.presets:
            if preset.id == preset_id:
                return preset
        return self._settings.get_active_preset()

    def _trigger_preset_capture(self, preset_id: str) -> None:
        preset = self._find_preset(preset_id)
        self._start_capture(self._settings.capture_mode, preset_override=preset)

    def trigger_default_capture(self) -> None:
        """Запускает захват в режиме, выбранном в настройках."""
        self._start_capture(self._settings.capture_mode)

    def open_palette(self) -> None:
        """Открывает быструю палитру действий возле курсора."""
        self._palette.open_near_cursor(self._settings)

    def toggle_overlay(self) -> None:
        """Скрывает видимый оверлей или повторно показывает последнюю запись истории."""
        if self._overlay.isVisible():
            self._overlay.dismiss()
            return
        recent = self._history.recent(1)
        if recent:
            self._on_history_selected(recent[0])
            return
        self._tray.showMessage(
            APP_NAME,
            "История пока пуста.",
            QSystemTrayIcon.MessageIcon.Information,
            2500,
        )

    def _prepare_for_new_capture(self) -> None:
        self._cancel_multi_shot_silent()
        if self._overlay.isVisible():
            self._overlay.dismiss()
        self._cleanup_active_session(defer_if_busy=True)

    def _start_capture(
        self,
        mode: CaptureMode,
        *,
        preset_override: PromptPreset | None = None,
        custom_prompt: str = "",
        execution_mode_override: ExecutionMode | None = None,
    ) -> None:
        self._prepare_for_new_capture()
        config = _PendingCaptureConfig(
            preset=preset_override or self._settings.get_active_preset(),
            custom_prompt=custom_prompt,
            execution_mode_override=execution_mode_override,
        )
        if mode == "region":
            self._pending_capture = config
            self._selector_purpose = "single"
            self._selector.start()
            return
        self._capture_and_dispatch_sync(mode, config)

    def _capture_and_dispatch_sync(
        self,
        mode: CaptureMode,
        config: _PendingCaptureConfig,
    ) -> None:
        try:
            if mode == "window":
                shot_path = capture_active_window()
                source_kind = "window"
            else:
                cursor = QCursor.pos()
                shot_path = capture_active_monitor(
                    get_cursor_physical_pos((cursor.x(), cursor.y()))
                )
                source_kind = "fullscreen"
        except (OSError, RuntimeError) as exc:
            self._tray.showMessage(
                APP_NAME,
                f"Ошибка захвата экрана: {exc}",
                QSystemTrayIcon.MessageIcon.Critical,
                4000,
            )
            return
        self._start_new_session(
            image_paths=[shot_path],
            source_kind=source_kind,
            source_label=_SOURCE_LABELS[source_kind],
            config=config,
        )

    def _on_region_selected(self, left: int, top: int, width: int, height: int) -> None:
        QApplication.processEvents()
        purpose = self._selector_purpose
        self._selector_purpose = "single"
        try:
            shot_path = capture_region(left, top, width, height)
        except (OSError, ValueError) as exc:
            self._tray.showMessage(
                APP_NAME,
                f"Ошибка захвата области: {exc}",
                QSystemTrayIcon.MessageIcon.Critical,
                4000,
            )
            if purpose == "multi_shot":
                self._multi_bar.show()
                self._multi_bar.raise_()
            elif purpose == "add_shot" and self._session is not None:
                self._overlay.show()
                self._overlay.raise_()
            return

        if purpose == "multi_shot":
            self._append_multi_shot(shot_path)
            self._multi_bar.show()
            self._multi_bar.raise_()
            return

        if purpose == "add_shot":
            self._attach_additional_shot(shot_path)
            return

        config = self._pending_capture or _PendingCaptureConfig(
            preset=self._settings.get_active_preset()
        )
        self._pending_capture = None
        self._start_new_session(
            image_paths=[shot_path],
            source_kind="region",
            source_label=_SOURCE_LABELS["region"],
            config=config,
        )

    def _on_region_cancelled(self) -> None:
        purpose = self._selector_purpose
        self._selector_purpose = "single"
        if purpose == "single":
            self._pending_capture = None
            return
        if purpose == "multi_shot":
            self._multi_bar.show()
            self._multi_bar.raise_()
            return
        if purpose == "add_shot" and self._session is not None:
            self._overlay.show()
            self._overlay.raise_()

    def capture_clipboard(
        self,
        *,
        preset_override: PromptPreset | None = None,
        custom_prompt: str = "",
        execution_mode_override: ExecutionMode | None = None,
    ) -> None:
        """Захватывает выделенный текст (Ctrl+C) или содержимое буфера обмена."""
        self._prepare_for_new_capture()
        config = _PendingCaptureConfig(
            preset=preset_override or self._settings.get_active_preset(),
            custom_prompt=custom_prompt,
            execution_mode_override=execution_mode_override,
        )
        clip = capture_selection_or_clipboard()
        if clip.kind == "text" and clip.text.strip():
            preview = " ".join(clip.text.split())[:160]
            self._start_new_session(
                image_paths=[],
                text_input=clip.text,
                input_preview=preview,
                source_kind="text",
                source_label=_SOURCE_LABELS["text"],
                config=config,
            )
            return

        if clip.kind == "image" and clip.image_bytes:
            try:
                shot_path = save_image_bytes(clip.image_bytes)
            except (OSError, ValueError) as exc:
                self._tray.showMessage(
                    APP_NAME,
                    f"Не удалось сохранить изображение из буфера: {exc}",
                    QSystemTrayIcon.MessageIcon.Critical,
                    4000,
                )
                return
            self._start_new_session(
                image_paths=[shot_path],
                source_kind="clipboard_image",
                source_label=_SOURCE_LABELS["clipboard_image"],
                config=config,
            )
            return

        self._tray.showMessage(
            APP_NAME,
            "Буфер обмена пуст и текст не выделен.",
            QSystemTrayIcon.MessageIcon.Information,
            2500,
        )

    def start_multi_shot(
        self,
        *,
        preset_override: PromptPreset | None = None,
        custom_prompt: str = "",
        execution_mode_override: ExecutionMode | None = None,
    ) -> None:
        """Запускает панель серийного захвата нескольких скриншотов."""
        self._prepare_for_new_capture()
        self._multi_shot_config = _PendingCaptureConfig(
            preset=preset_override or self._settings.get_active_preset(),
            custom_prompt=custom_prompt,
            execution_mode_override=execution_mode_override,
        )
        self._multi_bar.start(max_shots=_MAX_MULTI_SHOTS)

    def _cancel_multi_shot_silent(self) -> None:
        self._multi_bar.finish()
        self._multi_shot_config = None
        if self._multi_shot_paths:
            safe_delete_files(self._multi_shot_paths)
            self._multi_shot_paths.clear()

    def _append_multi_shot(self, shot_path: Path) -> None:
        if len(self._multi_shot_paths) >= _MAX_MULTI_SHOTS:
            safe_delete_file(shot_path)
            return
        self._multi_shot_paths.append(shot_path)
        self._multi_bar.set_count(len(self._multi_shot_paths))

    def _on_multi_shot_capture_requested(self, mode: str) -> None:
        if len(self._multi_shot_paths) >= _MAX_MULTI_SHOTS:
            return
        self._multi_bar.hide()
        QApplication.processEvents()
        if mode == "region":
            self._selector_purpose = "multi_shot"
            self._selector.start()
            return
        QTimer.singleShot(90, lambda m=mode: self._capture_multi_shot_frame(m))

    def _capture_multi_shot_frame(self, mode: str) -> None:
        try:
            if mode == "window":
                shot_path = capture_active_window()
            else:
                cursor = QCursor.pos()
                shot_path = capture_active_monitor(
                    get_cursor_physical_pos((cursor.x(), cursor.y()))
                )
            self._append_multi_shot(shot_path)
        except (OSError, RuntimeError) as exc:
            self._tray.showMessage(
                APP_NAME,
                f"Ошибка захвата кадра серии: {exc}",
                QSystemTrayIcon.MessageIcon.Critical,
                3500,
            )
        finally:
            self._multi_bar.show()
            self._multi_bar.raise_()

    def _on_multi_shot_submitted(self) -> None:
        self._multi_bar.finish()
        paths = list(self._multi_shot_paths)
        self._multi_shot_paths.clear()
        config = self._multi_shot_config or _PendingCaptureConfig(
            preset=self._settings.get_active_preset()
        )
        self._multi_shot_config = None
        if not paths:
            return
        self._start_new_session(
            image_paths=paths,
            source_kind="multi",
            source_label=f"Серия ({len(paths)})",
            config=config,
        )

    def _on_multi_shot_cancelled(self) -> None:
        self._cancel_multi_shot_silent()

    def _on_palette_submitted(self, raw_payload: object) -> None:
        if not isinstance(raw_payload, dict):
            return
        source = str(raw_payload.get("source", "fullscreen"))
        preset_id = str(raw_payload.get("preset_id", ""))
        custom_prompt = str(raw_payload.get("custom_prompt", "")).strip()
        raw_mode = str(raw_payload.get("execution_mode", "default"))

        preset = self._find_preset(preset_id)
        exec_override: ExecutionMode | None = None
        for option in VALID_EXECUTION_MODES:
            if raw_mode == option:
                exec_override = option
                break

        if source == "multi":
            self.start_multi_shot(
                preset_override=preset,
                custom_prompt=custom_prompt,
                execution_mode_override=exec_override,
            )
            return

        if source == "clipboard":
            QTimer.singleShot(
                90,
                lambda: self.capture_clipboard(
                    preset_override=preset,
                    custom_prompt=custom_prompt,
                    execution_mode_override=exec_override,
                ),
            )
            return

        capture_mode: CaptureMode = "fullscreen"
        if source == "region":
            capture_mode = "region"
        elif source == "window":
            capture_mode = "window"

        if capture_mode == "window":
            QTimer.singleShot(
                90,
                lambda: self._start_capture(
                    "window",
                    preset_override=preset,
                    custom_prompt=custom_prompt,
                    execution_mode_override=exec_override,
                ),
            )
            return

        self._start_capture(
            capture_mode,
            preset_override=preset,
            custom_prompt=custom_prompt,
            execution_mode_override=exec_override,
        )

    def _resolve_providers_for_mode(
        self, mode: ExecutionMode
    ) -> list[tuple[ProviderName, CliProviderConfig]]:
        if mode == "agy_only":
            return [("agy", self._settings.agy)] if self._settings.agy.enabled else []
        if mode == "codex_only":
            return [("codex", self._settings.codex)] if self._settings.codex.enabled else []

        providers: list[tuple[ProviderName, CliProviderConfig]] = []
        if self._settings.agy.enabled:
            providers.append(("agy", self._settings.agy))
        if self._settings.codex.enabled:
            providers.append(("codex", self._settings.codex))
        return providers

    def _start_new_session(
        self,
        *,
        image_paths: list[Path],
        source_kind: str,
        source_label: str,
        config: _PendingCaptureConfig,
        text_input: str = "",
        input_preview: str = "",
    ) -> None:
        execution_mode = config.execution_mode_override or resolve_execution_mode(
            self._settings, config.preset
        )
        providers = self._resolve_providers_for_mode(execution_mode)
        if not providers:
            safe_delete_files(image_paths)
            self._tray.showMessage(
                APP_NAME,
                "Нет включённых CLI-провайдеров для запуска.",
                QSystemTrayIcon.MessageIcon.Warning,
                3500,
            )
            return

        question = config.custom_prompt.strip() or config.preset.prompt
        effective_format: OutputFormat = (
            "detailed" if config.custom_prompt.strip() else config.preset.output_format
        )
        self._session = _ActiveSession(
            preset=config.preset,
            source_kind=source_kind,
            source_label=source_label,
            execution_mode=execution_mode,
            output_format=effective_format,
            last_question=question,
            image_paths=list(image_paths),
            text_input=text_input,
            input_preview=input_preview or config.custom_prompt.strip()[:160],
        )
        payload = RequestPayload(
            prompt=question,
            output_format=self._session.output_format,
            image_paths=tuple(image_paths),
            text_input=text_input,
        )
        self._launch_run(providers, payload, clear_position=True)

    def _launch_run(
        self,
        providers: list[tuple[ProviderName, CliProviderConfig]],
        payload: RequestPayload,
        *,
        clear_position: bool,
    ) -> None:
        if self._session is None:
            return
        self._cancel_workers()
        self._run_generation += 1
        generation = self._run_generation
        self._run_finalized = False

        cancel_event = threading.Event()
        self._cancel_event = cancel_event
        self._active_providers = list(providers)
        self._active_payload = payload

        if self._session.execution_mode == "fallback":
            initial = [providers[0]]
            self._fallback_queue = list(providers[1:])
        else:
            initial = list(providers)
            self._fallback_queue = []

        self._pending_count = len(initial)
        self._overlay.show_loading(
            preset_name=self._session.preset.name,
            providers=[(str(name), cfg.model) for name, cfg in initial],
            position=self._settings.overlay_position,
            opacity=self._settings.overlay_opacity,
            auto_hide_seconds=self._settings.auto_hide_seconds,
            output_format=self._session.output_format,
            source_label=self._session.source_label,
            show_followup=True,
            clear_position=clear_position,
        )

        for provider_name, provider_cfg in initial:
            self._spawn_provider_worker(
                generation, provider_name, payload, provider_cfg, cancel_event
            )

    def _spawn_provider_worker(
        self,
        generation: int,
        provider: ProviderName,
        payload: RequestPayload,
        config: CliProviderConfig,
        cancel_event: threading.Event,
    ) -> None:
        worker = threading.Thread(
            target=self._run_provider_worker,
            args=(generation, provider, payload, config, cancel_event),
            daemon=True,
        )
        worker.start()

    def _run_provider_worker(
        self,
        generation: int,
        provider: ProviderName,
        payload: RequestPayload,
        config: CliProviderConfig,
        cancel_event: threading.Event,
    ) -> None:
        result = run_provider_request(provider, payload, config, cancel_event)
        self.provider_finished.emit(generation, result)

    def _on_provider_finished(self, generation: int, payload: object) -> None:
        if (
            generation != self._run_generation
            or self._run_finalized
            or self._session is None
            or not isinstance(payload, ProviderResult)
        ):
            return

        self._session.results[payload.provider] = payload
        self._overlay.update_result(payload)
        self._pending_count -= 1

        mode = self._session.execution_mode
        if mode == "race":
            if payload.ok:
                if self._cancel_event is not None:
                    self._cancel_event.set()
                winner = payload.provider.upper()
                for name, _cfg in self._active_providers:
                    if name not in self._session.results:
                        self._overlay.mark_provider_cancelled(
                            str(name),
                            f"Остановлен — быстрее ответил {winner}",
                        )
                self._pending_count = 0
                self._finalize_run()
                return
            if self._pending_count <= 0:
                self._finalize_run()
            return

        if mode == "fallback":
            if not payload.ok and self._fallback_queue and self._active_payload is not None:
                self._start_next_fallback(generation)
                return
            if self._pending_count <= 0:
                self._finalize_run()
            return

        if self._pending_count <= 0:
            self._finalize_run()

    def _start_next_fallback(self, generation: int) -> None:
        if self._session is None or not self._fallback_queue or self._active_payload is None:
            return
        next_provider, next_cfg = self._fallback_queue.pop(0)
        shown_providers: list[tuple[str, str]] = [
            (str(name), cfg.model)
            for name, cfg in self._active_providers
            if name in self._session.results or name == next_provider
        ]
        self._overlay.show_loading(
            preset_name=self._session.preset.name,
            providers=shown_providers,
            position=self._settings.overlay_position,
            opacity=self._settings.overlay_opacity,
            auto_hide_seconds=self._settings.auto_hide_seconds,
            output_format=self._session.output_format,
            source_label=self._session.source_label,
            show_followup=True,
            clear_position=False,
        )
        for prev_result in self._session.results.values():
            self._overlay.update_result(prev_result)

        self._pending_count = 1
        cancel_event = self._cancel_event or threading.Event()
        self._cancel_event = cancel_event
        self._spawn_provider_worker(
            generation, next_provider, self._active_payload, next_cfg, cancel_event
        )

    def _finalize_run(self) -> None:
        if self._run_finalized or self._session is None:
            return
        self._run_finalized = True

        results_list = list(self._session.results.values())
        ok_results = [res for res in results_list if res.ok]
        if len(results_list) >= 2:
            report = evaluate_consensus(results_list, self._session.output_format)
            self._overlay.set_consensus(report, can_judge=len(ok_results) >= 2)

        auto_copied = False
        if self._session.preset.auto_copy and ok_results:
            first_text = ok_results[0].text
            clipboard = QGuiApplication.clipboard()
            if clipboard is not None and first_text:
                clipboard.setText(first_text)
                auto_copied = True

        self._overlay.mark_finished(auto_copied=auto_copied)
        try:
            self._history.add(
                preset_name=self._session.preset.name,
                capture_mode=self._session.source_kind,
                results=results_list,
                source_kind=self._session.source_kind,
                input_preview=self._session.input_preview,
                output_format=self._session.output_format,
            )
        except OSError as exc:
            _LOGGER.warning("Не удалось сохранить историю на диск: %s", exc)
        self._tray.refresh(self._settings, self._history.items())

    def _on_followup_requested(self, question: str) -> None:
        cleaned = question.strip()
        if not cleaned or self._session is None:
            return

        providers = self._resolve_providers_for_mode(self._session.execution_mode)
        if not providers:
            return

        prev_answers = {
            prov: res.text
            for prov, res in self._session.results.items()
            if res.ok and res.text.strip()
        }
        if self._session.last_question or prev_answers:
            self._session.turns.append(
                ConversationTurn(
                    question=self._session.last_question or self._session.preset.prompt,
                    answers=prev_answers,
                )
            )
        self._session.last_question = cleaned
        self._session.results.clear()
        self._session.judge_running = False
        if not self._session.input_preview:
            self._session.input_preview = cleaned[:160]

        payload = RequestPayload(
            prompt=cleaned,
            output_format=self._session.output_format,
            image_paths=tuple(self._session.image_paths),
            text_input=self._session.text_input,
            history_turns=tuple(self._session.turns),
        )
        self._launch_run(providers, payload, clear_position=False)

    def _resolve_judge_provider(self) -> tuple[ProviderName, CliProviderConfig] | None:
        preferred: ProviderName = self._settings.judge_provider
        candidates: list[tuple[ProviderName, CliProviderConfig]] = (
            [("agy", self._settings.agy), ("codex", self._settings.codex)]
            if preferred == "agy"
            else [("codex", self._settings.codex), ("agy", self._settings.agy)]
        )
        for name, cfg in candidates:
            if cfg.enabled:
                return name, cfg
        return None

    def _on_judge_requested(self) -> None:
        if self._session is None or self._session.judge_running:
            return
        results_list = list(self._session.results.values())
        ok_count = sum(1 for res in results_list if res.ok)
        if ok_count < 2:
            return

        resolved = self._resolve_judge_provider()
        if resolved is None:
            return
        judge_provider, judge_cfg = resolved
        judge_prompt = build_judge_prompt(
            self._session.last_question,
            results_list,
            self._session.output_format,
        )
        payload = RequestPayload(
            prompt=judge_prompt,
            output_format=self._session.output_format,
            image_paths=tuple(self._session.image_paths),
            text_input=self._session.text_input,
            history_turns=tuple(self._session.turns),
        )

        self._session.judge_running = True
        self._judge_generation += 1
        judge_gen = self._judge_generation
        cancel_event = threading.Event()
        self._judge_cancel_event = cancel_event
        self._overlay.show_judge_loading(judge_cfg.model)

        worker = threading.Thread(
            target=self._run_judge_worker,
            args=(judge_gen, judge_provider, payload, judge_cfg, cancel_event),
            daemon=True,
        )
        worker.start()

    def _run_judge_worker(
        self,
        generation: int,
        provider: ProviderName,
        payload: RequestPayload,
        config: CliProviderConfig,
        cancel_event: threading.Event,
    ) -> None:
        result = run_provider_request(provider, payload, config, cancel_event)
        self.judge_finished.emit(generation, result)

    def _on_judge_finished(self, generation: int, payload: object) -> None:
        if (
            generation != self._judge_generation
            or self._session is None
            or not isinstance(payload, ProviderResult)
        ):
            return
        self._session.judge_running = False
        self._overlay.update_judge_result(payload)

    def _on_add_shot_requested(self) -> None:
        if self._session is None:
            return
        if len(self._session.image_paths) >= _MAX_MULTI_SHOTS:
            self._tray.showMessage(
                APP_NAME,
                "Достигнут лимит серии (5 скриншотов).",
                QSystemTrayIcon.MessageIcon.Information,
                2500,
            )
            return
        self._overlay.hide()
        QApplication.processEvents()
        self._selector_purpose = "add_shot"
        self._selector.start()

    def _attach_additional_shot(self, shot_path: Path) -> None:
        if self._session is None or len(self._session.image_paths) >= _MAX_MULTI_SHOTS:
            safe_delete_file(shot_path)
            return
        self._session.image_paths.append(shot_path)
        self._session.source_kind = "multi"
        self._session.source_label = f"Серия ({len(self._session.image_paths)})"
        self._overlay.update_source_and_focus_followup(
            self._session.source_label,
            can_add_more=len(self._session.image_paths) < _MAX_MULTI_SHOTS,
            focus_followup=self._pending_count == 0,
        )
        if self._pending_count > 0:
            self._overlay.show()
            self._overlay.raise_()

    def _cancel_workers(self) -> None:
        self._run_generation += 1
        self._judge_generation += 1
        self._run_finalized = False
        if self._cancel_event is not None:
            self._cancel_event.set()
            self._cancel_event = None
        if self._judge_cancel_event is not None:
            self._judge_cancel_event.set()
            self._judge_cancel_event = None
        self._pending_count = 0
        self._fallback_queue.clear()
        self._active_providers.clear()
        self._active_payload = None

    def _delete_deferred_paths(self, paths: list[Path]) -> None:
        safe_delete_files(paths)
        for path in paths:
            self._deferred_cleanup.discard(path)

    def _cleanup_active_session(self, *, defer_if_busy: bool) -> None:
        had_busy_workers = self._pending_count > 0 or (
            self._session is not None and self._session.judge_running
        )
        self._cancel_workers()
        if self._session is None:
            return
        paths = list(self._session.image_paths)
        self._session = None
        if not paths:
            return
        if defer_if_busy and had_busy_workers:
            self._deferred_cleanup.update(paths)
            QTimer.singleShot(400, lambda p=paths: self._delete_deferred_paths(p))
        else:
            safe_delete_files(paths)

    def _on_overlay_dismissed(self) -> None:
        self._cleanup_active_session(defer_if_busy=True)

    def _on_preset_selected(self, preset_id: str) -> None:
        self._settings.active_preset_id = preset_id
        save_settings(self._settings)
        self._tray.refresh(self._settings, self._history.items())

    def _on_history_selected(self, entry: object) -> None:
        if not isinstance(entry, HistoryEntry):
            return
        self._cleanup_active_session(defer_if_busy=True)
        raw_source = entry.source_kind or entry.capture_mode
        source_label = _SOURCE_LABELS.get(raw_source, raw_source)
        output_format: OutputFormat = "short"
        for candidate in VALID_OUTPUT_FORMATS:
            if entry.output_format == candidate:
                output_format = candidate
                break

        self._overlay.show_results(
            preset_name=entry.preset_name,
            results=list(entry.results),
            position=self._settings.overlay_position,
            opacity=self._settings.overlay_opacity,
            auto_hide_seconds=self._settings.auto_hide_seconds,
            output_format=output_format,
            source_label=source_label,
            show_followup=False,
            show_add_shot=False,
        )

    def _open_history_dialog(self) -> None:
        dialog = HistoryDialog(self._history)
        dialog.open_entry_requested.connect(self._on_history_selected)
        dialog.history_changed.connect(
            lambda: self._tray.refresh(self._settings, self._history.items())
        )
        dialog.exec()

    def _on_history_cleared(self) -> None:
        self._history.clear()
        self._tray.refresh(self._settings, [])

    def _on_exclude_capture_toggled(self, enabled: bool) -> None:
        self._settings.exclude_from_capture = enabled
        save_settings(self._settings)
        self._overlay.set_exclude_from_capture(enabled)
        self._tray.refresh(self._settings, self._history.items())

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self._settings)
        if dialog.exec() != SettingsDialog.DialogCode.Accepted:
            return
        updated = dialog.result_settings()
        if updated is None:
            return

        hotkeys_changed = _hotkey_signature(updated) != _hotkey_signature(self._settings)
        autostart_changed = updated.autostart != self._settings.autostart
        exclude_changed = updated.exclude_from_capture != self._settings.exclude_from_capture
        prev_persist = self._settings.persist_history

        self._settings = updated
        save_settings(self._settings)

        self._history.configure(
            max_items=self._settings.history_limit,
            persist=self._settings.persist_history,
            path=get_history_path(),
        )
        if not prev_persist and self._settings.persist_history:
            self._history.merge_from_disk()

        if autostart_changed:
            set_autostart(self._settings.autostart)
        if exclude_changed:
            self._overlay.set_exclude_from_capture(self._settings.exclude_from_capture)
        if hotkeys_changed:
            self._register_hotkeys(notify_on_fail=True)
        self._tray.refresh(self._settings, self._history.items())

    def shutdown(self) -> None:
        """Корректно снимает хоткеи, отменяет воркеры, чистит PNG и завершает приложение."""
        self._cancel_multi_shot_silent()
        self._cleanup_active_session(defer_if_busy=False)
        if self._deferred_cleanup:
            safe_delete_files(self._deferred_cleanup)
            self._deferred_cleanup.clear()
        self._unregister_all_hotkeys()
        self._app.removeNativeEventFilter(self._hotkey_filter)
        self._palette.hide()
        self._selector.hide()
        self._overlay.hide()
        self._tray.hide()
        self._app.quit()


def _acquire_single_instance() -> QLocalServer | None:
    probe = QLocalSocket()
    probe.connectToServer(_INSTANCE_SOCKET)
    if probe.waitForConnected(150):
        probe.write(_WAKE_OPEN_PALETTE)
        probe.waitForBytesWritten(150)
        probe.disconnectFromServer()
        return None
    QLocalServer.removeServer(_INSTANCE_SOCKET)
    server = QLocalServer()
    if not server.listen(_INSTANCE_SOCKET):
        return None
    return server


def _bind_instance_server(
    server: QLocalServer,
    on_open_palette: Callable[[], None],
) -> None:
    """Подписывает QLocalServer на команду OPEN_PALETTE от повторного запуска."""

    def _attach_socket(socket: QLocalSocket) -> None:
        buffer = bytearray()
        triggered = False

        def _consume() -> None:
            nonlocal triggered
            available = socket.readAll().data()
            if available and len(buffer) <= 256:
                remaining = 256 - len(buffer)
                if remaining > 0:
                    buffer.extend(available[:remaining])
            if not triggered and b"OPEN_PALETTE" in buffer:
                triggered = True
                on_open_palette()

        socket.readyRead.connect(_consume)
        socket.disconnected.connect(socket.deleteLater)
        if socket.bytesAvailable() > 0:
            _consume()

    def _on_new_connection() -> None:
        while server.hasPendingConnections():
            socket = server.nextPendingConnection()
            if socket is not None:
                _attach_socket(socket)

    server.newConnection.connect(_on_new_connection)


def main(argv: list[str] | None = None) -> int:
    """Точка входа настольного приложения GropPeek."""
    parser = argparse.ArgumentParser(description="GropPeek — скриншот-оверлей для agy и codex CLI.")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Инициализировать приложение и корректно завершиться (проверка старта).",
    )
    args = parser.parse_args(argv)

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(build_app_icon(64))

    server = _acquire_single_instance()
    if server is None and not args.smoke_test:
        return 0
    if server is not None:
        cleanup_stale_screenshots()

    controller = GropPeekController(app)
    if server is not None:
        _bind_instance_server(server, controller.open_palette)
    if args.smoke_test:
        QTimer.singleShot(250, controller.shutdown)
    code = app.exec()
    if server is not None:
        server.close()
    return code
