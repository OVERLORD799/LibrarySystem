# R5 独立交付审查

2026-12-27，Agent-5，`review/release`。**技术终审通过，仍需补齐组员信息并按课程要求定稿。** 审查覆盖冻结源码 `c9be8d7`、实际候选 ZIP、独立解压副本与执行记录。已复验的问题均关闭，未发现未解决的 P0 或 P1。参见[缺陷与复验](release_defects.md)及[课程评分风险](course_scoring_review.md)。

## 审查范围

首读[原始考核说明](../../数据库应用技术大作业考核说明%281%29.pptx)的 12 页内容，按第 3–6 页评分、第 7–9 页交付与分组要求、第 10–12 页版式逐项核对。原件两工作树 SHA-256 均为 `69afc02c3864c0419fac3d9159471a414b6d0bdf2d51c5bb0eabe74ec8548439`。检查了 R4 审核树、R5 集成差异、生成文件和日志。没有代替作者修改程序或报告，没有写数据库、读取口令卡、改显示设置或联系外部收件人。

| 对象 | 独立检查及结果 |
| --- | --- |
| 版本与历史 | `main` 和 `v1.0.0` 均在 `5f2cb1c`，依序双亲 `08ce266`、`78fb1f1`，合并树与第二亲相同，树号 `b97929ef`。在主工作树预审至 `34a0eb2` 及在测的启动预检修改。`python -B tests/check_git.py --release` 核验 11 个引用、340 个原路径、119 项受保护文件及 527 个历史对象，无远程。 |
| 冻结报告 | 直接读 `library_system_r5_report/build/r5/release03/pass2` 的 DOCX 和 PDF。DOCX 1,794,547 B，SHA-256 为 `308d5a13d82395afc8e0828179a95062ef9bb0f193f461ad0a317b5bcf8fb44f`。PDF 3,081,597 B，SHA-256 为 `e3a77a917c19e657a117b38df50f35694da32ca7f5355b63f3718b6688c41a06`。 |
| 实物备份 | 独立读取 `library_system_r5_database/build/r5/backup/LibrarySystem.bak`，5,230,592 B，SHA-256 为 `7660e13b8b0702880e5bcf143a420db10fa55bd9ec2368f055ea0df170491591`。 |
| 发布程序 | 对照 `build/r5/program2` 和 `build/r5/program3` 两次集成构建。独立复制 33 个文件至含中文和空格的目录，使用只含 Windows 系统目录的 PATH、临时端口和服务模式做正反例。结果见 QA-A04。桌面由集成人员串行操作，审查员核对脚本、原始图像和运行日志。 |

## 课程文档实物

- 通过 DOCX 的段落、编号定义、关系、页眉页脚、表格及媒体内容核验，正文 104 段，三级标题计 6、22、28 个。正文宋体与 Times New Roman 12 pt，360/240 倍行距、首行 200 个百分之一字符。中文标题黑体 16、14、12 pt 加粗，数字编号用 Arial 15、14、13 pt 加粗。PDF 实际可见 SimSun、Times New Roman、SimHei 和 Arial Bold。五号字在 PDF 中有 10.4–10.5 pt 的输出量化，源文件为 10.5 pt。
- 表 1–21 均为可编辑三线表，检查了三条横线、跨页表头、单元格中文宋体和西文 Times New Roman。图 1–20 及表题分别连续编号，41 个 SEQ 域、41 个 REF 域和一个 TOC 域。13 张界面嵌图逐张按 SHA-256 匹配主树 `build/verification/r5/screenshots` 的实际 Qt 窗口原图，未见明文凭据。文档未发现外部链接、宏、批注或作者个人元数据。
- 独立用 Poppler 重新渲染 30 页 PDF，逐页面检，复核 28 条目录目标和第 2–30 页页码。图表及题注在同页，未发现空白页、越界、中文缺字或明显裁切。第 1、3 页有明确待填项，成员人数、班级、姓名、学号、负责事项、贡献排名和日期必须在定稿时确认。改动后应在排版软件中更新目录和图表域，再次导出和逐页核验。与他组作品的相似度没有对照样本。
- 第 17–19 页两个局部 ER 和全局 ER 区分书目、副本、借阅事件。读者与账户的单向外键仅能保证已关联账户指向读者，读者必有账户依赖开户与删除事务。第 20–22 页将可空 ISBN、条件唯一性与完整候选键区分开来，指出借出时刻与借期决定应还时刻所造成的非键依赖，分析了历史快照与冗余控制。第 23–30 页实物结构和数据核对如下。可与[作者的逐页记录](evidence/r5/report/inspection.md)交叉检查。

## 备份、恢复与一致性

通过 Windows 集成身份独立执行只读查询。`msdb.dbo.backupset` 与 `restorehistory` 以备份集标识关联，确认 SQL Server 16.0.1000.6 Express 的 `LibrarySystem` 完整备份类型 D，`COPY_ONLY` 和校验和均启用，兼容级别 160，备份集所计 5,201,920 B 与磁盘介质文件大小含义不同。可查到实际恢复到 `LibrarySystem_RestoreValidation_R5`、`LibrarySystem_R5_Screenshots` 等独立目标的 D 类记录，未使用 REPLACE。另核对[备份头和文件清单](evidence/r5/database/backup.txt)、[实际还原及 CHECKDB](evidence/r5/database/restore.txt)和[防重放测试](evidence/r5/database/guards.txt)。

