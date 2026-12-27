# LibrarySystem R2-A 交付与验收报告

**结论　建议审查通过后再授权 R2-B。** 本轮完成设计同步、数据库演练、契约和既有运行路径验证。当前保持在本地 `feature/design-sync`，未合并、未推送。十项 P1 已批准。仍需负责人审查工程实现建议。本轮范围内无环境阻塞。

[设计决策](../02_architecture/design_decisions.md) · [需求矩阵](../01_requirements/traceability_matrix.md) · [测试用例](test_cases.md) · [运行日志](evidence/round2a/runtime.txt) · [数据库日志](evidence/round2a/database.txt) · [契约与渲染日志](evidence/round2a/contracts.txt) · [一致性与 Git 核查](evidence/round2a/review.txt)

## 1. 阶段总结

| 审查问题 | 本轮结果 |
| --- | --- |
| 设计覆盖 | 保留 21 项原需求，增加 10 项项目要求，课程分值未变。6 个有正式来源的 P0 编号及 10 项 P1 均有决策、引用与用例 |
| 真实运行 | Debug、Release 两个进程可运行。唯一已实现的 API 仍为 `GET /api/health`。SQL 约束与竞争在独立数据库直接验证 |
| 验收口径 | 下文 20 项均在 R2-A 规定的范围内通过。正式用例 61 项，其中 25 项 PASS、36 项 PLANNED。设计及静态校验不能代替业务验收 |
| 尚未实现 | 登录和令牌、五个管理模块、两类业务主界面、CSV 解析与批次路由。测试账户全部禁用，没有可登录口令 |
| 评审重点 | 读者改号、凭据库和参数、批次传输限制、数据库并发与迁移边界，见第 9 节 |

执行环境为 Windows 11、MSVC 19.52.37032 x64、CMake 4.3.1-msvc1、Qt 6.12.1、cpp-httplib 0.72.0、nlohmann/json 3.12.0、ODBC Driver 18、SQL Server Express 2022 16.0.1000.6。继续沿用原技术路线与已有工具，未添加密码学库。原始依据为[课程考核说明](../../数据库应用技术大作业考核说明%281%29.pptx)与本轮批准的 P1，教材第十章仅供参考。历史结果独立保存在 [R1 验证报告](round1_verification.md)和 `v0.1.0`。

## 2. 文件变更清单

相对本地 `v0.1.0` 新增 34 个文件、修改 41 个，无删除。表中决策数字表示 P1 后两位。每项均链接至该文件。构建缓存、临时配置和本地数据库不进入仓库。

### 2.1 工程与数据库

| 类型 | 文件 | 用途 | P1 | 本轮验证 |
| --- | --- | --- | --- | --- |
| 修改 | [.gitignore](../../.gitignore) | 排除本机私有配置、密钥和临时输出 | 10 | GIT-01 忽略探针 |
| 修改 | [AGENTS.md](../../AGENTS.md) | 协作、权限、变更与停止条件 | 全部 | 逐条核对、DOC-01 |
| 修改 | [README.md](../../README.md) | 阶段入口、运行范围与索引 | 全部 | DOC-01、运行步骤复核 |
| 修改 | [config/server.example.json](../../config/server.example.json) | 默认到隔离的新装库 | 01 | CFG-01、ODBC-01 |
| 修改 | [src/server/CMakeLists.txt](../../src/server/CMakeLists.txt) | 按配置同步示例，防止增量构建遗留旧库名 | 01 | 两配置和单目标均编译 |
| 修改 | [tools/new_test_database.ps1](../../tools/new_test_database.ps1) | 拒绝同名，分步建表、预置和导入 | 01、07 | DB-01、DB-07 |
| 修改 | [database/scripts/01_schema.sql](../../database/scripts/01_schema.sql) | 新装七表、索引、约束和历史保护 | 02、04 至 09 | DB-01、DB-02、DB-12 |
| 新增 | [database/scripts/01a_admin.sql](../../database/scripts/01a_admin.sql) | 只预置禁用管理员，重复无覆盖 | 01 | DB-07 |
| 修改 | [database/scripts/02_seed.sql](../../database/scripts/02_seed.sql) | 禁用读者账户、额度与固定历史样例 | 01、02、04、07、09 | DB-01、DB-09 |
| 修改 | [database/scripts/03_verify.sql](../../database/scripts/03_verify.sql) | 只读核对占用、视图、绑定、历史及逾期 | 02、04 至 09 | 新装、演练及竞争后执行 |
| 新增 | [database/scripts/04_upgrade_r1_to_r2a.sql](../../database/scripts/04_upgrade_r1_to_r2a.sql) | 有来源的升级、整笔回滚及版本保护 | 02、04、07、09 | DB-06、DB-12 |

### 2.2 需求、架构与数据库设计

