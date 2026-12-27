# 服务端 C++ 模块接口契约

[OpenAPI](openapi.yaml) 定义传输的 JSON，以下头文件定义进程内类型。[主程序](../../src/server/main.cpp)在同一服务进程装配 auth、health、books、readers、loans 的具体 Handler、Service 和 Store。按 [P0-17](../02_architecture/p017_layers.md) 和 [P0-18](../02_architecture/p018_modules.md) 分离业务、数据及传输依赖。36 个操作的运行结果见[业务验收](../06_testing/swarm_verification.md)。

## 1. 共用约定

[domain.hpp](../../include/library/domain.hpp) 只使用标准库。Id 是正的 int32，Instant 表示 UTC 毫秒时刻。string 存 UTF-8，数据层调用 ODBC 宽字符函数前转为 UTF-16。PageRequest 默认从第 1 页取 20 项，Page 包含分页条件、总数和当前项。列表为空也是有效结果。

`Result<T>` 是 `std::variant<T, Failure>`，无数据的成功为 Done。单条目标不存在返回 notFound。服务层返回可识别的 ErrorCode，Handler 按[错误表](error_codes.md)映射。接口层不得把异常原文或 SQL 消息写入 JSON。服务端将内部嵌套的 BookInput、ReaderInput、PageRequest 展开为 OpenAPI 字段，把图书类别的 Category.categoryId 映射成 bookCategoryId，将 ReaderCategory.rules 展开为 categoryName 和两项规则。Session 展开 principal 并由接口层补 tokenType=Bearer。

33 个业务 operationId 各对应同名 Service 方法。受保护操作先由接口层通过 AuthService.authenticate 解析令牌，得到 Principal，再由目标 Service 核查角色与数据范围。不得把请求体反序列化为 Principal。Service 不接触 Qt、HTTP、JSON、连接串或 ODBC 句柄。注销只检查令牌格式、内存映射和固定期限，见[认证实现](authentication.md)。

## 2. 装配与依赖

| 路由组 | 接口层构造依赖 | 业务层构造依赖 | 数据层与边界 |
| --- | --- | --- | --- |
| auth | AuthHandler(AuthService&) | AuthService(IAuthStore&, SessionRegistry&, const PasswordHasher&, Clock = utcNow) | SqlAuthStore 读取账户、版本及绑定，条件更新预置身份 |
| books | BookHandler(BookService&, AuthService&) | BookService(IBookStore&) | SqlBookStore 维护图书类别、书目和副本位置，读取动态库存 |
| readers | ReaderHandler(ReaderService&, AuthService&) | ReaderService(IReaderStore&, AuthService&) | SqlReaderStore 维护读者类别与资料，单事务建档开户或清理无历史资料与其账户 |
| loans | LoanHandler(LoanService&, AuthService&) | LoanService(ILoanStore&) | SqlLoanStore 创建独占的 ILoanTransaction，关联读者、书目和借阅数据 |
| health | HealthHandler(const HealthService&, AuthService&) | HealthService(const IHealthStore&) | OdbcHealthStore 使用只读查询核实数据库可达性 |

读者模块单向依赖 auth。身份只由 auth 验证，业务服务不接收 Token 代替 Principal。启动入口先创建配置和具体 Store，再创建 Service、Handler 并注册路由。持有引用的对象先销毁。业务 Store 可由测试替身替换，无需为每个值对象再建抽象。所有跨表借阅 SQL 收口到借阅数据层的同一事务，借阅业务层无需循环引用图书或读者服务。模块之间不互相调用 HTTP。infra 不依赖业务 Handler。

## 3. 模块输入和输出

### 3.1 auth · [认证与会话契约](../../src/server/auth/contracts.hpp)

