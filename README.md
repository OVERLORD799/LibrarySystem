# LibrarySystem · 图书管理系统

**首次评阅请先打开课程包根目录的 `00_教师快速评阅指南.pdf`。** 第 1 页介绍恢复、启动和借还操作，第 2 页按课程评分项列出检查位置。只审查代码时，可直接看[借阅流程与三层代码](#借阅流程与三层代码)。

管理员维护图书类别、书目和馆藏、读者类别及读者资料，并查询全部借阅记录。读者端的“图书借阅管理”下设“图书查询与借阅”“当前借阅”“历史借阅”和“归还与撤销”。核对一次《呐喊》的可借数 **3 → 2 → 3**，即可把两个角色、库存和借阅历史联系起来。

## 课程评阅指南

本机课程包位于 `delivery/named/LibrarySystem_R5_Candidate/`。在解压后的目录中，可按下表直接查找文件。

| 想看什么 | 课程包内的位置 | 建议从这里开始 |
| --- | --- | --- |
| 设计报告 | `01_设计文档/图书管理系统设计及开发.pdf` | 第 5 页看架构，第 19 页看全局 ER 图，第 24–28 页看表结构与事务 |
| 恢复数据库 | `02_数据库备份/数据库恢复说明.pdf` | 第 1 页自动恢复，第 2 页核对环境，第 3–5 页用 SSMS 手动还原至新库并检查 |
| 运行程序 | `03_程序/可运行程序/启动程序.bat` | 恢复后双击启动，无需编译。登录资料见 `00_演示账户及密码.txt`，管理操作见 `03_程序/程序使用说明.pdf` 第 4–6 页 |
| 审查代码 | `03_程序/项目源代码/` | 先读 `src/server/loans/loan_service.cpp`。重新编译见 `源代码构建说明.txt` |

## 用《呐喊》验证借还

推荐 Windows 10/11 x64、SQL Server 2022 Express（本机 `.\SQLEXPRESS`）和 ODBC Driver 18 x64。请完整解压，先将备份恢复到**未使用的新库**。若实例或库名与默认值不同，按《数据库恢复说明》第 6 页修改 `03_程序/可运行程序/config/server.json`。保留已有数据库。

1. 启动后先用管理员 **`librarian`** 查看“图书管理”“读者管理”和“借阅记录查询（只读）”。
2. 点左下角“退出登录”，用读者 **`20260001`** 登录，在“图书查询与借阅”中输入“呐喊”，点击“查询”。初始备份有三册。每次操作后回到查书页重新查询，对照报告第 30 页的实例。

| 操作 | 预期结果 |
| --- | --- |
| 选中《呐喊》，点击“借阅此书”并确认 | “可借 / 馆藏”从 **3 / 3** 变为 **2 / 3**。“当前借阅”出现副本号和应还日期 |
| 在“当前借阅”中选中这条记录，点击“归还图书” | 列表恢复为 **3 / 3**，“历史借阅”保留“已归还”记录 |
| 再借一次，在借出后 10 分钟内点击“撤销误借” | 库存恢复，历史中能分别查到“已归还”和“已撤销”两笔记录 |

3. 退出后用满额读者 **`20260002`** 尝试借阅仍有库存的《呐喊》，确认后应提示已达上限。点“关闭并刷新”，核对库存不变。
4. 退出登录并关闭客户端，双击启动目录的 `停止服务.bat`。

要验证资料维护，可切回管理员，按《程序使用说明》第 4–5 页新建临时类别、书目与读者，核对类别下拉框、修改和删除。先删从未借阅的临时读者和零副本书目，再删类别。第 6 页解释借阅记录的逻辑撤销与历史保护。

## 借阅流程与三层代码

[Qt 客户端](src/client/main.cpp)和 [C++ 服务端](src/server/main.cpp)分进程运行。客户端通过本机 HTTP 发送 JSON，只有服务端连接 SQL Server。按请求顺序打开以下文件即可对应报告第 5 页的架构图。

| 位置 | 打开文件，搜索函数名 | 重点看什么 |
| --- | --- | --- |
| 客户端 | [loan_api.cpp](src/client/loans/loan_api.cpp) · `LoanApi::submit` | 借书只提交书目号 `bookId`。具体借出哪一册由服务端决定 |
| 接口层 | [loan_handler.cpp](src/server/loans/loan_handler.cpp) · `registerRoutes` | `POST /api/loans` 要求读者身份，从已登录会话取得当前用户 |
| 业务层 | [loan_service.cpp](src/server/loans/loan_service.cpp) · `borrowBook`、`writeLoan` | 检查资格和额度，确定借期及应还时间，统一提交或回滚 |
| 数据层 | [sql_loan_store.cpp](src/server/loans/sql_loan_store.cpp) · `claimOneCopy`、`insertLoan` | 在同一事务中占用一册可借副本，再把实际 `CopyID` 写入借阅记录 |

**如何对照源码和数据库？**

- **程序入口与配置**　[服务端入口](src/server/main.cpp)的 `wmain` 调用 `run`，读取配置、组装三层对象并注册路由。[loadConfig](src/server/infra/config.cpp)读取数据库设置，[ODBC 连接](src/server/infra/odbc.cpp)使用这些设置。请编辑运行目录下的 `03_程序/可运行程序/config/server.json`。
- **标识符与类型**　[借阅类型](src/server/loans/contracts.hpp)中，`bool isActive` 表示可否新增借阅，`maxBorrowCount` 表示数量上限，`copyId` 标识实际借出的副本，`dueAt` 表示应还时间。[公共类型](include/library/domain.hpp)将 `Id` 定义为 32 位整数、`Instant` 定义为毫秒精度的时间点。
- **表结构**　对照报告第 24–26 页时，请合看 [01_schema.sql](database/scripts/01_schema.sql) 和 [06_course.sql](database/scripts/06_course.sql)。后者为 `Accounts` 补充了 `AccountVersion`（`rowversion`）。完整库共 7 张表、38 个字段。**这两份脚本只供阅读，从备份还原后无需执行。**

**为什么最后一册不会借给两个人？** `claimOneCopy` 用更新锁选取可借副本并将其标记为已借出。[建表脚本](database/scripts/01_schema.sql)中的 `UX_Loans_ActiveCopy` 还限制每册只能有一条在借记录。可在恢复库执行下列只读查询，对照界面中的两个数字。

```sql
SELECT b.Title, i.AvailableCopies, i.TotalCopies
FROM dbo.Books AS b
JOIN dbo.BookInventory AS i ON i.BookID = b.BookID
WHERE b.Title = N'呐喊';
```

其他代码入口　[角色菜单](src/client/workspace_window.cpp) · [图书及类别管理](src/server/books/book_service.cpp) · [读者及类别管理](src/server/readers/reader_service.cpp) · [读者与账户同时创建](src/server/readers/sql_reader_store.cpp)

<!-- 课程包导读结束 -->

---

## 工程文档与维护入口

山东大学《数据库应用技术》课程大作业。项目范围以[课程考核说明](数据库应用技术大作业考核说明%281%29.pptx)为准。仓库内可直接查看[系统架构](docs/02_architecture/system_architecture.md)、[数据字典](docs/03_database/data_dictionary.md)、[接口清单](docs/04_interfaces/openapi.yaml)和[源码阅读指南](docs/07_delivery/source_learning_guide.md)。

**R5.2 · 课程候选目录**　[教师评阅验收](docs/06_testing/round5_2_verification.md) · [独立评阅记录](docs/06_testing/teacher_review.md) · [演示账户与十五项验收](docs/06_testing/round5_1_verification.md) · [R5 交付报告与四十项验收](docs/06_testing/round5_verification.md) · [交付清单](docs/07_delivery/release_manifest.md) · [协作看板](docs/05_workflows/release_swarm_board.md) · [审查和复验](docs/06_testing/release_defects.md) · [八分钟演示](docs/07_delivery/demonstration_guide.md)

### 在开发机运行课程版

请先打开课程包根目录的 **00_教师快速评阅指南.pdf**。登录资料见同目录的 **00_演示账户及密码.txt**，也在 `请先阅读.txt` 开头和《程序使用说明》首页。请仅向课程评阅人提供，勿投屏、提交到 Git 或写入日志。两份 R5 ZIP 仅供追溯，不含此次更新。运行演示前先把当前目录完整复制到独立位置，保留原件和原始演示库。

1. 准备 Windows x64、SQL Server 2022 Express、ODBC Driver 18 x64。自动恢复限定本机 `.\SQLEXPRESS` 的默认服务身份。日常运行使用有业务库权限的 Windows 账户，不要求开发工具。
2. 制作机已有 `LibrarySystem`，演示写入请先恢复到未使用的新库。在演示副本的 `02_数据库备份` 目录打开允许运行本地脚本的 PowerShell，执行下面的命令。策略受限时改用课程包《数据库恢复说明》第 3–5 页的 SSMS 路径。首次部署到没有同名库的新电脑，可省略 `-Database` 参数，默认恢复为 `LibrarySystem`。

```powershell
.\restore_course.ps1 -Database LibrarySystem_R5_QA_Demo01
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
| 5. 测试与课程交付 | 验收记录、最终文档、备份恢复验证与提交包 | 30 页正式报告、实备实恢、部署程序与 R5.2 教师评阅目录。实际 RAR 和课程提交仍待办理 |

## 设计文档索引

1. [需求规格说明书](docs/01_requirements/requirements.md)记录功能、权限、例外、考核分值与待确认事项。评审边界见第 8 节。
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

1. 负责人在 `integration/release` 审查[教师评阅验收](docs/06_testing/round5_2_verification.md)、[技术验收](docs/06_testing/round5_verification.md)、[独立评分风险](docs/06_testing/course_scoring_review.md)、报告第 1、3 页和[原 80 项用例补证表](docs/06_testing/release_cases.md)。`main` 保留本地 `v1.0.0`，不推送。
2. 本机已安装 WinRAR 7.30 x64。待负责人另行授权后，从核验过的 R5.2 未压缩目录按单人组规则制作 RAR，重新解压并按新版目录核验。请核实本学期提交时间和渠道，PPT 第 8 页的截止时间未注明年份。未代发邮件或提交。
