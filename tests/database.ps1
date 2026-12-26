#requires -Version 7.0
# Run only on the isolated round-one seed database with no other writers.
[CmdletBinding()]
param(
    [ValidatePattern('^LibrarySystem_Test_[a-zA-Z0-9_]{1,64}$')]
    [string]$Database = 'LibrarySystem_Test_R1',
    [ValidatePattern('^\.\\[A-Za-z0-9_]+$')]
    [string]$Server = '.\SQLEXPRESS'
)
$ErrorActionPreference = 'Stop'
$connString = "Driver={ODBC Driver 18 for SQL Server};Server=$Server;Database=$Database;Trusted_Connection=Yes;Encrypt=Yes;TrustServerCertificate=Yes;"
$a = [Data.Odbc.OdbcConnection]::new($connString)
$b = [Data.Odbc.OdbcConnection]::new($connString)
function Invoke-ScalarTest($Connection, [string]$Query, $Transaction = $null) {
    $command = $Connection.CreateCommand()
    try {
        $command.CommandTimeout = 15
        $command.CommandText = $Query
        $command.Transaction = $Transaction
        return $command.ExecuteScalar()
    } finally { $command.Dispose() }
}
function Test-LockRace([string]$Winner, [string]$Contender, [string]$CaseName) {
    $txn = $a.BeginTransaction([Data.IsolationLevel]::ReadCommitted)
    $job = $null
    try {
        $won = Invoke-ScalarTest $a $Winner $txn
        if (!$won -or $won -is [DBNull]) { throw "$CaseName winner did not update a row" }
        # Only this thread uses the second connection until completion.
        $job = Start-ThreadJob -ArgumentList $b, $Contender -ScriptBlock {
            param($Connection, $Sql)
            $ErrorActionPreference='Stop'
            $command=$Connection.CreateCommand()
            try {
                $command.CommandTimeout=15
                $command.CommandText=$Sql
                [int]$command.ExecuteScalar()
            } finally { $command.Dispose() }
        }
        $limit = [DateTime]::UtcNow.AddSeconds(8)
        $blocked = $false
        do {
            $blocked = 1 -eq (Invoke-ScalarTest $a "SELECT COUNT(*) FROM sys.dm_exec_requests
                WHERE session_id=$sessionB AND blocking_session_id=@@SPID AND wait_type LIKE 'LCK[_]%'" $txn)
            if (!$blocked) { Start-Sleep -Milliseconds 80 }
        } until ($blocked -or $job.State -in 'Failed','Completed' -or [DateTime]::UtcNow -gt $limit)
        if (!$blocked) { throw "$CaseName could not observe lock contention; need VIEW SERVER PERFORMANCE STATE" }
        $txn.Commit()
        $lost = Receive-Job -Job $job -Wait -ErrorAction Stop
        if ($null -eq $lost -or $lost -ne 0) { throw "$CaseName second update unexpectedly won" }
        Write-Host "$CaseName PASS: SQL sessions $sessionA / $sessionB, observed LCK wait, first=1 second=0"
        return [int]$won
    } finally {
        if ($txn.Connection) { $txn.Rollback() }
        $txn.Dispose()
        if ($job) { Remove-Job -Job $job -Force }
    }
}

try {
    $a.Open()
    $b.Open()
    $sessionA = Invoke-ScalarTest $a 'SET NOCOUNT ON; SET XACT_ABORT ON; SET ARITHABORT ON; SELECT @@SPID'
    $sessionB = Invoke-ScalarTest $b 'SET NOCOUNT ON; SET XACT_ABORT ON; SET ARITHABORT ON; SELECT @@SPID'
    $guard = @'
SELECT CASE WHEN EXISTS (SELECT 1 FROM sys.extended_properties
    WHERE class=0 AND name=N'LibrarySystemSchema' AND CONVERT(nvarchar(32), value)=N'round1')
    AND (SELECT COUNT(*) FROM dbo.Loans)=4 AND (SELECT COUNT(*) FROM dbo.BookCopies)=6
    AND EXISTS (SELECT 1 FROM dbo.BookCopies WHERE CopyID=6 AND BookID=3 AND IsBorrowed=0)
    AND HAS_PERMS_BY_NAME(NULL,NULL,'VIEW SERVER PERFORMANCE STATE')=1
    THEN 1 ELSE 0 END
'@
    if ($sessionA -eq $sessionB -or (Invoke-ScalarTest $a $guard) -ne 1) {
        throw 'Use an isolated seed database and a login that can observe the lock test.'
    }
    $constraintSql = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'sql_constraints.sql') -Raw -Encoding utf8
    if ((Invoke-ScalarTest $a $constraintSql) -ne 'PASS') { throw 'SQL assertions failed' }
    Write-Output 'DB-02 PASS: 12 invalid writes, inventory, batch copies, lookup, cancellation and rollback'

    # Test-only SQL: the first request updates the only available copy. The other request has to wait.
    $allocate = @'
DECLARE @chosen TABLE(CopyID int);
;WITH candidate AS (
    SELECT TOP (1) CopyID, IsBorrowed FROM dbo.BookCopies WITH (UPDLOCK,ROWLOCK)
    WHERE BookID=3 AND IsBorrowed=0 ORDER BY CopyID
)
UPDATE candidate SET IsBorrowed=1 OUTPUT inserted.CopyID INTO @chosen;
'@
    $first = $allocate + " INSERT dbo.Loans(ReaderID,CopyID) OUTPUT inserted.LoanID SELECT 1,CopyID FROM @chosen;"
    $second = "BEGIN TRANSACTION; " + $allocate + " INSERT dbo.Loans(ReaderID,CopyID) SELECT 2,CopyID FROM @chosen;
        DECLARE @result int=@@ROWCOUNT;
        ROLLBACK TRANSACTION; SELECT @result;"
    $testLoan = Test-LockRace $first $second 'DB-03 last copy'
    if ($testLoan -le 4 -or (Invoke-ScalarTest $a "SELECT COUNT(*) FROM dbo.Loans
        WHERE CopyID=6 AND LoanStatus='BORROWED' AND LoanID=$testLoan AND ReaderID=1") -ne 1) {
        throw 'Wrong copy allocation'
    }
    $guardedClose = "WHERE LoanID=$testLoan AND ReaderID=1 AND LoanStatus='BORROWED'"
    $returnSql = "UPDATE dbo.Loans SET LoanStatus='RETURNED',ReturnedAt=SYSUTCDATETIME() $guardedClose;
        IF @@ROWCOUNT <> 1 THROW 51120, 'Return failed', 1;
        UPDATE dbo.BookCopies SET IsBorrowed=0 WHERE CopyID=6 AND IsBorrowed=1; SELECT @@ROWCOUNT;"
    $cancel = "BEGIN TRANSACTION;
        UPDATE dbo.Loans SET LoanStatus='CANCELLED',CancelledAt=SYSUTCDATETIME() $guardedClose;
        DECLARE @result int=@@ROWCOUNT; ROLLBACK TRANSACTION; SELECT @result;"
    [void](Test-LockRace $returnSql $cancel 'DB-04 return vs cancel')
    if ((Invoke-ScalarTest $a "SELECT COUNT(*) FROM dbo.Loans l JOIN dbo.BookCopies c ON c.CopyID=l.CopyID
        WHERE l.LoanID=$testLoan AND l.LoanStatus='RETURNED' AND c.IsBorrowed=0") -ne 1) {
        throw 'Unexpected final loan state'
    }

    # Only clean up the temporary returned fixture created in this test. Never delete a seed loan.
    # A reader cancellation in the API is always a logical update.
    if ((Invoke-ScalarTest $a "DELETE dbo.Loans WHERE LoanID=$testLoan AND ReaderID=1 AND CopyID=6
        AND LoanStatus='RETURNED' AND LoanID>4; SELECT @@ROWCOUNT") -ne 1) { throw 'Fixture cleanup failed' }
    if ((Invoke-ScalarTest $a $guard) -ne 1) { throw 'Fixture state mismatch' }
    Write-Output 'Fixture restored: 4 seed loans, copy 6 available. Identity gaps are expected.'
} finally {
    $a.Dispose()
    $b.Dispose()
}
