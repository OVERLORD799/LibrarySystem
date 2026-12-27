# LibrarySystem · 图书管理系统

山东大学《数据库应用技术》课程大作业。教材第 10 章仅作参考，项目范围以[课程考核说明](数据库应用技术大作业考核说明%281%29.pptx)为准。

**R2-A 已完成 P1 设计同步，停在 `feature/design-sync` 等待负责人独立审查。** 目前可运行本机双进程、健康窗口与 SQL Server 连接探测。OpenAPI 3.1 共 36 项操作，只有 `GET /api/health` 已实现。登录、会话、角色主界面、五个管理模块、CSV 导入及正式数据库备份均未交付。所有测试账户禁用，不能登录。

[本轮验证报告](docs/06_testing/round2a_verification.md) · [决策记录](docs/02_architecture/design_decisions.md) · [项目进度](docs/05_workflows/progress.md) · [开发环境](docs/05_workflows/development_environment.md) · [分支流程](docs/05_workflows/git_workflow.md) · [R1 历史报告](docs/06_testing/round1_verification.md)

## 在本机查看运行效果

当前默认测试库为 `LibrarySystem_Test_R2A`。R1 原库保留，另有只用于演练的 `LibrarySystem_Test_R2A_Migration`。从项目根目录打开两个 PowerShell 终端，分别运行以下两行。服务端启动后，客户端会自动检查连接。

```powershell
& ./build/msvc-x64/bin/Release/LibraryServer.exe
& ./build/msvc-x64/bin/Release/LibraryClient.exe
```

默认地址为 `http://127.0.0.1:18080/api/health`。正常时显示“连接正常”，也可点击“重新检查”。关闭窗口后，在服务端终端按 Ctrl+C 结束。新环境或没有构建产物时，先按[开发环境与构建说明](docs/05_workflows/development_environment.md)准备依赖和新测试库。请勿对已有库重复建库。

## 项目目标

- 让系统管理员管理图书类别、图书、读者类别和读者，并只读查询所有借阅记录。读者仅办理和查询本人借阅。
- 最终交付设计文档、可恢复的数据库完整备份和可运行程序，三者内容保持一致。
- 以需求编号关联设计、实现和验证结果，为团队与 AI 协作保留可复查的变更记录。

## 技术环境

| 用途 | 本项目环境 | 依据 |
| --- | --- | --- |
| 运行与开发 | Windows 11、C++17、MSVC x64、VS Code、CMake | 课程允许 Windows 10 或 11，要求使用 C++。工具链由项目选定 |
| 客户端 | Qt 6.12.1 Widgets、Network、Designer | Qt 窗口与异步 HTTP 请求，不连接数据库 |
| 服务端 | cpp-httplib 0.72.0、nlohmann/json 3.12.0 | 本机 HTTP/1.1 和 JSON，REST 资源与 RPC 动作混合 |
| 数据库 | SQL Server Express 2022、SSMS、ODBC Driver 18 | 默认采用 Windows 集成身份，从外部 JSON 读取连接配置 |
| 文档与绘图 | Markdown、UTF-8、Mermaid Preview、Draw.io | 项目工作格式，最终报告另按课程版式排版 |
| 版本管理 | Git | 使用当前目录下的本地仓库 |

课程要求前后端分离，程序分接口层、业务层、数据层，数据库连接配置从文件读取。P0 确认采用双进程、构造函数注入、业务层声明 Store、数据层提供实现。数据字典、C++ 接口签名及 HTTP 契约均已有评审稿。

## 工程目录

项目根目录为当前的 `library_system/`，项目名为 LibrarySystem。

| 路径 | 职责 |
| --- | --- |
| [docs/01_requirements/](docs/01_requirements/) | 需求、功能结构图、追踪矩阵和评审问题 |
| [docs/02_architecture/](docs/02_architecture/) | 架构决策、分层与业务边界 |
| [docs/03_database/](docs/03_database/) | 数据库需求、概念、逻辑、物理设计、ER 图和数据字典 |
| [docs/04_interfaces/](docs/04_interfaces/) | OpenAPI、请求与响应约定、内部接口、错误码 |
| [docs/05_workflows/](docs/05_workflows/) | 环境复现、开发进度与后续工作流程 |
| [docs/06_testing/](docs/06_testing/) | 验证报告、窗口截图和脱敏执行记录 |
| [src/client/](src/client/) | LibraryClient 的窗口、网络请求与启动入口 |
| [src/server/](src/server/) | 服务端入口、四个业务模块契约、health 和 infra |
| [include/library/](include/library/) | 无框架依赖的公共领域类型 |
| [cmake/](cmake/)、[tools/](tools/) | 固定版本依赖、Qt 准备与独立测试库初始化 |
| [database/scripts/](database/scripts/) | SQL Server 2022 建表、预置管理员、测试数据、只读检查与升级演练 |
| [database/backups/](database/backups/) | 本地保存课程备份，实际备份单独打包，不纳入 Git |
| [config/](config/) | [服务端脱敏示例](config/server.example.json)，本机实际配置不入库 |
| [tests/](tests/) | CTest、双进程联调、SQL 约束与并发、OpenAPI 和文档核查 |
| [AGENTS.md](AGENTS.md)、[.gitignore](.gitignore) | AI 协作规则和 Git 忽略规则 |

