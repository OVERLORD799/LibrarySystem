# 集成与课程交付验收

## R5 候选版

先按 [R4 原测项](test_cases.md)复核基线。保留 80 个编号及原执行记录，另列[补证状态](release_cases.md)。首次激活与历史迁移必须有全新、专用数据库。部署及权限的反例由[独立 QA](evidence/r5/qa/cases.md)设计，在最终压缩包和恢复库上按[实名复验](evidence/r5/qa/named/results.md)执行。分别核对恢复初态、应用写入、重启后持久性及 SQL 终态。正式库只做只读核对。Qt 模拟、Windows 当前实屏及另机验证分别说明条件。

验收依据由[四十项矩阵](round5_verification.md)、[模拟评分](course_scoring_review.md)及[缺陷闭环](release_defects.md)组成。发布载荷冻结后，若改变交付文件，须重新生成清单、重新解压并复测相关项目。

## R4 集成测试计划

[用例状态](test_cases.md) · [追踪矩阵](../01_requirements/traceability_matrix.md) · [复现命令](../05_workflows/development_environment.md) · [交付报告](swarm_verification.md)

本轮界面、HTTP、C++ 业务和 SQL 独立核对。保留 80 项原编号，新增独立场景 A 至 H 和 AC-01 至 AC-50 验收矩阵。测试顺序为构建、单元、SQL、真实 API、Qt、端到端、独立审查与回归。

## 1. 分层与判定

| 范围 | 证据与检查 | 不覆盖的内容 |
| --- | --- | --- |
| BUILD、UNIT | MSVC 双配置、全新目录、单目标构建、dumpbin 依赖、健康服务及契约测试 | 编译不能证明业务行为 |
| UT | [认证](../../tests/auth_test.cpp)、[图书](../../tests/books/)、[读者](../../tests/readers/)、[借阅](../../tests/loans/)验证密码、状态、边界、授权、异常响应、事务协议与 CSV | 替身只供单元测试，须另验真实服务和数据 |
| ODBC、CFG、HTTP | [基础联调](../../tests/smoke.ps1)切换数据库和端口，区分 200、503、离线与 404 | 只读探测不能证明业务表完整 |
| DB | [结构、约束与双连接](../../tests/database.ps1)验证回滚、限制、状态、库存与实际锁等待 | 使用独立副本，不运行历史库写迁移 |
| API、IT | [认证套件](../../tests/run_integration.ps1)、[业务套件](../../tests/run_business.ps1)和[全操作对照](../../tests/review_cases.py)验证 OpenAPI、权限、故障、真实锁等待及回滚 | 不把传输 200 当作数据库一致性证据 |
| UI、E2E | [Windows Qt](../../tests/gui_driver.cpp)、[业务控件](../../tests/business_gui_driver.cpp)、[离屏](../../tests/readers/qt_driver.cpp)与[正式版](../../tests/release_desktop.ps1)分别执行。[独立 A 至 H](../../tests/e2e/cases.md)在真实服务和另一个 SQL 连接核对 | Qt 模拟工作区不等同于两种物理显示器的人工测试 |
| DOC、GIT | 核对链接、图形、需求与用例双向关系，检查 Git 树、候选文件、历史对象和忽略规则，另看截图 | 不保证规则能识别所有未知格式的秘密 |

按实际结果使用 PASS、FAIL、PARTIAL、BLOCKED 和 NOT RUN。一个编号需要多个条件时逐项验证，明确实际范围。修正后重跑原条件并保留初次失败。不同配置、观测层、脚本分组和网络请求不直接相加。

## 2. 数据和重复执行

- Dev 只读验证和正式窗口复测。Integration 临时改号、停启再还原，账户版本会变化。首次并发激活要求尚未启用的预置身份，已激活后仅重跑禁止覆盖和空输入，不重置。四个业务专库分别保存当前用户受保护的凭据，开发、认证和业务库不混用。
- 仅 Books、Readers、Loans、BusinessE2E 四个指定库执行业务写测试。每一库单独核对版本、样例标记与账号，真实进程使用动态回环端口。不同库可并发，同库串行，桌面串行。时间边界用独立测试进程模拟时钟，服务端协议不接受客户端传时刻。
- BusinessE2E 的 SQL 竞争演练先观察双连接锁等待，再核对胜负结果，保留两笔归还及一笔撤销。独立 [HTTP 竞争](../../tests/loans/concurrency.py)检查不同连接确实等待，分别验证副本、额度和终结。其他集成测试按批新增记录，业务历史不清空。结束用 `check_design.py --database 库名 --fixture business` 核对原始主键范围、规则、账户与库存。中断时保留现场。
- 旧阶段沿用[原标签](../../tests/baselines.json)检查文档、声明和数据。DB-06 的写入演练仅见[R2-A 原记录](round2a_verification.md)。本轮只读对照迁移结果，不能视作重新执行了写入演练。

## 3. 人工复核与停止

在两种目标分辨率下分别设置 100%、125%、150% 缩放，检查中文、焦点、悬停、拖动与页面切换。先用管理员错误密码，再正确登录、逐页返回并退出。接着换读者登录，确认不显示管理入口。可停止脚本实例、检查远端未确认提示，再重启登录。不要在截图或反馈里保留密码或令牌。

执行 [check_swarm.py](../../tests/check_swarm.py) 可只读复核 R4 静态报告、操作记录、截图与全库行数。加 `--compare-local` 另读原机保留的业务、认证及构建日志，加 `--check-index` 核对交付文件清单与当前暂存树。

记录 [50 项验收](swarm_verification.md)、[缺陷与回归](swarm_defects.md)及运行证据。停在 integration/business，由负责人独立审查。正式课程报告、备份恢复和提交包另行授权。
