-- Read-only checks of the pristine course dataset. Run before any GUI or API modification.
SET NOCOUNT ON;
IF NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemSchema'
               AND CONVERT(nvarchar(32),value)=N'round2b')
   OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemRelease'
                  AND CONVERT(nvarchar(32),value)=N'course-r5')
   OR EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemFixture')
    THROW 51510, 'Expected a course database, not a test fixture.', 1;

IF (SELECT COUNT(*) FROM sys.tables WHERE is_ms_shipped=0)<>7
    OR (SELECT COUNT(*) FROM sys.columns c JOIN sys.tables t ON t.object_id=c.object_id WHERE t.is_ms_shipped=0)<>38
    OR (SELECT COUNT(*) FROM sys.key_constraints WHERE type='PK')<>7
    OR (SELECT COUNT(*) FROM sys.key_constraints WHERE type='UQ')<>4
    OR (SELECT COUNT(*) FROM sys.foreign_keys)<>6
    OR EXISTS (SELECT 1 FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1
               OR delete_referential_action<>0 OR update_referential_action<>0)
    OR (SELECT COUNT(*) FROM sys.check_constraints)<>15
    OR EXISTS (SELECT 1 FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1)
    OR (SELECT COUNT(*) FROM sys.default_constraints)<>5
    OR (SELECT COUNT(*) FROM sys.indexes i JOIN sys.tables t ON i.object_id=t.object_id
        WHERE t.is_ms_shipped=0 AND i.is_disabled=0 AND i.index_id>0)<>20
    OR (SELECT COUNT(*) FROM sys.views WHERE is_ms_shipped=0)<>1 OR OBJECT_ID(N'dbo.BookInventory',N'V') IS NULL
    OR (SELECT COUNT(*) FROM sys.triggers WHERE is_ms_shipped=0)<>1
    OR NOT EXISTS (SELECT 1 FROM sys.triggers WHERE parent_id=OBJECT_ID(N'dbo.Loans')
                   AND name='TR_Loans_PreserveHistory' AND is_disabled=0)
    OR COL_LENGTH('dbo.Accounts','AccountVersion')<>8
    THROW 51511, 'Unexpected schema or disabled constraint.', 1;

IF (SELECT COUNT(*) FROM dbo.BookCategories)<>8 OR (SELECT COUNT(*) FROM dbo.Books)<>24
    OR (SELECT COUNT(*) FROM dbo.BookCopies)<>56 OR (SELECT COUNT(*) FROM dbo.ReaderCategories)<>3
    OR (SELECT COUNT(*) FROM dbo.Readers)<>10 OR (SELECT COUNT(*) FROM dbo.Accounts)<>11
    OR (SELECT COUNT(*) FROM dbo.Loans)<>13
    THROW 51512, 'Expected untouched initial data.', 1;

IF (SELECT COUNT(*) FROM dbo.Accounts WHERE RoleCode='ADMIN' AND ReaderID IS NULL AND LoginName=N'librarian')<>1
    OR EXISTS (SELECT 1 FROM dbo.Readers r LEFT JOIN dbo.Accounts a ON a.ReaderID=r.ReaderID
               WHERE a.AccountID IS NULL OR a.RoleCode<>'READER' OR a.LoginName<>r.ReaderNumber)
    OR EXISTS (SELECT 1 FROM dbo.Accounts WHERE IsEnabled<>1 OR PasswordHash IS NULL
               OR LEFT(PasswordHash,10)<>CONCAT(CHAR(36),'argon2id',CHAR(36)))
    OR (SELECT COUNT(DISTINCT PasswordHash) FROM dbo.Accounts)<>11
    THROW 51513, 'Invalid course accounts.', 1;

