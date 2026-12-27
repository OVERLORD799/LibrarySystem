#requires -Version 7.0
[CmdletBinding()]
param(
    [ValidateSet('Debug','Release')][string]$Configuration = 'Release',
    [string]$BuildDirectory = 'build/msvc-x64',
    [string]$Config = 'config/server.example.json',
    [switch]$ServerOnly,
    [switch]$UseBundledDefaults
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$bin = (Resolve-Path (Join-Path $BuildDirectory "bin/$Configuration")).Path
$serverExe = Join-Path $bin 'LibraryServer.exe'
$clientExe = Join-Path $bin 'LibraryClient.exe'
$artifacts = Join-Path $root "build/verification/swarm/smoke/$Configuration"
[void][IO.Directory]::CreateDirectory($artifacts)
$settings = Get-Content -LiteralPath $Config -Raw -Encoding utf8 | ConvertFrom-Json
$original = $settings.database.name
$manifest = Get-Content (Join-Path $PSScriptRoot 'baselines.json') -Raw | ConvertFrom-Json -AsHashtable
$stage = $manifest.stages[$manifest.current]
# 负路径跟随当前阶段。所有列表均开放后保留一个固定的未知路径。
$missingRoute = '/api/unregistered-test-path'
foreach ($id in $stage.operations) {
    $route = if ($stage.routeOverrides -and $stage.routeOverrides[$id]) { $stage.routeOverrides[$id] } else { $manifest.routes[$id] }
    if ($id -notin $stage.implemented -and $route -match '^GET (/api/[^{} ]+) ') {
        $missingRoute = $Matches[1]
        if ($id -eq 'listBooks') { break }
    }
}
$instance = [guid]::NewGuid().ToString('N')
$handler = [Net.Http.HttpClientHandler]::new()
$handler.UseProxy = $false
$http = [Net.Http.HttpClient]::new($handler)
$http.Timeout = [TimeSpan]::FromSeconds(12)

function Get-LoopbackTestPort {
    $socket = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
    try { $socket.Start(); return $socket.LocalEndpoint.Port }
    finally { $socket.Stop() }
}

function Test-QtWindow([int]$Port, [string]$Scenario, [int]$Expected) {
    if ($ServerOnly) { return }
    $png = Join-Path $artifacts "$Scenario.png"
    $arguments = @('--smoke-test', '--snapshot', ('"{0}"' -f $png))
    if (!$UseBundledDefaults -or $Scenario -ne 'ready') { $arguments += @('--port', $Port) }
    $started = [DateTime]::UtcNow
    $client = Start-Process -FilePath $clientExe -WindowStyle Hidden -PassThru -ArgumentList $arguments
    try {
        if (-not $client.WaitForExit(22000)) { throw "Qt $Scenario timeout" }
        if ($client.ExitCode -ne $Expected -or !(Test-Path -LiteralPath $png)) {
            throw "Qt $Scenario returned $($client.ExitCode), expected $Expected"
        }
        $snapshot = Get-Item -LiteralPath $png
        if ($snapshot.Length -eq 0 -or $snapshot.LastWriteTimeUtc -lt $started) {
            throw "Missing fresh Qt $Scenario screenshot"
        }
        Write-Output "Qt $Scenario exit=$($client.ExitCode) snapshot=$Scenario.png"
    } finally {
        if (!$client.HasExited) { $client.Kill(); $client.WaitForExit() }
        $client.Dispose()
    }
}

function Test-HealthResponse([string]$Scenario, [int]$Expected) {
    $bundled = $UseBundledDefaults -and $Scenario -eq 'ready'
    if ($bundled) {
        if ((Get-FileHash -LiteralPath $Config).Hash -ne
            (Get-FileHash -LiteralPath (Join-Path $bin 'server.example.json')).Hash) {
            throw 'Bundled server configuration is stale or does not match -Config.'
        }
        $port = 18080
        if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
            throw 'The default port is in use. Existing services will not be stopped.'
        }
    } else {
        $port = Get-LoopbackTestPort
    }
    $settings.http.port = $port
    $configPath = Join-Path $artifacts 'server-test.json'
    $settings | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $configPath -Encoding utf8
    $stdout = Join-Path $artifacts "$Scenario.stdout.log"
    $stderr = Join-Path $artifacts "$Scenario.stderr.log"
    $launch = @{ FilePath=$serverExe; PassThru=$true; WindowStyle='Hidden'
                 RedirectStandardOutput=$stdout; RedirectStandardError=$stderr }
    if (!$bundled) { $launch.ArgumentList = @('--config', ('"{0}"' -f $configPath)) }
    $server = Start-Process @launch
    try {
        $url = "http://127.0.0.1:$port/api/health"
        $limit = [DateTime]::UtcNow.AddSeconds(12)
        do {
            if ($server.HasExited) { throw "Server failed. See $stderr" }
            $listening = (Get-Content -LiteralPath $stdout -Raw) -like "*$url*"
            if ($listening) { break }
            Start-Sleep -Milliseconds 100
        } while ([DateTime]::UtcNow -lt $limit)
        if (!$listening) { throw 'Server did not report readiness' }
        $listeners = @(Get-NetTCPConnection -State Listen -OwningProcess $server.Id -ErrorAction Stop)
        if ($listeners.Count -ne 1 -or $listeners[0].LocalAddress -ne '127.0.0.1' -or
            $listeners[0].LocalPort -ne $port) { throw 'Unexpected HTTP binding' }
        $response = $http.GetAsync($url).GetAwaiter().GetResult()
        $text = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        $body = $text | ConvertFrom-Json
        if ([int]$response.StatusCode -ne $Expected -or $response.Version.ToString() -ne '1.1' -or
            $response.Content.Headers.ContentType.MediaType -ne 'application/json' -or
            !$response.Headers.CacheControl.NoStore) { throw 'HTTP status or headers invalid' }
        if ($Expected -eq 200) {
            if ($body.status -cne 'ok' -or $body.database -cne 'up') { throw 'Invalid success body' }
        } else {
            if ($body.status -cne 'degraded' -or $body.database -cne 'down' -or
                $body.error.code -cne 'DB_UNAVAILABLE') { throw 'Invalid failure body' }
        }
        if ($text.Contains($settings.database.name) -or $text -match 'ODBC|SQLSTATE|Trusted_Connection') {
            throw 'Response exposes connection details'
        }
        Write-Output "GET $url HTTP/$($response.Version) $Expected $text"
        $text | Set-Content -LiteralPath (Join-Path $artifacts "$Scenario.json") -Encoding utf8
        $response.Dispose()
        $unknown = $http.GetAsync("http://127.0.0.1:$port$missingRoute").GetAwaiter().GetResult()
        if ([int]$unknown.StatusCode -ne 404) { throw 'Unexpected business route' }
        $unknown.Dispose()
        Write-Output "Planned or unknown route $missingRoute returned 404"
        Test-QtWindow $port $Scenario $(if ($Expected -eq 200) { 0 } else { 3 })
        if (!$ServerOnly) {
            $events = Get-Content -LiteralPath $stdout
            if ($events -notcontains "Qt GET /api/health $Expected" -or
                $events -notcontains "HTTP GET /api/health $Expected") {
                throw 'Missing separate Qt and HTTP server-side observations'
            }
            Write-Output "Server confirmed independent HTTP and Qt requests with status $Expected"
        }
    } finally {
        if (!$server.HasExited) { $server.Kill(); $server.WaitForExit() }
        $server.Dispose()
    }
}

try {
    Write-Output "Integration: $Configuration $(Get-Date -Format o)"
    $testFile = Join-Path $artifacts 'probe.json'
    foreach ($name in @('master', $original)) {
        $settings.database.name = $name
        $settings | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $testFile -Encoding utf8
        & $serverExe --config $testFile --probe
        if ($LASTEXITCODE -ne 0) { throw "Read-only ODBC probe failed for $name" }
    }
    Test-HealthResponse 'ready' 200
    $settings.database.name = "LibrarySystem_Missing_$instance"
    Test-HealthResponse 'unavailable' 503
    Test-QtWindow (Get-LoopbackTestPort) 'offline' 4
    $settings.database.name = $original
    $settings.http.port = 65536
    $settings | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $testFile -Encoding utf8
    & $serverExe --config $testFile --probe 2> (Join-Path $artifacts 'invalid-config.log')
    if ($LASTEXITCODE -ne 2) { throw 'Invalid port should be rejected' }
    Write-Output 'Invalid port rejected. Negative route check passed. PASS'
} finally {
    $http.Dispose()
}