空目录用 `.gitkeep` 占位。保留原有的 [VS Code 构建任务](.vscode/tasks.json)、[示例源码](main.cpp)和本机编译产物。构建任务仅针对当前活动文件。

## 开发阶段与进度

| 阶段 | 预期成果 | 当前进度 |
| --- | --- | --- |
| 1. 工程初始化与需求分析 | 目录、协作规范、需求规格、功能图和追踪矩阵 | 保留 21 项原编号并增加 10 项 P1 需求 |
| 2. 架构与系统功能设计 | 分层职责、模块边界和方案选择 | 已确定三层职责和四个业务模块 |
| 3. 数据库、接口与流程设计 | 数据库四部分设计、接口约定和关键事务 | 已按 P1 同步 37 列、36 项 HTTP 操作及 12 张 Mermaid 图 |
| 4. 实现与联调 | 业务程序、数据库、连接配置与联调记录 | 骨架与健康检查已验证，业务未实现 |
| 5. 测试与课程交付 | 验收记录、最终文档、备份恢复验证与提交包 | 已做基础验证，最终验收与交付未开展 |

## 设计文档索引

1. [需求规格说明书](docs/01_requirements/requirements.md)记录功能、权限、例外、考核分值与待确认事项。评审时先读第 8 节。
2. [功能结构图源码](docs/01_requirements/function_structure.mmd)展示角色、主界面、管理模块共同要求及管理员只读查询入口。在 VS Code 中打开文件并运行 Mermaid Preview 的 **Preview Diagram**。
3. [需求追踪矩阵](docs/01_requirements/traceability_matrix.md)将需求关联至实现文件、契约和测试结果。未实现的业务保留 `TBD`，测试编号可查实际状态。
4. [系统架构](docs/02_architecture/system_architecture.md)、[三层职责](docs/02_architecture/p017_layers.md)及[业务模块、权限与用例](docs/02_architecture/p018_modules.md)。
5. [数据库需求分析](docs/03_database/database_requirements.md)、[概念设计](docs/03_database/conceptual_design.md)、[逻辑设计](docs/03_database/logical_design.md)、[物理设计](docs/03_database/physical_design.md)、[数据字典](docs/03_database/data_dictionary.md)及[ER 图源码](docs/03_database/er_diagram.mmd)。
6. [OpenAPI 3.1](docs/04_interfaces/openapi.yaml)、[C++ 模块接口](docs/04_interfaces/module_interfaces.md)及[错误码](docs/04_interfaces/error_codes.md)。

最终设计文档的六项必备内容及排版要求见需求规格第 6 节。当前 Markdown 资料供开发和评审使用，最终交付文档尚未编制。

## P1 与测试入口

- **身份**　预置管理员，管理员建读者时同事务开户。认证设计使用成熟加盐哈希和进程内固定两小时会话。凭据初始化和登录尚未实现。
- **流通**　BookID 对应书目，非空 ISBN 唯一。每册有 CopyID，库存动态统计。GUI 与 CSV 设计共用 1000 册以内的原子批次。关联删除受限，历史不物删。
- **借阅**　按当前类别检查上限与借期，保存当次类别名、期限及 DueAt，逾期实时计算。本人在借记录可在借出后 10 分钟内含边界撤销。具体见[流程和图索引](docs/05_workflows/business_flows.md)与[数据库 ER 图](docs/03_database/er_diagram.png)。
- **验证**　[测试计划](docs/06_testing/test_plan.md)与[用例](docs/06_testing/test_cases.md)区分已执行和计划测试。阶段基线由 [baselines.json](tests/baselines.json) 管理。已执行的 SQL 事务测试不能替代业务接口验收。

## 后续待办

1. 负责人审查[设计建议](docs/02_architecture/design_decisions.md)、[接口清单](docs/04_interfaces/api_conventions.md)及数据库演练结果，确定密码库与读者改号时登录名策略。合并、进入 R2-B 和新依赖需另行授权。
2. 后续建议依次推进认证、图书类别、书目和副本、读者模块、借阅模块及综合验收。当前不自动进入下一轮。
3. 核对分工、贡献排名方式和本学期截止时间。考核说明第 8 页写明 12 月 31 日晚上 12 点前，未标年份。正式排版、完整备份恢复及提交包待完成。
