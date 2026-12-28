# Run from PowerShell 7. Only this fresh, isolated runtime can be started or stopped.
# A successful final stop displays the normal notification. Acknowledge it to complete the test.
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$source = Join-Path $root 'delivery/named/LibrarySystem_R5_Candidate/03_程序/可运行程序'
$testPath = Join-Path $root ('build/verification/r52/交付 启动 '+[Guid]::NewGuid().ToString('N'))
$target = 'LibrarySystem_R5_QA_R52Trial'
$port = 18180
if (Test-Path -LiteralPath $testPath) {throw 'Expected a new directory'}
if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {throw 'Port already used'}
Copy-Item -LiteralPath $source -Destination $testPath -Recurse
$settings = Join-Path $testPath 'config/server.json'
$launcher = Join-Path $testPath 'scripts/LibraryLauncher.exe'
$client = Join-Path $testPath 'client/LibraryClient.exe'
$server = Join-Path $testPath 'server/LibraryServer.exe'
$config = Get-Content -Raw -Encoding UTF8 -LiteralPath $settings | ConvertFrom-Json
if ($config.database.name -cne 'LibrarySystem' -or $config.database.server -cne '.\SQLEXPRESS') { throw 'Unexpected defaults' }

function Test-CourseStartupError([int]$Expected) {
    $r = & $launcher --server-only --quiet
    if ($LASTEXITCODE -ne $Expected -or $r -ne "LibraryLauncher result=$Expected") { throw 'Negative launcher test' }
    "PASS isolated server startup rejected with exit $Expected"
}

function Get-CourseOwnedProcess([string]$File) {
    $items = @(Get-Process -Name ([IO.Path]::GetFileNameWithoutExtension($File)) -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $File })
    if ($items.Count -ne 1) {throw 'Expected exactly one new test process at the private executable path'}
    return $items[0]
}

function Start-CourseBatch([string]$Name) {
    $entry = Join-Path $testPath $Name
    if ((Get-FileHash -LiteralPath $entry).Hash -ne (Get-FileHash -LiteralPath (Join-Path $source $Name)).Hash) {
        throw 'Changed batch file'
    }
    return Start-Process -FilePath $entry -WorkingDirectory $testPath -PassThru -WindowStyle Hidden
}

$originalPath = $env:Path
$started = $false
try {
    $env:Path = "$env:SystemRoot\System32;$env:SystemRoot"
    $config.http.port = $port
    # Never test with the formal database name.
    [IO.File]::WriteAllText($settings, '{')
    Test-CourseStartupError 3
    $config.database.name = 'LibrarySystem_R5_QA_' + [Guid]::NewGuid().ToString('N').Substring(0,20)
    [IO.File]::WriteAllText($settings, ($config | ConvertTo-Json))
    Test-CourseStartupError 6
    $config.database.name = $target
    [IO.File]::WriteAllText($settings, ($config | ConvertTo-Json))
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $port)
    $listener.Start()
    try {
        Test-CourseStartupError 5
        if (!$listener.Server.IsBound) {throw 'Existing listener was affected'}
    } finally { $listener.Stop() }
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $batch = Start-CourseBatch '启动程序.bat'
    $started = $true
    if (!$batch.WaitForExit(18000) -or $batch.ExitCode -ne 0) { throw 'Start script failed' }
    $app = Get-CourseOwnedProcess $client
    $service = Get-CourseOwnedProcess $server
    if (!$app.WaitForInputIdle(12000) -or $app.MainWindowHandle -eq 0) { throw 'No responsive window' }
    $timer.Stop()
    "PASS unmodified start BAT, Chinese and spaces, system-only PATH, responsive x64 client and packaged service in $($timer.ElapsedMilliseconds) ms"
    $tcp = @(Get-NetTCPConnection -LocalPort $port -State Listen)
    if ($tcp.Count -ne 1 -or $tcp[0].LocalAddress -ne '127.0.0.1' -or $tcp[0].OwningProcess -ne $service.Id) {
        throw 'Listener owner or address'
    }
    if ((Invoke-WebRequest -NoProxy -Uri "http://127.0.0.1:$port/api/health" -TimeoutSec 6).StatusCode -ne 200) {
        throw 'Health'
    }
    "PASS $target 127.0.0.1:$port /api/health HTTP 200"
    $second = Start-CourseBatch '启动程序.bat'
    if (!$second.WaitForExit(18000) -or $second.ExitCode -ne 0 -or
        (Get-CourseOwnedProcess $client).Id -ne $app.Id -or
        (Get-CourseOwnedProcess $server).Id -ne $service.Id) { throw 'Duplicate launch' }
    $null = & $launcher --stop --quiet
    if ($LASTEXITCODE -ne 10 -or $service.HasExited) { throw 'Stop with active client should be refused' }
    'PASS duplicate launch reused both processes; stop with open client refused with exit 10'
    # This test never enters credentials in the released login window.
    if (!$app.HasExited -and $app.Path -eq $client) { Stop-Process -InputObject $app -ErrorAction Stop }
    if (!$app.WaitForExit(5000)) { throw 'Test process cleanup' }
    'PASS closed own unauthenticated test process for cleanup; awaiting stop notification'
    $stop = Start-CourseBatch '停止服务.bat'
    if (!$service.WaitForExit(12000)) {throw 'Server still running'}
    if (!$stop.WaitForExit(120000) -or $stop.ExitCode -ne 0) {throw 'Confirm the stop message'}
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {throw 'Port in use'}
    $started = $false
    'PASS unmodified stop BAT, server exited and loopback port released'
} finally {
    $env:Path = $originalPath
    if ($started) {
        if ($app -and !$app.HasExited -and $app.Path -eq $client) { Stop-Process -InputObject $app }
        $null = & $launcher --stop --quiet
    }
}
