# LibrarySystem · 图书管理系统

山东大学《数据库应用技术》课程大作业。教材第 10 章仅作参考，项目范围以[课程考核说明](数据库应用技术大作业考核说明%281%29.pptx)为准。

**R4 · 本机业务集成版，停在 `integration/business` 等负责人审查。** [交付报告、真实窗口与源码导读](docs/06_testing/swarm_verification.md) · [协作看板](docs/05_workflows/swarm_board.md) · [缺陷与复验](docs/06_testing/swarm_defects.md) · [开发环境](docs/05_workflows/development_environment.md)

## 在本机登录

本机已准备 Release、SQL Server 开发库和三个可用账户。请在项目根目录用当前 Windows 用户的 PowerShell 7 运行。本机普通终端若找不到 pwsh，可先在 Windows PowerShell 运行下面一行进入现有 PowerShell 7。无需修改系统 PATH。

```powershell
& "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\native\powershell\pwsh.exe" -NoProfile
```

第一条启动本机服务并打开登录窗口，第二条将管理员密码复制到本机剪贴板，不打印密码。

```powershell
./tools/start_local.ps1
./tools/dev_accounts.ps1 -CopyFor demo.admin
```

在账号框输入 `demo.admin`，粘贴密码并回车。点击“退出登录”，等到“已安全退出登录”再切换身份。读者使用 `0001` 或 `读者乙`，分别通过 `./tools/dev_accounts.ps1 -CopyFor '0001'` 或 `./tools/dev_accounts.ps1 -CopyFor '读者乙'` 取对应密码。前导零不可丢。使用后清空剪贴板及历史，避免剪贴板同步。不要分享私有文件。

- 管理员可维护图书类别、书目与副本、读者类别与资料，并只读查询借阅记录。选中书目后可打开馆藏副本页。CSV 使用 UTF-8，首行为 `BookID,Quantity,ShelfLocation`，预览不写库，每批最多 1000 册。
- 读者在“图书查询与借阅”选书，在“当前借阅”办理归还或撤销，在“历史借阅”查看终态。撤销期限为借出后 10 分钟，包含边界。开发样例 `0001` 已有五笔在借，体验新借可选 `读者乙`。实际操作会保存到 Dev，测试请使用专库。
- 关闭客户端后，用 `./tools/start_local.ps1 -StopServer` 停止脚本启动的服务端。本机地址 `http://127.0.0.1:18080`，默认使用 [Dev 配置](config/server.example.json)。自动测试另用 [Integration 配置](config/integration.example.json)。
- 复测正式版可运行 `./tests/release_desktop.ps1`。新环境先按[开发环境与构建说明](docs/05_workflows/development_environment.md)准备 SDK、库和私有凭据。已有库无需初始化。

## 项目目标

- 让系统管理员管理图书类别、图书、读者类别和读者，并只读查询所有借阅记录。读者仅办理和查询本人借阅。
- 最终交付设计文档、可恢复的数据库完整备份和可运行程序，三者内容保持一致。
- 以需求编号关联设计、实现和验证结果，为团队与 AI 协作保留可复查的变更记录。

## 技术环境

| 用途 | 本项目环境 | 依据 |
| --- | --- | --- |
| 运行与开发 | Windows 11、C++17、MSVC x64、VS Code、CMake | 课程允许 Windows 10 或 11，要求使用 C++。工具链由项目选定 |
| 客户端 | Qt 6.12.1 Widgets、Network、Svg、Designer | Qt 窗口与异步 HTTP 请求，不连接数据库 |
| 服务端 | cpp-httplib 0.72.0、nlohmann/json 3.12.0 | 本机 HTTP/1.1 和 JSON，REST 资源与 RPC 动作混合 |
| 认证 | libsodium 1.0.23、Argon2id | 随机盐，服务端内存令牌，固定两小时 |
| 数据库 | SQL Server Express 2022、SSMS、ODBC Driver 18 | 默认采用 Windows 集成身份，从外部 JSON 读取连接配置 |
| 文档与绘图 | Markdown、UTF-8、Mermaid Preview、Draw.io | 项目工作格式，最终报告另按课程版式排版 |
| 版本管理 | Git | 使用当前目录下的本地仓库 |