| 类型 | 文件 | 用途 | P1 | 本轮验证 |
| --- | --- | --- | --- | --- |
| 修改 | [docs/01_requirements/requirements.md](../01_requirements/requirements.md) | 课程原要求与批准规则分开验收 | 全部 | 来源核对、DOC-01 |
| 修改 | [docs/01_requirements/traceability_matrix.md](../01_requirements/traceability_matrix.md) | 需求到契约、状态和用例 | 全部 | DOC-01 双向核对 |
| 修改 | [docs/01_requirements/function_structure.mmd](../01_requirements/function_structure.mmd) | 角色、共同验收及业务能力 | 01 至 09 | DOC-02 |
| 新增 | [docs/02_architecture/design_decisions.md](../02_architecture/design_decisions.md) | P0、P1 来源与建议分栏 | 全部 | 决策及引用核对 |
| 修改 | [docs/02_architecture/system_architecture.md](../02_architecture/system_architecture.md) | 运行路径与规划路径分开 | 01 至 09 | 构建和依赖核查 |
| 修改 | [docs/02_architecture/p017_layers.md](../02_architecture/p017_layers.md) | 分层、装配和事务边界 | 02、04、07、09 | 签名与锁顺序核对 |
| 修改 | [docs/02_architecture/p018_modules.md](../02_architecture/p018_modules.md) | 职责、权限和用例 | 01 至 09 | 契约及需求核对 |
| 修改 | [docs/02_architecture/p018_modules.mmd](../02_architecture/p018_modules.mmd) | 模块依赖与共享设施 | 01 至 09 | DOC-02 |
| 新增 | [docs/02_architecture/layers.mmd](../02_architecture/layers.mmd) | 双进程、三层与外部配置 | 02、03、07、08 | DOC-02 |
| 修改 | [docs/02_architecture/library_layers.drawio](../02_architecture/library_layers.drawio) | 三页可编辑分层、借阅和装配图 | 02、03、04、07、08、09 | DOC-01 XML 引用，未在编辑器实测 |
| 修改 | [docs/03_database/database_requirements.md](../03_database/database_requirements.md) | 数据不变量与固定样例 | 01 至 09 | DB-01、DB-09 |
| 修改 | [docs/03_database/conceptual_design.md](../03_database/conceptual_design.md) | 实体、基数与历史语义 | 01、02、05 至 09 | 与 ER 及账户规则核对 |
| 修改 | [docs/03_database/logical_design.md](../03_database/logical_design.md) | 关系模式、删除、范式与冗余 | 02、04 至 09 | 主外键及状态核对 |
| 修改 | [docs/03_database/physical_design.md](../03_database/physical_design.md) | 部署、索引、锁与回滚协议 | 01、02、04 至 09 | DB-03 至 DB-06、DB-11 |
| 修改 | [docs/03_database/data_dictionary.md](../03_database/data_dictionary.md) | 37 个字段及读模型语义 | 01 至 09 | DB-12、API-01 |
| 修改 | [docs/03_database/er_diagram.mmd](../03_database/er_diagram.mmd) | 七表字段、键和关系 | 02、05、06、07、09 | DB-12、DOC-02 |
| 修改 | [docs/03_database/er_diagram.png](../03_database/er_diagram.png) | 更新 ER 实际渲染图 | 02、05、06、07、09 | 与渲染输出比对 |

### 2.3 接口契约与工作流程

| 类型 | 文件 | 用途 | P1 | 本轮验证 |
| --- | --- | --- | --- | --- |
| 修改 | [docs/04_interfaces/api_conventions.md](../04_interfaces/api_conventions.md) | 按方法、路径列出参数、权限与响应 | 01 至 09 | API-01、API-02 |
| 修改 | [docs/04_interfaces/openapi.yaml](../04_interfaces/openapi.yaml) | 3.1 契约、请求和响应示例 | 01 至 09 | API-01、API-02 |
| 修改 | [docs/04_interfaces/error_codes.md](../04_interfaces/error_codes.md) | HTTP 与业务错误的映射和优先级 | 02 至 08 | API-01 枚举及示例核对 |
| 修改 | [docs/04_interfaces/module_interfaces.md](../04_interfaces/module_interfaces.md) | 服务、事务及数据访问接口 | 01 至 09 | 头文件对照、UNIT-02 |
| 修改 | [include/library/domain.hpp](../../include/library/domain.hpp) | 共享错误类型及定位信息 | 02、04、05、07、08 | UNIT-02、API-01 |
| 修改 | [src/server/auth/contracts.hpp](../../src/server/auth/contracts.hpp) | 凭据、失效、会话同步与预置激活签名 | 01、02、03、05 | UNIT-02，仅声明 |
| 修改 | [src/server/books/contracts.hpp](../../src/server/books/contracts.hpp) | 统一预览、提交和错误模型 | 05、06、08 | UNIT-02，仅声明 |
| 修改 | [src/server/readers/contracts.hpp](../../src/server/readers/contracts.hpp) | 类别规则、资料和账户原子操作 | 02、05、07 | UNIT-02，仅声明 |
| 修改 | [src/server/loans/contracts.hpp](../../src/server/loans/contracts.hpp) | 读者锁、可信时钟、条款与状态转换 | 04、07、09 | UNIT-02，仅声明 |
| 新增 | [docs/05_workflows/business_flows.md](../05_workflows/business_flows.md) | 图索引、密码候选、会话及 CSV 规则 | 01 至 09 | 人工核对、DOC-01 |
| 新增 | [docs/05_workflows/auth_sequence.mmd](../05_workflows/auth_sequence.mmd) | 登录与受保护请求的校验顺序 | 01、03 | DOC-02 |
| 新增 | [docs/05_workflows/session_state.mmd](../05_workflows/session_state.mmd) | 令牌生命周期 | 03、05 | DOC-02 |
| 新增 | [docs/05_workflows/borrow.mmd](../05_workflows/borrow.mmd) | 资格、额度、条件占用、快照与提交 | 07、09 | DOC-02 |
| 新增 | [docs/05_workflows/loan_state.mmd](../05_workflows/loan_state.mmd) | 三种状态与动态逾期 | 04、07 | DOC-02 |
| 新增 | [docs/05_workflows/return.mmd](../05_workflows/return.mmd) | 本人归还与释放 | 04、05 | DOC-02 |
| 新增 | [docs/05_workflows/cancel.mmd](../05_workflows/cancel.mmd) | 十分钟内撤销与回滚 | 04、05 | DOC-02 |
| 新增 | [docs/05_workflows/copy_batch.mmd](../05_workflows/copy_batch.mmd) | GUI 和 CSV 汇合、预览与批量事务 | 08 | DOC-02 |
| 新增 | [docs/05_workflows/reader_account.mmd](../05_workflows/reader_account.mmd) | 资料与账户同一事务 | 02 | DOC-02 |
| 新增 | [docs/05_workflows/git_workflow.md](../05_workflows/git_workflow.md) | 本地分支与负责人审查顺序 | 10 | GIT-01 |
| 修改 | [docs/05_workflows/development_environment.md](../05_workflows/development_environment.md) | 构建、可写与只读测试命令 | 全部 | 本机命令实测 |
| 修改 | [docs/05_workflows/progress.md](../05_workflows/progress.md) | 当前进度及历史清单 | 全部 | 与 Git 和报告比对 |

