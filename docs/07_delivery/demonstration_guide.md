# 图书管理系统现场演示

**建议 8 分钟。** 用一个新恢复的副本完成借阅与历史核对。报告第 19 页的全局 ER 图和第 30 页的两次借阅实例可用于解释结果。

## 打开程序前

按[恢复说明](database_restore_guide.md)在本机选择一个未使用的演示库名，例如 `LibrarySystem_R5_QA_Demo01`。修改解压副本的 `可运行程序/config/server.json`，确认数据库名指向这个副本。不要把验证过程中的数据写到制作方的正式库。确认[启动和停止入口](deployment_guide.md)均可用。请在投影前查看根目录 `00_演示账户及密码.txt`，关掉两份账户文本和《程序使用说明》首页，避免投影密码、私人路径和数据库连接明细。

## 推荐现场顺序

| 时间 | 实际操作 | 让老师看到的结果 |
| --- | --- | --- |
| 0:00–0:40 | 双击“启动程序.bat”。用管理员 `librarian` 登录，指出左侧菜单和连接状态 | 管理入口齐全，借阅记录查询标为只读 |
| 0:40–1:45 | 新增一个未用的图书类别“校史选读”。打开图书管理，新建演示书目“校园口述史选编”，从下拉框选择刚建的类别，ISBN 留空，暂不加副本 | 列表显示类别名称。书目可以先存在，库存为 0 |
| 1:45–2:30 | 选中书目进入馆藏副本，新增 2 册，填架位“东区 A-03”。先预览再提交。尝试删除已关联的图书类别 | 预览时库存不变，提交后 2 册可借，副本号各自不同，关联删除被拒绝 |
| 2:30–3:15 | 在读者类别查看“本科生”和“访学人员”的额度与借期。打开读者管理，新建一个虚构读者，用未占用且含前导零的编号，从下拉框选类别，并设置临时演示密码 | 类别名称和编号正常显示，建档与开户同时完成。记录资料时请避免使用真实学生信息 |
| 3:15–4:20 | 管理员退出。新读者用刚才的编号和密码登录。也可用现成的 `20260001`。搜索新书，点击“借阅此书”并确认 | 读者菜单无管理员入口。可借数从 2 变为 1，当前借阅显示副本号、借期和应还日 |
| 4:20–5:15 | 选择当前记录，确认“归还图书”，刷新库存。再借一次，立即操作“撤销误借” | 两次终态分别为已归还和已撤销，库存先回到 2，再从 1 回到 2。撤销只允许本人在借出后 10 分钟内办理 |
| 5:15–6:10 | 在“历史借阅”按书名检查两笔记录。退出后用满额账户 `20260002` 登录，尝试再借有库存的书 | 额度限制独立于库存，未增加新借阅。借出、归还、撤销和查询对应借阅模块的增、改、逻辑删、查 |
| 6:10–7:10 | 重新登录管理员，按读者或书名查询明细。更改演示书名，再查借阅历史，尝试删除已有历史的副本 | 书名动态更新，旧类别快照、借期及应还日保持不变，历史副本受保护 |
| 7:10–8:00 | 指出 SQL 查询与 GUI 的对应关系，退出、关窗、停服。如有时间重启后再次筛选该书 | 两笔历史持久保存，副本全部可借，关闭客户端后还需单独停服 |

## 现场核对 SQL

在数据库工具中先选中刚才的演示库。查询只读。若修改过书名，请同步替换第一个查询的筛选值。第二个查询正常应返回零行。

```sql
SELECT DB_NAME() AS CurrentDatabase;
SELECT b.Title, v.TotalCopies, v.AvailableCopies,
       c.CopyID, l.LoanStatus, l.ReaderCategorySnapshot, l.BorrowPeriodDaysSnapshot,
       l.BorrowedAt, l.DueAt, l.ReturnedAt, l.CancelledAt
FROM dbo.Books AS b
JOIN dbo.BookInventory AS v ON v.BookID=b.BookID
JOIN dbo.BookCopies AS c ON c.BookID=b.BookID
LEFT JOIN dbo.Loans AS l ON l.CopyID=c.CopyID
WHERE b.Title=N'校园口述史选编'
ORDER BY l.LoanID DESC;

SELECT c.CopyID, c.IsBorrowed, SUM(CASE WHEN l.LoanID IS NULL THEN 0 ELSE 1 END) AS ActiveLoans
FROM dbo.BookCopies AS c
LEFT JOIN dbo.Loans AS l ON l.CopyID=c.CopyID AND l.LoanStatus='BORROWED'
GROUP BY c.CopyID,c.IsBorrowed
HAVING SUM(CASE WHEN l.LoanID IS NULL THEN 0 ELSE 1 END)<>CONVERT(int,c.IsBorrowed);
```

## 讲台上常见情况

- **时间仅剩三分钟。** 直接用 `20260001` 搜《呐喊》，演示借一次归还、再借一次撤销，然后以管理员查询记录。初始 3 册可借，《围城》两册均借出，可对照无库存场景。
- **书名或编号冲突。** 换一个尚未使用的值。不要删除前次演练留下的历史。如果创建类别后下拉列表仍旧，重新打开表单，确认操作已成功提交。
- **停在登录页或无法启动。** 核对服务、驱动、库名和端口。若展示环境临时失效，明确指出故障，使用[实测截图和日志](../06_testing/evidence/r5/qa/named/results.md)解释原运行结果，现场演示另行复测。
- **重复点击后不确定是否成功。** 先刷新列表或历史，确认事务结果后再操作。不要连续提交同一借阅。
