"""Полноэкранный селектор произвольной области на всех мониторах."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QWidget

from grop_peek.ui.theme import ACCENT


def logical_rect_to_physical(
    left: int,
    top: int,
    width: int,
    height: int,
    screen_left: int,
    screen_top: int,
    dpr: float,
) -> tuple[int, int, int, int]:
    """Переводит логический прямоугольник Qt в физические пиксели экрана."""
    phys_left = screen_left + round((left - screen_left) * dpr)
    phys_top = screen_top + round((top - screen_top) * dpr)
    phys_w = max(1, round(width * dpr))
    phys_h = max(1, round(height * dpr))
    return (phys_left, phys_top, phys_w, phys_h)


class RegionSelector(QWidget):
    """Прозрачное окно поверх рабочего стола для выбора прямоугольника мышью."""

    selected = Signal(int, int, int, int)
    cancelled = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self._origin: QPoint | None = None
        self._current: QPoint | None = None
        self._virtual_rect = QRect()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def start(self) -> None:
        """Покрывает все мониторы и ждёт выделения области или отмены по Esc."""
        combined = QRect()
        for screen in QGuiApplication.screens():
            combined = combined.united(screen.geometry())
        self._virtual_rect = combined
        self._origin = None
        self._current = None
        self.setGeometry(combined)
        self.show()
        self.raise_()
        self.activateWindow()

    def _selection_rect(self) -> QRect:
        if self._origin is None or self._current is None:
            return QRect()
        return QRect(self._origin, self._current).normalized()

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 105))

        rect = self._selection_rect()
        if rect.isValid() and rect.width() > 2 and rect.height() > 2:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            painter.fillRect(rect, Qt.GlobalColor.transparent)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            painter.setPen(QPen(QColor(ACCENT), 2))
            painter.drawRect(rect)

            label = f"{rect.width()} × {rect.height()}"
            painter.setPen(QColor("#EDF2F7"))
            painter.drawText(rect.left() + 6, max(18, rect.top() - 8), label)
        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.hide()
            self.cancelled.emit()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.position().toPoint()
            self._current = self._origin
            self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._origin is not None:
            self._current = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._origin is None:
            return
        self._current = event.position().toPoint()
        rect = self._selection_rect()
        self.hide()
        if rect.width() < 8 or rect.height() < 8:
            self.cancelled.emit()
            return
        global_left = self._virtual_rect.left() + rect.left()
        global_top = self._virtual_rect.top() + rect.top()
        screen = QGuiApplication.screenAt(QPoint(global_left, global_top)) or (
            QGuiApplication.primaryScreen()
        )
        if screen is not None:
            # shortcut: cross-monitor mixed-DPI span uses the starting screen DPR
            geom = screen.geometry()
            phys_left, phys_top, phys_w, phys_h = logical_rect_to_physical(
                global_left,
                global_top,
                rect.width(),
                rect.height(),
                geom.left(),
                geom.top(),
                float(screen.devicePixelRatio()),
            )
            self.selected.emit(phys_left, phys_top, phys_w, phys_h)
            return
        self.selected.emit(global_left, global_top, rect.width(), rect.height())

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            self.cancelled.emit()
            return
        super().keyPressEvent(event)
