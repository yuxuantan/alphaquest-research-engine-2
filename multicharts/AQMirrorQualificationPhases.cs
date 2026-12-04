namespace AlphaQuest.Qualification
{
    using System;
    using System.Diagnostics;
    using System.Globalization;
    using System.IO;
    using System.Runtime.InteropServices;

    // Only the explicitly instrumented paper build includes these measurements.
    // A zero timestamp is a branch the chart did not execute.
    public sealed class QualificationPhaseTiming
    {
        public enum Phase { Scope, Selection, Registration, Schedule, Service, BeginDecision, Strategy, Commit, RestoreNative, Count }

        private const int Capacity = 2048;
        // GetCurrentThread returns a pseudo-handle for the calling thread.
        private static readonly IntPtr CurrentThread = Environment.OSVersion.Platform == PlatformID.Win32NT
            ? GetCurrentThread() : IntPtr.Zero;
        [DllImport("kernel32.dll")]
        private static extern IntPtr GetCurrentThread();
        [DllImport("kernel32.dll")]
        [return: MarshalAs(UnmanagedType.Bool)]
        private static extern bool QueryThreadCycleTime(IntPtr thread, out ulong cycles);

        private readonly long[] active = new long[(int)Phase.Count];
        private readonly long[,] retained = new long[Capacity, (int)Phase.Count];
        private readonly long[] bars = new long[Capacity], durations = new long[Capacity];
        private readonly ulong[] threadCycles = new ulong[Capacity], scopeThreadCycles = new ulong[Capacity];
        private readonly int[] numbers = new int[Capacity], states = new int[Capacity];
        private readonly bool[] timers = new bool[Capacity];
        private long start, observed, interrupted;
        private ulong startingCycles, elapsedScopeCycles;
        private int count, depth;
        private bool nested, haveStartingCycles;

        public void Begin(long clock)
        {
            if (++depth > 1) { nested = true; return; }
            nested = false;
            start = clock;
            elapsedScopeCycles = 0;
            Array.Clear(active, 0, active.Length);
            haveStartingCycles = CurrentThread != IntPtr.Zero && QueryThreadCycleTime(CurrentThread, out startingCycles);
        }

        public void Mark(Phase phase)
        {
            if (depth != 1 || nested) return;
            active[(int)phase] = Stopwatch.GetTimestamp() - start;
            if (phase == Phase.Scope) elapsedScopeCycles = ElapsedThreadCycles();
        }

        private ulong ElapsedThreadCycles()
        {
            ulong current;
            return haveStartingCycles && QueryThreadCycleTime(CurrentThread, out current) && current >= startingCycles
                ? current - startingCycles : 0;
        }

        public void Finish(long barTicks, int bar, int status, bool timer, long duration, bool decision)
        {
            if (decision)
            {
                ++observed;
                if (nested) ++interrupted;
                else if (count < Capacity)
                {
                    threadCycles[count] = ElapsedThreadCycles();
                    scopeThreadCycles[count] = elapsedScopeCycles;
                    bars[count] = barTicks; numbers[count] = bar; states[count] = status;
                    timers[count] = timer; durations[count] = duration;
                    for (int i = 0; i < active.Length; ++i) retained[count, i] = active[i];
                    ++count;
                }
            }
            --depth;
        }

        public void Save(string directory, string study, string instance)
        {
            if (observed == 0) return;
            Directory.CreateDirectory(directory);
            string path = Path.Combine(directory, Guid.NewGuid().ToString("N") + ".phases.tsv");
            using (var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            using (var writer = new StreamWriter(stream))
            {
                bool includeCycles = CurrentThread != IntPtr.Zero;
                writer.WriteLine(string.Format(CultureInfo.InvariantCulture, "{0}\t{1}\t{2}\t{3}\t{4}\t{5}\t{6}\t{7}",
                    includeCycles ? "AQPhaseV3" : "AQPhaseV1", study, instance, typeof(QualificationPhaseTiming).Module.ModuleVersionId,
                    Stopwatch.Frequency, observed, interrupted, count));
                writer.WriteLine("bar_ticks\tbar\tstatus\tcallback\tduration_ticks\t" +
                    string.Join("\t", Enum.GetNames(typeof(Phase)), 0, (int)Phase.Count) +
                    (includeCycles ? "\tthread_cycles\tscope_thread_cycles" : ""));
                for (int row = 0; row < count; ++row)
                {
                    writer.Write(string.Format(CultureInfo.InvariantCulture, "{0}\t{1}\t{2}\t{3}\t{4}", bars[row], numbers[row],
                        states[row], timers[row] ? "decision-timer" : "decision-default", durations[row]));
                    for (int i = 0; i < active.Length; ++i)
                    { writer.Write('\t'); writer.Write(retained[row, i].ToString(CultureInfo.InvariantCulture)); }
                    if (includeCycles)
                        writer.Write("\t{0}\t{1}", threadCycles[row].ToString(CultureInfo.InvariantCulture),
                            scopeThreadCycles[row].ToString(CultureInfo.InvariantCulture));
                    writer.WriteLine();
                }
            }
            observed = interrupted = count = 0;
        }
    }
}
