# 开发环境与可复现构建

所有命令在项目根目录使用 PowerShell 7 执行。示例采用 Visual Studio Build Tools 2026 的 MSVC x64。构建目录、工具缓存和本机配置均由 Git 忽略。预设见 [CMakePresets.json](../../CMakePresets.json)。

## 1. 本机工具链与回归环境

| 组件 | 版本与用途 |
| --- | --- |
| Windows 11 x64 | 10.0.26300，Windows SDK 10.0.26100.0 |
| Visual Studio Build Tools 2026 | 18.13.12514.329，MSVC 工具目录 14.52.37025，cl 19.52.37032 x64 |
| CMake / MSBuild | 4.3.1-msvc1 / 18.13.2，生成器 Visual Studio 18 2026 |
| Qt SDK | 6.12.1 MSVC 2022 x64，动态链接，Qt Widgets、Network、Svg、Designer、uic，单独的联调客户端还用 Qt Test。使用本机 MSVC 2026 编译应用 |
| cpp-httplib / nlohmann/json | 0.72.0 / 3.12.0，固定版本和 SHA-256，见[依赖脚本](../../cmake/server_dependencies.cmake) |
| libsodium | 1.0.23 MSVC v145 x64 动态库，ISC，服务端与认证测试专用 |
| SQL Server Express 2022 | 16.0.1000.6 x64，实例 `.\SQLEXPRESS`，SSMS 22.13.2 |
| ODBC | ODBC Driver 18 for SQL Server 18.7.1.1 x64，Windows 集成身份 |
| VS Code / Git / PowerShell | 1.151.1 / 2.56.1.windows.2 / 7.7.0，使用 CMake Tools 或命令行 |
| 专用验证工具 | Python 3.14.6，sqlcmd 16.0.1000.6，Node 24.18.0，Playwright 1.62.1，Chrome 159.0.8154.113，Mermaid Preview 2.2.2 |

### 定位现有工具

本机普通终端默认找不到 cmake。以下命令只为当前 PowerShell 会话添加 Build Tools 自带的 CMake。使用 VS 多配置生成器无需手动修改系统 PATH。

```powershell
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (!$vs) { throw '未检测到 MSVC x64 编译工具' }
$env:Path = "$vs\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;" + $env:Path
cmake --version
cmake --list-presets
Get-Service 'MSSQL$SQLEXPRESS'
Get-OdbcDriver -Name 'ODBC Driver 18 for SQL Server' -Platform '64-bit'
```

### 准备 Qt