### 2.4 测试设计、自动化与交付证据

| 类型 | 文件 | 用途 | P1 | 本轮验证 |
| --- | --- | --- | --- | --- |
| 新增 | [docs/06_testing/test_plan.md](test_plan.md) | 范围、数据、分层和退出条件 | 全部 | 对照命令与证据 |
| 新增 | [docs/06_testing/test_cases.md](test_cases.md) | 正式编号、步骤、预期与实际状态 | 全部 | DOC-01 双向检查 |
| 新增 | [docs/06_testing/round2a_verification.md](round2a_verification.md) | 本报告与交接记录 | 全部 | 清单、链接与证据核对 |
| 新增 | [tests/baselines.json](../../tests/baselines.json) | 阶段预期路由、权限、实现集合与数据库规模 | 全部 | R1 和 R2-A 复核 |
| 新增 | [tests/stage.py](../../tests/stage.py) | 历史标签和当前工作树读取 | 10 | 两阶段只读验证 |
| 修改 | [tests/check_design.py](../../tests/check_design.py) | 需求、决策、链接、ER 与数据库对象比对 | 全部 | DOC-01、DB-12 |
| 新增 | [tests/check_git.py](../../tests/check_git.py) | Git 范围、原证据、路径与敏感信息检查 | 01、03、10 | GIT-01 |
| 修改 | [tests/verify_openapi.py](../../tests/verify_openapi.py) | 接口集合、示例、差异与容量 | 01 至 09 | 两阶段 API-01、API-02 |
| 修改 | [tests/contracts_test.cpp](../../tests/contracts_test.cpp) | 头文件类型和依赖静态断言 | 01 至 09 | 多配置编译与 CTest |
| 修改 | [tests/smoke.ps1](../../tests/smoke.ps1) | 分离历史证据，核查模板、未注册路由与新截图 | 01、10 | 双配置 HTTP、Qt、ODBC |
| 修改 | [tests/database.ps1](../../tests/database.ps1) | 两连接竞争、额度和演练库保护 | 01、04、07、09 | 观察实际锁等待 |
| 修改 | [tests/sql_constraints.sql](../../tests/sql_constraints.sql) | 非法写入、时间、快照和原子事务 | 01、02、04 至 09 | DB-02、DB-08 至 DB-11 |
| 新增 | [tests/migration.ps1](../../tests/migration.ps1) | 从标签模拟升级及失败回滚 | 02、04、07、09、10 | DB-06 |
| 新增 | [tests/render_diagrams.cjs](../../tests/render_diagrams.cjs) | 本机扩展解析与 SVG 渲染 | 01 至 09 | DOC-02 |
| 新增 | [docs/06_testing/evidence/round2a/database.txt](evidence/round2a/database.txt) | 安装、迁移、竞争和只读结果 | 01、02、04 至 09 | 脱敏输出 |
| 新增 | [docs/06_testing/evidence/round2a/runtime.txt](evidence/round2a/runtime.txt) | 标准与全新构建、CTest、ODBC 与 HTTP | 01、10 | 脱敏输出 |
| 新增 | [docs/06_testing/evidence/round2a/contracts.txt](evidence/round2a/contracts.txt) | 规范、示例、契约差异与图形验证 | 01 至 09 | 脱敏输出 |
| 新增 | [docs/06_testing/evidence/round2a/review.txt](evidence/round2a/review.txt) | 元数据、追踪与 Git 复核 | 全部 | 脱敏输出 |
| 新增 | [docs/06_testing/evidence/round2a/layers.png](evidence/round2a/layers.png) | 三层架构实际渲染 | 02、03、07、08 | DOC-02、看图 |
| 新增 | [docs/06_testing/evidence/round2a/borrow.png](evidence/round2a/borrow.png) | 借阅事务实际渲染 | 07、09 | DOC-02、看图 |
| 新增 | [docs/06_testing/evidence/round2a/loan_state.png](evidence/round2a/loan_state.png) | 借阅状态实际渲染 | 04、07 | DOC-02、看图 |
| 新增 | [docs/06_testing/evidence/round2a/copy_batch.png](evidence/round2a/copy_batch.png) | 副本批次实际渲染 | 08 | DOC-02、看图 |
| 新增 | [docs/06_testing/evidence/round2a/session_state.png](evidence/round2a/session_state.png) | 会话状态实际渲染 | 03、05 | DOC-02、看图 |
| 新增 | [docs/06_testing/evidence/round2a/qt_ready.png](evidence/round2a/qt_ready.png) | Release 正常连接窗口 | 01、10 | HTTP-01、看图 |
| 新增 | [docs/06_testing/evidence/round2a/qt_unavailable.png](evidence/round2a/qt_unavailable.png) | Release 数据库异常窗口 | 01、10 | HTTP-02、看图 |
| 新增 | [docs/06_testing/evidence/round2a/qt_offline.png](evidence/round2a/qt_offline.png) | Release 服务离线窗口 | 01、10 | HTTP-02、看图 |

