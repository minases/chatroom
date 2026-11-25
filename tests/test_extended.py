"""拓展功能集成测试：全站列表、限流、昵称与文件传输。"""

from __future__ import annotations

import base64
import hashlib
import unittest

from protocol import FILE_CHUNK_BYTES, MAX_FILE_BYTES
from tests.test_integration import ServerTestBase, Wire


def upload_file(
    wire: Wire, name: str, data: bytes, consume_shared: bool = True
) -> dict:
    """用协议分块上传一个文件，返回 file_ok 帧。"""
    sha = hashlib.sha256(data).hexdigest()
    wire.send(type="file_begin", name=name, size=len(data), sha256=sha, rid="fb")
    begin = wire.expect("file_begin_ok")
    upload_id = begin["upload_id"]
    seq = 0
    for offset in range(0, len(data), FILE_CHUNK_BYTES):
        chunk = data[offset : offset + FILE_CHUNK_BYTES]
        wire.send(
            type="file_chunk",
            upload_id=upload_id,
            seq=seq,
            data=base64.b64encode(chunk).decode("ascii"),
            rid=f"fc{seq}",
        )
        wire.expect("file_chunk_ok")
        seq += 1
    wire.send(type="file_end", upload_id=upload_id, rid="fe")
    result = wire.expect("file_ok")
    if consume_shared:
        wire.expect("file_shared")
    return result


def download_file(wire: Wire, file_id: int) -> tuple[dict, bytes]:
    """请求下载并收齐分块，返回 (begin 帧, 文件字节)。"""
    wire.send(type="file_get", file_id=file_id, rid="fd")
    begin = wire.expect("file_download_begin")
    buffer = bytearray()
    while True:
        frame = wire.recv()
        if frame["type"] == "file_chunk":
            buffer.extend(base64.b64decode(frame["data"], validate=True))
        elif frame["type"] == "file_download_end":
            break
        else:
            raise AssertionError(f"下载收到意外帧: {frame}")
    return begin, bytes(buffer)


class UsersTests(ServerTestBase):
    def test_users_lists_all_online_across_rooms(self) -> None:
        alice_name = self.unique("alice")
        bob_name = self.unique("bob")
        alice = self.login(alice_name)
        bob = self.login(bob_name)
        alice.expect("system")  # bob 进入 lobby

        room = self.unique("room")
        bob.send(type="room_create", name=room, rid="c1")
        bob.expect("room_ok")
        alice.expect("system")  # bob 离开 lobby

        alice.send(type="users", rid="u1")
        users = alice.expect("users_ok")
        by_name = {u["username"]: u["room"] for u in users["users"]}
        self.assertEqual(by_name.get(alice_name), "lobby")
        self.assertEqual(by_name.get(bob_name), room)
        self.assertEqual(users["total"], 2)

    def test_who_remains_room_scoped(self) -> None:
        alice_name = self.unique("alice")
        bob_name = self.unique("bob")
        alice = self.login(alice_name)
        bob = self.login(bob_name)
        alice.expect("system")
        room = self.unique("room")
        bob.send(type="room_create", name=room, rid="c1")
        bob.expect("room_ok")
        alice.expect("system")  # bob 离开 lobby
        alice.send(type="who", rid="w1")
        who = alice.expect("who_ok")
        self.assertEqual(who["users"], [alice_name])

    def test_users_requires_login(self) -> None:
        wire = self.wire()
        wire.send(type="users", rid="u1")
        err = wire.expect("error")
        self.assertEqual(err["code"], "AUTH_REQUIRED")


class RapidMessageTests(ServerTestBase):
    def test_fifty_consecutive_messages(self) -> None:
        alice_name = self.unique("alice")
        bob_name = self.unique("bob")
        alice = self.login(alice_name)
        bob = self.login(bob_name)
        alice.expect("system")

        for i in range(50):
            alice.send(type="room_msg", content=f"连发{i}", rid=f"m{i}")
            message = alice.expect("message")
            self.assertEqual(message["content"], f"连发{i}")
            alice.expect("msg_ack")

        received = [bob.expect("message")["content"] for _ in range(50)]
        self.assertEqual(received, [f"连发{i}" for i in range(50)])


