# LibrarySystem R2-B 交付与验证

2026-12-27 · Windows 11 x64 · `feature/auth` · 待负责人独立审查

## 1. 交付摘要

**本机可以直接运行。** 正式 Release 客户端已通过 HTTP 访问独立服务端，使用真实 SQL Server 中的管理员和两名读者完成登录、身份展示、退出与切换。登录和两类主界面对应 FR-001、FR-007、FR-008。验收 **26 项 PASS，1 项 PARTIAL**。部分通过的是 AC-19，原因是两种目标分辨率在本机进行了窗口与缩放模拟，尚未由人工在两种真实屏幕上验收。

- [OpenAPI](../04_interfaces/openapi.yaml) 共 36 个操作，健康检查、登录和退出 3 个 implemented，其余 33 个 planned。FR-002 至 FR-006 仅有导航、数据结构、契约及相应测试设计。未开放管理、读者改号、借阅或 CSV 路由，页面没有虚构业务数据。
- 两套认证库均有 1 名可登录管理员、2 名可登录读者和 2 名禁用读者。独立回归副本保留 SQL 竞争历史。三个原库只读核查，未创建最终数据库、制作备份或提交课程材料。
- 建议先复测下节流程，检查账户版本策略、紧凑布局及离线注销语义。独立审查通过并取得新授权后，可进入 R2-C。本轮未合并认证分支。
- [脱敏执行摘录](evidence/round2b/execution.txt)按主题编号。复测日志及各次联调输出保存在本机 `build/verification/round2b/`，下文以 `V/` 简写。旧报告见 [R1](round1_verification.md) 和 [R2-A](round2a_verification.md)。

## 2. 快速启动与人工核对

### 本机已有开发环境

在当前 Windows 用户的 PowerShell 7 中执行下列命令。服务端在后台运行，确认健康检查成功后打开正式客户端。

```powershell
Set-Location 'C:\Users\39905\Desktop\projects\library_system'
./tools/start_local.ps1
./tools/dev_accounts.ps1 -CopyFor demo.admin
```

1. 账号填 `demo.admin`，可先输入错误密码确认提示。再将复制的密码粘贴到密码框，按 Enter。管理员工作台显示本人的账号、角色、连接状态、到期时间。左侧任选管理项，页面说明尚未开放，可返回首页。
2. 点左下角“退出登录”，等到“已安全退出登录”。在终端运行 `./tools/dev_accounts.ps1 -CopyFor '0001'`，以 `0001` 登录，确认前导零、读者导航及无管理入口。也可使用 `./tools/dev_accounts.ps1 -CopyFor '读者乙'`，登录名照填中文。**每个账号密码不同。** 用后清空剪贴板及历史，注意系统剪贴板同步。
3. 正常退出后关闭客户端，用 `./tools/start_local.ps1 -StopServer` 停止匹配的脚本实例。直接关窗只保证本机清理，远端注销以界面确认结果为准。中途停服时本地仍可退出，界面会说明远端未确认。
4. 本机测试结束时已关闭本轮程序。启动失败先查 `Get-Service 'MSSQL$SQLEXPRESS'`、18080 端口和[服务端配置](../../config/server.example.json)。脚本不会接管该端口上的未知进程。

| 运行对象 | 从项目根目录定位 | 使用方法 |
| --- | --- | --- |
| 服务端 | `build/msvc-x64/bin/Release/LibraryServer.exe` | 首先启动。可传 `--config config/server.example.json`。不传则读程序旁同名文件，另加 `--probe` 可只读检查后退出 |
| 客户端 | `build/msvc-x64/bin/Release/LibraryClient.exe` | 服务启动后运行。默认端口 18080，改端口需传 `--port` |
| 脚本 | [启动与停服](../../tools/start_local.ps1)、[开发账号](../../tools/dev_accounts.ps1) | 默认使用 Dev，客户端无数据库配置。用 `-ServerOnly` 只启动服务端 |
| 测试配置 | [integration.example.json](../../config/integration.example.json) | Integration 专用。自动化使用临时回环端口，不能用它替代 Dev 的私有凭据 |

### 首次安装与复测

**当前电脑无需重新初始化。** 新环境先按[可复现构建](../05_workflows/development_environment.md)准备软件和 Release。仅在相应库不存在时建库。`./tools/new_test_database.ps1 -Database LibrarySystem_Dev` 成功后运行 `./tools/dev_accounts.ps1 -Initialize`，一次准备管理员和两个读者。凭据仅由当前 Windows 用户的 DPAPI 保护，保存在忽略的 `secrets/dev.dpapi`。服务端收到私有输入后执行正式哈希和条件更新。需要自定初始密码时，在全新未激活库按环境说明选择非回显输入方式，不能通过重复激活覆盖已有凭据。

Integration 和回归库分别以相应名称调用同一个建库入口。Integration 首次运行 `./tests/run_integration.ps1 -Suite setup`，使用独立的 `secrets/integration.dpapi`。现有集成库重复运行跳过首次激活，验证不可覆盖。若文件丢失，保留旧库并寻找原私有文件，安装助手不会为已激活账户生成替代密码。

```powershell
# 本机现有产物可直接复测。前一项操作正式窗口，后一项使用独立集成库。
./tests/release_desktop.ps1
./tests/run_integration.ps1 -Suite all
```

这两项均需可交互桌面。实测使用私有输入管道和 Windows 自动化控件直接输入，未改动用户剪贴板。复制后手工粘贴、非回显控制台输入留待人工核对。自动化输入期间不要切换测试窗口。集成套件会临时改号、停启再还原固定样例，行版本会变动，同一库不要并行运行两套写测试。下文列出完整构建与验证命令。

## 3. 真实界面

以下由 [Qt Test 驱动](../../tests/gui_driver.cpp)在 Windows 平台运行同一套窗口、资源、网络与真实服务端，通过 `QWidget::grab` 截取应用内容区。图片取自 `V/Release/all/f72e435763/` 下的 flow、expiry、timeout、1366_1.50 和 1920_1.00 目录。已核对 13 张截图与运行输出逐字节一致。正式版另由 [Windows UI Automation](../../tests/release_desktop.ps1)操作并核实，正式程序不链接 Qt Test。

### 登录与失败重试

![登录窗口，焦点位于账号](evidence/round2b/login.png)

![错误密码后保留账号，清空并聚焦密码框](evidence/round2b/login_failed.png)

### 两种角色的主页

![管理员工作台及左侧四个管理入口和借阅只读入口](evidence/round2b/admin.png)

![读者中心，只显示借阅相关导航](evidence/round2b/reader.png)

### 两种可区分的故障

![服务端未运行，提示先启动服务端](evidence/round2b/offline.png)

![服务可达，目标数据库不可用](evidence/round2b/database.png)

更多实测图可查看[加载及禁用](evidence/round2b/loading.png)、[超时](evidence/round2b/timeout.png)、[离线退出](evidence/round2b/local_logout.png)、[重启后失效](evidence/round2b/invalidated.png)、[到期](evidence/round2b/expired.png)、[紧凑窗口](evidence/round2b/reader_compact.png)和[预留页面](evidence/round2b/admin_planned.png)。加载、超时和到期用独立服务进程控制延迟或时间，未更改系统时钟。

## 4. 一次登录如何走完三层

以开发读者 `0001` 为例。用户只输入登录名和密码。服务端返回账户 2、角色 READER 和读者 1。客户端据此选择读者中心，不能通过表单指定角色。

