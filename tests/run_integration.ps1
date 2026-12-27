#requires -Version 7.0
[CmdletBinding()]
param(
    [ValidateSet('Release','Debug')][string]$Configuration='Release',
    [ValidateSet('setup','http','gui','all','dev','shutdown')][string]$Suite='all',
    [string]$BuildDirectory='build/msvc-x64',
    [string]$GuiBuildDirectory
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
. (Join-Path $root 'tools/local_credentials.ps1')
$python=(Get-Command python -CommandType Application | Select-Object -First 1).Source
$previous=$env:PYTHONPATH
Push-Location $root
try {
    $dependencies=(Join-Path $root 'build/verification/openapi_tool')
    if (Test-Path $dependencies) { $env:PYTHONPATH="$dependencies;$previous" }
    $accounts = if ($Suite -eq 'dev') { Get-LibraryProtectedAccounts dev }
                else { Get-LibraryProtectedAccounts integration -Create }
    $inputs=[ordered]@{}
    foreach ($login in $accounts.Keys) { $inputs[$login]=$accounts[$login].GetNetworkCredential().Password }
    $arguments=@('-X','utf8','-B','tests/auth_integration.py','--configuration',$Configuration,
                 '--suite',$Suite,'--build',$BuildDirectory)
    if ($GuiBuildDirectory) { $arguments+=@('--gui-build',$GuiBuildDirectory) }
    $result=Invoke-LibraryPrivateProcess $python $arguments ($inputs | ConvertTo-Json -Compress)
    if ($result -ne 0) { throw "Authentication verification failed (exit $result)." }
} finally {
    $inputs=$null
    $accounts=$null
    $env:PYTHONPATH=$previous
    Pop-Location
}
