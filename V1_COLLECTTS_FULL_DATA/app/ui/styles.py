
from __future__ import annotations

from PySide6.QtGui import QFont


def apply_style(app):
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet("""
        QWidget {
            background: #0b1020;
            color: #e8ecf5;
        }
        QMainWindow, QDialog {
            background: #0b1020;
        }
        QLabel#TitleLabel {
            font-size: 34px;
            font-weight: 800;
            color: white;
        }
        QLabel#SubtitleLabel {
            color: #9aa8c7;
            font-size: 11pt;
        }
        QLabel#BigTitle {
            font-size: 26px;
            font-weight: 800;
            color: white;
        }
        QLabel#MetricTitle, QLabel#SidebarSub {
            color: #8f9fc0;
        }
        QLabel#MetricValue {
            font-size: 24px;
            font-weight: 800;
            color: white;
        }
        QFrame#MetricCard, QFrame#PanelCard, QFrame#Sidebar {
            background: #0f162d;
            border: 1px solid #223054;
            border-radius: 16px;
        }
        QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox {
            background: #121a33;
            border: 1px solid #223054;
            border-radius: 10px;
            padding: 10px 12px;
            selection-background-color: #4f7cff;
            color: #eef3ff;
        }
        QPushButton {
            background: #1b2a52;
            border: 1px solid #2d4170;
            border-radius: 10px;
            padding: 9px 14px;
            color: white;
            font-weight: 600;
        }
        QPushButton:hover {
            background: #243766;
        }
        QPushButton:pressed {
            background: #16233f;
        }
        QPushButton:checked {
            background: #2f4b86;
        }
        QPushButton:disabled {
            background: #17213a;
            color: #7d88a0;
        }
        QTableWidget {
            background: #0f162d;
            alternate-background-color: #111b34;
            border: 1px solid #223054;
            border-radius: 14px;
            gridline-color: #223054;
            selection-background-color: #2f4b86;
            selection-color: white;
        }
        QHeaderView::section {
            background: #131b36;
            color: #dce5fb;
            padding: 10px;
            border: none;
            border-bottom: 1px solid #223054;
            font-weight: 700;
        }
        QTabWidget::pane {
            border: 1px solid #223054;
            border-radius: 14px;
            background: #0f162d;
        }
        QTabBar::tab {
            background: #131b36;
            border: 1px solid #223054;
            padding: 10px 16px;
            margin-right: 4px;
            border-top-left-radius: 10px;
            border-top-right-radius: 10px;
            color: #cfd7ea;
        }
        QTabBar::tab:selected {
            background: #1b2a52;
            color: white;
        }
        QProgressBar {
            border: 1px solid #223054;
            border-radius: 10px;
            text-align: center;
            background: #121a33;
            height: 22px;
            color: white;
        }
        QProgressBar::chunk {
            background: #4f7cff;
            border-radius: 10px;
        }
    """)
