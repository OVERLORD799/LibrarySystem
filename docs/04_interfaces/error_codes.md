# HTTP 错误与客户端处理

错误对象为 `error.code` 和 `error.message`，客户端按稳定的 code 分支，message 只作说明。数据库原始错误、连接串、SQL、账户摘要、密码和令牌均不得返回给客户端。每个操作可用的错误状态和示例见[OpenAPI](openapi.yaml)。

| HTTP | 错误码 | 触发条件 | 客户端建议 |
| --- | --- | --- | --- |
| 400 | INVALID_ARGUMENT | 路径、筛选项、字段格式、未知字段或请求体不合法 | 提示修改参数，不自动重发 |
| 401 | UNAUTHENTICATED | 登录失败、令牌缺失、无效或过期 | 不区分用户是否存在，清理失效会话并登录 |
| 403 | FORBIDDEN | 已登录但角色不允许该操作，包括管理员代借、代还、撤销 | 拒绝操作，保持数据不变 |
| 404 | NOT_FOUND | 资源不存在，或记录不属于当前读者 | 统一提示记录不可访问，不披露其他读者信息 |
| 409 | DUPLICATE | 重名类别、重复读者编号或重复非空 ISBN | 检查输入和已有项 |
| 409 | IN_USE | 目标仍被引用，或副本有历史、未释放 | 保留对象，显示关联冲突 |
| 409 | READER_INACTIVE | 读者暂停新借 | 不发起新的占用，允许按已确认规则处理已有记录 |
| 409 | NO_AVAILABLE_COPY | 未取得可借副本或并发竞争失败 | 刷新库存后再选择 |
| 409 | LOAN_NOT_ACTIVE | 归还或撤销时原记录已经终结 | 刷新原记录，不再释放副本 |
| 409 | CANCELLATION_NOT_ALLOWED | 未满足经确认的撤销条件 | 保留借阅记录，不预设固定分钟数 |
| 415 | UNSUPPORTED_MEDIA_TYPE | 有正文的操作未按 JSON 提交 | 修正 Content-Type 和序列化 |
| 500 | INTERNAL_ERROR | 未预期的异常或一致性错误 | 显示通用失败，不声称操作成功 |
| 503 | DB_UNAVAILABLE | 无法连接、只读查询失败或已知事务未能执行 | 检查本机服务端配置与 SQL Server |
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

其他业务错误码尚未执行路由级验证。未注册的路径由 HTTP 库返回默认 404，不属于已实现的业务错误。
