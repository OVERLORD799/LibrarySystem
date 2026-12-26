# 开发环境与可复现构建

所有命令在项目根目录使用 PowerShell 7 执行。示例采用 Visual Studio Build Tools 2026 的 MSVC x64。构建目录、工具缓存和本机配置均由 Git 忽略。预设见 [CMakePresets.json](../../CMakePresets.json)。

## 1. 本轮实测版本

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

**本机已建 LibrarySystem_Test_R1，直接进入第 4 节。** 仅在新环境或确需额外隔离库时使用[初始化脚本](../../tools/new_test_database.ps1)。它要求本机实例允许当前 Windows 身份创建数据库。遇到同名库直接退出，不覆盖、不重建、不删除。自定义新库名须以 LibrarySystem_Test_ 开头，随后同步修改本地配置中的 database.name。

```powershell
./tools/new_test_database.ps1 -Database LibrarySystem_Test_R1
sqlcmd -S '.\SQLEXPRESS' -E -C -b -f 65001 -d LibrarySystem_Test_R1 -i database/scripts/03_verify.sql
```

SQL 文件均为 UTF-8。SSMS 中先选中正确数据库，再执行只读校验脚本。勿对其他库手动重放建表或导入脚本。示例中的全部账户均禁用，仅用于验证表关系。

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

## 5. 集成验证与可选契约校验

```powershell
./tests/smoke.ps1 -Configuration Debug
./tests/smoke.ps1 -Configuration Release -UseBundledDefaults
./tests/database.ps1 -Database LibrarySystem_Test_R1
python tests/check_design.py --database LibrarySystem_Test_R1
```

[进程联调](../../tests/smoke.ps1)默认使用临时回环端口，UseBundledDefaults 在正常场景使用默认端口 18080，需提前关闭自己手动运行的服务。无效库名模拟数据库不可用，不停止 SQL 服务。脚本只结束自己启动的进程。测试生成的配置、响应和窗口截图位于 `build/verification`。

[数据库测试](../../tests/database.ps1)仅在未被业务使用的原始种子库执行，确保没有其他写入者。测试账户需能观察锁等待，涉及 VIEW SERVER PERFORMANCE STATE 权限。负例在事务中回滚，真实竞争用例仅清理本次插入的已归还测试行，标识列可能跳号。若断言中断，应检查现状，不可用删除数据库的方式重试。

[文档检查](../../tests/check_design.py)仅用 Python 标准库，省略 --database 时不访问 SQL Server。指定测试库后还会调用本机 sqlcmd，核对字段类型、长度、空值规则、ER 关系和删除策略。

以下工具只用于检查 OpenAPI，不参与 CMake、客户端或服务端运行。本机已在受忽略的目录中安装。首次复现可执行第一行，再在同一终端运行后续命令。

```powershell
python -m pip install --target build/verification/openapi_tool --only-binary=:all: openapi-spec-validator==0.7.2 PyYAML==6.0.3 jsonschema==4.25.1
$env:PYTHONPATH = (Resolve-Path build/verification/openapi_tool).Path
python tests/verify_openapi.py --responses build/verification/Debug build/verification/Release
```

没有生成联调报文时可省略 --responses，只检查规范、示例与跨文件引用。详细结果见[第一轮验证报告](../06_testing/round1_verification.md)。
