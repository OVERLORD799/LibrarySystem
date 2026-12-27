#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Books','Readers','Loans','BusinessE2E',IgnoreCase=$false)][string]$Module,
    [ValidateSet('Release','Debug')][string]$Configuration='Release',
    [string]$BuildDirectory='build/msvc-x64',
    [ValidateSet('setup','http','gui','review')][string]$Suite='http'
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$previous=$env:PYTHONPATH
Push-Location $root
try {
    $shared=Split-Path -Parent (git rev-parse --path-format=absolute --git-common-dir)
    if (!$shared -or !(Test-Path "$shared/.git") -or !(Test-Path "$shared/tests/baselines.json")) {
        throw 'Expected a local LibrarySystem worktree'
    }
    . (Join-Path $shared 'tools/local_credentials.ps1')
    $python=(Get-Command python -CommandType Application | Select-Object -First 1).Source
    $env:PYTHONPATH="$root/tests;$shared/build/verification/openapi_tool;$previous"
    $accounts=Get-LibraryProtectedAccounts -Environment $Module -Create:($Suite -eq 'setup')
    $inputs=[ordered]@{}
    foreach ($login in $accounts.Keys) { $inputs[$login]=$accounts[$login].GetNetworkCredential().Password }
    $runner=if ($Suite -eq 'setup') { 'tests/business_support.py' }
            elseif ($Suite -eq 'gui' -and $Module -ceq 'BusinessE2E') { 'tests/business_gui.py' }
            elseif ($Suite -eq 'review' -and $Module -ceq 'BusinessE2E') { 'tests/review_cases.py' }
            elseif ($Suite -ne 'http') { throw 'Unsupported suite' }
            elseif ($Module -ceq 'BusinessE2E') { 'tests/e2e/http_cases.py' }
            else { "tests/$($Module.ToLowerInvariant())/http_cases.py" }
    if (!(Test-Path -LiteralPath $runner)) { throw "Missing test runner $runner" }
    $arguments=@('-X','utf8','-B',$runner,'--configuration',$Configuration,
                 '--module',$Module,'--build',$BuildDirectory,'--suite',$Suite)
    $result=Invoke-LibraryPrivateProcess $python $arguments ($inputs | ConvertTo-Json -Compress)
    if ($result -ne 0) { throw "Business verification failed (exit $result)." }
} finally {
    $inputs=$null
    $accounts=$null
    $env:PYTHONPATH=$previous
    Pop-Location
}
