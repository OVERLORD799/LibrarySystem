#requires -Version 7.0
# cmake --preset msvc-x64 -DLIBRARY_READER_OFFSCREEN_TEST=ON
# cmake --build --preset release --parallel 4
# pwsh -File tests/readers/run_offscreen.ps1
[CmdletBinding()]
param(
    [ValidateSet('Release','Debug')][string]$Configuration='Release',
    [string]$BuildDirectory='build/msvc-x64'
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$previous=$env:PYTHONPATH
Push-Location $root
try {
    $shared=Split-Path -Parent (git rev-parse --path-format=absolute --git-common-dir)
    . (Join-Path $shared 'tools/local_credentials.ps1')
    $python=(Get-Command python -CommandType Application | Select-Object -First 1).Source
    $env:PYTHONPATH="$root/tests;$shared/build/verification/openapi_tool;$previous"
    $accounts=Get-LibraryProtectedAccounts -Environment Readers
    $inputs=[ordered]@{}
    foreach ($login in $accounts.Keys) { $inputs[$login]=$accounts[$login].GetNetworkCredential().Password }
    $arguments=@('-X','utf8','-B','tests/readers/offscreen.py','--module','Readers','--configuration',
                 $Configuration,'--build',$BuildDirectory,'--suite','gui')
    $status=Invoke-LibraryPrivateProcess $python $arguments ($inputs | ConvertTo-Json -Compress)
    if ($status -ne 0) { throw "Reader UI verification failed (exit $status)." }
} finally {
    $accounts=$null
    $inputs=$null
    $env:PYTHONPATH=$previous
    Pop-Location
}
