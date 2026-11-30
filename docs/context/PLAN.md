# 开发计划

> 制定日期：2026-11-25  
> 状态：M0–M10 完成；M11 进行中（技术方案已冻结，GUI 与打包流水线实现中）
> 本文件是开发计划的唯一权威来源；产品范围以 [DECISIONS](DECISIONS.md) 为准，当前进展以 [NOW](NOW.md) 为准。

## 1. 完成定义

“初步开发”指交付一个可演示、可复现、有测试证据的第一版：

- 账号注册与登录（密码哈希存储）。
- 多聊天室：`lobby` 默认房间，创建、加入、离开、切换、房间列表。
- 房间群聊广播，并向发送方返回确认。
- 私聊，仅在线投递（目标离线返回 `TARGET_OFFLINE`）。
- SQLite 持久化：用户、房间、成员关系、房间消息与系统事件。
- `/quit` 正常退出：客户端进程结束、服务端会话移除、其他成员收到离开通知。
- 本机多客户端验收通过；局域网绑定可配置 `--host 0.0.0.0`。

不做：GUI、Web 端、TLS、Docker、离线私聊、消息撤回、文件传输、管理员权限体系。

## 2. 架构定稿

| 层 | 方案 |
|---|---|
| 传输 | TCP 长连接，`AF_INET`/`SOCK_STREAM`，`SO_REUSEADDR` |
| 分帧 | UTF-8 JSON Lines，单帧上限 8 KiB |
| 服务端并发 | 主线程 `accept` 循环 + 每连接一个 worker 线程 |
| 客户端并发 | 主线程负责 `input()`，接收线程负责 `recv()` 与渲染 |
| 共享状态 | `SessionRegistry`、`RoomManager`，各自 `RLock`；广播前复制快照 |
| 写出安全 | 每连接一把发送锁，保证帧不交叉 |
| 持久化 | `sqlite3` + WAL，`Storage` 单连接 + `RLock` |
| 鉴权 | 注册写库；PBKDF2-HMAC-SHA256；登录成功后才允许业务命令 |
| 退出 | `quit` → `quit_ack`（尽力而为）→ 服务端清理并广播 → 客户端 2 秒本地兜底 |

模块划分：

| 文件 | 职责 |
|---|---|
| `protocol.py` | 帧编码/解码、错误码、常量 |
| `storage.py` | SQLite 访问、密码哈希与校验 |
| `server.py` | 监听、会话、认证门禁、房间与消息分发 |
| `client.py` | 连接、登录交互、命令解析、接收线程与渲染 |
| `schema.sql` | 建表 DDL（幂等） |
| `tests/` | 协议、存储、集成单元测试 |

## 3. 里程碑

### M0 工程基线与决策冻结

- 产出：`DECISIONS.md` 追加 D-006–D-013；新增 `PLAN.md`、`docs/protocol.md`、`docs/data-model.md`、`schema.sql`、`.gitignore`；`PROJECT_INDEX.md` 与 `AGENTS.md` 增加路由；Git 初始化。
- 验收：目录骨架存在；文档相对链接全部可达；`git status` 干净。

### M1 协议层

- 产出：`protocol.py` 与 `tests/test_protocol.py`。
- 覆盖：中文、空内容、内嵌换行、超长帧、半包、粘包、坏 JSON、非 UTF-8、多帧粘连。
- 验收：`python3 -m unittest tests.test_protocol -v` 全部通过。

### M2 存储层

- 产出：`storage.py` 与 `tests/test_storage.py`。
- 覆盖：重复注册、大小写冲突、错误密码、房间重名、入房/离房、消息写入与历史排序、重连后数据仍在、`lobby` 种子幂等。
- 验收：`python3 -m unittest tests.test_storage -v` 全部通过。

### M3 服务端核心

- 产出：`server.py`。
- 内容：参数解析、监听与地址打印、会话注册、认证门禁、房间广播、私聊投递、离开清理、异常隔离、空闲超时、简单限流。
- 验收：三客户端手工会话通过；日志无未捕获异常。

### M4 客户端 CLI

- 产出：`client.py`。
- 内容：`--host/--port/--user`、注册/登录交互、接收线程、提示符重绘、`/help`、`/quit` 有限等待、服务端断开不卡死。
- 验收：双终端互发中文、私聊、切换房间、双方退出正常。

### M5 集成测试与本机验收

- 产出：`tests/test_integration.py`、`scripts/demo_local.sh`、`RUNBOOK.md` 实测记录。
- 覆盖：见第 4 节测试矩阵。
- 验收：`python3 -m unittest discover -s tests -v` 全部通过；本机验收清单逐条通过。

