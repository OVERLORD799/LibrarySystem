# LibrarySystem 课程交付物清单

**核对日期为 2026 年 12 月 27 日。** 只使用项目根目录下的 `delivery/named/`。同层实名 ZIP 使用单人组课程文件名，另保留一份字节相同的 `LibrarySystem_R5_Candidate.zip` 作为复核入口。解压后的顶层名称为 `LibrarySystem_R5_Candidate`。不要提交两份。上一级试制品及内部测试材料仅供追溯。

## 版本和边界

| 项目 | 交付版本或用途 |
| --- | --- |
| 业务代码基线 | 经负责人批准的 `integration/business` 78fb1f1，主线 `v1.0.0` 为双亲合并 5f2cb1c |
| 发布来源 | `integration/release` 的 `e8edf55f2fe26f214fa16db9bbdfc20078289738`。之后保留实测记录、检查工具和交付说明，应用及包内源码不变 |
| 元数据 | CMake 和 OpenAPI 沿用 0.4.0，HTTP 共 19 条路径、36 项操作。本轮未另建标签 |
| 程序 | MSVC 19.52 x64 Release，CRT 14.52.37025，Qt 6.12.1，cpp-httplib 0.72.0，nlohmann/json 3.12.0，libsodium 1.0.23 |
| 数据库 | SQL Server 2022 Express 16.0.1000.6，兼容级别 160。库 `LibrarySystem`，结构 round2b，演示标记 course-r5 |
| 运行条件 | 本机 SQL Server、Windows 集成身份与 64 位 ODBC Driver 18。自动恢复限定 `.\SQLEXPRESS` 和默认服务身份。普通运行不需要 SDK |

## 三类材料

解压共 **198 个文件、100,411,220 字节**，其中 SHA256SUMS.txt 按相对路径记录其余 197 个文件。下面是主要文件的独立摘要，完整目录和两份 ZIP 经逐项比对。

| 位于顶层的项目 | 文件数 | 核对内容 |
| --- | ---: | --- |
| `01_设计文档` | 2 | 可编辑报告及版式固定的 PDF 各 30 页。单人组封面和分工保留在离线材料 |
| `02_数据库备份` | 8 | FULL 备份、恢复入口和依赖，2 页恢复说明。图书类别、书目、副本、读者类别、读者、账户、借阅初始行数依次为 8、24、56、3、10、11、13 |
| `03_程序/可运行程序` | 33 | 88,929,712 字节。客户端、服务端、启动器、配置、两个批处理、Qt 插件、运行库、许可和对应 Qt 源码归档 |
| `03_程序/项目源代码` | 152 | 冻结提交的 151 项应用源码、资源、测试、SQL 和构建文件，另有一份源码构建说明 |
| `03_程序/程序使用说明.pdf` | 1 | 3 页，环境、启停、账户、操作、故障处理 |
| `请先阅读.txt` 和 `SHA256SUMS.txt` | 2 | 阅读顺序及完整性校验 |

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| `LibrarySystem_R5_Candidate.zip` | 73,810,840 | `eb78d4bfd9e82019cb52d1fb1ea863d96cfae53afeb8088f3d6297cfb0502933` |
| `01_设计文档/图书管理系统设计及开发.docx` | 1,794,549 | `3056143386eef46cca3d4448ce067d4cfc0d9008214138fc47b495e96a5f97ea` |
| `01_设计文档/图书管理系统设计及开发.pdf` | 3,083,167 | `c6d0a19dc61cb9e7922226e1d172ffdc91998c3d9f8c87030ced802093b39e12` |
| `02_数据库备份/LibrarySystem.bak` | 5,230,592 | `7660e13b8b0702880e5bcf143a420db10fa55bd9ec2368f055ea0df170491591` |
| `02_数据库备份/数据库恢复说明.pdf` | 207,715 | `fcbff9b07bd75a2247cfeba713f8186aea96d640a10bebbeb4500f2fd537777b` |
| `03_程序/可运行程序/client/LibraryClient.exe` | 496,128 | `23fbe9a96bb7089d4af61d852a7d83bc2af7b8edb879f8688efff5ec9b92612f` |
| `03_程序/可运行程序/scripts/LibraryLauncher.exe` | 414,208 | `13e3a4b38fe56d6ff4f2ef2f6b0e03f2d82a429230fc4c27fbf097b61a221e14` |
| `03_程序/可运行程序/server/LibraryServer.exe` | 882,688 | `68c40beae1ea8d5e78f81a333f519574f62382635a8c18e8059b6ec8692a885e` |
| `03_程序/程序使用说明.pdf` | 445,584 | `a8823e05c40aa6b17ec8d17eae6ce79df1baf51142e26b89015a89ef8b37468f` |
| `SHA256SUMS.txt` | 23,717 | `eadf09f5d8f5d95d7dc23cfe7b4aba6c8bb604bc8de662c42c0d3e6110b9b1c6` |

