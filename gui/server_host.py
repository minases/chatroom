"""内嵌服务端生命周期：在 GUI 进程内启动/停止 ChatServer。"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Optional

from server import ChatServer


class ServerHost:
    """把 ChatServer 跑在后台线程，供单 EXE 的“启动本机服务端”模式使用。"""

    def __init__(self) -> None:
        self._server: Optional[ChatServer] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.port: Optional[int] = None

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(
        self,
        host: str,
        port: int,
        db: Path,
        upload_dir: Path,
        timeout: float = 10.0,
    ) -> int:
        """启动服务端并返回实际监听端口；失败抛 RuntimeError。"""
        with self._lock:
            if self.running:
                raise RuntimeError("服务端已在运行")
            server = ChatServer(
                host=host,
                port=port,
                db_path=str(db),
                upload_dir=str(upload_dir),
            )
            thread = threading.Thread(
                target=server.serve_forever, name="embedded-server", daemon=True
            )
            thread.start()

            deadline = time.monotonic() + timeout
            while server.bound_port is None and time.monotonic() < deadline:
                if not thread.is_alive():
                    raise RuntimeError("服务端启动失败，端口可能被占用")
                time.sleep(0.02)
            if server.bound_port is None:
                server.shutdown()
                raise RuntimeError("服务端启动超时")

            self._server = server
            self._thread = thread
            self.port = server.bound_port
            return self.port

    def stop(self) -> None:
        with self._lock:
            if self._server is not None:
                self._server.shutdown()
            self._server = None
            self._thread = None
            self.port = None