class NicknameTests(ServerTestBase):
    def test_default_nickname_equals_username(self) -> None:
        name = self.unique("alice")
        wire = self.wire()
        wire.send(type="register", username=name, password="pass1234")
        wire.expect("register_ok")
        wire.send(type="login", username=name, password="pass1234")
        self.assertEqual(wire.expect("login_ok")["nickname"], name)

    def test_change_nickname_updates_broadcast_sender(self) -> None:
        alice = self.login(self.unique("alice"))
        bob_name = self.unique("bob")
        bob = self.login(bob_name)
        alice.expect("system")

        alice.send(type="nick", nickname="甲", rid="n1")
        self.assertEqual(alice.expect("nick_ok")["nickname"], "甲")
        self.assertIn("改名为 甲", alice.expect("system")["content"])
        self.assertIn("改名为 甲", bob.expect("system")["content"])

        alice.send(type="room_msg", content="我是甲", rid="m1")
        self.assertEqual(bob.expect("message")["sender"], "甲")

    def test_duplicate_nickname_rejected(self) -> None:
        alice = self.login(self.unique("alice"))
        bob = self.login(self.unique("bob"))
        alice.expect("system")

        bob.send(type="nick", nickname="撞名", rid="n1")
        bob.expect("nick_ok")
        bob.expect("system")
        alice.expect("system")

        alice.send(type="nick", nickname="撞名", rid="n2")
        self.assertEqual(alice.expect("error")["code"], "NICKNAME_TAKEN")

    def test_nickname_conflict_is_case_insensitive(self) -> None:
        alice = self.login(self.unique("alice"))
        bob = self.login(self.unique("bob"))
        alice.expect("system")

        bob.send(type="nick", nickname="NickX", rid="n1")
        bob.expect("nick_ok")
        bob.expect("system")
        alice.expect("system")

        alice.send(type="nick", nickname="nickx", rid="n2")
        self.assertEqual(alice.expect("error")["code"], "NICKNAME_TAKEN")

    def test_private_message_by_nickname(self) -> None:
        alice_name = self.unique("alice")
        bob_name = self.unique("bob")
        alice = self.login(alice_name)
        bob = self.login(bob_name)
        alice.expect("system")

        alice.send(type="nick", nickname="阿甲", rid="n1")
        alice.expect("nick_ok")
        alice.expect("system")
        bob.expect("system")

        bob.send(type="dm", to="阿甲", content="按昵称私聊", rid="d1")
        self.assertEqual(alice.expect("private_message")["content"], "按昵称私聊")
        self.assertEqual(bob.expect("dm_ok")["to"], "阿甲")

    def test_who_and_users_show_nickname(self) -> None:
        alice = self.login(self.unique("alice"))
        bob = self.login(self.unique("bob"))
        alice.expect("system")

        alice.send(type="nick", nickname="阿甲", rid="n1")
        alice.expect("nick_ok")
        alice.expect("system")
        bob.expect("system")

        alice.send(type="who", rid="w1")
        self.assertIn("阿甲", alice.expect("who_ok")["users"])

        alice.send(type="users", rid="u1")
        users = alice.expect("users_ok")
        self.assertIn("阿甲", {u["nickname"] for u in users["users"]})


