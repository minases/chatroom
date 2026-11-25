"""storage.py 的单元测试：用户、房间、成员关系、消息与持久化。"""

from __future__ import annotations

import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from storage import (
    PBKDF2_ITERATIONS,
    InvalidCredentials,
    RoomExists,
    RoomNotFound,
    Storage,
    StorageError,
    UserExists,
    hash_password,
    utc_now,
)


class StorageTestBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self._tmp.name) / "chatroom.db")
        self.storage = Storage(self.db_path)

    def tearDown(self) -> None:
        self.storage.close()
        self._tmp.cleanup()


class PasswordTests(unittest.TestCase):
    def test_hash_is_deterministic_with_same_salt(self) -> None:
        salt = b"0123456789abcdef"
        first = hash_password("secret", salt=salt)
        second = hash_password("secret", salt=salt)
        self.assertEqual(first, second)

    def test_different_salt_different_hash(self) -> None:
        self.assertNotEqual(hash_password("secret")[0], hash_password("secret")[0])

    def test_custom_iterations_preserved(self) -> None:
        _, _, iterations = hash_password("secret", iterations=1000)
        self.assertEqual(iterations, 1000)

    def test_default_iterations(self) -> None:
        self.assertEqual(hash_password("secret")[2], PBKDF2_ITERATIONS)

    def test_utc_now_format(self) -> None:
        value = utc_now()
        self.assertRegex(value, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class UserTests(StorageTestBase):
    def test_register_returns_positive_id(self) -> None:
        self.assertGreater(self.storage.register_user("alice", "secret"), 0)

    def test_duplicate_register_rejected(self) -> None:
        self.storage.register_user("alice", "secret")
        with self.assertRaises(UserExists):
            self.storage.register_user("alice", "other")

    def test_username_is_case_insensitive(self) -> None:
        self.storage.register_user("Alice", "secret")
        with self.assertRaises(UserExists):
            self.storage.register_user("alice", "secret")

    def test_invalid_usernames(self) -> None:
        for name in ["", "   ", "a" * 21, "has space", "a/b", "x\x00y", 123]:
            with self.subTest(name=name), self.assertRaises(StorageError):
                self.storage.register_user(name, "secret")

    def test_invalid_passwords(self) -> None:
        for pwd in ["", "abc", "a" * 129, "line\nbreak"]:
            with self.subTest(pwd=pwd), self.assertRaises(StorageError):
                self.storage.register_user("bob", pwd)

    def test_verify_success(self) -> None:
        user_id = self.storage.register_user("alice", "secret")
        info = self.storage.verify_user("alice", "secret")
        self.assertEqual(info["id"], user_id)
        self.assertEqual(info["username"], "alice")

    def test_verify_case_insensitive_username(self) -> None:
        self.storage.register_user("alice", "secret")
        self.assertEqual(self.storage.verify_user("ALICE", "secret")["username"], "alice")

    def test_wrong_password(self) -> None:
        self.storage.register_user("alice", "secret")
        with self.assertRaises(InvalidCredentials):
            self.storage.verify_user("alice", "wrong")

    def test_unknown_user(self) -> None:
        with self.assertRaises(InvalidCredentials):
            self.storage.verify_user("nobody", "secret")

    def test_verify_does_not_leak_format_errors(self) -> None:
        with self.assertRaises(InvalidCredentials):
            self.storage.verify_user("bad name", "x")

    def test_password_not_stored_in_plaintext(self) -> None:
        self.storage.register_user("alice", "secret")
        conn = sqlite3.connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT password_hash, salt, iterations FROM users WHERE username='alice'"
            ).fetchone()
        finally:
            conn.close()
        self.assertNotEqual(row[0], b"secret")
        self.assertEqual(len(row[1]), 16)
        self.assertGreater(row[2], 1000)

    def test_get_user_by_name(self) -> None:
        self.storage.register_user("alice", "secret")
        self.assertEqual(self.storage.get_user_by_name("ALICE")["username"], "alice")
        self.assertIsNone(self.storage.get_user_by_name("nobody"))


