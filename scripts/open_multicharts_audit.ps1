# Compatibility entrypoint. Inventory only, no messaging, activation or window control.
[CmdletBinding()]
param([Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{64}$')][string]$Digest,
      [ValidateRange(0,2147483647)][int]$Revision=0,
      [switch]$InspectOnly)
$ErrorActionPreference = 'Stop'
if (!$InspectOnly) { throw 'Audit launch blocked. Broker isolation cannot be verified.' }
try {
    $session = (Get-Process -Id $PID).SessionId
    $root = Join-Path $env:LOCALAPPDATA 'AlphaQuest\AuditWorkspaces'
    $exe = Join-Path $env:ProgramFiles 'TS Support\MultiCharts .NET64\MultiCharts64.exe'
    $pattern = [regex]::Escape($root) + '\\([0-9a-f]{64})(?:-\d+)?\\AlphaQuest_Audit\.wsp(?="|\s|$)'
    $copies = @()
    foreach ($item in @(Get-CimInstance Win32_Process -Filter "Name='MultiCharts64.exe' AND SessionId=$session")) {
        $cmd = $item.CommandLine
        $title = (Get-Process -Id $item.ProcessId).MainWindowTitle
        if (!$cmd -or $item.ExecutablePath -ne $exe) { throw 'Cannot verify MultiCharts process identity.' }
        if ($cmd -match $pattern) {
            $file = $Matches[0]
            $key = $Matches[1]
            if (!(Test-Path -LiteralPath $file -PathType Leaf) -or
                (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $key) {
                $copies += 'modified'
            } elseif ($key -ne $Digest) { $copies += 'obsolete' }
            else { $copies += 'existing' }
        } elseif ("$cmd $title" -match 'AlphaQuest_Audit|Audit_OFB_') { $copies += 'unverified' }
    }
    if ($copies.Count -gt 1) { Write-Output 'duplicate' }
    elseif ($copies.Count) { Write-Output $copies[0] }
    else { Write-Output 'undetected' }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
