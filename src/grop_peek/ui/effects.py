"""Примитивы матового дымчатого стекла, DWM-хрома и сдержанных анимаций Qt."""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import math
import sys
from typing import Literal

from PySide6.QtCore import QEasingCurve, QObject, QPointF, QRect, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QHideEvent,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
    QShowEvent,
)
from PySide6.QtWidgets import QWidget

SHADOW_MARGIN = 10

_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_DWMWA_BORDER_COLOR = 34
_DWMWCP_ROUND = 2
_GRAPHITE_BORDER_COLORREF = 0x003E332E  # BGR для #2E333E

JewelState = Literal["loading", "ok", "error", "cancelled", "judge"]


def apply_win11_dark_titlebar(hwnd: int) -> bool:
    """Включает тёмную рамку, скругление и графитовую границу окна через Win11 DWM."""
    if sys.platform != "win32" or hwnd <= 0:
        return False
    if QGuiApplication.platformName() == "offscreen":
        return False
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return False
    dwmapi = getattr(windll, "dwmapi", None)
    if dwmapi is None:
        return False
    try:
        win_handle = ctypes.wintypes.HWND(hwnd)
        dark_mode = ctypes.c_int(1)
        corner_pref = ctypes.c_int(_DWMWCP_ROUND)
        border_color = ctypes.c_uint32(_GRAPHITE_BORDER_COLORREF)
        r1 = int(
            dwmapi.DwmSetWindowAttribute(
                win_handle,
                _DWMWA_USE_IMMERSIVE_DARK_MODE,
                ctypes.byref(dark_mode),
                ctypes.sizeof(dark_mode),
            )
        )
        dwmapi.DwmSetWindowAttribute(
            win_handle,
            _DWMWA_WINDOW_CORNER_PREFERENCE,
            ctypes.byref(corner_pref),
            ctypes.sizeof(corner_pref),
        )
        dwmapi.DwmSetWindowAttribute(
            win_handle,
            _DWMWA_BORDER_COLOR,
            ctypes.byref(border_color),
            ctypes.sizeof(border_color),
        )
        return r1 == 0
    except OSError, AttributeError:
        return False


def paint_glass_shell(
    painter: QPainter,
    rect: QRect,
    *,
    opacity: float,
    radius: float = 12.0,
    shadow_margin: int = SHADOW_MARGIN,
    y_offset: float = 0.0,
    accent_alpha: int = 0,
) -> None:
    """Рисует строгую матово-дымчатую оболочку с мягкой тенью и тонкой фаской."""
    del accent_alpha
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    shell = QRectF(rect).adjusted(
        float(shadow_margin),
        float(shadow_margin) + y_offset,
        float(-shadow_margin),
        float(-shadow_margin) + y_offset,
    )
    if shell.width() <= 4.0 or shell.height() <= 4.0:
        painter.restore()
        return

    # 5-ступенчатая сдержанная тень без неонового ореола
    shadow_steps: tuple[tuple[float, float, int], ...] = (
        (6.0, 2.6, 4),
        (4.5, 2.2, 8),
        (3.0, 1.8, 14),
        (1.8, 1.4, 22),
        (0.8, 1.0, 32),
    )
    painter.setPen(Qt.PenStyle.NoPen)
    for expand, down, alpha in shadow_steps:
        shadow_rect = shell.adjusted(-expand, -expand + down, expand, expand + down)
        painter.setBrush(QColor(0, 0, 0, alpha))
        painter.drawRoundedRect(shadow_rect, radius + expand * 0.65, radius + expand * 0.65)

    shell_path = QPainterPath()
    shell_path.addRoundedRect(shell, radius, radius)

    clamped_opacity = max(0.35, min(1.0, opacity))
    shell_alpha = int(clamped_opacity * 255.0 * 0.82)

    painter.save()
    painter.setClipPath(shell_path)

    # Нейтральный вертикальный градиент дымчатого графитового стекла
    body_grad = QLinearGradient(shell.topLeft(), shell.bottomLeft())
    body_grad.setColorAt(0.0, QColor(26, 28, 34, shell_alpha))
    body_grad.setColorAt(1.0, QColor(17, 19, 23, min(244, shell_alpha + 14)))
    painter.fillRect(shell, body_grad)

    # Едва заметная верхняя грань матового стекла (12 px)
    sheen_height = min(12.0, shell.height() * 0.25)
    sheen_rect = QRectF(shell.left(), shell.top(), shell.width(), sheen_height)
    sheen_grad = QLinearGradient(sheen_rect.topLeft(), sheen_rect.bottomLeft())
    sheen_grad.setColorAt(0.0, QColor(255, 255, 255, 12))
    sheen_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.fillRect(sheen_rect, sheen_grad)

    painter.restore()

    # Чёткий внешний тёмный контур
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(0, 0, 0, 185), 1.0))
    painter.drawRoundedRect(shell, radius, radius)

    # Бритвенно-тонкая нейтральная внутренняя фаска
    bevel_rect = shell.adjusted(1.0, 1.0, -1.0, -1.0)
    bevel_grad = QLinearGradient(bevel_rect.topLeft(), bevel_rect.bottomLeft())
    bevel_grad.setColorAt(0.0, QColor(255, 255, 255, 42))
    bevel_grad.setColorAt(0.22, QColor(255, 255, 255, 14))
    bevel_grad.setColorAt(1.0, QColor(255, 255, 255, 10))
    painter.setPen(QPen(bevel_grad, 1.0))
    painter.drawRoundedRect(bevel_rect, max(1.0, radius - 1.0), max(1.0, radius - 1.0))

    painter.restore()