- `login(const Credentials&) → Result<Session>`。按登录名读取账户，仅有效账户且凭据验证成功时创建会话。ADMIN 无 ReaderID，READER 必须绑定资料。Session 返回身份、令牌和过期时间。校验失败在内部区分 badCredentials、accountDisabled，HTTP 统一为 401 UNAUTHENTICATED。
- `authenticate(token) → Result<Principal>`。两次查询 SessionRegistry，在两次之间调用 IAuthStore.findById 复核账户启用、角色、绑定与行版本。版本不同的全部旧令牌都无法通过。读者删除后 findById 不得继续认可原始身份，缓存也须失效。
- `logout(token) → Result<Done>`。只失效当前会话。服务端进程内的 SessionRegistry 以互斥锁保护映射，不把密码明文或令牌写入数据库、日志。固定 2 小时，到 expiresAt 即无效，退出、禁用、删除或重启按[认证设计](../05_workflows/business_flows.md)撤销。

- `initializePreset(localInput) → Result<bool>` 仅供服务端本机初始化。`initializeSample` 只允许两名隔离样例读者，通过 `enableSampleIfUnset` 条件写入。`enablePresetIfUnset` 以禁用、无摘要且为预置管理员为前提。false 表示未写入，不自动覆盖。`hashInitialPassword` 只输出 PasswordHash，供读者同事务开户使用。`invalidateAccount` 在停删时调用 revokeAccount。二者均为进程内调用，无公共路由。

### 3.2 books · [图书契约](../../src/server/books/contracts.hpp)

- 类别维护使用分类标识与名称。查询返回 Category 或 Page<Category>。书目查询支持关键字、类别与可借条件，返回 Book，其中包含显示名称与实时库存。
- `createBook(Principal, NewBook) → Result<Book>`。NewBook 包含书目信息及可选首批副本，调用 insertBookWithCopies 作为一个不可拆分的写用例。`addCopies(Principal, bookId, CopyBatch)` 整批返回新副本，Handler 包装为 CreatedCopies。
- 副本查询支持按书目和占用状态筛选。updateCopy 只接收位置，不能改动占用标志或所属书目。重复 ISBN 或类别名返回 duplicate，删除受引用对象返回 inUse。
- `batchCopies(Principal, CopyBatchRequest) → Result<BatchOutcome>`，管理员专用。兼容入口 addCopies 组装单条非预览请求。共用 IBookStore.processBatch，预览返回 BatchPreview，写入返回按输入顺序展开的副本向量。失败可附 BatchIssue 列表，recordNumber 从 1 起，sourceLine 不可信时为空。任何写入失败均不返回部分成功。
- 读者只读访问用于借阅选书的类别与书目，不进入管理菜单。其余图书操作限定管理员。

### 3.3 readers · [读者契约](../../src/server/readers/contracts.hpp)

- ReaderQuery 组合分页、关键字、类别和可新增借阅资格。资料返回 readerId、readerNumber、displayName、readerCategoryId、currentReaderCategoryName、isActive、loginName。ReaderCategoryInput 维护 categoryName、maxBorrowCount 与 borrowPeriodDays，后两者在窄化为 int16 前先校验 1 至 32767。类别和资料增删改查均限定管理员。
- `createReader` 接受 ReaderCreate，内含 ReaderInput 与只写 initialPassword。ReaderService 只调用 AuthService 的密码处理，不由 auth 单独插入账户。随后 `insertReaderWithAccount(actor,ReaderInput,PasswordHash)` 固定 READER 身份，按编号命名，同一事务返回含实际登录名的 Reader。唯一冲突全回滚。updateReader 只接受普通资料。改号时 IReaderStore 在同一连接、同一事务内同步更新 ReaderNumber 和 LoginName，返回 ReaderUpdate，含资料及改号前的账户标识和行版本。成功提交后 ReaderService 调用 invalidateAccount，保留密码和 ReaderID。登录名冲突报 duplicateLoginName 并整体回滚。IsActive 控制新增借阅，IsEnabled 控制账户登录。二者不可互相替代。
- `deleteReaderWithAccount(actor,readerId)` 仅处理无借阅历史的对象。核对引用、清理读者账户和移除资料属于一个原子操作，成功后仅向服务层返回内部 AccountID，立即使该账户所有会话失效。对外仅返回 Ack。外键冲突时全部回滚。

### 3.4 loans · [借阅契约](../../src/server/loans/contracts.hpp)

