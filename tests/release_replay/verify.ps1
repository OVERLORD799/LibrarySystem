#requires -Version 5.1
# Read only. Run after all six suites have stopped their own servers.
param([string]$Project = (Join-Path $PSScriptRoot '../..'), [switch]$Gui)
$ErrorActionPreference = 'Stop'
. (Join-Path $Project 'tools/release_database/common.ps1')
$db = Open-LibraryCourseConnection
try {
    $run = $null
    $modules = if ($Gui) { 'Gui' } else { 'Auth','Books','Readers','Loans','BusinessE2E' }
    foreach ($module in $modules) {
        $name = 'LibrarySystem_Test_R2B_Regression_R5' + $module
        $fixture = if ($module -ceq 'Auth') { 'round2b-integration' } elseif ($module -ceq 'Gui') { 'business-businesse2e' } else { 'business-' + $module.ToLowerInvariant() }
        $db.ChangeDatabase($name)
        $id = Invoke-LibrarySql $db @'
IF DB_NAME()<>@dbName
    OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemSchema'
                   AND CONVERT(nvarchar(32),value)=N'round2b')
    OR NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemFixture'
                   AND CONVERT(nvarchar(32),value)=@marker)
    OR EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemRelease')
    THROW 51724,'Unexpected database or marker.',1;
SELECT CONVERT(nvarchar(32),value) FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemReplay';
'@ @{dbName=$name;marker=$fixture}
        if (!$id -or ($run -and $run -cne $id)) { throw 'These databases do not belong to one replay.' }
        $run = $id
        $errors = Invoke-LibrarySql $db 'DBCC CHECKDB WITH NO_INFOMSGS,ALL_ERRORMSGS,TABLERESULTS;' -Table
        if ($errors.Rows.Count) { throw 'Unexpected integrity issue.' }
        $counts = Invoke-LibrarySql $db @'
IF EXISTS (SELECT 1 FROM dbo.BookCopies c CROSS APPLY
           (SELECT COUNT(*) n FROM dbo.Loans l WHERE l.CopyID=c.CopyID AND l.LoanStatus='BORROWED') q
           WHERE q.n<>CONVERT(int,c.IsBorrowed))
   OR EXISTS (SELECT 1 FROM dbo.Readers r FULL JOIN
              (SELECT ReaderID,LoginName FROM dbo.Accounts WHERE RoleCode='READER') a ON a.ReaderID=r.ReaderID
              WHERE r.ReaderID IS NULL OR a.ReaderID IS NULL OR a.LoginName<>r.ReaderNumber)
   OR EXISTS (SELECT 1 FROM dbo.Loans WHERE DueAt<>DATEADD(day,BorrowPeriodDaysSnapshot,BorrowedAt)
              OR DATEDIFF_BIG(millisecond,BorrowedAt,CancelledAt) NOT BETWEEN 0 AND 600000)
   OR (SELECT COUNT(*) FROM sys.triggers WHERE is_ms_shipped=0)<>1
   OR NOT EXISTS (SELECT 1 FROM sys.triggers WHERE name='TR_Loans_PreserveHistory' AND is_disabled=0)
   OR EXISTS (SELECT 1 FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1)
   OR EXISTS (SELECT 1 FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1)
   THROW 51725,'Cross-table, constraint or test-trigger problem.',1;
SELECT CONCAT('BookCategories=',(SELECT COUNT(*) FROM dbo.BookCategories),
              ' Books=',(SELECT COUNT(*) FROM dbo.Books),' BookCopies=',(SELECT COUNT(*) FROM dbo.BookCopies),
              ' ReaderCategories=',(SELECT COUNT(*) FROM dbo.ReaderCategories),
              ' Readers=',(SELECT COUNT(*) FROM dbo.Readers),' Accounts=',(SELECT COUNT(*) FROM dbo.Accounts),
              ' Loans=',(SELECT COUNT(*) FROM dbo.Loans),' Borrowed=',(SELECT COUNT(*) FROM dbo.Loans WHERE LoanStatus='BORROWED'),
              ' Available=',(SELECT SUM(AvailableCopies) FROM dbo.BookInventory));
'@
        "PASS $name $counts"
    }
    if ($Gui) { 'PASS GUI DBCC CHECKDB, replay identity, inventory, reader accounts, terms, constraints and trigger cleanup.' }
    else { 'PASS all five DBCC CHECKDB, shared replay identity, inventory, reader accounts, terms, constraints and trigger cleanup.' }
} finally { $db.Dispose() }
