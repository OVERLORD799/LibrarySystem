# 客户端与服务端接口约定

**本轮只实现 GET /api/health。** 下表另有 34 项待实现契约，均未注册为路由。参数、请求体、响应、例子和错误码以 [OpenAPI 3.1.0 文件](openapi.yaml) 为准，格式依据 [OpenAPI 3.1 规范](https://spec.openapis.org/oas/v3.1.0.html)。内部调用见[模块接口](module_interfaces.md)。

## 1. 请求与返回

- 默认地址 `http://127.0.0.1:18080`，仅本机 HTTP/1.1。Qt 客户端不直接访问数据库。更换端口需同步客户端启动参数。没有配置跨机器访问。
- 有请求体时使用 `Content-Type: application/json` 和 UTF-8，客户端接受 JSON。请求中的字段用英文小驼峰。未列请求体的操作不传正文。未知字段或查询项、重复查询参数和类型不符均按 400 处理，业务接口待实现。
- 正整数标识范围 1 到 2147483647。路径参数不可省略。UTC 时间采用带 Z 的 RFC 3339 字符串，数据库保留毫秒。可空字段用 JSON null。字符串同时按数据字典核对 UTF-16 长度，空白名称无效。
- 资源新增成功用 201，其他成功用 200。响应直接返回对应对象，普通删除和退出返回 `{"ok":true}`。借阅撤销会返回完整 CANCELLED 记录。错误为 `{"error":{"code":"...","message":"..."}}`，健康检查失败还包含健康状态。详见[错误码](error_codes.md)。
- 分页使用 `page`（从 1 开始）和 `pageSize`（默认 20，范围 1 至 100）。响应包含 page、pageSize、total、items。超出末页返回空列表。目录按主键升序，借阅按 LoanID 降序。keyword 用于文字匹配，客户端按 UTF-8 编码查询参数，服务端参数化绑定。下拉列表分页加载时必须能遍历全部可选类别。
- PUT 完整替换允许修改的业务属性，不能通过写请求改变 ID、库存、借出标志或历史状态。书目创建可选 initialCopies，副本批量录入每批 1 至 1000 册为本轮技术建议，未限制读者可借总数。没有设置借阅期限、额度或撤销分钟数。

## 2. 身份与数据范围

只有健康检查及登录公开。其余契约携带 `Authorization: Bearer <accessToken>`，登录成功响应的 role 决定进入哪个主界面。令牌是不透明的服务端会话标识，退出后失效。会话期限、首次开通与密码管理方式留待确认。样例账户全部禁用，示例令牌和密码均无实际登录能力。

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

下表“—”表示无请求体，路径和查询参数仍按 OpenAPI 传递。x-requirements 对应[追踪矩阵](../01_requirements/traceability_matrix.md)，x-implementation-status 标记实现范围。

| 方法 | 路径 | 功能 | 权限 | 请求体 → 成功结果 | 需求 |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/health` | 健康检查 | 公开 | — → Health | NFR-001 NFR-002 NFR-003 NFR-004 |
| POST | `/api/auth/login` | 登录 | 公开 | LoginRequest → Session | FR-001 FR-007 FR-008 BR-001 |
| POST | `/api/auth/logout` | 退出登录 | 任一已登录用户 | — → Ack | FR-001 BR-001 |
| GET | `/api/book-categories` | 图书类别列表 | 管理员及借阅选书的读者 | — → BookCategoryPage | FR-002 FR-006 |
| POST | `/api/book-categories` | 新增图书类别 | 系统管理员 | CategoryInput → BookCategory | FR-002 |
| GET | `/api/book-categories/{bookCategoryId}` | 查询图书类别 | 管理员及借阅选书的读者 | — → BookCategory | FR-002 FR-006 |
| PUT | `/api/book-categories/{bookCategoryId}` | 修改图书类别 | 系统管理员 | CategoryInput → BookCategory | FR-002 |
| DELETE | `/api/book-categories/{bookCategoryId}` | 删除图书类别 | 系统管理员 | — → Ack | FR-002 |
| GET | `/api/books` | 书目列表 | 管理员及借阅选书的读者 | — → BookPage | FR-003 FR-006 |
| POST | `/api/books` | 新增书目 | 系统管理员 | BookCreate → Book | FR-003 |
| GET | `/api/books/{bookId}` | 查询书目 | 管理员及借阅选书的读者 | — → Book | FR-003 FR-006 |
| PUT | `/api/books/{bookId}` | 修改书目 | 系统管理员 | BookUpdate → Book | FR-003 |
| DELETE | `/api/books/{bookId}` | 删除书目 | 系统管理员 | — → Ack | FR-003 |
| GET | `/api/books/{bookId}/copies` | 馆藏副本列表 | 系统管理员 | — → CopyPage | FR-003 |
| POST | `/api/books/{bookId}/copies` | 批量新增副本 | 系统管理员 | CopyBatch → CreatedCopies | FR-003 |
| GET | `/api/copies/{copyId}` | 查询副本 | 系统管理员 | — → Copy | FR-003 |
| PUT | `/api/copies/{copyId}` | 修改副本位置 | 系统管理员 | CopyInput → Copy | FR-003 |
| DELETE | `/api/copies/{copyId}` | 移除副本 | 系统管理员 | — → Ack | FR-003 BR-003 |
| GET | `/api/reader-categories` | 读者类别列表 | 系统管理员 | — → ReaderCategoryPage | FR-004 |
| POST | `/api/reader-categories` | 新增读者类别 | 系统管理员 | CategoryInput → ReaderCategory | FR-004 |
| GET | `/api/reader-categories/{readerCategoryId}` | 查询读者类别 | 系统管理员 | — → ReaderCategory | FR-004 |
| PUT | `/api/reader-categories/{readerCategoryId}` | 修改读者类别 | 系统管理员 | CategoryInput → ReaderCategory | FR-004 |
| DELETE | `/api/reader-categories/{readerCategoryId}` | 删除读者类别 | 系统管理员 | — → Ack | FR-004 |
| GET | `/api/readers` | 读者资料列表 | 系统管理员 | — → ReaderPage | FR-005 |
| POST | `/api/readers` | 新增读者资料 | 系统管理员 | ReaderInput → Reader | FR-005 |
| GET | `/api/readers/{readerId}` | 查询读者资料 | 系统管理员 | — → Reader | FR-005 |
| PUT | `/api/readers/{readerId}` | 修改读者资料 | 系统管理员 | ReaderInput → Reader | FR-005 |
| DELETE | `/api/readers/{readerId}` | 删除读者资料 | 系统管理员 | — → Ack | FR-005 |
| GET | `/api/loans` | 本人借阅列表 | 读者，仅本人 | — → LoanPage | FR-006 BR-001 |
| POST | `/api/loans` | 本人借书 | 读者，仅本人 | BorrowRequest → ActiveLoan | FR-006 BR-001 BR-003 |
| GET | `/api/loans/{loanId}` | 本人借阅详情 | 读者，仅本人 | — → Loan | FR-006 BR-001 |
| POST | `/api/loans/{loanId}/return` | 本人归还 | 读者，仅本人 | — → ReturnedLoan | FR-006 BR-001 BR-003 |
| DELETE | `/api/loans/{loanId}` | 撤销本人误借 | 读者，仅本人 | — → CancelledLoan | FR-006 BR-001 BR-003 |
| GET | `/api/admin/loans` | 全体借阅记录查询 | 系统管理员，只读 | — → LoanPage | FR-006 FR-007 BR-001 |
| GET | `/api/admin/loans/{loanId}` | 全体借阅记录详情 | 系统管理员，只读 | — → Loan | FR-006 FR-007 BR-001 |

## 4. 联调与业务示例

### 4.1 已验证的健康检查

```http
GET /api/health HTTP/1.1
Host: 127.0.0.1:18080
Accept: application/json
```

连通时返回 200 和 `{"database":"up","status":"ok"}`。服务端可达但数据库探测失败时返回 503，错误码为 `DB_UNAVAILABLE`。无 HTTP 响应时客户端显示服务未连接，数据库仍为“未验证”。健康检查只验证连接和只读查询，不证明所有表已存在或业务功能已实现。

### 4.2 待实现的书目和借阅流程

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
