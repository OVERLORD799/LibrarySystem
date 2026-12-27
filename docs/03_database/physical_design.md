# SQL Server 2022 物理结构设计

## 1. 环境与部署边界

本机实例为 `.\SQLEXPRESS`，SQL Server 2022 Express x64。R2-B 记录的兼容级别为 160、默认排序规则为 `Chinese_PRC_CI_AS`，READ_COMMITTED_SNAPSHOT 关闭。沿用实例默认文件路径、文件组和增长配置，不改实例设置。中文用 nvarchar，角色、状态和 ISBN 使用二进制排序规则区分大小写，时间统一为 UTC datetime2(3)。

R2-C 至 R4 沿用 `round2b` 业务结构，无新增业务 DDL。下表四个独立库专供本轮业务写入测试。库名、结构版本和样例标记应同时匹配[测试基线](../../tests/baselines.json)。

| 测试模块 | 数据库 | LibrarySystemSchema | LibrarySystemFixture |
| --- | --- | --- | --- |
| Books | `LibrarySystem_Test_Books` | `round2b` | `business-books` |
| Readers | `LibrarySystem_Test_Readers` | `round2b` | `business-readers` |
| Loans | `LibrarySystem_Test_Loans` | `round2b` | `business-loans` |
| BusinessE2E | `LibrarySystem_Test_BusinessE2E` | `round2b` | `business-businesse2e` |

保护原有六库，禁止覆盖、清空或改作业务测试库。`LibrarySystem_Test_R1`、`LibrarySystem_Test_R2A`、`LibrarySystem_Test_R2A_Migration` 和原 `LibrarySystem_Test_R2B_Regression` 只读留存。`LibrarySystem_Dev`（`round2b-dev`）用于日常开发，`LibrarySystem_Test_Integration`（`round2b-integration`）保留认证回归用途。R5 对以上六库和四个业务专库均保留原用途。

**课程交付**。仅首次安装允许 [install.ps1](../../tools/release_database/install.ps1) 在不存在同名库时创建 `LibrarySystem`。用新库 GUID 绑定当前连接的会话上下文，经 [01](../../database/scripts/01_schema.sql) 和 [06](../../database/scripts/06_course.sql) 在同一外层事务中装入结构、正式管理员、十个读者及关联数据。最终扩展属性为 `LibrarySystemSchema=round2b`、`LibrarySystemRelease=course-r5`，无业务 DDL 变化。开发样例的 01a、02 和 05 路径不能用于正式库。备份为单一完整副本，启用校验和，独立恢复时按逻辑文件重定位，拒绝已存在目标。见[可复查结果](../06_testing/evidence/r5/recovery.txt)及[恢复说明](../07_delivery/database_restore_guide.md)。

**测试隔离**。`LibrarySystem_Test_R5_Activation` 专用 `activation-r5` 标识测试预置激活。在 `LibrarySystem_Test_R2A_Migration_R5` 从 v0.1.0 和模拟台账单独演练迁移。R5 业务回放只向指定的新隔离库写入，独立恢复副本先比对再操作。[测试记录](../06_testing/release_cases.md)单列结果。

### 1.1 全新安装

[建库入口](../../tools/new_test_database.ps1)只用于获准的全新库。业务专库须显式传入 `-Database` 和表中完整库名。脚本先连接 master 并检查重名，创建成功后才切换目标，复核 DB_NAME()。各安装阶段为独立事务，失败立即停止并保留现场。已有同名库先只读核对用途、所有者、结构、标记与数据，不重放安装，不重置标识。结构回归如需另建，须单独获准并用带后缀的新副本。

1. [01_schema.sql](../../database/scripts/01_schema.sql)只接受新空库，建立 7 表、视图、约束、索引、历史保护触发器和 `round2a` 版本标记。无账户和测试行。
2. [01a_admin.sql](../../database/scripts/01a_admin.sql)在 `round2a` 串行核对管理员，仅在没有管理员且预留名未被占用时插入一条禁用账户。已有管理员不更新，登录名冲突中止。`round2b` 拒绝重放。
3. [02_seed.sql](../../database/scripts/02_seed.sql)要求一条未激活预置管理员且其他表为空并未使用标识，写入虚构资料、禁用读者账户、借阅与规则，设置 `round2a-seed`。失败时保留已建立的管理员。结构回归副本到此为止，保留 37 列和空凭据断言。
4. Dev、Integration 与四个业务专库均继续执行 [05_auth_environment.sql](../../database/scripts/05_auth_environment.sql)。入口核对库名、`round2a`、`round2a-seed` 和未添加版本列的前提。事务内检查五个禁用且无摘要的账户、四名读者和八笔借阅等样例，增加 `Accounts.AccountVersion rowversion NOT NULL`，同步前两名读者的编号和登录名，设置 `round2b` 和各库专用标记。共 38 列，AccountVersion 由引擎自动写入，读为 8 字节不透明值。此时尚未激活账户。
5. [03_verify.sql](../../database/scripts/03_verify.sql)单独只读执行。对上述六个 `round2b` 库核对专用标记和版本列长度，检查样例数量、约束、库存与在借一致性、绑定账户、历史保护及筛选索引。登录名与读者编号差异只汇总。脚本使用固定样例时钟，核查结果仅反映该次检查范围。

