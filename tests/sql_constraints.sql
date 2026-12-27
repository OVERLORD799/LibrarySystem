-- ODBC integration tests. All edits in this batch roll back.
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET ARITHABORT ON;
SET QUOTED_IDENTIFIER ON;
-- 原结构回归库无权写入。业务模式只允许新建的指定库和经过正式激活的样例。
DECLARE @business bit=CASE WHEN DB_NAME()=N'LibrarySystem_Test_BusinessE2E' THEN 1 ELSE 0 END;
IF @business=1 AND (
    NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemSchema'
                AND CONVERT(nvarchar(32),value)=N'round2b')
    OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemFixture'
                   AND CONVERT(nvarchar(32),value)=N'business-businesse2e')
    OR ISNULL(COL_LENGTH(N'dbo.Accounts',N'AccountVersion'),0)<>8
    OR (SELECT COUNT(*) FROM dbo.Accounts WHERE AccountID BETWEEN 1 AND 3 AND IsEnabled=1 AND PasswordHash IS NOT NULL)<>3
    OR (SELECT COUNT(*) FROM dbo.Accounts WHERE AccountID BETWEEN 4 AND 5 AND IsEnabled=0 AND PasswordHash IS NULL)<>2)
    THROW 51100, 'Wrong business database', 1;
IF @business=0 AND (DB_NAME()=N'LibrarySystem_Test_R2B_Regression' OR DB_NAME() NOT LIKE N'LibrarySystem[_]Test[_]R2B[_]Regression%' OR NOT EXISTS (
    SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemSchema'
    AND CONVERT(nvarchar(32), value)=N'round2a')
    OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemFixture'
                   AND CONVERT(nvarchar(32),value)='round2a-seed')
    OR EXISTS (SELECT 1 FROM dbo.Accounts WHERE IsEnabled=1 OR PasswordHash IS NOT NULL))
    THROW 51100, 'Wrong integration database', 1;

