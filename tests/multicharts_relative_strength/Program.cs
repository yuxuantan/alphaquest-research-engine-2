using System;
using System.Collections.Generic;
using System.Linq;
using PowerLanguage.Strategy;

static class Program
{
    private enum Data2Timing { Matched, Lagging, Ahead, Unavailable }
    private enum EntryObservation { Held, EntryBarRoundTrip, Unfilled }

    private static int Submissions(OFB_RelStrength_Signal signal)
    {
        return (int)typeof(OFB_RelStrength_Signal).GetField("entrySubmissionsToday",
            System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).GetValue(signal);
    }

    private static void Check(bool condition, string message)
    {
        if (!condition) throw new Exception(message);
    }

    private static void Feed(OFB_RelStrength_Signal signal, DateTime stamp, double nq, double es, double high, double low, bool calculate)
    {
        signal.Bars.Add(stamp, high, low, nq);
        signal.SecondaryBars.Add(stamp, es, es, es);
        if (calculate) signal.Calculate();
    }

    private static List<string> Run(int direction, bool show, bool permit, bool stopEnabled, bool targetEnabled,
        Data2Timing timing = Data2Timing.Matched, bool bracketExit = false, int quantity = 1,
        double pointValue = 20, double fillGap = 0, bool mutateRange = false,
        EntryObservation observation = EntryObservation.Held)
    {
        var signal = new OFB_RelStrength_Signal(null) { showValidation = show, TradeDir = permit ? 0 : -direction,
            StopFrac = stopEnabled ? .6 : 0, TgtFrac = targetEnabled ? 1 : 0, NumContracts = quantity,
            RejectTotalTrades = true };
        signal.Bars.Info.BigPointValue = pointValue;
        signal.Bars.Info.Resolution.Size = signal.SecondaryBars.Info.Resolution.Size = 1;
        signal.Initialize();
        Check(Submissions(signal) == 0, "Startup does not read native performance properties or invent a submission.");
        int[] days = { 20, 21, 24, 25, 26, 27, 28 };
        double[] move = { 0, 1, 0, -1 };
        for (int day = 0; day < days.Length; ++day)
        {
            var anchor = new DateTime(2025, 11, days[day], 8, 30, 0);
            if (day == 0)
            {
                signal.Bars.Add(anchor.AddMinutes(-1), 20010, 19990, 19999);
                signal.SecondaryBars.Add(anchor.AddMinutes(-2), 5000.25, 5000.25, 5000.25);
            }
            for (int i = 0; i <= 390; ++i)
            {
                bool skippedShock = day >= 5 && i == 30;
                Feed(signal, anchor.AddMinutes(i), skippedShock ? 20400 : 20000 + move[i % 4],
                    i % 2 == 0 ? 5000 : 5000.25, skippedShock ? 20410 : 20010, 19990, true);
            }
        }
        Check(signal.OrderCreator.Sent.Count == 0, "No trades before warmup or on supplied full and early holidays.");
        var session = new DateTime(2025, 12, 1, 8, 30, 0);
        for (int i = 0; i < 30; ++i)
            Feed(signal, session.AddMinutes(i), 20000 + move[i % 4], i % 2 == 0 ? 5000 : 5000.25, 20010, 19990, true);
        var decision = session.AddMinutes(30);
#if AQ_AUDIT_TEST
        signal.Environment.ApplicationCode = PowerLanguage.EApplicationCode.Charting;
        signal.Environment.IsRealTimeCalc = signal.Environment.IsAutoTradingMode = true;
        signal.Profile = "Paper Trader";
        signal.Account = "SIM 001";
        signal.MultiAccountInstanceId = "abcd1234abcd1234abcd1234abcd1234";
        signal.AuditBrokerSymbol = "MNQZ6";
#endif
        Check(signal.OrderCreator.Sent.Count == 0, "No order before 09:00.");
        double decisionPrice = 20000 + direction * 100;
        double fill = decisionPrice + fillGap;
        signal.Bars.Add(decision, decisionPrice + 1, decisionPrice - 1, decisionPrice);
        if (timing == Data2Timing.Matched || timing == Data2Timing.Ahead)
            signal.SecondaryBars.Add(decision, 5000, 5000, 5000);
        if (timing == Data2Timing.Ahead || timing == Data2Timing.Unavailable)
            signal.SecondaryBars.Add(decision.AddMinutes(1), 9000, 9000, 9000);
        if (timing == Data2Timing.Unavailable)
            signal.SecondaryBars.Add(decision.AddMinutes(2), 9000, 9000, 9000);
        signal.Calculate();
        signal.Calculate();
        if (show && timing != Data2Timing.Matched)
        {
            string ts = timing == Data2Timing.Lagging ? "2025-12-01 08:59:00" :
                timing == Data2Timing.Ahead ? "2025-12-01 09:00:00" : "unavailable";
            Check(signal.Output.Written.Any(s => s.Contains("Data2 alignment | Data1=2025-12-01 09:00:00") &&
                s.Contains("ES used=" + ts)), "Alignment logs show the actual causal ES input.");
        }
        if (timing == Data2Timing.Unavailable)
        {
            Check(signal.OrderCreator.Sent.Count == 0, "A close known only from the future cannot generate an entry.");
            return signal.OrderCreator.Sent;
        }
        if (!permit)
        {
            Check(signal.OrderCreator.Sent.Count == 0, "TradeDir blocks order.");
            return signal.OrderCreator.Sent;
        }
        string name = direction > 0 ? "RS.L" : "RS.S";
        Check(signal.OrderCreator.Sent.SequenceEqual(new[] { name + " market " + quantity }), "Decision submits only the next-open entry.");
        Check(Submissions(signal) == 1, "The one daily submission is recorded before its fill is observable.");
#if AQ_AUDIT_TEST
        Feed(signal, decision.AddMinutes(1), fill, 5000, fill + 1, fill - 1, true);
        return signal.OrderCreator.Sent;
#else
        Check(signal.LastStopLoss == (stopEnabled ? 12 * pointValue : 0) && signal.LastProfitTarget == (targetEnabled ? 20 * pointValue : 0),
            "Enabled native specials are prepared while still flat: 12/20 points times $20 per point, per contract.");
        Check(signal.CurSpecOrdersMode == (stopEnabled || targetEnabled ? PowerLanguage.ESpecOrdersMode.PerContract :
            PowerLanguage.ESpecOrdersMode.PerPosition), "Native amounts never multiply by the requested quantity.");
        if (observation != EntryObservation.Held)
        {
            // Simulate both invisible outcomes at the next close. Access to the
            // native getter remains forbidden even when a completed trade exists.
            signal.TotalTrades = observation == EntryObservation.EntryBarRoundTrip ? 1 : 0;
            Feed(signal, decision.AddMinutes(1), fill, 5000.25, fill + 30, fill - 30, true);
            Check(Submissions(signal) == 1 && signal.OrderCreator.Sent.Count == 1,
                "A flat entry-bar close retains one submission without reading native trade counts.");
            Check(signal.DrwTrendLine.Created.Count == 0, "An unobserved held position cannot fabricate protection drawings.");
            // Probe the daily guard independently of the one-decision latch.
            typeof(OFB_RelStrength_Signal).GetField("decided", System.Reflection.BindingFlags.Instance |
                System.Reflection.BindingFlags.NonPublic).SetValue(signal, false);
            double later = 20000 + direction * 200;
            Feed(signal, decision.AddMinutes(5), later, 5000, later + 1, later - 1, true);
            Check(signal.OrderCreator.Sent.Count == 1 && Submissions(signal) == 1,
                "Neither a same-bar exit nor an unfilled parent permits a second daily entry.");
            var tomorrow = session.AddDays(1);
            Feed(signal, tomorrow, 20000, 5000, 20010, 19990, true);
            Check(Submissions(signal) == 0, "A new civil date resets the submission gate.");
            for (int i = 1; i < 30; ++i)
                Feed(signal, tomorrow.AddMinutes(i), 20000 + move[i % 4], i % 2 == 0 ? 5000 : 5000.25, 20010, 19990, true);
            Feed(signal, tomorrow.AddMinutes(30), decisionPrice, 5000, decisionPrice + 1, decisionPrice - 1, true);
            Check(signal.OrderCreator.Sent.Count == 2 && Submissions(signal) == 1,
                "The following eligible day can submit normally with the native property still unavailable.");
            signal.Restart();
            Check(Submissions(signal) == 0, "Restart clears local admission state without reading native trade counts.");
            return signal.OrderCreator.Sent;
        }
        if (mutateRange)
            typeof(OFB_RelStrength_Signal).GetField("averageRange", System.Reflection.BindingFlags.NonPublic |
                System.Reflection.BindingFlags.Instance).SetValue(signal, 200.0);
        signal.StrategyInfo.MarketPosition = direction * quantity;
        signal.StrategyInfo.AvgEntryPrice = fill;
        signal.Bars.Add(decision.AddMinutes(1), fill + 30, fill - 30, fill);
        if (timing != Data2Timing.Ahead)
            signal.SecondaryBars.Add(decision.AddMinutes(1), 5000.25, 5000.25, 5000.25);
        signal.Calculate();
        Check(Submissions(signal) == 1, "Observing a fill does not double-count its submission.");
        var expected = new List<string> { name + " market " + quantity };
        Check(signal.OrderCreator.Sent.SequenceEqual(expected), "Entry close renews native specials without duplicate named exits.");
        int expectedLines = (stopEnabled ? 1 : 0) + (targetEnabled ? 1 : 0);
        if (show)
        {
            Check(signal.Output.Written.Any(s => s.Contains("protection prepared before entry") &&
                s.Contains("activate on the actual fill")), "Output distinguishes preparation from fill observation.");
            Check(signal.DrwTrendLine.Created.Count == expectedLines && signal.DrwTrendLine.Created.All(line =>
                line.Begin.Time == decision.AddMinutes(1) && line.ExtRight && !line.ExtLeft),
                "Each enabled exit starts at its first submission and extends right.");
            if (stopEnabled)
                Check(signal.DrwTrendLine.Created[0].Begin.Price == fill - direction * 12, "Stop line at the submitted price.");
            if (targetEnabled)
                Check(signal.DrwTrendLine.Created.Last().Begin.Price == fill + direction * 20, "Target line at the submitted price.");
        }
        Feed(signal, decision.AddMinutes(5), fill, 5000, fill + 1, fill - 1, true);
        Check(signal.LastStopLoss == (stopEnabled ? 12 * pointValue : 0) && signal.LastProfitTarget == (targetEnabled ? 20 * pointValue : 0),
            "Renewals retain the pre-entry distances even if the range changes and entry gaps.");
        if (show)
            Check(signal.DrwTrendLine.Created.Count == expectedLines && signal.DrwTrendLine.Created.All(line => line.ExtRight),
                "Later bracket submissions keep the same extended lines.");
        var flatTime = bracketExit ? decision.AddMinutes(12) : decision.AddHours(6);
        if (bracketExit) signal.StrategyInfo.MarketPosition = 0;
        if (timing == Data2Timing.Ahead)
        {
            signal.Bars.Add(flatTime, fill + 1, fill - 1, fill);
            signal.SecondaryBars.Add(flatTime.AddMinutes(1), 9000, 9000, 9000);
            signal.SecondaryBars.Add(flatTime.AddMinutes(2), 9000, 9000, 9000);
            signal.Calculate();
        }
        else Feed(signal, flatTime, fill, 5000, fill + 1, fill - 1, true);
        string flat = direction > 0 ? "RS.LF" : "RS.SF";
        if (bracketExit)
            Check(!signal.OrderCreator.Sent.Any(order => order.Contains("this close")), "Observed bracket exit needs no flatten order.");
        else
            Check(signal.OrderCreator.Sent.Last() == flat + " this close " + quantity, "15:00 flattens even when ES is unavailable.");
        if (show)
        {
            Check(signal.Output.Written.Any(s => s.Contains("samples=1980/1950") &&
                s.Contains("NQ close/anchor=" + decisionPrice + "/20000") &&
                s.Contains(timing == Data2Timing.Lagging ? "ES close/anchor=5000.25/5000" : "ES close/anchor=5000/5000")),
                "Decision Output reports anchors and sample gates.");
            Check(signal.Output.Written.Any(s => s.Contains("avg RTH range=20") &&
                s.Contains(bracketExit ? "Observed MP " + direction + " -> 0" : flat + " this close")),
                "Output reports 20-point range and position close or flat submission.");
            Check(signal.DrwText.Created.Count > 0 &&
                signal.DrwTrendLine.Created.Count == expectedLines, "Draws enabled legs only.");
            Check(signal.DrwTrendLine.Created.All(line => line.End.Time == flatTime && !line.ExtRight &&
                line.End.Price == line.Begin.Price), "Historical lines end on the exit bar at their original prices.");
            signal.Restart();
            Check(signal.DrwText.Created.All(t => t.Deleted) && signal.DrwTrendLine.Created.All(t => t.Deleted), "Restart clears drawings.");
        }
        else
            Check(signal.Output.Written.Count == 0 && signal.DrwText.Created.Count == 0 && signal.DrwTrendLine.Created.Count == 0,
                "Validation off is silent.");
        return signal.OrderCreator.Sent;
#endif
    }

