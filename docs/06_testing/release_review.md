# R5 独立交付审查

2026-12-27，Agent-5，`review/release`。本次为预审。已核验报告、备份、程序发布目录和真实运行记录，尚未验收最终压缩包、包内说明书与解压复测。结论限于下列版本。参见[缺陷与复验](release_defects.md)及[课程评分风险](course_scoring_review.md)。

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

## 后续核验

候选包到位后复核结构、介质与报告摘要、两份操作说明、源码及许可证、敏感路径、独立解压与测试结果。未完成成员资料和正式 RAR 命名，暂不建议提交。
