# 基于 TCP 的多房间聊天室项目报告

> 项目目录：`/Users/minases/codex插件/chatroom`  
> 完成日期：2026-11-25  
> 运行环境：macOS，Python 3.14.6，仅标准库  
> 验证结果：113 个自动化测试全部通过；本机双客户端聊天、昵称、房间、文件传输验收通过

---

## 第一章 代码生成提示词和对话结果

### 1.1 优质提示词的构成

本项目全程使用 AI 辅助生成。经过对比，能让 AI 产出可运行代码的提示词通常包含六部分：

1. **目标**：最终要交付什么，而不是“帮我写个聊天室”。
2. **范围**：做什么、明确不做什么。
3. **约束**：语言、依赖、目录、协议、错误处理要求。
4. **验收**：怎样算完成，需要哪些测试场景。
5. **输出位置**：文件写到哪里、哪些文档要同步。
6. **已知边界**：环境限制、不能假设的事实。

缺少第 3、4 部分时，AI 容易生成“看起来能跑”但边界处理缺失的代码；缺少第 5 部分时，代码和文档会散落在不同位置。

### 1.2 提示词一：需求调研与可行性分析

**实际使用的提示词（节选）：**

```text
我现在需要完成一个聊天室（群聊）功能，预计功能如下：
1. 服务端绑定 IP 和端口并监听。
2. 客户端连接服务端并发送消息。
3. 服务端接收并回复。
4. /quit 可以正常结束会话。
5. 至少在 127.0.0.1 本机运行成功，或和同学的联机测试。
要求作为一个演示性质的工程，请你先在 github 上寻找相关的项目，并完成一个可行性分析报告，
分析 github 上实现项目的相关方式，向我推荐最佳开发路线。
如果你有任何的问题和建议请先向我提出，解决所有分歧后再开始工作。
```

**生成结果：** `docs/chatroom-feasibility-report.md`（341 行），包含 5 个 GitHub 项目的对比、5 条技术路线评分、推荐架构、分阶段实施顺序和验收清单。

**是否可运行：** 该轮只产出文档，不涉及代码，因此不存在运行问题。报告的结论是可执行的：推荐 Python 标准库 `socket + threading`、JSON Lines 协议、每客户端一线程。

**局限：** 报告 §11 的“默认不做账号、数据库、私聊”与后续确认的范围冲突。处理方式是保留报告原貌，用 `DECISIONS.md` 的 D-004 覆盖范围，而不是修改调研报告。

### 1.3 提示词二：初步开发（M0–M6）

**实际使用的提示词（结构化复述，与对话一致）：**

```text
请在当前项目中建立基础文档并完成初步开发：
- 语言 Python 3.10+，只用标准库，不引入第三方依赖；
- 客户端为终端命令行；
- 功能：账号注册登录、多房间、房间群聊广播并给发送方确认、私聊仅在线投递、
  SQLite 持久化、/quit 正常退出、本机 127.0.0.1 与局域网 0.0.0.0 可演示；
- 协议：TCP 长连接 + UTF-8 JSON Lines，单帧 8 KiB，每连接发送锁，广播前复制快照；
- 目录：server.py、client.py、protocol.py、storage.py、schema.sql、tests/；
- 每个里程碑结束运行测试并同步更新 docs/context 下的状态、决策、风险、运行手册；
- 验收：协议、存储、集成测试全部通过，本机双客户端与 /quit 实测通过。
```

**生成结果：**

| 文件 | 行数 | 作用 |
|---|---:|---|
| `protocol.py` | 243 | 分帧、编码、错误码、常量 |
| `storage.py` | 495 | SQLite 访问、密码哈希、用户/房间/消息 |
| `server.py` | 1114 | 监听、会话、广播、私聊、限流、清理 |
| `client.py` | 725 | 终端交互、接收线程、命令解析 |
| `schema.sql` | 65 | 幂等建表 |
| `tests/` | 1291 | 95 个测试 |

**是否可运行：** **第一版不可直接运行**。服务端的冒烟测试 17/17 通过，但客户端一启动就报“等待 register 响应超时”。

**原因与修复：** `main()` 里先调用 `authenticate()`（内部 `request()` 等待响应），之后才调用 `client.start()` 启动接收线程；而响应只能由接收线程读取，所以请求永远等不到结果。修复方式是把 `client.start()` 提到认证之前，并删除后面重复的 `start()` 调用。修复后 8/8 端到端场景通过，最终 95 个测试通过。

**结论：** 已修复。这是本项目最典型的一处“AI 生成代码顺序错误”。

### 1.4 提示词三：拓展开发（M7–M9）

**实际使用的提示词（结构化复述）：**

```text
在现有项目上完成拓展要求：连续消息、昵称、退出指令、异常处理、多客户端、广播、
在线用户列表或简单文件传输。
要求：先报告完成情况，再建立长计划并实施；
文件传输采用 1 MiB 上限 + 落盘存储；
全部完成后补测试、更新文档、提交 Git。
```

**生成结果：** `/users` 全站列表、`/nick` 可改昵称（schema v2）、1 MiB 文件传输（分块 + sha256 + 落盘），新增 18 个测试。

**是否可运行：** 集成测试一次通过，但 **CLI 上传 100 KiB 文件时被限流打断**：`错误[RATE_LIMITED]`。

