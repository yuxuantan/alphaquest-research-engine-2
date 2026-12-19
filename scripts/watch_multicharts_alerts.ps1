# Optional independent desktop watchdog. No credentials, broker commands or Telegram calls.
[CmdletBinding()]
param([switch]$Once)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
function Get-MonitorState {
    if (!(Get-Process -Name MultiCharts64 -ErrorAction SilentlyContinue |
            Where-Object { $_.SessionId -eq (Get-Process -Id $PID).SessionId })) {
        return 'MultiCharts is closed in this desktop session.'
    }
    $output = & $python -E -s -m alphaquest.multicharts_alerts --health
    $reader = $output | ConvertFrom-Json
    switch ($reader.state) {
        'watching' { return 'Watching' }
        'waiting' { return "Waiting for indicator handoff ($($reader.pending) queued)" }
        'retrying' { return $reader.diagnostic }
        'stalled' { return 'No recent scan. Check the monitor chart, alert settings and reader.' }
        default { return 'No reader heartbeat. Open the workspace with AQTradeFillAlerts.' }
    }
}
Push-Location -LiteralPath $root
try {
    if ($Once) { Get-MonitorState; return }
    Add-Type -AssemblyName System.Windows.Forms,System.Drawing
    $icon = [System.Windows.Forms.NotifyIcon]::new()
    $icon.Icon = [System.Drawing.SystemIcons]::Information
    $icon.Text = 'AlphaQuest fill monitor'
    $icon.Visible = $true
    $last = ''
    while ($true) {
        try { $status = Get-MonitorState }
        catch { $status = 'Unable to check the reader. Verify the AlphaQuest installation.' }
        if ($status -ne $last -and !$status.StartsWith('Waiting for indicator')) {
            $severity = if ($status -eq 'Watching') { 'Info' } else { 'Warning' }
            $icon.ShowBalloonTip(10000, 'AlphaQuest fill monitor', $status, $severity)
            $last = $status
            Write-Output "$(Get-Date -Format s) $status"
        }
        Start-Sleep -Seconds 30
    }
} finally {
    if ($icon) { $icon.Dispose() }
    Pop-Location
}