-- 仅测试固定语句，不拼接外部输入。每例必须触发预期的 SQL Server 约束错误。
DECLARE @cases TABLE (ID int IDENTITY, Label nvarchar(60), Expected int, Example nvarchar(500));
INSERT @cases (Label,Expected,Example) VALUES
(N'重复在借',2601,N'INSERT dbo.Loans(ReaderID,CopyID,BorrowedAt,DueAt,ReaderCategorySnapshot,BorrowPeriodDaysSnapshot)
 VALUES (2,2,''2026-11-01'',''2026-11-02'',N''测试'',1)'),
(N'撤销时间缺失',547,N'UPDATE dbo.Loans SET LoanStatus=''CANCELLED'' WHERE LoanID=4'),
(N'归还早于借出',547,N'UPDATE dbo.Loans SET ReturnedAt=''2026-01-01'' WHERE LoanID=1'),
(N'删除被引用类别',547,N'DELETE dbo.BookCategories WHERE BookCategoryID=1'),
(N'删除含历史借阅的副本',547,N'DELETE dbo.BookCopies WHERE CopyID=1'),
(N'非法 ISBN',547,N'UPDATE dbo.Books SET ISBN=''invalid'' WHERE BookID=3'),
(N'重复 ISBN',2601,N'UPDATE dbo.Books SET ISBN=(SELECT ISBN FROM dbo.Books WHERE BookID=1) WHERE BookID=2'),
(N'读者重复绑定',2601,N'UPDATE dbo.Accounts SET ReaderID=1 WHERE ReaderID=2'),
(N'管理员绑定读者',547,N'UPDATE dbo.Accounts SET RoleCode=''ADMIN'' WHERE ReaderID=3'),
(N'启用空凭据',547,N'UPDATE dbo.Accounts SET IsEnabled=1 WHERE ReaderID=3'),
(N'同名图书类别',2627,N'UPDATE dbo.BookCategories SET CategoryName=N''文学'' WHERE BookCategoryID=1'),
(N'借阅同时有两个终态时间',547,N'UPDATE dbo.Loans SET CancelledAt=ReturnedAt WHERE LoanID=1'),
(N'主键重复',2627,N'SET IDENTITY_INSERT dbo.Books ON;
  INSERT dbo.Books(BookID,BookCategoryID,Title,Author) VALUES (1,1,N''重复'',N''测试'')'),
(N'删除有副本书目',547,N'DELETE dbo.Books WHERE BookID=1'),
(N'删除读者类别',547,N'DELETE dbo.ReaderCategories WHERE ReaderCategoryID=1'),
(N'已撤销副本不可删',547,N'DELETE dbo.BookCopies WHERE CopyID=4'),
(N'有撤销历史的读者不可删',547,N'DELETE dbo.Accounts WHERE ReaderID=2; DELETE dbo.Readers WHERE ReaderID=2'),
(N'非正数量上限',547,N'UPDATE dbo.ReaderCategories SET MaxBorrowCount=0 WHERE ReaderCategoryID=1'),
(N'非正借期',547,N'UPDATE dbo.ReaderCategories SET BorrowPeriodDays=-1 WHERE ReaderCategoryID=1'),
(N'缺少借期',515,N'UPDATE dbo.ReaderCategories SET BorrowPeriodDays=NULL WHERE ReaderCategoryID=1'),
(N'借期快照为零',547,N'UPDATE dbo.Loans SET BorrowPeriodDaysSnapshot=0,DueAt=BorrowedAt WHERE LoanID=4'),
(N'空类别快照',547,N'UPDATE dbo.Loans SET ReaderCategorySnapshot=N'' '' WHERE LoanID=4'),
(N'应还差一毫秒',547,N'UPDATE dbo.Loans SET DueAt=DATEADD(millisecond,1,DueAt) WHERE LoanID=4'),
(N'缺失应还',515,N'UPDATE dbo.Loans SET DueAt=NULL WHERE LoanID=4'),
(N'撤销超一毫秒',547,N'UPDATE dbo.Loans SET LoanStatus=''CANCELLED'',CancelledAt=DATEADD(millisecond,600001,BorrowedAt) WHERE LoanID=4'),
(N'改写历史快照',51012,N'UPDATE dbo.Loans SET LoanStatus=''RETURNED'',ReturnedAt=BorrowedAt,ReaderCategorySnapshot=N''改写'' WHERE LoanID=4'),
(N'重新打开终态',51012,N'UPDATE dbo.Loans SET LoanStatus=''BORROWED'',CancelledAt=NULL WHERE LoanID=2'),
(N'拒绝物理删除',51012,N'DELETE dbo.Loans WHERE LoanID=2'),
(N'非空白位置',547,N'INSERT dbo.BookCopies(BookID,ShelfLocation) VALUES (1,N''  '')'),
(N'位置超长',2628,N'INSERT dbo.BookCopies(BookID,ShelfLocation) VALUES (1,REPLICATE(N''架'',81))');

DECLARE @n int=1, @sql nvarchar(500), @expected int, @label nvarchar(60);
WHILE @n <= (SELECT COUNT(*) FROM @cases)
BEGIN
    SELECT @sql=Example, @expected=Expected, @label=Label FROM @cases WHERE ID=@n;
    BEGIN TRY
        BEGIN TRANSACTION;
        EXEC sys.sp_executesql @sql;
        THROW 51102, @label, 1;
    END TRY
    BEGIN CATCH
        IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
        IF @label=N'主键重复' SET IDENTITY_INSERT dbo.Books OFF;
        IF ERROR_NUMBER()<>@expected AND NOT (@expected=2628 AND ERROR_NUMBER()=8152) THROW;
    END CATCH;
    SET @n+=1;
END;

BEGIN TRANSACTION;
BEGIN TRY
    IF NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=1 AND TotalCopies=3 AND AvailableCopies=2)
        OR NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=4 AND TotalCopies=0 AND AvailableCopies=0)
        THROW 51101, 'Inventory including zero copies was incorrect', 1;
    IF (SELECT COUNT(*) FROM dbo.Books WHERE ISBN IS NULL)<2 THROW 51110, 'Multiple NULL ISBNs expected', 1;
    INSERT dbo.BookCopies (BookID,ShelfLocation) VALUES (4,N'X'),(4,N'Y');
    IF NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=4 AND AvailableCopies=2)
        THROW 51103, 'Batch stock check failed', 1;
    UPDATE dbo.BookCategories SET CategoryName=N'临时类别' WHERE BookCategoryID=1;
    IF (SELECT COUNT(*) FROM dbo.Books b JOIN dbo.BookCategories k ON k.BookCategoryID=b.BookCategoryID
        WHERE k.CategoryName=N'临时类别' AND (@business=0 OR b.BookID BETWEEN 1 AND 4)) <> 2
        THROW 51104, 'Category lookup check failed', 1;
    -- 仅用测试读者的原始在借记录验证逻辑撤销和释放；回滚后仍为在借。
    UPDATE dbo.Loans SET LoanStatus='CANCELLED',CancelledAt=DATEADD(minute,10,BorrowedAt)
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
    INSERT dbo.Loans (ReaderID,CopyID,BorrowedAt,DueAt,ReaderCategorySnapshot,BorrowPeriodDaysSnapshot)
    VALUES (-1,6,'2026-11-15','2026-11-16',N'测试',1);
    THROW 51108, 'Nonexistent reader was accepted', 1;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    IF ERROR_NUMBER() <> 547 THROW;
