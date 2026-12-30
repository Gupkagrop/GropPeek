"""Быстрая палитра действий в стиле Spotlight возле курсора."""

from __future__ import annotations

from typing import Literal

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from grop_peek.config import Settings
from grop_peek.ui.theme import (
    ACCENT,
    BG_CARD,
    BG_CARD_ALT,
    BG_DARK,
    BORDER_SUBTLE,
    TEXT_MUTED,
    TEXT_PRIMARY,
)

PaletteSource = Literal["fullscreen", "region", "window", "multi", "clipboard"]
PaletteExecutionMode = Literal["default", "parallel", "race", "fallback", "agy_only", "codex_only"]

_SOURCE_PILLS: tuple[tuple[PaletteSource, str], ...] = (
    ("fullscreen", "Экран"),
    ("region", "Область"),
    ("window", "Окно"),
    ("multi", "Серия"),
    ("clipboard", "Текст/Буфер"),
)

_EXECUTION_MODES: tuple[tuple[PaletteExecutionMode, str], ...] = (
    ("default", "Режим: по умолчанию"),
    ("parallel", "Параллельно (agy + codex)"),
    ("race", "Гонка (первый быстрый)"),
    ("fallback", "Резервный (agy → codex)"),
    ("agy_only", "Только agy"),
    ("codex_only", "Только codex"),
)

_DIGIT_KEYS: tuple[Qt.Key, ...] = (
    Qt.Key.Key_1,
    Qt.Key.Key_2,
    Qt.Key.Key_3,
    Qt.Key.Key_4,
    Qt.Key.Key_5,
    Qt.Key.Key_6,
)


