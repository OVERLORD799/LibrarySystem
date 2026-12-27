# 单人组实名候选包独立复验

Agent-4 以 `e8edf55` 的源码和 `delivery/named/LibrarySystem_R5_Candidate.zip` 为核对对象。ZIP 为 73,810,840 字节，SHA-256 为 `eb78d4bfd9e82019cb52d1fb1ea863d96cfae53afeb8088f3d6297cfb0502933`。**23 项独立用例通过**，其中 QA-F01 为协调者运行的模拟布局复核。实名报告通过。完整历史 80 项按原定义和已补证据汇总为 **78 PASS、1 PARTIAL、1 NOT RUN**。保留[前一版冻结证据](../final/results.md)及[首轮用例、失败和修复](../cases.md)。

## 交付文件与报告

- [解压日志](extract.txt)记录两次项目外中文空格路径解压。依据课程规定动态组成单人组 ZIP 文件名，实际核对实名文件与通用文件逐字节相同。每次检查 198 项 CRC 和 197 个载荷 SHA-256。
- [版本差异与报告复核](audit.txt)以旧 ZIP 的实测摘要固定参照。194 个载荷字节相同，包括完整备份、配置、两份操作指南、可运行程序、应用源代码。仅 DOCX、PDF、`tests/gui_driver.cpp` 和相应清单改变。测试驱动与本轮已提交文件一致。
- [源码和恢复核对](state.txt)确认 151 个源码与配套文件规范化换行后和集成版本相同，8 个 Qt 库与本机 SDK 相同。对 195 项做常见凭据和个人目录特征核查。上游 Qt 路径与 PEM 解析标签仅见于原版 Qt 库。两份 Qt 源码归档与数据库备份另做指纹核对。原生 SQL Server 备份头保留实例及集成身份元数据，仅限授权课程评阅。演示卡单独交接。
- E2E-03 **PASS**。从本次解压文件直接核验 30 页报告、六章、21 张 Word 表、13 个原始程序截图、七表 38 列。四个个人字段只在内存读取，比对封面和第 3 页。分工表仅一行成员，工作内容、排名正确，不再含资料占位。15 个内存反例覆盖错误字段、错列、少行或多行、漏填与额外身份，均被拒绝。未将成员字段、实名文件名或含资料页面图写入证据。
- E2E-04 **PARTIAL**。实名 ZIP 的三类材料、备份恢复和程序实际运行均通过，尚无课程要求的真实 RAR。UI-08 **NOT RUN**。现有物理显示为 2560×1440、125%，未修改系统设置。IT-03、DB-06 复核前述新激活库和迁移库原始记录，均为 **PASS**。另外 75 项沿用已验证记录，不将其计作在新包上再执行 75 次。未在第二台计算机上测试。

## 实测明细

| 用例 | 测试输入和预期 | 实际结果 | 状态 |
|---|---|---|---|
| QA-A01 至 A05 | 启动器缺配置、错库、不可达、空库、端口占用、重复开关 | [5 项通过](deployment.txt)。可达空库用户表为 0，被拒绝且无残留服务 | PASS |
| QA-B01、B02 | 三个账户、两角色，错误密码、重放及越权不得改变他人数据 | [2 项通过](api.txt)，错误身份 401、越权 403、他人借阅 404 | PASS |
| QA-C01 至 C06 | 课程五模块增删改查、列表与类别名、改号、历史保护及重启持久 | [6 项通过](api.txt)。全部业务和错误检查共 140 请求，36 个操作取得成功响应，79 类操作及状态组合 | PASS |
| QA-D01 | 从实际 ZIP 副本在空闲端口走 17 步，管理员建档、读者借还及撤销、管理员复查、重启 | [实窗全过程](gui.txt)，SQL 可借数依次为 2、1、2、1、2、2，重启后终态记录仍在 | PASS |
| QA-E01 至 E07 | 开户、批次、借还任务中途失败要回滚，四次争用各限一个成功 | [7 项通过](api.txt)。4 次故障均命中目标语句，四次 SQL 等待会话均观测到 1→2，HTTP 依次为 409/201、201/409、200/409、200/409 | PASS |
| QA-F01 | 复核本轮 `guard_gui_final.txt`、`auth/Release/gui/b19a8fff2f` 中六种模拟与截图保护 | [21 组含 15 种 Qt 模式通过](audit.txt)，异常账号输入被拒绝，保护场景 0 张截图。42 张模拟图中 30 张与上一轮像素相同，其余两角色首页 12 张已目检 | PASS |
| QA-F02 | 重复启动应无额外进程，行内校验和确认明确，退出后用户状态清除 | [正式客户端实测](gui.txt)，重复启动保持进程，运行中拒绝强停，四次注销、两次正常退出均成功 | PASS |

首次调度遗漏了解压目录变量，API 与部署程序均未启动。修正调用后核对进程退出码、业务响应和完整日志，仅统计实际执行的用例。

**隔离与库存**。协调者用包内脚本和备份首次恢复到 `LibrarySystem_R5_QA_Named`，依据 `build/verification/r5/extracted_restore_QA_Named.txt` 及 `extracted_compare_QA_Named.txt` 复核。QA 写入前独立直查图书类别、图书、副本、读者类别、读者、账户和借阅各 8、24、56、3、10、11、13 行。一次 UIA 和一次 API 运行后各为 10、27、61、5、13、14、20 行。当前 55 册可借，6 在借、9 已归还、5 已撤销。读者账户绑定、库存占用、期限计算错误与 QA 临时对象均为 0，历史保护触发器启用。原始解压载荷未改，桌面副本仅改库名和端口。

**窗口原图**。[缺少类别名称](missing_category.png)、[刚创建的类别下拉](new_book.png)、[预览两册](preview_quantity.png)、[开户表单](new_reader.png)、[借阅](borrow.png)、[归还](return.png)、[撤销](cancel.png)、[读者历史](finished.png)、[管理员复核](admin_confirm.png)。图中均使用虚构演示资料。

## 复核命令

在集成工作树下，`$member` 指向受保护的本地组员资料，`$original` 为本次原样解压目录。下列命令只读取已有程序、记录和数据库。需保留同机图形证据。写入流程采用[首轮解压复验顺序](../final/results.md)，提取副本时额外传 `--member-file`，数据库参数指定实名测试库。最终行数适用于只经历一次 UIA 和一次 API 的恢复库。不要向已有库重复恢复。

```powershell
$member = 'build/r5/member.local.json'
$records = 'docs/06_testing/evidence/r5/qa/named'
$original = 'delivery/named/LibrarySystem_R5_Candidate'
python tests/release/audit_evidence.py --project . --api "$records/api.txt" --layouts build/verification/r5/auth/Release/gui/b19a8fff2f --workflow-log "$records/gui.txt" --workflow-images $records --report "$original/01_设计文档" --backup "$original/02_数据库备份/LibrarySystem.bak" --member-file $member
```
