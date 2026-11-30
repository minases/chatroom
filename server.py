#!/usr/bin/env python3
"""聊天室服务端。

线程模型：主线程 accept，每个连接一个 worker 线程。
共享状态：SessionRegistry（在线会话）与 Storage（SQLite），各自加锁。
写出安全：每连接一把发送锁；广播前复制房间成员快照。
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import logging
import socket
import sqlite3
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from protocol import (
    CHAT_BUCKET_CAPACITY,
    CHAT_BUCKET_RATE,
    CMD_BUCKET_CAPACITY,
    CMD_BUCKET_RATE,
    DEFAULT_HISTORY_LIMIT,
    FILE_BUCKET_CAPACITY,
    FILE_BUCKET_RATE,
    FILE_CHUNK_BYTES,
    FILE_NAME_MAX_LEN,
    IDLE_TIMEOUT_SECONDS,
    MAX_CONTENT_BYTES,
    MAX_FILE_BYTES,
    MAX_FILES_PER_ROOM,
    MAX_FRAME_BYTES,
    MAX_HISTORY_LIMIT,
    UPLOAD_TIMEOUT_SECONDS,
    BadFrame,
    FrameDecoder,
    FrameTooLarge,
    encode_frame,
    make_error,
    make_frame,
)
from runtime_env import configure_stdio
from storage import Storage, StorageError, utc_now

log = logging.getLogger("chatroom.server")

# 这些命令在未登录时也允许执行。
PUBLIC_TYPES = frozenset({"register", "login", "ping", "quit"})

# 不受限流影响的命令。
UNLIMITED_TYPES = frozenset({"ping", "quit"})

DEFAULT_ROOM = "lobby"


@dataclass
class PendingUpload:
    """一次进行中的文件上传（内存分块缓冲，完成后落盘）。"""

    upload_id: str
    session: "ClientSession"
    room_id: int
    sender_id: int
    sender_nick: str
    name: str
    size: int
    sha256: str
    buffer: bytearray = field(default_factory=bytearray)
    expected_seq: int = 0
    created_at: float = field(default_factory=time.monotonic)


def sanitize_filename(name: str) -> str:
    """去掉路径成分与不可打印字符，返回安全的基础文件名。"""
    base = name.replace("\\", "/").split("/")[-1].strip()
    cleaned = "".join(ch for ch in base if ch.isprintable() and ch not in "\x00")
    if not cleaned or cleaned in (".", ".."):
        raise StorageError("文件名非法", "INVALID_ARGUMENT")
    if len(cleaned) > FILE_NAME_MAX_LEN:
        cleaned = cleaned[:FILE_NAME_MAX_LEN]
    return cleaned


class ClientSession:
    """一条客户端连接的会话状态。"""

    def __init__(self, conn: socket.socket, addr: tuple, max_frame_bytes: int) -> None:
        self.conn = conn
        self.addr = addr
        self.user_id: Optional[int] = None
        self.username: Optional[str] = None
        self.nickname: Optional[str] = None
        self.room_id: Optional[int] = None
        self.room_name: Optional[str] = None
        self.decoder = FrameDecoder(max_frame_bytes)
        self.bucket = TokenBucket(capacity=CMD_BUCKET_CAPACITY, rate=CMD_BUCKET_RATE)
        # 房间消息单独限流，避免连续聊天被普通命令的阈值误伤。
        self.chat_bucket = TokenBucket(
            capacity=CHAT_BUCKET_CAPACITY, rate=CHAT_BUCKET_RATE
        )
        # 文件分块独立限流：1 MiB 约 256 块，需要比聊天更大的突发额度。
        self.file_bucket = TokenBucket(
            capacity=FILE_BUCKET_CAPACITY, rate=FILE_BUCKET_RATE
        )
        self.last_active = time.monotonic()
        self.pending_upload_id: Optional[str] = None
        self._send_lock = threading.Lock()
        self._closed = threading.Event()
        self.cleaned = False

    # ------------------------------------------------------------------ 属性
    @property
    def closed(self) -> bool:
        return self._closed.is_set()

    @property
    def logged_in(self) -> bool:
        return self.user_id is not None

    def label(self) -> str:
        who = self.nickname or self.username or "未登录"
        return f"{self.addr[0]}:{self.addr[1]}({who})"

    # ------------------------------------------------------------------ 发送
    def send(self, payload: Dict[str, Any]) -> bool:
        """发送一个帧；失败时标记连接关闭并返回 False。"""
        try:
            data = encode_frame(payload)
        except FrameTooLarge:
            log.error("响应帧超长，无法发送: type=%s", payload.get("type"))
            data = encode_frame(make_error("INTERNAL_ERROR", "响应内容过长"))
        with self._send_lock:
            if self._closed.is_set():
                return False
            try:
                self.conn.sendall(data)
                return True
            except OSError as exc:
                log.debug("发送失败 %s: %s", self.label(), exc)
                self._closed.set()
                return False

    def send_error(
        self, code: str, message: Optional[str] = None, rid: Optional[str] = None
    ) -> bool:
        return self.send(make_error(code, message, rid))

    # ------------------------------------------------------------------ 关闭
    def close(self) -> None:
        with self._send_lock:
            if self._closed.is_set():
                return
            self._closed.set()
            try:
                self.conn.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.conn.close()
            except OSError:
                pass


class TokenBucket:
    """简单令牌桶限流，线程安全。"""

    def __init__(self, capacity: int = 20, rate: float = 10.0) -> None:
        self.capacity = float(capacity)
        self.rate = float(rate)
        self.tokens = float(capacity)
        self.updated = time.monotonic()
        self._lock = threading.Lock()

    def allow(self) -> bool:
        with self._lock:
            now = time.monotonic()
            self.tokens = min(
                self.capacity, self.tokens + (now - self.updated) * self.rate
            )
            self.updated = now
            if self.tokens >= 1.0:
                self.tokens -= 1.0
                return True
            return False


class SessionRegistry:
    """在线会话集合，所有读取返回快照。"""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._sessions: set[ClientSession] = set()

    def add(self, session: ClientSession) -> None:
        with self._lock:
            self._sessions.add(session)

    def remove(self, session: ClientSession) -> None:
        with self._lock:
            self._sessions.discard(session)

    def snapshot(self) -> List[ClientSession]:
        with self._lock:
            return list(self._sessions)

    def find_by_username(self, username: str) -> Optional[ClientSession]:
        target = username.casefold()
        with self._lock:
            for session in self._sessions:
                if session.username and session.username.casefold() == target:
                    return session
        return None

    def find_by_nickname(self, nickname: str) -> Optional[ClientSession]:
        target = nickname.casefold()
        with self._lock:
            for session in self._sessions:
                if session.nickname and session.nickname.casefold() == target:
                    return session
        return None

    def in_room(self, room_id: int) -> List[ClientSession]:
        with self._lock:
            return [s for s in self._sessions if s.room_id == room_id and s.logged_in]

    def online_count(self) -> int:
        with self._lock:
            return len(self._sessions)


def detect_lan_ip() -> str:
    """尝试获取本机局域网地址；失败时退回回环地址。"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def _ok(msg_type: str, rid: Optional[str], **fields: Any) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"type": msg_type}
    if rid:
        payload["rid"] = rid
    payload.update(fields)
    return payload


