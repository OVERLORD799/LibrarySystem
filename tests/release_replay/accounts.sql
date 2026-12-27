-- Only for the outer transaction that has just run schema, admin, seed and auth setup.
SET NOCOUNT ON;
SET XACT_ABORT ON;
IF DB_NAME()<>@dbName OR @@TRANCOUNT<>1 OR DB_NAME() NOT IN (
    N'LibrarySystem_Test_R2B_Regression_R5Auth',N'LibrarySystem_Test_R2B_Regression_R5Books',
    N'LibrarySystem_Test_R2B_Regression_R5Readers',N'LibrarySystem_Test_R2B_Regression_R5Loans',
    N'LibrarySystem_Test_R2B_Regression_R5BusinessE2E',N'LibrarySystem_Test_R2B_Regression_R5Gui')
    OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemSchema'
                   AND CONVERT(nvarchar(32),value)=N'round2b')
    OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemFixture'
                   AND CONVERT(nvarchar(32),value)=@marker)
    OR EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name IN ('LibrarySystemRelease','LibrarySystemReplay'))
    OR ISNULL(COL_LENGTH('dbo.Accounts','AccountVersion'),0)<>8
    OR (SELECT COUNT(*) FROM dbo.Accounts)<>5 OR (SELECT COUNT(*) FROM dbo.Loans)<>8
    OR EXISTS (SELECT 1 FROM dbo.Accounts WHERE IsEnabled<>0 OR PasswordHash IS NOT NULL)
    THROW 51720,'Not a pristine replay fixture.',1;

UPDATE a SET PasswordHash=CASE AccountID WHEN 1 THEN @p0 WHEN 2 THEN @p1 WHEN 3 THEN @p2 END, IsEnabled=1
FROM dbo.Accounts a LEFT JOIN dbo.Readers r ON a.ReaderID=r.ReaderID
WHERE (a.AccountID=1 AND a.RoleCode='ADMIN' AND a.LoginName=N'demo.admin' AND a.ReaderID IS NULL)
   OR (a.RoleCode='READER' AND a.LoginName=r.ReaderNumber AND (
      (a.AccountID=2 AND r.ReaderID=1 AND r.ReaderNumber=N'0001')
      OR (a.AccountID=3 AND r.ReaderID=2 AND r.ReaderNumber=N'读者乙')));
IF @@ROWCOUNT<>3 THROW 51721,'Unexpected account bindings.',1;
EXEC sys.sp_addextendedproperty @name=N'LibrarySystemReplay',@value=@runId;
