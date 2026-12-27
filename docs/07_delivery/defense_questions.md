# 图书管理系统答辩问题

先用一句话回答，再指向相应的表、约束或操作。演示时建议打开[报告第 19 页全局 ER 图](../06_testing/evidence/r5/preview/report-19.png)和[第 28 页借阅事务](../06_testing/evidence/r5/preview/report-28.png)。

## 一　系统划分

**1. 为什么前后端要分开？**

管理员和读者使用同一个 Qt 客户端，服务端掌握权限、借阅时间和数据库连接。两名读者同时操作时，服务端在同一套规则下分配副本。即使绕过按钮直接发请求，仍需通过服务端校验。见[客户端网络层](../../src/client/api_client.cpp)与[服务入口](../../src/server/main.cpp)。

**2. 三层各自负责什么？**

Handler 把 HTTP 输入解析成业务对象，Service 依据身份和规则作出判断，SqlStore 用 ODBC 执行参数化 SQL。构造时向服务传入 Store 接口，就能在单元测试中独立验证规则。可沿[借阅处理器](../../src/server/loans/loan_handler.cpp)、[服务](../../src/server/loans/loan_service.cpp)、[数据存取](../../src/server/loans/sql_loan_store.cpp)讲解。

**3. 为什么选 Qt Widgets？**

课程场景需要 Windows 桌面表格、录入弹窗、键盘操作和原生文件选择。Designer 描述表单，QSS 统一样式，Qt Network 异步请求，页面无需持有数据库连接。见[列表窗体](../../src/client/list_page.ui)和[异步业务接口](../../src/client/business_api.cpp)。

**4. 为什么选 SQL Server Express 2022？**

本地单实例足以演示七张表的参照完整性、事务隔离、锁、过滤索引和完整备份恢复。Windows 集成身份使服务配置无需存 SQL 口令。可展示[配置样例](../../config/release.example.json)和[完整备份检查](../06_testing/evidence/r5/database/backup.txt)。

**5. HTTP、REST 与动作接口怎样配合？**

本机 HTTP/1.1 传输 JSON。书目通过资源路径和 GET、POST、PUT、DELETE 管理。归还用 `POST /api/loans/{loanId}/return` 表达动作，撤销用同一笔借阅上的 DELETE 请求表示逻辑撤销。36 项操作的权限和字段见[OpenAPI](../04_interfaces/openapi.yaml)。

**6. 为什么只编辑配置就能连接另一份恢复库？**

[配置解析](../../src/server/infra/config.cpp)在启动时读取实例、库名、驱动和超时，客户端只接收端口。运行者的 Windows 身份仍需对恢复库有权限。发布启动时[预检](../../src/server/infra/odbc_health_store.cpp)还核对表、关键列、视图和权限。

## 二　数据建模

**7. 书目与实体副本为什么要分开？**

三册《呐喊》具有相同书目信息，但可以位于不同架位且借出状态不同。书名、作者等只存一份，每册单独编号。借阅外键指向实际副本，归还才能释放原册。见[数据字典](../03_database/data_dictionary.md)。

**8. 实体间联系如何确定？**

从“谁可以在什么时候借哪一册”出发，读者和副本都可在不同时间关联多笔借阅，一笔借阅只对应一个读者和一个副本。借阅还有状态与时间属性，所以独立建表。类别和资料、书目和副本均是一对多。见[全局模型](../06_testing/evidence/r5/preview/report-19.png)。

**9. 主键、外键和候选键如何选？**

ReaderID 是稳定的内部键，ReaderNumber 是可修改的业务候选键。借阅用 ReaderID 作外键，改号无需改历史。ISBN 可以为空，只对已填写的值要求唯一，不能视为全部书目的候选键。见[建表脚本](../../database/scripts/01_schema.sql)。

**10. 为什么 ReaderNumber 用字符串？**

编号可能含前导零，转成整数会改变业务身份。资料和登录名同步，内外键各自承担关联与登录用途。对照[读者存取](../../src/server/readers/sql_reader_store.cpp)和[改号回归](../06_testing/evidence/r5/replay/readers.txt)。

**11. 规范化如何分析？**

例如类别键决定类别名和借期，读者键决定读者资料和所属类别。若每位读者重复保存当前类别规则，就会产生传递依赖和更新异常。系统单列类别表。借阅的历史快照与确定的应还时刻需要另作依赖分析，不能只凭存在单列主键就断言所有关系均满足第三范式。见[函数依赖分析](../06_testing/evidence/r5/preview/report-21.png)。

**12. 哪些信息按历史固定，哪些动态关联？**

借书时记录读者类别名、借期和 DueAt，使规则调整不会改动旧承诺。书名、图书类别和读者姓名按当前实体关联，纠错后旧记录也显示新名称。状态为在借且当前时刻超过 DueAt 才算当前逾期。见[借阅查询](../../src/server/loans/sql_loan_store.cpp)。

**13. 怎样看待冗余？**

DueAt 可由借出时刻和借期计算，保存后便于直接查询，用 CHECK 强制两者相等。副本 IsBorrowed 与在借记录相关，跨表一致性依靠同事务写入、活动副本唯一索引和反向核查。单表约束无法独自保证两个表永远一致。见[结构](../../database/scripts/01_schema.sql)、[复核脚本](../../tests/release_postflight.ps1)。

**14. 索引怎样服务业务？**

`IX_BookCopies_Allocation` 按书目、借出标记和副本键支持选册。`IX_Loans_ActiveReader` 仅含在借记录，便于按人计算额度。`UX_Loans_ActiveCopy` 防止同一册同时在借两次。索引也增加写入维护成本，因此按访问路径设计。见[物理设计](../03_database/physical_design.md)。

