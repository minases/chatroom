#!/usr/bin/env python3
"""聊天室命令行客户端。

主线程负责键盘输入与命令解析，后台线程负责接收并渲染服务端推送。
退出流程：发送 quit -> 等待 quit_ack（最多 2 秒）-> 关闭套接字。
"""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import itertools
import os
import socket
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from runtime_env import configure_stdio
from protocol import (
    FILE_CHUNK_BYTES,
    MAX_FILE_BYTES,
    QUIT_ACK_TIMEOUT_SECONDS,
    BadFrame,
    FrameDecoder,
    FrameTooLarge,
    encode_frame,
)

try:  # 交互模式下用于异步消息后重绘提示符
    import readline  # noqa: F401
except ImportError:  # pragma: no cover - 无 readline 的平台
    readline = None  # type: ignore[assignment]

COLORS = {
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "dim": "\033[2m",
    "reset": "\033[0m",
}


def _safe_save_name(name: str) -> str:
    """去掉路径成分，得到可安全落盘的文件名。"""
    base = os.path.basename(str(name).replace("\\", "/")).strip()
    cleaned = "".join(ch for ch in base if ch.isprintable() and ch not in "/\\\x00")
    return cleaned or "download.bin"

HELP_TEXT = """可用命令：
  /help                显示本帮助
  /rooms               查看房间列表与人数
  /create <房间名>     创建并进入房间
  /join <房间名>       进入房间
  /leave               离开当前房间，回到 lobby
  /who                 查看当前房间在线成员
  /users               查看全站在线用户及所在房间
  /nick <新昵称>       修改昵称（全站唯一）
  /history [条数]      查看当前房间最近消息（默认 20）
  /msg <用户> <内容>   发送私聊（仅在线用户）
  /send <路径>         上传文件到当前房间（≤1 MiB）
  /files [房间]        查看房间共享文件
  /get <id> [目录]     下载共享文件
  /logout              退出登录但保持连接
  /login               重新登录
  /quit                结束会话并退出
直接输入其他文字即发送到当前房间。"""


class ChatClient:
    """协议层客户端：负责收发帧与请求/响应关联，不涉及界面。"""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 9000,
        on_event: Optional[Callable[[Dict[str, Any]], None]] = None,
        connect_timeout: float = 5.0,
    ) -> None:
        self.host = host
        self.port = port
        self.on_event = on_event or (lambda _frame: None)
        self.sock = socket.create_connection((host, port), timeout=connect_timeout)
        self.sock.settimeout(0.5)
        self.decoder = FrameDecoder()
        self._send_lock = threading.Lock()
        self._pending_lock = threading.Lock()
        self._pending: Dict[str, tuple[threading.Event, Dict[str, Any]]] = {}
        self._rid = itertools.count(1)
        self._stop = threading.Event()
        self._disconnected = threading.Event()
        self._reader = threading.Thread(
            target=self._read_loop, name="chatroom-reader", daemon=True
        )

    # ------------------------------------------------------------------ 状态
    @property
    def disconnected(self) -> bool:
        return self._disconnected.is_set()

    def start(self) -> None:
        self._reader.start()

    # ------------------------------------------------------------------ 发送
    def send(self, frame_type: str, **fields: Any) -> str:
        rid = f"c{next(self._rid)}"
        payload: Dict[str, Any] = {"type": frame_type, "rid": rid}
        payload.update(fields)
        with self._send_lock:
            self.sock.sendall(encode_frame(payload))
        return rid

    def request(self, frame_type: str, timeout: float = 10.0, **fields: Any) -> Dict[str, Any]:
        """发送请求并等待同 rid 的响应；超时抛 TimeoutError。"""
        rid = self.send(frame_type, **fields)
        event = threading.Event()
        holder: Dict[str, Any] = {}
        with self._pending_lock:
            self._pending[rid] = (event, holder)
        try:
            if not event.wait(timeout):
                raise TimeoutError(f"等待 {frame_type} 响应超时")
            if "frame" not in holder:
                raise ConnectionError("连接已断开")
            return holder["frame"]
        finally:
            with self._pending_lock:
                self._pending.pop(rid, None)

    # ------------------------------------------------------------------ 接收
    def _read_loop(self) -> None:
        while not self._stop.is_set():
            try:
                data = self.sock.recv(4096)
            except socket.timeout:
                continue
            except OSError:
                break
            if not data:
                break
            try:
                frames = self.decoder.feed(data)
            except (BadFrame, FrameTooLarge) as exc:
                self._emit({"type": "protocol_error", "message": str(exc)})
                break
            for frame in frames:
                self._handle_frame(frame)
        if not self._stop.is_set():
            self._disconnected.set()
            self._emit({"type": "disconnected"})
        # 唤醒所有仍在等待响应的请求。
        with self._pending_lock:
            for event, _holder in self._pending.values():
                event.set()

    def _handle_frame(self, frame: Dict[str, Any]) -> None:
        rid = frame.get("rid")
        if isinstance(rid, str):
            with self._pending_lock:
                entry = self._pending.get(rid)
            if entry is not None:
                event, holder = entry
                holder["frame"] = frame
                event.set()
                return
        self._emit(frame)

    def _emit(self, frame: Dict[str, Any]) -> None:
        try:
            self.on_event(frame)
        except Exception:  # noqa: BLE001 - 渲染异常不能影响收包线程
            pass

    # ------------------------------------------------------------------ 关闭
    def close(self) -> None:
        self._stop.set()
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


