# Python 多房间聊天室

本项目面向网络编程演示，使用 Python 和终端命令行实现多房间聊天室客户端/服务端。已确认的产品范围和边界以 [DECISIONS](docs/context/DECISIONS.md) 为准，开发计划以 [PLAN](docs/context/PLAN.md) 为准。

## 当前状态

处于初步开发阶段：M0 工程基线已完成（协议规范、数据模型、建表脚本、Git 初始化），**代码尚未开始，尚无可用启动方式**。详细的当前目标、进展、阻塞和下一步见 [NOW](docs/context/NOW.md)；不得把规划中的功能视为现有能力。

## 使用方式

待核实：应用入口、启动参数、账号流程和数据库初始化尚未实现。当前没有可复制的已执行启动方式；M5 完成后在 [RUNBOOK](docs/context/RUNBOOK.md) 记录实际命令、前置条件和验证结果。

## 文档入口

- [项目索引](PROJECT_INDEX.md)：按任务定位资料。
- [开发计划](docs/context/PLAN.md)：里程碑、产出与验收标准。
- [协作规则](AGENTS.md)：读写范围、修改和验证约定。
- [当前进度](docs/context/NOW.md)：接续工作的第一入口。
- [协议规范](docs/protocol.md)：帧格式、错误码与分帧规则。
- [数据模型](docs/data-model.md)：表结构、约束与生命周期。
- [项目关系图](docs/context/MAP.md)：目录、运行时与配置关系。
- [运行手册](docs/context/RUNBOOK.md)：已验证操作与待执行验证。
- [已确认决定](docs/context/DECISIONS.md)：范围与方案依据。
- [风险清单](docs/context/RISKS.md)：阻碍、风险和验证缺口。
- [可行性报告](docs/chatroom-feasibility-report.md)：GitHub 调研、实现方式和路线比较。
- [历史索引](history/README.md)：需要追溯时使用。

## 环境

环境及运行时关系的权威记录见 [MAP](docs/context/MAP.md)。本机回环地址的临时监听已在当前执行环境实测可用，但聊天室服务端监听、双客户端联机和局域网连接尚未验证，状态见 [NOW](docs/context/NOW.md)。
