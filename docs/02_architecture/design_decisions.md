# LibrarySystem 设计决策记录

R4 沿用 P0、P1 和 R2-B 经负责人批准的 P2-01 至 P2-06。ACCEPTED 表示方案已经批准，是否实现或通过测试分别看[需求追踪矩阵](../01_requirements/traceability_matrix.md)和[用例状态](../06_testing/test_cases.md)。PROPOSED 表示工程建议。课程分值只来自[原始考核说明](../../数据库应用技术大作业考核说明%281%29.pptx)。

## 1. P0 与既有技术路线

沿用 [R1 的三层决定](p017_layers.md)及[模块决定](p018_modules.md)。版本库与合并补丁可追溯的 P0 编号如下。原文合列 P0-02 与 P0-03，此处按权限和借阅动作分行索引，不补造其他编号。未单独编号的已批准技术选型归入 P0-17、P0-18 的部署和依赖边界。

| 决策编号 | 名称 | 状态 | 背景与问题 | 已选方案 | 理由 | 影响范围 | 关联需求 | 数据库对象 | 接口 | 关联测试 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P0-01 | 课程依据 | ACCEPTED | 教材内容与交付范围易混淆 | 课程 PPT 优先，教材第十章只参考 | 逐条追溯考核 | 全部交付 | CR-002、CR-004 | 全部基表 | 全部管理用例 | DOC-01、E2E-03 |
| P0-02 | 身份与范围 | ACCEPTED | 管理员查阅与读者操作易混用 | 本人借阅，管理员全体只读 | 最小权限 | auth、loans、菜单 | FR-006、FR-007、BR-001 | Accounts、Readers、Loans | listMyLoans、listAllLoans | API-08、API-09 |
| P0-03 | 借阅增删改查 | ACCEPTED | 历史不能随删除消失 | 新增借书、修改归还、逻辑删除误借、历史可查 | 保留可追溯记录 | loans、状态与界面 | FR-006、BR-003 | Loans、BookCopies | borrowBook、returnLoan、cancelLoan | DB-04、E2E-02 |
| P0-05 | 书目与副本 | ACCEPTED | 多册同版需辨认具体借出物 | BookID 表示版本，CopyID 每册独立，库存聚合，自动分配 | 避免重复维护书目和库存 | books、loans | FR-003、FR-006 | Books、BookCopies、BookInventory、Loans | createBook、addCopies、borrowBook | DB-01、DB-03 |
| P0-17 | 进程、三层及装配 | ACCEPTED | 分离前后端并隔离业务依赖 | Windows C++17、MSVC x64、CMake、Qt 6 Widgets 与 Network、Designer .ui。独立本机 C/S。Handler → Service → Store，构造注入 SqlStore | 业务脱离通信及存储即可测试 | 双目标与启动装配 | NFR-001、NFR-002、NFR-003、NFR-004 | SQL Server Express 2022、外部配置、ODBC 18 | cpp-httplib、nlohmann/json、本机 HTTP/1.1、REST 与动作式 JSON | BUILD-01、BUILD-02、UNIT-01、HTTP-01 |
| P0-18 | 单体业务模块 | ACCEPTED | 五个管理界面共享主体与事务 | auth、books、readers、loans 四个业务模块，health 独立探测，infra 共享设施 | 降低重复，保持单连接事务 | 目录、依赖与测试 | NFR-003、FR-006 | 七表与库存视图 | OpenAPI 3.1 及 C++ 契约 | UNIT-02、API-01 |

## 2. P1 设计基线