**本机样例激活**由[认证 Store](../../src/server/auth/sql_auth_store.cpp)限定库名、版本、样例标记与身份，仅更新禁用且无摘要的指定账户。每个账户使用独立的 READ COMMITTED 事务，参数绑定写入 Argon2id 编码，恰好更新一行才提交。开发库使用[开发账户工具](../../tools/dev_accounts.ps1)，业务专库在初装后使用 [run_business.ps1](../../tests/run_business.ps1) 的 `-Module` 和 `-Suite setup`。模块名按表中大小写填写。激活范围为预置管理员及读者 `0001`、`读者乙`，其余两名样例保持禁用。各环境的本机凭据由[当前 Windows 用户的 DPAPI](../../tools/local_credentials.ps1)独立保护，已激活库丢失凭据文件时须恢复原文件，不生成替代密码。

**已激活专库复测**直接使用相应的 `-Module` 和 `-Suite http`，仅 BusinessE2E 另支持 `-Suite gui` 和 `-Suite review`。[测试入口](../../tests/business_support.py)在执行测试 SQL 前复核库名、版本、样例标记和版本列长度。发现不匹配或样例异常应先查明原因，保留已提交数据与历史。

### 1.2 有来源的 R1 升级（R2-A 历史演练）

[04_upgrade_r1_to_r2a.sql](../../database/scripts/04_upgrade_r1_to_r2a.sql)只接受 `LibrarySystem_Test_R2A_Migration` 开头且标记为 round1 的演练副本。与新装互斥，不能在 R1 原库上运行。先从本地 v0.1.0 读出旧结构和旧种子在新库重建。由同一连接提供两张临时表，字段类型及可执行模拟见[迁移测试](../../tests/migration.ps1)。

| 临时输入 | 必需列与来源 |
| --- | --- |
| #CategoryRules | ReaderCategoryID、CategoryName、MaxBorrowCount、BorrowPeriodDays、SourceNote。每个类别一条获确认的新规则 |
| #LoanEvidence | LoanID、ReaderID、CopyID、BorrowedAt、DueAt、ReaderCategorySnapshot、BorrowPeriodDaysSnapshot、SourceNote。每笔均须有可信账据，不得以今天的类别填充 |

升级须独占维护时段。在一笔事务中锁定旧资料、账户、类别、副本和借阅，核对一人一账户、占用状态、来源非空、业务键及覆盖范围。先加五列可空字段，按证据回填，再改为非空，检查全部旧行、创建索引和历史保护，最后更新版本。缺失来源、旧撤销时间不合规则、老账户缺失或任何约束失败都停下并回滚。已完成的版本拒绝重放。旧登录名与原凭据不改，老类别名称保留。

演练用独立定义的模拟台账，证明脚本能保留原有列并搬运提供的事实。原 R1 的真实借期并无可靠记录，不据此推断其历史。若将来处理真实数据，先备份验证恢复，书面核准来源并另行授权适用于该环境的发布脚本。没有依据的旧库继续保留原版只读档案，禁止补猜或冒用模拟台账。

## 2. 访问路径