## 3. P1 决策落实矩阵

决策状态 ACCEPTED 表示负责人已批准方案。测试列既列已执行的设计或数据库检查，也列将来验收所需的业务用例。实际状态见[正式用例表](test_cases.md)，需求原文见[规格](../01_requirements/requirements.md)。

| 决策编号 | 决策内容 | 需求文档 | 数据库 | 接口 | 测试 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| P1-01 | 首个管理员预置，本机私有输入激活 | BR-004、FR-001 | Accounts、01a_admin | initializePreset、login，无公开注册 | DB-07、IT-03 | ACCEPTED，预置已测，激活未实现 |
| P1-02 | 管理员建档即开户，默认编号登录 | BR-005、FR-005 | Readers 与 Accounts 同事务，唯一绑定 | ReaderCreate、insertReaderWithAccount | DB-10、API-10、IT-04 | ACCEPTED，原子性已测，认证未实现 |
| P1-03 | 成熟加盐验证，固定两小时内存会话 | BR-006、BR-001 | 仅持久化验证摘要，不设会话表 | login、authenticate、logout、revokeAccount | UNIT-02、UT-01、UT-02、API-03 至 API-07 | ACCEPTED，声明及示例已测，生命周期未运行 |
| P1-04 | 仅本人在借，可信 UTC 十分钟内含边界可撤销 | BR-007、FR-006 | 终态互斥，同事务释放，保留历史 | cancelLoan、returnLoan | DB-04、DB-08、API-15 | ACCEPTED，SQL 窗口及竞争已测 |
| P1-05 | 限制删除，允许删读者时同步清理账户和会话 | BR-008、BR-003 | 六条外键 NO ACTION、历史保护 | DELETE、IN_USE、invalidateAccount | DB-02、DB-10、API-11、IT-02 | ACCEPTED，引用与两表删除已测，令牌失效待测 |
| P1-06 | 书目 ISBN 可空，非空唯一 | BR-009、FR-003 | UX_Books_ISBN | BookCreate、BookUpdate，空白转 null | DB-02、API-01、API-12 | ACCEPTED，索引与模式已测，规范化待实现 |
| P1-07 | 类别配置借期与上限，动态逾期 | BR-010、FR-004、FR-006 | 两列规则、DueAt、在借筛选索引 | ReaderCategoryInput、lockReaderRule、borrowBook | DB-05、DB-09、API-14 | ACCEPTED，额度争用及降额已测 |
| P1-08 | GUI 与 CSV 共用原子批次，最多 1000 册 | BR-011、FR-003 | BookCopies、按书目有序锁定 | batchCopies、processBatch、BatchIssue | API-02、DB-11、UI-04、UT-04 | ACCEPTED，SQL 及容量已测，解析与路由未实现 |
| P1-09 | 仅固化借出时类别名、天数与应还时间 | BR-012、FR-006 | Loans 三列、保护触发器、来源校验 | LoanTerms、currentReaderCategoryName | DB-06、DB-09、IT-07 | ACCEPTED，快照保护与动态联查已测 |
| P1-10 | 本地基线、按需功能分支、先审后合 | NFR-006 | SQL 与阶段版本对应 | 按版本检查路由和权限 | GIT-01 | ACCEPTED，基线与分支已建，未合并 |

## 4. 数据库变更与实测

### 4.1 结构

本机 `.\SQLEXPRESS`，兼容级别 160。用 [DDL](../../database/scripts/01_schema.sql)、[ER](../03_database/er_diagram.mmd)、[数据字典](../03_database/data_dictionary.md)与 sys 目录交叉核对。实际对象数见[复核输出](evidence/round2a/review.txt)。

| 项目 | R1 | R2-A | 变化 |
| --- | ---: | ---: | --- |
| dbo 基表 / 库存视图 | 7 / 1 | 7 / 1 | 保留 BookInventory，零副本书目也有库存行 |
| 基表字段 | 32 | 37 | 新增五列，全部非空，未增加其他快照 |
| 主键 / 外键 | 7 / 6 | 7 / 6 | 六条外键均受信任、启用且限制删除 |
| 唯一约束 / 默认约束 | 4 / 5 | 4 / 5 | 登录名、读者编号、两种类别名称唯一 |
| CHECK | 10 | 15 | 上限和借期各自为正，快照有效、应还时差正确、撤销窗口有效 |
| 索引总数 / 筛选索引 | 19 / 3 | 20 / 4 | 总数含 PK 与唯一约束索引。新增 IX_Loans_ActiveReader，其他三个筛选唯一索引保留 |
| 触发器 | 0 | 1 | TR_Loans_PreserveHistory 阻止物删、终态再写及借出事实改写 |

| 所属表 | 新增列 | SQL 类型 | 用途 |
| --- | --- | --- | --- |
| ReaderCategories | MaxBorrowCount | smallint | 当前并发在借上限，仅计 BORROWED |
| ReaderCategories | BorrowPeriodDays | smallint | 仅对新借生效的天数 |
| Loans | DueAt | datetime2(3) | 借出时刻加借期，按毫秒精确核对 |
| Loans | ReaderCategorySnapshot | nvarchar(60) | 借出时类别名，独立于当前类别 |
| Loans | BorrowPeriodDaysSnapshot | smallint | 借出时适用天数 |

