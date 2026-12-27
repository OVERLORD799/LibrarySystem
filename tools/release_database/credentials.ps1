#requires -Version 5.1
# Only the three designated, randomly generated course logins are recoverable.
. (Join-Path $PSScriptRoot 'common.ps1')

function Get-LibraryDemoPath([string]$CredentialFile) {
    $path = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($CredentialFile)
    $folder = [IO.DirectoryInfo]::new([IO.Path]::GetDirectoryName($path))
    if ($folder.Name -cne 'secrets' -or [IO.Path]::GetFileName($path) -cne 'r5_demo.dpapi') {
        throw 'Use a dedicated secrets/r5_demo.dpapi outside the delivery package.'
    }
    if ($folder.Exists -and ($folder.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Use a real private directory.'
    }
    return $path
}

function Get-LibraryDemoAccounts {
    param([Parameter(Mandatory)][string]$CredentialFile)
    $path = Get-LibraryDemoPath $CredentialFile
    try {
        $text = [IO.File]::ReadAllText($path,[Text.Encoding]::UTF8)
        $sealed = ConvertTo-SecureString -String $text
        $data = [Net.NetworkCredential]::new('', $sealed).Password | ConvertFrom-Json
        $accounts = [ordered]@{}
        foreach ($login in 'librarian','20260001','20260002') {
            $secure = ConvertTo-SecureString -String $data.$login -AsPlainText -Force
            $accounts[$login] = [pscredential]::new($login,$secure)
        }
        return $accounts
    } catch {
        throw 'The protected course file is missing, invalid or belongs to another Windows user.'
    } finally {
        if ($sealed) { $sealed.Dispose() }
        $data = $null
    }
}

function New-LibraryDemoDigests([string]$SodiumDll,[string]$CredentialFile) {
    $path = Get-LibraryDemoPath $CredentialFile
    if (Test-Path -LiteralPath $path) { throw 'The private course file already exists. No activation or overwrite.' }
    $dll = (Resolve-Path -LiteralPath $SodiumDll).Path
    # The exact x64/v145 Release DLL in cmake/server_dependencies.cmake.
    if (![Environment]::Is64BitProcess -or
        (Get-FileHash -Algorithm SHA256 -LiteralPath $dll).Hash -cne '5E861C04254BB60AA8D99CEE03348BF35D7B8D184CB9417BD88B6DC746E21B1E') {
        throw 'Use x64 PowerShell and the pinned libsodium 1.0.23 DLL from the Release server.'
    }
    # Same entry point, Argon2id13 and MODERATE limits as auth/password_hasher.cpp.
    if (!('LibraryCourseSodium' -as [type])) {
        Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Text;
public static class LibraryCourseSodium {
    private const string Library = @"$dll";
    [DllImport(Library)] private static extern int sodium_init();
    [DllImport(Library)] private static extern int crypto_pwhash_alg_argon2id13();
    [DllImport(Library)] private static extern ulong crypto_pwhash_strbytes();
    [DllImport(Library)] private static extern ulong crypto_pwhash_opslimit_moderate();
    [DllImport(Library)] private static extern ulong crypto_pwhash_memlimit_moderate();
    [DllImport(Library)] private static extern int crypto_pwhash_str_alg([Out] byte[] dst, byte[] src,
        ulong length, ulong ops, ulong memory, int alg);
    [DllImport(Library)] private static extern int crypto_pwhash_str_verify(byte[] dst, byte[] src, ulong length);
    public static string Encode(string value) {
        if (sodium_init() < 0) throw new InvalidOperationException();
        byte[] data = Encoding.UTF8.GetBytes(value);
        byte[] output = new byte[crypto_pwhash_strbytes()];
        try {
            ulong length = (ulong)data.Length;
            if (crypto_pwhash_str_alg(output, data, length, crypto_pwhash_opslimit_moderate(),
                crypto_pwhash_memlimit_moderate(), crypto_pwhash_alg_argon2id13()) != 0 ||
                crypto_pwhash_str_verify(output, data, length) != 0)
                throw new InvalidOperationException();
            return Encoding.ASCII.GetString(output, 0, Array.IndexOf(output, (byte)0));
        } finally {
            Array.Clear(output, 0, output.Length);
            Array.Clear(data, 0, data.Length);
        }
    }
}
"@
    }
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))
    $selected = [ordered]@{}
    $digests = @{}
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = [byte[]]::new(15)
    try {
        for ($i=0; $i -le 10; $i++) {
            $random.GetBytes($bytes)
            $value = [Convert]::ToBase64String($bytes).Replace('+','-').Replace('/','_')
            $digests["p$i"] = [LibraryCourseSodium]::Encode($value)
            if ($i -le 2) { $selected[@('librarian','20260001','20260002')[$i]] = $value }
        }
        $sealed = ConvertTo-SecureString -AsPlainText -Force -String ($selected | ConvertTo-Json -Compress)
        $payload = [Text.Encoding]::UTF8.GetBytes((ConvertFrom-SecureString -SecureString $sealed))
        $out = New-LibraryPrivateFile $path
        try {
            $out.Write($payload,0,$payload.Length)
            $out.Flush($true)
        } finally { $out.Dispose() }
        $saved = Get-LibraryDemoAccounts -CredentialFile $path
        foreach ($login in $selected.Keys) {
            if ($saved[$login].GetNetworkCredential().Password -cne $selected[$login]) {
                throw 'Windows protection round-trip failed.'
            }
            $saved[$login].Password.Dispose()
        }
        return $digests
    } catch {
        throw 'Private course account preparation failed. No database has been created.'
    } finally {
        $value = $null
        $selected.Clear()
        [Array]::Clear($bytes,0,$bytes.Length)
        $random.Dispose()
        if ($sealed) { $sealed.Dispose() }
    }
}
