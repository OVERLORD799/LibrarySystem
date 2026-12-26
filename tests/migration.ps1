#requires -Version 7.0
# 只新建隔离演练库。从本地不可变标签重建 R1，绝不连接现有 R1 库。
[CmdletBinding()]
param(
    [ValidatePattern('^LibrarySystem_Test_R2A_Migration[A-Za-z0-9_]{0,40}$')]
    [string]$Database = 'LibrarySystem_Test_R2A_Migration'
)
$ErrorActionPreference='Stop'
$root=Join-Path $PSScriptRoot '..'
function Get-R1Script([string]$Name) {
    $source = git -C $root show "v0.1.0:database/scripts/$Name"
    if ($LASTEXITCODE -ne 0) { throw 'Missing local baseline v0.1.0' }
    return $source -join "`n"
}
$schema=Get-R1Script '01_schema.sql'
$seed=Get-R1Script '02_seed.sql'
$upgrade=Get-Content -LiteralPath (Join-Path $root 'database/scripts/04_upgrade_r1_to_r2a.sql') -Raw -Encoding utf8
$connection=[Data.Odbc.OdbcConnection]::new(
    'Driver={ODBC Driver 18 for SQL Server};Server=.\SQLEXPRESS;Database=master;Trusted_Connection=Yes;Encrypt=Yes;TrustServerCertificate=Yes;')
function Invoke-MigrationSql([string]$Sql) {
    $command=$connection.CreateCommand()
    try { $command.CommandTimeout=45; $command.CommandText=$Sql; $command.ExecuteScalar() }
    finally { $command.Dispose() }
}
function Test-Refusal([int]$Expected) {
    try {
        Invoke-MigrationSql $upgrade
        throw 'Unsafe upgrade accepted'
    } catch [Data.Odbc.OdbcException] {
        if ($Expected -notin $_.Exception.Errors.NativeError) { throw }
    }
    if ($Expected -ne 51200 -and (Invoke-MigrationSql @'
SELECT CASE WHEN @@TRANCOUNT=0 AND COL_LENGTH('dbo.Loans','DueAt') IS NULL
    AND COL_LENGTH('dbo.ReaderCategories','MaxBorrowCount') IS NULL
    AND EXISTS(SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemSchema'
               AND CONVERT(nvarchar(32),value)='round1') THEN 1 ELSE 0 END
'@) -ne 1) { throw 'An unsuccessful upgrade changed the schema' }
    Write-Output "Rejected as expected: $Expected (no partial version)"
}
try {
    $connection.Open()
    if ((Invoke-MigrationSql "SELECT DB_ID(N'$Database')") -isnot [DBNull]) {
        throw "Database $Database already exists. No changes made."
    }
    Invoke-MigrationSql "CREATE DATABASE [$Database]"
    $connection.ChangeDatabase($Database)
    if ((Invoke-MigrationSql 'SELECT DB_NAME()') -cne $Database) { throw 'Wrong target' }
    Invoke-MigrationSql $schema
    Invoke-MigrationSql $seed
    Write-Output "Created $Database from v0.1.0 schema and seed (synthetic only)"
    $tables='Accounts','Readers','Books','BookCopies','ReaderCategories','BookCategories','Loans'
    foreach ($table in $tables) { Invoke-MigrationSql "SELECT * INTO #Before$table FROM dbo.$table" }
    # 仅供新建模拟库。独立提供的模拟历史台账，并非对 R1 真实历史的推断。
    Invoke-MigrationSql @'
CREATE TABLE #CategoryRules (ReaderCategoryID int PRIMARY KEY,CategoryName nvarchar(60) NOT NULL,
    MaxBorrowCount smallint NOT NULL,BorrowPeriodDays smallint NOT NULL,SourceNote nvarchar(100) NOT NULL);
CREATE TABLE #LoanEvidence (LoanID int PRIMARY KEY,ReaderID int NOT NULL,CopyID int NOT NULL,
    BorrowedAt datetime2(3) NOT NULL,DueAt datetime2(3) NOT NULL,ReaderCategorySnapshot nvarchar(60) NOT NULL,
    BorrowPeriodDaysSnapshot smallint NOT NULL,SourceNote nvarchar(100) NOT NULL);
INSERT #CategoryRules VALUES (1,N'本科生',5,30,N'synthetic-rules'),
    (2,N'研究生',10,60,N'synthetic-rules'),(3,N'教职工',20,90,N'synthetic-rules');
'@
    Test-Refusal 51204
    Invoke-MigrationSql @'
INSERT #LoanEvidence VALUES
 (1,1,1,'2026-10-01T08:00:00','2026-10-08T08:00:00',N'短期访客',7,N'synthetic-1'),
 (2,2,4,'2026-10-10T10:00:00','2026-12-09T10:00:00',N'研究生',60,N'synthetic-2'),
 (3,3,2,'2026-10-11T10:00:00','2027-01-09T10:00:00',N'教职工',90,N'synthetic-3'),
 (4,1,2,'2026-10-14T10:00:00','2026-11-13T10:00:00',N'本科生',30,N'synthetic-4');
UPDATE #CategoryRules SET MaxBorrowCount=0 WHERE ReaderCategoryID=1;
'@
    Test-Refusal 547
    Invoke-MigrationSql 'UPDATE #CategoryRules SET MaxBorrowCount=5 WHERE ReaderCategoryID=1'
    Invoke-MigrationSql $upgrade
    foreach ($table in $tables) {
        $columns=Invoke-MigrationSql "SELECT STRING_AGG(QUOTENAME(name), ',') WITHIN GROUP (ORDER BY column_id)
          FROM tempdb.sys.columns WHERE object_id=OBJECT_ID('tempdb..#Before$table')"
        if (!$columns -or (Invoke-MigrationSql "SELECT CASE WHEN EXISTS(
            SELECT $columns FROM dbo.$table EXCEPT SELECT * FROM #Before$table) OR EXISTS(
            SELECT * FROM #Before$table EXCEPT SELECT $columns FROM dbo.$table) THEN 0 ELSE 1 END") -ne 1) {
            throw "Changed old data in $table"
        }
    }
    if ((Invoke-MigrationSql @'
SELECT CASE WHEN EXISTS (SELECT LoanID,ReaderID,CopyID,BorrowedAt,DueAt,ReaderCategorySnapshot,
    BorrowPeriodDaysSnapshot FROM #LoanEvidence EXCEPT SELECT LoanID,ReaderID,CopyID,BorrowedAt,DueAt,
    ReaderCategorySnapshot,BorrowPeriodDaysSnapshot FROM dbo.Loans) OR EXISTS (
    SELECT ReaderCategoryID,CategoryName,MaxBorrowCount,BorrowPeriodDays FROM #CategoryRules EXCEPT
    SELECT ReaderCategoryID,CategoryName,MaxBorrowCount,BorrowPeriodDays FROM dbo.ReaderCategories)
    THEN 0 ELSE 1 END
'@) -ne 1) { throw 'Evidence mismatch' }
    Test-Refusal 51200
    Write-Output "DB-06 PASS: 7 old projections unchanged, rules and synthetic evidence matched, replay refused"
} finally { $connection.Dispose() }