### M6 文档同步与收尾

- 产出：更新 `NOW.md`、`MAP.md`、`RISKS.md`、`README.md`、`RUNBOOK.md`、`PROJECT_INDEX.md`、`history/README.md`；可选 `scripts/demo_local.sh`。
- 验收：文档与代码一致；所有“待实现”替换为实测状态；未验证项明确保留。

## 4. 测试矩阵

| 维度 | 用例 |
|---|---|
| 帧 | 半包、粘包、超长、坏 JSON、内嵌换行、中文、空串 |
| 认证 | 注册、重复注册、大小写冲突、正确/错误密码、未登录发消息 |
| 房间 | 默认 lobby、创建、重名、加入不存在房间、离开、广播隔离、历史 |
| 私聊 | 在线投递、目标不存在、目标离线 |
| 退出 | `/quit`、对端 EOF、强制杀掉客户端、服务端重启后重连 |
| 并发 | 5 客户端同时广播 100 条，无丢失、发送方顺序正确 |
| 环境 | 端口占用、错误 host、局域网 IP 连接 |

## 5. 风险与对策

| 风险 | 对策 |
|---|---|
| 终端 `input()` 与接收线程刷屏冲突 | 接收消息时清行重绘提示符；登录阶段用 `getpass` |
| SQLite 并发写 | 单连接 + `RLock` + WAL；并发写测试 |
| 私聊离线语义膨胀 | D-010 已冻结为仅在线，离线统一返回 `TARGET_OFFLINE` |
| 会话残留 | `finally` 统一清理；退出与异常断开测试覆盖 |
| 环境差异 | 本轮已实测本机绑定与中文往返可用；局域网仍需真机，标记待核实 |
| 范围膨胀 | 严格按 D-004 与 D-010 冻结范围；新需求先进入 RISKS/NOW，不进入当前里程碑 |

## 6. 交付物

- 代码：`server.py`、`client.py`、`protocol.py`、`storage.py`、`schema.sql`。
- 测试：`tests/test_protocol.py`、`tests/test_storage.py`、`tests/test_integration.py`。
- 文档：`docs/protocol.md`、`docs/data-model.md`、`docs/context/PLAN.md` 及既有文档更新。
- 演示：`scripts/demo_local.sh`（本机一键起服务端与两个客户端）。
- 数据：运行后生成的 `chatroom.db`（不入库）。

## 7. 阶段推进规则

1. 每个里程碑结束必须运行对应测试，并把结果写入 [RUNBOOK](RUNBOOK.md) 的实测记录。
2. 每个里程碑结束更新 [NOW](NOW.md) 的当前状态表，再汇报。
3. 只有测试实际通过后，才允许把状态从“待核实”改为“已测试通过”。
4. 发现计划与用户确认的范围冲突时，先停下汇报，不自行扩大范围。

## 8. 第二阶段：拓展开发（M7–M10）

本阶段在初步开发（M0–M6）之上补齐拓展要求，范围由 [DECISIONS](DECISIONS.md) D-015–D-017 冻结。完成定义：9 项拓展要求均有可演示的实现与测试，全量回归通过，文档同步。

### M7 全站在线列表与限流调优

- 协议：新增 `users` → `users_ok {total, users:[{username, room}]}`；`who` 保持房间级。
- 服务端：`_on_users` 汇总全部已登录会话；`room_msg` 改用独立令牌桶（容量 40、速率 20/秒），其他命令维持 20/10。
- 客户端：新增 `/users` 命令。
- 测试：跨房间用户均出现在 `/users`；`/who` 仍只返回本房间；连续发送 50 条房间消息无丢失、无限流错误。
- 验收：`tests/test_extended.py` 全绿。

### M8 可改昵称

- 数据：schema v2，`users.nickname TEXT NOT NULL UNIQUE COLLATE NOCASE`；迁移用用户名回填，`schema_meta.version=2`。
- 协议：注册默认 `nickname=username`；`nick {nickname}` → `nick_ok`；`login_ok` 返回 `username` 与 `nickname`；重名返回 `NICKNAME_TAKEN`。
- 显示：广播 `sender`、`who`、`users`、系统消息使用昵称；私聊 `to` 先匹配用户名、再匹配昵称。
- 客户端：`/nick <新昵称>`。
- 测试：默认昵称、改名、重名拒绝、大小写、改名后广播与列表、按昵称私聊。
- 兼容：默认昵称等于用户名，M0–M6 的测试断言保持不变。

