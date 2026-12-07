using System;
using System.IO;
using System.Linq;
using AlphaQuest.Qualification;
using AlphaQuest.SdkQualification.Harness;

class Program
{
    static int checks;
    static void Check(bool value) { ++checks; if (!value) throw new Exception("Qualification guard failed."); }
    static void Reject(Action action)
    {
        bool rejected = false;
        try { action(); } catch (ArgumentException) { rejected = true; } catch (InvalidOperationException) { rejected = true; }
        Check(rejected);
    }
    static void Main()
    {
        foreach (string account in new[] { "AQ QUAL LEADER", "AQ QUAL FOLLOWER B" })
        {
            Check(QualificationRoutingAccounts.SourceAllowed("AQ Mirror Qualification", account, "Paper Trader", true, false));
            Check(!QualificationRoutingAccounts.SourceAllowed("Rithmic", account, "Paper Trader", true, false));
            Check(!QualificationRoutingAccounts.SourceAllowed("AQ Mirror Qualification", account, "Rithmic", true, false));
            Check(!QualificationRoutingAccounts.SourceAllowed("AQ Mirror Qualification", account, "Paper Trader", false, false));
            Check(!QualificationRoutingAccounts.SourceAllowed("AQ Mirror Qualification", account, "Paper Trader", true, true));
        }
        foreach (string account in new[] { "SIM 001", "AQ QUAL FOLLOWER A", "", null })
            Check(!QualificationRoutingAccounts.SourceAllowed("AQ Mirror Qualification", account, "Paper Trader", true, false));
        foreach (string source in new[] { "AQ QUAL LEADER", "AQ QUAL FOLLOWER B" })
        {
            Check(QualificationRoutingAccounts.FollowerAllowed(source, "AQ Mirror Qualification", "AQ QUAL FOLLOWER A", null));
            Check(!QualificationRoutingAccounts.FollowerAllowed(source, "Rithmic", "AQ QUAL FOLLOWER A", null));
            Check(!QualificationRoutingAccounts.FollowerAllowed(source, "AQ Mirror Qualification", "AQ QUAL FOLLOWER A", "MNQZ6"));
            Check(!QualificationRoutingAccounts.FollowerAllowed(source, "AQ Mirror Qualification", source, null));
        }
        Check(QualificationRoutingAccounts.AwaitingPrimary("AQ Mirror Qualification", "", "Paper Trader", true, false));
        Check(!QualificationRoutingAccounts.SourceAllowed("AQ Mirror Qualification", "", "Paper Trader", true, false));
        Check(!QualificationRoutingAccounts.AwaitingPrimary("Rithmic", "", "Paper Trader", true, false));
        Check(!QualificationRoutingAccounts.AwaitingPrimary("AQ Mirror Qualification", "", "Rithmic", true, false));
        Check(!QualificationRoutingAccounts.AwaitingPrimary("AQ Mirror Qualification", "SIM 001", "Paper Trader", true, false));
        Check(!QualificationRoutingAccounts.AwaitingPrimary("AQ Mirror Qualification", "", "Paper Trader", false, false));
        Check(!QualificationRoutingAccounts.AwaitingPrimary("AQ Mirror Qualification", "", "Paper Trader", true, true));
        Check(QualificationRoutingAccounts.AwaitingPrimary("D]+b", "AQ QUAL FOLLOWER B", "Paper Trader", true, false, false));
        Check(!QualificationRoutingAccounts.SourceAllowed("D]+b", "AQ QUAL FOLLOWER B", "Paper Trader", true, false));
        Check(!QualificationRoutingAccounts.AwaitingPrimary("Other broker", "AQ QUAL FOLLOWER B", "Paper Trader", true, false, true));
        Check(!QualificationRoutingAccounts.AwaitingPrimary("D]+b", "SIM 001", "Paper Trader", true, false, false));
        Check(!QualificationRoutingAccounts.AwaitingPrimary("D]+b", "AQ QUAL FOLLOWER B", "Paper Trader", false, false, false));
        Check(!QualificationRoutingAccounts.FollowerAllowed("AQ QUAL FOLLOWER B", "AQ Mirror Qualification", "AQ QUAL FOLLOWER B", null));
        Check(QualificationRoutingAccounts.FollowerAllowed("AQ QUAL LEADER", "AQ Mirror Qualification", "AQ QUAL FOLLOWER B", null));
        var inboxes = new QualificationInboxRegistry(); var first = new object(); var second = new object();
        inboxes.Acquire("A", first); inboxes.Acquire("A", first);
        Reject(() => inboxes.Acquire("A", second));
        inboxes.Release("A", second); Reject(() => inboxes.Acquire("A", second));
        inboxes.Release("A", first); inboxes.Acquire("A", second); Check(true);
        for (int i = 1; i < 10; ++i) inboxes.Acquire("source" + i, first);
        Reject(() => inboxes.Acquire("overflow", first));
        inboxes.Release("source1", first); inboxes.Acquire("replacement", first); Check(true);
        QualificationScope.Require(true, true, "AQ Mirror Qualification", "AQ QUAL LEADER", "Paper Trader", true, false);
        Check(true);
        Reject(() => QualificationScope.Require(false, true, "AQ Mirror Qualification", "AQ QUAL LEADER", "Paper Trader", true, false));
        Reject(() => QualificationScope.Require(true, false, "AQ Mirror Qualification", "AQ QUAL LEADER", "Paper Trader", true, false));
        Reject(() => QualificationScope.Require(true, true, "Rithmic", "AQ QUAL LEADER", "Paper Trader", true, false));
        Reject(() => QualificationScope.Require(true, true, "AQ Mirror Qualification", "SIM 001", "Paper Trader", true, false));
        Reject(() => QualificationScope.Require(true, true, "AQ Mirror Qualification", "AQ QUAL LEADER", "Rithmic", true, false));
        Reject(() => QualificationScope.Require(true, true, "AQ Mirror Qualification", "AQ QUAL LEADER", "Paper Trader", false, false));
        Reject(() => QualificationScope.Require(true, true, "AQ Mirror Qualification", "AQ QUAL LEADER", "Paper Trader", true, true));
        const string prefix = "b84b11aa747b4b2ab73257c8448fadca|";
        var named = QualificationRoutingCommand.Parse(prefix + "Bracket|1|4|27000|27020|0|0", .25, false);
        Check(named.Quantity == 4 && named.Stop == 27000 && named.Limit == 27020);
        foreach (int remaining in new[] { 4, 3, 2, 1, 0 })
            Check(named.RemainingBracketQuantity(4, remaining) == remaining);
        var partialBracket = QualificationRoutingCommand.Parse(prefix + "Bracket|1|2|27000|27020|0|0", .25, false);
        Check(partialBracket.RemainingBracketQuantity(4, 4) == 2);
        Check(partialBracket.RemainingBracketQuantity(4, 3) == 1);
        Check(partialBracket.RemainingBracketQuantity(4, 2) == 0);
        Check(partialBracket.RemainingBracketQuantity(4, 1) == 0);
        Check(partialBracket.RemainingBracketQuantity(4, 0) == 0);
        Check(partialBracket.RemainingBracketQuantity(2, 1) == 1);
        Check(partialBracket.RemainingBracketQuantity(1, 1) == 1);
        Reject(() => partialBracket.RemainingBracketQuantity(0, 0));
        Reject(() => partialBracket.RemainingBracketQuantity(5, 4));
        Reject(() => partialBracket.RemainingBracketQuantity(4, -1));
        Reject(() => partialBracket.RemainingBracketQuantity(2, 3));
        Reject(() => QualificationRoutingCommand.Parse(prefix + "Market|1|2|0|0|0|0", .25, false)
            .RemainingBracketQuantity(4, 4));
        Check(QualificationRoutingCommand.Parse(prefix + "Bracket|-1|2|27020|0|0|0", .25, false).Limit == 0);
        Check(QualificationRoutingCommand.Parse(prefix + "Market|1|4|0|0|0|0", .25, false).Quantity == 4);
        foreach (string invalid in new[] { "Market|1|5|0|0|0|0", "Bracket|0|4|27000|27020|0|0",
            "Bracket|1|4|27000.1|27020|0|0", "Bracket|1|4|NaN|27020|0|0" })
            Reject(() => QualificationRoutingCommand.Parse(prefix + invalid, .25, false));
        Reject(() => QualificationRoutingCommand.Parse(prefix + "ProbeLimit|1|1|0|27000|0|0", .25, false));
        var optional = QualificationCommand.Parse(prefix + "Market|1|1|0|0|0|0", .25);
        Check(optional.NativeStop == 0 && optional.NativeTarget == 0);
        var stopLimit = QualificationCommand.Parse(prefix + "StopLimit|-1|2|27000|26999.75|10|20", .25);
        Check(stopLimit.Side == -1 && stopLimit.Quantity == 2 && stopLimit.Limit == 26999.75);
        Check(QualificationCommand.Parse(stopLimit.Canonical(), .25).Canonical() == stopLimit.Canonical());
        var cash = QualificationCommand.Parse(prefix + "MarketCash|1|1|0|0|100|10", .25);
        Check(cash.NativeStop == 100 && cash.NativeTarget == 10 && cash.Action == "MarketCash");
        Check(QualificationCommand.Parse(prefix + "NativeCash|1|1|0|0|0|10", .25).NativeStop == 0);
        Check(QualificationCommand.Parse(prefix + "MarketEod|1|1|0|0|0|0", .25).Action == "MarketEod");
        Check(QualificationCommand.Parse(prefix + "NativeEod|1|1|0|0|0|0", .25).Action == "NativeEod");
        foreach (string invalid in new[] {
            "Market|1|3|0|0|0|0", "Market|0|1|0|0|0|0", "Market|1|1|0|0|NaN|0",
            "Stop|1|1|0|0|0|0", "Limit|1|1|0|0|0|0", "StopLimit|1|1|27000|0|0|0",
            "Market|1|1|0|0|0.1|0", "Market|1|1|0|0|1e308|0", "CancelAll|1|1|0|0|0|0" })
            Reject(() => QualificationCommand.Parse(prefix + invalid, .25));
        Reject(() => QualificationCommand.Parse("not-a-guid|Market|1|1|0|0|0|0", .25));
        foreach (string account in new[] { "AQ QUAL FOLLOWER A", "AQ QUAL FOLLOWER B" })
        { QualificationSdkScope.Require(true, "AQ Mirror Qualification", account, "Paper Trader", true); Check(true); }
        Reject(() => QualificationSdkScope.Require(false, "AQ Mirror Qualification", "AQ QUAL FOLLOWER A", "Paper Trader", true));
        Reject(() => QualificationSdkScope.Require(true, "Rithmic", "AQ QUAL FOLLOWER A", "Paper Trader", true));
        Reject(() => QualificationSdkScope.Require(true, "AQ Mirror Qualification", "SIM 002", "Paper Trader", true));
        Reject(() => QualificationSdkScope.Require(true, "AQ Mirror Qualification", "AQ QUAL LEADER", "Paper Trader", true));
        Reject(() => QualificationSdkScope.Require(true, "AQ Mirror Qualification", "AQ QUAL FOLLOWER A", "Rithmic", true));
        Reject(() => QualificationSdkScope.Require(true, "AQ Mirror Qualification", "AQ QUAL FOLLOWER A", "Paper Trader", false));
        QualificationSdkScope.RequireExposure("MNQ", 2, 0, true, 1); Check(true);
        QualificationSdkScope.RequireExposure("MNQ", 2, 1, true, -1); Check(true);
        QualificationSdkScope.RequireExposure("MNQ", 2, 0, false, 1); Check(true);
        Reject(() => QualificationSdkScope.RequireExposure("NQ", 1, 0, true, 1));
        Reject(() => QualificationSdkScope.RequireExposure("MNQ", 3, 0, true, 1));
        Reject(() => QualificationSdkScope.RequireExposure("MNQ", 2, 1, true, 1));
        Reject(() => QualificationSdkScope.RequireExposure("MNQ", 1, double.NaN, true, 1));
        Reject(() => QualificationSdkScope.RequireExposure("MNQ", 1, double.PositiveInfinity, true, 1));
        Reject(() => QualificationSdkScope.RequireExposure("MNQ", 1, .5, true, 1));
        Reject(() => QualificationSdkScope.RequireExposure("MNQ", 1, 1, false, -1));
        QualificationSdkScope.RequireClosingPair("MNQ", 2, 2, -1); Check(true);
        QualificationSdkScope.RequireClosingPair("MNQ", 2, -2, 1); Check(true);
        Reject(() => QualificationSdkScope.RequireClosingPair("NQ", 2, 2, -1));
        Reject(() => QualificationSdkScope.RequireClosingPair("MNQ", 1, 2, -1));
        Reject(() => QualificationSdkScope.RequireClosingPair("MNQ", 2, 1, -1));
        Reject(() => QualificationSdkScope.RequireClosingPair("MNQ", 2, 2, 1));
        Reject(() => QualificationSdkScope.RequireClosingPair("MNQ", 2, double.NaN, -1));
        Reject(() => QualificationSdkScope.RequireClosingPair("MNQ", 2, double.PositiveInfinity, -1));
        Check(QualificationSdkCommand.Parse(prefix + "StopLimit|1|2|28600|28601|GTC|", .25).Quantity == 2);
        Check(QualificationSdkCommand.Parse(prefix + "Pair|1|1|28600|26000|DAY|", .25).Action == "Pair");
        Check(QualificationSdkCommand.Parse(prefix + "ClosePair|-1|2|26000|28600|GTC|", .25).Action == "ClosePair");
        Check(QualificationSdkCommand.Parse(prefix + "TakeOne|-1|1|0|26001|GTC|", .25).Quantity == 1);
        foreach (string invalid in new[] { "Market|1|3|0|0|DAY|", "Market|1|1|27000|0|DAY|", "Stop|1|1|0|0|DAY|",
            "Stop|1|1|28600.1|0|DAY|", "StopLimit|1|1|28600|0|DAY|", "FlattenReal|1|1|0|0|GTC|", "Market|1|1|NaN|0|GTC|",
            "Market|1|1|0|0|PLATFORM|", "Market|1|1|0|0|DAY|2026-12-01", "ClosePair|-1|1|26000|28600|GTC|",
            "ClosePair|-1|2|0|28600|GTC|", "TakeOne|-1|2|0|26001|GTC|", "TakeOne|-1|1|26000|26001|GTC|" })
            Reject(() => QualificationSdkCommand.Parse(prefix + invalid, .25));
        string directory = Path.Combine(Path.GetTempPath(), "aq-command-handoff-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            string path = Path.Combine(directory, "command.txt");
            Check(QualificationCommandFile.Read(path) == null);
            string command = prefix + "Report|1|1|0|0|GTC|";
            File.WriteAllText(path, command);
            Check(QualificationCommandFile.Read(path) == command);
            string replacement = Path.Combine(directory, "replacement.txt"); File.WriteAllText(replacement, command + "\n");
            File.Replace(replacement, path, null);
            Check(QualificationCommandFile.Read(path) == command + "\n");
            File.WriteAllText(path, new string('x', 4097));
            bool bounded = false; try { QualificationCommandFile.Read(path); } catch (IOException) { bounded = true; }
            Check(bounded);
            var timing = new QualificationCallbackTiming();
            for (int i = 0; i < 8200; ++i) timing.Add(640000000000000000L, 14, 2, i % 2 == 1, i);
            timing.Add(640000000000000001L, 15, 2, true, 8200, true);
            timing.Save(directory, "Probe", "instance");
            timing.Save(directory, "Probe", "instance");
            var files = Directory.GetFiles(directory, "*.tsv");
            Check(files.Length == 1);
            var rows = File.ReadAllLines(files[0]);
            Check(rows.Length == 8195 && rows[0].Split('\t')[4] == "8200" && rows[0].Split('\t')[5] == "8192");
            Check(rows[2].EndsWith("\tdefault\t0") && rows[8193].EndsWith("\ttimer\t8191"));
            Check(rows[8194].EndsWith("\tdecision-timer\t8200") && rows[0].EndsWith("\t1\t1"));
            var phases = new QualificationPhaseTiming();
            for (int i = 0; i <= 2048; ++i)
            {
                long start = System.Diagnostics.Stopwatch.GetTimestamp();
                phases.Begin(start);
                System.Threading.Thread.SpinWait(128);
                phases.Mark(QualificationPhaseTiming.Phase.Scope);
                phases.Mark(QualificationPhaseTiming.Phase.Service);
                phases.Finish(i, i, 2, false, System.Diagnostics.Stopwatch.GetTimestamp() - start, true);
            }
            phases.Begin(0); phases.Begin(0);
            phases.Finish(2050, 2050, 2, false, 10, true);
            phases.Finish(2049, 2049, 2, false, 12, true);
            phases.Save(directory, "Probe", "instance");
            phases.Save(directory, "Probe", "instance");
            var phaseFiles = Directory.GetFiles(directory, "*.phases.tsv");
            Check(phaseFiles.Length == 1);
            var phaseRows = File.ReadAllLines(phaseFiles[0]);
            Check(phaseRows.Length == 2050 && phaseRows[0].EndsWith("\t2051\t2\t2048"));
            Check(phaseRows[2].StartsWith("0\t0\t2\tdecision-default\t") &&
                phaseRows[2049].StartsWith("2047\t2047\t2\tdecision-default\t"));
            if (Environment.OSVersion.Platform == PlatformID.Win32NT)
            {
                Check(phaseRows[0].StartsWith("AQPhaseV3\t") && phaseRows[1].EndsWith("\tthread_cycles\tscope_thread_cycles"));
                Check(phaseRows.Skip(2).All(row =>
                {
                    string[] columns = row.Split('\t');
                    ulong scope = ulong.Parse(columns[columns.Length - 1]);
                    ulong total = ulong.Parse(columns[columns.Length - 2]);
                    return scope > 0 && scope <= total;
                }));
            }
            else Check(phaseRows[0].StartsWith("AQPhaseV1\t") && phaseRows[1].EndsWith("\tRestoreNative"));
        }
        finally { Directory.Delete(directory, true); }
        Console.WriteLine("Qualification driver guards passed " + checks + ". No SDK objects or orders.");
    }
}
