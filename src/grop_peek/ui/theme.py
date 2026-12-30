"""Строгая тема «Matte Smoked Instrument», графитовые QSS-стили и векторные иконки."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

BG_DARK = "#121418"
BG_CARD = "#1A1D23"
BG_CARD_ALT = "#232730"
BORDER_SUBTLE = "#2E333E"
TEXT_PRIMARY = "#F3F4F6"
TEXT_MUTED = "#8E96A4"
ACCENT = "#D1D5DB"
ACCENT_ALT = "#9CA3AF"
SUCCESS = "#34D399"
WARNING = "#F59E0B"
ERROR = "#F87171"

TACTILE_SCROLLBAR_QSS = """
QScrollBar:vertical {
    background: transparent;
    width: 5px;
    margin: 2px 0;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 38);
    border-radius: 2px;
    min-height: 22px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(255, 255, 255, 68);
}
QScrollBar:horizontal {
    background: transparent;
    height: 5px;
    margin: 0 2px;
}
QScrollBar::handle:horizontal {
    background: rgba(255, 255, 255, 38);
    border-radius: 2px;
    min-width: 22px;
}
QScrollBar::handle:horizontal:hover {
    background: rgba(255, 255, 255, 68);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical,
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: none;
    height: 0px;
    width: 0px;
}
"""

TACTILE_BTN_QSS = f"""
QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #2A2E37,
        stop:1 #20232B);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 22);
    border-top: 1px solid rgba(255, 255, 255, 34);
    border-bottom: 1px solid rgba(0, 0, 0, 175);
    border-radius: 6px;
    padding: 5px 12px;
    font-weight: 500;
}}
QPushButton:hover:enabled {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #333844,
        stop:1 #272B34);
    border: 1px solid rgba(255, 255, 255, 58);
    border-top: 1px solid rgba(255, 255, 255, 72);
}}
QPushButton:pressed:enabled {{
    background: #17191F;
    border: 1px solid rgba(255, 255, 255, 16);
    border-top: 1px solid rgba(0, 0, 0, 195);
    border-bottom: 1px solid rgba(255, 255, 255, 24);
    padding-top: 6px;
    padding-bottom: 4px;
}}
QPushButton:disabled {{
    background: rgba(24, 27, 34, 145);
    color: rgba(142, 150, 164, 115);
    border: 1px solid rgba(255, 255, 255, 12);
}}
"""

TACTILE_PRIMARY_BTN_QSS = """
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #ECEEF2,
        stop:1 #D5D9E1);
    color: #111317;
    border: 1px solid rgba(255, 255, 255, 120);
    border-top: 1px solid #FFFFFF;
    border-bottom: 1px solid #9CA3AF;
    border-radius: 6px;
    padding: 5px 14px;
    font-weight: 600;
}
QPushButton:hover:enabled {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #F8F9FB,
        stop:1 #E2E6EC);
    border-top: 1px solid #FFFFFF;
}
QPushButton:pressed:enabled {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #C8CDD6,
        stop:1 #DFE3EA);
    border-top: 1px solid #9CA3AF;
    border-bottom: 1px solid #FFFFFF;
    padding-top: 6px;
    padding-bottom: 4px;
}
QPushButton:disabled {
    background: rgba(229, 231, 235, 38);
    color: rgba(142, 150, 164, 145);
    border: 1px solid rgba(255, 255, 255, 18);
}
"""

TACTILE_PILL_BTN_QSS = f"""
QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #262A33,
        stop:1 #1D2028);
    color: {TEXT_MUTED};
    border: 1px solid rgba(255, 255, 255, 18);
    border-top: 1px solid rgba(255, 255, 255, 28);
    border-bottom: 1px solid rgba(0, 0, 0, 165);
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 500;
}}
QPushButton:hover:enabled {{
    color: {TEXT_PRIMARY};
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #303541,
        stop:1 #242832);
    border-color: rgba(255, 255, 255, 42);
}}
QPushButton:pressed:enabled {{
    background: #17191F;
    border-top: 1px solid rgba(0, 0, 0, 185);
    padding-top: 5px;
    padding-bottom: 3px;
}}
QPushButton:checked {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #ECEEF2,
        stop:1 #E5E7EB);
    color: #111317;
    border: 1px solid #FFFFFF;
    border-bottom: 1px solid #9CA3AF;
    font-weight: 600;
}}
QPushButton:disabled {{
    background: rgba(24, 27, 34, 120);
    color: rgba(142, 150, 164, 105);
    border: 1px solid rgba(255, 255, 255, 10);
}}
"""

TACTILE_ICON_BTN_QSS = """
QPushButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 2px;
}
QPushButton:hover:enabled {
    background: rgba(255, 255, 255, 16);
    border: 1px solid rgba(255, 255, 255, 28);
}
QPushButton:pressed:enabled {
    background: rgba(0, 0, 0, 95);
    border: 1px solid rgba(255, 255, 255, 16);
}
QPushButton:checked {
    background: rgba(255, 255, 255, 26);
    border: 1px solid rgba(255, 255, 255, 64);
}
"""

TACTILE_INPUT_QSS = f"""
QLineEdit {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #0D0F13,
        stop:1 #14171D);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 18);
    border-top: 1px solid rgba(0, 0, 0, 215);
    border-bottom: 1px solid rgba(255, 255, 255, 26);
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: rgba(209, 213, 219, 85);
    selection-color: #111317;
}}
QLineEdit:focus {{
    border: 1px solid rgba(229, 231, 235, 130);
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #0F1116,
        stop:1 #161920);
}}
"""

TACTILE_COMBO_QSS = f"""
QComboBox {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #282C35,
        stop:1 #1E2129);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 22);
    border-top: 1px solid rgba(255, 255, 255, 32);
    border-bottom: 1px solid rgba(0, 0, 0, 175);
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
}}
QComboBox:hover {{
    border-color: rgba(255, 255, 255, 52);
}}
QComboBox:focus {{
    border-color: rgba(229, 231, 235, 130);
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background-color: #16181D;
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 38);
    border-radius: 6px;
    padding: 4px;
    selection-background-color: rgba(255, 255, 255, 24);
    selection-color: #FFFFFF;
    outline: none;
}}
"""

TRAY_MENU_QSS = f"""
QMenu {{
    background-color: #16181D;
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 28);
    border-top: 1px solid rgba(255, 255, 255, 42);
    border-radius: 8px;
    padding: 5px;
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 12px;
}}
QMenu::item {{
    padding: 6px 22px 6px 12px;
    border-radius: 5px;
    margin: 1px 0;
}}
QMenu::item:selected {{
    background: rgba(255, 255, 255, 22);
    color: #FFFFFF;
}}
QMenu::item:disabled {{
    color: rgba(142, 150, 164, 125);
}}
QMenu::separator {{
    height: 1px;
    background: rgba(255, 255, 255, 16);
    margin: 4px 10px;
}}
QMenu::indicator {{
    width: 14px;
    height: 14px;
    margin-left: 6px;
}}
"""

DIALOG_QSS = f"""
QDialog, QWidget#settingsRoot {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #14161B,
        stop:1 #0F1115);
    color: {TEXT_PRIMARY};
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
}}
QTabWidget::pane {{
    border: 1px solid rgba(255, 255, 255, 20);
    border-top: 1px solid rgba(255, 255, 255, 34);
    border-radius: 8px;
    background: #171A20;
    padding: 10px;
}}
QTabBar::tab {{
    background: transparent;
    color: {TEXT_MUTED};
    padding: 7px 14px;
    margin-right: 4px;
    border: 1px solid transparent;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 500;
}}
QTabBar::tab:hover:!selected {{
    color: {TEXT_PRIMARY};
    background: rgba(255, 255, 255, 12);
}}
QTabBar::tab:selected {{
    background: #171A20;
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 24);
    border-top: 1px solid #D1D5DB;
    border-bottom: none;
    font-weight: 600;
}}
QGroupBox {{
    background: rgba(14, 16, 20, 155);
    border: 1px solid rgba(255, 255, 255, 18);
    border-radius: 8px;
    margin-top: 13px;
    padding: 14px 12px 11px 12px;
    font-weight: 600;
    color: {TEXT_PRIMARY};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {TEXT_MUTED};
}}
QLineEdit, QPlainTextEdit, QTextBrowser, QSpinBox, QListWidget {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #0D0F13,
        stop:1 #14171D);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 18);
    border-top: 1px solid rgba(0, 0, 0, 210);
    border-bottom: 1px solid rgba(255, 255, 255, 24);
    border-radius: 6px;
    padding: 6px 9px;
    selection-background-color: rgba(209, 213, 219, 85);
    selection-color: #111317;
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextBrowser:focus, QSpinBox:focus {{
    border: 1px solid rgba(229, 231, 235, 130);
}}
QSpinBox {{
    padding-right: 22px;
}}
QSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 19px;
    border-left: 1px solid rgba(255, 255, 255, 16);
    border-top-right-radius: 5px;
    background: rgba(255, 255, 255, 8);
}}
QSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 19px;
    border-left: 1px solid rgba(255, 255, 255, 16);
    border-top: 1px solid rgba(255, 255, 255, 12);
    border-bottom-right-radius: 5px;
    background: rgba(255, 255, 255, 5);
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
    background: rgba(255, 255, 255, 22);
}}
QSpinBox::up-arrow {{
    width: 6px;
    height: 2px;
    border-radius: 1px;
    background: {TEXT_PRIMARY};
}}
QSpinBox::down-arrow {{
    width: 6px;
    height: 2px;
    border-radius: 1px;
    background: {TEXT_MUTED};
}}
QListWidget {{
    outline: none;
    padding: 4px;
}}
QListWidget::item {{
    padding: 6px 9px;
    border-radius: 6px;
    margin: 1px 0;
    border: 1px solid transparent;
}}
QListWidget::item:selected {{
    background: rgba(255, 255, 255, 20);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 48);
    font-weight: 600;
}}
QListWidget::item:hover:!selected {{
    background: rgba(255, 255, 255, 10);
}}
{TACTILE_COMBO_QSS}
QTextBrowser#markdownCardBody {{
    background-color: transparent;
    border: none;
    padding: 0px;
    color: {TEXT_PRIMARY};
}}
QSlider::groove:horizontal {{
    height: 4px;
    border-radius: 2px;
    background: #0D0F13;
    border: 1px solid rgba(255, 255, 255, 16);
}}
QSlider::sub-page:horizontal {{
    background: #D1D5DB;
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 7px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #F3F4F6,
        stop:1 #B8BFC9);
    border: 1px solid rgba(0, 0, 0, 145);
}}
QSlider::handle:horizontal:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #FFFFFF,
        stop:1 #D1D5DB);
}}
QCheckBox {{
    spacing: 8px;
    color: {TEXT_PRIMARY};
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    background: #0D0F13;
    border: 1px solid rgba(255, 255, 255, 32);
}}
QCheckBox::indicator:hover {{
    border-color: rgba(255, 255, 255, 72);
}}
QCheckBox::indicator:checked {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #F3F4F6,
        stop:1 #D1D5DB);
    border: 1px solid #FFFFFF;
}}
QSplitter::handle {{
    background: rgba(255, 255, 255, 16);
    width: 2px;
    margin: 6px 4px;
    border-radius: 1px;
}}
QSplitter::handle:hover {{
    background: rgba(255, 255, 255, 48);
}}
{TACTILE_SCROLLBAR_QSS}
{TACTILE_BTN_QSS}
QPushButton#primaryButton {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #ECEEF2,
        stop:1 #D5D9E1);
    color: #111317;
    border: 1px solid rgba(255, 255, 255, 120);
    border-top: 1px solid #FFFFFF;
    border-bottom: 1px solid #9CA3AF;
    font-weight: 600;
}}
QPushButton#primaryButton:hover:enabled {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #F8F9FB,
        stop:1 #E2E6EC);
}}
QPushButton#primaryButton:pressed:enabled {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #C8CDD6,
        stop:1 #DFE3EA);
}}
QPushButton#pillButton {{
    background: #232730;
    color: {TEXT_MUTED};
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 6px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 500;
}}
QPushButton#pillButton:hover {{
    color: {TEXT_PRIMARY};
    border-color: rgba(255, 255, 255, 48);
}}
QPushButton#pillButton:checked {{
    background: #E5E7EB;
    color: #111317;
    border-color: #FFFFFF;
    font-weight: 600;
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


