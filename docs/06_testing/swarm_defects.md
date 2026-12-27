# R2-C 至 R4 独立审查与缺陷追踪

Agent-5 独立审查，未参与业务实现。首轮基于 `da78bd0..c6a425b` 的服务器与测试差异，增审至 `96d7570` 的三套 Qt 页面和主树验收驱动。行号指问题发现时的提交。修复、集成与数据库和桌面测试由对应工程师执行，审查人复读代码与原始记录。静态可达路径与实际运行观察分别标注。

**AC-50 PASS**。应用复审覆盖 `96d7570..a1426e3`，测试增补复审至 `a37ad8f`。共确认 9 项 P2 与 3 项 P3，12 项均已逐项核对修正与回归，未发现未解决的 P0 或 P1。下文保留初次发现时的记录，当前结论见逐项复验表。此结论限于独立审查，其他验收项按各自证据判定。

## 独立发现

首轮独立发现 5 项 P2、2 项 P3，另与集成负责人分别观察到 1 项 P2（REV-08）。下表记录初次发现时的状态。

| 缺陷、等级 | 文件、函数和初始位置 | 触发条件、已查证的行为与影响 | 建议修正与对应回归 | 首轮状态 |
|---|---|---|---|---|
| REV-01 · P2 | `df64226 src/client/loans/pages.cpp`，`resolveChoice`、`fillChoices`、`reload`，39–55、82–93、240–283 | 管理员按读者过滤时，姓名“秦 · 01”配编号“02”与姓名“秦”配编号“01 · 02”产生同一显示文字。明确选第二项后按文本重新查找会改选第一项，发出错误的 readerId。静态推导，不涉及读者越权。 | 显示项消歧，优先保留用户已选中的 ID，含糊输入不提交。Qt 选择后者并刷新，核对选中 ID 和列表记录归属。 | 已交办，待复验 |
| REV-02 · P2 | `83c8881 src/client/books/pages.cpp` 副本弹窗第 221 行，`batch_dialog.cpp` 构造第 62 行，`tests/gui_driver.cpp` 的 `fit`、`nav` | 副本窗口要求 760×550，CSV 窗口要求 670×490。1366×768、150% 的逻辑屏幕高为 512，沿用现有 `fit` 预留 80 后高为 432。两种初始高度都超过该测试空间。原导航只在首个业务入口测 `fit`，未覆盖弹窗。静态尺寸比较，实际按钮可达性需实测。 | 按可用区域约束尺寸，必要时压缩间距或滚动。回归 892×432 逻辑空间下的多按钮页面、副本、CSV、新增书目和读者表单，检查底部操作可达及异常反馈。 | 已交办，待复验 |
| REV-03 · P2 | `8ad6ef5 src/client/business_api.cpp`，`BusinessApi::loadPage`，85–103 | 首次读到 102 条中的前 100 条后，另一管理员删除第一条。下一页 total 为 101，返回 1 条，原检查仍通过，拼接结果保留失效项并漏掉原第 101 项。影响动态类别或借阅筛选。静态构造。 | 校验首页总数与后续页一致，拒绝重复主键，提示刷新或有界重试。两页之间改变总数，验证失败后可恢复并取得全部选项。总数恒定也不代表数据库快照。 | 已交办，待复验 |
| REV-04 · P2 | `6cf5edd tests/books/http_cases.py`，`verify_rollback`，240–274 | 初始副本断言仅要求通用 500 与两表没有目标行。若在首个写操作之前发生其他内部错误，仍可能宣告触发器引发回滚。首轮服务日志共 6 次原生编号 547，关联删除亦会产生，不能据此定位本次请求。未认定业务回滚失败。 | 在对应请求前后核对指定错误增量，或用专用错误编号，并保留原响应、行数、批次首行回滚与触发器清理断言。重跑 IT-08。 | 已交办，待复验 |
| REV-05 · P2 | `83c8881 src/client/books/pages.cpp`，`BookList::editRecord`，34–40，`forms.cpp`，`BookForm::submit`，54–73 及 134–147、192–242 | 详情接口若返回非空 200 JSON，但主键缺失或错配，编辑书目或类别会走新增或另一记录的修改路径。新增和修改成功仅据状态码判断。静态异常路径，正常服务器样本中未见错配。 | 比较选择项、返回主键与预期状态。用缺主键、错主键的异常响应回归，不发出错误写入、不提示保存成功，必要时退回列表核对。 | 已交办，待复验 |
| REV-06 · P3 | `a42c234 tests/loans/loan_fixture.py`，`fixture`，112–116 | 恢复样例读者采用条件更新，若命中 0 行也会记录已恢复。这一轮没有在恢复后复读。下一轮启动才会验证前置数据。 | 复用前置查询复核两名样例的姓名、类别、资格、在借数，再记录通过。 | 已反馈 |
| REV-07 · P3 | `8ad6ef5 tests/business_support.py`，`BusinessRun.finish`，191–200 | 敏感日志扫描前已写出整组通过。若扫描失败，进程会报错，但只读结果文件可能误判。未见实际泄漏。 | 扫描通过后再写最终通过摘要。用无真实凭据的测试字串验证检测失败时结果文件没有整组通过标记。 | 已反馈 |

