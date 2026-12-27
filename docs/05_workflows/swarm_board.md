# 并行开发与集成看板

本机 Git，集成分支从 R2-B 交付点 `da78bd0` 派生。受保护的 main 和 v0.2.0 同为 `08ce266`。每行按实际提交和执行结果记录，只有集成负责人更新。时间均为 UTC。

| Task | Agent | Branch | Status | Progress | Tests | Blocker |
| --- | --- | --- | --- | --- | --- | --- |
| R2-C 公共修复及接口 | Agent-0 | integration/business | PASSED | 36 操作契约、写事务身份复核、分路径预算、公共分页和网络已编译，四库激活 | Release CTest 6/6，实库 ODBC 及 HTTP 152 请求通过，真实窗口正常、延迟、离线关窗均通过 | 无 |
| R3-A 图书 | Agent-1 books | feature/books | REVIEW | 后端 6cf5edd → 8464320，GUI/CSV 83c8881 → 41ad10f | 7/7，集成版图书 181 次 HTTP、认证 152 次通过 | 无 |
| R3-B 读者 | Agent-2 readers | feature/readers | INTEGRATED | 后端 5ab3c9a → 7325681，GUI 6b0accb → 96d7570，离屏通过 | 8/8，集成版读者 171 次 HTTP、认证 152 次通过 | 无 |
| R3-C 借阅 | Agent-3 loans | feature/loans | FIXING | 后端 a42c234 → c6a425b，GUI df64226 → 7bf6501，修复 REV-01/06/08 | 集成版 12/12、借阅 138 请求、认证 152 请求通过 | 无 |
| R3-D 独立测试 | Agent-4 qa | test/business | PASSED | 14c0121，独立设计 E2E-A 至 H | 专用服务 8/8、143 请求，独立到期检查待集成 | 无 |
| R4 独立审查 | Agent-5 review | integration/business | REVIEW | 检查实际差异、GUI、SQL、证据 | 审查中 | 无 |
| R4 集成和验收 | Agent-0 | integration/business | TESTING | 36 个操作与 5 个业务界面完成集成，测试中 | SQL 30 非法写及 4 组真实锁等待通过 | 无 |

## 协调日志

- 2026-12-27 10:17–10:19 核对 Git、工具链、六个原库。10:18 发出三个独立任务，三人并行只读预检后反馈。24 逻辑核、约 127 GiB 内存。各开发树独用构建目录和数据库，单树编译最多 4 路。桌面验证由集成负责人串行调度。

- 10:21–10:29 按原脚本创建并激活四个独立库，核对样例、重复激活拒绝及结构。10:29 从公共提交 8ad6ef5 建立四个独立工作区，三个开发智能体并行编码。专用构建目录均位于各自工作区内，依赖从原树 build/deps 只读复用，SQL 测试设置不同样例标记。
- 10:33 Qt 登录按钮的系统光标移动未送达，改用 QWindow 事件并加强像素断言。关窗三场景 5/1502/1507 ms，服务端观察到会话失效，记录在 build/verification/swarm/auth/Release/shutdown/ce2e0ffc08。
- 10:35–10:40 各模块快进至公共修正 f4c5c29，解决 Windows 标准输入的 Unicode 问题。BusinessE2E 专库 30 项约束及四组 SQL 锁竞争验证通过。三个后端先于界面交付，先后按提交集成。原 GUI 关闭流程拆分测试代码后再次跑通。
- 10:41–10:43 串行合入读者 7325681、借阅 c6a425b，均无冲突，契约回归与对应专库复测通过。测试分支从原公共提交依次快进到 f4c5c29 和 c6a425b，便于读取最新 OpenAPI、调用同一正式服务及使用相同的测试库保护。
- 10:44 图书和借阅开发者交付 GUI 并结束首轮，复用名额实际启动独立 qa 及 review。QA 用 c6a425b 服务代码单独构建，独占 BusinessE2E。review 仅写缺陷清单，不操作 Git 或数据库。读者页离屏验证与桌面测试分开统计。
- 10:45–10:51 GUI 三次合并均无冲突，各次重验编译、CTest、对应专库、认证和 OpenAPI。读者开发者补核原 80 项用例。首轮 6 组 Windows 布局与角色切换通过，补测弹窗与小窗列宽。独立 QA 交还专库，主树补充 396 请求边界矩阵并开始窗口与 SQL 对账。借阅开发者接收审查修复。
