# 当前状态

> 核验日期：2026-11-25  
> 核验范围：项目文件、全量测试、本机聊天/昵称/房间/文件验收。

## 当前目标

初步开发（M0–M6）与拓展开发（M7–M10）均已完成，等待用户验收；后续按反馈修缺陷或做增强，不自动扩大范围。

## 已完成

- 可行性调研与产品范围确认（[DECISIONS](DECISIONS.md) D-001–D-017）。
- 协议 v2、数据模型 v2、schema.sql（含 `files` 表与昵称迁移）。
- 代码：`protocol.py`、`storage.py`、`server.py`、`client.py`。
- M7：全站在线列表 `/users`、房间消息与文件分块独立限流。
- M8：可改昵称（schema v2、`/nick`、昵称展示与私聊寻址）。
- M9：文件传输（1 MiB 落盘、4 KiB 分块、sha256 校验、房间权限）。
- 测试：协议 35、存储 39、集成 21、拓展 18，共 113 个全部通过（2026-11-25）。
- 本机验收：聊天、昵称、房间、文件上传下载（100 KiB 往返 sha256 一致）均通过，详见 [RUNBOOK](RUNBOOK.md)。
- 演示脚本：`scripts/demo_local.sh`、`scripts/run_tests.sh`。

## 当前实际状态

| 项目 | 状态 | 证据或说明 |
|---|---|---|
| 应用代码 | 已完成 | `server.py`、`client.py`、`protocol.py`、`storage.py` |
| 可运行入口 | 有 | `python3 server.py`、`python3 client.py` |
| 协议实现 | 已完成 v2 | 聊天、昵称、在线列表、文件分块 |
| 数据库 | schema v2 | `users.nickname`、`files` 表；WAL；自动迁移 |
| 文件存储 | 已实现 | `data/uploads/`，可用 `--upload-dir` 覆盖 |
| 测试 | 已测试通过 | 113 个测试，2026-11-25 |
| 本机监听 | 已验证通过 | 支持 `127.0.0.1` 与 `0.0.0.0` |
| 局域网联机 | 未执行 | 无第二台设备 |
| Git 仓库 | 是 | M0–M6 已提交；M7–M9 改动待提交 |

“已测试通过”指 2026-11-25 当前代码对应的结果，不等于用户验收，也不等于局域网可用。

## 待决事项

1. 局域网真实联机验收（聊天与文件传输）。
2. 文件清理与删除策略、房间文件上限的保留期限。
3. 文件类型限制与安全扫描（当前不限制类型）。
4. 同一账号多端登录是否支持（当前单会话）。
5. 私有房间、房间密码、管理员与踢人。
6. 历史消息保留期限。

## 阻塞

- 无环境阻塞。
- 局域网跨机验收依赖第二台设备，属待核实。

## 下一步

等待用户验收。若发现缺陷，先补回归测试再修；若要扩展功能，先更新 [DECISIONS](DECISIONS.md) 与 [PLAN](PLAN.md)，再开始实现。

## 证据入口

- 开发计划：[PLAN](PLAN.md)
- 产品与技术取舍：[DECISIONS](DECISIONS.md)
- 协议与数据模型：[protocol](../protocol.md)、[data-model](../data-model.md)
- 环境和文件关系：[MAP](MAP.md)
- 已知风险：[RISKS](RISKS.md)
- 操作及验证记录：[RUNBOOK](RUNBOOK.md)
- GitHub 调研：[可行性报告](../chatroom-feasibility-report.md)