def _new_icon_canvas(size: int) -> tuple[QPixmap, QPainter]:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    return pixmap, painter


def build_app_icon(size: int = 64) -> QIcon:
    """Рисует строгую графитовую иконку-линзу с серебристой фаской."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    pad = s * 0.08
    radius = s * 0.24
    rect = QRectF(pad, pad, s - 2.0 * pad, s - 2.0 * pad)

    ring_grad = QLinearGradient(QPointF(0.0, 0.0), QPointF(s, s))
    ring_grad.setColorAt(0.0, QColor("#E5E7EB"))
    ring_grad.setColorAt(0.55, QColor("#9CA3AF"))
    ring_grad.setColorAt(1.0, QColor("#4B5563"))

    glass_grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    glass_grad.setColorAt(0.0, QColor(34, 37, 44))
    glass_grad.setColorAt(1.0, QColor(14, 16, 20))

    painter.setBrush(glass_grad)
    painter.setPen(QPen(ring_grad, max(1.8, s * 0.075)))
    painter.drawRoundedRect(rect, radius, radius)

    center = QPointF(s / 2.0, s / 2.0)
    eye_pen = QPen(QColor("#F3F4F6"), max(1.8, s * 0.068))
    eye_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(eye_pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(center, s * 0.245, s * 0.165)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#D1D5DB"))
    painter.drawEllipse(center, s * 0.10, s * 0.10)

    painter.setBrush(QColor(255, 255, 255, 220))
    painter.drawEllipse(
        QPointF(center.x() - s * 0.032, center.y() - s * 0.034), s * 0.028, s * 0.028
    )

    painter.end()
    return QIcon(pixmap)


def build_pin_icon(pinned: bool = False, size: int = 16) -> QIcon:
    """Рисует минималистичную монохромную булавку для закрепления оверлея."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    color = QColor("#F3F4F6") if pinned else QColor(TEXT_MUTED)
    pen = QPen(color, max(1.25, s * 0.095), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(QColor(243, 244, 246, 55) if pinned else Qt.BrushStyle.NoBrush)

    painter.translate(s * 0.5, s * 0.5)
    painter.rotate(0.0 if pinned else 36.0)

    head = QPainterPath()
    head.moveTo(-s * 0.18, -s * 0.30)
    head.lineTo(s * 0.18, -s * 0.30)
    head.lineTo(s * 0.12, -s * 0.04)
    head.lineTo(s * 0.24, s * 0.08)
    head.lineTo(-s * 0.24, s * 0.08)
    head.lineTo(-s * 0.12, -s * 0.04)
    head.closeSubpath()
    painter.drawPath(head)

    painter.drawLine(QPointF(0.0, s * 0.08), QPointF(0.0, s * 0.34))
    painter.end()
    return QIcon(pixmap)


def build_close_icon(color: str = TEXT_MUTED, size: int = 14) -> QIcon:
    """Рисует аккуратный векторный крестик закрытия."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    pad = s * 0.25
    pen = QPen(QColor(color), max(1.3, s * 0.115), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.drawLine(QPointF(pad, pad), QPointF(s - pad, s - pad))
    painter.drawLine(QPointF(s - pad, pad), QPointF(pad, s - pad))
    painter.end()
    return QIcon(pixmap)


def build_send_icon(color: str = "#111317", size: int = 14) -> QIcon:
    """Рисует векторную стрелку отправки уточнения."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    pen = QPen(QColor(color), max(1.4, s * 0.125), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawLine(QPointF(s * 0.20, s * 0.50), QPointF(s * 0.78, s * 0.50))
    painter.drawLine(QPointF(s * 0.52, s * 0.24), QPointF(s * 0.78, s * 0.50))
    painter.drawLine(QPointF(s * 0.52, s * 0.76), QPointF(s * 0.78, s * 0.50))
    painter.end()
    return QIcon(pixmap)


def build_copy_icon(copied: bool = False, size: int = 13) -> QIcon:
    """Рисует векторную иконку копирования или галочку подтверждения."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    color = QColor(SUCCESS) if copied else QColor(TEXT_PRIMARY)
    pen = QPen(color, max(1.25, s * 0.11), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if copied:
        painter.drawLine(QPointF(s * 0.18, s * 0.54), QPointF(s * 0.42, s * 0.76))
        painter.drawLine(QPointF(s * 0.42, s * 0.76), QPointF(s * 0.82, s * 0.28))
    else:
        back = QRectF(s * 0.16, s * 0.16, s * 0.46, s * 0.48)
        front = QRectF(s * 0.36, s * 0.34, s * 0.46, s * 0.50)
        painter.drawRoundedRect(back, s * 0.1, s * 0.1)
        painter.setBrush(QColor(26, 28, 34, 230))
        painter.drawRoundedRect(front, s * 0.1, s * 0.1)

    painter.end()
    return QIcon(pixmap)


def build_plus_frame_icon(size: int = 13) -> QIcon:
    """Рисует иконку рамки добавления скриншота с плюсом."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    pen = QPen(
        QColor(TEXT_PRIMARY), max(1.2, s * 0.105), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap
    )
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    frame = QRectF(s * 0.14, s * 0.18, s * 0.72, s * 0.64)
    painter.drawRoundedRect(frame, s * 0.12, s * 0.12)
    painter.drawLine(QPointF(s * 0.50, s * 0.35), QPointF(s * 0.50, s * 0.65))
    painter.drawLine(QPointF(s * 0.35, s * 0.50), QPointF(s * 0.65, s * 0.50))
    painter.end()
    return QIcon(pixmap)


