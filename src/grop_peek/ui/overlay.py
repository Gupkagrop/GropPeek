"""Плавающий полупрозрачный оверлей поверх окон без перехвата фокуса."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from grop_peek.config import OverlayPosition
from grop_peek.history import ProviderResult
from grop_peek.ui.theme import (
    ACCENT,
    BG_CARD,
    BG_CARD_ALT,
    BORDER_SUBTLE,
    ERROR,
    SUCCESS,
    TEXT_MUTED,
    TEXT_PRIMARY,
)


class _ProviderCard(QFrame):
    """Карточка ответа одного CLI-провайдера."""

    copied = Signal(str)

    def __init__(self, provider: str, model: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.provider = provider
        self._answer_text = ""

        self.setObjectName("providerCard")
        self.setStyleSheet(
            f"""
            QFrame#providerCard {{
                background-color: rgba(26, 31, 43, 235);
                border: 1px solid {BORDER_SUBTLE};
                border-radius: 8px;
            }}
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(6)

        self._title = QLabel(provider.upper())
        self._title.setStyleSheet(f"color: {ACCENT}; font-weight: 700; font-size: 11px;")
        top.addWidget(self._title)

        self._model = QLabel(model)
        self._model.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        top.addWidget(self._model)
        top.addStretch(1)

        self._status = QLabel("Ожидание…")
        self._status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        top.addWidget(self._status)

        self._copy_btn = QPushButton("Копировать")
        self._copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._copy_btn.setVisible(False)
        self._copy_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {BG_CARD_ALT};
                color: {TEXT_PRIMARY};
                border: 1px solid {BORDER_SUBTLE};
                border-radius: 4px;
                padding: 2px 8px;
                font-size: 11px;
            }}
            QPushButton:hover {{ border-color: {ACCENT}; }}
            """
        )
        self._copy_btn.clicked.connect(self._on_copy)
        top.addWidget(self._copy_btn)
        layout.addLayout(top)

        self._body = QLabel("Анализ скриншота…")
        self._body.setWordWrap(True)
        self._body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._body.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px;")
        layout.addWidget(self._body)

    def _on_copy(self) -> None:
        if not self._answer_text:
            return
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self._answer_text)
        self._copy_btn.setText("Скопировано")
        self.copied.emit(self._answer_text)

    def set_result(self, result: ProviderResult) -> None:
        """Обновляет карточку итоговым ответом или ошибкой."""
        sec = result.duration_ms / 1000.0
        if result.ok:
            self._answer_text = result.text
            self._status.setText(f"{sec:.1f} с")
            self._status.setStyleSheet(f"color: {SUCCESS}; font-size: 11px; font-weight: 600;")
            self._body.setText(result.text)
            self._body.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px;")
            self._copy_btn.setText("Копировать")
            self._copy_btn.setVisible(True)
            return

        self._answer_text = ""
        self._status.setText(f"Ошибка · {sec:.1f} с")
        self._status.setStyleSheet(f"color: {ERROR}; font-size: 11px; font-weight: 600;")
        self._body.setText(result.error or "Не удалось получить ответ")
        self._body.setStyleSheet(f"color: {ERROR}; font-size: 12px;")
        self._copy_btn.setVisible(False)


class AnswerOverlay(QWidget):
    """Компактное окно-оверлей с прогрессом и ответами от agy и codex."""

    dismissed = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self._cards: dict[str, _ProviderCard] = {}
        self._auto_hide_seconds = 12
        self._opacity = 0.92
        self._position: OverlayPosition = "top_right"
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.dismiss)

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(430)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        header = QHBoxLayout()
        self._header_title = QLabel("GropPeek")
        self._header_title.setStyleSheet(
            f"color: {TEXT_PRIMARY}; font-weight: 700; font-size: 12px;"
        )
        header.addWidget(self._header_title)

        self._preset_badge = QLabel("")
        self._preset_badge.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        header.addWidget(self._preset_badge)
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
        close_btn.clicked.connect(self.dismiss)
        header.addWidget(close_btn)
        root.addLayout(header)

        self._progress = QProgressBar()
        self._progress.setFixedHeight(3)
        self._progress.setTextVisible(False)
        self._progress.setRange(0, 0)
        self._progress.setStyleSheet(
            f"""
            QProgressBar {{
                background-color: {BG_CARD};
                border: none;
                border-radius: 2px;
            }}
            QProgressBar::chunk {{
                background-color: {ACCENT};
                border-radius: 2px;
            }}
            """
        )
        root.addWidget(self._progress)

        self._cards_layout = QVBoxLayout()
        self._cards_layout.setSpacing(6)
        root.addLayout(self._cards_layout)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg = QColor(18, 21, 28, int(255 * self._opacity))
        border = QColor(45, 54, 74, 240)
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)
        painter.end()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()
            return
        super().keyPressEvent(event)

    def _clear_cards(self) -> None:
        self._cards.clear()
        while self._cards_layout.count():
            item = self._cards_layout.takeAt(0)
            if item is None:
                break
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _reposition(self) -> None:
        self._cards_layout.activate()
        root_layout = self.layout()
        if root_layout is not None:
            root_layout.activate()
        self.adjustSize()
        cursor = QCursor.pos()
        screen = QGuiApplication.screenAt(cursor) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        margin = 16
        w, h = self.width(), self.height()

        if self._position == "top_left":
            x, y = avail.left() + margin, avail.top() + margin
        elif self._position == "bottom_left":
            x, y = avail.left() + margin, avail.bottom() - h - margin
        elif self._position == "bottom_right":
            x, y = avail.right() - w - margin, avail.bottom() - h - margin
        elif self._position == "cursor":
            x = min(max(cursor.x() + 18, avail.left() + margin), avail.right() - w - margin)
            y = min(max(cursor.y() + 18, avail.top() + margin), avail.bottom() - h - margin)
        else:
            x, y = avail.right() - w - margin, avail.top() + margin

        self.move(x, y)

    def show_loading(
        self,
        preset_name: str,
        providers: list[tuple[str, str]],
        position: OverlayPosition,
        opacity: float,
        auto_hide_seconds: int,
    ) -> None:
        """Открывает оверлей в режиме ожидания ответов."""
        self._hide_timer.stop()
        self._position = position
        self._opacity = max(0.4, min(1.0, opacity))
        self._auto_hide_seconds = max(0, auto_hide_seconds)
        self._preset_badge.setText(f"· {preset_name}")
        self._progress.setRange(0, 0)
        self._progress.setVisible(True)
        self._clear_cards()

        for provider, model in providers:
            card = _ProviderCard(provider, model, self)
            card.copied.connect(self._on_copied)
            self._cards[provider] = card
            self._cards_layout.addWidget(card)

        self._reposition()
        self.show()
        self.raise_()
        self.update()

    def show_results(
        self,
        preset_name: str,
        results: list[ProviderResult],
        position: OverlayPosition,
        opacity: float,
        auto_hide_seconds: int,
    ) -> None:
        """Отображает готовую запись (например, из истории трея)."""
        providers = [(r.provider, r.model) for r in results]
        self.show_loading(preset_name, providers, position, opacity, auto_hide_seconds)
        for result in results:
            self.update_result(result)
        self.mark_finished()

    def update_result(self, result: ProviderResult) -> None:
        """Подставляет пришедший ответ от одного провайдера."""
        card = self._cards.get(result.provider)
        if card is not None:
            card.set_result(result)
            self._reposition()

    def mark_finished(self) -> None:
        """Останавливает индикатор загрузки и запускает таймер автозакрытия."""
        self._progress.setVisible(False)
        self._reposition()
        if self._auto_hide_seconds > 0:
            self._hide_timer.start(self._auto_hide_seconds * 1000)

    def _on_copied(self, text: str) -> None:
        del text
        if self._auto_hide_seconds > 0 and self._hide_timer.isActive():
            self._hide_timer.start(self._auto_hide_seconds * 1000)

    def dismiss(self) -> None:
        """Скрывает оверлей и уведомляет контроллер."""
        self._hide_timer.stop()
        self.hide()
        self.dismissed.emit()
