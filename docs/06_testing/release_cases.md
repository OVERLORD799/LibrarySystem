# 原 80 项正式用例的 R5 复核

**78 PASS · 1 PARTIAL · 1 NOT RUN · 0 FAIL · 0 BLOCKED。** 下表逐行沿用[原用例](test_cases.md)的需求编号、前置条件、输入、步骤和预期。R4 列保留当时结论，R5 列汇总历史依据及本轮补证，不能解读为对单个程序包重新执行了 80 次相同测试。用例编号是连接两表的键。

- **首次实测或补齐**。IT-03 的首次并发使用未启用的独立等价样例，DB-06 仅用可追溯的标签和模拟台账，E2E-03 以实名版本和原始 PPT 验收。E2E-04 已完成实恢及运行，仍缺 RAR。UI-08 仍未执行指定的人工实屏组合。
- **范围**。测试库 SQL 竞争、隔离服务端时钟及注入、Qt 测试进程、当前桌面的正式程序和交付包黑盒检查各有独立证据。R4 用例中针对原始主线、已激活测试库、原始样例及工具版本的测试条件不回填，按阶段分别记录。
- **证据**。[构建](evidence/r5/build.txt) · [结构回归、图和双配置联调](evidence/r5/pilot.txt) · [业务回放](evidence/r5/replay/readme.md) · [新增 23 项 QA](evidence/r5/qa/named/results.md) · [发布验收](round5_verification.md)。R5 用例、脚本分组、网络请求及验收项分别计数。