END CATCH;
IF NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=3 AND AvailableCopies=1)
    OR EXISTS (SELECT 1 FROM dbo.Loans WHERE CopyID=6 AND LoanStatus='BORROWED')
    THROW 51109, 'Rollback did not restore availability', 1;
-- 边界时间固定，避免从客户端或系统日期推算测试结论。
DECLARE @clock datetime2(3)='2026-11-15T10:00:00';
IF (SELECT COUNT(*) FROM dbo.Loans WHERE LoanStatus='BORROWED' AND DueAt<@clock AND (@business=0 OR LoanID<=8))<>1
    OR NOT EXISTS (SELECT 1 FROM dbo.Loans WHERE LoanID=4 AND LoanStatus='BORROWED' AND DueAt<@clock)
    THROW 51111, 'Unexpected overdue fixture', 1;
IF NOT EXISTS (SELECT 1 FROM dbo.Readers r JOIN dbo.ReaderCategories rc ON r.ReaderCategoryID=rc.ReaderCategoryID
    WHERE r.ReaderID=1 AND rc.MaxBorrowCount=(SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=1 AND LoanStatus='BORROWED'))
    THROW 51112, 'Limit fixture invalid', 1;

BEGIN TRY
    BEGIN TRANSACTION;
    UPDATE dbo.ReaderCategories SET CategoryName=N'新类别名',MaxBorrowCount=2,BorrowPeriodDays=9
        WHERE ReaderCategoryID=1;
    IF NOT EXISTS(SELECT 1 FROM dbo.ReaderCategories rc JOIN dbo.Readers r
        ON r.ReaderCategoryID=rc.ReaderCategoryID WHERE r.ReaderID=1 AND rc.MaxBorrowCount=2
        AND (SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=1 AND LoanStatus='BORROWED')>rc.MaxBorrowCount)
        THROW 51129, 'Lowering the cap changed outstanding loans', 1;
    UPDATE dbo.Readers SET ReaderCategoryID=2,DisplayName=N'新姓名' WHERE ReaderID=1;
    UPDATE dbo.Books SET Title=N'新书名' WHERE BookID=1;
    IF NOT EXISTS (SELECT 1 FROM dbo.Loans l JOIN dbo.Readers r ON r.ReaderID=l.ReaderID
        JOIN dbo.ReaderCategories rc ON rc.ReaderCategoryID=r.ReaderCategoryID
        JOIN dbo.BookCopies c ON c.CopyID=l.CopyID JOIN dbo.Books b ON b.BookID=c.BookID
        WHERE l.LoanID=4 AND l.DueAt='2026-11-13T10:00:00' AND l.ReaderCategorySnapshot=N'本科生'
          AND l.BorrowPeriodDaysSnapshot=30 AND rc.CategoryName=N'研究生' AND r.DisplayName=N'新姓名'
          AND b.Title=N'新书名' AND l.LoanStatus='BORROWED')
        THROW 51113, 'Snapshot or live join drifted', 1;
    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

