# 当前状态

> 核验日期：2026-11-25  
> 核验范围：项目根目录文件、Python 版本、本机 TCP 临时绑定与中文往返、Git 状态。

## 当前目标

按 [PLAN](PLAN.md) 的 M0–M6 里程碑完成聊天室初步开发。当前处于 M0 收尾、M1 待开始。

## 已完成

- 完成 GitHub 代表性项目调研和可行性报告：[chatroom-feasibility-report.md](../chatroom-feasibility-report.md)。
- 用户已确认开发语言、界面、普通消息语义及功能范围；权威记录见 [DECISIONS](DECISIONS.md)。
- 建立项目规则、索引、README 及专项文档骨架。
- M0：新增 [PLAN](PLAN.md)、[协议规范](../protocol.md)、[数据模型](../data-model.md)、[schema.sql](../../schema.sql)；Git 初始化；目录骨架 `tests/`、`scripts/` 建立。

## 当前实际状态

| 项目 | 状态 | 证据或说明 |
|---|---|---|
| 应用代码 | 未开始 | M1 起创建 `protocol.py` 等模块 |
| 协议规范 | 已定稿（文档） | `docs/protocol.md` v1.0，2026-11-25 |
| 数据库结构 | 已定稿（DDL） | `schema.sql` v1，2026-11-25 |
| 存储实现 | 未开始 | M2 |
| 可运行入口 | 无 | 尚无 `server.py` 与 `client.py` |
| 测试 | 未执行 | 测试文件尚未创建 |
| 本机 TCP 绑定 | 已实测可用 | 2026-11-25 在 DSH 执行环境绑定 `127.0.0.1` 临时端口、完成中文往返 |
| 局域网联机 | 未执行 | 尚无程序，未进行跨机测试 |
| Git 仓库 | 是 | 2026-11-25 执行 `git init -b main` |

“本机 TCP 绑定可用”仅证明当前执行环境允许套接字操作，不等于聊天室服务端已通过监听验收。

## 待决事项

1. 历史消息保留期限与清理策略（D-011 未决定）。
2. 同一账号多端登录策略（D-008 未决定）。
3. 密码重置、私有房间、房间密码（D-008、D-009 未决定）。
4. 局域网实测条件：设备子网、防火墙、Wi-Fi 客户端隔离。
5. 是否需要演示截图或打包产物。

## 阻塞

- 无环境阻塞。
- 局域网跨机验收依赖真实第二台设备，属待核实，不阻塞本机开发。

## 下一步

M1：实现 `protocol.py` 与 `tests/test_protocol.py`，完成后运行测试并更新本文件与 [RUNBOOK](RUNBOOK.md)。

## 证据入口

- 开发计划：[PLAN](PLAN.md)
- 产品与技术取舍：[DECISIONS](DECISIONS.md)
- 协议与数据模型：[protocol](../protocol.md)、[data-model](../data-model.md)
- 环境和文件关系：[MAP](MAP.md)
- 已知风险：[RISKS](RISKS.md)
- 操作及验证记录：[RUNBOOK](RUNBOOK.md)
- GitHub 调研：[可行性报告](../chatroom-feasibility-report.md)
