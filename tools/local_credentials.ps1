#requires -Version 7.0
# 只保存 Windows 当前用户 DPAPI 密文。开发和集成分别生成，禁止输出解密后的对象。
function Get-LibraryProtectedAccounts {
    param([ValidateSet('dev','integration')][string]$Environment, [switch]$Create)
    $folder = Join-Path $PSScriptRoot '../secrets'
    $file = Join-Path $folder "$Environment.dpapi"
    if (!(Test-Path -LiteralPath $file)) {
        if (!$Create) { throw 'Local protected accounts not prepared.' }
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