| 服务方法 | 输入与输出 | 必须满足的条件 |
| --- | --- | --- |
| listMyLoans / getMyLoan | Principal 和 MyQuery 或 LoanID → Page<Loan> 或 Loan | 固定会话 ReaderID。MyQuery 无 readerId，查他人详情返回 notFound |
| listAllLoans / getAnyLoan | Principal 和 AdminQuery 或 LoanID → Page<Loan> 或 Loan | 只允许管理员，允许跨读者筛选和查看历史，无写入口 |
| borrowBook | Principal 和 BookID → 在借 Loan | 读者本人、资格有效、实际占用一册，并登记同一 CopyID |
| returnLoan | Principal 和 LoanID → 已归还 Loan | 本人原记录仍在借，写入 ReturnedAt 并释放原册 |
| cancelLoan | Principal 和 LoanID → 已撤销 Loan | 本人原记录仍在借，可信 UTC 在借后 0 至 10 分钟内（含），写入 CancelledAt 并释放原册 |

## 4. 借阅写事务协议

1. 角色不符时直接拒绝。通过后 `ILoanStore::begin(actor)` 返回 `Result<std::unique_ptr<ILoanTransaction>>`，每次事务独立持有一条连接。以下方法均在这一个对象上调用。
2. 所有写入先 lockReaderRule 取得当前读者锁。借出检查 isActive，countBorrowed 仅计在借，达到或超过上限返回 borrowLimitReached。再用 claimOneCopy 条件抢占。书目不存在为 notFound，无可借为 noAvailableCopy。以 trustedUtcNow 取得借出时刻，计算 dueAt，构造 LoanTerms 保存 readerCategorySnapshot 及 borrowPeriodDaysSnapshot。insertLoan 只接受会话读者、实际 CopyID 和这些条款。Loan JSON 展开 terms，currentReaderCategoryName 永远是当前类别。isOverdue 是读模型的动态布尔值。
3. 归还或撤销时用 lockOwnLoan 取得并锁定本人记录，校验权限、原状态和适用条件。锁定后取得可信 UTC，closeIfBorrowed 按本人、在借及动作条件更新，撤销时再次检查同一 now 的闭区间。归还不检查额度。零行更新不能继续释放。用返回的原 CopyID 调用 releaseIfOccupied，影响行数须恰好为 1。
4. 所有操作成功后 Service 请求 commit，确认成功后才返回结果。明确失败用 rollback，未提交对象销毁时具体实现兜底回滚。连接中断导致提交结果未知时返回 commitUnknown，丢弃该连接并先查询实际结果。
5. 事务方法不各自打开连接或提前提交，禁止把连接或事务对象保存在跨请求共享状态中。物理实现的条件写和锁策略见[数据库物理设计](../03_database/physical_design.md)。

## 5. 本轮可验证范围

[契约编译测试](../../tests/contracts_test.cpp)检查依赖边界和关键类型，[健康服务测试](../../tests/health_service_test.cpp)通过替身验证成功和失败。[数据库测试](../../tests/database.ps1)直接运行 SQL，验证约束和事务方案。[认证单元](../../tests/auth_test.cpp)与[联调](../../tests/run_integration.ps1)另验身份、注销、超时、真实 SQL 和 Qt。[业务联调](../../tests/run_business.ps1)逐模块检查真实事务和权限，[独立验收](../../tests/e2e/http_cases.py)用真实 HTTP 和另一个 SQL 连接核对 A 至 H，[Qt 测试](../../tests/business_gui_driver.cpp)另验页面操作。

## 6. R2-C 到 R4 的调用契约与兼容性

- FR-001、BR-006 的 Qt 主动退出和正常关窗继续发送无正文 POST。有效内存会话在同一互斥区核对期限并移除，无须再读账户。退出不再返回数据库故障 503。调用者仍按 200 确认注销、401 已失效处理。其余受保护操作照常两次查会话并复核数据库。IT-12、UT-06 及过期、并发和关窗回归覆盖此差异。
- FR-002 至 FR-006 保持原有 33 个 operationId、请求、响应字段及权限，普通报文 16384 字节，只有 POST /api/copies/batch 可至 655360 字节。新增实现按原清单启用，批次和其他操作分别验证固定与分块传输。所有调用者仍按[分页、字段和时间约定](api_conventions.md)解析。
- BR-001、P2-02 的写入防护要求事务内确认身份。Principal 附加仅内部使用的账户行版本。各模块的变更 Store 调用、借阅 begin 以 const Principal& 为首参，SqlStore 在同一事务检查该版本、角色、启用状态和绑定。读者新增先调用 checkCreation 只读预检，再哈希，事务内重验。原待实现的 Store 无运行调用者，相应编译期类型断言随签名同步，HTTP 不接受新增身份字段。测试需覆盖身份在等锁期间变化和失败回滚。
- P2-06 沿用 round2b 结构。四个独立库走相同新装脚本，样例标记为 business-books、business-readers、business-loans、business-businesse2e，仅允许精确库名与对应标记配对激活。旧版本保护及原两环境断言保持。

