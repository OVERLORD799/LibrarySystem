# 项目进度与阶段记录

**R2-A · 设计同步已完成，等待负责人审查。** 本地 main 与 v0.1.0 保留 R1。当前仅有一个功能分支 feature/design-sync。没有合并、远程推送或 R2-B 正式开发。评审入口为[本轮报告与文件清单](../06_testing/round2a_verification.md)、[设计决策](../02_architecture/design_decisions.md)、[测试用例](../06_testing/test_cases.md)及[分支流程](git_workflow.md)。

## 当前阶段

| 主题 | 可核查成果 | 尚未落地 |
| --- | --- | --- |
| 需求及决策 | 21 个原编号保留，新增 BR-004 至 BR-012 和 NFR-006。十项 P1 均 ACCEPTED | 负责人审查工程建议，课程分值保持原样 |
| 设计与契约 | 7 表 37 列、库存视图、36 项 API、四个业务模块头文件、12 张 Mermaid 图及三页 draw.io | 35 项业务 API 均 planned |
| 数据验证 | R2-A 独立新装库及 R1 模拟台账升级库通过结构与数据检查，验证并发竞争、原子回滚与快照保护 | R1 原库未做迁移。没有真实史料时不得补猜。未演练交付备份恢复 |
| 构建与联调 | Debug、Release、单目标、CTest 及健康 HTTP 200、503、离线均有本轮证据 | 预置和测试账户均禁用，尚无认证和管理窗口 |
| 交接 | [自动化命令](development_environment.md)及[流程图](business_flows.md)可独立复核 | 下一轮需单独授权。密码库与读者改号策略见 PROPOSED |

以下是 **R1 历史记录**。当时未提交，后在 R2-A 修改前按授权保留为首个本地提交。历史文件内容从 v0.1.0 读取，链接指向当前同名资料。

## 1. R1 决策和执行记录

| 阶段 | 结果 | 证据 |
| --- | --- | --- |
| 初始化与需求分析 | 保留初稿中的 21 个编号与 8 项课程功能 | [需求规格](../01_requirements/requirements.md)与[矩阵](../01_requirements/traceability_matrix.md) |
| P0 同步 | `git apply --check` 通过后仅应用 `p0_decisions.patch` 一次，反向预检通过。未另行应用 p005 补丁 | [分层约定](../02_architecture/p017_layers.md)与[模块约定](../02_architecture/p018_modules.md) |
| 数据库设计 | 七张基表和一个库存视图。新建一套独立测试库并核查种子数据 | [数据字典](../03_database/data_dictionary.md)与[物理设计](../03_database/physical_design.md) |
| 接口与骨架 | CMake 双目标，Qt 窗口、服务端三层健康检查、四模块声明、OpenAPI 3.1 | [架构说明](../02_architecture/system_architecture.md)与[接口清单](../04_interfaces/api_conventions.md) |
| 验证 | 基础设施、契约、SQL 回滚及争用有执行记录。业务验收与备份恢复仍未执行 | [验证报告](../06_testing/round1_verification.md) |

补丁 SHA-256 为 `B7CE7F53A390B2615C20B5E9F34759E9F18F69943D3A96338503F2FCF785FFB0`。预检时共涉及八个文件。随后同步了阶段说明、评审边界和验证证据。教材仅供参考，课程功能、分值和交付要求以[考核说明](../../数据库应用技术大作业考核说明%281%29.pptx)为准。

## 2. 文件清单与工程目录

仓库开始时尚无提交，故按操作前的文件清单和 SHA-256 比较，而非以 git diff 为空推断没有更改。`+` 表示新建（含补丁引入），`~` 表示更新，`=` 表示原样保留。本轮新增 58 个工程文件，修改 6 个原有文件。省略 Git 元数据、11 个原有占位文件、根目录 5 个原有编译产物、构建缓存和 Python 字节码。

