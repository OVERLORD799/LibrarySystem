# P0-17｜图书管理系统服务端分层与依赖管理

2026-12-27 · R4 已接入健康、认证、图书、读者与借阅的三层调用

**采用严格三层架构，在数据访问边界使用依赖倒置，通过构造函数注入具体实现。** 业务层规定自己需要的数据操作。运行时使用哪一种实现，由服务端启动代码或测试入口决定。

[三层图](layers.mmd) 展示 R4 请求路径。[可编辑的三层架构图](library_layers.drawio) 保留三页设计。第 1 页展示请求调用顺序，第 2 页演示借阅事务，第 3 页展示代码依赖与对象装配。模块划分见 [P0-18](p018_modules.md)，当前签名见[模块接口](../04_interfaces/module_interfaces.md)。

## 1. 已确认的系统边界

- 客户端和服务端是两个独立的 C++ 进程。Qt Widgets 客户端负责交互和展示，只向服务端发请求。
- 服务端使用 cpp-httplib，通信采用 HTTP/1.1 和 JSON。资源管理采用 REST 风格，归还采用 `POST /api/loans/{loanId}/return` 动作接口。两类业务入口遵守相同的身份校验、权限和事务规则。
- 服务端通过 ODBC Driver 18 连接 SQL Server Express。连接配置从服务端本地文件读取，客户端不持有数据库凭据。
- 前后端分离、程序三层和连接配置分别对应 NFR-002、NFR-003、NFR-004。课程没有指定依赖倒置、构造函数注入或具体框架，这些属于项目设计决策。

## 2. 每层的职责

| 位置 | 负责 | 边界 |
| --- | --- | --- |
| 接口层 | 解析请求、检查参数格式、从有效会话取得身份，把业务结果映射为 HTTP 状态与 JSON | 不直接调用数据访问实现，不以请求体里的读者编号代替登录身份 |
| 业务层 | 决定操作权限、执行借阅规则、确定一组写入是否必须共同提交 | 输入输出使用 C++ 业务类型，不引用 Qt、HTTP、JSON、SQL、连接串或 ODBC 句柄 |
| 数据层 | 实现业务层定义的数据访问接口，管理连接、执行参数化 SQL、映射结果、执行提交和回滚 | 返回事实与可识别的失败结果，不自行决定借阅政策，不构造 HTTP 响应 |

普通管理操作以新增图书类别为例。[BookHandler](../../src/server/books/book_handler.cpp) 注册 `POST /api/book-categories`，公共路由先复核管理员身份。Handler 将名称与 `Principal` 交给 [BookService::createBookCategory](../../src/server/books/book_service.cpp)。服务检查权限和名称，调用 [IBookStore](../../src/server/books/contracts.hpp) 的 `insertCategory`。运行时由 [SqlBookStore](../../src/server/books/sql_book_store.cpp) 执行参数化写入并返回实际类别。具体数据库实现依赖业务层声明的接口，业务层无须知道数据库驱动。

## 3. 启动与测试如何装配

以借阅为例，[借阅契约](../../src/server/loans/contracts.hpp)定义 `ILoanStore` 与 `ILoanTransaction`。`LoanService` 的构造函数接收 `ILoanStore&`，每次写操作通过 `begin(actor)` 取得独占的事务对象。

| 环境 | 谁负责创建对象 | 传给 LoanService 的实现 | 用途 |
| --- | --- | --- | --- |
| 正常运行 | [服务端入口](../../src/server/main.cpp) | SqlLoanStore | 创建 SqlLoanTransaction，连接真实数据库并执行事务 |
| 单元测试 | [借阅服务测试](../../tests/loans/loan_service_test.cpp) | 测试内的 Store | 检查无权限时未访问存储，通过 TestTransaction 模拟不可借或写入失败 |

启动入口先建立数据访问对象，再创建业务服务，最后将服务交给请求处理器。启动入口可以同时引用具体类型和抽象类型，只负责组装和生命周期管理。处理请求时不能绕过业务层。`httplib::Server` 在 Handler 之后构造。监听正常返回时先销毁 Server，再按构造逆序释放各 Handler 及其依赖。

