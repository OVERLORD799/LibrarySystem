#requires -Version 7.0
# Read the protected demonstration file in-process. No passwords, digests, headers or bodies go to the log.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Program,
    [Parameter(Mandatory)][string]$Project,
    [ValidateSet('LibrarySystem_R5_QA','LibrarySystem_R5_QA_Final','LibrarySystem_R5_QA_Named')][string]$Database='LibrarySystem_R5_QA',
    [string]$DbTools
)
$ErrorActionPreference='Stop'
$qaRoot=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$delivered=(Resolve-Path -LiteralPath $Program).Path
$projectRoot=(Resolve-Path -LiteralPath $Project).Path
if (!$DbTools) {$DbTools=Join-Path $projectRoot 'tools/release_database'}
. (Join-Path $DbTools 'credentials.ps1')
$seedUsers=Get-LibraryDemoAccounts -CredentialFile (Join-Path $projectRoot 'secrets/r5_demo.dpapi')
$runId=[guid]::NewGuid().ToString('N').Substring(0,10)
$out=Join-Path $qaRoot "build/release_qa/$runId"
$copy=Join-Path $out '独立 验收'
if (Test-Path -LiteralPath $out) {throw 'New working directory required'}
if ($out.StartsWith($delivered+'\',[StringComparison]::OrdinalIgnoreCase)) {throw 'Must not change package contents'}
[void][IO.Directory]::CreateDirectory($out)
Copy-Item -LiteralPath $delivered -Destination $copy -Recurse
$config=Join-Path $copy 'config/server.json'
$settings=Get-Content -LiteralPath $config -Raw -Encoding UTF8 | ConvertFrom-Json
if ($settings.database.name -cne 'LibrarySystem' -or $settings.database.server -cne '.\SQLEXPRESS' -or
    !$settings.database.trustedConnection -or $settings.database.driver -cne 'ODBC Driver 18 for SQL Server') {
    throw 'Use a clean official package as input'
}
$testPort=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
$testPort.Start()
$port=$testPort.LocalEndpoint.Port
$testPort.Stop()
$settings.http.port=$port
$settings.database.name=$Database
$settings|ConvertTo-Json|Set-Content -LiteralPath $config -Encoding utf8NoBOM
$launcher=Join-Path $copy 'scripts/LibraryLauncher.exe'
$server=Join-Path $copy 'server/LibraryServer.exe'
$httpHandler=[Net.Http.HttpClientHandler]::new()
$httpHandler.UseProxy=$false
$httpHandler.AllowAutoRedirect=$false
$httpHandler.UseCookies=$false
$http=[Net.Http.HttpClient]::new($httpHandler)
$http.Timeout=[TimeSpan]::FromSeconds(14)
$http.BaseAddress=[uri]"http://127.0.0.1:$port/api/"
$connection=[Data.Odbc.OdbcConnection]::new(
  "Driver={ODBC Driver 18 for SQL Server};Server=.\SQLEXPRESS;Database=$Database;Trusted_Connection=Yes;Encrypt=Yes;TrustServerCertificate=Yes;")
$coverage=@{}
$okRoutes=[Collections.Generic.HashSet[string]]::new()
$count=[Collections.Generic.Dictionary[string,int]]::new()
$passes=[Collections.Generic.HashSet[string]]::new()
$started=$false

function Assert-Case([bool]$Truth,[string]$Why) {
    if (!$Truth) { throw [Data.DataException]::new($Why) }
}
function Confirm-Case([string]$Id,[string]$Evidence) {
    Assert-Case ($passes.Add($Id)) "Duplicate result $Id"
    Write-Host "PASS $Id $Evidence"
}
function Read-Scalar([string]$Sql,[object[]]$Values=@()) {
    $cmd=$connection.CreateCommand()
    try {
        $cmd.CommandText=$Sql
        $cmd.CommandTimeout=8
        foreach ($value in $Values) {
            $parameter=$cmd.Parameters.Add('v'+$cmd.Parameters.Count,[Data.Odbc.OdbcType]::NVarChar,300)
            $parameter.Value=$value
        }
        return $cmd.ExecuteScalar()
    } finally {$cmd.Dispose()}
}
function Assert-Target {
    Assert-Case ((Read-Scalar 'SELECT DB_NAME()') -ceq $Database) 'Wrong database'
    $check=Read-Scalar @'
SELECT COUNT(*) FROM sys.extended_properties WHERE class=0 AND
 ((name='LibrarySystemRelease' AND CONVERT(nvarchar(32),value)='course-r5')
 OR (name='LibrarySystemSchema' AND CONVERT(nvarchar(32),value)='round2b'))
'@
    Assert-Case ($check -eq 2) 'Missing database markers'
    Assert-Case ((Read-Scalar "SELECT COUNT(*) FROM sys.triggers WHERE name='TR_Loans_PreserveHistory' AND is_disabled=0") -eq 1) 'History guard absent'
}
function Invoke-Launcher([switch]$Stop) {
    $s=[Diagnostics.ProcessStartInfo]::new($launcher)
    $s.UseShellExecute=$false
    $s.CreateNoWindow=$true
    $s.WorkingDirectory=$out
    $s.Environment['PATH']="$env:SystemRoot\System32;$env:SystemRoot"
    $s.ArgumentList.Add('--quiet')
    if ($Stop) {$s.ArgumentList.Add('--stop')} else {$s.ArgumentList.Add('--server-only')}
    $p=[Diagnostics.Process]::Start($s)
    try {
        Assert-Case ($p.WaitForExit(30000)) 'Launcher timeout'
        Assert-Case ($p.ExitCode -eq 0) "Launcher exit $($p.ExitCode)"
    } finally { $p.Dispose() }
    $script:started=!$Stop
    $owned=@(Get-Process LibraryServer -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq $server})
    if ($Stop) {
        Assert-Case ($owned.Count -eq 0) 'Service still running'
        return
    }
    Assert-Case ($owned.Count -eq 1) 'Ambiguous server ownership'
    $script:serverPid=$owned[0].Id
    $script:serverBirth=$owned[0].StartTime.ToUniversalTime().Ticks
    $rows=@(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction Stop)
    Assert-Case ($rows.Count -eq 1 -and $rows[0].OwningProcess -eq $serverPid -and
        $rows[0].LocalAddress -ceq '127.0.0.1') 'Unowned or non-loopback listener'
    Write-Host "Listener pid=$serverPid IPv4 loopback only"
}
function New-RandomInput {
    return [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
}
function Start-Call([string]$Verb,[string]$Route,[string]$Key,$Payload) {
    Assert-Case ($Route -cmatch '^[a-z][a-zA-Z0-9/?&=._%+-]*$' -and !$Route.Contains('..')) 'Local paths only'
    $message=[Net.Http.HttpRequestMessage]::new([Net.Http.HttpMethod]::new($Verb),$Route)
    if ($Key) {$message.Headers.Authorization=[Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer',$Key)}
    if ($null -ne $Payload) {
        $encoded=ConvertTo-Json -InputObject $Payload -Compress -Depth 9
        $message.Content=[Net.Http.StringContent]::new($encoded,[Text.Encoding]::UTF8,'application/json')
    }
    $operation="$Verb /api/"+(($Route.Split('?')[0]) -replace '/\d+(?=/|$)','/{id}')
    return [pscustomobject]@{Job=$http.SendAsync($message); Request=$message; Route=$operation}
}
function Read-Call($Handle) {
    $reply=$null
    try {
        $reply=$Handle.Job.GetAwaiter().GetResult()
        $status=[int]$reply.StatusCode
        $route=$Handle.Route
        $content=$reply.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        Assert-Case ($reply.Content.Headers.ContentType.MediaType -ceq 'application/json') "$route non-JSON response"
        Assert-Case ($content -cnotmatch '(?i)password|argon2|ODBC Driver|SQLEXPRESS|SQLSTATE|exception|THROW|QA_INJECT') "$route private diagnostics"
        if ($route -cne 'POST /api/auth/login' -or $status -ne 200) {
            Assert-Case ($content -cnotmatch 'accessToken|Bearer ') "$route credential exposure"
        }
        $json=ConvertFrom-Json -InputObject $content -Depth 12
        $code=$json.error.code
        if ($status -ge 400) {
            Assert-Case ($code -cmatch '^[A-Z_]{3,48}$' -and $json.error.message.Length -gt 0) "$route missing error details"
        } else {
            Assert-Case (!$code) "$route unexpected business error"
            [void]$okRoutes.Add($route)
        }
        $coverage["$route $status"]++
        if (!$count.ContainsKey([string]$status)) {$count[[string]$status]=0}
        $count[[string]$status]++
        return [pscustomobject]@{Status=$status; Code=$code; Data=$json}
    } finally {
        if ($reply) {$reply.Dispose()}
        $Handle.Request.Dispose()
    }
}
function Invoke-Call([string]$Verb,[string]$Route,[string]$Key,$Payload=$null,[int]$Status=200,[string]$ErrorCode='') {
    $pending=Start-Call $Verb $Route $Key $Payload
    $response=Read-Call $pending
    Assert-Case ($response.Status -eq $Status -and [string]$response.Code -ceq $ErrorCode) (
        "$($pending.Route) expected $Status $ErrorCode, actual $($response.Status) $($response.Code)")
    if ($Status -eq 200 -and ($Route -eq 'auth/logout' -or ($Verb -eq 'DELETE' -and $Route -notmatch '^loans/'))) {
        Assert-Case ($response.Data.ok -eq $true) 'Missing write acknowledgment'
    }
    return $response.Data
}
function Get-Login([string]$Name,[string]$InputValue,[string]$Role='READER') {
    $data=@{loginName=$Name}
    $data.Add('password',$InputValue)
    if ($Role -eq 'REJECT') {
        [void](Invoke-Call POST auth/login '' $data 401 UNAUTHENTICATED)
        return
    }
    $identity=Invoke-Call POST auth/login '' $data
    $remaining=([datetimeoffset]$identity.expiresAt - [datetimeoffset]::UtcNow).TotalSeconds
    Assert-Case ($identity.role -ceq $Role -and $identity.accountId -gt 0 -and $identity.tokenType -ceq 'Bearer' -and
        $identity.accessToken.Length -ge 40 -and $remaining -ge 7180 -and $remaining -le 7201) 'Wrong identity or lifetime'
    if ($Role -eq 'ADMIN') {Assert-Case ($null -eq $identity.readerId) 'Admin bound to reader'}
    else {Assert-Case ($identity.readerId -gt 0) 'Reader without identity'}
    return $identity.accessToken
}
function Assert-Stock {
    $invalid=Read-Scalar @'
SELECT COUNT(*) FROM dbo.BookCopies c WHERE CONVERT(int,c.IsBorrowed)<>(
 SELECT COUNT(*) FROM dbo.Loans l WHERE l.CopyID=c.CopyID AND l.LoanStatus='BORROWED')
'@
    Assert-Case ($invalid -eq 0) 'One or more copy flags disagree with history'
    $invalid=Read-Scalar @'
SELECT COUNT(*) FROM dbo.BookInventory i WHERE
 i.TotalCopies<>(SELECT COUNT(*) FROM dbo.BookCopies c WHERE c.BookID=i.BookID)
 OR i.AvailableCopies<>(SELECT COUNT(*) FROM dbo.BookCopies c WHERE c.BookID=i.BookID AND c.IsBorrowed=0)
'@
    Assert-Case ($invalid -eq 0) 'Inventory totals disagree with copies'
}
function Get-BindingCount([string]$Number) {
    return Read-Scalar @'
SELECT COUNT(*) FROM dbo.Readers r FULL JOIN
 (SELECT ReaderID,LoginName FROM dbo.Accounts WHERE RoleCode='READER') a ON r.ReaderID=a.ReaderID
 WHERE a.LoginName=? OR r.ReaderNumber=?
'@ @($Number,$Number)
}
function New-ReaderPayload([string]$Number,[int]$Group,[string]$Name,[bool]$Active=$true) {
    return @{readerNumber=$Number;readerCategoryId=$Group;displayName=$Name;isActive=$Active}
}
function New-BookPayload([string]$Title,[int]$Group) {
    return @{title=$Title;bookCategoryId=$Group;author='独立验收';publisher=$null;isbn=$null}
}
function New-Enrollment($Fields,[string]$Initial) {
    $body=$Fields.Clone()
    $body.Add('initialPassword',$Initial)
    return $body
}

$exitCode=0
try {
    $connection.Open()
    Assert-Target
    Write-Host "QA run=$runId target=$Database candidate files=$((Get-ChildItem -LiteralPath $copy -Recurse -File).Count)"
    Write-Host "Server SHA256 $((Get-FileHash -LiteralPath $server -Algorithm SHA256).Hash)"
    Write-Host "Launcher SHA256 $((Get-FileHash -LiteralPath $launcher -Algorithm SHA256).Hash)"
    Invoke-Launcher
    . (Join-Path $PSScriptRoot 'contention.ps1')
    . (Join-Path $PSScriptRoot 'exercise.ps1')
    Assert-Case ($okRoutes.Count -eq 36) "Expected successful coverage of all 36 routes, got $($okRoutes.Count)"
    foreach ($route in ($coverage.Keys|Sort-Object)) {Write-Host "HTTP $route $($coverage[$route])"}
    Write-Host "SUMMARY passed=$($passes.Count) successfulRoutes=$($okRoutes.Count) methodPathStatuses=$($coverage.Count) requests=$(($count.Values|Measure-Object -Sum).Sum)"
} catch {
    $cause=$_.Exception
    $details=if ($cause -is [Data.DataException]) {$cause.Message} else {$cause.GetType().Name}
    $location=[IO.Path]::GetFileName($_.InvocationInfo.ScriptName)
    Write-Host "FAIL $details at $location line $($_.InvocationInfo.ScriptLineNumber)"
    foreach ($part in $_.ScriptStackTrace.Split([char]10)) {
        if ($part -match '([a-z_]+\.ps1):\D*(\d+)') {Write-Host "  $($Matches[1]) $($Matches[2])"}
    }
    $exitCode=1
} finally {
    $http.Dispose()
    $connection.Dispose()
    foreach ($item in $seedUsers.Values) {$item.Password.Dispose()}
    if ($started) {Invoke-Launcher -Stop; Write-Host 'Stopped owned service'}
}
exit $exitCode
