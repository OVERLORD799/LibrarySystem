# Requires only PowerShell, curl.exe and the tar.exe included in Windows 11.
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$cache = Join-Path $PSScriptRoot '..\build\deps'
$prefix = Join-Path $cache 'qt-6.12.1'
$baseUrl = 'https://download.qt.io/online/qtsdkrepository/windows_x86/desktop/qt6_6121/qt6_6121_msvc2022_64/qt.qt6.6121.win64_msvc2022_64'
$packages = [ordered]@{
    qtbase  = '7e96dac9569f350c4e328be9f4a53ed18175ebfeec3e997cdd16832582ceb71e'
    qtsvg   = 'a45551f4e5876ad1b2cd8d969967f78f5040f3c31cf9991892a3da130b8ee739'
    qttools = '38870d9905d612d6801d2b2e0d2a1e48dc84a641f0674ee7106df3a80f820215'
}
if (-not (Test-Path -LiteralPath $cache)) { New-Item -Path $cache -ItemType Directory | Out-Null }
$marker = Join-Path $prefix '.library-qt-ready'
if (Test-Path -LiteralPath $marker) {
    Write-Output "Qt 6.12.1 already prepared at $prefix"
    return
}
foreach ($package in $packages.Keys) {
    $archive = Join-Path $cache "$package.7z"
    if (-not (Test-Path -LiteralPath $archive)) {
        $url = "$baseUrl/6.12.1-0-202611180427$package-Windows-Windows_11_24H2-MSVC2022-Windows-Windows_11_24H2-X86_64.7z"
        curl.exe --proto '=https' --fail --location --retry 2 --max-time 600 $url -o "$archive.part"
        if ($LASTEXITCODE -ne 0) { throw "Download failed: $package" }
        if ((Get-FileHash -LiteralPath "$archive.part" -Algorithm SHA256).Hash -ne $packages[$package]) {
            throw "SHA256 mismatch: $package"
        }
        Move-Item -LiteralPath "$archive.part" -Destination $archive
    }
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $packages[$package]) {
        throw "Invalid cached archive: $archive"
    }
}
if (Test-Path -LiteralPath $prefix) { throw "Unmanaged or incomplete Qt directory, inspect first: $prefix" }
New-Item -Path $prefix -ItemType Directory | Out-Null
foreach ($package in $packages.Keys) {
    Write-Output "Extracting verified $package"
    tar.exe -xf (Join-Path $cache "$package.7z") -C $prefix
    if ($LASTEXITCODE -ne 0) { throw "Extraction failed: $package" }
}
foreach ($file in 'lib/cmake/Qt6/Qt6Config.cmake','bin/uic.exe','bin/Qt6Network.dll','bin/Qt6Widgets.dll','bin/designer.exe','plugins/platforms/qwindows.dll') {
    if (-not (Test-Path -LiteralPath (Join-Path $prefix $file))) { throw "Missing Qt file: $file" }
}
Set-Content -LiteralPath $marker -Value '6.12.1-msvc2022-x64' -Encoding ascii
Write-Output "Qt SDK ready at $prefix"
