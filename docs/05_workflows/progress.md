# 项目进度与阶段记录

**R5.2 · 教师评阅目录待负责人复核。** [25 项验收](../06_testing/round5_2_verification.md) · [独立模拟评阅](../06_testing/teacher_review.md) · [交付清单](../07_delivery/release_manifest.md)

## R5.2 · 2026-12-28

- 快速指南第 1 页说明运行与体验，第 2 页索引 18 个评分项。补全恢复手册与管理操作手册，统一首读文本和 README。保留现有账户、正式备份、正式报告、程序及包内源码。
- 在独立库 `LibrarySystem_R5_QA_R52Trial` 验证自动恢复和借还、额度、临时数据维护。实测环境为本机 SQL Server 2022 Express，人工计时、异机部署及其他版本未验。原 ZIP 仅留作历史记录。未制作 RAR，未向外提交。

**R5.1 · 演示账户交付记录。** [十五项验收](../06_testing/round5_1_verification.md) · [当前目录清单](../07_delivery/release_manifest.md)

## R5.1 · 2026-12-27

- 更新实名候选目录的两份文本、使用说明首页和 SHA-256 清单，三个演示身份均已在既有恢复库完成登录、查询和注销。保留原始 R5 ZIP、报告、备份和程序。本轮未制作压缩包。

**以下保留 R5 初次验收时的结果。** [交付报告](../06_testing/round5_verification.md) · [发布看板](release_swarm_board.md) · [清单和指纹](../07_delivery/release_manifest.md)

## R5 · 2026-12-27

- 复验 78fb1f1，按授权在 main 以 `--no-ff` 合并，核对双亲和相同文件树后标记 v1.0.0。根工作树转到 integration/release，五名子智能体使用各自工作树。开发、桌面和恢复测试分开调度。
- 正式库七表 38 列，完整备份后八次实恢。独立 QA 在实名包恢复副本上核对 36 个操作、故障回滚、并发竞争和实际桌面全流程。原 80 项补证后为 78 PASS、1 PARTIAL、1 NOT RUN。
- 单人组报告两种格式各 30 页，ZIP 包含报告、备份和程序。源码在解压后完成双配置重建。七项候选包相关缺陷及一项内部报告图题问题已闭环。RAR 制作、异机部署与六组实屏检查待办。R5 未合入 main，未推送或提交课程作业。

**以下保留各阶段当时的交付情况。** [验收报告](../06_testing/swarm_verification.md) · [缺陷清单](../06_testing/swarm_defects.md) · [协作看板](swarm_board.md) · [复现说明](development_environment.md) · [分支流程](git_workflow.md)

## R2-C 至 R4 · 2026-12-27

| 阶段 | 已交付工作 | 核查入口 |
| --- | --- | --- |
| R2-C | 脱离数据库的原子注销、结构化 ODBC 错误、异步限时关窗、公共路由、网络和分页、四个隔离库 | [认证](../04_interfaces/authentication.md)、[模块契约](../04_interfaces/module_interfaces.md) |
| R3-A | 16 个图书操作。书目、类别、库存、单册、数量批次及 CSV 预览和提交 | [图书](../../src/server/books/)、[用例](../../tests/books/) |
| R3-B | 10 个读者操作。类别规则、资料、同步开户、改号与历史保护 | [读者](../../src/server/readers/)、[用例](../../tests/readers/) |
| R3-C | 7 个借阅操作。本人借还撤销和查询、期限快照、库存一致性、管理员只读 | [借阅](../../src/server/loans/)、[用例](../../tests/loans/) |
| R3-D 与 R4 | 独立 A 至 H 串联 36 个操作，真实 HTTP、双连接 SQL、Windows Qt 和正式程序分开取证。逐项见验收报告 | [独立验收](../../tests/e2e/)、[原编号](../06_testing/test_cases.md) |

本机 Windows 通过 50 项范围内验收及 8 个独立跨模块场景。原 80 项用例中 75 项 PASS，1 项 PARTIAL，4 项 NOT RUN。详细范围见[逐项用例](../06_testing/test_cases.md)。应用源码至 a1426e3，补充编辑框验证至 a37ad8f。

保留 main 和 v0.2.0 的 08ce266、feature/auth 的 da78bd0 及各工作树。当时为 integration/business。未推送、未合入主分支、未制作课程备份及提交包。以下各阶段内容反映对应交付时点。

## R2-B · 2026-12-27

| 范围 | 已落地 | 待审查或后续 |
| --- | --- | --- |
| 需求 | 保留 31 个需求编号，同步 [P2 六项](../02_architecture/design_decisions.md) 和四项审查修正 | FR-002 至 FR-006 尚未实现 |
| 数据 | Dev 与 Integration 各 7 表 38 列，各激活管理员 1、读者 2，保留禁用样例 2。结构回归独立留存竞争历史 | 原三库仅核对，最终库与备份暂未建立 |
| 认证 | 登录、退出、健康检查共 3 个 implemented，33 项 planned。ODBC 绑定查询、Argon2id 和两小时内存会话 | R4 正式改号和账户管理，后续角色授权 |
| 界面 | 登录、两种工作区、真实状态、退出、故障提示和重新登录 | 其余页面明确待开放。物理多屏与人工体验待验 |
| 验证 | 双配置、全新目录、单目标、CTest、真实 HTTP 与 Qt、SQL 竞争、契约和图形 | 负责人审查后另行授权下一阶段，尚未进入 R2-C |

## R2-A · 已通过审查

[原交付](../06_testing/round2a_verification.md)保留 21 个需求并新增 10 项。P1 十项批准，7 表 37 列、36 个操作、四模块契约、12 张 Mermaid 和 3 页 draw.io 已建立。该阶段仅健康检查运行。模拟台账证明独立升级流程，不用于推断 R1 真实借期。后来批准的 P2 取代保留旧登录名的建议，确定密码库、请求预算、类型、事务和环境隔离。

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
