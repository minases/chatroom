"""登录与注册页。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class LoginView(QWidget):
    login_requested = Signal(str, str)
    register_requested = Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 40, 40, 40)
        outer.addStretch(1)

        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(400)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(12)

        title = QLabel("登录 ChatRoom")
        title.setObjectName("title")
        subtitle = QLabel("首次使用请先注册，账号与密码保存在本机数据库。")
        subtitle.setObjectName("muted")
        subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(6)

        self.username = QLineEdit()
        self.username.setPlaceholderText("用户名")
        layout.addWidget(self.username)

        self.password = QLineEdit()
        self.password.setPlaceholderText("密码")
        self.password.setEchoMode(QLineEdit.Password)
        self.password.returnPressed.connect(self._emit_login)
        layout.addWidget(self.password)

        self.login_button = QPushButton("登录")
        self.login_button.setObjectName("primary")
        self.login_button.clicked.connect(self._emit_login)
        layout.addWidget(self.login_button)

        self.register_button = QPushButton("注册新账号")
        self.register_button.clicked.connect(self._emit_register)
        layout.addWidget(self.register_button)

        self.status = QLabel("")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        back_row = QHBoxLayout()
        self.back_button = QPushButton("返回")
        self.back_button.setFlat(True)
        back_row.addWidget(self.back_button)
        back_row.addStretch(1)
        layout.addLayout(back_row)

        outer.addWidget(card, 0, Qt.AlignHCenter)
        outer.addStretch(2)

    # ------------------------------------------------------------------ 事件
    def _credentials(self) -> tuple[str, str]:
        return self.username.text().strip(), self.password.text()

    def _emit_login(self) -> None:
        username, password = self._credentials()
        if username and password:
            self.login_requested.emit(username, password)

    def _emit_register(self) -> None:
        username, password = self._credentials()
        if username and password:
            self.register_requested.emit(username, password)

    def set_busy(self, busy: bool) -> None:
        self.login_button.setEnabled(not busy)
        self.register_button.setEnabled(not busy)

    def show_status(self, text: str, error: bool = False) -> None:
        self.status.setStyleSheet("color: #D93026;" if error else "color: #0E9BD6;")
        self.status.setText(text)

    def prefill(self, username: str) -> None:
        self.username.setText(username)
        self.password.setFocus()
