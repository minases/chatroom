"""集成测试：启动真实服务端进程，用原始 socket 协议客户端验证行为。

覆盖：认证、广播、私聊、房间隔离、历史、退出、异常断开、超长帧、
坏帧、端口占用、并发广播，以及一次 CLI 子进程回归。
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from protocol import MAX_FRAME_BYTES, FrameDecoder, encode_frame  # noqa: E402


class ServerProcess:
    """以子进程方式运行 server.py，并从启动横幅解析实际端口。"""

    def __init__(
        self, db_path: str, port: int = 0, extra_args: Optional[List[str]] = None
    ) -> None:
        command = [
            sys.executable,
            "-B",
            str(ROOT / "server.py"),
            "--port",
            str(port),
            "--db",
            db_path,
        ]
        if extra_args:
            command.extend(extra_args)
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        self.proc = subprocess.Popen(
            command,
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
        line = self.proc.stdout.readline() if self.proc.stdout else ""
        match = re.search(r":(\d+)\s*$", line.strip())
        if not match:
            rest = self.proc.stdout.read() if self.proc.stdout else ""
            self.stop()
            raise RuntimeError(f"服务端启动失败: {line}{rest}")
        self.port = int(match.group(1))

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        if self.proc.stdout is not None:
            self.proc.stdout.close()


class Wire:
    """最小协议客户端，用于测试。"""

    def __init__(self, port: int, timeout: float = 5.0) -> None:
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
        self.decoder = FrameDecoder()
        self.buf: List[Dict[str, Any]] = []

    def send(self, **frame: Any) -> None:
        self.sock.sendall(encode_frame(frame))

    def send_raw(self, data: bytes) -> None:
        self.sock.sendall(data)

    def recv(self, timeout: float = 5.0) -> Dict[str, Any]:
        deadline = time.monotonic() + timeout
        while not self.buf:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("等待服务端帧超时")
            self.sock.settimeout(remaining)
            data = self.sock.recv(4096)
            if not data:
                raise ConnectionError("连接已关闭")
            self.buf.extend(self.decoder.feed(data))
        return self.buf.pop(0)

    def expect(self, frame_type: str, timeout: float = 5.0) -> Dict[str, Any]:
        frame = self.recv(timeout)
        if frame.get("type") != frame_type:
            raise AssertionError(f"期望 {frame_type}，实际 {frame}")
        return frame

    def drain(self, timeout: float = 0.2) -> None:
        deadline = time.monotonic() + timeout
        while True:
            if self.buf:
                self.buf.clear()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            self.sock.settimeout(remaining)
            try:
                data = self.sock.recv(4096)
            except socket.timeout:
                return
            if not data:
                return
            self.buf.extend(self.decoder.feed(data))
            deadline = time.monotonic() + timeout

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


class ServerTestBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self._tmp.name) / "chat.db")
        self.server = ServerProcess(
            self.db_path,
            extra_args=["--upload-dir", str(Path(self._tmp.name) / "uploads")],
        )
        self.wires: List[Wire] = []
        self.suffix = uuid.uuid4().hex[:6]

    def tearDown(self) -> None:
        for wire in self.wires:
            wire.close()
        self.server.stop()
        self._tmp.cleanup()

    def unique(self, base: str) -> str:
        return f"{base}_{self.suffix}"

    def wire(self) -> Wire:
        wire = Wire(self.server.port)
        self.wires.append(wire)
        return wire

    def login(self, username: str, password: str = "pass1234") -> Wire:
        wire = self.wire()
        wire.send(type="register", username=username, password=password, rid="reg")
        wire.expect("register_ok")
        wire.send(type="login", username=username, password=password, rid="login")
        wire.expect("login_ok")
        return wire


class AuthTests(ServerTestBase):
    def test_register_login_and_room_join(self) -> None:
        wire = self.login(self.unique("alice"))
        wire.send(type="who", rid="w1")
        who = wire.expect("who_ok")
        self.assertEqual(who["room"], "lobby")
        self.assertIn(self.unique("alice"), who["users"])

    def test_unauthenticated_command_rejected(self) -> None:
        wire = self.wire()
        wire.send(type="room_msg", content="hi", rid="1")
        err = wire.expect("error")
        self.assertEqual(err["code"], "AUTH_REQUIRED")
        self.assertEqual(err["rid"], "1")

    def test_bad_credentials(self) -> None:
        name = self.unique("carol")
        wire = self.wire()
        wire.send(type="register", username=name, password="pass1234")
        wire.expect("register_ok")
        wire.send(type="login", username=name, password="wrongpass")
        err = wire.expect("error")
        self.assertEqual(err["code"], "BAD_CREDENTIALS")

    def test_duplicate_username_register(self) -> None:
        name = self.unique("dave")
        first = self.wire()
        first.send(type="register", username=name, password="pass1234")
        first.expect("register_ok")
        second = self.wire()
        second.send(type="register", username=name.upper(), password="pass1234")
        err = second.expect("error")
        self.assertEqual(err["code"], "USERNAME_TAKEN")

    def test_duplicate_login_rejected(self) -> None:
        name = self.unique("erin")
        first = self.login(name)
        second = self.wire()
        second.send(type="login", username=name, password="pass1234")
        err = second.expect("error")
        self.assertEqual(err["code"], "ALREADY_LOGGED_IN")
        first.send(type="ping", rid="p")
        self.assertEqual(first.expect("pong")["rid"], "p")


class MessageTests(ServerTestBase):
    def setUp(self) -> None:
        super().setUp()
        self.alice_name = self.unique("alice")
        self.bob_name = self.unique("bob")
        self.alice = self.login(self.alice_name)
        self.bob = self.login(self.bob_name)
        # bob 登录会触发 alice 的进入通知。
        system = self.alice.expect("system")
        self.assertIn("bob", system["content"])

    def test_broadcast_and_ack(self) -> None:
        self.alice.send(type="room_msg", content="大家好，这是中文", rid="m1")
        message = self.alice.expect("message")
        self.assertEqual(message["content"], "大家好，这是中文")
        self.assertEqual(message["sender"], self.alice_name)
        ack = self.alice.expect("msg_ack")
        self.assertEqual(ack["rid"], "m1")
        self.assertEqual(ack["msg_id"], message["msg_id"])
        self.assertEqual(self.bob.expect("message")["content"], "大家好，这是中文")

    def test_private_message_online(self) -> None:
        self.bob.send(type="dm", to=self.alice_name, content="悄悄话", rid="d1")
        private = self.alice.expect("private_message")
        self.assertEqual(private["from"], self.bob_name)
        self.assertEqual(private["content"], "悄悄话")
        self.assertEqual(self.bob.expect("dm_ok")["to"], self.alice_name)

    def test_private_message_offline_and_unknown(self) -> None:
        offline_name = self.unique("offline")
        reg = self.wire()
        reg.send(type="register", username=offline_name, password="pass1234")
        reg.expect("register_ok")
        reg.close()

        self.alice.send(type="dm", to=offline_name, content="hi", rid="d1")
        err = self.alice.expect("error")
        self.assertEqual(err["code"], "TARGET_OFFLINE")

        self.alice.send(type="dm", to=self.unique("ghost"), content="hi", rid="d2")
        err = self.alice.expect("error")
        self.assertEqual(err["code"], "TARGET_NOT_FOUND")

    def test_empty_message_rejected(self) -> None:
        self.alice.send(type="room_msg", content="   ", rid="m1")
        err = self.alice.expect("error")
        self.assertEqual(err["code"], "INVALID_ARGUMENT")

    def test_history_is_ordered_and_limited(self) -> None:
        for i in range(7):
            self.alice.send(type="room_msg", content=f"第{i}条", rid=f"m{i}")
            self.alice.expect("message")
            self.alice.expect("msg_ack")
            self.bob.expect("message")
        self.alice.send(type="history", limit=3, rid="h1")
        history = self.alice.expect("history_ok")
        self.assertEqual(len(history["messages"]), 3)
        self.assertEqual(
            [m["content"] for m in history["messages"]], ["第4条", "第5条", "第6条"]
        )

    def test_quit_ack_and_leave_notification(self) -> None:
        self.alice.send(type="quit", rid="q1")
        self.assertEqual(self.alice.expect("quit_ack")["rid"], "q1")
        system = self.bob.expect("system")
        self.assertIn(self.alice_name, system["content"])
        self.assertIn("离开", system["content"])


class RoomTests(ServerTestBase):
    def test_create_join_and_isolation(self) -> None:
        alice_name = self.unique("alice")
        bob_name = self.unique("bob")
        carol_name = self.unique("carol")
        alice = self.login(alice_name)
        bob = self.login(bob_name)
        carol = self.login(carol_name)
        alice.expect("system")
        alice.expect("system")
        bob.expect("system")

        room = self.unique("study")
        alice.send(type="room_create", name=room, rid="c1")
        created = alice.expect("room_ok")
        self.assertEqual(created["action"], "create")
        self.assertEqual(created["room"], room)
        # bob 与 carol 在 lobby 看到 alice 离开。
        self.assertIn("离开", bob.expect("system")["content"])
        self.assertIn("离开", carol.expect("system")["content"])

        bob.send(type="room_join", name=room, rid="j1")
        self.assertEqual(bob.expect("room_ok")["action"], "join")
        self.assertIn("进入", alice.expect("system")["content"])
        # bob 离开 lobby，carol 也会收到离开通知。
        self.assertIn("离开", carol.expect("system")["content"])

        alice.send(type="room_msg", content="房间内消息", rid="m1")
        self.assertEqual(alice.expect("message")["content"], "房间内消息")
        alice.expect("msg_ack")
        self.assertEqual(bob.expect("message")["content"], "房间内消息")

        # lobby 的 carol 不应收到 study 房间的消息。
        carol.send(type="who", rid="w1")
        self.assertEqual(carol.expect("who_ok")["users"], [carol_name])

    def test_join_missing_room(self) -> None:
        wire = self.login(self.unique("alice"))
        wire.send(type="room_join", name=self.unique("ghost"), rid="j1")
        self.assertEqual(wire.expect("error")["code"], "ROOM_NOT_FOUND")

    def test_leave_returns_to_lobby(self) -> None:
        wire = self.login(self.unique("alice"))
        room = self.unique("room")
        wire.send(type="room_create", name=room, rid="c1")
        wire.expect("room_ok")
        wire.send(type="room_leave", rid="l1")
        left = wire.expect("room_ok")
        self.assertEqual(left["action"], "leave")
        self.assertEqual(left["room"], "lobby")

    def test_room_list_counts(self) -> None:
        alice = self.login(self.unique("alice"))
        self.login(self.unique("bob"))
        alice.expect("system")
        alice.send(type="room_list", rid="r1")
        rooms = alice.expect("room_list_ok")["rooms"]
        self.assertEqual([r["name"] for r in rooms], ["lobby"])


class RobustnessTests(ServerTestBase):
    def test_abrupt_disconnect_keeps_server_alive(self) -> None:
        alice = self.login(self.unique("alice"))
        bob = self.login(self.unique("bob"))
        alice.expect("system")
        bob.sock.close()

        system = alice.expect("system")
        self.assertIn("离开", system["content"])
        alice.send(type="room_msg", content="仍然可用", rid="m1")
        self.assertEqual(alice.expect("message")["content"], "仍然可用")
        alice.expect("msg_ack")

        carol = self.login(self.unique("carol"))
        carol.send(type="ping", rid="p1")
        self.assertEqual(carol.expect("pong")["rid"], "p1")

    def test_oversized_frame_rejected(self) -> None:
        wire = self.wire()
        payload = b'{"type":"room_msg","content":"' + b"x" * (MAX_FRAME_BYTES + 10) + b'"}\n'
        wire.send_raw(payload)
        err = wire.expect("error")
        self.assertEqual(err["code"], "FRAME_TOO_LARGE")

    def test_bad_frame_rejected(self) -> None:
        wire = self.wire()
        wire.send_raw(b"this is not json\n")
        err = wire.expect("error")
        self.assertEqual(err["code"], "BAD_FRAME")

    def test_port_in_use_reports_failure(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "server.py"),
                "--port",
                str(self.server.port),
                "--db",
                str(Path(self._tmp.name) / "second.db"),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=10,
        )
        output = ((proc.stdout or "") + (proc.stderr or "")).strip()
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(
            "端口" in output or "启动失败" in output,
            f"returncode={proc.returncode} output={output!r}",
        )

    def test_concurrent_broadcast_no_loss(self) -> None:
        client_count, per_client = 5, 20
        wires = [self.login(self.unique(f"user{i}")) for i in range(client_count)]
        for wire in wires:
            wire.drain(0.3)

        received: Dict[int, List[int]] = {}
        errors: List[BaseException] = []

        def worker(index: int, wire: Wire) -> None:
            try:
                for i in range(per_client):
                    wire.send(type="room_msg", content=f"m{index}-{i}")
                got: List[int] = []
                deadline = time.monotonic() + 20
                while len(got) < client_count * per_client and time.monotonic() < deadline:
                    frame = wire.recv(timeout=max(0.1, deadline - time.monotonic()))
                    if frame.get("type") == "message":
                        got.append(frame["msg_id"])
                received[index] = got
            except BaseException as exc:  # noqa: BLE001 - 收集线程内异常
                errors.append(exc)

        threads = [
            threading.Thread(target=worker, args=(i, w)) for i, w in enumerate(wires)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=25)

        self.assertEqual(errors, [])
        for index in range(client_count):
            ids = received.get(index, [])
            self.assertEqual(len(ids), client_count * per_client, f"客户端 {index} 消息缺失")
            self.assertEqual(len(set(ids)), len(ids), f"客户端 {index} 收到重复消息")


class CliProcessTests(ServerTestBase):
    def test_cli_roundtrip(self) -> None:
        username = self.unique("cli")
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.Popen(
            [
                sys.executable,
                "-B",
                str(ROOT / "client.py"),
                "--port",
                str(self.server.port),
                "--user",
                username,
                "--password",
                "pass1234",
                "--register",
                "--no-color",
            ],
            cwd=str(ROOT),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
        self.addCleanup(self._terminate, proc)
        proc.stdin.write("你好终端\n")  # type: ignore[union-attr]
        proc.stdin.flush()  # type: ignore[union-attr]
        time.sleep(0.8)
        proc.stdin.write("/who\n")  # type: ignore[union-attr]
        proc.stdin.write("/quit\n")  # type: ignore[union-attr]
        proc.stdin.flush()  # type: ignore[union-attr]
        output = proc.communicate(timeout=15)[0]
        self.assertEqual(proc.returncode, 0, output)
        self.assertIn("你好终端", output)
        self.assertIn("已发送", output)
        self.assertIn("在线", output)

    @staticmethod
    def _terminate(proc: subprocess.Popen) -> None:
        if proc.poll() is None:
            proc.kill()


if __name__ == "__main__":
    unittest.main()
