# Open only the server-generated, isolated workspace. No keystrokes, menu commands,
# closing windows or attaching to a live strategy. Process discovery survives portal restarts.
[CmdletBinding()]
param([Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{64}$')][string]$Digest,
      [ValidateRange(0,2147483647)][int]$Revision=0,
      [switch]$InspectOnly)
$ErrorActionPreference = 'Stop'
$key = if ($Revision) { "$Digest-$Revision" } else { $Digest }
$root = Join-Path $env:LOCALAPPDATA "AlphaQuest\AuditWorkspaces\$key"
$workspace = Join-Path $root 'AlphaQuest_Audit.wsp'
$exe = Join-Path $env:ProgramFiles 'TS Support\MultiCharts .NET64\MultiCharts64.exe'

function Assert-AuditWorkspace {
    if ((Get-FileHash -LiteralPath $workspace -Algorithm SHA256).Hash -ne $Digest) {
        throw 'Generated audit workspace changed. Launch refused.'
    }
    $text = [IO.File]::ReadAllText($workspace,[Text.Encoding]::GetEncoding(28591))
    $windows = [regex]::Split($text, '(?m)^\[Wsp\\Window_\d+\]\n')
    if ($windows.Length -lt 2 -or $text.Contains('MCBroker')) { throw 'Invalid audit workspace.' }
    foreach ($chart in $windows[1..($windows.Length-1)]) {
        foreach ($name in 'ATOn','NeedActivateAT','IsConnected','Confirm','CurProfile','CurAccount','Profile','SignalObjectCount') {
            $expected = switch ($name) {
                'Confirm' { 'True' }
                'SignalObjectCount' { '2' }
                {$_ -in 'CurProfile','CurAccount','Profile'} { '' }
                default { 'False' }
            }
            $fields = [regex]::Matches($chart, "(?m)^\t$name = '([^\n]*)'$")
            if ($fields.Count -ne 1 -or $fields[0].Groups[1].Value -cne $expected) {
                throw "Unsafe audit workspace field $name."
            }
        }
        if (!$chart.Contains('s_AQExpectedTrades') -or
            [regex]::Matches($chart, "\\Input_MultiAccountOrderMirroring\]\n\tValue = 'False'").Count -ne 2) {
            throw 'Invalid audit study or mirroring setting.'
        }
    }
}

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class AuditDesktop {
    [DllImport("user32.dll")] public static extern IntPtr OpenInputDesktop(int flags,bool inherit,int access);
    [DllImport("user32.dll")] public static extern bool CloseDesktop(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr SendMessageTimeout(IntPtr h,int msg,UIntPtr w,IntPtr l,int flags,int ms,out UIntPtr result);
    [DllImport("wtsapi32.dll")] static extern bool WTSQuerySessionInformation(IntPtr h,int session,int field,out IntPtr p,out int size);
    [DllImport("wtsapi32.dll")] static extern void WTSFreeMemory(IntPtr p);
    public static bool Connected() {
        IntPtr data; int size;
        if (!WTSQuerySessionInformation(IntPtr.Zero,-1,8,out data,out size)) return false;
        try { return size==4 && Marshal.ReadInt32(data)==0; }
        finally { WTSFreeMemory(data); }
    }
}
'@

function Get-AuditHost {
    $session = (Get-Process -Id $PID).SessionId
    $owners = @()
    $hosts = @(Get-CimInstance Win32_Process -Filter "Name='MultiCharts64.exe' AND SessionId=$session")
    if (!$hosts.Count) { throw 'Open MultiCharts in the portal Windows session first.' }
    foreach ($item in $hosts) {
        $process = Get-Process -Id $item.ProcessId
        $cmd = $item.CommandLine
        if (!$cmd -or $item.ExecutablePath -ne $exe) { throw 'Cannot verify the installed MultiCharts process.' }
        $title = $process.MainWindowTitle
        if ($cmd -match '\\Audit_OFB_[^\\"]+\.wsp' -or $title -match ' - Audit_OFB_') {
            throw 'Close the old individual audit workspaces before opening the combined copy. Leave live charts running.'
        }
        $managed = $cmd -match '\\AuditWorkspaces\\([a-f0-9]{64})(?:-\d+)?\\AlphaQuest_Audit\.wsp'
        if ($managed -and $Matches[1] -ne $Digest) {
            throw 'A different generated audit workspace is open. Close that audit copy only, then recalculate.'
        }
        if ($managed -or $cmd -match '\\AlphaQuest_Audit\.wsp' -or $title -match ' - AlphaQuest_Audit( - |$)') {
            $owners += $process.Id
            if (!$process.MainWindowHandle) { continue } # starting, never start another
        }
        [UIntPtr]$reply = [UIntPtr]::Zero
        if (!$process.MainWindowHandle -or
            [AuditDesktop]::SendMessageTimeout($process.MainWindowHandle,0,[UIntPtr]::Zero,[IntPtr]::Zero,2,1800,[ref]$reply) -eq [IntPtr]::Zero) {
            throw 'MultiCharts is busy or unresponsive. Check its desktop, then recalculate.'
        }
    }
    if ($owners.Count -gt 1) { throw 'Multiple audit workspaces detected. Keep one copy open.' }
    return ($owners.Count -eq 1)
}

$mutex = [Threading.Mutex]::new($false, 'Local\AlphaQuest-MultiCharts-Audit-Open')
$held = $false
try {
    try { $held = $mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $held = $true }
    if (!$held) { throw 'Another audit workspace launch is in progress.' }
    Assert-AuditWorkspace
    if (![AuditDesktop]::Connected()) { throw 'Reconnect the interactive MultiCharts desktop before importing.' }
    $desktop = [AuditDesktop]::OpenInputDesktop(0,$false,257)
    if (!$desktop) { throw 'Unlock the MultiCharts desktop before importing.' }
    [void][AuditDesktop]::CloseDesktop($desktop)
    if (Get-AuditHost) { Write-Output 'existing' }
    elseif ($InspectOnly) { Write-Output 'closed' }
    else {
        Assert-AuditWorkspace
        $proc = Start-Process -FilePath $exe -ArgumentList ('"'+$workspace+'"') -WindowStyle Hidden -PassThru
        Write-Output "opened $($proc.Id)"
    }
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
} finally {
    if ($held) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
