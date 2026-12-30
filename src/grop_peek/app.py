"""Главный контроллер GropPeek: single-instance, хоткей, захват и параллельный запуск CLI."""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes
import sys
import threading
from pathlib import Path

from PySide6.QtCore import (
    QAbstractNativeEventFilter,
    QByteArray,
    QObject,
    QTimer,
    Signal,
)
from PySide6.QtGui import QCursor
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QWidget

from grop_peek import APP_NAME
from grop_peek.autostart import set_autostart
from grop_peek.capture import capture_active_monitor, capture_region, safe_delete_file
from grop_peek.cli_runner import ProviderName, run_provider
from grop_peek.config import CaptureMode, CliProviderConfig, Settings, load_settings, save_settings
from grop_peek.history import HistoryEntry, HistoryStore, ProviderResult
from grop_peek.hotkey import (
    WM_HOTKEY,
    register_windows_hotkey,
    unregister_windows_hotkey,
)
from grop_peek.ui.overlay import AnswerOverlay
from grop_peek.ui.region_selector import RegionSelector
from grop_peek.ui.settings_dialog import SettingsDialog
from grop_peek.ui.theme import build_app_icon
from grop_peek.ui.tray import TrayController

_HOTKEY_ID = 0x4750
_INSTANCE_SOCKET = "grop_peek_single_instance_v1"


class _WinHotkeyFilter(QAbstractNativeEventFilter):
    """Перехватывает WM_HOTKEY в цикле событий Qt на Windows."""

    def __init__(self, hotkey_id: int, callback: object) -> None:
        super().__init__()
        self._hotkey_id = hotkey_id
        self._callback = callback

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
        if msg.message == WM_HOTKEY and msg.wParam == self._hotkey_id:
            if callable(self._callback):
                self._callback()
            return True, 0
        return False, 0


