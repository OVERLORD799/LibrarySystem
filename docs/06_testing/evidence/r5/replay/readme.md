# R5 隔离 HTTP 回放

在 `release/database` 工作树执行，使用 `integration/release` 的只读源码与已构建的 x64 Release 服务。工作树中的原始运行目录为 `build/r5/http_8d84ce2c9d/`，各日志第一行的 Artifacts 从该目录起算。

| 套件 | 通过组数 | 请求记录 | 响应校验器数 |
| --- | ---: | ---: | ---: |
| [认证](auth.txt) | 21 | 160 | 18 |
| [图书](books.txt) | 10 | 181 | 79 |
| [读者](readers.txt) | 12 | 171 | 61 |
| [借阅](loans.txt) | 16 | 140 | 37 |
| [跨模块 A 至 H](businesse2e.txt) | 8 | 143 | 73 |
| [全路由复核](review.txt) | 5 | 432 | 206 |
| 合计 | 72 | 1,227 | 474 |

六个套件全部退出成功。组数按脚本自身的分组断言统计，与 80 个正式用例编号分别计算。请求含健康检查、预期失败、故障注入和专用时钟请求。各套件独立缓存响应校验器，跨套件有重复。[记录摘要](replay.json)含正式二进制及 14 个测试源文件的 SHA-256、各请求的状态码和计数。认证数据按方法、路径、状态码和次数排列，其他套件按操作 ID、状态码和次数排列。[八个独立场景](cases.json)计 142 次请求，跨模块脚本另有首次健康检查，36 个操作都得到成功响应。[服务进程输出](servers.txt)按套件及进程编号分组，包含 SQL 原生错误码和受控时钟记录。

## 范围与保护

- 五个新建数据库使用前缀 `LibrarySystem_Test_R2B_Regression_R5`，后缀为 Auth、Books、Readers、Loans、BusinessE2E。先确认五个库名均未使用，再逐库复核、建库。每库使用原 01、01a、02 和仅重定位集成目标与样例标记的 05 脚本。测试身份按本轮随机值调用锁定的 libsodium Argon2id，摘要通过私有管道与绑定参数写入空白测试样例。三份明文仅留在本次测试进程内存。每次 SQL 辅助调用核查当次运行标记。
- 旧库专用的本机账户激活与重放 **NOT RUN**。本组未调用其初始化流程，IT-03 的首次激活竞争由独立激活库另行验收。桌面、GUI 和开发库均未使用。
- 业务与认证正常请求直接启动原 `build/r5/rc/bin/Release/LibraryServer.exe`。认证过期、受控 500、借阅毫秒边界由原认证与借阅专用时钟测试进程执行。仅对隔离副本改动库名，反向替换恢复 14 个原件的全部字节。时钟程序单独编译并链接同一 RC 的静态库。无生产端修改。日志中的精简库名只替换本次精确新库名，保留原敏感字段检查。
- [只读核验](verify.txt)覆盖五个库的 DBCC CHECKDB、在借与库存、账户归属、借期、约束、测试触发器清理和最终行数。第二次执行创建命令在库名预检查阶段即退出，未再生成凭据或运行写测试。

## 命令

首条命令仅适用于五个名称都未使用的新实例，运行前需准备项目原有的 Python OpenAPI 测试依赖和 x64 Release 构建。已有本轮数据库时，可单独执行第二条只读核验。

```powershell
python -B -X utf8 tests/release_replay/replay.py --project ../library_system --create
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./tests/release_replay/verify.ps1 -Project ../library_system
```

## 追加原始 Qt 业务回放

2026-12-27 独占桌面时使用另一全新库 `LibrarySystem_Test_R2B_Regression_R5Gui`，未复用上述五库的密码或数据。程序直接取自主工作树 `build/r5/rc/bin/Release/LibraryServer.exe` 和 `build/r5/gui/bin/Release/LibraryClient.exe`，后者为启用 Qt Test 的真实应用。使用 Windows 平台、2560×1440 实际桌面和 125% 缩放。[两程序与测试输入、窗口摘要](gui/replay.json)记录了原始 SHA-256。五份测试文件中仅数据库定位和对应的隔离校验变更，反向替换后字节一致，`tests/business_gui.py` 和 `tests/gui_cases.py` 原件直接运行。

- [运行结果](gui/gui.txt)共通过 23 组。辅助脚本另有 23 个 API 请求用于联查和建立对照，未统计 Qt 客户端内部总请求量，也没有加进 HTTP 套件的 1,227 条。
- [原生业务窗口](gui/business.txt)完成 17 个 SQL 同步点。UI-02 的基础资料四组完整增查改删，读者借阅、归还和撤销、管理员历史与明细均已核对。REV-09 的取消后立即重新删除同一读者及 REV-01 的同显示值身份区分均已复现并通过。UI-03 两次预览不写入，提交后 1→2→22 册。UI-04 验证带引号的 CSV、出错行、600+400 条导入，两个书目最终分别 623 和 402 册，千册编号互异。
- [跨页下拉框](gui/dropdowns.txt)与 SQL 的图书类别 107 项、读者类别 108 项相符。取消后原有绑定不变。[跨身份延迟回复](gui/transitions.txt)观察到分页总数 107→106 后重试，旧管理员响应在读者登录后送达。临时类别清理完成。[最终核查](gui/verify.txt)的 DBCC CHECKDB、账户、库存和历史一致性均通过。
- 业务窗口 25 张、下拉测试 1 张、切换身份 2 张，28 份原始 PNG 保留在 `library_system_r5_database/build/r5/gui_2771fa0a22/build/verification/swarm/BusinessE2E/Release/gui_1a25ca793b/`。该目录属于内部测试产物。各文件内容已逐一与摘要核对。未切换系统显示设置，UI-08 六组物理显示的人工体验仍待验证。正式矩阵的界面编号止于 UI-08。
- 首条命令只适用于上述 GUI 库名尚未使用的新实例。第二条可单独复核本次已保留的库。

```powershell
python -B -X utf8 tests/release_replay/replay.py --project ../library_system --gui-build build/r5/gui --create
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./tests/release_replay/verify.ps1 -Project ../library_system -Gui
```