### 6.1 并行模块接入

- 路由层使用 [business_http.hpp](../../src/server/infra/business_http.hpp)。route 参数依次为服务端、认证服务、大写方法、含 :bookId 等占位的路径、Permission、是否需要 JSON、允许的查询字段、回调。回调入参为 Principal、Request、Json 的常引用以及 Response&。fields 检查白名单，positive 在缩窄前检查，失败抛出 Failure 由统一入口捕获。业务服务也要独立做权限与内容检查。共享 [validation.hpp](../../include/library/validation.hpp) 提供 isAdmin、isReader、validText、validPage、validList、inspectText、pageOffset。
- 数据层见 [odbc.hpp](../../src/server/infra/odbc.hpp)。所有写事务在变更前使用 auth::verifyWriter(connection, actor)，借阅先锁读者。写语句处理完行数或返回行后调用 finish() 检查后续结果。odbc::mapFailure(error, uniqueCode, referenceCode) 显式指定语境，未预期错误统一 500，提交未知单独捕获为 503。跨表写入不得吞掉触发器错误。改号后按原版本调用 invalidateAccount(id, previousVersion)，删除后用 invalidateAccount(id)。
- 模块目录为 books、readers、loans，对应类型词干 Book、Reader、Loan。服务端各自提供 book_handler.hpp、sql_book_store.hpp 等同类文件。SqlBookStore(config.database)，BookService(store)，BookHandler(service, auth)，registerRoutes(server) const。读者服务另注入 auth。模块 CMake 目标为 books_service、books_store、books_http 等。业务目标链接 library_domain，读者另用 auth_service。存储链接 server_infra 和 auth_store，接口链接 server_http 和模块业务目标。
- 客户端各模块 pages.hpp 在 desktop::books 等命名空间提供 QWidget* createPage(BusinessApi&, int navId, QWidget* parent)。管理员图书类别 1、书目及副本 2、读者类别 3、读者资料 4、借阅只读 5，读者目录 1、当前 2、历史 3、归还撤销 4。每次进入重建页面。模块以 target_sources(LibraryClient PRIVATE ...) 接入。使用 [BusinessApi](../../src/client/business_api.hpp) 的 get/post/put/remove/loadAll，owner 必须是回调实际依赖的页面或对话框。凭据和令牌不得出现在日志。保留对话框关闭保护，避免嵌套事件循环。
- [ListPage](../../src/client/list_page.hpp) 和 [Designer 源文件](../../src/client/list_page.ui) 提供筛选、操作条、记录表及分页。连接 reloadRequested(int) 后调用 refresh()，回调 display(result, render) 结束加载。按钮 kind 为 primary、secondary 或 danger，选择后才有效的 action 传 true。业务控件须有稳定 objectName，动态文本用纯文本。类别选择先 loadAll，失败时禁用依赖该数据的操作并允许重试。
- 测试放在 tests/模块目录并使用独立 CMakeLists.txt，按 TARGET 判断单端构建。每个模块的 http_cases.py 使用 [业务联调辅助](../../tests/business_support.py) 的 main("Books", exercise) 等，命令 pwsh -File tests/run_business.ps1 -Module Books -BuildDirectory build/swarm。脚本经私有管道读取自有测试环境凭据，自动在动态回环端口启动并停止当前构建的服务端。run.call(method,path,expected,body,key=...,code=...) 验证 OpenAPI。run.sql(statement) 仅操作自身标记库。测试不得依赖预先运行的测试顺序，不得清空样例、借阅历史或全库。
