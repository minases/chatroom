"""聊天室通信协议的编码、解码与常量定义。

协议为 UTF-8 JSON Lines：每个帧是一行 JSON，以单个换行符结尾。
本模块只负责“字节流 <-> 消息对象”的转换，不涉及网络读写。

关键约束：
- 单帧上限 MAX_FRAME_BYTES（8 KiB），超限抛 FrameTooLarge。
- 解码容忍 \\r\\n 行尾与半包/粘包，但不容忍空行、非 JSON、缺 type。
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

__all__ = [
    "MAX_FRAME_BYTES",
    "MAX_CONTENT_BYTES",
    "MAX_BAD_FRAMES",
    "DEFAULT_HISTORY_LIMIT",
    "MAX_HISTORY_LIMIT",
    "IDLE_TIMEOUT_SECONDS",
    "PING_INTERVAL_SECONDS",
    "QUIT_ACK_TIMEOUT_SECONDS",
    "CHAT_BUCKET_CAPACITY",
    "CHAT_BUCKET_RATE",
    "CMD_BUCKET_CAPACITY",
    "CMD_BUCKET_RATE",
    "FILE_BUCKET_CAPACITY",
    "FILE_BUCKET_RATE",
    "MAX_FILE_BYTES",
    "FILE_CHUNK_BYTES",
    "MAX_FILES_PER_ROOM",
    "FILE_NAME_MAX_LEN",
    "UPLOAD_TIMEOUT_SECONDS",
    "ERROR_CODES",
    "ProtocolError",
    "BadFrame",
    "FrameTooLarge",
    "encode_frame",
    "decode_line",
    "make_frame",
    "make_error",
    "FrameDecoder",
]

# 单帧上限：8 KiB，防御超长帧与内存放大。
MAX_FRAME_BYTES = 8 * 1024

# 单条消息正文上限（UTF-8 字节），留出帧元数据余量以保证广播帧不超限。
MAX_CONTENT_BYTES = 4000

# 连续非法帧达到该次数后应断开连接。
MAX_BAD_FRAMES = 3

# 历史消息查询的默认条数与上限。
DEFAULT_HISTORY_LIMIT = 20
MAX_HISTORY_LIMIT = 100

# 服务端空闲超时（秒）与客户端心跳间隔（秒）。
IDLE_TIMEOUT_SECONDS = 300
PING_INTERVAL_SECONDS = 60

# 客户端退出时等待 quit_ack 的本地时限（秒）。
QUIT_ACK_TIMEOUT_SECONDS = 2.0

# 限流：房间消息与普通命令使用独立令牌桶，避免连续聊天被误伤。
# 房间消息允许约 100 条突发、持续 50 条/秒；普通命令 20 条突发、10 条/秒。
CHAT_BUCKET_CAPACITY = 100
CHAT_BUCKET_RATE = 50.0
CMD_BUCKET_CAPACITY = 20
CMD_BUCKET_RATE = 10.0
# 文件分块：1 MiB 最多 256 块，单独给足配额，避免上传被聊天限流误伤。
FILE_BUCKET_CAPACITY = 600
FILE_BUCKET_RATE = 300.0

# 文件传输：单文件上限、分块大小、每房间保留数量、文件名长度与上传超时。
MAX_FILE_BYTES = 1024 * 1024
FILE_CHUNK_BYTES = 4096
MAX_FILES_PER_ROOM = 100
FILE_NAME_MAX_LEN = 100
UPLOAD_TIMEOUT_SECONDS = 300

# 对外错误码 -> 面向用户的默认说明。
ERROR_CODES: Dict[str, str] = {
    "BAD_FRAME": "帧格式非法",
    "FRAME_TOO_LARGE": "单帧超过大小上限",
    "AUTH_REQUIRED": "请先登录",
    "ALREADY_LOGGED_IN": "当前连接已登录",
    "BAD_CREDENTIALS": "用户名或密码错误",
    "USERNAME_TAKEN": "用户名已被占用",
    "INVALID_ARGUMENT": "参数缺失或非法",
    "ROOM_NOT_FOUND": "房间不存在",
    "ROOM_EXISTS": "房间名已存在",
    "NOT_IN_ROOM": "你不在该房间",
    "TARGET_OFFLINE": "目标用户不在线",
    "TARGET_NOT_FOUND": "目标用户不存在",
    "NICKNAME_TAKEN": "昵称已被占用",
    "NOT_ROOM_MEMBER": "仅房间成员可执行该操作",
    "FILE_TOO_LARGE": "文件超过大小上限",
    "FILE_NOT_FOUND": "文件不存在",
    "FILE_STATE": "文件传输状态错误",
    "RATE_LIMITED": "发送过于频繁，请稍后再试",
    "INTERNAL_ERROR": "服务端内部错误",
}


class ProtocolError(Exception):
    """协议层错误基类，携带可对外返回的错误码。"""

    default_code = "BAD_FRAME"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code or self.default_code
        self.message = message


class BadFrame(ProtocolError):
    """帧无法解析为合法消息对象。"""

    default_code = "BAD_FRAME"


class FrameTooLarge(ProtocolError):
    """帧长度超过上限。"""

    default_code = "FRAME_TOO_LARGE"

    def __init__(self, size: int, limit: int = MAX_FRAME_BYTES) -> None:
        super().__init__(
            f"单帧 {size} 字节超过上限 {limit} 字节", "FRAME_TOO_LARGE"
        )
        self.size = size
        self.limit = limit


def encode_frame(payload: Dict[str, Any]) -> bytes:
    """把消息对象编码为一行 UTF-8 JSON（含结尾换行）。"""
    if not isinstance(payload, dict):
        raise BadFrame("待编码消息必须是 dict")
    # ensure_ascii=False 让中文以 UTF-8 原样传输；紧凑分隔符减少体积。
    line = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    data = line.encode("utf-8")
    if len(data) > MAX_FRAME_BYTES:
        raise FrameTooLarge(len(data))
    return data + b"\n"


def decode_line(line: bytes | bytearray | memoryview | str) -> Dict[str, Any]:
    """解码单行（可含或不含行尾换行），返回消息字典。"""
    if isinstance(line, str):
        raw = line.encode("utf-8")
    elif isinstance(line, (bytearray, memoryview)):
        raw = bytes(line)
    else:
        raw = line
    # 只去掉行尾的 \r\n，保留正文内可能存在的空白。
    raw = raw.rstrip(b"\r\n")
    if not raw.strip():
        raise BadFrame("空帧")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BadFrame("帧不是合法 UTF-8") from exc
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BadFrame(f"帧不是合法 JSON: {exc.msg}") from exc
    if not isinstance(obj, dict):
        raise BadFrame("帧顶层必须是 JSON 对象")
    msg_type = obj.get("type")
    if not isinstance(msg_type, str) or not msg_type.strip():
        raise BadFrame("帧缺少合法的 type 字段")
    return obj


def make_frame(msg_type: str, **fields: Any) -> Dict[str, Any]:
    """构造一个消息对象；type 必须在首位便于日志阅读。"""
    if not isinstance(msg_type, str) or not msg_type.strip():
        raise ValueError("msg_type 必须是非空字符串")
    payload: Dict[str, Any] = {"type": msg_type}
    payload.update(fields)
    return payload


def make_error(
    code: str, message: str | None = None, rid: str | None = None
) -> Dict[str, Any]:
    """构造错误帧；message 缺省时使用错误码的标准说明。"""
    text = message or ERROR_CODES.get(code, "未知错误")
    payload: Dict[str, Any] = {"type": "error", "code": code, "message": text}
    if rid is not None:
        payload["rid"] = rid
    return payload


class FrameDecoder:
    """累积字节并切分出完整帧，支持半包与粘包。

    用法::

        decoder = FrameDecoder()
        for frame in decoder.feed(chunk):
            handle(frame)

    抛出 FrameTooLarge 表示对端发送了超长帧或长时间未换行；
    抛出 BadFrame 表示某个完整帧本身非法。
    """

    def __init__(self, max_frame_bytes: int = MAX_FRAME_BYTES) -> None:
        if max_frame_bytes <= 0:
            raise ValueError("max_frame_bytes 必须为正数")
        self.max_frame_bytes = max_frame_bytes
        self._buf = bytearray()

    @property
    def pending_bytes(self) -> int:
        """尚未组成完整帧的缓冲字节数。"""
        return len(self._buf)

    def reset(self) -> None:
        self._buf.clear()

    def feed(self, data: bytes | bytearray | memoryview) -> List[Dict[str, Any]]:
        """追加数据并返回本次可解析出的全部帧。"""
        if not data:
            return []
        self._buf.extend(data)
        frames: List[Dict[str, Any]] = []
        while True:
            idx = self._buf.find(b"\n")
            if idx < 0:
                # 没有换行：若缓冲已超限，说明永远无法组成合法帧。
                if len(self._buf) > self.max_frame_bytes:
                    raise FrameTooLarge(len(self._buf), self.max_frame_bytes)
                break
            line = bytes(self._buf[:idx])
            del self._buf[: idx + 1]
            if len(line) > self.max_frame_bytes:
                raise FrameTooLarge(len(line), self.max_frame_bytes)
            frames.append(decode_line(line))
        return frames
