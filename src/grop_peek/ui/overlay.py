"""Плавающий полупрозрачный тактильный оверлей поверх окон без перехвата фокуса."""

from __future__ import annotations

import re

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPoint,
    QSize,
    Qt,
    QTimer,
    QUrl,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QDesktopServices,
    QEnterEvent,
    QGuiApplication,
    QHideEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from grop_peek.config import OutputFormat, OverlayPosition
from grop_peek.consensus import ConsensusReport
from grop_peek.history import ProviderResult
from grop_peek.hotkey import set_window_exclude_from_capture
from grop_peek.ui.effects import (
    SHADOW_MARGIN,
    GlassEntranceAnimator,
    GlassShimmerBar,
    StatusJewel,
    paint_glass_shell,
    paint_tactile_card,
)
from grop_peek.ui.theme import (
    ACCENT,
    ERROR,
    SUCCESS,
    TACTILE_BTN_QSS,
    TACTILE_ICON_BTN_QSS,
    TACTILE_INPUT_QSS,
    TACTILE_PRIMARY_BTN_QSS,
    TACTILE_SCROLLBAR_QSS,
    TEXT_MUTED,
    TEXT_PRIMARY,
    WARNING,
    build_close_icon,
    build_copy_icon,
    build_judge_icon,
    build_pin_icon,
    build_plus_frame_icon,
    build_send_icon,
)

_CODE_BLOCK_RE = re.compile(r"```(?:[A-Za-z0-9_+.-]*[ \t]*\r?\n)?(.*?)```", re.DOTALL)
_FOLLOWUP_PLACEHOLDER_DEFAULT = "Уточнить вопрос… (Enter)"
_FOLLOWUP_PLACEHOLDER_ADD_SHOT = "Скрин добавлен — введи вопрос и нажми Enter…"

_ACTION_BTN_QSS = (
    TACTILE_BTN_QSS
    + """
QPushButton {
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 11px;
}
QPushButton:pressed:enabled {
    padding-top: 3px;
    padding-bottom: 1px;
}
"""
)

_HEADER_PILL_BTN_QSS = (
    TACTILE_BTN_QSS
    + """
QPushButton {
    border-radius: 11px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton:pressed:enabled {
    padding-top: 3px;
    padding-bottom: 1px;
}
"""
)

_BROWSER_QSS = (
    f"""
QTextBrowser {{
    background-color: transparent;
    color: {TEXT_PRIMARY};
    border: none;
    padding: 0px;
    font-size: 13px;
    selection-background-color: {ACCENT};
    selection-color: #071322;
}}
"""
    + TACTILE_SCROLLBAR_QSS
)


def _extract_fenced_code(text: str) -> str | None:
    """Извлекает содержимое fenced-блоков кода без обрамления ```."""
    blocks = [match.group(1).strip("\r\n") for match in _CODE_BLOCK_RE.finditer(text)]
    non_empty = [block for block in blocks if block.strip()]
    if not non_empty:
        return None
    return "\n\n".join(non_empty)


def _copy_to_clipboard(text: str) -> None:
    clipboard = QGuiApplication.clipboard()
    if clipboard is not None:
        clipboard.setText(text)


def is_safe_external_url(url: QUrl) -> bool:
    """Разрешает открытие только безопасных веб-ссылок http/https."""
    return url.isValid() and url.scheme().lower() in ("http", "https") and bool(url.host())