## 共同观察到的显示问题

| 缺陷、等级 | 文件、函数和初始位置 | 触发条件、已查证的行为与影响 | 建议修正与对应回归 | 首轮状态 |
|---|---|---|---|---|
| REV-08 · P2 | `df64226 src/client/loans/pages.cpp` 的 `setUpCatalog` 第 140 行及 `src/client/list_page.cpp` 的 `columns` | 首轮 `auth/Release/gui/3e8bbd9fb3/1366_1.50/reader_catalog.png` 中四本书的标题全部只显示前两个字和省略号。其他五列固定占 622 个逻辑像素，唯一伸缩的书名列被压至最小宽度。 | 保证主要信息列最小可读宽度，允许横向滚动或调整次要栏位。复核相同缩放条件下书名及库存显示。 | 集成负责人已开始调整，待复验 |

## 已有修正与公共契约核查

### 集成负责人执行测试时暴露的问题

| 缺陷、等级 | 文件、函数和位置 | 触发、实测影响 | 修正与回归 |
|---|---|---|---|
| REV-09 · P2 | `src/client/readers/pages.cpp`，`ReaderPage::openEditor`，157–164 | 取消读者删除后立刻重开，已隐藏的编辑器尚待延迟销毁，原有 QPointer 仍非空，第二次操作被忽略。`BusinessE2E/Release/gui_0d02ab561e/business/ui.txt` 第 40 行确认找不到删除确认框。 | 仅忙碌或已有可见弹窗时阻止重入。取消后立刻对同一读者再次发起删除，核对真实账户与资料。 |
| REV-10 · P2 | `51d4ad5 tests/gui_driver.cpp`，`Driver::formChecks`，259–268 | 在移动指针后固定等 30、60 ms 再采样，窗口事件时序变化可能使状态被覆盖。`auth/Release/all/ed1ab39df2/shutdown_normal/ui.txt` 第 8 行报告 Qt 移动事件未送达，认证全套在登录页中断，尚未进入关窗检查。具体系统事件顺序未录制。 | 先确认事件目标未被遮挡，再在 500 ms 内等待实际状态。保留移出、移入、像素差和按压断言，重新执行三类关窗和全套认证。 |
| REV-11 · P2 | `src/client/readers/pages.cpp`，`ReaderPage` 构造的筛选栏。`tests/readers/qt_driver.cpp`，`testPages`，180–193 | 读者页在 563×336 逻辑空间触发 compact filter row 失败，见 `r4_offscreen.txt` 和 `Readers/Release/gui_eadc6444fa/`。原断言合并了页面宽度、筛选宽度、按钮可见性，当次未记录具体几何值。 | 筛选间距改为 6，两个下拉框最小宽度为 106。保持原三条件，增加实际几何记录，复测紧凑筛选和读者 CRUD。 |

