-- 在 install.ps1 的单连接外层事务内执行。@p0 至 @p10 仅绑定 Argon2id 编码。
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET ARITHABORT ON;
SET QUOTED_IDENTIFIER ON;
IF DB_NAME()<>N'LibrarySystem' OR @@TRANCOUNT<>1 OR NOT EXISTS (
    SELECT 1 FROM sys.database_recovery_status
    WHERE database_id=DB_ID() AND database_guid=TRY_CONVERT(uniqueidentifier,SESSION_CONTEXT(N'LibrarySystemFreshR5')))
    OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemSchema'
                   AND CONVERT(nvarchar(32),value)=N'round2a')
    OR EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0
               AND name IN (N'LibrarySystemRelease',N'LibrarySystemFixture'))
    OR COL_LENGTH(N'dbo.Accounts',N'AccountVersion') IS NOT NULL
    OR EXISTS (SELECT 1 FROM dbo.Accounts) OR EXISTS (SELECT 1 FROM dbo.Readers)
    OR EXISTS (SELECT 1 FROM dbo.ReaderCategories) OR EXISTS (SELECT 1 FROM dbo.BookCategories)
    OR EXISTS (SELECT 1 FROM dbo.Books) OR EXISTS (SELECT 1 FROM dbo.BookCopies) OR EXISTS (SELECT 1 FROM dbo.Loans)
    THROW 51500, N'仅允许在本次新建的空白课程库内初始化一次。', 1;

-- 与 05_auth_environment 的最终结构一致。此库不引入测试读者和开发账户。
ALTER TABLE dbo.Accounts ADD AccountVersion rowversion NOT NULL;
INSERT dbo.Accounts(LoginName,RoleCode) VALUES(N'librarian','ADMIN');
UPDATE dbo.Accounts SET PasswordHash=@p0,IsEnabled=1
WHERE AccountID=1 AND LoginName=N'librarian' AND RoleCode='ADMIN' AND ReaderID IS NULL
      AND PasswordHash IS NULL AND IsEnabled=0;
IF @@ROWCOUNT<>1 THROW 51501, N'预置管理员身份校验失败。', 1;

INSERT dbo.ReaderCategories(CategoryName,MaxBorrowCount,BorrowPeriodDays)
VALUES(N'本科生',5,30),(N'研究生',8,45),(N'访学人员',3,14);

-- 姓名与编号均为演示虚构。十位读者一人一账户，仅交接管理员和前两位读者的独立凭据。
DECLARE @people TABLE (num nvarchar(32) PRIMARY KEY, who nvarchar(80), kind nvarchar(60), digest varchar(255));
INSERT @people VALUES
    (N'20260001',N'苏晴川',N'本科生',@p1), (N'20260002',N'陈思远',N'访学人员',@p2),
    (N'20260003',N'林若竹',N'研究生',@p3), (N'20260004',N'周明澈',N'本科生',@p4),
    (N'20260005',N'顾晓棠',N'本科生',@p5), (N'20260006',N'闻嘉树',N'研究生',@p6),
    (N'20260007',N'郑予安',N'本科生',@p7), (N'20260008',N'何沐言',N'研究生',@p8),
    (N'20260009',N'许知遥',N'访学人员',@p9),(N'20260010',N'叶清和',N'访学人员',@p10);
INSERT dbo.Readers(ReaderNumber,DisplayName,ReaderCategoryID,IsActive)
SELECT p.num,p.who,c.ReaderCategoryID,IIF(p.num=N'20260010',0,1)
FROM @people p JOIN dbo.ReaderCategories c ON c.CategoryName=p.kind ORDER BY p.num;
INSERT dbo.Accounts(LoginName,RoleCode,ReaderID,PasswordHash,IsEnabled)
SELECT p.num,'READER',r.ReaderID,p.digest,1
FROM @people p JOIN dbo.Readers r ON r.ReaderNumber=p.num ORDER BY p.num;
IF @@ROWCOUNT<>10 THROW 51502, N'读者账户绑定数不符。', 1;

INSERT dbo.BookCategories(CategoryName)
VALUES(N'现代文学'),(N'古典文学'),(N'外国文学'),(N'历史地理'),
      (N'哲学与社会'),(N'自然科学'),(N'科幻文学'),(N'计算机技术');

-- 仅已核对的版本填写出版社或 ISBN，无版本依据的可空项不推测。
DECLARE @catalog TABLE (seq int PRIMARY KEY, kind nvarchar(60), title nvarchar(200),
                        author nvarchar(120), publisher nvarchar(120), isbn varchar(13));