| 步骤 | 文件与实际调用 | 传递的数据和边界 |
| --- | --- | --- |
| 装配 | [服务端 main.cpp](../../src/server/main.cpp) 的 run → http::configure、HealthHandler::registerRoutes、AuthHandler::registerRoutes | 先构造 SqlAuthStore、PasswordHasher 与 SessionRegistry，再传给 AuthService，最后把服务交给 Handler。局部对象覆盖监听生命周期 |
| 等待输入 | [login_window.ui](../../src/client/login_window.ui) → [LoginWindow::submit](../../src/client/login_window.cpp) | 检查空值、关闭显密、禁用重复提交并发出 submitted。发出后清空密码 |
| 发请求 | [ClientController::login](../../src/client/client_controller.cpp) → [AuthApi::login](../../src/client/auth_api.cpp) → [ApiClient::post / track](../../src/client/api_client.cpp) | 只序列化 loginName、password。QNetworkAccessManager 异步 POST，不跟随重定向。8 秒总期限。完成后 deleteLater |
| 接口层 | [AuthHandler::login](../../src/server/auth/auth_handler.cpp) → parseCredentials | 对 `POST /api/auth/login` 检查媒体、字段、类型、重复键与额外身份字段，再把 Credentials 交给业务层 |
| 业务层 | [AuthService::login](../../src/server/auth/auth_service.cpp) → [IAuthStore::findByLogin](../../src/server/auth/contracts.hpp) | 抽象从构造函数注入。只使用领域对象，区分查无账户和数据访问失败 |
| 数据层 | [SqlAuthStore::findByLogin / find](../../src/server/auth/sql_auth_store.cpp) → [odbc::Statement::bindText / execute / next](../../src/server/infra/odbc.cpp) | 宽字符绑定 SQL 占位符，SQL Server 联查 Accounts 与 Readers，读取角色、可空绑定、启用状态、摘要与行版本。返回前释放连接 |
| 校验 | [PasswordHasher::validEncoding / verify](../../src/server/auth/password_hasher.cpp) → IAuthStore::findById | 真实验证完成后重读身份和版本，若哈希期间发生状态变化，不签发旧身份 |
| 签发与复核 | [SessionRegistry::issue / lookup](../../src/server/auth/session_registry.cpp) → AuthService::authenticate | 发放随机令牌后先查容器、查库、再查容器。签发后的复核不通过即撤销。查库、哈希期间不占会话锁 |
| 返回 | AuthHandler::login → AuthApi 中的 decodeSession → [SessionContext::start](../../src/client/session_context.hpp) | 200 含 accessToken、tokenType、expiresAt、accountId、role、readerId，管理员绑定必须为 null。失败经[错误映射](../../src/server/infra/http.cpp)统一转换 |
| 显示 | ClientController 的回调创建 [WorkspaceWindow](../../src/client/workspace_window.cpp)，调用 refresh 与 checkExpiry | 立即及每 15 秒携令牌检查健康，按绝对到期时刻决定是否返回登录。注销先清除身份并递增请求代次，迟到回调不能覆盖新用户 |

[可编辑的 Mermaid 时序图](../05_workflows/auth_sequence.mmd) · [会话状态](../05_workflows/session_state.mmd) · [分层图](../02_architecture/layers.mmd) · [完整认证说明](../04_interfaces/authentication.md)

![一次登录的请求、验证、复核与返回](evidence/round2b/auth_sequence.png)

## 5. 数据库、账户与实际密码成本

### 环境与数据

安装和测试均在本机 `.\SQLEXPRESS` 完成。下表是本轮最后一次只读核对的状态。行数为七表合计。历史差异按二进制精确比较 LoginName 与 ReaderNumber，仅汇总数量。

| 数据库 | 用途 | 七表行数 / 借阅 | 账户数 / 启用 | 编号差异 | 本轮操作 |
| --- | --- | --- | --- | --- | --- |
| LibrarySystem_Test_R1 | R1 基线 | 27 / 4 | 4 / 0 | 3 | 只读 |
| LibrarySystem_Test_R2A | R2-A 回归结果 | 42 / 12 | 5 / 0 | 0 | 只读 |
| LibrarySystem_Test_R2A_Migration | 升级演练结果 | 27 / 4 | 4 / 0 | 3 | 只读，不做历史纠偏 |
| LibrarySystem_Dev | 日常使用 | 38 / 8 | 5 / 3 | 0 | 本轮新建、激活、登录和桌面验证 |
| LibrarySystem_Test_Integration | 认证自动化 | 38 / 8 | 5 / 3 | 0 | 本轮新建、并发激活与状态变化测试 |
| LibrarySystem_Test_R2B_Regression | 结构与锁竞争副本 | 50 / 20 | 5 / 0 | 0 | 新建，四次完整运行各保留 3 条历史 |
| LibrarySystem | 课程交付 | — | — | — | 未创建 |

两套认证库的 [ER 图](evidence/round2b/er_diagram.png)、[数据字典](../03_database/data_dictionary.md)与元数据匹配。7 表、38 列、7 主键、6 条 NO ACTION 外键、15 个 CHECK、20 个索引、1 个视图和 1 个历史保护触发器。回归副本保留 37 列、全禁用与空摘要断言。安装入口对 3 个历史库及最终库拒绝请求，对本轮三个同名库也拒绝重建。重放结构、种子、认证增量分别触发预期错误 51001、51003 和 51200。初装后在种子脚本中明确按 ReaderID 排序。已核对重放保护，并将最终读者插入语句的目标改为 SQL 会话内的表变量做独立验证。按实际角色列的排序规则，三个新库的四组读者映射均与账户 2 至 5 一致，结果见 `V/seed_projection.log`。未用最终排序版本重新建库。

### P2 和审查修正

| 决策 | 落地与实测 |
| --- | --- |
| P2-01 / FIX-01 | 两库均激活 `demo.admin`、`0001`、`读者乙`，保留禁用的 R003、R004。6 份随机输入分别生成，在内存中核对互异。Dev 首次退出码均为 0，重复均为 5。Integration 空输入不写，两个初始化进程只有一个成功，退出码 0 和 5。未授权样例拒绝 |
| P2-02 | SQL Server 维护 Accounts.AccountVersion。改号同事务更新 ReaderNumber 与 LoginName。Integration 冲突回滚，成功后改回原编号，原密码仍可用、ReaderID 和借阅历史未变，两代令牌都失效。仅验证 SQL、认证能力与 R4 契约 |
| P2-03 | 已开放的三条路径均限制 16384 字节。Content-Length 与分块传输分别验证登录 16383、16384 字节成功，三路径 16385 均 413。655360 字节仅留给未来批次，最多 1000 册。批次路由实测 404 |
| P2-04 | 三个规则字段按正 smallint 设计。1、32767 可写后回滚，数量上限 32768 实际触发 SQL Server 220。零、负数、NULL 等由约束回归覆盖 |
| P2-05 / FIX-03 | READ COMMITTED，单连接事务。DB-11A 新增书目 1 的 600 册和书目 4 的 400 册，核对数量和库存后主动回滚，意外异常直接失败。DB-11B 先确认有效首行，再要求第二行的指定外键失败 547，两次均无残留 |
| P2-05 / FIX-04 | 最后一册、最后额度、归还先行、撤销先行均观察到第二连接 LCK 等待。最终一轮连接 55 与 56，各组成功数 1 和 0。反向竞争在借后 30 秒撤销，读者 3、副本 6、CANCELLED 保留，库存 1/1，释放一次 |
| P2-06 / FIX-02 | Dev 和 Integration 各有不同数据集标识与私有凭据。认证前后逐行比较 Loans、BookCopies、BookInventory。回归副本借阅记录按 8 → 11 → 14 → 17 → 20 增长，不删历史。最终检查应用 SQL 连接为零 |

### 性能、约束与风险

