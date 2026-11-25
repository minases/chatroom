# 初步开发计划

> 制定日期：2026-11-25  
> 状态：进行中（M0）  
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