class ChatCLI:
    """终端界面：命令解析、渲染与主输入循环。"""

    def __init__(
        self,
        client: ChatClient,
        username: str,
        room: str = "lobby",
        nickname: Optional[str] = None,
    ) -> None:
        self.client = client
        self.username = username
        self.nickname = nickname or username
        self.room = room
        self.use_color = sys.stdout.isatty()
        self.interactive = sys.stdin.isatty()
        self._print_lock = threading.Lock()
        self.downloads: Dict[int, Dict[str, Any]] = {}
        self.download_dir = "."

    # ------------------------------------------------------------------ 渲染
    def _colorize(self, text: str, color: Optional[str]) -> str:
        if not self.use_color or not color:
            return text
        return f"{COLORS.get(color, '')}{text}{COLORS['reset']}"

    def prompt(self) -> str:
        return f"[{self.room}] {self.nickname}> "

    def print_async(self, text: str, color: Optional[str] = None) -> None:
        """打印推送内容；交互模式下重绘输入提示符。"""
        with self._print_lock:
            if not self.interactive:
                print(text, flush=True)
                return
            sys.stdout.write("\r\033[K" + self._colorize(text, color) + "\n")
            sys.stdout.flush()
            # GNU readline / libedit 会重绘提示符与已输入内容。
            try:
                if readline is not None and hasattr(readline, "redisplay"):
                    readline.redisplay()
                else:
                    sys.stdout.write(self.prompt())
                    sys.stdout.flush()
            except Exception:  # noqa: BLE001 - 重绘失败不影响输入
                sys.stdout.write(self.prompt())
                sys.stdout.flush()

    def handle_event(self, frame: Dict[str, Any]) -> None:
        ftype = frame.get("type")
        if ftype == "message":
            sender = frame.get("sender", "?")
            room = frame.get("room", self.room)
            text = f"[{room}] {sender}: {frame.get('content', '')}"
            self.print_async(text, "cyan" if sender == self.username else None)
        elif ftype == "system":
            room = frame.get("room", self.room)
            self.print_async(f"[{room}] * {frame.get('content', '')}", "yellow")
        elif ftype == "private_message":
            self.print_async(
                f"[私聊] {frame.get('from', '?')} → 你: {frame.get('content', '')}",
                "magenta",
            )
        elif ftype == "file_shared":
            self.print_async(
                f"[文件] {frame.get('from', '?')} 分享了 {frame.get('name')}"
                f"（{frame.get('size')} 字节，id={frame.get('file_id')}），"
                f"用 /get {frame.get('file_id')} 下载",
                "green",
            )
        elif ftype == "file_download_begin":
            self._begin_download(frame)
        elif ftype == "file_chunk":
            self._receive_download_chunk(frame)
        elif ftype == "file_download_end":
            self._finish_download(frame)
        elif ftype == "error":
            self.print_async(
                f"错误[{frame.get('code', '?')}]: {frame.get('message', '')}", "red"
            )
        elif ftype == "disconnected":
            self.print_async("连接已断开，请按回车退出。", "red")
        elif ftype == "protocol_error":
            self.print_async(f"协议错误: {frame.get('message', '')}", "red")
        # 其余带 rid 的响应由 request 消费，不会到这里。

    # ------------------------------------------------------------------ 下载
    def _begin_download(self, frame: Dict[str, Any]) -> None:
        file_id = frame.get("file_id")
        if not isinstance(file_id, int):
            return
        self.downloads[file_id] = {
            "name": str(frame.get("name", "download.bin")),
            "size": int(frame.get("size", 0)),
            "sha256": str(frame.get("sha256", "")),
            "buffer": bytearray(),
            "seq": 0,
        }
        self.print_async(
            f"开始下载 {frame.get('name')}（{frame.get('size')} 字节）...", "dim"
        )

    def _receive_download_chunk(self, frame: Dict[str, Any]) -> None:
        file_id = frame.get("file_id")
        state = self.downloads.get(file_id) if isinstance(file_id, int) else None
        if state is None:
            return
        if frame.get("seq") != state["seq"]:
            self.downloads.pop(file_id, None)
            self.print_async("下载分块序号错误，已中止。", "red")
            return
        try:
            state["buffer"].extend(base64.b64decode(frame.get("data", ""), validate=True))
        except (ValueError, TypeError):
            self.downloads.pop(file_id, None)
            self.print_async("下载数据损坏，已中止。", "red")
            return
        state["seq"] += 1

    def _finish_download(self, frame: Dict[str, Any]) -> None:
        file_id = frame.get("file_id")
        state = self.downloads.pop(file_id, None) if isinstance(file_id, int) else None
        if state is None:
            return
        data = bytes(state["buffer"])
        if len(data) != state["size"]:
            self.print_async(
                f"下载不完整：{len(data)}/{state['size']} 字节，未保存。", "red"
            )
            return
        digest = hashlib.sha256(data).hexdigest()
        if digest != state["sha256"]:
            self.print_async("下载校验失败（sha256 不一致），未保存。", "red")
            return
        target = Path(self.download_dir).expanduser() / _safe_save_name(state["name"])
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        except OSError as exc:
            self.print_async(f"保存失败: {exc}", "red")
            return
        self.print_async(
            f"已保存 {target}（{len(data)} 字节，sha256 校验通过）", "green"
        )

    # ------------------------------------------------------------------ 请求
    def _request(self, frame_type: str, **fields: Any) -> Optional[Dict[str, Any]]:
        try:
            frame = self.client.request(frame_type, timeout=10.0, **fields)
        except TimeoutError:
            self.print_async("请求超时，请检查服务端。", "red")
            return None
        except (ConnectionError, OSError) as exc:
            self.print_async(f"连接异常: {exc}", "red")
            return None
        if frame.get("type") == "error":
            self.print_async(
                f"错误[{frame.get('code', '?')}]: {frame.get('message', '')}", "red"
            )
            return None
        return frame

    # ------------------------------------------------------------------ 命令
    def run(self) -> None:
        self.print_async("输入 /help 查看命令；直接输入文字发送到当前房间。", "green")
        while not self.client.disconnected:
            try:
                line = input(self.prompt())
            except EOFError:
                self.print_async("输入结束，正在退出。", "dim")
                break
            except KeyboardInterrupt:
                line = "/quit"
            if self.client.disconnected:
                break
            line = line.strip()
            if not line:
                continue
            if line.startswith("/"):
                if not self._handle_command(line):
                    break
            else:
                self._send_room_message(line)
        self.client.close()

    def _send_room_message(self, content: str) -> None:
        frame = self._request("room_msg", content=content)
        if frame is not None:
            self.print_async(f"已发送 #{frame.get('msg_id')}", "dim")

    def _handle_command(self, line: str) -> bool:
        parts = line.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        if cmd == "/quit":
            self.cmd_quit()
            return False
        if cmd == "/help":
            self.print_async(HELP_TEXT, "green")
        elif cmd == "/rooms":
            self.cmd_rooms()
        elif cmd == "/create":
            if arg:
                self.cmd_create(arg)
            else:
                self.print_async("用法: /create <房间名>", "red")
        elif cmd == "/join":
            if arg:
                self.cmd_join(arg)
            else:
                self.print_async("用法: /join <房间名>", "red")
        elif cmd == "/leave":
            self.cmd_leave()
        elif cmd == "/who":
            self.cmd_who()
        elif cmd == "/users":
            self.cmd_users()
        elif cmd == "/nick":
            self.cmd_nick(arg)
        elif cmd == "/history":
            self.cmd_history(arg)
        elif cmd == "/msg":
            self.cmd_msg(arg)
        elif cmd == "/send":
            self.cmd_send(arg)
        elif cmd == "/files":
            self.cmd_files(arg)
        elif cmd == "/get":
            self.cmd_get(arg)
        elif cmd == "/logout":
            self.cmd_logout()
        elif cmd == "/login":
            self.cmd_login()
        else:
            self.print_async(f"未知命令: {cmd}，输入 /help 查看帮助。", "red")
        return True

    def cmd_rooms(self) -> None:
        frame = self._request("room_list")
        if frame is None:
            return
        rooms: List[Dict[str, Any]] = frame.get("rooms", [])
        text = "、".join(f"{r['name']}({r['members']})" for r in rooms)
        self.print_async(f"房间: {text}", "blue")

    def cmd_create(self, name: str) -> None:
        frame = self._request("room_create", name=name)
        if frame is not None:
            self.room = frame.get("room", name)
            self.print_async(f"已创建并进入房间: {self.room}", "green")

    def cmd_join(self, name: str) -> None:
        frame = self._request("room_join", name=name)
        if frame is not None:
            self.room = frame.get("room", name)
            self.print_async(f"已进入房间: {self.room}", "green")

    def cmd_leave(self) -> None:
        frame = self._request("room_leave")
        if frame is not None:
            self.room = frame.get("room", "lobby")
            self.print_async(f"已离开，当前房间: {self.room}", "green")

    def cmd_who(self) -> None:
        frame = self._request("who")
        if frame is None:
            return
        users = "、".join(frame.get("users", []))
        self.print_async(f"[{frame.get('room', self.room)}] 在线: {users}", "blue")

    def cmd_users(self) -> None:
        frame = self._request("users")
        if frame is None:
            return
        users = frame.get("users", [])
        if not users:
            self.print_async("当前没有在线用户。", "dim")
            return
        parts = [f"{u.get('nickname') or u['username']}@{u['room']}" for u in users]
        self.print_async(
            f"全站在线({frame.get('total', len(users))}): " + "、".join(parts), "blue"
        )

    def cmd_nick(self, arg: str) -> None:
        if not arg:
            self.print_async("用法: /nick <新昵称>", "red")
            return
        frame = self._request("nick", nickname=arg)
        if frame is not None:
            self.nickname = frame.get("nickname", arg)
            self.print_async(f"昵称已改为: {self.nickname}", "green")

    def cmd_history(self, arg: str) -> None:
        limit = 20
        if arg:
            try:
                limit = int(arg)
            except ValueError:
                self.print_async("用法: /history [条数]", "red")
                return
        frame = self._request("history", limit=limit)
        if frame is None:
            return
        messages = frame.get("messages", [])
        if not messages:
            self.print_async("暂无历史消息。", "dim")
            return
        self.print_async(f"--- {frame.get('room', self.room)} 最近 {len(messages)} 条 ---", "blue")
        for item in messages:
            ts = str(item.get("ts", ""))
            clock = ts[11:19] if len(ts) >= 19 else ts
            if item.get("kind") == "system":
                self.print_async(f"[{clock}] * {item.get('content')}", "yellow")
            else:
                self.print_async(f"[{clock}] {item.get('sender')}: {item.get('content')}")

    def cmd_msg(self, arg: str) -> None:
        pieces = arg.split(maxsplit=1)
        if len(pieces) != 2:
            self.print_async("用法: /msg <用户> <内容>", "red")
            return
        to, content = pieces
        frame = self._request("dm", to=to, content=content)
        if frame is not None:
            self.print_async(f"已私聊 {frame.get('to')}", "dim")

    def cmd_send(self, arg: str) -> None:
        if not arg:
            self.print_async("用法: /send <文件路径>", "red")
            return
        path = Path(arg).expanduser()
        if not path.is_file():
            self.print_async(f"文件不存在: {path}", "red")
            return
        try:
            data = path.read_bytes()
        except OSError as exc:
            self.print_async(f"读取失败: {exc}", "red")
            return
        if len(data) > MAX_FILE_BYTES:
            self.print_async(
                f"文件超过上限 {MAX_FILE_BYTES} 字节（当前 {len(data)}）", "red"
            )
            return
        sha = hashlib.sha256(data).hexdigest()
        begin = self._request(
            "file_begin", name=path.name, size=len(data), sha256=sha
        )
        if begin is None:
            return
        upload_id = begin.get("upload_id")
        if not isinstance(upload_id, str):
            self.print_async("服务端未返回上传标识。", "red")
            return
        seq = 0
        for offset in range(0, len(data), FILE_CHUNK_BYTES):
            chunk = data[offset : offset + FILE_CHUNK_BYTES]
            ack = self._request(
                "file_chunk",
                upload_id=upload_id,
                seq=seq,
                data=base64.b64encode(chunk).decode("ascii"),
            )
            if ack is None:
                self.print_async("上传中断。", "red")
                return
            seq += 1
        done = self._request("file_end", upload_id=upload_id)
        if done is not None:
            self.print_async(
                f"已上传 {done.get('name')}（id={done.get('file_id')}，"
                f"{done.get('size')} 字节）",
                "green",
            )

    def cmd_files(self, arg: str) -> None:
        fields: Dict[str, Any] = {}
        if arg:
            fields["room"] = arg
        frame = self._request("file_list", **fields)
        if frame is None:
            return
        files = frame.get("files", [])
        room = frame.get("room", self.room)
        if not files:
            self.print_async(f"[{room}] 暂无共享文件。", "dim")
            return
        self.print_async(f"[{room}] 共享文件 {len(files)} 个：", "blue")
        for item in files:
            self.print_async(
                f"  #{item.get('file_id')} {item.get('name')}"
                f"（{item.get('size')} 字节）by {item.get('sender')}"
            )

    def cmd_get(self, arg: str) -> None:
        pieces = arg.split(maxsplit=1)
        if not pieces:
            self.print_async("用法: /get <文件id> [保存目录]", "red")
            return
        try:
            file_id = int(pieces[0])
        except ValueError:
            self.print_async("文件 id 必须是整数", "red")
            return
        if file_id <= 0:
            self.print_async("文件 id 必须是正整数", "red")
            return
        if len(pieces) > 1 and pieces[1].strip():
            self.download_dir = pieces[1].strip()
        self.print_async(f"正在请求文件 #{file_id} ...", "dim")
        # 下载由服务端主动推送多帧，不建立请求等待，交给事件处理。
        self.client.send("file_get", file_id=file_id)

    def cmd_logout(self) -> None:
        frame = self._request("logout")
        if frame is not None:
            self.print_async("已退出登录，可用 /login 重新登录。", "yellow")

    def cmd_login(self) -> None:
        try:
            username = input("用户名: ").strip()
            password = getpass.getpass("密码: ")
        except EOFError:
            return
        frame = self._request("login", username=username, password=password)
        if frame is not None:
            self.username = frame.get("username", username)
            self.nickname = frame.get("nickname", self.username)
            self.room = frame.get("room", "lobby")
            self.print_async(f"已登录: {self.nickname}", "green")

    def cmd_quit(self) -> None:
        self.print_async("正在结束会话...", "dim")
        try:
            self.client.request("quit", timeout=QUIT_ACK_TIMEOUT_SECONDS)
        except (TimeoutError, ConnectionError, OSError):
            # 收不到 quit_ack 也要在本地时限内退出，服务端会靠 EOF 清理。
            pass
        self.client.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="多房间聊天室客户端")
    parser.add_argument("--host", default="127.0.0.1", help="服务端地址")
    parser.add_argument("--port", type=int, default=9000, help="服务端端口")
    parser.add_argument("--user", help="用户名（省略则交互输入）")
    parser.add_argument("--password", help="密码（省略则交互输入，建议交互输入）")
    parser.add_argument("--register", action="store_true", help="先注册账号再登录")
    parser.add_argument("--no-color", action="store_true", help="关闭彩色输出")
    return parser


