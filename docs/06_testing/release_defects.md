# R5 缺陷与独立复验

2026-12-27，Agent-5。等级按影响判断。P0 涉及不可运行、数据受损或无法恢复，P1 影响关键流程，P2 影响体验、说明或测试稳定性，P3 为细节优化。编号与集成看板共用。以下为预审状态，最终包仍需复验。

| 编号 | 等级 | 触发位置、证据和影响 | 修正与对应回归 | 独立复核结果 |
| --- | --- | --- | --- | --- |
| DIST-01 | P1 | `16b4f8d` 的 [build_program.ps1](../../tools/distribution/build_program.ps1) 参数声明。在 Windows PowerShell 5.1 通过 `-File` 调用且省略依赖和源缓存参数时，参数求值期脚本目录为空，Join-Path 报错，中断标准打包。[原错及重测](evidence/r5/distribution/program.txt) | `8dd3469` 将两项默认路径计算移到参数声明后。用相同入口，不传两项可选路径，并验证重用已有目录会拒绝。 | 已关闭。审查员在独立目录取编译缓存与四项 Release 输入，调用 Windows PowerShell 5.1 实际重建启动器并部署 33 个文件，退出 0。初次复验本地记录在审查工作树 `build/a5_verify_dist01/review.txt`。 |
| QA-A04 | P1 | [原启动器](../../tools/distribution/launcher.cpp)只测可连接性。将配置指向可连接但零用户表的 `LibrarySystem_R5_QA_Wrong`，旧 program2 返回 0，健康请求返回 200，登录没有可用业务表。 | [OdbcHealthStore::supportsBusiness](../../src/server/infra/odbc_health_store.cpp)检查版本标记、代表列、表和视图及授权。启动器添加 `--require-schema`，独立 `--probe` 仍只测连接。对照空库、系统库和已恢复库。 | 已关闭。审查员用系统 PATH 和两个含中文空格的独立副本实测。旧版复现，program3 对空库和 master 均返回 6，无监听。两库的单独连接探测仍为 0。改为 `LibrarySystem_RestoreValidation_R5` 启动为 0、健康请求 200，停止后端口释放。记录在审查树 `build/预检 初版.txt`、`build/预检 修正.txt`，另见主树 `build/verification/r5/rc_deployment.txt`。该预检无法替代恢复后全字段核验。 |
| REV-01 | P2 | `7172d64` 的 [部署说明](../07_delivery/deployment_guide.md)第 1 节第 2 步对已有 SQL Server 2022 实例的表述过宽。自动脚本 [common.ps1](../../tools/release_database/common.ps1) 连接本机 SQLEXPRESS 且校验 Express 版本，[media.ps1](../../tools/release_database/media.ps1)按该实例默认服务身份授权。自定义实例用户仅记下名字无法自动恢复。 | 在部署说明和[恢复说明](../07_delivery/database_restore_guide.md)明确自动化范围与服务身份。其他实例须另行安全恢复后调整应用配置，另一个 Windows 用户需有数据库权限。 | 两处 Markdown 已与脚本吻合。等待两份最终 PDF 的同项核对。 |
| GUI-01 | P2 | [Search-UiTable](../../tests/release_gui_cases.ps1)重搜时旧行可能仍可见，初测在选择之后等待馆藏副本窗口超时，见主树 `build/verification/r5/gui1.txt`。影响测试稳定性，没有证据说明副本业务失效。 | 发起搜索后通过 [Get-UiObject](../../tests/release_windows.ps1)等待刷新按钮可用，再核对目标单元格和单行计数。保留原超时和业务断言。 | 已复核代码和 `gui2.txt`。副本窗口、预览不写、实际增加两册、借还撤销、退出与重启后 GUI 和 SQL 双验通过。等待最终包复测。 |

## 交付条件

成员信息和贡献排名须由负责人确认。异机环境与实际物理显示组合没有完整实测条件，保留为人工复核项。独立演示卡必须离线交接。SQL Server 完整备份原生头保留登录标识与实例元数据，其限制和授权边界见[审查记录](release_review.md)。这些条件单列，不能当成已通过的程序测试。
