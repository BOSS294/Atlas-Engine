from __future__ import annotations

from PySide6.QtGui import QFont


def apply_style(app):
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(
        """
        QWidget {
            color: #e5eef9;
            background: #07111d;
            font-family: "Segoe UI", sans-serif;
            font-size: 10pt;
        }
        QMainWindow {
            background: #07111d;
        }
        QFrame#Sidebar {
            background: #0d1726;
            border: 1px solid #1d2b42;
            border-radius: 18px;
        }
        QFrame#Panel {
            background: #0b1522;
            border: 1px solid #1d2b42;
            border-radius: 18px;
        }
        QFrame#Card {
            background: #102033;
            border: 1px solid #20344f;
            border-radius: 16px;
        }
        QLabel#Brand {
            font-size: 28px;
            font-weight: 800;
            color: #7dd3fc;
            letter-spacing: 1px;
        }
        QLabel#SubBrand {
            font-size: 12px;
            color: #9bb0c7;
            text-transform: uppercase;
            letter-spacing: 2px;
        }
        QLabel#SectionTitle {
            font-size: 18px;
            font-weight: 700;
            color: #f1f7ff;
        }
        QLabel#MetricLabel {
            color: #9bb0c7;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 1px;
            font-weight: 700;
        }
        QLabel#MetricValue {
            font-size: 28px;
            font-weight: 800;
            color: #ffffff;
        }
        QLabel#Hint {
            color: #9bb0c7;
            font-size: 10pt;
            line-height: 1.4;
        }
        QLineEdit, QSpinBox, QComboBox, QTextEdit, QPlainTextEdit {
            background: #08111b;
            color: #eef6ff;
            border: 1px solid #2a3d58;
            border-radius: 10px;
            padding: 9px 12px;
            selection-background-color: #38bdf8;
        }
        QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {
            border: 1px solid #38bdf8;
        }
        QComboBox::drop-down {
            border: none;
            width: 28px;
        }
        QComboBox QAbstractItemView {
            background: #0b1522;
            color: #eef6ff;
            selection-background-color: #1d4ed8;
            border: 1px solid #2a3d58;
        }
        QPushButton {
            border: none;
            border-radius: 10px;
            padding: 10px 16px;
            font-weight: 700;
            color: #ffffff;
        }
        QPushButton:hover {
            opacity: 0.95;
        }
        QPushButton:pressed {
            opacity: 0.88;
        }
        QPushButton#PrimaryButton {
            background: #0ea5e9;
        }
        QPushButton#PrimaryButton:hover {
            background: #0284c7;
        }
        QPushButton#SecondaryButton {
            background: #334155;
        }
        QPushButton#SecondaryButton:hover {
            background: #475569;
        }
        QPushButton#SuccessButton {
            background: #16a34a;
        }
        QPushButton#SuccessButton:hover {
            background: #15803d;
        }
        QPushButton#DangerButton {
            background: #dc2626;
        }
        QPushButton#DangerButton:hover {
            background: #b91c1c;
        }
        QPushButton:disabled {
            background: #203044;
            color: #8293a8;
        }
        QCheckBox {
            spacing: 8px;
            color: #d5e3f2;
        }
        QTableWidget {
            background: #08111b;
            color: #dce9f7;
            gridline-color: #1f3147;
            border: 1px solid #20344f;
            border-radius: 14px;
            selection-background-color: #1d4ed8;
            selection-color: #ffffff;
        }
        QHeaderView::section {
            background: #0d1726;
            color: #9bb0c7;
            padding: 10px 12px;
            border: none;
            border-bottom: 1px solid #20344f;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        QProgressBar {
            background: #08111b;
            border: 1px solid #20344f;
            border-radius: 10px;
            text-align: center;
            color: #ffffff;
            font-weight: 700;
        }
        QProgressBar::chunk {
            background: #0ea5e9;
            border-radius: 8px;
        }
        QScrollBar:vertical {
            background: transparent;
            width: 12px;
            margin: 0px;
        }
        QScrollBar::handle:vertical {
            background: #314860;
            border-radius: 6px;
            min-height: 24px;
        }
        QScrollBar::handle:vertical:hover {
            background: #41607f;
        }
        """
    )
