# 当前状态

> 核验日期：2026-11-30
> 核验范围：现有 v2 实现、全量测试、本机运行工具、Windows 分发可行性。

## 当前目标

第一阶段聊天室 v2 已完成。用户已确认增加类似 QQ 的 Windows 桌面 UI，并交付仅支持 x64 的单 EXE 便携运行包。当前 UI、分发和剩余技术选择已写入文档，等待下一步实现授权；尚未开始 UI 代码、Windows 构建或 EXE 生成。

## 已完成

- 可行性调研与产品范围确认（[DECISIONS](DECISIONS.md) D-001–D-019）。
- 协议 v2、数据模型 v2、schema.sql（含 `files` 表与昵称迁移）。
- 代码：`protocol.py`、`storage.py`、`server.py`、`client.py`。
- M7：全站在线列表 `/users`、房间消息与文件分块独立限流。
- M8：可改昵称（schema v2、`/nick`、昵称展示与私聊寻址）。
- M9：文件传输（1 MiB 落盘、4 KiB 分块、sha256 校验、房间权限）。
- 本机验收：聊天、昵称、房间、文件上传下载（100 KiB 往返 sha256 一致）均通过，详见 [RUNBOOK](RUNBOOK.md)。
- 演示脚本：`scripts/demo_local.sh`、`scripts/run_tests.sh`。
- 测试：协议 35、存储 39、集成 21、拓展 18，共 113 项于 2026-11-30 重跑通过。
- 完成 Windows 可分发路线的 GitHub 调研与可行性分析：[可行性报告 §13](../chatroom-feasibility-report.md#13-第二阶段结论windows-可分发聊天室)。
- 2026-11-30 用户确认桌面 UI、Windows x64、用户电脑构建、单 EXE、独立数据、无签名、源码/运行包分离、空数据库和局域网目标；见 [DECISIONS](DECISIONS.md) D-018、D-019。

## 当前实际状态

| 项目 | 状态 | 证据或说明 |
|---|---|---|
| 应用代码 | 已完成 | `server.py`、`client.py`、`protocol.py`、`storage.py` |
| 可运行入口 | 有（终端版） | `python3 server.py`、`python3 client.py` |
| 协议实现 | 已完成 v2 | 聊天、昵称、在线列表、文件分块 |
| 数据库 | schema v2 | `users.nickname`、`files` 表；WAL；自动迁移 |
| 文件存储 | 已实现 | `data/uploads/`，可用 `--upload-dir` 覆盖 |
| 测试 | 已测试通过 | 113 个测试，2026-11-30 重跑通过 |
| 本机监听 | 已验证通过 | 支持 `127.0.0.1` 与 `0.0.0.0` |
| 局域网联机 | 未执行 | 无第二台设备 |
| Git 仓库 | 是 | 当前有未提交的 UI/分发文档改动；`main` 最新提交为课程报告提交，前序包含 M0–M9 |
| Windows EXE | 未构建 | 当前没有 `ChatRoom.exe`、GUI 入口或打包配置 |
| Windows 桌面 UI | 未实现 | 仅有 [UI 约定](UI.md)，没有 GUI 代码、截图或测试 |
| Windows 运行包 | 未生成 | 没有可解压运行的 ZIP 或 SHA-256 清单 |
| Windows 构建环境 | 用户电脑已指定，尚未接入 | 仅支持 x64；具体 Windows 版本和 Python 环境待核实 |
| PyInstaller | 未安装 | 当前 Python 环境中不存在 |

“已测试通过”指 2026-11-30 当前终端代码对应的结果，不等于桌面 UI、Windows EXE、用户验收或局域网可用。

## 待决事项

### Windows 分发

1. GUI 框架选型尚未决定。
2. 单 EXE 启动时的服务端/客户端模式交互尚未细化。
3. 数据目录使用 EXE 同级 `data/` 还是 `%LOCALAPPDATA%` 尚未决定。
4. Windows 最低版本和构建用 Python/PyInstaller 版本待核实。
5. 运行包版本命名与 ZIP 命名待定。

已确认交付要求见 [DISTRIBUTION](DISTRIBUTION.md)；UI 结构和交互见 [UI](UI.md)。

### 原第一版遗留

1. 局域网真实联机验收（聊天与文件传输）。
2. 文件清理与删除策略、房间文件上限的保留期限。
3. 文件类型限制与安全扫描（当前不限制类型）。
4. 同一账号多端登录是否支持（当前单会话）。
5. 私有房间、房间密码、管理员与踢人。
6. 历史消息保留期限。

## 阻塞

- 用户 Windows 电脑尚未接入当前开发环境，无法执行 Windows x64 构建。
- GUI 框架和单 EXE 启动交互尚未确定，直接编码存在返工风险。
- 局域网跨机验收依赖第二台设备，属待核实。

## 下一步

等待用户下一步指令。获得实现授权后，先冻结 GUI 框架和单 EXE 启动流程，再按 [PLAN](PLAN.md) M11 实施；当前不开始 UI 代码或打包。

## 证据入口

- 开发计划：[PLAN](PLAN.md)
- 产品与技术取舍：[DECISIONS](DECISIONS.md)
- 协议与数据模型：[protocol](../protocol.md)、[data-model](../data-model.md)
- 环境和文件关系：[MAP](MAP.md)
- 桌面 UI 约定：[UI](UI.md)
- Windows 分发约定：[DISTRIBUTION](DISTRIBUTION.md)
- 已知风险：[RISKS](RISKS.md)
- 操作及验证记录：[RUNBOOK](RUNBOOK.md)
- GitHub 调研与 Windows 路线：[可行性报告](../chatroom-feasibility-report.md)
