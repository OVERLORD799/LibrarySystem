# LibrarySystem 系统架构说明

[设计决策](design_decisions.md) · [三层图源码](layers.mmd) · [模块图](p018_modules.mmd) · [登录时序图](../05_workflows/auth_sequence.mmd) · [接口契约](../04_interfaces/module_interfaces.md)

## 1. 程序与部署范围

同一台 Windows 电脑上运行两个独立进程。`LibraryClient.exe` 使用 Qt Widgets 和 Qt Network，通过回环 HTTP/1.1 发送请求。`LibraryServer.exe` 是单体 C++ 服务，通过外部配置、Windows 集成身份和 ODBC Driver 18 访问 SQL Server Express 2022。

课程包另有短时运行的 Windows 启动器。它先校验配置和进程归属，要求服务以 `--require-schema` 只读预检本机数据库的结构版本、七张表及业务权限、关键列和库存视图，然后通过回环健康检查再启动客户端。停止操作只针对其拥有的服务。该机制不新增业务层或 HTTP 路由，普通 `--probe` 和匿名健康接口保持连接探测语义。见[部署说明](../07_delivery/deployment_guide.md)、[服务入口](../../src/server/main.cpp)与[空库复验](../06_testing/evidence/r5/qa/named/deployment.txt)。

R4 在 [R2-B 的健康检查、登录和退出](../06_testing/round2b_verification.md)基础上接入 33 项业务操作。[OpenAPI](../04_interfaces/openapi.yaml) 共列 19 条路径、36 项操作。以下数量按 HTTP 方法与路径的组合计算。

| 路由组 | 操作数 | 可用范围 |
| --- | ---: | --- |
| [health](../../src/server/health/health_handler.cpp) | 1 | 可匿名探测，提供令牌时先复核会话 |
| [auth](../../src/server/auth/auth_handler.cpp) | 2 | 登录、撤销当前会话。预置凭据的设置限本机，不提供注册接口 |
| [books](../../src/server/books/book_handler.cpp) | 16 | 类别和书目各 5 项，单书目副本列表与录入 2 项，单册详情与维护 3 项，统一批次 1 项。两种身份都可读取类别和书目，其余 12 项仅管理员可用 |
| [readers](../../src/server/readers/reader_handler.cpp) | 10 | 仅管理员可用，读者类别和资料各 5 项 |
| [loans](../../src/server/loans/loan_handler.cpp) | 7 | 读者本人查询、借书、归还和撤销共 5 项。管理员另有 2 项只读查询 |

![R4 客户端、服务端三层与数据库](../06_testing/evidence/swarm/diagrams/layers.png)

## 2. 从启动到退出

1. [服务端入口](../../src/server/main.cpp)读取[配置](../../config/server.example.json)，按模块构造具体 Store、Service 和 Handler，同时为认证服务注入密码组件和会话容器。五组 Handler 在监听前注册。`--probe` 只探测目标库，本机初始化命令单独执行，两者均不监听 HTTP。
2. [客户端入口](../../src/client/main.cpp)加载 QSS、图标和 [ClientController](../../src/client/client_controller.cpp)。[登录窗口](../../src/client/login_window.cpp)只收集凭据。[AuthApi](../../src/client/auth_api.cpp) 通过 [ApiClient](../../src/client/api_client.cpp) 异步请求登录。健康窗口仍供 `--smoke-test` 使用。
3. [AuthService](../../src/server/auth/auth_service.cpp) 调用 [SqlAuthStore](../../src/server/auth/sql_auth_store.cpp) 实现的账户查询接口，验证 Argon2id 凭据，重新核对账户状态及版本，再签发固定两小时的会话。密码验证期间不持有数据库连接或会话锁。签发后再次复核，失败时撤销该令牌。
4. 客户端在 [SessionContext](../../src/client/session_context.hpp) 中保存本次登录状态，按服务端返回的角色创建 [WorkspaceWindow](../../src/client/workspace_window.cpp)。管理员可进入四个资料管理页和借阅只读查询，读者可选书、查看当前及历史借阅、归还与撤销。`navigate` 每次进入业务页时重新创建页面，重新读取所需数据。
5. 业务页经 [BusinessApi](../../src/client/business_api.cpp) 对查询条件编码并附带 Bearer 令牌，复用 ApiClient 的异步网络请求。[公共路由入口](../../src/server/infra/business_http.cpp)检查请求、复核账户并取得 `Principal`。模块 Handler 转换输入，Service 校验角色和业务规则，再经 Store 抽象访问数据。写事务在同一连接上重新核对操作者身份和账户版本。
6. 登录后客户端每 15 秒或按用户操作发起健康检查。[OdbcHealthStore](../../src/server/infra/odbc_health_store.cpp) 只核对数据库名与常量查询。探测成功说明目标库可达，业务表和数据一致性另验。客户端区分服务离线、数据库故障、超时和身份失效。业务响应使用会话代次和 `QPointer` 隔离，避免旧回复写入新用户或已销毁的页面。
7. 主动退出先清本地身份，随后异步通知服务端。正常关窗先清本地会话，有令牌时异步尽力注销，收到回复即退出，另设 1500 毫秒定时器限制等待。服务端在 [SessionRegistry](../../src/server/auth/session_registry.cpp) 的同一互斥区内核对期限并移除有效会话，无须访问账户库。强制结束或网络中断时，未收到注销请求的会话仍按原到期时间失效。