### 独立增量审查发现

| 缺陷、等级 | 文件、函数和位置 | 触发条件、影响 | 建议与回归 |
|---|---|---|---|
| REV-12 · P3 | `tests/check_design.py`，`check_business_rows`，原文件对象 `6c1cf5a` 的 210–217、233 行 | 原检查汇总前五个账户的启用与禁用数量，结果文字却涵盖样例角色和状态。若两名读者的启用状态与凭据同时互换，合计仍为 3、2，无法据此判断具体样例身份。静态确认检查缺口，未观察到实际账户异常。 | 对照样例脚本按账户编号逐项校验角色、读者绑定、是否启用和凭据是否存在。重跑四个业务库的只读校验，保留原有外键和库存检查。 |

### 负责人指定的基础设施修正

以下来自负责人指定的 FIX 项与开发提交，独立审查只核查改动和证据，不重复列为独立发现。

| 范围 | 代码与判断依据 | 证据边界 |
|---|---|---|
| FIX-01、FR-001、P1-03 | `src/server/auth/auth_service.cpp` 的退出路径直接调用 `SessionRegistry::revokeActive`，在互斥区核对有效期并移除。受保护请求仍经会话、账户版本、角色、读者归属与会话复核。 | `tests/http_cases.py` 的 IT-12 真实锁等待产生受保护请求 503，三个并发注销为 200、401、401，恢复后旧会话无效。此项用账户表锁模拟不可读，另有缺失库测试。 |
| FIX-02、FIX-04、P2-03 | `src/server/infra/odbc.cpp` 保留 SQLSTATE、原生编号与操作类型。唯一冲突和引用冲突由调用语境决定业务码。锁超时、死锁、连接异常分型后共用现行 503。事务 RAII、写语句结果耗尽、提交未知单独映射。 | `tests/infra_test.cpp` 有合成诊断及提交未知 HTTP 映射断言。原始进程日志可见唯一冲突、约束冲突和注入编号。没有将合成断言算作真实断开 COMMIT。 |
| FIX-03、FR-007、FR-008 | `ClientController::close` 先清本机会话，异步尽力通知，事件循环以 1500 ms 定时器封顶。旧 generation 的响应丢弃，`BusinessApi::send` 用 QPointer 约束页面回调。 | Qt 关窗驱动观察正常、延迟、离线并核验服务端会话。定时器调度有少量偏差。强行终止仍依靠固定到期。 |
| FIX-04、FIX-05、AC-31 至 AC-33 | 根与模块 CMake、`src/server/main.cpp`、Handler、抽象 Store、构造注入、`openapi.yaml` 及各测试目标逐层核查。生成的 `LibraryServer.vcxproj` 与 `server_http.vcxproj` 均优先包含本构建目录的 HTTP 头文件。客户端只经 Qt Network 访问本机服务。 | 服务器绑定 127.0.0.1。普通请求上限 16384 字节，仅批次 POST 为 655360 字节。契约检查严格区分静态样例和真实运行结果。 |

## 业务与数据复核

