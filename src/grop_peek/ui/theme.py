"""Тема «Aeroglass Tactile Obsidian», тактильные QSS-стили и векторные иконки."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

BG_DARK = "#0F141E"
BG_CARD = "#182030"
BG_CARD_ALT = "#212B40"
BORDER_SUBTLE = "#313E56"
TEXT_PRIMARY = "#F1F5F9"
TEXT_MUTED = "#94A3B8"
ACCENT = "#38BDF8"
ACCENT_ALT = "#818CF8"
SUCCESS = "#34D399"
WARNING = "#FBBF24"
ERROR = "#F87171"

TACTILE_SCROLLBAR_QSS = """
QScrollBar:vertical {
    background: transparent;
    width: 6px;
    margin: 2px 0;
}
QScrollBar::handle:vertical {
    background: rgba(148, 163, 184, 78);
    border-radius: 3px;
    min-height: 22px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(186, 230, 253, 130);
}
QScrollBar:horizontal {
    background: transparent;
    height: 6px;
    margin: 0 2px;
}
QScrollBar::handle:horizontal {
    background: rgba(148, 163, 184, 78);
    border-radius: 3px;
    min-width: 22px;
}
QScrollBar::handle:horizontal:hover {
    background: rgba(186, 230, 253, 130);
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
        stop:0 rgba(62, 76, 106, 210),
        stop:0.48 rgba(38, 48, 69, 220),
        stop:1 rgba(25, 33, 49, 235));
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 38);
    border-top: 1px solid rgba(255, 255, 255, 68);
    border-bottom: 1px solid rgba(4, 7, 14, 195);
    border-radius: 8px;
    padding: 5px 12px;
    font-weight: 500;
}}
QPushButton:hover:enabled {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(78, 96, 132, 228),
        stop:0.5 rgba(47, 60, 86, 232),
        stop:1 rgba(31, 41, 61, 240));
    border-color: rgba(125, 211, 252, 165);
    border-top: 1px solid rgba(224, 242, 254, 175);
}}
QPushButton:pressed:enabled {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(18, 24, 37, 240),
        stop:1 rgba(34, 44, 65, 225));
    border-top: 1px solid rgba(4, 7, 14, 210);
    border-bottom: 1px solid rgba(255, 255, 255, 36);
    padding-top: 6px;
    padding-bottom: 4px;
}}
QPushButton:disabled {{
    background: rgba(24, 31, 46, 135);
    color: rgba(148, 163, 184, 120);
    border: 1px solid rgba(148, 163, 184, 32);
}}
"""

TACTILE_PRIMARY_BTN_QSS = """
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #7DD3FC,
        stop:0.45 #38BDF8,
        stop:1 #0284C7);
    color: #071322;
    border: 1px solid rgba(186, 230, 253, 175);
    border-top: 1px solid rgba(255, 255, 255, 220);
    border-bottom: 1px solid #075985;
    border-radius: 8px;
    padding: 6px 15px;
    font-weight: 700;
}
QPushButton:hover:enabled {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #BAE6FD,
        stop:0.48 #56C7FA,
        stop:1 #0EA5E9);
    border-top: 1px solid #FFFFFF;
}
QPushButton:pressed:enabled {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #0369A1,
        stop:1 #0EA5E9);
    border-top: 1px solid #0C4A6E;
    border-bottom: 1px solid rgba(186, 230, 253, 115);
    padding-top: 7px;
    padding-bottom: 5px;
}
QPushButton:disabled {
    background: rgba(56, 189, 248, 45);
    color: rgba(148, 163, 184, 150);
    border: 1px solid rgba(148, 163, 184, 36);
}
"""

TACTILE_PILL_BTN_QSS = f"""
QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(56, 70, 98, 185),
        stop:1 rgba(26, 35, 52, 205));
    color: {TEXT_MUTED};
    border: 1px solid rgba(255, 255, 255, 34);
    border-top: 1px solid rgba(255, 255, 255, 60);
    border-bottom: 1px solid rgba(4, 7, 14, 185);
    border-radius: 13px;
    padding: 4px 11px;
    font-size: 11px;
    font-weight: 600;
}}
QPushButton:hover:enabled {{
    color: {TEXT_PRIMARY};
    border-color: rgba(125, 211, 252, 160);
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(70, 88, 122, 212),
        stop:1 rgba(34, 46, 68, 224));
}}
QPushButton:pressed:enabled {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(16, 22, 34, 232),
        stop:1 rgba(32, 42, 62, 214));
    border-top: 1px solid rgba(4, 7, 14, 195);
    padding-top: 5px;
    padding-bottom: 3px;
}}
QPushButton:checked {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #7DD3FC,
        stop:0.5 #38BDF8,
        stop:1 #0284C7);
    color: #071322;
    border: 1px solid rgba(186, 230, 253, 180);
    border-top: 1px solid rgba(255, 255, 255, 225);
    border-bottom: 1px solid #075985;
    font-weight: 700;
}}
QPushButton:disabled {{
    background: rgba(24, 31, 46, 120);
    color: rgba(148, 163, 184, 110);
    border: 1px solid rgba(148, 163, 184, 28);
}}
"""

TACTILE_ICON_BTN_QSS = """
QPushButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 2px;
}
QPushButton:hover:enabled {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(255, 255, 255, 28),
        stop:1 rgba(255, 255, 255, 10));
    border: 1px solid rgba(255, 255, 255, 42);
    border-top: 1px solid rgba(255, 255, 255, 68);
}
QPushButton:pressed:enabled {
    background: rgba(8, 12, 22, 165);
    border: 1px solid rgba(4, 7, 14, 185);
}
QPushButton:checked {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(56, 189, 248, 72),
        stop:1 rgba(2, 132, 199, 52));
    border: 1px solid rgba(125, 211, 252, 175);
    border-top: 1px solid rgba(224, 242, 254, 190);
}
"""

TACTILE_INPUT_QSS = f"""
QLineEdit {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(8, 12, 21, 205),
        stop:1 rgba(18, 25, 39, 185));
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 24);
    border-top: 1px solid rgba(2, 5, 12, 235);
    border-bottom: 1px solid rgba(255, 255, 255, 42);
    border-radius: 9px;
    padding: 6px 10px;
    selection-background-color: {ACCENT};
    selection-color: #071322;
}}
QLineEdit:focus {{
    border: 1px solid rgba(56, 189, 248, 200);
    border-top: 1px solid rgba(56, 189, 248, 225);
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(10, 16, 28, 225),
        stop:1 rgba(20, 29, 46, 205));
}}
"""

TACTILE_COMBO_QSS = f"""
QComboBox {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(52, 64, 90, 195),
        stop:1 rgba(24, 32, 48, 215));
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 34);
    border-top: 1px solid rgba(255, 255, 255, 62);
    border-bottom: 1px solid rgba(4, 7, 14, 195);
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12px;
}}
QComboBox:hover {{
    border-color: rgba(125, 211, 252, 160);
}}
QComboBox:focus {{
    border-color: {ACCENT};
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background-color: rgba(18, 24, 38, 248);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(125, 211, 252, 85);
    border-radius: 8px;
    padding: 4px;
    selection-background-color: rgba(56, 189, 248, 56);
    selection-color: {TEXT_PRIMARY};
    outline: none;
}}
"""

TRAY_MENU_QSS = f"""
QMenu {{
    background-color: rgba(17, 23, 35, 244);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 42);
    border-top: 1px solid rgba(255, 255, 255, 72);
    border-radius: 10px;
    padding: 6px;
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 12px;
}}
QMenu::item {{
    padding: 6px 22px 6px 14px;
    border-radius: 6px;
    margin: 1px 0;
}}
QMenu::item:selected {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(56, 189, 248, 86),
        stop:1 rgba(2, 132, 199, 64));
    color: #FFFFFF;
}}
QMenu::item:disabled {{
    color: rgba(148, 163, 184, 130);
}}
QMenu::separator {{
    height: 1px;
    background: rgba(255, 255, 255, 22);
    margin: 5px 10px;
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
        stop:0 #141B29,
        stop:0.55 #0F141E,
        stop:1 #0B0F17);
    color: {TEXT_PRIMARY};
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
}}
QTabWidget::pane {{
    border: 1px solid rgba(255, 255, 255, 28);
    border-top: 1px solid rgba(255, 255, 255, 52);
    border-radius: 11px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(30, 39, 58, 220),
        stop:1 rgba(20, 26, 40, 232));
    padding: 10px;
}}
QTabBar::tab {{
    background: rgba(24, 32, 48, 120);
    color: {TEXT_MUTED};
    padding: 8px 15px;
    margin-right: 4px;
    border: 1px solid transparent;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 500;
}}
QTabBar::tab:hover:!selected {{
    color: {TEXT_PRIMARY};
    background: rgba(40, 52, 76, 145);
}}
QTabBar::tab:selected {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(50, 64, 92, 225),
        stop:1 rgba(30, 39, 58, 230));
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 36);
    border-top: 1px solid rgba(125, 211, 252, 140);
    border-bottom: none;
    font-weight: 600;
}}
QGroupBox {{
    background: rgba(15, 21, 33, 140);
    border: 1px solid rgba(255, 255, 255, 22);
    border-top: 1px solid rgba(255, 255, 255, 38);
    border-radius: 10px;
    margin-top: 13px;
    padding: 14px 12px 11px 12px;
    font-weight: 600;
    color: {TEXT_PRIMARY};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {ACCENT};
}}
QLineEdit, QPlainTextEdit, QTextBrowser, QSpinBox, QListWidget {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(9, 13, 22, 220),
        stop:1 rgba(19, 26, 40, 205));
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255, 255, 255, 22);
    border-top: 1px solid rgba(2, 5, 12, 235);
    border-bottom: 1px solid rgba(255, 255, 255, 36);
    border-radius: 8px;
    padding: 6px 9px;
    selection-background-color: {ACCENT};
    selection-color: #071322;
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextBrowser:focus, QSpinBox:focus {{
    border: 1px solid rgba(56, 189, 248, 210);
}}
QSpinBox {{
    padding-right: 22px;
}}
QSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid rgba(255, 255, 255, 20);
    border-top-right-radius: 7px;
    background: rgba(255, 255, 255, 10);
}}
QSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 20px;
    border-left: 1px solid rgba(255, 255, 255, 20);
    border-top: 1px solid rgba(255, 255, 255, 14);
    border-bottom-right-radius: 7px;
    background: rgba(255, 255, 255, 6);
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
    background: rgba(56, 189, 248, 48);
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
    border-radius: 7px;
    margin: 1px 0;
}}
QListWidget::item:selected {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(56, 189, 248, 72),
        stop:1 rgba(14, 165, 233, 44));
    color: #E0F2FE;
    border: 1px solid rgba(125, 211, 252, 115);
    font-weight: 600;
}}
QListWidget::item:hover:!selected {{
    background: rgba(51, 65, 92, 115);
}}
{TACTILE_COMBO_QSS}
QTextBrowser#markdownCardBody {{
    background-color: transparent;
    border: none;
    padding: 0px;
    color: {TEXT_PRIMARY};
}}
QSlider::groove:horizontal {{
    height: 6px;
    border-radius: 3px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(4, 7, 14, 240),
        stop:1 rgba(28, 37, 56, 220));
    border: 1px solid rgba(255, 255, 255, 18);
}}
QSlider::sub-page:horizontal {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #0284C7,
        stop:1 #7DD3FC);
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 8px;
    background: qradialgradient(cx:0.35, cy:0.3, radius:0.75,
        stop:0 #FFFFFF,
        stop:0.45 #BAE6FD,
        stop:1 #0EA5E9);
    border: 1px solid rgba(7, 89, 133, 210);
}}
QSlider::handle:horizontal:hover {{
    background: qradialgradient(cx:0.35, cy:0.3, radius:0.75,
        stop:0 #FFFFFF,
        stop:0.55 #E0F2FE,
        stop:1 #38BDF8);
}}
QCheckBox {{
    spacing: 8px;
    color: {TEXT_PRIMARY};
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 5px;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(8, 12, 20, 230),
        stop:1 rgba(24, 32, 48, 220));
    border: 1px solid rgba(255, 255, 255, 38);
}}
QCheckBox::indicator:hover {{
    border-color: rgba(125, 211, 252, 165);
}}
QCheckBox::indicator:checked {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #7DD3FC,
        stop:1 #0284C7);
    border: 1px solid rgba(186, 230, 253, 200);
}}
QSplitter::handle {{
    background: rgba(255, 255, 255, 20);
    width: 2px;
    margin: 6px 4px;
    border-radius: 1px;
}}
QSplitter::handle:hover {{
    background: rgba(56, 189, 248, 130);
}}
{TACTILE_SCROLLBAR_QSS}
{TACTILE_BTN_QSS}
QPushButton#primaryButton {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #7DD3FC,
        stop:0.45 #38BDF8,
        stop:1 #0284C7);
    color: #071322;
    border: 1px solid rgba(186, 230, 253, 175);
    border-top: 1px solid rgba(255, 255, 255, 220);
    border-bottom: 1px solid #075985;
    font-weight: 700;
}}
QPushButton#primaryButton:hover:enabled {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #BAE6FD,
        stop:0.48 #56C7FA,
        stop:1 #0EA5E9);
}}
QPushButton#primaryButton:pressed:enabled {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #0369A1,
        stop:1 #0EA5E9);
}}
QPushButton#pillButton {{
    background: rgba(33, 43, 64, 195);
    color: {TEXT_MUTED};
    border: 1px solid rgba(255, 255, 255, 30);
    border-radius: 12px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 600;
}}
QPushButton#pillButton:hover {{
    color: {TEXT_PRIMARY};
    border-color: {ACCENT};
}}
QPushButton#pillButton:checked {{
    background-color: rgba(56, 189, 248, 45);
    color: {ACCENT};
    border-color: {ACCENT};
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
    """Рисует тактильную иконку-линзу из дымчатого стекла с фаской и бликом."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    pad = s * 0.08
    radius = s * 0.28
    rect = QRectF(pad, pad, s - 2.0 * pad, s - 2.0 * pad)

    ring_grad = QLinearGradient(QPointF(0.0, 0.0), QPointF(s, s))
    ring_grad.setColorAt(0.0, QColor("#7DD3FC"))
    ring_grad.setColorAt(0.5, QColor(ACCENT))
    ring_grad.setColorAt(1.0, QColor(ACCENT_ALT))

    glass_grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    glass_grad.setColorAt(0.0, QColor(34, 46, 70))
    glass_grad.setColorAt(0.55, QColor(16, 22, 35))
    glass_grad.setColorAt(1.0, QColor(10, 14, 24))

    painter.setBrush(glass_grad)
    painter.setPen(QPen(ring_grad, max(2.0, s * 0.085)))
    painter.drawRoundedRect(rect, radius, radius)

    # Верхний стеклянный блик внутри рамки
    inner_path = QPainterPath()
    inner_rect = rect.adjusted(s * 0.045, s * 0.045, -s * 0.045, -s * 0.045)
    inner_path.addRoundedRect(inner_rect, radius * 0.85, radius * 0.85)
    painter.save()
    painter.setClipPath(inner_path)
    sheen_rect = QRectF(inner_rect.left(), inner_rect.top(), inner_rect.width(), s * 0.34)
    sheen_grad = QLinearGradient(sheen_rect.topLeft(), sheen_rect.bottomLeft())
    sheen_grad.setColorAt(0.0, QColor(255, 255, 255, 76))
    sheen_grad.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.fillRect(sheen_rect, sheen_grad)
    painter.restore()

    center = QPointF(s / 2.0, s / 2.0)
    eye_pen = QPen(QColor(TEXT_PRIMARY), max(1.8, s * 0.068))
    eye_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(eye_pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(center, s * 0.245, s * 0.165)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(ring_grad)
    painter.drawEllipse(center, s * 0.105, s * 0.105)

    painter.setBrush(QColor(255, 255, 255, 215))
    painter.drawEllipse(
        QPointF(center.x() - s * 0.036, center.y() - s * 0.038), s * 0.032, s * 0.032
    )

    painter.end()
    return QIcon(pixmap)


def build_pin_icon(pinned: bool = False, size: int = 16) -> QIcon:
    """Рисует минималистичную векторную булавку для закрепления оверлея."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    color = QColor("#7DD3FC") if pinned else QColor(TEXT_MUTED)
    pen = QPen(color, max(1.3, s * 0.1), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(QColor(56, 189, 248, 95) if pinned else Qt.BrushStyle.NoBrush)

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
    pad = s * 0.24
    pen = QPen(QColor(color), max(1.4, s * 0.12), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.drawLine(QPointF(pad, pad), QPointF(s - pad, s - pad))
    painter.drawLine(QPointF(s - pad, pad), QPointF(pad, s - pad))
    painter.end()
    return QIcon(pixmap)


def build_send_icon(color: str = "#071322", size: int = 14) -> QIcon:
    """Рисует векторную стрелку отправки уточнения."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    pen = QPen(QColor(color), max(1.5, s * 0.13), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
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
    pen = QPen(color, max(1.3, s * 0.115), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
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
        painter.setBrush(QColor(22, 30, 46, 220))
        painter.drawRoundedRect(front, s * 0.1, s * 0.1)

    painter.end()
    return QIcon(pixmap)


def build_plus_frame_icon(size: int = 13) -> QIcon:
    """Рисует иконку рамки добавления скриншота с плюсом."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    pen = QPen(
        QColor(TEXT_PRIMARY), max(1.25, s * 0.11), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap
    )
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    frame = QRectF(s * 0.14, s * 0.18, s * 0.72, s * 0.64)
    painter.drawRoundedRect(frame, s * 0.14, s * 0.14)
    painter.drawLine(QPointF(s * 0.50, s * 0.35), QPointF(s * 0.50, s * 0.65))
    painter.drawLine(QPointF(s * 0.35, s * 0.50), QPointF(s * 0.65, s * 0.50))
    painter.end()
    return QIcon(pixmap)


def build_judge_icon(size: int = 13) -> QIcon:
    """Рисует минималистичные векторные весы судьи."""
    pixmap, painter = _new_icon_canvas(size)
    s = float(size)
    pen = QPen(
        QColor("#BAE6FD"), max(1.2, s * 0.105), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap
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