**15. 视图和触发器分别解决什么？**

`BookInventory` 聚合每本书的总册数和可借数，保留零库存书目，客户端无需自行统计。历史保护触发器限制删除、终态再改以及关键历史字段改写。它们都定义在[结构脚本](../../database/scripts/01_schema.sql)。

**16. 为什么有关联时不能随意删除？**

使用 NO ACTION 外键，类别正在被书目或读者引用时拒绝删除。归还或撤销的记录仍引用副本和读者，物理删除会破坏历史归属。无历史读者则可以在同一事务内删除账户与资料。见[读者删除](../../src/server/readers/sql_reader_store.cpp)。

## 三　事务与并发

**17. 如何防止两个人拿到最后一册？**

[claimOneCopy](../../src/server/loans/sql_loan_store.cpp) 用更新锁选择可借副本并在同一条更新中占用和回取编号。另一事务等待后重新看到已提交状态，不能占用同一册。过滤唯一索引兜底。实测一次成功，另一次库存冲突，见[锁竞争记录](../06_testing/evidence/r5/replay/loans.txt)。

**18. 同一个人同时借两种书，还能超额度吗？**

先按 ReaderID 加更新并持有到事务结束的锁，再获取规则并统计 BORROWED。不同书目也要经过同一读者键，因此后一个请求看得到前一个已占用的额度。调低上限仅限制后续新借。见[借阅服务](../../src/server/loans/loan_service.cpp)。

**19. 归还和撤销同时发生怎么办？**

两条路径都先锁读者和本人的借阅，要求初态为 BORROWED。先提交的请求写入终态和对应时间，释放原副本。后到者得到状态冲突。两种先后顺序都在[独立竞争测试](../../tests/release/contention.ps1)中验证。

**20. 撤销为什么是逻辑删除？**

课程要求能纠正误借，历史还要可审计。DELETE 将状态改成 CANCELLED 并释放副本，读者默认列表隐藏撤销记录，历史可查。等锁后再读可信 UTC，差值 600000 毫秒允许，600001 拒绝。见[时间边界和等锁测试](../06_testing/evidence/r5/replay/loans.txt)。

**21. 原子性如何证明？**

选册与插入借阅共用同一连接。回滚时二者一起撤销。测试在第二步写入后主动引发错误，以序列确认已触发，再同时检查 HTTP、借阅行及库存。开户、归还和批量也有对应故障用例。见[QA 见证](../06_testing/evidence/r5/qa/final/api.txt)。

**22. 什么情况下不能立刻重试？**

提交期间连接断开会使客户端无法判断是否已经提交。此时应重新查询记录和库存，不能将未收到确认直接当成已回滚。见[事务提交和异常处理](../../src/server/infra/odbc.cpp)。

**23. 多表开户有哪些隐患？**

读者资料和账户必须同时存在且唯一。服务先做耗时哈希，再在写事务中复核条件，插入资料取得真实 ReaderID，绑定到新账户。改号保留原键和密码编码，提交后撤销旧会话。见[读者服务](../../src/server/readers/reader_service.cpp)和[事务实现](../../src/server/readers/sql_reader_store.cpp)。

**24. ODBC 参数化查询怎样处理中文和空值？**

SQL 语句使用参数占位符，按类型绑定整数、宽字符串和时间。可空值通过指示长度标记传 SQL NULL。搜索词是数据，排序与查询片段必须由服务端确定。见[Statement 参数绑定](../../src/server/infra/odbc.cpp)。

## 四　认证与交付

**25. 凭据如何保存和迁移？**

[密码模块](../../src/server/auth/password_hasher.cpp)通过 libsodium 生成带独立盐和成本的 Argon2id 编码。登录时验证编码。正式备份包含虚构账户的认证数据，登录所用的三个演示账户见课程材料根目录 `00_演示账户及密码.txt`。它们只用于本次离线演示。恢复机无需原开发用户的 DPAPI 文件。见[演示账户生成](../../tools/release_database/credentials.ps1)。

**26. Token 的生命周期是什么？**

[会话注册表](../../src/server/auth/session_registry.cpp)签发 32 字节随机值，内存保存身份与版本，固定两小时后失效。受保护操作复核当前账户。主动退出直接撤销内存会话，数据库暂时不可用也能注销。服务重启使旧会话失效。见[身份服务](../../src/server/auth/auth_service.cpp)。

**27. 停借和禁止登录的区别是什么？**

IsActive 控制能否新增借阅，停借者仍须能还书和查历史。IsEnabled 控制账户登录和身份复核。分别对应[借阅规则](../../src/server/loans/loan_service.cpp)与[账户认证](../../src/server/auth/auth_service.cpp)。

**28. 为什么预览成功后还要再次校验？**

管理员浏览 CSV 时，关联书目可能被其他操作改变。预览只读，提交重新核查每条记录并以单一事务写入，总数量限制为 1 至 1000 册。批次正文上限 640 KiB，普通请求 16 KiB。见[批量服务](../../src/server/books/book_service.cpp)、[正文限制](../../src/server/infra/body_limits.hpp)。

**29. 如何证明交付的数据库可恢复？**

完整备份使用 COPY_ONLY 和 CHECKSUM，先核对头、逻辑文件、校验和，再实际 RESTORE 到一个新库。执行 DBCC CHECKDB、结构核对、逐表双向差集和跨表检查。最后让真实程序连接副本借还并重启验证。见[恢复脚本](../../tools/release_database/restore.ps1)和[恢复实测](../06_testing/evidence/r5/database/restore.txt)。
