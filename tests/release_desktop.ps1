using namespace System.Windows.Automation
#requires -Version 7.0
[CmdletBinding()]
param([ValidateSet('build/msvc-x64','build/r5/final')][string]$BuildDirectory='build/msvc-x64')
# 只操作脚本本次启动的正式客户端。只读开发身份，密码经 ValuePattern 送入密码框。
$ErrorActionPreference='Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
. (Join-Path $PSScriptRoot '../tools/local_credentials.ps1')
function Wait-LibraryView([string]$Name) {
    $limit=[datetime]::UtcNow.AddSeconds(8)
    do {
        $client.Refresh()
        if ($client.HasExited) { throw 'Client exited early.' }
        if ($client.MainWindowTitle.EndsWith($Name)) {
            $window=[AutomationElement]::FromHandle($client.MainWindowHandle)
            if ($window.Current.ProcessId -eq $client.Id) {return $window}
        }
        Start-Sleep -Milliseconds 100
    } while ([datetime]::UtcNow -lt $limit)
    throw "Timeout waiting for $Name"
}
function Get-LibraryControls($Window,$Control) {
    $condition=[PropertyCondition]::new([AutomationElement]::ControlTypeProperty,$Control)
    $Window.FindAll([TreeScope]::Descendants,$condition)
}
function Invoke-LibraryButton($Window,$Caption) {
    $button=Get-LibraryControls $Window ([ControlType]::Button) | Where-Object {$_.Current.Name.Replace(' ','') -eq $Caption}
    if (!$button) {throw "No $Caption"}
    $button.GetCurrentPattern([InvokePattern]::Pattern).Invoke()
}
$accounts=Get-LibraryProtectedAccounts dev
$configuration = (Resolve-Path (Join-Path $PSScriptRoot '../config/server.example.json')).Path
$settings = Get-Content -LiteralPath $configuration -Raw -Encoding utf8 | ConvertFrom-Json
if ($settings.database.name -cne 'LibrarySystem_Dev' -or $settings.database.server -cne '.\SQLEXPRESS') {
    throw 'Only the local development configuration is allowed.'
}
$run = & (Join-Path $PSScriptRoot '../tools/start_local.ps1') -BuildDirectory $BuildDirectory -Config $configuration -PassThru
$client = $run.Client
try {
    [void](Wait-LibraryView 登录)
    Write-Output "PASS Release visible login, production process $($client.Id)"
    $modules = $client.Modules.ModuleName
    if ('qwindows.dll' -notin $modules -or 'Qt6Network.dll' -notin $modules -or
        'Qt6Test.dll' -in $modules -or 'libsodium.dll' -in $modules) { throw 'Unexpected desktop runtime' }
    $modules | Where-Object { $_ -match '^(Qt6|qwindows)' }
    foreach ($name in 'demo.admin','0001','读者乙') {
        $window=Wait-LibraryView 登录
        $inputs=@(Get-LibraryControls $window ([ControlType]::Edit))
        if ($inputs.Count -ne 2 -or !$inputs[1].Current.IsPassword) {throw "Credentials control mismatch $($inputs.Count)"}
        $inputs[0].GetCurrentPattern([ValuePattern]::Pattern).SetValue($name)
        $inputs[1].GetCurrentPattern([ValuePattern]::Pattern).SetValue($accounts[$name].GetNetworkCredential().Password)
        Invoke-LibraryButton $window 登录
        $caption=if ($name -eq 'demo.admin') {'管理员工作台'} else {'读者中心'}
        $workspaceView=Wait-LibraryView $caption
        Start-Sleep -Milliseconds 450
        $labels=Get-LibraryControls $workspaceView ([ControlType]::Text) | ForEach-Object {$_.Current.Name}
        if ($name -notin $labels -or '连接正常' -notin $labels) {throw 'Live account and status not found'}
        Invoke-LibraryButton $workspaceView 退出登录
        $again=Wait-LibraryView 登录
        Start-Sleep -Milliseconds 400
        $hints=Get-LibraryControls $again ([ControlType]::Text) | ForEach-Object {$_.Current.Name}
        if ('已安全退出登录。' -notin $hints) {throw 'Logout unconfirmed'}
        $cleared = @(Get-LibraryControls $again ([ControlType]::Edit))
        if ($cleared.Count -ne 2 -or !$cleared[1].Current.IsPassword -or
            $cleared[0].GetCurrentPattern([ValuePattern]::Pattern).Current.Value) { throw 'Prior name retained' }
        Write-Output "PASS $name $caption status + logout, cleared identity"
    }
} finally {
    if ($client -and !$client.HasExited) {
        [void]$client.CloseMainWindow()
        if(!$client.WaitForExit(3000)){ $client.Kill(); $client.WaitForExit() }
    }
    if ($run.StartedServer -and !$run.Server.HasExited) {
        $run.Server.Kill()
        $run.Server.WaitForExit()
    }
    $accounts=$null
}
