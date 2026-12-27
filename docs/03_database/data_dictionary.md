# 数据字典

本表沿用 R2-B 核对的 `round2b` 结构，覆盖 `dbo` 下七张表的 38 列。R2-C 至 R4 沿用同一业务结构，四个业务专库的样例标记见[物理设计](physical_design.md)。R2-A 对照库和原 R2-B 结构回归副本没有 AccountVersion，共 37 列。PK 为主键，FK 为外键，UQ 为唯一约束。IDENTITY 从 1 开始每次递增 1，允许跳号。nvarchar 的长度单位为 UTF-16 码元，varchar 仅存书号、枚举和编码后的摘要。smallint 业务取值为 1 至 32767，正数为业务要求，存储上限已由 P2-04 确认。服务端校验空白字符、长度和格式。

R5 未改列定义。正式库和干净恢复副本用 `LibrarySystemSchema=round2b`、`LibrarySystemRelease=course-r5` 两个库级扩展属性标识。没有测试样例标记。以下列定义和[恢复后的系统目录](../06_testing/evidence/r5/recovery.txt)逐项核对，SQL Server 物理类型 rowversion 在系统目录中以 timestamp 表示。各表初始行数见[清单](../07_delivery/release_manifest.md)。

## 1. BookCategories · 图书类别

| 字段 | SQL 类型 | 允许 NULL | 默认或生成方式 | 含义与约束 |
| --- | --- | --- | --- | --- |
| BookCategoryID | int | 否 | IDENTITY(1,1) | PK，类别标识 |
| CategoryName | nvarchar(60) | 否 | — | UQ，类别名称，去除两端空格后非空 |

## 2. Books · 书目

| 字段 | SQL 类型 | 允许 NULL | 默认或生成方式 | 含义与约束 |
| --- | --- | --- | --- | --- |
| BookID | int | 否 | IDENTITY(1,1) | PK，书目标识 |
| BookCategoryID | int | 否 | — | FK → BookCategories.BookCategoryID，所属图书类别 |
| Title | nvarchar(200) | 否 | — | 书名，去除两端空格后非空 |
| Author | nvarchar(120) | 否 | — | 署名，去除两端空格后非空 |
| Publisher | nvarchar(120) | 是 | — | 出版社，未知用 NULL，非空值不可全为空格 |
| ISBN | varchar(13) | 是 | — | 输入空串或纯空白先规范为 NULL。其余为不含分隔符的 10 位或 13 位书号，非 NULL 唯一。10 位尾位可为 X，只校验格式 |

## 3. BookCopies · 馆藏副本

| 字段 | SQL 类型 | 允许 NULL | 默认或生成方式 | 含义与约束 |
| --- | --- | --- | --- | --- |
| CopyID | int | 否 | IDENTITY(1,1) | PK，每一册的独立编号 |
| BookID | int | 否 | — | FK → Books.BookID，所属书目，不允许调换 |
| ShelfLocation | nvarchar(80) | 否 | — | 馆藏位置，去除两端空格后非空 |
| IsBorrowed | bit | 否 | 0 | 0 可借，1 已占用。只有借阅事务可切换，副本维护接口不接收该值 |

## 4. ReaderCategories · 读者类别

| 字段 | SQL 类型 | 允许 NULL | 默认或生成方式 | 含义与约束 |
| --- | --- | --- | --- | --- |
| ReaderCategoryID | int | 否 | IDENTITY(1,1) | PK，读者类别标识 |
| CategoryName | nvarchar(60) | 否 | — | UQ，类别名称，去除两端空格后非空 |
| MaxBorrowCount | smallint | 否 | — | 当前最多同时在借册数，大于 0。只计 BORROWED |
| BorrowPeriodDays | smallint | 否 | — | 当前借期天数，大于 0。新借时复制到借期快照 |

## 5. Readers · 读者资料

| 字段 | SQL 类型 | 允许 NULL | 默认或生成方式 | 含义与约束 |
| --- | --- | --- | --- | --- |
| ReaderID | int | 否 | IDENTITY(1,1) | PK，内部读者标识 |
| ReaderCategoryID | int | 否 | — | FK → ReaderCategories.ReaderCategoryID，所属读者类别 |
| ReaderNumber | nvarchar(32) | 否 | — | UQ，对外读者证编号，非空白，允许保留前导零 |
| DisplayName | nvarchar(80) | 否 | — | 读者姓名或显示名，非空白 |
| IsActive | bit | 否 | 1 | 是否可新增借阅。与账户能否登录分开管理 |

## 6. Accounts · 登录账户

