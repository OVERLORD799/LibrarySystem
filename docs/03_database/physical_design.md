# SQL Server 2022 物理结构设计

## 1. 环境与部署边界

本轮验证实例为本机 `.\SQLEXPRESS`，SQL Server 2022 Express x64，开发库 `LibrarySystem_Dev`、认证集成库 `LibrarySystem_Test_Integration` 和结构回归副本 `LibrarySystem_Test_R2B_Regression`。实测兼容级别 160、默认排序规则 `Chinese_PRC_CI_AS`，READ_COMMITTED_SNAPSHOT 关闭。沿用实例默认文件路径、文件组和增长配置，不改实例设置或现有库。中文用 nvarchar，角色、状态和 ISBN 使用二进制排序规则区分大小写，时间统一为 UTC datetime2(3)。

### 1.1 全新安装

[建库入口](../../tools/new_test_database.ps1)仅创建上列用途的全新库，回归副本允许另加受限英文数字及下划线后缀。原 R1、R2-A、迁移库只读，最终课程库未创建。先连接 master 并检查重名，创建成功后才切换目标，复核 DB_NAME()。各阶段为独立事务，失败立即停止，保留现场。严禁清空旧库后重跑。

1. [01_schema.sql](../../database/scripts/01_schema.sql)只接受新空库，建立 7 表、视图、约束、索引、历史保护触发器和 `round2a` 版本标记。无账户和测试行。
2. [01a_admin.sql](../../database/scripts/01a_admin.sql)串行核对是否已有管理员，仅在没有管理员且预留名未被占用时插入一条禁用账户。重复执行不更新任何账户。登录名冲突中止，不能提升现有账户权限。
3. [02_seed.sql](../../database/scripts/02_seed.sql)仅供测试。要求一条未激活预置管理员且其他表为空并未使用标识，写入虚构资料、禁用读者账户、借阅与规则。失败时保留已建立的管理员。标识可能已跳号，另用新名复现。`LibrarySystemFixture` 标记只用于识别可写的演练数据。
4. 仅 Dev 和 Integration 继续执行 [05_auth_environment.sql](../../database/scripts/05_auth_environment.sql)，在一笔事务中核对库名、round2a、round2a-seed、未激活账户及样例，增加 `Accounts.AccountVersion rowversion NOT NULL`，同步前两名读者的业务编号和登录名。版本变为 round2b，数据集分别为 round2b-dev、round2b-integration。结构回归副本保留 37 列和空凭据断言。
5. [03_verify.sql](../../database/scripts/03_verify.sql)只读核查。凭据通过[本机激活](../04_interfaces/authentication.md)写入。各账户单独使用 READ COMMITTED 事务，同一连接执行绑定更新，限定已核实环境、身份、角色、禁用且无摘要。确认仅一行后提交，未命中或抛错回滚。提交结果未知不自动重试。
6. 认证库 38 列，AccountVersion 由引擎自动写入，读为 8 字节不透明值。会话只在进程内保存签发版本，每次复核。R4 改号在同一连接锁定资料与账户，按 ReaderID 同改编号与登录名。冲突回滚，保留密码，提交后通知 auth 清理该账户。测试仅在 Integration 对固定样例改号并还原，旧会话仍失效。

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
| IX_Books_Category_Title | BookCategoryID, Title | 按类别过滤书目及书名前缀检索 |
| IX_Readers_Category | ReaderCategoryID, ReaderID | 按类别列出读者，核对类别引用 |
| IX_BookCopies_Allocation | BookID, IsBorrowed, CopyID | 按书目和可借标志定位首册，支持动态库存聚合 |
| IX_Loans_ActiveReader | ReaderID，仅 BORROWED，非唯一 | 按读者计数，不扫描终态历史。额度由读者行锁保护 |
| IX_Loans_Reader_History | ReaderID, LoanID 降序，包含 CopyID、状态和三个时间 | 按读者倒序查询借阅 |
| IX_Loans_Copy_History | CopyID, LoanID 降序，包含 ReaderID、状态 | 通过副本查看历史，支持按书目联查 |

当前数据量不构成性能结论。包含式模糊匹配可能扫描数据。全库状态筛选暂不单建低选择性索引，后续根据真实计划和用量调整。

## 3. 事务与竞争

**事务归属**。Service 划定事务，SqlStore 在请求专用的同一 ODBC 连接上关闭自动提交，按 READ COMMITTED 执行。语句用参数绑定，成功后请求提交，确定失败即回滚。业务层只持有事务抽象。归还与撤销的条件写入必须匹配读者身份、LoanID 和 BORROWED。禁止从客户端接受 ReaderID 或要释放的 CopyID。

### 3.1 借出一册

