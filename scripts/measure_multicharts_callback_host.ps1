param(
    [Parameter(Mandatory=$true)][string]$OutputPath,
    [Parameter(Mandatory=$true)][DateTimeOffset]$Through,
    [Parameter(Mandatory=$true)][int]$PaperProcessId,
    [ValidateRange(5,60)][int]$IntervalSeconds = 30,
    [int]$MatchTradingProcessId,
    [DateTimeOffset]$ExpectedPaperStart,
    [DateTimeOffset]$ExpectedTradingStart
)
$ErrorActionPreference = 'Stop'
$remaining = $Through.UtcDateTime - [datetime]::UtcNow
if ($remaining.TotalSeconds -lt $IntervalSeconds -or $remaining.TotalHours -gt 4) {
    throw 'Select a future sampling end within four hours.'
}
Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
public static class GuestProcessorTimes {
    [DllImport("kernel32.dll", SetLastError=true)]
    private static extern bool GetSystemTimes(out long idle, out long kernel, out long user);
    public static long[] Read() {
        long idle, kernel, user;
        if (!GetSystemTimes(out idle, out kernel, out user)) throw new Win32Exception();
        return new long[] { idle, kernel + user };
    }
}
'@
$paper = Get-Process -Id $PaperProcessId
$trading = $null
$originalPriority = $null
$targetPriority = $null
if ($MatchTradingProcessId) {
    if (!$PSBoundParameters.ContainsKey('ExpectedPaperStart') -or !$PSBoundParameters.ContainsKey('ExpectedTradingStart') -or
        $PaperProcessId -eq $MatchTradingProcessId) {
        throw 'Matching priority requires two distinct, timestamped MultiCharts processes.'
    }
    $trading = Get-Process -Id $MatchTradingProcessId
    if ($paper.ProcessName -cne 'MultiCharts64' -or $trading.ProcessName -cne 'MultiCharts64' -or
        $paper.StartTime.ToUniversalTime() -ne $ExpectedPaperStart.UtcDateTime -or
        $trading.StartTime.ToUniversalTime() -ne $ExpectedTradingStart.UtcDateTime) {
        throw 'The declared MultiCharts process identities differ.'
    }
    $originalPriority = $paper.PriorityClass
    $targetPriority = $trading.PriorityClass
    if ($originalPriority -ne [Diagnostics.ProcessPriorityClass]::BelowNormal -or
        $targetPriority -ne [Diagnostics.ProcessPriorityClass]::Normal) {
        throw 'The declared paper and trading priorities differ from the reviewed measurement.'
    }
}
$clock = [Diagnostics.Stopwatch]::StartNew()
$file = [IO.File]::Open($OutputPath, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::Read)
try {
    $writer = [IO.StreamWriter]::new($file, [Text.UTF8Encoding]::new($false))
    try {
        if ($trading) { $paper.PriorityClass = $targetPriority }
        do {
            $paper.Refresh()
            if ($paper.HasExited) { throw 'The measured paper process exited.' }
            $times = [GuestProcessorTimes]::Read()
            $row = [ordered]@{
                utc = [datetime]::UtcNow.ToString('o')
                elapsed_ticks = $clock.ElapsedTicks
                frequency = [Diagnostics.Stopwatch]::Frequency
                logical_processors = [Environment]::ProcessorCount
                guest_idle_100ns = $times[0]
                guest_total_100ns = $times[1]
                paper_pid = $paper.Id
                paper_start = $paper.StartTime.ToUniversalTime().ToString('o')
                paper_cpu_100ns = $paper.TotalProcessorTime.Ticks
                paper_private_bytes = $paper.PrivateMemorySize64
            }
            if ($trading) {
                $trading.Refresh()
                if ($trading.HasExited -or $paper.PriorityClass -ne $targetPriority -or $trading.PriorityClass -ne $targetPriority) {
                    throw 'The paired interval lost its verified process priorities.'
                }
                $row['paper_priority'] = $paper.PriorityClass.ToString()
                $row['reference_priority'] = $trading.PriorityClass.ToString()
                $row['reference_pid'] = $trading.Id
                $row['reference_start'] = $trading.StartTime.ToUniversalTime().ToString('o')
            }
            $writer.WriteLine(($row | ConvertTo-Json -Compress))
            $writer.Flush()
            if ([datetime]::UtcNow -ge $Through.UtcDateTime) { break }
            Start-Sleep -Seconds $IntervalSeconds
        } while ($true)
    } finally { $writer.Dispose() }
} finally {
    try {
        if ($trading) {
            $paper.Refresh()
            if (!$paper.HasExited -and $paper.PriorityClass -eq $targetPriority) { $paper.PriorityClass = $originalPriority }
            $restored = !$paper.HasExited -and $paper.PriorityClass -eq $originalPriority
            $receipt = [ordered]@{
                utc = [datetime]::UtcNow.ToString('o'); paper_pid = $PaperProcessId
                paper_start = $ExpectedPaperStart.UtcDateTime.ToString('o')
                original_priority = $originalPriority.ToString(); measured_priority = $targetPriority.ToString()
                restored = $restored; reference_pid = $MatchTradingProcessId
                reference_start = $ExpectedTradingStart.UtcDateTime.ToString('o')
            }
            $receiptPath = [IO.Path]::ChangeExtension($OutputPath, '.priority.json')
            $stagedReceiptPath = $receiptPath + '.tmp'
            $receiptFile = [IO.File]::Open($stagedReceiptPath, [IO.FileMode]::CreateNew)
            try {
                $bytes = [Text.Encoding]::UTF8.GetBytes(($receipt | ConvertTo-Json) + "`n")
                $receiptFile.Write($bytes, 0, $bytes.Length)
            } finally { $receiptFile.Dispose() }
            [IO.File]::Move($stagedReceiptPath, $receiptPath)
            if (!$restored) { throw 'The sampler could not verify restoration of the dedicated paper priority.' }
        }
    } finally {
        if ($trading) { $trading.Dispose() }
        $file.Dispose(); $paper.Dispose()
    }
}
