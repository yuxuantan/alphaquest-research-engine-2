param(
    [Parameter(Mandatory=$true)][string]$Package,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [ValidateRange(1,480)][int]$Minutes = 480,
    [ValidateRange(1000,60000)][int]$IntervalMs = 60000
)
$ErrorActionPreference = 'Stop'
$packagePath = (Resolve-Path -LiteralPath $Package).Path
$binary = Join-Path $packagePath 'CoreLoad.exe'
$report = Get-Content -LiteralPath (Join-Path $packagePath 'results.json') -Raw | ConvertFrom-Json
$digest = (Get-FileHash -LiteralPath $binary -Algorithm SHA256).Hash.ToLowerInvariant()
if ($digest -cne $report.artifact_sha256.'CoreLoad.exe') { throw 'Fixture does not match the source and SDK verification package.' }
if (Test-Path -LiteralPath $OutputDirectory) { throw 'Use a new output directory for each run.' }
$output = (New-Item -ItemType Directory -Path $OutputDirectory).FullName
$started = [DateTime]::UtcNow
$info = New-Object Diagnostics.ProcessStartInfo
$info.FileName = $binary
$info.Arguments = "--settlement-soak $Minutes $IntervalMs"
$info.UseShellExecute = $false
$info.CreateNoWindow = $true
$info.RedirectStandardOutput = $true
$info.RedirectStandardError = $true
$samples = Join-Path $output 'samples.jsonl'
$process = [Diagnostics.Process]::Start($info)
try {
    $errors = $process.StandardError.ReadToEndAsync()
    if (!$process.HasExited) { $process.PriorityClass = 'BelowNormal' }
    [ordered]@{ started_utc=$started.ToString('o'); pid=$process.Id; fixture_sha256=$digest;
        minutes=$Minutes; interval_ms=$IntervalMs; scope='Standalone simulated executions and durable retirement' } |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'run.json') -Encoding UTF8
    $writer = [IO.StreamWriter]::new($samples, $false, [Text.UTF8Encoding]::new($false))
    try {
        while ($null -ne ($line = $process.StandardOutput.ReadLine())) {
            $writer.WriteLine($line)
            $writer.Flush()
        }
    } finally { $writer.Dispose() }
    $process.WaitForExit()
    [IO.File]::WriteAllText((Join-Path $output 'errors.txt'), $errors.Result)
    $exitCode = $process.ExitCode
    $last = Get-Content -LiteralPath $samples -Tail 1
    $sample = if ($last) { $last | ConvertFrom-Json } else { $null }
    $finished = $exitCode -eq 0 -and $null -ne $sample -and $sample.complete -eq $true -and
        $sample.elapsed_seconds -ge $Minutes * 60 -and $sample.settled_ledgers -ge 10 -and $sample.hot_tickets -eq 990
    [ordered]@{ ended_utc=[DateTime]::UtcNow.ToString('o'); exit_code=$exitCode; completed=$finished;
        sample=$sample; samples_sha256=(Get-FileHash -LiteralPath (Join-Path $output 'samples.jsonl')).Hash.ToLowerInvariant() } |
        ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $output 'result.json') -Encoding UTF8
    if (!$finished) { throw 'Soak ended before the requested duration or failed its ledger checks. Inspect the saved errors and samples.' }
} finally { $process.Dispose() }