无需全局单例或依赖注入框架。可以共享无请求状态的数据访问对象。每次借阅独立取得事务连接，禁止多个并发请求共用同一份可变事务状态。

## 4. 借阅示例与失败处理

P0-05 已确认书目与馆藏副本分离。读者选择书目 BookID，服务端自动分配一册可借副本，借阅记录必须关联实际借出的 CopyID。读者只能办理本人借阅。管理员可查询全体借阅记录，无代办或修改权限。撤销按逻辑删除处理，权限与状态规则见[业务模块设计](p018_modules.md)。

1. [LoanHandler](../../src/server/loans/loan_handler.cpp) 接收 `POST /api/loans`。请求体只允许 `bookId`。读者身份来自 [AuthService](../../src/server/auth/auth_service.cpp) 复核后的会话。
2. [LoanService::borrowBook](../../src/server/loans/loan_service.cpp) 通过 `writeLoan` 检查角色和目标编号，调用 `begin` 开始事务。[SqlLoanTransaction::lockReaderRule](../../src/server/loans/sql_loan_store.cpp) 先按读者主键加锁，再通过 `auth::verifyWriter` 复核账户版本和角色绑定，读取该读者当前类别。
3. 服务检查资格，只统计 `BORROWED` 记录，达到或超过额度即拒绝。`claimOneCopy` 核对书目存在，按 CopyID 顺序选取可借副本。数据层通过带条件的更新和 `OUTPUT` 取得实际 CopyID，恰好占用一册才返回。书目不存在和无库存分别报 `NOT_FOUND` 和 `NO_AVAILABLE_COPY`。
4. 服务用 `trustedUtcNow` 取得可信 UTC，按当前借期计算 DueAt，传入实际 CopyID、读者类别名和借期快照。`insertLoan` 返回写入的记录，业务层核对身份、书目、副本、时间、状态及快照。
5. 所有事务操作使用同一连接。业务层请求提交，数据层执行。只有确认提交成功才返回借阅结果。明确失败时回滚。提交结果未知时返回 `COMMIT_UNKNOWN`，先查记录和库存，避免重复借出。

归还与撤销共用 `closeLoan`。锁定读者和本人借阅后取时，`closeIfBorrowed` 再按本人、在借状态及动作条件更新。撤销以同一毫秒值核对含两端的十分钟窗口。服务核对终态和时间后，`releaseIfOccupied` 必须只释放原副本一册。任一步明确失败，终态和库存一起回滚。

## 5. 实现阶段的验收标准

| 检查 | 可观察的通过条件 |
| --- | --- |
| 分层依赖 | 业务层能单独编译和测试，无须链接 Qt、cpp-httplib、ODBC 或具体 SQL 实现 |
| 切换实现 | 测试入口注入实现 ILoanStore 的替身即可运行同一份业务逻辑，无需启动应用或连接数据库 |
| 权限隔离 | 模拟禁止借阅的身份，业务层拒绝操作，数据访问替身记录的写入次数为零 |
| 数据一致性 | 在测试库中让新增借阅记录失败，重新查询确认可借状态恢复且无新增记录 |
| 并发争用 | 两个符合条件的独立请求同时借最后一本书，正常数据库条件下恰好一个成功，只有一条新增有效借阅，且指向最后一册的 CopyID |
| 配置来源 | 只修改服务端本地连接配置并重启，实际连接目标随之切换，客户端无需改动 |

[R1](../06_testing/round1_verification.md) 验证两种 SQL 争用，[R2-A](../06_testing/round2a_verification.md) 增加同读者额度竞争，[R2-B](../06_testing/round2b_verification.md) 在独立副本补充撤销先提交的反向竞争。历史记录同时保留健康检查、配置切换及认证的实测范围。锁协议见[物理设计](../03_database/physical_design.md)。

R4 分开核对 [Service 单元测试](../../tests/loans/loan_service_test.cpp)、[直接 SQL 回归](../../tests/database.ps1)、[真实借阅接口与回滚](../../tests/loans/http_cases.py)、[HTTP 并发与锁等待](../../tests/loans/concurrency.py)和 [Qt 操作与查库](../../tests/business_gui.py)。各层的执行条件与结果见[正式用例](../06_testing/test_cases.md)。
