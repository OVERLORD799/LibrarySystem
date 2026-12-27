#requires -Version 7.0
[CmdletBinding(DefaultParameterSetName='Copy')]
param(
    [Parameter(Mandatory,ParameterSetName='Create')][switch]$Initialize,
    [Parameter(Mandatory,ParameterSetName='Copy')][ValidateSet('demo.admin','0001','读者乙')][string]$CopyFor,
    [Parameter(ParameterSetName='Create')][ValidateSet('Debug','Release')][string]$Configuration='Release'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'local_credentials.ps1')
if ($Initialize) {
    $config = (Resolve-Path (Join-Path $PSScriptRoot '../config/server.example.json')).Path
    $settings = Get-Content $config -Raw -Encoding utf8 | ConvertFrom-Json
    if ($settings.database.name -cne 'LibrarySystem_Dev' -or $settings.database.server -cne '.\SQLEXPRESS') {
        throw 'The development preset must point to the local LibrarySystem_Dev.'
    }
    $exe = (Resolve-Path (Join-Path $PSScriptRoot "../build/msvc-x64/bin/$Configuration/LibraryServer.exe")).Path
    $accounts = Get-LibraryProtectedAccounts dev -Create
    foreach ($login in $accounts.Keys) {
        $arguments = @('--config', $config)
        if ($login -ceq 'demo.admin') { $arguments += '--initialize-admin' }
        else { $arguments += @('--initialize-reader', $login) }
        $result = Invoke-LibraryPrivateProcess $exe $arguments $accounts[$login].GetNetworkCredential().Password
        if ($result -notin 0,5) { throw "Local activation failed for $login (exit $result). Keep the protected file." }
        Write-Output "$login activation exit $result (0 committed, 5 already set and unchanged)"
    }
} else {
    $accounts = Get-LibraryProtectedAccounts dev
    Set-Clipboard -Value $accounts[$CopyFor].GetNetworkCredential().Password
    Write-Output '已将本机开发账户密码复制到剪贴板。粘贴后请清空剪贴板及相关历史。'
}
