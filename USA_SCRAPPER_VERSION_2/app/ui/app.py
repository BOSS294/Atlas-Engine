from __future__ import annotations

from PySide6.QtWidgets import QApplication, QDialog

from ..db import AtlasDB
from .main_window import MainWindow
from .styles import apply_style


def run_app():
    app = QApplication([])
    apply_style(app)

    db = AtlasDB()
    window = MainWindow(db)
    window.show()
    app.exec()
