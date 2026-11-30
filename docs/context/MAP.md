# 项目关系图

> 核验日期：2026-11-25  
> 核验范围：项目文件布局、运行时、已实现入口、数据库与文件存储位置。

## 根目录关系

```text
项目根目录/
├── AGENTS.md
├── PROJECT_INDEX.md
├── README.md
├── protocol.py
├── storage.py
├── server.py
├── client.py
├── schema.sql
├── gui/
│   ├── app.py            # 单 EXE 入口、页面切换、退出清理
│   ├── backend.py        # 网络请求后台线程与信号
│   ├── bridge.py         # 推送帧 -> Qt 信号
│   ├── downloads.py      # 下载分块状态机
│   ├── login_view.py     # 登录/注册
│   ├── main_window.py    # 聊天主界面与私聊窗口
│   ├── paths.py          # data/ 与资源定位
│   ├── server_host.py    # 内嵌服务端生命周期
│   ├── start_view.py     # 启动页双模式
│   └── theme.py          # 配色与样式
├── docs/
│   ├── assets/           # 界面截图
│   ├── chatroom-feasibility-report.md
│   ├── protocol.md
│   ├── data-model.md
│   └── context/
│       ├── PLAN.md
│       ├── NOW.md
│       ├── MAP.md
│       ├── RUNBOOK.md
│       ├── DECISIONS.md
│       ├── RISKS.md
│       ├── UI.md
│       └── DISTRIBUTION.md
├── history/
│   └── README.md
├── packaging/
│   ├── build.spec
│   ├── build_windows.ps1
│   └── README-Windows.txt
├── scripts/
│   ├── demo_local.sh
│   └── run_tests.sh
├── tests/
│   ├── __init__.py
│   ├── test_protocol.py
│   ├── test_storage.py
│   ├── test_integration.py
│   ├── test_extended.py
│   └── test_gui_smoke.py
├── .github/
│   └── workflows/
│       └── build-windows.yml
└── data/                    # 运行时生成
    ├── chatroom.db
    ├── uploads/             # 共享文件实体
    ├── downloads/           # 下载文件
    └── logs/
```

运行后额外生成 `chatroom.db`、`chatroom.db-wal`、`chatroom.db-shm` 与 `data/` 子目录，均被 `.gitignore` 排除。当前是 Git 仓库（`main` 分支），远程为 `github.com/minases/chatroom`（私有）。

## 文件职责

| 路径 | 职责 |
|---|---|
| `AGENTS.md` | 长期规则、读写边界、验证语义 |
| `PROJECT_INDEX.md` | 任务路由和职责映射 |
| `README.md` | 项目用途、当前状态摘要、启动方式 |
| `protocol.py` | 帧编码/解码、分帧器、错误码、限流与文件常量 |
| `storage.py` | SQLite 访问、密码哈希、用户/房间/消息/文件元数据 |
| `server.py` | 监听、会话、认证、广播、私聊、昵称、文件分块收发、清理、限流 |
| `client.py` | 连接、认证、命令解析、接收线程、渲染、文件上传下载 |
| `gui/app.py` | 桌面入口、页面切换、内嵌服务端、退出清理 |
| `gui/backend.py` | 阻塞请求后台线程化、Qt 信号出口 |
| `gui/bridge.py` | 网络推送帧转 Qt 信号 |
| `gui/downloads.py` | 下载分块、sha256 校验与保存 |
| `gui/main_window.py` | 聊天主界面、私聊窗口、文件面板 |
| `gui/paths.py` | 源码/冻结两种模式的数据与资源定位 |
| `gui/server_host.py` | 内嵌 ChatServer 启停 |
| `gui/start_view.py`、`gui/login_view.py` | 启动页与认证页 |
| `gui/theme.py` | 配色与控件样式 |
| `packaging/build.spec` | PyInstaller 单文件构建配置 |
| `packaging/build_windows.ps1` | Windows 本地构建备选脚本 |
| `.github/workflows/build-windows.yml` | GitHub Actions 构建流水线 |
| `schema.sql` | 幂等建表 DDL（版本 2：users.nickname、files 表） |
| `docs/protocol.md` | 通信协议规范（含文件传输流程） |
| `docs/data-model.md` | 表结构、约束、生命周期与迁移 |
| `docs/chatroom-feasibility-report.md` | GitHub 调研、技术路线与可行性结论 |
| `docs/context/PLAN.md` | 里程碑、产出与验收标准 |
| `docs/context/NOW.md` | 当前目标、进展、阻塞、下一步 |
| `docs/context/MAP.md` | 文件、运行时和环境关系 |
| `docs/context/RUNBOOK.md` | 操作命令、前置条件和实测记录 |
| `docs/context/DECISIONS.md` | 已确认决定、理由、范围和来源 |
| `docs/context/RISKS.md` | 风险、问题和验证缺口 |
| `docs/context/UI.md` | 桌面 UI 信息架构、交互映射和验收基线 |
| `docs/context/DISTRIBUTION.md` | 单 EXE、独立数据、源码/运行包分离和发布验收 |
| `tests/test_protocol.py` | 协议单元测试（35 个） |
| `tests/test_storage.py` | 存储单元测试（39 个） |
| `tests/test_integration.py` | 真实服务端集成测试（21 个） |
| `tests/test_extended.py` | 在线列表、限流、昵称、文件集成测试（18 个） |
| `scripts/run_tests.sh` | 全量测试入口 |
| `scripts/demo_local.sh` | 本机演示启动脚本 |
| `data/uploads/` | 上传文件落盘目录（运行时生成） |
| `history/README.md` | 历史归档索引 |

