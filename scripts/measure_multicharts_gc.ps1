param(
    [Parameter(Mandatory=$true)][string]$Package,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [ValidateSet('BelowNormal','Normal')][string]$Priority = 'BelowNormal'
)
$ErrorActionPreference='Stop'
$fixture=(Resolve-Path -LiteralPath (Join-Path $Package 'CoreLoad.exe')).Path
$digest=(Get-FileHash -LiteralPath $fixture).Hash.ToLowerInvariant()
$manifest=Get-Content -LiteralPath (Join-Path $Package 'results.json') -Raw | ConvertFrom-Json
if ($manifest.artifact_sha256.'CoreLoad.exe' -cne $digest) { throw 'The load fixture differs from the reviewed build.' }
if (Test-Path -LiteralPath $OutputDirectory) { throw 'Choose an unused measurement directory.' }
$out=(New-Item -ItemType Directory -Path $OutputDirectory).FullName
$exe=Join-Path $out 'FixtureGcTrace.exe'
Add-Type -OutputAssembly $exe -OutputType ConsoleApplication -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;

public static class FixtureGcTrace
{
    [StructLayout(LayoutKind.Sequential)]
    struct Properties {
        public uint size, provider;
        public ulong context, stamp;
        public Guid guid;
        public uint clock, flags, bufferKb, minimum, maximum, maxFileMb, mode, flush, enable, age;
        public uint buffers, free, lost, written, logLost, realtimeLost;
        public IntPtr thread;
        public uint fileOffset, nameOffset;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct Filter { public ulong pointer; public uint size, type; }
    [StructLayout(LayoutKind.Sequential)]
    struct Enable {
        public uint version, property, flags;
        public Guid source;
        public IntPtr descriptor;
        public uint count;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct MemoryCounters {
        public uint size, pageFaults;
        public UIntPtr peakWorkingSet, workingSet, peakPagedPool, pagedPool, peakNonpagedPool, nonpagedPool;
        public UIntPtr committed, peakCommitted, privateCommitted;
    }
    [DllImport("psapi.dll", SetLastError=true)]
    static extern bool GetProcessMemoryInfo(IntPtr process, ref MemoryCounters counters, uint size);

    static MemoryCounters ReadMemory(Process process) {
        var counters = new MemoryCounters {size=(uint)Marshal.SizeOf(typeof(MemoryCounters))};
        if (!GetProcessMemoryInfo(process.Handle, ref counters, counters.size))
            throw new Win32Exception(Marshal.GetLastWin32Error());
        if (counters.privateCommitted.ToUInt64()==0 || counters.peakCommitted.ToUInt64()<counters.privateCommitted.ToUInt64())
            throw new InvalidOperationException("Invalid Windows private commit counters.");
        return counters;
    }
    [DllImport("advapi32.dll", CharSet=CharSet.Unicode)]
    static extern uint StartTraceW(out ulong session, string name, IntPtr properties);
    [DllImport("advapi32.dll", CharSet=CharSet.Unicode)]
    static extern uint ControlTraceW(ulong session, string name, IntPtr properties, uint code);
    [DllImport("advapi32.dll")]
    static extern uint EnableTraceEx2(ulong session, ref Guid provider, uint action, byte level,
        ulong matchAny, ulong matchAll, uint timeout, ref Enable parameters);
    static void Check(uint code) { if(code!=0) throw new Win32Exception((int)code); }

