# LibrarySystem 第一轮验证报告

**验证日期为 2026-12-26，环境为本机 Windows 11 x64。** 本轮可运行范围为独立服务端、Qt 连接检查窗口、HTTP 健康接口和 ODBC 只读探测。已执行数据库约束、回滚、并发及契约校验。尚无业务路由、正式登录界面或可提交的数据库备份。

[脱敏执行日志](evidence/round1_execution.txt)保留 CMake 配置、MSBuild、CTest、二进制依赖、SQL、HTTP、Qt 和契约验证输出。本机项目路径已替换为 [project]。复现步骤见[开发环境](../05_workflows/development_environment.md)，具体变更见[文件清单](../05_workflows/progress.md)。

## 1. 验证项目

| 编号 | 执行内容 | 结果和判定范围 |
| --- | --- | --- |
| BUILD-01 | MSVC x64，预设 msvc-x64 分别构建 Debug 与 Release。另从空构建目录和空头文件缓存重新配置 Release | 通过。两个配置均生成 LibraryServer.exe 和 LibraryClient.exe。新目录中 CMake 下载并核验两个固定版本头文件 |
| BUILD-02 | server-only、client-only 各自配置和编译 Release，检查 dumpbin /DEPENDENTS | 通过。服务端有 ODBC32.dll、WS2_32.dll，无 Qt。客户端有 Qt6Widgets、Qt6Network、Qt6Gui 和 Qt6Core，无直接 ODBC 依赖 |
| UNIT-01 | [健康服务替身](../../tests/health_service_test.cpp)先离线再在线，验证两次调用和返回状态 | 通过。无需启动 SQL 或 HTTP 服务 |
| UNIT-02 | [模块契约测试](../../tests/contracts_test.cpp)检查 Store 抽象、构造注入、查询类型隔离与事务所有权 | 通过。Debug、Release、独立服务端的 CTest 各 2/2。未链接具体业务实现 |
| ODBC-01 | 同一程序执行 --probe，读取 JSON 并执行 `SELECT DB_NAME(), CAST(1 AS int)` | 通过。Windows 身份登录，实际库名匹配并得到整数 1 |
| CFG-01 | 仅切换配置中的目标数据库，另给出非法端口 65536 | 通过。先匹配 master，再匹配 LibrarySystem_Test_R1。端口越界返回进程码 2 |
| HTTP-01 | [联调脚本](../../tests/smoke.ps1)启动双进程，核对监听进程、响应头、成功报文与窗口截图 | 通过。Release 用默认 127.0.0.1:18080，Debug 用临时回环端口。脚本与 Qt 两种请求均为 HTTP 200 |
| HTTP-02 | 使用不存在的库名、无服务端口及未注册的 /api/books | 通过。数据库连接失败返回 503，Qt 区分服务不可达。业务路径仍为 404。未停止数据库服务 |
| DB-01 | [创建专用测试库](../../tools/new_test_database.ps1)、执行结构与种子脚本，重复创建时检查保护，再执行[只读核查](../../database/scripts/03_verify.sql) | 通过。同名库拒绝创建。七表均不少于三条，三种状态齐全。并发检查前后的只读输出 SHA-256 相同 |
| DB-02 | [SQL 断言](../../tests/sql_constraints.sql)覆盖 12 个非法写入、批量录入、类别关联、逻辑撤销、失败回滚 | 通过。预期约束错误号匹配。模拟占用后插入不存在的读者，回滚后原册恢复可借 |
| DB-03 | [双连接测试](../../tests/database.ps1)中两位读者争用 BookID 3 的唯一副本 | 通过。观察到第二会话等待第一会话持有的 SQL 锁，首个更新命中 1 册、后者 0 册，仅生成一条在借 |
| DB-04 | 同一测试借阅上先执行归还，未提交时由另一连接尝试撤销 | 通过。观察到锁等待，归还命中 1 条、撤销 0 条，最终为 RETURNED，原副本已释放 |
| API-01 | [OpenAPI 校验](../../tests/verify_openapi.py)检查 3.1 文档、引用、示例、角色、需求号、服务声明和真实响应 | 通过。18 个路径、35 个操作、31 个 schema。338 次参数及报文示例校验（含复用响应），6 个非法示例被拒。两配置各两份真实 HTTP 报文符合契约 |
| DOC-01 | [一致性检查](../../tests/check_design.py)及 Mermaid Preview 本机渲染 | 通过。18 份 Markdown、209 个本地链接或图片引用、21 个唯一需求编号。ER、数据字典与实际库的 32 列、6 组外键一致。渲染结果见第 4 节 |

## 2. 客户端与 HTTP 证据

![默认 Release 客户端连接成功窗口](evidence/qt_ready.png)

图 1　Qt 窗口启动后向默认回环地址发出请求，显示服务响应和数据库查询结果。