**原因与修复：** `file_chunk` 走的是普通命令令牌桶（容量 20），而 100 KiB 需要 25 个分块，瞬间超过容量。修复方式是为文件分块增加独立令牌桶（容量 600、速率 300/秒），并保持聊天消息 100/50、普通命令 20/10 三档隔离。修复后 100 KiB 文件上传下载成功，sha256 一致。

**结论：** 已修复，最终 113 个测试通过。

### 1.5 生成质量汇总

| 轮次 | 提示词质量 | 生成结果 | 首次可运行 | 问题 | 是否修复 |
|---|---|---|---|---|---|
| 1 | 调研型，边界清楚 | 可行性报告 | 不涉及代码 | 报告默认范围与后续需求冲突 | 已用决策文档覆盖 |
| 2 | 结构化，含验收 | 初步开发代码 | 否（客户端超时） | 接收线程启动顺序 | 已修复 |
| 3 | 结构化，含存储方案 | 拓展功能代码 | 部分（上传限流） | 令牌桶未按命令区分 | 已修复 |

**经验：** AI 生成的网络代码通常“主体正确、边界易错”。最有效的兜底手段不是反复让 AI 改，而是写可复现的集成测试——上述两个 bug 都是先被端到端测试暴露，再定位到具体几行代码。

---

## 第二章 关键代码解释

本章只摘录最关键的片段，完整代码见附录。

### 2.1 分帧器：解决 TCP 粘包与半包

TCP 是字节流，一次 `recv` 可能拿到半条消息，也可能拿到三条。项目用“累积缓冲区 + 按换行切分”解决：

```python
def feed(self, data):
    self._buf.extend(data)
    frames = []
    while True:
        idx = self._buf.find(b"\n")
        if idx < 0:
            if len(self._buf) > self.max_frame_bytes:
                raise FrameTooLarge(len(self._buf), self.max_frame_bytes)
            break
        line = bytes(self._buf[:idx])
        del self._buf[: idx + 1]
        if len(line) > self.max_frame_bytes:
            raise FrameTooLarge(len(line), self.max_frame_bytes)
        frames.append(decode_line(line))
    return frames
```

**为什么这样写：**

- 找不到换行时保留剩余字节，等待下一次 `recv`，这是半包处理。
- 一次 `feed` 返回列表，一次处理多条消息，这是粘包处理。
- 没有换行且缓冲超过 8 KiB 时立刻报错，避免恶意客户端用无限长行撑爆内存。
- 超长帧和非法 JSON 分别对应 `FRAME_TOO_LARGE` 与 `BAD_FRAME`，错误码可被客户端识别。

### 2.2 发送锁与广播快照

多个 worker 线程可能同时向同一个客户端写数据。如果两个 `sendall` 交错，客户端会收到 `{"type":"mess{"type":...` 这样的半帧。项目为每条连接加一把发送锁：

```python
def send(self, payload):
    data = encode_frame(payload)
    with self._send_lock:
        if self._closed.is_set():
            return False
        try:
            self.conn.sendall(data)
            return True
        except OSError:
            self._closed.set()
            return False
```

广播时先复制成员列表，避免“边遍历边删除”：

```python
def _broadcast_room(self, room_id, payload, exclude=None):
    for peer in self.registry.in_room(room_id):   # 返回快照
        if peer is exclude or peer is None:
            continue
        if not peer.send(payload):
            peer.close()
```

**特殊点：** 发送失败不在这里做完整清理，只关闭连接；真正的状态清理由该连接自己的线程在 `finally` 中完成。这样避免了跨线程同时修改会话表。

### 2.3 认证门禁与统一错误处理

所有命令先经过 `_dispatch`，未登录时只允许 `register/login/ping/quit`：

```python
if msg_type not in PUBLIC_TYPES and not session.logged_in:
    session.send_error("AUTH_REQUIRED", rid=rid)
    return True
try:
    return bool(handler(session, frame, rid))
except StorageError as exc:
    session.send_error(exc.code, exc.message, rid)
    return True
except Exception:
    log.exception(...)
    session.send_error("INTERNAL_ERROR", rid=rid)
    return True
```

**为什么这样写：** 业务层只抛 `StorageError`（带错误码），协议层统一转成 `error` 帧；未预期异常不会带崩连接，也不会把堆栈泄露给客户端。

### 2.4 三档令牌桶

不同命令的合理频率差别很大：聊天可连发，文件分块必须大量突发，登录等命令则应严格。项目用三个独立令牌桶：

```python
self.bucket      = TokenBucket(CMD_BUCKET_CAPACITY,  CMD_BUCKET_RATE)   # 20 / 10
self.chat_bucket = TokenBucket(CHAT_BUCKET_CAPACITY, CHAT_BUCKET_RATE)  # 100 / 50
self.file_bucket = TokenBucket(FILE_BUCKET_CAPACITY, FILE_BUCKET_RATE)  # 600 / 300

if msg_type == "room_msg":
    bucket = session.chat_bucket
elif msg_type.startswith("file_"):
    bucket = session.file_bucket
else:
    bucket = session.bucket
```

令牌桶本身用“按时间补充”实现，不需要后台线程：

```python
def allow(self):
    now = time.monotonic()
    self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.rate)
    self.updated = now
    if self.tokens >= 1.0:
        self.tokens -= 1.0
        return True
    return False
```

### 2.5 房间切换：先离开、再进入、双广播

切换房间不是简单改一个字段，还需要同步数据库成员关系并通知两个房间：