应还时间属于受控冗余，类别和天数快照记录历史事实。书名、图书类别和读者姓名按当前数据联查。新增索引用于缩小在借计数范围，额度靠读者行锁保护。仅凭唯一索引不能保证跨表占用一致或跨副本不超额。见[逻辑设计](../03_database/logical_design.md)和[事务协议](../03_database/physical_design.md)。

### 4.2 数据量与确定性样例

| 数据库和检查点 | BookCategories | Books | BookCopies | ReaderCategories | Readers | Accounts | Loans | 合计 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LibrarySystem_Test_R1，只读原库 | 3 | 4 | 6 | 3 | 3 | 4 | 4 | 27 |
| LibrarySystem_Test_R2A，新装种子 | 3 | 4 | 10 | 4 | 4 | 5 | 8 | 38 |
| LibrarySystem_Test_R2A，两轮竞争后 | 3 | 4 | 10 | 4 | 4 | 5 | 12 | 42 |
| LibrarySystem_Test_R2A_Migration，模拟升级后 | 3 | 4 | 6 | 3 | 3 | 4 | 4 | 27 |

- 新装按结构、预置身份、样例数据三步执行。同名库拒绝创建，重复结构和种子分别拒绝并给出 51001、51003。重复预置保留原账户 ID。R1 的四个账户及新装的五个账户均禁用、无摘要。没有写入假凭据。将来在已有服务端内使用本地私有输入，只有合规哈希设置成功才启用。
- 本科生 5 册 30 天、研究生 10 册 60 天、教师 20 册 90 天，另设访客 1 册 7 天用于争用。取 `2026-11-15T10:00:00.000Z`，R001 为 5/5，只有 LoanID 4 在借逾期。LoanID 1 的历史为短期访客，当前类别为本科生。最终在借 5、归还 6、撤销 1。SQL Server 对库存视图的可空聚合输出消除 NULL 的提示，独立计数和零副本结果一致。
- 迁移演练只从 `v0.1.0` 在新库重建 R1 样例。缺历史来源报 51204，非法上限报 547 且包括 DDL 在内全部回滚。提供标注来源的模拟台账后升级成功，七表旧列双向差集均为空，新增值与台账一致，重放报 51200。新装和升级库的 37 列、20 条 CHECK 及默认约束、33 个索引列项、6 条外键、视图及触发器定义逐项相同。
- **没有升级现有 R1 原库。** 旧数据无法证明当时的类别和借期，模拟台账仅用于验证迁移机制。未取得可信逐笔来源时禁止按当前类别回填。

### 4.3 独立事务证据

[SQL 核查日志](evidence/round2a/database.txt)含重放、升级、约束及竞争结果。DB-02 实测拒绝 30 组不合法写入。DB-08 以借出时刻加 599000、600000、600001 毫秒测试，前两组可撤销，后一组只能归还。降低借阅上限不强制归还，改类别规则不改历史。DB-10 验证同事务创建禁用测试账户与资料、无历史时同删、登录名重复整笔回滚。DB-11 验证两书目 600 + 400 册和第二条外键失败后零残留。以上是隔离 SQL 操作，未执行登录或 CSV 业务服务。

| 竞争用例 | 同时请求 | 实测结果 |
| --- | --- | --- |
| DB-03 | 两位读者争最后一册 | 胜方成功，败方醒来后无可用副本 |
| DB-04 | 同一记录归还和撤销 | 归还先提交，撤销影响零行，只释放一次 |
| DB-05 | 同一读者向不同书目发起最后一个名额的借阅 | 后到者重新计数，因额度拒绝，第二书目库存未变 |

两轮均在测试库保留已归还历史，Loans 从 8 到 10 再到 12。复测的两个物理会话为 55、67。三组均观察到 LCK 等待，再放行首事务，结果均为 1 与 0。正常试写和失败注入回滚可造成标识跳号。没有清空或移除任何历史。

## 5. 接口与 C++ 契约

- OpenAPI 3.1 业务契约版本由 0.1.0 升到 0.2.0。应用构建版本仍为 R1 骨架的 0.1.0。路径 18 → 19，操作 35 → 36，模式 31 → 37。新增 1 项，删除 0 项。按方法和路径对照，28 个原操作对象直接变化，展开共享组件后影响 34 项，唯一不变的是健康检查。完整名称及计算口径见[契约日志](evidence/round2a/contracts.txt)和[清单](../04_interfaces/api_conventions.md)。
- 1 项 implemented，35 项 planned。新增 `POST /api/copies/batch`，管理员专用，previewOnly=true 返回 200 预览汇总，false 重验并返回 201 独立副本。原单书目入口转为单行批次。整批合计最多 1000 册。CSV 解析、原始行号、原子提交均已设计，未开放实际路由。
- [错误表](../04_interfaces/error_codes.md) 14 → 19 项。新增 DUPLICATE_LOGIN_NAME、BORROW_LIMIT_REACHED、INVALID_BATCH、BATCH_SIZE_EXCEEDED、PAYLOAD_TOO_LARGE。原 CANCELLATION_NOT_ALLOWED 收窄为 CANCELLATION_WINDOW_EXPIRED。复用 IN_USE 表示关联冲突。BatchIssue 可定位记录、源行、字段与原因。
- [领域类型与模块](../04_interfaces/module_interfaces.md)已同步。auth 描述签发、两小时失效、互斥与停删后撤销。readers 分离建档和修改，原子开户只向 Store 提交资料与摘要。books 统一批次及预览结果。loans 以独占事务对象读取规则、锁定并计数、保存 LoanTerms 和终结记录。34 处 C++ 静态断言检查关键类型与签名。未新增业务方法体或业务窗口。
- 对未来调用方，读者建档新增 initialPassword，读者类别写入新增两项规则。当前读者类别统一为 currentReaderCategoryName，历史使用 readerCategorySnapshot 和 borrowPeriodDaysSnapshot。原 Qt 健康窗口无需更改。
- 实测紧凑输入 1000 行、每行 1 册、两个 10 位整数字段、每个位置 80 个“架”，UTF-8 为 318030 字节，Unicode 转义为 558030 字节。当前 16384 字节不足。**PROPOSED** 批次专用 655360 字节，普通接口保持 16384。保守预算为 1000 × (80 × 6 + 96) + 64 = 576064。正式实现还须同时限制声明长度、实际流入字节、条数和数量总和。未修改运行中的上限。

