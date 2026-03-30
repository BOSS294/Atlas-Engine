
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtWidgets import QApplication, QDialog

from ..config import DEFAULT_PASS, DEFAULT_USER, CONFIG_PATH
from ..db import AtlasDB
from .styles import apply_style
from .login import LoginDialog
from .main_window import MainWindow


def run_app():
    app = QApplication([])
    apply_style(app)

    db = AtlasDB()

    login = LoginDialog(db, default_user=DEFAULT_USER, default_pass=DEFAULT_PASS)
    if login.exec() != QDialog.Accepted or not login.ok:
        return

    window = MainWindow(db)
    window.show()
    app.exec()
