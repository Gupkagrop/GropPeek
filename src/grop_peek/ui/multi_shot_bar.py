"""Компактная стеклянная док-панель для серийного захвата нескольких снимков."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QCursor, QGuiApplication, QHideEvent, QKeyEvent, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from grop_peek.ui.effects import SHADOW_MARGIN, GlassEntranceAnimator, paint_glass_shell
from grop_peek.ui.theme import (
    TACTILE_BTN_QSS,
    TACTILE_ICON_BTN_QSS,
    TACTILE_PRIMARY_BTN_QSS,
    TEXT_MUTED,
    build_close_icon,
)


class MultiShotBar(QWidget):
    """Плавающая стеклянная панель вверху монитора для сбора серии скриншотов."""

    capture_requested = Signal(str)
    submit_requested = Signal()
    cancelled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._max_shots = 5
        self._count = 0
        self._pulse_strength = 0.0
        self._animator = GlassEntranceAnimator(self, start_offset=-5.0, duration_ms=180)

        self._pulse_anim = QVariantAnimation(self)
        self._pulse_anim.setDuration(280)
        self._pulse_anim.setStartValue(1.0)
        self._pulse_anim.setEndValue(0.0)
        self._pulse_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._pulse_anim.valueChanged.connect(self._on_pulse_changed)

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        root = QHBoxLayout(self)
        root.setContentsMargins(
            SHADOW_MARGIN + 12,
            SHADOW_MARGIN + 8,
            SHADOW_MARGIN + 12,
            SHADOW_MARGIN + 8,
        )
        root.setSpacing(8)

        self._counter_label = QLabel("Серия: 0 / 5")
        self._apply_counter_style(0.0)
        root.addWidget(self._counter_label)

        btn_style = (
            TACTILE_BTN_QSS
            + """
            QPushButton {
                padding: 5px 10px;
                font-size: 12px;
                border-radius: 8px;
            }
            """
        )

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
            TACTILE_PRIMARY_BTN_QSS
            + """
            QPushButton {
                padding: 5px 13px;
                font-size: 12px;
            }
            """
        )
        self._submit_btn.clicked.connect(self.submit_requested.emit)
        root.addWidget(self._submit_btn)

        close_btn = QPushButton()
        close_btn.setFixedSize(24, 24)
        close_btn.setIcon(build_close_icon(TEXT_MUTED, 12))
        close_btn.setIconSize(QSize(12, 12))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip("Отменить серию (Esc)")
        close_btn.setStyleSheet(TACTILE_ICON_BTN_QSS)
        close_btn.clicked.connect(self._on_cancel)
        root.addWidget(close_btn)

        self.set_count(0)

    def _apply_counter_style(self, glow: float) -> None:
        bg_alpha = int(28 + 62 * glow)
        border_alpha = int(42 + 165 * glow)
        self._counter_label.setStyleSheet(
            f"""
            QLabel {{
                background: rgba(56, 189, 248, {bg_alpha});
                color: #E0F2FE;
                border: 1px solid rgba(125, 211, 252, {border_alpha});
                border-radius: 10px;
                padding: 4px 10px;
                font-size: 12px;
                font-weight: 700;
            }}
            """
        )

    def _on_pulse_changed(self, value: object) -> None:
        self._pulse_strength = float(str(value))
        self._apply_counter_style(self._pulse_strength)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        paint_glass_shell(
            painter,
            self.rect(),
            opacity=0.90,
            radius=15.0,
            shadow_margin=SHADOW_MARGIN,
            y_offset=self._animator.float_offset,
        )
        painter.end()

    def hideEvent(self, event: QHideEvent) -> None:
        self._animator.stop_and_reset()
        self._pulse_anim.stop()
        self._pulse_strength = 0.0
        self._apply_counter_style(0.0)
        super().hideEvent(event)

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
        y = avail.top() + 8
        self.move(x, y)

    def _on_cancel(self) -> None:
        self.hide()
        self.cancelled.emit()

    def start(self, max_shots: int = 5) -> None:
        """Открывает панель серии наверху активного монитора и сбрасывает счётчик."""
        self._max_shots = max(1, max_shots)
        self.set_count(0)
        self._position_top_center()
        self._animator.start()
        self.show()
        self.raise_()

    def set_count(self, count: int) -> None:
        """Обновляет счётчик кадров и доступность кнопок добавления и отправки."""
        previous = self._count
        self._count = max(0, count)
        self._counter_label.setText(f"Серия: {self._count} / {self._max_shots}")
        can_add = self._count < self._max_shots
        for btn in self._add_buttons:
            btn.setEnabled(can_add)
        self._submit_btn.setEnabled(self._count > 0)

        if self._count > previous and self.isVisible():
            self._pulse_anim.stop()
            self._pulse_anim.start()

    def finish(self) -> None:
        """Скрывает панель после завершения или отмены серии."""
        self.hide()
