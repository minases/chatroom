"""GUI 与现有 ChatClient 的桥接层。

所有会阻塞的请求（登录、拉列表、上传文件）都放到后台线程执行，
结果通过 Qt 信号回到界面；GUI 线程绝不直接调用 ``recv``。
"""

from __future__ import annotations

import base64
import hashlib
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from PySide6.QtCore import QObject, Signal

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from client import ChatClient  # noqa: E402
from protocol import FILE_CHUNK_BYTES, MAX_FILE_BYTES  # noqa: E402

from .bridge import EventBridge  # noqa: E402


class ChatBackend(QObject):
    """网络请求与事件出口。界面只连接这里的信号。"""

    response = Signal(str, dict)
    failure = Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self.client: Optional[ChatClient] = None
        self.bridge = EventBridge()

    # ------------------------------------------------------------------ 连接
    def connect(self, host: str, port: int, timeout: float = 5.0) -> None:
        self.close()
        client = ChatClient(host, port, connect_timeout=timeout)
        client.on_event = self.bridge.handle
        client.start()
        self.client = client

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None

    @property
    def connected(self) -> bool:
        return self.client is not None and not self.client.disconnected

    # ------------------------------------------------------------------ 请求
    def _run(self, tag: str, job: Callable[[], Dict[str, Any]]) -> None:
        def worker() -> None:
            try:
                result = job()
            except Exception as exc:  # noqa: BLE001 - 统一转成界面提示
                self.failure.emit(tag, str(exc))
                return
            if not isinstance(result, dict):
                self.failure.emit(tag, "服务端响应格式错误")
                return
            if result.get("type") == "error":
                self.failure.emit(
                    tag, f"{result.get('code')}: {result.get('message')}"
                )
                return
            self.response.emit(tag, result)

        threading.Thread(target=worker, name=f"req-{tag}", daemon=True).start()

    def request(self, tag: str, frame_type: str, **fields: Any) -> None:
        if self.client is None:
            self.failure.emit(tag, "尚未连接服务端")
            return
        self._run(tag, lambda: self.client.request(frame_type, **fields))  # type: ignore[union-attr]

    def register(self, username: str, password: str) -> None:
        self.request("register", "register", username=username, password=password)

    def login(self, username: str, password: str) -> None:
        self.request("login", "login", username=username, password=password)

    def room_list(self) -> None:
        self.request("rooms", "room_list")

    def room_create(self, name: str) -> None:
        self.request("rooms", "room_create", name=name)

    def room_join(self, name: str) -> None:
        self.request("rooms", "room_join", name=name)

    def room_leave(self) -> None:
        self.request("rooms", "room_leave")

    def send_room_message(self, content: str) -> None:
        self.request("msg", "room_msg", content=content)

    def send_dm(self, to: str, content: str) -> None:
        self.request("dm", "dm", to=to, content=content)

    def who(self) -> None:
        self.request("who", "who")

    def users(self) -> None:
        self.request("users", "users")

    def history(self, limit: int = 20) -> None:
        self.request("history", "history", limit=limit)

    def nick(self, nickname: str) -> None:
        self.request("nick", "nick", nickname=nickname)

    def file_list(self) -> None:
        self.request("files", "file_list")

    def request_file(self, file_id: int) -> None:
        self.request("get_file", "file_get", file_id=file_id)

    def quit(self, timeout: float = 2.0) -> None:
        if self.client is None:
            return
        try:
            self.client.request("quit", timeout=timeout)
        except Exception:  # noqa: BLE001 - 退出时忽略网络错误
            pass
        self.close()

    # ------------------------------------------------------------------ 上传
    def upload_file(self, path: Path) -> None:
        if self.client is None:
            self.failure.emit("send_file", "尚未连接服务端")
            return

        def job() -> Dict[str, Any]:
            data = path.read_bytes()
            if len(data) > MAX_FILE_BYTES:
                raise ValueError(f"文件超过上限 {MAX_FILE_BYTES} 字节")
            digest = hashlib.sha256(data).hexdigest()
            begin = self.client.request(  # type: ignore[union-attr]
                "file_begin", name=path.name, size=len(data), sha256=digest
            )
            if begin.get("type") == "error":
                return begin
            upload_id = begin["upload_id"]
            seq = 0
            for offset in range(0, len(data), FILE_CHUNK_BYTES):
                chunk = data[offset : offset + FILE_CHUNK_BYTES]
                ack = self.client.request(  # type: ignore[union-attr]
                    "file_chunk",
                    upload_id=upload_id,
                    seq=seq,
                    data=base64.b64encode(chunk).decode("ascii"),
                )
                if ack.get("type") == "error":
                    return ack
                seq += 1
            return self.client.request("file_end", upload_id=upload_id)  # type: ignore[union-attr]

        self._run("send_file", job)