## 3. 构建依赖和生命周期

| CMake 目标 | 职责和实际依赖 | 边界 |
| --- | --- | --- |
| LibraryClient | Qt Widgets、Network、Svg、Designer UI、QSS 和各业务页面 | 正式版无 Qt Test、ODBC、libsodium。仅独立测试构建启用 LIBRARY_UI_DRIVER |
| LibraryServer | 装配 server_http、auth_store、server_infra 与三个业务模块的 HTTP 和 Store 目标 | 无 Qt，配置和依赖在监听期间有效 |
| server_http | cpp-httplib、nlohmann/json、auth_service、health_service，含认证和健康 Handler | 提供公共报文处理、会话复核入口及错误转换 |
| books_http、readers_http、loans_http | 各模块 Handler 使用 server_http 及对应 Service | 解析、授权入口和结果转换，SQL 留在数据层 |
| auth_service、health_service、books_service、readers_service、loans_service | 依赖 library_domain 和注入的接口。readers_service 另用 auth_service，后者私有链接 libsodium | 无 Qt、HTTP、JSON、SQL、连接串和 ODBC 句柄 |
| books_store、readers_store、loans_store | 链接 server_infra 与 auth_store，使用参数绑定和事务内的身份复核 | 请求独占连接和语句，事务不跨请求 |
| auth_store、server_infra | 账户查询与条件激活、配置、本机输入、ODBC 和健康查询 | 业务 SQL 由各模块的具体 Store 维护 |
| library_domain、library_options | 公共类型、头文件路径、C++17 和 MSVC 编译选项 | 不链接运行时技术栈 |

定义见[根工程](../../CMakeLists.txt)、[客户端](../../src/client/CMakeLists.txt)、[服务端](../../src/server/CMakeLists.txt)、[图书](../../src/server/books/CMakeLists.txt)、[读者](../../src/server/readers/CMakeLists.txt)、[借阅](../../src/server/loans/CMakeLists.txt)和[测试目标](../../tests/CMakeLists.txt)。模块通过各自的子目录接入。集成树同时包含三个业务子目录。根目录练习 main.cpp 不编入任何目标。

## 4. 通信和数据访问边界

- 服务端只监听 `127.0.0.1`，默认端口 18080。4 个工作线程，最多 32 个排队任务，HTTP 读写超时各 5 秒。示例 ODBC 登录及语句超时均 4 秒，客户端单请求总期限 8 秒。客户端不跟随重定向，不走系统代理。
- [正文预算](../../src/server/infra/body_limits.hpp)仅对 `POST /api/copies/batch` 设置 655360 字节（640 KiB），其余操作均为 16384 字节（16 KiB）。[HTTP 适配](../../src/server/infra/http.cpp)在读取前检查 Content-Length，[读取逻辑](../../cmake/server_dependencies.cmake)按具体请求限制累计字节数，超限返回 413。副本批次另受合计 1 至 1000 册的业务限制。
- [ODBC 适配](../../src/server/infra/odbc.cpp)保留操作类型、SQLSTATE 和原生错误号。Store 按操作语境映射唯一冲突和外键冲突。连接不可用、查询超时和死锁分开识别，按[错误契约](../04_interfaces/error_codes.md)映射为 `503 DB_UNAVAILABLE`。未预期错误返回 `500 INTERNAL_ERROR`。提交结果未知时返回 `503 COMMIT_UNKNOWN`，客户端提示先查询最新记录，避免自动重试。原始 SQL、连接串和数据库诊断不进入响应。
- 分层、依赖与事务实例见 [P0-17](p017_layers.md)、[P0-18](p018_modules.md)、[三页 draw.io](library_layers.drawio)和[物理设计](../03_database/physical_design.md)。运行证据按[正式用例](../06_testing/test_cases.md)和[跨模块场景](../../tests/e2e/cases.md)分别核对。
