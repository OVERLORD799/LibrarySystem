# LibrarySystem 协作规范

交付目标是山东大学《数据库应用技术》课程的设计文档、可恢复的完整数据库备份和可运行程序。本轮为 **R5.2 教师评阅优化**。以未压缩的 `delivery/named/LibrarySystem_R5_Candidate/` 为交付源，历史 ZIP 不用于更新现行目录。只改导读、手册与验证资料，保留设计报告、备份、运行文件及源码。RAR 另行授权。保留正式材料与单人组实名版本，等待负责人最后审查。

## 开始任务

1. 在项目根目录查看 `git status -sb`、分支、历史和实际差异。保护未提交修改、原始 PPT、VS Code 任务、练习 main.cpp 和各阶段原始证据。先读 [README](README.md)、[进度](docs/05_workflows/progress.md)、[决策](docs/02_architecture/design_decisions.md)、[需求](docs/01_requirements/requirements.md)、[矩阵](docs/01_requirements/traceability_matrix.md)及对应的设计、代码和测试。
2. 课程原文以[考核说明](数据库应用技术大作业考核说明%281%29.pptx)为准，教材第十章只供参考。按编号区分课程要求、业务推导、项目扩展和建议。P1-01 到 P1-10 与 P2-01 到 P2-06 已批准，不能重新列为待定。新增建议标 PROPOSED。
3. v0.2.0 为 R2-A，feature/auth 固定 da78bd0。R4 审核提交 78fb1f1 经批准以双亲合并落在 main 的本地 v1.0.0，发布只在 integration/release 集成。按[本地工作流](docs/05_workflows/git_workflow.md)和[发布看板](docs/05_workflows/release_swarm_board.md)隔离开发。禁止推送、配置远程、合并发布成果到 main、另打标签、强制重置、清理既有分支或工作树、代为提交作业或发送邮件。

## 开发与变更

- 沿用 Windows、C++17、MSVC x64、VS Code、CMake 和 Git。Qt Widgets、Designer .ui 及 Network 客户端只通过本机 HTTP/1.1 与 JSON 访问 cpp-httplib 和 nlohmann/json 服务端。仅监听 127.0.0.1。外部配置、Windows 集成身份和 ODBC Driver 18 连接 SQL Server Express 2022。
- 遵守[三层约定](docs/02_architecture/p017_layers.md)与[模块边界](docs/02_architecture/p018_modules.md)。Handler 调 Service，Service 构造注入 Store 抽象，SqlStore 实现。业务层不依赖 Qt、HTTP、JSON、SQL、连接串或 ODBC 句柄。禁止循环依赖、擅自扩大范围和新增依赖。
- auth 用 libsodium Argon2id 处理本地预置凭据和固定两小时随机会话。读者改号时同步改登录名，保留密码，提交后清会话。readers 管理类别规则、资料与原子开户，books 维护书目、可空唯一 ISBN 和统一副本批次，loans 负责本人借还撤销及管理员只读查询。health 匿名探测连接，携带令牌时先复核身份，infra 提供配置与数据访问设施。
- 借书按读者加锁，保存实际 CopyID、类别与期限快照、DueAt。本人在借记录可在借出后 10 分钟内含边界逻辑撤销。历史不物删。开户、删除读者与账户、借还撤销、最多 1000 册的副本批次分别采用同连接原子事务。见[物理设计](docs/03_database/physical_design.md)。
- 公共接口变更先写明调用方、兼容性、需求与测试影响，再同步 [OpenAPI](docs/04_interfaces/openapi.yaml)、[错误码](docs/04_interfaces/error_codes.md)、[C++ 契约](docs/04_interfaces/module_interfaces.md)、示例和实现状态。新增阶段先评审[基线清单](tests/baselines.json)，保留历史断言。
- 数据变更同时更新[脚本](database/scripts/)、[字典](docs/03_database/data_dictionary.md)、ER、版本标识、迁移、样例和回滚验证。新装、升级和恢复分开。保留已有十库。LibrarySystem 仅首次空库安装和取证，严禁重建或覆盖。演练使用新建的隔离激活库、模拟迁移库和备份恢复副本。不得覆盖备份、恢复到已有库或删除库。没有可信依据不迁移历史。
- 目录和普通文件用英文小写下划线，保留标准文件名。C++ 变量用英文小驼峰，名称反映类型和用途，布尔量优先 is、has、can。中文文档用 UTF-8 Markdown，按 docs/01 至 07 现有分类归档。Mermaid 用英文 ID、中文标签，.mmd 不加围栏。
- 真实配置、密码、摘要、令牌、含凭据连接串、备份与依赖缓存不进 Git 或普通日志。配置示例和验证材料须脱敏。开发凭据仅存放在忽略的 secrets 目录并由当前用户 DPAPI 保护，禁止打印、提交或在参数中传递。仅允许三个已批准的虚构演示账户的明文密码出现在 `delivery/named/LibrarySystem_R5_Candidate/` 下的 `请先阅读.txt`、`00_演示账户及密码.txt` 和 `03_程序/程序使用说明.pdf` 首页。运行时从现有本地演示卡读取，禁止改密、重建账户、写进源码或在聊天与截图中显示。保留 R5 历史 ZIP 的零明文要求，使用 `tests/release_privacy.ps1 -Candidate` 检查新版目录。组员真实资料只进入受保护的本地输入、封面、分组页和交付文件名。不得将含个人字段的截图、文件名或文本写进版本库和普通日志。

## 结束任务

保持需求编号稳定，同步图、矩阵、[用例](docs/06_testing/test_cases.md)和进度。按[环境说明](docs/05_workflows/development_environment.md)执行适用的编译、CTest、接口、SQL、联调、图形渲染和链接检查，用 `python tests/check_git.py --release` 检查差异、历史与待提交路径，按[发布清单](docs/07_delivery/release_manifest.md)核验实名候选包和记录。禁止伪造成功返回、将设计标为实现或把未跑的用例记作通过。交付文件清单、命令、结果、证据、未验证项与待决问题，保留原阶段报告。
