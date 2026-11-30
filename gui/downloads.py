"""文件下载状态机：接收服务端连续推送的分块，校验并保存。"""

from __future__ import annotations

import base64
import hashlib
import os
from pathlib import Path
from typing import Any, Dict, Optional

from PySide6.QtCore import QObject, Signal


def safe_save_name(name: str) -> str:
    base = os.path.basename(str(name).replace("\\", "/")).strip()
    cleaned = "".join(ch for ch in base if ch.isprintable() and ch not in "/\\\x00")
    return cleaned or "download.bin"


class DownloadManager(QObject):
    progress = Signal(int, int, int)  # file_id, received, total
    finished = Signal(int, str)  # file_id, saved path
    failed = Signal(int, str)  # file_id, reason

    def __init__(self, target_dir: Path) -> None:
        super().__init__()
        self.target_dir = Path(target_dir)
        self._states: Dict[int, Dict[str, Any]] = {}

    def begin(self, frame: Dict[str, Any]) -> None:
        file_id = frame.get("file_id")
        if not isinstance(file_id, int):
            return
        self._states[file_id] = {
            "name": str(frame.get("name", "download.bin")),
            "size": int(frame.get("size", 0)),
            "sha256": str(frame.get("sha256", "")),
            "buffer": bytearray(),
            "seq": 0,
        }

    def add_chunk(self, frame: Dict[str, Any]) -> None:
        file_id = frame.get("file_id")
        state = self._states.get(file_id) if isinstance(file_id, int) else None
        if state is None:
            return
        if frame.get("seq") != state["seq"]:
            self._states.pop(file_id, None)
            self.failed.emit(file_id, "分块序号错误")
            return
        try:
            state["buffer"].extend(
                base64.b64decode(frame.get("data", ""), validate=True)
            )
        except (ValueError, TypeError):
            self._states.pop(file_id, None)
            self.failed.emit(file_id, "下载数据损坏")
            return
        state["seq"] += 1
        self.progress.emit(file_id, len(state["buffer"]), state["size"])

    def finish(self, frame: Dict[str, Any]) -> None:
        file_id = frame.get("file_id")
        state = self._states.pop(file_id, None) if isinstance(file_id, int) else None
        if state is None:
            return
        data = bytes(state["buffer"])
        if len(data) != state["size"]:
            self.failed.emit(file_id, f"下载不完整：{len(data)}/{state['size']} 字节")
            return
        digest = hashlib.sha256(data).hexdigest()
        if digest != state["sha256"]:
            self.failed.emit(file_id, "sha256 校验失败")
            return
        target = self.target_dir / safe_save_name(state["name"])
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        except OSError as exc:
            self.failed.emit(file_id, f"保存失败：{exc}")
            return
        self.finished.emit(file_id, str(target))
