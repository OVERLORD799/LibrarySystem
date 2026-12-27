#requires -Version 5.1
# Run only from the extracted database directory. The backup is paired with this exact digest.
[CmdletBinding()]
param(
    [string]$Database = 'LibrarySystem',
    [switch]$CompareToSource
)
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'restore.ps1') -Database $Database -CompareToSource:$CompareToSource `
    -BackupFile (Join-Path $PSScriptRoot 'LibrarySystem.bak') `
    -ExpectedSha256 '7660E13B8B0702880E5BCF143A420DB10FA55BD9EC2368F055EA0DF170491591'