## 6. 设计图与可编辑源文件

以下六图来自本机 Mermaid Preview 的实际 SVG 渲染与 PNG 截图。业务步骤展示目标设计，程序当前只运行健康检查。全部 12 个 SVG 保存在本机 `build/verification/round2a/diagrams`，可按第 7 节重新生成。

### 6.1 系统三层架构

![客户端通过回环 HTTP 访问服务端三层结构](evidence/round2a/layers.png)

### 6.2 数据库实体关系

![七表实体、键及关联](../03_database/er_diagram.png)

### 6.3 借阅事务

![读者锁、额度检查、占用、借阅快照与回滚](evidence/round2a/borrow.png)

### 6.4 借阅状态转换

![在借、归还、撤销与动态逾期](evidence/round2a/loan_state.png)

### 6.5 GUI 与 CSV 副本批次

![统一预览、重新校验与整批事务](evidence/round2a/copy_batch.png)

### 6.6 认证会话状态

![固定两小时会话及各类失效路径](evidence/round2a/session_state.png)

### 6.7 全部图源

| 范围 | 源文件 |
| --- | --- |
| 功能和模块 | [功能结构](../01_requirements/function_structure.mmd) · [三层架构](../02_architecture/layers.mmd) · [模块依赖](../02_architecture/p018_modules.mmd) |
| 数据库 | [七表 ER](../03_database/er_diagram.mmd) |
| 认证与开户 | [认证时序](../05_workflows/auth_sequence.mmd) · [会话状态](../05_workflows/session_state.mmd) · [读者及账户同事务](../05_workflows/reader_account.mmd) |
| 借阅 | [借出](../05_workflows/borrow.mmd) · [状态转换](../05_workflows/loan_state.mmd) · [归还](../05_workflows/return.mmd) · [撤销](../05_workflows/cancel.mmd) |
| 馆藏 | [批量录入](../05_workflows/copy_batch.mmd) |
| 手工编辑 | [draw.io 三页源文件](../02_architecture/library_layers.drawio)，含三层职责、借阅事务、依赖与装配 |

## 7. 自动化验收与证据

### 7.1 AC-01 至 AC-20

PASS 表示在该行标出的范围有通过证据。FAIL 表示实测不符，BLOCKED 表示缺少必要环境，NOT RUN 表示未执行。业务用例的 PLANNED 另计，不冒充实际通过。下表中的“静态”仅指文档、类型或契约一致性。

