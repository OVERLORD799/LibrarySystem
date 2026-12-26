# LibrarySystem 协作规范

本项目服务于山东大学《数据库应用技术》课程。交付目标为设计文档、可恢复的数据库完整备份和可运行的图书管理程序。

## 开始任务

1. 在当前项目根目录检查 Git 状态，阅读 [README](README.md)、[需求规格](docs/01_requirements/requirements.md)、[追踪矩阵](docs/01_requirements/traceability_matrix.md)和任务涉及的已有设计。按需求编号确认范围，保留用户已有文件和未提交改动。
2. 课程范围以[考核说明](数据库应用技术大作业考核说明%281%29.pptx)为依据。教材第 10 章仅供参考。分别记录课程原文、项目决策、业务推导和可选扩展。遇到歧义，写清影响及待确认事项。
3. 已授权第一轮工程建设，包括数据库设计与脚本、独立测试库、接口契约、双进程骨架和最小联调。完成后等待负责人评审，不批量实现业务功能，不删除或覆盖已有数据库，本轮不执行 Git 提交或推送。

## 开发与文档

- 使用 Windows 11、C++17、MSVC x64、VS Code 和 CMake。Qt 6 Widgets / Network 客户端只通过 HTTP/1.1 和 JSON 访问 cpp-httplib 服务端。服务端使用 nlohmann/json，默认仅监听 127.0.0.1，从外部文件读取 ODBC Driver 18 连接配置，优先 Windows 身份验证连接 SQL Server Express 2022。
- 先读[三层约定](docs/02_architecture/p017_layers.md)及[模块边界](docs/02_architecture/p018_modules.md)。四个业务模块按需设置 Handler、Service、Store 抽象和 SqlStore，通过构造函数注入。Handler 不直连数据库，业务层不含 HTTP 或 ODBC 类型。infra 仅提供基础设施，不允许模块循环依赖。
- 借阅只允许读者本人操作，管理员只能查阅。借书、归还、逻辑撤销各自用同一连接完成事务，关联实际 CopyID。不可自行指定撤销时限。
- 先遵守已确认的模块边界与接口约定。调整公共接口前，说明受影响的调用方、兼容性、文档和测试范围。不得自行扩大任务或引入第三方依赖。
- 目录和文件使用英文，普通文件名用小写下划线，保留 `README.md`、`AGENTS.md` 等约定名称。后续 C++ 变量用英文小驼峰，名称反映类型和用途，布尔量优先用 `is`、`has` 或 `can`，避免无含义缩写。
- 中文文档用 UTF-8 Markdown，依次存入 `docs/` 下的 `01_requirements`、`02_architecture`、`03_database`、`04_interfaces`、`05_workflows`、`06_testing`。功能图用纯 Mermaid 源码、英文节点 ID 和中文标签，保存为 `.mmd`。
- 需求编号保持稳定。实现或变更功能时，同步更新相关设计、图、追踪矩阵及测试记录。未知文件与测试编号保留 `TBD`。
- [数据库脚本](database/scripts/)与[数据字典](docs/03_database/data_dictionary.md)同步维护。公开接口以 [OpenAPI](docs/04_interfaces/openapi.yaml) 为准，修改时同步[模块契约](docs/04_interfaces/module_interfaces.md)、示例、错误码和调用方。
- 真实连接配置只保留在本机。不得提交密码、令牌、含凭据的连接串、数据库文件或真实备份。示例先脱敏，再检查实际变更清单。

## 结束任务

检查文件差异、相关需求与链接。图有改动时验证实际渲染，代码有改动时按[开发环境说明](docs/05_workflows/development_environment.md)运行相应构建、CTest 或联调测试。数据库写测试只在独立测试库执行。每次交付列出修改清单、验证方法、结果、未验证项及待决问题。只有具备通过证据的功能才可标为完成。
