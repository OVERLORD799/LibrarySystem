# LibrarySystem 课程发布与技术验收报告

2026 年 12 月 27 日　|　发布集成分支 `integration/release`　|　课程提交候选版

## 1　交付结论

**本机完成了发布工程和候选包技术验收。三类课程材料已生成，暂不建议直接提交。** 本机没有 RAR 创建工具，当前压缩格式为 ZIP。最后一次审查由负责人执行，未发送邮件、提交作业或推送代码。

| 判定对象 | 结论 | 依据与边界 |
| --- | --- | --- |
| 工程开发 | 已完成 | 五个管理模块、双角色工作区、36 项 HTTP 操作，未扩大业务范围 |
| 发布候选包 | 已生成和复验 | 单人组实名 ZIP 与英文名复核副本字节相同。完整目录、源码、两个运行入口均在场 |
| 技术验收 | 下方 40 项 PASS | 以当前 Windows 主机和明确允许的 ZIP 候选形式为范围。独立 QA 23 项通过，7 项交付及测试问题和 1 项内部报告图题问题均已复验关闭 |
| 课程三类材料 | 已齐备 | 30 页设计文档、可恢复的 SQL Server 完整备份、可运行程序和源码。三份演示口令另行线下交接 |
| 课程最终提交 | 尚未办理 | 尚需真实 RAR 归档复验、负责人核对个人资料及当期截止时间。异机环境与指定的人工实屏组合未测 |

[交付清单和指纹](../07_delivery/release_manifest.md) · [80 项原测试的逐项补证](release_cases.md) · [实际协作看板](../05_workflows/release_swarm_board.md) · [独立复核](release_review.md) · [缺陷清单](release_defects.md) · [评分风险](course_scoring_review.md)

## 2　最快复核路径

### 2.1 选取正确材料

项目根目录下 **`delivery/named/`** 中有一个按单人组命名的 ZIP、同内容的 `LibrarySystem_R5_Candidate.zip` 和未压缩目录 `LibrarySystem_R5_Candidate/`。使用实名 ZIP 即可。上级目录的试制品保留作过程证据，不用于本次递交。以下路径均相对于实名包解压后的顶层目录。

| 顺序 | 位置 | 核对重点 |
| --- | --- | --- |
| 1 | `请先阅读.txt`、`SHA256SUMS.txt` | 阅读顺序、197 项文件指纹 |
| 2 | `01_设计文档/图书管理系统设计及开发.docx`、同名 PDF | 先看第 1、3 页单人组信息和分工，再核对第 19、24、30 页 |
| 3 | `02_数据库备份/数据库恢复说明.pdf` 和 `LibrarySystem.bak` | 2 页恢复说明。只恢复到从未使用的新库名 |
| 4 | `03_程序/程序使用说明.pdf`、`可运行程序/`、`项目源代码/` | 3 页使用说明。无需编译即可操作。源码有独立重建说明 |

完整解压后共 198 个文件、100,411,220 字节。ZIP 为 73,810,840 字节，SHA-256 为 `eb78d4bfd9e82019cb52d1fb1ea863d96cfae53afeb8088f3d6297cfb0502933`。对两份 ZIP、未压缩目录与独立解压结果均已核对。再次核验时，脚本分别拒绝仅改过配置的运行副本和先前多带一项文件的试制压缩包。原件保留，测试只在副本中改库名和端口。[核验记录](evidence/r5/candidate.txt) · [独立解压](evidence/r5/qa/named/extract.txt)

### 2.2 运行及停止

