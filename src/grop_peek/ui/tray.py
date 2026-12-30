"""Иконка системного трея с меню пресетов, историей и быстрыми действиями."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from grop_peek import APP_NAME
from grop_peek.config import Settings
from grop_peek.history import HistoryEntry
from grop_peek.ui.theme import build_app_icon


class TrayController(QSystemTrayIcon):
    """Управляет контекстным меню трея и событиями пользователя."""

    capture_default_requested = Signal()
    capture_fullscreen_requested = Signal()
    capture_region_requested = Signal()
    preset_selected = Signal(str)
    history_selected = Signal(object)
    history_cleared = Signal()
    settings_requested = Signal()
    quit_requested = Signal()

    def __init__(self, settings: Settings) -> None:
        super().__init__(build_app_icon(64))
        self._menu = QMenu()
        self._preset_menu = QMenu("Пресет", self._menu)
        self._history_menu = QMenu("История (0)", self._menu)
        self._settings = settings
        self._history: list[HistoryEntry] = []

        self.setContextMenu(self._menu)
        self.activated.connect(self._on_activated)
        self.refresh(settings, [])

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.capture_default_requested.emit()

    def refresh(self, settings: Settings, history: list[HistoryEntry]) -> None:
        """Перестраивает меню трея и подсказку при изменении настроек или истории."""
        self._settings = settings
        self._history = history
        self.setToolTip(f"{APP_NAME} — {settings.hotkey}")

        self._menu.clear()
        mode_text = "область" if settings.capture_mode == "region" else "экран"
        snap_action = self._menu.addAction(f"Сделать снимок ({mode_text})  [{settings.hotkey}]")
        snap_action.triggered.connect(self.capture_default_requested.emit)

        full_action = self._menu.addAction("Снять весь монитор")
        full_action.triggered.connect(self.capture_fullscreen_requested.emit)
        region_action = self._menu.addAction("Выделить область")
        region_action.triggered.connect(self.capture_region_requested.emit)
        self._menu.addSeparator()

        self._rebuild_preset_menu()
        self._menu.addMenu(self._preset_menu)

        self._rebuild_history_menu()
        self._menu.addMenu(self._history_menu)
        self._menu.addSeparator()

        settings_action = self._menu.addAction("Настройки…")
        settings_action.triggered.connect(self.settings_requested.emit)
        quit_action = self._menu.addAction("Выход")
        quit_action.triggered.connect(self.quit_requested.emit)

    def _rebuild_preset_menu(self) -> None:
        self._preset_menu.clear()
        group = QActionGroup(self._preset_menu)
        group.setExclusive(True)
        for preset in self._settings.presets:
            action = self._preset_menu.addAction(preset.name)
            action.setCheckable(True)
            action.setChecked(preset.id == self._settings.active_preset_id)
            preset_id = preset.id
            action.triggered.connect(
                lambda _checked=False, pid=preset_id: self.preset_selected.emit(pid)
            )
            group.addAction(action)

    def _rebuild_history_menu(self) -> None:
        self._history_menu.clear()
        self._history_menu.setTitle(f"История ({len(self._history)})")
        if not self._history:
            empty = self._history_menu.addAction("Пока пусто")
            empty.setEnabled(False)
            return
        for entry in self._history:
            action = self._history_menu.addAction(entry.summary())
            action.triggered.connect(lambda _checked=False, e=entry: self.history_selected.emit(e))
        self._history_menu.addSeparator()
        clear_action = self._history_menu.addAction("Очистить историю")
        clear_action.triggered.connect(self.history_cleared.emit)
