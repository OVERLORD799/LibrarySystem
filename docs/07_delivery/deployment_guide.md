# 图书管理系统部署与使用

## 第一次运行

建议使用 Windows 11 x64 和本机 SQL Server。安装数据库组件、恢复备份及授权通常需要管理员协助。正常使用时，已有数据库权限的 Windows 用户可直接双击启动。运行包内含客户端、服务端和所需的应用运行库，无需安装开发工具、Qt SDK、Python 或 PowerShell 7。

1. 将 R5.2 目录完整复制或解压至本机新目录，打开根目录 `00_教师快速评阅指南.pdf`，保留子目录结构。路径可含中文和空格。不要从压缩文件预览窗口启动。
2. 安装 [SQL Server 2022 Express](https://www.microsoft.com/en-us/download/details.aspx?id=108838)，自动恢复脚本要求名为 `SQLEXPRESS` 的本机实例和 Windows 身份验证。确认服务 `SQL Server (SQLEXPRESS)` 已运行。脚本只连接本机 SQL Server 2022 Express 的 SQLEXPRESS 命名实例，且按其默认服务身份授予临时副本只读权限。其他实例不能直接运行此脚本。若由数据库管理员在其他本机兼容实例独立完成了安全恢复，请相应调整服务配置。
3. 从 [Microsoft 下载页](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server?view=sql-server-ver16) 安装 x64 版 **ODBC Driver 18 for SQL Server**。可在“ODBC 数据源（64 位）”的“驱动程序”页核对名称。无需创建 DSN。旧版驱动安装程序若提示缺少运行库，按微软说明安装 [Visual C++ v14 x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170)。
4. 按同批交付的数据库恢复说明将 `LibrarySystem.bak` 恢复到**新库**。默认库名为 `LibrarySystem`。如已有同名库，应另选新名称并调整配置，禁止覆盖原库。如果日常运行程序的 Windows 用户与恢复操作者不同，数据库管理员需先为运行者配置实例登录和目标库用户，授予业务表所需读写及视图查询权限。启动程序无需建库、备份或系统管理员权限。
5. 打开可运行程序目录，核对 `config/server.json`。本机 `.\SQLEXPRESS`、`LibrarySystem` 与端口 `18080` 均匹配时无需编辑。启动器不会建库、恢复备份或创建账户。
6. 双击 **启动程序.bat**。启动器在本机启动服务，通过 --require-schema 只读检查目标库版本标记、七张表的业务权限、关键列和库存视图，核对端口和服务响应，再打开登录窗口。从根目录 `00_演示账户及密码.txt` 或 `请先阅读.txt` 顶部复制登录资料。也可选择《程序使用说明》首页表格里的文字。管理员用于维护图书、读者及查询借阅，普通读者用于选书、借还和查看历史，额度已满的读者用于演示借阅限制。演示口令只在登录窗口输入。
7. 结束时先退出登录并关闭客户端，再双击 **停止服务.bat**。仅关闭客户端会保留本机服务，便于再次打开。移动、删除或替换程序目录前必须先停服。

## 配置与故障定位

`config/server.json` 采用 UTF-8 编码。修改前先关客户端并停服。JSON 中本机实例名的反斜杠写成两个。服务端读取该文件，客户端只接收端口，经本机 HTTP 访问服务。Windows 身份由运行服务的用户决定，不在文件内填写账户密码。

| 配置项 | 默认值 | 何时调整 |
|---|---|---|
| `http.port` | `18080` | 端口冲突时改为其他空闲的整数端口，如 `18180`。服务固定监听 `127.0.0.1` |
| `database.server` | `".\\SQLEXPRESS"` | 与本机实例一致。默认实例填写 `"."` |
| `database.name` | `"LibrarySystem"` | 改为实际恢复的库名 |
| `database.timeoutSeconds` | `4` | 允许 1 至 30 秒。排查连接失败时先核对实例及权限 |
| `database.driver` | `"ODBC Driver 18 for SQL Server"` | 保持原值 |
| `trustedConnection`、`encrypt`、`trustServerCertificate` | 均为 `true` | 前两项固定。第三项用于本机演示实例的自签名证书，配置受信任证书后可改为 `false` |

重复启动会复用同一目录已经启动的服务和客户端。仅当本次启动新建了服务且健康检查失败时，启动器负责结束该服务。其他程序占用端口、手工运行的同名服务以及别处解压的程序都不由当前启动器接管。停止操作通过启动时传给子进程的 Windows 共享内存句柄、进程创建时间和可执行文件位置验证归属。用户应先完成所有读写再停服。

| 现象或退出码 | 处理方法 |
|---|---|
| 2、3 参数或配置错误 | 仅用随包入口。核对文件存在、JSON 格式、字段拼写、引号与端口范围 |
| 4、6 驱动或数据库不可用 | 检查 64 位驱动、SQL 服务、实例、库名和当前 Windows 用户授权。连接恢复后重新启动 |
| 5 端口冲突 | 更改当前包的端口。不要通过进程名批量终止服务 |
| 7 依赖缺失，或提示找不到 Qt 平台插件 | 从原包完整解压到新目录，核对 `client/platforms/qwindows.dll`、`server/libsodium.dll`。不要从第三方网站零散下载 DLL |
| 8 已修改配置 | 先关客户端、停服，再重新启动。即使配置文件遗失，仍可从原目录停止原服务 |
| 9、10 无法确认归属或客户端仍运行 | 在启动服务的 Windows 登录会话内关闭客户端，从原目录运行停止入口 |
| 11、12 进程启动失败或操作繁忙 | 等待已有操作结束，检查目录访问和系统运行库。仍失败时执行下面的只读探测 |
| 能启动但无法登录 | 启动预检不会验证演示账户。请确认恢复的是正确备份，并使用与备份配套的演示账户材料 |

可在可运行程序目录的 Windows PowerShell 中执行以下只读探测。返回 `ODBC OK` 表示已连接到配置指定的数据库。单独的 `--probe` 与匿名健康检查仅执行连通性探测，不能替代启动时的结构与权限检查。

```powershell
.\server\LibraryServer.exe --config .\config\server.json --probe
```

只启动服务或停止当前包的服务时，分别使用下列命令。返回 0 表示成功。停止时若本包没有运行中的服务，也会返回 0。

```powershell
.\scripts\LibraryLauncher.exe --server-only --quiet
.\scripts\LibraryLauncher.exe --stop --quiet
```

## 维护者重新打包

以下步骤仅供重新构建程序时使用。在项目根目录按工程构建说明准备标准 MSVC x64 Release、Qt 6.12.1、CMake、Python 3.10 以上 x64 及固定依赖，并保持 `LIBRARY_UI_DRIVER=OFF`。Windows PowerShell 5.1 可执行打包命令，目标目录必须尚不存在。

```powershell
.\tools\distribution\build_program.ps1 -BuildDirectory build/msvc-x64 -OutputDirectory "build/可运行程序"
```

脚本从指定构建目录的 `bin/Release` 选取程序，另行编译静态链接运行库的启动器。使用 `windeployqt` 暂存并按实际用途选取 Qt DLL 和 Windows、SVG 插件，以 `dumpbin` 检查 x64 依赖并从 Visual Studio 可再分发目录复制所需 CRT。运行时不读取构建目录。默认依赖缓存为 `build/deps`，可用 `-DepsDirectory` 指定。首次打包从官方来源下载并验证两份 Qt 源码归档及两份 MIT 许可文件，默认缓存为 `build/distribution-sources`。离线打包可用 `-SourceCache` 指向预先核验的同名文件目录。

程序目录的 **第三方软件许可.txt** 说明 Qt 库的替换和重新链接方法。`licenses` 含 LGPL、GPL、Qt 组件说明、对应源码及其他开源依赖的许可。再次分发前应核对 [Qt 开源使用要求](https://www.qt.io/development/open-source-lgpl-obligations) 和 [Microsoft Visual Studio 2026 可再分发列表](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution) 及适用的本机许可。

可用 `python tools/distribution/test_program.py "build/可运行程序"` 验证独立副本启动与故障处理。默认只读探测本机 `LibrarySystem_Dev`，也可通过 `--database LibrarySystem_RestoreValidation_R5` 指定已建的恢复验证库。脚本不执行登录、GUI 操作或业务写入。跨机器运行仍需在另一台符合环境要求的机器按第一节实际复核。
