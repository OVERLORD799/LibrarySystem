#requires -Version 7.0
[CmdletBinding()]
param(
    [ValidateSet('Release','Debug')][string]$Configuration='Release',
    [string]$Config,
    [ValidateSet('build/msvc-x64','build/r5/final')][string]$BuildDirectory='build/msvc-x64',
    [switch]$ServerOnly,
    [switch]$PassThru,
    [switch]$StopServer
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$bin=Join-Path $root "$BuildDirectory/bin/$Configuration"
$server=(Resolve-Path (Join-Path $bin 'LibraryServer.exe')).Path
if (!$Config) { $Config=Join-Path $root 'config/server.example.json' }
$file=(Resolve-Path -LiteralPath $Config).Path
$settings=Get-Content -LiteralPath $file -Raw -Encoding utf8 | ConvertFrom-Json
$port=[int]$settings.http.port
if ($port -lt 1 -or $port -gt 65535) { throw 'Invalid port' }
$ownerFolder=if ($BuildDirectory -eq 'build/msvc-x64') {'build'} else {$BuildDirectory}
$record=Join-Path $root "$ownerFolder/server-$port.json"

# 路径、启动时间与进程号同时匹配，避免误停其他服务或向错误端口提交凭据。
function Get-LibraryLocalServer {
    if (!(Test-Path -LiteralPath $record)) { return }
    $owner=Get-Content -LiteralPath $record -Raw | ConvertFrom-Json
    $app=Get-Process -Id $owner.id -ErrorAction SilentlyContinue
    if ($app -and $app.Path -eq $server -and $app.StartTime.ToUniversalTime().Ticks -eq $owner.started) {
        if ($owner.config -ne (Get-FileHash -LiteralPath $file).Hash -and !$StopServer) {
            throw 'Configuration changed. Stop the old server before restarting.'
        }
        return $app
    }
}
$app=Get-LibraryLocalServer
if ($StopServer) {
    if (!$app) { throw 'No matching server launched by this script.' }
    $app.Kill()
    $app.WaitForExit()
    Write-Output '已停止本脚本启动的服务端。原会话已失效。'
    return
}
if (!$ServerOnly) { $client=(Resolve-Path (Join-Path $bin 'LibraryClient.exe')).Path }
$created=$false
if (!$app) {
    $addresses=[Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    if ($addresses | Where-Object Port -eq $port) { throw "Port $port already in use. No new process started." }
    $app=Start-Process -FilePath $server -ArgumentList @('--config', ('"{0}"' -f $file)) -WindowStyle Hidden -PassThru
    $created=$true
}
$handler=[Net.Http.HttpClientHandler]::new()
$handler.UseProxy=$false
$handler.AllowAutoRedirect=$false
$http=[Net.Http.HttpClient]::new($handler)
$http.Timeout=[TimeSpan]::FromSeconds(7)
try {
    $until=[DateTime]::UtcNow.AddSeconds(18)
    while (!$app.HasExited -and [DateTime]::UtcNow -lt $until) {
        try {
            $response=$http.GetAsync("http://127.0.0.1:$port/api/health").GetAwaiter().GetResult()
            break
        } catch [Net.Http.HttpRequestException] { Start-Sleep -Milliseconds 150 }
    }
    if (!$response -or $app.HasExited) { throw '服务端无法启动，请检查配置和端口。' }
    $state=$response.Content.ReadAsStringAsync().GetAwaiter().GetResult() | ConvertFrom-Json
    if (!$response.IsSuccessStatusCode -or $state.status -ne 'ok' -or $state.database -ne 'up') {
        throw '数据库暂不可用，请检查 SQLEXPRESS 实例与配置文件。'
    }
    if ($created) {
        @{id=$app.Id; started=$app.StartTime.ToUniversalTime().Ticks; config=(Get-FileHash -LiteralPath $file).Hash} |
            ConvertTo-Json | Set-Content -LiteralPath $record -Encoding utf8
    }
    $window = if (!$ServerOnly) { Start-Process -FilePath $client -ArgumentList @('--port',$port) -PassThru }
    if ($PassThru) {
        return [pscustomobject]@{Server=$app; Client=$window; StartedServer=$created}
    }
    Write-Output "本机服务与数据库连接正常，端口 $port，进程 $($app.Id)。"
} catch {
    if ($created -and !$app.HasExited) { $app.Kill(); $app.WaitForExit() }
    throw
} finally {
    if ($response) { $response.Dispose() }
    $http.Dispose()
}
