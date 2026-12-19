# Build into a fresh directory. Loading/recompiling installed chart studies is a separate operator action.
[CmdletBinding()]
param(
    [string]$Installation = "$env:ProgramFiles\TS Support\MultiCharts .NET64",
    [string]$Python = "python"
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$output = Join-Path $root ('build\signal-audit-' + [Guid]::NewGuid().ToString('N'))
$wrapper = Join-Path $output 'AQMultiAccountRouting.cs'
& $Python (Join-Path $PSScriptRoot 'build_multicharts_router.py') --shared-runtime --output $wrapper
if ($LASTEXITCODE -ne 0) { throw 'Could not package shared runtime' }
$manifest = Get-Content -Raw -LiteralPath (Join-Path $output 'AQMultiAccountRouting.manifest.json') | ConvertFrom-Json
$runtime = Join-Path $output $manifest.shared_runtime.dll
$compiler = Join-Path $env:windir 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$references = Get-ChildItem -LiteralPath $Installation -Filter '*.dll' |
    Where-Object { $_.Name -match '^PL.*\.dll$|interop.*\.dll$' } |
    ForEach-Object { '/reference:' + $_.FullName }
function Compile-StudyLibrary([string]$Source, [string]$Destination, [string[]]$StudyReferences) {
    & $compiler /nologo /target:library /platform:x64 /nowarn:0649 /r:System.Runtime.Serialization.dll /r:System.IO.Compression.dll /r:System.Windows.Forms.dll /r:System.Drawing.dll @references @StudyReferences "/out:$Destination" $Source
    if ($LASTEXITCODE -ne 0) { throw "Compilation failed for $Source" }
}
Compile-StudyLibrary (Join-Path $output $manifest.shared_runtime.source) $runtime @()
$check = New-Item -ItemType Directory -Path (Join-Path $output 'compile-check')
$functionDll = Join-Path $check.FullName 'AQMultiAccountRouting.dll'
Compile-StudyLibrary $wrapper $functionDll @("/r:$runtime")
$signals = Get-ChildItem (Join-Path $root 'multicharts\signals') -Recurse -Filter 'OFB_*_Signal.cs'
foreach ($signal in $signals) {
    $source = Join-Path $output $signal.Name
    if (Test-Path -LiteralPath $source) { throw "Duplicate signal name $($signal.Name)" }
    Copy-Item -LiteralPath $signal.FullName -Destination $source
    Compile-StudyLibrary $source (Join-Path $check.FullName ($signal.BaseName + '.dll')) @("/r:$runtime", "/r:$functionDll")
}
Push-Location -LiteralPath $root
try {
    & $Python -m alphaquest.multicharts_alert_contract $output (Join-Path $output 'notification-previews.json')
    if ($LASTEXITCODE -ne 0) { throw 'Signal notification compatibility check failed.' }
} finally { Pop-Location }
Write-Output "Compiled $($signals.Count) signals against $runtime"