每表的 int IDENTITY(1,1) 主键使用聚集索引，所有唯一约束另建非聚集唯一索引。标识值只作标识，回滚后可能跳号。过滤索引使用 SQL Server 要求的 SET 选项，详见脚本和[微软过滤索引说明](https://learn.microsoft.com/en-us/sql/relational-databases/indexes/create-filtered-indexes?view=sql-server-ver16)。

| 对象 | 键或过滤条件 | 目的 |
| --- | --- | --- |
| UQ_BookCategories_Name、UQ_ReaderCategories_Name | 各自 CategoryName | 限制类别重名，支持名称查找 |
| UQ_Readers_Number、UQ_Accounts_Login | ReaderNumber、LoginName | 精确查找唯一读者或账户 |
| UX_Books_ISBN | ISBN，过滤空值 | 允许无 ISBN，已录入值唯一 |
| UX_Accounts_Reader | ReaderID，过滤空值 | 每位读者最多一个账户，允许多个管理员 |
| UX_Loans_ActiveCopy | CopyID，仅 BORROWED | 从数据库层阻止同一册出现两条在借记录 |
| IX_Books_Category_Title | BookCategoryID, Title | 按类别过滤书目。当前书名、作者、ISBN 关键词采用 CHARINDEX 包含匹配 |
| IX_Readers_Category | ReaderCategoryID, ReaderID | 按类别列出读者，核对类别引用 |
| IX_BookCopies_Allocation | BookID, IsBorrowed, CopyID | 按书目和可借标志定位首册，支持动态库存聚合 |
| IX_Loans_ActiveReader | ReaderID，仅 BORROWED，非唯一 | 按读者计数，不扫描终态历史。额度由读者行锁保护 |
| IX_Loans_Reader_History | ReaderID, LoanID 降序，包含 CopyID、状态和三个时间 | 按读者倒序查询借阅 |
| IX_Loans_Copy_History | CopyID, LoanID 降序，包含 ReaderID、状态 | 通过副本查看历史，支持按书目联查 |

当前数据量不构成性能结论。包含式模糊匹配可能扫描数据。全库状态筛选暂不单建低选择性索引，后续根据真实计划和用量调整。

## 3. 事务与竞争

**事务归属**由业务用例决定。图书、读者写入由各自 SqlStore 封装完整事务，借阅由 [LoanService](../../src/server/loans/loan_service.cpp) 通过事务抽象协调多步操作。每笔事务使用独立的 [ODBC 连接](../../src/server/infra/odbc.cpp)，关闭自动提交，按 READ COMMITTED 执行。语句参数绑定，成功后提交，确定失败即回滚。

**身份复核**分两步。受保护请求先复核会话与账户。业务写事务再由 [verifyWriter](../../src/server/auth/sql_auth_store.cpp) 在同一连接上按账户主键取 HOLDLOCK，复核角色、读者绑定、启用状态及账户版本。图书和读者管理写入先复核管理员，借还撤销先取得读者行锁再复核本人，避免等待期间改号后仍能写入。读者身份来自会话，实际副本由服务端选择或从原记录读取。注销直接撤销有效的内存会话，无需访问账户表。

### 3.1 借出一册

1. 认证后检查读者角色与本人范围。[借阅事务](../../src/server/loans/sql_loan_store.cpp)按 ReaderID 在 Readers 主键取得 `UPDLOCK,HOLDLOCK,INDEX(PK_Readers)`，读 IsActive 和类别编号。读者改号和删除锁同一键。复核写入身份后，对当前类别主键用 HOLDLOCK 读名称、MaxBorrowCount、BorrowPeriodDays，直到事务结束，防止规则在借出途中变化。暂停新借时拒绝借出。
2. 仍持读者锁，执行 `SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=? AND LoanStatus='BORROWED'`。达到或超过上限即返回 BORROW_LIMIT_REACHED。即使两请求选择不同书目，后者也须等待前者提交并重新计数。降额不回写历史，逾期者在借仍占名额。
3. 按 BookID 对书目主键取 HOLDLOCK，书目不存在时返回 NOT_FOUND。以下条件更新必须仅得到 1 个 CopyID。零行表示无可借副本。ROWLOCK 仅是粒度提示，不跳过临时阻塞的最后一册。

```sql
DECLARE @chosen TABLE(CopyID int PRIMARY KEY);
;WITH Candidate AS (
    SELECT TOP (1) CopyID, IsBorrowed
    FROM dbo.BookCopies WITH (UPDLOCK, ROWLOCK)
    WHERE BookID = ? AND IsBorrowed = 0
    ORDER BY CopyID
)
UPDATE Candidate SET IsBorrowed=1 OUTPUT inserted.CopyID INTO @chosen;
SELECT CopyID FROM @chosen;
```

4. 占用成功后取得 `CONVERT(datetime2(3),SYSUTCDATETIME())`。LoanService 按该值加借期天数乘 24 小时计算 DueAt，同时写入 BorrowedAt、实际 CopyID、ReaderID、类别名和天数快照。数据库用 DATEDIFF_BIG 按毫秒核对时差。通过 `OUTPUT inserted.LoanID INTO @written` 回读借阅记录，核对副本已占用、主体和条款正确。冲突、写入失败或回读不符均回滚本次占用。确认提交后才报成功。

### 3.2 归还与逻辑撤销

沿用读者主键、账户、类别的锁定顺序，再按会话 ReaderID 和 LoanID 取得本人记录的 `XLOCK,ROWLOCK,HOLDLOCK,INDEX(PK_Loans)`。非本人返回 404，终态拒绝再次处理。暂停新借与降低额度不影响已有借阅的归还或限时撤销。拿到排他锁后再取数据库 UTC，用同一毫秒值判定和写入。以下为撤销条件写的核心片段，参数依次为可信时刻、本人标识和借阅标识。归还改写 ReturnedAt 与 RETURNED，仅去掉十分钟上限。存在 AFTER 触发器，SQL Server 的 OUTPUT 写入表变量。

```sql
DECLARE @now datetime2(3) = ?;
DECLARE @changed TABLE(LoanID int PRIMARY KEY);
UPDATE dbo.Loans SET LoanStatus='CANCELLED', CancelledAt=@now
OUTPUT inserted.LoanID INTO @changed
WHERE ReaderID=? AND LoanID=? AND LoanStatus='BORROWED'
  AND @now >= BorrowedAt AND DATEDIFF_BIG(millisecond,BorrowedAt,@now)<=600000;
```

通过 `@changed` 回读恰好一条记录，核对主体、原 CopyID、终态及时间后，才按原 CopyID 条件更新 `IsBorrowed=1` 为 0。再次联查确认只释放一册，否则整笔回滚。借出后 600000 毫秒可撤销，600001 毫秒只能归还。TR_Loans_PreserveHistory 对整组新旧行核查，只允许在借转归还或撤销，拒绝删行、终态变更或更改主体、时刻及快照。仅靠 CHECK 不能比较修改前后的值，因此引入这一触发器。应用身份不应授予 DDL 或清空表的能力。

### 3.3 跨表写与竞争风险

- **开户**由 [ReaderService](../../src/server/readers/reader_service.cpp) 预检类别和编号冲突，释放只读连接后调用 auth 派生密码摘要。[读者 Store](../../src/server/readers/sql_reader_store.cpp) 在写事务内复查类别，插入资料，获取实际 ReaderID，写入绑定且启用的 READER 账户。提交前联查读者编号和登录名，任一写入或唯一约束失败均回滚。
- **改号和删除**均先锁读者主键再锁绑定账户。改号同事务更新 ReaderNumber、LoginName，保留原 ReaderID 和密码摘要。提交后按旧版本撤销会话，保留改号后刚登录的新会话。删除时确认没有任何状态的借阅历史，依次删除账户、资料，提交后撤销该账户会话。
- **副本批次**由 [图书 Store](../../src/server/books/sql_book_store.cpp) 统一处理 GUI 数量录入与 CSV 导入。服务端校验位置、数量及合计 1 至 1000 册的限制。预览只查询书目，不预占、不写入。提交时重新校验，按去重 BookID 升序逐键锁定并核实存在，再按原记录顺序插入，回读核对数量、书目、位置及占用状态。整批只提交一次。新书与初始副本同事务。普通副本更新仅修改位置。
- **故障处理**保持短事务，避免持锁时读取 CSV、等待界面输入或持有会话互斥锁。历史联查、外键检查、批量写入或锁升级仍可能死锁。ODBC 记录操作类型、SQLSTATE 与原生错误号，按语境区分唯一冲突、引用冲突和内部错误。超时、死锁及连接故障对外统一为 DB_UNAVAILABLE。提交结果不明返回 COMMIT_UNKNOWN，先查询核对实际结果，不自动重放。详见[错误码](../04_interfaces/error_codes.md)。
- Windows 集成身份，测试配置只信任本机测试证书。部署应核验证书。建库和观察锁的权限与应用最小权限分开。参见[锁提示](https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table?view=sql-server-ver16)与[ODBC 选项](https://learn.microsoft.com/en-us/sql/connect/odbc/dsn-connection-string-attribute?view=sql-server-ver16)。

## 4. 验收边界

本轮使用 `pwsh -File tests/database.ps1 -Business` 在 BusinessE2E 专库执行[双连接 SQL 测试](../../tests/database.ps1)，与该库其他写入测试错开。入口按基线检查库名、版本、标记、样例账户和主键范围、库存一致性、占用情况以及观察锁等待所需的 `VIEW SERVER PERFORMANCE STATE` 权限。原结构回归库不可作为目标，`-Database` 仅供另行批准的全新带后缀回归副本使用。

[约束试写](../../tests/sql_constraints.sql)回滚。[竞争测试](../../tests/database.ps1)使用独立 SQL 会话观察实际锁等待，覆盖最后一册、同读者最后额度、归还与撤销两个方向。完整一轮应新增两条归还和一条撤销历史，库存与有效在借数复原，标识允许跳号。SQL 测试与[真实服务端并发请求](../../tests/loans/http_cases.py)、[跨模块 HTTP 场景](../../tests/e2e/http_cases.py)、[Qt 操作](../../tests/business_gui.py)分别取证，不互相替代。

此前两条归还的旧断言仅适用[R2-A 历史库](../06_testing/round2a_verification.md)。R2-B 增加撤销先提交、归还等锁后失败的方向，原始结果见[R2-B 验证](../06_testing/round2b_verification.md)。正式备份恢复另行验收。