class FileTransferTests(ServerTestBase):
    def _login_pair(self) -> tuple[Wire, Wire]:
        alice = self.login(self.unique("alice"))
        bob = self.login(self.unique("bob"))
        alice.expect("system")
        return alice, bob

    def test_small_file_roundtrip(self) -> None:
        alice, bob = self._login_pair()
        data = "文件传输测试".encode("utf-8") * 50
        result = upload_file(alice, "note.txt", data)
        self.assertEqual(result["size"], len(data))
        shared = bob.expect("file_shared")
        self.assertEqual(shared["file_id"], result["file_id"])
        self.assertEqual(shared["name"], "note.txt")

        begin, downloaded = download_file(bob, result["file_id"])
        self.assertEqual(downloaded, data)
        self.assertEqual(begin["sha256"], result["sha256"])
        self.assertEqual(hashlib.sha256(downloaded).hexdigest(), result["sha256"])

    def test_chinese_filename_preserved(self) -> None:
        alice, bob = self._login_pair()
        result = upload_file(alice, "中文 报告.txt", b"abc")
        self.assertEqual(result["name"], "中文 报告.txt")
        bob.expect("file_shared")

    def test_empty_file_roundtrip(self) -> None:
        alice, bob = self._login_pair()
        result = upload_file(alice, "empty.bin", b"")
        self.assertEqual(result["size"], 0)
        bob.expect("file_shared")
        _, downloaded = download_file(bob, result["file_id"])
        self.assertEqual(downloaded, b"")

    def test_file_too_large_rejected(self) -> None:
        alice, _ = self._login_pair()
        alice.send(
            type="file_begin",
            name="big.bin",
            size=MAX_FILE_BYTES + 1,
            sha256="0" * 64,
            rid="fb",
        )
        self.assertEqual(alice.expect("error")["code"], "FILE_TOO_LARGE")

    def test_wrong_chunk_seq_rejected(self) -> None:
        alice, _ = self._login_pair()
        sha = hashlib.sha256(b"abcd").hexdigest()
        alice.send(type="file_begin", name="a.bin", size=4, sha256=sha, rid="fb")
        begin = alice.expect("file_begin_ok")
        alice.send(
            type="file_chunk",
            upload_id=begin["upload_id"],
            seq=1,
            data=base64.b64encode(b"abcd").decode("ascii"),
            rid="fc",
        )
        self.assertEqual(alice.expect("error")["code"], "FILE_STATE")

    def test_checksum_mismatch_rejected(self) -> None:
        alice, _ = self._login_pair()
        alice.send(
            type="file_begin", name="bad.bin", size=4, sha256="0" * 64, rid="fb"
        )
        begin = alice.expect("file_begin_ok")
        alice.send(
            type="file_chunk",
            upload_id=begin["upload_id"],
            seq=0,
            data=base64.b64encode(b"abcd").decode("ascii"),
            rid="fc",
        )
        alice.expect("file_chunk_ok")
        alice.send(type="file_end", upload_id=begin["upload_id"], rid="fe")
        self.assertEqual(alice.expect("error")["code"], "FILE_STATE")

    def test_non_member_cannot_download(self) -> None:
        alice, bob = self._login_pair()
        result = upload_file(alice, "secret.txt", b"secret")
        bob.expect("file_shared")
        room = self.unique("other")
        bob.send(type="room_create", name=room, rid="c1")
        bob.expect("room_ok")
        alice.expect("system")
        bob.send(type="file_get", file_id=result["file_id"], rid="fd")
        self.assertEqual(bob.expect("error")["code"], "NOT_ROOM_MEMBER")

    def test_upload_conflict_and_file_list(self) -> None:
        alice, bob = self._login_pair()
        first = upload_file(alice, "a.txt", b"aaa")
        bob.expect("file_shared")

        alice.send(
            type="file_begin",
            name="b.txt",
            size=3,
            sha256=hashlib.sha256(b"bbb").hexdigest(),
            rid="fb",
        )
        second = alice.expect("file_begin_ok")
        alice.send(
            type="file_begin",
            name="c.txt",
            size=3,
            sha256=hashlib.sha256(b"ccc").hexdigest(),
            rid="fb2",
        )
        self.assertEqual(alice.expect("error")["code"], "FILE_STATE")

        alice.send(
            type="file_chunk",
            upload_id=second["upload_id"],
            seq=0,
            data=base64.b64encode(b"bbb").decode("ascii"),
            rid="fc",
        )
        alice.expect("file_chunk_ok")
        alice.send(type="file_end", upload_id=second["upload_id"], rid="fe")
        self.assertEqual(alice.expect("file_ok")["name"], "b.txt")
        alice.expect("file_shared")
        bob.expect("file_shared")

        alice.send(type="file_list", rid="fl")
        files = alice.expect("file_list_ok")["files"]
        self.assertEqual([item["name"] for item in files], ["b.txt", "a.txt"])
        self.assertEqual(files[-1]["file_id"], first["file_id"])


if __name__ == "__main__":
    unittest.main()
