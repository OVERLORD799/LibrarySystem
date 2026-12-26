# 需求追踪矩阵

依据[需求规格说明书](requirements.md)和[考核说明](../../数据库应用技术大作业考核说明%281%29.pptx)建立。功能与菜单关系见[功能结构图](function_structure.mmd)。

- FR 为课程功能，NFR 为课程非功能性要求，CR 为考核与交付约束。BR 为业务推导，不单列课程分值。P0 与本轮设计取舍不另加课程分。
- FR-002 至 FR-006 均包含需求规格第 4.1 节的列表、增删改查、类别名称显示、增改下拉选择及对应表数据来源检查。按各模块实际类别项核对后，记录适用性。
- `TBD` 表示尚未确定。测试编号对应[第一轮验证报告](../06_testing/round1_verification.md)，仅证明“实现状态”中注明的范围。契约与 SQL 测试均不能替代业务流程验收。

| 需求编号 | 课程要求 | 功能模块 | 实现文件 | 测试编号 | 实现状态 |
| --- | --- | --- | --- | --- | --- |
| FR-001 | 第 5 页 a，两类用户登录后进入各自主界面，合计 2 分 | 用户登录 | TBD · [认证契约](../../src/server/auth/contracts.hpp) | API-01、UNIT-02 | 未实现，仅有契约 |
| FR-002 | 第 5、6 页 d，维护图书类别并满足共同要求，2 分 | 图书类别管理 | TBD · [图书契约](../../src/server/books/contracts.hpp) | API-01、DB-02 | 未实现，已验类别关联 |
| FR-003 | 第 6 页 e，维护图书并满足共同要求，类别选项取自图书类别表，2 分。项目决策 P0-05 另验批量录入副本与库存统计 | 图书管理 | TBD · [图书契约](../../src/server/books/contracts.hpp) | API-01、DB-01、DB-02 | 未实现，已验库存与批量数据 |
| FR-004 | 第 6 页 f，维护读者类别并满足共同要求，2 分 | 读者类别管理 | TBD · [读者契约](../../src/server/readers/contracts.hpp) | API-01、DB-01 | 未实现，已有类别表 |
| FR-005 | 第 6 页 g，维护读者并满足共同要求，类别选项取自读者类别表，2 分 | 读者管理 | TBD · [读者契约](../../src/server/readers/contracts.hpp) | API-01、DB-02 | 未实现，已验账户绑定约束 |
| FR-006 | 第 6 页 h，借阅列表与增删改查，涉及类别时遵守共同要求，2 分。项目决策 P0-05 另验借阅记录关联实际 CopyID。P0-02、03 验本人借阅、归还、逻辑撤销及管理员全体只读查询 | 图书借阅管理 | TBD · [借阅契约](../../src/server/loans/contracts.hpp) | API-01、DB-02 至 DB-04 | 未实现，已验 SQL 事务与竞争 |
| FR-007 | 第 5 页 b，显示图书类别、图书、读者类别、读者四个管理入口，1 分。另有项目扩展借阅只读入口 | 系统管理主界面 | TBD | API-01 | 未实现，仅有登录及查询契约 |
| FR-008 | 第 5 页 c，显示图书借阅管理入口，1 分 | 读者借阅主界面 | TBD | API-01 | 未实现，仅有登录及借阅契约 |
| NFR-001 | 第 1、4 页，Windows 10 或 11、C++、SQL Server Express，程序可运行 5 分 | 运行环境与程序启动 | [CMake](../../CMakeLists.txt)、[客户端](../../src/client/main.cpp)、[服务端](../../src/server/main.cpp) | BUILD-01、BUILD-02、HTTP-01 | 双进程骨架已运行，课程程序待完成 |
| NFR-002 | 第 1 页，前后端分离 | 程序整体 | [Qt 客户端](../../src/client/main.cpp)、[健康接口](../../src/server/health/health_handler.cpp) | BUILD-02、HTTP-01、HTTP-02 | 已验证本机 HTTP 分离 |
| NFR-003 | 第 4 页，接口层、业务层、数据层，1 分 | 三层架构 | [Handler](../../src/server/health/health_handler.cpp)、[Service](../../src/server/health/health_service.cpp)、[Store](../../src/server/infra/odbc_health_store.cpp) | UNIT-01、UNIT-02、HTTP-01 | 健康检查三层已验证，业务待实现 |
| NFR-004 | 第 4 页，数据库连接配置从文件读取，1 分 | 数据库连接配置 | [外部配置](../../config/server.example.json)、[解析](../../src/server/infra/config.cpp)、[ODBC](../../src/server/infra/odbc_health_store.cpp) | ODBC-01、CFG-01、HTTP-02 | 已验证外部配置和连接目标切换 |
| NFR-005 | 第 4 页，标识符反映类型和功能，4 分 | 程序命名 | [协作规范](../../AGENTS.md)、[公共类型](../../include/library/domain.hpp) | TBD | 已制定规范，最终代码待审查 |
| BR-001 | 业务推导，PPT 未单列，拒绝无效身份、跨读者访问和管理员借阅写入 | 登录、主界面及管理权限 | TBD · [权限契约](../04_interfaces/openapi.yaml) | API-01、UNIT-02 | 未实现，仅验字段及类型边界 |
| BR-002 | 业务推导，PPT 未单列，区分空结果、操作失败与成功 | 五个管理模块的结果反馈 | [健康窗口](../../src/client/main.cpp)、[错误约定](../04_interfaces/error_codes.md) | HTTP-01、HTTP-02 | 仅验证基础检查失败分支 |
| BR-003 | 业务推导，PPT 未单列，操作后维持关联数据一致 | 类别、图书、读者及借阅关联 | [约束与索引](../../database/scripts/01_schema.sql) | DB-01 至 DB-04 | 数据库验证通过，业务事务待实现 |
| CR-001 | 第 1、2、9 页，每组 1 至 3 人，说明分工并提交贡献排名 | 分组及任务说明 | TBD | TBD | 未实现 |
| CR-002 | 第 3、9 页，六项内容齐全、描述清晰、设计合理，遵守原创要求 | 设计文档与程序核对 | [数据库四部分设计](../03_database/database_requirements.md)、[架构](../02_architecture/system_architecture.md) | DOC-01 | 部分文档已完成，待汇编与评审 |
| CR-003 | 第 3、10 至 12 页，标题、正文、图表和连续编号符合要求 | 设计文档版式 | TBD | TBD | 未实现 |
| CR-004 | 第 3 页，完整可恢复、与设计一致、每表至少 3 条且各表一致，5 分 | 数据库备份与恢复 | [数据](../../database/scripts/02_seed.sql)、[检查](../../database/scripts/03_verify.sql) | DB-01 | 仅验证样例数据，未备份或恢复 |
| CR-005 | 第 7、8 页，三项交付物按规定命名打包并按时提交 | 课程提交包 | TBD | TBD | 未实现 |