本机有 24 个逻辑处理器和约 127.37 GiB 内存。服务端固定 4 个工作线程、32 个排队任务。使用 [libsodium 1.0.23](https://download.libsodium.org/libsodium/releases/libsodium-1.0.23-msvc.zip) 的 [Argon2id 密码接口](https://doc.libsodium.org/password_hashing/default_phf)，MODERATE 成本为 3 次、256 MiB，4 次同时派生的工作内存预算约 1 GiB，另有进程开销。完整编码长 98 字节，包含成本和独立盐。未使用低成本测试参数。归档 45,514,908 字节，按官方公钥校验独立签名和签名注释，CMake 对缓存与下载均核对固定 SHA-256，见[来源和 ISC 许可证](../05_workflows/development_environment.md)。

| 操作 | Debug | Release |
| --- | --- | --- |
| 库内 7 次验证，最小 / 中位 / 最大，毫秒 | 240.379 / 244.641 / 249.071 | 247.002 / 252.103 / 253.070 |
| 6 次串行完整 HTTP 登录中位，毫秒 | 350.9 | 328.1 |
| 4 次并发完整 HTTP 登录总墙钟，毫秒 | 411.2 | 367.1 |

两轮均取得 10 个不同的令牌，逐个注销后无遗留数据库连接。上述值只描述本机样本。每次登录实际包含多次账户复核与网络往返。令牌来自 32 字节随机数，仅在进程内存在，固定两小时、不自动续期。7,199,999 毫秒有效，7,200,000 和 7,200,001 毫秒拒绝。账户删除用 Store 替身验证，停启和改号另用真实数据库验证。

本地 HTTP 未加密，限可信本机。直接关窗、网络异常或响应丢失无法保证远端立即注销，残留会话最长持续到固定到期点，重启全部失效。当前只接受本版密码成本，未来变更需先设计兼容方案。未人为引发系统级随机源、内存耗尽或提交结果未知故障，相关分支仅审阅。未做跨机器部署或完整备份恢复。

## 6. 测试执行、计数与验收

### 6.1 执行入口

在 PowerShell 7 使用本机 Build Tools 所带 CMake 和现有校验依赖。以下为复测命令。本轮全新目录为 `V/repro`，再次复现时请选择一个不存在的目录。主目录、单目标、全新目录共用已验证的依赖缓存，未模拟空机器下载安装全部 SDK。

```powershell
$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
$env:Path = "$vs\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;" + $env:Path
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = (Resolve-Path build/verification/openapi_tool).Path
$env:NODE_PATH = "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules"
$logs = 'build/verification/round2b'
cmake --preset msvc-x64
cmake --build --preset debug --parallel 8
ctest --preset debug -V
cmake --build --preset release --parallel 8
ctest --preset release -V
cmake --preset client-only
cmake --build --preset client-only --parallel 8
cmake --preset server-only
cmake --build --preset server-only --parallel 8
ctest --test-dir build/server-only -C Release --output-on-failure
cmake --preset msvc-x64 -B "$logs/repro"
cmake --build "$logs/repro" --config Release --parallel 8
ctest --test-dir "$logs/repro" -C Release --output-on-failure
cmake --preset client-only -B "$logs/gui" -DLIBRARY_UI_DRIVER=ON
cmake --build "$logs/gui" --config Release --parallel 6
```

运行默认端口测试前退出手工启动的服务。`tests/database.ps1` 会在隔离回归库保留新历史，单纯审查结果时可只读证据。

```powershell
./tests/smoke.ps1 -Configuration Debug
./tests/smoke.ps1 -Configuration Release -UseBundledDefaults
./tests/release_desktop.ps1
./tests/run_integration.ps1 -Suite dev -BuildDirectory "$logs/repro"
./tests/run_integration.ps1 -Suite http -Configuration Debug
./tests/run_integration.ps1 -Suite all
./tests/database.ps1
python tests/verify_openapi.py --compare-stage R2-A --responses "$logs/Debug" "$logs/Release"
python tests/check_design.py --database LibrarySystem_Test_Integration --fixture auth --compare-database LibrarySystem_Dev
python tests/check_design.py --stage R1 --database LibrarySystem_Test_R1 --fixture seed
python tests/check_design.py --stage R2-A --database LibrarySystem_Test_R2A --fixture after --compare-database LibrarySystem_Test_R2A_Migration
python tests/check_design.py --stage R2-A --database LibrarySystem_Test_R2A_Migration --fixture migration
node tests/render_diagrams.cjs
python tests/check_git.py --r2b
git diff --check v0.2.0 HEAD
git status -sb
```

本轮发布图另执行 `node tests/render_diagrams.cjs --publish`。依赖用 MSVC 的 `dumpbin /dependents` 检查。SQL 只读脚本及本地库创建顺序见[开发环境](../05_workflows/development_environment.md)，勿向三个历史库执行建表、写回归或升级。

### 6.2 结果与证据

[正式用例](test_cases.md)共 80 项，保留 R2-A 的全部 61 个编号，新增 19 项。按本轮状态统计 **PASS 52、FAIL 0、BLOCKED 0、NOT RUN 2、PLANNED 26**。DB-06 在 R2-A 做过完整写迁移，本轮只读核对原结果。UI-08 的实屏人工验收未做。其余 26 项涉及未开放业务与最终课程交付。下表各行有交叠，不能相加作为独立用例总数。

| 范围 | 实际运行结果 | [执行摘录](evidence/round2b/execution.txt)与本机原始位置 |
| --- | --- | --- |
| 工具链 | Windows 11 10.0.26300，MSVC 19.52.37032 x64，CMake 4.3.1-msvc1，Qt 6.12.1，cpp-httplib 0.72.0，nlohmann/json 3.12.0，libsodium 1.0.23，SQL Express 16.0.1000.6，ODBC 18.7.1.1 | 01、02、04，`V/libsodium.log`、`V/configure_repro.log` |
| 编译与部署 | 主 Debug、Release、全新 Release、单客户端、单服务端均成功。8 个应用二进制依赖检查通过。可选 Vulkan 头缺失未影响 Widgets | 04、05，`V/build_*.log` 与 `V/dependencies.log` |
| CTest | Debug、Release、全新目录、server-only 各 5/5，无失败。含健康服务、模块契约及密码 20、会话 21、业务 20 个断言。并发用 8 个线程各循环 100 次 | 06，`V/tests_{debug,release,repro,server}.log` |
| 原有健康联调 | 两种配置均通过。探测 master 与 Dev，HTTP 200、503，Qt 成功、数据库不可用、离线退出码依次为 0、3、4。未知路由 404 | 07，`V/smoke_Debug.log`、`V/smoke_Release.log` |
| Dev 正式窗口 | UI Automation 在无预启动服务及复用服务两种情况下，各测试三名身份，逐一检查角色、账号、连接、注销反馈与账号清空 | 07，`V/desktop.log`，运行正式 LibraryClient.exe 与 LibraryServer.exe |
| SQL | 30 项非法写入拒绝，另验 DB-11A/B、DB-13、DB-14、4 组实际锁等待及各环境元数据。认证未改变借阅、库存与副本 | 02、08、13，`V/regression_checks.log`、`V/design_*.log` |
| 首次激活及独立构建 | Integration 首次 8 组、13 请求。新目录 Dev 4 组、13 请求，全部通过 | 03、09，`V/Release/setup/082a5aff85`、`V/Release/dev/a816aac471` |
| Debug HTTP | 22 组通过，144 次请求，17 种路径、方法与响应状态组合 | 09，`V/Debug/http/eace2f91cb/results.txt` |
| Release 综合 | 33 组通过，149 次脚本发起的 HTTP 请求，17 种响应组合，另含 11 次 Qt 驱动场景。请求数不包含窗口自身网络流量 | 09 至 11，`V/Release/all/f72e435763/results.txt` 及其各场景的 ui.txt |
| 契约 | 19 条路径、36 操作、37 个 Schema、380 个参数和正文示例、6 加 31 个反例、4 份实际健康响应。相对 R2-A 未增删操作，直接变化为 getHealth、login、logout、updateReader | 12，`V/openapi_r2b.log`。R1、R2-A 旧版本也分别通过 |
| 追踪和图形 | 31 个唯一需求、22 项决策、261 对需求与用例引用。26 份 Markdown 的 722 个本地链接和图片引用有效，README、环境说明和本报告的 17 个 PowerShell 代码块通过语法解析。12 张 Mermaid 由本机 Mermaid Preview 2.2.2 和无头 Chrome 渲染，检测节点重叠和标签越界均为零。draw.io 三页仅核对 XML 及引用 | 13、14，`V/design_r2b.log` 与 `V/diagrams.log` |

首次测试曾发现行版本二进制转换长度不稳定，改为显式保留 8 字节后才激活成功。最初的离屏渲染缺少中文字形，改在 Windows 原生平台执行。根据截图收紧小窗口留白，修正角色标签高度与窗口最小布局。新增小整数溢出测试初次预判错误号 8115，隔离事务复核实际为 220，现按 220 和 32768 精确断言。上述修正后均重跑对应验证。计数以最终运行结果为准。早期调试输出未全部单独归档，R1 和 R2-A 原始证据保持不变。

### 6.3 GUI 验证范围

本机桌面实际为 2560×1440，缩放 125%。使用原生 Windows 平台插件和 Microsoft YaHei UI 检查中文字形。按首次测得的设备像素比折算 Qt 进程缩放，预留边框和任务栏空间后调整实际窗口。以下是逻辑客户区宽高，未修改 Windows 显示配置。

| 模拟显示区域 | 100% | 125% | 150% |
| --- | --- | --- | --- |
| 1366×768 | 1348×688 | 1074×534 | 892×432 |
| 1920×1080 | 1902×1000 | 1518×784 | 1262×640 |

六组均跑过错误登录、管理员与读者主页、6 和 5 个导航项、重新登录与布局检查。另测 Enter、Tab、悬停、按下、禁用、显隐、长中文、加载、延迟注销、服务重启、关窗、过期和超时。超时等待期间 GUI 计时器仍触发 72 次。自动化与截图复核未发现明显重叠、缺字或卡死，不能据此确认实体屏幕切换和所有瞬时闪烁情况。未替负责人作出人工验收结论。

### 6.4 AC-01 至 AC-27

阶段标准使用 PASS 26、PARTIAL 1、FAIL 0、BLOCKED 0、NOT RUN 0。下表编号与[用例表](test_cases.md)的测试编号分开。

| 编号 | 状态 | 判定依据 |
| --- | --- | --- |
| AC-01 | PASS | 合并父节点为 034df1a、42df81d，合并树与已审查分支逐字节一致 |
| AC-02 | PASS | main、v0.2.0 同指 08ce266，feature/auth 从该点派生，保留旧分支和标签 |
| AC-03 | PASS | P2-01 至 06 全部 ACCEPTED，决策表、需求、脚本、契约和测试有双向关联 |
| AC-04 | PASS | 两库真实可用身份、回归隔离、DB-11A/B 独立失败判定与 DB-13 反向竞争均已实测 |
| AC-05 | PASS | 归档签名与固定摘要验证，Debug、Release 动态加载，部署 DLL 及 ISC 许可证 |
| AC-06 | PASS | 两个环境标识与六份独立输入已比对，结构回归仍只接受未激活数据 |
| AC-07 | PASS | IT-03 空输入不写，首次并发只有一个提交，重复和非目标拒绝，旧凭据仍可登录 |
| AC-08 | PASS | UT-05 同一输入不同盐、中文和空格、损坏摘要均验证，三份启用摘要各为 98 字节 |
| AC-09 | PASS | 两库登录均返回正确账户与读者绑定，正式桌面核实三名开发身份 |
| AC-10 | PASS | 错误密码、未知和禁用统一 401，绑定异常及账户删除另有 UT-06 |
| AC-11 | PASS | UT-01、02、07 和 API-21 验证签发、固定两小时毫秒边界、清扫及并发 |
| AC-12 | PASS | API-05、07，IT-01、10 验证退出、改号、停启、重启、同账户多令牌与旧响应隔离 |
| AC-13 | PASS | GET 健康、POST 登录、POST 注销均经双进程真实调用，返回契约一致 |
| AC-14 | PASS | API-19 至 21 覆盖 400、401、413、415、500、503。500 限独立故障注入进程。三条路由无角色专属操作，403 当前不适用 |
| AC-15 | PASS | UI-05 登录输入、键盘顺序、显隐、错误重试、加载与禁用均经控件验证 |
| AC-16 | PASS | 管理员主页、四管理入口、只读查询、身份和退出已验，预留页不模拟数据 |
| AC-17 | PASS | 读者主页、选书、当前、历史和归还撤销入口均能切换，无后台导航 |
| AC-18 | PASS | E2E-05 管理员 → 读者 → 管理员，原工作区销毁，慢注销不能覆盖新身份 |
| AC-19 | PARTIAL | UI-06 六组模拟布局和 UI-07 超时响应通过，UI-08 两种目标实屏、人工拖动与瞬时闪烁未验 |
| AC-20 | PASS | 服务离线、目标数据库不可用、服务恢复、旧令牌失效均有实际提示或截图 |
| AC-21 | PASS | BUILD-01 至 03 均通过，含首次配置的新目录和两个独立目标 |
| AC-22 | PASS | 每个 CTest 组 5/5。Debug HTTP 22 组，Release 综合 33 组，所列自动化无最终失败 |
| AC-23 | PASS | Qt Test 操作真实服务，另用 Windows UI Automation 操作未启用驱动的 Release 应用 |
| AC-24 | PASS | 31 项需求、80 个测试编号、261 对关联，OpenAPI 为 3 已实现和 33 计划，FR-002 至 006 均未实现 |
| AC-25 | PASS | GIT-01 核对索引、候选文件、历史对象、忽略及敏感模式。另按六份实际输入精确扫描，未命中明文 |
| AC-26 | PASS | 112 个基线路径保留。原课件、练习、编辑器任务和历史证据未变。三个旧库只读复查与历史投影一致 |
| AC-27 | PASS | 服务端只注册三条目标操作，抽查书目、批次和注册路径均为 404。无业务 CRUD、CSV 或后续分支 |

## 7. Git 交付状态

开始时工作区干净，处于 `feature/design-sync`。先核对课程 PPT、AGENTS、README、六类设计与验收资料、SQL、既有源码和测试。R2-A 相对 R1 有 75 个路径变化。已审查的两个提交为 `8b36559ad57c8bba3bd18d6537e516f07368673c`、`42df81d9cfdd0b95d9c56d9b50f8315f1acf7ff2`。经 `git merge --no-ff feature/design-sync` 保留历史，合并树与原分支无差异，再打本地标签并从主线创建功能分支。

| 引用或检查 | 结果 |
| --- | --- |
| v0.1.0 | `034df1a421320289bfb5a9e40166a7022c31dfc9` |
| main 与 v0.2.0 | `08ce2665e40bd8f190d5555103f01fad0bbae41f` |
| feature/design-sync | 保留在 `42df81d` |
| feature/auth | 当前工作分支。相对 v0.2.0 共 125 个文件变化，其中 67 个新增、58 个修改、0 删除，含本报告 |
| 保护检查 | 112 个原路径保留，脚本逐项保护 27 个文件。旧报告、旧图、根 main.cpp、PPT、.vscode/tasks.json 均无差异 |
| 仓库状态 | 仅本地提交。未配置远程、未推送、未合并 feature/auth、未新建 R2-C。构建、凭据与本机日志均忽略 |

| 本地提交 | 内容 |
| --- | --- |
| `2787115` | P2 决策与审查回归 |
| `2aac04f` | 隔离库、防护和账户版本 |
| `55f670c` | ODBC 与参数化认证存储 |
| `63d0726` | libsodium、密码校验与会话 |
| `9d933c0` | 认证 HTTP、启动与本地激活 |
| `bac7087` | 媒体参数与私有文件创建保护 |
| `b1d0dc2` | Qt 登录、两种角色工作区和启动入口 |
| `c0b720d` | 真实测试、时钟、数据库与 Git 回归 |
| `0174b87` | 同步设计、使用说明、矩阵及运行证据 |
| 本报告提交 | `docs: record R2-B delivery and acceptance results`。用 `git log -1 --oneline -- docs/06_testing/round2b_verification.md` 读取自身哈希 |

报告提交前，工作区仅本报告待纳入。交付检查以提交后 `git status -sb` 仅显示 `## feature/auth`、`git remote -v` 无输出、`git diff --check v0.2.0 HEAD` 无错误为准。报告自身无法写入其最终提交号，提交后复核结果与哈希另见交付消息。

## 8. 工程学习导读

1. [根 CMake](../../CMakeLists.txt)选择两个子工程。[客户端](../../src/client/CMakeLists.txt)启用 AUTOUIC、AUTOMOC 与 AUTORCC，[服务端](../../src/server/CMakeLists.txt)将 HTTP、业务和存储拆成独立目标。
2. 从 [login_window.ui](../../src/client/login_window.ui) 找到控件名，回到 [LoginWindow](../../src/client/login_window.cpp) 看 setupUi、信号连接和 submit，再看[样式](../../src/client/style.qss)和[资源清单](../../src/client/resources.qrc)。
3. 在 [ClientController](../../src/client/client_controller.cpp) 跟一次 login 回调。对照 [AuthApi](../../src/client/auth_api.cpp) 的 JSON 转换和 [ApiClient](../../src/client/api_client.cpp) 的 finished、超时及资源释放。
4. 打开 [Server main](../../src/server/main.cpp) 和 [AuthHandler](../../src/server/auth/auth_handler.cpp)，找到 registerRoutes，观察为什么路由只解析字段并调用服务。
5. 在 [AuthService](../../src/server/auth/auth_service.cpp) 看服务何时调 Store，何时释放数据库资源再验证密码。
6. 比较 [IAuthStore](../../src/server/auth/contracts.hpp)、[SqlAuthStore](../../src/server/auth/sql_auth_store.hpp) 和 [MemoryStore](../../tests/auth_test.cpp)，理解同一服务如何注入生产存储或测试替身。
7. 从 [SqlAuthStore::find](../../src/server/auth/sql_auth_store.cpp) 进入 [ODBC 封装](../../src/server/infra/odbc.cpp)，沿 bindText、execute、next、text 和事务析构追踪一次查询和条件写入。
8. 阅读 [PasswordHasher](../../src/server/auth/password_hasher.cpp) 的 hash、validEncoding、verify，观察为什么盐和成本无需单列保存。
9. 跟踪 [SessionRegistry](../../src/server/auth/session_registry.cpp) 的 issue、lookup、revokeAccount，结合[桌面会话](../../src/client/session_context.hpp)区分服务端鉴权、客户端显示和迟到响应。
10. 依次看 [CTest 注册](../../tests/CMakeLists.txt)、[真实接口](../../tests/http_cases.py)、[Qt 操作](../../tests/gui_driver.cpp)和[正式桌面复测](../../tests/release_desktop.ps1)，对应前文四种不同证据。

## 9. 逐文件变更清单

对照 `v0.2.0`，共 125 个路径。每行链接均指向对应文件。需求列标注该文件支撑的需求，测试列给出相关验证。除标注计划或待人工的部分外，所列用例本轮均为 PASS。文档与配置检查只说明相应材料已核对，业务实现范围仍以[追踪矩阵](../01_requirements/traceability_matrix.md)为准。

### 9.1 构建、配置和本机工具

| 变更 | 文件 | 模块 | 层次 | 职责 | 对应需求 | 测试情况 |
| --- | --- | --- | --- | --- | --- | --- |
| 修改 | [.gitignore](../../.gitignore) | 工程 | 配置管理 | 排除任意位置的 DPAPI 私有数据 | BR-004、NFR-006 | GIT-01 |
| 修改 | [AGENTS.md](../../AGENTS.md) | 协作 | 工作流 | 阶段授权、分支和敏感材料边界 | NFR-006 | DOC-01、GIT-01 |
| 修改 | [README.md](../../README.md) | 工程 | 入口文档 | 直接登录和文档索引 | FR-001、NFR-001 | E2E-06、DOC-01 |
| 修改 | [CMakeLists.txt](../../CMakeLists.txt) | 构建 | 根目标 | 更新阶段工程版本和共用构建入口 | NFR-001 | BUILD-01 |
| 修改 | [cmake/server_dependencies.cmake](../../cmake/server_dependencies.cmake) | 构建 | 服务端依赖 | 固定并校验 libsodium，链接与运行时部署 | BR-006 | BUILD-02、UT-05 |
| 修改 | [config/server.example.json](../../config/server.example.json) | 配置 | 开发环境 | 默认库切换为 Dev | NFR-004 | CFG-01、E2E-06 |
| 新增 | [config/integration.example.json](../../config/integration.example.json) | 配置 | 测试环境 | 独立自动化数据库配置 | NFR-004 | IT-09 |
| 修改 | [tools/new_test_database.ps1](../../tools/new_test_database.ps1) | 安装 | 建库入口 | 仅新库白名单、独立结构回归和认证增量 | BR-004、CR-004 | DB-01、DB-07 |
| 新增 | [tools/local_credentials.ps1](../../tools/local_credentials.ps1) | 凭据 | 本机助手 | DPAPI 独立文件、未启用资格检查和私有输入管道 | BR-004、BR-006 | IT-03、IT-09 |
| 新增 | [tools/dev_accounts.ps1](../../tools/dev_accounts.ps1) | 凭据 | 开发助手 | 调用正式激活命令，按所选用户复制私有口令 | BR-004 | IT-03，复制待人工 |
| 新增 | [tools/start_local.ps1](../../tools/start_local.ps1) | 启动 | 桌面入口 | 核实端口和实例、探测、打开窗口及匹配停服 | NFR-001、NFR-004 | E2E-06 |

### 9.2 数据库与服务端

| 变更 | 文件 | 模块 | 层次 | 职责 | 对应需求 | 测试情况 |
| --- | --- | --- | --- | --- | --- | --- |
| 修改 | [database/scripts/01_schema.sql](../../database/scripts/01_schema.sql) | 数据库 | 基础 DDL | 限制新装库及非空保护 | BR-003 | DB-01、DB-07 |
| 修改 | [database/scripts/01a_admin.sql](../../database/scripts/01a_admin.sql) | 数据库 | 身份预置 | 限定安装环境，重复预置维持原身份 | BR-004 | DB-07 |
| 修改 | [database/scripts/02_seed.sql](../../database/scripts/02_seed.sql) | 数据库 | 种子 | 核对允许环境，按读者主键排序创建未激活样例 | BR-005、CR-004 | DB-01、DB-07 |
| 修改 | [database/scripts/03_verify.sql](../../database/scripts/03_verify.sql) | 数据库 | 只读核验 | 检查版本、行版本长度和历史名称差异计数 | BR-005、CR-004 | DB-01、DB-12 |
| 新增 | [database/scripts/05_auth_environment.sql](../../database/scripts/05_auth_environment.sql) | 数据库 | 认证增量 | 新认证库增加版本并同事务准备中文及前导零编号 | BR-005、BR-006 | DB-12、IT-09 |
| 修改 | [include/library/domain.hpp](../../include/library/domain.hpp) | 共享 | 领域类型 | 内部凭据与账户错误枚举 | BR-001 | UNIT-02、UT-06 |
| 修改 | [src/server/CMakeLists.txt](../../src/server/CMakeLists.txt) | 服务端 | 构建 | 分离认证服务、存储及 HTTP，部署配置 | NFR-003 | BUILD-02 |
| 修改 | [src/server/main.cpp](../../src/server/main.cpp) | 服务端 | 入口装配 | CLI 激活、依赖注入、注册三条路由与回环监听 | FR-001、NFR-003 | HTTP-01、IT-03 |
| 修改 | [src/server/auth/contracts.hpp](../../src/server/auth/contracts.hpp) | auth | 业务抽象 | 账户版本、凭据、Store、可注入时钟和会话契约 | BR-006、NFR-003 | UNIT-02、UT-06 |
| 新增 | [src/server/auth/auth_handler.hpp](../../src/server/auth/auth_handler.hpp) | auth | 接口层 | 定义认证 Handler 和服务引用 | FR-001 | BUILD-01、API-03 |
| 新增 | [src/server/auth/auth_handler.cpp](../../src/server/auth/auth_handler.cpp) | auth | 接口层 | 严格解码登录，序列化会话，退出校验 | FR-001、BR-001 | API-03、API-07、API-19 |
| 新增 | [src/server/auth/auth_service.cpp](../../src/server/auth/auth_service.cpp) | auth | 业务层 | 身份、密码、版本复核、本机激活与注销 | FR-001、BR-004、BR-006 | UT-06、IT-03、IT-10 |
| 新增 | [src/server/auth/password_hasher.hpp](../../src/server/auth/password_hasher.hpp) | auth | 业务层 | 密码组件与库初始化声明 | BR-006 | UT-05 |
| 新增 | [src/server/auth/password_hasher.cpp](../../src/server/auth/password_hasher.cpp) | auth | 业务层 | 校验 Argon2id 编码、生成和验证、清理敏感缓冲 | BR-006 | UT-05、IT-11 |
| 新增 | [src/server/auth/session_registry.cpp](../../src/server/auth/session_registry.cpp) | auth | 业务层 | 随机签发、过期、互斥撤销与清扫 | BR-006 | UT-01、UT-02、UT-07 |
| 新增 | [src/server/auth/sql_auth_store.hpp](../../src/server/auth/sql_auth_store.hpp) | auth | 数据层 | 实现 IAuthStore，持有不可变数据库参数 | BR-004、BR-006 | BUILD-01、IT-09 |
| 新增 | [src/server/auth/sql_auth_store.cpp](../../src/server/auth/sql_auth_store.cpp) | auth | 数据层 | 按名及 ID 绑定查询、角色和行版本映射、激活事务 | FR-001、BR-004、BR-006 | IT-03、IT-09、IT-12 |
| 修改 | [src/server/health/health_handler.hpp](../../src/server/health/health_handler.hpp) | health | 接口层 | 注入健康与认证两项服务 | NFR-003 | BUILD-01 |
| 修改 | [src/server/health/health_handler.cpp](../../src/server/health/health_handler.cpp) | health | 接口层 | 保留匿名健康响应并复核可选令牌 | BR-006、NFR-004 | HTTP-01、API-05、IT-01 |
| 新增 | [src/server/infra/http.hpp](../../src/server/infra/http.hpp) | infra | 接口层 | 两档请求预算和响应适配声明 | BR-011、NFR-002 | API-20 |
| 新增 | [src/server/infra/http.cpp](../../src/server/infra/http.cpp) | infra | 接口层 | 报文大小、媒体和 Bearer 解析、统一错误 | BR-001、BR-002 | API-06、API-19、API-20 |
| 新增 | [src/server/infra/local_input.hpp](../../src/server/infra/local_input.hpp) | infra | 本机输入 | 声明受限口令输入 | BR-004 | BUILD-01 |
| 新增 | [src/server/infra/local_input.cpp](../../src/server/infra/local_input.cpp) | infra | 本机输入 | 控制台非回显与 UTF-8 管道、缓冲清理 | BR-004 | IT-03，控制台待人工 |
| 新增 | [src/server/infra/odbc.hpp](../../src/server/infra/odbc.hpp) | infra | 数据层 | 封装环境、连接、语句及事务所有权 | NFR-003、NFR-004 | BUILD-02、ODBC-01 |
| 新增 | [src/server/infra/odbc.cpp](../../src/server/infra/odbc.cpp) | infra | 数据层 | 绑定整数与文本、转换 NULL、脱敏诊断和事务收尾 | NFR-004、BR-004 | IT-03、IT-11、IT-12 |
| 修改 | [src/server/infra/odbc_health_store.cpp](../../src/server/infra/odbc_health_store.cpp) | health | 数据层 | 复用连接与语句，校验库名和常量 | NFR-004 | ODBC-01、HTTP-02 |
| 修改 | [src/server/readers/contracts.hpp](../../src/server/readers/contracts.hpp) | readers | 契约 | 改号事务返回需失效的账户 ID，R4 才写业务接口 | FR-005、BR-005 | UNIT-02，IT-04 计划 |

### 9.3 Qt 桌面

| 变更 | 文件 | 模块 | 层次 | 职责 | 对应需求 | 测试情况 |
| --- | --- | --- | --- | --- | --- | --- |
| 修改 | [src/client/CMakeLists.txt](../../src/client/CMakeLists.txt) | 桌面 | 构建 | Qt 资源、Svg、平台插件与可选 Qt Test 变体 | NFR-002 | BUILD-02、E2E-06 |
| 修改 | [src/client/main.cpp](../../src/client/main.cpp) | 桌面 | 入口 | 加载资源，区分正式启动、健康回归和测试变体 | NFR-001 | HTTP-01、E2E-06 |
| 新增 | [src/client/api_client.hpp](../../src/client/api_client.hpp) | 网络 | 适配 | HTTP 异步结果、回调与请求入口 | NFR-002 | BUILD-02、HTTP-01 |
| 新增 | [src/client/api_client.cpp](../../src/client/api_client.cpp) | 网络 | 适配 | 复用管理器，禁止代理与跳转，处理超时和回复生命周期 | NFR-002、BR-002 | HTTP-02、UI-07 |
| 新增 | [src/client/auth_api.hpp](../../src/client/auth_api.hpp) | 认证 | 客户端契约 | 定义登录、注销与健康调用结果 | FR-001、BR-006 | BUILD-01、E2E-05 |
| 新增 | [src/client/auth_api.cpp](../../src/client/auth_api.cpp) | 认证 | 客户端适配 | 转换凭据和角色，校验会话、状态与错误结构 | FR-001、BR-002 | E2E-05、UI-07 |
| 新增 | [src/client/client_controller.hpp](../../src/client/client_controller.hpp) | 桌面 | 协调层 | 声明窗口、定时器与会话所有权 | FR-001、BR-006 | E2E-05 |
| 新增 | [src/client/client_controller.cpp](../../src/client/client_controller.cpp) | 桌面 | 协调层 | 异步登录、切换、到期、退出与旧响应隔离 | FR-001、BR-006 | UI-07、E2E-05 |
| 新增 | [src/client/session_context.hpp](../../src/client/session_context.hpp) | 认证 | 会话状态 | 内存令牌、身份和请求代次 | BR-006 | UI-07 |
| 新增 | [src/client/login_window.hpp](../../src/client/login_window.hpp) | 登录 | 展示层 | 输入、提交与关闭信号 | FR-001 | UI-05 |
| 新增 | [src/client/login_window.cpp](../../src/client/login_window.cpp) | 登录 | 展示层 | 表单校验、焦点显隐、忙碌与失败重试 | FR-001 | UI-05、UI-06 |
| 新增 | [src/client/login_window.ui](../../src/client/login_window.ui) | 登录 | Designer | 插图与登录表单双栏布局 | FR-001 | UI-05、UI-06 |
| 新增 | [src/client/workspace_window.hpp](../../src/client/workspace_window.hpp) | 工作区 | 展示层 | 角色导航、状态刷新和退出信号 | FR-007、FR-008 | UI-01 |
| 新增 | [src/client/workspace_window.cpp](../../src/client/workspace_window.cpp) | 工作区 | 展示层 | 按角色构造不同菜单，刷新真实状态，回收身份 | FR-007、FR-008 | UI-01、E2E-05 |
| 新增 | [src/client/workspace_window.ui](../../src/client/workspace_window.ui) | 工作区 | Designer | 侧栏、状态卡与未开放说明页 | FR-007、FR-008 | UI-06 |
| 新增 | [src/client/artwork.hpp](../../src/client/artwork.hpp) | 视觉 | 资源接口 | 声明图标和插图控件 | FR-001、FR-007 | UI-06 |
| 新增 | [src/client/artwork.cpp](../../src/client/artwork.cpp) | 视觉 | 绘制 | 按设备像素比绘制标记和矢量插图 | FR-001、FR-008 | UI-06 |
| 新增 | [src/client/assets/library.svg](../../src/client/assets/library.svg) | 视觉 | 矢量资源 | 登录窗口阅览室插图 | FR-001 | UI-06 |
| 新增 | [src/client/assets/desk.svg](../../src/client/assets/desk.svg) | 视觉 | 矢量资源 | 首页书桌插图 | FR-007、FR-008 | UI-06 |
| 新增 | [src/client/style.qss](../../src/client/style.qss) | 视觉 | 样式 | 中文字号、配色、焦点与交互状态 | FR-001、FR-007、FR-008 | UI-05、UI-06 |
| 新增 | [src/client/resources.qrc](../../src/client/resources.qrc) | 视觉 | 资源索引 | 嵌入样式和插图，运行时无需源码路径 | NFR-001 | BUILD-03、E2E-06 |
| 新增 | [src/client/health_window.cpp](../../src/client/health_window.cpp) | 健康 | 展示层 | 保留原健康窗口、截图与退出码，复用网络适配 | NFR-002、BR-002 | HTTP-01、HTTP-02 |

### 9.4 自动化与回归

| 变更 | 文件 | 模块 | 层次 | 职责 | 对应需求 | 测试情况 |
| --- | --- | --- | --- | --- | --- | --- |
| 修改 | [tests/CMakeLists.txt](../../tests/CMakeLists.txt) | 测试 | 构建 | 注册三个认证测试及专用服务进程 | BR-006、NFR-003 | BUILD-01、UT-05 |
| 新增 | [tests/auth_test.cpp](../../tests/auth_test.cpp) | 测试 | 单元 | 密码、会话并发和替身业务断言 | FR-001、BR-006 | UT-01、UT-02、UT-05、UT-06、UT-07 |
| 新增 | [tests/auth_clock_server.cpp](../../tests/auth_clock_server.cpp) | 测试 | 独立进程 | 固定时钟、延迟和异常注入，仍使用真实 SQL | BR-006、BR-002 | API-21、UI-07 |
| 新增 | [tests/auth_integration.py](../../tests/auth_integration.py) | 测试 | 集成 | 环境断言、进程启停、激活、响应模式及日志检查 | BR-004、BR-006 | IT-03、IT-09 |
| 新增 | [tests/http_cases.py](../../tests/http_cases.py) | 测试 | HTTP 与 SQL | 边界、错误、改号、失效、超时与并发计时 | BR-001、BR-006 | IT-10、IT-11、IT-12、API-20 |
| 新增 | [tests/gui_cases.py](../../tests/gui_cases.py) | 测试 | 桌面编排 | 原生窗口缩放、服务离线和恢复协调 | FR-001、BR-002 | UI-06、E2E-05 |
| 新增 | [tests/gui_driver.cpp](../../tests/gui_driver.cpp) | 测试 | Qt Test | 输入与页面操作、窗口所有权、延迟回复和截图 | FR-001、FR-007、FR-008 | UI-05、UI-06、UI-07 |
| 新增 | [tests/release_desktop.ps1](../../tests/release_desktop.ps1) | 测试 | Windows 桌面 | 复核正式版合法账号、连接及注销结果 | FR-001、FR-007、FR-008 | E2E-06 |
| 新增 | [tests/run_integration.ps1](../../tests/run_integration.ps1) | 测试 | 入口 | 分套运行，受保护凭据经私有管道传递 | BR-004、BR-006 | IT-03、E2E-05 |
| 修改 | [tests/baselines.json](../../tests/baselines.json) | 测试 | 阶段约定 | 固定 R2-A 标签和 R2-B 操作、列数及样例基线 | CR-002、NFR-006 | API-01、DB-12 |
| 修改 | [tests/check_design.py](../../tests/check_design.py) | 测试 | 设计核对 | 校验 P2、认证元数据及历史追踪关系 | CR-002、BR-005 | DOC-01、DB-12 |
| 修改 | [tests/check_git.py](../../tests/check_git.py) | 测试 | 仓库审查 | 核对双父合并、保留路径、候选与历史敏感材料 | NFR-006、BR-006 | GIT-01 |
| 修改 | [tests/database.ps1](../../tests/database.ps1) | 测试 | 数据库 | 隔离回归、重放防护与反向锁等待 | BR-003、BR-007 | DB-07、DB-13、DB-14 |
| 修改 | [tests/sql_constraints.sql](../../tests/sql_constraints.sql) | 测试 | 数据库 | 拆分千册成功与失败路径，验证规则上下界 | BR-010、BR-011 | DB-02、DB-11、DB-14 |
| 修改 | [tests/render_diagrams.cjs](../../tests/render_diagrams.cjs) | 测试 | 图形 | 渲染与检查，单独发布本轮图像 | CR-002 | DOC-02 |
| 修改 | [tests/smoke.ps1](../../tests/smoke.ps1) | 测试 | 基础联调 | 将新健康回归证据按轮次隔离 | NFR-004 | HTTP-01、HTTP-02 |
| 修改 | [tests/verify_openapi.py](../../tests/verify_openapi.py) | 测试 | 接口 | 验证三项已实现、可选认证和读者契约变化 | FR-001、BR-005 | API-01、API-02 |

### 9.5 需求、设计与验收文档

| 变更 | 文件 | 模块 | 层次 | 职责 | 对应需求 | 测试情况 |
| --- | --- | --- | --- | --- | --- | --- |
| 修改 | [docs/01_requirements/requirements.md](../../docs/01_requirements/requirements.md) | 需求 | 规格 | 登录状态、P2 决策及业务范围 | FR-001、BR-005 | DOC-01 |
| 修改 | [docs/01_requirements/traceability_matrix.md](../../docs/01_requirements/traceability_matrix.md) | 需求 | 追踪 | 映射实现、部分实现和全部测试 | CR-002 | DOC-01 |
| 修改 | [docs/01_requirements/function_structure.mmd](../../docs/01_requirements/function_structure.mmd) | 需求 | 功能图 | 标明已开放导航与目标业务 | FR-007、FR-008 | DOC-02 |
| 修改 | [docs/02_architecture/design_decisions.md](../../docs/02_architecture/design_decisions.md) | 架构 | 决策 | 接受 P2-01 至 06 并关联需求和测试 | CR-002、BR-006 | DOC-01 |
| 修改 | [docs/02_architecture/layers.mmd](../../docs/02_architecture/layers.mmd) | 架构 | 分层图 | 标示当前三层实际类和密码会话组件 | NFR-003 | DOC-02 |
| 修改 | [docs/02_architecture/p017_layers.md](../../docs/02_architecture/p017_layers.md) | 架构 | 分层 | 同步认证与反向竞争实测范围 | NFR-003 | DOC-01 |
| 修改 | [docs/02_architecture/p018_modules.md](../../docs/02_architecture/p018_modules.md) | 架构 | 模块边界 | 标出认证已接入和其他业务待开放 | NFR-003 | DOC-01 |
| 修改 | [docs/02_architecture/p018_modules.mmd](../../docs/02_architecture/p018_modules.mmd) | 架构 | 模块图 | 显式健康复核与后续依赖 | NFR-003 | DOC-02 |
| 修改 | [docs/02_architecture/system_architecture.md](../../docs/02_architecture/system_architecture.md) | 架构 | 实际路径 | 进程、依赖、装配和会话生命周期 | NFR-002、NFR-003 | DOC-01 |
| 修改 | [docs/03_database/database_requirements.md](../../docs/03_database/database_requirements.md) | 数据库 | 需求 | 区分基础样例与认证库读者编号 | BR-005 | DOC-01 |
| 修改 | [docs/03_database/conceptual_design.md](../../docs/03_database/conceptual_design.md) | 数据库 | 概念 | 引用新版本图，保留历史图片 | CR-002 | DOC-01、DOC-02 |
| 修改 | [docs/03_database/er_diagram.mmd](../../docs/03_database/er_diagram.mmd) | 数据库 | 实体关系 | 标出账户的自动行版本 | BR-006 | DB-12、DOC-02 |
| 修改 | [docs/03_database/logical_design.md](../../docs/03_database/logical_design.md) | 数据库 | 逻辑 | 账户关系、改号与版本语义 | BR-005、BR-006 | DB-12 |
| 修改 | [docs/03_database/physical_design.md](../../docs/03_database/physical_design.md) | 数据库 | 物理 | 环境门禁、激活事务与竞争验收 | BR-003、BR-004 | DB-07、DB-13 |
| 修改 | [docs/03_database/data_dictionary.md](../../docs/03_database/data_dictionary.md) | 数据库 | 字典 | 记录 38 列与历史差异 | BR-006 | DB-12 |
| 修改 | [docs/04_interfaces/api_conventions.md](../../docs/04_interfaces/api_conventions.md) | 接口 | 传输 | 三项运行路径、可选复核及请求限制 | FR-001、BR-011 | API-01、API-20 |
| 新增 | [docs/04_interfaces/authentication.md](../../docs/04_interfaces/authentication.md) | 接口 | 认证 | 初始化、身份复核、凭据生命周期与离线边界 | BR-004、BR-006 | DOC-01、IT-03 |
| 修改 | [docs/04_interfaces/error_codes.md](../../docs/04_interfaces/error_codes.md) | 接口 | 错误 | 统一登录失败与远端未确认语义 | BR-002 | API-04、API-19 |
| 修改 | [docs/04_interfaces/module_interfaces.md](../../docs/04_interfaces/module_interfaces.md) | 接口 | 进程内约定 | 实际构造注入、版本与改号通知 | NFR-003、BR-005 | UNIT-02、DOC-01 |
| 修改 | [docs/04_interfaces/openapi.yaml](../../docs/04_interfaces/openapi.yaml) | 接口 | OpenAPI | 更新实现标记、错误、预算、可选令牌及改号冲突 | FR-001、BR-005、BR-006 | API-01、API-19 |
| 修改 | [docs/05_workflows/auth_sequence.mmd](../../docs/05_workflows/auth_sequence.mmd) | 流程 | 时序 | 还原一次真实登录的调用链 | FR-001 | DOC-02 |
| 修改 | [docs/05_workflows/business_flows.md](../../docs/05_workflows/business_flows.md) | 流程 | 状态规则 | 同步本地激活、版本失效与后续开户 | BR-004、BR-005 | DOC-01 |
| 修改 | [docs/05_workflows/development_environment.md](../../docs/05_workflows/development_environment.md) | 工程 | 操作指南 | 依赖、重建、账号、环境与验证命令 | NFR-001、NFR-004 | BUILD-03、DOC-01 |
| 修改 | [docs/05_workflows/git_workflow.md](../../docs/05_workflows/git_workflow.md) | 工程 | 分支流程 | 合并基线与本轮审查路径 | NFR-006 | GIT-01 |
| 修改 | [docs/05_workflows/progress.md](../../docs/05_workflows/progress.md) | 工程 | 进度 | 记录阶段变更并保留原证据索引 | NFR-006 | DOC-01 |
| 修改 | [docs/05_workflows/reader_account.mmd](../../docs/05_workflows/reader_account.mmd) | 流程 | 读者设计 | R4 改号事务与撤销旧会话 | BR-005 | DOC-02，IT-04 计划 |
| 修改 | [docs/05_workflows/session_state.mmd](../../docs/05_workflows/session_state.mmd) | 流程 | 状态图 | 登录等待、失效与本地先退出 | BR-006 | DOC-02 |
| 修改 | [docs/06_testing/test_plan.md](../../docs/06_testing/test_plan.md) | 验收 | 范围 | 定义各套测试数据与结果边界 | CR-002 | DOC-01 |
| 修改 | [docs/06_testing/test_cases.md](../../docs/06_testing/test_cases.md) | 验收 | 用例 | 分列本轮实测、人工与后续计划 | CR-002 | DOC-01 |
| 新增 | [docs/06_testing/round2b_verification.md](../../docs/06_testing/round2b_verification.md) | 验收 | 交付 | 启动、证据、验收结论和源码路线 | CR-002、NFR-006 | DOC-01、GIT-01 |

### 9.6 运行与设计证据

| 变更 | 文件 | 模块 | 层次 | 职责 | 对应需求 | 测试情况 |
| --- | --- | --- | --- | --- | --- | --- |
| 新增 | [docs/06_testing/evidence/round2b/login.png](../../docs/06_testing/evidence/round2b/login.png) | 登录 | 实测截图 | 账号初始焦点与登录布局 | FR-001 | UI-05 |
| 新增 | [docs/06_testing/evidence/round2b/login_failed.png](../../docs/06_testing/evidence/round2b/login_failed.png) | 登录 | 实测截图 | 认证失败保留账号并允许重试 | FR-001、BR-002 | UI-05 |
| 新增 | [docs/06_testing/evidence/round2b/admin.png](../../docs/06_testing/evidence/round2b/admin.png) | 工作区 | 实测截图 | 管理员首页、身份与导航 | FR-007 | UI-01、E2E-05 |
| 新增 | [docs/06_testing/evidence/round2b/reader.png](../../docs/06_testing/evidence/round2b/reader.png) | 工作区 | 实测截图 | 读者首页与独立借阅导航 | FR-008 | UI-01、E2E-05 |
| 新增 | [docs/06_testing/evidence/round2b/offline.png](../../docs/06_testing/evidence/round2b/offline.png) | 故障 | 实测截图 | 服务端离线与重新尝试 | FR-001、BR-002 | E2E-05 |
| 新增 | [docs/06_testing/evidence/round2b/database.png](../../docs/06_testing/evidence/round2b/database.png) | 故障 | 实测截图 | 数据库不可用的单独提示 | FR-001、BR-002 | E2E-05 |
| 新增 | [docs/06_testing/evidence/round2b/invalidated.png](../../docs/06_testing/evidence/round2b/invalidated.png) | 会话 | 实测截图 | 服务重启后旧身份失效 | BR-006 | IT-01、E2E-05 |
| 新增 | [docs/06_testing/evidence/round2b/expired.png](../../docs/06_testing/evidence/round2b/expired.png) | 会话 | 实测截图 | 到期回到登录页 | BR-006 | UI-07 |
| 新增 | [docs/06_testing/evidence/round2b/local_logout.png](../../docs/06_testing/evidence/round2b/local_logout.png) | 会话 | 实测截图 | 本机退出并告知远端未确认 | BR-002、BR-006 | E2E-05 |
| 新增 | [docs/06_testing/evidence/round2b/timeout.png](../../docs/06_testing/evidence/round2b/timeout.png) | 网络 | 实测截图 | 总时限到达后可继续操作 | BR-002 | UI-07 |
| 新增 | [docs/06_testing/evidence/round2b/loading.png](../../docs/06_testing/evidence/round2b/loading.png) | 登录 | 实测截图 | 等待响应时禁止重复提交 | FR-001 | UI-05 |
| 新增 | [docs/06_testing/evidence/round2b/reader_compact.png](../../docs/06_testing/evidence/round2b/reader_compact.png) | 工作区 | 实测截图 | 窄窗口读者页布局 | FR-008 | UI-06，UI-08 待人工 |
| 新增 | [docs/06_testing/evidence/round2b/admin_planned.png](../../docs/06_testing/evidence/round2b/admin_planned.png) | 工作区 | 实测截图 | 管理员进入未开放页面 | FR-007 | UI-01 |
| 新增 | [docs/06_testing/evidence/round2b/auth_sequence.png](../../docs/06_testing/evidence/round2b/auth_sequence.png) | 认证 | 时序图 | 登录、复核、签发与返回 | FR-001、BR-006 | DOC-02 |
| 新增 | [docs/06_testing/evidence/round2b/er_diagram.png](../../docs/06_testing/evidence/round2b/er_diagram.png) | 数据库 | 实体关系图 | 版本列与现有各表关系 | BR-006、CR-002 | DOC-02、DB-12 |
| 新增 | [docs/06_testing/evidence/round2b/layers.png](../../docs/06_testing/evidence/round2b/layers.png) | 架构 | 分层图 | 界面、服务及存储边界 | NFR-003、CR-002 | DOC-02 |
| 新增 | [docs/06_testing/evidence/round2b/session_state.png](../../docs/06_testing/evidence/round2b/session_state.png) | 会话 | 状态图 | 失效和退出在本机的处理 | BR-006、CR-002 | DOC-02 |
| 新增 | [docs/06_testing/evidence/round2b/execution.txt](../../docs/06_testing/evidence/round2b/execution.txt) | 验收 | 执行摘录 | 汇集构建、认证、联调、SQL 与契约证据 | FR-001、BR-006、NFR-006 | DOC-01、GIT-01 |
