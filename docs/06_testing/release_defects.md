# R5 缺陷与独立复验

2026-12-27，Agent-5。等级按影响判断。P0 涉及不可运行、数据受损或无法恢复，P1 影响关键流程，P2 影响体验、说明或测试稳定性，P3 为细节优化。编号与集成看板共用。交付实物及程序测试先登记 7 项，P1 两项、P2 四项和 P3 一项均已复验关闭。未发现 P0。最终包的版本和证据见[终审记录](release_review.md)。

| 编号 | 等级 | 触发位置、证据和影响 | 修正与对应回归 | 独立复核结果 |
| --- | --- | --- | --- | --- |
| DIST-01 | P1 | `16b4f8d` 的 [build_program.ps1](../../tools/distribution/build_program.ps1) 参数声明。在 Windows PowerShell 5.1 通过 `-File` 调用且省略依赖和源缓存参数时，参数求值期脚本目录为空，Join-Path 报错，中断标准打包。[原错及重测](evidence/r5/distribution/program.txt) | `8dd3469` 将两项默认路径计算移到参数声明后。用相同入口，不传两项可选路径，并验证重用已有目录会拒绝。 | 已关闭。审查员在独立目录取编译缓存与四项 Release 输入，调用 Windows PowerShell 5.1 实际重建启动器并部署 33 个文件，退出 0。初次复验本地记录在审查工作树 `build/a5_verify_dist01/review.txt`。 |
| QA-A04 | P1 | [原启动器](../../tools/distribution/launcher.cpp)只测可连接性。将配置指向可连接但零用户表的 `LibrarySystem_R5_QA_Wrong`，旧 program2 返回 0，健康请求返回 200，登录没有可用业务表。 | [OdbcHealthStore::supportsBusiness](../../src/server/infra/odbc_health_store.cpp)检查版本标记、代表列、表和视图及授权。启动器添加 `--require-schema`，独立 `--probe` 仍只测连接。修复提交 `0ec6b88`，对照空库、系统库和已恢复库。 | 已关闭。审查员用系统 PATH 和两个含中文空格的独立副本实测。旧版复现，program3 对空库和 master 均返回 6，无监听。两库的单独连接探测仍为 0。改为 `LibrarySystem_RestoreValidation_R5` 启动为 0、健康请求 200，停止后端口释放。记录在审查树 `build/预检 初版.txt`、`build/预检 修正.txt`，另见主树 `build/verification/r5/rc_deployment.txt`。该预检无法替代恢复后全字段核验。 |
| REV-01 | P2 | `7172d64` 的 [部署说明](../07_delivery/deployment_guide.md)第 1 节第 2 步对已有 SQL Server 2022 实例的表述过宽。自动脚本 [common.ps1](../../tools/release_database/common.ps1) 连接本机 SQLEXPRESS 且校验 Express 版本，[media.ps1](../../tools/release_database/media.ps1)按该实例默认服务身份授权。自定义实例用户仅记下名字无法自动恢复。 | 在部署说明和[恢复说明](../07_delivery/database_restore_guide.md)明确自动化范围与服务身份。其他实例须另行安全恢复后调整应用配置，另一个 Windows 用户需有数据库权限。 | 已关闭。两份 Markdown 修订已核对。最终 ZIP 的 2 页恢复说明与 3 页程序说明均明确本机 SQLEXPRESS 和默认服务身份。恢复说明第 1 页写明其他实例由数据库管理员处理。 |
| GUI-01 | P2 | [Search-UiTable](../../tests/release_gui_cases.ps1)重搜时旧行可能仍可见，初测在选择之后等待馆藏副本窗口超时，见主树 `build/verification/r5/gui1.txt`。影响测试稳定性，没有证据说明副本业务失效。 | 发起搜索后通过 [Get-UiObject](../../tests/release_windows.ps1)等待刷新按钮可用，再核对目标单元格和单行计数。保留原超时和业务断言。 | 已关闭。已复核代码和 `gui2.txt`。副本窗口、预览不写、实际增加两册、借还撤销、退出与重启后 GUI 和 SQL 双验通过。最终 ZIP 再通过主树 `extracted_workflow.txt` 与独立 QA `gui_final.txt` 双份 17 步测试，均有 GUI 和 SQL 重启核验。 |
| GUI-02 | P2 | [批处理入口测试](../../tests/release_batch.ps1)只按按钮类型定位原生停服成功弹窗。当前 Windows UI Automation 提供程序可能将子元素呈现为 Pane。`extracted_bats.txt` 首测提示找不到确认按钮，无法据此判定停服。 | 测试先核对弹窗归属和启动器父进程，再从可用子项确认完整成功消息与“确定”或“OK”文字。保留退出码、进程归属与端口释放检查，未改课程程序。 | 已关闭。核对修改和主树 `build/verification/r5/extracted_bats_retest.txt`。两次启动均返回 0，登录页和唯一一组进程存在。停止返回 0、确认消息匹配、端口释放。 |
| GUI-03 | P2 | [Qt 驱动](../../tests/gui_driver.cpp)在 1920×1080、125% 模拟回归时出现测试外的账号输入，初始空输入断言失败。旧版截图检查后仍处理排队事件，不能可靠排除界面已变动。错误日志 `build/verification/r5/final_auth_gui.txt` 已保留。 | `a75768e` 将处理队列移至检查之前，登录首页截图要求账号和密码为空，其他登录状态截图只允许已知样例身份。检查与抓取之间不再主动让出事件循环。[GUI 套件](../../tests/gui_cases.py)新增 capture_guard 注入负例。 | 已关闭。核对 `build/verification/r5/guard_gui_final.txt` 及对应运行目录，21 组通过。capture_guard 确认拒绝并留下 0 张 PNG。原失败组合及另五种模拟分辨率和倍率均通过。仅检查代码、脱敏结果和文件数量，未查看或传播受限故障截图。 |
| DIST-02 | P3 | [源码白名单](../../tools/release/package.py)的 is_source 曾将任意测试子目录的 CMakeLists.txt 纳入，导致单人组过渡 ZIP 额外携带 `tests/release_replay/CMakeLists.txt`。共 199 项，包含孤立测试工程配置。原记录 `build/verification/r5/named_zip.txt` 保留，未改变应用二进制。 | `e8edf55` 限定为 tests 根及 books、readers、loans 三个测试子目录。将过渡品隔离到 `build/r5/isolated_candidate_199`，从冻结源码重建。 | 已关闭。直接读取过渡制品，确认两份都是 199 项，且含多余文件。与两份最终 ZIP 对照，仅移除该项并更新清单。新包均为 198 项，无该测试子目录，目录及清单 SHA-256 核验通过。 |