    public static void Main()
    {
#if AQ_AUDIT_TEST
        Run(1, false, true, false, false, quantity: 2);
        var root = Environment.GetEnvironmentVariable("AQ_TEST_AUDIT_DIR");
        Check(System.Threading.SpinWait.SpinUntil(() => System.IO.Directory.GetFiles(root, "*.jsonl")
            .Any(path => System.IO.File.ReadAllLines(path).Length >= 5), 5000), "Recorder did not flush.");
#else
        foreach (int direction in new[] { 1, -1 })
        {
            foreach (bool stop in new[] { true, false })
                foreach (bool target in new[] { true, false })
                    Check(Run(direction, false, true, stop, target).SequenceEqual(Run(direction, true, true, stop, target)),
                        "Validation preserves the order stream.");
            Run(direction, true, false, true, true);
            var matched = Run(direction, false, true, true, true);
            Check(matched.SequenceEqual(Run(direction, true, true, true, true, Data2Timing.Lagging)),
                "A missing ES minute uses the last exposed close without stopping entries or exits.");
            Check(matched.SequenceEqual(Run(direction, true, true, true, true, Data2Timing.Ahead)),
                "An exposed future close uses the matching prior close and preserves the order stream.");
            Check(Run(direction, false, true, true, true, bracketExit: true).SequenceEqual(
                Run(direction, true, true, true, true, bracketExit: true)), "Drawing a bracket exit leaves orders unchanged.");
            Run(direction, true, true, true, true, Data2Timing.Unavailable);
            Run(direction, false, true, true, true, quantity: 7, pointValue: 2, fillGap: 25 * direction, mutateRange: true);
            Run(direction, true, true, false, true, quantity: 3, pointValue: 2, fillGap: 25 * direction);
            Run(direction, true, true, true, false, quantity: 4, pointValue: 2, fillGap: -25 * direction);
            foreach (bool stop in new[] { true, false })
                foreach (bool target in new[] { true, false })
                {
                    Run(direction, true, true, stop, target, observation: EntryObservation.EntryBarRoundTrip);
                    Run(direction, true, true, stop, target, observation: EntryObservation.Unfilled);
                }
        }
        Console.WriteLine("Relative Strength: native TotalTrades rejection, entry-bar round trips, unfilled entries, daily/reset/restart guards, long/short, warmup, holidays, alignment, stop/target lines, immediate protection and validation on/off passed.");
#endif
    }
}
