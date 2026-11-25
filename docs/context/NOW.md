# 当前状态

> 核验日期：2026-11-25  
> 核验范围：项目文件、全量测试、本机服务端与双客户端验收。

## 当前目标

初步开发（M0–M6）已完成，等待用户验收；后续按反馈修缺陷或做增强，不自动扩大范围。

## 已完成

- 可行性调研与产品范围确认（[DECISIONS](DECISIONS.md) D-001–D-014）。
- 协议规范、数据模型、建表脚本（[protocol](../protocol.md)、[data-model](../data-model.md)、[schema.sql](../../schema.sql)）。
- 代码实现：`protocol.py`、`storage.py`、`server.py`、`client.py`。
- 测试：协议 35、存储 39、集成 21，共 95 个全部通过（2026-11-25）。
- 本机验收：8/8 场景通过，含中文广播、私聊、房间隔离、`/quit`、断线后服务端存活（详见 [RUNBOOK](RUNBOOK.md)）。
- 演示脚本：`scripts/demo_local.sh`、`scripts/run_tests.sh`。

## 当前实际状态

| 项目 | 状态 | 证据或说明 |
|---|---|---|
| 应用代码 | 已完成 | `server.py`、`client.py`、`protocol.py`、`storage.py` |
| 可运行入口 | 有 | `python3 server.py`、`python3 client.py` |
| 协议实现 | 已完成 | JSON Lines，8 KiB 帧上限，错误码对齐 `docs/protocol.md` |
| 数据库 | 已实现 | SQLite `chatroom.db`，WAL，schema v1 |
| 测试 | 已测试通过 | 95 个测试，2026-11-25 |
| 本机监听 | 已验证通过 | 支持 `127.0.0.1` 与 `0.0.0.0` |
| 局域网联机 | 未执行 | 无第二台设备 |
| Git 仓库 | 是 | M0 基线已提交；M1–M6 改动待提交 |

“已测试通过”指 2026-11-25 当前代码对应的测试结果，不等于用户验收，也不等于局域网可用。

## 待决事项

1. 局域网真实联机验收（设备、防火墙、Wi-Fi 隔离）。
2. 同一账号多端登录是否支持（当前单会话）。
3. 私有房间、房间密码、管理员与踢人。
4. 历史消息保留期限与清理策略。
5. 是否需要演示截图、Docker 或打包产物。
6. 登录失败次数限制与更细的限流策略。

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
