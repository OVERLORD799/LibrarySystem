# 身份认证与会话

R2-B 建立、R4 沿用的认证机制对应 FR-001、FR-007、FR-008、BR-001、BR-004 和 BR-006。[OpenAPI](openapi.yaml)规定报文，[错误表](error_codes.md)列出状态映射，[登录时序](../05_workflows/auth_sequence.mmd)展示方法调用。三条路由之外没有注册、密码重置或激活接口。

## 1. 第一次启用

- 基础脚本先创建禁用、无摘要的预置管理员。开发及业务测试使用本机 Dev、Integration、Books、Readers、Loans、BusinessE2E 六个环境，另有一次性并发激活演练库 `LibrarySystem_Test_R5_Activation`（`activation-r5`），必须与 [05 增量](../../database/scripts/05_auth_environment.sql)中的版本和各自样例标记同时匹配。预置管理员固定 AccountID 1、ADMIN、ReaderID 为空。样例读者仅限固定的登录名、绑定和资料编号。实际业务开户由管理员在[读者服务](../../src/server/readers/reader_service.cpp)发起，密码摘要和绑定与资料一起提交。
- [服务端入口](../../src/server/main.cpp)的 `--initialize-admin` 与 `--initialize-reader` 均不开放网络。控制台暂时关闭回显，也可通过父进程的私有标准输入管道传入原样 UTF-8，管道关闭为结束，不加换行。空输入拒绝。[开发助手](../../tools/dev_accounts.ps1)和[集成入口](../../tests/run_integration.ps1)使用独立的当前用户 DPAPI 文件。新建时先检查未激活状态，再排他创建。凭据不写命令行、配置、SQL、截图或日志。
- [AuthService.initializePreset / initializeSample](../../src/server/auth/auth_service.cpp) 校验资格、启用状态及摘要空值，事务外计算密码哈希。[SqlAuthStore](../../src/server/auth/sql_auth_store.cpp) 在 READ COMMITTED 单连接事务内绑定摘要和 ID，再次限定环境、身份、未启用和无摘要。采用 UPDLOCK、HOLDLOCK，以受影响行数为依据。只允许一行成功，未提交时由 RAII 尝试回滚。
- 本机退出码 0 表示确认已提交，2 表示未能读取有效输入、参数或启动错误，5 表示未写入，常见于重复或并发激活，6 表示拒绝或数据库失败。7 表示提交结果未知，保留原私有凭据，先查账户状态并用原凭据验证，禁止直接重置。每个账户各一笔事务。

正式库不开放样例激活。受控[首次安装](../../tools/release_database/install.ps1)在落库前用相同成本的 libsodium Argon2id 处理独立的随机演示密码，凭据与 Dev、测试环境隔离，Windows 集成身份负责连接数据库。程序通过备份中的编码验证演示账户，教师无需任何开发者私有文件。R5.1 允许三个虚构演示账户的密码仅出现在[交付清单](../07_delivery/release_manifest.md)指定的两份根目录文本和使用说明首页，限离线课程评阅。私有源卡、DPAPI 文件留在制作机，凭据不进 Git、配置或日志。[新库并发与重放记录](../06_testing/evidence/r5/fresh.txt)和[恢复后登录](../06_testing/evidence/r5/database/service.txt)分别取证。

## 2. 验证密码

[PasswordHasher](../../src/server/auth/password_hasher.cpp) 在启动时检查 [sodium_init](https://doc.libsodium.org/usage)。初始化或预制等成本校验所需的摘要失败，服务停止启动。从客户端到密码组件不裁剪、不变更大小写、不归一化密码。名称必须非空白、无 NUL，最多 64 个 UTF-16 码元。SQL 使用 Unicode 绑定，服务再校验实际名称完全相等。

[libsodium 密码接口](https://doc.libsodium.org/password_hashing/default_phf) 使用 `crypto_pwhash_str_alg`、Argon2id v1.3、MODERATE 成本（3 次、256 MiB）。库生成独立盐，完整编码实测 98 字节，落库 varchar(255)。先核对前缀、长度、内嵌 NUL 和 `crypto_pwhash_str_needs_rehash`，再由 `crypto_pwhash_str_verify` 验证。本版只接受当前成本，调整成本须先设计兼容迁移。查无用户、账户禁用或摘要无效也做一次同成本校验，统一返回 401。资源错误拒绝认证。专用输入缓冲和 Credentials 生命周期结束时清理，Qt、JSON、管道与系统内部的临时副本不承诺全部可逐字节擦除。

## 3. 身份与版本

1. `POST /api/auth/login` 只接收 loginName 和 password。缺失、重复、额外字段及非法 JSON 返回 400。客户端不提交身份或权限。服务按登录名读账户，检查角色和实际读者绑定。只有账户 IsEnabled 决定登录资格，资料 IsActive 控制后续新增借阅。
2. 哈希计算期间不持有 SQL 连接和会话锁。按 ID 重读身份、名称与 AccountVersion 后签发，返回前再执行 authenticate，失败即撤销。成功响应恰有六项，包含服务端角色、ID、绑定、Bearer 类型、随机令牌和毫秒 UTC 到期时间。管理员 readerId 为 null。
3. [SessionRegistry](../../src/server/auth/session_registry.cpp) 使用 [randombytes_buf](https://doc.libsodium.org/generating_random_data) 获取 32 字节随机数，编码为 43 个无填充 Base64url 字符。内存映射保存 Principal、账户版本、签发时间与到期时间。锁内操作映射和复制状态，锁外查库。首次签发起固定 7200 秒，等于到期时刻即无效。签发时清扫全部过期项，查询时移除命中的过期项，另有显式清理方法。进程重启清空，无持久化、滑动或刷新。
4. 受保护的业务请求及携带令牌的健康检查先查令牌，再以 AccountID 复核数据库，最后再查令牌，防止查库期间注销。数据库故障拒绝本次访问，503 不代表已注销。账户停删、改名或版本变化后，即使随后恢复原值，旧版本令牌也无法通过下一次复核。发现版本不匹配仅移除命中的旧项。改号提交后按旧版本撤销，保留并发新登录。删除提交后按账户撤销。暂停新借不改变登录状态。
5. `POST /api/auth/logout` 只接受单个合法 Bearer 头，无正文。服务端在会话互斥区检查固定期限并原子移除，仅一次成功。不查数据库。过期、未知、重复或已撤销的令牌统一为 401。数据库恢复不会复活令牌。匿名 `GET /api/health` 仍可用。除登录成功外不回传令牌，响应均禁止缓存。

## 4. 桌面状态

![会话状态](../06_testing/evidence/swarm/diagrams/session_state.png)

[控制器](../../src/client/client_controller.cpp)在登录后立即检查连接，每 15 秒或手动刷新时携带当前令牌。按绝对到期时间设置计时器，至多 30 秒重新计算一次，临近到期时缩短到剩余毫秒。到期或收到 401 时返回登录页。离线、超时、数据库不可达分别提示。注销先更新会话代次、停止定时器并清除身份，旧窗口不复用。注销请求失败时明确提示远端未确认，旧响应不会覆盖后续身份。正常关窗隐藏工作台、清除身份、异步尽力注销，1.5 秒定时器限制等待。强制终止、断网或登录结果未送达时，服务端残留会话可能保留到过期或服务重启。需确认远端注销时请先点击退出并等待提示。

仅在可信本机使用。HTTP 回环未提供端到端加密。测试时钟、故障注入和 UI 驱动均不在正式可执行文件中。[操作与重跑](../05_workflows/development_environment.md)列出启动和验收命令。
