#requires -Version 5.1
# A fresh restore. No overwrite, no backup modification, no dependency on the source user's DPAPI files.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$BackupFile,
    [Parameter(Mandatory)][ValidatePattern('\A[0-9A-Fa-f]{64}\z')][string]$ExpectedSha256,
    [Parameter(Mandatory)][string]$Database,
    [switch]$CompareToSource
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'media.ps1')
$inputFile = (Get-Item -LiteralPath $BackupFile -ErrorAction Stop)
if ($inputFile.PSIsContainer -or $inputFile.Name -cne 'LibrarySystem.bak' -or
    $inputFile.FullName -cnotmatch '^[A-Za-z]:\\') { throw 'Select the local LibrarySystem.bak file.' }
if ($CompareToSource -and $Database -ceq 'LibrarySystem') { throw 'Cannot compare a database to itself.' }
$db = Open-LibraryCourseConnection
$createdDirectory = $false
$createdFile = $false
try {
    Assert-LibraryNewTarget $db $Database
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $inputFile.FullName).Hash -ne $ExpectedSha256) {
        throw 'Backup SHA256 mismatch. No restore attempted.'
    }

    # The SQL service needs read access to this disposable copy only. Never modify the submitted media ACL.
    $id = [guid]::NewGuid().ToString('N')
    $dir = Join-Path ([IO.Path]::GetTempPath()) ("LibrarySystem-" + $id)
    $stage = Join-Path $dir 'course.tmp'
    New-LibraryMediaDirectory $dir
    $createdDirectory = $true
    [IO.File]::Copy($inputFile.FullName,$stage,$false)
    $createdFile = $true
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $stage).Hash -ne $ExpectedSha256) {
        throw 'Staged file checksum mismatch.'
    }
    "Input and staged SHA256 agree: $ExpectedSha256"
    Test-LibraryBackupMedia $db $stage

    # Generate two unused physical paths from the target instance defaults. Use neither original path.
    $files = Invoke-LibrarySql $db @'
SELECT CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultDataPath')) AS dataPath,
       CONVERT(nvarchar(4000),SERVERPROPERTY('InstanceDefaultLogPath')) AS logPath;
'@ -Table
    $params = @{
        dbName=$Database
        file=$stage
        dataFile=[IO.Path]::Combine($files.Rows[0].dataPath,($Database+'_'+$id+'.mdf'))
        logFile=[IO.Path]::Combine($files.Rows[0].logPath,($Database+'_'+$id+'_log.ldf'))
    }
    Assert-LibraryNewTarget $db $Database
    Invoke-LibrarySql $db @'
DECLARE @locked int, @dataExists int, @logExists int;
EXEC @locked=sys.sp_getapplock @Resource=@dbName,@LockMode='Exclusive',@LockOwner='Session',@LockTimeout=0;
IF @locked<0 THROW 51523,'Concurrent restore blocked.',1;
EXEC master.sys.xp_fileexist @dataFile,@dataExists OUTPUT;
EXEC master.sys.xp_fileexist @logFile,@logExists OUTPUT;
IF DB_ID(@dbName) IS NOT NULL OR EXISTS (SELECT 1 FROM sys.databases WHERE name=@dbName)
    OR EXISTS (SELECT 1 FROM sys.master_files WHERE physical_name IN (@dataFile,@logFile))
    OR ISNULL(@dataExists,1)<>0 OR ISNULL(@logExists,1)<>0
    THROW 51524,'Database or physical file already exists.',1;
RESTORE DATABASE @dbName FROM DISK=@file
    WITH FILE=1,CHECKSUM,RECOVERY,
         MOVE N'LibrarySystem' TO @dataFile,MOVE N'LibrarySystem_log' TO @logFile;
'@ $params -Execute
    $db.ChangeDatabase($Database)
    if ((Invoke-LibrarySql $db 'SELECT DB_NAME();') -cne $Database) { throw 'Unexpected database selected.' }
    "RESTORE DATABASE [$Database] WITH MOVE, CHECKSUM, RECOVERY PASS"
    Test-LibraryCourseDatabase $db
    if ($CompareToSource) { Compare-LibraryCourseDatabase $db }
} finally {
    $db.Dispose()
    if ($createdFile) { [IO.File]::Delete($stage) }
    if ($createdDirectory) { [IO.Directory]::Delete($dir,$false) }
}
