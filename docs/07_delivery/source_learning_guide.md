# 源码阅读指南

先从界面做一次操作，对照网络路径找到服务端注册点，再看事务和独立查询。完整源码在候选包的 `03_程序/项目源代码`。本文相对链接以工程仓库为准，指到文档和联调脚本的部分留在工程内部。

## 1　先找到两个入口

| 从哪里读 | 重点问题 |
| --- | --- |
| [启动器](../../tools/distribution/launcher.cpp) | 从程序目录定位配置、检查依赖，验证进程归属，追加 `--require-schema` 并启动本机两端 |
| [服务端 main](../../src/server/main.cpp) → [配置](../../src/server/infra/config.cpp) → [预检](../../src/server/infra/odbc_health_store.cpp) | 实例、库名、超时及端口来自哪里。为何单独探测连接通过仍可能被发布启动器拒绝 |
| [客户端 main](../../src/client/main.cpp) → [ClientController](../../src/client/client_controller.cpp) → [WorkspaceWindow](../../src/client/workspace_window.cpp) | 登录后如何按角色选择菜单，注销后怎样释放上一用户页面 |
| [业务请求](../../src/client/business_api.cpp) → [网络适配器](../../src/client/api_client.cpp) | 业务调用如何异步附加身份并处理过期。切换页面后旧网络响应为何不能回写新会话 |
| [API 契约](../04_interfaces/openapi.yaml) → [领域类型](../../include/library/domain.hpp) | 同一字段分别以 JSON、C++ 对象及 SQL 列出现。先对照 ID、可空值、分页和 UTC 时间 |

## 2　跟踪三条核心调用链

### 2.1　新增图书类别

1. 在[类别页面](../../src/client/books/pages.cpp)定位 `CategoryPage` 的新增入口和 `edit({})`。再读[表单](../../src/client/books/forms.cpp)的 `showCategoryForm` 和 `BookForm::submit`。此处拿到用户填写的类别名。
2. `BusinessApi::post` 请求 `POST /api/book-categories`。[BookHandler::registerRoutes](../../src/server/books/book_handler.cpp)处理请求和字段白名单。[BookService::createBookCategory](../../src/server/books/book_service.cpp)核对管理员和名称规范。
3. [SqlBookStore::insertCategory](../../src/server/books/sql_book_store.cpp)通过写入辅助函数开启事务，绑定文本，插入后读取同一作用域的真实主键。成功响应为 201。再次创建同名类别时，对照唯一约束与 409 的映射。
4. 配合[图书回归](../06_testing/evidence/r5/replay/books.txt)复核。将代码中的 `categoryName`、SQL 列 `CategoryName`、页面显示的名称逐一对应。

### 2.2　新建读者并同步开户

1. [ReaderPage::openEditor](../../src/client/readers/pages.cpp) → [ReaderEditor::populate、submit](../../src/client/readers/reader_editor.cpp)。`BusinessApi::loadAll` 按页读取类别，表单提交内部键。注意编号是字符串，前导零不可丢。
2. `POST /api/readers` → [ReaderHandler::registerRoutes](../../src/server/readers/reader_handler.cpp) → [ReaderService::createReader](../../src/server/readers/reader_service.cpp)。先校验资料，再检查类别和冲突。调用 [AuthService::hashInitialPassword](../../src/server/auth/auth_service.cpp) 在写事务外处理耗时步骤。
3. [SqlReaderStore::insertReaderWithAccount](../../src/server/readers/sql_reader_store.cpp) 在同一连接复核写入者、类别与唯一条件，使用 `OUTPUT inserted.ReaderID` 取回新键，再以编号作为登录名写入固定读者角色和绑定关系。回读成功后提交，失败时整体回滚。
4. 同文件的 `updateReader` 保留内部键与密码编码，改号同步更新两表。对照[读者回放](../06_testing/evidence/r5/replay/readers.txt)和[账户故障见证](../06_testing/evidence/r5/qa/final/api.txt)中的 QA-E01 看数据库结果。

### 2.3　借阅最后一册

1. [LoansPage::openRecord](../../src/client/loans/pages.cpp) 请求书目详情并确认。[LoanApi::submit](../../src/client/loans/loan_api.cpp) 向 `POST /api/loans` 提交书目键。读者身份来自会话。
2. [LoanHandler::registerRoutes](../../src/server/loans/loan_handler.cpp) → [LoanService::borrowBook 与 writeLoan](../../src/server/loans/loan_service.cpp)。读服务层时先忽略 SQL，列出这次借阅需要满足的条件。
3. [SqlLoanStore::begin 与 SqlLoanTransaction](../../src/server/loans/sql_loan_store.cpp) 在独立连接中开始事务。`lockReaderRule` 按读者主键加锁，`countBorrowed` 只统计在借。此处解释同一读者争最后一个额度时为什么要串行判断。
4. `claimOneCopy` 按实际副本号顺序选择并占用可用副本，取回 CopyID。`trustedUtcNow` 从 SQL Server 取得毫秒 UTC。服务层固定借出时的类别名、借期和应还时刻，`insertLoan` 插入，核对后才提交。
5. 反向读 `returnLoan` 和 `cancelLoan`。先锁读者及本人的借阅，再判断状态和时间。`closeIfBorrowed` 更新一次，`releaseIfOccupied` 释放原副本。观察[借阅回放](../06_testing/evidence/r5/replay/loans.txt)中两次真实等待和时限跨越，分别解释 201、409 和回滚。

## 3　再读三个容易遗漏的边界

- **身份复核。** [AuthService::login、authenticate、logout](../../src/server/auth/auth_service.cpp) 与 [SessionRegistry::issue、lookup、revokeActive](../../src/server/auth/session_registry.cpp)。数据库不可用时允许撤销现有会话。其他受保护业务继续要求身份复核。
- **批量导入。** [parseCsv](../../src/client/books/csv.cpp) → [showBatch](../../src/client/books/batch_dialog.cpp) → [BookService::batchCopies](../../src/server/books/book_service.cpp) → [SqlBookStore::processBatch](../../src/server/books/sql_book_store.cpp)。比较 `previewOnly` 两条路径，再查[每个路由的字节上限](../../src/server/infra/body_limits.hpp)。
- **提交与回滚。** [Statement 与 Transaction](../../src/server/infra/odbc.cpp) 负责类型绑定、提交、失败清理。提交确认丢失时先重新查询，避免自动重试导致重复借阅或批量新增。

最后把[实体关系](../06_testing/evidence/r5/preview/report-19.png)、[建表脚本](../../database/scripts/01_schema.sql)和[恢复后的结构清单](../06_testing/evidence/r5/database/schema.json)并排看。逐个解释主键、外键、过滤唯一索引和借阅历史触发器各自防住的错误。