```text
library_system/
├── .vscode/
│   └── tasks.json  =
├── build/  （本地生成，已忽略）
├── cmake/
│   └── server_dependencies.cmake  +
├── config/
│   └── server.example.json  +
├── database/
│   ├── backups/  （占位）
│   └── scripts/
│       ├── 01_schema.sql  +
│       ├── 02_seed.sql  +
│       └── 03_verify.sql  +
├── docs/
│   ├── 01_requirements/
│   │   ├── function_structure.mmd  ~
│   │   ├── requirements.md  ~
│   │   └── traceability_matrix.md  ~
│   ├── 02_architecture/
│   │   ├── library_layers.drawio  +
│   │   ├── p017_layers.md  +
│   │   ├── p018_modules.md  +
│   │   ├── p018_modules.mmd  +
│   │   └── system_architecture.md  +
│   ├── 03_database/
│   │   ├── conceptual_design.md  +
│   │   ├── data_dictionary.md  +
│   │   ├── database_requirements.md  +
│   │   ├── er_diagram.mmd  +
│   │   ├── er_diagram.png  +
│   │   ├── logical_design.md  +
│   │   └── physical_design.md  +
│   ├── 04_interfaces/
│   │   ├── api_conventions.md  +
│   │   ├── error_codes.md  +
│   │   ├── module_interfaces.md  +
│   │   └── openapi.yaml  +
│   ├── 05_workflows/
│   │   ├── development_environment.md  +
│   │   └── progress.md  +
│   └── 06_testing/
│       ├── evidence/
│       │   ├── qt_offline.png  +
│       │   ├── qt_ready.png  +
│       │   ├── qt_unavailable.png  +
│       │   └── round1_execution.txt  +
│       └── round1_verification.md  +
├── include/
│   └── library/
│       └── domain.hpp  +
├── src/
│   ├── client/
│   │   ├── CMakeLists.txt  +
│   │   ├── health_window.ui  +
│   │   └── main.cpp  +
│   └── server/
│       ├── auth/
│       │   └── contracts.hpp  +
│       ├── books/
│       │   └── contracts.hpp  +
│       ├── health/
│       │   ├── health_handler.cpp  +
│       │   ├── health_handler.hpp  +
│       │   ├── health_service.cpp  +
│       │   └── health_service.hpp  +
│       ├── infra/
│       │   ├── config.cpp  +
│       │   ├── config.hpp  +
│       │   ├── odbc_health_store.cpp  +
│       │   └── odbc_health_store.hpp  +
│       ├── loans/
│       │   └── contracts.hpp  +
│       ├── readers/
│       │   └── contracts.hpp  +
│       ├── CMakeLists.txt  +
│       └── main.cpp  +
├── tests/
│   ├── check_design.py  +
│   ├── CMakeLists.txt  +
│   ├── contracts_test.cpp  +
│   ├── database.ps1  +
│   ├── health_service_test.cpp  +
│   ├── smoke.ps1  +
│   ├── sql_constraints.sql  +
│   └── verify_openapi.py  +
├── tools/
│   ├── new_test_database.ps1  +
│   └── prepare_qt.ps1  +
├── .gitignore  ~
├── AGENTS.md  ~
├── CMakeLists.txt  +
├── CMakePresets.json  +
├── main.cpp  =
├── README.md  ~
└── 数据库应用技术大作业考核说明(1).pptx  =
```

修改范围为协作规范、README、三个需求文件和忽略规则。后者补充本机 CMake 预设及 Python 缓存忽略项。原有 VS Code 任务、main.cpp、PPT 和根目录编译产物均保留。构建依赖和联调临时文件位于本机 build/，不进入版本管理。

## 3. R1 审查结论的去向

首次管理员、读者建档、会话、撤销、关联删除、ISBN、借阅规则、副本录入、快照与版本管理已由 P1-01 至 P1-10 处理，原 R1 评审问题到此关闭。读者仍只读选书、操作本人借阅，管理员只读查阅全体借阅。剩余课程事务为分工排名、本学期截止时间及最终交付核对。