- **图书，FR-002、FR-003、P1-05、P1-06、P1-08**。核对 `src/server/books/` 的输入校验、类别和 ISBN 唯一性、空白转空值、库存聚合与按外键限制删除。新书与初始副本共用连接。批次重验行号和总量，按书目排序锁定，提交单一事务。Qt CSV 解析覆盖 BOM、引号与物理行号，预览后只提交已预览内容。历史副本由外键保护，普通编辑只改变位置。
- **读者，FR-004、FR-005、P1-01、P1-02、P2-01、P2-02、P2-04**。核对 `reader_service.cpp`、`sql_reader_store.cpp`、`auth/sql_auth_store.cpp` 和 `password_hasher.cpp`。正 smallint 限制、开户前正式哈希处理、取得真实 ReaderID 后绑定账号、改号同时写两表、保留密码、提交后按旧版本失效、删除时检查全部历史。停借与停登语义分离。
- **借阅，FR-006、P1-04、P1-07、P1-09、P2-05**。核对 `loan_service.cpp`、`sql_loan_store.cpp`。先锁读者，再在同一连接验写者版本、读规则与在借数，条件占用单册，保存类别及借期快照。本人借阅行取得排他锁后再取 UTC 判定时限，状态与释放副本同事务。管理员只读，本人查询包含归属约束。动态联查书名与读者名，终态不计当前逾期。
- **隔离与保护，P1-10、P2-06、AC-48、AC-49**。比对 `database/scripts/`、`tests/database.ps1`、激活白名单与样例标记。沿用 round2b，业务分库用独立标记，未见对历史结构脚本执行迁移或清空的步骤。审查人未写数据库，静态检查保护措施不能独立证明历史库内容逐行未变。主树 `96d7570` 上独立执行 `python -B tests/check_git.py --business` 通过，保留原 179 个路径，47 个受保护对象无变化，检查 298 个历史文件对象，无远程。复核时须另查最终差异和图片。

## 原始证据核对

下表相对本机忽略目录 `build/verification/swarm/`。按实际阶段分别统计，不累加为不同测试用例数。

| 路径 | 独立读到的结果 |
|---|---|
| `merge_{books,readers,loans}_ctest.txt`，对应 `_contract.txt` | 7/7、8/8、12/12。静态契约均为 19 条路径、36 个操作、37 个模型，最后阶段 421 个参数或正文示例。 |
| `merge_{books,readers,loans}_auth.txt`，`auth/Release/http/d4caa18526/results.txt` | 各阶段认证 22 组、152 次请求。后者含 IT-12，记录锁超时及注销竞争。 |
| `auth/Release/shutdown/ce2e0ffc08/results.txt` | 9 组、15 次请求。正常、延迟、离线分别观察到 5、1502、1507 ms，后两者均有 24 个事件循环节拍。 |
| `Books/Release/http_770470b337/` | 10 组、181 请求、79 个操作与状态的响应校验组合。读者 4 个只读、12 个管理拒绝。回滚证据强度见 REV-04。 |
| `Readers/Release/http_a6f6df7b94/` | 12 组、171 请求、61 个响应校验组合。RDR-11 两个 HTTP 删除请求被观察到 SQL 锁等待，结果 200 和 404。服务端日志含两个指定故障编号。 |
| `Loans/Release/http_237f65a7ac/` | 15 组、138 请求、37 个响应校验组合。四组竞争均记录同一闸门下两条 SQL 工作会话的锁等待。另有等待期间账户版本变更后拒绝写入及三个故障编号。 |
| 上述三组 `operations.json` 与 `docs/04_interfaces/openapi.yaml` | 独立取状态 200、201 的 operationId 集合，各阶段分别 19、13、9 个，去重后 36 项，与 OpenAPI 相符。分阶段请求和认证操作存在重叠，最终单一集成版本仍需独立复验。 |
| `db_second.txt` | 结构脚本回放保护、30 个非法写入、599000/600000/600001 ms、规则范围、双表清理、600+400 批次及第二条失败回滚。四组 SQL 竞争记录锁等待。单列 SQL 验证，未充作 HTTP 或 Qt 功能验收。 |

## 增审证据

