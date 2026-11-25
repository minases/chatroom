# 通信协议规范

> 版本：1.0（2026-11-25，M0 定稿）  
> 状态：实现中；协议变化必须先修订本文件并同步 `protocol.py` 常量。

## 1. 传输与分帧

- TCP 长连接，二进制安全，两端均按 UTF-8 编解码。
- 每条消息是一行 JSON，行尾一个 `\n`（`\r\n` 在解码时容忍并去除）。
- 单帧最大 8192 字节（不含换行）。超限时服务端回 `FRAME_TOO_LARGE` 并关闭连接；客户端收到后提示并退出。
- 单条消息正文最大 4000 字节（UTF-8），为广播帧的元数据预留空间；超出返回 `INVALID_ARGUMENT`。
- 解码采用累积缓冲区：按 `\n` 切分，剩余部分保留等待下一次 `recv`，因此支持半包与粘包。
- JSON 顶层必须是对象；`type` 必须是非空字符串；其余字段按键取值并做类型校验。
- 非法帧（非 UTF-8、非 JSON、顶层非对象、缺 `type`）返回 `BAD_FRAME` 并立即断开连接，避免对端持续发送垃圾帧。

## 2. 请求帧

| type | 字段 | 说明 |
|---|---|---|
| `register` | `username`, `password` | 注册；成功后不自动登录 |
| `login` | `username`, `password` | 登录；成功后自动进入 `lobby` |
| `logout` | — | 退出登录，保留连接 |
| `room_list` | — | 房间列表与人数 |
| `room_create` | `name` | 创建房间并加入 |
| `room_join` | `name` | 加入房间并切换 |
| `room_leave` | `name` | 离开房间（不在该房间返回错误） |
| `room_msg` | `content` | 向当前房间发送消息 |
| `dm` | `to`, `content` | 私聊，仅在线投递 |
| `history` | `limit`（可选，默认 20，上限 100） | 当前房间最近消息 |
| `who` | — | 当前房间在线成员 |
| `users` | — | 全站在线用户及所在房间 |
| `nick` | `nickname` | 修改昵称，全站唯一 |
| `ping` | — | 心跳，回 `pong` |
| `quit` | — | 结束会话 |

所有请求可带 `rid`（字符串，客户端生成），服务端在对应响应中原样带回，便于客户端关联请求与响应。

## 3. 响应帧

| type | 字段 | 触发 |
|---|---|---|
| `register_ok` | `rid` | 注册成功 |
| `login_ok` | `rid`, `user_id`, `username`, `nickname`, `room` | 登录成功 |
| `logout_ok` | `rid` | 退出登录成功 |
| `room_list_ok` | `rid`, `rooms`（数组：`name`, `members`） | 房间列表 |
| `room_ok` | `rid`, `room`, `action`（`create`/`join`/`leave`） | 房间操作成功 |
| `msg_ack` | `rid`, `msg_id`, `room` | 房间消息已入库并广播 |
| `dm_ok` | `rid`, `to` | 私聊已投递 |
| `history_ok` | `rid`, `room`, `messages`（数组：`id`, `sender`, `content`, `ts`, `kind`） | 历史查询 |
| `who_ok` | `rid`, `room`, `users`（昵称数组） | 成员列表 |
| `users_ok` | `rid`, `total`, `users`（数组：`username`, `nickname`, `room`） | 全站在线列表 |
| `nick_ok` | `rid`, `nickname` | 改名成功 |
| `pong` | `rid` | 心跳响应 |
| `quit_ack` | `rid` | 退出确认（尽力而为） |
| `message` | `room`, `sender`, `content`, `msg_id`, `ts` | 房间广播（含发送方） |
| `system` | `room`, `content`, `ts` | 系统事件（进入/离开） |
| `private_message` | `from`, `content`, `ts` | 收到私聊 |
| `error` | `rid`（可选）, `code`, `message` | 失败响应 |

- 注册时昵称默认等于用户名；`nick` 修改昵称后，`message.sender`、`system` 文案、`who`、`users` 都展示新昵称。
- 私聊 `dm.to` 先按用户名精确匹配，再按昵称匹配；`private_message.from` 展示发送者昵称。
- 广播帧 `message` 同时发给房间内所有在线成员（包含发送方），因此发送方既能收到自己的消息也能收到 `msg_ack`；客户端以 `msg_id` 去重展示。
`history_ok` 会按帧字节预算裁剪：请求条数只是上限，实际返回可能更少，始终保留最新的消息。
同一账号同一时刻只允许一个在线会话；重复登录返回 `ALREADY_LOGGED_IN`。该策略用于避免私聊投递目标歧义，属于实现级默认，后续如需多端登录须先修订本文件与 [DECISIONS](context/DECISIONS.md)。

## 4. 错误码

