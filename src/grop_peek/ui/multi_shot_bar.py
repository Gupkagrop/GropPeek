"""Компактная плавающая панель для серийного захвата нескольких снимков."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from grop_peek.ui.theme import (
    ACCENT,
    BG_CARD_ALT,
    BG_DARK,
    BORDER_SUBTLE,
    TEXT_MUTED,
    TEXT_PRIMARY,
)


class MultiShotBar(QWidget):
    """Плавающая панель вверху монитора для сбора серии скриншотов."""

    capture_requested = Signal(str)
    submit_requested = Signal()
    cancelled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._max_shots = 5
        self._count = 0

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        root = QHBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 8)
        root.setSpacing(8)

        self._counter_label = QLabel("Серия: 0 / 5")
        self._counter_label.setStyleSheet(
            f"color: {TEXT_PRIMARY}; font-size: 12px; font-weight: 700;"
        )
        root.addWidget(self._counter_label)

        btn_style = f"""
            QPushButton {{
                background-color: {BG_CARD_ALT};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: 6px;
                padding: 5px 10px;
                font-size: 12px;
                font-weight: 500;
            }}
            QPushButton:hover:enabled {{
                border-color: {ACCENT};
                background-color: #283145;
            }}
            QPushButton:disabled {{
                color: {TEXT_MUTED};
                border-color: {BORDER_SUBTLE};
                background-color: {BG_DARK};
            }}
        """

        self._add_screen_btn = QPushButton("+ Экран")
        self._add_region_btn = QPushButton("+ Область")
        self._add_window_btn = QPushButton("+ Окно")
        for btn, mode in (
            (self._add_screen_btn, "fullscreen"),
            (self._add_region_btn, "region"),
            (self._add_window_btn, "window"),
        ):
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(btn_style)
            btn.clicked.connect(lambda _checked=False, m=mode: self.capture_requested.emit(m))
            root.addWidget(btn)

        self._add_buttons: tuple[QPushButton, ...] = (
            self._add_screen_btn,
            self._add_region_btn,
            self._add_window_btn,
        )

        self._submit_btn = QPushButton("Отправить")
        self._submit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._submit_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {ACCENT};
                color: #0B1120;
                border: none;
                border-radius: 6px;
                padding: 5px 12px;
                font-size: 12px;
                font-weight: 700;
            }}
            QPushButton:hover:enabled {{ background-color: #7DD3FC; }}
            QPushButton:disabled {{
                background-color: {BG_CARD_ALT};
                color: {TEXT_MUTED};
            }}
            """
        )
        self._submit_btn.clicked.connect(self.submit_requested.emit)
        root.addWidget(self._submit_btn)

        close_btn = QPushButton("×")
        close_btn.setFixedSize(24, 24)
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
        close_btn.clicked.connect(self._on_cancel)
        root.addWidget(close_btn)

        self.set_count(0)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg = QColor(BG_DARK)
        bg.setAlpha(242)
        painter.setBrush(bg)
        painter.setPen(QPen(QColor(BORDER_SUBTLE), 1))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 10, 10)
        painter.end()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._on_cancel()
            return
        super().keyPressEvent(event)

    def _position_top_center(self) -> None:
        root_layout = self.layout()
        if root_layout is not None:
            root_layout.activate()
        self.adjustSize()

        cursor = QCursor.pos()
        screen = QGuiApplication.screenAt(cursor) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        x = avail.left() + max(0, (avail.width() - self.width()) // 2)
        y = avail.top() + 14
        self.move(x, y)

    def _on_cancel(self) -> None:
        self.hide()
        self.cancelled.emit()

    def start(self, max_shots: int = 5) -> None:
        """Открывает панель серии наверху активного монитора и сбрасывает счётчик."""
        self._max_shots = max(1, max_shots)
        self.set_count(0)
        self._position_top_center()
        self.show()
        self.raise_()

    def set_count(self, count: int) -> None:
        """Обновляет счётчик кадров и доступность кнопок добавления и отправки."""
        self._count = max(0, count)
        self._counter_label.setText(f"Серия: {self._count} / {self._max_shots}")
        can_add = self._count < self._max_shots
        for btn in self._add_buttons:
            btn.setEnabled(can_add)
        self._submit_btn.setEnabled(self._count > 0)

    def finish(self) -> None:
        """Скрывает панель после завершения или отмены серии."""
        self.hide()
