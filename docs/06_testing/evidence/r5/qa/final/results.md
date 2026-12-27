# 最终 ZIP 独立复验

2026-12-27，Agent-4 从 `delivery/LibrarySystem_R5_Candidate.zip` 重新取样。ZIP 共 73,808,809 字节，SHA-256 为 `0e7bd1c31419d25ecadf0a1fbfd72b036d0fbd829b2997f3ea063e4b6e6c446a`。与前一轮 `program3` 构建的可执行文件摘要不同，本轮所有部署与业务检查均在新包上实际重做。

## 环境与过程

1. 在项目外的全新中文含空格临时路径解压两次，分别保留原样副本和桌面副本。198 项 CRC 与两份共 394 次载荷哈希比较均通过，见[解压记录](extract.txt)。一份包含 197 个载荷和一份校验清单。
2. 协调者使用包内备份和脚本恢复到独立库 `LibrarySystem_R5_QA_Final`。依据 `build/verification/r5/extracted_restore_QA_Final.txt` 交叉核对备份摘要、实际 RESTORE、DBCC、七表对比和表结构。QA 在任何写操作前独立直查七表，行数为 8、24、56、3、10、11、13，其中 6 条在借。
3. 在桌面副本只调整数据库名和回环端口。QA 独占真实 Windows 桌面运行 `tests/release_desktop_flow.ps1` 的 Workflow 模式。启动器、Qt、平台插件和服务端均取自当前副本。仅保留系统 PATH，两个进程都在正常退出后再次启动。其他检查使用从原样副本创建的新目录。
4. 继续使用同一隔离库执行 API、事务和并发回归。最后只读核对七表与库存、快照期限及临时触发器。保留恢复库，备份和原始载荷未改动。未进行异机测试。

## 结果

[原用例定义](../cases.md)与原失败日志保留。新增测试按用例 ID 计数，重复执行不重复计数。23 项中 22 项由 QA 在本次交付程序上实际运行或目检，QA-F01 来自同机 Qt 布局模拟证据复核。

| 用例 | 预期 | 实测与证据 | 状态 |
|---|---|---|---|
| QA-A01 至 A05 | 拒绝坏配置、断连、端口被占用和可达空库，处理重复启动停止 | [部署](deployment.txt) 5/5，通过直连证实空库可达且用户表为 0，启动时拦截，原始程序完整 | PASS |
| QA-B01、B02 | 管理员及两类读者情形、错误口令、旧身份和越权拒绝 | [API](api.txt) 2/2，角色、身份、状态码和原记录均受保护 | PASS |
| QA-C01 至 C06 | 图书类别、书目与副本、读者类别、资料和借阅操作，含列表、类别名、重启持久 | [API](api.txt) 6/6，精确匹配 36 条成功路由，共 140 次调用和 79 种操作状态组合 | PASS |
| QA-D01 | 17 步完整桌面闭环，重启后仍有两条正确历史 | [UIA](gui.txt) 在包内 Qt 正式进程通过。6 次 SQL 可借数量为 2、1、2、1、2、2。进程重启后管理员仍可只读核对两条记录 | PASS |
| QA-E01 至 E07 | 开户、批次、借和还失败时回滚。末册、额度、两个终结方向均只允许一次成功 | [事务](api.txt) 7/7，4 次故障均观察到序列命中。4 次竞争均先后观察到 1 和 2 个阻塞会话，末册 409/201、额度 201/409、双方向 200/409 | PASS |
| QA-F01 | 六种模拟区域和缩放不遮挡关键入口 | [复核记录](audit.txt) 42 张布局图和日志一致，未将 Qt 检测版的模拟当成最终包的物理显示测试 | PASS |
| QA-F02 | 重复启动不多开，错误易读，确认与历史状态清楚，显式退出后身份清空 | [实窗记录](gui.txt)及下方 9 张窗口原图均通过。未做长时间性能测量 | PASS |

[最终只读核对](state.txt)的七张表依次为 BookCategories 10、Books 27、BookCopies 61、ReaderCategories 5、Readers 13、Accounts 14、Loans 20。可借 55，另有 6 条在借、9 条归还、5 条撤销。相较初始增加 7 笔终态借阅。绑定、借期和副本占用矛盾均为 0，QA 触发器和见证序列均无残留，历史触发器仍启用。

