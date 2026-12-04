# Inspect or select one chart in the dedicated paper workspace's Windows session.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][int]$PaperProcessId,
    [Parameter(Mandatory)][datetimeoffset]$ProcessStartUtc,
    [Parameter(Mandatory)][string]$WorkspacePath,
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$WorkspaceSha256,
    [Parameter(Mandatory)][ValidateRange(0, 63)][int]$ChartWindow,
    [switch]$Activate
)
$ErrorActionPreference = 'Stop'
$file = Get-Item -LiteralPath $WorkspacePath
$root = [IO.Path]::GetFullPath((Join-Path $env:ProgramData 'AlphaQuest\MirrorQualification')) + '\'
if ($file.Name -cne 'AQMirrorQualification.wsp' -or !$file.FullName.StartsWith($root, [StringComparison]::OrdinalIgnoreCase) -or
    (Get-FileHash -LiteralPath $file.FullName).Hash -ne $WorkspaceSha256) { throw 'The saved paper workspace failed its identity check.' }
$process = Get-Process -Id $PaperProcessId
if ($process.ProcessName -cne 'MultiCharts64' -or $process.StartTime.ToUniversalTime() -ne $ProcessStartUtc.UtcDateTime -or
    $process.SessionId -ne (Get-Process -Id $PID).SessionId) {
    throw 'The dedicated paper process and desktop session must match.'
}
$workspace = [IO.File]::ReadAllText($file.FullName)
function Get-Field([string]$section, [string]$name) {
    $sectionPattern = '(?ms)^\[' + [regex]::Escape($section) + '\]\r?\n(?<body>.*?)(?=^\[|\z)'
    $body = [regex]::Matches($workspace, $sectionPattern)
    if ($body.Count -ne 1) { throw "Missing or ambiguous workspace section $section" }
    $values = [regex]::Matches($body[0].Groups['body'].Value, "(?m)^\s*" + [regex]::Escape($name) + " = '([^'\r\n]+)'\s*$")
    if ($values.Count -ne 1) { throw "Missing or ambiguous workspace field $name" }
    return $values[0].Groups[1].Value
}
$section = 'Wsp\Window_' + $ChartWindow
$caption = Get-Field ($section + '\ChartManager\Strategy\StrategyATPersistHelper') 'SymbolName'
$left = [int](Get-Field $section 'Left')
$top = [int](Get-Field $section 'Top')
$width = [int](Get-Field $section 'Width')
$height = [int](Get-Field $section 'Height')
if ($caption -notmatch '^(?<symbol>MNQ[A-Z][0-9]+) - [1-9][0-9]* Minutes? - Rithmic$') { throw 'Expected a dated MNQ minute chart.' }
$symbol = $Matches['symbol']
# The strategy trading section can retain its former interval when a chart's
# data series changes. The native window caption follows the chart's request.
$series = $section + '\ChartManager\Chart_0\Series_0\DataSeries\Request'
if ($workspace -match ('(?m)^\[' + [regex]::Escape($series) + '\]\r?$')) {
    $size = Get-Field $series 'ResolutionSizeId'
    if ((Get-Field $series 'Symbol') -cne $symbol -or (Get-Field $series 'ResolutionName') -cne 'Minute' -or $size -notmatch '^[1-9][0-9]*$') {
        throw 'The saved data-series request is outside the dated MNQ minute chart scope.'
    }
    $unit = if ($size -eq '1') { 'Minute' } else { 'Minutes' }
    $caption = "$symbol - $size $unit - Rithmic"
}