本机已准备 `build/deps/qt-6.12.1`。新环境可使用下面的脚本。它从 Qt 官方仓库下载 qtbase、qtsvg 和 qttools 的固定构建，验证 SHA-256 后用 Windows tar 解压，不写注册表，不修改全局环境。已有相同版本的 SDK 时也可不运行脚本，在配置命令追加 `-DQt6_DIR=C:/Qt/6.12.1/msvc2022_64/lib/cmake/Qt6`。Qt 的 DLL 与平台插件只复制到每个构建配置的输出目录，当前范围仅覆盖本机运行。其他机器部署需另行验证运行库及许可证，参见 [Qt Windows 部署说明](https://doc.qt.io/qt-6/windows-deployment.html)。

```powershell
./tools/prepare_qt.ps1
& ./build/deps/qt-6.12.1/bin/qmake.exe -query QT_VERSION
& ./build/deps/qt-6.12.1/bin/uic.exe -v
```

需要编辑窗口时用 `build/deps/qt-6.12.1/bin/designer.exe` 打开[登录页](../../src/client/login_window.ui)、[工作区](../../src/client/workspace_window.ui)或 [health_window.ui](../../src/client/health_window.ui)。构建时 AUTOUIC 生成头文件，无需提交生成物。

### 服务端依赖

[依赖脚本](../../cmake/server_dependencies.cmake)固定三个版本。cpp-httplib 与 nlohmann/json 均为 MIT，来自各自的 [v0.72.0](https://github.com/yhirose/cpp-httplib/tree/v0.72.0) 和 [v3.12.0](https://github.com/nlohmann/json/tree/v3.12.0)。Qt 使用既有动态运行库，课程分发前仍须核对许可证与可再分发材料。

- [libsodium 官方 MSVC 压缩包](https://download.libsodium.org/libsodium/releases/libsodium-1.0.23-msvc.zip)及其[独立签名](https://download.libsodium.org/libsodium/releases/libsodium-1.0.23-msvc.zip.minisig)，来源与公钥见[安装及完整性说明](https://doc.libsodium.org/doc/installation)。本轮对归档与签名注释做过一次签名核验。后续 CMake 通过 HTTPS 获取并检查固定 SHA-256 `99500269599821142ec2391ee5b455c3b2a376b22a8230a5ba7e0da5443e5669`，已有缓存也重验。CMake 本身不另跑签名工具。
- [ISC 许可证](https://github.com/jedisct1/libsodium/blob/1.0.23-RELEASE/LICENSE)单独校验。离线时预放 `libsodium-1.0.23-msvc.zip` 和 `libsodium-1.0.23.LICENSE` 到 build/deps。只提取头文件及 v145 x64 动态库和导入库。两种构建使用同一优化版 C ABI 和真实成本，构建后将 DLL 与许可证部署至服务端和相应测试目录。

## 2. 构建与单元测试

```powershell
cmake --preset msvc-x64
cmake --build --preset debug --parallel 8
ctest --preset debug
cmake --build --preset release --parallel 8
ctest --preset release
```

输出目录为 `build/msvc-x64/bin/Debug` 与 `build/msvc-x64/bin/Release`。两个目录各有 LibraryClient.exe、LibraryServer.exe、服务端脱敏配置示例及 Qt 运行文件。首次配置服务端会从版本标签下载两个单头文件，可预先放置 `build/deps/httplib.h` 和 `build/deps/nlohmann/json.hpp` 供离线构建，CMake 仍会验证摘要。

只编译一个进程时使用单独的二进制目录。server-only 不查找 Qt，client-only 不下载服务端依赖也不链接 ODBC。

```powershell
cmake --preset server-only
cmake --build --preset server-only --parallel 8
ctest --test-dir build/server-only -C Release --output-on-failure
cmake --preset client-only
cmake --build --preset client-only --parallel 8
```

VS Code 中保留原有“生成活动文件”任务。该任务仅用于单文件练习。完整工程在 CMake Tools 中选择 msvc-x64 预设和相应构建目标，或执行以上命令。缺少 Qt 时先构建 server-only。配置时可见可选 Vulkan 头文件未找到的提示，本机 Widgets 构建已验证可用。

独立复现使用一个不存在的二进制目录，依赖缓存可复用。`-B` 不改变主构建目录。

```powershell
$clean = "build/verify-$([guid]::NewGuid().ToString('N'))"
cmake --preset msvc-x64 -B $clean
cmake --build $clean --config Release --parallel 8
ctest --test-dir $clean -C Release --output-on-failure
```

## 3. 数据库与初次凭据

**本机已建库并激活，直接从第 4 节开始。** 仅在新环境本机实例缺少相应数据库时运行对应建库命令。脚本拒绝重名、未知库及既有业务库。账号写入使用服务端正式逻辑，详见[本地初始化与失败处理](../04_interfaces/authentication.md)。新建时需要本机 SQL 建库权限。示例固定 `.\SQLEXPRESS`。

```powershell
./tools/new_test_database.ps1 -Database LibrarySystem_Dev
./tools/dev_accounts.ps1 -Initialize
./tools/new_test_database.ps1 -Database LibrarySystem_Test_Integration
./tests/run_integration.ps1 -Suite setup
./tools/new_test_database.ps1 -Database LibrarySystem_Test_R2B_Regression
```

- [安装入口](../../tools/new_test_database.ps1)依序执行 01、01a 和 02。仅 Dev、Integration 追加 05。回归副本使用 round2a-seed、禁用账户和空摘要。原 LibrarySystem_Test_R1、LibrarySystem_Test_R2A、LibrarySystem_Test_R2A_Migration 只读，最终 LibrarySystem 不创建。
- [开发助手](../../tools/dev_accounts.ps1)为本机三个身份随机生成不同密码并加密保存于忽略的 `secrets/dev.dpapi`，经管道分别调用 `LibraryServer.exe --initialize-admin` 和 `--initialize-reader`。Integration 使用另一个 `secrets/integration.dpapi`，用于后续同库回归。新环境 `setup` 前先按第 5 节准备验证工具。两个文件不能互换，不随源码交付。
- 如完全手工准备全新 Dev，可以在首次激活前选择服务端非回显输入，分别运行 `./build/msvc-x64/bin/Release/LibraryServer.exe --initialize-admin`、同一程序 `--initialize-reader 0001`、`--initialize-reader 读者乙`，自行安全保存输入。该方式不创建 DPAPI 文件，无法使用依赖它的复制和自动化助手。同一库只选一种初始化方式。已经有凭据的账户不会被覆盖。私有文件丢失时先保留数据库并找回原文件，严禁清库或伪造新凭据。

## 4. 本机使用

```powershell
./tools/start_local.ps1
./tools/dev_accounts.ps1 -CopyFor demo.admin
```

切回登录窗口，填入账号并粘贴密码，按 Enter。等退出提示后，可换用 `./tools/dev_accounts.ps1 -CopyFor '0001'` 或 `./tools/dev_accounts.ps1 -CopyFor '读者乙'`。脚本不在终端打印口令。注意剪贴板历史与云同步，粘贴后清除本机剪贴板和历史。服务默认仅绑定 127.0.0.1。可用 `-ServerOnly` 仅启动服务或 `-Config config/server.local.json` 传入另一个配置。脚本会先检查服务和数据库，已有匹配实例会被复用。要改端口，请先用旧配置停服。用 `./tools/start_local.ps1 -StopServer` 停止匹配的脚本实例。用自定义配置启动时需传同一配置。该操作终止进程，内存会话全部失效。

### 分开启动与故障定位

[配置模板](../../config/server.example.json)使用 Windows 集成身份，不保存用户名或密码。ODBC Driver 18 的 encrypt 必须为 true。仅本机示例使用 trustServerCertificate=true，部署时应核验证书。当前版本不接受 SQL 密码登录或其他驱动。启动时读取一次，修改后重启服务端。自定义文件可放在受忽略的 `config/server.local.json`。

```powershell
$bin = './build/msvc-x64/bin/Release'
& "$bin/LibraryServer.exe" --config config/server.example.json --probe
& "$bin/LibraryServer.exe" --config config/server.example.json
```

保持第一个终端运行，在第二个终端执行以下命令。服务端不传 --config 时读取程序旁的 server.example.json，双击两个默认程序也可测试。HTTP 端口冲突时修改本地文件 http.port，并在客户端指定相同的 `--port`。

```powershell
Invoke-RestMethod -NoProxy -Uri http://127.0.0.1:18080/api/health
& ./build/msvc-x64/bin/Release/LibraryClient.exe --port 18080
```

退出客户端关闭窗口，服务端在所在终端按 Ctrl+C 结束。命令行 --probe 成功退出为 0，配置错误为 2，探测失败为 3，监听失败为 4。Qt 的 --smoke-test 退出码 0 表示成功，3 表示 503，4 表示服务不可达或协议异常，5 表示窗口或截图验证失败。

## 5. 集成、契约与文档回归

本机已有独立 Python 验证依赖。新机器缺少依赖时先执行 `python -m pip install --target build/verification/openapi_tool --only-binary=:all: openapi-spec-validator==0.7.2 PyYAML==6.0.3 jsonschema==4.25.1`。验证工具不参与应用链接。以下命令在根目录依次执行。默认端口联调前先关闭手工启动的服务。

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = (Resolve-Path build/verification/openapi_tool).Path
./tests/smoke.ps1 -Configuration Debug
./tests/smoke.ps1 -Configuration Release -UseBundledDefaults
./tests/release_desktop.ps1
./tests/run_integration.ps1 -Suite dev
./tests/run_integration.ps1 -Suite http -Configuration Debug
cmake --preset client-only -B build/verification/round2b/gui -DLIBRARY_UI_DRIVER=ON
cmake --build build/verification/round2b/gui --config Release --parallel 6
./tests/run_integration.ps1 -Suite all
./tests/database.ps1
python tests/verify_openapi.py --compare-stage R2-A --responses build/verification/round2b/Debug build/verification/round2b/Release
python tests/check_design.py --database LibrarySystem_Test_Integration --fixture auth --compare-database LibrarySystem_Dev
python tests/check_git.py --r2b
```

- [桌面测试](../../tests/release_desktop.ps1)用 Windows UI Automation 操作正式 Release。请保持桌面可交互，避免与自动输入争抢焦点。它只关闭自己创建的客户端和服务端。`dev` 只读认证回归可用 `-BuildDirectory` 指向新构建。其余 [集成套件](../../tests/run_integration.ps1) 仅使用 Integration，不能并行写同一库。`setup` 首次激活，已激活时仅核对。`http` 含 SQL 改号、停启并还原的用例，行版本会变化。`gui` 单测桌面，`all` 包含两部分。GUI 使用单独编译的 Qt Test Release 变体。
- [数据库竞争](../../tests/database.ps1)只写回归副本，成功时固定保留两条归还和一条撤销历史，标识可跳号。观察锁等待需 VIEW SERVER PERFORMANCE STATE 或相应权限。测试中断保留现场，不清库。`--stage` 历史校验按本地标签读文件，校验程序不要带 Python -O。
- [只读检查](../../database/scripts/03_verify.sql)针对 R2-A 结构和两个认证库。以下历史命令只在原库存在时使用，无旧库可省略 SQL 参数。

```powershell
sqlcmd -S '.\SQLEXPRESS' -E -C -b -f 65001 -d LibrarySystem_Dev -i database/scripts/03_verify.sql
python tests/check_design.py --stage R1 --database LibrarySystem_Test_R1 --fixture seed
python tests/check_design.py --stage R2-A --database LibrarySystem_Test_R2A --fixture after --compare-database LibrarySystem_Test_R2A_Migration
python tests/check_design.py --stage R2-A --database LibrarySystem_Test_R2A_Migration --fixture migration
python tests/verify_openapi.py --stage R2-A --compare-stage R1
```

## 6. 图形复核

[渲染脚本](../../tests/render_diagrams.cjs)使用本机已安装的 Mermaid Preview 扩展、Node、Playwright 和 Chrome，无须向外部服务提交图。若 Node 已能解析 playwright，直接运行脚本。以下 NODE_PATH 是本机现有依赖目录的示例，其他环境按实际路径设置。扩展默认从用户目录 .vscode/extensions/vstirbu.vscode-mermaid-preview-2.2.2 读取，可用 MERMAID_PREVIEW_DIR 指定兼容的扩展目录。

```powershell
$env:NODE_PATH = "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules"
node tests/render_diagrams.cjs
```

默认仅在 `build/verification/round2b/diagrams` 生成 SVG 和 PNG，逐张验证解析与绘制事件，检查节点和文字边界。本轮加 --publish 时只写入 evidence/round2b 下的四张设计图。后续版本应另存证据，保留本轮记录。draw.io 采用 XML 结构检查，图面调整仍需人工打开复核。参见[R2-A 验证](../06_testing/round2a_verification.md)和[R1 原始验证](../06_testing/round1_verification.md)。
