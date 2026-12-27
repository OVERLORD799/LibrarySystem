#requires -Version 7.0
# 原始 R2B_Regression 仅保留。使用 -Business 明确选择当前独立库，或传入另行批准的全新结构副本。
[CmdletBinding(DefaultParameterSetName='Business')]
param(
    [Parameter(Mandatory, ParameterSetName='Business')][switch]$Business,
    [Parameter(Mandatory, ParameterSetName='FreshRegression')]
    [ValidatePattern('^LibrarySystem_Test_R2B_Regression[a-zA-Z0-9_]{1,32}$')]
    [string]$Database,
    [Parameter(ParameterSetName='FreshRegression')]
    [ValidatePattern('^\.\\[A-Za-z0-9_]+$')]
    [string]$Server = '.\SQLEXPRESS'
)
$targetDatabase = if ($Business) { 'LibrarySystem_Test_BusinessE2E' } else { $Database }
if (!$targetDatabase) { throw 'Select the business fixture or a fresh isolated regression copy.' }
$ErrorActionPreference = 'Stop'
$connString = "Driver={ODBC Driver 18 for SQL Server};Server=$Server;Database=$targetDatabase;Trusted_Connection=Yes;Encrypt=Yes;TrustServerCertificate=Yes;"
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
function New-BorrowTest([int]$Reader, [int]$Book, [string]$ExpectedConflict = '') {
    # 与物理设计相同的锁顺序。测试专用的固定 UTC，由测试脚本绑定。
    $begin = if ($ExpectedConflict) { 'BEGIN TRANSACTION;' } else { '' }
    $finish = if ($ExpectedConflict) {
        "ROLLBACK TRANSACTION; IF @reason<>'$ExpectedConflict' THROW 51122,'Wrong conflict',1;"
    } else { '' }
    return @"
$begin
DECLARE @reader int=$Reader,@book int=$Book,@category int,@days int,@cap int,@name nvarchar(60),
        @at datetime2(3)='$testTime',@loan int=0,@reason varchar(16)='NONE';
SELECT @category=ReaderCategoryID FROM dbo.Readers WITH (UPDLOCK,HOLDLOCK,INDEX(PK_Readers))
    WHERE ReaderID=@reader AND IsActive=1;
IF @category IS NULL THROW 51121,'Missing active test reader',1;
SELECT @cap=MaxBorrowCount,@days=BorrowPeriodDays,@name=CategoryName
    FROM dbo.ReaderCategories WITH (HOLDLOCK) WHERE ReaderCategoryID=@category;
IF (SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=@reader AND LoanStatus='BORROWED')>=@cap
    SET @reason='LIMIT';
ELSE
BEGIN
    DECLARE @chosen TABLE(CopyID int);
    ;WITH candidate AS (
        SELECT TOP (1) CopyID,IsBorrowed FROM dbo.BookCopies WITH (UPDLOCK,ROWLOCK)
        WHERE BookID=@book AND IsBorrowed=0 ORDER BY CopyID
    )
    UPDATE candidate SET IsBorrowed=1 OUTPUT inserted.CopyID INTO @chosen;
    IF NOT EXISTS (SELECT 1 FROM @chosen) SET @reason='COPY';
    ELSE
    BEGIN
        INSERT dbo.Loans(ReaderID,CopyID,BorrowedAt,DueAt,ReaderCategorySnapshot,BorrowPeriodDaysSnapshot)
           SELECT @reader,CopyID,@at,DATEADD(day,@days,@at),@name,@days FROM @chosen;
        SET @loan=CONVERT(int,SCOPE_IDENTITY());
    END;
END;
$finish
SELECT @loan;
"@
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
                $result = $command.ExecuteScalar()
                if ($null -eq $result -or $result -is [DBNull]) { throw 'Missing conflict result' }
                [int]$result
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
        Write-Information "$CaseName PASS: SQL sessions $sessionA / $sessionB, observed LCK wait, first=1 second=0" -InformationAction Continue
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
    $manifest = Get-Content (Join-Path $PSScriptRoot 'baselines.json') -Raw | ConvertFrom-Json -AsHashtable
    $stage=$manifest.stages['R2-A']
    if ($Business) {
        $stage=$manifest.stages['R4']
        $fixture=$stage.businessFixtures[$targetDatabase]
        if ($fixture -cne 'business-businesse2e' -or $stage.schema -cne 'round2b') { throw 'Invalid manifest' }
        $guard = @"
SELECT CASE WHEN DB_NAME()=N'LibrarySystem_Test_BusinessE2E'
    AND EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemSchema'
        AND CONVERT(nvarchar(32),value)=N'round2b')
    AND EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name=N'LibrarySystemFixture'
        AND CONVERT(nvarchar(32),value)=N'business-businesse2e')
    AND COL_LENGTH(N'dbo.Accounts',N'AccountVersion')=8
    AND (SELECT COUNT(*) FROM dbo.Accounts WHERE AccountID IN (1,2,3) AND IsEnabled=1 AND PasswordHash IS NOT NULL)=3
    AND (SELECT COUNT(*) FROM dbo.Accounts WHERE AccountID IN (4,5) AND IsEnabled=0 AND PasswordHash IS NULL)=2
    AND (SELECT COUNT(*) FROM dbo.Readers r JOIN dbo.Accounts a ON a.ReaderID=r.ReaderID
        WHERE r.ReaderID BETWEEN 1 AND 4 AND r.ReaderNumber=a.LoginName)=4
    AND EXISTS (SELECT 1 FROM dbo.BookCopies WHERE CopyID=6 AND BookID=3 AND IsBorrowed=0)
    AND NOT EXISTS (SELECT 1 FROM dbo.Loans WHERE LoanID>8 AND LoanStatus='BORROWED'
        AND (ReaderID BETWEEN 1 AND 4 OR CopyID BETWEEN 1 AND 10))
    AND NOT EXISTS (SELECT 1 FROM dbo.BookCopies c WHERE c.IsBorrowed<>CASE WHEN EXISTS
        (SELECT 1 FROM dbo.Loans l WHERE l.CopyID=c.CopyID AND l.LoanStatus='BORROWED') THEN 1 ELSE 0 END)
    AND HAS_PERMS_BY_NAME(NULL,NULL,'VIEW SERVER PERFORMANCE STATE')=1
    THEN 1 ELSE 0 END
