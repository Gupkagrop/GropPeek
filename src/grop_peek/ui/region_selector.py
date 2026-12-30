"""Полноэкранный селектор произвольной области с тактильным стеклянным видоискателем."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QWidget

from grop_peek.ui.theme import TEXT_PRIMARY

_HINT_TEXT = "Выделите область  ·  Esc или ПКМ — отмена"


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

    @staticmethod
    def _draw_glass_pill(painter: QPainter, text: str, center_x: float, top_y: float) -> None:
        font = QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        pad_x = 12.0
        pad_y = 6.0
        pill_w = float(metrics.horizontalAdvance(text)) + pad_x * 2.0
        pill_h = float(metrics.height()) + pad_y * 2.0
        pill_rect = QRectF(center_x - pill_w / 2.0, top_y, pill_w, pill_h)
        radius = pill_h / 2.0

        # Мягкая тень под пилюлей
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(2, 5, 12, 95))
        painter.drawRoundedRect(pill_rect.translated(0.0, 2.0), radius, radius)

        bg_grad = QLinearGradient(pill_rect.topLeft(), pill_rect.bottomLeft())
        bg_grad.setColorAt(0.0, QColor(24, 26, 32, 228))
        bg_grad.setColorAt(1.0, QColor(14, 16, 20, 236))
        painter.setBrush(bg_grad)
        painter.setPen(QPen(QColor(255, 255, 255, 42), 1.0))
        painter.drawRoundedRect(pill_rect, radius, radius)

        painter.setPen(QColor(TEXT_PRIMARY))
        painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, text)

    @staticmethod
    def _draw_corner_brackets(painter: QPainter, rect: QRectF) -> None:
        leg = min(10.0, rect.width() * 0.35, rect.height() * 0.35)
        if leg < 3.0:
            return
        pen = QPen(QColor("#F9FAFB"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)

        left, top, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
        # Левый верхний
        painter.drawLine(QPointF(left, top + leg), QPointF(left, top))
        painter.drawLine(QPointF(left, top), QPointF(left + leg, top))
        # Правый верхний
        painter.drawLine(QPointF(right - leg, top), QPointF(right, top))
        painter.drawLine(QPointF(right, top), QPointF(right, top + leg))
        # Левый нижний
        painter.drawLine(QPointF(left, bottom - leg), QPointF(left, bottom))
        painter.drawLine(QPointF(left, bottom), QPointF(left + leg, bottom))
        # Правый нижний
        painter.drawLine(QPointF(right - leg, bottom), QPointF(right, bottom))
        painter.drawLine(QPointF(right, bottom), QPointF(right, bottom - leg))

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(10, 11, 14, 128))

        rect = self._selection_rect()
        if self._origin is None:
            cursor_screen = QGuiApplication.screenAt(QCursor.pos()) or (
                QGuiApplication.primaryScreen()
            )
            if cursor_screen is not None:
                avail = cursor_screen.availableGeometry()
                local_cx = float(avail.center().x() - self._virtual_rect.left())
                local_top = float(avail.top() - self._virtual_rect.top()) + 28.0
            else:
                local_cx = float(self.width()) / 2.0
                local_top = 28.0
            self._draw_glass_pill(painter, _HINT_TEXT, local_cx, local_top)
            painter.end()
            return

        if rect.isValid() and rect.width() > 2 and rect.height() > 2:
            sel = QRectF(rect)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            painter.fillRect(rect, Qt.GlobalColor.transparent)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

            # Строгий внешний контур и тонкая серебристо-белая рамка видоискателя
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(0, 0, 0, 110), 2.5))
            painter.drawRect(sel)
            painter.setPen(QPen(QColor(243, 244, 246, 200), 1.0))
            painter.drawRect(sel)

            self._draw_corner_brackets(painter, sel)

            dim_text = f"{rect.width()} × {rect.height()} px"
            pill_top = sel.top() - 34.0 if sel.top() >= 42.0 else sel.top() + 8.0
            pill_cx = max(72.0, min(float(self.width()) - 72.0, sel.left() + 60.0))
            self._draw_glass_pill(painter, dim_text, pill_cx, pill_top)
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
