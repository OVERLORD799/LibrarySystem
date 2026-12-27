-- 仅限本项目仅完成结构与管理员预置的测试库。全部为虚构资料，账户禁用，不写入任何密码。
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;

IF (DB_NAME() NOT IN (N'LibrarySystem_Dev',N'LibrarySystem_Test_Integration',N'LibrarySystem_Test_R5_Activation',
        N'LibrarySystem_Test_Books',N'LibrarySystem_Test_Readers',N'LibrarySystem_Test_Loans',N'LibrarySystem_Test_BusinessE2E')
    AND DB_NAME() NOT LIKE N'LibrarySystem[_]Test[_]R2B[_]Regression%') OR NOT EXISTS (
    SELECT 1 FROM sys.extended_properties WHERE class = 0 AND name = N'LibrarySystemSchema'
        AND CONVERT(nvarchar(32), value) = N'round2a')
    THROW 51002, N'目标名称或结构标识不正确。', 1;
IF EXISTS (SELECT 1 FROM dbo.BookCategories) OR EXISTS (SELECT 1 FROM dbo.Books)
    OR EXISTS (SELECT 1 FROM dbo.BookCopies) OR EXISTS (SELECT 1 FROM dbo.ReaderCategories)
    OR EXISTS (SELECT 1 FROM dbo.Readers) OR (SELECT COUNT(*) FROM dbo.Accounts)<>1
    OR NOT EXISTS (SELECT 1 FROM dbo.Accounts WHERE LoginName=N'demo.admin' AND RoleCode='ADMIN'
                   AND IsEnabled=0 AND PasswordHash IS NULL)
    OR EXISTS (SELECT 1 FROM dbo.Loans)
    OR EXISTS (SELECT 1 FROM sys.identity_columns WHERE last_value IS NOT NULL AND object_id<>OBJECT_ID(N'dbo.Accounts'))
    THROW 51003, N'已有数据或标识列已使用，拒绝重复导入。', 1;

BEGIN TRY
    BEGIN TRANSACTION;
    INSERT dbo.BookCategories (CategoryName) VALUES (N'计算机'), (N'文学'), (N'工程技术');
    INSERT dbo.Books (BookCategoryID, Title, Author, Publisher, ISBN) VALUES
        (1, N'数据库设计入门', N'示例作者甲', N'示例出版社', '9780000000019'),
        (2, N'山海随笔', N'示例作者乙', N'示例出版社', '9780000000026'),
        (3, N'电机控制实验', N'示例作者丙', NULL, NULL),
        (1, N'程序设计习题', N'示例作者丁', NULL, NULL);
    INSERT dbo.BookCopies (BookID, ShelfLocation, IsBorrowed) VALUES
        (1, N'A-01', 0), (1, N'A-01', 1), (1, N'A-02', 0),
        (2, N'B-01', 0), (2, N'B-02', 0), (3, N'C-01', 0),
        (2, N'B-03', 1), (2, N'B-04', 1), (2, N'B-05', 1), (2, N'B-06', 1);

    -- 第四类为独立的并发测试读者，便于在仅余一个名额时竞争不同副本。
    INSERT dbo.ReaderCategories (CategoryName, MaxBorrowCount, BorrowPeriodDays) VALUES
        (N'本科生',5,30),(N'研究生',10,60),(N'教师',20,90),(N'短期访客',1,7);
    INSERT dbo.Readers (ReaderCategoryID, ReaderNumber, DisplayName) VALUES
        (1,N'R001',N'测试读者甲'),(2,N'R002',N'测试读者乙'),
        (3,N'R003',N'测试读者丙'),(4,N'R004',N'测试读者丁');
    -- 仅测试关系，禁止假哈希。正常业务由 auth 处理初始密码，再原子写两表。
    INSERT dbo.Accounts (LoginName,RoleCode,ReaderID)
        SELECT ReaderNumber,'READER',ReaderID FROM dbo.Readers ORDER BY ReaderID;

    -- 虚构的借出时规则。LoanID 1 的读者后来改为本科生。时间为 UTC。
    INSERT dbo.Loans (ReaderID,CopyID,LoanStatus,BorrowedAt,ReturnedAt,CancelledAt,
                      DueAt,ReaderCategorySnapshot,BorrowPeriodDaysSnapshot) VALUES
        (1,1,'RETURNED', '2026-10-01T08:00:00','2026-10-05T09:00:00',NULL,
            '2026-10-08T08:00:00',N'短期访客',7),
        (2,4,'CANCELLED','2026-10-10T10:00:00',NULL,'2026-10-10T10:01:00',
            '2026-12-09T10:00:00',N'研究生',60),
        (3,2,'RETURNED', '2026-10-11T10:00:00','2026-10-13T10:00:00',NULL,
            '2027-01-09T10:00:00',N'教师',90),
        (1,2,'BORROWED','2026-10-14T10:00:00',NULL,NULL,'2026-11-13T10:00:00',N'本科生',30),
        (1,7,'BORROWED','2026-11-01T10:00:00',NULL,NULL,'2026-12-01T10:00:00',N'本科生',30),
        (1,8,'BORROWED','2026-11-01T10:01:00',NULL,NULL,'2026-12-01T10:01:00',N'本科生',30),
        (1,9,'BORROWED','2026-11-01T10:02:00',NULL,NULL,'2026-12-01T10:02:00',N'本科生',30),
        (1,10,'BORROWED','2026-11-01T10:03:00',NULL,NULL,'2026-12-01T10:03:00',N'本科生',30);

    EXEC sys.sp_addextendedproperty @name=N'LibrarySystemFixture', @value=N'round2a-seed';
    IF EXISTS (SELECT 1 FROM dbo.BookCopies c WHERE c.IsBorrowed <>
        CASE WHEN EXISTS (SELECT 1 FROM dbo.Loans l WHERE l.CopyID=c.CopyID
                          AND l.LoanStatus='BORROWED') THEN 1 ELSE 0 END)
        THROW 51004, N'样例副本与在借状态不一致。', 1;
    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
