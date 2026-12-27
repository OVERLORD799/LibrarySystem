# 客户端与服务端接口约定

**本机服务已注册 36 / 36 项操作。** 参数、请求体、响应、例子和错误码以 [OpenAPI 3.1.0 文件](openapi.yaml) 为准，格式依据 [OpenAPI 3.1 规范](https://spec.openapis.org/oas/v3.1.0.html)。内部调用见[模块接口](module_interfaces.md)。

## 1. 请求与返回

- 默认地址 `http://127.0.0.1:18080`，仅本机 HTTP/1.1。Qt 客户端不直接访问数据库。更换端口需同步客户端启动参数。没有配置跨机器访问。
- 有请求体时使用 `Content-Type: application/json` 和 UTF-8，可选唯一字符集参数 `charset=utf-8`。重复类型头、其他字符集或附加参数被拒绝。客户端接受 JSON。请求中的字段用英文小驼峰。未列请求体的操作不传正文。未知字段或查询项、重复查询参数和类型不符均按 400 处理。
- 正整数标识范围 1 到 2147483647。路径参数不可省略。UTC 时间采用带 Z 的 RFC 3339 字符串，数据库保留毫秒。可空字段用 JSON null。字符串同时按数据字典核对 UTF-16 长度，空白名称无效。
- 资源新增成功用 201，其他成功用 200。响应直接返回对应对象，普通删除和退出返回 `{"ok":true}`。借阅撤销会返回完整 CANCELLED 记录。错误为 `{"error":{"code":"...","message":"..."}}`，健康检查的 503 还包含健康状态。详见[错误码](error_codes.md)。
- 分页使用 `page`（从 1 开始）和 `pageSize`（默认 20，范围 1 至 100）。响应包含 page、pageSize、total、items。超出末页返回空列表。目录按主键升序，借阅按 LoanID 降序。keyword 用于文字匹配，客户端按 UTF-8 编码查询参数，服务端参数化绑定。下拉列表分页加载时必须能遍历全部可选类别。
- PUT 完整替换允许修改的业务属性，不能通过写请求改变 ID、库存、借出标志或历史状态。书目创建可选 initialCopies，与建书目同一事务。批次总量、借阅规则与撤销窗口见后文。

## 2. 身份与数据范围

健康检查及登录公开。健康检查若显式携带 Authorization，必须复核该会话，身份无效返回 401，数据库故障返回 503，原匿名成功与降级响应不变。其余契约用 `Authorization: Bearer <accessToken>`。登录请求只接收 loginName 和 password。成功后返回 accessToken、tokenType、expiresAt、accountId、role 和 readerId。ADMIN 的 readerId 必为 null。令牌不可预测，服务端内存保存，2 小时固定到期，不自动续期。注销在互斥区判定到期并移除当前内存令牌，不查数据库，并发只有一次成功，服务端重启清空全部会话，账户停用或删除使其全部会话失效。除注销外的受保护操作均复核账户、角色与归属，见[认证实现](authentication.md)和[业务流程](../05_workflows/business_flows.md)。所有示例均无法登录。

| x-permission | 使用范围 |
| --- | --- |
| public | 登录、健康检查 |
| session | 任一有效会话，仅退出当前登录 |
| admin | 管理员四项管理功能及副本维护 |
| catalog | 管理员检索目录，读者在本人借书流程中只读查询书目和图书类别。读者无后台管理入口 |
| owner | 读者本人借阅，ReaderID 始终来自会话，不接收 readerId 查询参数或请求字段 |
| staff_read | 管理员全体借阅列表及详情，只有 GET，不授予代借、代还、撤销和编辑权限 |

管理员通过读者路径发起借阅写请求应返回 403。读者访问他人记录的详情、归还或撤销统一返回 404，避免透露归属。读者未指定状态时默认不显示已撤销记录，`includeCancelled=true` 可查看完整历史。显式 status 筛选优先，可直接筛选 CANCELLED。管理员列表默认包含三种状态。

## 3. 接口清单

下表 `—` 表示无参数或正文。大括号标识必填路径参数，其余为查询参数。成功列给出状态及响应模型，失败列为各操作的 HTTP 状态，具体业务码与正反例分别见[错误表](error_codes.md)和 [OpenAPI](openapi.yaml)。每项操作的 description、x-permission、x-requirements、x-implementation-status 为业务、权限、追踪与实现依据。预览与提交共享一条路径。

| 方法 | 路径 | 功能 | 权限 | 参数 | 请求体 | 成功响应 | 失败状态 | 需求 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GET | `/api/health` | 健康检查 | public | — | — | 200 Health | 400、401、413、415、500、503 | NFR-001 NFR-002 NFR-003 NFR-004 BR-006 | implemented |
| POST | `/api/auth/login` | 登录 | public | — | LoginRequest | 200 Session | 400、401、413、415、500、503 | FR-001 FR-007 FR-008 BR-001 BR-004 BR-005 BR-006 | implemented |
| POST | `/api/auth/logout` | 退出登录 | session | — | — | 200 Ack | 400、401、413、415、500 | FR-001 BR-001 BR-006 | implemented |
| GET | `/api/book-categories` | 图书类别列表 | catalog | page、pageSize、keyword | — | 200 BookCategoryPage | 400、401、403、413、415、500、503 | FR-002 FR-006 | implemented |
| POST | `/api/book-categories` | 新增图书类别 | admin | — | CategoryInput | 201 BookCategory | 400、401、403、409、413、415、500、503 | FR-002 | implemented |
| GET | `/api/book-categories/{bookCategoryId}` | 查询图书类别 | catalog | {bookCategoryId} | — | 200 BookCategory | 400、401、403、404、413、415、500、503 | FR-002 FR-006 | implemented |
| PUT | `/api/book-categories/{bookCategoryId}` | 修改图书类别 | admin | {bookCategoryId} | CategoryInput | 200 BookCategory | 400、401、403、404、409、413、415、500、503 | FR-002 | implemented |
| DELETE | `/api/book-categories/{bookCategoryId}` | 删除图书类别 | admin | {bookCategoryId} | — | 200 Ack | 400、401、403、404、409、413、415、500、503 | FR-002 BR-003 BR-008 | implemented |
| GET | `/api/books` | 书目列表 | catalog | page、pageSize、keyword、bookCategoryId、availableOnly | — | 200 BookPage | 400、401、403、413、415、500、503 | FR-003 FR-006 | implemented |
| POST | `/api/books` | 新增书目 | admin | — | BookCreate | 201 Book | 400、401、403、404、409、413、415、500、503 | FR-003 BR-009 BR-011 | implemented |
| GET | `/api/books/{bookId}` | 查询书目 | catalog | {bookId} | — | 200 Book | 400、401、403、404、413、415、500、503 | FR-003 FR-006 | implemented |
| PUT | `/api/books/{bookId}` | 修改书目 | admin | {bookId} | BookUpdate | 200 Book | 400、401、403、404、409、413、415、500、503 | FR-003 BR-009 | implemented |
| DELETE | `/api/books/{bookId}` | 删除书目 | admin | {bookId} | — | 200 Ack | 400、401、403、404、409、413、415、500、503 | FR-003 BR-003 BR-008 | implemented |
| GET | `/api/books/{bookId}/copies` | 馆藏副本列表 | admin | {bookId}、page、pageSize、isBorrowed | — | 200 CopyPage | 400、401、403、404、413、415、500、503 | FR-003 | implemented |
| POST | `/api/books/{bookId}/copies` | 批量新增副本 | admin | {bookId} | CopyBatch | 201 CreatedCopies | 400、401、403、404、413、415、500、503 | FR-003 BR-011 | implemented |
| GET | `/api/copies/{copyId}` | 查询副本 | admin | {copyId} | — | 200 Copy | 400、401、403、404、413、415、500、503 | FR-003 | implemented |
| PUT | `/api/copies/{copyId}` | 修改副本位置 | admin | {copyId} | CopyInput | 200 Copy | 400、401、403、404、413、415、500、503 | FR-003 | implemented |
| DELETE | `/api/copies/{copyId}` | 移除副本 | admin | {copyId} | — | 200 Ack | 400、401、403、404、409、413、415、500、503 | FR-003 BR-003 BR-008 | implemented |
| GET | `/api/reader-categories` | 读者类别列表 | admin | page、pageSize、keyword | — | 200 ReaderCategoryPage | 400、401、403、413、415、500、503 | FR-004 BR-010 | implemented |
| POST | `/api/reader-categories` | 新增读者类别 | admin | — | ReaderCategoryInput | 201 ReaderCategory | 400、401、403、409、413、415、500、503 | FR-004 BR-010 | implemented |
| GET | `/api/reader-categories/{readerCategoryId}` | 查询读者类别 | admin | {readerCategoryId} | — | 200 ReaderCategory | 400、401、403、404、413、415、500、503 | FR-004 BR-010 | implemented |
| PUT | `/api/reader-categories/{readerCategoryId}` | 修改读者类别 | admin | {readerCategoryId} | ReaderCategoryInput | 200 ReaderCategory | 400、401、403、404、409、413、415、500、503 | FR-004 BR-010 | implemented |
| DELETE | `/api/reader-categories/{readerCategoryId}` | 删除读者类别 | admin | {readerCategoryId} | — | 200 Ack | 400、401、403、404、409、413、415、500、503 | FR-004 BR-003 BR-008 | implemented |
| GET | `/api/readers` | 读者资料列表 | admin | page、pageSize、keyword、readerCategoryId、isActive | — | 200 ReaderPage | 400、401、403、413、415、500、503 | FR-005 BR-005 | implemented |
| POST | `/api/readers` | 创建读者及账户 | admin | — | ReaderCreate | 201 Reader | 400、401、403、404、409、413、415、500、503 | FR-005 BR-005 BR-001 BR-003 | implemented |
| GET | `/api/readers/{readerId}` | 查询读者资料 | admin | {readerId} | — | 200 Reader | 400、401、403、404、413、415、500、503 | FR-005 BR-005 | implemented |
| PUT | `/api/readers/{readerId}` | 修改读者资料 | admin | {readerId} | ReaderInput | 200 Reader | 400、401、403、404、409、413、415、500、503 | FR-005 BR-005 | implemented |
| DELETE | `/api/readers/{readerId}` | 删除读者资料 | admin | {readerId} | — | 200 Ack | 400、401、403、404、409、413、415、500、503 | FR-005 BR-003 BR-008 BR-006 | implemented |
| GET | `/api/loans` | 本人借阅列表 | owner | page、pageSize、bookId、copyId、status、includeCancelled | — | 200 LoanPage | 400、401、403、413、415、500、503 | FR-006 BR-001 BR-010 BR-012 | implemented |
| POST | `/api/loans` | 本人借书 | owner | — | BorrowRequest | 201 ActiveLoan | 400、401、403、404、409、413、415、500、503 | FR-006 BR-001 BR-003 BR-010 BR-012 | implemented |
| GET | `/api/loans/{loanId}` | 本人借阅详情 | owner | {loanId} | — | 200 Loan | 400、401、403、404、413、415、500、503 | FR-006 BR-001 BR-010 BR-012 | implemented |
| DELETE | `/api/loans/{loanId}` | 撤销本人误借 | owner | {loanId} | — | 200 CancelledLoan | 400、401、403、404、409、413、415、500、503 | FR-006 BR-001 BR-003 BR-010 BR-012 BR-007 BR-008 | implemented |
| POST | `/api/loans/{loanId}/return` | 本人归还 | owner | {loanId} | — | 200 ReturnedLoan | 400、401、403、404、409、413、415、500、503 | FR-006 BR-001 BR-003 BR-010 BR-012 BR-007 | implemented |
| GET | `/api/admin/loans` | 全体借阅记录查询 | staff_read | page、pageSize、readerId、bookId、copyId、status | — | 200 LoanPage | 400、401、403、413、415、500、503 | FR-006 FR-007 BR-001 BR-010 BR-012 | implemented |
| GET | `/api/admin/loans/{loanId}` | 全体借阅记录详情 | staff_read | {loanId} | — | 200 Loan | 400、401、403、404、413、415、500、503 | FR-006 FR-007 BR-001 BR-010 BR-012 | implemented |
| POST | `/api/copies/batch` | 跨书目预览或整批录入副本 | admin | — | CopyBatchRequest | 200 BatchPreview、201 CreatedCopies | 400、401、403、413、415、500、503 | FR-003 BR-003 BR-011 | implemented |

## 4. 联调与业务示例

### 4.1 已验证的健康检查

```http
GET /api/health HTTP/1.1
Host: 127.0.0.1:18080
Accept: application/json
```

连通时返回 200 和 `{"database":"up","status":"ok"}`。服务端可达但数据库探测失败时返回 503，错误码为 `DB_UNAVAILABLE`。无 HTTP 响应时客户端显示服务未连接，数据库仍为“未验证”。健康检查只验证连接和只读查询，不证明所有表已存在或业务功能已实现。

### 4.2 书目与借阅流程

1. 管理员请求 `GET /api/book-categories?page=1&pageSize=20`，从返回列表选择图书类别。创建书目时可提交以下内容。

```json
{
  "bookCategoryId": 1,
  "title": "数据库设计入门",
  "author": "示例作者甲",
  "publisher": "示例出版社",
  "isbn": "9780000000019",
  "initialCopies": { "quantity": 3, "shelfLocation": "A-01" }
}
```

2. 读者在借阅界面用 `GET /api/books?bookCategoryId=1&availableOnly=true` 选书。借书只提交 `{"bookId":1}`。响应中的 copyId 对应实际分配副本，不能让客户端指定读者或强行覆盖不可借状态。
3. 对一条有效本人记录，可选 `POST /api/loans/4/return` 归还，或在符合条件时用 `DELETE /api/loans/4` 撤销。两者均无请求体。成功一种后，另一操作得到 409。若结果未知，先重新查询本人历史再决定后续操作。

示例是独立场景，不能按顺序重复向种子数据库写入相同 ISBN。

## 5. 身份、类别与历史

- 管理员新增读者使用 ReaderCreate，包含 readerNumber、displayName、readerCategoryId、isActive 和只写 initialPassword。登录名与编号相同。PUT 仅用 ReaderInput，禁止传密码、绑定、角色和登录名。按 P2-02，改编号同步改 loginName 并返回，密码不变，提交后清会话。登录名冲突返回 409 DUPLICATE_LOGIN_NAME。账户登录资格与新借资格分离。
- 读者类别输入 ReaderCategoryInput 包含 categoryName、maxBorrowCount、borrowPeriodDays，两项规则为 1 至 32767 的整数。历史借阅不因管理员修改而重算。关联删除统一返回 409 IN_USE，读者删除同时清理账户与原会话。图书 ISBN 空串与纯空白转 null，非空重复 409，同版增加副本。
- 申请借书只有 bookId。当前在借数大于或等于上限时返回 409 BORROW_LIMIT_REACHED。读者甲乙即使各有权限，对同一副本也只能一人成功。成功写入 readerCategorySnapshot、borrowPeriodDaysSnapshot、dueAt。currentReaderCategoryName 单指当前类别。title、bookCategoryName、displayName 取最新值。isOverdue 仅在 BORROWED 且当前 UTC 晚于 dueAt 时为 true。
- 仅在借本人能发起终结。撤销窗口为 0 至 600000 毫秒，含两端。超过返回 409 CANCELLATION_WINDOW_EXPIRED，仍可归还。重复终结 409 LOAN_NOT_ACTIVE。两者逻辑互斥，不物理删除。

## 6. 跨书目批次与容量

原 `POST /api/books/{bookId}/copies` 只有一个路径书目。保留供单书目直接提交，转换为 sourceLine=1 的一条记录。多书目不能通过循环调用原路径保证原子性。新增 `POST /api/copies/batch`（planned）接收统一的 CopyBatchRequest。客户端读取 CSV 的规则见[批次流程](../05_workflows/business_flows.md)。

```json
{
  "previewOnly": true,
  "items": [
    {"bookId": 1, "quantity": 100, "shelfLocation": "A区-01架", "sourceLine": 2},
    {"bookId": 2, "quantity": 50, "shelfLocation": "A区-02架", "sourceLine": 3},
    {"bookId": 3, "quantity": 30, "shelfLocation": "B区-05架", "sourceLine": 4},
    {"bookId": 1, "quantity": 20, "shelfLocation": "C区-03架", "sourceLine": 5}
  ]
}
```

1. 必须显式指定 previewOnly。true 只校验并返回 200 与 `{"recordCount":4,"totalCopies":200}`。false 重验全批，在同一事务内逐册生成标识，201 返回 CreatedCopies，按输入顺序展开。GUI 可提交单项预览。服务器不接收原始 CSV。
2. 每行数量为正整数，故合计不超过 1000 册时自然最多 1000 行。以宽整数逐项累加并提前拒绝超额，不能只校验单行。bookId 必须存在，位置非空白且原值至多 80 个 UTF-16 码元，补充字符占两码元。JSON Schema 的 maxLength 按字符数检查，服务端仍须核对存储长度。重复书目可对应不同位置。
3. 错误中 recordNumber 是从 1 起的逻辑序号，不包括表头，sourceLine 为原始起始物理行，GUI 用 1，来源本身非法时返回 null。保留原顺序，禁止把行号用作权限或书目标识。格式错误由客户端直接报告。服务端返回字段、位置、原因，不回显整行。预览后书目被移除仍须整批失败。
4. **P2-03** 仅 `POST /api/copies/batch` 的上限为 655360 字节（640 KiB），其他请求为 16384 字节。[HTTP 适配](../../src/server/infra/http.cpp)在读正文前核对 Content-Length，超限返回 413，拒绝未支持的压缩编码。[CMake](../../cmake/server_dependencies.cmake)在构建目录对锁定版本的 cpp-httplib 生成受限副本，读取正文时对全局和路由预算取较小值，分块传输也按实收字节计。原始缓存不改动，升级依赖须复核此读取点。
5. [容量测算](../../tests/verify_openapi.py)以千条单册、两个 10 位整数字段、每位置 80 个“架”、previewOnly=true 模拟紧凑报文。原生 UTF-8 为 318030 字节，全部位置转义为 558030 字节。保守按每码元最多 6 字节、每记录额外 96 字节、外层 64 字节计，1000 × (480 + 96) + 64 = 576064 字节，低于批次上限。客户端用紧凑 JSON，不承诺接收任意缩进膨胀。此测算不含 HTTP 头。[边界测试](../../tests/review_cases.py)验证两种传输和全部 36 条路径方法组合的上限前一字节、恰好上限及超出一字节。[图书测试](../../tests/books/http_cases.py)另验真实批次及回滚。

## 7. 兼容影响

0.2.0 保留 R1 所有路径。读者创建、读者类别写入增加必填数据，读者及借阅返回中的当前类别字段改为 currentReaderCategoryName，借阅返回增加固定历史字段及动态逾期。旧的宽泛撤销失败码收窄为超时码。R4 的 Qt 客户端已使用现有字段和错误提示。R1 Qt 只调用未改动的健康接口，无业务调用方需要迁移。
