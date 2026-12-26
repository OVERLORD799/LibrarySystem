-- 只读检查。可在 SSMS 中选择测试数据库后执行，也可使用 sqlcmd -b -f 65001。
SET NOCOUNT ON;
IF DB_NAME() NOT LIKE N'LibrarySystem[_]Test[_]%' OR NOT EXISTS (
    SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemSchema'
        AND CONVERT(nvarchar(32), value)=N'round1')
    THROW 51005, N'请核对测试库名称及架构版本。', 1;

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
SELECT b.BookID, b.Title, bc.CategoryName, i.TotalCopies, i.AvailableCopies
FROM dbo.Books b JOIN dbo.BookCategories bc ON b.BookCategoryID=bc.BookCategoryID
JOIN dbo.BookInventory i ON i.BookID=b.BookID ORDER BY b.BookID;
SELECT l.LoanID, r.ReaderNumber, c.BookID, l.CopyID, l.LoanStatus
FROM dbo.Loans l JOIN dbo.Readers r ON r.ReaderID=l.ReaderID
JOIN dbo.BookCopies c ON c.CopyID=l.CopyID ORDER BY l.LoanID;
SELECT DB_NAME() AS DatabaseName, 'PASS' AS VerificationResult;