"@
    } else {
    $guard = @"
SELECT CASE WHEN DB_NAME()=N'$targetDatabase' AND EXISTS (SELECT 1 FROM sys.extended_properties
    WHERE class=0 AND name=N'LibrarySystemSchema' AND CONVERT(nvarchar(32),value)=N'$($stage.schema)')
    AND EXISTS (SELECT 1 FROM sys.extended_properties
    WHERE class=0 AND name=N'LibrarySystemFixture' AND CONVERT(nvarchar(32),value)=N'$($stage.fixture)')
    AND EXISTS (SELECT 1 FROM dbo.BookCopies WHERE CopyID=6 AND BookID=3 AND IsBorrowed=0)
    AND NOT EXISTS (SELECT 1 FROM dbo.Accounts WHERE IsEnabled=1 OR PasswordHash IS NOT NULL)
    AND NOT EXISTS (SELECT 1 FROM dbo.Loans WHERE LoanID>$($stage.seed.Loans) AND
        NOT ((LoanStatus='RETURNED' AND ((ReaderID=2 AND CopyID=6) OR (ReaderID=4 AND CopyID=1)))
              OR (LoanStatus='CANCELLED' AND ReaderID=3 AND CopyID=6 AND
                  DATEDIFF_BIG(millisecond,BorrowedAt,CancelledAt)=30000)))
    AND HAS_PERMS_BY_NAME(NULL,NULL,'VIEW SERVER PERFORMANCE STATE')=1
    THEN 1 ELSE 0 END
"@
    }
    if ($sessionA -eq $sessionB -or (Invoke-ScalarTest $a $guard) -ne 1 -or
        (Invoke-ScalarTest $b $guard) -ne 1) {
        throw 'Use an isolated seed database and a login that can observe the lock test.'
    }
    foreach ($table in $stage.seed.Keys) {
        $predicate = if ($table -eq 'Loans') { "WHERE LoanID<=$($stage.seed.Loans)" } else { '' }
        if ($Business) {
            $id=@{Accounts='AccountID'; Readers='ReaderID'; ReaderCategories='ReaderCategoryID'; Loans='LoanID'
                BookCopies='CopyID'; Books='BookID'; BookCategories='BookCategoryID'}[$table]
            $predicate="WHERE [$id] BETWEEN 1 AND $($stage.seed[$table])"
        }
        if ((Invoke-ScalarTest $a "SELECT COUNT(*) FROM dbo.[$table] $predicate") -ne $stage.seed[$table]) {
            throw "Seed mismatch: $table"
        }
    }
    $adminSql=Get-Content (Join-Path $PSScriptRoot '../database/scripts/01a_admin.sql') -Raw -Encoding utf8
    $adminId=Invoke-ScalarTest $a "SELECT AccountID FROM dbo.Accounts WHERE RoleCode='ADMIN'"
    if (!$Business) { [void](Invoke-ScalarTest $a $adminSql) }
    if (!$adminId -or (Invoke-ScalarTest $a "SELECT COUNT(*) FROM dbo.Accounts WHERE RoleCode='ADMIN'") -ne 1 -or
        (Invoke-ScalarTest $a "SELECT AccountID FROM dbo.Accounts WHERE RoleCode='ADMIN'") -ne $adminId) {
        throw 'Repeated preset changed the account'
    }
    # 重放必须在脚本头部按预期错误号拒绝。外层事务兜底，不把其他失败当作保护生效。
    $probes=@(@('01_schema.sql',51001), @('02_seed.sql',51003), @('05_auth_environment.sql',51200))
    if ($Business) { $probes+=,@('01a_admin.sql',51010); $probes[1][1]=51002 }
    foreach ($test in $probes) {
        $batch = Get-Content (Join-Path $PSScriptRoot "../database/scripts/$($test[0])") -Raw -Encoding utf8
        $outer = $a.BeginTransaction()
        try {
            [void](Invoke-ScalarTest $a $batch $outer)
            throw "Existing fixture accepted $($test[0])"
        } catch [System.Data.Odbc.OdbcException] {
            if ($test[1] -notin $_.Exception.Errors.NativeError) { throw }
        } finally {
            if ($outer.Connection) { $outer.Rollback() }
            $outer.Dispose()
        }
    }
    if ((Invoke-ScalarTest $a $guard) -ne 1) { throw 'Replay guard changed the fixture' }
    if ($Business) {
        Write-Output 'DB-07 PASS: BusinessE2E round2b, 3 active samples, 2 disabled, replays rejected 51001/51002/51200/51010'
    } else {
        Write-Output 'DB-07 PASS: disabled and uncredentialed, preset ID preserved, replays rejected 51001/51003/51200'
    }
    $constraintSql = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'sql_constraints.sql') -Raw -Encoding utf8
    if ((Invoke-ScalarTest $a $constraintSql) -ne "PASS:$($stage.invalidWrites)") { throw 'SQL assertions failed' }
    Write-Output "DB-02 PASS: $($stage.invalidWrites) invalid writes, inventory, categories, FK rollback"
    Write-Output 'DB-08/09 PASS: UTC 599000/600000/600001 ms, immutable terms, live joins, overdue and limit'
    Write-Output 'DB-10 PASS: duplicate login rollback and no-history account/reader cleanup'
    Write-Output 'DB-14 PASS: positive smallint 1 and 32767 accepted, 32768 rejected and rolled back'
    Write-Output 'DB-11A PASS: 600+400 copies, inventory counts and explicit rollback'
    Write-Output 'DB-11B PASS: first row confirmed, second row FK_BookCopies_Book 547, no partial batch'

    # 重跑时保留已归还测试历史，固定时钟逐次向后推进，不依赖机器日期。
    $testTime=Invoke-ScalarTest $a "SELECT CONVERT(varchar(23),DATEADD(minute,2,
        ISNULL(MAX(BorrowedAt),CAST('2026-11-14T00:00:00' AS datetime2(3)))),126)
        FROM dbo.Loans WHERE LoanID>$($stage.seed.Loans) AND ReaderID BETWEEN 1 AND 4"
    $before=Invoke-ScalarTest $a 'SELECT COUNT(*) FROM dbo.Loans'
    if ((Invoke-ScalarTest $a (New-BorrowTest 1 3 'LIMIT')) -ne 0) { throw 'Limit ignored' }
    $testLoan = Test-LockRace (New-BorrowTest 2 3) (New-BorrowTest 3 3 'COPY') 'DB-03 last copy'
    if ($testLoan -le $stage.seed.Loans -or (Invoke-ScalarTest $a "SELECT COUNT(*) FROM dbo.Loans
        WHERE CopyID=6 AND LoanStatus='BORROWED' AND LoanID=$testLoan AND ReaderID=2
        AND BorrowPeriodDaysSnapshot=60 AND ReaderCategorySnapshot=N'研究生'") -ne 1) {
        throw 'Wrong copy allocation or snapshot'
    }
    $locked = "DECLARE @reader int,@copy int,@at datetime2(3)=DATEADD(second,30,CAST('$testTime' AS datetime2(3)));
        SELECT @reader=ReaderID FROM dbo.Readers WITH (UPDLOCK,HOLDLOCK,INDEX(PK_Readers)) WHERE ReaderID=2;
        SELECT @copy=CopyID FROM dbo.Loans WITH (UPDLOCK,HOLDLOCK) WHERE LoanID=$testLoan AND ReaderID=@reader;"
    $guardedClose = "WHERE LoanID=$testLoan AND ReaderID=@reader AND LoanStatus='BORROWED'"
    $returnSql = "$locked UPDATE dbo.Loans SET LoanStatus='RETURNED',ReturnedAt=@at $guardedClose;
        IF @@ROWCOUNT <> 1 THROW 51120,'Return failed',1;
        UPDATE dbo.BookCopies SET IsBorrowed=0 WHERE CopyID=@copy AND IsBorrowed=1; SELECT @@ROWCOUNT;"
    $cancel = "BEGIN TRANSACTION; $locked
        UPDATE dbo.Loans SET LoanStatus='CANCELLED',CancelledAt=@at $guardedClose
           AND @at BETWEEN BorrowedAt AND DATEADD(minute,10,BorrowedAt);
        DECLARE @result int=@@ROWCOUNT; ROLLBACK TRANSACTION; SELECT @result;"
    [void](Test-LockRace $returnSql $cancel 'DB-04 return vs cancel')
    if ((Invoke-ScalarTest $a "SELECT COUNT(*) FROM dbo.Loans l JOIN dbo.BookCopies c ON c.CopyID=l.CopyID
        WHERE l.LoanID=$testLoan AND l.LoanStatus='RETURNED' AND c.IsBorrowed=0") -ne 1) {
        throw 'Unexpected final loan state'
    }

    # 反向竞争使用全新借阅。败方只有成功从在借转为归还时才能尝试释放。
    $testTime = [DateTime]::Parse($testTime).AddMinutes(1).ToString('yyyy-MM-ddTHH:mm:ss')
    $reverseTxn=$a.BeginTransaction([Data.IsolationLevel]::ReadCommitted)
    try {
        $reverseId=Invoke-ScalarTest $a (New-BorrowTest 3 3) $reverseTxn
        $reverseTxn.Commit()
    } finally {
        if ($reverseTxn.Connection) { $reverseTxn.Rollback() }
        $reverseTxn.Dispose()
    }
    if ($reverseId -le $stage.seed.Loans) { throw 'Reverse race fixture missing' }
    $reverseLock="DECLARE @reader int,@copy int,@at datetime2(3)=DATEADD(second,30,CAST('$testTime' AS datetime2(3)));
        SELECT @reader=ReaderID FROM dbo.Readers WITH (UPDLOCK,HOLDLOCK,INDEX(PK_Readers)) WHERE ReaderID=3;
        SELECT @copy=CopyID FROM dbo.Loans WITH (UPDLOCK,HOLDLOCK) WHERE LoanID=$reverseId AND ReaderID=@reader;"
    $condition="WHERE LoanID=$reverseId AND ReaderID=@reader AND LoanStatus='BORROWED'"
    $cancelFirst="$reverseLock
        UPDATE dbo.Loans SET LoanStatus='CANCELLED',CancelledAt=@at $condition
            AND @at BETWEEN BorrowedAt AND DATEADD(minute,10,BorrowedAt);
        IF @@ROWCOUNT<>1 THROW 51137,'Cancellation failed',1;
        UPDATE dbo.BookCopies SET IsBorrowed=0 WHERE CopyID=@copy AND IsBorrowed=1;
        IF @@ROWCOUNT<>1 THROW 51138,'Wrong release count',1;
        SELECT 1;"
    $returnSecond="BEGIN TRANSACTION; $reverseLock
        UPDATE dbo.Loans SET LoanStatus='RETURNED',ReturnedAt=@at $condition;
        DECLARE @result int=@@ROWCOUNT;
        IF @result>0 UPDATE dbo.BookCopies SET IsBorrowed=0 WHERE CopyID=@copy AND IsBorrowed=1;
        ROLLBACK TRANSACTION; SELECT @result;"
    [void](Test-LockRace $cancelFirst $returnSecond 'DB-13 cancel vs return')
    if ((Invoke-ScalarTest $a "SELECT COUNT(*) FROM dbo.Loans l JOIN dbo.BookCopies c ON l.CopyID=c.CopyID
        JOIN dbo.BookInventory i ON c.BookID=i.BookID WHERE l.LoanID=$reverseId AND l.CopyID=6
        AND l.ReaderID=3 AND l.LoanStatus='CANCELLED' AND l.ReturnedAt IS NULL
        AND DATEDIFF_BIG(millisecond,l.BorrowedAt,l.CancelledAt)=30000 AND c.IsBorrowed=0
        AND i.TotalCopies=1 AND i.AvailableCopies=1") -ne 1) {throw 'Reverse state mismatch'}
    Write-Output 'DB-13 PASS: retained CANCELLED at +30 seconds, one release, inventory 1/1'

    $quotaLoan=Test-LockRace (New-BorrowTest 4 1) (New-BorrowTest 4 2 'LIMIT') 'DB-05 same reader, different books'
    if ((Invoke-ScalarTest $a "SELECT COUNT(*) FROM dbo.Loans WHERE ReaderID=4 AND LoanStatus='BORROWED'") -ne 1 -or
        (Invoke-ScalarTest $a 'SELECT AvailableCopies FROM dbo.BookInventory WHERE BookID=2') -ne 2) {
        throw 'Reader cap overrun or unrelated inventory changed'
    }
    $closeQuota = "BEGIN TRANSACTION;
        UPDATE dbo.Loans SET LoanStatus='RETURNED',ReturnedAt=DATEADD(second,30,BorrowedAt)
        WHERE LoanID=$quotaLoan AND ReaderID=4 AND CopyID=1 AND LoanStatus='BORROWED' AND BorrowPeriodDaysSnapshot=7;
        IF @@ROWCOUNT<>1 THROW 51123,'Wrong visitor loan',1;
        UPDATE dbo.BookCopies SET IsBorrowed=0 WHERE CopyID=1 AND IsBorrowed=1;
        IF @@ROWCOUNT<>1 THROW 51124,'Wrong visitor copy',1;
        COMMIT TRANSACTION; SELECT COUNT(*) FROM dbo.Loans;"
    $after=Invoke-ScalarTest $a $closeQuota
    if ($after -ne $before+3 -or (Invoke-ScalarTest $a $guard) -ne 1) { throw 'Final state mismatch' }
    Write-Output "Test UTC $testTime, loans $before -> $after, two returned, one cancelled, all preserved. No history removed."
} finally {
    $a.Dispose()
    $b.Dispose()
}
