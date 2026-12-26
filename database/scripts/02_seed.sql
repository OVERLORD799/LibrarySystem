-- 仅限本项目新建的空测试库。全部为虚构资料，账户禁用，不写入任何密码。
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;

IF DB_NAME() NOT LIKE N'LibrarySystem[_]Test[_]%' OR NOT EXISTS (
    SELECT 1 FROM sys.extended_properties WHERE class = 0 AND name = N'LibrarySystemSchema'
        AND CONVERT(nvarchar(32), value) = N'round1')
    THROW 51002, N'不是本轮专用测试库。', 1;
IF EXISTS (SELECT 1 FROM dbo.BookCategories) OR EXISTS (SELECT 1 FROM dbo.Books)
    OR EXISTS (SELECT 1 FROM dbo.BookCopies) OR EXISTS (SELECT 1 FROM dbo.ReaderCategories)
    OR EXISTS (SELECT 1 FROM dbo.Readers) OR EXISTS (SELECT 1 FROM dbo.Accounts)
    OR EXISTS (SELECT 1 FROM dbo.Loans)
    OR EXISTS (SELECT 1 FROM sys.identity_columns WHERE last_value IS NOT NULL)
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
        (2, N'B-01', 0), (2, N'B-02', 0), (3, N'C-01', 0);

    INSERT dbo.ReaderCategories (CategoryName) VALUES (N'本科生'), (N'研究生'), (N'教职工');
    INSERT dbo.Readers (ReaderCategoryID, ReaderNumber, DisplayName) VALUES
        (1, N'R001', N'测试读者甲'), (2, N'R002', N'测试读者乙'), (3, N'R003', N'测试读者丙');
    INSERT dbo.Accounts (LoginName, RoleCode, ReaderID) VALUES
        (N'demo.admin', 'ADMIN', NULL), (N'demo.reader1', 'READER', 1),
        (N'demo.reader2', 'READER', 2), (N'demo.reader3', 'READER', 3);

    INSERT dbo.Loans (ReaderID, CopyID, LoanStatus, BorrowedAt, ReturnedAt, CancelledAt) VALUES
        (1, 1, 'RETURNED',  '2026-10-01T08:00:00', '2026-10-09T09:00:00', NULL),
        (2, 4, 'CANCELLED', '2026-10-10T10:00:00', NULL, '2026-10-10T10:01:00'),
        (3, 2, 'RETURNED',  '2026-10-11T10:00:00', '2026-10-13T10:00:00', NULL),
        (1, 2, 'BORROWED',  '2026-10-14T10:00:00', NULL, NULL);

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
