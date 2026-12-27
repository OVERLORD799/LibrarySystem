#requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$BuildDirectory,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$DepsDirectory,
    [string]$SourceCache
)
$ErrorActionPreference = 'Stop'
# Under powershell.exe 5.1 -File, $PSScriptRoot can be empty in parameter defaults.
if (-not $DepsDirectory) { $DepsDirectory = Join-Path $PSScriptRoot '..\..\build\deps' }
if (-not $SourceCache) { $SourceCache = Join-Path $PSScriptRoot '..\..\build\distribution-sources' }
if (-not [Environment]::Is64BitProcess) { throw 'Use 64-bit PowerShell.' }
function Resolve-BuildPath([string]$Path) {
    return $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
}

$build = (Resolve-Path -LiteralPath $BuildDirectory).Path
$deps = (Resolve-Path -LiteralPath $DepsDirectory).Path
$output = Resolve-BuildPath $OutputDirectory
$sources = Resolve-BuildPath $SourceCache
if (Test-Path -LiteralPath $output) { throw 'OutputDirectory must be new. Existing files are never replaced.' }
foreach ($item in 'LibraryServer.exe','LibraryClient.exe','libsodium.dll','libsodium-1.0.23.LICENSE') {
    if (-not (Test-Path -LiteralPath "$build\bin\Release\$item" -PathType Leaf)) {
        throw "Missing Release build output: $item"
    }
}
$cache = Get-Content -LiteralPath "$build\CMakeCache.txt" -Encoding UTF8
if (($cache -notcontains 'LIBRARY_UI_DRIVER:BOOL=OFF') -or
    ($cache -notcontains 'CMAKE_GENERATOR:INTERNAL=Visual Studio 18 2026') -or
    ($cache -notcontains 'CMAKE_GENERATOR_PLATFORM:INTERNAL=x64')) {
    throw 'Use the standard msvc-x64 Release build with LIBRARY_UI_DRIVER=OFF.'
}
$vs = ($cache | Where-Object { $_ -match '^CMAKE_GENERATOR_INSTANCE:INTERNAL=' }) -replace '^.*?=', ''
if (-not $vs) { throw 'Visual Studio instance missing from CMakeCache.txt' }
# Keep helper files in the build tree, never in the delivered program.
$helper = Join-Path $build 'distribution'
cmake -S $PSScriptRoot -B $helper -G 'Visual Studio 18 2026' -A x64 "-DCMAKE_GENERATOR_INSTANCE=$vs" "-DLIBRARY_DEPS_DIR=$deps"
if ($LASTEXITCODE -ne 0) { throw 'Launcher configuration failed.' }
cmake --build $helper --config Release --parallel 4
if ($LASTEXITCODE -ne 0) { throw 'Launcher build failed.' }
python -X utf8 "$PSScriptRoot\package_files.py" $build $output $deps $sources $vs
if ($LASTEXITCODE -ne 0) { throw 'Release packaging failed. Inspect the partial build and retry with a new output directory.' }