| 决策编号 | 名称 | 状态 | 背景与问题 | 已选方案 | 理由 | 影响范围 | 关联需求 | 数据库对象 | 接口 | 关联测试 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1-01 | 预置管理员 | ACCEPTED | R1 四个样例账户均禁用，首次身份无来源 | A，初始化预置，私有输入设置合法加盐摘要，重复不覆盖 | 避免公共注册与共享默认密码 | 初始化与认证 | FR-001、BR-004 | Accounts | initializePreset、login | DB-07、IT-03 |
| P1-02 | 读者开户 | ACCEPTED | R1 允许单独建档导致无登录主体 | A，建档同时创建读者账户，管理员设置初始密码，以读者编号登录 | 消除部分成功及角色注入 | readers 调用 auth 的密码能力，统一写入 | FR-005、BR-005 | Readers、Accounts | createReader、insertReaderWithAccount | DB-10、IT-04、API-10 |
| P1-03 | 密码与会话 | ACCEPTED | 登录需要明确期限和撤销路径 | B，成熟加盐密码哈希，不透明随机令牌、进程内固定两小时，主动退出、重启、账户停删失效 | 本机单进程易维护且可撤销 | auth、所有受保护请求 | BR-001、BR-006 | Accounts，无会话表 | login、authenticate、logout | UT-01、UT-02、API-03、API-07、IT-01 |
| P1-04 | 限时撤销 | ACCEPTED | 误借纠正与归还语义需要分开 | B，本人在借、可信 UTC 在 10 分钟内含等号，状态与释放同事务 | 限定误操作窗口，终态互斥 | loans | FR-006、BR-007 | Loans、BookCopies | cancelLoan、returnLoan | DB-04、DB-08、API-15 |
| P1-05 | 限制删除 | ACCEPTED | 历史引用不可破坏 | A，业务预检及外键阻止关联删除，允许删读者时同步清账户、失效会话 | 保留可查询历史 | 四业务模块 | BR-003、BR-008 | 全部外键、Loans | 各资源 DELETE、invalidateAccount | DB-02、IT-02、API-11 |
| P1-06 | 可空唯一 ISBN | ACCEPTED | 未知书号与多册同版并存 | B，空白转 NULL，非空筛选唯一，增册用副本 | 区分书目与单册 | books | FR-003、BR-009 | Books、UX_Books_ISBN | createBook、updateBook | DB-02、API-12 |
| P1-07 | 类别借阅规则 | ACCEPTED | R1 无规则列，竞争可能超额 | C，当前类别控制上限和借期，按读者串行，仅计在借，固定 DueAt，动态逾期 | 管理员可调，旧账不变 | readers、loans、事务 | FR-004、FR-006、BR-010 | ReaderCategories、Readers、Loans | updateReaderCategory、borrowBook | DB-05、DB-09、IT-05 |
| P1-08 | 统一副本批次 | ACCEPTED | 原路径只能表示单书目，原正文限制不足 | B+C，GUI 与 UTF-8 CSV 统一 JSON，预览和重验，合计至多 1000 册，原子提交 | 保持原始行号与统一错误反馈 | Qt、books、HTTP | FR-003、BR-011 | Books、BookCopies | addCopies、batchCopies | API-02、DB-11、UI-04、UT-04 |
| P1-09 | 部分历史快照 | ACCEPTED | 仅联查现值会改变历史规则含义 | 修订 B，仅固化当次读者类别名、借期及应还时间，其余名称实时关联 | 保留历史依据，控制冗余 | loans、读模型、升级 | BR-012 | Loans、类别和资料联查 | Loan、listMyLoans、listAllLoans | DB-06、DB-09、IT-07 |
| P1-10 | 本地功能分支 | ACCEPTED | R1 此前没有可复查的提交基线 | main、按需分支、测试与独立审查、按需打标 | 保留历史，隔离未批准实现 | Git 与交付记录 | NFR-006 | SQL 版本随分支 | 契约与阶段清单同改 | GIT-01 |

## 3. P2 认证与工程边界

