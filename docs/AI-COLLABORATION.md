# ChatRoom 项目 AI 协同开发记录

> 项目：局域网多房间聊天室（终端版 + PySide6 桌面版）
> 日期：2026-12-01
> 仓库：https://github.com/minases/chatroom
> 发布：https://github.com/minases/chatroom/releases/tag/v1.0.0
> 测试：118 项自动化测试通过；Windows x64 单 EXE 已构建并经用户实机连接验证

---

## 一、项目概览

### 1.1 项目定位

一个用于网络编程课程演示的多房间聊天室。服务端与客户端通过 TCP 长连接通信，使用 UTF-8 JSON Lines 协议；支持账号、房间、群聊、私聊、昵称、历史消息、文件传输与正常退出。除终端客户端外，另提供 PySide6 桌面界面，并打包为 Windows x64 单文件 EXE。

### 1.2 技术栈

| 层 | 方案 |
|---|---|
| 语言 | Python 3.10+（开发验证 3.12 / 3.14） |
| 传输 | TCP 长连接，UTF-8 JSON Lines，单帧 8 KiB |
| 并发 | 服务端 accept 循环 + 每连接一线程；客户端接收线程 |
| 持久化 | SQLite + WAL，密码 PBKDF2-HMAC-SHA256 |
| 桌面 UI | PySide6（Qt for Python），QQ 类三栏布局 |
| 打包 | PyInstaller `--onefile --windowed`，GitHub Actions `windows-latest` |
| 测试 | 标准库 `unittest`，118 项 |

### 1.3 交付物

| 交付物 | 位置 |
|---|---|
| Windows 运行包 | Release 附件 `ChatRoom-Windows-x64.zip` |
| 校验清单 | Release 附件 `SHA256SUMS.txt` |
| 源码 | 仓库 `main` 分支 |
| 课程报告（终端版） | `REPORT.md` / `REPORT.docx` |
| 本开发记录 | `docs/AI-COLLABORATION.md` / `.docx` |
| 界面截图 | `docs/assets/` |

---

## 二、操作说明

### 2.1 Windows 便携版（推荐）

1. 从 Release 页面下载 `ChatRoom-Windows-x64.zip`。
2. 解压到任意**可写目录**（不要放在 `C:\Program Files` 等只读位置）。
3. 双击 `ChatRoom.exe`。
4. 在启动页选择：
   - **启动本机服务端**：本机作为服务端，自动连接 `127.0.0.1`；
   - **连接已有服务端**：填写服务端电脑的局域网 IP 和端口（默认 9000）。
5. 首次使用点击“注册新账号”，输入用户名和密码；之后直接登录。
6. 关闭窗口即退出，服务端随程序一起停止。

数据位置（与 EXE 同级，升级程序时保留整个 `data/` 即可）：

```text
ChatRoom.exe
data/
├── chatroom.db      账号、房间、历史消息
├── uploads/         共享文件
├── downloads/       下载文件
└── logs/            预留日志目录
```

### 2.2 源码运行

终端版（零第三方依赖）：

```bash
python server.py --host 127.0.0.1 --port 9000
python client.py --port 9000 --user alice --register
```

桌面版（需要 PySide6）：

```bash
python -m venv .venv-gui
.venv-gui/bin/pip install PySide6-Essentials
.venv-gui/bin/python -m gui.app
```

运行全部测试：

```bash
bash scripts/run_tests.sh
```

### 2.3 功能操作对照

| 操作 | Windows 桌面版 | 终端版 |
|---|---|---|
| 注册 / 登录 | 启动页后的认证页 | 启动时交互输入 |
| 房间列表 / 创建 / 加入 / 离开 | 左侧房间区与按钮 | `/rooms` `/create` `/join` `/leave` |
| 群聊消息 | 中间输入框 + 发送 | 直接输入文字 |
| 私聊 | 双击右侧成员打开私聊窗口 | `/msg <用户> <内容>` |
| 修改昵称 | 菜单“会话 → 修改昵称” | `/nick <新昵称>` |
| 全站在线 | 菜单“会话 → 全站在线” | `/users` |
| 房间成员 | 右侧成员列表 | `/who` |
| 历史消息 | “历史”按钮 | `/history [条数]` |
| 文件传输 | “发送文件”按钮、文件面板 | `/send` `/files` `/get` |
| 退出 | 关闭窗口 | `/quit` |

