#requires -Version 7.0
[CmdletBinding()]
param(
    [ValidatePattern('^(LibrarySystem_Dev|LibrarySystem_Test_(Integration|Books|Readers|Loans|BusinessE2E)|LibrarySystem_Test_R2B_Regression[a-zA-Z0-9_]{0,32})$')]
    [string]$Database = 'LibrarySystem_Test_R2B_Regression',
    [ValidatePattern('^\.\\[A-Za-z0-9_]+$')]
    [string]$Server = '.\SQLEXPRESS'
)
$ErrorActionPreference = 'Stop'
$schema = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../database/scripts/01_schema.sql') -Raw -Encoding utf8
$admin = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../database/scripts/01a_admin.sql') -Raw -Encoding utf8
$seed = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../database/scripts/02_seed.sql') -Raw -Encoding utf8
$authEnvironment = $Database -cin 'LibrarySystem_Dev','LibrarySystem_Test_Integration',
    'LibrarySystem_Test_Books','LibrarySystem_Test_Readers','LibrarySystem_Test_Loans','LibrarySystem_Test_BusinessE2E'
if ($authEnvironment) {
    $upgrade = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../database/scripts/05_auth_environment.sql') -Raw -Encoding utf8
} elseif ($Database -cnotmatch '^LibrarySystem_Test_R2B_Regression[a-zA-Z0-9_]{0,32}$') {
    throw 'Invalid database spelling'
}
$connection = [System.Data.Odbc.OdbcConnection]::new(
    "Driver={ODBC Driver 18 for SQL Server};Server=$Server;Database=master;Trusted_Connection=Yes;Encrypt=Yes;TrustServerCertificate=Yes;")
try {
    $connection.Open()
    $cmd = $connection.CreateCommand()
    $cmd.CommandTimeout = 60
    # 数据库名经过白名单限制；创建失败（含同名竞争）时不会执行任何后续批次。
    $cmd.CommandText = "SELECT DB_ID(N'$Database')"
    if ($cmd.ExecuteScalar() -isnot [DBNull]) {
        throw "Database $Database already exists. No changes made."
    }
    $cmd.CommandText = "CREATE DATABASE [$Database]"
    [void]$cmd.ExecuteNonQuery()
    Write-Output "Created $Database"
    $connection.ChangeDatabase($Database)
    $cmd.CommandText = 'SELECT DB_NAME()'
    if ($cmd.ExecuteScalar() -cne $Database) { throw 'Unexpected database context' }
    $cmd.CommandText = $schema
    [void]$cmd.ExecuteNonQuery()
    Write-Output '01_schema.sql OK'
    $cmd.CommandText = $admin
    [void]$cmd.ExecuteNonQuery()
    Write-Output '01a_admin.sql OK (disabled, no credentials)'
    $cmd.CommandText = $seed
    [void]$cmd.ExecuteNonQuery()
    Write-Output '02_seed.sql OK'
    if ($authEnvironment) {
        $cmd.CommandText = $upgrade
        [void]$cmd.ExecuteNonQuery()
        Write-Output '05_auth_environment.sql OK (activation pending)'
    }
} finally {
    if ($cmd) { $cmd.Dispose() }
    $connection.Dispose()
}
