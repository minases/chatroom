# 当前状态

> 核验日期：2026-11-30  
> 核验范围：终端 v2、桌面 UI 源码、offscreen 冒烟与端到端验证、Git 与 GitHub 推送状态。

## 当前目标

第一阶段终端聊天室 v2 与第二阶段桌面 UI 已完成。Windows x64 单文件 EXE 已由 GitHub Actions 构建成功（2026-11-30），产物已核验；剩余 Windows 实机与局域网验收。

## 已完成

- 可行性调研与产品范围确认（[DECISIONS](DECISIONS.md) D-001–D-022）。
- 协议 v2、数据模型 v2、schema.sql（含 `files` 表与昵称迁移）。
- 终端实现：`protocol.py`、`storage.py`、`server.py`、`client.py`。
- M7–M9：全站列表、可改昵称、1 MiB 文件传输与独立限流。
- M11.1：冻结 PySide6、单 EXE 双模式、`data/` 同级、GitHub Actions 构建。
- M11.2–M11.3：桌面 UI 源码 `gui/`（启动页、登录注册、聊天主界面、私聊、成员、历史、文件面板），路径适配源码与 PyInstaller 两种模式。
- M11.4：网络线程到 Qt 信号桥、内嵌服务端生命周期、退出清理、消息列表上限。
- M11.5：`packaging/build.spec`、`build_windows.ps1`、`README-Windows.txt`、`.github/workflows/build-windows.yml`（本地已写好，待推送）。
- 测试：118 项通过（协议 35、存储 39、集成 21、拓展 18、GUI 冒烟 5）。
- GUI 端到端 7/7：内嵌服务端启动、注册、登录、发消息、改昵称、建房、房间列表刷新。
- 界面截图：`docs/assets/gui-start.png`、`docs/assets/gui-chat.png`（offscreen 渲染）。
- 仓库已推送到 <https://github.com/minases/chatroom>（私有）。
- 2026-11-30 GitHub Actions 构建成功（run 46446318224）：ChatRoom.exe 40.5 MB（PE32+ x86-64），ZIP 38 MB。
- 2026-11-30 发布 v1.0.0：<https://github.com/minases/chatroom/releases/tag/v1.0.0>，附件 ZIP 与 SHA256SUMS。

## 当前实际状态

| 项目 | 状态 | 证据或说明 |
|---|---|---|
| 终端 v2 | 已完成 | `server.py`、`client.py`，113 项回归通过 |
| 桌面 UI 源码 | 已实现 | `gui/` 8 个模块；offscreen 冒烟 5/5、端到端 7/7 |
| 可运行入口 | 有（源码） | `python -m gui.app`（需 PySide6-Essentials） |
| 协议 / 数据库 | 已完成 v2 | 复用终端版，无协议变更 |
| 数据目录 | 已适配 | 源码模式为项目根 `data/`；冻结后为 EXE 同级 `data/` |
| 测试 | 已测试通过 | 118 项，2026-11-30 |
| 界面截图 | 已生成 | `docs/assets/`，offscreen 渲染，非 Windows 实机 |
| GitHub 仓库 | 已推送 | `main` 最新提交包含 GUI 与打包配置 |
| GitHub Actions | 已运行成功 | run 46442655568，2m32s |
| Windows EXE | 已构建 | artifact 内 PE32+ x86-64，40.5 MB |
| Windows 运行包 | 已生成 | `ChatRoom-Windows-x64.zip`，含 EXE、README、SHA256SUMS |
| Windows 实机验收 | 未执行 | 需要用户的 Windows 电脑 |
| 局域网联机 | 未执行 | 无第二台设备 |

“已测试通过”指 2026-11-30 本机源码与 offscreen 结果，不等于 Windows 实机、EXE 或用户验收。

## 待决事项

1. GitHub token 授权 `workflow` scope，或改用 Windows 本地构建脚本。
2. Windows 最低版本与 Actions 运行器版本（当前用 `windows-latest` + Python 3.12）。
3. 窗口关闭语义（直接退出、最小化到托盘或返回连接页）。
4. 运行包命名、ZIP 命名、是否发布 Release。
5. 局域网两机验收与防火墙说明。

## 阻塞

- Windows 实机与局域网验收需要用户的 Windows 电脑；当前无第二台设备。

## 下一步

1. 下载 artifact 并在 Windows x64 上做空环境启动与完整业务流程验收。
2. 两台 Windows 设备做局域网聊天与文件传输验收。
3. 把结果回写 [RUNBOOK](RUNBOOK.md)；确认前不标记“可交付”。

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