另见[数据库不可用截图](evidence/qt_unavailable.png)和[服务未启动截图](evidence/qt_offline.png)。测试在真实 Windows Qt 窗口上调用显示和截图，检查窗口可见属性及响应分支，未模拟人工点击全部控件。客户端请求标记仅用于此次联调记录。

| 场景 | 观察到的结果 | Qt 冒烟进程码 |
| --- | --- | --- |
| 正常 | HTTP/1.1 200，`{"database":"up","status":"ok"}` | 0 |
| 不存在的数据库 | HTTP/1.1 503，status=degraded、database=down、error.code=DB_UNAVAILABLE | 3（预期） |
| 服务未启动 | 未获 HTTP 响应，显示“无法连接本机服务”和“未验证” | 4（预期） |

响应类型为 application/json，设置 Cache-Control: no-store。联调期间检查监听进程仅绑定 127.0.0.1。健康检查路由在服务端记录了两种请求来源的状态码，没有记录凭据或连接串。测试结束后只关闭由测试启动的应用进程。

## 3. 数据库证据

在已有的 `.\SQLEXPRESS` 实例中新建 `LibrarySystem_Test_R1` 数据库。SQL Server 版本 16.0.1000.6，ODBC 18.7.1.1。未删除或覆盖既有库。在 master 上执行环境与连接探测并从该连接发出新库创建指令，建表与种子写入仅在新库中执行。

| 基表 | 行数 | 关键样例 |
| --- | ---: | --- |
| Accounts | 4 | 一个管理员、三个读者账户，均禁用，摘要全空 |
| BookCategories | 3 | 计算机、文学、工程技术 |
| Books | 4 | 可空 ISBN、零副本书目 |
| BookCopies | 6 | BookID 1 有三册，CopyID 2 在借 |
| ReaderCategories | 3 | 本科生、研究生、教职工 |
| Readers | 3 | 三条虚构资料，读者编号 R001 至 R003 |
| Loans | 4 | 一条在借、两条归还、一条撤销，包含同册的历史与当前借阅 |

共 27 行。实库有 7 个主键、6 个外键、10 个 CHECK、4 个普通唯一约束及 3 个过滤唯一索引，另有 BookInventory 视图。四条书目的总数与可借数依次为 3/2、2/2、1/1、0/0。所有外键为 NO ACTION。

DB-03 和 DB-04 在独立库的两个 ODBC 连接上执行真实事务，日志记录会话 62 和 68 的锁等待。竞争请求中首先取得锁的一方被安排为胜者，没有做概率或吞吐量测试。仅清理并发测试自己新建且已归还的临时行，四条种子借阅均保留。回滚和测试写入可能产生标识列间隙。生产业务的撤销只允许更新状态。

## 4. 图和文档核查

使用本机 VS Code Mermaid Preview 2.2.2 的渲染程序在无头 Chrome 中实际解析、生成 SVG 并检查预览。三张图都收到 renderSuccess，未发现节点重叠。未在 VS Code 窗口中人工操作扩展。

| 来源 | 节点或实体 | 连线或关系 |
| --- | ---: | ---: |
| [功能图](../01_requirements/function_structure.mmd) | 17 | 20 |
| [业务模块图](../02_architecture/p018_modules.mmd) | 9 | 11 |
| [ER 图](../03_database/er_diagram.png) | 7 | 6 |

[三层架构图](../02_architecture/library_layers.drawio)已解析三页 XML 并核对文字与引用，未在 Draw.io 中逐页人工排版验收。Qt Designer 组件已部署，.ui 已经 uic 编译并由 Qt 客户端运行，未手工测试 Designer 编辑流程。

## 5. 工作区与 Git

操作前后按相对路径和 SHA-256 比对。原 25 个文件无缺失，19 个文件的内容、大小和修改时间保持不变，包括原始 main.cpp、.vscode/tasks.json、PPT 及根目录编译产物。6 个原文件按本轮需求更新，另新增 58 个工程文件。忽略规则实测覆盖构建缓存、本地连接文件、数据库备份和 Python 字节码。Git 当前无暂存、无提交、无远程仓库，本轮未推送。

## 6. 结论边界

本轮基础联通和数据库方案具备可复查证据。以下事项仍待后续工作。

- 登录与会话、权限控制、业务 CRUD、界面联动、数据库业务层读写均未实现。SQL 层竞争检查不能替代真实 HTTP 权限、用例及故障注入测试。
- 未验证跨主机部署、长期运行、容量或性能、提交途中断线的恢复流程。当前只监听本机。
- CMake 检测中可选的 Vulkan 头文件未找到，本机 Widgets 应用已正常构建启动。没有为此安装额外图形 SDK。
- 数据库样例满足本轮检查，尚未生成完整备份、恢复演练、最终课程报告或提交包。后续决策见[进度记录](../05_workflows/progress.md)。
