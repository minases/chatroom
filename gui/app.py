"""ChatRoom 桌面入口：启动页 → 登录 → 聊天主界面。

单 EXE 双模式（D-021）：
- 启动本机服务端：进程内启动 ChatServer，再以客户端身份连接 127.0.0.1。
- 连接已有服务端：直接连接指定 IP/端口。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Optional

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
)

from runtime_env import configure_stdio  # noqa: E402
from .backend import ChatBackend  # noqa: E402
from .downloads import DownloadManager  # noqa: E402
from .login_view import LoginView  # noqa: E402
from .main_window import ChatWindow  # noqa: E402
from .paths import data_dir, db_path, downloads_dir, ensure_data_layout, uploads_dir  # noqa: E402
from .server_host import ServerHost  # noqa: E402
from .start_view import StartView  # noqa: E402
from .theme import apply_theme  # noqa: E402


class Shell(QMainWindow):
    """承载所有页面的顶层窗口，负责关闭时释放网络与服务端。"""

    def __init__(self, controller: "AppController") -> None:
        super().__init__()
        self.controller = controller
        self.setWindowTitle("ChatRoom")

    def closeEvent(self, event: Any) -> None:
        self.controller.shutdown()
        super().closeEvent(event)


class AppController:
    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.backend = ChatBackend()
        self.server_host = ServerHost()
        self.downloads = DownloadManager(downloads_dir())
        self.current_room = "lobby"

        self.start = StartView(str(data_dir()))
        self.login = LoginView()
        self.chat = ChatWindow(self.backend, self.downloads)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.start)
        self.stack.addWidget(self.login)
        self.stack.addWidget(self.chat)

        self.shell = Shell(self)
        self.shell.setCentralWidget(self.stack)
        self.shell.resize(1180, 760)

        self._connect_signals()
        self.stack.setCurrentWidget(self.start)

    # ------------------------------------------------------------------ 信号
    def _connect_signals(self) -> None:
        self.start.server_requested.connect(self.start_server)
        self.start.client_requested.connect(self.connect_client)

        self.login.login_requested.connect(self.do_login)
        self.login.register_requested.connect(self.do_register)
        self.login.back_button.clicked.connect(self.back_to_start)

        self.backend.response.connect(self.on_response)
        self.backend.failure.connect(self.on_failure)

        bridge = self.backend.bridge
        bridge.message.connect(self.chat.append_message)
        bridge.system.connect(self.chat.append_system)
        bridge.private_message.connect(self.chat.append_private)
        bridge.file_shared.connect(self.chat.on_file_shared)
        bridge.download_begin.connect(self.downloads.begin)
        bridge.download_chunk.connect(self.downloads.add_chunk)
        bridge.download_end.connect(self.downloads.finish)
        bridge.disconnected.connect(self.on_disconnected)
        bridge.protocol_error.connect(
            lambda frame: self.chat.notify(f"协议错误：{frame.get('message')}", True)
        )
        bridge.error.connect(
            lambda frame: self.chat.notify(
                f"错误 {frame.get('code')}: {frame.get('message')}", True
            )
        )

    # ------------------------------------------------------------------ 连接
    def start_server(self, host: str, port: int) -> None:
        ensure_data_layout()
        self.start.set_busy(True)
        self.start.set_status("正在启动服务端...")
        try:
            actual = self.server_host.start(host, port, db_path(), uploads_dir())
        except Exception as exc:  # noqa: BLE001 - 展示给用户
            self.start.set_busy(False)
            self.start.set_status(f"启动失败：{exc}", error=True)
            return
        self.start.set_status(f"服务端已启动（端口 {actual}），正在连接...")
        self.connect_client("127.0.0.1", actual)

    def connect_client(self, host: str, port: int) -> None:
        self.start.set_busy(True)
        self.start.set_status(f"正在连接 {host}:{port} ...")
        try:
            self.backend.connect(host, port)
        except OSError as exc:
            self.start.set_busy(False)
            self.start.set_status(f"连接失败：{exc}", error=True)
            return
        self.start.set_busy(False)
        self.stack.setCurrentWidget(self.login)
        self.login.show_status(f"已连接 {host}:{port}，请登录或注册")

    def back_to_start(self) -> None:
        self.backend.close()
        self.server_host.stop()
        self.stack.setCurrentWidget(self.start)
        self.start.set_status("")

    # ------------------------------------------------------------------ 认证
    def do_login(self, username: str, password: str) -> None:
        self.login.set_busy(True)
        self.login.show_status("正在登录...")
        self.backend.login(username, password)

    def do_register(self, username: str, password: str) -> None:
        self.login.set_busy(True)
        self.login.show_status("正在注册...")
        self.backend.register(username, password)

    # ------------------------------------------------------------------ 响应
    def on_response(self, tag: str, frame: Dict[str, Any]) -> None:
        ftype = frame.get("type")
        if tag == "login" and ftype == "login_ok":
            username = str(frame.get("username", ""))
            nickname = str(frame.get("nickname", username))
            room = str(frame.get("room", "lobby"))
            self.current_room = room
            self.chat.set_session(username, nickname, room)
            self.login.set_busy(False)
            self.login.show_status("登录成功")
            self.stack.setCurrentWidget(self.chat)
            self.backend.room_list()
            self.backend.who()
            self.backend.file_list()
            self.backend.history(20)
        elif tag == "register" and ftype == "register_ok":
            self.login.set_busy(False)
            self.login.show_status("注册成功，请登录")
        elif ftype == "room_list_ok":
            self.chat.set_rooms(frame.get("rooms", []), self.current_room)
        elif ftype == "room_ok":
            self.current_room = str(frame.get("room", "lobby"))
            self.chat.room = self.current_room
            self.chat.room_label.setText(self.current_room)
            self.chat.messages.clear()
            self.backend.room_list()
            self.backend.who()
            self.backend.file_list()
            self.backend.history(20)
        elif ftype == "who_ok":
            self.chat.set_members(frame.get("users", []))
        elif ftype == "users_ok":
            self.chat.show_users(frame.get("users", []), int(frame.get("total", 0)))
        elif ftype == "history_ok":
            self.chat.show_history(frame.get("messages", []))
        elif ftype == "nick_ok":
            self.chat.nickname = str(frame.get("nickname", self.chat.nickname))
            self.chat.user_label.setText(
                f"{self.chat.nickname}\n@{self.chat.username}"
            )
            self.chat.notify(f"昵称已改为 {self.chat.nickname}")
        elif ftype == "file_list_ok":
            self.chat.set_files(frame.get("files", []))
        elif ftype == "file_ok":
            self.chat.notify(f"已上传 {frame.get('name')}（#{frame.get('file_id')}）")
            self.backend.file_list()
        elif ftype == "file_download_begin":
            self.chat.notify(f"开始下载 {frame.get('name')}")
        elif ftype == "msg_ack":
            self.chat.statusBar().showMessage("已发送", 2000)
        elif ftype == "dm_ok":
            self.chat.statusBar().showMessage(f"已私聊 {frame.get('to')}", 3000)
        elif ftype == "logout_ok":
            self.stack.setCurrentWidget(self.login)
        else:
            # 其余确认帧不打扰用户
            return

    def on_failure(self, tag: str, message: str) -> None:
        if tag in ("login", "register"):
            self.login.set_busy(False)
            self.login.show_status(message, error=True)
        else:
            self.chat.notify(message, error=True)

    def on_disconnected(self, _frame: Optional[Dict[str, Any]] = None) -> None:
        self.server_host.stop()
        QMessageBox.warning(self.shell, "连接断开", "与服务端的连接已断开。")
        self.stack.setCurrentWidget(self.start)
        self.start.set_status("连接已断开，请重新连接", error=True)
        self.start.set_busy(False)

    # ------------------------------------------------------------------ 关闭
    def shutdown(self) -> None:
        self.backend.quit()
        self.server_host.stop()


def main() -> int:
    configure_stdio()
    ensure_data_layout()
    app = QApplication(sys.argv)
    app.setApplicationName("ChatRoom")
    app.setApplicationDisplayName("ChatRoom")
    apply_theme(app)
    controller = AppController(app)
    controller.shell.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
