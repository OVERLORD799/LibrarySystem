# 开发环境与可复现构建

所有命令在项目根目录使用 PowerShell 7 执行。示例采用 Visual Studio Build Tools 2026 的 MSVC x64。构建目录、工具缓存和本机配置均由 Git 忽略。预设见 [CMakePresets.json](../../CMakePresets.json)。

## 1. 本机工具链与回归环境

| 组件 | 版本与用途 |
| --- | --- |
| Windows 11 x64 | 10.0.26300，Windows SDK 10.0.26100.0 |
| Visual Studio Build Tools 2026 | 18.13.12514.329，MSVC 工具目录 14.52.37025，cl 19.52.37032 x64 |
| CMake / MSBuild | 4.3.1-msvc1 / 18.13.2，生成器 Visual Studio 18 2026 |
| Qt SDK | 6.12.1 MSVC 2022 x64，动态链接，Qt Widgets、Network、Designer、uic。使用本机 MSVC 2026 编译应用 |
| cpp-httplib / nlohmann/json | 0.72.0 / 3.12.0，固定版本和 SHA-256，见[依赖脚本](../../cmake/server_dependencies.cmake) |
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

需要编辑窗口时用 `build/deps/qt-6.12.1/bin/designer.exe` 打开 [health_window.ui](../../src/client/health_window.ui)。构建时 AUTOUIC 生成头文件，无需提交生成物。

## 2. 构建与单元测试

```powershell
cmake --preset msvc-x64
cmake --build --preset debug --parallel 5
ctest --preset debug
cmake --build --preset release --parallel 5
ctest --preset release
```

输出目录为 `build/msvc-x64/bin/Debug` 与 `build/msvc-x64/bin/Release`。两个目录各有 LibraryClient.exe、LibraryServer.exe、服务端脱敏配置示例及 Qt 运行文件。首次配置服务端会从版本标签下载两个单头文件，可预先放置 `build/deps/httplib.h` 和 `build/deps/nlohmann/json.hpp` 供离线构建，CMake 仍会验证摘要。

只编译一个进程时使用单独的二进制目录。server-only 不查找 Qt，client-only 不下载服务端依赖也不链接 ODBC。

```powershell
cmake --preset server-only
cmake --build --preset server-only --parallel 5
ctest --test-dir build/server-only -C Release --output-on-failure
cmake --preset client-only
cmake --build --preset client-only --parallel 5
```

VS Code 中保留原有“生成活动文件”任务。该任务仅用于单文件练习。完整工程在 CMake Tools 中选择 msvc-x64 预设和相应构建目标，或执行以上命令。缺少 Qt 时先构建 server-only。配置时可见可选 Vulkan 头文件未找到的提示，本机 Widgets 构建已验证可用。

## 3. 测试数据库

**本机已完成新装和迁移演练，已有环境直接使用下面的只读复核。** 配置默认指向 LibrarySystem_Test_R2A。LibrarySystem_Test_R1 保留原版，不在那里测试写入。新装库的 seed 是首次导入，after 是双连接测试后的状态，migration 是在新库从 R1 样例升级。三个库可各自只读复核。

```powershell
$env:PYTHONUTF8 = '1'
sqlcmd -S '.\SQLEXPRESS' -E -C -b -f 65001 -d LibrarySystem_Test_R2A -i database/scripts/03_verify.sql
python tests/check_design.py --stage R1 --database LibrarySystem_Test_R1 --fixture seed
python tests/check_design.py --database LibrarySystem_Test_R2A --fixture after --compare-database LibrarySystem_Test_R2A_Migration
python tests/check_design.py --database LibrarySystem_Test_R2A_Migration --fixture migration
```

仅在**没有同名库的新环境**按下列顺序复现。当前 Windows 身份需有本机建库权限，数据库测试需能观察 SQL 锁等待。遇同名、部分初始化或测试中断应保留现场并检查，禁止删除或覆盖。使用新名称时同时更新命令和本机私有配置，演练库必须保留名称前缀。

