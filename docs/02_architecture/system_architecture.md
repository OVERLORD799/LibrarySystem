# LibrarySystem 系统架构说明

[决策索引](design_decisions.md) · [三层图源码](layers.mmd) · [模块图](p018_modules.mmd) · [业务流程](../05_workflows/business_flows.md)

## 1. 本轮实际运行路径

1. [LibraryClient](../../src/client/main.cpp) 由 Qt Widgets 和 [Designer 窗口](../../src/client/health_window.ui)构成。Qt Network 异步向 `127.0.0.1` 发出 HTTP/1.1 GET，不调用 ODBC，不持有数据库配置。启动时自动检查，用户可再次点击“重新检查”。
2. [服务端入口](../../src/server/main.cpp)加载外部配置，在本机回环地址监听。它按 Store、Service、Handler 的顺序装配对象。请求处理器和服务的生命周期覆盖整个监听过程。
3. [HealthHandler](../../src/server/health/health_handler.cpp) 调用 [HealthService](../../src/server/health/health_service.cpp)，将业务结果转换为 HTTP 200 或 503 及 JSON。服务只依赖 [IHealthStore](../../src/server/health/health_service.hpp)。
4. [OdbcHealthStore](../../src/server/infra/odbc_health_store.cpp) 每次检查单独申请环境、连接和语句句柄，验证 `SELECT DB_NAME(), CAST(1 AS int)` 结果及目标库，随后按逆序释放。错误日志只保留 SQLSTATE 和错误号。HTTP 响应不包含库名或连接串。

健康检查只证明执行这次查询成功。服务启动时无需数据库已经在线，数据库故障时服务仍能返回 503。客户端也能单独启动，在服务不在线时显示未连接。每个进程均可独立构建和运行。

## 2. 三层边界与目标

| CMake 目标 | 对应职责 | 可以依赖 | 不应依赖 |
| --- | --- | --- | --- |
| LibraryClient | 桌面界面、显示与网络请求 | Qt6::Widgets、Qt6::Network | 服务端内部类型、ODBC、SQL |
| LibraryServer | 读取配置、装配对象、监听与退出 | health_http、server_infra 及其公开依赖 | 客户端窗口 |
| health_http | 接口层 | cpp-httplib、nlohmann/json、health_service | ODBC 和具体 Store |
| health_service | 业务层 | library_domain、标准库、IHealthStore | HTTP 对象、ODBC、Qt |
| server_infra | 配置及数据访问实现 | library_domain、nlohmann/json、ODBC::ODBC | Qt、HTTP 处理逻辑 |
| library_domain | 编译用头文件及选项 | library_options、标准库 | 网络与数据库运行库 |

目标关系由[根 CMake](../../CMakeLists.txt)、[客户端 CMake](../../src/client/CMakeLists.txt)及[服务端 CMake](../../src/server/CMakeLists.txt)定义。根目录原有 main.cpp 不加入任何目标。业务服务只持有数据访问抽象引用，抽象由业务侧定义。当前健康检查作为技术示例独立放在 health 目录，不增加业务模块。

## 3. 业务模块评审范围

[分层设计与装配](p017_layers.md)、[模块和权限决策](p018_modules.md)、[三页 Draw.io 图](library_layers.drawio)、[Mermaid 模块图](p018_modules.mmd)相互配套。auth、books、readers、loans 已有 [C++ 接口约定](../04_interfaces/module_interfaces.md)。尚未注册认证、书目、读者或借阅路由。

- auth 提供可信身份和进程内固定两小时会话，停删账户失效。业务模块根据角色和数据归属授权。管理员不能办理借阅。
- books 统一处理 GUI 和 CSV 批次。readers 管理类别规则和资料，调用 auth 处理初始凭据，由读者 Store 在一个事务中创建资料与账户。两者不依赖 loans 的业务实现。
- loans 通过独占事务对象锁定读者并协调资格、额度、占用和借阅快照。跨表读写只使用同一连接。执行策略及删除边界见[物理设计](../03_database/physical_design.md)。
- infra 提供配置和 ODBC 技术能力。业务 SQL 后续由各模块的数据层维护。未引入容器框架、微服务、消息队列或连接池。

## 4. 运行边界

本轮默认端口 18080，服务端 4 个工作线程、最多 32 个排队任务。客户端请求超时 10 秒，示例数据库登录及语句超时均为 4 秒。均为联调配置，不构成吞吐或可用性承诺。请求中的客户端标记只用于区分本轮测试来源，不能作为授权依据。

服务端仅允许本机监听。若未来需要多机访问，须单独评审传输保护、身份和部署策略。当前未开放远程端口，也未修改防火墙、系统代理或 SQL Server 网络设置。

业务层禁止依赖 Qt、HTTP、JSON、SQL、数据库连接串和 ODBC 句柄。当前 `set_payload_max_length(16384)` 仅服务已注册的健康检查。跨书目设计拟单独限制 640 KiB，详见[容量推导](../04_interfaces/api_conventions.md)。当前未放宽全局限制、未注册业务 Handler。
