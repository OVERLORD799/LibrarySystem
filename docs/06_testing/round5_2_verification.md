# R5.2 教师评阅体验与交付验证

2026-12-28 · `integration/release` · 起点 `23b14c9` · [独立评阅记录](teacher_review.md) · [交付清单及逐文件哈希](../07_delivery/release_manifest.md)

**25 项交付检查通过。当前目录可供负责人复核并准备后续 RAR 打包。** 本次没有打包、发送、提交、推送、合并或新建标签。`main` 与 `v1.0.0` 仍为 `5f2cb1c`。请选取整个 `delivery/named/LibrarySystem_R5_Candidate/` 未压缩目录，保留子目录层级。同级两份 ZIP 和上级的早期 ZIP 仅供历史追溯。

在已验证的本机 SQL Server 2022 Express 环境，教师凭目录和课件可以自行完成恢复、运行、五项功能检查及评分定位。前提是 Windows x64 有 ODBC Driver 18 x64、合适的 Windows 身份权限、可用的新库和回环端口，且允许执行随附的恢复脚本。无需开发工具、另行获取演示账户、阅读 Markdown 或使用内部工程文档。脚本受限时可参考 SSMS 手动说明。手动路径未做图形界面端到端实操，其他机器或 SQL Server 版本的运行效果仍需实测。

## 交付目录变化

进入本轮时核验了分支、工作树及差异，逐页读取原始课程 PPT，并核对 [R5](round5_verification.md)、[R5.1](round5_1_verification.md)、现有说明、课程报告、启动及恢复脚本、实际配置、包内源码和数据库结构。开始时的 200 文件目录保留了[原始 199 行校验清单](evidence/r52/before.sha256)。本轮共 201 个文件、100,928,138 字节，新增 1 个，更新 5 个，其余 195 个逐字节一致。详见[交付目录对比](evidence/r52/integrity.txt)。

| 变化 | 交付目录内路径 | 评阅用途 |
| --- | --- | --- |
| 新增 | `00_教师快速评阅指南.pdf` | 第 1 页环境、三步启动、两个角色、库存及停机。第 2 页按课件列出 18 个检查项、分值、位置、操作和预期 |
| 更新 | `请先阅读.txt` | 首行推荐指南，前三个账户在前 13 行内，随后是恢复、启动和退出顺序 |
| 更新 | `README.md` | 从借还示例进入三层代码、标识符及建表脚本。可直接打开包内相对链接 |
| 更新 | `02_数据库备份/数据库恢复说明.pdf` | 8 页。自动恢复、检查环境、手动还原、只读核验、配置、兼容性和 15 种故障 |
| 更新 | `03_程序/程序使用说明.pdf` | 6 页。保留首页三个账户，补全五个模块的实操和数据保护 |
| 重算 | `SHA256SUMS.txt` | 200 个其他文件均通过校验。清单自身 SHA-256 为 `9000f92c221ba206b23a8edf54fe51eafa9f883ccf59a21cd70732e92d7215ed` |

**实际页面预览**　[指南两页](evidence/r52/teacher.png) · [数据库恢复八页](evidence/r52/database.png) · [程序使用六页，密码已遮盖](evidence/r52/usage.png)。原始 PDF 保持可选文字。Poppler 逐页以 132 dpi 渲染，图像写入前遮去敏感区域。复核新编 16 页和既有报告 30 页的中文、数字、边距、表格和换页。自动检查另核对文本边界、目录、非空像素、页码引用与可复制字段。见[渲染及报告比对](evidence/r52/handouts.txt)。

## 分工和复核

| 角色 | 独立工作范围 | 结果 |
| --- | --- | --- |
| Agent-0 负责人 | 保护基线、比对 PPT 和历史材料、统一入口、生成工具、真实恢复、发布程序及窗口测试、报告 | 集成并校验 R5.2，业务代码零变更 |
| Agent-1 文档 | [快速指南](../../tools/review_kit/teacher.py)、[程序说明](../../tools/review_kit/usage.py) | 平行编写并按独立审查修改筛选、回显、删除及退出提示 |
| Agent-2 数据库部署 | [恢复说明](../../tools/review_kit/database.py)、微软依据、只读 SQL 与配置对照 | 区分还原、脚本、程序连接和业务实测，补充字段表和故障处置 |
| Agent-3 独立教师评阅 | 独立上下文，读原始 PPT 和已更新目录，不接收内部材料、旧结论或标准答案 | 首评 21 问，多次复核改动并检查最终清单。[问题与修复](teacher_review.md) |

