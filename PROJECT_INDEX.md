# 项目索引

项目定位：一个以 Python 实现的多聊天室 TCP 聊天室。终端版与 PySide6 桌面 UI 源码均已完成，正在通过 GitHub Actions 构建 Windows x64 单 EXE 便携运行包。

索引是条件路由，不是必读清单。先按任务选择入口，再定位具体章节。

## 按任务路由

| 当前任务 | 读取入口 | 停止条件 |
|---|---|---|
| 接手或继续开发 | [NOW](docs/context/NOW.md) | 已了解目标、当前进展、阻塞和下一步 |
| 查看开发计划与里程碑 | [PLAN](docs/context/PLAN.md) | 已确认当前阶段、产出与验收标准 |
| 确认产品范围或已定方案 | [DECISIONS](docs/context/DECISIONS.md) | 已找到对应决策及其范围 |
| 实现或修改协议帧 | [protocol](docs/protocol.md) | 已确认帧字段、错误码与分帧规则 |
| 修改表结构或查询 | [data-model](docs/data-model.md) → [schema.sql](schema.sql) | 已确认表、约束与迁移关系 |
| 修改入口、代码或配置 | [MAP](docs/context/MAP.md) → 目标文件 | 已确认实际文件和依赖关系 |
| 实现桌面 UI 或调整交互 | [UI 约定](docs/context/UI.md) → [gui/](gui/) | 已确认界面职责、业务映射和验收边界 |
| 修改 GUI 代码或线程桥接 | [gui/app.py](gui/app.py)、[gui/main_window.py](gui/main_window.py)、[gui/backend.py](gui/backend.py) | 已定位到具体页面或桥接层 |
| 制作单 EXE、源码包或运行包 | [分发约定](docs/context/DISTRIBUTION.md) → [RUNBOOK](docs/context/RUNBOOK.md) | 已确认产物结构、构建前置和验证缺口 |
| 运行、测试、联机演示 | [RUNBOOK](docs/context/RUNBOOK.md) | 已确认前置条件和验证方式 |
| 跑测试或本机演示 | [scripts/run_tests.sh](scripts/run_tests.sh)、[scripts/demo_local.sh](scripts/demo_local.sh) | 已确认命令与预期输出 |
| 分析失败、并发或安全风险 | [RISKS](docs/context/RISKS.md) | 已找到有证据的风险或明确标记“待核实” |
| 对比 GitHub 方案或协议 | [可行性报告](docs/chatroom-feasibility-report.md) §4–§6 | 已获得所需实现方式与取舍 |
| 查看长期协作规则 | [AGENTS](AGENTS.md) | 已完整理解适用规则 |
| 生成或查看课程报告 | [REPORT.md](REPORT.md) / [REPORT.docx](REPORT.docx) | 已找到对应章节或附录代码 |
| 追溯已归档的决定或证据 | [历史索引](history/README.md) | 只读命中的历史条目及必要上下文 |

## 当前职责文件

| 职责 | 权威文件 |
|---|---|
| 项目用途、文档入口 | [README.md](README.md) |
| 长期规则与读写约束 | [AGENTS.md](AGENTS.md) |
| 任务路由 | 本文件 |
| 开发计划与里程碑 | [docs/context/PLAN.md](docs/context/PLAN.md) |
| 当前目标、进展、阻塞 | [docs/context/NOW.md](docs/context/NOW.md) |
| 目录、运行时、配置和部署关系 | [docs/context/MAP.md](docs/context/MAP.md) |
| 有证据的操作和验证步骤 | [docs/context/RUNBOOK.md](docs/context/RUNBOOK.md) |
| 已确认决定 | [docs/context/DECISIONS.md](docs/context/DECISIONS.md) |
| 风险、问题和验证缺口 | [docs/context/RISKS.md](docs/context/RISKS.md) |
| Windows 桌面 UI 约定 | [docs/context/UI.md](docs/context/UI.md) |
| Windows 单 EXE 与运行包约定 | [docs/context/DISTRIBUTION.md](docs/context/DISTRIBUTION.md) |
| 通信协议规范 | [docs/protocol.md](docs/protocol.md) |
| 数据模型与表结构说明 | [docs/data-model.md](docs/data-model.md) |
| 建表 DDL | [schema.sql](schema.sql) |
| 测试入口 | [tests/](tests/)、[scripts/run_tests.sh](scripts/run_tests.sh) |
| 桌面 UI 源码 | [gui/](gui/)、[gui/app.py](gui/app.py) |
| Windows 构建配置 | [packaging/build.spec](packaging/build.spec)、[packaging/build_windows.ps1](packaging/build_windows.ps1)、[.github/workflows/build-windows.yml](.github/workflows/build-windows.yml) |
| 界面截图 | [docs/assets/](docs/assets/) |
| 本机演示脚本 | [scripts/demo_local.sh](scripts/demo_local.sh) |
| 技术调研与路线比较 | [docs/chatroom-feasibility-report.md](docs/chatroom-feasibility-report.md) |
| Windows 分发研究背景 | [docs/chatroom-feasibility-report.md](docs/chatroom-feasibility-report.md) §13 |
| 历史归档索引 | [history/README.md](history/README.md) |
| 课程报告（提交用） | [REPORT.md](REPORT.md)、[REPORT.docx](REPORT.docx) |

## 当前状态入口

项目是否已有代码、入口、测试或可用功能，只以 [NOW](docs/context/NOW.md) 为准。本文件只负责路由，不复制当前状态正文。

## 维护条件

- 新增关键入口、模块、配置、测试或文档时，更新本文件的职责表或路由。
- 文档改名或移动时，修正直接相关链接，不复制专题正文。
- 入口保持稳定时，不因普通内容修订反复改写本文件。