```python
def _switch_room(self, session, room_id, room_name):
    if session.room_id == room_id and session.room_name == room_name:
        return
    old_id, old_name = session.room_id, session.room_name
    if old_id is not None and session.user_id is not None:
        self.storage.leave_room(old_id, session.user_id)
        self._system_event(old_id, old_name, f"{session.nickname} 离开了房间", ...)
    session.room_id, session.room_name = room_id, room_name
    if session.user_id is not None:
        self.storage.join_room(room_id, session.user_id)
        self._system_event(room_id, room_name, f"{session.nickname} 进入了房间", ...)
```

**为什么先 leave 再 join：** `room_members` 表的主键是 `(room_id, user_id)`，如果只插入新房间不删除旧房间，房间人数会虚高，`/who` 也会出现跨房间成员。

### 2.6 退出与统一清理

`/quit` 只负责回 `quit_ack` 并返回 False 结束读循环，真正的清理在 `finally` 中执行一次：

```python
def _cleanup(self, session):
    if session.cleaned:
        return
    session.cleaned = True
    try:
        self._discard_upload(session)
        if session.logged_in and session.room_id is not None:
            self.storage.leave_room(room_id, session.user_id)
            self._system_event(..., f"{session.nickname} 离开了聊天室", ..., exclude=session)
    finally:
        self.registry.remove(session)
        session.close()
```

**`cleaned` 标志是关键：** 正常退出、对端断开、异常抛出三条路径都会走到 `finally`，必须保证离开通知只广播一次。

### 2.7 昵称：默认值、迁移与寻址

昵称默认等于用户名，因此旧测试全部无需修改；数据库通过幂等迁移补列：

```python
def _migrate(self):
    columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(users)")}
    if "nickname" not in columns:
        self._conn.execute("ALTER TABLE users ADD COLUMN nickname TEXT NOT NULL DEFAULT ''")
    self._conn.execute("UPDATE users SET nickname = username WHERE nickname = ''")
    self._conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_users_nickname ON users(nickname COLLATE NOCASE)")
```

私聊寻址采用“用户名优先、昵称兜底”，避免昵称与用户名撞车时投递歧义：

```python
target = self.registry.find_by_username(to) or self.registry.find_by_nickname(to)
```

### 2.8 文件分块上传

上传分三步：`file_begin` 建缓冲，`file_chunk` 按序号追加，`file_end` 校验并落盘。

```python
if seq != pending.expected_seq:
    raise StorageError(f"分块序号错误，期望 {pending.expected_seq}", "FILE_STATE")
if len(chunk) > FILE_CHUNK_BYTES:
    raise StorageError("分块超过大小上限", "FILE_TOO_LARGE")
if len(pending.buffer) + len(chunk) > pending.size:
    raise StorageError("数据超出声明大小", "FILE_STATE")
pending.buffer.extend(chunk)
pending.expected_seq += 1
```

结束时的完整性校验：

```python
if len(pending.buffer) != pending.size:
    raise StorageError("文件数据不完整", "FILE_STATE")
digest = hashlib.sha256(pending.buffer).hexdigest()
if not hmac.compare_digest(digest, pending.sha256):
    raise StorageError("文件校验失败", "FILE_STATE")
stored_name = f"{uuid.uuid4().hex}_{pending.name}"
```

**安全点：** 落盘名用 UUID 前缀，原始文件名只保留在经过 `sanitize_filename` 清理后的部分，防止 `../../etc/passwd` 这类路径穿越；校验用 `hmac.compare_digest` 做常量时间比较。

### 2.9 下载：服务端连推与客户端状态机

下载不是一问一答：`file_get` 之后服务端连续推送 `file_download_begin`、多个 `file_chunk`、`file_download_end`。客户端用字典维护每个文件的下载状态：

```python
def _receive_download_chunk(self, frame):
    state = self.downloads.get(frame.get("file_id"))
    if state is None:
        return
    if frame.get("seq") != state["seq"]:
        self.downloads.pop(file_id, None)
        self.print_async("下载分块序号错误，已中止。", "red")
        return
    state["buffer"].extend(base64.b64decode(frame.get("data", ""), validate=True))
    state["seq"] += 1
```

结束时重新计算 sha256，只有一致才写盘，否则丢弃：

```python
digest = hashlib.sha256(data).hexdigest()
if digest != state["sha256"]:
    self.print_async("下载校验失败（sha256 不一致），未保存。", "red")
    return
target = Path(self.download_dir).expanduser() / _safe_save_name(state["name"])
target.write_bytes(data)
```

**为什么客户端也要校验：** 服务端写入磁盘后文件可能被外部改动，传输过程也可能被截断；客户端保存前再算一次，才能保证“下载到的文件就是发送方上传的文件”。

---

## 第三章 问题解决

### 3.1 人工修改内容

AI 生成初稿后，人工修改主要分两类：**需求层面的调整**和**代码层面的修正**。

| 修改项 | 原始方案 | 修改后 | 原因 |
|---|---|---|---|
| 私聊语义 | 在线投递 + 离线入库补投 | 仅在线投递，离线返回 `TARGET_OFFLINE` | 用户明确选择，避免离线队列与“已读”语义膨胀 |
| 文件存储 | 数据库 BLOB 或落盘二选一 | 1 MiB 上限 + `data/uploads/` 落盘，数据库只存元数据 | 用户选择，便于查看与大文件备份 |
| 房间消息限流 | 与普通命令共用 20/10 | 独立令牌桶 100/50 | 连续消息演示会被原阈值误伤 |
| 文件分块限流 | 无独立配额 | 独立令牌桶 600/300 | 1 MiB 文件约 256 块，普通配额必然触发 |
| 昵称展示 | 直接用账号名 | 独立昵称字段，默认等于账号名 | 满足“昵称”拓展要求，同时保持登录兼容 |
| 成员关系生命周期 | 长期保留 | 服务端启动时清空 `room_members` | 房间人数应反映当前在线，异常退出会残留 |
| 密码校验 | 登录时也校验密码格式 | 只校验长度上限，失败统一 `BAD_CREDENTIALS` | 避免通过错误码区分用户是否存在 |