DECLARE @offset int;
DECLARE @times TABLE (ms int PRIMARY KEY, ok int);
INSERT @times VALUES (599000,1),(600000,1),(600001,0);
WHILE EXISTS(SELECT 1 FROM @times)
BEGIN
    SELECT @offset=MIN(ms) FROM @times;
    BEGIN TRY
        BEGIN TRANSACTION;
        DECLARE @t datetime2(3)=(SELECT DATEADD(millisecond,@offset,BorrowedAt) FROM dbo.Loans WHERE LoanID=4);
        UPDATE dbo.Loans SET LoanStatus='CANCELLED',CancelledAt=@t
            WHERE LoanID=4 AND ReaderID=1 AND LoanStatus='BORROWED'
              AND @t BETWEEN BorrowedAt AND DATEADD(minute,10,BorrowedAt);
        DECLARE @changed int=@@ROWCOUNT;
        IF @changed<>(SELECT ok FROM @times WHERE ms=@offset) THROW 51114, 'Window mismatch', 1;
        IF @changed=1
        BEGIN
            UPDATE dbo.BookCopies SET IsBorrowed=0 WHERE CopyID=2 AND IsBorrowed=1;
            IF @@ROWCOUNT<>1 THROW 51115, 'Release failed', 1;
        END;
        UPDATE dbo.Loans SET LoanStatus='RETURNED',ReturnedAt=@t
            WHERE LoanID=4 AND ReaderID=1 AND LoanStatus='BORROWED';
        IF @@ROWCOUNT<>1-@changed THROW 51116, 'Return eligibility mismatch', 1;
        UPDATE dbo.Loans SET LoanStatus='CANCELLED',CancelledAt=@t WHERE LoanID=4 AND LoanStatus='BORROWED';
        IF @@ROWCOUNT<>0 THROW 51117, 'Second close succeeded', 1;
        ROLLBACK TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
    DELETE @times WHERE ms=@offset;
END;

-- 读者插入后制造登录名冲突。仅测试空凭据的禁用行，绝不伪造认证。
BEGIN TRY
    BEGIN TRANSACTION;
    INSERT dbo.Readers(ReaderCategoryID,ReaderNumber,DisplayName) VALUES(1,N'demo.admin',N'临时');
    INSERT dbo.Accounts(LoginName,RoleCode,ReaderID) VALUES(N'demo.admin','READER',SCOPE_IDENTITY());
    THROW 51118, 'Duplicate login name accepted', 1;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
    IF ERROR_NUMBER()<>2627 THROW;
END CATCH;
IF EXISTS (SELECT 1 FROM dbo.Readers WHERE ReaderNumber=N'demo.admin') THROW 51119, 'Orphan reader', 1;

-- 一对一关系和无历史删除的可行性。禁用测试账户，整个场景回滚。
BEGIN TRY
    BEGIN TRANSACTION;
    INSERT dbo.Readers(ReaderCategoryID,ReaderNumber,DisplayName) VALUES(1,N'R-test-pair',N'开户测试');
    DECLARE @newReader int=CONVERT(int,SCOPE_IDENTITY());
    INSERT dbo.Accounts(LoginName,RoleCode,ReaderID)
        SELECT ReaderNumber,'READER',ReaderID FROM dbo.Readers WHERE ReaderID=@newReader;
    IF NOT EXISTS (SELECT 1 FROM dbo.Accounts WHERE ReaderID=@newReader AND LoginName=N'R-test-pair'
                   AND PasswordHash IS NULL AND IsEnabled=0) THROW 51130, 'Pair not created', 1;
    DELETE dbo.Accounts WHERE ReaderID=@newReader AND RoleCode='READER';
    IF @@ROWCOUNT<>1 THROW 51131, 'Reader account not removed', 1;
    DELETE dbo.Readers WHERE ReaderID=@newReader AND NOT EXISTS
        (SELECT 1 FROM dbo.Loans WHERE ReaderID=@newReader);
    IF @@ROWCOUNT<>1 THROW 51132, 'Reader not removed', 1;
    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