### 2.4 常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| 连接超时 | 服务端未启动，或 IP/端口填错 | 先启动服务端；用 `ipconfig` 确认服务端 IP |
| 换了网络后连不上 | 本机 IP 变化，旧 IP 失效 | 重新查看服务端当前 IPv4 |
| 两台机器互相 ping 不通 | 不在同一子网，或公共 Wi-Fi 开了客户端隔离 | 连同一个手机热点 |
| 端口被占用 | 上一个实例未退出 | 换端口，或在任务管理器结束后重试 |
| SmartScreen 提示“未知发布者” | EXE 未代码签名 | 核对 `SHA256SUMS.txt` 后选择“仍要运行” |
| 防火墙弹窗 | Windows 首次运行询问网络权限 | 勾选“专用网络”并允许 |

---

## 三、程序演示

### 3.1 启动页

启动页提供“启动本机服务端”和“连接已有服务端”两个标签页，并显示数据目录。

![启动页](assets/gui-start.png)

### 3.2 聊天主界面

左栏为当前用户、聊天室列表与房间操作；中栏为消息记录和输入区；右栏为成员与共享文件。下图来自真实运行：注册 `alice`、发送消息、改昵称为“小明”后截取。

![聊天主界面](assets/gui-chat-real.png)

### 3.3 终端会话实录

以下输出由真实进程产生（临时数据库、非交互管道模式，因此没有颜色）：

```text
=== SERVER ===
聊天室服务端已启动，监听 127.0.0.1:50226
数据库: /tmp/demo.db
客户端示例: python3 client.py --host 127.0.0.1 --port 50226

=== ALICE ===
注册成功。
输入 /help 查看命令；直接输入文字发送到当前房间。
[lobby] alice> [lobby] * bob 进入了房间
全站在线(2): alice@lobby、bob@lobby
[lobby] alice> 昵称已改为: 小明
[lobby] 小明> [lobby] * alice 改名为 小明
[lobby] 小明: 大家好，这是中文消息
已发送 #4
[lobby] 小明> [私聊] bob → 你: 这是私聊内容
[文件] 小明 分享了 说明.txt（28 字节，id=1），用 /get 1 下载
已上传 说明.txt（id=1，28 字节）
[lobby] 小明> 正在结束会话...

=== BOB ===
注册成功。
输入 /help 查看命令；直接输入文字发送到当前房间。
[lobby] bob> [lobby] * alice 改名为 小明
[lobby] 在线: bob、小明
[lobby] bob> [lobby] 小明: 大家好，这是中文消息
已私聊 小明
[lobby] bob> [文件] 小明 分享了 说明.txt（28 字节，id=1），用 /get 1 下载
[lobby] 共享文件 1 个：
  #1 说明.txt（28 字节）by 小明
[lobby] bob> 正在请求文件 #1 ...
[lobby] bob> 开始下载 说明.txt（28 字节）...
已保存 .../说明.txt（28 字节，sha256 校验通过）
[lobby] * 小明 离开了聊天室
正在结束会话...
```

### 3.4 局域网联机实录

**本机验证（可复现）**

```text
服务端: python server.py --host 0.0.0.0 --port 9000
本机自连: nc -vz 10.49.195.137 9000
结果: Connection to 10.49.195.137 port 9000 succeeded!
```

**用户实机验证**

2026-12-01，用户在 Windows x64 电脑上通过 `ChatRoom.exe` 连接本机服务端，完成聊天与文件传输，确认可用。Windows 侧使用“连接已有服务端”，填写服务端局域网 IP 与端口 9000。

**连接前提**

1. 两台机器在同一子网（同一 Wi-Fi 或同一热点）。
2. 服务端以 `--host 0.0.0.0` 或桌面版“启动本机服务端”运行。
3. 服务端防火墙允许 9000 端口入站；Windows 首次运行选择“专用网络”。
4. 若使用手机热点，关闭“客户端隔离”类选项（多数热点默认关闭）。

### 3.5 测试与构建证据

