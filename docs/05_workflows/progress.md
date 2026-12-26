# 项目进度与第一轮文件清单

**2026-12-26 · 等待负责人评审**　已完成 P0 同步、数据库设计、双进程骨架、接口契约和最小联调。本轮到此停止。没有创建 Git 提交、推送、业务模块实现或课程提交包。

## 1. 决策和执行记录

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

## 3. 负责人评审清单

| 待审查项 | 当前提案或保留问题 |
| --- | --- |
| 借阅状态 | 保留三种状态。撤销资格、时限、借期与数量限制未固化 |
| 读者与身份 | 统一账户，管理员不绑定资料，读者资料可先建。首次开通、停用处置、凭据更新和会话期限仍待决定 |
| 书目与副本 | 非空 ISBN 唯一。副本按同一位置和数量批量录入，单次上限建议 1000。确认是否接受 |
| 关联与历史 | 默认限制有关联记录的删除。历史显示当前名称，是否需要名称快照待审查 |
| 权限与界面 | 读者通过借阅入口可读书目与类别，无法进入管理界面。管理员仅能查看借阅记录 |
| 课程交付 | 组员分工、贡献排名和本学期截止时间待核实。正式排版、完整备份恢复及提交包均待后续安排 |

下一步由负责人审查[数据库设计](../03_database/database_requirements.md)、[接口契约](../04_interfaces/openapi.yaml)和[工程架构](../02_architecture/system_architecture.md)。评审结果未返回前不启动批量业务开发。