### 3.2 错误排查记录

#### 3.2.1 客户端一启动就“等待 register 响应超时”

- **现象：** 服务端日志显示连接建立，但客户端 10 秒后报超时；服务端冒烟测试却全部通过。
- **排查：** 先用原始 socket 客户端手工注册，正常返回 `register_ok`，说明服务端没问题；再读客户端 `main()`，发现 `authenticate()` 在 `client.start()` 之前执行。
- **根因：** `request()` 依赖接收线程把响应放进 pending 表；接收线程还没启动，响应永远无人读取。
- **修复：** 把 `client.start()` 移到认证之前，删除后面重复的调用。
- **验证：** 双客户端端到端脚本 8/8 通过。

#### 3.2.2 上传 100 KiB 文件被 `RATE_LIMITED` 打断

- **现象：** `/send` 执行到一半输出“错误[RATE_LIMITED]”，随后“上传中断”。
- **排查：** 数了一下分块数：100 KiB / 4 KiB = 25 块，加上 begin/end 共 27 帧；而普通令牌桶容量只有 20。
- **根因：** 所有命令共用一个令牌桶，没有考虑文件分块的突发量。
- **修复：** 新增 `file_bucket`（600/300），按命令前缀选择令牌桶。
- **验证：** 同一脚本上传成功，100 KiB 文件下载后 sha256 一致。

#### 3.2.3 `--port 0` 被参数校验拒绝

- **现象：** 集成测试用 `--port 0` 让系统分配端口，服务端直接打印“端口非法: 0”并退出。
- **根因：** 校验写成了 `1 <= port <= 65535`，而 0 在 `bind` 语义里表示“由系统选择空闲端口”。
- **修复：** 改为 `0 <= port <= 65535`，并在绑定后记录 `bound_port` 供测试读取。
- **验证：** 所有集成测试改用随机端口，避免端口冲突导致的偶发失败。

#### 3.2.4 集成测试对 `/who` 的错误假设

- **现象：** `test_who_remains_room_scoped` 期望只返回自己，实际返回两个人。
- **排查：** 测试里第二个用户登录后仍停留在 `lobby`，而 `/who` 本来就是房间级列表。
- **修复：** 让第二个用户先创建并进入另一个房间，再断言 `who` 只包含当前房间成员。
- **教训：** 断言失败不一定是代码错，也可能是测试对业务语义理解错；先确认语义，再改实现。

#### 3.2.5 schema 迁移的索引顺序

- **风险：** 最初想在 `schema.sql` 里直接 `CREATE UNIQUE INDEX ... (nickname)`，但旧库没有该列，`executescript` 会先执行建索引语句而失败。
- **处理：** 把索引创建移到 `storage._migrate()`：先 `PRAGMA table_info` 检查列，缺列则 `ALTER TABLE`，回填后再建索引。
- **验证：** 手工构造一个 v1 旧库（无 nickname 列），用新代码打开：昵称自动回填为用户名、登录正常、`schema_meta.version` 变为 2。

### 3.3 仍不理解或未验证的问题

1. **真实终端下的提示符重绘。** 交互模式用 `readline.redisplay()` 在收到消息后重绘输入行，但在 macOS 的 libedit 上，长时间输入、粘贴多行、窗口缩放时的表现没有系统验证；非交互管道测试覆盖不到这一层。
2. **SQLite 单连接 + RLock 的并发上限。** 当前所有读写串行化，5 个客户端没问题；几十个客户端同时发消息时，锁竞争会成为瓶颈，具体拐点没有压测。
3. **限流阈值是否合理。** 100/50 与 600/300 是按“能通过演示”倒推的，不是基于真实用户行为统计；可能存在“正常用户被限”或“恶意用户仍可刷屏”的两端问题。
4. **文件上传的内存占用。** 每个进行中的上传在内存里保留完整文件（上限 1 MiB），并发上传数没有全局上限，极端情况下内存会随连接数增长。
5. **局域网真实网络表现。** 只验证了本机回环；跨机时的延迟、丢包、防火墙、Wi-Fi 客户端隔离都未实测，启动横幅探测到的 `172.20.0.1` 也可能是虚拟网卡而非 Wi-Fi 地址。

---

## 第四章 验收问题

### 4.1 为什么服务端必须先启动？

TCP 连接需要目标主机在目标端口上处于**监听状态**。客户端调用 `connect()` 时，内核发送 SYN；如果目标端口没有进程监听，内核会回 RST，客户端立即得到“连接被拒绝”。

服务端必须先执行 `bind()` + `listen()`，内核才会为该端口维护连接队列并接受 SYN。项目里客户端在 `main()` 中捕获这个错误：

```python
try:
    client = ChatClient(args.host, args.port)
except OSError as exc:
    print(f"连接服务端失败: {exc}", file=sys.stderr)
    print("请确认服务端已启动，并检查地址与端口。", file=sys.stderr)
    return 1
```

