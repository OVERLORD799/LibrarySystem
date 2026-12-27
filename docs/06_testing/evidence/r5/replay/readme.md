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