- `ui_{loans,books,readers}_ctest.txt` 依次 12/12、13/13、13/13。各次业务 HTTP 与认证回归汇总均通过，契约示例 421 项。
- `matrix_first.txt` 与 `BusinessE2E/Release/review_02dd3eafc0/operations.json` 共 396 个请求。核对 `tests/review_cases.py` 和逐请求状态，计 72 个 413、36 个 415，均涵盖 36 项。另有 33 个匿名请求返回 401、29 个错误角色请求返回 403。该组重点在输入与鉴权边界。
- 独立分支 `14c0121` 的 `tests/e2e/` 与测试工作区同名证据根下 `BusinessE2E/Release/`。首轮 `http_16e5d128d5` 的 H 失败，复跑 `http_ae76b05bda` 的 A 至 H 共 143 次请求、73 个响应校验组合通过。独立比较 200、201 操作集合与 OpenAPI 完全一致，覆盖 36 项。C 记录两个 SQL 等待会话及 201、409，H 记录锁等待、并发退出和恢复。可控时钟到期在 `session_clock.py`，须另查执行入口与结果。
- `first_windows.txt` 及 `auth/Release/gui/3e8bbd9fb3/`。抽查 1366×768、150% 下登录、管理员及读者首页、图书类别及读者目录五张原图。身份导航、中文和分页可见，发现 REV-08。
- `BusinessE2E/Release/gui_2a55f31a32/` 的 `business/` 有 22 张 Qt 原图。抽查书目列表、编辑、读者列表、新增、重名错误、CSV 预览、归还、撤销、管理员只读借阅九张。编辑截图仍显示类别加载，已建议等类别就绪再取证。SQL 独立读数显示预览前后 3/3 册可借，导入后 5/5，另一本为 2 册。借还、借撤两次均为 5→4→5 册可借。下拉总数与 SQL 的 109 个图书类别、112 个读者类别一致。此处请求数仅计 Python 驱动直发，Qt 客户端另行发起网络操作。

## 逐项复验

以下路径仍相对 `build/verification/swarm/`。`gui_f3638e953e` 位于 `BusinessE2E/Release/`，`58d96f653c` 位于 `auth/Release/gui/`。复验期间只读取主树文件、Git 差异、真实窗口原图和执行日志，未启动服务、操作桌面或写数据库。

