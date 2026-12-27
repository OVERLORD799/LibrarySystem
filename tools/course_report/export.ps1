# Render a read-only document produced by build.py. No existing interactive document is touched.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$InputFile)
$ErrorActionPreference = 'Stop'
$source = (Resolve-Path -LiteralPath $InputFile).Path
if ([IO.Path]::GetExtension($source) -ne '.docx') { throw 'Expected .docx' }
$output = [IO.Path]::ChangeExtension($source, '.pdf')
if (Test-Path -LiteralPath $output) { throw 'Use a fresh output directory.' }

$editor = New-Object -ComObject Word.Application
$document = $null
$owned = $false
try {
    if ($editor.Documents.Count -ne 0 -or $editor.Visible) { throw 'Existing active editor. Stop.' }
    $owned = $true
    $editor.DisplayAlerts = 0
    $document = $editor.Documents.Open($source, $false, $true, $false)
    $document.ExportAsFixedFormat($output, 17)
    if (!(Test-Path -LiteralPath $output -PathType Leaf)) { throw 'PDF export failed' }
} finally {
    if ($document) {
        $document.Close(0)
        [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($document)
    }
    if ($owned) {
        try {
            # WPS can release its automation object on closing the last document.
            if (!$editor.Visible -and $editor.Documents.Count -eq 0) { $editor.Quit(0) }
        } catch [Runtime.InteropServices.COMException] {
            if ($_.Exception.HResult -notin @(-2147023170, -2147023174, -2147417848)) { throw }
        }
    }
    [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($editor)
}
