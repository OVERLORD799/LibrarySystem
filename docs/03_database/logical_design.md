# 数据库逻辑结构设计

依据[实体关系图](er_diagram.mmd)建立七张 dbo 基表和一个只读聚合视图。字段顺序对应[基础建表](../../database/scripts/01_schema.sql)和[认证库增量](../../database/scripts/05_auth_environment.sql)。下列 PK 为主键，FK 为外键，UQ 为唯一约束，带条件的唯一规则另列。

## 1. 关系模式

| 关系 | 属性及键 | 其他候选键或条件唯一性 |
| --- | --- | --- |
| BookCategories | **BookCategoryID** PK, CategoryName | CategoryName UQ |
| Books | **BookID** PK, BookCategoryID FK, Title, Author, Publisher, ISBN | 非空 ISBN 唯一，允许多条无 ISBN 书目 |
| BookCopies | **CopyID** PK, BookID FK, ShelfLocation, IsBorrowed | 副本号即每册馆藏标识 |
| ReaderCategories | **ReaderCategoryID** PK, CategoryName, MaxBorrowCount, BorrowPeriodDays | CategoryName UQ |
| Readers | **ReaderID** PK, ReaderCategoryID FK, ReaderNumber, DisplayName, IsActive | ReaderNumber UQ |
| Accounts | **AccountID** PK, LoginName, RoleCode, ReaderID FK, PasswordHash, IsEnabled, AccountVersion | LoginName UQ，非空 ReaderID 唯一 |
| Loans | **LoanID** PK, ReaderID FK, CopyID FK, LoanStatus, BorrowedAt, ReturnedAt, CancelledAt, DueAt, ReaderCategorySnapshot, BorrowPeriodDaysSnapshot | 同一 CopyID 在 BORROWED 子集中唯一 |

`BookInventory(BookID, TotalCopies, AvailableCopies)` 从 Books 左连接 BookCopies 聚合。总数统计非空 CopyID，可借数只统计未占用的实际副本。零副本书目也返回一行。库存没有第二份手工维护的数字。

## 2. 参照完整性与删除

所有外键均为 `NO ACTION`，无级联删除。删除读者时先查借阅历史，删除副本时先查占用状态。数据库外键阻止仍有引用的删除，包括已归还和已撤销记录引用的副本。服务端将此类关联冲突映射为 409 IN_USE。标识值不允许编辑，修改类别使用另一个有效的类别标识。

| 外键列 | 引用目标 | 试图删除被引用行时的策略 |
| --- | --- | --- |
| Books.BookCategoryID | BookCategories.BookCategoryID | 有书目则拒绝删除类别，可先重新分类 |
| BookCopies.BookID | Books.BookID | 有副本则拒绝删除书目。无历史的副本可先逐册移除 |
| Readers.ReaderCategoryID | ReaderCategories.ReaderCategoryID | 有读者则拒绝删除类别，可先重新分类 |
| Accounts.ReaderID | Readers.ReaderID | 无借阅历史的读者，业务层在同一事务中先移除其读者账户、再移除资料，提交后失效会话。管理员账户不参与 |
| Loans.ReaderID | Readers.ReaderID | 有任何借阅历史则保留资料，按需暂停新借权限 |
| Loans.CopyID | BookCopies.CopyID | 有任何借阅历史或正在占用则保留副本，不允许改绑书目 |

借阅接口的 DELETE 表示撤销误借，使用状态更新保留原行。业务接口不开放物理删除。历史对象的注销、馆藏报废等新流程没有加入本轮范围。

## 3. 状态及写入规则

| 原状态 | 动作 | 结果 | 时间约束及副本变化 |
| --- | --- | --- | --- |
| 无记录 | 本人借书 | BORROWED | 占用一册，写入借出与应还时刻、类别和借期快照，终态时间为空 |
| BORROWED | 本人归还 | RETURNED | 仅写入 ReturnedAt，释放该记录的 CopyID |
| BORROWED | 本人撤销误借 | CANCELLED | 可信 UTC 在借出后 0 至 10 分钟内（含两端），写入 CancelledAt，释放该记录的 CopyID，默认列表不显示 |
| RETURNED 或 CANCELLED | 再次归还或撤销 | 拒绝 | 原记录不变，禁止释放副本的新一轮占用 |

状态与时间的合法组合由 CHECK 保证。前后状态转换、操作者、撤销资格以及跨表一致性还需通过业务规则和事务保证。CHECK 限制时间差，历史触发器拒绝物理删除、非在借状态变更以及借出事实改写。服务端在同一连接内按身份和原状态做条件更新，详见[物理设计](physical_design.md)。

## 4. 规范化分析

- **第一范式**。每行表示一个事实，每册占一行，多册不存为数组或逗号拼接列表。Author 按用于展示的署名文本处理，不支持按独立作者实体维护多对多关系。
- **第二范式**。各基表使用单列主键，无复合主键局部依赖。类别名、登录名及读者编号也各自唯一。
- **第三范式与反例**。图书类别、读者类别、资料和账户按键拆分。CopyID 决定 BookID，BookID 决定书名与 ISBN。借阅经 CopyID 联查书目，不重复存标题或图书类别。当前类别决定当前借期，不能决定历史借期。借出时的类别和天数是事件事实，不能通过现有 ReaderID 还原。
- **受控冗余**。BorrowedAt 与 BorrowPeriodDaysSnapshot 共同决定 DueAt。按此函数依赖，保留 DueAt 的借阅关系不能笼统声称严格满足第三范式。项目要求固化应还时刻，以精确时差 CHECK 和历史保护触发器防止漂移。IsBorrowed 也能从有效借阅推导，保留它便于条件占用。筛选唯一索引只限制活跃条数，跨表标志仍靠同一事务及[一致性核查](../../database/scripts/03_verify.sql)。
- **1 对 1**。读者和账户通过非空 ReaderID 筛选唯一索引、角色检查和原子开通实现。管理员没有资料，所有读者资料在提交后都有账户。读者的登录名与业务编号在两个唯一域内保持同值。[改号事务](../../src/server/readers/sql_reader_store.cpp)同步更新两项，ReaderID、密码及借阅关联不变。提交后按原账户版本撤销旧会话。历史库差异仅报告。AccountVersion 是 SQL Server 自动生成的行版本，属于账户的并发元数据，不表示时间。

## 5. 查询映射

书目列表按 BookCategoryID 关联类别并连接库存视图。读者列表按 ReaderCategoryID 关联当前类别并联查登录名。借阅通过 CopyID、ReaderID 联查书名、图书类别、读者姓名和当前读者类别。历史类别和借期直接来自 Loans，同名歧义以[数据字典第 9 节](data_dictionary.md)为准。

默认读者查询条件为会话中的本人且非已撤销，可显式请求自己的撤销历史。管理员专用只读查询可覆盖全部状态。分页按唯一主键稳定排序。判断额度只统计 BORROWED，逾期用在借且查询时刻晚于 DueAt。改规则、改类别都不更改旧账。