| 对照 | 测量结果 |
| --- | --- |
| 字段与约束 | 查询 `sys.tables/columns/default_constraints`，表 6 及表 10–16 的全部 38 个字段名称、数据类型、长度或精度、可空性、默认值或生成规则吻合。7 主键、4 唯一约束、6 外键、15 CHECK、5 默认约束。表 18 列出 9 条独立索引，连同主键和唯一约束共 20 条。比较正式库和截图恢复库的索引键列与方向、筛选条件、约束、视图和触发器定义，结果相同。 |
| 初始数据 | 在 `LibrarySystem` 与 `LibrarySystem_R5_Screenshots` 之间逐表做双向 EXCEPT，只返回差异标志，结果全为 0。表 20 对应图书类别 8、书目 24、副本 56、读者类别 3、读者 10、账户 11、借阅 13。 |
| 业务不变量 | 50 可借、6 在借，逐册占用与在借数不符为 0。读者和读者账户孤立或改号不一致为 0。演示数据中借期与快照不合、同册借期重叠、以各笔借出时刻回查的超额数均为 0。当前类别只用于核对未变更的初始数据，规则变更后的旧记录按借时快照解释。 |
| 业务后验 | [恢复库程序日志](evidence/r5/database/service.txt)中借阅 14 和 15 在同一副本先后发生。独立 SELECT 确认两条均为读者 1、副本 1、30 天，分别为 RETURNED 和 CANCELLED。共 56 册、可借 50，正式库仍为 13 条借阅。表 21 与结果一致。 |

[恢复脚本](../../tools/release_database/restore.ps1)核验原件及临时副本摘要，使用新库名、目标锁、新文件和 WITH MOVE。备份自带演示账户的口令编码。SQL Server 原生备份头还包含制作者的集成登录标识和实例元数据，改用 dbo 执行也无法消除这些原生字段，见[实测说明](evidence/r5/database/media_privacy.txt)。不得编辑介质字节或公开分发备份。仅交授权评阅人，演示口令卡单独线下交接，不能入压缩包、Git 或普通日志。未读取该卡。

## 程序与测试核验

| 检查点 | 实际实现及证据 |
| --- | --- |
| 架构及身份 | [服务端组装](../../src/server/main.cpp)为各 Handler 注入 Service，Service 依赖 Store 契约。请求身份来自会话，数据库写入时复核账户。客户端 [BusinessApi](../../src/client/business_api.cpp)发送 HTTP，检查会话代次并按页刷新选项。Qt 端无业务 SQL 访问。 |
| 图书和读者 | [图书服务](../../src/server/books/book_service.cpp)区分目录读取与管理，空 ISBN 转为 NULL，数量先计入 64 位总数。单册与批次写入共享实现。读者在事务外完成初始口令派生，[资料与账户入库](../../src/server/readers/sql_reader_store.cpp)在同一连接内取回 ReaderID、建账户并复核绑定。改号提交后撤销旧版本会话。 |
| 借阅 | [借阅事务](../../src/server/loans/sql_loan_store.cpp)按读者主键持有更新锁后读规则和当前占用，更新一个可借副本并取回真实编号。归还和撤销先锁本人记录，取锁后再读时间，条件更新后只释放原副本。取消为逻辑删除，归还为状态修改。[实际 SQL 锁等待和边界记录](evidence/swarm/loans.txt)属于 R4 历史证据。 |
| 新旧测试区分 | [R4 八场景及 36 个操作](evidence/swarm/e2e.txt)与[新构建日志](evidence/r5/fresh.txt)分别核查。R5 首轮 `gui1.txt` 在等待副本窗口处失败，重测 `gui2.txt` 含新增、借还、再借撤销至重启后查验的 17 步，库存按 2、1、2、1、2 变化。`auth_gui1.txt` 有 1366×768 及 1920×1080 各三种倍率的 Qt 模拟记录。以上日志在主树 `build/verification/r5`，未据此推断实际切换六种显示设置或完成异机测试。 |

## 候选包终审

审查对象为主树 `delivery/LibrarySystem_R5_Candidate.zip`，文件 73,808,809 B，SHA-256 为 `0e7bd1c31419d25ecadf0a1fbfd72b036d0fbd829b2997f3ea063e4b6e6c446a`。独立解压至审查工作树 `build/终审 解压`，在另一副本启动服务。以下为终审实测，主树本地日志目录为 `build/verification/r5`。

