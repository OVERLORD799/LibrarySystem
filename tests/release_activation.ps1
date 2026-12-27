#requires -Version 7.0
# IT-03. Never reset any existing account. Only the newly created, named fixture is writable.
[CmdletBinding()]
param([string]$Build='build/r5/full',[ValidateSet('Release','Debug')][string]$Configuration='Release')
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$database='LibrarySystem_Test_R5_Activation'
$binary=(Resolve-Path (Join-Path $root "$Build/bin/$Configuration/LibraryServer.exe")).Path
$configPath=Join-Path $root 'build/verification/r5/activation.local.json'
$settings=Get-Content -Raw -Encoding utf8 (Join-Path $root 'config/integration.example.json') | ConvertFrom-Json
if ($settings.database.server -cne '.\SQLEXPRESS' -or !$settings.database.trustedConnection) { throw 'Local integrated SQL instance required' }
$channel=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
$channel.Start()
$settings.http.port=$channel.LocalEndpoint.Port
$channel.Stop()
$settings.database.name=$database
$settings.database.timeoutSeconds=10
$conn=[Data.Odbc.OdbcConnection]::new(
    'Driver={ODBC Driver 18 for SQL Server};Server=.\SQLEXPRESS;Database=master;Trusted_Connection=Yes;Encrypt=Yes;TrustServerCertificate=Yes;')
