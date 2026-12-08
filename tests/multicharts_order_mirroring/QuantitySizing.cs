using System;
using System.Linq;
using System.IO;
using System.Diagnostics;
using System.Globalization;
using AlphaQuest.Mirroring;

internal static partial class Program
{
    private static void QuantitySizingChecks()
    {
        SizedEntriesAndBrackets();
        SizedPartialTargets();
        SizedAmendmentsAndCorrections();
        SizedPersistence();
        SizedSharedFollower();
        SizedRoundingAndValidation();
        SizedReversals();
        SizedNativeExit();
        SizedReconnectAndMissedEntry();
        SizedOcoTranches();
        SizedOpposingEntryAcknowledgements();
        SizedAllocationSurvivesPeerRetirement();
        SizedTargetAllocationOracles();
        SizedFollowersShareSourceRevisions();
    }

    private static CorrectionPolicy FixedSize(int quantity)
    { return new CorrectionPolicy { QuantityMode = MirrorQuantityMode.FixedInitial, FixedQuantity = quantity }; }

    private static MirrorCommand SizedEntry(Fixture f, MirrorOrder entry, int followerSize)
    {
        f.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
        f.Engine.ObserveLeader(Leader(entry, entry.Quantity));
        var command = f.Dispatch().Single();
        Check(command.Order.Quantity == followerSize, "Entry has the follower's selected quantity");
        Check(f.Route.Tickets[entry.Key].Desired.Quantity == entry.Quantity &&
            f.Route.Tickets[entry.Key].LeaderAccepted.Quantity == entry.Quantity, "Source attribution retains original quantities");
        f.Acknowledge(command, "f-" + entry.Trade, followerSize, MirrorState.Filled);
        Check(f.Route.Trades[entry.TradeKey].ExpectedFollowerNet == entry.Side * followerSize &&
            f.Route.ExposureStatus == "Equal", "Different correctly sized positions are synchronized");
        return command;
    }

