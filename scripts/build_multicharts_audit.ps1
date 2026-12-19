# Build a read-only SDK client with the same journal and identity readers as the router.
[CmdletBinding()]
param([string]$Installation = "$env:ProgramFiles\TS Support\MultiCharts .NET64", [switch]$ForAlerts)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$output = Join-Path $root 'build\multicharts-audit'
if ($ForAlerts) { $output = Join-Path $root 'build\multicharts-alerts' }
New-Item -ItemType Directory -Force -Path $output | Out-Null
$sources = @('Core', 'Journal', 'Binary', 'History', 'Attribution') | ForEach-Object {
    Join-Path $root "multicharts\AQOrderMirror$_.cs"
}
$references = @('PLCommon', 'PLTradeManager', 'PLTypes', 'ATCenterProxy.interop') | ForEach-Object {
    '/reference:' + (Join-Path $Installation "$_.dll")
}
$exe = Join-Path $output 'ReadMultiChartsAudit.exe'
if ($ForAlerts) { $exe = Join-Path $output 'ReadMultiChartsFillsV2.exe' }
# Embed the named order declarations in this reader so offline captures carry their reference.
$declarations = foreach ($file in Get-ChildItem (Join-Path $root 'multicharts\signals') -Recurse -Filter 'OFB_*_Signal.cs') {
    $source = [IO.File]::ReadAllText($file.FullName)
    $digest = (Get-FileHash -LiteralPath $file.FullName).Hash.ToLowerInvariant()
    $pattern = '(?:multiAccount\.Mirror(?<kind>MarketNextBar|MarketThisBar|Limit|StopLimit|Stop)\(\s*Contracts\.UserSpecified,|(?<kind>Market|Exit)\()\s*"(?<name>[^"\\]+)",\s*EOrderAction\.(?<action>BuyToCover|SellShort|Buy|Sell)\b'
    foreach ($match in [regex]::Matches($source, $pattern)) {
        $action = $match.Groups['action'].Value
        $side = if ($action -in 'Buy','BuyToCover') { 'Buy' } else { 'Sell' }
        $role = if ($action -in 'Buy','SellShort') { 'Entry' } else { 'Exit' }
        $kind = $match.Groups['kind'].Value
        if ($kind -in 'MarketNextBar','MarketThisBar','Exit') { $kind = 'Market' }
        'case "' + $file.BaseName + '/' + $match.Groups['name'].Value + '": return new { side="' + $side + '", role="' + $role + '", kind="' + $kind + '", source_sha256="' + $digest + '" };'
    }
}
$lookup = Join-Path $output 'SignalDeclarations.cs'
@('static class SignalDeclarations { public static object Find(string strategy, string name) { switch(strategy+"/"+name) {') +
    $declarations + 'default: return null; } } }' | Set-Content -Encoding UTF8 -LiteralPath $lookup
$sources += $lookup
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:exe /platform:x64 "/out:$exe" /r:System.Web.Extensions.dll /r:System.Runtime.Serialization.dll /r:System.IO.Compression.dll @references @sources (Join-Path $PSScriptRoot 'read_multicharts_audit.cs')
if ($LASTEXITCODE -ne 0) { throw 'Could not compile the MultiCharts reader.' }
Write-Output $exe