if (!('AQPaperChartSelection' -as [type])) {
Add-Type @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class AQPaperChartSelection {
    public struct Bounds { public int Left, Top, Right, Bottom; }
    delegate bool Visit(IntPtr window, IntPtr context);
    [DllImport("user32.dll")] static extern bool EnumWindows(Visit visit, IntPtr context);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr parent, Visit visit, IntPtr context);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr w, StringBuilder value, int length);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr w, StringBuilder value, int length);
    [DllImport("user32.dll")] static extern IntPtr GetParent(IntPtr w);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr w, out uint pid);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr w);
    [DllImport("user32.dll")] static extern bool IsWindowEnabled(IntPtr w);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr w, out Bounds r);
    [DllImport("user32.dll")] static extern IntPtr SendMessageTimeout(IntPtr w, uint msg, IntPtr wp, IntPtr lp, uint flags, uint ms, out IntPtr result);
    static IntPtr Message(IntPtr client, uint msg, IntPtr child) {
        IntPtr result;
        if (SendMessageTimeout(client,msg,child,IntPtr.Zero,2,1500,out result)==IntPtr.Zero)
            throw new InvalidOperationException("The paper window did not answer.");
        return result;
    }
    static string Class(IntPtr window) {
        var value = new StringBuilder(256); GetClassName(window,value,value.Capacity); return value.ToString();
    }
    public static long[] Select(uint pid, string caption, int x, int y, int width, int height, bool activate) {
        // Process.MainWindowHandle can refer to another top-level notification.
        var frames = new List<IntPtr>();
        EnumWindows(delegate(IntPtr w, IntPtr unused) {
            uint owner; GetWindowThreadProcessId(w,out owner);
            if (owner!=pid || !IsWindowVisible(w)) return true;
            var text=new StringBuilder(256); GetWindowText(w,text,text.Capacity);
            if (text.ToString()=="MultiCharts x .NET - AQMirrorQualification") frames.Add(w);
            return true;
        }, IntPtr.Zero);
        if (frames.Count!=1) throw new InvalidOperationException("Expected one visible dedicated paper workspace.");
        IntPtr main=frames[0];
        if (!IsWindowEnabled(main)) throw new InvalidOperationException("A paper dialog is open.");
        var matches = new List<IntPtr>();
        EnumChildWindows(main, delegate(IntPtr w, IntPtr unused) {
            uint owner; GetWindowThreadProcessId(w,out owner);
            if (owner!=pid || !IsWindowVisible(w) || Class(w)!="ATL_MCMDIChildFrame") return true;
            var text=new StringBuilder(256); GetWindowText(w,text,text.Capacity);
            IntPtr parent=GetParent(w); Bounds client, chart;
            if (text.ToString()!=caption || Class(parent)!="MDIClient" || !GetWindowRect(parent,out client) || !GetWindowRect(w,out chart)) return true;
            // MultiCharts rounds saved MDI positions to native screen pixels.
            if (Math.Abs(chart.Left-client.Left-x)<=3 && Math.Abs(chart.Top-client.Top-y)<=3 &&
                Math.Abs(chart.Right-chart.Left-width)<=3 && Math.Abs(chart.Bottom-chart.Top-height)<=3) matches.Add(w);
            return true;
        }, IntPtr.Zero);
        if (matches.Count!=1) throw new InvalidOperationException("Expected one paper chart with the saved caption and geometry.");
        IntPtr target=matches[0], mdi=GetParent(target), prior=Message(mdi,0x229,IntPtr.Zero);
        if (activate && target!=prior) Message(mdi,0x222,target);
        IntPtr active=Message(mdi,0x229,IntPtr.Zero);
        if (activate && target!=active) throw new InvalidOperationException("Paper chart selection did not complete.");
        return new long[]{target.ToInt64(),prior.ToInt64(),active.ToInt64()};
    }
}
'@
}
$handles = [AQPaperChartSelection]::Select($PaperProcessId, $caption,
                                         $left, $top, $width, $height, $Activate.IsPresent)
[ordered]@{ utc = [datetime]::UtcNow.ToString('o'); process = $PaperProcessId; start = $ProcessStartUtc.UtcDateTime.ToString('o')
    workspace_sha256 = $WorkspaceSha256; chart = $ChartWindow; caption = $caption; activated = $Activate.IsPresent
    handle = $handles[0]; previously_active = $handles[1]; active = $handles[2] } | ConvertTo-Json
