# Stage a read-only helper and a paste-ready, SDK-checked indicator. No editor or workspace changes.
[CmdletBinding()]
param([string]$Installation = "$env:ProgramFiles\TS Support\MultiCharts .NET64")
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$output = Join-Path $root 'build\multicharts-alerts'
$python = Join-Path $root '.venv\Scripts\python.exe'
Push-Location -LiteralPath $root
try {
    & $python -E -s -c "import alphaquest.multicharts_alerts"
    if ($LASTEXITCODE -ne 0) { throw 'Check the project Python environment and tzdata.' }
    & (Join-Path $PSScriptRoot 'build_multicharts_audit.ps1') -Installation $Installation -ForAlerts
    $template = [IO.File]::ReadAllText((Join-Path $root 'multicharts\AQTradeFillAlerts.cs'))
    $study = Join-Path $output 'AQTradeFillAlerts.cs'
    [IO.File]::WriteAllText($study, $template.Replace('__ALPHAQUEST_ROOT__', $root))
    $references = Get-ChildItem -LiteralPath $Installation -Filter '*.dll' |
        Where-Object { $_.Name -match '^PL.*\.dll$|interop.*\.dll$' } |
        ForEach-Object { '/reference:' + $_.FullName }
    $check = Join-Path $output 'CompileCheck.dll'
    & "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:library /platform:x64 /r:System.Drawing.dll @references "/out:$check" $study
    if ($LASTEXITCODE -ne 0) { throw 'Indicator SDK check failed.' }
    & $python -E -s -m alphaquest.multicharts_alert_contract (Join-Path $root 'multicharts\signals') (Join-Path $output 'notification-previews.json')
    if ($LASTEXITCODE -ne 0) { throw 'Signal notification compatibility check failed.' }
    Write-Output "Paste this file into a C# Indicator named AQTradeFillAlerts: $study"
} finally {
    Pop-Location
}