顺序反过来（先客户端后服务端）时，客户端不会“排队等待”，而是直接失败退出；这是 TCP 与消息队列的一个重要区别。

### 4.2 bind、listen、accept、connect 分别做什么？

| 调用 | 所属 | 作用 | 本项目位置 |
|---|---|---|---|
| `bind()` | 服务端 | 把套接字绑定到本地 IP 和端口，声明“我在这个地址提供服务” | `server.serve_forever()` |
| `listen()` | 服务端 | 把主动套接字转为被动监听套接字，并设置已完成连接队列长度（backlog=64） | `server.serve_forever()` |
| `accept()` | 服务端 | 从已完成连接队列取出一个连接，返回**新的**已连接套接字和客户端地址；监听套接字继续监听 | `server.serve_forever()` 主循环 |
| `connect()` | 客户端 | 发起三次握手，成功后返回，之后可收发数据 | `ChatClient.__init__` 中的 `socket.create_connection` |

对应代码：

```python
# 服务端
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind((self.host, self.port))
sock.listen(64)
while not self._stop.is_set():
    conn, addr = sock.accept()          # 阻塞，直到有新连接
    thread = threading.Thread(target=self._handle_client, args=(session,))
    thread.start()

# 客户端
self.sock = socket.create_connection((host, port), timeout=connect_timeout)
```

**关键点：** `accept()` 返回的是新套接字，原监听套接字不参与数据传输；这样监听循环可以继续接受下一个客户端。

### 4.3 为什么字符串需要编码？

TCP 只传输**字节**，不传输字符。Python 的 `str` 是 Unicode 码点序列，必须按某种编码（本项目统一 UTF-8）转成 `bytes` 才能发送：

```python
line = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
data = line.encode("utf-8")        # 发送前编码
```

接收方必须用相同编码解码，否则中文会乱码，甚至抛出 `UnicodeDecodeError`：

```python
try:
    text = raw.decode("utf-8")     # 接收后解码
except UnicodeDecodeError as exc:
    raise BadFrame("帧不是合法 UTF-8") from exc
```

**为什么不用默认编码：** Python 的默认编码依赖平台和 locale，发送端与接收端可能不一致；显式指定 UTF-8 才能保证中文、emoji 等字符稳定传输。项目还用 `ensure_ascii=False`，让中文以原始 UTF-8 字节传输，而不是 `\uXXXX` 转义，便于抓包排查。

### 4.4 recv 返回什么类型？

`recv()` 返回 **`bytes`**（Python 3），不是 `str`：

```python
data = conn.recv(4096)
if not data:               # 返回 b"" 表示对端已关闭连接
    break
```

它有三个必须注意的特性：

1. **不保证一次收到完整消息。** 可能只收到半条 JSON，需要 `FrameDecoder` 累积。
2. **不保证一条消息只占一次 recv。** 可能一次收到多条消息，需要循环切分。
3. **返回长度不超过参数。** `recv(4096)` 最多 4096 字节，长消息需要多次读取。

本项目正是基于这三点实现了分帧器：`decoder.feed(data)` 返回“本次能解析出的全部完整帧”，未完成部分留在缓冲区。

### 4.5 多客户端为什么需要线程或异步处理？

`accept()` 会阻塞，`recv()` 也会阻塞。如果服务端只有一个线程：

- 第一个客户端连上后，服务端阻塞在它的 `recv()` 上；
- 第二个客户端虽然能被内核接受进队列，但程序永远不会回到 `accept()`；
- 第一个客户端发消息时，服务端也无法同时处理其他人的消息，更无法广播。

所以项目采用“**每连接一个线程**”：

```python
conn, addr = sock.accept()
session = ClientSession(conn, addr, self.max_frame_bytes)
self.registry.add(session)
threading.Thread(target=self._handle_client, args=(session,), daemon=True).start()
```

每个线程独立阻塞在自己的 `recv()` 上，互不影响。代价是共享状态（会话表、数据库、房间成员）需要加锁：

- `SessionRegistry` 用 `RLock` 保护在线会话集合；
- `Storage` 用 `RLock` 串行化 SQLite 访问；
- 每条连接有独立发送锁，防止多线程交叉写出。

另一种方案是 `asyncio`：单线程事件循环 + 非阻塞 IO，避免线程切换开销。本项目选择线程，是因为“accept + 每连接线程”的状态流更直观，便于教学演示和排错；在几十个客户端的规模下，线程完全够用。

---

## 第五章 项目展示

### 5.1 项目文件结构

```text
chatroom/
├── protocol.py          # 分帧、编码、错误码、常量
├── storage.py           # SQLite、密码哈希、用户/房间/消息/文件
├── server.py            # 监听、会话、广播、私聊、昵称、文件、限流
├── client.py            # 终端交互、命令、接收线程、下载状态
├── schema.sql           # 建表 DDL（v2）
├── chatroom.db          # 运行后生成（被 gitignore）
├── data/uploads/        # 文件落盘目录（运行后生成）
├── tests/
│   ├── test_protocol.py
│   ├── test_storage.py
│   ├── test_integration.py
│   └── test_extended.py
├── scripts/
│   ├── demo_local.sh
│   └── run_tests.sh
└── docs/
    ├── protocol.md
    ├── data-model.md
    └── context/ ...
```

### 5.2 启动命令