此次共 3 个真实子智能体。文档与数据库分文件并行，集成由负责人统一写入。独立评阅在首份更新后的目录可读时开始。全程留在原分支和工作树。写入范围限于交付说明、内部文档、生成和测试工具、脱敏证据及独立演练副本。

## 25 项验收矩阵

PASS 25，PARTIAL 0，FAIL 0，BLOCKED 0，NOT RUN 0。判定范围是各行所述的材料与测试。另列的未实测环境和真人计时不据此判为通过。表中 0–3 对应上方各责任人。

| 编号 | 验收方法与预期 | 实际结果及证据 | 责任 | 状态 |
| --- | --- | --- | --- | --- |
| AC-01 | 根目录及两份首读文件指明同一入口 | 独立评阅员从根目录找到指南，[问题 01](teacher_review.md) | 0、3 | PASS |
| AC-02 | 阅读、提取并检查纵向 A4，首页能运行、次页能找评分项 | [2 页实图](evidence/r52/teacher.png)，本地字体和可选文本，无正文截断 | 1、3 | PASS |
| AC-03 | 三处与原演示卡逐字符比对，实际登录 | [6 个 PDF 单元格准确](evidence/r52/privacy.txt)，[3 组登录、查询、退出成功](evidence/r52/login.txt) | 0 | PASS |
| AC-04 | 仅用 PDF 与 TXT 提供部署及核心功能路径 | [21 问](teacher_review.md)逐项定位，交付 BAT 启动及真实借还另验，无需 Markdown | 0、3 | PASS |
| AC-05 | 实查引擎、实例、服务、驱动、权限和软件入口 | 恢复第 2 页列检查步骤，实机 16.0.1000.6，EngineEdition 4，[检测结果](evidence/r52/database_readonly.txt) | 2、3 | PASS |
| AC-06 | 对照脚本固定实例、版本、服务访问、目标名及拒绝条件 | [新库成功](evidence/r52/restore.txt)，[已有库及不合规库名拒绝](evidence/r52/db_probes.txt) | 0、2 | PASS |
| AC-07 | 对照微软步骤逐项审核 SSMS 手动指导 | [第 3–4 页](evidence/r52/database.png)含 01–16 步与字段示意，校验、改配置及登录齐全。仅验证说明，未用 SSMS 实际还原 | 2、3 | PASS |
| AC-08 | 核对微软资料和版本表的四个独立判断 | 第 7 页列六类环境，区分已测与未测。[链接清单](evidence/r52/database_pdf_checks.txt) | 2、3 | PASS |
| AC-09 | 提取默认 JSON 对照原件，在隔离副本换库名和 HTTP 端口 | 逐字段一致，[18180 真实连接](evidence/r52/batch_run.txt)。其他 SQL 实例只检查配置 | 0、2 | PASS |
| AC-10 | 逐个使用五个模块的检查步骤 | 4 个资料维护页面与借阅流程均走通，[窗口及 SQL 对照](evidence/r52/route_final.txt) | 0、1 | PASS |
| AC-11 | 对照课件和程序查看增删改查入口 | [使用第 2、4–6 页](evidence/r52/usage.png)区分课程要求、限时逻辑撤销和管理员只读 | 1、3 | PASS |
| AC-12 | 在隔离恢复库新建、查询、修改并删除临时类别、书目和读者，登录临时账户 | [实际窗口](evidence/r52/maintenance_windows.png)及[最终查询](evidence/r52/after_windows.txt)，五类临时数据计数均为 0 | 0、1 | PASS |
| AC-13 | 核代码中的五条关联保护，再触发两类引用冲突 | [删除提示](evidence/r52/messages.png)与第 6 页吻合，解除临时引用后可删除。另三条本次核代码与外键 | 0、1、3 | PASS |
| AC-14 | 按原 PPT 逐条比较分值、入口及预期 | [18 项](evidence/r52/handouts.txt)，20 + 5 + 11 + 14 = 50。只做定位，无自评 | 1、3 | PASS |
| AC-15 | 实际翻页、检索源码及 DDL，并对照数据库字段 | [页码、10 组源码入口及 7 表 38 列](evidence/r52/handouts.txt)匹配，包含补充脚本的版本列 | 0、3 | PASS |
| AC-16 | 逐页实际渲染、检查图表和复制结果 | [46 页](evidence/r52/handouts.txt)均有内容，16 页新编页面见上方预览，密码区在公开预览中已遮挡 | 0、1、2 | PASS |
| AC-17 | 校验文件路径、链接、页内跳转和函数 | [README 的 26 个链接](evidence/r52/privacy.txt)、[恢复说明 6 个跳转及主入口](evidence/r52/handouts.txt)有效 | 0 | PASS |
| AC-18 | 以进入本轮前的索引核对完整备份 | [原件与当前散列相同](evidence/r52/integrity.txt)，5,230,592 字节，[实际还原通过](evidence/r52/restore.txt) | 0 | PASS |
| AC-19 | 全部比对运行目录、包内源码，检查 Git 业务文件差异 | [33 个运行文件和 152 个源码目录文件一致](evidence/r52/integrity.txt)，未动业务代码 | 0 | PASS |
| AC-20 | 对照两种正式报告的文件散列 | [DOCX 及 PDF 字节不变](evidence/r52/integrity.txt)，原 PDF 30 页 | 0 | PASS |
| AC-21 | 核对凭据允许位置，检查例外、源码、历史、日志及预览 | [9 处均在允许范围内，18 项开发测试凭据排除，11 组反例拒绝](evidence/r52/privacy.txt) | 0 | PASS |
| AC-22 | 重新计算所有文件哈希并与目录双向核对 | [200 条全部匹配](evidence/r52/integrity.txt)，无多余、重复或缺失文件 | 0、3 | PASS |
| AC-23 | 独立上下文只凭 PPT 与候选材料模拟评阅 | [21 个问题逐条答复](teacher_review.md)，静态审查与负责人运行证据分开 | 3 | PASS |
| AC-24 | 按首评发现逐项修改，再复读最终文件和证据 | [修订表](teacher_review.md)记录筛选、类别回显、逻辑撤销、补充字段、恢复和 NULL 提示等复核结果 | 0–3 | PASS |
| AC-25 | 按上版清单限定可变更文件，查无关材料 | [201 个文件](evidence/r52/integrity.txt)组成符合预期，无内部报告、缓存、调试产物或原始 PPT | 0、3 | PASS |