def build_judge_icon(size: int = 13) -> QIcon:
    """Рисует минималистичные монохромные весы судьи."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    pen = QPen(
        QColor("#D1D5DB"), max(1.15, s * 0.10), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap
    )
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawLine(QPointF(s * 0.50, s * 0.16), QPointF(s * 0.50, s * 0.80))
    painter.drawLine(QPointF(s * 0.32, s * 0.82), QPointF(s * 0.68, s * 0.82))
    painter.drawLine(QPointF(s * 0.18, s * 0.28), QPointF(s * 0.82, s * 0.28))
    painter.drawLine(QPointF(s * 0.22, s * 0.28), QPointF(s * 0.12, s * 0.56))
    painter.drawLine(QPointF(s * 0.22, s * 0.28), QPointF(s * 0.32, s * 0.56))
    painter.drawLine(QPointF(s * 0.12, s * 0.56), QPointF(s * 0.32, s * 0.56))
    painter.drawLine(QPointF(s * 0.78, s * 0.28), QPointF(s * 0.68, s * 0.56))
    painter.drawLine(QPointF(s * 0.78, s * 0.28), QPointF(s * 0.88, s * 0.56))
    painter.drawLine(QPointF(s * 0.68, s * 0.56), QPointF(s * 0.88, s * 0.56))
    painter.end()
    return QIcon(pixmap)