-- DB-14 按正 smallint 两端写入规则与借期快照，随后只接受实际列转换的溢出错误。
DECLARE @bound int=1, @atBound datetime2(3)='2026-11-15T10:00:00.000';
WHILE @bound<=32767
BEGIN
    BEGIN TRY
        BEGIN TRANSACTION;
        UPDATE dbo.ReaderCategories SET MaxBorrowCount=@bound,BorrowPeriodDays=@bound WHERE ReaderCategoryID=1;
        IF @@ROWCOUNT<>1 THROW 51140,'Rule row missing',1;
        INSERT dbo.Loans(ReaderID,CopyID,LoanStatus,BorrowedAt,ReturnedAt,DueAt,ReaderCategorySnapshot,BorrowPeriodDaysSnapshot)
            VALUES(3,6,'RETURNED',@atBound,DATEADD(second,1,@atBound),DATEADD(day,@bound,@atBound),N'测试',@bound);
        IF NOT EXISTS (SELECT 1 FROM dbo.Loans WHERE LoanID=SCOPE_IDENTITY() AND BorrowPeriodDaysSnapshot=@bound)
            OR NOT EXISTS (SELECT 1 FROM dbo.ReaderCategories WHERE ReaderCategoryID=1
                           AND MaxBorrowCount=@bound AND BorrowPeriodDays=@bound)
            THROW 51141,'Rule boundary mismatch',1;
        ROLLBACK TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
    SET @bound=CASE WHEN @bound=1 THEN 32767 ELSE 32768 END;
END;
BEGIN TRY
    BEGIN TRANSACTION;
    UPDATE dbo.ReaderCategories SET MaxBorrowCount=@bound WHERE ReaderCategoryID=1;
    THROW 51142,'Out of range rule accepted',1;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
    IF ERROR_NUMBER()<>220 OR CHARINDEX('32768',ERROR_MESSAGE())=0 THROW;
END CATCH;

-- DB-11A 正常批次。此处出现任何异常，包括 547，都必须报告失败。
DECLARE @before int=(SELECT COUNT(*) FROM dbo.BookCopies);
DECLARE @one int, @four int, @freeOne int, @freeFour int;
SELECT @one=TotalCopies,@freeOne=AvailableCopies FROM dbo.BookInventory WHERE BookID=1;
SELECT @four=TotalCopies,@freeFour=AvailableCopies FROM dbo.BookInventory WHERE BookID=4;
BEGIN TRY
    BEGIN TRANSACTION;
    INSERT dbo.BookCopies(BookID,ShelfLocation)
        SELECT CASE WHEN value<=600 THEN 1 ELSE 4 END,N'A区,"一架"'
        FROM GENERATE_SERIES(1,1000);
    IF @@ROWCOUNT<>1000 THROW 51133, 'Wrong insertion count', 1;
    IF (SELECT COUNT(*) FROM dbo.BookCopies)<>@before+1000
        OR (SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID=1)<>@one+600
        OR (SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID=4)<>@four+400
        OR NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=1
            AND TotalCopies=@one+600 AND AvailableCopies=@freeOne+600)
        OR NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=4
            AND TotalCopies=@four+400 AND AvailableCopies=@freeFour+400)
        THROW 51126, '1000-copy batch mismatch', 1;
    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
IF (SELECT COUNT(*) FROM dbo.BookCopies)<>@before THROW 51134, 'Normal batch persisted', 1;

-- DB-11B 验证第一行已经存在后才允许预期第二行的指定外键错误。
DECLARE @second bit=0;
BEGIN TRY
    BEGIN TRANSACTION;
    INSERT dbo.BookCopies(BookID,ShelfLocation) VALUES (1,N'一架');
    IF @@ROWCOUNT<>1 THROW 51135, 'First row not written', 1;
    IF (SELECT COUNT(*) FROM dbo.BookCopies)<>@before+1
        OR NOT EXISTS (SELECT 1 FROM dbo.BookCopies WHERE CopyID=SCOPE_IDENTITY() AND BookID=1)
        THROW 51136, 'First row missing', 1;
    SET @second=1;
    INSERT dbo.BookCopies(BookID,ShelfLocation) VALUES (-1,N'二架');
    THROW 51127, 'Bad batch row accepted', 1;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
    IF @second<>1 OR ERROR_NUMBER()<>547 OR CHARINDEX('FK_BookCopies_Book',ERROR_MESSAGE())=0 THROW;
END CATCH;
IF (SELECT COUNT(*) FROM dbo.BookCopies)<>@before THROW 51128, 'Partial batch persisted', 1;
SELECT CONCAT('PASS:',COUNT(*)) AS InvalidWritesRejected FROM @cases;
