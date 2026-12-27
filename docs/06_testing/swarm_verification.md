# LibrarySystem · 业务集成交付与验收

**R2-C 至 R4 · 2026-12-27 · Windows 本机实测**　[逐项用例](test_cases.md) · [追踪矩阵](../01_requirements/traceability_matrix.md) · [独立审查](swarm_defects.md) · [协作看板](../05_workflows/swarm_board.md) · [证据目录](evidence/swarm/)

## 20.1 最终结论

**本轮通过，可以在本机启动。** 5 项管理功能均有可操作界面，36 个 HTTP 操作均经真实服务取得成功响应。AC-01 至 AC-50 通过 50 项，独立 E2E-A 至 H 通过 8 项。Debug、Release 及全新目录 Release 分别通过 14/14 项 CTest。独立复审的 9 项 P2、3 项 P3 均已修复并复验，未发现未解决的 P0、P1。

| 判断项 | 结果与范围 |
| --- | --- |
| 实际版本 | CMake 与 OpenAPI 均为 0.4.0。程序代码至 `a1426e3`，编辑框回归至 `a37ad8f`。本机运行 Release 客户端、独立服务端及 SQL Server Express，真实窗口、HTTP 和 SQL 三处相互核对。 |
| 80 项原用例 | **75 PASS、1 PARTIAL、4 NOT RUN，0 FAIL、0 BLOCKED**。IT-03 缺未激活 Integration 的初始并发前提。DB-06 历史写迁移未重演。UI-08 未人工切换六组物理显示设置。E2E-03、04 的排版、正式备份恢复和提交包按授权留到后续阶段。 |
| 是否合入 main | 建议负责人独立审阅通过后再合入。本轮停留在 `integration/business`，保留功能分支与工作树，未合入 main、未配置远程或推送。 |
| 是否能进入课程交付 | 业务程序已可作为下一阶段的候选版本。独立审查确认后可另行授权开始课程交付。当前尚不能作为完整课程提交包，未生成正式备份、课程报告或提交材料。 |

验收表按本轮 50 个目标计，原用例另含历史实验、人工验证和后续材料，两组分母不同。报告中的时间线采用 UTC，本机为 UTC+8。业务时刻以数据库 UTC 为准，界面使用本地时间。所有日志、截图均来自本机，测试身份和书目为样例。

## 20.2 快速启动

在 `C:\Users\39905\Desktop\projects\library_system` 下使用当前 Windows 账户和 PowerShell 7。已有 Release 与本地私有凭据，无需重建数据库。若普通终端找不到 `pwsh`，从 Windows PowerShell 进入本机已有的 PowerShell 7。

```powershell
Set-Location -LiteralPath 'C:\Users\39905\Desktop\projects\library_system'
& "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\native\powershell\pwsh.exe" -NoProfile
```

### 启动、登录与退出

```powershell
./tools/start_local.ps1
./tools/dev_accounts.ps1 -CopyFor demo.admin
```

第一条会检查端口、启动或复用该脚本的本机服务，确认健康状态后打开登录窗口。默认 [server.example.json](../../config/server.example.json) 指向 `.\SQLEXPRESS` 的 `LibrarySystem_Dev`，仅监听 `127.0.0.1:18080`。在账号框输入 `demo.admin`，把第二条命令复制的密码粘贴到密码框。使用后清空剪贴板及其历史，避免同步或分享。

| 体验路径 | 做法 |
| --- | --- |
| 维护图书和读者 | 以管理员进入，先添加类别，再新增书目和副本、读者和账户。选中书目可进入馆藏副本。CSV 标题为 `BookID,Quantity,ShelfLocation`，先预览，再确认。 |
| 读者借还 | 点击“退出登录”，等待确认。运行 `./tools/dev_accounts.ps1 -CopyFor '读者乙'`，以 `读者乙` 登录，选“图书查询与借阅”，在“当前借阅”归还或撤销，在“历史借阅”查结果。操作实际保存到 Dev。 |
| 查看逾期样例 | `./tools/dev_accounts.ps1 -CopyFor '0001'`，账号保留前导零。核验时已有 5/5 在借，可查看当前借阅和逾期。不要为体验新借而清理样例。 |
| 正常退出 | 先确认退出登录，关闭客户端，再在同一项目目录运行 `./tools/start_local.ps1 -StopServer`。该脚本检查进程号、二进制路径及启动时间。关窗也会异步尝试注销，失联时仍按两小时固定期限失效。 |

如需单独启动两个进程，用下列命令代替上面的一键启动。输出目录为 `build/msvc-x64/bin/Release/` 和 `build/msvc-x64/bin/Debug/`，运行时 DLL 和平台插件位于相应目录。启动服务后按需打开一个客户端。

```powershell
./tools/start_local.ps1 -ServerOnly
& ./build/msvc-x64/bin/Release/LibraryClient.exe --port 18080
```

### 快速复测

先关闭手工启动的应用。前两项为已构建产物的回归，最后一项在 BusinessE2E 追加业务测试数据。普通终端未配置 CMake 时，先为当前终端设置路径。完整命令及建库保护见[环境与验证](../05_workflows/development_environment.md)。

```powershell
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
$env:Path = "$vs\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;" + $env:Path
ctest --preset release --output-on-failure
./tests/run_integration.ps1 -Suite dev
./tests/run_business.ps1 -Module BusinessE2E -Suite http
```

开发库、认证库和业务库各有受保护的凭据。仅在本机用 [DPAPI 帮助脚本](../../tools/local_credentials.ps1) 与专用测试入口读取，测试子进程经私有标准输入接收。禁止把密码、摘要或令牌写到参数、普通日志和版本库。无需给读者单独设置账号角色。

## 20.3 实际智能体协作

主智能体之外实际启动 **5 个独立子智能体**，同时运行的子任务最多 3 个。图书、读者和借阅先并行。前两位完成首轮后释放名额，启动未参与开发的 QA 和审查人。分支使用独立工作树、构建目录、专库和动态回环端口。桌面窗口操作由主智能体串行调度，读者另开离屏进程。没有以角色数推算加速比。

| Agent | 任务及活动时间 | 实际完成 | 主要提交 | 测试 | 发现和处理 |
| --- | --- | --- | --- | --- | --- |
| 0 · Lead | 10:17 起，基础设施、分支、装配及验收 | FIX-01 至 05、导航、公共样式、四专库、Qt 驱动、证据和集成 | `8ad6ef5`、`748cc4b`、`f4c5c29`、`60dab44`、`503823a`、`cbe7b4b`、`51d4ad5` 至 `a37ad8f` 等 | 双配置、全新目录、SQL、36 操作、正式桌面、窗口与历史回归 | 修正 Windows SQL 输入编码、关窗和异步切换、取消后重开、紧凑布局与测试观测 |
| 1 · books | 10:18 预检，10:29–10:44 首轮，10:54–10:58 复修 | FR-002/003，16 操作、图书与副本界面、CSV | `6cf5edd`、`83c8881`、`e737799`、`5a4cc2e`、`ccfd66d` | 实库 10 组 181 请求，CSV、回复与事务回归 | 复验初始与第二行故障、回包身份和弹窗尺寸 |
| 2 · readers | 10:18 预检，10:29–10:45 实现，后续复核至约 11:02 | FR-004/005，10 操作、同步开户与会话、离屏窗口，补核需求和原用例 | `5ab3c9a`、`6b0accb`，文档交主树汇总 | 实库 12 组 171 请求，2 组离屏 | 同号并发、双表故障、历史保护。主树补修取消后立即重试和小窗宽度 |
| 3 · loans | 10:18 预检，10:29–10:44 首轮，10:53 修复，后续核对数据设计 | FR-006，7 操作、借还与撤销、查询、并发及规则快照 | `a42c234`、`df64226`、`8b2aa0f` | 实库 16 组 140 请求，4 组服务端竞争 | 消歧同名筛选、核对恢复后的样例与超时归还 |
| 4 · qa | 10:44 启动，10:51 首批，10:58 中继，后续复核至 11:27 | 依据课程原文和业务规则独立编写 A–H、回环中继，检查 25 张业务原图及 80 用例 | `14c0121`、`c6ac825` | 8 组 143 请求、锁等待、跨身份迟到响应，核对 1067 条操作记录 | 保留计时服务环境保护，改在认证专库测会话到期。指出编辑框计数范围，主树补测 |
| 5 · review | 10:44 起分批审查，11:29 增量复核 | 阅读真实 diff、SQL、CMake、契约、界面、测试和原始执行记录 | [审查记录](swarm_defects.md)由主树统一提交，未改业务实现 | 12 项逐一复查，核验程序至 `a1426e3` 和测试至 `a37ad8f` | 9 P2、3 P3 全部闭环。复审依据代码与运行证据，未另行执行写库测试 |

10:29 在 `8ad6ef5` 派生四树，后续共享 Unicode 修正。测试分支快进至三后端集成点 `c6a425b` 后独立测试。十次业务合并均未发生文本冲突。业务权限、主 CMake、公共网络适配、OpenAPI 和基线统一由主树管理。各次复测有[构建、CTest、认证、契约及专库摘录](evidence/swarm/merges.txt)，任务变化详见[时间线](../05_workflows/swarm_board.md)。