| 证据 | 结果 |
|---|---|
| 全量测试 | `Ran 118 tests — OK`（协议 35、存储 39、集成 21、拓展 18、GUI 5） |
| GUI 端到端脚本 | 7/7：内嵌服务端、注册、登录、消息、昵称、建房、列表刷新 |
| GitHub Actions | run `46446318224`，Windows x64，1 分 50 秒 |
| EXE | `PE32+ executable (GUI) x86-64`，40.2 MB |
| ZIP | 38 MB，含 EXE、README、SHA256SUMS |
| EXE SHA256 | `3a3980c02276abbeb86283f7902df0737029b3c957a4c90ed26df640809dbc89` |

---

## 四、关键提示词

### 4.1 提示词设计原则

本项目使用的有效提示词都包含六部分：目标、范围、约束、验收、输出位置、已知边界。缺少“约束”和“验收”时，AI 容易生成能跑通主流程但边界处理缺失的代码。

### 4.2 需求调研提示词

```text
我现在需要完成一个聊天室（群聊）功能，预计功能如下：
1. 服务端绑定 IP 和端口并监听。
2. 客户端连接服务端并发送消息。
3. 服务端接收并回复。
4. /quit 可以正常结束会话。
5. 至少在 127.0.0.1 本机运行成功，或和同学的联机测试。
要求作为一个演示性质的工程，请你先在 github 上寻找相关的项目，并完成一个可行性分析报告，
分析 github 上实现项目的相关方式，向我推荐最佳开发路线。
如果你有任何的问题和建议请先向我提出，解决所有分歧后再开始工作。
```

产出：可行性报告、GitHub 方案对比、推荐 Python 标准库路线。人工介入：确认语言、界面、私聊与持久化范围。

### 4.3 终端版实现提示词

```text
请在当前项目中完成聊天室初步开发：
- Python 3.10+，只用标准库，不引入第三方依赖；
- 客户端为终端命令行；
- 功能：账号注册登录、多房间、群聊广播并给发送方确认、私聊仅在线投递、
  SQLite 持久化、/quit 正常退出、本机与 0.0.0.0 局域网可演示；
- 协议：TCP 长连接 + UTF-8 JSON Lines，单帧 8 KiB，每连接发送锁，广播前复制快照；
- 目录：server.py、client.py、protocol.py、storage.py、schema.sql、tests/；
- 每个里程碑结束运行测试并同步更新 docs/context 下的状态、决策、风险、运行手册；
- 验收：协议、存储、集成测试全部通过，双客户端与 /quit 实测通过。
```

产出：4 个核心模块 + 95 项测试。首次运行失败（客户端认证超时），修复后通过。

### 4.4 拓展功能提示词

```text
在现有项目上完成拓展要求：连续消息、昵称、退出指令、异常处理、多客户端、广播、
在线用户列表或简单文件传输。
要求：先报告完成情况，再建立长计划并实施；
文件传输采用 1 MiB 上限 + 落盘存储；
全部完成后补测试、更新文档、提交 Git。
```

产出：全站列表、可改昵称、文件传输，新增 18 项测试。上传 100 KiB 文件时被限流，修复后通过。

### 4.5 桌面 UI 与打包提示词

```text
为目前的终端版本制作一个 UI 界面：
- 仅支持 Windows x64，使用我的 Windows 电脑验收；
- 通过一个 EXE 文件打开所有文件，数据单独存放；
- 没有代码签名证书，源码和运行文件分开存放；
- 不需要预置演示账号；
- 聊天室可以通过局域网在线使用；
- 做成类似 QQ 等聊天应用的 UI。
```

配套约束：

```text
用 PySide6 实现桌面 UI；单个 ChatRoom.exe 启动后选择“启动本机服务端”或“连接已有服务端”；
数据放在 EXE 同级 data/；通过 GitHub Actions windows-latest 构建，产物含 SHA256 清单。
```

产出：`gui/` 10 个模块、打包配置、Actions 流水线、118 项测试。构建阶段修复了 3 个 Windows 专属问题。

### 4.6 提示词效果对照

| 提示词 | 首次可用 | 主要问题 | 是否修复 |
|---|---|---|---|
| 需求调研 | 文档 | 默认范围与后续需求冲突 | 用决策文档覆盖 |
| 终端版实现 | 否 | 客户端接收线程启动顺序 | 已修复 |
| 拓展功能 | 部分 | 文件分块被聊天限流 | 已修复 |
| 桌面 UI | 是 | 本机 macOS 签名不匹配 | 改用 Homebrew Python |
| Windows 打包 | 否 | 编码、端口绑定、spec 路径 | 已修复 |

