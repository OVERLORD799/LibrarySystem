#requires -Version 7.0
# All queries on course databases are read-only. The only rejected batches target the one-shot R5 fixture.
[CmdletBinding()]
param()
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../tools/release_database/media.ps1')
$db=Open-LibraryCourseConnection
function Get-ActivationState {
    Invoke-LibrarySql $db @'
IF DB_NAME() <> N'LibrarySystem_Test_R5_Activation' OR NOT EXISTS
   (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemFixture'
    AND CONVERT(nvarchar(32),value)=N'activation-r5') OR NOT EXISTS
   (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemSchema'
    AND CONVERT(nvarchar(32),value)=N'round2b')
   OR (SELECT COUNT(*) FROM dbo.Accounts WHERE IsEnabled=1 AND PasswordHash IS NOT NULL)<>3
   OR (SELECT COUNT(*) FROM dbo.Accounts WHERE IsEnabled=0 AND PasswordHash IS NULL)<>2
   THROW 51880, 'Activation fixture required', 1;
SELECT CONCAT((SELECT COUNT(*) FROM dbo.BookCategories), '/', (SELECT COUNT(*) FROM dbo.Books), '/',
  (SELECT COUNT(*) FROM dbo.BookCopies),'/',(SELECT COUNT(*) FROM dbo.ReaderCategories),'/',
  (SELECT COUNT(*) FROM dbo.Readers),'/',(SELECT COUNT(*) FROM dbo.Loans),'/',
  STRING_AGG(CONVERT(varchar(18),AccountVersion,1),',') WITHIN GROUP (ORDER BY AccountID)) FROM dbo.Accounts;
'@
}
try {
    $db.ChangeDatabase('LibrarySystem_Test_R5_Activation')
    $before=Get-ActivationState
    $replays=[ordered]@{'01_schema.sql'=51001;'02_seed.sql'=51002;'05_auth_environment.sql'=51200;'01a_admin.sql'=51010}
    foreach ($name in $replays.Keys) {
        $sql=Get-LibrarySqlFile $name
        $tx=$db.BeginTransaction()
        try {
            Invoke-LibrarySql $db $sql -Transaction $tx -Execute
            throw "Replay unexpectedly accepted $name"
        } catch {
            $expected=$replays[$name]
            if (!$_.Exception.Message.StartsWith("SQL Server error $expected/")) {throw}
            Write-Output "PASS DB-07 replay $name rejected $expected"
        } finally {
            if ($tx.Connection) {$tx.Rollback()}
            $tx.Dispose()
        }
        if ((Get-ActivationState) -cne $before) {throw 'Fixture changed'}
    }
    'PASS DB-07 activation version, seven table counts and all five account versions unchanged'
    $db.ChangeDatabase('master')
    $backupSet=$null
    $targets=@('LibrarySystem','LibrarySystem_R5_Screenshots','LibrarySystem_RestoreValidation_R5',
               'LibrarySystem_R5_Package_UiPilot',
               'LibrarySystem_R5_QA','LibrarySystem_R5_Package','LibrarySystem_R5_QA_Final',
               'LibrarySystem_R5_Package_Named','LibrarySystem_R5_QA_Named')
    foreach ($name in $targets) {
        if ($name -cne 'LibrarySystem') {
            $history=Invoke-LibrarySql $db @'
SELECT b.backup_set_uuid FROM msdb.dbo.restorehistory r JOIN msdb.dbo.backupset b ON b.backup_set_id=r.backup_set_id
WHERE r.destination_database_name=@dbName AND r.restore_type='D' AND r.[replace]=0 AND b.database_name=N'LibrarySystem'
 AND b.type='D' AND b.is_copy_only=1 AND b.has_backup_checksums=1 AND b.is_damaged=0;
'@ @{dbName=$name} -Table
            if ($history.Rows.Count -ne 1 -or $history.Rows[0].IsNull(0)) {throw "Unexpected backup/restore history for $name"}
            if (!$backupSet) { $backupSet=$history.Rows[0][0] }
            if ($backupSet -ne $history.Rows[0][0]) {throw "Unexpected backup set for $name"}
            Write-Output "PASS $name independent restore from a full COPY_ONLY backup, checksummed, no REPLACE"
        }
        $db.ChangeDatabase($name)
        if ($name -cin 'LibrarySystem','LibrarySystem_R5_Screenshots') {
            Test-LibraryCourseDatabase $db
            if ($name -cne 'LibrarySystem') { Compare-LibraryCourseDatabase $db }
            continue
        }
        $errors=Invoke-LibrarySql $db 'DBCC CHECKDB WITH NO_INFOMSGS,ALL_ERRORMSGS,TABLERESULTS;' -Table
        if ($errors.Rows.Count) {throw 'Integrity error'}
        $state=Invoke-LibrarySql $db @'
IF NOT EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemRelease'
    AND CONVERT(nvarchar(32),value)=N'course-r5')
 OR EXISTS (SELECT 1 FROM dbo.BookCopies b WHERE CONVERT(int,b.IsBorrowed)<>
    (SELECT COUNT(*) FROM dbo.Loans l WHERE l.CopyID=b.CopyID AND LoanStatus='BORROWED'))
 OR EXISTS (SELECT 1 FROM dbo.Readers r FULL JOIN
    (SELECT ReaderID,LoginName FROM dbo.Accounts WHERE RoleCode='READER') a ON a.ReaderID=r.ReaderID
        WHERE a.ReaderID IS NULL OR r.ReaderID IS NULL OR a.LoginName<>r.ReaderNumber)
 OR EXISTS (SELECT 1 FROM dbo.Loans WHERE DueAt<>DATEADD(day,BorrowPeriodDaysSnapshot,BorrowedAt)
    OR DATEDIFF_BIG(millisecond,BorrowedAt,CancelledAt) NOT BETWEEN 0 AND 600000)
 OR EXISTS (SELECT 1 FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1)
 OR EXISTS (SELECT 1 FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1)
 OR (SELECT COUNT(*) FROM sys.triggers WHERE is_ms_shipped=0)<>1
 OR NOT EXISTS (SELECT 1 FROM sys.triggers WHERE name=N'TR_Loans_PreserveHistory' AND is_disabled=0)
 THROW 51881,'Course consistency violation',1;
SELECT CONCAT('titles=',(SELECT COUNT(*) FROM dbo.Books),' copies=',(SELECT COUNT(*) FROM dbo.BookCopies),
 ' available=',(SELECT SUM(AvailableCopies) FROM dbo.BookInventory),' loans=',COUNT(*),
 ' borrowed=',SUM(IIF(LoanStatus='BORROWED',1,0)),' returned=',SUM(IIF(LoanStatus='RETURNED',1,0)),
 ' cancelled=',SUM(IIF(LoanStatus='CANCELLED',1,0))) FROM dbo.Loans;
'@
        Write-Output "PASS DBCC, bindings, terms, inventory, references and history guard $name $state"
    }
    'PASS same backup set in all recorded course restores'
} finally {
    $db.Dispose()
}