| 缺陷 | 修正位置与证据 | 复验结果 |
|---|---|---|
| REV-01 | `8b2aa0f` 按完整标签计数并对重名项添加可区分后缀，保留明确选择的 ID。`tests/business_gui_driver.cpp` 中选择第二项、查询、刷新、手输二义文字。`gui_f3638e953e/business/ui.txt` 第 59 行和 `results.txt` 第 19 行确认只有第二位读者拥有目标记录。 | PASS |
| REV-02 | `5a4cc2e` 和 `51d4ad5` 约束弹窗尺寸，保留滚动及底部操作区。复读 `Driver::fit`、`compactDialogs`，核对 `58d96f653c/1366_1.50/ui.txt` 与六张 compact 原图。Qt 在实际 1.5 倍缩放下模拟 892×432 客户区。副本 760×432、数量 560×340、CSV 670×432、书目 540×432、规则 458×294、读者 458×354、借阅 518×432。表单报错后仍能操作。 | PASS |
| REV-03 | `51d4ad5` 的 `BusinessApi::loadPage` 检查总数、页大小及递增主键。`c6ac825 tests/integration/qt_relay.py` 转发真实服务响应，首次取页间删除自有空类别。`gui_f3638e953e/results.txt` 第 25–27 行记录 114→113、重试 113→113 和恢复原总数 11。另核对 `dropdowns/ui.txt`，五个选项框分别为 114、114、118、118、114 项。 | PASS |
| REV-04 | `e737799 tests/books/http_cases.py` 要求首批两册确已插入才触发 51634，另一分支要求首条两册在场才引发约束冲突。`review_books_Books.txt`、`r4_Books.txt` 的 IT-08 在各自请求前后检查 51634 从 0 到 1、547 从 4 到 5，保留错误码、数据库回滚和清除临时触发器断言。 | PASS |
| REV-05 | `ccfd66d` 的 `Target::acceptsDetail`、`acceptsWrite`、`validCopyBatch` 由真实编辑与保存路径调用。核查 `tests/books/replies_test.cpp` 的缺键、错键、错父书目、错误状态及批次异常，`books_replies` 在 Debug、Release 和新目录 CTest 通过。另阅 `gui_f3638e953e/business/edit_book.png`，类别真实加载。异常响应使用校验函数单测，未把它计成网络故障注入。 | PASS |
| REV-06 | `8b2aa0f tests/loans/loan_fixture.py` 恢复后要求更新两行、重新读取姓名、类别、资格和在借数。`review_loans_Loans.txt`、`r4_Loans.txt` 均记录两名样例恢复，在借数 5、0，库存检查通过。 | PASS |
| REV-07 | `51d4ad5` 中 `tests/business_support.py` 的文件对象仍为 `dfad51c0f6`，先扫描再输出整组通过。首轮只读提取该版本的实际 `BusinessRun.finish` 方法，使用内存目录和合成标记，干净日志产生一个通过摘要，含标记时断言失败且产生零个通过摘要。未写真实凭据。 | PASS |
| REV-08 | `8b2aa0f` 把可借栏移到书名后，`51d4ad5 ListPage::sizeColumns` 为弹性列保留至少 164 个逻辑像素。对照 `3e8bbd9fb3` 和 `58d96f653c` 的 `1366_1.50/reader_catalog.png`，四个标题与可借／馆藏数字均可完整读取，靠右列可横向滚动。 | PASS |
| REV-09 | `51d4ad5` 修正可见性判断。`gui_f3638e953e/business/ui.txt` 第 40–42 行显示取消后立即重开成功、确认删除和四种 CRUD 完成。`results.txt` 第 12–14 行含创建、修改、删除的独立 SQL 与登录核对。 | PASS |
| REV-10 | 核对 `tests/gui_driver.cpp` 修正与 `auth/Release/shutdown/028c8b7e55/` 三份 `ui.txt`。三者均先通过悬停和按压，再完成正常、延迟、离线关窗，分别实测 5、1500、1512 ms，后两项有 23、24 个事件循环节拍。 | PASS |
| REV-11 | 核对 `Readers/Release/gui_311de2f032/geometry.txt`、`reader_compact.png`、`results.txt`。页面 563、最小 534，类别和资格框 126、115，查询和重置按钮 74、54，搜索与分页可用。原尺寸、可见性断言及 RUI-01、RUI-02 均通过。 | PASS |
| REV-12 | `tests/check_design.py` 修订文件对象 `91c4f1da6b` 第 210–218 行，按 AccountID 排序并严格比对五行。编号 1 为已启用的管理员且无读者绑定，2–5 分别绑定读者 1–4，只有 2、3 启用。四份 `identity_design_*.txt` 均记录校验通过。未变更数据构造反例。 | PASS |

## 集成复审与证据边界

