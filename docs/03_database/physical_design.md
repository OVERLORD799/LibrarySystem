# SQL Server 2022 物理结构设计

## 1. 环境与部署边界

本轮验证实例为本机 `.\SQLEXPRESS`，SQL Server 2022 Express x64，独立库 `LibrarySystem_Test_R1`。实测兼容级别 160、默认排序规则 `Chinese_PRC_CI_AS`，READ_COMMITTED_SNAPSHOT 关闭。沿用实例默认文件路径、文件组和增长配置，不改实例设置或现有库。中文用 nvarchar，角色、状态和 ISBN 使用二进制排序规则区分大小写，时间统一为 UTC datetime2(3)。

[初始化工具](../../tools/new_test_database.ps1)通过 Windows 身份验证连接 master，仅接受本机命名实例和特定前缀的新库名。同名即中止，建库成功切换上下文后才执行[结构脚本](../../database/scripts/01_schema.sql)和[种子脚本](../../database/scripts/02_seed.sql)。两批各自使用显式事务，出错回滚该批，保留新库供排查。结构脚本要求空库，种子脚本检查项目标记、已有行和标识列使用情况。勿对已有业务数据库执行。独立脚本和验证命令见[开发环境](../05_workflows/development_environment.md)。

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
| IX_Loans_Reader_History | ReaderID, LoanID 降序，包含 CopyID、状态和三个时间 | 按读者倒序查询借阅 |
| IX_Loans_Copy_History | CopyID, LoanID 降序，包含 ReaderID、状态 | 通过副本查看历史，支持按书目联查 |

当前数据量不构成性能结论。包含式模糊匹配可能扫描数据。全库状态筛选暂不单建低选择性索引，后续根据真实计划和用量调整。

## 3. 事务与竞争

**事务归属**。Service 划定事务，SqlStore 在请求专用的同一 ODBC 连接上关闭自动提交，按 READ COMMITTED 执行。语句用参数绑定，成功后请求提交，确定失败即回滚。业务层只持有事务抽象。归还与撤销的条件写入必须匹配读者身份、LoanID 和 BORROWED。禁止从客户端接受 ReaderID 或要释放的 CopyID。

### 3.1 借出一册

1. 校验读者角色，事务内核实读者状态和目标书目。持有必要读锁直至提交，防止资格并发变化。先检查读者，再操作副本。
2. 在目标书目中按 CopyID 顺序条件更新至多一册。例如下列参数化片段，实际事务测试见[双连接验证](../../tests/database.ps1)。

```sql
;WITH Candidate AS (
    SELECT TOP (1) CopyID, IsBorrowed
    FROM dbo.BookCopies WITH (UPDLOCK, ROWLOCK)
    WHERE BookID = ? AND IsBorrowed = 0
    ORDER BY CopyID
)
UPDATE Candidate SET IsBorrowed = 1 OUTPUT inserted.CopyID;
```

3. 仅取得一个实际 CopyID 时，写入指向该册的 BORROWED 记录。无结果表示没有可借副本。发生外键、唯一冲突或其他异常时回滚占用。
4. 两个会话争同一册时，后到者等前一事务结束再按条件判断。ROWLOCK 仅是锁粒度提示，正确性依靠条件写、同一事务和过滤唯一索引。未用跳过锁定行的方式将暂时被锁的副本误报为无库存。[锁提示参考](https://learn.microsoft.com/en-us/sql/t-sql/queries/hints-transact-sql-table?view=sql-server-ver16)

### 3.2 归还和撤销

先限定本人记录并锁定原借阅，校验在借状态及已确认的业务条件。归还时从条件更新取得原副本。

```sql
UPDATE dbo.Loans SET LoanStatus='RETURNED', ReturnedAt=SYSUTCDATETIME()
OUTPUT inserted.CopyID
WHERE LoanID=? AND ReaderID=? AND LoanStatus='BORROWED';
```

撤销时将目标状态改为 CANCELLED，时间列改为 CancelledAt。只有更新一条记录才可执行 `UPDATE dbo.BookCopies SET IsBorrowed=0 WHERE CopyID=? AND IsBorrowed=1`。第二步也必须恰好一行，否则回滚。两次请求只能有一次从 BORROWED 转换。账户、借阅和副本关联不得由请求体改写。

### 3.3 其他事务与失败

- 书目与首批副本整体提交，批量增加任一行失败即回滚。普通编辑只改书目信息或副本位置。
- 有历史时保留关联记录。无历史的读者删除与绑定账户清理同事务完成，登录资格的复核与会话失效由服务端负责。
- 死锁或锁超时先结束事务并检查回滚结果。提交期间断线时标记结果未知，丢弃该连接，引导用户先查记录。不得盲目重放写请求。
- 数据层用 Windows 集成身份。示例仅适用于本机测试，开启加密并信任本机测试证书。部署应使用受信任证书并关闭免校验选项。建库与观察锁使用的权限不代表应用账户应有的权限。连接关键字见[ODBC 文档](https://learn.microsoft.com/en-us/sql/connect/odbc/dsn-connection-string-attribute?view=sql-server-ver16)。

## 4. 检查与交付

以[只读核查脚本](../../database/scripts/03_verify.sql)检查各表行数、约束信任状态、在借唯一性、占用标志及关联结果。约束、回滚和并发均用测试库验证，详见[本轮验证报告](../06_testing/round1_verification.md)。本轮未实现业务写接口。课程交付前另做完整备份，在新库名和独立文件路径下恢复，再比对表结构、数据一致性及每表至少三行的要求。备份不进入 Git。
