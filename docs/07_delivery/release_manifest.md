# LibrarySystem 课程交付物清单

**R5.2 教师评阅版 · 2026 年 12 月 28 日**　仅使用未压缩的 `delivery/named/LibrarySystem_R5_Candidate/`。同级两个 ZIP 和上级早期 ZIP 只保留历史，不含全部新资料。候选目录仅供获授权的教师离线评阅。

## R5.2 当前候选目录

共 **201 个文件、100,928,138 字节**。`SHA256SUMS.txt` 记录其他 200 个文件。相对更新前的 200 文件版本，新增 1 份指南，修改 4 份文档并重算清单。其余 195 个文件逐字节不变，含账户卡、两份正式设计报告、完整备份、恢复脚本、33 个运行文件和 152 个源码目录文件。核对 [25 项验收](../06_testing/round5_2_verification.md)及[独立评阅](../06_testing/teacher_review.md)。

| 变化 | 相对路径 | 字节数 | SHA-256 |
| --- | --- | ---: | --- |
| 新增 | `00_教师快速评阅指南.pdf` | 236,381 | `675b880b25f796ee58265cddd51adeb5d340d46af39b661f385c3d43a03ca992` |
| 保留 | `00_演示账户及密码.txt` | 1,137 | `0ca8855c3336ae50159b921c8aa5a67044aaa5cb75987bb559be7ea7d9742edc` |
| 更新 | `请先阅读.txt` | 2,426 | `f903d430e1979adbb39064d7660870427204d8aaa537f732ddfe685ffdb6eb74` |
| 更新 | `README.md` | 6,989 | `3536634717beab50a4723aba5a24484719922ee5f0de5ce4c4ed84a72277b210` |
| 更新 | `02_数据库备份/数据库恢复说明.pdf` | 382,933 | `2a6130836517f20b14314ab7b52e6771e9586a51a23601897bcfc52f90e12964` |
| 更新 | `03_程序/程序使用说明.pdf` | 541,412 | `d4cadfc331a40e2b8ac581d24ca68593c4e865c7ea9556959dfa8270c1369494` |
| 重算 | `SHA256SUMS.txt` | 23,986 | `9000f92c221ba206b23a8edf54fe51eafa9f883ccf59a21cd70732e92d7215ed` |

## R5.1 归档

共 **200 个文件、100,576,289 字节**。`SHA256SUMS.txt` 按相对路径列出其余 199 个文件。对照 R5 历史 ZIP，195 个文件的内容不变，包含设计报告两个版本、数据库备份、恢复说明、程序、运行库及全部包内源码。[原账户交付验收](../06_testing/round5_1_verification.md)记录新增评阅指南前的结果。此次仅新增课程包根目录的 `README.md`，同步更新文件清单。

| 变化 | 相对路径 | 字节数 | SHA-256 |
| --- | --- | ---: | --- |
| 新增 | `README.md` | 5,135 | `7390e6adfd3dfdfe45b6f64e0f5f01fc0adfd24fe7c71f8ae2b4d760167421a5` |
| 新增 | `00_演示账户及密码.txt` | 1,137 | `0ca8855c3336ae50159b921c8aa5a67044aaa5cb75987bb559be7ea7d9742edc` |
| 更新 | `请先阅读.txt` | 2,161 | `6845e6d7b3885c37c5f3ff28aa934de7060fe4a4ad7904c4708dd13187a3572a` |
| 更新 | `03_程序/程序使用说明.pdf` | 603,379 | `c1c3ff72448be5f4cb1440251fc270a87da7f97403921e113f6433fe96ec3f36` |
| 重算 | `SHA256SUMS.txt` | 23,888 | `4555bb7536719db82a9bbf404224410082a2290300962fb051712015c7e60b8d` |

仅两份根目录文本和使用说明首页可显示 `librarian`、`20260001`、`20260002` 的对应演示口令，每个位置每组一次。`secrets/r5_demo_card.secret` 仅是制作机输入，源卡、DPAPI 文件及真实开发和测试凭据均不随包交付。请勿将密码复制到 Git、聊天、截图或日志中。

## 当前目录复核

`-Candidate` 默认只接受当前 201 文件版本。旧版 200 文件目录如需单独追溯，须显式使用 `-HistoricalR51`。旧 ZIP 仅用文末的 `-Archive` 独立检查。三种结果分开记录。

在制作机的工程根目录打开 PowerShell 7。使用本机文档环境中的 Python 3.12、ReportLab 4.4.9、pypdf 6.10.0、pdfplumber 0.11.9、pypdfium2 5.14.0，保留原 Windows 字体和本机受保护凭据。`release_privacy.ps1` 校验目录内容、明文范围和清单。`course_login.py` 从 PDF 原样选取三组登录信息，启动包内服务端，只在已有的 `LibrarySystem_R5_Screenshots` 恢复副本上登录、查询及注销。该命令需要 sqlcmd，前后各核对正式库和恢复库的七表内容。

