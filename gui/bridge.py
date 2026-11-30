"""把网络线程收到的推送帧转成 Qt 信号。

``ChatClient.on_event`` 在接收线程中被调用；在这里 emit 信号后，
Qt 会自动以队列连接方式把槽函数调度回 GUI 主线程，避免跨线程操作控件。
"""

from __future__ import annotations

from typing import Any, Dict

from PySide6.QtCore import QObject, Signal


class EventBridge(QObject):
    message = Signal(dict)
    system = Signal(dict)
    private_message = Signal(dict)
    file_shared = Signal(dict)
    download_begin = Signal(dict)
    download_chunk = Signal(dict)
    download_end = Signal(dict)
    error = Signal(dict)
    disconnected = Signal(dict)
    protocol_error = Signal(dict)

    def handle(self, frame: Dict[str, Any]) -> None:
        ftype = frame.get("type")
        if ftype == "message":
            self.message.emit(frame)
        elif ftype == "system":
            self.system.emit(frame)
        elif ftype == "private_message":
            self.private_message.emit(frame)
        elif ftype == "file_shared":
            self.file_shared.emit(frame)
        elif ftype == "file_download_begin":
            self.download_begin.emit(frame)
        elif ftype == "file_chunk":
            self.download_chunk.emit(frame)
        elif ftype == "file_download_end":
            self.download_end.emit(frame)
        elif ftype == "error":
            self.error.emit(frame)
        elif ftype == "disconnected":
            self.disconnected.emit(frame)
        elif ftype == "protocol_error":
            self.protocol_error.emit(frame)
