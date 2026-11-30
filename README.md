# Python 多房间聊天室

一个用于网络编程演示的多房间聊天室，使用 Python 实现 TCP 长连接、账号登录、房间群聊、私聊、SQLite 持久化与正常退出。提供终端客户端和 PySide6 桌面 UI 两种入口，目标交付 Windows x64 单 EXE 便携运行包。

产品范围以 [DECISIONS](docs/context/DECISIONS.md) 为准，开发计划以 [PLAN](docs/context/PLAN.md) 为准。

## 下载

Windows x64 运行包：[Releases · v1.0.0](https://github.com/minases/chatroom/releases/latest)，包含 `ChatRoom-Windows-x64.zip` 与 `SHA256SUMS.txt`。

## 当前状态

终端版与桌面 UI 源码均已完成：118 个自动化测试于 2026-11-30 通过，桌面 UI 通过 offscreen 冒烟与端到端验证（内嵌服务端、注册登录、消息、昵称、房间）。Windows EXE、运行包和局域网实机联机**尚未验证**。详细状态见 [NOW](docs/context/NOW.md)。

运行包结构见 [DISTRIBUTION](docs/context/DISTRIBUTION.md)，界面约定见 [UI](docs/context/UI.md)。

## 桌面版（源码运行）

需要 Python 3.10+ 与 PySide6：

```bash
pip install PySide6-Essentials
python -m gui.app
```

启动后选择“启动本机服务端”或“连接已有服务端”。数据保存在项目根 `data/`。界面截图见 [docs/assets/gui-chat.png](docs/assets/gui-chat.png)。

## 快速开始（终端版）

要求 Python 3.10+，终端版无第三方依赖。

```bash
# 终端 1：启动服务端
python3 server.py --host 127.0.0.1 --port 9000

# 终端 2：注册并登录
python3 client.py --port 9000 --user alice --register

# 终端 3：第二个用户
python3 client.py --port 9000 --user bob --register
```

进入客户端后直接输入文字即发送到当前房间；输入 `/help` 查看全部命令。常用命令：

```text
/rooms   /create <房间>   /join <房间>   /leave
/who     /users           /nick <新昵称>
/history [条数]           /msg <用户> <内容>
/send <路径>              /files [房间]   /get <文件id> [目录]
/quit
```

文件传输：单文件上限 1 MiB，按 4 KiB 分块，服务端校验 sha256；文件落盘 `data/uploads/`，元数据入库。只有当前房间成员可以上传和下载。

一键演示（启动服务端并提示两个客户端命令）：

```bash
bash scripts/demo_local.sh 9000
```

局域网演示：服务端使用 `--host 0.0.0.0`，客户端使用服务端的局域网 IP。步骤与注意事项见 [RUNBOOK](docs/context/RUNBOOK.md)。

## 测试

```bash
bash scripts/run_tests.sh
```

包含协议单元测试、存储单元测试与启动真实服务端的集成测试。

## 文档入口

- [项目报告](REPORT.md)（[Word 版](REPORT.docx)）：提示词、关键代码、问题解决、验收问答、运行展示与全部代码附录。
- [AI 协同开发记录](docs/AI-COLLABORATION.md)（[Word 版](docs/AI-COLLABORATION.docx)）：操作说明、程序演示、关键提示词与问题说明。
- [项目索引](PROJECT_INDEX.md)：按任务定位资料。
- [开发计划](docs/context/PLAN.md)：里程碑、产出与验收标准。
- [协作规则](AGENTS.md)：读写范围、修改和验证约定。
- [当前进度](docs/context/NOW.md)：接续工作的第一入口。
- [协议规范](docs/protocol.md)：帧格式、错误码与分帧规则。
- [数据模型](docs/data-model.md)：表结构、约束与生命周期。
- [项目关系图](docs/context/MAP.md)：目录、运行时与配置关系。
- [桌面 UI 约定](docs/context/UI.md)：界面结构、交互映射和验收基线。
- [Windows 分发约定](docs/context/DISTRIBUTION.md)：单 EXE、独立数据、源码与运行包分离。
- [运行手册](docs/context/RUNBOOK.md)：已验证命令与待执行验证。
- [已确认决定](docs/context/DECISIONS.md)：范围与方案依据。
- [风险清单](docs/context/RISKS.md)：阻碍、风险和验证缺口。
- [可行性报告](docs/chatroom-feasibility-report.md)：GitHub 调研、实现方式和路线比较。
- [历史索引](history/README.md)：需要追溯时使用。

## 环境

环境及运行时关系见 [MAP](docs/context/MAP.md)。本机回环与 `0.0.0.0` 绑定已验证；局域网跨机连接待核实。

## 参考文献

实现为独立编写，以下项目仅用于调研与模式参考，未复制源码：

- [niyatichoubal-code/lan-chat](https://github.com/niyatichoubal-code/lan-chat)
- [kassam-99/Group-Chat-Python](https://github.com/kassam-99/Group-Chat-Python)
- [Uzarel/pyChat](https://github.com/Uzarel/pyChat)
- [jabezedu/java-chat-system](https://github.com/jabezedu/java-chat-system)
- [socketio/chat-example](https://github.com/socketio/chat-example)