```powershell
$docPy = "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
./tests/release_privacy.ps1 -Candidate delivery/named/LibrarySystem_R5_Candidate -Python $docPy
& $docPy -I -B tests/course_login.py
```

[当前生成器](../../tools/teacher_delivery.py)从当前未压缩候选目录、[仓库 README](../../README.md)、[手册源文件](../../tools/review_kit/)和受保护的演示卡在内存重建可变材料。执行 `& $docPy -B tools/teacher_delivery.py` 默认只比较。写入模式还需要来源清单指纹和代码中的核准目标指纹。脚本拒绝变动任何受保护文件，清单最后写入。与 R5.1 的 [199 项原清单](../06_testing/evidence/r52/before.sha256) 比较的约束独立于 ZIP。历史 [R5.1 生成器](../../tools/course_access.py)用于原版本复验，保留原始 ZIP 和当时的项目导读指纹，不能对当前目录套用旧发布流程。

用 `& $docPy -I -B tests/teacher/check_handouts.py --render` 检查 46 页 PDF，脱敏后才保存程序说明第 1 页预览。另需本机 Poppler、SQL Server 和两个指定恢复副本。环境和操作边界见[本轮复验方法](../06_testing/round5_2_verification.md)。

## 版本和边界

| 项目 | 交付版本或用途 |
| --- | --- |
| 业务代码基线 | 经负责人批准的 `integration/business` 78fb1f1，主线 `v1.0.0` 为双亲合并 5f2cb1c |
| 发布来源 | `integration/release` 的 `e8edf55f2fe26f214fa16db9bbdfc20078289738`。之后保留实测记录、检查工具和交付说明，应用及包内源码不变 |
| 元数据 | CMake 和 OpenAPI 沿用 0.4.0，HTTP 共 19 条路径、36 项操作。本轮未另建标签 |
| 程序 | MSVC 19.52 x64 Release，CRT 14.52.37025，Qt 6.12.1，cpp-httplib 0.72.0，nlohmann/json 3.12.0，libsodium 1.0.23 |
| 数据库 | SQL Server 2022 Express 16.0.1000.6，兼容级别 160。库 `LibrarySystem`，结构 round2b，演示标记 course-r5 |
| 运行条件 | 本机 SQL Server、Windows 集成身份与 64 位 ODBC Driver 18。自动恢复限定 `.\SQLEXPRESS` 和默认服务身份。普通运行不需要 SDK |

## R5 历史 ZIP 基线

解压共 **198 个文件、100,411,220 字节**，其中 SHA256SUMS.txt 按相对路径记录其余 197 个文件。以下十项仅用于复验历史 ZIP，其中的旧使用说明和清单摘要不适用于新版目录。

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

## R5 历史验收复核

保留[原始交付报告](../06_testing/round5_verification.md)与两份历史 ZIP。以下命令核对压缩包指纹、CRC、原文件清单和历史验收记录，并对历史包继续执行零明文检查。历史 `--extracted` 参数仅适用于原 R5 ZIP 的未修改解压副本。

```powershell
python -B tests/check_release.py --archive delivery/named/LibrarySystem_R5_Candidate.zip
./tests/release_privacy.ps1 -Archive delivery/named/LibrarySystem_R5_Candidate.zip -Python $docPy
```

- [源码构建与部署](deployment_guide.md) · [数据库与演示卡](database_restore_guide.md) · [报告生成](../../tools/course_report/README.md) · [R5 打包工具](../../tools/release/package.py) · [R5 原始手册生成](../../tools/release/manuals.py)
- [解压、口令检查、部署和实窗](../06_testing/evidence/r5/candidate.txt) · [源码重建](../06_testing/evidence/r5/rebuild.txt) · [恢复复核](../06_testing/evidence/r5/recovery.txt) · [独立审计](../06_testing/evidence/r5/qa/named/results.md)

## 单独保管与最终归档

1. 源库、各独立恢复副本、开发库、分支、构建缓存、评分及调试记录保留在制作环境。包中只有一份正式备份。数据库备份头含 SQL Server 写入的实例名称与 Windows 登录身份，演示账户含必要的密码验证信息。正式报告及压缩包名含获准使用的单人组信息。仅向获授权的课程评阅人交付。
2. 本轮仅更新候选目录，未制作 RAR。负责人复核并另行授权后，使用已安装的 WinRAR 7.30 x64 将整个 R5.2 顶层目录按单人组命名规则归档。保留原扩展名和目录结构，不把外层的历史 ZIP 或制作机的私有输入打包。
3. 将新归档解压到空目录。把上述 `-Candidate` 参数换成解压出的顶层目录后重新校验 201 个文件，另用归档工具测试 RAR 并记录压缩包摘要。在复验前不要编辑副本的程序配置。未发送或提交作业。
