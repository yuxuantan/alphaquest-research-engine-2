param([Parameter(Mandatory = $true)][string]$Package)
$ErrorActionPreference = 'Stop'
$qualified = Join-Path $Package 'routing-qualification'
$manifest = Get-Content -LiteralPath (Join-Path $qualified 'AQMirrorQualificationRouting.manifest.json') -Raw | ConvertFrom-Json
$report = Get-Content -LiteralPath (Join-Path $Package 'results.json') -Raw | ConvertFrom-Json
$shared = $manifest.shared_runtime
if ($manifest.kind -ne 'qualification-router' -or $manifest.qualification_constraints.profile -cne 'AQ Mirror Qualification' -or
    $manifest.qualification_constraints.plugin -cne 'Paper Trader' -or $shared.source -cne 'AQMirrorQualificationRuntime.cs' -or
    $shared.source_sha256 -cnotmatch '^[0-9a-f]{64}$' -or
    $shared.dll -cne ('AQMirrorQualificationRuntime_' + $shared.source_sha256.Substring(0,12) + '.dll')) {
    throw 'Choose a verified shared-runtime Paper Trader qualification build.'
}
$sourceHash = (Get-FileHash -LiteralPath (Join-Path $qualified $shared.source) -Algorithm SHA256).Hash.ToLowerInvariant()
if ($sourceHash -cne $shared.source_sha256 -or $sourceHash -cne $report.artifact_sha256.('routing-qualification/' + $shared.source)) {
    throw 'Runtime source does not match the verification package.'
}
$directory = Join-Path $env:ProgramData 'AlphaQuest\MirrorQualification\runtime'
[IO.Directory]::CreateDirectory($directory) | Out-Null
function Publish-VerifiedFile([string]$InputPath, [string]$Filename, [string]$Expected) {
    if ($Expected -cnotmatch '^[0-9a-f]{64}$' -or (Get-FileHash -LiteralPath $InputPath -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) {
        throw "Verification manifest mismatch for $Filename."
    }
    $dest = Join-Path $directory $Filename
    if (!(Test-Path -LiteralPath $dest)) {
        $temp = Join-Path $directory ([guid]::NewGuid().ToString('N') + '.tmp')
        try {
            [IO.File]::Copy($InputPath, $temp, $false)
            if ((Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) { throw 'Staged checksum mismatch.' }
            [IO.File]::Move($temp, $dest)
        } finally { if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) } }
    }
    if ((Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected) {
        throw "Existing version has different bytes. Preserve the installed file and review the package: $Filename"
    }
    [PSCustomObject]@{ Path = $dest; Sha256 = $Expected }
}
$inspectorHash = $report.artifact_sha256.'InspectRouter.exe'
if ($inspectorHash -cnotmatch '^[0-9a-f]{64}$') { throw 'Missing verified inspector identity.' }
$runtime = Publish-VerifiedFile (Join-Path $qualified $shared.dll) $shared.dll $report.artifact_sha256.('routing-qualification/' + $shared.dll)
$inspector = Publish-VerifiedFile (Join-Path $Package 'InspectRouter.exe') ('InspectRouter_' + $inspectorHash.Substring(0,12) + '.exe') $inspectorHash
[PSCustomObject]@{ Utc = [DateTime]::UtcNow.ToString('o'); Runtime = $runtime; SourceSha256 = $sourceHash; Inspector = $inspector } | ConvertTo-Json -Depth 4
