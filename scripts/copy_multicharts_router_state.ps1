# Copy stopped router state and verify a recovery copy without loading MultiCharts.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Save','Verify','Restore')][string]$Action,
    [Parameter(Mandatory)][string]$Source,
    [string]$Destination,
    [string]$ExpectedManifestSha256
)
$ErrorActionPreference = 'Stop'

function Hash-File([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()
}

function Require-OrdinaryItem([string]$Path, [bool]$Directory) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction Stop
    if ($item.PSIsContainer -ne $Directory -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Unexpected file type or link at $Path"
    }
}

function History-Files([string]$Parent, [string]$Relative) {
    foreach ($item in Get-ChildItem -LiteralPath $Parent -Force -ErrorAction Stop) {
        $member = "$Relative/$($item.Name)"
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected link at $member" }
        if ($item.PSIsContainer) {
            if ($member -cnotmatch '^orders\.journal\.history/(trades|p)(/[0-9a-f]{2})?$' -and
                $member -cnotmatch '^orders\.journal\.history/p/[0-9a-f]{2}/[0-9a-f]{62}$') {
                throw "Unknown settled-history directory $member"
            }
            History-Files $item.FullName $member
        } else {
            if ($member -cnotmatch '^orders\.journal\.history/(trades/[0-9a-f]{2}|p/[0-9a-f]{2}/[0-9a-f]{62})/[0-9a-f]{16}-[0-9a-f]{32}\.aqm$') {
                throw "Unknown settled-history file $member"
            }
            $member
        }
    }
}

function State-Files([string]$Root) {
    Require-OrdinaryItem (Join-Path $Root 'orders.journal') $false
    'orders.journal'
    if (Test-Path -LiteralPath (Join-Path $Root 'orders.journal.previous')) {
        Require-OrdinaryItem (Join-Path $Root 'orders.journal.previous') $false
        'orders.journal.previous'
    }
    $history = Join-Path $Root 'orders.journal.history'
    if (Test-Path -LiteralPath $history) {
        Require-OrdinaryItem $history $true
        History-Files $history 'orders.journal.history'
    }
}

function Confirm-Copy([string]$Root, [string]$Digest) {
    $manifestPath = Join-Path $Root 'router-backup.json'
    Require-OrdinaryItem $manifestPath $false
    if ($Digest -notmatch '^[a-fA-F0-9]{64}$' -or (Hash-File $manifestPath) -ne $Digest) {
        throw 'Backup manifest differs from the original save receipt.'
    }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    if ($manifest.format -cne 'aq-router-state-1') { throw 'Unknown backup format.' }
    $files = @(State-Files $Root)
    $expected = New-Object 'System.Collections.Generic.Dictionary[string,string]'
    foreach ($row in $manifest.files) { $expected.Add([string]$row.path,[string]$row.sha256) }
    if ($files.Count -ne $expected.Count) { throw 'Backup file membership differs.' }
    foreach ($name in $files) {
        if (!$expected.ContainsKey($name) -or (Hash-File (Join-Path $Root $name)) -cne $expected[$name]) {
            throw "Backup content differs at $name"
        }
    }
    if ([bool]$manifest.history_present -ne (Test-Path -LiteralPath (Join-Path $Root 'orders.journal.history'))) { throw 'Backup history root differs.' }
    return $manifest
}

$root = (Get-Item -LiteralPath $Source -ErrorAction Stop).FullName
Require-OrdinaryItem $root $true
if ($Action -eq 'Verify') {
    $manifest = Confirm-Copy $root $ExpectedManifestSha256
    [pscustomobject]@{action=$Action; files=$manifest.files.Count; manifest_sha256=$ExpectedManifestSha256} | ConvertTo-Json
    return
}
if (!$Destination) { throw 'Choose a new destination directory.' }
$target = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination).TrimEnd([IO.Path]::DirectorySeparatorChar)
$base = [IO.Path]::GetDirectoryName($target)
Require-OrdinaryItem $base $true
if ((Test-Path -LiteralPath $target) -or $target.StartsWith(($root.TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar),[StringComparison]::OrdinalIgnoreCase)) {
    throw 'The destination must be new and outside the source directory.'
}
# Keep the sibling staging path short for Windows PowerShell's .NET Framework.
$tmp = Join-Path $base ([IO.Path]::GetRandomFileName())
$lease = $null
$created = $false
try {
    if ($Action -eq 'Save') {
        $leasePath = Join-Path $root 'orders.journal.lease'
        Require-OrdinaryItem $leasePath $false
        # The live journal writer holds this same file with FileShare.None.
        $lease = [IO.File]::Open($leasePath,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::None)
    } else {
        $null = Confirm-Copy $root $ExpectedManifestSha256
    }
    $null = New-Item -ItemType Directory -Path $tmp -ErrorAction Stop
    $created = $true
    $historyPresent = Test-Path -LiteralPath (Join-Path $root 'orders.journal.history')
    if ($historyPresent) { [void][IO.Directory]::CreateDirectory((Join-Path $tmp 'orders.journal.history')) }
    $files = @(foreach ($name in State-Files $root) {
        $sourcePath = Join-Path $root $name
        $newPath = Join-Path $tmp $name
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($newPath))
        [IO.File]::Copy($sourcePath,$newPath,$false)
        [pscustomobject]@{path=$name; sha256=(Hash-File $sourcePath)}
    })
    $manifestPath = Join-Path $tmp 'router-backup.json'
    if ($Action -eq 'Save') {
        [pscustomobject]@{format='aq-router-state-1'; utc=[datetime]::UtcNow.ToString('o'); history_present=$historyPresent; files=$files} |
            ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $manifestPath -Encoding UTF8
        $ExpectedManifestSha256 = Hash-File $manifestPath
    } else {
        [IO.File]::Copy((Join-Path $root 'router-backup.json'),$manifestPath,$false)
    }
    $null = Confirm-Copy $tmp $ExpectedManifestSha256
    [IO.Directory]::Move($tmp,$target)
    [pscustomobject]@{action=$Action; directory=$target; files=$files.Count; history_present=$historyPresent; manifest_sha256=$ExpectedManifestSha256} | ConvertTo-Json
} finally {
    if ($lease) { $lease.Dispose() }
    if ($created -and (Test-Path -LiteralPath $tmp)) { [IO.Directory]::Delete($tmp,$true) }
}
