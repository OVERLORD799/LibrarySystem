using namespace System.Windows.Automation
#requires -Version 7.0
# Test both double-click entry points under a minimal PATH, on an unused extraction.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$Program)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'release_windows.ps1')
$folder=(Resolve-Path -LiteralPath $Program).Path
$settings=Get-Content -LiteralPath (Join-Path $folder 'config/server.json') -Raw -Encoding utf8 | ConvertFrom-Json
$port=$settings.http.port
if ($settings.database.server -cne '.\SQLEXPRESS' -or !$settings.database.trustedConnection -or
    $settings.database.name -cnotmatch '^LibrarySystem(_R5_Package(_[A-Za-z0-9]{1,24})?)?$') {
    throw 'Unexpected configuration'
}
function Find-PackagedProcess([string]$Relative) {
    $path=(Resolve-Path -LiteralPath (Join-Path $folder $Relative)).Path
    Get-Process -Name ([IO.Path]::GetFileNameWithoutExtension($path)) -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $path }
}
function Invoke-CourseEntry([string]$Name,[switch]$ConfirmStop) {
    $procInfo=[Diagnostics.ProcessStartInfo]::new("$env:SystemRoot\System32\cmd.exe")
    $procInfo.UseShellExecute=$false
    $procInfo.WorkingDirectory=$folder
    $procInfo.CreateNoWindow=$true
    $procInfo.Environment['PATH']="$env:SystemRoot\System32;$env:SystemRoot"
    foreach ($key in @($procInfo.Environment.Keys)) {
        if ($key -match '^QT|^CMAKE|^QML|^VSCMD') { [void]$procInfo.Environment.Remove($key) }
    }
    $procInfo.ArgumentList.Add('/d')
    $procInfo.ArgumentList.Add('/c')
    $procInfo.ArgumentList.Add($Name)
    $bat=[Diagnostics.Process]::Start($procInfo)
    $closed=$false
    try {
        $until=[DateTime]::UtcNow.AddSeconds(30)
        while (!$bat.WaitForExit(120)) {
            if ([DateTime]::UtcNow -gt $until) {throw 'Batch entry timed out'}
            if ($closed) {continue}
            $launcher=Find-PackagedProcess 'scripts/LibraryLauncher.exe'
            if (!$launcher) {continue}
            foreach ($window in [LibraryTestWindow]::List($launcher.Id).GetEnumerator()) {
                if ($window.Value -cne '图书管理系统') {continue}
                $owner=Get-CimInstance Win32_Process -Filter "ProcessId=$($launcher.Id)"
                if ($owner.ParentProcessId -ne $bat.Id) {throw 'Unexpected message box owner'}
                $dialog=[AutomationElement]::FromHandle($window.Key)
                # On this Windows UIA provider native MessageBox children can appear as Pane.
                # Check both the confirmation and the exact success text before closing our own box.
                $labels=@($dialog.FindAll([TreeScope]::Descendants,[Condition]::TrueCondition) |
                    Where-Object {$_.Current.IsEnabled} | ForEach-Object {$_.Current.Name})
                $confirmed='本目录的服务已停止，或原本就没有运行。' -cin $labels -and
                    ('确定' -cin $labels -or 'OK' -cin $labels)
                [LibraryTestWindow]::Close($launcher.Id,$window.Key)
                if (!$confirmed -or !$ConfirmStop) {throw 'Expected success confirmation is missing'}
                $closed=$true
            }
        }
        if ($bat.ExitCode -ne 0 -or $closed -ne $ConfirmStop.IsPresent) {
            throw "Unexpected batch result $($bat.ExitCode)"
        }
        Write-Output "PASS $Name exit=0 stop-dialog=$closed"
    } finally {$bat.Dispose()}
}
function Get-ListenerOwner {
    @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
}
if ((Find-PackagedProcess 'client/LibraryClient.exe') -or (Find-PackagedProcess 'server/LibraryServer.exe') -or
    (Find-PackagedProcess 'scripts/LibraryLauncher.exe') -or (Get-ListenerOwner)) {throw 'Use an idle copy and port'}
$started=$false
try {
    Invoke-CourseEntry '启动程序.bat'
    $started=$true
    $client=Find-PackagedProcess 'client/LibraryClient.exe'
    $server=Find-PackagedProcess 'server/LibraryServer.exe'
    if (@($client).Count -ne 1 -or @($server).Count -ne 1) {throw 'Client/server pair missing'}
    $login=Wait-UiWindow '图书管理系统 · 登录'
    [void](Get-UiObject $login submit)
    $listeners=@(Get-ListenerOwner)
    if ($listeners.Count -ne 1 -or $listeners[0].LocalAddress -cne '127.0.0.1' -or
        $listeners[0].OwningProcess -ne $server.Id) {throw 'Unexpected binding'}
    Invoke-CourseEntry '启动程序.bat'
    if ((Find-PackagedProcess 'client/LibraryClient.exe').Id -ne $client.Id -or
        (Find-PackagedProcess 'server/LibraryServer.exe').Id -ne $server.Id) {throw 'Unexpected duplicate process'}
    Write-Output "PASS login window, one pair on 127.0.0.1:$port, target=$($settings.database.name), no business writes"
} finally {
    if ($started) {
        if ($client -and !$client.HasExited) {
            if (!$client.CloseMainWindow() -or !$client.WaitForExit(6000)) {throw 'Client did not exit normally'}
        }
        Invoke-CourseEntry '停止服务.bat' -ConfirmStop
        if (!$server.WaitForExit(3000) -or (Get-ListenerOwner)) {throw 'Port not released'}
        Write-Output 'PASS confirmed stop in owned launcher dialog and port release'
    }
}