| code | 含义 |
|---|---|
| `BAD_FRAME` | 非法 JSON 或缺少 `type` |
| `FRAME_TOO_LARGE` | 单帧超过 8192 字节 |
| `AUTH_REQUIRED` | 未登录却执行需登录的命令 |
| `ALREADY_LOGGED_IN` | 已登录又执行 `login` |
| `BAD_CREDENTIALS` | 用户名或密码错误（不区分具体原因） |
| `USERNAME_TAKEN` | 注册时用户名已存在 |
| `INVALID_ARGUMENT` | 字段缺失、类型错误或为空 |
| `ROOM_NOT_FOUND` | 房间不存在 |
| `ROOM_EXISTS` | 房间名已存在 |
| `NOT_IN_ROOM` | 不在目标房间 |
| `TARGET_OFFLINE` | 私聊目标不在线 |
| `TARGET_NOT_FOUND` | 私聊目标用户不存在 |
| `RATE_LIMITED` | 单位时间消息过多 |
| `INTERNAL_ERROR` | 服务端内部错误（不泄露细节） |

## 5. 状态与超时

```text
连接建立（未认证）
  ├─ register → register_ok（仍未认证）
  ├─ login    → login_ok（已认证，自动进入 lobby）
  └─ 其他业务命令 → error(AUTH_REQUIRED)

已认证
  ├─ 房间命令、房间消息、私聊、历史、who
  ├─ logout → 回到未认证
  └─ quit   → quit_ack → 服务端清理 → 关闭连接
```

- 空闲超时：服务端 300 秒未收到任何帧则关闭连接；客户端 60 秒发送一次 `ping`。
- 客户端在发送 `quit` 后最多等待 2 秒接收 `quit_ack`，超时直接关闭套接字并退出。
- 服务端在客户端断开（EOF/异常）时执行与 `quit` 相同的清理流程，避免会话残留。

## 6. 限流

- 房间消息（`room_msg`）使用独立令牌桶：容量 100，速率 50 帧/秒，支持连续发送约 50–100 条的正常聊天。
- 文件分块（`file_*`）使用独立令牌桶：容量 600，速率 300 帧/秒，覆盖 1 MiB 文件约 256 块的上传。
- 其他命令使用普通令牌桶：容量 20，速率 10 帧/秒。
- 超限返回 `RATE_LIMITED`，不关闭连接；`ping` 与 `quit` 不计入限流。

## 7. 文件传输

### 7.1 上传流程

```text
→ file_begin {name, size, sha256}      ← file_begin_ok {upload_id}
→ file_chunk {upload_id, seq, data}    ← file_chunk_ok {seq, received}
   （按 seq 从 0 递增，逐块发送）
→ file_end {upload_id}                 ← file_ok {file_id, name, size, sha256}
                                       ← file_shared {file_id, name, size, sha256, from, ts}（房间广播，含发送方）
```

### 7.2 下载流程

```text
→ file_get {file_id}
← file_download_begin {file_id, name, size, sha256}
← file_chunk {file_id, seq, data} ...（服务端连续推送）
← file_download_end {file_id}
```

### 7.3 文件列表

```text
→ file_list {room?}                    ← file_list_ok {room, files:[{file_id, name, size, sha256, sender, ts}]}
```

### 7.4 限制与约定

| 项 | 约定 |
|---|---|
| 单文件大小 | 0 – 1 MiB（0 字节空文件允许） |
| 分块大小 | 原始 4 KiB，base64 编码后约 5.5 KiB，低于 8 KiB 帧上限 |
| 分块顺序 | `seq` 必须从 0 严格递增，乱序返回 `FILE_STATE` |
| 完整性 | `file_end` 时服务端重算 sha256，不一致返回 `FILE_STATE` 并丢弃 |
| 文件数量 | 每房间最多 100 个文件，超出返回 `FILE_STATE` |
| 并发上传 | 每个连接同时只允许 1 个未完成上传 |
| 上传超时 | 300 秒未完成自动丢弃 |
| 权限 | 只有当前房间成员可上传、下载、查看该房间文件 |
| 文件名 | 去掉路径成分，保留可打印字符，最长 100 字符 |
| 落盘 | 文件存于 `data/uploads/`，文件名由服务端 UUID 前缀生成，数据库只存元数据 |

文件相关错误码：`FILE_TOO_LARGE`、`FILE_NOT_FOUND`、`FILE_STATE`、`NOT_ROOM_MEMBER`。

## 8. 安全约定

- 密码只在 `register`/`login` 帧中出现，服务端不得记录明文。
- `error.message` 不包含堆栈或内部路径。
- 所有广播内容按原样 JSON 编码，客户端展示时不做二次解释。
- 文件下载只允许本房间成员，保存到磁盘前重新校验 sha256，并使用清理后的文件名避免路径穿越。