```bash
# 终端 1：服务端
python3 server.py --host 127.0.0.1 --port 9000

# 终端 2：用户 alice（首次注册）
python3 client.py --port 9000 --user alice --register

# 终端 3：用户 bob
python3 client.py --port 9000 --user bob --register

# 运行全部测试
bash scripts/run_tests.sh
```

局域网演示：

```bash
python3 server.py --host 0.0.0.0 --port 9000
python3 client.py --host 192.168.1.10 --port 9000 --user alice
```

### 5.3 运行界面（真实输出）

以下输出由 2026-11-25 的真实运行产生（非交互管道模式，因此不显示颜色）。

**服务端启动：**

```text
聊天室服务端已启动，监听 127.0.0.1:61505
数据库: /tmp/tmp9obd7n1f/demo.db
客户端示例: python3 client.py --host 127.0.0.1 --port 61505
```

**用户 alice：**

```text
注册成功。
输入 /help 查看命令；直接输入文字发送到当前房间。
[lobby] alice> [lobby] * bob 进入了房间
全站在线(2): alice@lobby、bob@lobby
[lobby] alice> 昵称已改为: 小明
[lobby] 小明> [lobby] * alice 改名为 小明
[lobby] 小明: 大家好，这是中文消息
已发送 #4
[lobby] 小明> [私聊] bob → 你: 这是私聊内容
[文件] 小明 分享了 demo.txt（74 字节，id=1），用 /get 1 下载
已上传 demo.txt（id=1，74 字节）
[lobby] 小明> 正在结束会话...
```

**用户 bob：**

```text
注册成功。
输入 /help 查看命令；直接输入文字发送到当前房间。
[lobby] bob> [lobby] * alice 改名为 小明
[lobby] 在线: bob、小明
[lobby] bob> [lobby] 小明: 大家好，这是中文消息
已私聊 小明
[lobby] bob> [文件] 小明 分享了 demo.txt（74 字节，id=1），用 /get 1 下载
[lobby] 共享文件 1 个：
  #1 demo.txt（74 字节）by 小明
[lobby] bob> 正在请求文件 #1 ...
[lobby] bob> 开始下载 demo.txt（74 字节）...
已保存 /tmp/tmp9obd7n1f/demo.txt（74 字节，sha256 校验通过）
[lobby] * 小明 离开了聊天室
正在结束会话...
```

**交互模式说明：** 在真实终端（TTY）中，提示符为 `[房间] 昵称>`，消息带颜色（系统消息黄色、私聊品红、文件绿色），收到消息时会重绘输入行，不打断正在输入的内容。管道模式下不启用颜色和重绘，所以上面的输出是连续的文本流。

### 5.4 测试运行

```text
$ bash scripts/run_tests.sh
...
Ran 113 tests in 11.5s

OK
```

测试分布：

| 文件 | 数量 | 覆盖 |
|---|---:|---|
| `tests/test_protocol.py` | 35 | 编码、解码、半包/粘包、超长帧、坏帧 |
| `tests/test_storage.py` | 39 | 注册、登录、房间、消息、持久化、并发 |
| `tests/test_integration.py` | 21 | 真实服务端：广播、私聊、房间、退出、异常、端口占用、并发 |
| `tests/test_extended.py` | 18 | 全站列表、连续消息、昵称、文件传输 |

### 5.5 功能清单

| 功能 | 命令或触发 | 状态 |
|---|---|---|
| 服务端监听 | `python3 server.py --host --port` | 已实现 |
| 注册 / 登录 | 启动时交互，或 `--register` | 已实现 |
| 房间群聊广播 | 直接输入文字 | 已实现 |
| 发送确认 | 自动返回 `msg_ack` | 已实现 |
| 私聊 | `/msg <用户> <内容>` | 已实现（仅在线） |
| 多房间 | `/rooms /create /join /leave` | 已实现 |
| 在线列表 | `/who`（房间）、`/users`（全站） | 已实现 |
| 昵称 | `/nick <新昵称>` | 已实现 |
| 历史消息 | `/history [条数]` | 已实现 |
| 文件传输 | `/send`、`/files`、`/get` | 已实现（≤1 MiB） |
| 正常退出 | `/quit` | 已实现 |
| 异常处理 | 断线、坏帧、超长帧、端口占用 | 已实现 |

---

## 附录 全部代码

### 附录 A　protocol.py（243 行）

协议层：编码、解码、分帧、错误码与常量。

```python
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
```

### 附录 B　storage.py（495 行）

存储层：SQLite、密码哈希、用户/房间/消息/文件元数据。

```python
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
```

### 附录 C　server.py（1114 行）

服务端：监听、会话、广播、私聊、昵称、文件传输、限流。

```python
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
                self._system_event(
                    room_id,
                    room_name,
                    f"{session.nickname} 离开了聊天室",
                    session.user_id,
                    exclude=session,
                )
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
```

### 附录 D　client.py（725 行）

客户端：连接、认证、命令解析、接收线程、文件下载。

```python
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
```

### 附录 E　schema.sql（65 行）

建表 DDL（schema v2）。