def _trim_history(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """按帧字节预算裁剪历史消息，优先保留较新的记录。"""
    budget = MAX_FRAME_BYTES - 600
    total = 2
    kept: List[Dict[str, Any]] = []
    for item in reversed(messages):
        size = len(
            json.dumps(item, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ) + 1
        if kept and total + size > budget:
            break
        kept.append(item)
        total += size
    kept.reverse()
    return kept


class ChatServer:
    """聊天室服务端主体。"""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 9000,
        db_path: str = "chatroom.db",
        max_frame_bytes: int = MAX_FRAME_BYTES,
        upload_dir: str = "data/uploads",
    ) -> None:
        self.host = host
        self.port = port
        self.max_frame_bytes = max_frame_bytes
        self.storage = Storage(db_path)
        self.registry = SessionRegistry()
        self.uploads_dir = Path(upload_dir)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self._uploads: Dict[str, PendingUpload] = {}
        self._upload_lock = threading.Lock()
        self._stop = threading.Event()
        self._shutdown_lock = threading.Lock()
        self._shutdown_done = False
        self._listen_sock: Optional[socket.socket] = None
        self.bound_port: Optional[int] = None
        # 房间成员关系只代表当前在线状态：上次异常退出留下的记录在启动时清空。
        removed = self.storage.clear_memberships()
        if removed:
            log.info("启动清理：移除 %s 条历史成员关系", removed)
        self._threads: set[threading.Thread] = set()
        self._threads_lock = threading.Lock()

    # ------------------------------------------------------------------ 启动
    def serve_forever(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if sys.platform == "win32":
            # Windows 的 SO_REUSEADDR 允许重复绑定同一端口，必须用独占模式
            # 才能让“端口已被占用”如实报错。
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self.host, self.port))
        sock.listen(64)
        sock.settimeout(1.0)
        self._listen_sock = sock
        self.bound_port = sock.getsockname()[1]
        self._print_banner(sock.getsockname())
        log.info("服务端已启动，等待连接")
        try:
            while not self._stop.is_set():
                try:
                    conn, addr = sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    if self._stop.is_set():
                        break
                    log.exception("accept 失败")
                    continue
                conn.settimeout(1.0)
                session = ClientSession(conn, addr, self.max_frame_bytes)
                self.registry.add(session)
                log.info("新连接: %s", session.label())
                thread = threading.Thread(
                    target=self._handle_client,
                    args=(session,),
                    name=f"client-{addr[0]}:{addr[1]}",
                    daemon=True,
                )
                with self._threads_lock:
                    self._threads.add(thread)
                thread.start()
        finally:
            self.shutdown()

    def _print_banner(self, sockname: tuple) -> None:
        host, port = sockname[0], sockname[1]
        print(f"聊天室服务端已启动，监听 {host}:{port}", flush=True)
        print(f"数据库: {self.storage.db_path}", flush=True)
        if host in ("0.0.0.0", ""):
            lan = detect_lan_ip()
            print(f"局域网地址: tcp://{lan}:{port}", flush=True)
            print(
                f"客户端示例: python3 client.py --host {lan} --port {port}", flush=True
            )
        else:
            print(
                f"客户端示例: python3 client.py --host {host} --port {port}", flush=True
            )
            print("提示: 局域网联机请用 --host 0.0.0.0 启动服务端", flush=True)

    # ------------------------------------------------------------------ 关闭
    def shutdown(self) -> None:
        with self._shutdown_lock:
            if self._shutdown_done:
                return
            self._shutdown_done = True
        self._stop.set()
        sock = self._listen_sock
        self._listen_sock = None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        for session in self.registry.snapshot():
            session.close()
        try:
            self.storage.close()
        except Exception:  # noqa: BLE001 - 关闭阶段不掩盖原始异常
            log.exception("关闭数据库失败")

    # ------------------------------------------------------------------ 连接处理
    def _handle_client(self, session: ClientSession) -> None:
        try:
            self._serve_session(session)
        except Exception:  # noqa: BLE001 - 单连接异常不能带崩服务端
            log.exception("连接处理异常: %s", session.label())
        finally:
            self._cleanup(session)
            with self._threads_lock:
                self._threads.discard(threading.current_thread())

    def _serve_session(self, session: ClientSession) -> None:
        conn = session.conn
        while not self._stop.is_set() and not session.closed:
            try:
                data = conn.recv(4096)
            except socket.timeout:
                self._expire_upload(session)
                if time.monotonic() - session.last_active > IDLE_TIMEOUT_SECONDS:
                    log.info("会话空闲超时: %s", session.label())
                    session.send_error("INTERNAL_ERROR", "连接空闲超时")
                    break
                continue
            except OSError:
                break
            if not data:
                log.debug("对端关闭: %s", session.label())
                break
            session.last_active = time.monotonic()
            try:
                frames = session.decoder.feed(data)
            except FrameTooLarge as exc:
                log.warning("超长帧 %s: %s", session.label(), exc)
                session.send_error("FRAME_TOO_LARGE", exc.message)
                break
            except BadFrame as exc:
                log.warning("非法帧 %s: %s", session.label(), exc)
                session.send_error("BAD_FRAME", exc.message)
                break
            for frame in frames:
                if not self._dispatch(session, frame):
                    return

    def _dispatch(self, session: ClientSession, frame: Dict[str, Any]) -> bool:
        msg_type = frame.get("type")
        if not isinstance(msg_type, str) or not msg_type.strip():
            session.send_error("BAD_FRAME", "帧缺少 type")
            return False
        rid = frame.get("rid")
        if not isinstance(rid, str):
            rid = None

        if msg_type == "room_msg":
            bucket = session.chat_bucket
        elif msg_type.startswith("file_"):
            bucket = session.file_bucket
        else:
            bucket = session.bucket
        if msg_type not in UNLIMITED_TYPES and not bucket.allow():
            session.send_error("RATE_LIMITED", rid=rid)
            return True

        handler = getattr(self, f"_on_{msg_type}", None)
        if handler is None:
            session.send_error("BAD_FRAME", f"未知消息类型: {msg_type}", rid)
            return True

        if msg_type not in PUBLIC_TYPES and not session.logged_in:
            session.send_error("AUTH_REQUIRED", rid=rid)
            return True

        try:
            return bool(handler(session, frame, rid))
        except StorageError as exc:
            session.send_error(exc.code, exc.message, rid)
            return True
        except Exception:  # noqa: BLE001 - 单条消息异常不影响连接
            log.exception("处理消息异常: type=%s session=%s", msg_type, session.label())
            session.send_error("INTERNAL_ERROR", rid=rid)
            return True

    # ------------------------------------------------------------------ 清理
    def _cleanup(self, session: ClientSession) -> None:
        if session.cleaned:
            return
        session.cleaned = True
        try:
            self._discard_upload(session)
            if session.logged_in and session.room_id is not None:
                room_id, room_name = session.room_id, session.room_name or DEFAULT_ROOM
                try:
                    self.storage.leave_room(room_id, session.user_id)  # type: ignore[arg-type]
                except StorageError:
                    log.debug("清理时离开房间失败 room=%s", room_name)
                if not self._stop.is_set():
                    self._system_event(
                        room_id,
                        room_name,
                        f"{session.nickname} 离开了聊天室",
                        session.user_id,
                        exclude=session,
                    )
        except sqlite3.Error:
            # 服务端关闭期间数据库可能已关闭，忽略清理阶段的写入失败。
            log.debug("清理时数据库不可写: %s", session.label())
        finally:
            self.registry.remove(session)
            session.close()
            log.info("会话结束: %s", session.label())

    # ------------------------------------------------------------------ 工具
    def _discard_upload(self, session: ClientSession) -> None:
        """丢弃会话当前进行中的上传（断线、超时或错误）。"""
        upload_id = session.pending_upload_id
        session.pending_upload_id = None
        if not upload_id:
            return
        with self._upload_lock:
            self._uploads.pop(upload_id, None)

    def _expire_upload(self, session: ClientSession) -> None:
        """上传超时检查，在连接空闲分支调用。"""
        upload_id = session.pending_upload_id
        if not upload_id:
            return
        with self._upload_lock:
            pending = self._uploads.get(upload_id)
        if pending is None:
            session.pending_upload_id = None
            return
        if time.monotonic() - pending.created_at > UPLOAD_TIMEOUT_SECONDS:
            self._discard_upload(session)
            session.send_error("FILE_STATE", "上传超时，已取消")

    def _broadcast_room(
        self,
        room_id: int,
        payload: Dict[str, Any],
        exclude: Optional[ClientSession] = None,
    ) -> None:
        """向房间内所有在线会话发送一帧；失败连接直接关闭。"""
        for peer in self.registry.in_room(room_id):
            if peer is exclude or peer is None:
                continue
            if not peer.send(payload):
                peer.close()

    def _system_event(
        self,
        room_id: int,
        room_name: str,
        content: str,
        sender_id: Optional[int],
        exclude: Optional[ClientSession] = None,
    ) -> None:
        try:
            self.storage.add_message(room_id, sender_id, "system", content)
        except StorageError as exc:
            log.warning("系统消息写入失败: %s", exc)
            return
        self._broadcast_room(
            room_id,
            make_frame("system", room=room_name, content=content, ts=utc_now()),
            exclude=exclude,
        )

    def _switch_room(
        self, session: ClientSession, room_id: int, room_name: str
    ) -> None:
        if session.room_id == room_id and session.room_name == room_name:
            return
        old_id, old_name = session.room_id, session.room_name
        if old_id is not None and session.user_id is not None:
            self.storage.leave_room(old_id, session.user_id)
            self._system_event(
                old_id,
                old_name or DEFAULT_ROOM,
                f"{session.nickname} 离开了房间",
                session.user_id,
                exclude=session,
            )
        session.room_id = room_id
        session.room_name = room_name
        if session.user_id is not None:
            self.storage.join_room(room_id, session.user_id)
            self._system_event(
                room_id,
                room_name,
                f"{session.nickname} 进入了房间",
                session.user_id,
                exclude=session,
            )

    def _require_str(self, frame: Dict[str, Any], field: str) -> str:
        value = frame.get(field)
        if not isinstance(value, str) or not value.strip():
            raise StorageError(f"缺少字段 {field} 或内容为空", "INVALID_ARGUMENT")
        return value

    def _require_content(self, frame: Dict[str, Any]) -> str:
        value = self._require_str(frame, "content")
        if len(value.encode("utf-8")) > MAX_CONTENT_BYTES:
            raise StorageError("消息内容过长", "INVALID_ARGUMENT")
        return value

    # ------------------------------------------------------------------ 命令
    def _on_register(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        if session.logged_in:
            session.send_error("ALREADY_LOGGED_IN", rid=rid)
            return True
        username = self._require_str(frame, "username")
        password = self._require_str(frame, "password")
        user_id = self.storage.register_user(username, password)
        log.info("注册成功: %s (id=%s)", username, user_id)
        session.send(_ok("register_ok", rid, username=username))
        return True

    def _on_login(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        if session.logged_in:
            session.send_error("ALREADY_LOGGED_IN", rid=rid)
            return True
        username = self._require_str(frame, "username")
        password = self._require_str(frame, "password")
        info = self.storage.verify_user(username, password)
        if self.registry.find_by_username(info["username"]) is not None:
            session.send_error("ALREADY_LOGGED_IN", "该账号已在其他连接登录", rid)
            return True
        lobby = self.storage.get_room(DEFAULT_ROOM)
        if lobby is None:
            session.send_error("INTERNAL_ERROR", "默认房间缺失", rid)
            return True
        session.user_id = info["id"]
        session.username = info["username"]
        session.nickname = info["nickname"]
        session.room_id = lobby["id"]
        session.room_name = lobby["name"]
        self.storage.join_room(lobby["id"], session.user_id)
        log.info("登录成功: %s", session.label())
        session.send(
            _ok(
                "login_ok",
                rid,
                user_id=session.user_id,
                username=session.username,
                nickname=session.nickname,
                room=session.room_name,
            )
        )
        self._system_event(
            session.room_id,
            session.room_name,
            f"{session.nickname} 进入了房间",
            session.user_id,
            exclude=session,
        )
        return True

    def _on_logout(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        if session.room_id is not None and session.user_id is not None:
            room_id, room_name = session.room_id, session.room_name or DEFAULT_ROOM
            self.storage.leave_room(room_id, session.user_id)
            self._system_event(
                room_id,
                room_name,
                f"{session.nickname} 离开了房间",
                session.user_id,
                exclude=session,
            )
        log.info("退出登录: %s", session.label())
        session.user_id = None
        session.username = None
        session.nickname = None
        session.room_id = None
        session.room_name = None
        session.send(_ok("logout_ok", rid))
        return True

    def _on_nick(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        nickname = self._require_str(frame, "nickname")
        old = session.nickname or session.username
        new = self.storage.update_nickname(session.user_id, nickname)  # type: ignore[arg-type]
        session.nickname = new
        session.send(_ok("nick_ok", rid, nickname=new))
        if session.room_id is not None:
            self._system_event(
                session.room_id,
                session.room_name or DEFAULT_ROOM,
                f"{old} 改名为 {new}",
                session.user_id,
            )
        return True

    def _on_quit(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        session.send(make_frame("quit_ack", **({"rid": rid} if rid else {})))
        return False

    def _on_ping(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        session.send(_ok("pong", rid))
        return True

    def _on_room_list(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        rooms = self.storage.list_rooms()
        session.send(_ok("room_list_ok", rid, rooms=rooms))
        return True

    def _on_room_create(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        name = self._require_str(frame, "name")
        room = self.storage.create_room(name, session.user_id)  # type: ignore[arg-type]
        self._switch_room(session, room["id"], room["name"])
        session.send(_ok("room_ok", rid, room=room["name"], action="create"))
        return True

    def _on_room_join(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        name = self._require_str(frame, "name")
        room = self.storage.get_room(name)
        if room is None:
            session.send_error("ROOM_NOT_FOUND", f"房间不存在: {name}", rid)
            return True
        self._switch_room(session, room["id"], room["name"])
        session.send(_ok("room_ok", rid, room=room["name"], action="join"))
        return True

    def _on_room_leave(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        name = frame.get("name")
        if isinstance(name, str) and name.strip() and session.room_name != name.strip():
            session.send_error("NOT_IN_ROOM", f"你不在房间: {name}", rid)
            return True
        if session.room_name == DEFAULT_ROOM:
            session.send_error("NOT_IN_ROOM", "已在默认房间，无需离开", rid)
            return True
        lobby = self.storage.get_room(DEFAULT_ROOM)
        if lobby is None:
            session.send_error("INTERNAL_ERROR", "默认房间缺失", rid)
            return True
        self._switch_room(session, lobby["id"], lobby["name"])
        session.send(_ok("room_ok", rid, room=lobby["name"], action="leave"))
        return True

    def _on_room_msg(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        content = self._require_content(frame)
        if session.room_id is None:
            session.send_error("NOT_IN_ROOM", rid=rid)
            return True
        msg_id = self.storage.add_message(
            session.room_id, session.user_id, "room", content
        )
        ts = utc_now()
        self._broadcast_room(
            session.room_id,
            make_frame(
                "message",
                room=session.room_name,
                sender=session.nickname or session.username,
                content=content,
                msg_id=msg_id,
                ts=ts,
            ),
        )
        session.send(
            _ok("msg_ack", rid, msg_id=msg_id, room=session.room_name)
        )
        return True

    def _on_dm(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        to = self._require_str(frame, "to")
        content = self._require_content(frame)
        if session.username and to.casefold() == session.username.casefold():
            session.send_error("INVALID_ARGUMENT", "不能给自己发私聊", rid)
            return True
        # 私聊寻址：先按用户名精确匹配，再按昵称匹配，避免昵称与用户名混淆。
        target = self.registry.find_by_username(to) or self.registry.find_by_nickname(
            to
        )
        if target is None:
            known = self.storage.get_user_by_name(to) or self.storage.get_user_by_nickname(
                to
            )
            if known is None:
                session.send_error("TARGET_NOT_FOUND", f"用户不存在: {to}", rid)
            else:
                session.send_error("TARGET_OFFLINE", f"用户不在线: {to}", rid)
            return True
        if not target.send(
            make_frame(
                "private_message",
                **{
                    "from": session.nickname or session.username,
                    "content": content,
                    "ts": utc_now(),
                },
            )
        ):
            session.send_error("TARGET_OFFLINE", f"用户连接已断开: {to}", rid)
            return True
        session.send(
            _ok("dm_ok", rid, to=target.nickname or target.username)
        )
        return True

    def _on_history(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        raw_limit = frame.get("limit", DEFAULT_HISTORY_LIMIT)
        if isinstance(raw_limit, bool) or not isinstance(raw_limit, int):
            try:
                raw_limit = int(raw_limit)
            except (TypeError, ValueError) as exc:
                raise StorageError("limit 必须是整数", "INVALID_ARGUMENT") from exc
        if not 1 <= raw_limit <= MAX_HISTORY_LIMIT:
            raise StorageError(
                f"limit 需在 1-{MAX_HISTORY_LIMIT} 之间", "INVALID_ARGUMENT"
            )
        if session.room_id is None:
            session.send_error("NOT_IN_ROOM", rid=rid)
            return True
        messages = self.storage.recent_messages(session.room_id, raw_limit)
        session.send(
            _ok(
                "history_ok",
                rid,
                room=session.room_name,
                messages=_trim_history(messages),
            )
        )
        return True

    def _on_who(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        if session.room_id is None:
            session.send_error("NOT_IN_ROOM", rid=rid)
            return True
        users = sorted(
            (s.nickname or s.username)
            for s in self.registry.in_room(session.room_id)
            if s.username
        )
        session.send(_ok("who_ok", rid, room=session.room_name, users=users))
        return True

    def _on_users(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        """全站在线列表，跨房间返回用户名与所在房间。"""
        online = [
            {
                "username": s.username,
                "nickname": s.nickname or s.username,
                "room": s.room_name or "",
            }
            for s in self.registry.snapshot()
            if s.logged_in and s.username
        ]
        online.sort(key=lambda item: (item["room"], item["nickname"]))
        session.send(_ok("users_ok", rid, total=len(online), users=online))
        return True

    # ------------------------------------------------------------------ 文件
    def _on_file_begin(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        name = sanitize_filename(self._require_str(frame, "name"))
        size = frame.get("size")
        sha = frame.get("sha256")
        if isinstance(size, bool) or not isinstance(size, int):
            raise StorageError("size 必须是整数", "INVALID_ARGUMENT")
        if size < 0 or size > MAX_FILE_BYTES:
            raise StorageError("文件超过大小上限", "FILE_TOO_LARGE")
        if (
            not isinstance(sha, str)
            or len(sha) != 64
            or any(ch not in "0123456789abcdef" for ch in sha.lower())
        ):
            raise StorageError("sha256 必须是 64 位十六进制", "INVALID_ARGUMENT")
        if session.room_id is None:
            session.send_error("NOT_IN_ROOM", rid=rid)
            return True
        if session.pending_upload_id:
            raise StorageError("已有未完成的上传", "FILE_STATE")
        if self.storage.count_files(session.room_id) >= MAX_FILES_PER_ROOM:
            raise StorageError("房间文件数量已达上限", "FILE_STATE")

        upload_id = uuid.uuid4().hex
        pending = PendingUpload(
            upload_id=upload_id,
            session=session,
            room_id=session.room_id,
            sender_id=session.user_id,  # type: ignore[arg-type]
            sender_nick=session.nickname or session.username or "",
            name=name,
            size=size,
            sha256=sha.lower(),
        )
        with self._upload_lock:
            self._uploads[upload_id] = pending
        session.pending_upload_id = upload_id
        session.send(_ok("file_begin_ok", rid, upload_id=upload_id))
        return True

    def _on_file_chunk(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        upload_id = self._require_str(frame, "upload_id")
        seq = frame.get("seq")
        raw = frame.get("data")
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise StorageError("seq 必须是非负整数", "INVALID_ARGUMENT")
        if not isinstance(raw, str) or not raw:
            raise StorageError("缺少 data", "INVALID_ARGUMENT")
        try:
            chunk = base64.b64decode(raw, validate=True)
        except (ValueError, TypeError) as exc:
            raise StorageError("data 不是合法 base64", "INVALID_ARGUMENT") from exc
        with self._upload_lock:
            pending = self._uploads.get(upload_id)
        if pending is None or pending.session is not session:
            raise StorageError("上传会话不存在", "FILE_STATE")
        if seq != pending.expected_seq:
            raise StorageError(
                f"分块序号错误，期望 {pending.expected_seq}", "FILE_STATE"
            )
        if len(chunk) > FILE_CHUNK_BYTES:
            raise StorageError("分块超过大小上限", "FILE_TOO_LARGE")
        if len(pending.buffer) + len(chunk) > pending.size:
            raise StorageError("数据超出声明大小", "FILE_STATE")
        pending.buffer.extend(chunk)
        pending.expected_seq += 1
        session.send(_ok("file_chunk_ok", rid, seq=seq, received=len(pending.buffer)))
        return True

    def _on_file_end(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        upload_id = self._require_str(frame, "upload_id")
        with self._upload_lock:
            pending = self._uploads.get(upload_id)
        if pending is None or pending.session is not session:
            raise StorageError("上传会话不存在", "FILE_STATE")
        if len(pending.buffer) != pending.size:
            self._discard_upload(session)
            raise StorageError("文件数据不完整", "FILE_STATE")
        digest = hashlib.sha256(pending.buffer).hexdigest()
        if not hmac.compare_digest(digest, pending.sha256):
            self._discard_upload(session)
            raise StorageError("文件校验失败", "FILE_STATE")

        stored_name = f"{uuid.uuid4().hex}_{pending.name}"
        target = self.uploads_dir / stored_name
        try:
            target.write_bytes(pending.buffer)
        except OSError as exc:
            self._discard_upload(session)
            raise StorageError("文件写入失败", "INTERNAL_ERROR") from exc

        file_id = self.storage.add_file(
            pending.room_id,
            pending.sender_id,
            pending.name,
            stored_name,
            pending.size,
            pending.sha256,
        )
        self._discard_upload(session)
        session.send(
            _ok(
                "file_ok",
                rid,
                file_id=file_id,
                name=pending.name,
                size=pending.size,
                sha256=pending.sha256,
            )
        )
        if session.room_id == pending.room_id:
            self._broadcast_room(
                pending.room_id,
                make_frame(
                    "file_shared",
                    file_id=file_id,
                    name=pending.name,
                    size=pending.size,
                    sha256=pending.sha256,
                    **{"from": pending.sender_nick},
                    ts=utc_now(),
                ),
            )
        return True

    def _on_file_get(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        file_id = frame.get("file_id")
        if isinstance(file_id, bool) or not isinstance(file_id, int) or file_id <= 0:
            raise StorageError("file_id 必须是正整数", "INVALID_ARGUMENT")
        record = self.storage.get_file(file_id)
        if record is None:
            raise StorageError(f"文件不存在: {file_id}", "FILE_NOT_FOUND")
        if not self.storage.is_member(record["room_id"], session.user_id):
            raise StorageError("仅房间成员可下载", "NOT_ROOM_MEMBER")
        path = self.uploads_dir / record["stored_name"]
        if not path.is_file():
            raise StorageError("文件数据已丢失", "FILE_NOT_FOUND")

        session.send(
            _ok(
                "file_download_begin",
                rid,
                file_id=file_id,
                name=record["name"],
                size=record["size"],
                sha256=record["sha256"],
            )
        )
        with path.open("rb") as handle:
            seq = 0
            while True:
                chunk = handle.read(FILE_CHUNK_BYTES)
                if not chunk:
                    break
                session.send(
                    make_frame(
                        "file_chunk",
                        file_id=file_id,
                        seq=seq,
                        data=base64.b64encode(chunk).decode("ascii"),
                    )
                )
                seq += 1
        session.send(_ok("file_download_end", rid, file_id=file_id))
        return True

    def _on_file_list(
        self, session: ClientSession, frame: Dict[str, Any], rid: Optional[str]
    ) -> bool:
        room_arg = frame.get("room")
        if room_arg is not None and not isinstance(room_arg, str):
            raise StorageError("room 必须是字符串", "INVALID_ARGUMENT")
        if isinstance(room_arg, str) and room_arg.strip():
            room = self.storage.get_room(room_arg)
            if room is None:
                raise StorageError(f"房间不存在: {room_arg}", "ROOM_NOT_FOUND")
            if not self.storage.is_member(room["id"], session.user_id):
                raise StorageError("仅房间成员可查看", "NOT_ROOM_MEMBER")
            room_id, room_name = room["id"], room["name"]
        else:
            if session.room_id is None:
                session.send_error("NOT_IN_ROOM", rid=rid)
                return True
            room_id, room_name = session.room_id, session.room_name
        files = self.storage.list_files(room_id, 50)
        payload = [
            {
                "file_id": item["id"],
                "name": item["name"],
                "size": item["size"],
                "sha256": item["sha256"],
                "sender": item["sender"],
                "ts": item["created_at"],
            }
            for item in files
        ]
        session.send(_ok("file_list_ok", rid, room=room_name, files=payload))
        return True


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="多房间聊天室服务端")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址，默认 127.0.0.1")
    parser.add_argument("--port", type=int, default=9000, help="监听端口，默认 9000")
    parser.add_argument("--db", default="chatroom.db", help="SQLite 数据库路径")
    parser.add_argument(
        "--max-frame",
        type=int,
        default=MAX_FRAME_BYTES,
        help=f"单帧字节上限，默认 {MAX_FRAME_BYTES}",
    )
    parser.add_argument(
        "--upload-dir", default="data/uploads", help="文件上传目录，默认 data/uploads"
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    configure_stdio()
    args = build_parser().parse_args(argv)
    if not 0 <= args.port <= 65535:
        print(f"端口非法: {args.port}", file=sys.stderr)
        return 2
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        stream=sys.stdout,
    )
    try:
        server = ChatServer(
            args.host, args.port, args.db, args.max_frame, args.upload_dir
        )
    except OSError as exc:
        print(f"启动失败（端口可能被占用）: {exc}", file=sys.stderr)
        return 1
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n收到中断信号，正在关闭服务端...", flush=True)
    except OSError as exc:
        print(f"服务端运行失败（端口可能被占用）: {exc}", file=sys.stderr)
        return 1
    finally:
        server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
