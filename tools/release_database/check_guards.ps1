#requires -Version 5.1
# Negative tests after the initial deployment and restore. No credentials required.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$BackupFile)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'media.ps1')
$backup = Get-Item -LiteralPath $BackupFile
$before = (Get-FileHash -LiteralPath $backup.FullName -Algorithm SHA256).Hash
$bad = if ($before[0] -eq '0') { '1' } else { '0' }
$bad += $before.Substring(1)
function Assert-LibraryRefusal([scriptblock]$Action,[string]$Pattern,[string]$Name) {
    try {
        $null = & $Action
    } catch {
        if ($_.Exception.Message -notlike $Pattern) { throw }
        "PASS rejected $Name"
        return
    }
    throw "No protection against $Name"
}

$db = Open-LibraryCourseConnection
try {
    if ((Invoke-LibrarySql $db "SELECT COUNT(*) FROM sys.databases WHERE name IN (N'LibrarySystem',N'LibrarySystem_RestoreValidation_R5');") -ne 2) {
        throw 'Initial source and validation restore required.'
    }
    Assert-LibraryRefusal {
        & (Join-Path $PSScriptRoot 'install.ps1') -Create -SodiumDll 'invalid' -CredentialFile 'invalid'
    } 'Database LibrarySystem already exists.*' 'course installation replay before credentials'
    Assert-LibraryRefusal {
        & (Join-Path $PSScriptRoot 'backup.ps1') -OutputDirectory $backup.DirectoryName
    } 'Output directory exists.*' 'backup reuse'
    Assert-LibraryRefusal {
        & (Join-Path $PSScriptRoot 'restore.ps1') -BackupFile $backup.FullName -Database 'LibrarySystem_RestoreValidation_R5' -ExpectedSha256 $bad
    } 'Database * already exists.*' 'existing validation database'
    Assert-LibraryRefusal {
        Assert-LibraryNewTarget $db 'LibrarySystem_Dev'
    } 'Rejected database name.*' 'development target'
    Assert-LibraryRefusal {
        Assert-LibraryNewTarget $db 'LibrarySystem_R5_Package_bad-name'
    } 'Rejected database name.*' 'invalid suffix'
    Assert-LibraryRefusal {
        & (Join-Path $PSScriptRoot 'restore.ps1') -BackupFile $backup.FullName -Database 'LibrarySystem_R5_Package_Guard' -ExpectedSha256 $bad
    } 'Backup SHA256 mismatch.*' 'wrong backup checksum before restore'
    Assert-LibraryNewTarget $db 'LibrarySystem_R5_Package_Guard'
    if ($before -cne (Get-FileHash -LiteralPath $backup.FullName -Algorithm SHA256).Hash) {
        throw 'Original backup changed.'
    }
    $db.ChangeDatabase('LibrarySystem')
    Test-LibraryCourseDatabase $db
    'PASS original backup unchanged and failed restore did not create a database'
} finally { $db.Dispose() }