```sql
-- 聊天室数据库结构（版本 1）
-- 与 docs/data-model.md 保持同步；本文件由 storage.py 在启动时执行，必须幂等。

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    nickname      TEXT    NOT NULL DEFAULT '',
    password_hash BLOB    NOT NULL,
    salt          BLOB    NOT NULL,
    iterations    INTEGER NOT NULL,
    created_at    TEXT    NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS rooms (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    owner_id   INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS room_members (
    room_id   INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    joined_at TEXT    NOT NULL,
    PRIMARY KEY (room_id, user_id)
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id    INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    sender_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    kind       TEXT    NOT NULL CHECK (kind IN ('room', 'system')),
    content    TEXT    NOT NULL,
    created_at TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_room_id ON messages(room_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_room_members_user ON room_members(user_id);

CREATE TABLE IF NOT EXISTS files (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id       INTEGER NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    sender_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    original_name TEXT    NOT NULL,
    stored_name   TEXT    NOT NULL UNIQUE,
    size          INTEGER NOT NULL,
    sha256        TEXT    NOT NULL,
    created_at    TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_files_room_id ON files(room_id, id DESC);

INSERT OR IGNORE INTO schema_meta(key, value) VALUES ('version', '1');

INSERT OR IGNORE INTO rooms(name, owner_id, created_at)
VALUES ('lobby', NULL, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'));
```

### 附录 F　tests/test_protocol.py（199 行）

协议单元测试（35 个）。

```python
"""protocol.py 的单元测试：编码、解码、分帧、错误处理。"""

from __future__ import annotations

import json
import unittest

from protocol import (
    DEFAULT_HISTORY_LIMIT,
    ERROR_CODES,
    MAX_FRAME_BYTES,
    BadFrame,
    FrameDecoder,
    FrameTooLarge,
    decode_line,
    encode_frame,
    make_error,
    make_frame,
)


class EncodeFrameTests(unittest.TestCase):
    def test_roundtrip_chinese(self) -> None:
        payload = {"type": "room_msg", "content": "大家好，这是中文"}
        data = encode_frame(payload)
        self.assertEqual(decode_line(data), payload)

    def test_chinese_not_ascii_escaped(self) -> None:
        data = encode_frame({"type": "room_msg", "content": "你好"})
        self.assertIn("你好".encode("utf-8"), data)
        self.assertNotIn(b"\\u4f60", data)

    def test_ends_with_single_newline(self) -> None:
        data = encode_frame({"type": "ping"})
        self.assertTrue(data.endswith(b"\n"))
        self.assertFalse(data.endswith(b"\n\n"))
        self.assertNotIn(b"\n", data[:-1])

    def test_compact_separators(self) -> None:
        data = encode_frame({"type": "ping", "rid": "1"})
        self.assertNotIn(b", ", data)
        self.assertNotIn(b": ", data)

    def test_oversized_encode_raises(self) -> None:
        with self.assertRaises(FrameTooLarge):
            encode_frame({"type": "room_msg", "content": "x" * (MAX_FRAME_BYTES + 1)})

    def test_non_dict_raises(self) -> None:
        with self.assertRaises(BadFrame):
            encode_frame(["not", "a", "dict"])  # type: ignore[arg-type]

    def test_nested_values_preserved(self) -> None:
        payload = {
            "type": "room_list_ok",
            "rid": "7",
            "rooms": [{"name": "lobby", "members": 2}],
            "ok": True,
        }
        self.assertEqual(decode_line(encode_frame(payload)), payload)


class DecodeLineTests(unittest.TestCase):
    def test_empty_line_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b"\n")

    def test_whitespace_only_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b"   \n")

    def test_invalid_json_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b"not json at all\n")

    def test_top_level_array_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b'[{"type":"ping"}]\n')

    def test_missing_type_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b'{"content":"hi"}\n')

    def test_type_not_string_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b'{"type":123}\n')

    def test_blank_type_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b'{"type":"   "}\n')

    def test_non_utf8_raises(self) -> None:
        with self.assertRaises(BadFrame):
            decode_line(b'{"type":"ping","content":"\xff\xfe"}\n')

    def test_crlf_tolerated(self) -> None:
        self.assertEqual(decode_line(b'{"type":"ping"}\r\n'), {"type": "ping"})

    def test_surrounding_whitespace_ok(self) -> None:
        self.assertEqual(decode_line(b'  {"type":"ping"}  \n'), {"type": "ping"})

    def test_embedded_newline_in_value(self) -> None:
        raw = json.dumps({"type": "room_msg", "content": "第一行\n第二行"}).encode()
        self.assertEqual(decode_line(raw + b"\n")["content"], "第一行\n第二行")


class FrameDecoderTests(unittest.TestCase):
    def test_single_frame(self) -> None:
        decoder = FrameDecoder()
        frames = decoder.feed(encode_frame({"type": "ping"}))
        self.assertEqual(frames, [{"type": "ping"}])
        self.assertEqual(decoder.pending_bytes, 0)

    def test_multiple_frames_in_one_chunk(self) -> None:
        decoder = FrameDecoder()
        chunk = encode_frame({"type": "a"}) + encode_frame({"type": "b"})
        self.assertEqual([f["type"] for f in decoder.feed(chunk)], ["a", "b"])

    def test_partial_frame_across_chunks(self) -> None:
        decoder = FrameDecoder()
        data = encode_frame({"type": "room_msg", "content": "你好世界"})
        cut = len(data) // 2
        self.assertEqual(decoder.feed(data[:cut]), [])
        self.assertGreater(decoder.pending_bytes, 0)
        self.assertEqual(decoder.feed(data[cut:])[0]["content"], "你好世界")
        self.assertEqual(decoder.pending_bytes, 0)

    def test_mixed_complete_and_partial(self) -> None:
        decoder = FrameDecoder()
        full = encode_frame({"type": "a"})
        partial = encode_frame({"type": "b"})[:5]
        self.assertEqual([f["type"] for f in decoder.feed(full + partial)], ["a"])
        rest = encode_frame({"type": "b"})[5:]
        self.assertEqual([f["type"] for f in decoder.feed(rest)], ["b"])

    def test_crlf_frames(self) -> None:
        decoder = FrameDecoder()
        frames = decoder.feed(b'{"type":"a"}\r\n{"type":"b"}\r\n')
        self.assertEqual([f["type"] for f in frames], ["a", "b"])

    def test_exact_limit_accepted(self) -> None:
        base = b'{"type":"a","content":""}'
        padding = MAX_FRAME_BYTES - len(base)
        line = b'{"type":"a","content":"' + b"x" * padding + b'"}'
        self.assertEqual(len(line), MAX_FRAME_BYTES)
        self.assertEqual(FrameDecoder().feed(line + b"\n")[0]["type"], "a")

    def test_oversized_line_with_newline_raises(self) -> None:
        line = b'{"type":"a","content":"' + b"x" * (MAX_FRAME_BYTES + 1) + b'"}\n'
        with self.assertRaises(FrameTooLarge):
            FrameDecoder().feed(line)

    def test_oversized_without_newline_raises(self) -> None:
        with self.assertRaises(FrameTooLarge):
            FrameDecoder().feed(b"x" * (MAX_FRAME_BYTES + 1))

    def test_bad_frame_propagates(self) -> None:
        with self.assertRaises(BadFrame):
            FrameDecoder().feed(b"oops\n")

    def test_empty_feed(self) -> None:
        self.assertEqual(FrameDecoder().feed(b""), [])

    def test_reset_clears_buffer(self) -> None:
        decoder = FrameDecoder()
        decoder.feed(b'{"type":"a"}')
        self.assertGreater(decoder.pending_bytes, 0)
        decoder.reset()
        self.assertEqual(decoder.pending_bytes, 0)


class ErrorFrameTests(unittest.TestCase):
    def test_make_frame_puts_type_first(self) -> None:
        payload = make_frame("ping", rid="1")
        self.assertEqual(list(payload)[0], "type")

    def test_make_error_default_message(self) -> None:
        err = make_error("ROOM_NOT_FOUND")
        self.assertEqual(err["type"], "error")
        self.assertEqual(err["code"], "ROOM_NOT_FOUND")
        self.assertEqual(err["message"], ERROR_CODES["ROOM_NOT_FOUND"])
        self.assertNotIn("rid", err)

    def test_make_error_with_rid(self) -> None:
        self.assertEqual(make_error("BAD_FRAME", rid="9")["rid"], "9")

    def test_unknown_code_fallback(self) -> None:
        self.assertEqual(make_error("SOMETHING_NEW")["message"], "未知错误")

    def test_all_error_codes_have_messages(self) -> None:
        for code, text in ERROR_CODES.items():
            self.assertTrue(text, f"{code} 缺少说明")

    def test_history_defaults_sane(self) -> None:
        self.assertGreater(DEFAULT_HISTORY_LIMIT, 0)
        self.assertLessEqual(DEFAULT_HISTORY_LIMIT, 100)


if __name__ == "__main__":
    unittest.main()
```