- **构建和路由**。增量对比中服务端变动只涉及 `src/server/CMakeLists.txt` 和 `main.cpp` 的模块必选与注册，业务 SQL、公共认证、ODBC、结构脚本及公开接口未变化。客户端三模块也改为必选。核对 `r4_stage_debug_build.log`、`r4_stage_release_build.log` 两个应用目标，`r4_debug_ctest.txt`、`r4_release_ctest.txt` 均 14/14。`repro_before.txt` 记载目录原不存在，`repro_configure.log`、`repro_build.log`、`repro_ctest.txt` 显示新目录 Release 两进程构建与 14/14 通过。
- **认证和事务**。复读会话的前后查找、`verifyWriter` 的角色、账号版本、启用与读者绑定，改号提交后按旧版本失效。核对借阅锁定读者、再核验身份与类别、条件占册及终态锁后取时，提交未知不宣告完成。`r4_Readers.txt` 的双表插入、删除注入均回滚，三份旧会话失效。`r4_Loans.txt` 观察四组竞争的两个 SQL 工作会话等待，包含终态双向竞争、等待时版本变化拒绝写入、跨过 600000 ms 后拒绝撤销及随后允许归还。另查 `r4_db.txt` 的独立 SQL 竞争、外键、规则与回滚。
- **契约与端到端**。`r4_openapi.txt` 记录 19 路径、36 操作、37 模型、421 个静态示例。`tests/review_cases.py` 先验证样例读者有剩余借阅额度，再对照合法业务请求和只额外增加身份参数的请求。独立统计 `BusinessE2E/Release/review_55e09f1ef8`、`review_069d394099` 的 `operations.json`，每轮 432 请求，含 72 个 413 和 36 个 415，各覆盖 36 项，另有 33 个 401 和 29 个 403。核对 `http_b0d56b91cc` 的 143 次请求，成功操作集合与 OpenAPI 双向差集为空。A 至 H 均通过。`r4_debug_auth.txt` 单独核验绝对到期 7199999、7200000、7200001 ms。
- **界面与异步隔离**。`gui_f3638e953e` 的 25 张业务图由 Windows Qt 驱动生成，复读关键原图及 SQL 同步断言。核对初始、数量录入、普通 CSV、600+400 批次的预览与提交，借还与借撤两轮可借数均为 623→622→623。真实管理员响应被暂缓，登录读者后才放行，旧页释放，读者窗口与列表仍保持。控件禁用、会话代际和 QPointer 检查在场。
- **末轮修正与重跑**。审查时 `src/client/readers/pages.cpp`、`tests/gui_driver.cpp`、`tests/readers/qt_driver.cpp` 的 Git 文件对象分别为 `668a1cd3c9`、`c96fb16cdb`、`f9c45353f2`。`r4_all_fixed.txt` 与 `auth/Release/all/de4f122cf1/results.txt` 均记录 37 组、167 请求通过，含三种关窗、六个分辨率与缩放组合、到期、旧响应、关闭与网络超时。日志确认库存和借阅无变化。`repro_fixed_before.txt`、`repro_fixed_configure.log`、`repro_fixed_build.log`、`repro_fixed_ctest.txt` 再次确认新目录 Release 两应用及 14/14 通过。`repro_fixed_dev.txt` 记录 4 组、13 请求通过。
- **提交比对**。用 `git ls-tree` 复核末轮 3 个文件对象，均与 `51da5d5` 一致。`git diff --check da78bd0..51da5d5` 无异常。`final_debug_build.txt` 中可见服务端与客户端，`final_debug_ctest.txt` 为 14/14。
- **保留边界**。分页的总数和递增主键检查可识别本次触发的删行漂移，无法提供跨 HTTP 请求的一致性快照。未物理断开正在提交的连接，提交未知由代码路径与错误映射用例核对。已观察的是 Qt 缩放与指定客户区，未操作物理显示器设置。这些边界不另计为已执行场景。

## 6e5839f 增量复审

`git diff 51da5d5..6e5839f` 涉及三个 Qt 页面源文件和两个 Qt 驱动文件，54 行新增、7 行删除，`git diff --check` 无异常。服务端、数据库结构、事务和权限入口未变化。另查 `tests/check_design.py` 的工作区差异和 REV-12 修正。