---

## 五、问题说明

### 5.1 客户端一启动就“等待 register 响应超时”

- **现象**：服务端冒烟全部通过，客户端认证 10 秒后超时。
- **原因**：`main()` 先调用 `authenticate()`，之后才启动接收线程；响应无人读取。
- **修复**：把 `client.start()` 提前到认证之前。
- **验证**：双客户端端到端 8/8 通过。

### 5.2 上传 100 KiB 文件被 `RATE_LIMITED` 打断

- **现象**：`/send` 执行中途报限流。
- **原因**：所有命令共用一个容量 20 的令牌桶，100 KiB 需要 25 个分块。
- **修复**：文件分块使用独立令牌桶（600/300），聊天 100/50，普通命令 20/10。
- **验证**：上传下载成功，sha256 一致。

### 5.3 Windows 上服务端打印中文崩溃

- **现象**：GitHub Actions 上所有集成测试 ERROR，服务端启动时抛 `UnicodeEncodeError`。
- **原因**：Windows 管道默认 cp1252，中文无法编码。
- **修复**：新增 `runtime_env.configure_stdio()`，把 stdout/stderr 统一为 UTF-8；测试子进程设置 `PYTHONIOENCODING=utf-8`。
- **验证**：Actions 测试步骤通过。

### 5.4 PyInstaller 窗口模式下 stdout 为空

- **现象**：`--windowed` 时 `sys.stdout` 为 `None`，`print` 与日志初始化会失败。
- **修复**：`configure_stdio()` 在流缺失时指向 `os.devnull`，再统一编码。
- **验证**：EXE 构建后在 Windows 实机启动无异常。

### 5.5 Windows 允许重复绑定同一端口

- **现象**：端口占用测试在 Windows 上第二个服务端“启动成功”，导致超时。
- **原因**：Windows 的 `SO_REUSEADDR` 语义允许重复 bind。
- **修复**：Windows 改用 `SO_EXCLUSIVEADDRUSE`；其他平台保持 `SO_REUSEADDR`。
- **验证**：第二个实例以非零码退出。

### 5.6 PyInstaller 找不到入口脚本

- **现象**：`ERROR: script 'packaging/gui/app.py' not found`。
- **原因**：spec 中的相对路径按 spec 所在目录解析。
- **修复**：用 `SPECPATH` 计算项目根，脚本与 `schema.sql` 使用绝对路径。
- **验证**：Actions 构建成功。

### 5.7 macOS 上 PySide6 无法导入

- **现象**：`dlopen ... different Team IDs`。
- **原因**：运行时 Python 带签名 Team ID，而 PySide6 wheel 是 ad-hoc 签名，macOS 库校验拒绝。
- **修复**：改用 Homebrew Python 3.12（同为 ad-hoc）创建虚拟环境。
- **验证**：`import PySide6` 成功，GUI 冒烟通过。

### 5.8 推送 workflow 被 GitHub 拒绝

- **现象**：`refusing to allow an OAuth App to create or update workflow ... without workflow scope`。
- **修复**：设备授权补充 `workflow` scope。
- **验证**：`gh auth status` 显示 `workflow`，workflow 推送成功。

### 5.9 端口占用测试在 Windows 上断言失败

- **现象**：`proc.stderr` 为 `None`，`in` 判断抛 `TypeError`。
- **修复**：合并 stdout/stderr 并兜底；核心断言改为“进程非零退出”。
- **验证**：Windows 测试通过。

### 5.10 服务端关闭后清理线程写库报错

- **现象**：退出时 `sqlite3.ProgrammingError: Cannot operate on a closed database`。
- **原因**：shutdown 先关闭数据库，worker 线程随后执行离开房间的系统消息写入。
- **修复**：清理阶段检测停止标志；捕获 `sqlite3.Error` 并记录调试日志。
- **验证**：118 项测试通过，退出日志干净。

### 5.11 局域网地址被 Docker 网卡误导