    private static void SizedEntriesAndBrackets()
    {
        foreach (int size in new[] { 1, 2, 7 }) foreach (int side in new[] { 1, -1 })
        {
            var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(size));
            var entry = Order(side: side); SizedEntry(f, entry, size);
            var tp = Order("TP", side: -side); tp.Exit = true; tp.Kind = MirrorKind.Limit; tp.LimitTicks = 108100;
            var sl = Order("SL", side: -side); sl.Exit = true; sl.Kind = MirrorKind.Stop; sl.StopTicks = 108000;
            tp.Group = sl.Group = "bracket";
            f.Engine.CommitFrame("VWAP", new[] { entry, tp, sl }, Now.AddSeconds(2));
            f.Engine.ObserveLeader(Leader(tp)); f.Engine.ObserveLeader(Leader(sl));
            var bracket = f.Dispatch().ToArray();
            Check(bracket.Length == 2 && bracket.All(c => c.Order.Quantity == size), "Both resting exits cover follower quantity");
            foreach (var c in bracket) f.Acknowledge(c, "f-" + c.Order.Name);
            Check(f.Route.OrderStatus == "Synchronized", "Scaled resting terms count as synchronized");
            f.Engine.ObserveLeader(Leader(tp, 4, 3));
            var target = bracket.Single(c => c.Order.Name == "TP");
            f.Engine.ObserveFollower(f.Route.Key, tp.Key, new MirrorObservation { BrokerKey = "f-TP", Terms = target.Order,
                Filled = size, State = MirrorState.Filled, Sequence = 4, AtUtc = Now.AddSeconds(4), AverageTicks = 108100 });
            Check(f.Route.Trades[entry.TradeKey].FollowerNet == 0 && f.Route.Trades[entry.TradeKey].ExpectedFollowerNet == 0,
                "Full take profit closes the complete sized trade");
            Check(!f.Dispatch(Now.AddSeconds(5)).Any(c => c.Action != MirrorAction.Cancel), "No spurious entry correction after sized target");
        }
    }

    private static void SizedPartialTargets()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(1));
        var entry = Order(); SizedEntry(f, entry, 1);
        var first = Order("TP1", side: -1, quantity: 2); first.Exit = true; first.Kind = MirrorKind.Limit; first.LimitTicks = 108100;
        var last = Order("TP2", side: -1, quantity: 2); last.Exit = true; last.Kind = MirrorKind.Limit; last.LimitTicks = 108200;
        f.Engine.CommitFrame("VWAP", new[] { entry, first, last }, Now);
        f.Engine.ObserveLeader(Leader(first)); f.Engine.ObserveLeader(Leader(last));
        var target = f.Dispatch().Single();
        Check(target.Order.Key == last.Key && target.Order.Quantity == 1, "Cumulative rounding allocates the single contract to the final half target");
        f.Acknowledge(target, "last-target");
        f.Engine.ObserveLeader(Leader(first, 1, 2));
        Check(f.Route.Trades[entry.TradeKey].ExpectedFollowerNet == 1, "Broker partial fill is not rounded independently");
        f.Engine.ObserveLeader(Leader(first, 2, 3));
        Check(f.Route.Trades[entry.TradeKey].ExpectedFollowerNet == 1, "First half exit does not consume the rounded final contract");
        Check(!f.Dispatch(Now.AddSeconds(4)).Any(), "First source half exit does not cancel or duplicate the final target");
        f.Engine.ObserveLeader(Leader(last, 2, 4));
        f.Engine.ObserveFollower(f.Route.Key, last.Key, new MirrorObservation { BrokerKey = "last-target", Terms = target.Order,
            Filled = 1, State = MirrorState.Filled, Sequence = 5, AtUtc = Now.AddSeconds(5), AverageTicks = 108200 });
        Check(f.Route.Trades[entry.TradeKey].ExpectedFollowerNet == 0 && f.Route.Trades[entry.TradeKey].FollowerNet == 0,
            "Final partial target consumes the remainder exactly");
    }

    private static void SizedAmendmentsAndCorrections()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(2));
        var entry = Order(); entry.Kind = MirrorKind.Stop; entry.StopTicks = 108100;
        f.Engine.CommitFrame("VWAP", new[] { entry }, Now); f.Engine.ObserveLeader(Leader(entry));
        var initial = f.Dispatch().Single(); f.Acknowledge(initial, "working");
        var amended = entry.Copy(); amended.Quantity = 6; amended.StopTicks += 1; amended.Revision = 2;
        f.Engine.CommitFrame("VWAP", new[] { amended }, Now); f.Engine.ObserveLeader(Leader(amended, 0, 3));
        var change = f.Dispatch().Single();
        Check(change.Action == MirrorAction.Modify && change.Order.Quantity == 3 && change.Order.StopTicks == amended.StopTicks,
            "Quantity and price amendments use the frozen initial ratio");
        f.Acknowledge(change, "working", 3, MirrorState.Filled, 4);
        f.Engine.ObserveLeader(Leader(amended, 6, 4));
        f.Engine.Configure(f.Route.Key, FixedSize(9));
        Check(f.Route.Trades[entry.TradeKey].ExpectedFollowerNet == 3, "Editing route policy does not resize existing trade");
        Check(!f.Dispatch(Now.AddSeconds(5)).Any(), "No correction from intentional quantity difference");

        var g = new Fixture(); var policy = FixedSize(2); policy.Entries = true; policy.Exits = true;
        g.Engine.Configure(g.Route.Key, policy); var market = Order();
        g.Engine.CommitFrame("VWAP", new[] { market }, Now); g.Engine.ObserveLeader(Leader(market, 4));
        var sent = g.Dispatch().Single(); g.Acknowledge(sent, "partial", 1, MirrorState.Cancelled);
        g.Engine.Quote("Paper", market.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = Now.AddSeconds(2) });
        var correction = g.Dispatch(Now.AddSeconds(2)).Single();
        Check(correction.Correction && correction.Order.Quantity == 1 && correction.Order.Side == 1,
            "Correction supplies expected two minus actual one, not leader four minus actual one");
    }

    private static void SizedPersistence()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(2));
        var entry = Order(); SizedEntry(f, entry, 2);
        f.Engine.Configure(f.Route.Key, FixedSize(7));
        var restarted = new MirrorEngine(f.Journal, false); var route = restarted.Routes.Single();
        Check(route.Policy.FixedQuantity == 7 && route.Trades[entry.TradeKey].Policy.FixedQuantity == 2 &&
            route.Trades[entry.TradeKey].ExpectedFollowerNet == 2, "JSON restart preserves frozen trade and future policy separately");
        var record = new MirrorRecord { Version = 1, Sequence = 1, Route = route };
        var batch = MirrorBinary.Read(MirrorBinary.Write(new long[] { 1 }, new[] { record }));
        var restored = batch.Records.Single().Route;
        Check(batch.Version == 24 && restored.Policy.FixedQuantity == 7 && restored.Trades[entry.TradeKey].ExpectedFollowerNet == 2,
            "Typed binary journal persists sizing policy, ratio and cumulative fills");
        // Immutable pre-source-OCO writer output; it retains its v23 sizing law.
        var sizingV23 = MirrorBinary.Read("AQM1:H4sIAAAAAAAEE71Ty0rDQBSdUfGBLqIbwVU2Igil0YU7oUEFBVOqgqK7Np0WURuZWldd+BF+mH/g1m/Q+jhnkolTjct44c6dOfd15iazLISQmcKYvfjMhA6KXMRyehY2ao3mrdLDk4MoCDanMnAB1sVxTEWuwh6rOLlX2m/p5Aom0W2l+35LdRKtfK36g5vLXtc2QnwwEIKVXyaF8NZSQjPZmWEelFSqd7rZVhvVw6TXJV3LZhr+1EWE3jnYnWhvGNWPLrZQVeyG5+4NneZwfgtx1siFSeKjtF4TeSNsTK/30nr9vpdpvoT1WmGuupLOsMIBzgLtZAB5MdmS9eKV0KRisYN0LffSAm5gcSuWZnSxl/lsyAiXFMn8nTX6zyk+xttP9ed9MqXIh/XROADQpf5WGjn7hQwPfjYzIre38diF85uHOm/rx3HsHeX/APMo9qLm7MWvNeuAr+hNkx7fuGHGAhBiLGyVmFOGoV/UxgHFsAQAAA==");
        Check(sizingV23.Version == 23 && sizingV23.Records.Single().Route.Policy.FixedQuantity == 7 &&
            sizingV23.Records.Single().Route.Trades[entry.TradeKey].ExpectedFollowerNet == 2,
            "Historical v23 quantity journals remain readable without invented source OCO credits");
        // Immutable fixture emitted by the unchanged pre-sizing (v22) writer.
        var legacy = MirrorBinary.Read("AQM1:H4sIAAAAAAAEExNjYGBghGIgBWYz/IcCkAQIMPIBiZzU9MTkSoeAxILUohpHNrgIO5AFFQSyoABkAEw3UMiglIGBBUi/YGZgEFCHqAFJcwAxxFx9Q2Q2J1Dc2de1xtcvMMoMpBGEEeCAbtfMwPseEMdChNFtADkAoQHMAgkBAN1MOp7vAAAA").Records.Single().Route;
        Check(legacy.Policy.QuantityMode == MirrorQuantityMode.CopyLeader && legacy.Trades["legacy/1"].ExpectedFollowerNet == 4,
            "Pre-sizing v22 journals retain their original 1:1 quantity law");
        var old = MirrorCodec.Read<CorrectionPolicy>("{\"Entries\":false,\"Exits\":false}");
        Check(old.QuantityMode == MirrorQuantityMode.CopyLeader, "Historical JSON defaults to copy leader");
    }

    private static void SizedSharedFollower()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(2));
        var peer = f.Engine.Register("PEER", "Paper|SIM002", FixedSize(3));
        var a = Order(); var b = Order(instance: "PEER", side: -1);
        SizedEntry(f, a, 2);
        f.Engine.CommitFrame("PEER", new[] { b }, Now); f.Engine.ObserveLeader(Leader(b, 4));
        var command = f.Dispatch().Single(); f.Acknowledge(command, "peer", 3, MirrorState.Filled);
        Check(peer.Trades[b.TradeKey].ExpectedFollowerNet == -3, "Same follower has independent per-strategy sizing");
        f.Engine.ReconcileAccount("Paper|SIM002", a.Contract, -1, Now);
        f.Engine.ReconcileAccount("Paper|SIM002", a.Contract, -1, Now.AddSeconds(3));
        Check(!f.Route.Paused && !peer.Paused, "Account reconciliation sums actual sized strategy ledgers");
    }

    private static void SizedRoundingAndValidation()
    {
        foreach (int units in new[] { 1, 500, 1000, 1500, 2250 })
        {
            var f = new Fixture(); f.Engine.Configure(f.Route.Key, new CorrectionPolicy { QuantityMode = MirrorQuantityMode.Multiplier,
                MultiplierThousandths = units });
            var entry = Order(); f.Engine.CommitFrame("VWAP", new[] { entry }, Now); f.Engine.ObserveLeader(Leader(entry, 4));
            var commands = f.Dispatch(); int expected = 4 * units / 1000;
            Check(expected == 0 ? commands.Length == 0 : commands.Single().Order.Quantity == expected,
                "Exact multiplier floors whole contracts without silently forcing a minimum");
        }
        foreach (var invalid in new[] { FixedSize(0), FixedSize(100001), new CorrectionPolicy { QuantityMode = (MirrorQuantityMode)9 },
            new CorrectionPolicy { QuantityMode = MirrorQuantityMode.Multiplier, MultiplierThousandths = 0 } })
        {
            bool failed = false; try { invalid.Validate(); } catch (ArgumentException) { failed = true; }
            Check(failed, "Invalid sizing policy rejects");
        }
    }

    private static void SizedReversals()
    {
        foreach (bool combined in new[] { false, true }) foreach (int side in new[] { 1, -1 })
        {
            var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(3));
            var entry = Order("Original", side: side, quantity: 2); entry.Trade = "1";
            SizedEntry(f, entry, 3);
            var close = Order("Close", side: -side, quantity: 2); close.Trade = "1"; close.Exit = true;
            var open = Order("Opposite", side: -side, quantity: 1); open.Trade = "2";
            close.ReversalPeer = open.Key; open.ReversalPeer = close.Key;
            f.Engine.CommitFrame("VWAP", new[] { close, open }, Now.AddSeconds(2));
            if (combined)
            {
                var physical = open.Copy(); physical.Quantity = 3;
                MirrorOrder accepted;
                Check(f.Engine.ObserveCombinedReversal(new MirrorObservation { BrokerKey = "combined", PhysicalFingerprint = "combo",
                    Terms = physical, Filled = 3, AverageTicks = 108081, State = MirrorState.Filled, AtUtc = Now.AddSeconds(3) }, out accepted),
                    "Combined source reversal remains attributable with unequal follower sizes");
            }
            else { f.Engine.ObserveLeader(Leader(close, 2, 3)); f.Engine.ObserveLeader(Leader(open, 1, 3)); }
            var commands = f.Dispatch(Now.AddSeconds(3));
            if (combined)
            {
                Check(commands.Length == 1 && commands[0].Order.Exit && commands[0].Order.Quantity == 3,
                    "Combined reversal retains the existing close-before-open barrier");
                f.Acknowledge(commands[0], "rev-close", 3, MirrorState.Filled, 4);
                commands = f.Dispatch(Now.AddSeconds(4));
                Check(commands.Length == 1 && !commands[0].Order.Exit && commands[0].Order.Quantity == 3,
                    "New combined reversal leg uses its own three-contract setting after confirmed close");
            }
            Check(commands.Length == (combined ? 1 : 2) && commands.All(c => c.Order.Quantity == 3 && c.Order.Side == -side),
                "Reversal closes actual three and starts a newly sized three-contract episode: combined=" + combined + " side=" + side +
                " commands=" + string.Join(",", commands.Select(c => c.Order.Name + ":" + c.Order.Quantity)) + " reason=" + f.Route.Reason);
            foreach (var command in commands) f.Acknowledge(command, "rev-" + command.Order.Name, 3, MirrorState.Filled, 4);
            Check(f.Route.Trades[close.TradeKey].FollowerNet == 0 && f.Route.Trades[open.TradeKey].FollowerNet == -side * 3 &&
                f.Route.Trades[open.TradeKey].ExpectedFollowerNet == -side * 3, "Both reversal ledgers settle at their independent sizes");
        }
    }

    private static void SizedNativeExit()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(2));
        var entry = Order();
        var rule = new MirrorNativeDirective { Instance = entry.Instance, Trade = entry.Trade, Kind = MirrorNativeKind.StopLoss,
            Amount = 100, ChartPointValue = 20, Tick = .25, Revision = 1 };
        f.Engine.CommitFrame("VWAP", new[] { entry }, Now, new[] { rule });
        f.Engine.ObserveLeader(Leader(entry, 4)); var opening = f.Dispatch().Single();
        f.Acknowledge(opening, "native-sized-entry", 2, MirrorState.Filled);
        var physical = entry.Copy(); physical.Name = "Stop Loss"; physical.Exit = true; physical.Side = -1;
        physical.Kind = MirrorKind.Stop; physical.StopTicks = 108061; physical.Tif = "GTC";
        var accepted = MirrorNativeMatcher.Match(rule, entry.Instance, "Stop Loss", physical, 4, 108081, null);
        f.Engine.CommitNativeAcceptance(accepted, Now.AddSeconds(2)); f.Engine.ObserveLeader(Leader(accepted));
        var command = f.Dispatch().Single();
        Check(command.Order.Quantity == 2 && command.Order.StopTicks == 108061 && command.Order.NativeKind == MirrorNativeKind.StopLoss,
            "Native protection keeps verified source price and follower position quantity");
    }

    private static void SizedReconnectAndMissedEntry()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(2)); var entry = Order();
        f.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        var leader = Leader(entry, 4); leader.PhysicalFingerprint = "source-stable"; f.Engine.ObserveLeader(leader);
        var opening = f.Dispatch().Single(); f.Engine.Sent(opening.Id, "reconnected");
        f.Engine.ObserveFollower(f.Route.Key, entry.Key, new MirrorObservation { BrokerKey = "reconnected", PhysicalFingerprint = "f-stable",
            Terms = opening.Order, Filled = 2, State = MirrorState.Filled, Sequence = 2, AtUtc = Now.AddSeconds(2), AverageTicks = 108081 });
        f.Engine.RouteConnection(f.Route.Key, false); f.Engine.RouteConnection(f.Route.Key, true);
        Check(f.Route.Trades[entry.TradeKey].AwaitingJoin, "Reconnect starts with conservative participation review");
        f.Engine.ConfirmRecoveredParticipation(f.Route, delegate(string key, string fingerprint, MirrorState state, int fill) {
            return key == leader.BrokerKey ? fingerprint == "source-stable" && fill == 4 :
                key == "reconnected" && fingerprint == "f-stable" && fill == 2;
        });
        Check(!f.Route.Trades[entry.TradeKey].AwaitingJoin, "Complete source-four/follower-two evidence proves existing participation");

        var g = new Fixture(); g.Engine.Configure(g.Route.Key, FixedSize(2));
        g.Engine.CommitFrame("VWAP", new[] { entry }, Now); g.Engine.Pause(g.Route.Key, "fixture pause");
        g.Engine.ObserveLeader(Leader(entry, 4)); g.Engine.Resume(g.Route.Key);
        Check(g.Dispatch().Length == 0 && g.Route.Trades[entry.TradeKey].AwaitingJoin, "Sizing never implicitly joins a missed trade");
        g.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = Now.AddSeconds(3) });
        g.Engine.Recover(g.Route.Key, entry.TradeKey, RecoveryChoice.Join, Now.AddSeconds(3));
        var join = g.Dispatch(Now.AddSeconds(3)).Single();
        Check(join.Correction && join.Order.Quantity == 2, "Explicit Join uses the trade's frozen follower quantity");
    }

    private static void SizedOcoTranches()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(1)); var entry = Order(); SizedEntry(f, entry, 1);
        var exits = new MirrorOrder[4];
        for (int i = 0; i < 4; ++i)
        {
            exits[i] = Order("Tranche" + i, side: -1, quantity: 2); exits[i].Exit = true;
            exits[i].Group = i < 2 ? "first" : "second";
            exits[i].Kind = i % 2 == 0 ? MirrorKind.Limit : MirrorKind.Stop;
            exits[i].LimitTicks = 108100; exits[i].StopTicks = 108000;
        }
        f.Engine.CommitFrame("VWAP", new[] { entry }.Concat(exits), Now);
        foreach (var exit in exits) f.Engine.ObserveLeader(Leader(exit));
        var commands = f.Dispatch();
        Check(commands.Length == 2 && commands.All(c => c.Order.Group == "second" && c.Order.Quantity == 1),
            "Each OCO tranche gets one cumulative allocation shared by its stop and target");
        foreach (var command in commands) f.Acknowledge(command, "oco-" + command.Order.Name);
        Check(f.Route.OrderStatus == "Synchronized", "Zero-rounded first tranche is visibly synchronized without phantom orders");
    }

    private static void SizedOpposingEntryAcknowledgements()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(2));
        var buy = Order("Buy"); var sell = Order("Sell", side: -1); buy.Group = sell.Group = "entries";
        buy.Kind = sell.Kind = MirrorKind.Stop; buy.StopTicks = 108100; sell.StopTicks = 108000;
        f.Engine.CommitFrame("VWAP", new[] { buy, sell }, Now);
        f.Engine.ObserveLeader(Leader(buy)); f.Engine.ObserveLeader(Leader(sell, 4));
        var commands = f.Dispatch();
        Check(commands.All(c => c.Order.Quantity == 2) && f.Route.Trades[sell.TradeKey].ExpectedFollowerNet == -2,
            "Acknowledging buy first does not set the direction of the later executed sell alternative");
        // Broker partial observations update the cumulative count only once.
        var partial = Leader(sell, 2, 3); f.Engine.ObserveLeader(partial);
        Check(f.Route.Trades[sell.TradeKey].ExpectedFollowerNet == -2, "A stale lower cumulative fill cannot undo the sized target");
    }

    private static void QuantityBenchmark()
    {
        var journal = new CountingJournal(); var engine = new MirrorEngine(journal, false);
        var frames = LoadFrames(engine, null, 10, 10, FixedSize(2));
        int mapped = WarmLoadMappings(engine, journal), amended = 0;
        var timings = new double[1000]; GC.Collect(); long before = GC.GetTotalMemory(true);
        for (int update = 0; update < timings.Length; ++update)
        {
            var frame = frames[update % frames.Count]; var order = frame[update / frames.Count % frame.Length];
            ++order.Revision; ++order.StopTicks;
            var at = Now.AddMilliseconds(update); long start = Stopwatch.GetTimestamp();
            engine.CommitFrame(order.Instance, frame, at); engine.ObserveLeader(LoadLeader(order, 0, engine.NextObservationSequence()));
            engine.Tick(at);
            foreach (var command in engine.Ready(at, 1000))
            {
                if (command.Action != MirrorAction.Modify || command.Order.Quantity != 2) throw new Exception("Wrong sized amendment in load");
                var ticket = engine.GetRoute(command.Route).Tickets[command.OrderKey];
                engine.Sent(command.Id, ticket.FollowerKey);
                engine.ObserveFollower(command.Route, command.OrderKey, new MirrorObservation { BrokerKey = ticket.FollowerKey,
                    PhysicalFingerprint = ticket.FollowerFingerprints[ticket.FollowerKey], Terms = command.Order, State = MirrorState.Working,
                    Sequence = engine.NextObservationSequence(), AtUtc = at }); ++amended;
            }
            timings[update] = (Stopwatch.GetTimestamp() - start) * 1000.0 / Stopwatch.Frequency;
        }
        Array.Sort(timings); long retained = GC.GetTotalMemory(true) - before;
        if (mapped != 1000 || amended != 10000 || engine.Commands.Any() || engine.Routes.Any(r => r.Paused))
            throw new Exception("Sized load failed to settle every amendment");
        Console.WriteLine(string.Format(CultureInfo.InvariantCulture,
            "{{\"scope\":\"local synthetic sized reducer, command generation and simulated acknowledgements; excludes IO, SDK and broker\",\"mapped_orders\":{0},\"updates\":1000,\"settled_amendments\":{1},\"p99_ms\":{2:F3},\"max_ms\":{3:F3},\"retained_delta_bytes\":{4}}}",
            mapped, amended, timings[989], timings[999], retained));
    }

    private static void SizedAllocationSurvivesPeerRetirement()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(1));
        var older = Order("older"); older.Trade = "older";
        f.Engine.CommitFrame("VWAP", new[] { older }, Now);
        var entry = Order(); SizedEntry(f, entry, 1);
        var first = Order("first", side: -1, quantity: 2); first.Exit = true; first.Kind = MirrorKind.Limit; first.LimitTicks = 108100;
        f.Engine.CommitFrame("VWAP", new[] { entry, first }, Now);
        // Model the unrelated, settled episode being removed by cold-history
        // retirement between the two target submissions. Logical order indices
        // must not derive from the route's shrinking dictionary count.
        f.Route.Tickets.Remove(older.Key); f.Route.Trades.Remove(older.TradeKey);
        var last = first.Copy(); last.Name = "last";
        f.Engine.CommitFrame("VWAP", new[] { entry, first, last }, Now);
        f.Engine.ObserveLeader(Leader(first)); f.Engine.ObserveLeader(Leader(last));
        var command = f.Dispatch().Single();
        Check(command.Order.Key == last.Key && command.Order.Quantity == 1 &&
            f.Route.Tickets[last.Key].SizingIndex > f.Route.Tickets[first.Key].SizingIndex,
            "Retiring an unrelated episode preserves the target allocation order");
    }

    private static void SizedTargetAllocationOracles()
    {
        int[][] expectedAllocations = { new[] { 0, 1, 1 }, new[] { 0, 0, 1, 0, 1 }, new[] { 3, 4 } };
        foreach (var expected in expectedAllocations)
        {
            var f = new Fixture(); int total = expected.Sum(); f.Engine.Configure(f.Route.Key, FixedSize(total));
            var entry = Order(quantity: expected.Length); SizedEntry(f, entry, total);
            var targets = Enumerable.Range(0, expected.Length).Select(i => {
                var target = Order("Target" + i, side: -1, quantity: 1); target.Exit = true;
                target.Kind = MirrorKind.Limit; target.LimitTicks = 108100 + i; return target;
            }).ToArray();
            f.Engine.CommitFrame("VWAP", new[] { entry }.Concat(targets), Now);
            foreach (var target in targets) f.Engine.ObserveLeader(Leader(target));
            var commands = f.Dispatch();
            for (int i = 0; i < targets.Length; ++i)
            {
                var command = commands.SingleOrDefault(c => c.Order.Key == targets[i].Key);
                Check(expected[i] == 0 ? command == null : command != null && command.Order.Quantity == expected[i],
                    "Independent cumulative target allocation oracle " + expected.Length + "/" + total + " leg " + i);
                if (command != null) f.Acknowledge(command, "target-" + i);
            }
            for (int i = 0; i < targets.Length; ++i)
            {
                f.Engine.ObserveLeader(Leader(targets[i], 1, 10 + i));
                var command = commands.SingleOrDefault(c => c.Order.Key == targets[i].Key);
                if (command != null) f.Engine.ObserveFollower(f.Route.Key, targets[i].Key, new MirrorObservation {
                    BrokerKey = "target-" + i, Terms = command.Order, Filled = expected[i], State = MirrorState.Filled,
                    Sequence = 20 + i, AtUtc = Now.AddSeconds(20 + i), AverageTicks = targets[i].LimitTicks });
            }
            Check(f.Route.Trades[entry.TradeKey].FollowerNet == 0 && f.Route.Trades[entry.TradeKey].ExpectedFollowerNet == 0,
                "Every target oracle conserves all follower contracts through the final exit");
        }
    }

    private static void SizedFollowersShareSourceRevisions()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(2));
        var other = f.Engine.Register("VWAP", "Paper|OTHER", new CorrectionPolicy {
            QuantityMode = MirrorQuantityMode.Multiplier, MultiplierThousandths = 1500 });
        var entry = Order(); entry.Kind = MirrorKind.Limit; entry.LimitTicks = 108000;
        f.Engine.CommitFrame("VWAP", new[] { entry }, Now); f.Engine.ObserveLeader(Leader(entry));
        foreach (var command in f.Dispatch()) f.Acknowledge(command, "mixed-" + command.Route);
        for (int revision = 2; revision <= 12; ++revision)
        {
            ++entry.Revision; ++entry.LimitTicks;
            f.Engine.CommitFrame("VWAP", new[] { entry }, Now); f.Engine.ObserveLeader(Leader(entry, 0, revision));
            var commands = f.Dispatch();
            Check(commands.Length == 2 && commands.All(c => c.Action == MirrorAction.Modify &&
                c.Order.Quantity == (c.Route == f.Route.Key ? 2 : 6)), "Shared source price revisions retain each follower's sizing law");
            foreach (var command in commands) f.Acknowledge(command, "mixed-" + command.Route, 0, MirrorState.Working, revision + 20);
        }
        f.Engine.ObserveLeader(Leader(entry, 4, 30));
        foreach (var route in f.Engine.Routes)
        {
            var ticket = route.Tickets[entry.Key]; int quantity = route.Key == f.Route.Key ? 2 : 6;
            f.Engine.ObserveFollower(route.Key, entry.Key, new MirrorObservation { BrokerKey = ticket.FollowerKey,
                Terms = ticket.Accepted, Filled = quantity, State = MirrorState.Filled, Sequence = 50, AtUtc = Now.AddSeconds(30), AverageTicks = 108081 });
        }
        Check(f.Route.Trades[entry.TradeKey].ExpectedFollowerNet == 2 && other.Trades[entry.TradeKey].ExpectedFollowerNet == 6 &&
            f.Engine.Routes.All(r => r.ExposureStatus == "Equal"), "One leader's fills synchronize unequal follower quantities independently");
        var replay = new MirrorEngine(f.Journal, false);
        Check(replay.Routes.Single(r => r.Key == other.Key).Trades[entry.TradeKey].ExpectedFollowerNet == 6 &&
            replay.Routes.Single(r => r.Key == f.Route.Key).Trades[entry.TradeKey].ExpectedFollowerNet == 2,
            "Shared compact revision records replay without mixing follower sizing policies");
    }
}