课程要求前后端分离、三层程序结构与外部连接配置。Qt 独立进程仅访问回环 HTTP。服务端按 Handler → Service → Store 抽象 → SqlStore 组织，构造函数注入依赖。所有业务都通过 SQL Server 读写，三条代码导读见[业务报告](docs/06_testing/swarm_verification.md)。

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
| [src/server/](src/server/) | 服务端入口、auth、health、books、readers、loans 和共享 infra |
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
| 3. 数据库、接口与流程设计 | 数据库四部分设计、接口约定和关键事务 | 认证库 38 列，36 项 HTTP 操作和 12 张 Mermaid 图 |
| 4. 实现与联调 | 业务程序、数据库、连接配置与联调记录 | 36 项 HTTP 操作及两种角色的实际页面，独立验收覆盖 A 至 H |
| 5. 测试与课程交付 | 验收记录、最终文档、备份恢复验证与提交包 | R4 验收范围见报告。正式排版、数据库备份恢复与课程交付另行授权 |

## 设计文档索引

1. [需求规格说明书](docs/01_requirements/requirements.md)记录功能、权限、例外、考核分值与待确认事项。评审时先读第 8 节。
2. [功能结构图源码](docs/01_requirements/function_structure.mmd)展示角色、主界面、管理模块共同要求及管理员只读查询入口。在 VS Code 中打开文件并运行 Mermaid Preview 的 **Preview Diagram**。
3. [需求追踪矩阵](docs/01_requirements/traceability_matrix.md)将 31 项需求关联至实现、契约和[80 个正式用例](docs/06_testing/test_cases.md)。
4. [系统架构](docs/02_architecture/system_architecture.md)、[三层职责](docs/02_architecture/p017_layers.md)及[业务模块、权限与用例](docs/02_architecture/p018_modules.md)。
5. [数据库需求分析](docs/03_database/database_requirements.md)、[概念设计](docs/03_database/conceptual_design.md)、[逻辑设计](docs/03_database/logical_design.md)、[物理设计](docs/03_database/physical_design.md)、[数据字典](docs/03_database/data_dictionary.md)及[ER 图源码](docs/03_database/er_diagram.mmd)。
6. [OpenAPI 3.1](docs/04_interfaces/openapi.yaml)、[C++ 模块接口](docs/04_interfaces/module_interfaces.md)及[错误码](docs/04_interfaces/error_codes.md)。

最终设计文档的六项必备内容及排版要求见需求规格第 6 节。当前 Markdown 资料供开发和评审使用，最终交付文档尚未编制。

## 设计与验收入口

- [身份与会话](docs/04_interfaces/authentication.md)说明本机激活、Argon2id、账户版本、注销与会话复核。管理员新增读者时同步开户，改号同步变更登录名，保留原密码和借阅历史。
- [流程图](docs/05_workflows/business_flows.md)和[当前 ER 图](docs/06_testing/evidence/swarm/diagrams/er_diagram.png)描述书目与副本、动态库存、统一批次、借阅规则和快照。结构回归与业务验收分别记录。
- [计划](docs/06_testing/test_plan.md)、[用例](docs/06_testing/test_cases.md)与[阶段基线](tests/baselines.json)保留 [R1](docs/06_testing/round1_verification.md)、[R2-A](docs/06_testing/round2a_verification.md) 和 [R2-B](docs/06_testing/round2b_verification.md) 的证据。

### 常用验证

已完成本机配置后，在 PowerShell 7 执行下列命令。联调启动临时回环进程，真实业务测试会在指定测试库保留记录。不要并发跑同一库或多个桌面测试。部署、测试驱动构建和 SQL 专库保护见[复现说明](docs/05_workflows/development_environment.md)。

```powershell
ctest --preset release
./tests/run_integration.ps1 -Suite http
./tests/run_business.ps1 -Module BusinessE2E
./tests/run_business.ps1 -Module BusinessE2E -Suite gui
python tests/check_git.py --business
```

## 后续待办

1. 负责人审查[当前进度](docs/05_workflows/progress.md)、[接口清单](docs/04_interfaces/api_conventions.md)、[实测结果](docs/06_testing/swarm_verification.md)和[本地分支](docs/05_workflows/git_workflow.md)。
2. 保留 main、原始证据与全部工作树。是否合并或清理须由负责人单独决定。
3. 核对分工、贡献排名方式和本学期截止时间。考核说明第 8 页写明 12 月 31 日晚上 12 点前，未标年份。正式排版、完整备份恢复及提交包待完成。