### M9 简易文件传输

- 数据：`files` 表；文件落盘 `data/uploads/`，UUID 命名防路径穿越。
- 协议：`file_begin`/`file_chunk`/`file_end`/`file_get`/`file_list` 及对应响应与房间广播 `file_shared`。
- 限制：单文件 1 MiB；块 4 KiB 原始；每房间 100 个文件；文件名 ≤ 100 字符且去路径；sha256 校验；仅本房间成员可上传下载。
- 服务端：内存分块缓冲，完成后落盘入库；断线或超时清理未完成上传。
- 客户端：`/send <路径>`、`/files`、`/get <id> [目录]`。
- 测试：往返一致性、中文文件名、空文件、超限拒绝、非成员禁止、错误序号、断线清理、并发上传。
- 验收：两终端互传文件并校验 sha256。

### M10 回归与文档

- 全量回归（预计 110+ 用例）。
- 更新 `PLAN`、`NOW`、`DECISIONS`、`RISKS`、`MAP`、`RUNBOOK`、`README`、`PROJECT_INDEX`、`protocol`、`data-model`。
- Git 提交并给出 9 项拓展要求的验收对照表。

## 9. 第三阶段：桌面 UI 与 Windows 单 EXE（M11）

目标是在不重写聊天室协议和业务核心的前提下，增加类似 QQ 的 Windows 桌面 UI，并交付仅支持 x64、无需安装 Python、通过一个 EXE 启动、运行数据独立的便携包。

当前状态：GUI 源码、打包配置与 Actions 流水线已完成；offscreen 冒烟 5/5、端到端 7/7。workflow 文件待推送（token 缺 `workflow` scope），Windows EXE 与实机验收未完成。

### M11.1 冻结 UI 技术方案（已完成）

- 已确认（2026-11-30）：GUI 框架 PySide6（D-020）；单 EXE 启动页双模式、数据目录为 EXE 同级 `data/`（D-021）；GitHub Actions `windows-latest` 构建（D-022）。
- 待实现时确认：窗口关闭语义、主题配色与图标、最小窗口尺寸、PySide6 锁定版本。
- 更新 [DECISIONS](DECISIONS.md) 与 [UI](UI.md)，不把建议写成实现完成。

### M11.2 实现桌面 UI（已完成，源码）

- 新增统一 EXE 启动入口和 GUI 主界面。
- 复用现有协议、存储、服务端和客户端网络能力，不在 UI 中复制业务逻辑。
- 把当前终端命令映射为房间列表、成员列表、聊天区、私聊、历史、文件和设置控件。
- 使用线程安全事件队列把网络/服务端回调送入 GUI 主线程。
- 保留现有 CLI 作为源码调试与回归基线，除非后续决策明确移除。

### M11.3 持久数据适配（已完成）

- 数据库、WAL、上传文件和日志与 EXE 分离。
- 定位 `schema.sql` 和 UI 资源，确保单文件运行时可读取。
- 从任意工作目录启动时仍能找到持久数据，不写入 PyInstaller 临时目录。
- 空数据库首次启动自动建表，不预置账号。

### M11.4 Windows 单 EXE 构建（GitHub Actions，已配置待运行）

- 新增 `.github/workflows/build-windows.yml`：在 `windows-latest` 上安装 Python 3.12、PySide6 与 PyInstaller。
- 先运行全量源码测试，再用 `packaging/build.spec` 生成 `--onefile --windowed` 的 `ChatRoom.exe`。
- 把 `schema.sql`、UI 资源打进包；数据目录在运行时定位到 EXE 同级 `data/`。
- 生成 `README-Windows.txt` 与 `SHA256SUMS.txt`，上传为 workflow artifact；源码包与运行包分离。

### M11.5 推送与产物核验（workflow 待授权推送）

- 推送仓库并触发 workflow，检查构建日志与测试结果。
- 检查 artifact 结构：EXE、README、哈希清单，确认不含源码与开发文档。
- 记录构建环境（Windows 版本、Python、PySide6、PyInstaller 版本）。

### M11.6 Windows 实机验收（待用户执行）

- 在未安装 Python 的 Windows x64 环境启动单 EXE。
- 完成注册、登录、群聊、私聊、多房间、文件、退出和重启持久化。
- 验证服务端模式、客户端模式、异常断线和局域网连接。
- 构建、测试、用户验收和发布授权分别记录；完成前不把运行包标记为可交付。
