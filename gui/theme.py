"""界面主题：QQ 类即时通讯的浅色配色与控件样式。"""

from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

PRIMARY = "#12B7F5"
PRIMARY_DARK = "#0E9BD6"
BG = "#F2F4F7"
SIDE_BG = "#FFFFFF"
TEXT = "#1F2329"
MUTED = "#8A9099"
BORDER = "#E3E6EB"

QSS = f"""
QWidget {{
    background: {BG};
    color: {TEXT};
    font-size: 13px;
}}
QFrame#card {{
    background: {SIDE_BG};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QLabel#title {{
    font-size: 26px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#subtitle {{
    font-size: 13px;
    color: {MUTED};
}}
QLabel#muted {{
    color: {MUTED};
    font-size: 12px;
}}
QLineEdit, QSpinBox, QTextEdit {{
    background: {SIDE_BG};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 8px 10px;
    selection-background-color: {PRIMARY};
}}
QLineEdit:focus, QSpinBox:focus, QTextEdit:focus {{
    border: 1px solid {PRIMARY};
}}
QPushButton {{
    background: {SIDE_BG};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 14px;
}}
QPushButton:hover {{
    border-color: {PRIMARY};
    color: {PRIMARY_DARK};
}}
QPushButton#primary {{
    background: {PRIMARY};
    border: none;
    color: white;
    font-weight: 600;
}}
QPushButton#primary:hover {{
    background: {PRIMARY_DARK};
    color: white;
}}
QPushButton#primary:disabled {{
    background: #B9E7F8;
}}
QTabWidget::pane {{
    border: none;
    background: transparent;
}}
QTabBar::tab {{
    background: transparent;
    padding: 8px 16px;
    color: {MUTED};
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{
    color: {PRIMARY_DARK};
    border-bottom: 2px solid {PRIMARY};
    font-weight: 600;
}}
QListWidget {{
    background: transparent;
    border: none;
    outline: none;
}}
QListWidget::item {{
    padding: 8px 10px;
    border-radius: 8px;
    margin: 1px 4px;
}}
QListWidget::item:selected {{
    background: #E6F7FE;
    color: {PRIMARY_DARK};
}}
QListWidget::item:hover {{
    background: #F2FAFE;
}}
QTextBrowser {{
    background: {SIDE_BG};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 8px;
}}
QStatusBar {{
    background: {SIDE_BG};
    border-top: 1px solid {BORDER};
    color: {MUTED};
}}
QMenuBar {{
    background: {SIDE_BG};
    border-bottom: 1px solid {BORDER};
}}
QMenuBar::item:selected {{
    background: #E6F7FE;
    color: {PRIMARY_DARK};
}}
QSplitter::handle {{
    background: {BORDER};
    width: 1px;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #C9CED6;
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    height: 0;
}}
"""


def apply_theme(app: QApplication) -> None:
    font = QFont()
    font.setFamilies(["Microsoft YaHei UI", "PingFang SC", "Segoe UI", "sans-serif"])
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(QSS)