## 总报告复核

交付物封存后，Agent-5 在内部验收报告初稿追加一项 P2 图题问题。加上前七项共八项，均已独立复验。未改动提交包。

| 编号 | 等级 | 触发位置、证据和影响 | 修正与对应回归 | 独立复核结果 |
| --- | --- | --- | --- | --- |
| REV-02 | P2 | [内部验收报告](round5_verification.md)第 5 节初稿将 admin_confirm.png 题为重启后。实际 [GUI 日志](evidence/r5/qa/named/gui.txt)第 23–28 行先截图再重启，图题无法证明重启后的状态。 | 图题注明首次运行，另引第 27–31 行的重启、管理员终态和 SQL 库存记录。[验收检查](../../tests/check_release.py)核对图题及事件先后。 | 已关闭。Agent-5 实际执行 independent() 通过，另在内存中分别还原错误图题、把截图事件置于重启后，两例分别被图题和顺序检查拒绝。 |

## 交付条件

负责人提供单人组信息后，修订报告的分组、任务和第一名记录已核对。正式 RAR 仍待制作。异机环境与实际物理显示组合没有完整实测条件，保留为人工复核项。独立演示卡必须离线交接。SQL Server 完整备份原生头保留登录标识与实例元数据，其限制和授权边界见[审查记录](release_review.md)。这些条件单列，不能当成已通过的程序测试。
