# 数据库逻辑结构设计

依据[实体关系图](er_diagram.mmd)建立七张 dbo 基表和一个只读聚合视图。字段顺序对应[建表脚本](../../database/scripts/01_schema.sql)。下列 PK 为主键，FK 为外键，UQ 为唯一约束，带条件的唯一规则另列。

## 1. 关系模式

| 关系 | 属性及键 | 其他候选键或条件唯一性 |
| --- | --- | --- |
| BookCategories | **BookCategoryID** PK, CategoryName | CategoryName UQ |
| Books | **BookID** PK, BookCategoryID FK, Title, Author, Publisher, ISBN | 非空 ISBN 唯一，允许多条无 ISBN 书目 |
| BookCopies | **CopyID** PK, BookID FK, ShelfLocation, IsBorrowed | 副本号即每册馆藏标识 |
| ReaderCategories | **ReaderCategoryID** PK, CategoryName | CategoryName UQ |
| Readers | **ReaderID** PK, ReaderCategoryID FK, ReaderNumber, DisplayName, IsActive | ReaderNumber UQ |
| Accounts | **AccountID** PK, LoginName, RoleCode, ReaderID FK, PasswordHash, IsEnabled | LoginName UQ，非空 ReaderID 唯一 |
| Loans | **LoanID** PK, ReaderID FK, CopyID FK, LoanStatus, BorrowedAt, ReturnedAt, CancelledAt | 同一 CopyID 在 BORROWED 子集中唯一 |

`BookInventory(BookID, TotalCopies, AvailableCopies)` 从 Books 左连接 BookCopies 聚合。总数统计非空 CopyID，可借数只统计未占用的实际副本。零副本书目也返回一行。库存没有第二份手工维护的数字。

## 2. 参照完整性与删除

所有外键均为 `NO ACTION`，无级联删除。API 层先给出可理解的关联提示，数据库外键处理并发窗口中的最终冲突。标识值不允许编辑，修改类别使用另一个有效的类别标识。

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
| 无记录 | 本人借书 | BORROWED | 占用一册，写入 BorrowedAt，两个终态时间为空 |
| BORROWED | 本人归还 | RETURNED | 仅写入 ReturnedAt，释放该记录的 CopyID |
| BORROWED | 本人撤销误借 | CANCELLED | 仅写入 CancelledAt，释放该记录的 CopyID，默认列表不显示 |
| RETURNED 或 CANCELLED | 再次归还或撤销 | 拒绝 | 原记录不变，禁止释放副本的新一轮占用 |

状态与时间的合法组合由 CHECK 保证。前后状态转换、操作者、撤销资格以及跨表一致性还需通过业务规则和事务保证。数据库不推断固定的撤销窗口。服务端在同一连接内按身份和原状态做条件更新，详见[物理设计](physical_design.md)。

## 4. 规范化分析

- **第一范式**。每行表示一个事实，每册占一行，多册不存为数组或逗号拼接列表。Author 按用于展示的署名文本处理，不支持按独立作者实体维护多对多关系。
- **第二范式**。各基表使用单列主键，无复合主键局部依赖。类别名、登录名及读者编号也各自唯一。
- **第三范式**。例如 CopyID 决定 BookID，BookID 决定书名与 ISBN，副本表只保留 BookID。LoanID 决定 CopyID，经副本即可取得 BookID，借阅表不重复保存书目及类别名称。读者角色由账户表达，读者类别名称只在类别表维护。采用上述业务依赖时，各基表的非键属性直接依赖本表键。
- **跨表派生状态**。IsBorrowed 可从在借记录推导，保留该标志是为满足 P0-17 的条件占用。它与借阅状态形成受控冗余。须共用事务，禁止通过普通副本编辑接口修改，并以[一致性检查](../../database/scripts/03_verify.sql)核对两侧。过滤唯一索引只约束在借数，不单独保证标志同步。

## 5. 查询映射

书目列表按 BookCategoryID 关联类别并连接库存视图。读者列表按 ReaderCategoryID 关联读者类别。借阅列表经 CopyID 关联副本、书目和图书类别，经 ReaderID 关联读者资料及读者类别。默认读者查询固定为当前身份并隐藏已撤销记录，管理员专用只读查询可覆盖全部状态。分页按唯一主键稳定排序。
