# 业务流程与设计图索引

下列图表达目标行为。只有连接探测有运行中的 HTTP 路由。本轮仅验证契约、图形、独立数据库与既有健康路径。绿色表示完成或可信处理，蓝色表示一般步骤，黄色表示判断或说明，红色表示失败处置。时序图虚线为返回，状态图箭头为状态迁移。

| 视图 | 关注点 |
| --- | --- |
| [系统功能结构](../01_requirements/function_structure.mmd) | 两角色、五个管理模块与共同验收 |
| [三层架构](../02_architecture/layers.mmd) · [三页 draw.io](../02_architecture/library_layers.drawio) | 双进程边界、服务端分层、同连接事务与依赖装配 |
| [模块依赖](../02_architecture/p018_modules.mmd) | 四个业务模块、health 与 infra |
| [实体关系](../03_database/er_diagram.mmd) | 业务基数、字段和键 |
| [认证时序](auth_sequence.mmd) · [会话状态](session_state.mmd) | 登录、令牌复核及失效 |
| [借书](borrow.mmd) · [借阅状态](loan_state.mmd) | 锁定读者、计数、分配副本、写入快照 |
| [归还](return.mmd) · [撤销](cancel.mmd) | 同一状态出口与撤销时限 |
| [批量副本](copy_batch.mmd) | GUI 与 CSV 统一预览、整批写入 |
| [开户事务](reader_account.mmd) | 同步创建和失败处理 |

## 1. 首个管理员与读者

1. 新装依次执行结构、管理员身份预置、可选测试数据，详见[安装与升级](../03_database/physical_design.md)。R2-A 只做到预置，管理员及测试读者均禁用，PasswordHash 为 NULL。管理员预置从不写密码，不通过注册接口、向导或独立工具操作。
2. **R2-B 设计**。在现有服务端的本地初始化流程读取受限私有配置或非回显输入，不接收命令行明文。找不到预置身份、角色不符或缺少输入时不激活，返回可理解的本机诊断。已存在摘要或账户已启用时保持原样，不借初始化重置已停用账户。
3. 认证模块用经批准的库生成随机盐和编码摘要，校验编码与长度，再按 AccountID、ADMIN、ReaderID 为空、IsEnabled 为假、PasswordHash 为空做一次条件更新，写入摘要和启用状态。只接受一行，零行先复核并发结果，失败回滚，提交不明先核查。初始化完成后清理本地临时输入。业务日志不打印用户名对应的凭据、请求体或令牌。登录只能通过正常验证接口。
4. 管理员建档时提交读者编号、姓名、类别、借阅资格和初始密码。readers 先校验权限与格式，交 auth 生成哈希，之后仅把资料与摘要传给一次原子 Store 调用。读者编号是字符串，保留前导零。服务端写 READER 和同一 ReaderID，成功才启用。冲突或错误回滚所有新行。
5. 修改资料没有密码、角色和登录名输入。**PROPOSED** 改号保持原登录名并明确显示，避免原凭据失效。IsActive=false 禁止新借，仍能正常登录并处理存量。IsEnabled=false 禁止登录并撤销该账户所有会话。允许删除时必须没有任何借阅历史，同事务先删绑定账户再删资料，确认提交后通知 auth。

## 2. 密码实现候选

以下均为 **PROPOSED**，本轮未安装新依赖、未编写或验证密码实现。最终参数应在目标 MSVC x64 主机上测量单次成本与四工作线程峰值并评审，不使用普通 SHA-256、MD5 或自创算法。数据库只保留包含版本、参数、随机盐和验证值的成熟编码，写入前确认不超过 255 字节，不能截断。