| 决策编号 | 名称 | 状态 | 背景与问题 | 已选方案 | 理由 | 影响范围 | 关联需求 | 数据库对象 | 接口 | 关联测试 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P2-01 | 密码处理 | ACCEPTED | 需要安全可验证的凭据 | 固定官方 libsodium，Argon2id 编码自带随机盐和成本 | 复用成熟实现，四工作线程实测 | CMake、auth | FR-001、BR-004、BR-006 | Accounts.PasswordHash | initializePreset、login | UT-05、IT-03、IT-11 |
| P2-02 | 编号同步 | ACCEPTED | 改号后身份不可漂移 | ReaderID 永久，编号与 LoginName 同事务同改，密码不变，成功后清全部旧会话 | 唯一冲突整体回滚，保留历史 | readers、auth | FR-005、BR-005、BR-006 | Readers、Accounts、Loans | updateReader、invalidateAccount | IT-04、API-10、UT-02、IT-10 |
| P2-03 | HTTP 预算 | ACCEPTED | 千册批次与普通请求的正文大小不同 | 普通请求限 16384 字节，仅 POST /api/copies/batch 限 655360 字节且合计至多 1000 册，逐块计量 | 内存有界 | Handler、客户端 | FR-001、BR-011、NFR-002 | BookCopies | login、batchCopies | HTTP-02、API-02、API-20 |
| P2-04 | 借阅规则类型 | ACCEPTED | 规则边界须一致 | 两个类别规则与借期快照均为正 smallint，1 至 32767 | CHECK、C++ 与 JSON 一致 | readers、loans | FR-004、FR-006、BR-010、BR-012 | ReaderCategories、Loans | updateReaderCategory、borrowBook | DB-02、DB-14、UNIT-02 |
| P2-05 | 事务并发 | ACCEPTED | 超借和竞争终结 | READ COMMITTED，按读者等固定顺序取锁，必要时 UPDLOCK 与 HOLDLOCK，条件更新、唯一索引及外键兜底 | 单请求单事务单连接，失败回滚，提交不明先查证 | 各 Store | BR-003、BR-004、BR-007、BR-010 | Accounts、Readers、BookCopies、Loans | initializePreset、borrowBook、returnLoan、cancelLoan | DB-03、DB-04、DB-05、DB-13、IT-03 |
| P2-06 | 数据库隔离 | ACCEPTED | 认证需要真凭据，结构回归要求空凭据 | Dev、Integration 与结构回归副本分离。三个历史库及原有 R2B_Regression 只读。业务模块和端到端测试分库，最终库留交付阶段 | 名称、版本、数据集共同保护 | 安装、验证、外部配置 | BR-004、NFR-004、CR-004 | 全库 | getHealth、login | DB-07、DB-12、IT-03、IT-09 |

## 4. R4 实现与验证边界

- **P1-03 与 P2-01**　[认证服务](../../src/server/auth/auth_service.cpp)使用 Argon2id，受保护的业务操作仍复核账户身份与版本。注销只在内存中检查并移除有效会话，数据库无法访问时也能执行。并发注销和正常关窗分别见 IT-12、UI-07。
- **P2-02**　同步改号取代保留旧登录名的建议。[读者服务](../../src/server/readers/reader_service.cpp)在两表提交后按原版本撤销会话，保留新编号登录的会话。沿用 R2-B 的 AccountVersion，不对旧库提供登录。历史编号与账户不一致时只读核对并报告差异，不批量纠偏。
- **P2-03 至 P2-05**　[正文限制](../../src/server/infra/body_limits.hpp)按方法和路径生效。批次提交重新核对书目。[借阅服务](../../src/server/loans/loan_service.cpp)按当前类别核对额度并保留借出条款，归还与撤销互斥。运行时边界见 API-15、API-16、API-20，真实 HTTP 竞争及回滚见 IT-05、IT-06、IT-08。
- **P2-06**　R4 复用 `round2b` 结构。按[阶段清单](../../tests/baselines.json)核对 `LibrarySystem_Test_Books`、`LibrarySystem_Test_Readers`、`LibrarySystem_Test_Loans` 和 `LibrarySystem_Test_BusinessE2E` 的独立标记。使用已有业务样例复测，不以清库或重建代替验证。

层次与运行路径见[架构说明](system_architecture.md)。变更时同步核对[物理设计](../03_database/physical_design.md)、[模块接口](../04_interfaces/module_interfaces.md)和[流程图索引](../05_workflows/business_flows.md)。
