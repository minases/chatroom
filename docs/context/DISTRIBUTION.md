# Windows 运行包与分发约定

> 核验日期：2026-11-30
>
> 状态：Actions 已构建成功，EXE 与 ZIP 已生成并通过格式/哈希核验；Windows 实机验收未执行。
>
> 本文件是 Windows 运行包结构和发布要求的权威来源；总体决定见 [DECISIONS](DECISIONS.md) D-018，当前进展见 [NOW](NOW.md)，操作记录见 [RUNBOOK](RUNBOOK.md)。

## 已确认要求

- 仅支持 Windows x64。
- 通过 GitHub Actions 的 `windows-latest` 运行器构建（D-022），用户 Windows 电脑用于实机验收。
- 最终用户通过一个 EXE 启动应用，不需要安装 Python。
- 数据库、上传文件和日志不得嵌入 EXE，需作为独立运行数据管理。
- 数据库与上传文件位于 EXE 同级 `data/`（D-021）。
- 源码包与运行包分开存放和交付。
- 不提供代码签名证书；产物按未签名程序记录。
- 不预置演示账号；首次启动使用空数据库。
- 服务端可在局域网访问，其他 Windows x64 设备能够连接。

## 目标运行包

以下是建议布局，数据目录的最终位置仍需实现时确认：

```text
ChatRoom-Windows-x64/
├── ChatRoom.exe
├── data/
│   ├── chatroom.db       # 首次运行生成
│   ├── uploads/          # 文件传输目录
│   └── logs/             # 如实现日志文件
├── README-Windows.txt
└── SHA256SUMS.txt
```

源码包应独立生成，不放入运行包。课程报告、测试和开发文档属于源码交付，不属于最终用户运行必需文件。

## 打包约束

- “一个 EXE”是已确认交付要求。PyInstaller 的普通 onedir 目录形态本身不满足该要求；应选择单文件构建或其他具有同等用户体验且经过验证的单入口方案。
- 打包资源必须包含建库所需 `schema.sql` 和 UI 资源。
- 持久数据路径必须相对 EXE 所在位置或明确的用户数据目录确定，不能使用单文件解压产生的临时目录。
- 程序必须避免依赖当前终端工作目录；从资源管理器双击 EXE 时应能正确定位数据。
- 构建产物需要记录 Windows 版本、架构、Python 版本、PyInstaller 版本和依赖版本。
- 无签名证书时，可能触发 SmartScreen 或 Windows Defender 警告；需在 README 中说明来源、哈希与源码核验方式，不承诺消除误报。

## 待确认事项

- Windows 10/11 的最低版本和实际验收机器条件。
- 运行包版本命名、ZIP 名称和是否发布 GitHub Release。
- 是否在运行包 README 中附带局域网 IP 和防火墙排查说明（计划包含）。

## 发布验收

只有在以下事项完成并有当前证据后，运行包才可标记为可交付：

1. Windows x64 上源码全量测试通过。
2. 单个 EXE 在未安装 Python 的干净环境启动。
3. UI 完整业务流程通过。
4. 重启后数据库、历史消息和文件元数据保留。
5. 两个 Windows x64 客户端通过局域网通信。
6. 源码包与运行包分开生成，运行包不含开发源码。
7. SHA-256 清单已生成并复核。
8. 未见明显杀毒误报，或已明确记录警告和处理说明。

已发布 v1.0.0（2026-11-30，<https://github.com/minases/chatroom/releases/tag/v1.0.0>）：附件为 `ChatRoom-Windows-x64.zip` 与 `SHA256SUMS.txt`。已生成（run 46446318224）：`ChatRoom.exe` 40.5 MB（PE32+ x86-64 GUI）、`ChatRoom-Windows-x64.zip` 38 MB、`SHA256SUMS.txt`；EXE 的 SHA256 为 `d607c464901e051513239ad4b88c82e90ff7ce7b622f94aaee99024d2657a9ce`。Windows 实机与局域网验收仍未执行。
