#requires -Version 7.0
# Never put private values on a command line or in a verification log.
[CmdletBinding(DefaultParameterSetName='Archive')]
param(
    [Parameter(Mandatory,ParameterSetName='Archive')][string]$Archive,
    [Parameter(Mandatory,ParameterSetName='Candidate')][string]$Candidate,
    [Parameter(ParameterSetName='Candidate')][switch]$HistoricalR51,
    [string]$Python='python'
)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
. (Join-Path $root 'tools/release_database/credentials.ps1')
. (Join-Path $root 'tools/local_credentials.ps1')
$protected=Join-Path $root 'secrets/r5_demo.dpapi'
$card=Join-Path $root 'secrets/r5_demo_card.secret'
$self=[Security.Principal.WindowsIdentity]::GetCurrent().User
foreach ($file in $protected,$card) {
    $acl=Get-Acl -LiteralPath $file
    $rules=@($acl.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]))
    if (!$acl.AreAccessRulesProtected -or $rules.Count -ne 1 -or $rules[0].IdentityReference -ne $self -or
        $rules[0].AccessControlType -ne 'Allow') { throw 'Private file ACL does not match current owner' }
}
$private=[Collections.Generic.List[string]]::new()
try {
    $demos=Get-LibraryDemoAccounts $protected
    $lines=[IO.File]::ReadAllLines($card,[Text.Encoding]::UTF8)
    if ($lines.Length -ne 5) {throw 'Invalid demonstration card'}
    if ($demos.Count -ne 3) {throw 'Unexpected demonstration accounts'}
    foreach ($name in 'librarian','20260001','20260002') {
        $entry=$demos[$name].GetNetworkCredential().Password
        if (@($lines | Where-Object {$_.StartsWith("$name / ",[StringComparison]::Ordinal) -and
            $_.EndsWith(" / $entry",[StringComparison]::Ordinal)}).Count -ne 1) {
            throw 'Demonstration card is not paired with the sealed credentials'
        }
        $private.Add($entry)
        $demos[$name].Password.Dispose()
    }
    foreach ($envName in 'dev','integration','Books','Readers','Loans','BusinessE2E') {
        $local=Get-LibraryProtectedAccounts $envName
        foreach ($login in $local.Values) {
            $private.Add($login.GetNetworkCredential().Password)
            $login.Password.Dispose()
        }
    }
    $exe=(Get-Command $Python -CommandType Application | Select-Object -First 1).Source
    if ($PSCmdlet.ParameterSetName -eq 'Candidate') {
        $scriptFile='check_course_access.py'
        $target=$Candidate
    } else {
        $scriptFile='release_privacy.py'
        $target=$Archive
    }
    $arguments=@('-I','-B',(Join-Path $PSScriptRoot $scriptFile),(Resolve-Path -LiteralPath $target).Path)
    if ($HistoricalR51) { $arguments += '--historical-r51' }
    $code=Invoke-LibraryPrivateProcess $exe $arguments (ConvertTo-Json -InputObject $private.ToArray() -Compress)
    if ($code -ne 0) {throw 'Private value comparison failed'}
    Write-Output 'PASS two owner-only ACLs, demonstration card pairs with all three sealed course accounts'
} finally {
    $lines=$null
    $entry=$null
    $private.Clear()
}