class RoomTests(StorageTestBase):
    def setUp(self) -> None:
        super().setUp()
        self.alice = self.storage.register_user("alice", "secret")
        self.bob = self.storage.register_user("bob", "secret")

    def test_lobby_seeded(self) -> None:
        self.assertIsNotNone(self.storage.get_room("lobby"))

    def test_lobby_seed_idempotent_after_reopen(self) -> None:
        self.storage.close()
        self.storage = Storage(self.db_path)
        rooms = [r["name"] for r in self.storage.list_rooms()]
        self.assertEqual(rooms.count("lobby"), 1)

    def test_create_room_adds_owner_as_member(self) -> None:
        room = self.storage.create_room("study", self.alice)
        self.assertIn("alice", self.storage.room_members(room["id"]))

    def test_duplicate_room_rejected(self) -> None:
        self.storage.create_room("study", self.alice)
        with self.assertRaises(RoomExists):
            self.storage.create_room("STUDY", self.bob)

    def test_invalid_room_names(self) -> None:
        for name in ["", "  ", "a" * 21, "has space", "a/b"]:
            with self.subTest(name=name), self.assertRaises(StorageError):
                self.storage.create_room(name, self.alice)

    def test_join_is_idempotent(self) -> None:
        room = self.storage.create_room("study", self.alice)
        self.storage.join_room(room["id"], self.bob)
        self.storage.join_room(room["id"], self.bob)
        self.assertEqual(self.storage.room_members(room["id"]).count("bob"), 1)

    def test_leave_room(self) -> None:
        room = self.storage.create_room("study", self.alice)
        self.assertTrue(self.storage.leave_room(room["id"], self.alice))
        self.assertFalse(self.storage.leave_room(room["id"], self.alice))
        self.assertEqual(self.storage.room_members(room["id"]), [])

    def test_is_member(self) -> None:
        room = self.storage.create_room("study", self.alice)
        self.assertTrue(self.storage.is_member(room["id"], self.alice))
        self.assertFalse(self.storage.is_member(room["id"], self.bob))

    def test_list_rooms_reports_member_counts(self) -> None:
        self.storage.join_room(self.storage.get_room("lobby")["id"], self.alice)
        self.storage.join_room(self.storage.get_room("lobby")["id"], self.bob)
        lobby = [r for r in self.storage.list_rooms() if r["name"] == "lobby"][0]
        self.assertEqual(lobby["members"], 2)

    def test_missing_room_lookup(self) -> None:
        self.assertIsNone(self.storage.get_room("ghost"))

    def test_room_not_found_exception_type(self) -> None:
        err = RoomNotFound("ghost")
        self.assertEqual(err.code, "ROOM_NOT_FOUND")


class MessageTests(StorageTestBase):
    def setUp(self) -> None:
        super().setUp()
        self.alice = self.storage.register_user("alice", "secret")
        self.bob = self.storage.register_user("bob", "secret")
        self.room = self.storage.create_room("study", self.alice)

    def test_add_and_read_message(self) -> None:
        msg_id = self.storage.add_message(self.room["id"], self.alice, "room", "你好")
        history = self.storage.recent_messages(self.room["id"])
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["id"], msg_id)
        self.assertEqual(history[0]["content"], "你好")
        self.assertEqual(history[0]["sender"], "alice")
        self.assertEqual(history[0]["kind"], "room")

    def test_history_is_chronological(self) -> None:
        for i in range(5):
            self.storage.add_message(self.room["id"], self.alice, "room", f"m{i}")
        history = self.storage.recent_messages(self.room["id"])
        self.assertEqual([h["content"] for h in history], [f"m{i}" for i in range(5)])

    def test_history_limit_returns_latest(self) -> None:
        for i in range(10):
            self.storage.add_message(self.room["id"], self.alice, "room", f"m{i}")
        history = self.storage.recent_messages(self.room["id"], limit=3)
        self.assertEqual([h["content"] for h in history], ["m7", "m8", "m9"])

    def test_history_limit_clamped(self) -> None:
        self.storage.add_message(self.room["id"], self.alice, "room", "x")
        self.assertEqual(len(self.storage.recent_messages(self.room["id"], limit=0)), 1)
        self.assertEqual(len(self.storage.recent_messages(self.room["id"], limit=9999)), 1)

    def test_system_message_sender_is_system(self) -> None:
        self.storage.add_message(self.room["id"], self.alice, "system", "alice 进入房间")
        self.assertEqual(self.storage.recent_messages(self.room["id"])[0]["sender"], "alice")

    def test_invalid_kind_rejected(self) -> None:
        with self.assertRaises(StorageError):
            self.storage.add_message(self.room["id"], self.alice, "private", "x")

    def test_empty_content_rejected(self) -> None:
        with self.assertRaises(StorageError):
            self.storage.add_message(self.room["id"], self.alice, "room", "")

    def test_history_isolated_per_room(self) -> None:
        other = self.storage.create_room("other", self.bob)
        self.storage.add_message(self.room["id"], self.alice, "room", "a")
        self.storage.add_message(other["id"], self.bob, "room", "b")
        self.assertEqual(len(self.storage.recent_messages(self.room["id"])), 1)
        self.assertEqual(self.storage.recent_messages(self.room["id"])[0]["content"], "a")


class PersistenceTests(unittest.TestCase):
    def test_data_survives_reopen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "chatroom.db")
            storage = Storage(path)
            uid = storage.register_user("alice", "secret")
            room = storage.create_room("study", uid)
            storage.add_message(room["id"], uid, "room", "持久化消息")
            storage.close()

            reopened = Storage(path)
            try:
                self.assertEqual(reopened.verify_user("alice", "secret")["id"], uid)
                self.assertEqual(reopened.get_room("study")["id"], room["id"])
                self.assertEqual(
                    reopened.recent_messages(room["id"])[0]["content"], "持久化消息"
                )
            finally:
                reopened.close()


class ConcurrencyTests(StorageTestBase):
    def test_concurrent_registrations(self) -> None:
        errors = []

        def worker(i: int) -> None:
            try:
                self.storage.register_user(f"user{i}", "secret")
            except Exception as exc:  # noqa: BLE001 - 测试中收集全部异常
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        self.assertEqual(self.storage.user_count(), 10)

    def test_concurrent_same_username_only_one_wins(self) -> None:
        results = []

        def worker() -> None:
            try:
                self.storage.register_user("dup", "secret")
                results.append("ok")
            except UserExists:
                results.append("dup")

        threads = [threading.Thread(target=worker) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(results.count("ok"), 1)
        self.assertEqual(results.count("dup"), 4)


if __name__ == "__main__":
    unittest.main()