def paint_tactile_card(
    painter: QPainter,
    rect: QRect,
    *,
    radius: float = 8.0,
    border_color: QColor | None = None,
    sweep_progress: float = 0.0,
    is_judge: bool = False,
) -> None:
    """Рисует строгую матово-графитовую карточку с тонкой фаской и тихим свайпом."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    card_rect = QRectF(rect).adjusted(1.0, 1.0, -1.0, -1.5)
    if card_rect.width() <= 4.0 or card_rect.height() <= 4.0:
        painter.restore()
        return

    # Сдержанная приземлённая микро-тень
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 52))
    painter.drawRoundedRect(card_rect.translated(0.0, 1.0), radius, radius)

    card_path = QPainterPath()
    card_path.addRoundedRect(card_rect, radius, radius)

    painter.save()
    painter.setClipPath(card_path)

    body_grad = QLinearGradient(card_rect.topLeft(), card_rect.bottomLeft())
    if is_judge:
        body_grad.setColorAt(0.0, QColor(38, 42, 52, 178))
        body_grad.setColorAt(1.0, QColor(26, 29, 36, 194))
    else:
        body_grad.setColorAt(0.0, QColor(34, 37, 44, 165))
        body_grad.setColorAt(1.0, QColor(24, 26, 32, 182))
    painter.fillRect(card_rect, body_grad)

    # Тонкий верхний край (8 px)
    sheen_height = min(8.0, card_rect.height() * 0.25)
    sheen_rect = QRectF(card_rect.left(), card_rect.top(), card_rect.width(), sheen_height)
    sheen_grad = QLinearGradient(sheen_rect.topLeft(), sheen_rect.bottomLeft())
    sheen_grad.setColorAt(0.0, QColor(255, 255, 255, 10))
    sheen_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.fillRect(sheen_rect, sheen_grad)

    # Тихий серебристый свайп при прибытии ответа
    if 0.0 < sweep_progress < 1.0:
        band_width = max(64.0, card_rect.width() * 0.30)
        travel = card_rect.width() + band_width * 2.0
        center_x = card_rect.left() - band_width + travel * sweep_progress
        peak_alpha = int(24.0 * math.sin(math.pi * sweep_progress))
        sweep_grad = QLinearGradient(
            QPointF(center_x - band_width * 0.5, card_rect.top()),
            QPointF(center_x + band_width * 0.5, card_rect.bottom()),
        )
        sweep_grad.setColorAt(0.0, QColor(255, 255, 255, 0))
        sweep_grad.setColorAt(0.5, QColor(255, 255, 255, peak_alpha))
        sweep_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(card_rect, sweep_grad)

    painter.restore()

    # Чёткий внешний шов
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(0, 0, 0, 150), 1.0))
    painter.drawRoundedRect(card_rect, radius, radius)

    # Внутренняя строгая hairline-фаска
    inner = card_rect.adjusted(1.0, 1.0, -1.0, -1.0)
    if border_color is not None:
        top_rim = QColor(border_color)
        top_rim.setAlpha(95)
        mid_rim = QColor(border_color)
        mid_rim.setAlpha(42)
        bottom_rim = QColor(border_color)
        bottom_rim.setAlpha(48)
    else:
        top_rim = QColor(255, 255, 255, 32)
        mid_rim = QColor(255, 255, 255, 14)
        bottom_rim = QColor(255, 255, 255, 10)

    rim_grad = QLinearGradient(inner.topLeft(), inner.bottomLeft())
    rim_grad.setColorAt(0.0, top_rim)
    rim_grad.setColorAt(0.32, mid_rim)
    rim_grad.setColorAt(1.0, bottom_rim)
    painter.setPen(QPen(rim_grad, 1.0))
    painter.drawRoundedRect(inner, max(1.0, radius - 1.0), max(1.0, radius - 1.0))

    painter.restore()


class GlassEntranceAnimator(QObject):
    """Анимирует прозрачность и внутреннее смещение стекла без изменения widget.pos()."""

    def __init__(
        self,
        target: QWidget,
        *,
        start_offset: float = 4.0,
        duration_ms: int = 160,
    ) -> None:
        super().__init__(target)
        self._target = target
        self._start_offset = start_offset
        self._float_offset = 0.0

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(max(1, duration_ms))
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_value_changed)
        self._anim.finished.connect(self._on_finished)

    @property
    def float_offset(self) -> float:
        """Текущее внутреннее вертикальное смещение отрисовки (в пикселях)."""
        return self._float_offset

    def _on_value_changed(self, value: object) -> None:
        progress = max(0.0, min(1.0, float(str(value))))
        self._float_offset = self._start_offset * (1.0 - progress)
        self._target.setWindowOpacity(0.18 + 0.82 * progress)
        self._target.update()

    def _on_finished(self) -> None:
        self._float_offset = 0.0
        self._target.setWindowOpacity(1.0)
        self._target.update()

    def start(self) -> None:
        """Запускает сдержанное появление стекла, прерывая предыдущую анимацию."""
        self._anim.stop()
        self._float_offset = self._start_offset
        self._target.setWindowOpacity(0.18)
        self._anim.start()
        self._target.update()

    def stop_and_reset(self) -> None:
        """Мгновенно останавливает анимацию и возвращает полную непрозрачность."""
        self._anim.stop()
        self._float_offset = 0.0
        self._target.setWindowOpacity(1.0)
        self._target.update()


class GlassShimmerBar(QWidget):
    """Тонкий матовый желобок со сдержанной серебристой лентой загрузки."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._phase = 0.0
        self.setFixedHeight(3)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1350)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._anim.valueChanged.connect(self._on_phase_changed)

    def _on_phase_changed(self, value: object) -> None:
        self._phase = float(str(value))
        self.update()

    def setRange(self, minimum: int, maximum: int) -> None:  # noqa: N802
        """Совместимый метод для замены QProgressBar без изменения API оверлея."""
        del minimum, maximum

    def is_animating(self) -> bool:
        """Возвращает True, пока цикл анимации перелива активен."""
        return self._anim.state() == QVariantAnimation.State.Running

    def setVisible(self, visible: bool) -> None:
        super().setVisible(visible)
        if not visible:
            self._anim.stop()
        elif self._anim.state() != QVariantAnimation.State.Running:
            self._anim.start()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._anim.state() != QVariantAnimation.State.Running:
            self._anim.start()

    def hideEvent(self, event: QHideEvent) -> None:
        self._anim.stop()
        super().hideEvent(event)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        trough = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = trough.height() / 2.0

        painter.setBrush(QColor(8, 10, 13, 210))
        painter.setPen(QPen(QColor(255, 255, 255, 14), 1.0))
        painter.drawRoundedRect(trough, radius, radius)

        clip_path = QPainterPath()
        clip_path.addRoundedRect(trough, radius, radius)
        painter.setClipPath(clip_path)

        # Строгая серебристо-ледяная лента без неонового свечения
        ribbon_w = max(84.0, trough.width() * 0.38)
        travel = trough.width() + ribbon_w
        left = trough.left() - ribbon_w + travel * self._phase
        ribbon_grad = QLinearGradient(QPointF(left, 0.0), QPointF(left + ribbon_w, 0.0))
        ribbon_grad.setColorAt(0.0, QColor(226, 232, 240, 0))
        ribbon_grad.setColorAt(0.30, QColor(226, 232, 240, 165))
        ribbon_grad.setColorAt(0.50, QColor(226, 232, 240, 215))
        ribbon_grad.setColorAt(0.70, QColor(226, 232, 240, 165))
        ribbon_grad.setColorAt(1.0, QColor(226, 232, 240, 0))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(ribbon_grad)
        painter.drawRect(QRectF(left, trough.top(), ribbon_w, trough.height()))
        painter.end()