| 字段 | SQL 类型 | 允许 NULL | 默认或生成方式 | 含义与约束 |
| --- | --- | --- | --- | --- |
| AccountID | int | 否 | IDENTITY(1,1) | PK，登录账户标识 |
| LoginName | nvarchar(64) | 否 | — | UQ，统一登录名，非空白。新读者与 ReaderNumber 同值，改号同事务同步，旧库差异只读报告 |
| RoleCode | varchar(6) | 否 | — | ADMIN 必须无 ReaderID，READER 必须绑定 ReaderID |
| ReaderID | int | 是 | — | FK → Readers.ReaderID，非 NULL 唯一。每位读者在提交时必须有且仅有一个 READER 账户 |
| PasswordHash | varchar(255) | 是 | — | 仅存 Argon2id 编码（含算法、参数及盐），不经 API 返回。启用时必填，初装样例禁用且为 NULL。本机样例激活限管理员及两名指定读者，业务开户单独生成摘要 |
| IsEnabled | bit | 否 | 0 | 0 禁用，1 可登录。默认禁用。业务建档成功且已设置合法摘要才显式启用 |
| AccountVersion | rowversion | 否 | SQL Server 自动生成 | 8 字节不透明版本，账户任何更新均变动。仅在服务端比对，不是时间，不经 API 返回 |

## 7. Loans · 借阅记录

| 字段 | SQL 类型 | 允许 NULL | 默认或生成方式 | 含义与约束 |
| --- | --- | --- | --- | --- |
| LoanID | int | 否 | IDENTITY(1,1) | PK，一次借阅事件的标识 |
| ReaderID | int | 否 | — | FK → Readers.ReaderID，由服务端身份取得 |
| CopyID | int | 否 | — | FK → BookCopies.CopyID，实际借出的副本。仅在 BORROWED 集合中唯一 |
| LoanStatus | varchar(9) | 否 | 'BORROWED' | BORROWED 在借、RETURNED 已归还、CANCELLED 已撤销 |
| BorrowedAt | datetime2(3) | 否 | SYSUTCDATETIME() | 借出时间，UTC |
| ReturnedAt | datetime2(3) | 是 | — | 仅已归还时必填，时间不得早于 BorrowedAt |
| CancelledAt | datetime2(3) | 是 | — | 仅已撤销时必填，时间差须在 0 至 600000 毫秒内，含两端 |
| DueAt | datetime2(3) | 否 | — | UTC，固定为 BorrowedAt 加本次借期快照天数，时间差按毫秒精确校验 |
| ReaderCategorySnapshot | nvarchar(60) | 否 | — | 借出时读者类别名称，非空白，历史列使用它 |
| BorrowPeriodDaysSnapshot | smallint | 否 | — | 借出时的类别借期，单位天，大于 0。借出后仅可读 |

## 8. BookInventory · 动态库存视图

| 字段 | SQL 类型 | 来源 |
| --- | --- | --- |
| BookID | int | Books.BookID，每条书目一行 |
| TotalCopies | int | 对实际存在的 CopyID 计数 |
| AvailableCopies | int | 对 IsBorrowed 为 0 的副本计数 |

视图不可用于手工写入库存。跨表一致性、外键与索引见[逻辑设计](logical_design.md)及[物理设计](physical_design.md)。脚本见[建表](../../database/scripts/01_schema.sql)、[导入样例](../../database/scripts/02_seed.sql)和[只读验证](../../database/scripts/03_verify.sql)。

## 9. 读模型与历史显示

| 来源 | C++ 与 JSON | 展示语义 |
| --- | --- | --- |
| ReaderCategories.CategoryName 经当前 Readers.ReaderCategoryID 关联 | currentReaderCategoryName | 当前读者类别，供资料页和历史对照 |
| Loans.ReaderCategorySnapshot | readerCategorySnapshot | 借阅列表的“借出时读者类别” |
| Loans.BorrowPeriodDaysSnapshot | borrowPeriodDaysSnapshot | 借出时借期（天），不重新套用现行规则 |
| Loans.DueAt | dueAt | 当次应还时刻，UTC 输出，界面按本地时区展示 |
| 查询时在借且可信 UTC 严格大于 DueAt | isOverdue | 逾期提示。恰好到期、已归还、已撤销均为 false，不持久化 |
| Books.Title、BookCategories.CategoryName、Readers.DisplayName | title、bookCategoryName、displayName | 动态显示当前书名、图书类别、姓名 |

借出时三个固定值、借出时间及主体由历史保护触发器禁止改写。[只读检查](../../database/scripts/03_verify.sql)使用固定样例时钟，[借阅查询](../../src/server/loans/sql_loan_store.cpp)运行时读取数据库 UTC。账户字段 IsEnabled 决定登录资格，资料字段 IsActive 只限制新增借阅。两小时会话仅在进程内，受保护业务复核账户版本。
