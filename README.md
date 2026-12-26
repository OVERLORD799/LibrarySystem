# LibrarySystem · 图书管理系统

山东大学《数据库应用技术》课程大作业。教材第 10 章仅作参考，项目范围以[课程考核说明](数据库应用技术大作业考核说明%281%29.pptx)为准。

**第一轮工程建设已完成，等待负责人评审。** 本机双进程、HTTP 健康检查和 SQL Server 测试库已连通。OpenAPI 共 35 项操作，只有 `GET /api/health` 已实现。两种登录、角色主界面、业务管理和正式数据库备份尚未完成。根目录的 `main.cpp` 仍是独立练习文件。

[本轮验证报告](docs/06_testing/round1_verification.md) · [项目进度](docs/05_workflows/progress.md) · [数据库 ER 图](docs/03_database/er_diagram.png) · [接口清单](docs/04_interfaces/api_conventions.md)

## 在本机查看运行效果

当前电脑已创建独立数据库 `LibrarySystem_Test_R1`。从项目根目录打开两个 PowerShell 终端，分别运行以下两行。服务端启动后，客户端会自动检查连接。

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
| [database/scripts/](database/scripts/) | SQL Server 2022 建表、测试数据、只读检查 |
| [database/backups/](database/backups/) | 本地保存课程备份，实际备份单独打包，不纳入 Git |
| [config/](config/) | [服务端脱敏示例](config/server.example.json)，本机实际配置不入库 |
| [tests/](tests/) | CTest、双进程联调、SQL 约束与并发、OpenAPI 和文档核查 |
| [AGENTS.md](AGENTS.md)、[.gitignore](.gitignore) | AI 协作规则和 Git 忽略规则 |

空目录用 `.gitkeep` 占位。保留原有的 [VS Code 构建任务](.vscode/tasks.json)、[示例源码](main.cpp)和本机编译产物。构建任务仅针对当前活动文件。

## 开发阶段与进度

| 阶段 | 预期成果 | 当前进度 |
| --- | --- | --- |
| 1. 工程初始化与需求分析 | 目录、协作规范、需求规格、功能图和追踪矩阵 | P0 已确认，补充问题见需求第 8 节 |
| 2. 架构与系统功能设计 | 分层职责、模块边界和方案选择 | 已确定三层职责和四个业务模块 |
| 3. 数据库、接口与流程设计 | 数据库四部分设计、接口约定和关键事务 | 第一轮评审稿已完成 |
| 4. 实现与联调 | 业务程序、数据库、连接配置与联调记录 | 骨架与健康检查已验证，业务未实现 |
| 5. 测试与课程交付 | 验收记录、最终文档、备份恢复验证与提交包 | 已做基础验证，最终验收与交付未开展 |

## 设计文档索引

1. [需求规格说明书](docs/01_requirements/requirements.md)记录功能、权限、例外、考核分值与待确认事项。评审时先读第 8 节。
2. [功能结构图源码](docs/01_requirements/function_structure.mmd)展示角色、主界面、管理模块共同要求及管理员只读查询入口。在 VS Code 中打开文件并运行 Mermaid Preview 的 **Preview Diagram**。
3. [需求追踪矩阵](docs/01_requirements/traceability_matrix.md)将需求关联至实现文件、契约和测试结果。尚未确定的实现或测试编号为 `TBD`。
4. [系统架构](docs/02_architecture/system_architecture.md)、[三层职责](docs/02_architecture/p017_layers.md)及[业务模块、权限与用例](docs/02_architecture/p018_modules.md)。
5. [数据库需求分析](docs/03_database/database_requirements.md)、[概念设计](docs/03_database/conceptual_design.md)、[逻辑设计](docs/03_database/logical_design.md)、[物理设计](docs/03_database/physical_design.md)、[数据字典](docs/03_database/data_dictionary.md)及[ER 图源码](docs/03_database/er_diagram.mmd)。
6. [OpenAPI 3.1](docs/04_interfaces/openapi.yaml)、[C++ 模块接口](docs/04_interfaces/module_interfaces.md)及[错误码](docs/04_interfaces/error_codes.md)。

最终设计文档的六项必备内容及排版要求见需求规格第 6 节。当前 Markdown 资料供开发和评审使用，最终交付文档尚未编制。

## 后续待办

- 评审账户开通、ISBN 唯一性、类别选择、关联删除、借阅限制与撤销条件。未固化撤销时限。
- 确认组员、分工和贡献排名方式，核对本学期截止时间。考核说明第 8 页写明 12 月 31 日晚上 12 点前，未标年份。
- 负责人审查数据库、接口契约和架构后，再决定首批业务实现范围。当前不批量开发业务。
