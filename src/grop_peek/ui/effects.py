"""Примитивы полупрозрачного тактильного стекла, DWM-хрома и анимаций Qt."""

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

SHADOW_MARGIN = 12

_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_DWMWA_BORDER_COLOR = 34
_DWMWCP_ROUND = 2
_SLATE_BORDER_COLORREF = 0x005A4535  # BGR для #35455A

JewelState = Literal["loading", "ok", "error", "cancelled", "judge"]


def apply_win11_dark_titlebar(hwnd: int) -> bool:
    """Включает тёмную рамку, скругление и сланцевую границу окна через Win11 DWM."""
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
        border_color = ctypes.c_uint32(_SLATE_BORDER_COLORREF)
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
    radius: float = 16.0,
    shadow_margin: int = SHADOW_MARGIN,
    y_offset: float = 0.0,
    accent_alpha: int = 24,
) -> None:
    """Рисует воздушную полупрозрачную стеклянную оболочку с тенью, фаской и бликом."""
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

    # 6-ступенчатая мягкая ambient drop shadow без QGraphicsDropShadowEffect
    shadow_steps: tuple[tuple[float, float, int], ...] = (
        (7.0, 3.0, 4),
        (5.5, 2.8, 7),
        (4.0, 2.5, 11),
        (2.8, 2.2, 16),
        (1.8, 1.8, 24),
        (1.0, 1.2, 36),
    )
    painter.setPen(Qt.PenStyle.NoPen)
    for expand, down, alpha in shadow_steps:
        shadow_rect = shell.adjusted(-expand, -expand + down, expand, expand + down)
        painter.setBrush(QColor(2, 5, 12, alpha))
        painter.drawRoundedRect(shadow_rect, radius + expand * 0.75, radius + expand * 0.75)

    shell_path = QPainterPath()
    shell_path.addRoundedRect(shell, radius, radius)

    clamped_opacity = max(0.35, min(1.0, opacity))
    shell_alpha = int(clamped_opacity * 255.0 * 0.78)

    painter.save()
    painter.setClipPath(shell_path)

    # Полупрозрачный вертикальный градиент дымчатого стекла
    body_grad = QLinearGradient(shell.topLeft(), shell.bottomLeft())
    body_grad.setColorAt(0.0, QColor(22, 30, 46, shell_alpha))
    body_grad.setColorAt(0.45, QColor(15, 20, 32, min(235, shell_alpha + 12)))
    body_grad.setColorAt(1.0, QColor(11, 15, 25, min(242, shell_alpha + 20)))
    painter.fillRect(shell, body_grad)

    # Лёгкая атмосферная рефракция в верхних углах
    if accent_alpha > 0:
        left_center = QPointF(shell.left() + shell.width() * 0.14, shell.top() + 8.0)
        left_radius = max(120.0, shell.width() * 0.52)
        left_glow = QRadialGradient(left_center, left_radius)
        left_glow.setColorAt(0.0, QColor(56, 189, 248, accent_alpha))
        left_glow.setColorAt(1.0, QColor(56, 189, 248, 0))
        painter.fillRect(shell, left_glow)

        right_alpha = max(0, accent_alpha - 6)
        right_center = QPointF(shell.right() - shell.width() * 0.14, shell.top() + 14.0)
        right_radius = max(110.0, shell.width() * 0.45)
        right_glow = QRadialGradient(right_center, right_radius)
        right_glow.setColorAt(0.0, QColor(129, 140, 248, right_alpha))
        right_glow.setColorAt(1.0, QColor(129, 140, 248, 0))
        painter.fillRect(shell, right_glow)

    # Верхний зеркальный блик стекла
    sheen_height = min(34.0, shell.height() * 0.38)
    sheen_rect = QRectF(shell.left(), shell.top(), shell.width(), sheen_height)
    sheen_grad = QLinearGradient(sheen_rect.topLeft(), sheen_rect.bottomLeft())
    sheen_grad.setColorAt(0.0, QColor(255, 255, 255, 34))
    sheen_grad.setColorAt(0.45, QColor(255, 255, 255, 6))
    sheen_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.fillRect(sheen_rect, sheen_grad)

    painter.restore()

    # Внешний тёмный контур отделения от яркого фона
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(4, 7, 14, 195), 1.0))
    painter.drawRoundedRect(shell, radius, radius)

    # Внутренняя направленная фаска (светлее сверху, прохладная снизу)
    bevel_rect = shell.adjusted(1.0, 1.0, -1.0, -1.0)
    bevel_grad = QLinearGradient(bevel_rect.topLeft(), bevel_rect.bottomLeft())
    bevel_grad.setColorAt(0.0, QColor(255, 255, 255, 86))
    bevel_grad.setColorAt(0.18, QColor(255, 255, 255, 24))
    bevel_grad.setColorAt(0.85, QColor(148, 163, 184, 16))
    bevel_grad.setColorAt(1.0, QColor(120, 185, 255, 34))
    painter.setPen(QPen(bevel_grad, 1.0))
    painter.drawRoundedRect(bevel_rect, max(1.0, radius - 1.0), max(1.0, radius - 1.0))

    painter.restore()