| 方案 | 成本 | 推荐理由和复核点 |
| --- | --- | --- |
| 首选 libsodium 的 Argon2id | 后续需批准并固定一套 Windows x64 库、头文件、链接与部署清单 | [库的密码存储接口](https://doc.libsodium.org/password_hashing/default_phf)提供生成、编码和验证，减少自写封装。按 [OWASP 指南](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)核对至少 19 MiB、2 次、并行度 1 的参考配置，并实测库支持的参数 |
| 备选 Windows CNG 的 PBKDF2-HMAC-SHA-256 | 可复用 Windows SDK 的 bcrypt.h 与 Bcrypt.lib，不新增运行库。需另行审查标准编码、随机盐、参数解析和恒定时间比较 | [微软 PBKDF2 接口](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptderivekeypbkdf2)提供成熟派生函数。按同一指南以至少 600000 次为评估起点，适合希望避免额外二进制依赖的环境 |

## 3. 会话与并发

- 登录只接收 loginName 和 password。认证模块读取账户并验证启用状态、角色与绑定、合法哈希。凭据错误、缺失账户或禁用统一 401。库失败或随机源不可用时拒绝签发，基础设施故障走 500 或 503。不得依靠请求中的角色或 ReaderID 认证。
- 进程内映射以不透明随机令牌为键，以 Principal、issuedAt、expiresAt 为值。**PROPOSED** 经 [BCryptGenRandom](https://learn.microsoft.com/en-us/windows/win32/api/bcrypt/nf-bcrypt-bcryptgenrandom) 获取 32 字节系统随机数并用无填充 Base64url 表示，碰撞时丢弃重取。生成和失效原则见 [OWASP 会话指南](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)。服务仅监听本机，客户端只在内存持有令牌，禁止写 URL、日志、持久配置或数据库。
- 服务端取可信 UTC，expiresAt 固定为签发后 7200 秒。每次鉴权时若 now ≥ expiresAt 即删除并要求重登。无续期、刷新令牌或跨进程恢复。注销只删除当前令牌，退出后再次使用返回 401。服务端重启清空全部会话。
- SessionRegistry 的互斥锁保护查找、清理、签发与删除。锁内只复制状态，不持锁查库或派生密码。先查内存，再按 AccountID 读取启用状态、角色与绑定，最后重新加锁核对同一签发实例、到期和撤销状态。账户查不到、停用或身份变化时撤销该账户全部会话。数据库错误拒绝本次访问，不把失败当有效。
- 禁用或删除路径在提交后同步移除该账户全部令牌，重新启用前同样清理。签发前后复核账户，发现并发变化即丢弃新令牌。写操作在事务中复核账户与业务归属，避免已认证请求越过停用。账户管理需要经服务端通知机制操作，服务外直接改库无法主动通知进程。并发签发、撤销和重启仍需 R2-B 实测。
- 身份有效后由目标服务区分角色与归属。角色不符 403，本人范围外详情或终结请求 404。管理员可跨读者查询，不能代办。无 JWT、Redis、OAuth、刷新机制或多设备管理系统。

## 4. 借阅与副本批次

借书、归还与撤销的锁顺序和窗口见[物理设计](../03_database/physical_design.md)。借阅列表以“借出时读者类别”“借期（天）”“应还时间”显示固定快照和 DueAt。另列“当前读者类别”时使用 currentReaderCategoryName。书名、图书类别、读者姓名实时联查。已撤销保留在历史，正常列表默认隐藏。超过应还时刻只提示逾期。

GUI 以单条记录形成批次。CSV 仅在客户端严格解码 UTF-8，允许开头一个 BOM。表头顺序固定为 `BookID,Quantity,ShelfLocation`。识别 CRLF 与 LF、引号内逗号和换行、成对双引号表示字面引号。仅在引号外分割记录和列，保留起始物理行。缺列、多列、未闭合引号、错误表头、非法编码或中间空记录需明确定位并停止。末行结束符不单独生成记录。禁止简单按逗号切分。无原生 XLSX。

客户端显示预览和汇总，服务端按[统一批次协议](../04_interfaces/api_conventions.md)重新验证。预览不会保留书目锁，也不会生成 CopyID。确认提交时重验条件，任一记录写入失败均回滚。不自动拆批，不在提交不明时盲目重试。
