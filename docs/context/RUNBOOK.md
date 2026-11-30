# 操作与验证手册

本文件区分“已执行”和“待执行”。命令存在或步骤被写下，不代表已经执行，也不构成后续操作授权。

## 已执行的环境核查

| 项目 | 命令或方式 | 日期 | 结果 |
|---|---|---|---|
| Python 版本 | `python3 --version` | 2026-11-25 | 3.14.6 |
| 回环临时绑定 | 标准库 socket 绑定 `127.0.0.1:0` 并完成中文往返 | 2026-11-25 | 成功 |
| 全量测试 | `python3 -m unittest discover -s tests` | 2026-11-30 | 113 个测试通过，约 11.0 秒 |
| 服务端启动（回环） | `python3 server.py --port 0` | 2026-11-25 | 成功，打印实际端口 |
| 服务端启动（局域网绑定） | `python3 server.py --host 0.0.0.0 --port 0` | 2026-11-25 | 成功，打印检测到的局域网地址 |
| 本机验收脚本 | 见“本机验收记录” | 2026-11-25 | 8/8 通过 |
| Windows 构建工具核查 | 检查当前 Python 是否有 PyInstaller；检查 Wine/PowerShell | 2026-11-30 | PyInstaller 未安装，未发现 Wine/PowerShell；Docker 命令存在 |

## 当前可用操作

### 运行全部测试

前置条件：Python 3.10+，当前目录为项目根目录。

```bash
bash scripts/run_tests.sh
```

最近一次结果（2026-11-30）：113 个测试全部通过；其中集成测试会启动真实服务端子进程并占用临时端口。

### 启动服务端

```bash
python3 server.py --host 127.0.0.1 --port 9000 --db chatroom.db
```

预期输出：监听地址、数据库路径、客户端示例命令。启动时会清空残留的房间成员关系（成员关系只代表在线状态）。

局域网演示改为：

```bash
python3 server.py --host 0.0.0.0 --port 9000
```

### 启动客户端

首次使用某用户名：

```bash
python3 client.py --port 9000 --user alice --register
```

之后登录：

```bash
python3 client.py --port 9000 --user alice
```

进入后直接输入文字发送到当前房间；`/help` 查看命令；`/quit` 结束会话。命令与协议见 [protocol](../protocol.md)。

### 一键本机演示

```bash
bash scripts/demo_local.sh 9000
```

脚本会启动服务端并打印两个客户端命令；需要另开两个终端窗口执行。

### 传输文件

在已进入房间的客户端中执行：

```text
/send ./demo.txt        # 上传，单文件 ≤ 1 MiB
/files                  # 查看当前房间共享文件
/get 1 ./downloads      # 按 id 下载到指定目录
```

服务端默认把文件写入 `data/uploads/`，可用 `--upload-dir` 覆盖；数据库只存元数据与 sha256。下载完成后客户端会重新校验 sha256，不一致不会保存。只有当前房间成员可以上传和下载。

## 本机验收记录

日期：2026-11-25。环境：macOS，Python 3.14.6，`127.0.0.1` 与 `0.0.0.0` 绑定均可用。

| 验收项 | 结果 | 证据来源 |
|---|---|---|
| 服务端绑定 `0.0.0.0` 并打印局域网地址 | 通过 | 验收脚本 A1 |
| 双客户端注册并登录 `lobby` | 通过 | 验收脚本 B1 |
| 后登录者触发“进入房间”通知 | 通过 | 验收脚本 B2 |
| 中文消息广播到其他客户端 | 通过 | 验收脚本 C1、`test_broadcast_and_ack` |
| 私聊仅在线投递，目标离线返回 `TARGET_OFFLINE` | 通过 | 验收脚本 D1、`test_private_message_*` |
| 多房间隔离：其他房间收不到本房间消息 | 通过 | 验收脚本 E1、`test_create_join_and_isolation` |
| `/quit` 收到确认并广播离开通知 | 通过 | 验收脚本 F1、`test_quit_ack_and_leave_notification` |
| 客户端退出后服务端仍接受新连接 | 通过 | 验收脚本 G1、`test_abrupt_disconnect_keeps_server_alive` |
| 客户端强制断开不影响服务端 | 通过 | `test_abrupt_disconnect_keeps_server_alive` |
| 超长帧与坏帧被拒绝 | 通过 | `test_oversized_frame_rejected`、`test_bad_frame_rejected` |
| 端口被占用时启动失败并提示 | 通过 | `test_port_in_use_reports_failure` |
| 5 客户端并发广播无丢失、无重复 | 通过 | `test_concurrent_broadcast_no_loss` |
| 全站列表跨房间显示用户与房间 | 通过 | `test_users_lists_all_online_across_rooms` |
| 连续发送 50 条房间消息不丢、不触发限流 | 通过 | `test_fifty_consecutive_messages` |
| 昵称默认等于用户名、改名后广播与列表显示新昵称 | 通过 | `test_change_nickname_updates_broadcast_sender` |
| 昵称重复（含大小写）被拒绝 | 通过 | `test_duplicate_nickname_rejected`、`test_nickname_conflict_is_case_insensitive` |
| 按昵称私聊 | 通过 | `test_private_message_by_nickname` |
| 文件上传下载往返一致、sha256 匹配 | 通过 | `test_small_file_roundtrip`、CLI 文件测试 |
| 中文文件名、空文件 | 通过 | `test_chinese_filename_preserved`、`test_empty_file_roundtrip` |
| 超限、乱序、校验失败、非成员下载被拒绝 | 通过 | `test_file_too_large_rejected` 等 4 个用例 |
| 客户端 `/send` 上传 100 KiB 文件并由另一客户端 `/get` 下载 | 通过 | 2026-11-25 CLI 文件测试，sha256 一致 |
| 两个 CLI 进程互发中文并正常退出 | 通过 | `CliProcessTests.test_cli_roundtrip` |

