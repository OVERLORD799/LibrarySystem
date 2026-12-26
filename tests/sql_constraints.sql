-- ODBC integration tests. All edits in this batch roll back.
SET NOCOUNT ON;
SET XACT_ABORT OFF;
SET ARITHABORT ON;
SET QUOTED_IDENTIFIER ON;
IF DB_NAME() NOT LIKE N'LibrarySystem[_]Test[_]%' OR NOT EXISTS (
    SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemSchema'
    AND CONVERT(nvarchar(32), value)=N'round1')
    THROW 51100, 'Wrong integration database', 1;

-- 仅测试固定语句，不拼接外部输入。每例必须触发预期的 SQL Server 约束错误。
DECLARE @cases TABLE (ID int IDENTITY, Label nvarchar(60), Expected int, Example nvarchar(500));
INSERT @cases (Label,Expected,Example) VALUES
(N'重复在借',2601,N'INSERT dbo.Loans(ReaderID,CopyID) VALUES (2,2)'),
(N'撤销时间缺失',547,N'UPDATE dbo.Loans SET LoanStatus=''CANCELLED'' WHERE LoanID=4'),
(N'归还早于借出',547,N'UPDATE dbo.Loans SET ReturnedAt=''2026-01-01'' WHERE LoanID=1'),
(N'删除被引用类别',547,N'DELETE dbo.BookCategories WHERE BookCategoryID=1'),
(N'删除含历史借阅的副本',547,N'DELETE dbo.BookCopies WHERE CopyID=1'),
(N'非法 ISBN',547,N'UPDATE dbo.Books SET ISBN=''invalid'' WHERE BookID=3'),
(N'重复 ISBN',2601,N'UPDATE dbo.Books SET ISBN=(SELECT ISBN FROM dbo.Books WHERE BookID=1) WHERE BookID=2'),
(N'读者重复绑定',2601,N'UPDATE dbo.Accounts SET ReaderID=1 WHERE ReaderID=2'),
(N'管理员绑定读者',547,N'UPDATE dbo.Accounts SET RoleCode=''ADMIN'' WHERE ReaderID=3'),
(N'启用空凭据',547,N'UPDATE dbo.Accounts SET IsEnabled=1 WHERE ReaderID=1'),
(N'同名图书类别',2627,N'UPDATE dbo.BookCategories SET CategoryName=N''文学'' WHERE BookCategoryID=1'),
(N'借阅同时有两个终态时间',547,N'UPDATE dbo.Loans SET CancelledAt=ReturnedAt WHERE LoanID=1');

BEGIN TRANSACTION;
BEGIN TRY
    IF NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=1 AND TotalCopies=3 AND AvailableCopies=2)
        OR NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=4 AND TotalCopies=0 AND AvailableCopies=0)
        THROW 51101, 'Inventory including zero copies was incorrect', 1;

    DECLARE @n int=1, @sql nvarchar(500), @expected int, @label nvarchar(60);
    WHILE @n <= (SELECT COUNT(*) FROM @cases)
    BEGIN
        SELECT @sql=Example, @expected=Expected, @label=Label FROM @cases WHERE ID=@n;
        BEGIN TRY
            EXEC sys.sp_executesql @sql;
            THROW 51102, @label, 1;
        END TRY
        BEGIN CATCH
            IF ERROR_NUMBER() <> @expected THROW;
        END CATCH;
        SET @n += 1;
    END;

    INSERT dbo.BookCopies (BookID,ShelfLocation) VALUES (4,N'X'),(4,N'Y');
    IF NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=4 AND AvailableCopies=2)
        THROW 51103, 'Batch stock check failed', 1;
    UPDATE dbo.BookCategories SET CategoryName=N'临时类别' WHERE BookCategoryID=1;
    IF (SELECT COUNT(*) FROM dbo.Books b JOIN dbo.BookCategories k ON k.BookCategoryID=b.BookCategoryID
        WHERE k.CategoryName=N'临时类别') <> 2
        THROW 51104, 'Category lookup check failed', 1;
    -- 仅用测试读者的原始在借记录验证逻辑撤销和释放；回滚后仍为在借。
    UPDATE dbo.Loans SET LoanStatus='CANCELLED',CancelledAt=SYSUTCDATETIME()
        WHERE LoanID=4 AND ReaderID=1 AND LoanStatus='BORROWED';
    IF @@ROWCOUNT<>1 THROW 51105, 'Cancellation predicate failed', 1;
    UPDATE dbo.BookCopies SET IsBorrowed=0 WHERE CopyID=2 AND IsBorrowed=1;
    IF @@ROWCOUNT<>1 OR NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=1 AND AvailableCopies=3)
        THROW 51106, 'Cancellation did not release original copy', 1;
    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

-- 模拟占用成功、写借阅失败，必须在同一连接上回滚占用。
SET XACT_ABORT ON;
BEGIN TRY
    BEGIN TRANSACTION;
    UPDATE dbo.BookCopies SET IsBorrowed=1 WHERE CopyID=6 AND IsBorrowed=0;
    IF @@ROWCOUNT <> 1 THROW 51107, 'Test copy is not available', 1;
    INSERT dbo.Loans (ReaderID,CopyID) VALUES (-1,6);
    THROW 51108, 'Nonexistent reader was accepted', 1;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    IF ERROR_NUMBER() <> 547 THROW;
END CATCH;
IF NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=3 AND AvailableCopies=1)
    OR EXISTS (SELECT 1 FROM dbo.Loans WHERE CopyID=6 AND LoanStatus='BORROWED')
    THROW 51109, 'Rollback did not restore availability', 1;
SELECT 'PASS' AS ConstraintsAndRollback;
