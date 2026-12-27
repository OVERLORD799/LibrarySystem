using namespace System.Windows.Automation
#requires -Version 7.0
# Use a freshly copied distribution or an extracted package. Never configure the submission folder itself.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Program,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [ValidateSet('Photos','Workflow')][string]$Mode='Photos',
    [string]$DatabaseTools,
    [string]$Prefix
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'release_windows.ps1')
$root=Split-Path $PSScriptRoot
if (!$DatabaseTools) {$DatabaseTools=Join-Path $root 'tools/release_database'}
. (Join-Path $DatabaseTools 'credentials.ps1')
$accounts=Get-LibraryDemoAccounts -CredentialFile (Join-Path $root 'secrets/r5_demo.dpapi')
$folder=(Resolve-Path -LiteralPath $Program).Path
$launcher=(Resolve-Path -LiteralPath (Join-Path $folder 'scripts/LibraryLauncher.exe')).Path
$executable=(Resolve-Path -LiteralPath (Join-Path $folder 'client/LibraryClient.exe')).Path
$serverExe=(Resolve-Path -LiteralPath (Join-Path $folder 'server/LibraryServer.exe')).Path
$file=Join-Path $folder 'config/server.json'
$settings=Get-Content -LiteralPath $file -Raw -Encoding utf8 | ConvertFrom-Json
$database=$settings.database.name
if ($settings.database.server -cne '.\SQLEXPRESS' -or !$settings.database.trustedConnection -or
    $database -cnotmatch '^LibrarySystem_R5_(Screenshots|Package|QA)(_[a-zA-Z0-9_]{1,32})?$' -or
    ($Mode -ne 'Photos' -and $database -cmatch 'Screenshots')) {throw 'Only a dedicated, local, restored copy is allowed'}
$captures=[IO.Directory]::CreateDirectory($ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)).FullName
$connection=[Data.Odbc.OdbcConnection]::new(
    "Driver={ODBC Driver 18 for SQL Server};Server=.\SQLEXPRESS;Database=$database;Trusted_Connection=Yes;Encrypt=Yes;TrustServerCertificate=Yes;")