## 复核步骤

在原工程根目录执行。第一条只使用 Python 标准库及 Git，检查测试记录和压缩包。第二条读取各工作树的冻结原件、受保护的本地单人组设置，核对发布白名单、实名文件名、目录、两份 ZIP、报告、程序、备份和摘要。默认不要移除 `--verify-only`。如需在原机另行复现，改用尚未存在的 `--dest`，再去掉此开关。新生成的包要重新验证。

```powershell
python -B tests/check_release.py --archive delivery/named/LibrarySystem_R5_Candidate.zip
python -X utf8 -B tools/release/package.py --dest delivery/named --backup ../library_system_r5_database/build/r5/backup/LibrarySystem.bak --program build/r5/final_program --manuals build/r5/manuals --report ../library_system_r5_report/build/r5/release04/pass2 --member-file build/r5/member.local.json --commit e8edf55f2fe26f214fa16db9bbdfc20078289738 --verify-only
```

采用带 pypdf 的 Python 和 PowerShell 7 时，可运行下列检查。隐私脚本只向子进程的私有输入管道交接需要比对的值。数据库检查还要求本机制作用过的隔离数据库及 msdb 历史。它在独立激活演练库中验证四次受保护的脚本重放，显式回滚。正式库与恢复库仅检查。

```powershell
./tests/release_privacy.ps1 -Archive delivery/named/LibrarySystem_R5_Candidate.zip -Python python
./tests/release_postflight.ps1
```

- [源码构建与部署](deployment_guide.md) · [数据库与演示卡](database_restore_guide.md) · [报告生成](../../tools/course_report/README.md) · [打包工具](../../tools/release/package.py) · [两份手册生成](../../tools/release/manuals.py)
- [解压、口令检查、部署和实窗](../06_testing/evidence/r5/candidate.txt) · [源码重建](../06_testing/evidence/r5/rebuild.txt) · [恢复复核](../06_testing/evidence/r5/recovery.txt) · [独立审计](../06_testing/evidence/r5/qa/named/results.md)

## 单独保管与最终归档

1. 源库、八个恢复副本、开发库、分支、构建缓存、评分及调试记录保留在制作环境。包中只有一份正式备份。数据库备份头含 SQL Server 写入的实例名称与 Windows 登录身份，演示账户含必要的密码验证信息。正式报告及压缩包名含获准使用的单人组信息。仅向获授权的课程评阅人交付。
2. 离线卡 `secrets/r5_demo_card.secret` 含演示口令，单独交接。不要将卡、DPAPI 文件或本机的私有分组资料放入压缩包。原厂 Qt 二进制中有供应商构建标记，已对照 SDK 逐字节核对。
3. 本机未找到可创建 RAR 的程序。课程最终归档需用真正的 RAR 工具压缩已核验的顶层目录，沿用单人组文件名。不要改 ZIP 扩展名。另行解压后逐项核对本表清单和 SHA256SUMS.txt，重算新压缩包摘要，再由负责人确认提交时间和接收方式。尚未向外发送。

从 ZIP 或后续的 RAR 解压至全新目录后，可用以下命令将全部 198 个文件直接与原已验证的 ZIP 对照。将 `--extracted` 后的路径换成实际解压目录。不要先编辑其中的配置。这里验证文件集合和字节内容，RAR 格式本身仍需用归档工具核对。

```powershell
python -B tests/check_release.py --archive delivery/named/LibrarySystem_R5_Candidate.zip --extracted delivery/named/LibrarySystem_R5_Candidate
```
