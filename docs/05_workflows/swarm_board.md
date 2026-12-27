# 并行开发与集成看板

本机 Git，集成分支从 R2-B 交付点 `da78bd0` 派生。受保护的 main 和 v0.2.0 同为 `08ce266`。每行按实际提交和执行结果记录，只有集成负责人更新。时间均为 UTC。

| Task | Agent | Branch | Status | Progress | Tests | Blocker |
| --- | --- | --- | --- | --- | --- | --- |
| R2-C 公共修复及接口 | Agent-0 | integration/business | IN_PROGRESS | 36 操作契约、写事务身份复核、分路径预算、公共分页和网络已编译，四库激活 | Release CTest 6/6，实库 ODBC 及 HTTP 152 请求通过，关窗待桌面 | 无 |
| R3-A 图书 | Agent-1 books | feature/books | IN_PROGRESS | 已核对 16 操作，反馈批量定位、文本与下拉需求 | 待实现 | 无 |
| R3-B 读者 | Agent-2 readers | feature/readers | IN_PROGRESS | 已核对 10 操作、开户预查、行版本与锁序 | 待实现 | 无 |
| R3-C 借阅 | Agent-3 loans | feature/loans | IN_PROGRESS | 已核对 7 操作、时钟、竞争观测与页面要求 | 待实现 | 无 |
| R3-D 独立测试 | Agent-4 | test/business | TODO | 计划覆盖 E2E-A 至 H | 未跑 | 并发上限 4，分批安排 |
| R4 独立审查 | Agent-5 | integration/business | TODO | 检查实际差异、GUI、SQL、证据 | 未跑 | 等代码 |
| R4 集成和验收 | Agent-0 | integration/business | TODO | 保留 80 项原用例和历史证据 | 未跑 | 等业务模块 |

## 协调日志

- 2026-12-27 10:17–10:19 核对 Git、工具链、六个原库。10:18 发出三个独立任务，三人并行只读预检后反馈。24 逻辑核、约 127 GiB 内存。各开发树独用构建目录和数据库，单树编译最多 4 路。桌面验证由集成负责人串行调度。