```powershell
./tools/new_test_database.ps1 -Database LibrarySystem_Test_R2A
python tests/check_design.py --database LibrarySystem_Test_R2A --fixture seed
./tests/database.ps1 -Database LibrarySystem_Test_R2A
python tests/check_design.py --database LibrarySystem_Test_R2A --fixture after
./tests/migration.ps1 -Database LibrarySystem_Test_R2A_Migration
python tests/check_design.py --database LibrarySystem_Test_R2A_Migration --fixture migration
```

- [新装](../../tools/new_test_database.ps1)按结构、禁用管理员预置、可选测试数据分步执行。该测试脚本包含全部三步。凭据初始化未实现，没有可登录的样例账户。
- [事务测试](../../tests/database.ps1)只用于配置未改且无其他写入者的专用样例库。观察锁需 VIEW SERVER PERFORMANCE STATE 或相应权限。失败分支回滚，每次成功竞争会增加两条已归还历史并保留，IDENTITY 可能跳号。
- [演练](../../tests/migration.ps1)只从本地 v0.1.0 标签重建隔离库，用模拟台账验证升级和拒绝路径，不读取或修改现存 R1 数据。其他场景见[升级限制](../03_database/physical_design.md)。
- [只读核验](../../tests/check_design.py)只需 Python 标准库，传 --database 时另需 sqlcmd。不传该参数可以离线核对文档、矩阵和定义。历史阶段以本地标签为依据，无需切换分支。新环境无原 R1 库时使用 `python tests/check_design.py --stage R1`。

## 4. 本机启动与配置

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

```powershell
./tests/smoke.ps1 -Configuration Debug
./tests/smoke.ps1 -Configuration Release -UseBundledDefaults
python tests/check_design.py
python tests/check_git.py --r2a
```

[进程联调](../../tests/smoke.ps1)默认使用临时回环端口。UseBundledDefaults 在正常场景检查输出配置与模板一致并使用默认端口 18080，需先关闭手动运行的服务。模拟不存在的数据库以验证 503，无需停止 SQL 服务。脚本只结束自己启动的进程。配置、响应和截图保存在 `build/verification/round2a`，不覆盖 R1 证据。CMake 每次构建服务端目标时按内容同步示例，私有配置须另存并显式指定。

以下可选验证工具不链接到客户端或服务端。本机已有被忽略的 Python 工具目录。仅新环境缺包时按固定版本准备，现有环境从 PYTHONPATH 行开始。

```powershell
python -m pip install --target build/verification/openapi_tool --only-binary=:all: openapi-spec-validator==0.7.2 PyYAML==6.0.3 jsonschema==4.25.1
$env:PYTHONPATH = (Resolve-Path build/verification/openapi_tool).Path
python tests/verify_openapi.py --stage R1
python tests/verify_openapi.py --compare-stage R1 --responses build/verification/round2a/Debug build/verification/round2a/Release
```

没有联调报文时可省略 --responses，此时不检查真实响应。测试脚本使用 Python 断言，不加 -O。--compare-stage R1 会分别比较操作本身及展开共享定义后的差异。历史与当前阶段由[基线清单](../../tests/baselines.json)区分。

## 6. 图形复核

[渲染脚本](../../tests/render_diagrams.cjs)使用本机已安装的 Mermaid Preview 扩展、Node、Playwright 和 Chrome，无须向外部服务提交图。若 Node 已能解析 playwright，直接运行脚本。以下 NODE_PATH 是本机现有依赖目录的示例，其他环境按实际路径设置。扩展默认从用户目录 .vscode/extensions/vstirbu.vscode-mermaid-preview-2.2.2 读取，可用 MERMAID_PREVIEW_DIR 指定兼容的扩展目录。

```powershell
$env:NODE_PATH = "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules"
node tests/render_diagrams.cjs
```

默认仅在 `build/verification/round2a/diagrams` 生成 SVG 和 PNG，逐张验证解析与绘制事件，检查节点和文字边界。R2-A 编制报告时加 --publish 才更新六张正式图片。后续版本应另存证据，保留本轮记录。draw.io 采用 XML 结构检查，图面调整仍需人工打开复核。参见[R2-A 验证](../06_testing/round2a_verification.md)和[R1 原始验证](../06_testing/round1_verification.md)。