- **类别与翻页**。复读 `src/client/books/forms.cpp`、`books/pages.cpp`、`loans/pages.cpp` 以及 `tests/business_gui_driver.cpp` 的 `checkCategory`、`catalog`、`loans`。两个筛选框可扩到 236 个逻辑像素，选择项保留原 ID 和完整提示。驱动核对显示文字、控件及选项提示、绘制区域宽度。实际样例为 13 个字符的中文、分隔符和编号组合，未对 60 字符极限文本做整行可见性断言。`BusinessE2E/Release/gui_f6d29f6b71/business/ui.txt` 第 19 行确认 22 册按 20＋2 分页，回到首页核对首册，改为每页 50 后显示 22 册，已借出筛选为 0，恢复全部为 22。
- **真实窗口**。`wide_BusinessE2E.txt` 记录 23 组和驱动直发的 23 次请求。对照原始 `results.txt`、`business/ui.txt`、`dropdowns/ui.txt` 和 `transitions/ui.txt`，五个下拉项数为 117、117、122、122、117，分页期间总数 117→116 后提示变化并重试。枚举到 25 张业务原图，独立抽查 `empty_books.png`、`edit_book.png`、`catalog.png`、`copies.png`、`csv_preview.png`。长 CSV 路径显示尾部，文件名和三条预览内容可见。目录中的样例类别文字完整，勾选仅看可借后实际借、还、撤均通过。
- **认证与构建**。`wide_auth.txt` 和 `auth/Release/all/f7922de876/results.txt` 均为 37 组、167 请求，三种关窗和六个缩放组合通过。另查 `flow/ui.txt` 的新增导航截图，抽查 `admin_page_2.png`、`reader_page_4.png` 及 `1366_1.50/reader_catalog.png`。两套新目录的 `*_before.txt`、配置与构建日志齐全。`repro_final_ctest.txt` 为全量 Release 14/14，`client_final_ctest.txt` 为独立客户端 2/2。
- **测试库检查**。核对 `database_reader`、`check_database`、`check_business_rows`、`compare_databases`。使用本机集成身份，业务数据校验限定 R4 和四个明确库名及对应标记，SQL 仅设置本会话计数输出并查询。逐项比对初始主键范围、账号与读者绑定、原始借阅状态、到期计算、撤销时限、在借副本及库存视图。四份 `identity_design_{Books,Readers,Loans,BusinessE2E}.txt` 均记录与 Dev 的结构一致，库存总数／可借数依次为 7024／7019、10／5、28／23、9182／9177，分别与各库 5 笔在借记录一致。初始主键范围完整不等于原始数据逐字段未变。

## a1426e3 签结

核对 `6e5839f..a1426e3` 的三个文件，`git diff --check` 无异常。`tests/check_design.py` 与 REV-12 复验的文件对象 `91c4f1da6b` 一致。`BatchDialog` 为超出输入框宽度的 CSV 路径提供完整、经 HTML 转义的提示，清空后移除提示，仍会使旧预览失效。此项为体验改进。`auth/Release/all/abf9e37ca4/1366_1.50/ui.txt` 第 25、46 行确认包含中文及 `&` 的长路径提示值、清空和布局断言通过，测试读取 Qt 属性。同轮 `results.txt` 记录 37 组、167 次请求通过。

`signed_debug_ctest.txt`、`signed_release_ctest.txt` 及全新 Release 目录的 `signed_clean_ctest.txt` 各 14/14，独立客户端 `signed_only_ctest.txt` 为 2/2。此次增量未发现新的未解决缺陷。

## a37ad8f 补充测试复审

`a1426e3..a37ad8f` 只改动 `tests/business_gui_driver.cpp` 和 `tests/business_gui.py`。此前 117／122 的结果涉及五个下拉框。新增两个编辑框后，核对 `BusinessE2E/Release/gui_27c2c2e3c8/` 的四份原始结果与[归档记录](evidence/swarm/editors.txt)一致。

- `dropdowns/ui.txt` 第 9–18 行记录书目编辑、筛选、新增及借阅选书各 118 项，读者编辑、筛选、新增各 123 项。计数仅含正主键选项。两个编辑框都先读原类别，改选临时类别并确认主键变化，按 Esc 取消后重开同一条记录，类别均回到原值。
- 在整段下拉框测试前后各读取一次全库书目与读者的主键、类别主键，按对象类型与主键排序后逐行比对。`results.txt` 第 23 行确认绑定不变。`signed_design_BusinessE2E.txt` 记录临时类别清理后为 15 个图书类别、20 个读者类别，31 条书目、26 名读者，10207 册中 10202 册可借，与 5 笔在借相符。
- 复读 `tests/check_design.py` 工作区文件对象 `cc7ea608aa`，R4 要求 12 列非空、证据链接和双向追踪，历史版本仍按 9 列校验。独立统计 80 个不同用例、261 对需求关联，120 处证据链接的目标均存在。75 项 PASS、1 项 PARTIAL、4 项 NOT RUN，与上述设计检查结果一致。补充测试未引入新的未解决缺陷。
