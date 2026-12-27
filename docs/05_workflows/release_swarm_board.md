# R5 发布协作看板

2026-12-27，时间为 UTC。仅由集成负责人更新。状态使用 PENDING、RUNNING、BLOCKED、REVIEW、FAILED、DONE。工作树位于项目同一父目录，代码从本地 v1.0.0 派生。

| 智能体 | 任务和文件 | 工作树与分支 | 状态 | 依赖及阻塞 | 实测、提交和复审 | 缺陷处理 |
| --- | --- | --- | --- | --- | --- | --- |
| Agent-0 Lead | 公共脚本、基线、集成、截图、指南、交付包 | library_system · integration/release | RUNNING | R4 核验通过 | 合并 5f2cb1c，双配置 14/14 | 持续跟踪 |
| Agent-1 Database | 正式库、备份、恢复脚本和证据 | library_system_r5_database · release/database | RUNNING | 库名检查通过 | 待执行 | 待复核 |
| Agent-2 Release | 构建、运行环境、打包、启停 | library_system_r5_distribution · release/distribution | RUNNING | 独立构建 | 待执行 | 待复核 |
| Agent-3 Documentation | 设计报告、可复现源、图表 | library_system_r5_report · docs/course-report | RUNNING | 成员信息未提供，先用占位 | 待执行 | 待复核 |
| Agent-4 QA | 黑盒、恢复库业务与异常测试 | library_system_r5_qa · test/release | PENDING | 等待并发名额 | 待执行 | 待复核 |
| Agent-5 Reviewer | 代码、实物、评分和缺陷审查 | library_system_r5_review · review/release | PENDING | 等待候选实物 | 待执行 | 待复核 |

## 协调记录

- 12:13–12:14 核实 10 个已有数据库和 6 个原工作树。正式库不存在。R4 Git、文档、契约、实测档案、Debug 和 Release CTest 通过。合并仅包含原 main 和已审业务提交，树 b97929ef 与业务提交相同。设置 v1.0.0 后创建发布集成分支和五个隔离工作树。

- 12:14–12:15 启动前三个隔离任务。同时在线容量为负责人和三名子智能体。QA 与独立审查后续接入。
- 12:18 先合入 d8ce8c5 的建表保护，集成节点 ed2289a。负责人接手未激活样例回归和迁移演练。DB-06 在新库 LibrarySystem_Test_R2A_Migration_R5 实测四阶段通过，使用 v0.1.0 与原模拟台账。
- 12:19–12:21 发布与 R4 历史检查分离。全新集成目录两配置各 14/14。IT-03 在 LibrarySystem_Test_R5_Activation 观测到两条 UPDATE 实际锁等待，初始化仅一次成功，另一次退出码 5。空输入、重放、非样例拒绝和登录复核通过。仅为激活演练允许一个新库名和 activation-r5 标记，正式安装不会使用演练凭据。