| 项目 | 审查员独立执行 | 结果 |
| --- | --- | --- |
| ZIP 与材料 | 读取全部条目，校验 CRC、根目录、路径安全、同名冲突和清单，逐文件对照未压缩候选目录 | 198 个文件，共 100,408,417 B。197 条 SHA-256 一一匹配，清单未自引。未见 .git、原始 PPT、调试文件、缓存和私有凭据文件。 |
| 冻结源码 | 从 `c9be8d72ef49c05cde385df9206eddc58371bc5f` 直接用 `git cat-file --batch` 取对象，对照解压文件 | 152 个源码目录文件、6 个恢复用脚本和根阅读说明均对应。Windows 换行转换及两份中文阅读说明的 UTF-8 BOM 已计入，应用 src、include 与 cmake 下无缺失源文件。 |
| 数据库与报告 | 复算备份及 DOCX、PDF 的 SHA-256，核对 `restore_course.ps1` 的固定备份校验值 | 与本报告的逐项预审原件相同。还原脚本与两份说明指向同一介质。 |
| 说明书 | 独立解压后以 Poppler 渲染，逐页核对数据库恢复说明 2 页和程序使用说明 3 页 | 全部 A4，版面清晰。默认实例、服务身份、Windows 权限、备份摘要、恢复命令、配置名及启停路径与脚本一致。REV-01 关闭。 |
| 发布实物 | 与 `build/r5/final_program` 的 33 文件逐一核验，直接检查 PE 架构、配置与授权材料 | 3 EXE 和 17 DLL 均为 x64。含 Qt 平台和 SVG 插件、CRT、libsodium、第三方许可和 Qt 两项对应源码。JSON 默认端口 18080，Windows 身份连接本机 SQLEXPRESS 的 LibrarySystem。 |
| 运行 | 使用副本 `build/终审 启停核验`，只改库名与临时端口，系统目录 PATH，`--quiet --server-only` 接入 `LibrarySystem_RestoreValidation_R5` | 启动退出码 0，回环 GET /api/health 返回 200，数据库为 up，停止后端口释放。未向业务表写入数据。 |
| 隐私检查 | 查验文件名、文本、DOCX 关系与 XML、PDF 文本和程序内的个人目录、凭据及令牌特征 | 未检出项目开发凭据。8 个 Qt 官方二进制含上游构建路径，逐一符合原版依赖摘要，不是本机用户目录。客户端 Bearer 前缀紧跟字符串终止符，未发现实际令牌。原生备份元数据限制如前，第三方源码归档按原件保留。 |

### 解压后的运行证据

- 复核 `final_Debug_ctest.txt`、`final_Release_ctest.txt` 和 `extracted_source_ctest.txt`，各 14/14 通过。解压源码重建日志中的 MSB8029 是临时目录增量构建提示，实际完成构建与测试。`extracted_restore_Package.txt` 与 `extracted_restore_QA_Final.txt` 记录从解压介质成功恢复、CHECKDB、结构与七表比较。
- 复核 [QA 初测](evidence/r5/qa/deployment_before.txt)与[复验](evidence/r5/qa/deployment_after.txt)，并在最终程序 `final_program_retest.txt` 核对不兼容库拒绝、连接探测保留及外部进程保护。`extracted_bats_retest.txt` 验证实际启动批处理两次仅保留一组进程，停止批处理确认成功且端口释放。
- 独立 QA 工作树 `library_system_r5_qa/build/qa_logs` 的 `extract_final.txt` 记录同一 ZIP 摘要。`gui_final.txt` 配合 `desktop_final` 的 9 张窗口截图，逐张核实新增书目与读者类别下拉、两册预览、前导零读者号、本人借阅、归还、撤销及双角色历史。两次借到同一 57 号副本，借期 21 天，读者与管理员历史都显示两笔不同终态。6 次 SQL 核对的可借量依次为 2、1、2、1、2、2。重启前后客户端与服务端进程编号均改变，17 步闭环通过。
- 同目录 `api_final.txt` 在最终副本执行 15 组、140 次请求，覆盖 36 条成功路由、79 种方法与路径及状态组合。含业务失败回滚、末册、额度及归还与撤销两种先后顺序。审查员复核了日志、脚本和图像，桌面执行由 QA 完成。

- 主树 `extracted_workflow.txt` 记录另一个 `LibrarySystem_R5_Package` 副本上重新跑通全部 17 步。另核对[隔离 HTTP 复验](evidence/r5/replay/readme.md)的借阅锁等待、毫秒边界、八个端到端场景与五库 [DBCC 复核](evidence/r5/replay/verify.txt)。六套件 72 组、1,227 个请求来自 RC 与专用时钟进程，不能挪作最终 ZIP 的 140 次 QA 请求或 80 个正式用例计数。
- 最后核对主树至 `f8afdbc`，与冻结点之间的 src、include、cmake、根构建脚本及程序和备份发布工具无差异。再执行 `tests/check_git.py --release`，11 个引用、119 个保护路径和 596 个历史对象通过，无远程。

**结论边界。** 本机隔离验证不代表异机部署。模拟倍率没有替代实际物理显示切换。报告仍有分组占位，组员和贡献排名必须据实补齐。当前包为技术候选 ZIP，尚需正式 RAR 命名、独立交接演示卡和负责人终审。变更后重新生成清单、核对报告和压缩包，不能沿用旧摘要。