| 集成顺序 | 合并提交 | Release CTest | 业务或补测 | 同轮认证 HTTP |
| --- | --- | --- | --- | --- |
| 图书、读者、借阅后端 | `8464320`、`7325681`、`c6a425b` | 7/7、8/8、12/12 | 分别 181、171、138 请求 | 每轮 152 |
| 借阅、图书、读者 Qt 端 | `7bf6501`、`41ad10f`、`96d7570` | 12/12、13/13、13/13 | 分别 138、181、171 请求，另做窗口验证 | 每轮 152 |
| QA、借阅复修、图书复修、回环中继 | `4a90089`、`a975a58`、`9078226`、`92c72f5` | 13/13、13/13、14/14、14/14 | 143、140、181 请求，中继随后在完整 Qt 链验证 | 每轮 160 |

## 20.4 功能完成矩阵

| 模块 | GUI | Handler | Service | Store | 数据库 | 单元测试 | 端到端 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 认证、健康与会话 | 登录、两首页、注销、关窗 | Auth、Health | Auth、Health | SqlAuth、OdbcHealth、SessionRegistry | Accounts、连接探测 | auth_password、sessions、service、health_service | [角色与异常 H](evidence/swarm/auth.txt) |
| FR-002 图书类别 | 管理与选书筛选 | Book | Book | SqlBook | BookCategories | books_service、books_replies | [A、F](evidence/swarm/books.txt) |
| FR-003 图书及副本 | 书目、单册、数量、CSV | Book | Book | SqlBook | Books、BookCopies、BookInventory | books_service、books_csv、books_replies | [A、F、G](evidence/swarm/windows.txt) |
| FR-004 读者类别 | 规则维护、下拉刷新 | Reader | Reader | SqlReader | ReaderCategories | readers_service | [A、C、D](evidence/swarm/editors.txt) |
| FR-005 读者 | 资料、资格、开户、改号、删除 | Reader | Reader | SqlReader、AuthService 协作 | Readers、Accounts | readers_service、auth_service | [A、E、F、H](evidence/swarm/readers.txt) |
| FR-006 借阅 | 选书、当前、归还与撤销、历史、管理员只读 | Loan | Loan | SqlLoan、SqlLoanTransaction | Loans、BookCopies 与实时关联 | loans_permissions、borrow、closing、recovery | [A–F、H](evidence/swarm/loans.txt) |

表中缩写对应下一节的类名，精确 CTest 名称见[运行记录](evidence/swarm/ctest.txt)。**五项管理功能均已实现并通过本机验收。** 权限来自已认证会话，读者管理写入只对管理员开放，借还撤销只对借阅人开放。状态变更不物理删除借阅，过去的读者类别、期限及应还日期保留，显示的姓名与书目信息随当前资料变化。

## 20.5 全部 API 实现与运行矩阵

[OpenAPI 3.1](../04_interfaces/openapi.yaml) 共 19 个路径、36 个操作、37 个模型。与 R2-B 的方法、路径和权限集合一致。原先 33 个设计操作现已接入，注销取消数据库复核。每一行都满足 **已实现、已调用、已通过** 三个条件。每个 Handler 的 `registerRoutes` 在[服务端入口](../../src/server/main.cpp)装配。33 项业务操作先通过[认证模块](../../src/server/auth/auth_service.cpp)复核身份。登录不要求已有会话，注销直接撤销有效内存会话。健康检查带令牌时先复核该令牌。

**实测 S / E** 分别统计[独立 A–H](evidence/swarm/e2e.txt)的 2xx 次数和[边界套件](evidence/swarm/boundaries.txt)的 4xx/5xx 次数，合计 93 和 409。E 代表按预期拒绝的请求。数字链接指向该模块的验证记录，逐请求结果可按 operationId 在 [operations.json](evidence/swarm/operations.json) 的 `e2e`、`boundaries` 核算，未将同一请求重复计入两套。健康检查对应 `getHealth`，其余方法与 operationId 同名。借阅事务列简写关键步骤，具体锁顺序在第 20.12 节。

