param(
    [Parameter(Mandatory = $true)][string]$OutputPath,
    [string]$InstallationPath = 'C:\Program Files\TS Support\MultiCharts .NET64'
)

$ErrorActionPreference = 'Stop'
$sdkDestination = Join-Path $OutputPath 'sdk'
$frameworkDestination = Join-Path $OutputPath 'framework'
New-Item -ItemType Directory -Force -Path $sdkDestination, $frameworkDestination | Out-Null

Get-ChildItem -LiteralPath $InstallationPath -File |
    Where-Object { $_.Name -match '^(PL|ATCenterProxy).*\.dll$' -or $_.Name -match 'interop.*\.dll$' } |
    Copy-Item -Destination $sdkDestination

$frameworkSource = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$references = @(
    'mscorlib.dll', 'System.dll', 'System.Core.dll', 'System.Drawing.dll',
    'System.Windows.Forms.dll', 'System.Runtime.Serialization.dll', 'System.Xml.dll',
    'System.Configuration.dll', 'System.Data.dll', 'System.Security.dll'
)
foreach ($reference in $references) {
    Copy-Item -LiteralPath (Join-Path $frameworkSource $reference) -Destination $frameworkDestination
}

$manifest = Get-ChildItem -LiteralPath $sdkDestination, $frameworkDestination -File |
    ForEach-Object {
        [PSCustomObject]@{
            File = $_.Directory.Name + '/' + $_.Name
            FileVersion = $_.VersionInfo.FileVersion
            SHA256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
        }
    }
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $OutputPath 'manifest.json') -Encoding UTF8
Write-Output ('SDK reference export written to ' + $OutputPath)
