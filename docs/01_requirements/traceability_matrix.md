# 需求追踪矩阵

依据[需求规格说明书](requirements.md)和[考核说明](../../数据库应用技术大作业考核说明%281%29.pptx)建立。功能与菜单关系见[功能结构图](function_structure.mmd)。

- FR、NFR-001 至 005 与 CR 来自课程。BR-001 至 003 为业务推导。BR-004 至 012 和 NFR-006 为项目 P1 要求，不改变课程分值。
- FR-002 至 FR-006 各按需求第 4.1 节验收。已设计的契约、数据库脚本和实测程序分别标注。TBD 指尚无正式业务实现。
- 测试编号见[用例及状态](../06_testing/test_cases.md)。列出的编号同时包含实际执行和计划执行项，不能由编号推定业务已经通过。[R1 验证](../06_testing/round1_verification.md)与[R2-A 报告](../06_testing/round2a_verification.md)分开保存。

| 需求编号 | 课程要求 | 功能模块 | 实现文件 | 测试编号 | 实现状态 |
| --- | --- | --- | --- | --- | --- |
| FR-001 | 第 5 页 a，两类用户登录后进入各自主界面，合计 2 分 | 用户登录 | TBD · [认证契约](../../src/server/auth/contracts.hpp) | UNIT-02、API-01、API-03、API-04、API-05、API-07、IT-01、UI-01 | 未实现，仅有契约 |
| FR-002 | 第 5、6 页 d，维护图书类别并满足共同要求，2 分 | 图书类别管理 | TBD · [图书契约](../../src/server/books/contracts.hpp) | DB-02、API-01、API-11、UI-02、API-18 | 未实现，已验类别关联 |
| FR-003 | 第 6 页 e，维护图书并满足共同要求，类别选项取自图书类别表，2 分。另验副本、库存和 CSV | 图书管理 | TBD · [图书契约](../../src/server/books/contracts.hpp) | UNIT-02、DB-01、DB-02、DB-11、API-01、API-02、API-09、API-11、API-12、UI-02、UI-03、UI-04、API-16、API-17、UT-03、UT-04、IT-08 | 未实现，已验库存与批量数据 |
| FR-004 | 第 6 页 f，维护读者类别并满足共同要求，2 分。另验最大在借量与天数 | 读者类别管理 | TBD · [读者契约](../../src/server/readers/contracts.hpp) | UNIT-02、DB-01、DB-02、DB-09、API-01、API-11、IT-07、UI-02 | 未实现，已有类别表 |
| FR-005 | 第 6 页 g，维护读者并满足共同要求，类别选项取自读者类别表，2 分。另验原子开户 | 读者管理 | TBD · [读者契约](../../src/server/readers/contracts.hpp) | UNIT-02、DB-02、DB-10、API-01、IT-02、API-09、IT-04、API-10、API-11、UI-02 | 未实现，已验账户绑定约束 |
| FR-006 | 第 6 页 h，列表及增删改查，2 分。另验实际副本、额度、借期与快照、限时撤销和管理员只读 | 图书借阅管理 | TBD · [借阅契约](../../src/server/loans/contracts.hpp) | UNIT-02、DB-02、DB-03、DB-04、DB-05、DB-08、DB-09、API-01、API-08、API-09、E2E-01、API-13、API-14、IT-05、E2E-02、API-15、IT-06、IT-07、UI-02 | 未实现，已验 SQL 事务与竞争 |
| FR-007 | 第 5 页 b，显示图书类别、图书、读者类别、读者四个管理入口，1 分。另有项目扩展借阅只读入口 | 系统管理主界面 | TBD | API-01、UI-01 | 未实现，仅有登录及查询契约 |
| FR-008 | 第 5 页 c，显示图书借阅管理入口，1 分 | 读者借阅主界面 | TBD | API-01、UI-01 | 未实现，仅有登录及借阅契约 |
| NFR-001 | 第 1、4 页，Windows 10 或 11、C++、SQL Server Express，程序可运行 5 分 | 运行环境与程序启动 | [CMake](../../CMakeLists.txt)、[客户端](../../src/client/main.cpp)、[服务端](../../src/server/main.cpp) | BUILD-01、ODBC-01、HTTP-01、E2E-04 | 双进程骨架已运行，课程程序待完成 |
| NFR-002 | 第 1 页，前后端分离 | 程序整体 | [Qt 客户端](../../src/client/main.cpp)、[健康接口](../../src/server/health/health_handler.cpp) | BUILD-01、BUILD-02、HTTP-01、HTTP-02 | 已验证本机 HTTP 分离 |
| NFR-003 | 第 4 页，接口层、业务层、数据层，1 分 | 三层架构 | [Handler](../../src/server/health/health_handler.cpp)、[Service](../../src/server/health/health_service.cpp)、[Store](../../src/server/infra/odbc_health_store.cpp) | BUILD-02、UNIT-01、UNIT-02、HTTP-01 | 健康检查三层已验证，业务待实现 |
| NFR-004 | 第 4 页，数据库连接配置从文件读取，1 分 | 数据库连接配置 | [外部配置](../../config/server.example.json)、[解析](../../src/server/infra/config.cpp)、[ODBC](../../src/server/infra/odbc_health_store.cpp) | ODBC-01、CFG-01、HTTP-01、HTTP-02 | 已验证外部配置和连接目标切换 |
| NFR-005 | 第 4 页，标识符反映类型和功能，4 分 | 程序命名 | [协作规范](../../AGENTS.md)、[公共类型](../../include/library/domain.hpp) | DOC-01、E2E-03 | 已制定规范，最终代码待审查 |
| BR-001 | 业务推导，PPT 未单列，拒绝无效身份、跨读者访问和管理员借阅写入 | 登录、主界面及管理权限 | TBD · [权限契约](../04_interfaces/openapi.yaml) | API-01、API-03、API-04、API-05、API-06、API-08、API-09、API-10 | 未实现，仅验字段及类型边界 |
| BR-002 | 业务推导，PPT 未单列，区分空结果、操作失败与成功 | 五个管理模块的结果反馈 | [健康窗口](../../src/client/main.cpp)、[错误约定](../04_interfaces/error_codes.md) | UNIT-01、HTTP-02、API-01、API-18 | 仅验证基础检查失败分支 |
| BR-003 | 业务推导，PPT 未单列，操作后维持关联数据一致 | 类别、图书、读者及借阅关联 | [约束与索引](../../database/scripts/01_schema.sql) | DB-01、DB-02、DB-03、DB-04、DB-06、DB-12、E2E-01、IT-05、IT-06 | 数据库验证通过，业务事务待实现 |
| BR-004 | 项目 P1-01，预置禁用管理员，私有输入激活 | 认证初始化 | [预置脚本](../../database/scripts/01a_admin.sql) | DB-02、DB-07、GIT-01、API-03、IT-03 | 仅预置验证，凭据激活未实现 |
| BR-005 | 项目 P1-02，一人一账户，资料与账户原子开通 | 读者与身份 | [读者契约](../../src/server/readers/contracts.hpp) | UNIT-02、DB-06、DB-07、DB-10、API-01、IT-02、IT-04、API-10 | 未实现，仅测 SQL 回滚 |
| BR-006 | 项目 P1-03，加盐密码验证，随机令牌与固定两小时会话 | 认证 | [认证契约](../../src/server/auth/contracts.hpp) | UNIT-02、API-01、GIT-01、API-03、API-04、API-05、API-06、UT-01、API-07、IT-01、IT-02、UT-02、IT-03 | 未实现 |
| BR-007 | 项目 P1-04，本人在借十分钟内逻辑撤销 | 借阅 | [借阅契约](../../src/server/loans/contracts.hpp) | UNIT-02、DB-04、DB-08、API-01、API-08、API-09、E2E-02、API-15、IT-06 | 未实现，仅测 SQL 窗口和竞争 |
| BR-008 | 项目 P1-05，关联限制删除，账户和会话同步清理 | 全部管理模块 | [结构](../../database/scripts/01_schema.sql) | DB-02、API-01、IT-02、API-11 | 业务未实现，数据库约束已验 |
| BR-009 | 项目 P1-06，空白书号规范化，非空 ISBN 唯一 | 书目 | [结构](../../database/scripts/01_schema.sql) | DB-02、DB-12、API-01、API-12 | 规范化未实现，唯一索引已验 |
| BR-010 | 项目 P1-07，当前类别限额、借期和动态逾期 | 类别与借阅 | [结构](../../database/scripts/01_schema.sql) | UNIT-02、DB-02、DB-03、DB-05、DB-06、DB-09、DB-12、API-01、E2E-01、API-13、API-14、IT-05、IT-07 | 业务未实现，仅测数据库事务 |
| BR-011 | 项目 P1-08，GUI 与 CSV 统一批次，合计最多 1000 册 | 图书副本 | [图书契约](../../src/server/books/contracts.hpp) | UNIT-02、DB-11、API-01、API-02、UI-03、UI-04、API-16、API-17、UT-03、UT-04、IT-08 | 未实现，仅测容量与 SQL 回滚 |
| BR-012 | 项目 P1-09，当次类别、借期快照和应还时间不变 | 借阅历史 | [查询核查](../../database/scripts/03_verify.sql) | UNIT-02、DB-06、DB-09、DB-12、API-01、E2E-01、IT-07 | 业务未实现，快照约束已验 |
| NFR-006 | 项目 P1-10，本地功能分支与审查 | 版本管理 | [工作流](../05_workflows/git_workflow.md) | GIT-01 | 基线与分支已建立，待独立审查 |
| CR-001 | 第 1、2、9 页，每组 1 至 3 人，说明分工并提交贡献排名 | 分组及任务说明 | TBD | E2E-03 | 未实现 |
| CR-002 | 第 3、9 页，六项内容齐全、描述清晰、设计合理，遵守原创要求 | 设计文档与程序核对 | [数据库四部分设计](../03_database/database_requirements.md)、[架构](../02_architecture/system_architecture.md) | DB-12、DOC-01、DOC-02、E2E-03 | 部分文档已完成，待汇编与评审 |
| CR-003 | 第 3、10 至 12 页，标题、正文、图表和连续编号符合要求 | 设计文档版式 | TBD | E2E-03 | 未实现 |
| CR-004 | 第 3 页，完整可恢复、与设计一致、每表至少 3 条且各表一致，5 分 | 数据库备份与恢复 | [数据](../../database/scripts/02_seed.sql)、[检查](../../database/scripts/03_verify.sql) | DB-01、DB-07、E2E-04 | 仅验证样例数据，未备份或恢复 |
| CR-005 | 第 7、8 页，三项交付物按规定命名打包并按时提交 | 课程提交包 | TBD | E2E-04 | 未实现 |