INSERT @catalog VALUES
    ( 1,N'现代文学',N'呐喊',N'鲁迅',N'人民文学出版社','9787020110247'),
    ( 2,N'现代文学',N'围城',N'钱锺书',N'人民文学出版社','9787020024759'),
    ( 3,N'现代文学',N'骆驼祥子',N'老舍',NULL,NULL),
    ( 4,N'古典文学',N'西游记',N'吴承恩',NULL,NULL),
    ( 5,N'古典文学',N'三国演义',N'罗贯中',NULL,NULL),
    ( 6,N'古典文学',N'聊斋志异',N'蒲松龄',NULL,NULL),
    ( 7,N'外国文学',N'傲慢与偏见',N'简·奥斯汀',NULL,NULL),
    ( 8,N'外国文学',N'老人与海',N'欧内斯特·海明威',NULL,NULL),
    ( 9,N'外国文学',N'小王子',N'安托万·德·圣埃克苏佩里',NULL,NULL),
    (10,N'历史地理',N'史记',N'司马迁',NULL,NULL),
    (11,N'历史地理',N'万历十五年',N'黄仁宇',N'中华书局','9787101101621'),
    (12,N'历史地理',N'徐霞客游记',N'徐霞客',NULL,NULL),
    (13,N'哲学与社会',N'乡土中国',N'费孝通',NULL,NULL),
    (14,N'哲学与社会',N'中国哲学简史',N'冯友兰',NULL,NULL),
    (15,N'哲学与社会',N'理想国',N'柏拉图',NULL,NULL),
    (16,N'自然科学',N'时间简史',N'斯蒂芬·霍金',NULL,NULL),
    (17,N'自然科学',N'昆虫记',N'让-亨利·法布尔',NULL,NULL),
    (18,N'自然科学',N'物种起源',N'查尔斯·达尔文',NULL,NULL),
    (19,N'科幻文学',N'三体',N'刘慈欣',N'重庆出版社','9787536692930'),
    (20,N'科幻文学',N'海底两万里',N'儒勒·凡尔纳',NULL,NULL),
    (21,N'科幻文学',N'时间机器',N'赫伯特·乔治·威尔斯',NULL,NULL),
    (22,N'计算机技术',N'数据库系统概论（第5版）',N'王珊、萨师煊',N'高等教育出版社','9787040406641'),
    (23,N'计算机技术',N'C程序设计（第5版）',N'谭浩强',N'清华大学出版社',NULL),
    (24,N'计算机技术',N'计算机网络（第8版）',N'谢希仁',N'电子工业出版社','9787121411748');
INSERT dbo.Books(BookCategoryID,Title,Author,Publisher,ISBN)
SELECT c.BookCategoryID,b.title,b.author,b.publisher,b.isbn
FROM @catalog b JOIN dbo.BookCategories c ON c.CategoryName=b.kind ORDER BY b.seq;
IF @@ROWCOUNT<>24 OR EXISTS (SELECT 1 FROM dbo.Books b JOIN @catalog t ON b.BookID=t.seq WHERE b.Title<>t.title)
    THROW 51503, N'书目映射与演示目录不符。', 1;

INSERT dbo.BookCopies(BookID,ShelfLocation)
SELECT b.BookID, CONCAT(IIF(b.BookCategoryID<=4,N'二楼 ',N'三楼 '),CHAR(64+b.BookCategoryID),
                        N' 区 ',RIGHT(CONCAT('0',b.BookID),2),N' 架 ',c.n,N' 层')
FROM dbo.Books b CROSS JOIN (VALUES(1),(2),(3)) c(n)
WHERE c.n<=2 OR b.BookID%3=1 ORDER BY b.BookID,c.n;
IF @@ROWCOUNT<>56 THROW 51504, N'馆藏册数不符。', 1;

-- 以安装时的 UTC 为基准。先借出的《围城》第一册仍在借，下一位读者分配第二册。
DECLARE @now datetime2(3)=SYSUTCDATETIME();
DECLARE @events TABLE (reader nvarchar(32), book int, copyNo int, daysAgo int, state varchar(9), minutesHeld int);
INSERT @events VALUES
    (N'20260001',13,1,71,'RETURNED',11520),
    (N'20260003',10,1,65,'RETURNED',17280),
    (N'20260006',22,1,60,'RETURNED',10080),
    (N'20260007',16,1,55,'CANCELLED',2),
    (N'20260001',19,1,50,'RETURNED',14400),
    (N'20260004', 5,1,41,'BORROWED',NULL),
    (N'20260008',24,1,32,'RETURNED',17280),
    (N'20260001',11,1,16,'CANCELLED',4),
    (N'20260002', 2,1,10,'BORROWED',NULL),
    (N'20260003', 2,2, 7,'BORROWED',NULL),
    (N'20260002', 3,1, 6,'BORROWED',NULL),
    (N'20260005', 7,1, 4,'BORROWED',NULL),
    (N'20260002', 4,1, 2,'BORROWED',NULL);
;WITH copies AS (
    SELECT BookID,CopyID,ROW_NUMBER() OVER(PARTITION BY BookID ORDER BY CopyID) AS copyNo FROM dbo.BookCopies
)
INSERT dbo.Loans(ReaderID,CopyID,LoanStatus,BorrowedAt,ReturnedAt,CancelledAt,DueAt,
                 ReaderCategorySnapshot,BorrowPeriodDaysSnapshot)
SELECT r.ReaderID,c.CopyID,e.state,t.startUtc,
       IIF(e.state='RETURNED',DATEADD(minute,e.minutesHeld,t.startUtc),NULL),
       IIF(e.state='CANCELLED',DATEADD(minute,e.minutesHeld,t.startUtc),NULL),
       DATEADD(day,k.BorrowPeriodDays,t.startUtc),k.CategoryName,k.BorrowPeriodDays
FROM @events e JOIN copies c ON c.BookID=e.book AND c.copyNo=e.copyNo
JOIN dbo.Readers r ON r.ReaderNumber=e.reader AND r.IsActive=1
JOIN dbo.ReaderCategories k ON k.ReaderCategoryID=r.ReaderCategoryID
CROSS APPLY (VALUES(DATEADD(day,-e.daysAgo,@now))) t(startUtc)
ORDER BY t.startUtc;
IF @@ROWCOUNT<>13 THROW 51505, N'借阅记录数不符。', 1;

UPDATE c SET IsBorrowed=1 FROM dbo.BookCopies c JOIN dbo.Loans l ON l.CopyID=c.CopyID
WHERE l.LoanStatus='BORROWED';
IF @@ROWCOUNT<>6 THROW 51506, N'在借副本数量不符。', 1;
EXEC sys.sp_updateextendedproperty @name=N'LibrarySystemSchema',@value=N'round2b';
EXEC sys.sp_addextendedproperty @name=N'LibrarySystemRelease',@value=N'course-r5';
