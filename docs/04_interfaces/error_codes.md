# HTTP 错误与客户端处理

错误对象为 `error.code` 和 `error.message`，客户端按稳定的 code 分支，message 只作说明。数据库原始错误、连接串、SQL、账户摘要、密码和令牌均不得返回给客户端。每个操作可用的错误状态和示例见[OpenAPI](openapi.yaml)。

| HTTP | 错误码 | 触发条件 | 客户端建议 |
| --- | --- | --- | --- |
| 400 | INVALID_ARGUMENT | 路径、筛选项、字段格式、未知字段或请求体不合法 | 提示修改参数，不自动重发 |
| 400 | INVALID_BATCH | 行字段非法、书目不存在、位置不合规 | 按 issues 中的 recordNumber、sourceLine、field、reason 定位 |
| 400 | BATCH_SIZE_EXCEEDED | 数量合计或记录数超过 1000 | 纠正批次，禁止自动拆分提交 |
| 401 | UNAUTHENTICATED | 验证失败、停删账户、令牌缺失、退出、重启或到期 | 不区分用户是否存在，清理失效会话并登录 |
| 403 | FORBIDDEN | 已登录但角色不允许该操作，包括管理员代借、代还、撤销 | 拒绝操作，保持数据不变 |
| 404 | NOT_FOUND | 资源不存在，或记录不属于当前读者 | 统一提示记录不可访问，不披露其他读者信息 |
| 409 | DUPLICATE | 重名类别、重复读者编号或重复非空 ISBN | 检查输入和已有项 |
| 409 | IN_USE | 目标仍被引用，或副本有历史、未释放 | 保留对象，显示关联冲突 |
| 409 | READER_INACTIVE | 读者暂停新借 | 不发起新的占用，允许按已确认规则处理已有记录 |
| 409 | NO_AVAILABLE_COPY | 未取得可借副本或并发竞争失败 | 刷新库存后再选择 |
| 409 | LOAN_NOT_ACTIVE | 归还或撤销时原记录已经终结 | 刷新原记录，不再释放副本 |
| 409 | CANCELLATION_WINDOW_EXPIRED | 本人在借记录已超过 600000 毫秒 | 保留记录，改为正常归还 |
| 409 | BORROW_LIMIT_REACHED | 当前在借量达到或高于当前类别上限 | 不新增借阅，显示当前额度 |
| 409 | DUPLICATE_LOGIN_NAME | 建档或改号使用的登录名已存在 | 两表整体回滚，保留原凭据与会话，核对编号与已有账户 |
| 413 | PAYLOAD_TOO_LARGE | 正文超过该路径预算 | 检查紧凑编码与批次大小 |
| 415 | UNSUPPORTED_MEDIA_TYPE | 正文类型或内容编码不受支持 | 修正 Content-Type 和序列化 |
| 500 | INTERNAL_ERROR | 未预期的异常或一致性错误 | 显示通用失败，不声称操作成功 |
| 503 | DB_UNAVAILABLE | 连接不可用、超时、死锁或健康探测失败 | 检查本机服务端配置与 SQL Server |
| 503 | COMMIT_UNKNOWN | 发出提交后断线，结果无法判定 | 重新查询最新状态及历史，不盲目重试写入 |

业务层返回 [ErrorCode](../../include/library/domain.hpp)，Handler 将其映射为上表的 HTTP 状态和 JSON。具体 Store 按操作语境分类，例如唯一键冲突在书目维护中可以是 DUPLICATE，同册在借冲突则是 NO_AVAILABLE_COPY。外键失败需区分目标缺失和删除受阻。原始错误只在服务端作脱敏诊断。

## 本轮已实现的失败路径

`GET /api/health` 的数据库探测失败只返回以下 503 内容。客户端在能解析这份响应时才判断数据库不可用。连接拒绝、超时或意外正文属于传输或协议问题，不能据此认定数据库宕机。

```json
{
  "status": "degraded",
  "database": "down",
  "error": { "code": "DB_UNAVAILABLE", "message": "数据库暂不可用" }
}
```

登录、退出和可选携带凭据的健康检查均通过 [HTTP 适配](../../src/server/infra/http.cpp) 返回统一错误。登录名不存在、密码错误、绑定无效和账户禁用在内部区分，对外均为同一 401。缺失、重复或无效的 Bearer 在注销时也返回 401。400 含重复字段、身份注入和非法 JSON，413 覆盖两种传输，415 覆盖错误类型或不支持的内容编码。非预期异常返回 500。复核账户时数据库失败返回 503，不能将该请求当作有效身份。客户端主动退出立即清本地会话，服务不可达时标明远端注销未确认。

33 项业务操作通过[公共路由入口](../../src/server/infra/business_http.cpp)校验身份、权限和输入。仅登录、注销和健康检查无角色限制。越权返回 403，本人路径访问他人记录按 404 处理。未注册路径也返回 404。首次初始化属于本地命令，提交结果不明退出码为 7，先核查账户，禁止覆盖重试。

## 脱敏数据库诊断

[ODBC 适配](../../src/server/infra/odbc.cpp)仅记录操作编号、SQLSTATE、SQL Server 原生编号。唯一冲突 2601/2627 和引用或检查约束错误 547 按具体写入语境转换。不存在的目标由查询、条件写或可识别的引用失败判断，不能把任意 547 当作不存在。死锁 1205/40001 和超时 1222/HYT00/HYT01 等可区分，沿用 503 DB_UNAVAILABLE。意外错误按 500 处理。提交阶段无法确定成败用 COMMIT_UNKNOWN，禁止自动重放。客户端不解析诊断文本。

## 适用顺序

先做传输预算与格式检查，校验身份再核对范围。未认证 401，角色不符 403，非本人目标统一 404。本人已终结优先 LOAN_NOT_ACTIVE，仅仍在借且超时才报 CANCELLATION_WINDOW_EXPIRED。沿用 IN_USE 表示依赖冲突，不另设同义码。登录名冲突与读者编号重复对应不同唯一键，前者报 DUPLICATE_LOGIN_NAME，后者报 DUPLICATE。

批次顶层无法解析报 INVALID_ARGUMENT，能定位记录时用 INVALID_BATCH 并附 issues。超过记录或数量上限报 BATCH_SIZE_EXCEEDED，正文过大先报 PAYLOAD_TOO_LARGE。单书目兼容路径的目标书目不存在仍为 404。提交结果未知时不虚构失败行，提示先核对库存。详见[批次协议](api_conventions.md)。