## 应用对象映射

| 对象 | 路径或状态 |
|---|---|
| 服务端入口 | `server.py`，`python3 server.py --host --port --db --upload-dir` |
| 客户端入口 | `client.py`，`python3 client.py --host --port --user [--register]` |
| 协议定义 | `docs/protocol.md` 与 `protocol.py` 常量 |
| 数据库 | 默认 `chatroom.db`（SQLite，WAL），`--db` 可覆盖 |
| 文件存储 | 默认 `data/uploads/`，`--upload-dir` 可覆盖 |
| 测试 | `tests/`，`bash scripts/run_tests.sh` |
| 配置 | 无独立配置文件，全部通过命令行参数 |
| 依赖清单 | 当前终端版 v2 仅使用 Python 标准库；GUI 与打包依赖待选型后补充 |
| 构建/部署配置 | 无；直接以源码运行。Windows 打包配置属于待确认的 M11 |
| 桌面 UI 入口 | 未实现；路径待确认 |
| Windows 单 EXE | 未实现；目标仅支持 x64 |

## 运行时关系

| 运行时 | 已验证版本 | 项目关系 |
|---|---:|---|
| Python | 3.14.6 | 已确认并已实际运行 |
| Java | OpenJDK 21.0.12.1 LTS | 可用，但项目未使用 |
| Node.js | 24.21.0 | 可用，但项目未使用 |
| Go | 未安装 | 与项目无关 |

目标最低版本为 Python 3.10（D-006），实际验证版本为 3.14.6；其他版本待核实。

## 网络与部署关系

- 默认服务端监听 `127.0.0.1:9000`；局域网演示使用 `--host 0.0.0.0`。
- 端口、数据库路径、上传目录、帧上限均可通过命令行参数覆盖。
- 单账号单会话；房间成员关系只代表在线状态，服务端启动时清空。
- 服务端为单进程多线程；无容器、无反向代理、无远程部署。
- 局域网地址由 UDP 路由探测得到，可能命中虚拟网卡；演示前需用 `ifconfig` 核实真实 IP。

## Windows 分发工具关系

> 核验日期：2026-11-30；范围：当前执行主机与计划构建路线。

| 对象 | 当前状态 |
|---|---|
| 当前构建主机 | macOS ARM64 |
| PyInstaller | 当前 Python 环境未安装 |
| Windows 构建机 | 用户的 Windows x64 电脑；具体版本和接入方式待核实 |
| Wine / PowerShell / `pwsh` | 当前主机未发现 |
| Docker 命令 | 存在，但未用于构建，也未验证 Windows 镜像或 Wine 路线 |
| `ChatRoom.exe` | 不存在 |
| Windows 便携 ZIP | 不存在 |
| 启动脚本 | 尚未创建 |
| SHA-256 清单 | 尚未创建 |

用户已确认通过一个 EXE 启动所有应用功能，因此普通双 EXE/目录形态不再符合交付目标。具体单入口实现仍待冻结；数据目录、UI 资源和持久文件的路径关系以 [DISTRIBUTION](DISTRIBUTION.md) 为准，界面结构以 [UI](UI.md) 为准。

## 更新条件

入口、模块、数据库、文件存储、配置、依赖、运行时、版本控制或部署关系发生变化时更新本文件。产品范围变化则优先更新 [DECISIONS](DECISIONS.md)。