def _prompt_credentials(args: argparse.Namespace) -> tuple[str, str]:
    username = (args.user or input("用户名: ")).strip()
    password = args.password
    if password is None:
        password = getpass.getpass("密码: ")
    return username, password


def authenticate(
    client: ChatClient, username: str, password: str, register: bool
) -> Optional[Dict[str, Any]]:
    """执行注册（可选）与登录，返回 login_ok 帧或 None。"""
    if register:
        frame = client.request("register", username=username, password=password)
        if frame.get("type") == "error" and frame.get("code") != "USERNAME_TAKEN":
            print(
                f"注册失败[{frame.get('code')}]: {frame.get('message')}",
                file=sys.stderr,
            )
            return None
        if frame.get("type") == "register_ok":
            print("注册成功。", file=sys.stderr)
    frame = client.request("login", username=username, password=password)
    if frame.get("type") == "error":
        print(
            f"登录失败[{frame.get('code')}]: {frame.get('message')}", file=sys.stderr
        )
        return None
    return frame


def main(argv: Optional[List[str]] = None) -> int:
    configure_stdio()
    args = build_parser().parse_args(argv)
    if not 1 <= args.port <= 65535:
        print(f"端口非法: {args.port}", file=sys.stderr)
        return 2
    try:
        client = ChatClient(args.host, args.port)
    except OSError as exc:
        print(f"连接服务端失败: {exc}", file=sys.stderr)
        print("请确认服务端已启动，并检查地址与端口。", file=sys.stderr)
        return 1
    try:
        interactive = sys.stdin.isatty()
        # 必须先启动接收线程，认证请求才能收到响应。
        client.start()
        username, password = _prompt_credentials(args)
        if not username:
            print("用户名不能为空。", file=sys.stderr)
            return 2
        login = authenticate(client, username, password, args.register)
        if login is None and interactive and not args.register:
            answer = input("要注册新账号吗？(y/N) ").strip().lower()
            if answer == "y":
                login = authenticate(client, username, password, register=True)
        if login is None:
            client.close()
            return 1

        cli = ChatCLI(
            client,
            username=str(login.get("username", username)),
            room=str(login.get("room", "lobby")),
            nickname=login.get("nickname"),
        )
        if args.no_color:
            cli.use_color = False
        client.on_event = cli.handle_event
        cli.run()
        return 0
    except (KeyboardInterrupt, EOFError):
        print("\n已取消。", file=sys.stderr)
        client.close()
        return 130
    except OSError as exc:
        print(f"客户端异常: {exc}", file=sys.stderr)
        client.close()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
