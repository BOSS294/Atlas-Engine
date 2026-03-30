import sys
from PySide6.QtWidgets import QApplication

from app.db import AtlasDB
from app.ui.login import LoginDialog
from app.ui.main_window import MainWindow
from app.ui.styles import apply_style

def main():
    app = QApplication(sys.argv)
    apply_style(app)

    db = AtlasDB()

    login = LoginDialog(db)
    if login.exec() != LoginDialog.Accepted or not login.ok:
        sys.exit(0)

    win = MainWindow(db)
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()