| 方法 | 路径 | 权限 | Handler | Service | 存储或事务 | 实测 S / E | 验收 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/health` | 公开 | [HealthHandler](../../src/server/health/health_handler.cpp) | [HealthService::check](../../src/server/health/health_service.cpp) | [OdbcHealthStore::ping](../../src/server/infra/odbc_health_store.cpp) | [2 / 7](evidence/swarm/smoke.txt) | PASS |
| POST | `/api/auth/login` | 公开 | [AuthHandler](../../src/server/auth/auth_handler.cpp) | [AuthService::login](../../src/server/auth/auth_service.cpp) | [SqlAuthStore::findByLogin → findById](../../src/server/auth/sql_auth_store.cpp) | [10 / 7](evidence/swarm/auth.txt) | PASS |
| POST | `/api/auth/logout` | 有效会话 | [AuthHandler](../../src/server/auth/auth_handler.cpp) | [AuthService::logout](../../src/server/auth/auth_service.cpp) | [SessionRegistry::revokeActive](../../src/server/auth/session_registry.cpp) | [4 / 7](evidence/swarm/auth.txt) | PASS |
| GET | `/api/book-categories` | 两角色 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::listBookCategories](../../src/server/books/book_service.cpp) | [SqlBookStore::categories](../../src/server/books/sql_book_store.cpp) | [1 / 17](evidence/swarm/books.txt) | PASS |
| POST | `/api/book-categories` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::createBookCategory](../../src/server/books/book_service.cpp) | [SqlBookStore::insertCategory](../../src/server/books/sql_book_store.cpp) | [2 / 11](evidence/swarm/books.txt) | PASS |
| GET | `/api/book-categories/{bookCategoryId}` | 两角色 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::getBookCategory](../../src/server/books/book_service.cpp) | [SqlBookStore::category](../../src/server/books/sql_book_store.cpp) | [1 / 11](evidence/swarm/books.txt) | PASS |
| PUT | `/api/book-categories/{bookCategoryId}` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::updateBookCategory](../../src/server/books/book_service.cpp) | [SqlBookStore::renameCategory](../../src/server/books/sql_book_store.cpp) | [1 / 11](evidence/swarm/books.txt) | PASS |
| DELETE | `/api/book-categories/{bookCategoryId}` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::deleteBookCategory](../../src/server/books/book_service.cpp) | [SqlBookStore::deleteCategory](../../src/server/books/sql_book_store.cpp) | [1 / 11](evidence/swarm/books.txt) | PASS |
| GET | `/api/books` | 两角色 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::listBooks](../../src/server/books/book_service.cpp) | [SqlBookStore::books](../../src/server/books/sql_book_store.cpp) | [2 / 17](evidence/swarm/books.txt) | PASS |
| POST | `/api/books` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::createBook](../../src/server/books/book_service.cpp) | [SqlBookStore::insertBookWithCopies](../../src/server/books/sql_book_store.cpp) | [5 / 11](evidence/swarm/books.txt) | PASS |
| GET | `/api/books/{bookId}` | 两角色 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::getBook](../../src/server/books/book_service.cpp) | [SqlBookStore::book](../../src/server/books/sql_book_store.cpp) | [1 / 11](evidence/swarm/books.txt) | PASS |
| PUT | `/api/books/{bookId}` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::updateBook](../../src/server/books/book_service.cpp) | [SqlBookStore::updateBook](../../src/server/books/sql_book_store.cpp) | [1 / 11](evidence/swarm/books.txt) | PASS |
| DELETE | `/api/books/{bookId}` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::deleteBook](../../src/server/books/book_service.cpp) | [SqlBookStore::deleteBook](../../src/server/books/sql_book_store.cpp) | [2 / 11](evidence/swarm/books.txt) | PASS |
| GET | `/api/books/{bookId}/copies` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::listCopies](../../src/server/books/book_service.cpp) | [SqlBookStore::copies](../../src/server/books/sql_book_store.cpp) | [1 / 11](evidence/swarm/books.txt) | PASS |
| POST | `/api/books/{bookId}/copies` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::addCopies](../../src/server/books/book_service.cpp) | [SqlBookStore::processBatch](../../src/server/books/sql_book_store.cpp) | [1 / 11](evidence/swarm/books.txt) | PASS |
| GET | `/api/copies/{copyId}` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::getCopy](../../src/server/books/book_service.cpp) | [SqlBookStore::copy](../../src/server/books/sql_book_store.cpp) | [1 / 11](evidence/swarm/books.txt) | PASS |
| PUT | `/api/copies/{copyId}` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::updateCopy](../../src/server/books/book_service.cpp) | [SqlBookStore::moveCopy](../../src/server/books/sql_book_store.cpp) | [1 / 11](evidence/swarm/books.txt) | PASS |
| DELETE | `/api/copies/{copyId}` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::deleteCopy](../../src/server/books/book_service.cpp) | [SqlBookStore::deleteUnusedCopy](../../src/server/books/sql_book_store.cpp) | [1 / 11](evidence/swarm/books.txt) | PASS |
| GET | `/api/reader-categories` | 管理员 | [ReaderHandler](../../src/server/readers/reader_handler.cpp) | [ReaderService::listReaderCategories](../../src/server/readers/reader_service.cpp) | [SqlReaderStore::categories](../../src/server/readers/sql_reader_store.cpp) | [1 / 18](evidence/swarm/readers.txt) | PASS |
| POST | `/api/reader-categories` | 管理员 | [ReaderHandler](../../src/server/readers/reader_handler.cpp) | [ReaderService::createReaderCategory](../../src/server/readers/reader_service.cpp) | [SqlReaderStore::insertCategory](../../src/server/readers/sql_reader_store.cpp) | [3 / 11](evidence/swarm/readers.txt) | PASS |
| GET | `/api/reader-categories/{readerCategoryId}` | 管理员 | [ReaderHandler](../../src/server/readers/reader_handler.cpp) | [ReaderService::getReaderCategory](../../src/server/readers/reader_service.cpp) | [SqlReaderStore::category](../../src/server/readers/sql_reader_store.cpp) | [1 / 12](evidence/swarm/readers.txt) | PASS |
| PUT | `/api/reader-categories/{readerCategoryId}` | 管理员 | [ReaderHandler](../../src/server/readers/reader_handler.cpp) | [ReaderService::updateReaderCategory](../../src/server/readers/reader_service.cpp) | [SqlReaderStore::updateCategory](../../src/server/readers/sql_reader_store.cpp) | [2 / 11](evidence/swarm/readers.txt) | PASS |
| DELETE | `/api/reader-categories/{readerCategoryId}` | 管理员 | [ReaderHandler](../../src/server/readers/reader_handler.cpp) | [ReaderService::deleteReaderCategory](../../src/server/readers/reader_service.cpp) | [SqlReaderStore::deleteCategory](../../src/server/readers/sql_reader_store.cpp) | [1 / 11](evidence/swarm/readers.txt) | PASS |
| GET | `/api/readers` | 管理员 | [ReaderHandler](../../src/server/readers/reader_handler.cpp) | [ReaderService::listReaders](../../src/server/readers/reader_service.cpp) | [SqlReaderStore::readers](../../src/server/readers/sql_reader_store.cpp) | [1 / 18](evidence/swarm/readers.txt) | PASS |
| POST | `/api/readers` | 管理员 | [ReaderHandler](../../src/server/readers/reader_handler.cpp) | [ReaderService::createReader](../../src/server/readers/reader_service.cpp) | [SqlReaderStore::checkCreation → insertReaderWithAccount](../../src/server/readers/sql_reader_store.cpp) | [2 / 11](evidence/swarm/readers.txt) | PASS |
| GET | `/api/readers/{readerId}` | 管理员 | [ReaderHandler](../../src/server/readers/reader_handler.cpp) | [ReaderService::getReader](../../src/server/readers/reader_service.cpp) | [SqlReaderStore::reader](../../src/server/readers/sql_reader_store.cpp) | [2 / 12](evidence/swarm/readers.txt) | PASS |
| PUT | `/api/readers/{readerId}` | 管理员 | [ReaderHandler](../../src/server/readers/reader_handler.cpp) | [ReaderService::updateReader](../../src/server/readers/reader_service.cpp) | [SqlReaderStore::updateReader](../../src/server/readers/sql_reader_store.cpp) | [4 / 11](evidence/swarm/readers.txt) | PASS |
| DELETE | `/api/readers/{readerId}` | 管理员 | [ReaderHandler](../../src/server/readers/reader_handler.cpp) | [ReaderService::deleteReader](../../src/server/readers/reader_service.cpp) | [SqlReaderStore::deleteReaderWithAccount](../../src/server/readers/sql_reader_store.cpp) | [1 / 11](evidence/swarm/readers.txt) | PASS |
| GET | `/api/loans` | 读者本人 | [LoanHandler](../../src/server/loans/loan_handler.cpp) | [LoanService::listMyLoans](../../src/server/loans/loan_service.cpp) | [SqlLoanStore::listForReader](../../src/server/loans/sql_loan_store.cpp) | [7 / 10](evidence/swarm/loans.txt) | PASS |
| POST | `/api/loans` | 读者本人 | [LoanHandler](../../src/server/loans/loan_handler.cpp) | [LoanService::borrowBook](../../src/server/loans/loan_service.cpp) | [SqlLoanStore::begin → claimOneCopy → insertLoan](../../src/server/loans/sql_loan_store.cpp) | [10 / 11](evidence/swarm/loans.txt) | PASS |
| GET | `/api/loans/{loanId}` | 读者本人 | [LoanHandler](../../src/server/loans/loan_handler.cpp) | [LoanService::getMyLoan](../../src/server/loans/loan_service.cpp) | [SqlLoanStore::findForReader](../../src/server/loans/sql_loan_store.cpp) | [3 / 11](evidence/swarm/loans.txt) | PASS |
| DELETE | `/api/loans/{loanId}` | 读者本人 | [LoanHandler](../../src/server/loans/loan_handler.cpp) | [LoanService::cancelLoan](../../src/server/loans/loan_service.cpp) | [SqlLoanStore::begin → closeIfBorrowed → releaseIfOccupied](../../src/server/loans/sql_loan_store.cpp) | [2 / 11](evidence/swarm/loans.txt) | PASS |
| POST | `/api/loans/{loanId}/return` | 读者本人 | [LoanHandler](../../src/server/loans/loan_handler.cpp) | [LoanService::returnLoan](../../src/server/loans/loan_service.cpp) | [SqlLoanStore::begin → closeIfBorrowed → releaseIfOccupied](../../src/server/loans/sql_loan_store.cpp) | [8 / 11](evidence/swarm/loans.txt) | PASS |
| GET | `/api/admin/loans` | 管理员只读 | [LoanHandler](../../src/server/loans/loan_handler.cpp) | [LoanService::listAllLoans](../../src/server/loans/loan_service.cpp) | [SqlLoanStore::listForAdmin](../../src/server/loans/sql_loan_store.cpp) | [1 / 10](evidence/swarm/loans.txt) | PASS |
| GET | `/api/admin/loans/{loanId}` | 管理员只读 | [LoanHandler](../../src/server/loans/loan_handler.cpp) | [LoanService::getAnyLoan](../../src/server/loans/loan_service.cpp) | [SqlLoanStore::findForAdmin](../../src/server/loans/sql_loan_store.cpp) | [1 / 11](evidence/swarm/loans.txt) | PASS |
| POST | `/api/copies/batch` | 管理员 | [BookHandler](../../src/server/books/book_handler.cpp) | [BookService::batchCopies](../../src/server/books/book_service.cpp) | [SqlBookStore::processBatch](../../src/server/books/sql_book_store.cpp) | [5 / 10](evidence/swarm/books.txt) | PASS |


### 公共修复的行为与边界

- **FIX-01**　[Bearer 解析](../../src/server/infra/http.cpp)和[内存会话](../../src/server/auth/session_registry.cpp)按当前时刻检查、撤销。三次并发注销仅一次成功，解锁后旧会话仍无效。其他业务请求仍需查账户，写事务另核对身份版本。
- **FIX-02**　[ODBC 层](../../src/server/infra/odbc.cpp)只记录操作类别、SQLSTATE 和原生错误号。2601/2627 按调用语境映射冲突，547 结合引用或缺失目标处理，找不到目标还检查行数。1205、超时、连接中断内部分开识别，对外遵循[错误契约](../04_interfaces/error_codes.md)返回 503。未知内部错误为 500。提交结果不明返回 `COMMIT_UNKNOWN`，提醒先查状态，禁止自动重放写入。
- **FIX-03**　[客户端控制器](../../src/client/client_controller.cpp)关窗时清本地身份，异步注销并设 1500 毫秒兜底。正常、延迟、离线三种关窗耗时 8、1500、1500 毫秒，后二者事件循环在等待中仍跳动 23、24 次。[关窗和到期记录](evidence/swarm/auth.txt)单列自动测试。强制结束或断网仍可能需要等服务端绝对到期。
- **FIX-04**　[公共网络](../../src/client/business_api.cpp)集中编码、分页、错误解析、身份代次和对象生命周期检查。[公共路由](../../src/server/infra/business_http.cpp)负责认证、角色、字段和媒体类型，角色与所有权在 Service 再验。普通请求 16384 字节，只有 POST 到 `/api/copies/batch` 可达 655360 字节。定长及分块均测到等值和超 1 字节。为在读取正文时限制分块请求，[构建配置](../../cmake/server_dependencies.cmake)从核准的 cpp-httplib 0.72.0 生成私有编译头，校验替换位置，未改依赖缓存。升级时需重验该位置及全路由容量矩阵。
- **FIX-05**　[内部契约](../04_interfaces/module_interfaces.md)与[传输约定](../04_interfaces/api_conventions.md)固定正 int32 主键、字符串读者编号、`categoryName`、两种类别 ID、默认第 1 页 20 行、毫秒 UTC 及状态转换。[模块边界](../02_architecture/p018_modules.md)及 [CMake](../../CMakeLists.txt)按职责接入，普通构建不带 Qt Test 驱动。

## 20.6 GUI 真实运行截图

下列 **28 张 PNG** 均为本机 Windows 平台 Qt 应用运行时的控件抓图，未重新绘制或裁改。分辨率 2560×1440，Windows 缩放 125%，字体 Microsoft YaHei UI。主业务组 25 张来自 `gui_f6d29f6b71/business`，另附同一轮的分页异常及 `f7922de876/flow` 的两张多行样例。点击标题可查看原尺寸。归档时逐文件比较原始字节。[截图与原始目录对照](evidence/swarm/screenshots.txt) · [窗口步骤及 SQL](evidence/swarm/windows.txt) · [七个类别框复测](evidence/swarm/editors.txt)

### 图书、库存与批量操作

| 窗口实测 | 窗口实测 |
| --- | --- |
| 01 · [登录窗口](evidence/swarm/gui/login.png)<br>![登录窗口](evidence/swarm/gui/login.png) | 02 · [管理员首页](evidence/swarm/gui/admin.png)<br>![管理员首页](evidence/swarm/gui/admin.png) |
| 03 · [图书类别管理](evidence/swarm/gui/book_categories.png)<br>![图书类别管理](evidence/swarm/gui/book_categories.png) | 04 · [图书管理与库存列](evidence/swarm/gui/seed_books.png)<br>![图书管理与库存列](evidence/swarm/gui/seed_books.png) |
| 05 · [图书编辑](evidence/swarm/gui/edit_book.png)<br>![图书编辑](evidence/swarm/gui/edit_book.png) | 06 · [馆藏副本与状态](evidence/swarm/gui/copies.png)<br>![馆藏副本与状态](evidence/swarm/gui/copies.png) |
| 07 · [数量录入预览](evidence/swarm/gui/quantity_preview.png)<br>![数量录入预览](evidence/swarm/gui/quantity_preview.png) | 08 · [CSV 跨书目预览](evidence/swarm/gui/csv_preview.png)<br>![CSV 跨书目预览](evidence/swarm/gui/csv_preview.png) |
| 09 · [600＋400 册预览](evidence/swarm/gui/csv_thousand.png)<br>![600＋400 册预览](evidence/swarm/gui/csv_thousand.png) | 10 · [CSV 原始行错误](evidence/swarm/gui/csv_error.png)<br>![CSV 原始行错误](evidence/swarm/gui/csv_error.png) |
| 11 · [图书筛选无结果](evidence/swarm/gui/empty_books.png)<br>![图书筛选无结果](evidence/swarm/gui/empty_books.png) | 12 · [导入后的馆藏数量](evidence/swarm/gui/books.png)<br>![导入后的馆藏数量](evidence/swarm/gui/books.png) |

### 读者和借阅

| 窗口实测 | 窗口实测 |
| --- | --- |
| 13 · [读者类别和规则](evidence/swarm/gui/reader_categories.png)<br>![读者类别和规则](evidence/swarm/gui/reader_categories.png) | 14 · [读者管理](evidence/swarm/gui/readers.png)<br>![读者管理](evidence/swarm/gui/readers.png) |
| 15 · [读者开户前的空密码框](evidence/swarm/gui/new_reader.png)<br>![读者开户前的空密码框](evidence/swarm/gui/new_reader.png) | 16 · [改号后停借](evidence/swarm/gui/reader_inactive.png)<br>![改号后停借](evidence/swarm/gui/reader_inactive.png) |
| 17 · [读者首页](evidence/swarm/gui/reader.png)<br>![读者首页](evidence/swarm/gui/reader.png) | 18 · [选书、筛选与可借库存](evidence/swarm/gui/catalog.png)<br>![选书、筛选与可借库存](evidence/swarm/gui/catalog.png) |
| 19 · [借阅确认](evidence/swarm/gui/borrow.png)<br>![借阅确认](evidence/swarm/gui/borrow.png) | 20 · [当前借阅及应还日](evidence/swarm/gui/current.png)<br>![当前借阅及应还日](evidence/swarm/gui/current.png) |
| 21 · [归还确认](evidence/swarm/gui/return.png)<br>![归还确认](evidence/swarm/gui/return.png) | 22 · [限时撤销确认](evidence/swarm/gui/cancel.png)<br>![限时撤销确认](evidence/swarm/gui/cancel.png) |
| 23 · [含撤销的历史记录](evidence/swarm/gui/history.png)<br>![含撤销的历史记录](evidence/swarm/gui/history.png) | 24 · [借阅明细与借期快照](evidence/swarm/gui/loan_details.png)<br>![借阅明细与借期快照](evidence/swarm/gui/loan_details.png) |

### 管理员查询与错误处理

| 窗口实测 | 窗口实测 |
| --- | --- |
| 25 · [管理员只读查询](evidence/swarm/gui/admin_loans.png)<br>![管理员只读查询](evidence/swarm/gui/admin_loans.png) | 26 · [五笔在借与动态逾期](evidence/swarm/gui/seed_overdue.png)<br>![五笔在借与动态逾期](evidence/swarm/gui/seed_overdue.png) |
| 27 · [类别重名反馈](evidence/swarm/gui/duplicate.png)<br>![类别重名反馈](evidence/swarm/gui/duplicate.png) | 28 · [跨页数据变化与重试](evidence/swarm/gui/page_changed.png)<br>![跨页数据变化与重试](evidence/swarm/gui/page_changed.png) |

截图中的测试书目和读者来自该轮实际创建的记录。最终另起一轮 `gui_27c2c2e3c8` 重做相同流程并检查两个编辑框。类别计数随保留的业务样例增加，图书类别由 117 变为 118，读者类别由 122 变为 123。每轮用于跨页的临时选项各 103 个，测试只撤除自己创建的临时选项。路径很长时输入框显示尾部，后续 `a1426e3` 已补全路径悬停提示及清空验证。两张多行样例截图来自认证专库，和临时借阅的测试读者不是同一身份。

业务抓图使用启用 Qt Test 的独立客户端，业务界面与普通版共用同一实现。另以 [Windows UI Automation](../../tests/release_desktop.ps1) 在[正式二进制](evidence/swarm/desktop.txt)上复测三人登录与退出。1366×768、1920×1080 各三档缩放为窗口与进程模拟，最小工作区 892×432，七种紧凑弹窗通过。未改动系统分辨率和缩放，未将其认作 UI-08 的六组实屏人工测试。

## 20.7 数据库验收

四个专库建库前均未占用，使用[同一正式脚本](../../database/scripts/)执行 01、01a、02、05。版本均为 `round2b`，按库写独立样例标记，三人经正式 Argon2id 逻辑启用，另两名保持禁用。重放不得替换既有凭据。DB-07 实测拒绝重名和脚本重放。当前业务未增加表或字段，未迁移、重建原库，未创建正式交付库。

**结构与实际行数。** 七表、38 列、15 个 CHECK、5 个 DEFAULT、6 个 NO ACTION 外键、20 个索引（4 个筛选索引）、1 个触发器、1 个库存视图。四库与 Dev 的列、默认值和检查约束、索引组成、外键和 SQL 模块定义一致。下表为最后一次只读抽取，包含此前各轮保留的业务数据和故障排查时已提交的数据。数字是行数，身份列删除或回滚后可跳号。

| 数据库 | 书类 | 读类 | 书目 | 读者 | 账户 | 副本 | 借阅 | 在借 / 撤销 / 归还 | 可借 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| LibrarySystem_Test_Books | 10 | 4 | 18 | 4 | 5 | 7024 | 8 | 5 / 1 / 2 | 7019 |
| LibrarySystem_Test_Readers | 3 | 11 | 4 | 7 | 8 | 10 | 8 | 5 / 1 / 2 | 5 |
| LibrarySystem_Test_Loans | 12 | 22 | 31 | 4 | 5 | 28 | 115 | 5 / 36 / 74 | 23 |
| LibrarySystem_Test_BusinessE2E | 15 | 20 | 31 | 26 | 27 | 10207 | 71 | 5 / 17 / 49 | 10202 |

[十库只读行数](evidence/swarm/snapshot.txt) · [结构及绑定](evidence/swarm/metadata.txt) · [03_verify 摘录](evidence/swarm/inventory.txt) · [安装、重放、约束与等锁](evidence/swarm/database.txt) · [原生 ODBC 诊断](evidence/swarm/odbc.txt)

| 核验 | 实际结果 |
| --- | --- |
| 账户与种子 | 四库均保留首批 5 账户、3 书类、4 读类、4 书目、4 读者、10 副本、8 借阅的主键范围。逐个核对账户角色、绑定和激活状态，检查所有读者的登录名及编号。初始借阅状态、期限快照、应还时间、撤销上限及当前副本占用匹配。 |
| 外键与事务 | SQL 脚本拒绝 30 次非法写入。两个空 ISBN 可共存，非空重复被拒绝。真实 HTTP 注入图书初始副本 51634、第二条 547、开户 51611、删除 51613、借阅插入和释放 51601／51602／51603。逐例检查前置写入、错误响应及回滚后的行、会话或库存。见[图书](evidence/swarm/books.txt)、[读者](evidence/swarm/readers.txt)、[借阅](evidence/swarm/loans.txt)。 |
| SQL 竞争 | 使用两条独立 SQL 连接观察实际锁等待，最后一册、最后一个名额、归还优先及撤销优先各 1 组。该次 DB-03/04/05/13 验证后借阅从 49 增至 52，保留 2 次归还和 1 次撤销。 |
| C++ 服务竞争 | 另用真实 HTTP 工作者和 SQL 锁观察连接。两读者争一册、同读者争额度各一次 201 与一次 409。两种终结顺序均仅一人成功，原册仅释放一次。在锁等待中由借后 599999 跨至 600001 毫秒，撤销被拒。另测读者同时开户 201/409 和并发删除 200/404。 |
| 事务错误分类 | 实库 SQLSTATE 23000 原生 2627、547 与 42000 原生 51899 分类符合预期。真实账户锁等待引发 503，SQL 恢复不复活令牌。死锁诊断分类与提交未知映射由[单元测试](../../tests/infra_test.cpp)覆盖，未人为切断正在提交的物理连接。 |
| 保护范围 | 原 `LibrarySystem_Test_R1`、`LibrarySystem_Test_R2A`、`LibrarySystem_Test_R2A_Migration`、`LibrarySystem_Test_R2B_Regression` 只读，借阅分别 4、12、4、20 行。Dev 只读登录与探测，Integration 在本轮临时停启及改号后还原，账户行版本会变化，两者现各 38 条种子数据。十库在借数等于占用数，未发现缺失账户的读者或被禁用、不受信任的外键。未对原库执行清理或覆盖。 |

`03_verify.sql` 用固定参考时刻检查种子，便于重复验证。界面的逾期结果随当前 UTC 动态计算。正式 C++ 业务、直接 SQL、图形操作分别留痕，未把直接 SQL 结果当作应用执行结果。

## 20.8 自动化与端到端验收

### 原编号分布

[80 项原用例](test_cases.md)的 12 列逐行记录 ID、需求、模块、前提、输入、操作、预期、实测、证据和状态。下表按原测试类型互斥计数，最后一行是总数。原 261 对追踪关系全部保留。

| 类型 | PASS | FAIL | PARTIAL | BLOCKED | NOT RUN |
| --- | ---: | ---: | ---: | ---: | ---: |
| 构建 | 3 | 0 | 0 | 0 | 0 |
| 单元 | 9 | 0 | 0 | 0 | 0 |
| 数据库 | 13 | 0 | 0 | 0 | 1 |
| 接口 | 21 | 0 | 0 | 0 | 0 |
| 集成 | 12 | 0 | 1 | 0 | 0 |
| 双进程联调 | 2 | 0 | 0 | 0 | 0 |
| Qt 界面 | 7 | 0 | 0 | 0 | 0 |
| 实屏人工 | 0 | 0 | 0 | 0 | 1 |
| 端到端 | 4 | 0 | 0 | 0 | 2 |
| 文档、配置、配置管理 | 4 | 0 | 0 | 0 | 0 |
| **合计** | **75** | **0** | **1** | **0** | **4** |

### 自动化执行记录

以下按一次运行的 CTest 项目、脚本分组或指定检查计数。它们与上表交叉，不合并成一个总数。表中的零表示该次最终复测没有该状态，初次失败见第 20.9 节及[独立缺陷清单](swarm_defects.md)。Qt 自己发出的 HTTP 请求不计入驱动直接发出的请求数。

| 套件和计量 | PASS | FAIL | PARTIAL | BLOCKED | NOT RUN | 运行证据 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Debug CTest | 14 | 0 | 0 | 0 | 0 | [编译](evidence/swarm/build.txt)与[测试](evidence/swarm/ctest.txt) |
| Release CTest | 14 | 0 | 0 | 0 | 0 | [Release](evidence/swarm/ctest.txt) |
| 全新目录 Release CTest | 14 | 0 | 0 | 0 | 0 | [目录原先不存在](evidence/swarm/build.txt)、[CTest](evidence/swarm/ctest.txt)、[新二进制登录](evidence/swarm/dev.txt) |
| 服务端单编译 / 客户端单编译 CTest | 12 / 2 | 0 | 0 | 0 | 0 | [独立配置](evidence/swarm/ctest.txt)、[dumpbin 六份依赖](evidence/swarm/dependencies.txt) |
| DB 负写入断言 / 双连接竞争组 | 30 / 4 | 0 | 0 | 0 | 0 | [SQL](evidence/swarm/database.txt) |
| 业务 API 分组，图书 / 读者 / 借阅 | 10 / 12 / 16 | 0 | 0 | 0 | 0 | [181](evidence/swarm/books.txt)、[171](evidence/swarm/readers.txt)、[140](evidence/swarm/loans.txt) 次请求 |
| 全路由边界组 | 5 | 0 | 0 | 0 | 0 | [432 次请求](evidence/swarm/boundaries.txt)，206 种操作与状态组合 |
| 独立跨模块端到端场景 | 8 | 0 | 0 | 0 | 0 | [143 次请求](evidence/swarm/e2e.txt)，73 种操作与状态组合 |
| Debug 认证 HTTP 回归组 | 23 | 0 | 0 | 0 | 0 | [160 次请求](evidence/swarm/auth_debug.txt) |
| Release 认证与 Qt 回归组 | 37 | 0 | 0 | 0 | 0 | [167 次请求及 14 个 Qt 进程场景](evidence/swarm/auth.txt) |
| Dev 只读回归组 | 4 | 0 | 0 | 0 | 0 | [13 次请求](evidence/swarm/dev.txt) |
| Windows 业务 GUI 与 SQL 检查组 | 23 | 0 | 0 | 0 | 0 | [截图轮次](evidence/swarm/windows.txt)和[末轮复测](evidence/swarm/editors.txt)各 23 组，表中计一次 |
| 读者离屏场景 / 正式桌面身份 | 2 / 3 | 0 | 0 | 0 | 0 | [离屏](evidence/swarm/compact.txt)、[Windows UI Automation](evidence/swarm/desktop.txt) |
| 跨进程冒烟配置 / Mermaid 图 | 2 / 12 | 0 | 0 | 0 | 0 | [两配置](evidence/swarm/smoke.txt)、[逐图渲染](evidence/swarm/diagrams.txt)与[图形文件](evidence/swarm/diagrams/) |
| 独立缺陷复验 | 12 | 0 | 0 | 0 | 0 | [逐项对照](swarm_defects.md) |

五组业务 HTTP 记录（图书、读者、借阅、A–H、全路由边界）共 **1067 次请求、259 种不同操作与状态码组合**。其中 200 共 215 次，201 共 51 次。其余为预期拒绝和受控故障，400、401、403、404、409、413、415、500、503 各 400、83、64、70、57、79、38、6、4 次。每次都按对应场景验证，不能用 2xx 占比代替验收结果。[逐请求记录](evidence/swarm/operations.json)不含认证报文、凭据或返回正文。[契约记录](evidence/swarm/openapi.txt)另含 421 个静态参数与正文示例、6 个基础反例、31 个附加反例，以及 Debug 和 Release 各一份 200 和 503 健康响应。

### 独立 E2E-A 至 H

[独立 QA 设计与首轮记录](../../tests/e2e/cases.md)保留需求编号、前提、输入、逐步操作及预期。下表用主树 `http_b0d56b91cc` 的[最新逐场景结果](evidence/swarm/cases.json)和[原始摘录](evidence/swarm/e2e.txt)。142 次场景请求外还有 1 次启动健康探测，每段结束后另查 SQL。首轮与该轮使用不同 ID。

| Test ID | 场景 | 请求数 | 实际结果 | 判定 |
| --- | --- | ---: | --- | --- |
| E2E-A | 标准借阅 | 23 | 管理员建类、建书、批量增册并开户后退出。新读者 26 登录搜到书 34，借阅 61，库存 3→2→3，应还加 23 天，管理员查到归还历史。 | PASS |
| E2E-B | 撤销误借 | 8 | 借阅 62 撤销，默认 1 条、完整 2 条，库存恢复为 3，重复归还及撤销各 409。 | PASS |
| E2E-C | 额度与竞争 | 11 | 上限 2，第三笔拒绝，归还后可借。观察两个 SQL 会话等锁，最后名额竞争 201/409。 | PASS |
| E2E-D | 历史快照 | 11 | 借阅 67 仍按旧类别和 23 天，借阅 68 按新类别和 32 天，四项当前资料正常更新。 | PASS |
| E2E-E | 改号 | 10 | 两个旧会话及旧编号均失效，原密码可登录新编号，ReaderID 26 及 8 条历史保留。 | PASS |
| E2E-F | 引用删除 | 32 | 六项有关联操作被拒，另六个无关联对象在库内均不存在，被删除读者的令牌与登录均 401。 | PASS |
| E2E-G | 原子导入 | 8 | 3 条共 5 册预览不写，提交实增 5，再校验错误定位第二条原始第 4 行，1001 拒绝、1000 落库。另在[窗口](evidence/swarm/editors.txt)验证 CSV 解码、预览与提交。 | PASS |
| E2E-H | 权限及恢复 | 39 | 401/403/404 正确，停借仍可归还，停用账户受控。SQL 锁等待 503，注销 200/401/401，恢复后 401/200。离线和重启已核。另验[到期毫秒边界](evidence/swarm/auth.txt)、[双击和迟到响应](evidence/swarm/editors.txt)。 | PASS |

### AC-01 至 AC-50 逐项验收

#### A · 功能

| 编号 | 内容 | 判定 | 实际观察 | 证据 |
| --- | --- | --- | --- | --- |
| AC-01 | 管理员登录、退出和会话 | PASS | 三个样例中管理员进入正确工作区，注销后身份清除，旧令牌被拒。 | [desktop](evidence/swarm/desktop.txt) [auth](evidence/swarm/auth.txt) |
| AC-02 | 读者登录、退出和会话 | PASS | 前导零及中文读者均通过正式程序，两小时绝对到期前后已查。 | [desktop](evidence/swarm/desktop.txt) [auth](evidence/swarm/auth.txt) |
| AC-03 | 数据库故障期间注销 | PASS | 真实账户查询锁等待产生 503，三次注销 200、401、401，恢复后旧会话 401。 | [e2e](evidence/swarm/e2e.txt) [auth](evidence/swarm/auth.txt) |
| AC-04 | 管理员业务入口 | PASS | 首页、四个管理入口及只读查询均可进入。维护页完成写入和重新查询。 | [auth](evidence/swarm/auth.txt) [editors](evidence/swarm/editors.txt) |
| AC-05 | 读者业务入口 | PASS | 首页、选书、当前、历史、归还与撤销分别打开，完成两次实际借阅。 | [auth](evidence/swarm/auth.txt) [windows](evidence/swarm/windows.txt) |
| AC-06 | 图书类别 CRUD | PASS | 新建、分页、关键词、详情、改名和无引用删除通过，空白与重复被拒。 | [books](evidence/swarm/books.txt) [editors](evidence/swarm/editors.txt) |
| AC-07 | 书目 CRUD | PASS | 中文、可空字段、分类、查询和初始副本已验。有关联拒删，无引用可删。 | [books](evidence/swarm/books.txt) [windows](evidence/swarm/windows.txt) |
| AC-08 | 馆藏副本 CRUD | PASS | 单册详情、位置更新、库存、删除通过，手改借出状态被拒。22 册可按 20＋2 翻页及筛选。 | [books](evidence/swarm/books.txt) [windows](evidence/swarm/windows.txt) |
| AC-09 | GUI 批量录入 | PASS | 分别预览 1 和 20 册，预览不写，确认后主键互异。 | [windows](evidence/swarm/windows.txt) |
| AC-10 | CSV 预览和原子导入 | PASS | 窗口和 SQL 核对引号、逗号、错误行及 600＋400 册。字段内换行由 CSV 单元测试和实库 HTTP 另验。 | [ctest](evidence/swarm/ctest.txt) [editors](evidence/swarm/editors.txt) [books](evidence/swarm/books.txt) |
| AC-11 | 读者类别 CRUD | PASS | 唯一名称、关联限制、1 和 32767 接受，0、负数、非整数与 32768 拒绝。 | [readers](evidence/swarm/readers.txt) [database](evidence/swarm/database.txt) |
| AC-12 | 读者资料 CRUD | PASS | 中文姓名、前导零、查改删、停借、取消删除和重试通过。 | [readers](evidence/swarm/readers.txt) [editors](evidence/swarm/editors.txt) |
| AC-13 | 开户事务 | PASS | 同步创建资料与绑定的 READER，同号竞争 201/409，新账号登录通过。 | [readers](evidence/swarm/readers.txt) [e2e](evidence/swarm/e2e.txt) |
| AC-14 | 读者改号 | PASS | 双表同改，原 ID、原密码和历史归属保留，所有旧会话失效。 | [readers](evidence/swarm/readers.txt) [e2e](evidence/swarm/e2e.txt) |
| AC-15 | 借书 | PASS | 读者只传书目号，分配真实副本，保存期限和类别快照，库存减少。 | [loans](evidence/swarm/loans.txt) [e2e](evidence/swarm/e2e.txt) |
| AC-16 | 归还 | PASS | 借阅 119 首次 200，后续归还、撤销各 409，库存只恢复一次。 | [loans](evidence/swarm/loans.txt) |
| AC-17 | 限时撤销 | PASS | 9 分 59 秒、10 分钟通过。超 1 毫秒及等锁跨界拒绝。撤销行仍在。 | [loans](evidence/swarm/loans.txt) [e2e](evidence/swarm/e2e.txt) |
| AC-18 | 当前及历史 | PASS | 本人可查，默认隐藏撤销，完整历史保留撤销。他人详情 404。 | [loans](evidence/swarm/loans.txt) [windows](evidence/swarm/windows.txt) |
| AC-19 | 管理员只读查询 | PASS | 按读者、书目、状态筛选并查详情，不能代借还撤。同名选择按 ID 保留。 | [loans](evidence/swarm/loans.txt) [editors](evidence/swarm/editors.txt) |
| AC-20 | 快照与动态关联 | PASS | 旧账 23 天不变，新账 32 天，图书、读者的实时信息更新。 | [e2e](evidence/swarm/e2e.txt) [loans](evidence/swarm/loans.txt) |

#### B · 数据库

| 编号 | 内容 | 判定 | 实际观察 | 证据 |
| --- | --- | --- | --- | --- |
| AC-21 | 参照完整性 | PASS | 六个外键均启用且可信，关联删除 409，三种历史均受保护。 | [snapshot](evidence/swarm/snapshot.txt) [e2e](evidence/swarm/e2e.txt) [books](evidence/swarm/books.txt) |
| AC-22 | ISBN 唯一性 | PASS | 空白转为空值，多个 NULL 可共存，非空重复返回 409。 | [books](evidence/swarm/books.txt) [database](evidence/swarm/database.txt) |
| AC-23 | 借阅数量 | PASS | 上限 2 时第三笔被拒，归还后可借，降额不强制释放既有借阅。 | [e2e](evidence/swarm/e2e.txt) [loans](evidence/swarm/loans.txt) |
| AC-24 | 期限和逾期 | PASS | 应还前 1 毫秒、等值、后 1 毫秒实测。仅在借可逾期，停借和逾期可归还。 | [loans](evidence/swarm/loans.txt) [metadata](evidence/swarm/metadata.txt) |
| AC-25 | 最后一册竞争 | PASS | 不同读者实际等锁，201 与 409 NO_AVAILABLE_COPY，各自终态已对账。 | [loans](evidence/swarm/loans.txt) [database](evidence/swarm/database.txt) |
| AC-26 | 最后一个名额竞争 | PASS | 同读者不同书实际等锁，201 与 409 BORROW_LIMIT_REACHED，未超额。 | [loans](evidence/swarm/loans.txt) [e2e](evidence/swarm/e2e.txt) |
| AC-27 | 归还及撤销双向竞争 | PASS | 两种先后顺序均观测两个请求等待，各有一个胜者，原册仅释放一次。 | [loans](evidence/swarm/loans.txt) [database](evidence/swarm/database.txt) |
| AC-28 | 批量失败回滚 | PASS | 先写成功再触发第 2 行 547，整批撤销。51634 同时验证新书和初始副本回滚。 | [books](evidence/swarm/books.txt) [database](evidence/swarm/database.txt) |
| AC-29 | 账户事务回滚 | PASS | 资料及账户插入后 51611、删除后 51613 均恢复原状态，改号冲突无半写。 | [readers](evidence/swarm/readers.txt) |
| AC-30 | 借阅与库存一致 | PASS | 插入及释放失败均回滚。四库逐册占用和逐书库存相符，所有原库也对比总数。 | [loans](evidence/swarm/loans.txt) [metadata](evidence/swarm/metadata.txt) [snapshot](evidence/swarm/snapshot.txt) |

#### C · 工程

| 编号 | 内容 | 判定 | 实际观察 | 证据 |
| --- | --- | --- | --- | --- |
| AC-31 | 36 个操作落地 | PASS | A–H 中全部 36 个操作至少一次真实成功，另做 36 个路径与方法组合的边界。 | [e2e](evidence/swarm/e2e.txt) [boundaries](evidence/swarm/boundaries.txt) |
| AC-32 | OpenAPI 一致 | PASS | 路径、角色、示例、反例、成功及失败响应核验，四份健康报文通过。 | [openapi](evidence/swarm/openapi.txt) [boundaries](evidence/swarm/boundaries.txt) |
| AC-33 | 三层和模块边界 | PASS | 业务契约、构造注入及独立审查通过。客户端无 ODBC，服务端无 Qt。 | [dependencies](evidence/swarm/dependencies.txt) [ctest](evidence/swarm/ctest.txt) [独立审查](swarm_defects.md) |
| AC-34 | Debug 全量构建 | PASS | 客户端和服务端均生成，CTest 14/14。 | [build](evidence/swarm/build.txt) [ctest](evidence/swarm/ctest.txt) |
| AC-35 | Release 全量构建 | PASS | 客户端和服务端均生成，CTest 14/14，正式版启动成功。 | [build](evidence/swarm/build.txt) [desktop](evidence/swarm/desktop.txt) |
| AC-36 | 全新构建目录 | PASS | signed_clean 此前不存在，配置、编译、14 项测试及三身份只读回归通过。 | [build](evidence/swarm/build.txt) [ctest](evidence/swarm/ctest.txt) [dev](evidence/swarm/dev.txt) |
| AC-37 | 单元测试 | PASS | 两配置及新目录均通过全部已注册目标，覆盖服务、会话、CSV、响应和事务协议。 | [ctest](evidence/swarm/ctest.txt) |
| AC-38 | SQL 与 API 集成 | PASS | 四个专库、C++ 服务、真实 HTTP、ODBC 故障和独立 SQL 回读通过。 | [database](evidence/swarm/database.txt) [odbc](evidence/swarm/odbc.txt) [metadata](evidence/swarm/metadata.txt) [e2e](evidence/swarm/e2e.txt) |
| AC-39 | 核心端到端 | PASS | E2E-A 至 H 全部通过，CSV 窗口、精确到期和切换身份另验。 | [e2e](evidence/swarm/e2e.txt) [auth](evidence/swarm/auth.txt) [editors](evidence/swarm/editors.txt) |
| AC-40 | 认证回归 | PASS | Debug HTTP 23 组、Release 综合 37 组通过，Dev 三人真实登录正常。 | [auth_debug](evidence/swarm/auth_debug.txt) [auth](evidence/swarm/auth.txt) [dev](evidence/swarm/dev.txt) |

#### D · 体验与交付

| 编号 | 内容 | 判定 | 实际观察 | 证据 |
| --- | --- | --- | --- | --- |
| AC-41 | 统一界面 | PASS | 沿用深绿导航、身份、图标和表格样式。QA 逐张核对 25 张业务原图，小窗口另查。 | [screenshots](evidence/swarm/screenshots.txt) [auth](evidence/swarm/auth.txt) [独立审查](swarm_defects.md) |
| AC-42 | 界面使用真实数据 | PASS | 书目、资料和借阅提交后独立 SQL 对账，借还和借撤均为可借 623→622→623。 | [windows](evidence/swarm/windows.txt) [editors](evidence/swarm/editors.txt) |
| AC-43 | 列表、搜索、分页、名称 | PASS | 中文检索、页码、每页数量、类别名、库存和空结果均有运行验证。 | [books](evidence/swarm/books.txt) [editors](evidence/swarm/editors.txt) |
| AC-44 | 动态下拉 | PASS | 图书 4 个框各 118 项、读者 3 个框各 123 项。编辑取消后重开及数据库绑定均未变。 | [editors](evidence/swarm/editors.txt) |
| AC-45 | 加载、空状态与错误 | PASS | 测试加载禁用、空列表、重复、错误行、跨页总数变化后刷新、超时和恢复。 | [editors](evidence/swarm/editors.txt) [auth](evidence/swarm/auth.txt) |
| AC-46 | 角色隔离 | PASS | 33 个业务操作有未登录对照，读者只读目录和本人业务，管理员不可代办。切换后旧响应无效。 | [boundaries](evidence/swarm/boundaries.txt) [loans](evidence/swarm/loans.txt) [editors](evidence/swarm/editors.txt) |
| AC-47 | GUI 自动化及真实窗口 | PASS | Windows 平台 Qt Test、离屏流程和无驱动的正式版桌面分别运行。 | [windows](evidence/swarm/windows.txt) [compact](evidence/swarm/compact.txt) [desktop](evidence/swarm/desktop.txt) |
| AC-48 | 凭据保护 | PASS | 核查当前路径、暂存区、历史对象和忽略规则，人工复看窗口。未发现真实凭据入库。 | [checks](evidence/swarm/checks.txt) [auth](evidence/swarm/auth.txt) |
| AC-49 | 历史资料和库保护 | PASS | 原 179 条路径保留，47 条重点路径无差异，原 6 库仍在，历史版本只读核对。 | [checks](evidence/swarm/checks.txt) [metadata](evidence/swarm/metadata.txt) [snapshot](evidence/swarm/snapshot.txt) |
| AC-50 | 独立审查 | PASS | 独立审查实际差异和原始证据，12 项均复验通过，未发现未解决 P0/P1。 | [独立审查](swarm_defects.md) |

### 关键命令与证据位置

原始运行目录在 `build/verification/swarm/`，包括各次的 `results.txt`、`ui.txt`、构建日志和截图。日志目录不进 Git。归档文本保留相对来源，统一为 UTF-8 和 LF，标有 `excerpts` 的段落仅选相关行。分支历史原始证据保留。CMake、SQL、测试套件使用同一项目根目录。下列命令按职责分组，未指定的配置为 Release。测试依赖和新的干净构建路径选择见[完整复现步骤](../05_workflows/development_environment.md)。

```powershell
cmake --preset msvc-x64
cmake --build --preset debug --parallel 6
ctest --preset debug -j 4
cmake --build --preset release --parallel 6
ctest --preset release -j 4
$env:PYTHONPATH = (Resolve-Path build/verification/openapi_tool).Path
$env:PYTHONUTF8 = '1'
./tests/run_integration.ps1 -Configuration Debug -Suite http
cmake --preset client-only -B build/verification/swarm/gui -DLIBRARY_UI_DRIVER=ON
cmake --build build/verification/swarm/gui --config Release --target LibraryClient --parallel 6
./tests/run_integration.ps1 -Suite all
./tests/release_desktop.ps1
./tests/database.ps1 -Business
foreach ($module in 'Books','Readers','Loans','BusinessE2E') {
    ./tests/run_business.ps1 -Module $module -Suite http
}
./tests/run_business.ps1 -Module BusinessE2E -Suite review
./tests/run_business.ps1 -Module BusinessE2E -Suite gui
python tests/check_design.py --database LibrarySystem_Test_BusinessE2E --fixture business --compare-database LibrarySystem_Dev
python tests/verify_openapi.py --compare-stage R2-B --responses build/verification/swarm/smoke/Debug build/verification/swarm/smoke/Release
python tests/check_git.py --business
python -B tests/check_swarm.py
```

[报告复核脚本](../../tests/check_swarm.py)只读取归档，核查 50 个验收编号、原 80 例、12 个缺陷、36 项操作、8 个场景、数据库行数与截图。原始目录仍保留时，可执行 `python -B tests/check_swarm.py --compare-local --check-index` 另核对逐次请求、归档来源、截图原始字节及交付时索引。此检查不启动程序或写数据库，不能替代业务重测。

本轮冒烟的 `-Config` 指向 `build/verification/swarm/Books/Release/setup_2544d8e7be/server.json`。实库 ODBC 测试为 `./build/msvc-x64/tests/Release/infra_test.exe build/verification/swarm/BusinessE2E/Release/setup_db5c76383a/server.json`，内部检查库名和样例标记。两者均只传入本机配置文件路径。其他机器可在准备隔离环境后用对应的新路径。日志与截图不包含密码或令牌。

## 20.9 独立审查与缺陷复验

[审查原文](swarm_defects.md)保留每项发现时的提交、文件、函数、触发条件、影响、建议和复验依据。初始表的“待复验”反映当时状态，下列为结案情况。

| 编号 | 等级 | 问题与修正 | 回归结果 |
| --- | --- | --- | --- |
| REV-01 | P2 | 同名读者标签歧义，保留选中的 ID 并拒绝歧义文本 | [第二人历史归属正确](evidence/swarm/editors.txt) PASS |
| REV-02 | P2 | 副本和编辑弹窗在小屏越界，约束尺寸，表单字段可滚动 | [紧凑窗口](evidence/swarm/auth.txt) PASS |
| REV-03 | P2 | 分页间删行致选项不全，校验总量、页大小、主键顺序，提示刷新 | [真实 118→117 变化及重试](evidence/swarm/editors.txt) PASS |
| REV-04 | P2 | 回滚测试可能因提前失败误判，增加写入前提和原生错误增量 | [51634 和 547 各新增一次](evidence/swarm/books.txt) PASS |
| REV-05 | P2 | 详情和写响应未充分比对目标，核对身份、数量与副本 | [books_replies](evidence/swarm/ctest.txt) PASS |
| REV-06 | P3 | 恢复样例后未立即读回，补查两行资料、资格和在借数 | [5/0 在借与库存](evidence/swarm/loans.txt) PASS |
| REV-07 | P3 | 先记录通过再检查日志，调整为检查通过后再输出 | [失败路径无虚假通过](swarm_defects.md) PASS |
| REV-08 | P2 | 窄窗口可借数量不醒目，将可借列移至书名之后并保证宽度 | [布局和选书](evidence/swarm/auth.txt) PASS |
| REV-09 | P2 | 取消读者删除后立即再试可能失效，判断旧编辑器可见性 | [取消后重试](evidence/swarm/editors.txt) PASS |
| REV-10 | P2 | 悬停测试固定等待，改为等待 Qt 事件并验证像素变化 | [真实窗口事件](evidence/swarm/auth.txt) PASS |
| REV-11 | P2 | 读者筛选栏在小工作区被裁，调整最小宽度并测实际布局 | [563 像素宽、最小 534](evidence/swarm/compact.txt) PASS |
| REV-12 | P3 | 仅核对账户总数会遗漏启用身份对调，逐个检查角色、绑定与激活状态 | [四库五个初始身份](evidence/swarm/metadata.txt) PASS |

**另外保留的失败与调整。** 首轮端到端的 `http_16e5d128d5` 在 H 尝试用业务库启动只允许 Integration 的认证时钟服务，被保护拒绝。保留原限制，改在 Integration 验证精确到期，BusinessE2E 使用正式进程。全路由检查最初选中已满额的 0001，无法区分目标书是否存在。改为先用 SQL 确认另一名读者有额度，再运行合法对照和多余身份字段的请求。没有删除失败用例或放宽预期。Windows SQL 输入另修正为可靠传输 Unicode，见 `f4c5c29`。

**剩余限制。** 多页读取期间的并发改动可以触发刷新，不提供跨 HTTP 请求的一致快照，等总数的替换可能只能在下一次刷新见到。13 字符混合类别样例验证了完整显示，极长类别按宽度显示并提供提示。提交过程中物理断连、两种物理显示器的六档人工试用和其他电脑部署均未实测。以上均未记为独立通过项。

## 20.10 Git 最终状态

核验起点为 `feature/auth` 的 `da78bd0b1f7526e3f56dca24994d0aa6f000d1ad`。主工作树为 `C:\Users\39905\Desktop\projects\library_system`，其余工作树同属 `projects`。使用 Git 原生 worktree，共 6 棵。所有交付代码均在 `integration/business` 的历史中，各功能分支均保留。没有合并到 main。

| 分支或标签 | 提交 | 工作树或说明 |
| --- | --- | --- |
| main、v0.2.0 | `08ce2665e40bd8f190d5555103f01fad0bbae41f` | R2-A 基线未移动 |
| feature/design-sync | `42df81d` | 保留原设计分支 |
| v0.1.0 | `034df1a` | R1 标签未移动 |
| feature/auth | `da78bd0` | `library_system_auth_audit`，只读核对原始交付 |
| feature/books | `ccfd66d` | `library_system_books` |
| feature/readers | `6b0accb` | `library_system_readers` |
| feature/loans | `8b2aa0f` | `library_system_loans` |
| test/business | `c6ac825` | `library_system_testing` |
| integration/business | 程序 `a1426e3`，补测 `a37ad8f`，交付报告提交为分支 HEAD | `library_system`。报告所属完整提交号可用下方首条命令读取，避免把构建提交误当成含报告的提交。 |

从 `da78bd0` 到含本报告的交付版本有 **35 个本地提交**，其中 23 个在第一父链，10 个为合并提交。共变更 **246 个文件**，新增 161 个、修改 85 个、删除 0 个，文本增加 15888 行、删除 853 行。统计包含文档、测试和归档文本，PNG 仅计文件数。[变更文件清单](evidence/swarm/files.txt)按 Git 的 A 与 M 列出。

```powershell
git log -1 --format=%H -- docs/06_testing/swarm_verification.md
git branch -v
git worktree list
git status -sb
git rev-list --count da78bd0..HEAD
git diff --shortstat da78bd0..HEAD
git diff --check da78bd0..HEAD
python tests/check_git.py --business
```

[仓库和文档核验](evidence/swarm/checks.txt)保留本轮待提交时的路径、历史和静态验证。旧树另执行 `python -B ../library_system_auth_audit/tests/check_git.py --r2b`。原 179 个路径保留，重点校验的 47 个路径包括原 PPT、练习 main.cpp、VS Code 配置、draw.io、各轮记录和历史迁移脚本。工作树提交后复查干净，没有未归档的源码、必要测试或文档。可执行文件、构建缓存、完整本机过程日志、受保护的秘密和数据库文件按约定留在本机，不纳入 Git。未配置远程、推送或执行外部提交。

## 20.11 工程规模

使用 `git ls-tree -r` 枚举 `da78bd0` 与 `a37ad8f` 的已跟踪文件，按 Git blob 计算。之后的验收提交补充了 Python 核查与资料，未改 C++、UI 或 SQL。统计 `src/`、`include/`、`tests/` 下的 .cpp 与 .hpp，去除空行、整行注释和块注释，保留有效声明、预处理及括号行。排除根目录练习 main.cpp、第三方文件、MOC、UIC、资源生成代码、构建与缓存。SQL 统计包含 6 个正式脚本及 1 个测试脚本。

| 项目 | R2-B | 本轮 | 净变化 |
| --- | ---: | ---: | ---: |
| 应用 C++ 文件 / 有效行 | 43 / 2359 | 86 / 7173 | +43 / +4814 |
| 测试 C++ 文件 / 有效行 | 5 / 679 | 15 / 2720 | +10 / +2041 |
| C++ 合计文件 / 有效行 | 48 / 3038 | 101 / 9893 | +53 / +6855 |
| 其中 .cpp / .hpp | 26 / 22 | 57 / 44 | +31 / +22 |
| Designer .ui | 3 | 9 | +6 |
| .sql 脚本 | 7 | 7 | 0 |
| CTest 独立目标 | 5 | 14 | +9 |
| 正式测试编号 / 独立 A–H 场景 | 80 / 0 | 80 / 8 | 0 / +8 |
| 实现的 HTTP 操作 | 3 | 36 | +33 |
| 业务服务实现模块，含 auth | 1 | 4 | +3 |
| 可操作的课程管理模块 | 0 | 5 | +5 |

六个后端目录保持 auth、books、readers、loans、health、infra。原三个业务目录已有接口设计，R4 新增实际实现。五项管理功能分别为图书类别、图书含馆藏、读者类别、读者、图书借阅。CTest 的测试项、正式用例、HTTP 请求和 GUI 断言各有不同计量，未混合相加。

## 20.12 源码学习路线

建议先打开[服务端装配入口](../../src/server/main.cpp)和[客户端工作区](../../src/client/workspace_window.cpp)，再沿下面三条路径下断点。共享的 [BusinessApi::send](../../src/client/business_api.cpp) 调 [ApiClient::send](../../src/client/api_client.cpp)，通过 Qt Network 携带本机 Bearer 会话。[http::route](../../src/server/infra/business_http.cpp) 在业务 Handler 回调前检查容量、媒体类型、身份、权限和输入，再把已复核的 Principal 传入业务层。Service 只使用领域对象和 Store 抽象。

### 路线一 · 新增图书类别

1. [books/pages.cpp](../../src/client/books/pages.cpp) 的 `CategoryPage` 新增按钮调用 `edit({})`。在 [forms.cpp](../../src/client/books/forms.cpp) 看 `showCategoryForm` 如何读入 `categoryName`，决定采用 `Change::add` 后传给 `BookForm::submit`，后者分派至 `BusinessApi::post`。
2. [BookHandler::registerRoutes](../../src/server/books/book_handler.cpp) 注册 `POST /api/book-categories`，检查字段后调用 [BookService::createBookCategory](../../src/server/books/book_service.cpp)。这里复核管理员、名称、空白及 UTF-16 长度。
3. [SqlBookStore::insertCategory](../../src/server/books/sql_book_store.cpp) 在 `write<Category>` 内绑定文本、执行插入，用 `SCOPE_IDENTITY()` 取真实 ID。成功后 Handler 返回 201，前端验证并刷新。重复名称在库内约束和错误映射处变成 409。
4. 对照[图书服务与接口测试](../../tests/books/)，分别观察空白名称、重复名称和正常新增。重点分辨表单提示、业务规则和数据库最终约束。

### 路线二 · 新增读者与账户

1. [ReaderPage::openEditor](../../src/client/readers/pages.cpp) 打开 [ReaderEditor](../../src/client/readers/reader_editor.cpp)。`loadAll` 读取全部类别，`submit` 经 `collect` 收集编号、姓名、类别、资格与初始密码，调用 `POST /api/readers`。
2. [ReaderHandler::registerRoutes](../../src/server/readers/reader_handler.cpp) 解析允许的输入。[ReaderService::createReader](../../src/server/readers/reader_service.cpp) 校验身份与资料，调 `checkCreation` 预检类别及冲突，调 [AuthService::hashInitialPassword](../../src/server/auth/auth_service.cpp) 和 [PasswordHasher::hash](../../src/server/auth/password_hasher.cpp) 在事务前完成 Argon2id。
3. [SqlReaderStore::insertReaderWithAccount](../../src/server/readers/sql_reader_store.cpp) 经 `write<Reader>` 在同一连接开事务，`verifyWriter` 再查账户版本，`ensureCategory` 复核类别。资料插入以 `OUTPUT inserted.ReaderID` 回取内部主键。随后创建固定 READER 角色账户，登录名来自读者编号，绑定该 ReaderID。
4. `getProfile` 回读两表后提交。`ReaderEditor::completed` 核对 201 和新 ID，保留返回资料并调用 `accept()`。`ReaderPage::openEditor` 注册的 `accepted` 回调重设筛选条件，按新编号调用 `refresh()`。改号仅在成功提交后撤销旧版本会话。跟踪[开户并发和故障测试](../../tests/readers/http_cases.py) RDR-05、06、09、10，观察第二行写入后故障如何使两表回滚。

### 路线三 · 借书、额度和并发事务

1. [LoansPage::openRecord](../../src/client/loans/pages.cpp) 调 [LoanApi::detail](../../src/client/loans/loan_api.cpp) 查询书目，用户确认后 `LoanApi::submit` 仅提交 `bookId` 到 `POST /api/loans`。读者身份来自会话，副本与时间由服务端决定。
2. [LoanHandler::registerRoutes](../../src/server/loans/loan_handler.cpp) 调 [LoanService::borrowBook](../../src/server/loans/loan_service.cpp) 和同文件 `writeLoan`。[SqlLoanStore::begin](../../src/server/loans/sql_loan_store.cpp) 创建独立连接上的 `SqlLoanTransaction`。从 `lockReaderRule` 看 `UPDLOCK,HOLDLOCK` 如何锁定同一个读者主键，随后复核账户与类别规则。
3. `countBorrowed` 只统计 BORROWED。资格和额度通过后，`claimOneCopy` 确认书目存在，按 CopyID 选择可用副本，单次更新占用并回取实际 CopyID。竞争最后一册时等待先前事务完成。`trustedUtcNow` 取毫秒 UTC，Service 计算 DueAt，组装类别名与借期快照，`insertLoan` 写入借阅。
4. Service 核对回读的主键、身份、状态、副本和时刻，`writeLoan` 提交后才返回 201。失败时同连接回滚。提交结果未知时不自动重试。归还和撤销同样先锁读者，`lockOwnLoan` 后才取时刻，`closeIfBorrowed` 和 `releaseIfOccupied` 只能各成功一次。
5. 打开[并发观测](../../tests/loans/concurrency.py)和[真实服务回归](../../tests/loans/http_cases.py)，先看两个 HTTP 请求确实在 SQL 中等待的判定，再看 201/409、插入故障和释放故障后的库存复核。这三类断言分别回答是否发生竞争、服务如何裁决、数据库是否一致。

---

本次止于本地业务集成与独立审查。正式课程报告排版、人员贡献排名、完整数据库备份与恢复、打包和提交均保留给后续授权。