| 编号 | 原测试目标 | R4 | R5 | 实际观察或剩余条件 | 证据 |
| --- | --- | --- | --- | --- | --- |
| BUILD-01 | 双配置编译 | PASS | PASS | 全量与解压源码分别构建两配置，每次 14/14，应用完整。 | [build](evidence/r5/build.txt) [rebuild](evidence/r5/rebuild.txt) |
| BUILD-02 | 独立目标 | PASS | PASS | 分端构建客户端 2/2、服务端 12/12。导入表中客户端无 ODBC、sodium 或 Qt Test，服务端无 Qt。 | [builds](evidence/r5/distribution/builds.txt) [build](evidence/r5/build.txt) |
| UNIT-01 | 健康服务 | PASS | PASS | health_service 两配置均通过，成功和失败分别探测。 | [build](evidence/r5/build.txt) |
| UNIT-02 | 契约可编译 | PASS | PASS | module_contracts 及各模块实际服务测试通过。 | [build](evidence/r5/build.txt) |
| ODBC-01 | 只读探测 | PASS | PASS | 双配置均连接 master 与正式库，DB_NAME 匹配，SELECT 1 返回 1。 | [pilot](evidence/r5/pilot.txt) |
| CFG-01 | 切换配置 | PASS | PASS | 更换 JSON 目标有效，非法端口拒绝。空库及不可达目标不启动桌面。 | [pilot](evidence/r5/pilot.txt) [deployment](evidence/r5/qa/named/deployment.txt) |
| HTTP-01 | 双进程正常 | PASS | PASS | 两个配置都观测到真实 Qt 与独立 HTTP 请求，200，Qt 退出 0。 | [pilot](evidence/r5/pilot.txt) |
| HTTP-02 | 异常可区分 | PASS | PASS | 503 对应客户端退出 3，离线退出 4，未注册路径 404。 | [pilot](evidence/r5/pilot.txt) |
| DB-01 | 全新安装 | PASS | PASS | 安装结构、禁用管理员与样例，再独立激活。正式库使用单独首装路径，七表最少 3 行。 | [pilot](evidence/r5/pilot.txt) [fresh](evidence/r5/fresh.txt) [数据库](evidence/r5/database/install.txt) |
| DB-02 | 关系及失败回滚 | PASS | PASS | 30 次非法写入均被拒绝，库存、类别及外键失败回滚通过。 | [pilot](evidence/r5/pilot.txt) |
| DB-03 | 竞争最后一册 | PASS | PASS | SQL 会话 53/55 观测真实等锁，争最后一册写入 1 和 0。 | [pilot](evidence/r5/pilot.txt) |
| DB-04 | 归还与撤销竞争 | PASS | PASS | SQL 等锁后归还胜出，撤销写入 0，库存仅释放一次。 | [pilot](evidence/r5/pilot.txt) |
| DB-05 | 竞争最后一个名额 | PASS | PASS | 同读者两书争最后额度，写入 1 和 0，第二本未占用。 | [pilot](evidence/r5/pilot.txt) |
| DB-06 | 迁移与事务回滚 | NOT RUN | PASS | 新建迁移演练库，模拟台账缺失 51204、规则错误 547、完整升级通过、重放 51200，七项旧投影一致。未推断真实历史。 | [fresh](evidence/r5/fresh.txt) |
| DB-07 | 初始化与重放 | PASS | PASS | 首次未激活。重放依次 51001、51002、51200、51010，行数与 5 个账户版本不变。正式安装重跑也被拒。 | [fresh](evidence/r5/fresh.txt) [recovery](evidence/r5/recovery.txt) [guards](evidence/r5/database/guards.txt) |
| DB-08 | 撤销毫秒边界 | PASS | PASS | SQL 与受控时钟均覆盖 599000、600000、600001 毫秒，前两者成功，后一项只能归还。 | [pilot](evidence/r5/pilot.txt) [loans](evidence/r5/replay/loans.txt) |
| DB-09 | 快照与动态关联 | PASS | PASS | 旧借期和应还时刻保留，动态字段变化，只有未归还且超过到期时刻才逾期。 | [pilot](evidence/r5/pilot.txt) [loans](evidence/r5/replay/loans.txt) |
| DB-10 | 资料与账户同事务 | PASS | PASS | 重名回滚，无历史读者双表清理。另验应用开户中断后无残留。 | [pilot](evidence/r5/pilot.txt) [readers](evidence/r5/replay/readers.txt) |
| DB-11 | 跨书目批次事务 | PASS | PASS | 600+400 插入后回滚，第二书外键错误 547，第一组写入亦无残留。 | [pilot](evidence/r5/pilot.txt) |
| DB-12 | 数据库元数据 | PASS | PASS | 7 表 38 列、6 外键、15 CHECK、20 索引、视图及触发器一致。 | [recovery](evidence/r5/recovery.txt) [数据库](evidence/r5/database/install.txt) |
| API-01 | OpenAPI 集合与实际报文 | PASS | PASS | 19 路径、36 操作、421 示例、6 个模式反例、4 个健康响应。实名程序 36 项都有成功响应。 | [pilot](evidence/r5/pilot.txt) [api](evidence/r5/qa/named/api.txt) |
| API-02 | 正文容量计算 | PASS | PASS | 千条记录原始 318030 字节，转义 558030 字节，均小于 655360。 | [baseline](evidence/r5/baseline.txt) |
| DOC-01 | 文档与追踪 | PASS | PASS | 31 项需求、80 原编号、261 条关联和 3 页 draw.io XML 核对，当前链接另检。 | [baseline](evidence/r5/baseline.txt) [定稿](round5_verification.md) |
| DOC-02 | Mermaid 渲染 | PASS | PASS | 12 份 Mermaid 均实际渲染，节点重叠与标签溢出 0。 | [pilot](evidence/r5/pilot.txt) |
| GIT-01 | 版本控制与敏感信息 | PASS | PASS | 合并前按旧 main 检查通过。更新阶段后另核验 11 引用、双亲和同树，保护原始材料，无远程。 | [baseline](evidence/r5/baseline.txt) [定稿](round5_verification.md) |
| DB-13 | 撤销先于归还 | PASS | PASS | 反向等锁后保留 CANCELLED，胜者写入 1，归还写入 0，原册恢复 1/1。 | [pilot](evidence/r5/pilot.txt) |
| DB-14 | 正 smallint 边界 | PASS | PASS | 1 和 32767 可存，32768 拒绝，变更回滚。 | [pilot](evidence/r5/pilot.txt) [readers](evidence/r5/replay/readers.txt) |
| BUILD-03 | 全新构建目录 | PASS | PASS | 全新目录两端生成，三位 Dev 用户登录退出成功，解压源码另做离线重建。 | [build](evidence/r5/build.txt) [rebuild](evidence/r5/rebuild.txt) |
| API-03 | 正确登录 | PASS | PASS | 三账户均按角色返回，签发期限固定两小时。 | [auth](evidence/r5/replay/auth.txt) [api](evidence/r5/qa/named/api.txt) |
| API-04 | 错误密码 | PASS | PASS | 禁用、未知及错密码一致 401，脱敏检查通过。 | [auth](evidence/r5/replay/auth.txt) [api](evidence/r5/qa/named/api.txt) |
| API-05 | 禁用账户 | PASS | PASS | 观察到和未观察到的禁用再启用均使旧身份失效。 | [auth](evidence/r5/replay/auth.txt) |
| API-06 | 未提供或未知令牌 | PASS | PASS | 无效、重复、缺失和未知令牌均被拒绝。 | [auth](evidence/r5/replay/auth.txt) |
| UT-01 | 绝对到期 | PASS | PASS | auth_sessions 与固定时钟在 7199999、7200000、7200001 毫秒验证绝对到期。 | [build](evidence/r5/build.txt) [auth](evidence/r5/replay/auth.txt) |
| API-07 | 主动退出 | PASS | PASS | 三身份退出后均不能重放，旧会话 401。 | [auth](evidence/r5/replay/auth.txt) [api](evidence/r5/qa/named/api.txt) |
| IT-01 | 重启失效 | PASS | PASS | 重启后旧令牌无效，重新登录才可读持久记录。 | [auth](evidence/r5/replay/auth.txt) [api](evidence/r5/qa/named/api.txt) |
| UT-02 | 会话并发 | PASS | PASS | 并发复核和撤销测试通过，注销仅一次成功。 | [build](evidence/r5/build.txt) [auth](evidence/r5/replay/auth.txt) |
| IT-03 | 本地激活 | PARTIAL | PASS | 在新建且未激活的专库观测两个等待中的 UPDATE，退出码 0/5，三次重放 5，未授权样例 6。空输入未改动，胜者登录成功。 | [fresh](evidence/r5/fresh.txt) |
| UI-01 | 两主界面 | PASS | PASS | 两个角色进入各自工作区，管理员只读历史，读者无后台入口。 | [build](evidence/r5/build.txt) [gui](evidence/r5/qa/named/gui.txt) |
| UT-05 | 密码哈希 | PASS | PASS | auth_password 的随机盐、密码比较及长度检查通过。 | [build](evidence/r5/build.txt) |
| UT-06 | 隔离业务验证 | PASS | PASS | auth_service 与真实复核失败场景均通过，数据库不可用仍可撤销。 | [build](evidence/r5/build.txt) [auth](evidence/r5/replay/auth.txt) |
| UT-07 | 多令牌、清理和并发 | PASS | PASS | auth_sessions 多身份、并发、过期清理和旧版本隔离通过。 | [build](evidence/r5/build.txt) |
| IT-09 | 隔离与 Unicode | PASS | PASS | Dev、Integration 各 3 启用及 2 禁用，中文和前导零无损，库存与借阅未变。HTTP 写入回放另用新专库。 | [build](evidence/r5/build.txt) [auth](evidence/r5/replay/auth.txt) |
| IT-10 | 改号与会话 | PASS | PASS | 改号保留 ReaderID、历史和密码，失效三个旧会话，冲突回滚。 | [readers](evidence/r5/replay/readers.txt) [businesse2e](evidence/r5/replay/businesse2e.txt) |
| IT-11 | 登录成本及连接回收 | PASS | PASS | 6 串行与 4 并行登录产生 10 个独立会话，注销并确认 ODBC 连接释放。 | [auth](evidence/r5/replay/auth.txt) |
| IT-12 | 复核中断与离线注销 | PASS | PASS | SQL 等锁下保护请求 503，注销 200/401/401，恢复后旧会话 401，其他有效会话 200。 | [auth](evidence/r5/replay/auth.txt) [businesse2e](evidence/r5/replay/businesse2e.txt) |
| API-19 | 登录报文 | PASS | PASS | 非法 JSON、重复或额外字段、类型与媒体检查分别拒绝，后续登录正常。 | [auth](evidence/r5/replay/auth.txt) |
| API-20 | 普通正文与批次例外 | PASS | PASS | 36 操作各测两种传输的三点边界，普通 16384 字节，仅批次 655360。 | [review](evidence/r5/replay/review.txt) [auth](evidence/r5/replay/auth.txt) |
| API-21 | 过期与异常 | PASS | PASS | 固定时钟到期前有效，等值及以后拒绝，受控异常 500。 | [auth](evidence/r5/replay/auth.txt) |
| UI-05 | 输入与重试 | PASS | PASS | 空值聚焦、长中文、显隐与提交重试测试通过。 | [build](evidence/r5/build.txt) [窗口](evidence/r5/replay/gui/business.txt) |
| UI-06 | 缩放与窗口布局 | PASS | PASS | 两分辨率乘三种缩放，共 42 张 Qt 模拟截图复核。 | [audit](evidence/r5/qa/named/audit.txt) |
| UI-07 | 到期、异步竞态和关窗 | PASS | PASS | 到期、旧响应及关窗均通过。普通、延迟、离线退出分别 5、1504、1509 毫秒，后两项均有 24 次事件心跳。 | [build](evidence/r5/build.txt) [切换](evidence/r5/replay/gui/transitions.txt) |
| E2E-05 | 实际双进程 | PASS | PASS | 双进程验证身份切换、离线、坏库、恢复与跨会话迟到响应。 | [build](evidence/r5/build.txt) [切换](evidence/r5/replay/gui/transitions.txt) |
| E2E-06 | 正式版桌面 | PASS | PASS | 无驱动的正式程序分别完成三样例登录退出及真实 GUI 业务闭环。 | [build](evidence/r5/build.txt) [gui](evidence/r5/qa/named/gui.txt) |
| UI-08 | 实屏人工体验 | NOT RUN | NOT RUN | 本机物理显示 2560×1440、125%。未改系统设置，未人工切换目标六组实屏。 | [audit](evidence/r5/qa/named/audit.txt) |
| IT-02 | 删除账户与旧会话 | PASS | PASS | 故障 51613 后双表及会话保留。并发删除 200/404，无孤立账户。 | [readers](evidence/r5/replay/readers.txt) |
| API-08 | 管理员越权 | PASS | PASS | 管理员借阅写入被拒，只读查询可用。 | [loans](evidence/r5/replay/loans.txt) [api](evidence/r5/qa/named/api.txt) |
| API-09 | 读者越权 | PASS | PASS | 读者能进行四项目录读取，图书模块十二项管理操作及读者管理十项均被拒绝，访问他人借阅记录为 404。 | [books](evidence/r5/replay/books.txt) [readers](evidence/r5/replay/readers.txt) [loans](evidence/r5/replay/loans.txt) [api](evidence/r5/qa/named/api.txt) |
| IT-04 | 资料与账户同时开通 | PASS | PASS | 插入后故障 51611 使双表回滚，竞争开户 201/409，读者和账户绑定一对一。 | [readers](evidence/r5/replay/readers.txt) [api](evidence/r5/qa/named/api.txt) |
| API-10 | 冲突与角色注入 | PASS | PASS | 登录名冲突和伪造角色被拒，资料和账户一致。 | [readers](evidence/r5/replay/readers.txt) [api](evidence/r5/qa/named/api.txt) |
| API-11 | 关联限制 | PASS | PASS | 六种有关联的删除均拒绝。无关联对象可按顺序删除。 | [businesse2e](evidence/r5/replay/businesse2e.txt) [api](evidence/r5/qa/named/api.txt) |
| API-12 | 书号规范化 | PASS | PASS | 空白 ISBN 可重复保存为空，非空重复被拒，实库仍一致。 | [books](evidence/r5/replay/books.txt) [api](evidence/r5/qa/named/api.txt) |
| API-13 | 无可用副本 | PASS | PASS | 无库存与抢最后一册失败均 409，未重复占用。 | [loans](evidence/r5/replay/loans.txt) [api](evidence/r5/qa/named/api.txt) |
| API-14 | 达到或超过上限 | PASS | PASS | 满额或降低上限后拒绝再借，已借记录保留。 | [loans](evidence/r5/replay/loans.txt) [api](evidence/r5/qa/named/api.txt) |
| IT-05 | 并发通过真实服务 | PASS | PASS | 最后一册及最后名额两组各 201/409，见 SQL 锁等待与最终库存。 | [loans](evidence/r5/replay/loans.txt) [api](evidence/r5/qa/named/api.txt) |
| API-15 | 及时与超时撤销 | PASS | PASS | 600000 毫秒可撤销。等待锁期间从 599999 至 600001 毫秒后拒绝。 | [loans](evidence/r5/replay/loans.txt) |
| IT-06 | 终结竞争与中断 | PASS | PASS | 归还和撤销各赢一次，另一方 409。故障 51601、51602、51603 后重新对账。 | [loans](evidence/r5/replay/loans.txt) [api](evidence/r5/qa/named/api.txt) |
| IT-07 | 规则变更与历史 | PASS | PASS | 旧借期 23 天与新借期 32 天分开，动态联查生效。另验到期前、等值及后 1 毫秒。 | [loans](evidence/r5/replay/loans.txt) [businesse2e](evidence/r5/replay/businesse2e.txt) [api](evidence/r5/qa/named/api.txt) |
| UI-02 | 五模块共同验收 | PASS | PASS | 四种资料完整 CRUD，借阅增改逻辑删查，类别加载 107 和 108 项，改名与刷新核对通过。 | [窗口](evidence/r5/replay/gui/business.txt) [下拉](evidence/r5/replay/gui/dropdowns.txt) [gui](evidence/r5/qa/named/gui.txt) |
| UI-03 | GUI 单册与多册 | PASS | PASS | 预览分别保持 1、2 册，提交后分别变为 2、22 册，副本编号数与册数相同。 | [图形](evidence/r5/replay/gui/gui.txt) |
| UI-04 | 跨书目与千册 | PASS | PASS | 双书预览数量不变，提交后库存从 23/2 变为 623/402，共增加 1000 册。 | [窗口](evidence/r5/replay/gui/business.txt) [图形](evidence/r5/replay/gui/gui.txt) |
| API-16 | 超量与正文边界 | PASS | PASS | 1001 册拒绝。定长、分块请求边界均验证，上限 655360，超出一字节 413。 | [books](evidence/r5/replay/books.txt) [review](evidence/r5/replay/review.txt) |
| API-17 | 非法记录定位 | PASS | PASS | 第二条错误同时定位物理行，重新验证时失败不留部分数据。 | [books](evidence/r5/replay/books.txt) [businesse2e](evidence/r5/replay/businesse2e.txt) [api](evidence/r5/qa/named/api.txt) |
| UT-03 | CSV 非法格式 | PASS | PASS | books_csv 检查编码、表头、引号和缺列错误，拒绝无效记录。 | [build](evidence/r5/build.txt) |
| UT-04 | 中文和引用字段 | PASS | PASS | books_csv 覆盖 BOM、中文、引号、逗号、跨行。实库保留多行文本。 | [build](evidence/r5/build.txt) [books](evidence/r5/replay/books.txt) |
| IT-08 | 批次回滚 | PASS | PASS | 故障 51634、外键 547 后初始书目或整批均未残留。独立套件复验第二本故障。 | [books](evidence/r5/replay/books.txt) [api](evidence/r5/qa/named/api.txt) |
| API-18 | 空结果与异常 | PASS | PASS | 空列表与 404 详情区分，最大页码及异常查询已检查。 | [review](evidence/r5/replay/review.txt) |
| E2E-01 | 本人正常借阅 | PASS | PASS | 实际分配副本，库存 3→2，借期及身份限制正确。 | [businesse2e](evidence/r5/replay/businesse2e.txt) [gui](evidence/r5/qa/named/gui.txt) |
| E2E-02 | 归还与重复归还 | PASS | PASS | 归还 200，重复归还和撤销 409，库存只恢复一册。 | [loans](evidence/r5/replay/loans.txt) [gui](evidence/r5/qa/named/gui.txt) |
| E2E-03 | 报告与命名 | NOT RUN | PASS | 单人组封面、分工排名、六章、图表、标识符和命名已核对。15 项分组反例均拒绝。 | [报告](evidence/r5/report/inspection.md) [audit](evidence/r5/qa/named/audit.txt) [评分](course_scoring_review.md) |
| E2E-04 | 备份与提交包 | NOT RUN | PARTIAL | 备份恢复、程序、三类材料与实名 ZIP 均通过。缺 RAR 制作工具，课程指定归档格式未完成。 | [recovery](evidence/r5/recovery.txt) [candidate](evidence/r5/candidate.txt) [results](evidence/r5/qa/named/results.md) |