DECLARE @now datetime2(3)=SYSUTCDATETIME();
IF (SELECT COUNT(*) FROM dbo.Loans WHERE LoanStatus='BORROWED')<>6
    OR (SELECT COUNT(*) FROM dbo.Loans WHERE LoanStatus='RETURNED')<>5
    OR (SELECT COUNT(*) FROM dbo.Loans WHERE LoanStatus='CANCELLED')<>2
    OR NOT EXISTS (SELECT 1 FROM dbo.Loans WHERE LoanStatus='BORROWED' AND DueAt<@now)
    OR EXISTS (SELECT 1 FROM dbo.Loans l JOIN dbo.Readers r ON r.ReaderID=l.ReaderID
               JOIN dbo.ReaderCategories c ON c.ReaderCategoryID=r.ReaderCategoryID
               WHERE l.ReaderCategorySnapshot<>c.CategoryName OR l.BorrowPeriodDaysSnapshot<>c.BorrowPeriodDays
                  OR l.DueAt<>DATEADD(day,l.BorrowPeriodDaysSnapshot,l.BorrowedAt)
                  OR l.BorrowedAt>@now OR l.ReturnedAt>@now OR l.CancelledAt>@now
                  OR DATEDIFF_BIG(millisecond,l.BorrowedAt,l.CancelledAt) NOT BETWEEN 0 AND 600000)
    OR EXISTS (SELECT 1 FROM dbo.Loans a JOIN dbo.Loans b ON a.CopyID=b.CopyID AND a.LoanID<>b.LoanID
               WHERE a.BorrowedAt<=b.BorrowedAt AND COALESCE(a.ReturnedAt,a.CancelledAt,@now)>b.BorrowedAt)
    THROW 51514, 'Unexpected loan terms, status, time or overlap.', 1;

IF EXISTS (SELECT 1 FROM dbo.BookCopies c LEFT JOIN dbo.Loans l ON c.CopyID=l.CopyID AND l.LoanStatus='BORROWED'
           WHERE c.IsBorrowed<>IIF(l.LoanID IS NULL,0,1))
    OR (SELECT SUM(AvailableCopies) FROM dbo.BookInventory)<>50
    OR (SELECT SUM(TotalCopies) FROM dbo.BookInventory)<>56
    OR NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=1 AND AvailableCopies=3)
    OR NOT EXISTS (SELECT 1 FROM dbo.BookInventory WHERE BookID=2 AND TotalCopies=2 AND AvailableCopies=0)
    THROW 51515, 'Inventory mismatch.', 1;

IF EXISTS (SELECT 1 FROM dbo.Readers r JOIN dbo.ReaderCategories c ON c.ReaderCategoryID=r.ReaderCategoryID
           CROSS APPLY (SELECT COUNT(*) used FROM dbo.Loans l
                        WHERE l.ReaderID=r.ReaderID AND l.LoanStatus='BORROWED') n
           WHERE n.used>c.MaxBorrowCount
              OR (r.ReaderNumber=N'20260001' AND (r.IsActive<>1 OR n.used<>0 OR c.MaxBorrowCount<>5))
              OR (r.ReaderNumber=N'20260002' AND (r.IsActive<>1 OR n.used<>3 OR c.MaxBorrowCount<>3)))
    OR (SELECT COUNT(*) FROM dbo.Readers WHERE ReaderNumber IN (N'20260001',N'20260002'))<>2
    THROW 51516, 'Expected readers with spare and exhausted quotas.', 1;

SELECT (SELECT COUNT(*) FROM dbo.BookCategories) BookCategories,(SELECT COUNT(*) FROM dbo.Books) Books,
    (SELECT COUNT(*) FROM dbo.BookCopies) BookCopies,(SELECT COUNT(*) FROM dbo.ReaderCategories) ReaderCategories,
    (SELECT COUNT(*) FROM dbo.Readers) Readers,(SELECT COUNT(*) FROM dbo.Accounts) Accounts,
    COUNT(*) Loans,SUM(IIF(LoanStatus='BORROWED',1,0)) Borrowed,SUM(IIF(LoanStatus='RETURNED',1,0)) Returned,
    SUM(IIF(LoanStatus='CANCELLED',1,0)) Cancelled,SUM(IIF(LoanStatus='BORROWED' AND DueAt<@now,1,0)) Overdue,
    (SELECT SUM(AvailableCopies) FROM dbo.BookInventory) Available
FROM dbo.Loans;
