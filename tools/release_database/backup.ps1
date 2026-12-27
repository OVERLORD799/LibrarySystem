#requires -Version 5.1
[CmdletBinding()]
param([Parameter(Mandatory)][string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'media.ps1')
$dir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
$file = Join-Path $dir 'LibrarySystem.bak'
if (Test-Path -LiteralPath $dir) { throw 'Output directory exists. No backup files will be overwritten.' }
$db = Open-LibraryCourseConnection
try {
    $db.ChangeDatabase('LibrarySystem')
    Test-LibraryCourseDatabase $db
    $db.ChangeDatabase('master')
    New-LibraryMediaDirectory $dir -Backup
    if (Test-Path -LiteralPath $file) { throw 'Backup exists. No overwrite.' }
    Invoke-LibrarySql $db @'
DECLARE @found int;
EXEC master.sys.xp_fileexist @file,@found OUTPUT;
IF ISNULL(@found,1)<>0 THROW 51522,'Backup file is not new.',1;
BACKUP DATABASE [LibrarySystem] TO DISK=@file
    WITH COPY_ONLY,CHECKSUM,NOFORMAT,NOINIT,NAME=N'LibrarySystem course full';
'@ @{file=$file} -Execute
    Test-LibraryBackupMedia $db $file
    "LibrarySystem.bak bytes=$((Get-Item -LiteralPath $file).Length) SHA256=$((Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash)"
} finally { $db.Dispose() }
