"""SQLite 持久化层。

职责：用户、房间、成员关系与房间消息的读写，以及密码哈希。
并发：进程内单连接 + RLock 串行化；SQLite 开启 WAL。
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from protocol import MAX_CONTENT_BYTES, MAX_HISTORY_LIMIT

__all__ = [
    "Storage",
    "StorageError",
    "UserExists",
    "InvalidCredentials",
    "RoomExists",
    "RoomNotFound",
    "PBKDF2_ITERATIONS",
    "hash_password",
    "utc_now",
]

PBKDF2_ITERATIONS = 200_000
SALT_BYTES = 16
HASH_NAME = "sha256"
USERNAME_MAX_LEN = 20
ROOM_NAME_MAX_LEN = 20
PASSWORD_MIN_LEN = 4
PASSWORD_MAX_LEN = 128

DEFAULT_SCHEMA = Path(__file__).resolve().parent / "schema.sql"


class StorageError(Exception):
    """存储层错误，携带对外错误码。"""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class UserExists(StorageError):
    def __init__(self, username: str) -> None:
        super().__init__(f"用户名已被占用: {username}", "USERNAME_TAKEN")
        self.username = username


class InvalidCredentials(StorageError):
    def __init__(self) -> None:
        super().__init__("用户名或密码错误", "BAD_CREDENTIALS")


class RoomExists(StorageError):
    def __init__(self, name: str) -> None:
        super().__init__(f"房间已存在: {name}", "ROOM_EXISTS")
        self.name = name


class RoomNotFound(StorageError):
    def __init__(self, name: str) -> None:
        super().__init__(f"房间不存在: {name}", "ROOM_NOT_FOUND")
        self.name = name


class NicknameTaken(StorageError):
    def __init__(self, nickname: str) -> None:
        super().__init__(f"昵称已被占用: {nickname}", "NICKNAME_TAKEN")
        self.nickname = nickname


def utc_now() -> str:
    """返回可排序的 UTC ISO-8601 时间戳。"""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hash_password(
    password: str,
    salt: Optional[bytes] = None,
    iterations: int = PBKDF2_ITERATIONS,
) -> tuple[bytes, bytes, int]:
    """返回 (哈希, 盐, 迭代次数)。盐为空时随机生成。"""
    if salt is None:
        salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        HASH_NAME, password.encode("utf-8"), salt, iterations
    )
    return digest, salt, iterations


def _validate_username(username: Any) -> str:
    return _validate_name(username, "用户名", USERNAME_MAX_LEN)


def _validate_nickname(nickname: Any) -> str:
    return _validate_name(nickname, "昵称", USERNAME_MAX_LEN)


def _user_row(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": int(row["id"]),
        "username": str(row["username"]),
        "nickname": str(row["nickname"]),
    }


def _file_row(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": int(row["id"]),
        "room_id": int(row["room_id"]),
        "name": str(row["name"]),
        "stored_name": str(row["stored_name"]),
        "size": int(row["size"]),
        "sha256": str(row["sha256"]),
        "created_at": str(row["created_at"]),
        "sender": str(row["sender"]),
    }


def _validate_name(value: Any, field: str, max_len: int) -> str:
    if not isinstance(value, str):
        raise StorageError(f"{field}必须是字符串", "INVALID_ARGUMENT")
    clean = value.strip()
    if not 1 <= len(clean) <= max_len:
        raise StorageError(
            f"{field}长度需在 1-{max_len} 个字符之间", "INVALID_ARGUMENT"
        )
    if any(ch.isspace() for ch in clean):
        raise StorageError(f"{field}不能包含空白字符", "INVALID_ARGUMENT")
    if any(ch in clean for ch in "/\\\x00"):
        raise StorageError(f"{field}不能包含斜杠或空字符", "INVALID_ARGUMENT")
    return clean


def _validate_room_name(name: Any) -> str:
    if not isinstance(name, str):
        raise StorageError("房间名必须是字符串", "INVALID_ARGUMENT")
    value = name.strip()
    if not 1 <= len(value) <= ROOM_NAME_MAX_LEN:
        raise StorageError(
            f"房间名长度需在 1-{ROOM_NAME_MAX_LEN} 个字符之间", "INVALID_ARGUMENT"
        )
    if any(ch.isspace() for ch in value):
        raise StorageError("房间名不能包含空白字符", "INVALID_ARGUMENT")
    if any(ch in value for ch in "/\\\x00"):
        raise StorageError("房间名不能包含斜杠或空字符", "INVALID_ARGUMENT")
    return value


def _validate_password(password: Any) -> str:
    if not isinstance(password, str):
        raise StorageError("密码必须是字符串", "INVALID_ARGUMENT")
    if not PASSWORD_MIN_LEN <= len(password) <= PASSWORD_MAX_LEN:
        raise StorageError(
            f"密码长度需在 {PASSWORD_MIN_LEN}-{PASSWORD_MAX_LEN} 个字符之间",
            "INVALID_ARGUMENT",
        )
    if any(ch in password for ch in "\r\n\x00"):
        raise StorageError("密码不能包含换行或空字符", "INVALID_ARGUMENT")
    return password


class Storage:
    """聊天室数据访问对象。所有公开方法线程安全。"""

    def __init__(
        self, db_path: str | os.PathLike[str] = "chatroom.db", schema_path: Optional[str] = None
    ) -> None:
        self.db_path = str(db_path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._apply_schema(Path(schema_path) if schema_path else DEFAULT_SCHEMA)
        self._migrate()

    # ------------------------------------------------------------------ 初始化
    def _apply_schema(self, schema_path: Path) -> None:
        ddl = schema_path.read_text(encoding="utf-8")
        with self._lock, self._conn:
            self._conn.executescript(ddl)

    def _migrate(self) -> None:
        """幂等迁移：补齐 nickname 列、回填旧数据并建立唯一索引。"""
        with self._lock, self._conn:
            columns = {
                row["name"]
                for row in self._conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "nickname" not in columns:
                self._conn.execute(
                    "ALTER TABLE users ADD COLUMN nickname TEXT NOT NULL DEFAULT ''"
                )
            self._conn.execute(
                "UPDATE users SET nickname = username"
                " WHERE nickname = '' OR nickname IS NULL"
            )
            self._conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS ux_users_nickname"
                " ON users(nickname COLLATE NOCASE)"
            )
            self._conn.execute(
                "INSERT INTO schema_meta(key, value) VALUES ('version', '2')"
                " ON CONFLICT(key) DO UPDATE SET value = excluded.value"
            )

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ------------------------------------------------------------------ 用户
    def register_user(self, username: str, password: str) -> int:
        name = _validate_username(username)
        pwd = _validate_password(password)
        digest, salt, iterations = hash_password(pwd)
        with self._lock, self._conn:
            try:
                cur = self._conn.execute(
                    "INSERT INTO users(username, nickname, password_hash, salt, iterations, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (name, name, digest, salt, iterations, utc_now()),
                )
            except sqlite3.IntegrityError as exc:
                raise UserExists(name) from exc
            return int(cur.lastrowid)

    def verify_user(self, username: str, password: str) -> Dict[str, Any]:
        """校验用户名与密码，成功时更新 last_login_at 并返回用户信息。

        登录路径不校验用户名/密码的格式细节，任何失败都统一抛
        InvalidCredentials，避免通过错误码区分“用户不存在”和“密码错误”。
        过长的密码直接拒绝，避免无意义的哈希开销。
        """
        if not isinstance(username, str) or not isinstance(password, str):
            raise InvalidCredentials()
        name = username.strip()
        if not name or len(password) > PASSWORD_MAX_LEN:
            raise InvalidCredentials()
        with self._lock:
            row = self._conn.execute(
                "SELECT id, username, nickname, password_hash, salt, iterations"
                " FROM users WHERE username = ?",
                (name,),
            ).fetchone()
            if row is None:
                raise InvalidCredentials()
            digest = hashlib.pbkdf2_hmac(
                HASH_NAME, password.encode("utf-8"), row["salt"], row["iterations"]
            )
            if not hmac.compare_digest(digest, row["password_hash"]):
                raise InvalidCredentials()
            with self._conn:
                self._conn.execute(
                    "UPDATE users SET last_login_at = ? WHERE id = ?",
                    (utc_now(), row["id"]),
                )
            return {
                "id": int(row["id"]),
                "username": str(row["username"]),
                "nickname": str(row["nickname"]),
            }

    def get_user_by_name(self, username: str) -> Optional[Dict[str, Any]]:
        name = _validate_username(username)
        with self._lock:
            row = self._conn.execute(
                "SELECT id, username, nickname FROM users WHERE username = ?", (name,)
            ).fetchone()
        if row is None:
            return None
        return _user_row(row)

    def get_user_by_nickname(self, nickname: str) -> Optional[Dict[str, Any]]:
        clean = _validate_nickname(nickname)
        with self._lock:
            row = self._conn.execute(
                "SELECT id, username, nickname FROM users WHERE nickname = ?",
                (clean,),
            ).fetchone()
        if row is None:
            return None
        return _user_row(row)

    def update_nickname(self, user_id: int, nickname: str) -> str:
        """修改昵称；重复时抛 NicknameTaken。"""
        clean = _validate_nickname(nickname)
        with self._lock, self._conn:
            try:
                self._conn.execute(
                    "UPDATE users SET nickname = ? WHERE id = ?", (clean, user_id)
                )
            except sqlite3.IntegrityError as exc:
                raise NicknameTaken(clean) from exc
        return clean

    def user_count(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])

    # ------------------------------------------------------------------ 房间
    def get_room(self, name: str) -> Optional[Dict[str, Any]]:
        clean = _validate_room_name(name)
        with self._lock:
            row = self._conn.execute(
                "SELECT id, name, owner_id, created_at FROM rooms WHERE name = ?",
                (clean,),
            ).fetchone()
        if row is None:
            return None
        return {
            "id": int(row["id"]),
            "name": str(row["name"]),
            "owner_id": row["owner_id"],
            "created_at": str(row["created_at"]),
        }

    def create_room(self, name: str, owner_id: int) -> Dict[str, Any]:
        clean = _validate_room_name(name)
        with self._lock, self._conn:
            try:
                cur = self._conn.execute(
                    "INSERT INTO rooms(name, owner_id, created_at) VALUES (?, ?, ?)",
                    (clean, owner_id, utc_now()),
                )
            except sqlite3.IntegrityError as exc:
                raise RoomExists(clean) from exc
            self._conn.execute(
                "INSERT OR IGNORE INTO room_members(room_id, user_id, joined_at)"
                " VALUES (?, ?, ?)",
                (int(cur.lastrowid), owner_id, utc_now()),
            )
            return {
                "id": int(cur.lastrowid),
                "name": clean,
                "owner_id": owner_id,
                "created_at": utc_now(),
            }

    def list_rooms(self) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT r.name AS name, COUNT(m.user_id) AS members"
                " FROM rooms r LEFT JOIN room_members m ON m.room_id = r.id"
                " GROUP BY r.id ORDER BY r.id"
            ).fetchall()
        return [{"name": str(r["name"]), "members": int(r["members"])} for r in rows]

    def join_room(self, room_id: int, user_id: int) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO room_members(room_id, user_id, joined_at)"
                " VALUES (?, ?, ?)",
                (room_id, user_id, utc_now()),
            )

    def leave_room(self, room_id: int, user_id: int) -> bool:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "DELETE FROM room_members WHERE room_id = ? AND user_id = ?",
                (room_id, user_id),
            )
        return cur.rowcount > 0

    def is_member(self, room_id: int, user_id: int) -> bool:
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM room_members WHERE room_id = ? AND user_id = ?",
                (room_id, user_id),
            ).fetchone()
        return row is not None

    def clear_memberships(self) -> int:
        """清空成员关系；房间成员只代表当前在线状态，启动时调用。"""
        with self._lock, self._conn:
            cur = self._conn.execute("DELETE FROM room_members")
        return cur.rowcount

    def room_members(self, room_id: int) -> List[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT u.username AS username FROM room_members m"
                " JOIN users u ON u.id = m.user_id WHERE m.room_id = ?"
                " ORDER BY m.joined_at, u.id",
                (room_id,),
            ).fetchall()
        return [str(r["username"]) for r in rows]

    # ------------------------------------------------------------------ 消息
    def add_message(
        self, room_id: int, sender_id: Optional[int], kind: str, content: str
    ) -> int:
        if kind not in ("room", "system"):
            raise StorageError(f"非法消息类型: {kind}", "INVALID_ARGUMENT")
        if not isinstance(content, str) or not content:
            raise StorageError("消息内容不能为空", "INVALID_ARGUMENT")
        if len(content.encode("utf-8")) > MAX_CONTENT_BYTES:
            raise StorageError("消息内容过长", "INVALID_ARGUMENT")
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO messages(room_id, sender_id, kind, content, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (room_id, sender_id, kind, content, utc_now()),
            )
            return int(cur.lastrowid)

    def recent_messages(self, room_id: int, limit: int = 20) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(int(limit), MAX_HISTORY_LIMIT))
        with self._lock:
            rows = self._conn.execute(
                "SELECT m.id AS id, m.kind AS kind, m.content AS content,"
                " m.created_at AS created_at,"
                " COALESCE(NULLIF(u.nickname, ''), u.username, 'system') AS sender"
                " FROM messages m LEFT JOIN users u ON u.id = m.sender_id"
                " WHERE m.room_id = ? ORDER BY m.id DESC LIMIT ?",
                (room_id, safe_limit),
            ).fetchall()
        # 查询是倒序，返回前恢复为时间正序。
        return [
            {
                "id": int(r["id"]),
                "sender": str(r["sender"]),
                "content": str(r["content"]),
                "ts": str(r["created_at"]),
                "kind": str(r["kind"]),
            }
            for r in reversed(rows)
        ]

    def message_count(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0])

    # ------------------------------------------------------------------ 文件
    def add_file(
        self,
        room_id: int,
        sender_id: int,
        original_name: str,
        stored_name: str,
        size: int,
        sha256: str,
    ) -> int:
        with self._lock, self._conn:
            cur = self._conn.execute(
                "INSERT INTO files(room_id, sender_id, original_name, stored_name,"
                " size, sha256, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (room_id, sender_id, original_name, stored_name, size, sha256, utc_now()),
            )
            return int(cur.lastrowid)

    def get_file(self, file_id: int) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT f.id AS id, f.room_id AS room_id, f.original_name AS name,"
                " f.stored_name AS stored_name, f.size AS size, f.sha256 AS sha256,"
                " f.created_at AS created_at,"
                " COALESCE(NULLIF(u.nickname, ''), u.username, 'system') AS sender"
                " FROM files f LEFT JOIN users u ON u.id = f.sender_id WHERE f.id = ?",
                (file_id,),
            ).fetchone()
        return _file_row(row) if row is not None else None

    def list_files(self, room_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 100))
        with self._lock:
            rows = self._conn.execute(
                "SELECT f.id AS id, f.room_id AS room_id, f.original_name AS name,"
                " f.stored_name AS stored_name, f.size AS size, f.sha256 AS sha256,"
                " f.created_at AS created_at,"
                " COALESCE(NULLIF(u.nickname, ''), u.username, 'system') AS sender"
                " FROM files f LEFT JOIN users u ON u.id = f.sender_id"
                " WHERE f.room_id = ? ORDER BY f.id DESC LIMIT ?",
                (room_id, safe_limit),
            ).fetchall()
        return [_file_row(row) for row in rows]

    def count_files(self, room_id: int) -> int:
        with self._lock:
            return int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM files WHERE room_id = ?", (room_id,)
                ).fetchone()[0]
            )