    public static int Main(string[] args) {
        try { Run(args[0],args[1],args[2]); return 0; }
        catch(Exception ex) { Console.Error.WriteLine(ex); return 1; }
    }
    static void Run(string executable, string directory, string priority) {
        var worker=Process.GetCurrentProcess();
        var requested=(ProcessPriorityClass)Enum.Parse(typeof(ProcessPriorityClass),priority);
        worker.PriorityClass=requested;
        if (worker.PriorityClass!=requested) throw new InvalidOperationException("The fixture priority did not apply.");
        var run=Assembly.LoadFrom(executable).EntryPoint;
        var provider=new Guid("e13c0d23-ccbc-4e12-931b-d9cc2eee27e4");
        string name="AQ-MirrorGC-"+Guid.NewGuid().ToString("N");
        byte[] logger=Encoding.Unicode.GetBytes(name+"\0");
        byte[] file=Encoding.Unicode.GetBytes(Path.Combine(directory,"fixture.etl")+"\0");
        int offset=Marshal.SizeOf(typeof(Properties));
        var props=new Properties { size=(uint)(offset+logger.Length+file.Length), guid=Guid.NewGuid(),
            clock=1, flags=0x20000, bufferKb=64, minimum=4, maximum=16, maxFileMb=32,
            mode=1, flush=1, nameOffset=(uint)offset, fileOffset=(uint)(offset+logger.Length) };
        var memory=Marshal.AllocHGlobal((int)props.size);
        var pid=Marshal.AllocHGlobal(sizeof(int));
        var descriptor=Marshal.AllocHGlobal(Marshal.SizeOf(typeof(Filter)));
        try {
            Marshal.StructureToPtr(props,memory,false);
            Marshal.Copy(logger,0,IntPtr.Add(memory,offset),logger.Length);
            Marshal.Copy(file,0,IntPtr.Add(memory,(int)props.fileOffset),file.Length);
            Marshal.WriteInt32(pid,worker.Id);
            Marshal.StructureToPtr(new Filter { pointer=(ulong)pid.ToInt64(), size=4, type=0x80000004 },descriptor,false);
            ulong session;
            Check(StartTraceW(out session,name,memory));
            try {
                var config=new Enable {version=2, descriptor=descriptor, count=1};
                Check(EnableTraceEx2(session,ref provider,1,5,1,0,10000,ref config));
                File.WriteAllText(Path.Combine(directory,"worker-pid.txt"),worker.Id.ToString());
                var before=ReadMemory(worker);
                run.Invoke(null,new object[] {new[] {"--mixed-sustained"}});
                var after=ReadMemory(worker);
                File.WriteAllLines(Path.Combine(directory,"private-commit.tsv"),new[] {
                    "worker_pid\tstart_private_commit_bytes\tstart_lifetime_peak_commit_bytes\tend_private_commit_bytes\tend_lifetime_peak_commit_bytes",
                    worker.Id+"\t"+before.privateCommitted.ToUInt64()+"\t"+before.peakCommitted.ToUInt64()+"\t"+
                        after.privateCommitted.ToUInt64()+"\t"+after.peakCommitted.ToUInt64()
                });
            } finally {
                Check(ControlTraceW(session,name,memory,1));
                var stats=(Properties)Marshal.PtrToStructure(memory,typeof(Properties));
                if(stats.lost!=0 || stats.logLost!=0 || stats.realtimeLost!=0)
                    throw new InvalidOperationException("ETW dropped events during the measured workload.");
            }
        } finally { Marshal.FreeHGlobal(descriptor); Marshal.FreeHGlobal(pid); Marshal.FreeHGlobal(memory); }
    }
}
'@
& $exe $fixture $out $Priority > (Join-Path $out 'workload.json')
if ($LASTEXITCODE -ne 0) { throw "The traced fixture failed with exit code $LASTEXITCODE." }
$work=Get-Content -LiteralPath (Join-Path $out 'workload.json') -Raw | ConvertFrom-Json
if ($work.published -ne 4000 -or $work.pending -ne 0 -or $work.amendments -ne 39800 -or $work.follower_fills -ne 100 -or $work.cancellations -ne 100) { throw 'Incomplete mixed workload.' }
$workerId=[int](Get-Content -LiteralPath (Join-Path $out 'worker-pid.txt') -Raw)
$providerId=[guid]'e13c0d23-ccbc-4e12-931b-d9cc2eee27e4'
$trace=Join-Path $out 'fixture.etl'
$pauses=New-Object 'System.Collections.Generic.List[double]'
$pending=$null
$reason=-1
$alloc=0L
$ticks=0
foreach ($event in (Get-WinEvent -Path $trace -Oldest)) {
    if ($event.ProviderId -ne $providerId) { continue }
    if ($event.ProcessId -ne $workerId) { throw 'Runtime event outside the isolated fixture PID.' }
    if ($event.Id -eq 9) {
        if ($null -ne $pending) { throw 'Nested or incomplete CLR suspension.' }
        $pending=$event.TimeCreated.ToUniversalTime()
        $reason=[int]$event.Properties[0].Value
    } elseif ($event.Id -eq 3) {
        if ($null -eq $pending) { throw 'Unpaired CLR restart.' }
        if ($reason -in @(1,6)) { $pauses.Add(($event.TimeCreated.ToUniversalTime()-$pending).TotalMilliseconds) }
        $pending=$null
    } elseif ($event.Id -eq 10) {
        # AllocationTick_V2 and newer expose AllocationAmount64 in field 3.
        $bytes=if ($event.Version -ge 2) { $event.Properties[3].Value } else { $event.Properties[0].Value }
        $alloc += [long]$bytes
        $ticks++
    }
}
if ($null -ne $pending -or $pauses.Count -eq 0 -or $ticks -eq 0) { throw 'Incomplete pause or allocation evidence.' }
$sorted=@($pauses | Sort-Object)
[ordered]@{fixture_sha256=$digest;trace_sha256=(Get-FileHash -LiteralPath $trace).Hash.ToLowerInvariant();fixture_priority=$Priority;
    fixture_pid=$workerId;scope='Full synthetic workload including warm-up and drain, fixture PID only';
    private_commit_sha256=(Get-FileHash -LiteralPath (Join-Path $out 'private-commit.tsv')).Hash.ToLowerInvariant();
    suspension_count=$pauses.Count;pause_ms=$pauses;maximum_pause_ms=$sorted[-1];p99_pause_ms=$sorted[[int][Math]::Ceiling(0.99*$sorted.Count)-1];
    allocation_ticks=$ticks;sampled_allocated_bytes=$alloc;workload=$work
} | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 -LiteralPath (Join-Path $out 'summary.json')