1. 认证后检查读者角色与本人范围。开启事务，按 ReaderID 在 Readers 主键取得 `UPDLOCK,HOLDLOCK,INDEX(PK_Readers)`，读 IsActive 和类别编号。读者写路径须锁同一键，不能各自选不同覆盖索引充当互斥锁。对当前类别用 HOLDLOCK 读名称、MaxBorrowCount、BorrowPeriodDays，直到事务结束，防止规则在借出途中变化。
2. 仍持读者锁，执行 `SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=? AND LoanStatus='BORROWED'`。达到或超过上限即返回 BORROW_LIMIT_REACHED。即使两请求选择不同书目，后者也须等待前者提交并重新计数。降额不回写历史，逾期者在借仍占名额。
3. 按 BookID 验证书目。以下条件更新必须仅得到 1 个 CopyID。零行表示无可借副本。ROWLOCK 仅是粒度提示，不跳过临时阻塞的最后一册。

```sql
;WITH Candidate AS (
    SELECT TOP (1) CopyID, IsBorrowed
    FROM dbo.BookCopies WITH (UPDLOCK, ROWLOCK)
    WHERE BookID = ? AND IsBorrowed = 0
    ORDER BY CopyID
)
UPDATE Candidate SET IsBorrowed=1 OUTPUT inserted.CopyID;
```

4. 取得一次 `CONVERT(datetime2(3),SYSUTCDATETIME())`。按该值加规则天数计算 DueAt，同时写入 BorrowedAt、实际 CopyID、ReaderID、类别名和天数快照。时差用 DATEDIFF_BIG 按毫秒核对，防止天界截断或整数乘法溢出。冲突、写入失败均回滚本次占用。确认提交后才报成功。

### 3.2 归还与逻辑撤销

先按同一读者主键顺序加锁，再按会话 ReaderID、LoanID 锁本人记录。终态拒绝，非本人不可见。勿以新借资格或额度阻止归还。等待锁后取一次数据库 UTC，用同一毫秒值判定和写入。以下为撤销条件写的核心片段，参数由 Store 绑定。归还改写 ReturnedAt 与 RETURNED，去掉窗口谓词。存在 AFTER 触发器，SQL Server 的 OUTPUT 应写入表变量。

```sql
DECLARE @now datetime2(3) = CONVERT(datetime2(3),SYSUTCDATETIME());
DECLARE @closed TABLE(CopyID int);
UPDATE dbo.Loans SET LoanStatus='CANCELLED', CancelledAt=@now
OUTPUT inserted.CopyID INTO @closed
WHERE ReaderID=? AND LoanID=? AND LoanStatus='BORROWED'
  AND @now BETWEEN BorrowedAt AND DATEADD(minute,10,BorrowedAt);
```

只有命中一行才按原 CopyID 条件更新 `IsBorrowed=1` 为 0，亦必须恰好一行。否则整笔回滚。借出后 600000 毫秒可撤销，600001 毫秒只能归还。TR_Loans_PreserveHistory 对整组新旧行核查，只允许在借转归还或撤销，拒绝删行、终态变更或更改主体、时刻及快照。仅靠 CHECK 不能比较修改前后的值，因此引入这一触发器。应用身份不授予 DDL 或清空表的能力。

### 3.3 跨表写与竞争风险

- 资料建档由认证模块先完成密码处理，读者 Store 用一个连接插入资料、取 ReaderID、写绑定账户。无历史删除按读者主键锁、查全部历史、删除账户、删除资料、确认提交、撤销内存会话的顺序执行。FK NO ACTION 为并发冲突破口的最后保障。认证会再次读库核实账户。
- GUI 和 CSV 共用批次。服务端核对记录数、各数量和累加值、位置。预览不做写入承诺。提交时按去重 BookID 升序逐键锁定并核实存在，再按原顺序创建各册并收集 CopyID，最后只提交一次。新书与首批副本同事务。预处理不依赖客户端校验。普通副本更新不碰 IsBorrowed。
- 不在持有数据库锁时读 CSV、等待界面输入或持有会话互斥锁。借出先读者、类别、在借数，再副本和新增借阅。终结先读者和本人借阅，再原副本。相同读者由首锁串行化。异读者的历史扫描、外键检查、批量写或锁升级仍可能死锁，不能宣称绝无死锁。保持短事务，失败先回滚，核实后才允许重新发起。提交期间断线返回 COMMIT_UNKNOWN，丢弃连接并先核对实际结果，不自动重放。
- Windows 集成身份，测试配置只信任本机测试证书。部署应核验证书。建库和观察锁的权限与应用最小权限分开。参见[锁提示](https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table?view=sql-server-ver16)与[ODBC 选项](https://learn.microsoft.com/en-us/sql/connect/odbc/dsn-connection-string-attribute?view=sql-server-ver16)。

## 4. 验收边界

[约束测试](../../tests/sql_constraints.sql)回滚试写。[双连接竞争](../../tests/database.ps1)实测最后一册、归还与撤销、同读者最后额度。R2-B 还测撤销先提交、归还等锁后失败。回归副本每轮保留两条归还和一条撤销历史，库存与有效在借数复原，标识允许跳号。此前两条归还的旧断言仅适用[R2-A 历史库](../06_testing/round2a_verification.md)。认证与竞争见[R2-B 验证](../06_testing/round2b_verification.md)。管理权限和正式备份恢复待后续验收。