| 编号 | 结果 | 范围 | 证据和判定 |
| --- | --- | --- | --- |
| AC-01 | PASS | 静态与人工 | [决策记录](../02_architecture/design_decisions.md)十项 P1 为 ACCEPTED，各含 11 项信息，测试及需求引用均存在 |
| AC-02 | PASS | 静态与人工 | [需求](../01_requirements/requirements.md)逐项对照 P1 和原始 PPT，BR-004 至 012、NFR-006 与 P1 一一对应，原评分未变 |
| AC-03 | PASS | 静态 | [追踪核对](evidence/round2a/review.txt)核验 31 个唯一编号、61 个用例、195 对双向映射，FR 均保留未实现状态 |
| AC-04 | PASS | 静态与实际元数据 | [DB-12](evidence/round2a/review.txt)核对 DDL、ER、字典和两个实库，37 列与 6 对引用吻合，字段类型、长度、可空性与外键策略一致 |
| AC-05 | PASS | 实库及类型 | [五列定义](../03_database/data_dictionary.md)非空，正数、精确借期和历史保护已执行 DB-02、DB-09 |
| AC-06 | PASS | SQL 实测 | [新装日志](evidence/round2a/database.txt)记录 CREATE、01、01a、02、03 成功及重复拒绝 |
| AC-07 | PASS | 隔离演练 | [DB-06](evidence/round2a/database.txt)缺失台账拒绝、错误输入回滚、完整样例升级、七表原值比对和版本拒绝重放。未迁移真实库 |
| AC-08 | PASS | SQL 实测 | [只读结果](evidence/round2a/database.txt)新装 38、两次竞争后 42、模拟升级 27 行，各表至少三行，关系、库存及样例时间一致 |
| AC-09 | PASS | SQL 实测 | [DB-02 至 DB-11](evidence/round2a/database.txt)包括 30 个非法写入、三组锁等待、十分钟边界、额度、开户及千册批次回滚 |
| AC-10 | PASS | 静态及真实健康报文 | [API-01、02](evidence/round2a/contracts.txt)通过 OpenAPI 3.1 验证，371 次参数或报文示例检查，原 6 个及新增 31 个反例被拒。两种配置的四份本轮健康报文匹配 |
| AC-11 | PASS | 静态及编译 | [契约测试](../../tests/contracts_test.cpp)、[跨文件检查](../../tests/verify_openapi.py)核对 Service 方法、错误枚举、五列类型和可空性，CTest 通过。未运行未来的序列化程序 |
| AC-12 | PASS | 实际渲染 | [DOC-02](evidence/round2a/contracts.txt)在 Chrome 中使用已装 Mermaid Preview 2.2.2 逐张解析，12/12 SVG 渲染成功，检测范围内节点重叠及标签溢出均为 0，并复看图面 |
| AC-13 | PASS | 静态 | [DOC-01](evidence/round2a/review.txt)本轮 24 份 Markdown 的 **463** 个本地链接及图片引用可解析。另验证三页 draw.io XML 的 ID 和引用。远程网页可用性不计入 |
| AC-14 | PASS | 实际编译 | [构建日志](evidence/round2a/runtime.txt)标准目录与全新目录均在 Debug、Release 生成双目标，两个独立预设也成功。每次 CTest 2/2，dumpbin 确认客户端无 ODBC、服务端无 Qt |
| AC-15 | PASS | 回归 | [历史与当前](evidence/round2a/contracts.txt)按清单分别验证 R1 35 项和 R2-A 36 项，历史 338 次示例检查及 6 项反例保留。原健康服务、配置错误、未知路径和 SQL 争用用例均已跑，原证据无差异 |
| AC-16 | PASS | 进程实测 | [HTTP-01 日志](evidence/round2a/runtime.txt)及[正常窗口](evidence/round2a/qt_ready.png)显示两配置 HTTP/1.1 200、Qt 退出 0，服务端分别观察到独立 HTTP 和 Qt 请求 |
| AC-17 | PASS | 进程实测 | [数据库不可用](evidence/round2a/qt_unavailable.png)由不存在库名触发 503、Qt 退出 3。[服务离线](evidence/round2a/qt_offline.png)为无监听端口、Qt 退出 4。非法端口退出 2，未注册 GET /api/books 返回 404 |
| AC-18 | PASS | 本地 Git | [GIT-01](evidence/round2a/review.txt)检查 main 与 v0.1.0 一致、分支祖先关系、仅两分支、无合并及无远程 |
| AC-19 | PASS | 扫描与人工复核 | [路径与内容检查](../../tests/check_git.py)核查索引、工作树、PPT 内 XML、忽略规则，并人工复核示例与图片。未发现真实密码、摘要、令牌或私有配置误入版本库 |
| AC-20 | PASS | 差异及运行边界 | [版本检查](evidence/round2a/review.txt)确认应用入口、GUI、业务实现源文件未改。src 与 include 只有五份契约头及服务端 CMake 变化。健康路由以外均为 planned |

### 7.2 实际执行命令

从项目根目录使用 PowerShell 7。[开发环境说明](../05_workflows/development_environment.md)列出 Build Tools、Qt、本机 SQL 实例和校验器的定位方法。以下列出执行命令，省略收集日志的管道和退出码检查。**前两条建库命令仅供新环境，当前已有同名库，不要按顺序无条件重放。** 只读复核可跳过建库、演练与写入操作。

```powershell
./tools/new_test_database.ps1 -Database LibrarySystem_Test_R2A
./tests/migration.ps1 -Database LibrarySystem_Test_R2A_Migration
./tests/database.ps1 -Database LibrarySystem_Test_R2A
sqlcmd -S '.\SQLEXPRESS' -E -C -b -W -f 65001 -d LibrarySystem_Test_R2A -i database/scripts/03_verify.sql
sqlcmd -S '.\SQLEXPRESS' -E -C -b -W -f 65001 -d LibrarySystem_Test_R2A_Migration -i database/scripts/03_verify.sql
```

标准预设及全新二进制目录均使用原有已固定依赖。配置时提示缺少可选 Vulkan 头文件。MSVC 平台的 pthread 探测未命中，CMake 后续找到 Threads，实际构建通过。

```powershell
cmake --preset msvc-x64
cmake --build --preset debug --parallel 5
ctest --preset debug
cmake --build --preset release --parallel 5
ctest --preset release
cmake --preset server-only
cmake --build --preset server-only --parallel 5
ctest --test-dir build/server-only -C Release --output-on-failure
cmake --preset client-only
cmake --build --preset client-only --parallel 5
$cold = 'build/verification/round2a/cold'
cmake --preset msvc-x64 -B $cold
foreach ($config in 'Debug','Release') {
    cmake --build $cold --config $config --parallel 5
    ctest --test-dir $cold -C $config --output-on-failure
}
./tests/smoke.ps1 -Configuration Debug
./tests/smoke.ps1 -Configuration Release -UseBundledDefaults
```