## 实际桌面证据

- [空类别错误提示](missing_category.png)、[新书与刚创建的类别](new_book.png)、[两册预览尚未写入](preview_quantity.png)、[读者类别与开户表单](new_reader.png)。
- [借阅](borrow.png)、[归还](return.png)、[撤销](cancel.png)、[读者历史](finished.png)、[管理员复核](admin_confirm.png)。

## 五项历史缺口与提交风险

- **IT-03、DB-06 PASS**。沿用当前批次的全新激活库和模拟升级库原始证据，已复核等待、退出码、历史投影及拒绝重放。未对已经激活或升级的库重新初始化。
- **UI-08 NOT RUN**。实际桌面 2560×1440、125%。未修改系统设置，六组指定实屏仍需人工验证。
- **E2E-03 PARTIAL**。从本次 ZIP 直接读取 DOCX 与 PDF，核对六章、21 表、原图哈希和 7 表 38 列定义，30 页可渲染。第 1、3 页待补成员、班级、学号、分工、贡献排名和日期。
- **E2E-04 PARTIAL**。备份可恢复、三类材料完整，实际 ZIP 程序完成桌面闭环和 API 回归。课程规定的实名组别命名、最终 RAR 尚未落实。历史 80 项沿用其他 75 项已验证记录后，合计 77 PASS、2 PARTIAL、1 NOT RUN，未宣称 80 项全部在此 ZIP 重新执行。
- [归档扫描](state.txt)核对 151 份源码及配套文件，换行规范化后与集成树一致。三份 PDF 分别为 30、2、3 页。对 195 项检查常见凭据和本机目录标记。首次扫描命中 Qt 网络库的四个 PEM 解析标签，复核均为零字节结尾的解析常量，且 8 个 Qt 动态库均与本机 SDK 逐字节一致。10 处上游构建路径仅见于这些原版 Qt 库。
- 两份上游 Qt 源码归档和数据库备份做独立文件哈希检查，未将二进制备份视作普通文本。SQL Server 备份包含原生实例及 Windows 集成身份元数据，账户验证信息为演示数据。按课程用途限制分发，禁止作为匿名样本公开发布。演示卡需单独交接。

## 复验入口

只在已有首次恢复证据且尚未跑过本套写入的专用 QA 恢复库上执行。下述命令记录本次顺序，禁止为重跑而覆盖已有恢复库。工作目录为集成树。`extract.py` 会将本次临时路径仅记录到本机忽略目录。运行后留存该目录，不向普通日志输出个人路径。

```powershell
python tests/release/extract.py delivery/LibrarySystem_R5_Candidate.zip 0e7bd1c31419d25ecadf0a1fbfd72b036d0fbd829b2997f3ea063e4b6e6c446a --run final1
$work = Get-Content -Raw -Encoding UTF8 build/release_qa/final1/external.txt
$ui = Join-Path $work '桌面/LibrarySystem_R5_Candidate/03_程序/可运行程序'
$original = Join-Path $work '原样/LibrarySystem_R5_Candidate'
$program = Join-Path $original '03_程序/可运行程序'
pwsh -NoProfile -File tests/release_desktop_flow.ps1 -Program $ui -Mode Workflow -OutputDirectory build/qa_logs/desktop_final
pwsh -NoProfile -File tests/release/api.ps1 -Project . -Program $program -Database LibrarySystem_R5_QA_Final
python tests/release/deployment.py $program --database LibrarySystem_R5_QA_Final
python tests/release/check_final.py --project . --run final1 --restore-log build/verification/r5/extracted_restore_QA_Final.txt
$records = 'docs/06_testing/evidence/r5/qa/final'
python tests/release/audit_evidence.py --project . --api "$records/api.txt" --layouts build/verification/r5/auth/Release/gui/1eaf3baacd --workflow-log "$records/gui.txt" --workflow-images $records --report "$original/01_设计文档" --backup "$original/02_数据库备份/LibrarySystem.bak"
```
