#requires -Version 5.1
# New deployment only. The normal deployment on a second PC restores LibrarySystem.bak.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][switch]$Create,
    [Parameter(Mandatory)][string]$SodiumDll,
    [Parameter(Mandatory)][string]$CredentialFile
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'credentials.ps1')
if (!$Create) { throw 'New deployment must be explicitly selected.' }
$db = Open-LibraryCourseConnection
try {
    Assert-LibraryNewTarget $db 'LibrarySystem'
    $ddl = Get-LibrarySqlFile '01_schema.sql'
    $seed = Get-LibrarySqlFile '06_course.sql'
    $null = Read-LibraryCourseSql 'verify.sql'
    $null = Read-LibraryCourseSql 'schema.sql'
    $digests = New-LibraryDemoDigests $SodiumDll $CredentialFile
    Assert-LibraryNewTarget $db 'LibrarySystem'
    # CREATE DATABASE cannot be in a user transaction. Failure leaves any new database intact for inspection.
    Invoke-LibrarySql $db 'CREATE DATABASE [LibrarySystem];' -Execute
    Invoke-LibrarySql $db @'
DECLARE @fresh uniqueidentifier=(SELECT database_guid FROM sys.database_recovery_status
                                 WHERE database_id=DB_ID(N'LibrarySystem'));
IF @fresh IS NULL THROW 51507, 'Cannot identify new course database.', 1;
EXEC sys.sp_set_session_context @key=N'LibrarySystemFreshR5',@value=@fresh,@read_only=1;
'@ -Execute
    $db.ChangeDatabase('LibrarySystem')
    $tx = $db.BeginTransaction()
    try {
        Invoke-LibrarySql $db $ddl -Transaction $tx -Execute
        Invoke-LibrarySql $db $seed -Transaction $tx -Values $digests -Execute
        Test-LibraryCourseDatabase $db $tx
        $tx.Commit()
        'Course schema and data committed once. Version round2b, release course-r5.'
    } finally { $tx.Dispose() }
    Test-LibraryCourseDatabase $db
} finally {
    if ($digests) { $digests.Clear() }
    $db.Dispose()
}