class GropPeekController(QObject):
    """Связывает системный трей, хоткей, захват экрана, CLI и оверлей."""

    provider_finished = Signal(int, object)

    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self._app = app
        self._settings: Settings = load_settings()
        self._history = HistoryStore(max_items=10)
        self._run_generation = 0
        self._cancel_event: threading.Event | None = None
        self._pending_count = 0
        self._active_screenshot: Path | None = None
        self._current_results: list[ProviderResult] = []
        self._current_preset_name = ""
        self._current_mode: CaptureMode = "fullscreen"
        self._hotkey_registered = False

        self._hwnd_host = QWidget()
        self._hwnd_host.setWindowTitle(f"{APP_NAME}HotkeyHost")
        self._hwnd_id = int(self._hwnd_host.winId())

        self._overlay = AnswerOverlay()
        self._selector = RegionSelector()
        self._tray = TrayController(self._settings)
        self._hotkey_filter = _WinHotkeyFilter(_HOTKEY_ID, self.trigger_default_capture)
        self._app.installNativeEventFilter(self._hotkey_filter)

        self._wire_signals()
        self._register_hotkey(notify_on_fail=True)
        self._tray.show()

    def _wire_signals(self) -> None:
        self.provider_finished.connect(self._on_provider_finished)
        self._selector.selected.connect(self._on_region_selected)
        self._tray.capture_default_requested.connect(self.trigger_default_capture)
        self._tray.capture_fullscreen_requested.connect(lambda: self._start_capture("fullscreen"))
        self._tray.capture_region_requested.connect(lambda: self._start_capture("region"))
        self._tray.preset_selected.connect(self._on_preset_selected)
        self._tray.history_selected.connect(self._on_history_selected)
        self._tray.history_cleared.connect(self._on_history_cleared)
        self._tray.settings_requested.connect(self._open_settings)
        self._tray.quit_requested.connect(self.shutdown)
        self._overlay.dismissed.connect(self._cancel_active_run)

    def _register_hotkey(self, notify_on_fail: bool = False) -> None:
        if self._hotkey_registered:
            unregister_windows_hotkey(self._hwnd_id, _HOTKEY_ID)
            self._hotkey_registered = False
        ok = register_windows_hotkey(self._hwnd_id, _HOTKEY_ID, self._settings.hotkey)
        self._hotkey_registered = ok
        if not ok and notify_on_fail:
            self._tray.showMessage(
                APP_NAME,
                (
                    f"Не удалось зарегистрировать хоткей {self._settings.hotkey}. "
                    "Измените его в настройках."
                ),
                QSystemTrayIcon.MessageIcon.Warning,
                4000,
            )

    def trigger_default_capture(self) -> None:
        """Запускает захват в режиме, выбранном в настройках."""
        self._start_capture(self._settings.capture_mode)

    def _start_capture(self, mode: CaptureMode) -> None:
        self._overlay.dismiss()
        if mode == "region":
            self._selector.start()
            return
        cursor = QCursor.pos()
        try:
            shot_path = capture_active_monitor((cursor.x(), cursor.y()))
        except OSError as exc:
            self._tray.showMessage(
                APP_NAME,
                f"Ошибка захвата экрана: {exc}",
                QSystemTrayIcon.MessageIcon.Critical,
                4000,
            )
            return
        self._dispatch_screenshot(shot_path, mode)

    def _on_region_selected(self, left: int, top: int, width: int, height: int) -> None:
        QApplication.processEvents()
        try:
            shot_path = capture_region(left, top, width, height)
        except (OSError, ValueError) as exc:
            self._tray.showMessage(
                APP_NAME,
                f"Ошибка захвата области: {exc}",
                QSystemTrayIcon.MessageIcon.Critical,
                4000,
            )
            return
        self._dispatch_screenshot(shot_path, "region")

    def _dispatch_screenshot(self, shot_path: Path, mode: CaptureMode) -> None:
        self._cancel_active_run()
        self._run_generation += 1
        generation = self._run_generation
        cancel_event = threading.Event()
        self._cancel_event = cancel_event
        self._active_screenshot = shot_path
        self._current_results = []
        self._current_mode = mode

        preset = self._settings.get_active_preset()
        self._current_preset_name = preset.name

        active: list[tuple[ProviderName, CliProviderConfig]] = []
        if self._settings.agy.enabled:
            active.append(("agy", self._settings.agy))
        if self._settings.codex.enabled:
            active.append(("codex", self._settings.codex))

        if not active:
            safe_delete_file(shot_path)
            self._active_screenshot = None
            return

        self._pending_count = len(active)
        self._overlay.show_loading(
            preset_name=preset.name,
            providers=[(name, cfg.model) for name, cfg in active],
            position=self._settings.overlay_position,
            opacity=self._settings.overlay_opacity,
            auto_hide_seconds=self._settings.auto_hide_seconds,
        )

        for provider_name, provider_cfg in active:
            worker = threading.Thread(
                target=self._run_worker,
                args=(
                    generation,
                    provider_name,
                    shot_path,
                    preset.prompt,
                    provider_cfg,
                    cancel_event,
                ),
                daemon=True,
            )
            worker.start()

    def _run_worker(
        self,
        generation: int,
        provider: ProviderName,
        shot_path: Path,
        prompt: str,
        config: CliProviderConfig,
        cancel_event: threading.Event,
    ) -> None:
        result = run_provider(provider, shot_path, prompt, config, cancel_event)
        self.provider_finished.emit(generation, result)

    def _on_provider_finished(self, generation: int, payload: object) -> None:
        if generation != self._run_generation or not isinstance(payload, ProviderResult):
            return
        self._current_results.append(payload)
        self._overlay.update_result(payload)
        self._pending_count -= 1

        if self._pending_count <= 0:
            self._overlay.mark_finished()
            self._history.add(
                preset_name=self._current_preset_name,
                capture_mode=self._current_mode,
                results=self._current_results,
            )
            self._tray.refresh(self._settings, self._history.items())
            safe_delete_file(self._active_screenshot)
            self._active_screenshot = None

    def _cancel_active_run(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()
            self._cancel_event = None
        if self._pending_count > 0:
            self._pending_count = 0
            old_shot = self._active_screenshot
            self._active_screenshot = None
            QTimer.singleShot(400, lambda p=old_shot: safe_delete_file(p))

    def _on_preset_selected(self, preset_id: str) -> None:
        self._settings.active_preset_id = preset_id
        save_settings(self._settings)
        self._tray.refresh(self._settings, self._history.items())

    def _on_history_selected(self, entry: object) -> None:
        if not isinstance(entry, HistoryEntry):
            return
        self._overlay.show_results(
            preset_name=entry.preset_name,
            results=list(entry.results),
            position=self._settings.overlay_position,
            opacity=self._settings.overlay_opacity,
            auto_hide_seconds=self._settings.auto_hide_seconds,
        )

    def _on_history_cleared(self) -> None:
        self._history.clear()
        self._tray.refresh(self._settings, [])

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self._settings)
        if dialog.exec() != SettingsDialog.DialogCode.Accepted:
            return
        updated = dialog.result_settings()
        if updated is None:
            return
        hotkey_changed = updated.hotkey != self._settings.hotkey
        autostart_changed = updated.autostart != self._settings.autostart
        self._settings = updated
        save_settings(self._settings)
        if autostart_changed:
            set_autostart(self._settings.autostart)
        if hotkey_changed:
            self._register_hotkey(notify_on_fail=True)
        self._tray.refresh(self._settings, self._history.items())

    def shutdown(self) -> None:
        """Корректно снимает хоткей, отменяет фоновые вызовы и завершает приложение."""
        self._cancel_active_run()
        if self._hotkey_registered:
            unregister_windows_hotkey(self._hwnd_id, _HOTKEY_ID)
            self._hotkey_registered = False
        safe_delete_file(self._active_screenshot)
        self._tray.hide()
        self._app.quit()


def _acquire_single_instance() -> QLocalServer | None:
    probe = QLocalSocket()
    probe.connectToServer(_INSTANCE_SOCKET)
    if probe.waitForConnected(150):
        probe.disconnectFromServer()
        return None
    QLocalServer.removeServer(_INSTANCE_SOCKET)
    server = QLocalServer()
    if not server.listen(_INSTANCE_SOCKET):
        return None
    return server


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

    controller = GropPeekController(app)
    if args.smoke_test:
        QTimer.singleShot(250, controller.shutdown)
    code = app.exec()
    if server is not None:
        server.close()
    return code