function Get-UiScalar([string]$Sql,[object[]]$Values=@()) {
    $cmd=$connection.CreateCommand()
    try {
        $cmd.CommandTimeout=10
        $cmd.CommandText=$Sql
        foreach ($value in $Values) {
            $arg=$cmd.Parameters.Add("p$($cmd.Parameters.Count)",[Data.Odbc.OdbcType]::NVarChar,200)
            $arg.Value=$value
        }
        $cmd.ExecuteScalar()
    } finally { $cmd.Dispose() }
}
function Invoke-UiLauncher([switch]$Stop,[int]$Expected=0) {
    $start=[Diagnostics.ProcessStartInfo]::new($launcher)
    $start.UseShellExecute=$false
    $start.CreateNoWindow=$true
    $start.WorkingDirectory=$folder
    $start.Environment['PATH']="$env:SystemRoot\system32;$env:SystemRoot"
    foreach ($key in @($start.Environment.Keys)) {
        if ($key -match '^QT|^CMAKE|^QML|^VSCMD') { [void]$start.Environment.Remove($key) }
    }
    $start.ArgumentList.Add('--quiet')
    if ($Stop) {$start.ArgumentList.Add('--stop')}
    $launch=[Diagnostics.Process]::Start($start)
    try {
        if (!$launch.WaitForExit(30000)) {throw 'Launcher did not return'}
        if ($launch.ExitCode -ne $Expected) { throw "Unexpected launcher result $($launch.ExitCode)" }
    } finally {$launch.Dispose()}
}
function Get-UiProcess([string]$Path) {
    $procName=[IO.Path]::GetFileNameWithoutExtension($Path)
    Get-Process -Name $procName -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq $Path}
}
function Start-UiPackage {
    if ((Get-UiProcess $executable) -or (Get-UiProcess $serverExe)) {throw 'Distribution already in use'}
    Invoke-UiLauncher
    $script:started=$true
    $script:client=Get-UiProcess $executable
    $script:server=Get-UiProcess $serverExe
    if (!$client -or !$server -or @($client).Count -ne 1 -or @($server).Count -ne 1) {throw 'Unexpected process pair'}
    $login=Wait-UiWindow '图书管理系统 · 登录'
    [void](Get-UiObject $login submit)
    $modules=$client.Modules
    foreach ($name in 'Qt6Core.dll','Qt6Widgets.dll','Qt6Network.dll','Qt6Gui.dll','Qt6Svg.dll','qwindows.dll') {
        $image=($modules | Where-Object ModuleName -eq $name).FileName
        if (!$image -or !$image.StartsWith("$folder\client\",[StringComparison]::OrdinalIgnoreCase)) { throw "Missing local $name" }
    }
    if ('Qt6Test.dll' -in $modules.ModuleName -or 'libsodium.dll' -in $modules.ModuleName -or
        ($server.Modules | Where-Object ModuleName -eq 'libsodium.dll').FileName -ne "$folder\server\libsodium.dll") {
        throw 'Unexpected runtime dependencies'
    }
    Write-Output "PASS packaged client $($client.Id), server $($server.Id), Qt and sodium loaded from package, Windows PATH only"
}
function Stop-UiPackage {
    if ($client -and !$client.HasExited) {
        foreach ($entry in [LibraryTestWindow]::List($client.Id).GetEnumerator()) {
            if ($entry.Value) { [LibraryTestWindow]::Close($client.Id,$entry.Key); Start-Sleep -Milliseconds 150 }
        }
        if (!$client.WaitForExit(5000)) {
            $client.Kill()
            $client.WaitForExit()
            Invoke-UiLauncher -Stop
            throw 'Client failed to close normally'
        }
    }
    if ($started) {
        Invoke-UiLauncher -Stop
        if ($server -and !$server.WaitForExit(3000)) {throw 'Server still running'}
        $script:started=$false
        Write-Output 'PASS client closed normally, launcher stopped the owned server'
    }
}
function Open-UiAccount([string]$Name,[string]$InputValue) {
    $login=Wait-UiWindow '图书管理系统 · 登录'
    $admin=$Name -ceq 'librarian'
    Set-UiInput $login loginName $Name
    Set-UiInput $login passwordEdit $InputValue -Private
    Invoke-UiAction $login submit
    $caption=if ($admin) {'图书管理系统 · 管理员工作台'} else {'图书管理系统 · 读者中心'}
    $w=Wait-UiWindow $caption
    Wait-UiLabel $w accountName ('^'+[regex]::Escape($Name)+'$')
    Wait-UiLabel $w connectionState '^连接正常$'
    $tabs=$w.FindAll([TreeScope]::Descendants,[PropertyCondition]::new([AutomationElement]::ControlTypeProperty,[ControlType]::CheckBox))
    $actual=@($tabs | Where-Object {$_.Current.AutomationId -match '\.sidebar\.nav\d+$'} | ForEach-Object {$_.Current.Name})
    $expected=if ($admin) {'首页|图书类别管理|图书管理|读者类别管理|读者管理|借阅记录查询（只读）'} else {'首页|图书查询与借阅|当前借阅|历史借阅|归还与撤销'}
    if (($actual -join '|') -cne $expected) {throw 'Role navigation mismatch'}
    return $w
}
function Disconnect-UiAccount($Work) {
    Invoke-UiAction $Work logout
    $next=Wait-UiWindow '图书管理系统 · 登录'
    Wait-UiLabel $next message '已安全退出登录'
    $field=Get-UiObject $next loginName Edit
    if ($field.GetCurrentPattern([ValuePattern]::Pattern).Current.Value) {throw 'Account name not cleared'}
    Write-Output 'PASS explicit logout acknowledged and local identity cleared'
}
function Save-CourseScreens {
    Save-UiCapture (Wait-UiWindow '图书管理系统 · 登录') login
    $work=Open-UiAccount librarian $accounts['librarian'].GetNetworkCredential().Password
    Save-UiCapture $work admin
    Open-UiPage $work 1 图书类别管理
    Wait-UiLabel $work rowCount '^共 8 条$'
    Save-UiCapture $work book_categories
    Open-UiPage $work 2 图书管理
    Wait-UiLabel $work rowCount '^共 24 条$'
    [void](Wait-UiCell $work 呐喊)
    Save-UiCapture $work books
    Select-UiCell $work 呐喊
    Invoke-UiAction $work editBook
    $edit=Wait-UiWindow 编辑图书
    [void](Get-UiObject $edit saveBookForm)
    if ((Get-UiObject $edit bookTitle Edit).GetCurrentPattern([ValuePattern]::Pattern).Current.Value -cne '呐喊') {throw 'Wrong book'}
    Save-UiCapture $edit edit_book
    Close-UiDialog $edit cancelBookForm
    Invoke-UiAction $work manageCopies
    $copies=Wait-UiWindow 馆藏副本管理
    Wait-UiLabel $copies rowCount '^共 [1-9][0-9]* 条$'
    Save-UiCapture $copies copies
    Close-UiDialog $copies
    Open-UiPage $work 3 读者类别管理
    Wait-UiLabel $work rowCount '^共 3 条$'
    Save-UiCapture $work reader_categories
    Open-UiPage $work 4 读者管理
    [void](Wait-UiCell $work 苏晴川)
    Save-UiCapture $work readers
    Open-UiPage $work 5 '借阅记录查询（只读）'
    [void](Wait-UiCell $work 已逾期)
    Save-UiCapture $work admin_loans
    Disconnect-UiAccount $work
    $work=Open-UiAccount '20260001' $accounts['20260001'].GetNetworkCredential().Password
    Save-UiCapture $work reader
    Open-UiPage $work 1 图书查询与借阅
    Select-UiCell $work 呐喊
    Save-UiCapture $work catalog
    Open-UiPage $work 3 历史借阅
    [void](Wait-UiCell $work 已撤销)
    [void](Wait-UiCell $work 已归还)
    Save-UiCapture $work history
    Disconnect-UiAccount $work
    $work=Open-UiAccount '20260002' $accounts['20260002'].GetNetworkCredential().Password
    Open-UiPage $work 2 当前借阅
    Wait-UiLabel $work rowCount '^共 3 条$'
    Select-UiCell $work 围城
    Save-UiCapture $work current
    Disconnect-UiAccount $work
}
$started=$false
try {
    $connection.Open()
    if ((Get-UiScalar 'SELECT DB_NAME()') -cne $database -or
        (Get-UiScalar "SELECT COUNT(*) FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemRelease' AND CONVERT(nvarchar(32),value)='course-r5'") -ne 1) {
        throw 'Restored release identity missing'
    }
    Write-Output "Mode=$Mode, DB=$database, port=$($settings.http.port)"
    Start-UiPackage
    if ($Mode -eq 'Photos') { Save-CourseScreens }
    else { . (Join-Path $PSScriptRoot 'release_gui_cases.ps1'); Test-UiWorkflow }
} catch {
    if ($started -and $client -and !$client.HasExited) {
        $wins=[LibraryTestWindow]::List($client.Id)
        Write-Output ('Application windows at failure ' + ($wins.Values -join ' ; '))
        foreach ($entry in $wins.GetEnumerator()) {
            if ($entry.Value -ceq '图书管理系统 · 管理员工作台' -or $entry.Value -ceq '图书管理系统 · 读者中心') {
                Save-UiCapture ([AutomationElement]::FromHandle($entry.Key)) failure_workspace
            }
        }
    }
    throw
} finally {
    $connection.Dispose()
    foreach ($account in $accounts.Values) {$account.Password.Dispose()}
    Stop-UiPackage
}