- **现象**：启动横幅打印 `172.20.0.1`，实际 Wi-Fi 地址是 `10.49.195.137`。
- **原因**：UDP 路由探测命中了 Docker 虚拟网桥。
- **现状**：已定位；`getaddrinfo` 能返回正确地址。修复方案为“优先真实网卡、排除 127/169.254/172.16-31 虚拟网段”，待下次构建合入。
- **影响**：仅影响横幅提示，不影响实际监听与连接。

### 5.12 换网络后 Windows 连不上

- **现象**：Windows 用旧 IP 连接超时。
- **原因**：服务端所在机器切换了网络，IP 从 `192.168.137.244` 变为 `10.49.195.137`。
- **修复**：在 Windows 上重新确认服务端当前 IPv4；必要时用 `Test-NetConnection <IP> -Port 9000` 验证。
- **验证**：改用新 IP 后连接成功。

---

## 六、AI 协同流程与人工介入

### 6.1 分工

| 环节 | AI 负责 | 人工负责 |
|---|---|---|
| 需求调研 | 检索、对比、写报告 | 确认范围与取舍 |
| 架构与协议 | 提出方案、写文档 | 冻结决策 |
| 编码 | 生成模块与测试 | 审查、运行、验收 |
| 调试 | 定位与修复 | 提供现场现象与日志 |
| 打包 | 写 spec 与流水线 | 触发构建、实机验收 |
| 文档 | 同步状态与报告 | 确认事实与口径 |

### 6.2 人工修改清单

| 修改 | 原始方案 | 最终方案 |
|---|---|---|
| 私聊 | 离线补投 | 仅在线投递 |
| 文件 | 数据库 BLOB | 1 MiB + `data/uploads/` 落盘 |
| 房间消息限流 | 与普通命令共用 | 独立令牌桶 100/50 |
| 昵称 | 直接用账号名 | 独立昵称，默认等于账号名 |
| 成员关系 | 长期保留 | 启动时清空，仅表示在线 |

### 6.3 质量保障

1. **测试先行**：每类缺陷先补测试再修复，118 项测试作为回归基线。
2. **真实运行验证**：冒烟脚本、CLI 端到端、GUI offscreen 冒烟、Actions 构建，逐层验证。
3. **单一权威来源**：决策、状态、风险、运行记录分别只在一个文件维护。
4. **区分证据等级**：代码存在、测试通过、构建成功、实机验收、发布授权分别记录，不互相替代。

---

## 附录 A 文件清单

| 路径 | 说明 |
|---|---|
| `server.py` / `client.py` | 终端服务端与客户端 |
| `protocol.py` / `storage.py` / `schema.sql` | 协议、存储、建表 |
| `runtime_env.py` | 跨平台标准输出适配 |
| `gui/` | PySide6 桌面 UI（10 个模块） |
| `tests/` | 5 个测试文件，118 项 |
| `packaging/` | spec、PowerShell 构建脚本、Windows README |
| `.github/workflows/build-windows.yml` | 自动构建流水线 |
| `docs/protocol.md` / `docs/data-model.md` | 协议与数据模型 |
| `docs/context/` | 计划、状态、决策、风险、运行手册、UI、分发 |
| `REPORT.md` / `REPORT.docx` | 终端版课程报告 |
| `docs/AI-COLLABORATION.md` / `.docx` | 本记录 |

## 附录 B 命令速查

```bash
# 终端版
python server.py --host 0.0.0.0 --port 9000
python client.py --port 9000 --user alice --register

# 桌面版（源码）
.venv-gui/bin/python -m gui.app

# 测试
bash scripts/run_tests.sh

# 构建与发布
gh workflow run build-windows.yml
gh run download <run-id> -n ChatRoom-Windows-x64
```

## 附录 C 验收记录

| 验收项 | 结果 | 证据 |
|---|---|---|
| 终端版双客户端聊天、私聊、文件、退出 | 通过 | 集成测试 21 项 + CLI 端到端 |
| 桌面 UI 启动页、登录、消息、昵称、房间 | 通过 | GUI 冒烟 5 项 + 端到端 7/7 |
| Windows 单 EXE 构建 | 通过 | Actions run 46446318224 |
| Windows 实机连接本机服务端 | 通过 | 用户确认（2026-12-01） |
| 局域网聊天与文件传输 | 通过 | 用户实机验证 |
| 代码签名 | 无 | 未签名，提供 SHA256 核验 |
| 公开仓库与 Release | 完成 | v1.0.0 |
