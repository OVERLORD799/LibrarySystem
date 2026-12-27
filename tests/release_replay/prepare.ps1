#requires -Version 5.1
# Accept only the six reserved fresh destinations. Never reuse an existing database.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Project,
    [Parameter(Mandatory)][ValidateSet('Auth','Books','Readers','Loans','BusinessE2E','Gui')][string]$Module
)
$ErrorActionPreference = 'Stop'
. (Join-Path $Project 'tools/release_database/common.ps1')
$name = 'LibrarySystem_Test_R2B_Regression_R5' + $Module
$fixture = if ($Module -ceq 'Auth') { 'round2b-integration' } elseif ($Module -ceq 'Gui') { 'business-businesse2e' } else { 'business-' + $Module.ToLowerInvariant() }
$source = Join-Path $Project 'database/scripts'
$db = Open-LibraryCourseConnection
try {
    $exists = Invoke-LibrarySql $db @'
SELECT CASE WHEN ISNULL(HAS_PERMS_BY_NAME(NULL,NULL,'VIEW ANY DATABASE'),0)<>1
    OR DB_ID(@dbName) IS NOT NULL OR EXISTS(SELECT 1 FROM sys.databases WHERE name=@dbName)
    THEN 1 ELSE 0 END;
'@ @{dbName=$name}
    if ($exists -ne 0) { throw 'Database exists or cannot confirm an unused database name.' }
    # Send only hashes from the current runner over a private stdin pipe. No account file is created.
    $data = [Console]::In.ReadToEnd() | ConvertFrom-Json
    if ($data.run -cnotmatch '^[0-9a-f]{32}$' -or $data.hashes.Count -ne 3) { throw 'Missing run identity.' }
    $values = @{dbName=$name; runId=$data.run; marker=$fixture}
    for ($i=0;$i -lt 3;$i++) {
        $encoded = $data.hashes[$i]
        if ($encoded.Length -ne 98 -or $encoded.IndexOf('argon2id') -ne 1 -or !$encoded.Contains('m=262144,t=3,p=1')) {
            throw 'Expected the production Argon2id profile.'
        }
        $values["p$i"] = $encoded
    }
    # Adapt only the integration fixture destination and marker in memory. Keep all seed/version preconditions.
    $auth = Get-Content -LiteralPath (Join-Path $source '05_auth_environment.sql') -Raw -Encoding utf8
    if ([regex]::Matches($auth,"N'LibrarySystem_Test_Integration'").Count -ne 2) { throw 'Review 05 script.' }
    $auth = $auth.Replace("N'LibrarySystem_Test_Integration'","N'$name'").Replace("N'round2b-integration'","N'$fixture'")
    $batches = foreach ($file in '01_schema.sql','01a_admin.sql','02_seed.sql') {
        Get-Content -LiteralPath (Join-Path $source $file) -Raw -Encoding utf8
    }
    Invoke-LibrarySql $db "CREATE DATABASE [$name];" -Execute
    $db.ChangeDatabase($name)
    if ((Invoke-LibrarySql $db 'SELECT DB_NAME();') -cne $name) { throw 'Wrong database selected.' }
    $tx = $db.BeginTransaction()
    try {
        foreach ($batch in $batches) { Invoke-LibrarySql $db $batch -Transaction $tx -Execute }
        Invoke-LibrarySql $db $auth -Transaction $tx -Execute
        $bind = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'accounts.sql') -Raw -Encoding utf8
        Invoke-LibrarySql $db $bind -Values $values -Transaction $tx -Execute
        $tx.Commit()
    } finally { $tx.Dispose() }
    "CREATED $name schema=round2b fixture=$fixture initial-accounts=5 enabled=3 loans=8"
} finally { $db.Dispose() }