证据明细：全量测试为 `python3 -m unittest discover -s tests -v`；本机验收脚本为临时脚本，不随仓库提交，其结论已在上表按项记录。

## 局域网演示步骤（未执行）

前置条件：

- 两台设备位于可互访的同一子网。
- 主机防火墙允许对应 TCP 端口入站。
- 服务端以 `--host 0.0.0.0` 启动。

步骤：

1. 在服务端主机执行 `python3 server.py --host 0.0.0.0 --port 9000`。
2. 用 `ifconfig` 或系统网络设置确认 Wi-Fi 接口的真实 IP；启动横幅中的“局域网地址”可能指向虚拟网卡（本机实测为 `172.20.0.1`），需要人工核实。
3. 在同学设备执行 `python3 client.py --host <服务端局域网IP> --port 9000`。
4. 重复本机验收表中的消息、私聊、房间隔离与 `/quit` 场景。

以上步骤**尚未在真实第二台设备上执行**，不得记为已验证。

## 仍未验证

1. 局域网跨机连接（无第二台设备）。
2. 断线自动重连（当前不提供该功能，断线后需手动重连）。
3. 超过 5 个客户端或长时间运行的稳定性。
4. Windows / Linux 终端下的交互渲染与 `readline` 行为。
5. 移动热点、公共 Wi-Fi 客户端隔离等网络条件。
6. 接近 1 MiB 上限的文件在真实网络下的传输耗时与稳定性。
7. 磁盘空间不足、文件类型异常等故障路径。
8. Windows 桌面 UI 的布局、交互、高 DPI、中文字体和异常提示。
9. Windows 单 EXE 构建、未安装 Python 的干净环境运行、ZIP 解压启动。
10. 打包资源 `schema.sql`、UI 资源、SQLite WAL 与上传目录在冻结程序中的定位。
11. 同一 EXE 的服务端模式与客户端模式切换。
12. 单 EXE 未签名时的 SmartScreen/Defender 行为。

## Windows 桌面 UI 与单 EXE 构建验收（未执行）

当前只完成 UI、分发要求和可行性文档，未创建 GUI 代码，未安装 PyInstaller，未生成 EXE，未创建发布 ZIP。

后续冻结 UI 框架和单 EXE 启动方式后，操作必须按以下顺序记录证据：

1. 在用户的 Windows x64 电脑运行现有源码测试，确认基线全部通过。
2. 安装固定版本 GUI 依赖、PyInstaller，并记录 Python、Windows 和架构版本。
3. 先在源码模式验证桌面 UI 的完整业务和线程安全。
4. 把 `schema.sql`、UI 资源和持久数据路径适配到单 EXE。
5. 生成单个可启动 EXE，并在未安装 Python 的干净环境测试。
6. 验证启动页的服务端模式、客户端模式和局域网连接。
7. 生成源码包、运行包与 SHA-256 清单，确认运行包不含源码。

在上述操作实际完成前，不得把 Windows EXE 标记为已构建、已测试或可交付。

## 证据记录原则

- 记录命令、运行环境、日期、范围和关键结果，不粘贴完整日志。
- 变更代码后，旧测试结果不再自动代表当前版本。
- 安装成功、代码存在、测试通过、用户验收和发布授权分别记录。
