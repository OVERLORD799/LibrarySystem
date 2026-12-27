#requires -Version 7.0
# 只保存 Windows 当前用户 DPAPI 密文。开发和集成分别生成，禁止输出解密后的对象。
function Get-LibraryProtectedAccounts {
    param([ValidateSet('dev','integration','Books','Readers','Loans','BusinessE2E', IgnoreCase=$false)][string]$Environment, [switch]$Create)
    $folder = Join-Path $PSScriptRoot '../secrets'
    $file = Join-Path $folder "$Environment.dpapi"
    if (!(Test-Path -LiteralPath $file)) {
        if (!$Create) { throw 'Local protected accounts not prepared.' }
        # 若凭据文件丢失，不能为已经激活的库另造一份无法登录的密码。
        $db = switch -CaseSensitive ($Environment) {
            'dev' { 'LibrarySystem_Dev' }
            'integration' { 'LibrarySystem_Test_Integration' }
            default { "LibrarySystem_Test_$Environment" }
        }
        $marker = if ($Environment -in 'dev','integration') { "round2b-$Environment" }
                  else { 'business-' + $Environment.ToLowerInvariant() }
        $connection = [Data.Odbc.OdbcConnection]::new(
            "Driver={ODBC Driver 18 for SQL Server};Server=.\SQLEXPRESS;Database=$db;Trusted_Connection=Yes;Encrypt=Yes;TrustServerCertificate=Yes;")
        try {
            $connection.Open()
            $query = $connection.CreateCommand()
            $query.CommandText = @"
SELECT COUNT(*) FROM dbo.Accounts
WHERE DB_NAME()=N'$db' AND IsEnabled=0 AND PasswordHash IS NULL
  AND EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemFixture'
              AND CONVERT(nvarchar(32),value)=N'$marker')
  AND EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0 AND name='LibrarySystemSchema'
              AND CONVERT(nvarchar(32),value)=N'round2b')
  AND ((AccountID=1 AND LoginName=N'demo.admin' AND RoleCode='ADMIN' AND ReaderID IS NULL)
    OR (LoginName=N'0001' AND RoleCode='READER' AND ReaderID=1)
    OR (LoginName=N'读者乙' AND RoleCode='READER' AND ReaderID=2))
"@
            if ($query.ExecuteScalar() -ne 3) {
                throw "No matching uninitialized fixture. Restore the original protected file for $db."
            }
        } finally {
            if ($query) { $query.Dispose() }
            $connection.Dispose()
        }
        [void][IO.Directory]::CreateDirectory($folder)
        $sealed = [ordered]@{}
        foreach ($login in 'demo.admin','0001','读者乙') {
            $bytes = [System.Security.Cryptography.RandomNumberGenerator]::GetBytes(24)
            try {
                $value = [Convert]::ToBase64String($bytes)
                if ($Environment -eq 'integration' -and $login -eq '读者乙') {
                    # 覆盖中文、标点和不可裁剪的首尾空格。
                    $value = "  书!$value  "
                }
                $secure = ConvertTo-SecureString -AsPlainText -Force -String $value
                $sealed[$login] = ConvertFrom-SecureString -SecureString $secure
            } finally {
                [Array]::Clear($bytes, 0, $bytes.Length)
                $value = $null
                if ($secure) { $secure.Dispose() }
            }
        }
        # 创建后方可初始化。并发执行时不会覆盖先创建的文件。
        $out = [IO.File]::Open($file, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
        try {
            $data = [Text.Encoding]::UTF8.GetBytes(($sealed | ConvertTo-Json -Compress))
            $out.Write($data, 0, $data.Length)
            $out.Flush($true)
        } finally { $out.Dispose() }
    }
    $sealed = Get-Content -LiteralPath $file -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable
    $accounts = [ordered]@{}
    foreach ($login in 'demo.admin','0001','读者乙') {
        $accounts[$login] = [pscredential]::new($login, (ConvertTo-SecureString -String $sealed[$login]))
    }
    return $accounts
}

function Invoke-LibraryPrivateProcess {
    param([string]$Program, [string[]]$Arguments, [string]$PrivateInput)
    $info = [Diagnostics.ProcessStartInfo]::new($Program)
    $info.UseShellExecute = $false
    $info.RedirectStandardInput = $true
    foreach ($argument in $Arguments) { $info.ArgumentList.Add($argument) }
    $child = [Diagnostics.Process]::Start($info)
    $raw = [Text.Encoding]::UTF8.GetBytes($PrivateInput)
    try {
        $child.StandardInput.BaseStream.Write($raw, 0, $raw.Length)
        $child.StandardInput.BaseStream.Close()
        $child.WaitForExit()
        return $child.ExitCode
    } finally {
        [Array]::Clear($raw, 0, $raw.Length)
        $child.Dispose()
    }
}