class _DragHandlePill(QWidget):
    """Миниатюрная тактильная стеклянная ручка перетаскивания вверху оверлея."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(38, 4)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 58))
        painter.drawRoundedRect(self.rect(), 2.0, 2.0)
        painter.end()


class _ProviderCard(QFrame):
    """Выпуклая полупрозрачная карточка ответа одного CLI-провайдера или судьи."""

    copied = Signal(str)

    def __init__(
        self,
        provider: str,
        model: str,
        parent: QWidget | None = None,
        *,
        output_format: OutputFormat = "short",
        content_width: int = 440,
        max_browser_height: int = 240,
        is_judge: bool = False,
    ) -> None:
        super().__init__(parent)
        self.provider = provider
        self._output_format: OutputFormat = output_format
        self._content_width = max(240, content_width)
        self._max_browser_height = max(80, max_browser_height)
        self._is_judge = is_judge
        self._border_tint: QColor | None = QColor(ACCENT) if is_judge else None
        self._sweep_progress = 0.0
        self._answer_text = ""
        self._code_text: str | None = None

        self.setObjectName("providerCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self.setFrameShape(QFrame.Shape.NoFrame)

        self._sweep_anim = QVariantAnimation(self)
        self._sweep_anim.setDuration(360)
        self._sweep_anim.setStartValue(0.0)
        self._sweep_anim.setEndValue(1.0)
        self._sweep_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._sweep_anim.valueChanged.connect(self._on_sweep_changed)
        self._sweep_anim.finished.connect(self._on_sweep_finished)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 10)
        layout.setSpacing(5)

        top = QHBoxLayout()
        top.setSpacing(7)

        self._jewel = StatusJewel("judge" if is_judge else "loading", self)
        top.addWidget(self._jewel)

        title_text = "СУДЬЯ" if is_judge else provider.upper()
        self._title = QLabel(title_text)
        title_color = "#BAE6FD" if is_judge else ACCENT
        self._title.setStyleSheet(
            f"color: {title_color}; font-weight: 700; font-size: 11px; letter-spacing: 0.4px;"
        )
        top.addWidget(self._title)

        self._model = QLabel(model)
        self._model.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        top.addWidget(self._model)
        top.addStretch(1)

        self._status = QLabel("Сверка ответов…" if is_judge else "Ожидание…")
        self._status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        top.addWidget(self._status)

        self._copy_code_btn = QPushButton("Код")
        self._copy_code_btn.setIcon(build_copy_icon(False, 12))
        self._copy_code_btn.setIconSize(QSize(12, 12))
        self._copy_code_btn.setToolTip("Скопировать блок кода")
        self._copy_code_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._copy_code_btn.setVisible(False)
        self._copy_code_btn.setStyleSheet(_ACTION_BTN_QSS)
        self._copy_code_btn.clicked.connect(self._on_copy_code)
        top.addWidget(self._copy_code_btn)

        self._copy_btn = QPushButton("Копировать")
        self._copy_btn.setIcon(build_copy_icon(False, 12))
        self._copy_btn.setIconSize(QSize(12, 12))
        self._copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._copy_btn.setVisible(False)
        self._copy_btn.setStyleSheet(_ACTION_BTN_QSS)
        self._copy_btn.clicked.connect(self._on_copy)
        top.addWidget(self._copy_btn)
        layout.addLayout(top)

        self._body = QLabel("Сверка ответов провайдеров…" if is_judge else "Анализ…")
        self._body.setWordWrap(True)
        self._body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._body.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px;")
        layout.addWidget(self._body)

        self._browser = QTextBrowser(self)
        self._browser.setReadOnly(True)
        self._browser.setOpenExternalLinks(False)
        self._browser.anchorClicked.connect(self._on_anchor_clicked)
        self._browser.setFrameShape(QFrame.Shape.NoFrame)
        self._browser.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._browser.setStyleSheet(_BROWSER_QSS)
        self._browser.setVisible(False)
        layout.addWidget(self._browser)

    def _on_sweep_changed(self, value: object) -> None:
        self._sweep_progress = float(str(value))
        self.update()

    def _on_sweep_finished(self) -> None:
        self._sweep_progress = 0.0
        self.update()

    def _trigger_sweep(self) -> None:
        self._sweep_anim.stop()
        if not self.isVisible():
            self._sweep_progress = 0.0
            self.update()
            return
        self._sweep_progress = 0.01
        self._sweep_anim.start()

    def hideEvent(self, event: QHideEvent) -> None:
        self._sweep_anim.stop()
        self._sweep_progress = 0.0
        super().hideEvent(event)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        paint_tactile_card(
            painter,
            self.rect(),
            radius=11.0,
            border_color=self._border_tint,
            sweep_progress=self._sweep_progress,
            is_judge=self._is_judge,
        )
        painter.end()

    def _on_anchor_clicked(self, url: QUrl) -> None:
        if is_safe_external_url(url):
            QDesktopServices.openUrl(url)

    def _on_copy(self) -> None:
        if not self._answer_text:
            return
        _copy_to_clipboard(self._answer_text)
        self._copy_btn.setText("Скопировано")
        self._copy_btn.setIcon(build_copy_icon(True, 12))
        self.copied.emit(self._answer_text)

    def _on_copy_code(self) -> None:
        if not self._code_text:
            return
        _copy_to_clipboard(self._code_text)
        self._copy_code_btn.setText("Скопировано")
        self._copy_code_btn.setIcon(build_copy_icon(True, 12))
        self.copied.emit(self._code_text)

    def set_max_browser_height(self, max_height: int) -> None:
        """Обновляет предел высоты прокручиваемого блока для режима Markdown/raw."""
        self._max_browser_height = max(80, max_height)
        if self._browser.isVisible():
            self._adjust_browser_height()

    def _adjust_browser_height(self) -> None:
        doc = self._browser.document()
        doc.setTextWidth(self._content_width)
        doc_height = int(doc.size().height()) + 12
        clamped = max(44, min(self._max_browser_height, doc_height))
        self._browser.setFixedHeight(clamped)

    def set_result(self, result: ProviderResult) -> None:
        """Обновляет карточку итоговым ответом или ошибкой."""
        sec = result.duration_ms / 1000.0
        if result.ok:
            self._answer_text = result.text
            self._code_text = _extract_fenced_code(result.text)
            self._jewel.set_state("ok")
            self._border_tint = QColor(ACCENT) if self._is_judge else QColor(SUCCESS)
            self._status.setText(f"{sec:.1f} с")
            self._status.setStyleSheet(f"color: {SUCCESS}; font-size: 11px; font-weight: 600;")

            if self._output_format in ("detailed", "raw"):
                self._body.setVisible(False)
                if self._output_format == "detailed":
                    self._browser.setMarkdown(result.text)
                else:
                    self._browser.setPlainText(result.text)
                self._browser.setVisible(True)
                self._adjust_browser_height()
            else:
                self._browser.setVisible(False)
                self._body.setVisible(True)
                self._body.setText(result.text)
                self._body.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px;")

            self._copy_btn.setText("Копировать")
            self._copy_btn.setIcon(build_copy_icon(False, 12))
            self._copy_btn.setVisible(True)
            self._copy_code_btn.setText("Код")
            self._copy_code_btn.setIcon(build_copy_icon(False, 12))
            self._copy_code_btn.setVisible(self._code_text is not None)
            self._trigger_sweep()
            return

        self._answer_text = ""
        self._code_text = None
        self._jewel.set_state("error")
        self._border_tint = QColor(ERROR)
        self._browser.setVisible(False)
        self._body.setVisible(True)
        self._status.setText(f"Ошибка · {sec:.1f} с")
        self._status.setStyleSheet(f"color: {ERROR}; font-size: 11px; font-weight: 600;")
        self._body.setText(result.error or "Не удалось получить ответ")
        self._body.setStyleSheet(f"color: {ERROR}; font-size: 12px;")
        self._copy_btn.setVisible(False)
        self._copy_code_btn.setVisible(False)
        self._trigger_sweep()

    def set_cancelled(self, reason: str) -> None:
        """Помечает карточку как остановленную."""
        self._answer_text = ""
        self._code_text = None
        self._jewel.set_state("cancelled")
        self._border_tint = None
        self._sweep_anim.stop()
        self._sweep_progress = 0.0
        self._browser.setVisible(False)
        self._body.setVisible(True)
        self._status.setText("Остановлен")
        self._status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; font-weight: 600;")
        self._body.setText(reason)
        self._body.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        self._copy_btn.setVisible(False)
        self._copy_code_btn.setVisible(False)
        self.update()


class AnswerOverlay(QWidget):
    """Воздушный полупрозрачный тактильный оверлей с прогрессом, Markdown и судьёй."""

    dismissed = Signal()
    followup_requested = Signal(str)
    judge_requested = Signal()
    add_shot_requested = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self._cards: dict[str, _ProviderCard] = {}
        self._judge_card: _ProviderCard | None = None
        self._auto_hide_seconds = 12
        self._opacity = 0.92
        self._position: OverlayPosition = "top_right"
        self._output_format: OutputFormat = "short"
        self._pinned = False
        self._hovered = False
        self._focusable = False
        self._exclude_from_capture = False
        self._anchor_cursor: QPoint | None = None
        self._custom_pos: QPoint | None = None
        self._drag_offset: QPoint | None = None

        self._animator = GlassEntranceAnimator(self, start_offset=6.0, duration_ms=190)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.dismiss)

        self._copied_timer = QTimer(self)
        self._copied_timer.setSingleShot(True)
        self._copied_timer.timeout.connect(self._hide_copied_badge)

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedWidth(560)

        root = QVBoxLayout(self)
        root.setContentsMargins(
            SHADOW_MARGIN + 14,
            SHADOW_MARGIN + 8,
            SHADOW_MARGIN + 14,
            SHADOW_MARGIN + 12,
        )
        root.setSpacing(8)

        handle_row = QHBoxLayout()
        handle_row.setContentsMargins(0, 0, 0, 0)
        handle_row.addStretch(1)
        self._drag_handle = _DragHandlePill(self)
        handle_row.addWidget(self._drag_handle)
        handle_row.addStretch(1)
        root.addLayout(handle_row)

        self._header_widget = QWidget(self)
        self._header_widget.setCursor(Qt.CursorShape.OpenHandCursor)
        header = QHBoxLayout(self._header_widget)
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(6)

        self._header_title = QLabel("GropPeek")
        self._header_title.setStyleSheet(
            f"color: {TEXT_PRIMARY}; font-weight: 700; font-size: 12px;"
        )
        header.addWidget(self._header_title)

        self._preset_badge = QLabel("")
        self._preset_badge.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        header.addWidget(self._preset_badge)

        header.addStretch(1)

        self._judge_btn = QPushButton("Рассудить")
        self._judge_btn.setIcon(build_judge_icon(13))
        self._judge_btn.setIconSize(QSize(13, 13))
        self._judge_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._judge_btn.setVisible(False)
        self._judge_btn.setStyleSheet(_HEADER_PILL_BTN_QSS)
        self._judge_btn.clicked.connect(self.judge_requested.emit)
        header.addWidget(self._judge_btn)

        self._add_shot_btn = QPushButton("Скрин")
        self._add_shot_btn.setIcon(build_plus_frame_icon(13))
        self._add_shot_btn.setIconSize(QSize(13, 13))
        self._add_shot_btn.setToolTip("Добавить ещё один скриншот к серии")
        self._add_shot_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_shot_btn.setStyleSheet(_HEADER_PILL_BTN_QSS)
        self._add_shot_btn.clicked.connect(self.add_shot_requested.emit)
        header.addWidget(self._add_shot_btn)

        self._pin_btn = QPushButton()
        self._pin_btn.setCheckable(True)
        self._pin_btn.setFixedSize(26, 24)
        self._pin_btn.setIconSize(QSize(14, 14))
        self._pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pin_btn.setToolTip("Закрепить оверлей (отключить автоскрытие)")
        self._pin_btn.setStyleSheet(TACTILE_ICON_BTN_QSS)
        self._pin_btn.toggled.connect(self._on_pin_toggled)
        self._update_pin_style()
        header.addWidget(self._pin_btn)

        close_btn = QPushButton()
        close_btn.setFixedSize(24, 24)
        close_btn.setIcon(build_close_icon(TEXT_MUTED, 12))
        close_btn.setIconSize(QSize(12, 12))
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip("Закрыть (Esc)")
        close_btn.setStyleSheet(TACTILE_ICON_BTN_QSS)
        close_btn.clicked.connect(self.dismiss)
        header.addWidget(close_btn)
        root.addWidget(self._header_widget)

        self._badges_row_widget = QWidget(self)
        badges_layout = QHBoxLayout(self._badges_row_widget)
        badges_layout.setContentsMargins(0, 0, 0, 0)
        badges_layout.setSpacing(6)

        self._source_badge = QLabel("")
        self._source_badge.setVisible(False)
        self._source_badge.setStyleSheet(
            f"""
            QLabel {{
                background: rgba(255, 255, 255, 16);
                color: {TEXT_MUTED};
                border: 1px solid rgba(255, 255, 255, 28);
                border-radius: 9px;
                padding: 1px 8px;
                font-size: 10px;
                font-weight: 600;
            }}
            """
        )
        badges_layout.addWidget(self._source_badge)

        self._consensus_badge = QLabel("")
        self._consensus_badge.setVisible(False)
        badges_layout.addWidget(self._consensus_badge)

        self._copied_badge = QLabel("Скопировано")
        self._copied_badge.setVisible(False)
        self._copied_badge.setStyleSheet(
            f"""
            QLabel {{
                background-color: rgba(52, 211, 153, 30);
                color: {SUCCESS};
                border: 1px solid rgba(52, 211, 153, 105);
                border-radius: 9px;
                padding: 1px 8px;
                font-size: 10px;
                font-weight: 600;
            }}
            """
        )
        badges_layout.addWidget(self._copied_badge)
        badges_layout.addStretch(1)
        self._badges_row_widget.setVisible(False)
        root.addWidget(self._badges_row_widget)

        self._progress = GlassShimmerBar(self)
        root.addWidget(self._progress)

        self._cards_layout = QVBoxLayout()
        self._cards_layout.setSpacing(7)
        root.addLayout(self._cards_layout)

        self._judge_layout = QVBoxLayout()
        self._judge_layout.setSpacing(7)
        root.addLayout(self._judge_layout)

        self._followup_bar = QWidget(self)
        followup_layout = QHBoxLayout(self._followup_bar)
        followup_layout.setContentsMargins(0, 2, 0, 0)
        followup_layout.setSpacing(7)

        self._followup_input = QLineEdit(self._followup_bar)
        self._followup_input.setPlaceholderText(_FOLLOWUP_PLACEHOLDER_DEFAULT)
        self._followup_input.setStyleSheet(
            TACTILE_INPUT_QSS
            + """
            QLineEdit {
                padding: 5px 10px;
                font-size: 12px;
            }
            """
        )
        self._followup_input.installEventFilter(self)
        self._followup_input.returnPressed.connect(self._submit_followup)
        followup_layout.addWidget(self._followup_input, 1)

        self._followup_send_btn = QPushButton(self._followup_bar)
        self._followup_send_btn.setIcon(build_send_icon("#071322", 14))
        self._followup_send_btn.setIconSize(QSize(14, 14))
        self._followup_send_btn.setFixedSize(32, 28)
        self._followup_send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._followup_send_btn.setToolTip("Отправить уточнение (Enter)")
        self._followup_send_btn.setStyleSheet(
            TACTILE_PRIMARY_BTN_QSS
            + """
            QPushButton {
                padding: 0px;
                border-radius: 8px;
            }
            QPushButton:pressed:enabled {
                padding-top: 1px;
                padding-bottom: 0px;
            }
            """
        )
        self._followup_send_btn.clicked.connect(self._submit_followup)
        followup_layout.addWidget(self._followup_send_btn)
        root.addWidget(self._followup_bar)

    def _update_pin_style(self) -> None:
        self._pin_btn.setIcon(build_pin_icon(self._pinned, 14))

    def _set_pinned(self, pinned: bool) -> None:
        self._pin_btn.blockSignals(True)
        self._pin_btn.setChecked(pinned)
        self._pin_btn.blockSignals(False)
        self._pinned = pinned
        self._update_pin_style()
        if pinned:
            self._hide_timer.stop()

    def _on_pin_toggled(self, checked: bool) -> None:
        self._pinned = checked
        self._update_pin_style()
        if checked:
            self._hide_timer.stop()
        elif not self._progress.isVisible() and self._auto_hide_seconds > 0 and not self._hovered:
            self._hide_timer.start(self._auto_hide_seconds * 1000)

    def _set_focusable(self, focusable: bool) -> None:
        if self._focusable == focusable:
            return
        self._focusable = focusable
        was_visible = self.isVisible()
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        if not focusable:
            flags |= Qt.WindowType.WindowDoesNotAcceptFocus
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, not focusable)
        if was_visible:
            self.show()
            self.raise_()
            self._apply_exclude_from_capture()

    def _activate_followup_input(self) -> None:
        self._set_pinned(True)
        self._set_focusable(True)
        self.show()
        self.raise_()
        self.activateWindow()
        self._followup_input.setFocus(Qt.FocusReason.MouseFocusReason)

    def _submit_followup(self) -> None:
        text = self._followup_input.text().strip()
        if not text:
            return
        self._followup_input.clear()
        self._set_pinned(True)
        self._set_focusable(False)
        self.followup_requested.emit(text)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._followup_input and event.type() == QEvent.Type.MouseButtonPress:
            self._activate_followup_input()
        return super().eventFilter(watched, event)

    def set_exclude_from_capture(self, enabled: bool) -> None:
        """Включает или выключает защиту оверлея от попадания на скриншот."""
        self._exclude_from_capture = enabled
        self._apply_exclude_from_capture()

    def _apply_exclude_from_capture(self) -> None:
        set_window_exclude_from_capture(int(self.winId()), self._exclude_from_capture)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._apply_exclude_from_capture()

    def hideEvent(self, event: QHideEvent) -> None:
        self._hovered = False
        self._animator.stop_and_reset()
        super().hideEvent(event)

    def enterEvent(self, event: QEnterEvent) -> None:
        self._hovered = True
        self._hide_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hovered = False
        if (
            self.isVisible()
            and not self._pinned
            and not self._progress.isVisible()
            and self._auto_hide_seconds > 0
        ):
            self._hide_timer.start(self._auto_hide_seconds * 1000)
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and event.position().toPoint().y() <= self._header_widget.geometry().bottom() + 6
        ):
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._header_widget.setCursor(Qt.CursorShape.ClosedHandCursor)
            self._drag_handle.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            target = event.globalPosition().toPoint() - self._drag_offset
            self._custom_pos = target
            self.move(target)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._drag_offset is not None:
            self._drag_offset = None
            self._header_widget.setCursor(Qt.CursorShape.OpenHandCursor)
            self._drag_handle.setCursor(Qt.CursorShape.OpenHandCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        paint_glass_shell(
            painter,
            self.rect(),
            opacity=self._opacity,
            radius=16.0,
            shadow_margin=SHADOW_MARGIN,
            y_offset=self._animator.float_offset,
        )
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
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _clear_judge_card(self) -> None:
        self._judge_card = None
        while self._judge_layout.count():
            item = self._judge_layout.takeAt(0)
            if item is None:
                break
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _sync_badges_row_visibility(self) -> None:
        has_badge = (
            not self._source_badge.isHidden()
            or not self._consensus_badge.isHidden()
            or not self._copied_badge.isHidden()
        )
        self._badges_row_widget.setVisible(has_badge)

    def _hide_copied_badge(self) -> None:
        self._copied_badge.setVisible(False)
        self._sync_badges_row_visibility()

    def _reposition(self) -> None:
        cursor = self._anchor_cursor if self._anchor_cursor is not None else QCursor.pos()
        screen = QGuiApplication.screenAt(cursor) or QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            card_count = max(1, len(self._cards) + (1 if self._judge_card is not None else 0))
            per_card_cap = max(120, min(320, int(avail.height() * 0.65 / card_count)))
            for card in self._cards.values():
                card.set_max_browser_height(per_card_cap)
            if self._judge_card is not None:
                self._judge_card.set_max_browser_height(per_card_cap)

        self._cards_layout.activate()
        self._judge_layout.activate()
        root_layout = self.layout()
        if root_layout is not None:
            root_layout.activate()
        self.adjustSize()

        if screen is None:
            return
        avail = screen.availableGeometry()
        margin = 8
        w, h = self.width(), self.height()

        if self._custom_pos is not None:
            x = min(
                max(self._custom_pos.x(), avail.left() + 4),
                max(avail.left() + 4, avail.right() - w - 4),
            )
            y = min(
                max(self._custom_pos.y(), avail.top() + 4),
                max(avail.top() + 4, avail.bottom() - h - 4),
            )
            self.move(x, y)
            return

        if self._position == "top_left":
            x, y = avail.left() + margin, avail.top() + margin
        elif self._position == "bottom_left":
            x, y = avail.left() + margin, avail.bottom() - h - margin
        elif self._position == "bottom_right":
            x, y = avail.right() - w - margin, avail.bottom() - h - margin
        elif self._position == "cursor":
            x = min(max(cursor.x() + 14, avail.left() + margin), avail.right() - w - margin)
            y = min(max(cursor.y() + 14, avail.top() + margin), avail.bottom() - h - margin)
        else:
            x, y = avail.right() - w - margin, avail.top() + margin

        x = max(avail.left() + 4, min(x, avail.right() - w - 4))
        y = max(avail.top() + 4, min(y, avail.bottom() - h - 4))
        self.move(x, y)

    def show_loading(
        self,
        preset_name: str,
        providers: list[tuple[str, str]],
        position: OverlayPosition,
        opacity: float,
        auto_hide_seconds: int,
        *,
        output_format: OutputFormat = "short",
        source_label: str = "",
        show_followup: bool = True,
        show_add_shot: bool = True,
        clear_position: bool = False,
    ) -> None:
        """Открывает оверлей в режиме ожидания ответов."""
        was_visible = self.isVisible()
        self._hide_timer.stop()
        self._copied_timer.stop()
        self._hovered = False
        self._copied_badge.setVisible(False)
        if clear_position:
            self._custom_pos = None
            self._set_pinned(False)
            self._anchor_cursor = QCursor.pos()
        elif self._anchor_cursor is None:
            self._anchor_cursor = QCursor.pos()

        self._output_format = output_format
        self._position = position
        self._opacity = max(0.4, min(1.0, opacity))
        self._auto_hide_seconds = max(0, auto_hide_seconds)

        target_width = 620 if output_format in ("detailed", "raw") else 560
        self.setFixedWidth(target_width)
        content_width = target_width - 2 * SHADOW_MARGIN - 50

        self._preset_badge.setText(f"· {preset_name}")
        clean_source = source_label.strip()
        self._source_badge.setText(clean_source)
        self._source_badge.setVisible(bool(clean_source))

        self._consensus_badge.setVisible(False)
        self._sync_badges_row_visibility()
        self._judge_btn.setVisible(False)
        self._add_shot_btn.setVisible(show_add_shot)
        self._add_shot_btn.setEnabled(show_add_shot)
        self._followup_bar.setVisible(show_followup)
        self._followup_input.setPlaceholderText(_FOLLOWUP_PLACEHOLDER_DEFAULT)
        self._progress.setRange(0, 0)
        self._progress.setVisible(True)
        self._clear_cards()
        self._clear_judge_card()

        for provider, model in providers:
            card = _ProviderCard(
                provider,
                model,
                self,
                output_format=output_format,
                content_width=content_width,
            )
            card.copied.connect(self._on_copied)
            self._cards[provider] = card
            self._cards_layout.addWidget(card)

        self._reposition()
        if not was_visible:
            self._animator.start()
        else:
            self._animator.stop_and_reset()
        self.show()
        self.raise_()
        self._apply_exclude_from_capture()
        self.update()

    def show_results(
        self,
        preset_name: str,
        results: list[ProviderResult],
        position: OverlayPosition,
        opacity: float,
        auto_hide_seconds: int,
        *,
        output_format: OutputFormat = "short",
        source_label: str = "",
        show_followup: bool = True,
        show_add_shot: bool = True,
    ) -> None:
        """Отображает готовую запись (например, из истории трея)."""
        providers = [(r.provider, r.model) for r in results]
        self.show_loading(
            preset_name,
            providers,
            position,
            opacity,
            auto_hide_seconds,
            output_format=output_format,
            source_label=source_label,
            show_followup=show_followup,
            show_add_shot=show_add_shot,
            clear_position=True,
        )
        for result in results:
            self.update_result(result)
        self.mark_finished()

    def update_result(self, result: ProviderResult) -> None:
        """Подставляет пришедший ответ от одного провайдера."""
        card = self._cards.get(result.provider)
        if card is not None:
            card.set_result(result)
            self._reposition()

    def mark_provider_cancelled(self, provider: str, reason: str) -> None:
        """Помечает карточку провайдера как остановленную."""
        card = self._cards.get(provider)
        if card is not None:
            card.set_cancelled(reason)
            self._reposition()

    def update_source_and_focus_followup(
        self,
        source_label: str,
        *,
        can_add_more: bool = True,
        focus_followup: bool = True,
    ) -> None:
        """Обновляет бейдж источника и при необходимости фокусирует поле уточнения."""
        clean_source = source_label.strip()
        self._source_badge.setText(clean_source)
        self._source_badge.setVisible(bool(clean_source))
        self._sync_badges_row_visibility()
        self._add_shot_btn.setEnabled(can_add_more)
        self._followup_input.setPlaceholderText(_FOLLOWUP_PLACEHOLDER_ADD_SHOT)
        if focus_followup:
            self._activate_followup_input()
        self._reposition()

    def set_consensus(self, report: ConsensusReport, can_judge: bool) -> None:
        """Обновляет бейдж консенсуса и видимость кнопки судьи."""
        if report.kind == "match":
            self._consensus_badge.setText(report.label)
            self._consensus_badge.setToolTip(report.detail)
            self._consensus_badge.setStyleSheet(
                f"""
                QLabel {{
                    background-color: rgba(52, 211, 153, 38);
                    color: {SUCCESS};
                    border: 1px solid rgba(52, 211, 153, 130);
                    border-radius: 9px;
                    padding: 1px 7px;
                    font-size: 10px;
                    font-weight: 600;
                }}
                """
            )
            self._consensus_badge.setVisible(True)
        elif report.kind == "mismatch":
            self._consensus_badge.setText(report.label)
            self._consensus_badge.setToolTip(report.detail)
            self._consensus_badge.setStyleSheet(
                f"""
                QLabel {{
                    background-color: rgba(251, 191, 36, 38);
                    color: {WARNING};
                    border: 1px solid rgba(251, 191, 36, 135);
                    border-radius: 9px;
                    padding: 1px 7px;
                    font-size: 10px;
                    font-weight: 600;
                }}
                """
            )
            self._consensus_badge.setVisible(True)
        else:
            self._consensus_badge.setVisible(False)

        self._sync_badges_row_visibility()
        self._judge_btn.setVisible(can_judge)
        self._reposition()

    def show_judge_loading(self, model: str) -> None:
        """Показывает карточку ожидания вердикта судьи под ответами провайдеров."""
        self._hide_timer.stop()
        self._clear_judge_card()
        content_width = self.width() - 2 * SHADOW_MARGIN - 50
        self._judge_card = _ProviderCard(
            "judge",
            model,
            self,
            output_format=self._output_format,
            content_width=content_width,
            is_judge=True,
        )
        self._judge_card.copied.connect(self._on_copied)
        self._judge_layout.addWidget(self._judge_card)
        self._judge_btn.setEnabled(False)
        self._progress.setRange(0, 0)
        self._progress.setVisible(True)
        self._reposition()

    def update_judge_result(self, result: ProviderResult) -> None:
        """Подставляет итог проверки судьи и перезапускает автоскрытие при необходимости."""
        if self._judge_card is None:
            content_width = self.width() - 2 * SHADOW_MARGIN - 50
            self._judge_card = _ProviderCard(
                "judge",
                result.model,
                self,
                output_format=self._output_format,
                content_width=content_width,
                is_judge=True,
            )
            self._judge_card.copied.connect(self._on_copied)
            self._judge_layout.addWidget(self._judge_card)
        self._judge_card.set_result(result)
        self._judge_btn.setEnabled(True)
        self._progress.setVisible(False)
        self._reposition()
        if not self._pinned and self._auto_hide_seconds > 0 and not self._hovered:
            self._hide_timer.start(self._auto_hide_seconds * 1000)

    def mark_finished(self, auto_copied: bool = False) -> None:
        """Останавливает индикатор загрузки и запускает таймер автозакрытия."""
        self._progress.setVisible(False)
        if auto_copied:
            self._copied_badge.setVisible(True)
            self._sync_badges_row_visibility()
            self._copied_timer.start(2500)
        self._reposition()
        if not self._pinned and self._auto_hide_seconds > 0 and not self._hovered:
            self._hide_timer.start(self._auto_hide_seconds * 1000)

    def _on_copied(self, text: str) -> None:
        del text
        if (
            not self._pinned
            and self._auto_hide_seconds > 0
            and self._hide_timer.isActive()
            and not self._hovered
        ):
            self._hide_timer.start(self._auto_hide_seconds * 1000)

    def dismiss(self) -> None:
        """Скрывает оверлей, сбрасывает фокус/закрепление и уведомляет контроллер."""
        self._hide_timer.stop()
        self._copied_timer.stop()
        self._hovered = False
        self._animator.stop_and_reset()
        self._copied_badge.setVisible(False)
        self._sync_badges_row_visibility()
        self._followup_input.clear()
        self._followup_input.setPlaceholderText(_FOLLOWUP_PLACEHOLDER_DEFAULT)
        self._anchor_cursor = None
        self._set_focusable(False)
        self._set_pinned(False)
        self.hide()
        self.dismissed.emit()