## 实机结果与边界

### 1　恢复及兼容性

使用现有本机 `.\SQLEXPRESS`，引擎版本 16.0.1000.6，Express 64 位。未装新实例。以未压缩目录自带脚本和原件恢复到此前未使用的独立库 `LibrarySystem_R5_QA_R52Trial`，未覆盖已有库。正式 `LibrarySystem` 与原有 `LibrarySystem_R5_Screenshots` 仅做读取、比对。恢复过程见[脚本结果](evidence/r52/restore.txt)。

- Windows PowerShell 5.1 在 Restricted 策略下于执行前拒绝。保持原策略不变，改用已安装、策略允许的 PowerShell 7.7.0。脚本从 `02_数据库备份` 运行，参数为 `-Database LibrarySystem_R5_QA_R52Trial`。目标已经存在，请勿重复创建。
- 核验 SHA-256、备份头、逻辑文件、完整备份集和 CHECKSUM。实际执行还原并使用新物理文件，随后执行 DBCC CHECKDB、数据和元数据检查。脚本进程约 1.104 秒。完整备份采用 COPY_ONLY，兼容级别 160。初始行数分别为图书类别 8、书目 24、副本 56、读者类别 3、读者 10、账户 11、借阅 13。七表各不少于 3 行，库存 50 册可借，在借 6、归还 5、撤销 2。
- 复核报告第 24–26 页的字段名、类型、长度、精度和可空性。数据库有 7 个主键、4 个唯一约束、6 个外键、15 个检查约束、5 个默认值、20 个索引、1 个视图和 1 个触发器。比对表、约束、索引列和模块定义见[只读数据库复核](evidence/r52/design_review.txt)。当前时间影响逾期数。
- 自动脚本固定实例、主版本 16、EngineEdition 4 及目标名称白名单，向 `NT SERVICE\MSSQL$SQLEXPRESS` 授予临时副本读取权限，不检测实际服务登录名。运行账户需要相应的查看、建库、还原和一致性检查权限。应用启动时另查预期库名、架构标记、关键列、七表业务权限和视图查询权限。未发现启动代码对上述版本、版本类型、实例名或部署脚本白名单作同样的硬限制。
- SSMS 22 首次启动停在可选账户界面，未代用户处理身份提示。手动路线按[微软 SSMS 操作说明](https://learn.microsoft.com/zh-cn/sql/relational-databases/backup-restore/restore-a-database-backup-using-ssms?view=sql-server-ver17)和[文件重定位](https://learn.microsoft.com/zh-cn/sql/relational-databases/backup-restore/restore-a-database-to-a-new-location-sql-server?view=sql-server-ver17)逐项核对。第 3、4 页采用有字段名和示例的操作表，没有使用伪造界面或声称实测。

| 本机环境 | 此备份能否还原 | 自动脚本 | 程序可否配置连接 | 业务运行 |
| --- | --- | --- | --- | --- |
| SQL Server 2022 Express，SQLEXPRESS | 已还原 | 满足权限、文件及命名条件后支持 | 已连恢复库 | PASS |
| 2022 Developer 或 Standard | 同版本手动路径，需满足功能及权限条件 | 不支持 | 可填写实际实例、库名 | NOT RUN |
| 2022 Express，自定义或默认实例 | 手动还原到新库 | 不支持 | 可填实例或点号 | NOT RUN |
| 2025 Express | 可按微软升级兼容规则向上还原，另核功能 | 不支持 | 允许配置，仍要校验驱动及架构 | NOT RUN |
| 2019 或更早 | 无法直接还原这份 2022 备份 | 不支持 | 无此备份的可用恢复副本 | 不适用 |

版本结论依据微软[备份还原的版本限制](https://learn.microsoft.com/en-us/troubleshoot/sql/database-engine/backup-restore/backup-restore-operations)及[迁移至 2025 的支持路径](https://learn.microsoft.com/zh-cn/sql/database-engine/install-windows/supported-version-and-edition-upgrades-2025?view=sql-server-ver17)。恢复副本的 [sys.dm_db_persisted_sku_features](https://learn.microsoft.com/zh-cn/sql/relational-databases/system-dynamic-management-objects/sys-dm-db-persisted-sku-features-transact-sql?view=sql-server-ver17) 查询未检出依赖特定版本类型的持久化功能。该结果不能证明异机部署成功。手册列出 [2022 Express](https://www.microsoft.com/zh-cn/download/details.aspx?id=108838)、[SSMS](https://learn.microsoft.com/zh-cn/ssms/install/install)、[ODBC 18](https://learn.microsoft.com/zh-cn/sql/connect/odbc/download-odbc-driver-for-sql-server?view=sql-server-ver16) 的官方入口。

### 2　程序与窗口

1. **交付版原程序**　从未压缩目录把运行文件复制到独立中文空格路径。仅在测试副本改库名和端口，PATH 只含 Windows 系统目录，原始 `启动程序.bat` 约 1.564 秒打开有响应的客户端。服务监听 `127.0.0.1:18180`，健康检查 HTTP 200。格式错误、目标库不存在、端口被占分别返回 3、6、5，重复启动复用进程。客户端在运行时停服被拒绝，返回 10。测试清理时只结束所启动的未登录测试客户端，执行原始 `停止服务.bat` 后服务退出，端口释放。另用原客户端执行健康自检。[启停记录](evidence/r52/batch_run.txt)
2. **登录资料**　用 PDFium 逐格按原样选取登录名和密码，向包内服务端提交。在已有 `LibrarySystem_R5_Screenshots` 上，管理员、普通和满额读者均完成登录、查询和注销，注销后携旧会话访问均返回 401。正式库和该恢复副本的 14 组表内容指纹前后一致。[三账户复核](evidence/r52/login.txt)
3. **业务窗口**　完整点击测试使用同一套客户端源码另编的 Qt Test 版，经 HTTP 访问交付版服务端，再用独立 SQL 连接逐步核对。没有把测试入口加入交付程序。首次驱动过早检查注销，改为等待“已安全退出”并确认登录按钮可用。离屏插件下流程通过但截图缺少汉字，改用 Windows 平台插件，增加字形检查后重新生成实图。[早期尝试](evidence/r52/route_retries.txt) · [最终窗口步骤](evidence/r52/qt_steps.txt) · [21 次数据库检查](evidence/r52/route_final.txt)
4. **可观察结果**　《呐喊》两次均经历 3 → 2 → 3，满额账户在借 3 册仍被拒绝，管理员能只读复核。两种下拉框、零副本书目、作者修改、借期 14 → 21、同步开户、临时读者登录、改名、两类引用拒绝和清理均通过。[管理窗口](evidence/r52/maintenance_windows.png) · [借还及两种历史](evidence/r52/loan_windows.png) · [错误提示](evidence/r52/messages.png)
5. **写入范围**　多次回归只向 R52Trial 持久新增 5 对借阅与终态历史。最后一轮从最大借阅号 21 开始，22 已归还、23 已撤销，借期均为 30 天。最终该副本在借 6、归还 10、撤销 7，共 23 笔。库存不一致、临时类别、书目、读者与账户残留均为 0。[结束后只读查询](evidence/r52/after_windows.txt) 原备份和正式库均保持 13 笔初始借阅，未作回写。

### 3　测试复现与时间解释

内部核验在工程根目录执行。`$docPy` 指[交付清单](../07_delivery/release_manifest.md)中配有文档依赖的本机 Python。下列命令不重建数据库。生成器默认在内存中比较新旧内容，实际重算的输入与输出清单指纹相同。原有 [Debug 14/14](evidence/r52/ctest_Debug.txt) 和 [Release 14/14](evidence/r52/ctest_Release.txt) 均重新执行。R5 历史测试仍按[原始记录交叉检查](evidence/r52/archive.txt)，不把历史用例记作本次重跑。

```powershell
$base = 'delivery/named/LibrarySystem_R5_Candidate'
& $docPy -B tools/teacher_delivery.py
& $docPy -I -B tests/teacher/check_handouts.py --render
./tests/release_privacy.ps1 -Candidate $base -Python $docPy
& $docPy -I -B tests/course_login.py
python -B tests/check_design.py --database LibrarySystem --fixture delivery --compare-database LibrarySystem_R5_Screenshots
python -B tests/check_git.py --release
ctest --test-dir build/r5/final -C Debug --output-on-failure
ctest --test-dir build/r5/final -C Release --output-on-failure
```

以下为制作方的独立运行检查，限已经核实的恢复测试库。`launch.ps1` 需 PowerShell 7 和空闲 18180，最后确认停服通知。每轮 `verify_route.py` 会在测试库追加两笔借阅历史，禁止用于正式库。构建只增加隔离的 [Qt 驱动](../../tests/teacher/route.cpp)，不改交付版客户端和服务端。

```powershell
./tests/teacher/launch.ps1
cmake -S tests/teacher -B build/verification/r52/teacher -G "Visual Studio 18 2026" -A x64
cmake --build build/verification/r52/teacher --config Release --parallel 3 --target LibraryClient
& $docPy -I -B tests/teacher/verify_route.py
```

最后一轮自动操作的核心路径用时 10.562 秒，含 21 项 SQL 比对的完整窗口流程用时 21.125 秒。这些进程耗时没有计入阅读、准备环境、人工找文件、输入及判断时间。30 秒找到入口、3 分钟部署、5 分钟体验、10–15 分钟评阅仅为目标。未做真人计时、异机部署、其他引擎实测、SSMS 图形还原或实体打印。独立评阅未发现仍需修改业务程序的阻断问题。

**下一步仅供负责人复核。** 先验清单，再看指南两页和恢复第 7 页。若复演，请在独立恢复副本及独立程序副本进行，保留原配置和 201 文件目录。正式 RAR 及其解压再测仍待另行授权。
