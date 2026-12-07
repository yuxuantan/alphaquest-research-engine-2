namespace AlphaQuest.Qualification
{
    using System;
    using System.Collections.Generic;
    using System.Diagnostics;
    using System.Globalization;
    using System.IO;

    public sealed class QualificationRoutingCommand
    {
        // The requested bracket is a tranche of the position when first armed.
        // Retire that tranche after its fills; never reissue it against the
        // remainder. Full-position brackets retain their original behavior.
        public int RemainingBracketQuantity(int initialOpen, int currentOpen)
        {
            if (Action != "Bracket" || initialOpen < 1 || initialOpen > 4 ||
                currentOpen < 0 || currentOpen > initialOpen || Quantity < 1 || Quantity > 4)
                throw new ArgumentException("Expected a bounded paper bracket and a non-increasing position.");
            if (Quantity >= initialOpen) return currentOpen;
            return Math.Max(0, Quantity - (initialOpen - currentOpen));
        }

        public string Id, Action, Text;
        public int Side, Quantity;
        public double Stop, Limit, NativeStop, NativeTarget;
        public static QualificationRoutingCommand Parse(string text, double tick, bool observationOnly)
        {
            string[] fields = text.Trim().Split('|'); Guid identifier;
            if (fields.Length != 8 || !Guid.TryParseExact(fields[0], "N", out identifier))
                throw new ArgumentException("Expected GUID|Action|Side|Qty|Stop|Limit|NativeStopUSD|NativeTargetUSD.");
            var result = new QualificationRoutingCommand { Id = fields[0], Action = fields[1], Text = text.Trim(),
                Side = int.Parse(fields[2], CultureInfo.InvariantCulture), Quantity = int.Parse(fields[3], CultureInfo.InvariantCulture),
                Stop = double.Parse(fields[4], CultureInfo.InvariantCulture), Limit = double.Parse(fields[5], CultureInfo.InvariantCulture),
                NativeStop = double.Parse(fields[6], CultureInfo.InvariantCulture), NativeTarget = double.Parse(fields[7], CultureInfo.InvariantCulture) };
            bool priceProbe = result.Action == "ProbeStop" || result.Action == "ProbeLimit" || result.Action == "ProbeStopLimit";
            if (priceProbe)
            {
                if (!observationOnly || result.Quantity != 1 || result.NativeStop != 0 || result.NativeTarget != 0)
                    throw new ArgumentException("Price-conversion probes require one paper contract, no native children and follower transmission off.");
                result.Action = result.Action.Substring("Probe".Length);
            }
            if (Array.IndexOf(new[] { "Report", "Market", "Flat", "Reverse", "Stop", "Limit", "StopLimit", "Withdraw", "Native", "MarketEod", "NativeEod", "Bracket" }, result.Action) < 0 ||
                result.Side != 1 && result.Side != -1 || result.Quantity < 1 || result.Quantity > 4 || tick <= 0)
                throw new ArgumentException("Unsupported paper qualification action or quantity.");
            foreach (double value in new[] { result.Stop, result.Limit, result.NativeStop, result.NativeTarget })
                if (double.IsNaN(value) || double.IsInfinity(value) || value < 0 || value > 1000000)
                    throw new ArgumentException("Qualification amounts must be finite, nonnegative and bounded.");
            if (!priceProbe) foreach (double value in new[] { result.Stop, result.Limit })
                if (Math.Abs(value / tick - Math.Round(value / tick)) > .000001) throw new ArgumentException("Use whole contract ticks.");
            if ((result.Action == "Stop" || result.Action == "StopLimit") && result.Stop <= 0 ||
                (result.Action == "Limit" || result.Action == "StopLimit") && result.Limit <= 0)
                throw new ArgumentException("A priced order requires its explicit price fields.");
            return result;
        }
    }

    // Used only by the optional measurement input on generated paper Signals.
    // No file operations, string formatting or resizable arrays on the chart callback.
    public sealed class QualificationCallbackTiming
    {
        private struct Sample { public long BarTicks, Duration; public int Bar, Status; public bool Timer; }
        private readonly Sample[] samples = new Sample[8192];
        private readonly Sample[] decisions = new Sample[2048];
        private int count;
        private long observed, decisionsObserved;
        private int decisionCount;

        public void Add(long barTicks, int bar, int status, bool timer, long duration, bool decision = false)
        {
            var row = new Sample { BarTicks = barTicks, Bar = bar, Status = status, Timer = timer, Duration = duration };
            if (decision)
            {
                ++decisionsObserved;
                if (decisionCount < decisions.Length) decisions[decisionCount++] = row;
                return;
            }
            ++observed;
            if (count < samples.Length) samples[count++] = row;
        }

        public void Save(string directory, string study, string instance)
        {
            if (count == 0 && decisionCount == 0) return;
            Directory.CreateDirectory(directory);
            string path = Path.Combine(directory, Guid.NewGuid().ToString("N") + ".tsv");
            using (var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            using (var output = new StreamWriter(file))
            {
                output.WriteLine(string.Format(CultureInfo.InvariantCulture, "AQCallbackV2\t{0}\t{1}\t{2}\t{3}\t{4}\t{5}\t{6}\t{7}",
                    study, instance, Stopwatch.Frequency, observed, count, typeof(QualificationCallbackTiming).Module.ModuleVersionId,
                    decisionsObserved, decisionCount));
                output.WriteLine("bar_ticks\tbar\tstatus\tcallback\tduration_ticks");
                for (int i = 0; i < count + decisionCount; ++i)
                {
                    var row = i < count ? samples[i] : decisions[i - count];
                    string reason = (i < count ? "" : "decision-") + (row.Timer ? "timer" : "default");
                    output.WriteLine(string.Format(CultureInfo.InvariantCulture, "{0}\t{1}\t{2}\t{3}\t{4}",
                        row.BarTicks, row.Bar, row.Status, reason, row.Duration));
                }
            }
            count = decisionCount = 0; observed = decisionsObserved = 0;
        }
    }

    // The second source reuses a dedicated paper test account; it never expands
    // the qualification boundary to a real profile or an arbitrary account.
    public static class QualificationRoutingAccounts
    {
        public static bool AwaitingPrimary(string profile, string account, string plugin, bool connected, bool confirmation,
            bool profileListed = true)
        {
            if (plugin != "Paper Trader" || !connected || confirmation) return false;
            if (profile == "AQ Mirror Qualification") return string.IsNullOrEmpty(account);
            // MC 17 also returned a corrupted profile on Default while the
            // paper account remained valid. An unlisted name cannot authorize
            // a chart decision. Await a fresh positively identified callback.
            return !profileListed && (account == "AQ QUAL LEADER" || account == "AQ QUAL FOLLOWER B");
        }
        public static bool SourceAllowed(string profile, string account, string plugin, bool connected, bool confirmation)
        {
            return profile == "AQ Mirror Qualification" && plugin == "Paper Trader" && connected && !confirmation &&
                (account == "AQ QUAL LEADER" || account == "AQ QUAL FOLLOWER B");
        }
        public static bool FollowerAllowed(string source, string profile, string account, string symbolOverride)
        {
            return profile == "AQ Mirror Qualification" && symbolOverride == null &&
                (source == "AQ QUAL LEADER" && (account == "AQ QUAL FOLLOWER A" || account == "AQ QUAL FOLLOWER B") ||
                 source == "AQ QUAL FOLLOWER B" && account == "AQ QUAL FOLLOWER A");
        }
    }

    public sealed class QualificationInboxRegistry
    {
        private readonly object gate = new object();
        private readonly Dictionary<string, object> owners = new Dictionary<string, object>(StringComparer.Ordinal);
        public void Acquire(string label, object owner)
        {
            if (string.IsNullOrWhiteSpace(label) || owner == null) throw new ArgumentException("An inbox requires its label and owner.");
            lock (gate)
            {
                object previous;
                if (owners.TryGetValue(label, out previous))
                {
                    if (!ReferenceEquals(previous, owner)) throw new InvalidOperationException("Use a unique qualification Label for each source chart before arming it.");
                    return;
                }
                if (owners.Count >= 10) throw new InvalidOperationException("Qualification inbox capacity reached.");
                owners.Add(label, owner);
            }
        }
        public void Release(string label, object owner)
        {
            if (label == null) return;
            lock (gate)
            {
                object previous;
                if (owners.TryGetValue(label, out previous) && ReferenceEquals(previous, owner)) owners.Remove(label);
            }
        }
    }
}