### 附录 G　tests/test_storage.py（295 行）

存储单元测试（39 个）。

```python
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
```

### 附录 H　tests/test_integration.py（469 行）

真实服务端集成测试（21 个）。

```python
"""集成测试：启动真实服务端进程，用原始 socket 协议客户端验证行为。

覆盖：认证、广播、私聊、房间隔离、历史、退出、异常断开、超长帧、
坏帧、端口占用、并发广播，以及一次 CLI 子进程回归。
"""

from __future__ import annotations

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
        self.proc = subprocess.Popen(
            command,
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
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
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue("端口" in proc.stderr or "启动失败" in proc.stderr, proc.stderr)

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
            bufsize=1,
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
```

### 附录 I　tests/test_extended.py（328 行）

拓展功能集成测试（18 个）。

```python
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
```

### 附录 J　scripts/run_tests.sh（5 行）

全量测试入口。

```bash
#!/usr/bin/env bash
# 运行全部测试（协议、存储、集成）。
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -v
```

### 附录 K　scripts/demo_local.sh（28 行）

本机演示脚本。

```bash
#!/usr/bin/env bash
# 一键启动本机演示：服务端 + 两个客户端命令提示。
# 用法：scripts/demo_local.sh [端口]
set -euo pipefail
cd "$(dirname "$0")/.."

PORT="${1:-9000}"
DB="${DB:-chatroom.db}"

echo "启动聊天室服务端 127.0.0.1:${PORT}（数据库: ${DB}）"
python3 server.py --host 127.0.0.1 --port "${PORT}" --db "${DB}" &
SERVER_PID=$!
trap 'kill "${SERVER_PID}" 2>/dev/null || true' EXIT

sleep 1
cat <<EOF

服务端已启动。请另开两个终端，分别执行：

  python3 client.py --port ${PORT} --user alice --register
  python3 client.py --port ${PORT} --user bob --register

进入后可直接输入中文消息；用 /help 查看命令，/quit 退出。
按 Ctrl+C 结束服务端。

EOF

wait "${SERVER_PID}"
```

### 附录 L　tests/__init__.py（1 行）

测试包标记。

```python
"""测试包：协议、存储与集成测试。"""
```

---

**代码统计：** 核心 Python 代码 2577 行，建表脚本 65 行，测试 1291 行，Shell 脚本 33 行，合计约 3966 行（不含文档）。

