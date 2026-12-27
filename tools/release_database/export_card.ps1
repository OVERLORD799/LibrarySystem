#requires -Version 5.1
[CmdletBinding()]
param([Parameter(Mandatory)][string]$CredentialFile, [Parameter(Mandatory)][switch]$ExportPrivateCard)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'credentials.ps1')
if (!$ExportPrivateCard) { throw 'Explicit offline handoff selection required.' }
$inputPath = Get-LibraryDemoPath $CredentialFile
$dest = Join-Path ([IO.Path]::GetDirectoryName($inputPath)) 'r5_demo_card.secret'
if (Test-Path -LiteralPath $dest) { throw 'Private card already exists. No overwrite.' }
$accounts = Get-LibraryDemoAccounts -CredentialFile $inputPath
$stream = New-LibraryPrivateFile $dest
try {
    $writer = [IO.StreamWriter]::new($stream,[Text.UTF8Encoding]::new($true))
    $writer.WriteLine('LibrarySystem | course demonstration only | keep offline and separate from the submission')
    $writer.WriteLine('Login / role / passphrase')
    $roles = @{'librarian'='Administrator';'20260001'='Reader';'20260002'='Reader at limit'}
    foreach ($login in $accounts.Keys) {
        $writer.WriteLine(('{0} / {1} / {2}' -f $login,$roles[$login],$accounts[$login].GetNetworkCredential().Password))
    }
    $writer.Flush()
    $stream.Flush($true)
} finally {
    if ($writer) { $writer.Dispose() }
    $stream.Dispose()
    foreach ($account in $accounts.Values) { $account.Password.Dispose() }
}
'Created secrets/r5_demo_card.secret for private handoff only. Do not add to Git or the submission package.'