$children=[Collections.Generic.List[Diagnostics.Process]]::new()
function Get-ActivationScalar([string]$Sql) {
    $cmd=$conn.CreateCommand()
    try { $cmd.CommandTimeout=45; $cmd.CommandText=$Sql; $cmd.ExecuteScalar() } finally { $cmd.Dispose() }
}
function New-PrivateInput {
    [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(24))
}
function Start-ActivationProcess([string]$Login,[string]$InputValue) {
    $start=[Diagnostics.ProcessStartInfo]::new($binary)
    $start.UseShellExecute=$false
    $start.CreateNoWindow=$true
    $start.RedirectStandardInput=$true
    $start.StandardInputEncoding=[Text.UTF8Encoding]::new($false)
    $start.RedirectStandardError=$true
    $start.RedirectStandardOutput=$true
    $start.ArgumentList.Add('--config')
    $start.ArgumentList.Add($configPath)
    if ($Login -ceq 'demo.admin') { $start.ArgumentList.Add('--initialize-admin') }
    elseif ($Login) { $start.ArgumentList.Add('--initialize-reader'); $start.ArgumentList.Add($Login) }
    $child=[Diagnostics.Process]::Start($start)
    $children.Add($child)
    $child.StandardInput.Write($InputValue)
    $child.StandardInput.Close()
    return $child
}
function Read-ActivationExit($Child,[string]$InputValue) {
    if (!$Child.WaitForExit(20000)) { throw 'Activation timed out' }
    $output=$Child.StandardOutput.ReadToEnd()+$Child.StandardError.ReadToEnd()
    if ($InputValue -and $output.Contains($InputValue)) { throw 'Private data echoed' }
    return $Child.ExitCode
}
function Get-ActivationState {
    Get-ActivationScalar 'SELECT STRING_AGG(CONVERT(varchar(18),CONVERT(binary(8),AccountVersion),1),CHAR(44)) WITHIN GROUP (ORDER BY AccountID) FROM dbo.Accounts'
}
function Test-ActivationLogin([string]$Name,[string]$InputValue,[int]$Expected) {
    $data=@{loginName=$Name}
    $data.Add('password',$InputValue)
    $request=@{
        Uri="http://127.0.0.1:$($settings.http.port)/api/auth/login"
        Method='Post'; ContentType='application/json'; Body=[Text.Encoding]::UTF8.GetBytes(($data|ConvertTo-Json -Compress))
        SkipHttpErrorCheck=$true; NoProxy=$true; TimeoutSec=12; MaximumRedirection=0
    }
    $reply=Invoke-WebRequest @request
    if ($reply.StatusCode -ne $Expected) { throw 'Login status mismatch' }
    if ($Expected -eq 200) {
        $identity=$reply.Content | ConvertFrom-Json
        $role=if ($Name -ceq 'demo.admin') {'ADMIN'} else {'READER'}
        if (!$identity.accessToken -or $identity.role -cne $role) { throw 'Unexpected identity' }
        $response=Invoke-WebRequest -Uri "http://127.0.0.1:$($settings.http.port)/api/auth/logout" -Method Post -NoProxy -TimeoutSec 8 -Headers @{Authorization="Bearer $($identity.accessToken)"}
        if ($response.StatusCode -ne 200 -or !($response.Content|ConvertFrom-Json).ok) {throw 'Logout failed'}
    }
}
try {
    $conn.Open()
    if ((Get-ActivationScalar "SELECT DB_ID(N'$database')") -isnot [DBNull]) {
        throw 'Activation database already exists, no changes made.'
    }
    if ((Get-ActivationScalar "SELECT HAS_PERMS_BY_NAME(NULL,NULL,'VIEW SERVER PERFORMANCE STATE')") -ne 1) {
        throw 'Cannot observe concurrent lock waits'
    }
    [void][IO.Directory]::CreateDirectory((Split-Path $configPath))
    $settings | ConvertTo-Json | Set-Content -Encoding utf8NoBOM -LiteralPath $configPath
    [void](Get-ActivationScalar "CREATE DATABASE [$database]")
    $conn.ChangeDatabase($database)
    if ((Get-ActivationScalar 'SELECT DB_NAME()') -cne $database) {throw 'Wrong target'}
    foreach ($name in '01_schema','01a_admin','02_seed','05_auth_environment') {
        [void](Get-ActivationScalar (Get-Content -LiteralPath (Join-Path $root "database/scripts/$name.sql") -Raw -Encoding utf8))
    }
    if ((Get-ActivationScalar @'
SELECT COUNT(*) FROM dbo.Accounts WHERE IsEnabled=0 AND PasswordHash IS NULL
 AND EXISTS(SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemFixture' AND CONVERT(nvarchar(32),value)='activation-r5')
 AND EXISTS(SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemSchema' AND CONVERT(nvarchar(32),value)='round2b')
'@) -ne 5) {throw 'Not an unactivated test installation'}
    Write-Output "IT-03 new $database round2b / activation-r5 / 5 disabled accounts"
    $before=Get-ActivationState
    if ((Read-ActivationExit (Start-ActivationProcess 'demo.admin' '') '') -ne 2 -or (Get-ActivationState) -cne $before) {throw 'Empty input changed fixture'}
    Write-Output 'PASS empty private pipe rejected, exit=2, all versions unchanged'
    $first=New-PrivateInput
    $second=New-PrivateInput
    if ($first -ceq $second) {throw 'Independent input required'}
    # U is compatible with the initial login lookup, but both conditional updates need their own U/X lock.
    [void](Get-ActivationScalar 'BEGIN TRANSACTION; SELECT AccountID FROM dbo.Accounts WITH(UPDLOCK,HOLDLOCK,ROWLOCK,INDEX(PK_Accounts)) WHERE AccountID=1')
    try {
        $a=Start-ActivationProcess 'demo.admin' $first
        $b=Start-ActivationProcess 'demo.admin' $second
        $until=[DateTime]::UtcNow.AddSeconds(7)
        do {
            $waiting=Get-ActivationScalar "SELECT COUNT(DISTINCT s.host_process_id) FROM sys.dm_exec_sessions s
              JOIN sys.dm_exec_requests r ON s.session_id=r.session_id
              WHERE r.database_id=DB_ID() AND s.host_process_id IN ($($a.Id),$($b.Id))
              AND r.wait_type LIKE 'LCK[_]M[_]%' AND r.command='UPDATE'"
            if ($waiting -eq 2) { break }
            Start-Sleep -Milliseconds 35
        } while ([DateTime]::UtcNow -lt $until -and !$a.HasExited -and !$b.HasExited)
    } finally { [void](Get-ActivationScalar 'ROLLBACK TRANSACTION') }
    $left=Read-ActivationExit $a $first
    $right=Read-ActivationExit $b $second
    Write-Output "IT-03 observed waiting UPDATE processes=$waiting, exits=$left/$right"
    if ($waiting -ne 2 -or ($left,$right | Sort-Object) -join '/' -cne '0/5') {throw 'Expected observed race with exactly one winner'}
    $valid=@{}
    $valid['demo.admin']=if ($left -eq 0) {$first} else {$second}
    $loser=if ($left -eq 0) {$second} else {$first}
    foreach ($name in '0001','读者乙') {
        $valid[$name]=New-PrivateInput
        if ((Read-ActivationExit (Start-ActivationProcess $name $valid[$name]) $valid[$name]) -ne 0) {throw 'Sample initialization failed'}
    }
    $before=Get-ActivationState
    foreach ($name in $valid.Keys) {
        $other=New-PrivateInput
        if ((Read-ActivationExit (Start-ActivationProcess $name $other) $other) -ne 5) {throw 'Replay accepted'}
    }
    if ((Read-ActivationExit (Start-ActivationProcess 'R003' $other) $other) -ne 6 -or
        (Get-ActivationState) -cne $before) {throw 'Unexpected change on unauthorized activation'}
    if ((Get-ActivationScalar "SELECT COUNT(*) FROM dbo.Accounts WHERE IsEnabled=1 AND CHARINDEX('argon2id',PasswordHash)=2
        AND CHARINDEX('m=262144,t=3,p=1',PasswordHash)>0 AND DATALENGTH(PasswordHash)=98") -ne 3) {throw 'Unexpected credential format'}
    Write-Output 'PASS admin + 2 sample readers initialized, three replays exit=5, non-sample exit=6, all versions unchanged'
    $server=Start-ActivationProcess '' ''
    $line=$server.StandardOutput.ReadLineAsync()
    if (!$line.Wait(10000) -or $line.Result -cne "Listening on http://127.0.0.1:$($settings.http.port)/api/health") {throw 'Server not ready'}
    Test-ActivationLogin 'demo.admin' $loser 401
    foreach ($name in $valid.Keys) { Test-ActivationLogin $name $valid[$name] 200 }
    Write-Output 'IT-03 PASS losing input rejected, winner and both readers authenticated with correct roles and logged out'
} finally {
    $conn.Dispose()
    foreach ($child in $children) {
        if (!$child.HasExited) { $child.Kill(); $child.WaitForExit() }
        $child.Dispose()
    }
    $valid=$first=$second=$loser=$other=$null
}