class StatusJewel(QWidget):
    """Сдержанный утопленный индикатор состояния провайдера 10×10 без неонового ореола."""

    def __init__(
        self,
        state: JewelState = "loading",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._state: JewelState = state
        self._pulse = 0.5
        self.setFixedSize(10, 10)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1200)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._anim.valueChanged.connect(self._on_pulse_changed)

    @property
    def state(self) -> JewelState:
        """Текущее состояние индикатора."""
        return self._state

    def _on_pulse_changed(self, value: object) -> None:
        self._pulse = float(str(value))
        self.update()

    def is_animating(self) -> bool:
        """Возвращает True, если пульсация индикатора сейчас активна."""
        return self._anim.state() == QVariantAnimation.State.Running

    def _should_pulse(self) -> bool:
        return self._state in ("loading", "judge")

    def set_state(self, state: JewelState) -> None:
        """Переключает цвет и дыхание индикатора."""
        self._state = state
        if self._should_pulse() and self.isVisible():
            if self._anim.state() != QVariantAnimation.State.Running:
                self._anim.start()
        else:
            self._anim.stop()
            self._pulse = 0.5
        self.update()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._should_pulse() and self._anim.state() != QVariantAnimation.State.Running:
            self._anim.start()

    def hideEvent(self, event: QHideEvent) -> None:
        self._anim.stop()
        super().hideEvent(event)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        palette: dict[JewelState, tuple[QColor, QColor]] = {
            "loading": (QColor("#CBD5E1"), QColor("#64748B")),
            "judge": (QColor("#93C5FD"), QColor("#3B5998")),
            "ok": (QColor("#34D399"), QColor("#0F766E")),
            "error": (QColor("#F87171"), QColor("#991B1B")),
            "cancelled": (QColor("#6B7280"), QColor("#374151")),
        }
        bright, deep = palette[self._state]

        # Утопленное тёмное гнездо
        bezel_rect = QRectF(center.x() - 3.6, center.y() - 3.6, 7.2, 7.2)
        painter.setPen(QPen(QColor(255, 255, 255, 28), 0.7))
        painter.setBrush(QColor(8, 10, 13, 210))
        painter.drawEllipse(bezel_rect)

        # Плавное дыхание прозрачности для loading/judge без яркого ореола
        if self._should_pulse():
            wave = 0.5 + 0.5 * math.sin(2.0 * math.pi * self._pulse)
            painter.setOpacity(0.45 + 0.55 * wave)

        gem_center = QPointF(center.x() - 0.6, center.y() - 0.7)
        gem_grad = QRadialGradient(gem_center, 3.0)
        gem_grad.setColorAt(0.0, bright.lighter(115))
        gem_grad.setColorAt(0.65, bright)
        gem_grad.setColorAt(1.0, deep)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gem_grad)
        painter.drawEllipse(center, 2.5, 2.5)

        painter.setOpacity(1.0)
        painter.end()