def paint_tactile_card(
    painter: QPainter,
    rect: QRect,
    *,
    radius: float = 11.0,
    border_color: QColor | None = None,
    sweep_progress: float = 0.0,
    is_judge: bool = False,
) -> None:
    """Рисует выпуклую полупрозрачную тактильную карточку с фаской и бликом прибытия."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    card_rect = QRectF(rect).adjusted(1.0, 1.0, -1.0, -2.0)
    if card_rect.width() <= 4.0 or card_rect.height() <= 4.0:
        painter.restore()
        return

    # Двухступенчатая микро-тень под карточкой
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 32))
    painter.drawRoundedRect(card_rect.translated(0.0, 2.2), radius, radius)
    painter.setBrush(QColor(0, 0, 0, 72))
    painter.drawRoundedRect(card_rect.translated(0.0, 1.2), radius, radius)

    card_path = QPainterPath()
    card_path.addRoundedRect(card_rect, radius, radius)

    painter.save()
    painter.setClipPath(card_path)

    body_grad = QLinearGradient(card_rect.topLeft(), card_rect.bottomLeft())
    if is_judge:
        body_grad.setColorAt(0.0, QColor(34, 52, 78, 170))
        body_grad.setColorAt(1.0, QColor(20, 31, 50, 190))
    else:
        body_grad.setColorAt(0.0, QColor(40, 50, 72, 148))
        body_grad.setColorAt(1.0, QColor(22, 29, 44, 172))
    painter.fillRect(card_rect, body_grad)

    # Верхний блик поверхности
    sheen_height = min(16.0, card_rect.height() * 0.42)
    sheen_rect = QRectF(card_rect.left(), card_rect.top(), card_rect.width(), sheen_height)
    sheen_grad = QLinearGradient(sheen_rect.topLeft(), sheen_rect.bottomLeft())
    sheen_grad.setColorAt(0.0, QColor(255, 255, 255, 24))
    sheen_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.fillRect(sheen_rect, sheen_grad)

    # Плавный световой свайп при появлении ответа
    if 0.0 < sweep_progress < 1.0:
        band_width = max(72.0, card_rect.width() * 0.36)
        travel = card_rect.width() + band_width * 2.0
        center_x = card_rect.left() - band_width + travel * sweep_progress
        peak_alpha = int(58.0 * math.sin(math.pi * sweep_progress))
        sweep_grad = QLinearGradient(
            QPointF(center_x - band_width * 0.5, card_rect.top()),
            QPointF(center_x + band_width * 0.5, card_rect.bottom()),
        )
        sweep_grad.setColorAt(0.0, QColor(125, 211, 252, 0))
        sweep_grad.setColorAt(0.5, QColor(186, 230, 253, peak_alpha))
        sweep_grad.setColorAt(1.0, QColor(125, 211, 252, 0))
        painter.fillRect(card_rect, sweep_grad)

    painter.restore()

    # Тёмный внешний шов
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(5, 8, 16, 175), 1.0))
    painter.drawRoundedRect(card_rect, radius, radius)

    # Внутренняя тактильная фаска
    inner = card_rect.adjusted(1.0, 1.0, -1.0, -1.0)
    if border_color is not None:
        top_rim = QColor(border_color)
        top_rim.setAlpha(155)
        mid_rim = QColor(border_color)
        mid_rim.setAlpha(68)
        bottom_rim = QColor(border_color)
        bottom_rim.setAlpha(85)
    elif is_judge:
        top_rim = QColor(125, 211, 252, 165)
        mid_rim = QColor(56, 189, 248, 82)
        bottom_rim = QColor(56, 189, 248, 60)
    else:
        top_rim = QColor(255, 255, 255, 58)
        mid_rim = QColor(148, 163, 184, 22)
        bottom_rim = QColor(120, 185, 255, 24)

    rim_grad = QLinearGradient(inner.topLeft(), inner.bottomLeft())
    rim_grad.setColorAt(0.0, top_rim)
    rim_grad.setColorAt(0.28, mid_rim)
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
        start_offset: float = 6.0,
        duration_ms: int = 190,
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
        self._target.setWindowOpacity(0.15 + 0.85 * progress)
        self._target.update()

    def _on_finished(self) -> None:
        self._float_offset = 0.0
        self._target.setWindowOpacity(1.0)
        self._target.update()

    def start(self) -> None:
        """Запускает плавное появление стекла, прерывая предыдущую анимацию."""
        self._anim.stop()
        self._float_offset = self._start_offset
        self._target.setWindowOpacity(0.15)
        self._anim.start()
        self._target.update()

    def stop_and_reset(self) -> None:
        """Мгновенно останавливает анимацию и возвращает полную непрозрачность."""
        self._anim.stop()
        self._float_offset = 0.0
        self._target.setWindowOpacity(1.0)
        self._target.update()


class GlassShimmerBar(QWidget):
    """Утопленный стеклянный желобок с бегущим переливающимся лучом загрузки."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._phase = 0.0
        self.setFixedHeight(5)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1300)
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

        # Утопленный стеклянный желобок
        trough_grad = QLinearGradient(trough.topLeft(), trough.bottomLeft())
        trough_grad.setColorAt(0.0, QColor(6, 10, 18, 220))
        trough_grad.setColorAt(1.0, QColor(20, 27, 42, 200))
        painter.setBrush(trough_grad)
        painter.setPen(QPen(QColor(255, 255, 255, 24), 1.0))
        painter.drawRoundedRect(trough, radius, radius)

        clip_path = QPainterPath()
        clip_path.addRoundedRect(trough.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        painter.setClipPath(clip_path)

        # Бегущая аврора-лента с жемчужным центром
        ribbon_w = max(90.0, trough.width() * 0.44)
        travel = trough.width() + ribbon_w
        left = trough.left() - ribbon_w + travel * self._phase
        ribbon_grad = QLinearGradient(QPointF(left, 0.0), QPointF(left + ribbon_w, 0.0))
        ribbon_grad.setColorAt(0.0, QColor(56, 189, 248, 0))
        ribbon_grad.setColorAt(0.28, QColor(129, 140, 248, 210))
        ribbon_grad.setColorAt(0.52, QColor(224, 242, 254, 245))
        ribbon_grad.setColorAt(0.76, QColor(56, 189, 248, 220))
        ribbon_grad.setColorAt(1.0, QColor(56, 189, 248, 0))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(ribbon_grad)
        painter.drawRect(QRectF(left, trough.top(), ribbon_w, trough.height()))
        painter.end()


class StatusJewel(QWidget):
    """Физический стеклянный LED-индикатор состояния провайдера в металлическом ободке."""

    def __init__(
        self,
        state: JewelState = "loading",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._state: JewelState = state
        self._pulse = 0.5
        self.setFixedSize(12, 12)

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
        """Переключает цвет и пульсацию индикатора."""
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
            "loading": (QColor(56, 189, 248), QColor(14, 116, 144)),
            "judge": (QColor(129, 140, 248), QColor(67, 56, 202)),
            "ok": (QColor(52, 211, 153), QColor(6, 95, 70)),
            "error": (QColor(248, 113, 113), QColor(153, 27, 27)),
            "cancelled": (QColor(148, 163, 184), QColor(51, 65, 85)),
        }
        bright, deep = palette[self._state]

        # Дышащее свечение для активного состояния
        if self._should_pulse():
            wave = 0.5 + 0.5 * math.sin(2.0 * math.pi * self._pulse)
            halo_radius = 4.6 + 1.3 * wave
            halo_alpha = int(75 + 95 * wave)
            halo = QRadialGradient(center, halo_radius)
            glow_color = QColor(bright)
            glow_color.setAlpha(halo_alpha)
            halo.setColorAt(0.0, glow_color)
            halo.setColorAt(1.0, QColor(bright.red(), bright.green(), bright.blue(), 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(center, halo_radius, halo_radius)
        elif self._state in ("ok", "error"):
            halo = QRadialGradient(center, 5.2)
            glow_color = QColor(bright)
            glow_color.setAlpha(85)
            halo.setColorAt(0.0, glow_color)
            halo.setColorAt(1.0, QColor(bright.red(), bright.green(), bright.blue(), 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(center, 5.2, 5.2)

        # Металлический утопленный ободок
        bezel_rect = QRectF(center.x() - 4.0, center.y() - 4.0, 8.0, 8.0)
        bezel_grad = QLinearGradient(bezel_rect.topLeft(), bezel_rect.bottomLeft())
        bezel_grad.setColorAt(0.0, QColor(4, 7, 14, 230))
        bezel_grad.setColorAt(1.0, QColor(255, 255, 255, 70))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bezel_grad)
        painter.drawEllipse(bezel_rect)

        # Стеклянное тело светодиода
        gem_center = QPointF(center.x() - 0.8, center.y() - 0.9)
        gem_grad = QRadialGradient(gem_center, 3.6)
        gem_grad.setColorAt(0.0, bright.lighter(128))
        gem_grad.setColorAt(0.55, bright)
        gem_grad.setColorAt(1.0, deep)
        painter.setBrush(gem_grad)
        painter.drawEllipse(center, 3.0, 3.0)

        # Белый точечный блик сверху-слева
        painter.setBrush(QColor(255, 255, 255, 215))
        painter.drawEllipse(QPointF(center.x() - 1.0, center.y() - 1.1), 0.95, 0.75)
        painter.end()
