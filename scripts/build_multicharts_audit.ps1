# Build a read-only SDK client with the same journal and identity readers as the router.
[CmdletBinding()]
param([string]$Installation = "$env:ProgramFiles\TS Support\MultiCharts .NET64")
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$output = Join-Path $root 'build\multicharts-audit'
New-Item -ItemType Directory -Force -Path $output | Out-Null
$sources = @('Core', 'Journal', 'Binary', 'History', 'Attribution') | ForEach-Object {
    Join-Path $root "multicharts\AQOrderMirror$_.cs"
}
$references = @('PLCommon', 'PLTradeManager', 'PLTypes', 'ATCenterProxy.interop') | ForEach-Object {
    '/reference:' + (Join-Path $Installation "$_.dll")
}
$exe = Join-Path $output 'ReadMultiChartsAudit.exe'
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe /platform:x64 "/out:$exe" /r:System.Web.Extensions.dll /r:System.Runtime.Serialization.dll /r:System.IO.Compression.dll @references @sources (Join-Path $PSScriptRoot 'read_multicharts_audit.cs')
if ($LASTEXITCODE -ne 0) { throw 'Could not compile the MultiCharts reader.' }
Write-Output $exe
