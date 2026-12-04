param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-f0-9]{32}$')][string]$Instance,
    [ValidateRange(2,32)][int]$Count=32,
    [ValidateRange(1,30)][int]$TimeoutSeconds=30
)
$ErrorActionPreference='Stop'
# Qualification-only file protocol. Every command is Report, which the guarded
# Source claims outside its financial decision path. No SDK objects are opened.
$directory='C:\ProgramData\AlphaQuest\MirrorQualification\routing-source'
$label='RouteSourceA'
function Read-SharedLog([string]$path){
    # Never deny the running study's concurrent append access. Snapshot a
    # bounded prefix and discard a partial final line.
    $file=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite)
    try {
        if($file.Length -gt 8MB){throw 'Source log exceeded this probe capacity.'}
        $bytes=New-Object byte[] ([int]$file.Length)
        $read=0;while($read -lt $bytes.Length){$n=$file.Read($bytes,$read,$bytes.Length-$read);if($n -eq 0){break};$read+=$n}
        $text=[Text.Encoding]::UTF8.GetString($bytes,0,$read)
        $end=$text.LastIndexOf("`n");if($end -lt 0){return @()}
        return $text.Substring(0,$end).Split("`n")
    } finally {$file.Dispose()}
}
$commandPath=Join-Path $directory ('routing-source-'+$label+'.txt')
if(!(Test-Path $commandPath)){throw 'The dedicated qualification Source must already be running.'}
$source=Get-ChildItem $directory -Filter ($label+'-*.tsv')|Sort-Object LastWriteTimeUtc -Descending|Select-Object -First 1
if(!$source -or $source.Length -gt 8MB){throw 'A bounded current Source callback log is required.'}
$initial=Read-SharedLog $source.FullName
if(!($initial|Select-Object -Last 32|Where-Object{$_ -match "`tAQ Mirror Qualification`tAQ QUAL LEADER`t" -and $_.Contains($Instance)})){
    throw 'Current log does not identify the exact dedicated paper Source instance.'
}
$samples=New-Object System.Collections.Generic.List[object]
$watch=[Diagnostics.Stopwatch]::StartNew()
for($i=0;$i -lt $Count -and $watch.Elapsed.TotalSeconds -lt $TimeoutSeconds;$i++){
    $prior=[IO.File]::ReadAllText($commandPath).Trim().Split('|')[0]
    if($prior -notmatch '^[a-f0-9]{32}$' -or !(Test-Path (Join-Path $directory ($label+'-'+$Instance+'-'+$prior+'.claimed')))){
        throw 'Refusing to overwrite an unclaimed Source command.'
    }
    $id=[Guid]::NewGuid().ToString('N')
    $text=$id+'|Report|1|1|0|0|0|0'
    $queued=[DateTime]::UtcNow
    $start=[Diagnostics.Stopwatch]::GetTimestamp()
    $temporary=$commandPath+'.cadence-pending'
    [IO.File]::WriteAllText($temporary,$text,(New-Object Text.UTF8Encoding($false)))
    [IO.File]::Replace($temporary,$commandPath,$commandPath+'.cadence-previous')
    $marker=Join-Path $directory ($label+'-'+$Instance+'-'+$id+'.claimed')
    while(!(Test-Path $marker) -and $watch.Elapsed.TotalSeconds -lt $TimeoutSeconds){Start-Sleep -Milliseconds 10}
    $claimed=Test-Path $marker
    $samples.Add(@{Id=$id;QueuedUtc=$queued.ToString('o');Claimed=$claimed;
        RoundTripMs=([Diagnostics.Stopwatch]::GetTimestamp()-$start)*1000.0/[Diagnostics.Stopwatch]::Frequency})
    if(!$claimed){break} # Only a read-only Report can remain pending.
}
$source.Refresh()
if($source.Length -gt 8MB){throw 'Source log exceeded this probe capacity.'}
[string[]]$lines=Read-SharedLog $source.FullName
$ids=@{};foreach($sample in $samples){$ids[$sample.Id]=$true}
$reports=@($lines|Where-Object{
    $fields=$_.Split("`t");$fields.Length -ge 4 -and $fields[1] -eq 'report' -and $ids.ContainsKey($fields[3].Split('|')[0])
})
$result=@{Scope='Intrusive read-only Report round trips and callback timestamps; includes file polling/fsync, not a dispatch or primary-callback performance gate';
    Utc=[DateTime]::UtcNow.ToString('o');Instance=$Instance;Requested=$Count;ElapsedMs=$watch.Elapsed.TotalMilliseconds;
    PollMilliseconds=10;Samples=$samples.ToArray();Reports=$reports;SourceLog=$source.Name;FinancialCommands=0}
$outputDirectory='C:\ProgramData\AlphaQuest\MirrorQualification\timer-cadence'
New-Item $outputDirectory -ItemType Directory -Force|Out-Null
$output=Join-Path $outputDirectory ([Guid]::NewGuid().ToString('N')+'.json')
$result|ConvertTo-Json -Depth 5|Set-Content -LiteralPath $output -Encoding UTF8
Write-Output $output
