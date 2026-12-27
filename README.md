# LibrarySystem · 图书管理系统

山东大学《数据库应用技术》课程大作业。教材第 10 章仅作参考，项目范围以[课程考核说明](数据库应用技术大作业考核说明%281%29.pptx)为准。

**R5.1 · 课程候选目录**　[演示账户与十五项验收](docs/06_testing/round5_1_verification.md) · [R5 交付报告与四十项验收](docs/06_testing/round5_verification.md) · [交付清单](docs/07_delivery/release_manifest.md) · [协作看板](docs/05_workflows/release_swarm_board.md) · [审查和复验](docs/06_testing/release_defects.md) · [八分钟演示](docs/07_delivery/demonstration_guide.md)

## 运行课程版

本机已核验的交付目录是 `delivery/named/LibrarySystem_R5_Candidate/`。请先打开根目录的 **00_演示账户及密码.txt**。三组课程登录资料也在 `请先阅读.txt` 开头和《程序使用说明》首页。请仅向课程评阅人提供，勿投屏、提交到 Git 或写入日志。两份 R5 ZIP 仅供追溯，不含此次更新。运行演示前先把当前目录完整复制到独立位置，保留原件和原始演示库。

1. 准备 Windows x64、SQL Server 2022 Express、ODBC Driver 18 x64。自动恢复限定本机 `.\SQLEXPRESS` 的默认服务身份。日常运行使用有业务库权限的 Windows 账户，不要求开发工具。
2. 制作机已有 `LibrarySystem`，演示写入请先恢复到未使用的新库。在演示副本的 `02_数据库备份` 目录打开 Windows PowerShell，执行下面的命令。首次部署到没有同名库的新电脑，可省略 `-Database` 参数，默认恢复为 `LibrarySystem`。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\restore_course.ps1 -Database LibrarySystem_R5_QA_Demo01
```

3. 在演示副本的 `03_程序/可运行程序/config/server.json` 将 `database.name` 设为刚恢复的数据库名。双击同一程序目录下的 `启动程序.bat`。服务默认只监听 `127.0.0.1:18080`。建议先用管理员 `librarian` 查看图书和读者，再用 `20260001` 体验借还、`20260002` 验证额度上限。
4. 退出登录、关闭客户端，再双击 `停止服务.bat`。见[部署指南](docs/07_delivery/deployment_guide.md)、[数据库恢复与故障处理](docs/07_delivery/database_restore_guide.md)、[答辩问题](docs/07_delivery/defense_questions.md)、[源码阅读](docs/07_delivery/source_learning_guide.md)。

## 本机开发版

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
| 文档与绘图 | Markdown、UTF-8、Mermaid Preview、Draw.io | 工程图和说明。课程报告以 DOCX 与 PDF 交付 |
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
| [docs/07_delivery/](docs/07_delivery/) | 部署、恢复、演示、答辩、源码与完整性清单 |
| [src/client/](src/client/) | LibraryClient 的窗口、网络请求与启动入口 |
| [src/server/](src/server/) | 服务端入口、auth、health、books、readers、loans 和共享 infra |
| [include/library/](include/library/) | 无框架依赖的公共领域类型 |
| [cmake/](cmake/)、[tools/](tools/) | 固定版本依赖、Qt 准备与独立测试库初始化 |
| [database/scripts/](database/scripts/) | SQL Server 2022 建表、预置管理员、测试数据、只读检查与升级演练 |
| [database/backups/](database/backups/) | 预留目录。本轮正式备份位于上述课程包的第二目录，不纳入 Git |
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
| 5. 测试与课程交付 | 验收记录、最终文档、备份恢复验证与提交包 | 30 页正式报告、实备实恢、部署程序与 R5.1 目录已复验。实际 RAR 和课程提交仍待办理 |

## 设计文档索引

1. [需求规格说明书](docs/01_requirements/requirements.md)记录功能、权限、例外、考核分值与待确认事项。评审时先读第 8 节。
2. [功能结构图源码](docs/01_requirements/function_structure.mmd)展示角色、主界面、管理模块共同要求及管理员只读查询入口。在 VS Code 中打开文件并运行 Mermaid Preview 的 **Preview Diagram**。
3. [需求追踪矩阵](docs/01_requirements/traceability_matrix.md)将 31 项需求关联至实现、契约和[80 个正式用例](docs/06_testing/test_cases.md)。
4. [系统架构](docs/02_architecture/system_architecture.md)、[三层职责](docs/02_architecture/p017_layers.md)及[业务模块、权限与用例](docs/02_architecture/p018_modules.md)。
5. [数据库需求分析](docs/03_database/database_requirements.md)、[概念设计](docs/03_database/conceptual_design.md)、[逻辑设计](docs/03_database/logical_design.md)、[物理设计](docs/03_database/physical_design.md)、[数据字典](docs/03_database/data_dictionary.md)及[ER 图源码](docs/03_database/er_diagram.mmd)。
6. [OpenAPI 3.1](docs/04_interfaces/openapi.yaml)、[C++ 模块接口](docs/04_interfaces/module_interfaces.md)及[错误码](docs/04_interfaces/error_codes.md)。

最终设计文档的六项必备内容及排版要求见需求规格第 6 节。见[课程报告生成与复核方法](tools/course_report/README.md)和[逐页检查记录](docs/06_testing/evidence/r5/report/inspection.md)。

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
python -B tests/check_git.py --release
python -B tests/check_release.py
```

当前目录和历史 ZIP 的校验入口分开，见[清单及复验命令](docs/07_delivery/release_manifest.md)。

## 提交前复核

1. 负责人在 `integration/release` 审查[技术验收](docs/06_testing/round5_verification.md)、[独立评分风险](docs/06_testing/course_scoring_review.md)、报告第 1、3 页和[原 80 项用例补证表](docs/06_testing/release_cases.md)。`main` 保留本地 `v1.0.0`，不推送。
2. 本机没有可用 RAR 创建工具。取得工具后，从已核验的 R5.1 目录按单人组规则制作真正的 RAR，重新解压并按新版目录核验。请核实本学期提交时间和渠道，PPT 第 8 页的截止时间未注明年份。未代发邮件或提交。
