"""Тёмная тема, стили QSS и программная генерация иконки приложения."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap

BG_DARK = "#12151C"
BG_CARD = "#1A1F2B"
BG_CARD_ALT = "#212838"
BORDER_SUBTLE = "#2D364A"
TEXT_PRIMARY = "#EDF2F7"
TEXT_MUTED = "#94A3B8"
ACCENT = "#38BDF8"
ACCENT_ALT = "#818CF8"
SUCCESS = "#34D399"
WARNING = "#FBBF24"
ERROR = "#F87171"

DIALOG_QSS = f"""
QDialog, QWidget#settingsRoot {{
    background-color: {BG_DARK};
    color: {TEXT_PRIMARY};
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
}}
QTabWidget::pane {{
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    background-color: {BG_CARD};
    padding: 8px;
}}
QTabBar::tab {{
    background: transparent;
    color: {TEXT_MUTED};
    padding: 8px 14px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}}
QTabBar::tab:selected {{
    background: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_SUBTLE};
    border-bottom: none;
}}
QGroupBox {{
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
    color: {TEXT_PRIMARY};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: {ACCENT};
}}
QLineEdit, QPlainTextEdit, QTextBrowser, QComboBox, QSpinBox, QListWidget {{
    background-color: {BG_CARD_ALT};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: {ACCENT};
    selection-color: #0B1120;
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextBrowser:focus, QComboBox:focus, QSpinBox:focus {{
    border-color: {ACCENT};
}}
QTextBrowser#markdownCardBody {{
    background-color: transparent;
    border: none;
    padding: 0px;
    color: {TEXT_PRIMARY};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 2px 0;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_SUBTLE};
    border-radius: 3px;
    min-height: 20px;
}}
QScrollBar::handle:vertical:hover {{
    background: {TEXT_MUTED};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0px;
}}
QPushButton {{
    background-color: {BG_CARD_ALT};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 500;
}}
QPushButton:hover {{
    border-color: {ACCENT};
    background-color: #283145;
}}
QPushButton#primaryButton {{
    background-color: {ACCENT};
    color: #0B1120;
    border: none;
    font-weight: 600;
}}
QPushButton#primaryButton:hover {{
    background-color: #7DD3FC;
}}
QPushButton#pillButton {{
    background-color: {BG_CARD_ALT};
    color: {TEXT_MUTED};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 12px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 500;
}}
QPushButton#pillButton:hover {{
    color: {TEXT_PRIMARY};
    border-color: {ACCENT};
}}
QPushButton#pillButton:checked {{
    background-color: rgba(56, 189, 248, 40);
    color: {ACCENT};
    border-color: {ACCENT};
    font-weight: 600;
}}
QCheckBox {{
    spacing: 8px;
    color: {TEXT_PRIMARY};
}}
QLabel#mutedLabel {{
    color: {TEXT_MUTED};
    font-size: 12px;
}}
QLabel#errorLabel {{
    color: {ERROR};
    font-size: 12px;
}}
"""


def build_app_icon(size: int = 64) -> QIcon:
    """Рисует минималистичную векторную иконку-линзу без внешних файлов."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    grad = QLinearGradient(QPointF(0, 0), QPointF(size, size))
    grad.setColorAt(0.0, QColor(ACCENT))
    grad.setColorAt(1.0, QColor(ACCENT_ALT))

    pad = size * 0.08
    rect = QRectF(pad, pad, size - 2 * pad, size - 2 * pad)
    painter.setBrush(QColor(BG_DARK))
    painter.setPen(QPen(grad, max(2.0, size * 0.09)))
    painter.drawRoundedRect(rect, size * 0.28, size * 0.28)

    center = QPointF(size / 2.0, size / 2.0)
    eye_pen = QPen(QColor(TEXT_PRIMARY), max(2.0, size * 0.07))
    painter.setPen(eye_pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(center, size * 0.24, size * 0.16)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(grad)
    painter.drawEllipse(center, size * 0.095, size * 0.095)

    painter.end()
    return QIcon(pixmap)
