# LibrarySystem 数据库恢复与故障排查

## 1　从课程包恢复

评阅入口为根目录的 `00_教师快速评阅指南.pdf`。《数据库恢复说明》提供两条互斥路径。第 1 页列出默认实例的命令，第 2 页核对环境及权限，第 3–5 页在 SSMS 中手动还原和核验，第 6 页配置实例、库名与端口，第 7 页区分引擎兼容性、脚本支持和已实测运行环境，第 8 页排障。脚本执行策略受限时直接采用手动路径，避免变更系统策略。

备份来自 SQL Server 2022。微软[还原版本限制](https://learn.microsoft.com/en-us/troubleshoot/sql/database-engine/backup-restore/backup-restore-operations)明确排除还原至 2019 或更早引擎。SQL Server 2025 [支持从 2022 升级](https://learn.microsoft.com/en-us/sql/database-engine/install-windows/supported-version-and-edition-upgrades-2025?view=sql-server-ver17)。本机实测仅限 2022 Express 的 `.\SQLEXPRESS`。对于 2022 Developer、Standard、自定义实例以及 2025 Express，可参考微软[将备份还原到新位置](https://learn.microsoft.com/zh-cn/sql/relational-databases/backup-restore/restore-a-database-to-a-new-location-sql-server?view=sql-server-ver17)尝试手动恢复，需另行核验数据库特性、权限、驱动和实际登录。

适用于本机 Windows 10 或 11、SQL Server Express 2022 默认命名实例 `.\SQLEXPRESS`、64 位 Windows PowerShell 5.1 或 PowerShell 7。自动脚本固定该命名实例，按默认服务身份授予临时副本读取权限，不主动核验服务登录名。若服务身份不同或无法读取副本，请改用手动路径。其他实例请由数据库管理员独立安全恢复，再按实际情况修改应用配置。程序另需 64 位 ODBC Driver 18 for SQL Server。先将压缩包完整解压到本地磁盘，关闭准备连接新库的程序。恢复由有权限创建和检查数据库的 Windows 用户执行。启动应用的 Windows 身份也需要访问目标数据库。

1. 进入课程包的 `02_数据库备份` 目录，确认 `LibrarySystem.bak`、`restore_course.ps1`、`restore.ps1`、`common.ps1`、`media.ps1`、`schema.sql`、`verify.sql` 位于同一目录。原始备份为 5,230,592 字节。
2. 请在该目录打开 PowerShell。先用 `Get-ExecutionPolicy` 检查策略。仅在允许执行已确认来源的本地脚本时运行下方命令。脚本仅接受尚未使用的库名。若本机已有 `LibrarySystem`，先停下核对来源，保留现有库。可选用第 3 节的独立副本。
3. 等待 `RESTORE DATABASE`、`DBCC CHECKDB`、`Course consistency` 和 `Metadata` 四项均显示 `PASS`。若中途失败，请保留现状和脱敏错误编号。

```powershell
.\restore_course.ps1 -Database LibrarySystem
```

入口已固定本次备份的 SHA-256，详见[清单](release_manifest.md)。脚本使用 Windows 集成身份，沿用本机执行策略。它先核对 SHA-256，再将备份复制到当前用户新建的临时目录。SQL Server 服务账户只能读取这份副本。脚本检查备份头、逻辑文件、校验和及目标名称，使用 `WITH MOVE` 将数据文件和日志文件写入当前实例的默认目录，生成全新物理文件名。恢复结束后移除本次临时副本，保留课程包原件。脚本没有覆盖恢复选项。

## 2　检查数据和登录

| 表 | 初始行数 | 含义 |
| --- | ---: | --- |
| BookCategories | 8 | 图书类别 |
| Books | 24 | 书目 |
| BookCopies | 56 | 实体副本 |
| ReaderCategories | 3 | 本科生、研究生、访学人员 |
| Readers | 10 | 虚构的演示读者 |
| Accounts | 11 | 一名管理员和十名读者 |
| Loans | 13 | 在借 6、已归还 5、已撤销 2 |

初始可借 50 册。《呐喊》三册均可借，《围城》两册均借出。备份制作时一笔在借已逾期。程序按当前 UTC 计算逾期，未来恢复时逾期数可能发生变化。归还和撤销后历史仍会保留。

服务端外部 JSON 的 `database.server` 填本机实例，`database.name` 与实际恢复的库名一致。默认目标为 `LibrarySystem`。双击可运行程序目录下的“启动程序.bat”，待启动器打开客户端后登录。在根目录 `00_演示账户及密码.txt` 查看三个账户。`请先阅读.txt` 开头和《程序使用说明》首页也有同一组登录资料。

| 登录名 | 用途 |
| --- | --- |
| librarian | 管理员，查询或维护书目，查看全体借阅历史 |
| 20260001 | 普通读者，初始在借 0 册，上限 5 册，借期 30 天 |
| 20260002 | 满额读者，初始在借 3 册，上限 3 册，借期 14 天 |

程序通过恢复库中的 Argon2id 编码验证密码。教师在其他 Windows 账户下恢复后使用同一演示卡即可，无需开发者的凭据文件。不要在此库运行开发账户初始化。仅供课程离线演示。请勿把口令写入配置、源码或日志。

## 3　独立复验与故障处理

需要保留原始展示状态时，可将第 1 节命令的 `-Database LibrarySystem` 改为 `-Database LibrarySystem_R5_QA_Demo01`，然后把测试服务的数据库名称改为该新库。若该名称也已使用，请把 Demo01 换成其他 1 至 24 位字母数字，保留 `LibrarySystem_R5_QA_` 前缀。首次恢复至其他机器时不要使用 `-CompareToSource`。此开关只供本机同时持有原始正式库且尚未修改时逐项比较。

| 提示或现象 | 处理方法 |
| --- | --- |
| 数据库已存在 | 不执行覆盖。核实当前实例和库名，改用未占用的独立演练库 |
| SHA-256 不符 | 停止恢复，重新获得完整的原始课程包并核对清单 |
| 无法连接或 SQL 18456、262 | 核查本机实例名、服务运行状态和 Windows 登录的连接及建库权限 |
| SQL 3201、3013 或临时文件访问失败 | 核查临时目录、可用空间和 SQLEXPRESS 服务的文件读取权限。不要给整个用户目录放权 |
| SQL 版本或文件不匹配 | 核实为 2022 Express 及该课程单一完整备份。旧版本无法直接恢复该备份 |
| 结构或业务检查失败 | 保留新库和备份，记录错误编号。只有初始未写入的演示数据符合脚本的严格行数要求 |
| 恢复成功却无法启动 | 检查 ODBC Driver 18、服务端配置的实例与库名、运行账户的数据库权限及回环端口 |
| 登录失败 | 确认从本批 `00_演示账户及密码.txt` 复制密码，未带入空格或换行，并检查服务端是否指向了开发库或其他副本 |

## 4　制作方复现

使用源码树的 `tools/release_database/`。首次制作与恢复是两条独立路径。下列命令只适用于没有同名库和私有文件的制作环境。必须已完成项目的 x64 Release 构建，`build` 目录已经存在。

```powershell
.\tools\release_database\install.ps1 -Create -SodiumDll .\build\msvc-x64\bin\Release\libsodium.dll -CredentialFile .\secrets\r5_demo.dpapi
.\tools\release_database\backup.ps1 -OutputDirectory .\build\course_backup
```

安装器检查新库名与私有文件，先用项目锁定的 libsodium 产生各自独立的随机凭据及 Argon2id 编码，三份演示凭据仅在本机以当前用户 DPAPI 加密保存。用新建库的 GUID 绑定当前 SQL 会话，单个外层事务内执行 `01_schema.sql` 和 `06_course.sql`，预置管理员并激活，建立读者和账户，写入演示数据，复核后提交。结构标记为 `round2b`，发布标记为 `course-r5`。开发和测试初始化入口继续限制原有样例身份。建库本身在事务外，失败时须保留可能已创建的库和私有文件，由负责人核实。脚本不会自动删除、重建或覆盖。

制作方按需在受控环境运行 `export_card.ps1 -CredentialFile .\secrets\r5_demo.dpapi -ExportPrivateCard`。新建的 `secrets/r5_demo_card.secret` 仅当前用户可读。R5.1 及后续文档更新直接读取已有的私有源卡，按[清单](release_manifest.md)生成三份含演示口令的交付文档。源卡本身和 DPAPI 文件留在制作机。重复导出会停止。其他读者的随机凭据不留存。每次全新制作的随机盐、密码、时间和备份校验值均不同，应使用本次生成的备份、校验值和演示卡配套验证。

备份为单一 `FULL`、`COPY_ONLY`、`CHECKSUM`，兼容级别 160。逻辑数据文件 `LibrarySystem` 与日志文件 `LibrarySystem_log` 初始各 8 MiB。该格式包含数据库里演示账户的密码编码，以及 SQL Server 原生的实例名与执行登录名元数据。不要修改二进制内容。仅将完整备份交给获授权的课程评阅人。