class ActionPalette(QWidget):
    """Всплывающая тёмная палитра для выбора источника, пресета и промпта."""

    submitted = Signal(dict)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._source_buttons: dict[PaletteSource, QPushButton] = {}
        self._selected_source: PaletteSource = "fullscreen"

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(500)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel("GropPeek · Быстрый запуск")
        title.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 700;")
        header.addWidget(title)

        hint = QLabel("Enter — запуск · 1–6 — пресет · Esc — скрыть")
        hint.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        header.addWidget(hint)
        header.addStretch(1)

        close_btn = QPushButton("×")
        close_btn.setFixedSize(22, 22)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setStyleSheet(
            f"""
            QPushButton {{
                background: transparent;
                color: {TEXT_MUTED};
                border: none;
                font-size: 16px;
                font-weight: 700;
            }}
            QPushButton:hover {{ color: {TEXT_PRIMARY}; }}
            """
        )
        close_btn.clicked.connect(self.hide)
        header.addWidget(close_btn)
        root.addLayout(header)

        pills_row = QHBoxLayout()
        pills_row.setSpacing(6)
        self._source_group = QButtonGroup(self)
        self._source_group.setExclusive(True)
        for source_id, label in _SOURCE_PILLS:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(
                f"""
                QPushButton {{
                    background-color: {BG_CARD_ALT};
                    color: {TEXT_MUTED};
                    border: 1px solid {BORDER_SUBTLE};
                    border-radius: 14px;
                    padding: 5px 11px;
                    font-size: 12px;
                    font-weight: 500;
                }}
                QPushButton:hover {{
                    border-color: {ACCENT};
                    color: {TEXT_PRIMARY};
                }}
                QPushButton:checked {{
                    background-color: {ACCENT};
                    color: #0B1120;
                    border-color: {ACCENT};
                    font-weight: 700;
                }}
                """
            )
            btn.clicked.connect(lambda _checked=False, s=source_id: self._set_source(s))
            self._source_group.addButton(btn)
            self._source_buttons[source_id] = btn
            pills_row.addWidget(btn)
        pills_row.addStretch(1)
        root.addLayout(pills_row)

        self._prompt_edit = QLineEdit()
        self._prompt_edit.setPlaceholderText(
            "Свой запрос к скриншоту или тексту (Enter — отправить выбранный пресет)…"
        )
        self._prompt_edit.setStyleSheet(
            f"""
            QLineEdit {{
                background-color: {BG_CARD};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: 8px;
                padding: 9px 11px;
                font-size: 13px;
                selection-background-color: {ACCENT};
                selection-color: #0B1120;
            }}
            QLineEdit:focus {{ border-color: {ACCENT}; }}
            """
        )
        self._prompt_edit.returnPressed.connect(self._submit)
        self._prompt_edit.installEventFilter(self)
        root.addWidget(self._prompt_edit)

        self._preset_list = QListWidget()
        self._preset_list.setMaximumHeight(196)
        self._preset_list.setStyleSheet(
            f"""
            QListWidget {{
                background-color: {BG_CARD};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: 8px;
                padding: 4px;
                outline: none;
                font-size: 13px;
            }}
            QListWidget::item {{
                padding: 6px 10px;
                border-radius: 6px;
            }}
            QListWidget::item:selected {{
                background-color: {BG_CARD_ALT};
                color: {ACCENT};
                font-weight: 600;
            }}
            QListWidget::item:hover:!selected {{
                background-color: rgba(33, 40, 56, 150);
            }}
            """
        )
        self._preset_list.itemDoubleClicked.connect(lambda _item: self._submit())
        root.addWidget(self._preset_list)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self._mode_combo = QComboBox()
        for mode_id, mode_label in _EXECUTION_MODES:
            self._mode_combo.addItem(mode_label, mode_id)
        self._mode_combo.setStyleSheet(
            f"""
            QComboBox {{
                background-color: {BG_CARD_ALT};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: 6px;
                padding: 6px 10px;
                font-size: 12px;
                min-width: 195px;
            }}
            QComboBox:focus {{ border-color: {ACCENT}; }}
            """
        )
        footer.addWidget(self._mode_combo)
        footer.addStretch(1)

        submit_btn = QPushButton("Запустить")
        submit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        submit_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {ACCENT};
                color: #0B1120;
                border: none;
                border-radius: 6px;
                padding: 7px 16px;
                font-size: 12px;
                font-weight: 700;
            }}
            QPushButton:hover {{ background-color: #7DD3FC; }}
            """
        )
        submit_btn.clicked.connect(self._submit)
        footer.addWidget(submit_btn)
        root.addLayout(footer)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg = QColor(BG_DARK)
        bg.setAlpha(246)
        painter.setBrush(bg)
        painter.setPen(QPen(QColor(BORDER_SUBTLE), 1))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)
        painter.end()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self._handle_navigation_key(event):
            return
        super().keyPressEvent(event)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            watched is self._prompt_edit
            and event.type() == QEvent.Type.KeyPress
            and isinstance(event, QKeyEvent)
            and self._handle_navigation_key(event)
        ):
            return True
        return super().eventFilter(watched, event)

    def _handle_navigation_key(self, event: QKeyEvent) -> bool:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.hide()
            return True
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._submit()
            return True
        if key == Qt.Key.Key_Up:
            self._move_preset_selection(-1)
            return True
        if key == Qt.Key.Key_Down:
            self._move_preset_selection(1)
            return True
        if key in _DIGIT_KEYS:
            has_ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            if has_ctrl or not self._prompt_edit.text():
                idx = _DIGIT_KEYS.index(Qt.Key(key))
                if idx < self._preset_list.count():
                    self._preset_list.setCurrentRow(idx)
                return True
        return False

    def _move_preset_selection(self, delta: int) -> None:
        count = self._preset_list.count()
        if count == 0:
            return
        current = self._preset_list.currentRow()
        next_row = 0 if current < 0 else max(0, min(count - 1, current + delta))
        self._preset_list.setCurrentRow(next_row)

    def _set_source(self, source: PaletteSource) -> None:
        self._selected_source = source
        btn = self._source_buttons.get(source)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)

    def _position_near_cursor(self) -> None:
        root_layout = self.layout()
        if root_layout is not None:
            root_layout.activate()
        self.adjustSize()

        cursor = QCursor.pos()
        screen = QGuiApplication.screenAt(cursor) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        margin = 12
        w, h = self.width(), self.height()

        min_x = avail.left() + margin
        max_x = max(min_x, avail.right() - w - margin)
        min_y = avail.top() + margin
        max_y = max(min_y, avail.bottom() - h - margin)

        x = min(max(cursor.x() - w // 2, min_x), max_x)
        y = min(max(cursor.y() + 18, min_y), max_y)
        self.move(x, y)

    def open_near_cursor(self, settings: Settings) -> None:
        """Открывает палитру возле курсора и заполняет её данными из настроек."""
        self._prompt_edit.clear()

        initial_source: PaletteSource = (
            settings.capture_mode if settings.capture_mode in self._source_buttons else "fullscreen"
        )
        self._set_source(initial_source)

        self._mode_combo.setCurrentIndex(0)

        self._preset_list.clear()
        selected_row = 0
        for idx, preset in enumerate(settings.presets):
            prefix = f"{idx + 1}. " if idx < 6 else "• "
            item = QListWidgetItem(f"{prefix}{preset.name}")
            item.setData(Qt.ItemDataRole.UserRole, preset.id)
            item.setToolTip(preset.prompt)
            self._preset_list.addItem(item)
            if preset.id == settings.active_preset_id:
                selected_row = idx
        if self._preset_list.count() > 0:
            self._preset_list.setCurrentRow(selected_row)

        self._position_near_cursor()
        self.show()
        self.raise_()
        self.activateWindow()
        self._prompt_edit.setFocus()

    def _submit(self) -> None:
        current_item = self._preset_list.currentItem()
        preset_id = (
            str(current_item.data(Qt.ItemDataRole.UserRole)) if current_item is not None else ""
        )
        mode_data = self._mode_combo.currentData()
        execution_mode = str(mode_data) if mode_data is not None else "default"
        payload = {
            "source": self._selected_source,
            "preset_id": preset_id,
            "custom_prompt": self._prompt_edit.text().strip(),
            "execution_mode": execution_mode,
        }
        self.hide()
        self.submitted.emit(payload)