本机仍有 R1 采集的 Debug、Release 响应，历史测试读取这些旧文件。R2-A 使用独立的 round2a 子目录。新环境没有旧报文时移除第一条接口命令的 --responses 及其目录参数，只能复核历史契约。渲染命令的 --publish 用于本轮正式出图，普通复核省略它。

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = (Resolve-Path build/verification/openapi_tool).Path
python tests/verify_openapi.py --stage R1 --responses build/verification/Debug build/verification/Release
python tests/verify_openapi.py --compare-stage R1 --responses build/verification/round2a/Debug build/verification/round2a/Release
python tests/check_design.py --stage R1 --database LibrarySystem_Test_R1 --fixture seed
python tests/check_design.py --database LibrarySystem_Test_R2A --fixture after --compare-database LibrarySystem_Test_R2A_Migration
python tests/check_design.py --database LibrarySystem_Test_R2A_Migration --fixture migration
node tests/render_diagrams.cjs --publish
python tests/check_git.py --r2a
git diff --cached --check
git status --short --branch --untracked-files=all
```

### 7.3 本轮修正与实际边界

- 增量构建仅变更 JSON 时原生成物可能保留旧示例。服务端依赖改为构建时按差异复制，并核对两种输出和源模板一致。未修改客户端与健康路由。
- 旧检查把 35 项和固定已实现路由写在代码里。现改为[阶段清单](../../tests/baselines.json)逐项比对操作、路径、权限与实现集合，保留 R1 基线。文档检查首次发现测试前缀规则未覆盖 E2E，修正后重新核对全部双向关系。
- 原始完整过程输出保留于本机 `build/verification/round2a`。可跟踪的[运行](evidence/round2a/runtime.txt)、[数据库](evidence/round2a/database.txt)、[接口及图形](evidence/round2a/contracts.txt)和[复核](evidence/round2a/review.txt)文件收录实际输出并隐藏个人路径与主机名。初次图形验证调整了扩展视图的等待条件，最终依据解析事件、实际 SVG 和图面判定。

## 8. Git 状态与审查入口

| 项目 | 结果 |
| --- | --- |
| 开始状态 | 原 master 无提交，未配置远程。先核查忽略项、候选内容和工作树，再把原 78 个文件保留为首次提交 |
| R1 基线 | `034df1a421320289bfb5a9e40166a7022c31dfc9`，提交信息 `chore: establish R1 project baseline` |
| 主线及标签 | master 已改为 main。本地标签 `v0.1.0` 与 main 同指 R1 |
| 当前分支 | `feature/design-sync` 从该基线创建，只有 main 和此分支 |
| R2-A 设计提交 | `8b36559ad57c8bba3bd18d6537e516f07368673c`，提交信息 `docs: synchronize approved P1 design decisions` |
| 工作区 | 设计提交后 `git status -sb --untracked-files=all` 仅输出 `## feature/design-sync`，无暂存、未暂存或未跟踪项。构建和本地工具缓存按规则忽略 |
| 远程和历史 | 无远程配置或推送，没有合并到 main，没有改写提交、清空工作区或提前建立后续分支 |

设计提交后另有一次仅更新本报告的交接补记，用于记录上述实际提交号和状态。审查时以 `git rev-parse HEAD` 查看包含补记的分支末端，`git diff --name-only 8b36559 HEAD` 应仅列本报告。

R1 基线按原样保留原执行记录中的行尾空格。仅对 R2-A 增量执行空白检查，不为消除历史提示改写原证据。原 PPT、.vscode/tasks.json、根目录 main.cpp、R1 报告和其证据路径均保留。可按[分支工作流](../05_workflows/git_workflow.md)独立审查。

```powershell
git rev-parse HEAD
git rev-parse main v0.1.0
git log --oneline --decorate --graph --all
git diff --name-status v0.1.0 HEAD
git diff --check v0.1.0 HEAD
git status --short --branch --untracked-files=all
git remote
```

## 9. 遗留事项与下一步

### 9.1 负责人需要审查的细节

1. **密码库和成本**。首选方案是后续单独批准固定版本的 libsodium Argon2id，备选是沿用 Windows CNG 的 PBKDF2。依赖、编码和目标机成本比较见[方案说明](../05_workflows/business_flows.md)。本轮未安装或实现。建议在 R2-B 开始前决定是否允许该依赖，再通过目标机测量确定参数。
2. **读者编号变更**。建议保留原 LoginName 并向管理员显示实际登录名。若要求同步改名，还要处理冲突回滚和通知。该建议不改变新建时默认以读者编号登录的决定。
3. **工程参数**。正 smallint 的 32767 上界、批次正文 640 KiB、预览字段和数据库锁定实现均为供审查的技术取舍。每批 1000 册、固定两小时、十分钟含边界等业务规则已获批准。
4. **课程事务**。分工、贡献排名、本学期提交日期仍需核实。它们不阻塞本次设计评审。

### 9.2 未运行和风险

- 真实密码配置、认证和失效竞态、越权拦截、各业务 HTTP 路由、GUI、CSV 解析、千册真实上传和业务端到端验证均未运行。SQL 级测试无法覆盖应用层事务编排。不得据此认定业务模块已可用。
- 当前正文限制仍为 16 KiB。开放批次前须实测超限 413、分块输入及跨行总量，不能只依赖 Schema 的单行约束。提交结果不明时需核对库存或历史，禁止自动重复写入。
- R1 原库没有可确认的逐笔历史快照来源。本轮仅证明在可信输入齐全时脚本可迁移。现场升级需另行授权和备份恢复验证。系统集成负载、异常断线及真实用户数据均未测试。
- draw.io 仅验证 XML 结构、三页内容与引用，未在原生编辑器中验证显示。课程正式排版、完整备份恢复、安装与最终提交包均未完成。

**停止位置**　请负责人先审查本报告、决策、数据库、契约和测试证据。只有在负责人明确授权后才推进合并与 R2-B。后续建议从认证开始，依次处理图书类别、书目副本、读者、借阅与综合验收。
