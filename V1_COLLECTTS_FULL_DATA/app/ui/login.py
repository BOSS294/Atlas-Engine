
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox


class LoginDialog(QDialog):
    def __init__(self, db, default_user="root", default_pass="1234"):
        super().__init__()
        self.db = db
        self.ok = False
        self.setWindowTitle("Atlas Login")
        self.setFixedSize(430, 300)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(12)

        title = QLabel("Atlas Engine")
        title.setObjectName("TitleLabel")
        subtitle = QLabel("Lead discovery and enrichment platform")
        subtitle.setObjectName("SubtitleLabel")

        self.username = QLineEdit()
        self.username.setPlaceholderText("Username")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Password")
        self.password.setEchoMode(QLineEdit.Password)

        self.username.setText(default_user)
        self.password.setText(default_pass)

        btn = QPushButton("Login")
        btn.clicked.connect(self.try_login)

        root.addWidget(title)
        root.addWidget(subtitle)
        root.addSpacing(10)
        root.addWidget(self.username)
        root.addWidget(self.password)
        root.addStretch(1)
        root.addWidget(btn)

    def try_login(self):
        if self.db.verify_user(self.username.text(), self.password.text()):
            self.ok = True
            self.accept()
        else:
            QMessageBox.warning(self, "Login failed", "Invalid username or password.")
