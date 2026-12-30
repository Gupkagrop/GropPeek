"""Иконка системного трея с меню захвата, палитры, пресетов и истории."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from grop_peek import APP_NAME
from grop_peek.config import Settings
from grop_peek.history import HistoryEntry
from grop_peek.ui.theme import TRAY_MENU_QSS, build_app_icon

_MODE_LABELS: dict[str, str] = {
    "fullscreen": "экран",
    "region": "область",
    "window": "окно",
}


class TrayController(QSystemTrayIcon):
    """Управляет контекстным меню трея и событиями пользователя."""

    capture_default_requested = Signal()
    capture_fullscreen_requested = Signal()
    capture_region_requested = Signal()
    capture_window_requested = Signal()
    multi_shot_requested = Signal()
    palette_requested = Signal()
    clipboard_requested = Signal()
    preset_selected = Signal(str)
    history_selected = Signal(object)
    history_search_requested = Signal()
    history_cleared = Signal()
    exclude_capture_toggled = Signal(bool)
    settings_requested = Signal()
    quit_requested = Signal()

    def __init__(self, settings: Settings) -> None:
        super().__init__(build_app_icon(64))
        self._menu = QMenu()
        self._capture_menu = QMenu("Захват", self._menu)
        self._preset_menu = QMenu("Пресет", self._menu)
        self._history_menu = QMenu("История (0)", self._menu)
        for menu in (self._menu, self._capture_menu, self._preset_menu, self._history_menu):
            menu.setStyleSheet(TRAY_MENU_QSS)
        self._settings = settings
        self._history: list[HistoryEntry] = []

        self.setContextMenu(self._menu)
        self.activated.connect(self._on_activated)
        self.refresh(settings, [])

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.capture_default_requested.emit()

    @staticmethod
    def _with_hotkey(label: str, hotkey: str) -> str:
        cleaned = hotkey.strip()
        return f"{label}  [{cleaned}]" if cleaned else label

    def refresh(self, settings: Settings, history: list[HistoryEntry]) -> None:
        """Перестраивает меню трея и подсказку при изменении настроек или истории."""
        self._settings = settings
        self._history = history
        self.setToolTip(f"{APP_NAME} — {settings.hotkey}")

        self._menu.clear()

        mode_text = _MODE_LABELS.get(settings.capture_mode, "экран")
        snap_action = self._menu.addAction(
            self._with_hotkey(f"Сделать снимок ({mode_text})", settings.hotkey)
        )
        snap_action.triggered.connect(self.capture_default_requested.emit)

        palette_action = self._menu.addAction(
            self._with_hotkey("Палитра действий", settings.palette_hotkey)
        )
        palette_action.triggered.connect(self.palette_requested.emit)

        clipboard_action = self._menu.addAction(
            self._with_hotkey("Текст / Буфер", settings.clipboard_hotkey)
        )
        clipboard_action.triggered.connect(self.clipboard_requested.emit)

        self._rebuild_capture_menu()
        self._menu.addMenu(self._capture_menu)
        self._menu.addSeparator()

        self._rebuild_preset_menu()
        self._menu.addMenu(self._preset_menu)

        self._rebuild_history_menu()
        self._menu.addMenu(self._history_menu)

        exclude_action = self._menu.addAction("Скрывать от захвата экрана")
        exclude_action.setCheckable(True)
        exclude_action.setChecked(settings.exclude_from_capture)
        exclude_action.triggered.connect(self.exclude_capture_toggled.emit)
        self._menu.addSeparator()

        settings_action = self._menu.addAction("Настройки…")
        settings_action.triggered.connect(self.settings_requested.emit)
        quit_action = self._menu.addAction("Выход")
        quit_action.triggered.connect(self.quit_requested.emit)

    def _rebuild_capture_menu(self) -> None:
        self._capture_menu.clear()

        full_action = self._capture_menu.addAction("Весь монитор")
        full_action.triggered.connect(self.capture_fullscreen_requested.emit)

        region_action = self._capture_menu.addAction("Выделить область")
        region_action.triggered.connect(self.capture_region_requested.emit)

        window_action = self._capture_menu.addAction("Активное окно")
        window_action.triggered.connect(self.capture_window_requested.emit)

        multi_action = self._capture_menu.addAction("Серия скриншотов…")
        multi_action.triggered.connect(self.multi_shot_requested.emit)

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
        else:
            for entry in self._history[:10]:
                action = self._history_menu.addAction(entry.summary())
                action.triggered.connect(
                    lambda _checked=False, e=entry: self.history_selected.emit(e)
                )

        self._history_menu.addSeparator()
        search_action = self._history_menu.addAction("Поиск и экспорт…")
        search_action.triggered.connect(self.history_search_requested.emit)

        clear_action = self._history_menu.addAction("Очистить историю")
        clear_action.setEnabled(bool(self._history))
        clear_action.triggered.connect(self.history_cleared.emit)
