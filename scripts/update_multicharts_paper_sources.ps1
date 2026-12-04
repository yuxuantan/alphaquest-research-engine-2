# Run after the isolated paper charts are stopped and the Function's reviewed
# shared DLL reference has been selected in the .NET Study Editor.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$PreviousPackage,
    [Parameter(Mandatory)][string]$Package,
    [Parameter(Mandatory)][string]$BackupDirectory,
    [string]$StudyDirectory = (Join-Path $env:ProgramData 'TS Support\MultiCharts .NET64\StudyServer\Techniques\CS'),
    [ValidateSet('Check','Apply','Restore')][string]$Action = 'Check'
)
$ErrorActionPreference = 'Stop'
$utf8 = New-Object Text.UTF8Encoding($false, $true)
$sha = [Security.Cryptography.SHA256]::Create()
function Get-SourceHash([string]$Path) {
    $text = [IO.File]::ReadAllText($Path, $utf8).Replace("`r`n", "`n").TrimEnd([char]10) + "`n"
    return [BitConverter]::ToString($sha.ComputeHash($utf8.GetBytes($text))).Replace('-', '').ToLowerInvariant()
}
function Read-Package([string]$Directory) {
    $manifest = Get-Content -Raw -LiteralPath (Join-Path $Directory 'routing-qualification\AQMirrorQualificationRouting.manifest.json') | ConvertFrom-Json
    if ($manifest.kind -cne 'qualification-router' -or $manifest.qualification_constraints.profile -cne 'AQ Mirror Qualification' -or
        $manifest.qualification_constraints.plugin -cne 'Paper Trader') { throw 'Expected the dedicated Paper Trader package.' }
    return (Get-Content -Raw -LiteralPath (Join-Path $Directory 'results.json') | ConvertFrom-Json).artifact_sha256
}
function Get-PackageSource([string]$Directory, $Hashes, [string]$Name) {
    $member = 'routing-qualification/' + $Name + '.cs'
    $path = Join-Path $Directory $member
    if ($Hashes.$member -cnotmatch '^[0-9a-f]{64}$' -or (Get-FileHash -LiteralPath $path).Hash.ToLowerInvariant() -cne $Hashes.$member) {
        throw "Unverified paper package member $member"
    }
    return $path
}
$names = @('AQMirrorQualificationRouting','AQMirrorQualificationMonitor','AQMirrorQualificationRoutingSource',
    'AQQual_Noise_Signal','AQQual_OvernightBiasORB_Signal','AQQual_RelStrength_Signal',
    'AQQual_TwinContinuation_Signal','AQQual_VwapPullbackADX_Signal')
$PreviousPackage = (Get-Item -LiteralPath $PreviousPackage).FullName
$Package = (Get-Item -LiteralPath $Package).FullName
$old = Read-Package $PreviousPackage
$new = Read-Package $Package
$studyRoot = (Get-Item -LiteralPath $StudyDirectory).FullName.TrimEnd([IO.Path]::DirectorySeparatorChar)
$backup = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($BackupDirectory)
if (($backup + [IO.Path]::DirectorySeparatorChar).StartsWith($studyRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The backup must be outside the watched study directory.'
}
$rows = @(foreach ($name in $names) {
    $kind = if ($name -ceq 'AQMirrorQualificationRouting') { 'Function' } else { 'Strategy' }
    $file = "$name.$kind.CS"
    $path = Join-Path $studyRoot $file
    $before = Get-SourceHash (Get-PackageSource $PreviousPackage $old $name)
    $source = Get-PackageSource $Package $new $name
    $after = Get-SourceHash $source
    $actual = Get-SourceHash $path
    if ($actual -cne $before -and $actual -cne $after) { throw "Unreviewed installed source $file" }
    [pscustomobject]@{File=$file; Installed=$path; Source=$source; Backup=(Join-Path $backup $file); Before=$before; After=$after; Current=$actual}
})
$changed = @($rows | Where-Object { $_.Before -cne $_.After })
if ($Action -ne 'Check' -and $changed.Count -gt 0) {
    if ($Action -eq 'Apply') { [void][IO.Directory]::CreateDirectory($backup) }
    foreach ($row in $changed) {
        if (!(Test-Path -LiteralPath $row.Backup)) {
            if ($Action -ne 'Apply' -or $row.Current -cne $row.Before) { throw "Missing original backup for $($row.File)" }
            [IO.File]::Copy($row.Installed, $row.Backup, $false)
        }
        if ((Get-SourceHash $row.Backup) -cne $row.Before) { throw "Backup differs for $($row.File)" }
    }
    foreach ($row in $changed) {
        $target = if ($Action -eq 'Apply') { $row.After } else { $row.Before }
        if ((Get-SourceHash $row.Installed) -ceq $target) { continue }
        if ((Get-SourceHash $row.Installed) -cne $row.Current) { throw "Source changed after preflight: $($row.File)" }
        $inputPath = if ($Action -eq 'Apply') { $row.Source } else { $row.Backup }
        $temp = Join-Path $studyRoot ([Guid]::NewGuid().ToString('N') + '.tmp')
        try {
            [IO.File]::Copy($inputPath, $temp, $false)
            if ((Get-SourceHash $temp) -cne $target) { throw "Prepared source differs for $($row.File)" }
            [IO.File]::Replace($temp, $row.Installed, [System.Management.Automation.Language.NullString]::Value)
        } finally { if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) } }
        if ((Get-SourceHash $row.Installed) -cne $target) { throw "Installed source differs for $($row.File)" }
    }
}
[pscustomobject]@{Action=$Action; Utc=[datetime]::UtcNow.ToString('o'); Changed=@($changed.File | Where-Object { $_ }); Files=@(
    foreach ($row in $rows) { [pscustomobject]@{File=$row.File; Before=$row.Before; Reviewed=$row.After; Installed=Get-SourceHash $row.Installed} }
)} | ConvertTo-Json -Depth 4
