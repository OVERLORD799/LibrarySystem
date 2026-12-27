-- 只读检查。可在 SSMS 中选择测试数据库后执行，也可使用 sqlcmd -b -f 65001。
SET NOCOUNT ON;
DECLARE @schema nvarchar(32)=(SELECT CONVERT(nvarchar(32),value)
    FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemSchema');
DECLARE @fixture nvarchar(32)=(SELECT CONVERT(nvarchar(32),value)
    FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemFixture');
IF DB_NAME() IN (N'LibrarySystem_Dev',N'LibrarySystem_Test_Integration',
        N'LibrarySystem_Test_Books',N'LibrarySystem_Test_Readers',N'LibrarySystem_Test_Loans',N'LibrarySystem_Test_BusinessE2E')
BEGIN
    IF ISNULL(@schema,N'')<>N'round2b' OR ISNULL(@fixture,N'')<>
       CASE DB_NAME() WHEN N'LibrarySystem_Dev' THEN N'round2b-dev'
            WHEN N'LibrarySystem_Test_Integration' THEN N'round2b-integration'
            ELSE N'business-'+LOWER(SUBSTRING(DB_NAME(),20,32)) END
       OR ISNULL(COL_LENGTH(N'dbo.Accounts',N'AccountVersion'),0)<>8
       THROW 51005, N'开发或集成库的认证结构不匹配。', 1;
END
ELSE IF DB_NAME() NOT LIKE N'LibrarySystem[_]Test[_]%' OR ISNULL(@schema,N'')<>N'round2a'
    THROW 51005, N'请核对测试库名称及架构版本。', 1;

-- 历史差异只汇总。禁止依靠此只读检查修复旧资料或披露凭据。
SELECT COUNT(*) AS LoginNumberDifferences FROM dbo.Accounts a
    JOIN dbo.Readers r ON a.ReaderID=r.ReaderID
    WHERE CONVERT(varbinary(128),a.LoginName)<>CONVERT(varbinary(128),r.ReaderNumber);

DECLARE @counts TABLE (TableName sysname, NumRows int);
INSERT @counts
SELECT N'Accounts', COUNT(*) FROM dbo.Accounts UNION ALL
SELECT N'BookCategories', COUNT(*) FROM dbo.BookCategories UNION ALL
SELECT N'Books', COUNT(*) FROM dbo.Books UNION ALL
SELECT N'BookCopies', COUNT(*) FROM dbo.BookCopies UNION ALL
SELECT N'ReaderCategories', COUNT(*) FROM dbo.ReaderCategories UNION ALL
SELECT N'Readers', COUNT(*) FROM dbo.Readers UNION ALL
SELECT N'Loans', COUNT(*) FROM dbo.Loans;

SELECT TableName, NumRows FROM @counts ORDER BY TableName;
IF EXISTS (SELECT 1 FROM @counts WHERE NumRows < 3)
    THROW 51006, N'至少一张表的样例数据不足三条。', 1;
IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1)
    OR EXISTS (SELECT 1 FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1)
    THROW 51007, N'存在禁用或未受信任的约束。', 1;
IF EXISTS (SELECT CopyID FROM dbo.Loans WHERE LoanStatus='BORROWED'
           GROUP BY CopyID HAVING COUNT(*) > 1)
    THROW 51008, N'存在重复在借记录。', 1;
IF EXISTS (SELECT 1 FROM dbo.BookCopies c WHERE c.IsBorrowed <>
    CASE WHEN EXISTS (SELECT 1 FROM dbo.Loans l
                      WHERE l.CopyID=c.CopyID AND l.LoanStatus='BORROWED') THEN 1 ELSE 0 END)
    THROW 51009, N'副本占用状态与在借记录不匹配。', 1;
IF EXISTS (SELECT 1 FROM dbo.Readers r WHERE NOT EXISTS
        (SELECT 1 FROM dbo.Accounts a WHERE a.ReaderID=r.ReaderID AND a.RoleCode='READER'))
    OR NOT EXISTS (SELECT 1 FROM dbo.Accounts WHERE RoleCode='ADMIN')
    THROW 51013, N'读者账户不完整或缺少管理员。', 1;
IF EXISTS (SELECT 1 FROM dbo.Books b LEFT JOIN dbo.BookInventory i ON i.BookID=b.BookID
           WHERE i.BookID IS NULL
           OR i.TotalCopies<>(SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID=b.BookID)
           OR i.AvailableCopies<>(SELECT COUNT(*) FROM dbo.BookCopies WHERE BookID=b.BookID AND IsBorrowed=0))
    THROW 51014, N'库存视图与副本不符。', 1;
IF NOT EXISTS (SELECT 1 FROM sys.triggers WHERE name=N'TR_Loans_PreserveHistory' AND is_disabled=0)
    THROW 51015, N'未启用历史记录保护。', 1;
IF EXISTS (SELECT 1 FROM (VALUES ('UX_Books_ISBN'),('UX_Accounts_Reader'),
               ('UX_Loans_ActiveCopy'),('IX_Loans_ActiveReader')) e(n)
           WHERE NOT EXISTS (SELECT 1 FROM sys.indexes i WHERE i.name=e.n
               AND i.has_filter=1 AND i.is_disabled=0 AND (i.is_unique=1 OR e.n='IX_Loans_ActiveReader')))
    THROW 51016, N'缺少有效筛选索引。', 1;

SELECT b.BookID,b.Title,bc.CategoryName AS BookCategoryName,i.TotalCopies,i.AvailableCopies
FROM dbo.Books b JOIN dbo.BookCategories bc ON b.BookCategoryID=bc.BookCategoryID
JOIN dbo.BookInventory i ON i.BookID=b.BookID ORDER BY b.BookID;
-- 固定验收时钟。运行时以每次查询的可信 UTC 替代，不能由客户端指定。
DECLARE @asOf datetime2(3)='2026-11-15T10:00:00.000';
SELECT r.ReaderNumber,rc.CategoryName AS CurrentReaderCategoryName,rc.MaxBorrowCount,
       rc.BorrowPeriodDays, (SELECT COUNT(*) FROM dbo.Loans l
       WHERE l.ReaderID=r.ReaderID AND l.LoanStatus='BORROWED') AS ActiveCount
FROM dbo.Readers r JOIN dbo.ReaderCategories rc ON rc.ReaderCategoryID=r.ReaderCategoryID
ORDER BY r.ReaderID;
SELECT l.LoanID,r.ReaderNumber,r.DisplayName,b.BookID,b.Title,bc.CategoryName AS BookCategoryName,
       l.CopyID,l.LoanStatus,rc.CategoryName AS CurrentReaderCategoryName,
       l.ReaderCategorySnapshot,l.BorrowPeriodDaysSnapshot,l.DueAt,
       CONVERT(bit,CASE WHEN l.LoanStatus='BORROWED' AND @asOf>l.DueAt THEN 1 ELSE 0 END) AS IsOverdue
FROM dbo.Loans l JOIN dbo.Readers r ON r.ReaderID=l.ReaderID
JOIN dbo.ReaderCategories rc ON rc.ReaderCategoryID=r.ReaderCategoryID
JOIN dbo.BookCopies c ON c.CopyID=l.CopyID JOIN dbo.Books b ON b.BookID=c.BookID
JOIN dbo.BookCategories bc ON bc.BookCategoryID=b.BookCategoryID ORDER BY l.LoanID;
SELECT DB_NAME() AS DatabaseName,@asOf AS AsOfUtc,'PASS' AS VerificationResult;