1. 在本地新目录完整解压。运行环境为 Windows x64、SQL Server 2022 Express、ODBC Driver 18 x64 和有库访问权限的 Windows 用户。恢复需要建库与检查权限，自动脚本仅支持本机 `.\SQLEXPRESS` 和服务身份 `NT SERVICE\MSSQL$SQLEXPRESS`。其他环境由数据库管理员独立安全恢复并授权。
2. **制作机已有正式库。** 演示写入请另用未占用的新库，避免改变备份初态。进入解压副本的 `02_数据库备份`，在 Windows PowerShell 5.1 执行下方命令。示例后缀被使用时换新，绝不覆盖。若新机器确无同名库，省略 `-Database` 可恢复为 `LibrarySystem`。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\restore_course.ps1 -Database LibrarySystem_R5_QA_Demo01
```

3. 看到恢复、CHECKDB、数据及元数据通过后，在解压副本 `03_程序/可运行程序/config/server.json` 将 `database.name` 改为实际库名。双击 `启动程序.bat`。默认服务在 `127.0.0.1:18080`，启动器完成预检后打开 Qt 登录页。只改配置即可切库，不要求 VS、CMake、Qt SDK 或 PowerShell 7。
4. 在制作机单独保管的 `secrets/r5_demo_card.secret` 中取演示口令。管理员 `librarian` 查《呐喊》库存 3/3。退出后用 `20260001` 借一次归还，再借一次立即撤销。两条历史应保留，库存恢复 3/3。`20260002` 已满额，尝试新借应被拒绝。《围城》初始为 0/2，可演示库存不足。
5. 管理员复核记录，退出、关窗并双击 `停止服务.bat`。重启可验证持久化，结束后再正常关闭并停服。启动器不会接管其他安装或手工拉起的服务。

[从空白 Windows 环境部署](../07_delivery/deployment_guide.md) · [恢复与排错](../07_delivery/database_restore_guide.md) · [约八分钟演示](../07_delivery/demonstration_guide.md) · [答辩问答](../07_delivery/defense_questions.md) · [三条源码调用链](../07_delivery/source_learning_guide.md)

## 3　实际协作与版本记录

Agent-0 协调五个实际启动的子智能体。并发上限为主智能体和三名子智能体。第一批并行处理建库、部署、报告。待数据库和发布主任务完成后，QA 与审查进入空出的名额，独立于被审查代码的作者。数据库工程师后续复用空闲名额重放六套 HTTP 测试及业务 Qt 测试。负责人统一调度真实桌面，避免窗口相互抢占。时间和中间失败按 [UTC 看板](../05_workflows/release_swarm_board.md)记录。

| 责任人 | 工作树及分支 | 工作与实测 | 代表提交 |
| --- | --- | --- | --- |
| Agent-0 负责人 | library_system，integration/release | 基线、受控首激活与迁移、空库预检、桌面和 SQL 对账、两本手册、组包、证据与验收 | 7d1fd9f、0ec6b88、c9be8d7、a75768e、e8edf55、7ab6c12 |
| Agent-1 数据库 | library_system_r5_database，release/database | 首装、防重入、备份、恢复、七表对照、三身份验证、隔离重放 | d8ce8c5、d724f4b、64f4bd5、8d2f2c3 |
| Agent-2 部署 | library_system_r5_distribution，release/distribution | 双配置、分端构建、Windows 启停和依赖收集，修正 5.1 默认参数 | 16b4f8d、8dd3469、ee88da8 |
| Agent-3 报告 | library_system_r5_report，docs/course-report | 逐页对照 PPT、生成报告及矢量图表、渲染核对，收到真实单人组资料后重制 | 512089a、7bd757f |
| Agent-4 QA | library_system_r5_qa，test/release | 部署反例、实窗与 API、事务竞争、断言与误输入反例，独立复核实名包 | ddfc0f0、d5cdb70、28cd6fb、3f845bc |
| Agent-5 审查 | library_system_r5_review，review/release | 只读检查交付对象，独立输出评审、缺陷和课程评分表 | 09be09d、a7ad512、dacad83、018e816 |

### Git 边界

- 合并前按 `--business` 验证原仓库。确认旧主线和 v0.2.0 均为 `08ce2665e40bd8f190d5555103f01fad0bbae41f`，审核的 integration/business 为 `78fb1f1054d16dc0e4071ef1e5b23f05a72bde9f`，feature/auth 为 da78bd0。[原始记录](evidence/r5/baseline.txt)中含两配置 CTest、历史 50 项、80 个原编号、8 个业务场景、12 个已修问题和 36 操作复核。
- 按 `--no-ff` 合并后，父节点依序为上述旧 main 和业务提交，树 `b97929ef5781361103605e8c1e8ced6aacd9631d` 与业务提交完全相同。随后建立 `v1.0.0`，与 main 同指 `5f2cb1c2a68aa4d976c5de561b89bb6b6709c1f5`。R5 从这里派生，所有发布工作仅集成至 integration/release。无文件合并冲突，未覆盖其他工作树。
- 保留 feature/design-sync 42df81d。原五棵并列工作树后缀 auth_audit、books、readers、loans、testing 分别对应 feature/auth da78bd0、feature/books ccfd66d、feature/readers 6b0accb、feature/loans 8b2aa0f、test/business c6ac825。加根工作树与五棵新增工作树共 11 棵，14 个本地分支，三个既定阶段标签，无远程。
- 交付源码冻结在 **`e8edf55f2fe26f214fa16db9bbdfc20078289738`**。首次实名打包额外包含一项回放 CMake 文件，修正后重建 198 项。实名 QA 合并 4a56d86。证据和说明随后提交，发布侧未打新标签。交付报告和复核工具提交为 `301152e1f59276b33469c7d12eb87cb2163b9a36`。该点自 v1.0.0 累计 49 次本地提交（含合并），203 个文件有变更。收尾提交仅归档本次[实测状态和复核记录](evidence/r5/closeout.txt)，最终节点以 `git rev-parse integration/release` 读取。见[工作流](../05_workflows/git_workflow.md)。

## 4　正式数据库和恢复结果

[受控首次安装](../../tools/release_database/install.ps1)核实库不存在，再创建新库并绑定数据库 GUID。正式数据脚本、角色、关联和校验在同一外层事务中执行。拒绝重跑、错误目标、重复备份和错误指纹。演练凭据不适用于正式库。没有改动 38 列的业务定义或引入新业务表。

| 基表 | 交付行数 | 完整性观察 |
| --- | ---: | --- |
| BookCategories | 8 | 不同中文类别，书目外键完整 |
| Books | 24 | 真实中文馆藏，ISBN 可空，非空唯一 |
| BookCopies | 56 | 50 册可借、6 册占用，与在借记录逐册一致 |
| ReaderCategories | 3 | 本科生、研究生、访学人员，有不同额度和借期 |
| Readers | 10 | 演示身份虚构，每人有对应读者账户 |
| Accounts | 11 | 1 管理员、10 读者。使用项目的 Argon2id 成本与独立随机盐 |
| Loans | 13 | 6 在借、5 已归还、2 已撤销。备份时 1 笔逾期，恢复后按当前时刻计算 |

SQL Server 2022 Express 16.0.1000.6，数据库内部版本 957，兼容级别 160。7 个主键、4 个唯一约束、6 个外键、15 个 CHECK、5 个默认约束、20 个索引（含约束索引）、库存视图 BookInventory 和历史保护触发器 TR_Loans_PreserveHistory。结构标记 round2b，发布标记 course-r5。[首次安装](evidence/r5/database/install.txt) · [防重放及错误备份](evidence/r5/database/guards.txt) · [数据字典](../03_database/data_dictionary.md)

**备份实物**。`02_数据库备份/LibrarySystem.bak` 为 5,230,592 字节。备份头逻辑大小 5,201,920 字节，单一备份集，类型 1，FULL、COPY_ONLY、CHECKSUM，文件位置 1。逻辑数据和日志文件分别为 LibrarySystem、LibrarySystem_log，各 8 MiB。SHA-256 为 `7660e13b8b0702880e5bcf143a420db10fa55bd9ec2368f055ea0df170491591`。[备份头、文件及 VERIFYONLY](evidence/r5/database/backup.txt)

**实际恢复**。执行 RESTORE DATABASE WITH MOVE、CHECKSUM、RECOVERY。核对数据库名与新文件，检查 DBCC CHECKDB、结构、索引键顺序和筛选条件、视图与触发器定义，按表双向 EXCEPT 比对全部初始数据，敏感列只在 SQL 内比较。再用实际程序登录、写入和查询。msdb 逐项核对到同一份完整备份集的八次独立恢复，均未覆盖。下表为完成相应用途后的保留状态。[首次实恢](evidence/r5/database/restore.txt) · [首次服务验证](evidence/r5/database/service.txt) · [实名包恢复与全库终检](evidence/r5/recovery.txt)

| 独立恢复库 | 用途 | 书目 / 副本 / 可借 | 在借 / 归还 / 撤销 |
| --- | --- | ---: | ---: |
| LibrarySystem_RestoreValidation_R5 | 三身份与书目维护，副本 1 的两次借阅分别归还和撤销 | 24 / 56 / 50 | 6 / 6 / 3 |
| LibrarySystem_R5_Screenshots | 真实演示窗口，保留初始状态，完整比对 | 24 / 56 / 50 | 6 / 5 / 2 |
| LibrarySystem_R5_Package_UiPilot | 正式 GUI 演练 | 26 / 58 / 52 | 6 / 6 / 3 |
| LibrarySystem_R5_QA | 独立黑盒首轮 | 26 / 59 / 53 | 6 / 8 / 4 |
| LibrarySystem_R5_Package | 初版包桌面流程 | 25 / 58 / 52 | 6 / 6 / 3 |
| LibrarySystem_R5_QA_Final | 初版包 QA | 27 / 61 / 55 | 6 / 9 / 5 |
| LibrarySystem_R5_Package_Named | 实名包桌面流程 | 25 / 58 / 52 | 6 / 6 / 3 |
| LibrarySystem_R5_QA_Named | 实名包独立验收 | 27 / 61 / 55 | 6 / 9 / 5 |

正式库与截图副本仍逐表一致。实际写入只在独立环境完成。原 10 个已有库全部保留，未做清库、覆盖恢复或重建。迁移演练在单独的新库从本地 v0.1.0 模拟数据执行，不将模拟台账当作真实借期依据。

## 5　报告与真实运行画面

[课程报告源文件和复现方式](../../tools/course_report/README.md) · [逐页检查](evidence/r5/report/inspection.md) · [可复算的报告检查摘要](evidence/r5/report/report_audit.json)

DOCX 1,794,549 字节，PDF 3,083,167 字节。WPS 文字 12.1.0.29690 实际打开 DOCX 并导出 30 页 PDF，Poppler 渲染 30 页。分组、功能、需求、概念、逻辑、物理六章从第 3、4、14、17、20、23 页开始。56 个分级标题、28 项自动目录、20 幅图、21 张三线表、41 个交叉引用域。检查标题分中英文的字体字号、正文缩进与行距、表头、题注、同页和裁切。13 张应用窗口原图与 DOCX 中相应图片的哈希一致。

按负责人提供的班级、姓名和学号制作单人组报告，按独立完成列出需求、设计、程序、验证和报告工作，贡献排名第 1。交付日期按本轮制作日期填写。最终版本重新渲染，只有第 1、3 页改变。为保护身份信息，这两页只在本地核验，不在版本库中展示。其余 28 页位图与上轮逐页检查的结果相同。另一台机器上的 Microsoft Word 分页未验证，展示时优先使用 PDF。

### 设计报告关键页

| [第 4 页 · 功能与角色](evidence/r5/preview/report-04.png) | [第 19 页 · 全局 ER](evidence/r5/preview/report-19.png) | [第 30 页 · 恢复后借阅](evidence/r5/preview/report-30.png) |
| --- | --- | --- |
| ![功能树及权限表](evidence/r5/preview/report-04.png) | ![全局实体联系图](evidence/r5/preview/report-19.png) | ![两次借阅与库存对照](evidence/r5/preview/report-30.png) |

[第 7 页图书操作](evidence/r5/preview/report-07.png) · [第 13 页借阅流程](evidence/r5/preview/report-13.png) · [第 21 页函数依赖](evidence/r5/preview/report-21.png) · [第 24 页字段定义](evidence/r5/preview/report-24.png) · [第 28 页并发控制](evidence/r5/preview/report-28.png)

### 真实程序截图

以下是实际运行的 Qt 窗口。上排为初始数据完整的恢复库，下排为实名包独立写入流程。界面中的演示身份均为虚构资料。

| 管理员图书管理 | 读者查询与借阅 |
| --- | --- |
| ![图书管理与库存](evidence/r5/gui/books.png) | ![读者选书](evidence/r5/gui/catalog.png) |
| 归还和撤销后的读者历史 | 管理员只读复核（首次运行） |
| ![两笔终态](evidence/r5/qa/named/finished.png) | ![管理员历史](evidence/r5/qa/named/admin_confirm.png) |

这两张终态截图取自首次运行。重启后的管理员界面与 SQL 复核另见[实名 GUI 日志第 27–31 行](evidence/r5/qa/named/gui.txt)，核对到两个终态记录与 2/2 库存。

- [登录页](evidence/r5/gui/login.png) · [管理员首页](evidence/r5/gui/admin.png) · [图书类别](evidence/r5/gui/book_categories.png) · [图书编辑](evidence/r5/gui/edit_book.png) · [副本](evidence/r5/gui/copies.png) · [两册预览](evidence/r5/qa/named/preview_quantity.png)
- [读者类别](evidence/r5/gui/reader_categories.png) · [读者](evidence/r5/gui/readers.png) · [开户](evidence/r5/qa/named/new_reader.png) · [管理员借阅查询](evidence/r5/gui/admin_loans.png) · [读者首页](evidence/r5/gui/reader.png)
- [借阅确认](evidence/r5/qa/named/borrow.png) · [当前借阅](evidence/r5/gui/current.png) · [归还](evidence/r5/qa/named/return.png) · [限时撤销](evidence/r5/qa/named/cancel.png) · [历史](evidence/r5/gui/history.png) · [必填提示](evidence/r5/qa/named/missing_category.png)

## 6　实测范围与结果

### 6.1 原 80 项与新增验证

原 80 个编号和 261 条需求关联保留。[原阶段判定](test_cases.md)为 75 PASS、1 PARTIAL、4 NOT RUN。按原编号核对和补证后为 **78 PASS、1 PARTIAL、1 NOT RUN，0 FAIL，0 BLOCKED**。[逐项结果](release_cases.md)包含所有 80 项的原状态、现状态及补证入口。历史断言不按新分支倒改。下表按观察对象计数，套件、请求、窗口、测试编号及验收标准不相加。

| 项目 | 结果 | 证据 |
| --- | --- | --- |
| 完整构建 | Debug、Release 各 14/14。分拆客户端 2/2，服务端 12/12 | [集成产物](evidence/r5/build.txt) · [导入检查](evidence/r5/distribution/builds.txt) |
| 实名压缩包源码 | 解压后在含中文和空格的新目录使用校验过的离线依赖，Release、Debug 各 14/14。重新组装 33 文件，单独构建 Qt 测试变体并验证异常输入不截图 | [重建](evidence/r5/rebuild.txt) · [CTest](evidence/r5/build.txt) |
| 数据库 | 新结构演练拒绝 30 种非法写入，4 组双连接锁等待，批次、快照、正 smallint 及重放测试通过 | [SQL 与图形记录](evidence/r5/pilot.txt) · [重放](evidence/r5/recovery.txt) |
| 首次激活、迁移 | IT-03 新库两条 UPDATE 等待，退出码 0、5，重放无改动。DB-06 新专库依次 51204、547、升级成功、51200，七个旧投影一致 | [隔离证据](evidence/r5/fresh.txt) |
| 契约和联调 | 19 路径、36 操作、37 模式、421 示例，6 个模式反例及 31 项附加反例。双配置 4 个健康响应核对。运行时另验普通 16 KiB 和批次 640 KiB 上限 | [契约与实际响应](evidence/r5/pilot.txt) · [全路由](evidence/r5/replay/review.txt) |
| 独立环境 HTTP 回放 | 认证、图书、读者、借阅、跨模块及全路由共 72 组、1,227 次请求，含 A 至 H 全 8 个场景。时钟及受控异常只在隔离测试进程 | [口径与原始统计](evidence/r5/replay/readme.md) · [跨模块](evidence/r5/replay/businesse2e.txt) |
| 业务 GUI 回放 | 23 组、17 个 SQL 同步点。四项资料完整操作，借还撤销与详情，跨页选项 107/108 项，千册批次 600+400 | [业务窗口](evidence/r5/replay/gui/business.txt) · [对账](evidence/r5/replay/gui/gui.txt) · [选项](evidence/r5/replay/gui/dropdowns.txt) |
| 认证与桌面回归 | Dev 4 组，Integration 21 组含 15 个 Qt 模式。6 组模拟布局 42 张图。正式桌面三位样例登录退出通过 | [认证回归](evidence/r5/build.txt) · [模拟明细](evidence/r5/qa/named/audit.txt) |
| 部署 | 启停和异常 11 项通过。实际批处理双启动和单次停止释放端口。系统 PATH 下从项目外中文空格目录运行 | [候选版现场](evidence/r5/candidate.txt) |
| 实名 ZIP 独立 QA | 23/23，其中 22 项来自解压包，一项来自 Qt 模拟复核。140 次 HTTP 请求，覆盖 79 个操作与状态组合，36 个操作全部有成功响应 | [用例](evidence/r5/qa/cases.md) · [独立结果](evidence/r5/qa/named/results.md) · [请求计数](evidence/r5/qa/named/api.txt) |
| 正式 GUI 端到端 | 负责人和 QA 在不同恢复库各走 17 步。建档、选书、借还、再借撤销、两身份复核和重启。新书库存依次 2→1→2→1→2→2 | [负责人运行](evidence/r5/candidate.txt) · [QA 运行](evidence/r5/qa/named/gui.txt) · [SQL 终检](evidence/r5/qa/named/state.txt) |
| 文档和图 | 12 份 Mermaid 通过实际渲染，3 页 draw.io 结构验证。报告 30 页与两本手册 2、3 页，15 个错误成员信息反例被拒 | [渲染](evidence/r5/pilot.txt) · [文档复验](evidence/r5/qa/named/audit.txt) |

**具体竞争与失败**。独立 QA 对账户、批次副本、借阅插入和释放库存注入四次可定位的 SQL 异常，均观察到 HTTP 500 并复查无部分写入。最后一册、最后额度、归还先到、撤销先到各观察 SQL 被阻塞会话从一条增至两条，随后 HTTP 结果为 409/201、201/409、200/409、200/409。另以[受控时钟](evidence/r5/replay/loans.txt)验证 600000 毫秒允许撤销、600001 毫秒拒绝、等待锁时跨过边界仍拒绝。普通读者访问别人的记录为 404，管理员代操作为 403。借阅管理中的增、改、删、查依次对应借出、归还、限时逻辑撤销和本人或只读全馆查询。历史从不物理删除。

### 6.2 缺陷闭环和模拟评分

[独立审查](release_review.md)包括原始 PPT、代码、SQL、包内二进制、设计材料及运行证据。[完整问题与逐项复测](release_defects.md)保留最初失败。共 0 项 P0、2 项 P1、5 项 P2、1 项 P3，八项均关闭。中间失败没有作为通过次数统计。

| 编号 | 等级 | 发现及改动 | 后续验证 |
| --- | --- | --- | --- |
| DIST-01 | P1 | Windows PowerShell 5.1 在参数声明中计算默认目录失败，改到声明后处理 | 原样省略参数重新运行，已有目录拒绝重用 |
| QA-A04 | P1 | 连接到可访问空库仍可能打开客户端，发布入口增加只读业务预检 | 空库与 master 拒绝，真实恢复库启动。普通探测语义未变 |
| REV-01 | P2 | 说明未交代自动恢复的实例与默认服务身份限制 | 指南与包内恢复说明均核对 |
| GUI-01 | P2 | 测试过早操作异步查询结果 | 等待刷新完成并验证单条目标，两个实名恢复环境均已实测 |
| GUI-02 | P2 | 原生确认框子项被 UI Automation 识别为 Pane | 验证进程归属、提示、退出码和监听端口释放 |
| GUI-03 | P2 | 排队输入可能污染截图，测试曾因非预期账号输入失败 | 截图前先处理事件并检查输入，异常负例 0 张图，六组模拟通过。受限失败截图未发布 |
| DIST-02 | P3 | 实名试制品多带一份独立回放 CMake 文件 | 收窄匹配范围，保留 199 项试制证据，正式重建 198 项 |
| REV-02 | P2 | 内部验收报告初稿把首次管理员截图误标为重启后 | 校正图题，另引重启后的界面和 SQL 验证。审查人注入两个反例均被检测。见[原始日志](evidence/r5/qa/named/gui.txt) |

**模拟评估 49.5/50**。独立审查员按 PPT 逐项估计设计文档 20/20、数据库 5/5、程序 24.5/25。程序标识符项 3.5/4，局部名称 `row` 和 `db` 依赖上下文，保留 0.5 分风险。未因估分修改稳定业务逻辑。完整评分依据、潜在扣分及建议见[逐项评分表](course_scoring_review.md)。该值仅供准备答辩，不代表教师成绩，未做跨组查重。

## 7　R5 四十项技术验收矩阵

以下四十项按本轮定义核对。PASS 40，PARTIAL、FAIL、BLOCKED、NOT RUN 均为 0。AC-39 判定对象为负责人允许的 ZIP 候选包。正式 RAR、UI-08 指定的人工实屏组合、异机环境与人工提交另列在第 8 节，均不纳入本表通过计数。

| 编号 | 验收项目及方法 | 预期 | 实测结果 | 证据 | 状态 | 责任人 | 未完成原因 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AC-01 | 原状态、标签与原测试复查 | 审核提交及 R4 结果可复核 | 78fb1f1，31 需求、80 用例、50 验收、12 修复、36 操作 | [基线](evidence/r5/baseline.txt) | PASS | Agent-0 | — |
| AC-02 | 检查授权合并的父节点 | 旧 main 和 R4 依序为双亲 | 5f2cb1c 的父节点为 08ce266、78fb1f1 | [双亲](evidence/r5/baseline.txt) | PASS | Agent-0 | — |
| AC-03 | 比对 v1.0.0 与文件树 | 标签等于主线且树与 R4 一致 | main 等于 v1.0.0，树 b97929ef 与业务提交相同 | [合并](evidence/r5/baseline.txt) [版本核查](../../tests/check_git.py) | PASS | Agent-0 | — |
| AC-04 | 核查协作分工、实产与提交 | 五个独立角色有工作记录 | 五个分支和工作树，分批调度及复验可追溯 | [看板](../05_workflows/release_swarm_board.md) | PASS | Agent-0 | — |
| AC-05 | 逐项检查原始引用、工作树和证据 | 不删除、不覆盖、无远程 | 保留原六棵工作树、340 路径及 119 项受保护材料，原始截图与文本核对 | [原始 Git 核验](evidence/r5/closeout.txt) [历史证据](evidence/r5/build.txt) [工作流](../05_workflows/git_workflow.md) | PASS | Agent-0 | — |
| AC-06 | 首装前检查库名及首次事务 | 只新建正式库一次 | LibrarySystem 首装成功，重跑被拒 | [建库](evidence/r5/database/install.txt) [保护](evidence/r5/database/guards.txt) | PASS | Agent-1 | — |
| AC-07 | 对照实际系统目录和字段表 | 结构与报告一致 | 7 表 38 列及约束、索引、视图和触发器匹配 | [元数据](evidence/r5/database/schema.json) [审查](release_review.md) | PASS | Agent-1、Agent-5 | — |
| AC-08 | 统计每张基表 | 每表至少三行 | 8、24、56、3、10、11、13，最小值 3 | [正式行数](evidence/r5/database/install.txt) | PASS | Agent-1 | — |
| AC-09 | 核实三种历史状态、期限、占用 | 无不一致，覆盖展示场景 | 在借 6、归还 5、撤销 2，50/56 可借，制作时 1 笔逾期 | [初态及终检](evidence/r5/recovery.txt) | PASS | Agent-1、Agent-0 | — |
| AC-10 | 独立恢复后用演示卡登录 | 管理、普通、满额均可用 | 三人角色匹配，满额读者被拒新借 | [身份与实库](evidence/r5/database/service.txt) [实名 QA](evidence/r5/qa/named/api.txt) | PASS | Agent-1、Agent-4 | — |
| AC-11 | 执行完整备份并读取头 | 一个完整且带校验和的备份集 | FULL，COPY_ONLY，5,230,592 字节 | [备份](evidence/r5/database/backup.txt) | PASS | Agent-1 | — |
| AC-12 | 核对 SHA、逻辑文件、VERIFYONLY | 介质有效且能定位数据和日志 | 文件指纹相同，两个逻辑文件各 8 MiB，校验通过 | [验证](evidence/r5/database/backup.txt) [解压](evidence/r5/recovery.txt) | PASS | Agent-1、Agent-0 | — |
| AC-13 | 实际独立 RESTORE 和 msdb 核对 | 新目标、无覆盖 | 8 个独立恢复目标，同一备份集，无 REPLACE | [恢复](evidence/r5/recovery.txt) | PASS | Agent-1、Agent-0 | — |
| AC-14 | CHECKDB 及结构和逐表双向比对 | 无损坏、无行差异 | 七表相同，外键、索引及对象定义相符 | [首次比对](evidence/r5/database/restore.txt) [实名副本](evidence/r5/recovery.txt) | PASS | Agent-1、Agent-0 | — |
| AC-15 | 从恢复库执行程序读写 | 维护、借还、撤销和退出可用 | 管理员和读者操作及重启后历史一致 | [实窗](evidence/r5/qa/named/gui.txt) [对账](evidence/r5/qa/named/state.txt) | PASS | Agent-4 | — |
| AC-16 | Debug 全量和 CTest | 无编译失败且全过 | 集成与包内源码各 14/14 | [构建](evidence/r5/build.txt) | PASS | Agent-0、Agent-2 | — |
| AC-17 | Release 全量和 CTest | 无编译失败且全过 | 集成与包内源码各 14/14 | [构建](evidence/r5/build.txt) | PASS | Agent-0、Agent-2 | — |
| AC-18 | 全新目录配置并重建 | 脱离已有 CMake 缓存 | 解压源码在新路径两配置通过，另完成分端 2/2、12/12 | [重建](evidence/r5/rebuild.txt) [全量与分端](evidence/r5/build.txt) | PASS | Agent-0、Agent-2 | — |
| AC-19 | 运行库收集与导入验证 | 部署文件足够，错误依赖被拒 | 33 项，20 个 PE 检查通过，缺 sodium 阻止启动 | [组装](evidence/r5/rebuild.txt) [启动](evidence/r5/candidate.txt) | PASS | Agent-2、Agent-0 | — |
| AC-20 | 从项目外实际解压运行 | 无 SDK 和开发 PATH 依赖 | 系统 PATH，Qt 及 sodium 从包加载 | [独立实测](evidence/r5/qa/named/gui.txt) | PASS | Agent-4 | — |
| AC-21 | 含中文和空格的临时目录 | 解压、校验、运行成功 | 两处独立解压均匹配，配置副本运行成功 | [解压](evidence/r5/qa/named/extract.txt) [启动](evidence/r5/qa/named/deployment.txt) | PASS | Agent-4 | — |
| AC-22 | 只改外部配置 | 切库与端口生效 | 实名测试指向两处不同恢复库，18218 与 61776。空库拒绝 | [主测](evidence/r5/candidate.txt) [QA](evidence/r5/qa/named/extract.txt) | PASS | Agent-0、Agent-4 | — |
| AC-23 | 重复启动、停服与异常测试 | 不接管或误杀其他进程 | 部署 11 项，真实批处理重复启动、关窗及停止通过 | [启停记录](evidence/r5/candidate.txt) | PASS | Agent-0、Agent-2 | — |
| AC-24 | 两角色登录、退出与重放 | 有效身份可登录，退出撤销 | 三账户成功，错密及旧会话 401 | [API](evidence/r5/qa/named/api.txt) | PASS | Agent-4 | — |
| AC-25 | 原生主界面与菜单 | 角色入口可发现且分开 | 两角色分别进入对应首页和工作区 | [管理](evidence/r5/gui/admin.png) [读者](evidence/r5/gui/reader.png) | PASS | Agent-0、Agent-4 | — |
| AC-26 | 五管理模块按 PPT 操作 | 四种资料维护及借阅流程可用 | 真实 Qt 页面 CRUD、借还撤销、只读查询通过 | [实窗回放](evidence/r5/replay/gui/business.txt) [QA](evidence/r5/qa/named/results.md) | PASS | Agent-1、Agent-4 | — |
| AC-27 | 列表、完整操作、类别下拉 | 显示类别名，跨页加载，不破坏绑定 | 图书 107、读者 108 个类别，确认与取消后均核对 | [选项](evidence/r5/replay/gui/dropdowns.txt) [SQL](evidence/r5/replay/gui/gui.txt) | PASS | Agent-1、Agent-4 | — |
| AC-28 | 越权与归属反例 | 拒绝他人、后台及代操作 | 匿名 401、越权 403、他人借阅 404，未越权写入 | [权限](evidence/r5/qa/named/api.txt) | PASS | Agent-4 | — |
| AC-29 | 正式 GUI 闭环与重启 | 17 步全部完成，持久可复核 | 两份实名恢复副本各执行一次，库存回到 2/2 | [实窗和 SQL](evidence/r5/qa/named/gui.txt) [主测](evidence/r5/candidate.txt) | PASS | Agent-4、Agent-0 | — |
| AC-30 | 故障和锁竞争复测 | 失败无部分写入，争用仅一个成功 | 4 次受控故障、4 组真实阻塞与 HTTP 响应匹配 | [故障与等锁](evidence/r5/qa/named/api.txt) [终态](evidence/r5/qa/named/state.txt) | PASS | Agent-4 | — |
| AC-31 | 实际打开 DOCX | 可编辑、内嵌图及表可用 | 1,794,549 字节，WPS 文字成功排版导出 | [报告核验](evidence/r5/report/inspection.md) | PASS | Agent-3 | — |
| AC-32 | PDF 打开和逐页渲染 | 可阅读且无缺页 | 3,083,167 字节，共 30 页，全部渲染 | [页面记录](evidence/r5/report/report_audit.json) | PASS | Agent-3 | — |
| AC-33 | 对照 PPT 第九页 | 六章齐备，分工和排名真实 | 第 3、4、14、17、20、23 页起六章，单人组信息核对 | [分组及章节](evidence/r5/qa/named/audit.txt) [版式](evidence/r5/report/inspection.md) | PASS | Agent-3、Agent-4 | — |
| AC-34 | 核对标题与正文字体、缩进 | 符合 PPT 第 10 至 12 页 | 中英文分设字体字号，1.5 倍行距和两字缩进，56 个标题 | [逐页检查](evidence/r5/report/inspection.md) | PASS | Agent-3、Agent-5 | — |
| AC-35 | 检查图表、三线表及视觉排版 | 编号连续、题注同页、无截断空页 | 20 图、21 表、41 个引用，30 页检查通过 | [检查记录](evidence/r5/report/inspection.md) [示例](evidence/r5/preview/report-24.png) | PASS | Agent-3、Agent-5 | — |
| AC-36 | 真实结构和运行证据对照 | 报告与正式系统相符 | 38 列、13 张原始窗口、恢复后两笔历史逐项比对 | [独立审查](release_review.md) [结果页](evidence/r5/preview/report-30.png) | PASS | Agent-5 | — |
| AC-37 | 按课程评分细则独立检查 | 50 分逐项列证据、风险 | 设计 20、数据库 5、程序 24.5，估分 49.5 | [评分表](course_scoring_review.md) | PASS | Agent-5 | — |
| AC-38 | 缺陷闭环及反例复验 | 不存在未关 P0/P1 | P0 为 0，两项 P1、五项 P2、一项 P3 均关闭 | [复验](release_defects.md) | PASS | Agent-5、Agent-4 | — |
| AC-39 | 实名候选包解压和敏感内容检查 | 选用 ZIP 方案，载荷完整，无私有口令或开发配置 | 198 项 CRC、197 项指纹，21 份受保护值零匹配，实名仅限指定材料 | [扫描](evidence/r5/candidate.txt) [复核](release_review.md) | PASS | Agent-0、Agent-4、Agent-5 | — |
| AC-40 | Git、交付清单和报告交叉核对 | 分支保留，工作区干净，可回查 | 主线和标签固定，11 工作树，实名包指纹与实物一致，矩阵与证据相符 | [版本](../05_workflows/git_workflow.md) [清单](../07_delivery/release_manifest.md) [复核](evidence/r5/closeout.txt) | PASS | Agent-0 | — |

## 8　复测与交付边界

原机已准备工具时，从工程根目录执行下列只读复核。`tests/check_design.py` 读取原 80 行的历史列，发布结论由 `tests/check_release.py` 结合新证据单独校验。Git 检查器保留基线与新增发布测试两套入口，合并后使用 `--release`。真实构建日志、GUI 原始运行目录和 SQL 演练资料留在各工作树的 `build/` 中。脱敏证据可直接从 [R5 证据目录](evidence/r5/) 查阅。

```powershell
git status -sb
git rev-parse main v1.0.0 integration/release
git worktree list
git diff --check v1.0.0 HEAD
ctest --test-dir build/r5/final -C Debug --output-on-failure
ctest --test-dir build/r5/final -C Release --output-on-failure
python -B tests/check_git.py --release
python -B tests/check_swarm.py --compare-local --check-baseline
python -B tests/check_design.py --database LibrarySystem --fixture delivery --compare-database LibrarySystem_R5_Screenshots
python -B tests/verify_openapi.py --compare-stage R4 --responses build/verification/r5/smoke/Debug build/verification/r5/smoke/Release
python -B tests/check_release.py --archive delivery/named/LibrarySystem_R5_Candidate.zip
```

[开发与构建环境](../05_workflows/development_environment.md)列出 CMake、Python 与 Qt 前置条件。[发布清单](../07_delivery/release_manifest.md)提供对照工作树实物、包括实名 ZIP 的再次核验命令。首次激活、建库、恢复以及带写入的 GUI 和 API 脚本都不能直接在现存样本上重放。重做时要使用新隔离目标，不重置数据库。

### 隐私与安全交接

- 单人组资料由负责人提供，保存在受限本地输入及离线实名交付版本。版本库不保留姓名、学号、含身份的文件名和页面图。示例用户来自虚构资料。
- 三份独立的演示凭据与 18 份本机开发及测试凭据做了逐项比对。对压缩包全部 198 项、DOCX 中的 14 个 XML 部件和 PDF 的 35 页进行检查，未发现口令命中。DPAPI 文件与明文演示卡的 ACL 单独核对。卡只用于保密离线交接，不得放入课程压缩包。
- 完整备份必然含演示账户的验证编码，原生备份头保留实例和 Windows 登录元数据。Qt 上游二进制中可见供应商构建信息，8 个 Qt 文件与本机原厂 SDK 逐字节一致。只向获授权的课程评阅人交付完整材料，不上传到公开站点。

### 最后由负责人办理

1. 单人组姓名、班级和学号已经使用，无需再次提供。请复核报告第 1、3 页的日期、分工文字和贡献排名，并核对本学期收件要求。原 PPT 第 8 页截止时间没有标年份。
2. 本机在可访问的 C、D、F 盘及已有工具中未检出 RAR 创建程序。须从核验过的完整目录创建真正的 RAR，保留单人组主文件名，解压后用 `SHA256SUMS.txt` 再核对。只改 ZIP 后缀不合格。现阶段 E2E-04 为 PARTIAL。
3. 当前真实桌面为 2560×1440、125%。1366×768 与 1920×1080 各 100%、125%、150% 只进行了 Qt 模拟，UI-08 为 NOT RUN。没有变更系统显示设置。无可用且获授权的第二台 Windows 主机或虚拟机，异机部署、另一 Windows 用户的独立登录及另一软件环境的 DOCX 分页均未实测。
4. 如有目标机，按第 2 节从空白环境试运行，保留恢复脚本及启动结果。完成上述最终格式和身份核对后再由负责人决定提交。工程停在 `integration/release`，保留所有工作树、数据库、备份和原始证据。
