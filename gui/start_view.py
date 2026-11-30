"""启动页：选择“启动本机服务端”或“连接已有服务端”。"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


class StartView(QWidget):
    server_requested = Signal(str, int)
    client_requested = Signal(str, int)

    def __init__(self, data_dir_text: str) -> None:
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 40, 40, 40)
        outer.addStretch(1)

        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(520)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(32, 28, 32, 24)
        card_layout.setSpacing(10)

        title = QLabel("ChatRoom")
        title.setObjectName("title")
        subtitle = QLabel("局域网多房间聊天室 · Windows 桌面版")
        subtitle.setObjectName("subtitle")
        card_layout.addWidget(title)
        card_layout.addWidget(subtitle)
        card_layout.addSpacing(10)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_server_tab(), "启动本机服务端")
        self.tabs.addTab(self._build_client_tab(), "连接已有服务端")
        card_layout.addWidget(self.tabs)

        data_label = QLabel(f"数据目录：{data_dir_text}")
        data_label.setObjectName("muted")
        data_label.setWordWrap(True)
        card_layout.addSpacing(6)
        card_layout.addWidget(data_label)

        row = QHBoxLayout()
        row.addStretch(1)
        outer.addWidget(card, 0, Qt.AlignHCenter)
        outer.addStretch(2)

    # ------------------------------------------------------------------ 服务端页
    def _build_server_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(10)

        hint = QLabel("在本机启动服务端，其他电脑通过局域网 IP 连接。")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        host_row = QHBoxLayout()
        host_row.addWidget(QLabel("监听地址"))
        self.server_host = QLineEdit("0.0.0.0")
        host_row.addWidget(self.server_host)
        layout.addLayout(host_row)

        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("端口"))
        self.server_port = QSpinBox()
        self.server_port.setRange(1, 65535)
        self.server_port.setValue(9000)
        port_row.addWidget(self.server_port)
        port_row.addStretch(1)
        layout.addLayout(port_row)

        self.server_button = QPushButton("启动服务端并进入")
        self.server_button.setObjectName("primary")
        self.server_button.clicked.connect(self._emit_server)
        layout.addWidget(self.server_button)

        self.server_status = QLabel("")
        self.server_status.setObjectName("muted")
        self.server_status.setWordWrap(True)
        layout.addWidget(self.server_status)
        layout.addStretch(1)
        return page

    # ------------------------------------------------------------------ 客户端页
    def _build_client_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 12, 0, 0)
        layout.setSpacing(10)

        hint = QLabel("连接局域网内已启动的服务端，填写对方的 IP 和端口。")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        host_row = QHBoxLayout()
        host_row.addWidget(QLabel("服务端 IP"))
        self.client_host = QLineEdit("127.0.0.1")
        host_row.addWidget(self.client_host)
        layout.addLayout(host_row)

        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("端口"))
        self.client_port = QSpinBox()
        self.client_port.setRange(1, 65535)
        self.client_port.setValue(9000)
        port_row.addWidget(self.client_port)
        port_row.addStretch(1)
        layout.addLayout(port_row)

        self.client_button = QPushButton("连接聊天室")
        self.client_button.setObjectName("primary")
        self.client_button.clicked.connect(self._emit_client)
        layout.addWidget(self.client_button)

        self.client_status = QLabel("")
        self.client_status.setObjectName("muted")
        self.client_status.setWordWrap(True)
        layout.addWidget(self.client_status)
        layout.addStretch(1)
        return page

    # ------------------------------------------------------------------ 事件
    def _emit_server(self) -> None:
        host = self.server_host.text().strip() or "0.0.0.0"
        self.server_requested.emit(host, self.server_port.value())

    def _emit_client(self) -> None:
        host = self.client_host.text().strip() or "127.0.0.1"
        self.client_requested.emit(host, self.client_port.value())

    def set_status(self, text: str, error: bool = False) -> None:
        label = (
            self.server_status if self.tabs.currentIndex() == 0 else self.client_status
        )
        color = "#D93026" if error else "#0E9BD6"
        label.setStyleSheet(f"color: {color};")
        label.setText(text)

    def set_busy(self, busy: bool) -> None:
        self.server_button.setEnabled(not busy)
        self.client_button.setEnabled(not busy)
