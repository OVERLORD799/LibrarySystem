# LibrarySystem 系统架构说明

[设计决策](design_decisions.md) · [三层图源码](layers.mmd) · [模块图](p018_modules.mmd) · [登录时序图](../05_workflows/auth_sequence.mmd) · [接口契约](../04_interfaces/module_interfaces.md)

## 1. R2-B 运行范围

两个独立进程在同一台 Windows 电脑运行。客户端只能请求本机 HTTP/1.1 服务。服务端通过外部配置和 Windows 集成身份连接 SQL Server Express。三个已注册操作为健康检查、登录、退出。管理员工作台和读者中心只开放首页、身份、状态刷新、页面导航和退出，五个管理模块尚未开放。

![认证三层调用](../06_testing/evidence/round2b/layers.png)

## 2. 从启动到退出

1. [服务端入口](../../src/server/main.cpp)读取配置，构造具体 Store、PasswordHasher、SessionRegistry 和业务服务，再构造 Handler 并注册路由。引用指向整个监听期间有效的对象。`--probe` 只探测目标库，初始化参数只走本机输入，不监听 HTTP。
2. [客户端入口](../../src/client/main.cpp)载入 QSS 和资源，创建 [ClientController](../../src/client/client_controller.cpp)。[LoginWindow](../../src/client/login_window.cpp)发出提交信号，不选角色。控制器调用 [AuthApi](../../src/client/auth_api.cpp) 编解码 JSON，[ApiClient](../../src/client/api_client.cpp) 复用一个 QNetworkAccessManager，异步完成后释放回复。`--smoke-test` 保留原健康窗口并复用相同网络客户端。
3. [AuthHandler](../../src/server/auth/auth_handler.cpp) 收窄请求字段并调用 [AuthService](../../src/server/auth/auth_service.cpp)。服务通过 IAuthStore 读取身份、调用密码组件并复核版本，进入互斥保护的会话容器签发令牌。具体 SQL 在 [SqlAuthStore](../../src/server/auth/sql_auth_store.cpp)。[认证说明](../04_interfaces/authentication.md)列出校验和异常顺序。
4. 控制器只接受结构和身份相符的响应。[SessionContext](../../src/client/session_context.hpp) 保存本次登录的内存状态。每次登录成功都创建新的 [WorkspaceWindow](../../src/client/workspace_window.cpp)，按角色选择导航项。QStackedWidget 切换首页和未开放说明页。退出先清理身份、隐藏并延迟释放旧窗口，旧异步响应不得改变新一代界面。
5. [HealthHandler](../../src/server/health/health_handler.cpp) 允许匿名探测。若传令牌则先经认证服务复核。HealthService 仅依赖 IHealthStore，[OdbcHealthStore](../../src/server/infra/odbc_health_store.cpp) 检查数据库名和常量查询。HTTP 200 表示探测成功，503 表示数据库不可用。无响应与无效会话分别处理。探测成功不能证明业务表齐备。

## 3. 构建依赖和生命周期

| CMake 目标 | 职责和实际依赖 | 边界 |
| --- | --- | --- |
| LibraryClient | Qt Widgets、Network、Svg、Designer UI 和 QSS | 正式版无 Qt Test、ODBC、libsodium。仅单独测试目录打开 LIBRARY_UI_DRIVER |
| LibraryServer | server_http、auth_store、server_infra，启动时完成构造注入 | 无 Qt，无静态数据库连接 |
| server_http | cpp-httplib、nlohmann/json、auth_service、health_service | 只处理 HTTP、JSON、状态映射及调用 Service |
| auth_service、health_service | library_domain、注入的 Store 抽象。仅 auth_service 私有使用 libsodium | 无网络类型、JSON、Qt、SQL、ODBC 句柄或连接串 |
| auth_store、server_infra | 认证查询和激活事务、配置、本机输入、ODBC、健康查询 | 独占连接与语句，事务不跨请求。业务 SQL 留在模块 Store |
| library_domain、library_options | 公共类型、头文件路径、C++17 和 MSVC 编译选项 | 不链接运行时技术栈 |

定义见[根工程](../../CMakeLists.txt)、[客户端目标](../../src/client/CMakeLists.txt)、[服务端目标](../../src/server/CMakeLists.txt)和[测试目标](../../tests/CMakeLists.txt)。根目录练习 main.cpp 保留且不编入任何目标。

## 4. 运行与后续边界

- 服务端只监听 `127.0.0.1`，默认端口 18080。4 个工作线程、32 个排队任务，HTTP 读写超时各 5 秒。示例 ODBC 登录及语句超时均 4 秒，客户端单请求总期限 8 秒。客户端不跟随重定向、不走系统代理。当前配置不适用远程访问。
- 普通请求上限 16384 字节。批次上限 655360 字节仅为[未来路径约定](../04_interfaces/api_conventions.md)。校验身份前先限制报文。User-Agent 只作健康检查日志分类。
- 业务模块和三层依赖见 [P0-17](p017_layers.md)、[P0-18](p018_modules.md)与[三页 draw.io](library_layers.drawio)。books、readers、loans 保留契约，尚未注册路由。将来读者开户、改号与清理身份需调用 auth。借阅写操作按[同连接事务和锁顺序](../03_database/physical_design.md)落地，管理员只能查询全部借阅。
