"""聊天主界面：左房间、中消息、右成员与文件，附私聊窗口。"""

from __future__ import annotations

import html
from collections import deque
from typing import Any, Deque, Dict, List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .backend import ChatBackend
from .downloads import DownloadManager
from .theme import BORDER, MUTED, PRIMARY

MAX_RENDERED_MESSAGES = 2000


class PrivateChatDialog(QDialog):
    """与单个用户的私聊窗口。"""

    send_requested = Signal(str, str)

    def __init__(self, peer: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.peer = peer
        self.setWindowTitle(f"与 {peer} 私聊")
        self.resize(460, 420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)

        self.messages = QTextBrowser()
        layout.addWidget(self.messages, 1)

        row = QHBoxLayout()
        self.input = QTextEdit()
        self.input.setPlaceholderText("输入私聊内容，Ctrl+Enter 发送")
        self.input.setFixedHeight(70)
        row.addWidget(self.input, 1)

        send = QPushButton("发送")
        send.setObjectName("primary")
        send.clicked.connect(self._send)
        row.addWidget(send)
        layout.addLayout(row)

        self.input.installEventFilter(self)

    def eventFilter(self, obj: Any, event: Any) -> bool:
        if obj is self.input and event.type() == event.Type.KeyPress:
            if event.key() in (Qt.Key_Return, Qt.Key_Enter) and (
                event.modifiers() & Qt.ControlModifier
            ):
                self._send()
                return True
        return super().eventFilter(obj, event)

    def append(self, text: str, color: str = "#1F2329", align: str = "left") -> None:
        safe = html.escape(text).replace("\n", "<br>")
        self.messages.append(
            f'<div style="margin:3px 0;text-align:{align};color:{color}">{safe}</div>'
        )

    def _send(self) -> None:
        text = self.input.toPlainText().strip()
        if not text:
            return
        self.send_requested.emit(self.peer, text)
        self.append("我：" + text, PRIMARY, "right")
        self.input.clear()


class ChatWindow(QMainWindow):
    """聊天主窗口。"""

    logout_requested = Signal()

    def __init__(self, backend: ChatBackend, downloads: DownloadManager) -> None:
        super().__init__()
        self.backend = backend
        self.downloads = downloads
        self.nickname = ""
        self.username = ""
        self.room = "lobby"
        self._history: Deque[str] = deque(maxlen=MAX_RENDERED_MESSAGES)
        self._seen_msg_ids: Deque[int] = deque(maxlen=MAX_RENDERED_MESSAGES)
        self._private_dialogs: Dict[str, PrivateChatDialog] = {}
        self._files: List[Dict[str, Any]] = []

        self.setWindowTitle("ChatRoom")
        self.resize(1180, 760)
        self.setMinimumSize(960, 640)
        self._build_ui()
        self._connect_downloads()

    # ------------------------------------------------------------------ 构建
    def _build_ui(self) -> None:
        splitter = QSplitter(Qt.Horizontal)

        splitter.addWidget(self._build_left())
        splitter.addWidget(self._build_center())
        splitter.addWidget(self._build_right())
        splitter.setSizes([230, 700, 230])
        splitter.setChildrenCollapsible(False)

        self.setCentralWidget(splitter)
        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("已连接")

        menu = self.menuBar().addMenu("会话")
        menu.addAction("修改昵称", self._change_nickname)
        menu.addAction("全站在线", self._show_users)
        menu.addSeparator()
        menu.addAction("退出登录", self._logout)
        menu.addAction("退出程序", self.close)

        help_menu = self.menuBar().addMenu("帮助")
        help_menu.addAction("关于", self._about)

    def _build_left(self) -> QWidget:
        panel = QFrame()
        panel.setStyleSheet(f"background: white; border-right: 1px solid {BORDER};")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 12, 8, 8)

        self.user_label = QLabel("未登录")
        self.user_label.setStyleSheet("font-size: 15px; font-weight: 600;")
        layout.addWidget(self.user_label)

        rooms_title = QLabel("聊天室")
        rooms_title.setStyleSheet(f"color: {MUTED}; margin-top: 8px;")
        layout.addWidget(rooms_title)

        self.room_list = QListWidget()
        self.room_list.itemDoubleClicked.connect(self._join_selected_room)
        layout.addWidget(self.room_list, 1)

        row = QHBoxLayout()
        new_btn = QPushButton("新建")
        new_btn.clicked.connect(self._create_room)
        join_btn = QPushButton("加入")
        join_btn.clicked.connect(self._join_selected_room)
        row.addWidget(new_btn)
        row.addWidget(join_btn)
        layout.addLayout(row)

        leave_btn = QPushButton("离开当前房间")
        leave_btn.clicked.connect(lambda: self.backend.room_leave())
        layout.addWidget(leave_btn)
        return panel

    def _build_center(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        self.room_label = QLabel("lobby")
        self.room_label.setStyleSheet("font-size: 16px; font-weight: 600;")
        layout.addWidget(self.room_label)

        self.messages = QTextBrowser()
        self.messages.setOpenExternalLinks(False)
        layout.addWidget(self.messages, 1)

        self.input = QTextEdit()
        self.input.setPlaceholderText("输入消息，Ctrl+Enter 发送")
        self.input.setFixedHeight(84)
        layout.addWidget(self.input)

        row = QHBoxLayout()
        row.addStretch(1)
        history_btn = QPushButton("历史")
        history_btn.clicked.connect(lambda: self.backend.history(20))
        row.addWidget(history_btn)
        file_btn = QPushButton("发送文件")
        file_btn.clicked.connect(self._pick_file)
        row.addWidget(file_btn)
        send_btn = QPushButton("发送")
        send_btn.setObjectName("primary")
        send_btn.clicked.connect(self._send_message)
        row.addWidget(send_btn)
        layout.addLayout(row)

        self.input.installEventFilter(self)
        return panel

    def _build_right(self) -> QWidget:
        panel = QFrame()
        panel.setStyleSheet(f"background: white; border-left: 1px solid {BORDER};")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 12, 8, 8)

        members_title = QLabel("房间成员")
        members_title.setStyleSheet(f"color: {MUTED};")
        layout.addWidget(members_title)

        self.member_list = QListWidget()
        self.member_list.itemDoubleClicked.connect(self._open_private)
        layout.addWidget(self.member_list, 1)

        files_title = QLabel("共享文件")
        files_title.setStyleSheet(f"color: {MUTED}; margin-top: 6px;")
        layout.addWidget(files_title)

        self.file_list = QListWidget()
        self.file_list.itemDoubleClicked.connect(self._download_selected)
        layout.addWidget(self.file_list, 1)

        row = QHBoxLayout()
        refresh = QPushButton("刷新")
        refresh.clicked.connect(lambda: self.backend.file_list())
        download = QPushButton("下载")
        download.clicked.connect(self._download_selected)
        row.addWidget(refresh)
        row.addWidget(download)
        layout.addLayout(row)
        return panel

    # ------------------------------------------------------------------ 事件
    def eventFilter(self, obj: Any, event: Any) -> bool:
        if obj is self.input and event.type() == event.Type.KeyPress:
            if event.key() in (Qt.Key_Return, Qt.Key_Enter) and (
                event.modifiers() & Qt.ControlModifier
            ):
                self._send_message()
                return True
        return super().eventFilter(obj, event)

    def _send_message(self) -> None:
        text = self.input.toPlainText().strip()
        if not text:
            return
        self.backend.send_room_message(text)
        self.input.clear()

    def _pick_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择要发送的文件")
        if path:
            self.backend.upload_file(path)

    def _create_room(self) -> None:
        name, ok = QInputDialog.getText(self, "新建房间", "房间名（1–20 字符）")
        if ok and name.strip():
            self.backend.room_create(name.strip())

    def _join_selected_room(self) -> None:
        item = self.room_list.currentItem()
        if item is None:
            return
        self.backend.room_join(item.data(Qt.UserRole))

    def _open_private(self, item: QListWidgetItem) -> None:
        peer = item.data(Qt.UserRole) or item.text()
        if peer == self.nickname:
            return
        dialog = self._private_dialogs.get(peer)
        if dialog is None:
            dialog = PrivateChatDialog(peer, self)
            dialog.send_requested.connect(self._send_private)
            self._private_dialogs[peer] = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _send_private(self, peer: str, text: str) -> None:
        self.backend.send_dm(peer, text)

    def _download_selected(self) -> None:
        item = self.file_list.currentItem()
        if item is None:
            return
        file_id = item.data(Qt.UserRole)
        if isinstance(file_id, int):
            self.backend.request_file(file_id)

    def _change_nickname(self) -> None:
        current = self.nickname or self.username
        name, ok = QInputDialog.getText(self, "修改昵称", "新昵称", text=current)
        if ok and name.strip() and name.strip() != current:
            self.backend.nick(name.strip())

    def _show_users(self) -> None:
        self.backend.users()

    def _logout(self) -> None:
        self.backend.close()
        self.close()
        self.logout_requested.emit()

    def _about(self) -> None:
        QMessageBox.about(
            self,
            "关于 ChatRoom",
            "ChatRoom 局域网多房间聊天室\n\n"
            "账号、房间、消息与文件均保存在本机 data/ 目录。\n"
            "开源演示程序，未签名，请从可信来源获取。",
        )

    # ------------------------------------------------------------------ 状态更新
    def set_session(self, username: str, nickname: str, room: str) -> None:
        self.username = username
        self.nickname = nickname
        self.room = room
        self.user_label.setText(f"{nickname}\n@{username}")
        self.room_label.setText(room)
        self.setWindowTitle(f"ChatRoom - {nickname}")

    def set_rooms(self, rooms: List[Dict[str, Any]], current: str) -> None:
        self.room_list.clear()
        for room in rooms:
            item = QListWidgetItem(f"{room.get('name')}  ({room.get('members')} 人)")
            item.setData(Qt.UserRole, room.get("name"))
            if room.get("name") == current:
                item.setSelected(True)
            self.room_list.addItem(item)
        self.room = current
        self.room_label.setText(current)

    def set_members(self, members: List[str]) -> None:
        self.member_list.clear()
        for name in members:
            item = QListWidgetItem(name)
            item.setData(Qt.UserRole, name)
            self.member_list.addItem(item)

    def set_files(self, files: List[Dict[str, Any]]) -> None:
        self._files = files
        self.file_list.clear()
        for item in files:
            label = f"#{item.get('file_id')} {item.get('name')} ({item.get('size')}B)"
            entry = QListWidgetItem(label)
            entry.setData(Qt.UserRole, item.get("file_id"))
            self.file_list.addItem(entry)

    def append_message(self, frame: Dict[str, Any]) -> None:
        msg_id = frame.get("msg_id")
        if isinstance(msg_id, int):
            if msg_id in self._seen_msg_ids:
                return
            self._seen_msg_ids.append(msg_id)
        sender = str(frame.get("sender", "?"))
        content = html.escape(str(frame.get("content", ""))).replace("\n", "<br>")
        ts = str(frame.get("ts", ""))[11:19]
        mine = sender == self.nickname
        color = PRIMARY if mine else "#1F2329"
        align = "right" if mine else "left"
        self._append_html(
            f'<div style="margin:6px 0;text-align:{align}">'
            f'<span style="color:#8A9099;font-size:11px">{ts}</span> '
            f'<span style="color:{color};font-weight:600">{html.escape(sender)}</span>'
            f'<div style="color:#1F2329;margin-top:2px">{content}</div></div>'
        )

    def append_system(self, frame: Dict[str, Any]) -> None:
        text = html.escape(str(frame.get("content", "")))
        self._append_html(
            f'<div style="margin:4px 0;text-align:center;color:#8A9099;font-size:11px">'
            f"{text}</div>"
        )

    def append_private(self, frame: Dict[str, Any]) -> None:
        peer = str(frame.get("from", "?"))
        dialog = self._private_dialogs.get(peer)
        if dialog is None:
            dialog = PrivateChatDialog(peer, self)
            dialog.send_requested.connect(self._send_private)
            self._private_dialogs[peer] = dialog
        dialog.append(f"{peer}：{frame.get('content', '')}", "#D63384")
        if not dialog.isVisible():
            dialog.show()
            self.statusBar().showMessage(f"收到来自 {peer} 的私聊", 5000)

    def show_history(self, messages: List[Dict[str, Any]]) -> None:
        self._append_html(
            '<div style="margin:6px 0;color:#8A9099;font-size:11px">'
            "—— 历史消息 ——</div>"
        )
        for item in messages:
            if item.get("kind") == "system":
                self._append_html(
                    f'<div style="margin:3px 0;text-align:center;color:#B0B6BF;'
                    f'font-size:11px">{html.escape(str(item.get("content", "")))}</div>'
                )
            else:
                ts = str(item.get("ts", ""))[11:19]
                self._append_html(
                    f'<div style="margin:4px 0"><span style="color:#8A9099;'
                    f'font-size:11px">{ts}</span> '
                    f'<b>{html.escape(str(item.get("sender", "?")))}</b>：'
                    f'{html.escape(str(item.get("content", "")))}</div>'
                )

    def show_users(self, users: List[Dict[str, Any]], total: int) -> None:
        lines = [
            f"{u.get('nickname') or u.get('username')}　@{u.get('room')}" for u in users
        ]
        QMessageBox.information(
            self, f"全站在线（{total}）", "\n".join(lines) or "当前没有在线用户"
        )

    def notify(self, text: str, error: bool = False) -> None:
        self.statusBar().showMessage(text)
        if error:
            QMessageBox.warning(self, "操作失败", text)

    def _append_html(self, markup: str) -> None:
        self._history.append(markup)
        self.messages.append(markup)

    # ------------------------------------------------------------------ 下载
    def _connect_downloads(self) -> None:
        self.downloads.progress.connect(
            lambda file_id, received, total: self.statusBar().showMessage(
                f"下载 #{file_id}: {received}/{total} 字节"
            )
        )
        self.downloads.finished.connect(
            lambda file_id, path: self.notify(f"文件 #{file_id} 已保存到 {path}")
        )
        self.downloads.failed.connect(
            lambda file_id, reason: self.notify(f"文件 #{file_id} 下载失败：{reason}", True)
        )

    def on_file_shared(self, frame: Dict[str, Any]) -> None:
        name = frame.get("name")
        size = frame.get("size")
        self.statusBar().showMessage(f"{frame.get('from')} 分享了 {name}（{size} 字节）")
        self.backend.file_list()

    def closeEvent(self, event: Any) -> None:
        for dialog in self._private_dialogs.values():
            dialog.close()
        self.backend.quit()
        super().closeEvent(event)
