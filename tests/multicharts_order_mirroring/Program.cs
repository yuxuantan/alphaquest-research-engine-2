using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Diagnostics;
using System.Globalization;
using AlphaQuest.Mirroring;

internal static partial class Program
{
    private static int checks;
    // Generic reducer fixtures use short synthetic IDs. Production recovery
    // defaults to requiring retained physical fingerprints; the strict legacy
    // recovery journey below exercises that boundary explicitly.
    private static readonly DateTime Now = new DateTime(2026, 11, 30, 10, 54, 0, DateTimeKind.Utc);
    private static void Check(bool condition, string message)
    {
        ++checks;
        if (!condition) throw new Exception(message);
    }
    private sealed class MemoryJournal : IMirrorJournal
    {
        public readonly List<string> Records = new List<string>();
        public long DurableThrough { get; set; }
        public string Failure { get; set; }
        public long Append(string record)
        {
            if (Failure != null) throw new IOException(Failure);
            Records.Add(record); return Records.Count;
        }
        public IEnumerable<string> Replay() { return Records.ToArray(); }
        public void Flush() { DurableThrough = Records.Count; }
        public void Dispose() {}
    }
    private sealed class Fixture
    {
        public readonly MemoryJournal Journal = new MemoryJournal();
        public readonly MirrorEngine Engine;
        public readonly MirrorRoute Route;
        public Fixture(string instance = "VWAP")
        {
            Engine = new MirrorEngine(Journal, false);
            Route = Engine.Register(instance, "Paper|SIM002", new CorrectionPolicy());
        }
        public MirrorCommand[] Dispatch(DateTime? at = null)
        {
            Engine.Tick(at ?? Now);
            Journal.Flush();
            return Engine.Ready(at ?? Now, 100);
        }
        public void Acknowledge(MirrorCommand command, string id, int fills = 0, MirrorState state = MirrorState.Working, long sequence = 1)
        {
            Engine.Sent(command.Id, id);
            Engine.ObserveFollower(command.Route, command.OrderKey, new MirrorObservation {
                BrokerKey = id, Terms = command.Order.Copy(), Filled = fills, State = state,
                Sequence = sequence, AtUtc = Now.AddSeconds(1), AverageTicks = 108081 });
        }
    }
    private static MirrorOrder Order(string name = "Long", string instance = "VWAP", int side = 1, int quantity = 4)
    {
        return new MirrorOrder { Instance = instance, Trade = "trade1", Name = name, Contract = "CME|MNQZ6",
            Revision = 1, Side = side, Quantity = quantity };
    }
    private static MirrorObservation Leader(MirrorOrder order, int fill = 0, long sequence = 1)
    {
        return new MirrorObservation { BrokerKey = "leader-" + order.Trade + "-" + order.Name, Terms = order.Copy(), Filled = fill,
            AverageTicks = 108081, State = fill == order.Quantity ? MirrorState.Filled : MirrorState.Working,
            Sequence = sequence, AtUtc = Now.AddSeconds(sequence) };
    }

    private static void Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--cancelled-episodes")
        { CancelledEpisodeChecks(); Console.WriteLine("Cancelled episode checks passed " + checks); return; }
        if (args.Length == 1 && args[0] == "--authored-replacements")
        { AuthoredReplacementChecks(); Console.WriteLine("Authored replacement checks passed " + checks); return; }
        if (args.Length == 1 && args[0] == "--source-oco-reductions")
        { SourceOcoReductionChecks(); Console.WriteLine("Source OCO reduction checks passed " + checks); return; }
        if (args.Length == 1 && args[0] == "--quantity-sizing")
        { QuantitySizingChecks(); Console.WriteLine("Quantity sizing checks passed " + checks); return; }
        if (args.Length == 1 && args[0] == "--quantity-benchmark") { QuantityBenchmark(); return; }
        if (args.Length == 1 && args[0] == "--process-crash-matrix") { ProcessCrashMatrix(); return; }
        if (args.Length == 1 && args[0] == "--november-incident")
        {
            NovemberIncident();
            Console.WriteLine("November 30 VWAP incident checks passed " + checks + ".");
            return;
        }
        if (args.Length == 1 && args[0] == "--live-journal-checkpoint")
        {
            LiveJournalCheckpoint();
            Console.WriteLine("Concurrent live reader and journal checkpoint checks passed " + checks + ".");
            return;
        }
        if (args.Length == 4 && args[0] == "--process-crash-child")
        { ProcessCrashChild(args[1], args[2], args[3]); return; }
        if (args.Length == 4 && args[0] == "--captured-transitions")
        {
            long after = long.Parse(args[2], CultureInfo.InvariantCulture);
            long through = long.Parse(args[3], CultureInfo.InvariantCulture);
            if (after < 0 || through <= after) throw new ArgumentException("Invalid replay interval.");
            long previous = after;
            foreach (var record in MirrorJournal.ReadCapturedRecords(args[1]).Where(row => row.Key > after && row.Key <= through))
            {
                if (record.Key != previous + 1)
                    Console.Error.WriteLine("Missing retained writer ordinals " + (previous + 1) + " through " + (record.Key - 1));
                previous = record.Key;
                Console.WriteLine(record.Key.ToString(CultureInfo.InvariantCulture) + "\t" + MirrorCodec.Write(record.Value));
            }
            if (previous != through) throw new IOException("Incomplete capture interval.");
            return;
        }
        if (args.Length == 2 && args[0] == "--replay-capture") { ReplayCapture(args[1]); return; }
        if (args.Length > 0 && args[0] == "--benchmark") { Benchmark(); return; }
        if (args.Length == 2 && args[0] == "--dispatch-load") { DispatchLoad(int.Parse(args[1], CultureInfo.InvariantCulture)); return; }
        if (args.Length == 2 && args[0] == "--idle-load") { IdleLoad(int.Parse(args[1], CultureInfo.InvariantCulture)); return; }
        if ((args.Length == 1 || args.Length == 3) && (args[0] == "--mixed-burst" || args[0] == "--mixed-sustained"))
        {
            try
            {
                bool burst = args[0] == "--mixed-burst";
                int instances = args.Length == 3 ? int.Parse(args[1], CultureInfo.InvariantCulture) : 10;
                int followers = args.Length == 3 ? int.Parse(args[2], CultureInfo.InvariantCulture) : 10;
                MixedLoad(burst ? 1000 : 100, burst ? 10 : 40, instances, followers);
            }
            catch (Exception error) { Console.Error.WriteLine(error); Environment.ExitCode = 1; }
            return;
        }
        if (args.Length == 3 && args[0] == "--settlement-soak")
        {
            SettlementSoak(int.Parse(args[1], CultureInfo.InvariantCulture), int.Parse(args[2], CultureInfo.InvariantCulture));
            return;
        }
        if (args.Length > 0 && args[0] == "--journal-load") { JournalLoad(args.Length > 1 ? int.Parse(args[1], CultureInfo.InvariantCulture) : 10); return; }
        QuantitySizingChecks();
        CompactWireIdentity();
        CachedOrderIdentity();
        EpisodeCompletionAcrossFollowers();
        SeparateMarketReversalLegs();
        CombinedMarketReversalTerms();
        CombinedMarketReversalLifecycle();
        CombinedReversalEntryBasis();
        PartiallyFilledCombinedReversal();
        ExpiredCombinedReversalOpening();
        InstalledChartPriceGrid();
        NativeIdentityAttribution();
        ActualContractIdentity();
        NativeIntentPersistence();
        NativeAcceptance();
        NativeOcoTopologyReplacement();
        PhysicalRecoveryIdentity();
        ReconcileRestoredCancelledEntry();
        IndexedPhysicalOwnership();
        ExecutedAuthoredMarketExit();
        ExecutedAuthoredPricedExit();
        SettlingLocalExitPair();
        BothFollowerOcoExitsExecute();
        BothLeaderOcoExitsExecute();
        CorrectionDeadlineDuringCancellation();
        CorrectionCancellationProtectsWorkingEntry();
        PartialExitOrderQuantity();
        ExitResizedDuringDispatch();
        FollowerExitsBeforeLeader();
        FollowerOcoReductionProof();
        SupportedHostPumpOwnership();
        LegacyJournalBatches();
        MissingDurableSequence();
        PlatformSourceTif();
        TypedBinaryRecovery();
        BasicLifecycle();
        ConsecutivePriceRevisions();
        AmendmentsBeforeFirstFollowerAcknowledgement();
        ConsecutiveWorkingQuantitiesAndTifs();
        AmendmentDurabilityAfterLegacyRecovery();
        NoProtectionAndDurability();
        ObservationOnlyRouting();
        PendingArchiveObservation();
        UnsupportedOrderBeforeSubmission();
        SeparateSyncMeasurements();
        DetachedOrderMeasurements();
        ManualActions();
        GtdCancellationNeedsCause();
        OverlappingTrades();
        RetainedFollowerSelection();
        DeselectedFollowerEpisodes();
        FrameCapacityUpdates();
        QuietRouteWakeup();
        RetainedSourceContext();
        AccountRoutingCycles();
        NovemberIncident();
        PausedFollowerMissedEntry();
        CancelledFollowerMissedEntry();
        QueuedMissedEntry();
        DispatchMissedEntryRace();
        CorrectionLimits();
        DispatchAndReplacement();
        PartialOcoIdentities();
        WithdrawnSlotBarrier();
        StaleOcoMember();
        SeparatePrimaryAcknowledgements();
        ReducedQuantityBelowFollowerFills();
        LateFollowerReplacementFill();
        LateLeaderReplacementFill();
        AuthoredReplacementChecks();
        SourceOcoReductionChecks();
        CancelledEpisodeChecks();
        ExplicitCommandRecovery();
        SharedDestinationRestart();
        ExplicitDetachment();
        AdoptConfirmedRevision();
        SharedRevisionReplay();
        ExplicitFollowerCloseAllocation();
        OcoCancellationOrdering();
        OcoCancellationAcrossPumps();
        DeltaReplay();
        FrozenJournalRecords();
        ExplicitJoinAndTerminalRace();
        ExpiredJoinNeedsNewConsent();
        LeaderClosesDuringJoin();
        CorrectionQuoteAndFillAudit();
        CorrectionsUseFollowerProfileQuotes();
        JoinWorkingEntryRemainder();
        ReconnectedWorkingEntry();
        CorrectedEntryCannotReplay();
        RecoveryAndIsolation();
        JournalRecovery();
        LiveJournalCheckpoint();
        CompactShortJournal();
        JournalFrozenHandoff();
        ColdPhysicalHistory();
        ColdLookupDuringStartupIndex();
        DurableRetirementAndLateFill();
        Console.WriteLine("Mirroring checks passed " + checks);
    }

    [System.Runtime.Serialization.DataContract]
    private sealed class CapturedReplay
    {
        [System.Runtime.Serialization.DataMember] public int Format;
        [System.Runtime.Serialization.DataMember] public MirrorAuditSnapshot Baseline;
        [System.Runtime.Serialization.DataMember] public CapturedStep[] Steps;
        [System.Runtime.Serialization.DataMember] public string Route, Trade;
        [System.Runtime.Serialization.DataMember] public int ExpectedNet;
        [System.Runtime.Serialization.DataMember] public CapturedTransition[] Timeline;
    }
    [System.Runtime.Serialization.DataContract]
    private sealed class CapturedTransition
    {
        [System.Runtime.Serialization.DataMember] public string Type, Key, Physical, SourcePlacementGroup;
        [System.Runtime.Serialization.DataMember] public long Envelope;
        [System.Runtime.Serialization.DataMember] public DateTime AtUtc;
        [System.Runtime.Serialization.DataMember] public MirrorOrder Order;
        [System.Runtime.Serialization.DataMember] public MirrorOrder[] Orders;
        [System.Runtime.Serialization.DataMember] public MirrorNativeDirective[] NativeInstructions;
        [System.Runtime.Serialization.DataMember] public string NativeName;
        [System.Runtime.Serialization.DataMember] public MirrorCommand Expected;
        [System.Runtime.Serialization.DataMember] public MirrorObservation Observation;
    }
    [System.Runtime.Serialization.DataContract]
    private sealed class CapturedStep
    {
        [System.Runtime.Serialization.DataMember] public string Route;
        [System.Runtime.Serialization.DataMember] public MirrorObservation Leader, Follower;
        [System.Runtime.Serialization.DataMember] public int ExpectedNet, ExpectedAccountNet;
    }
    private static void ReplayCapture(string path)
    {
        var input = MirrorCodec.Read<CapturedReplay>(File.ReadAllText(path));
        if (input.Format < 1 || input.Format > 6) throw new ArgumentException("Unsupported captured replay format.");
        var journal = new MemoryJournal();
        if (input.Baseline.Commands.Length != 0) throw new ArgumentException("Replay needs a settled baseline.");
        foreach (var route in input.Baseline.Routes)
            journal.Append(MirrorCodec.Write(new MirrorRecord { Sequence = journal.Records.Count + 1, Route = route }));
        // This fixture replays accepted transitions from an already reconciled
        // baseline. Restart identity qualification is covered independently.
        var engine = new MirrorEngine(journal, false);
        foreach (var route in input.Baseline.Routes)
        {
            engine.RouteConnection(route.Key, !route.Disconnected);
            if (!route.Paused && !route.Disabled) engine.Resume(route.Key);
        }
        if (input.Format == 6)
        {
            ReplayCombinedReversal(input, engine, journal);
            return;
        }
        if (input.Format == 4)
        {
            var route = engine.GetRoute(input.Route);
            var trade = route.Trades[input.Trade];
            var action = input.Timeline.First();
            var observed = input.Timeline.Last();
            Check(input.Timeline.Length == 2 && observed.Type == "Observe" && observed.AtUtc >= action.AtUtc &&
                trade.AwaitingJoin && !trade.JoinApproved && !trade.Skipped && trade.LeaderNet == 1 && trade.FollowerNet == 0,
                "Replay requires the captured missed one-contract trade on the selected follower");
            if (action.Type == "Join")
            {
                engine.Recover(route.Key, trade.Key, RecoveryChoice.Join, action.AtUtc);
                Check(trade.JoinApproved && !trade.AwaitingJoin &&
                    observed.AtUtc > action.AtUtc.AddMilliseconds(trade.JoinPolicy.MaximumAgeMs),
                    "The recorded observation must fall after the actual Join deadline");
                engine.Tick(observed.AtUtc); journal.Flush();
                Check(!trade.JoinApproved && trade.AwaitingJoin && !trade.Skipped && trade.JoinAtUtc == action.AtUtc &&
                    !engine.Commands.Any(), "The corrected candidate must return the recorded expired Join to the operator");
            }
            else Check(action.Type == "Skip", "Unexpected recorded recovery action");
            // For an expired Join this final Skip is a counterfactual operator
            // decision on the corrected candidate. The paper run only observed expiry.
            engine.Recover(route.Key, trade.Key, RecoveryChoice.Skip, action.Type == "Skip" ? action.AtUtc : observed.AtUtc);
            engine.Tick(observed.AtUtc); journal.Flush();
            Check(trade.Skipped && !trade.AwaitingJoin && trade.LeaderNet == 1 && trade.FollowerNet == 0 &&
                !engine.Commands.Any() && route.ExposureStatus == "Leader trade skipped",
                "Skip must report the open exposure difference and leave this follower flat");
            Console.WriteLine("Captured " + action.Type + " replay passed for " + trade.Key +
                ". Leader 1, follower 0, zero broker commands. No SDK calls.");
            return;
        }
        if (input.Format == 3)
        {
            var route = engine.GetRoute(input.Route);
            var accepted = input.Steps.Single();
            engine.CommitFrame(route.Instance, new[] { accepted.Leader.Terms }, accepted.Leader.AtUtc);
            accepted.Leader.Sequence = engine.NextObservationSequence();
            engine.ObserveLeader(accepted.Leader);
            engine.Tick(accepted.Leader.AtUtc); journal.Flush();
            var placement = engine.Ready(accepted.Leader.AtUtc, 100, active => active == route).Single();
            Check(placement.Action == MirrorAction.Place && placement.Order.SameTerms(accepted.Follower.Terms),
                "The captured source acceptance must create exactly its recorded follower limit");
            engine.Sent(placement.Id, accepted.Follower.BrokerKey);
            accepted.Follower.Sequence = engine.NextObservationSequence();
            engine.ObserveFollower(route.Key, placement.OrderKey, accepted.Follower);
            engine.Tick(accepted.Follower.AtUtc); journal.Flush();
            var ticket = route.Tickets[input.Timeline[0].Key];
            string follower = ticket.FollowerKey;
            int first = journal.Records.Count;
            long prior = 0;
            foreach (var step in input.Timeline)
            {
                Check(step.Type == "Leader" && step.Envelope > prior, "Manual replay must retain physical SDK record order");
                prior = step.Envelope;
                step.Observation.Sequence = engine.NextObservationSequence();
                engine.ObserveLeader(step.Observation);
                engine.Tick(step.AtUtc, active => active == route);
                journal.Flush();
                var trade = route.Trades[input.Trade];
                Check(trade.External && !trade.Detached && !trade.AwaitingJoin && trade.LeaderNet == 0 && trade.FollowerNet == 0 &&
                    ticket.FollowerKey == follower && ticket.FollowerState == MirrorState.Working &&
                    ticket.Accepted.SameTerms(ticket.Desired) && !engine.Commands.Any(cmd => cmd.Route == input.Route),
                    "Primary observation " + step.Envelope + " must retain the original follower and isolate the episode: external=" +
                    trade.External + ", state=" + ticket.FollowerState + ", follower=" + ticket.FollowerKey + ", leader/follower=" +
                    trade.LeaderNet + "/" + trade.FollowerNet + ", source sequence=" + ticket.LeaderSequence + "/" + step.Observation.Sequence +
                    ", commands=" + engine.Commands.Count() + ", reason=" + route.Reason);
            }
            Check(!journal.Records.Skip(first).Select(MirrorCodec.Read<MirrorRecord>).Any(record =>
                record.Command != null && record.Command.Route == input.Route), "Manual replay journal contains a follower command");
            Console.WriteLine("Captured manual limit replay passed. " + input.Timeline.Length +
                " primary confirmations, zero follower commands, original working follower " + follower + ". No SDK calls.");
            return;
        }
        if (input.Format == 2 || input.Format == 5) { ReplayBracket(input, engine, journal); return; }
        foreach (var step in input.Steps)
        {
            var authored = step.Leader.Terms;
            engine.CommitFrame(authored.Instance, new[] { authored }, step.Leader.AtUtc);
            step.Leader.Sequence = engine.NextObservationSequence();
            engine.ObserveLeader(step.Leader);
            engine.Tick(step.Leader.AtUtc); journal.Flush();
            var commands = engine.Ready(step.Leader.AtUtc, 100);
            Check(commands.Length == 1 && commands[0].Action == MirrorAction.Place &&
                commands[0].Route == step.Route && commands[0].OrderKey == authored.Key &&
                commands[0].Order.SameTerms(step.Follower.Terms),
                "Captured accepted source transition must generate exactly its recorded follower order. Commands=" + commands.Length +
                "; route=" + engine.Routes.Single(route => route.Key == step.Route).Status +
                "; actions=" + string.Join(",", commands.Select(command => command.Action + "/" + command.OrderKey + "/" + command.Order.Tif)));
            engine.Sent(commands[0].Id, step.Follower.BrokerKey);
            step.Follower.Sequence = engine.NextObservationSequence();
            engine.ObserveFollower(step.Route, authored.Key, step.Follower);
            engine.Tick(step.Follower.AtUtc); journal.Flush();
            var trade = engine.Routes.Single(route => route.Key == step.Route).Trades[authored.Instance + "/" + authored.Trade];
            Check(trade.LeaderNet == step.ExpectedNet && trade.FollowerNet == step.ExpectedNet &&
                !trade.External && !trade.AwaitingJoin && engine.Ready(step.Follower.AtUtc, 100).Length == 0,
                "Recorded fill must settle its own strategy ledger without duplicate commands");
            var destination = engine.Routes.Single(route => route.Key == step.Route).Destination;
            Check(engine.Routes.Where(route => route.Destination == destination).SelectMany(route => route.Trades.Values)
                .Where(value => value.Contract == authored.Contract).Sum(value => value.FollowerNet) == step.ExpectedAccountNet,
                "Summed strategy exposure must match the independently captured follower account net");
        }
        Console.WriteLine("Captured transition replay passed " + checks + " checks across " + input.Steps.Length + " recorded orders. No SDK or orders.");
    }

    private static void ReplayCombinedReversal(CapturedReplay input, MirrorEngine engine, MemoryJournal journal)
    {
        Check(input.Timeline.Length >= 3 && input.Baseline.Routes.Length == 2, "Expected two reconciled paper followers and one physical reversal");
        var frame = input.Timeline[0];
        var captured = input.Timeline.Single(step => step.Type == "ObserveCombined" && step.Observation.State == MirrorState.Filled);
        var empty = input.Timeline.Single(step => step.Type == "Frame" && step.Orders.Length == 0);
        var physical = captured.Observation;
        var close = frame.Orders.Single(order => order.Exit);
        var open = frame.Orders.Single(order => !order.Exit);
        Check(frame.Type == "Frame" && frame.AtUtc < empty.AtUtc && frame.AtUtc < captured.AtUtc &&
            empty.AtUtc != captured.AtUtc && captured.AtUtc == physical.AtUtc &&
            input.Timeline.SkipWhile(step => step != captured).Skip(1).All(step => step == empty) &&
            close.Instance == open.Instance && physical.Terms.Key == open.Key && MirrorEngine.IsReversalPair(close, open),
            "The reconstructed authored pair and observed reversal have one unambiguous withdrawal");
        foreach (var snapshot in input.Baseline.Routes)
        {
            var route = engine.GetRoute(snapshot.Key);
            var entry = snapshot.Tickets.Values.Single();
            engine.ConfirmRecoveredParticipation(route, (key, fingerprint, state, filled) =>
                key == entry.FollowerKey && fingerprint == entry.FollowerFingerprints[key] && state == entry.FollowerState && filled == entry.FollowerFilled ||
                key == entry.LeaderKey && fingerprint == entry.LeaderFingerprints[key] && state == entry.LeaderState && filled == entry.LeaderFilled);
            var prior = route.Trades[close.TradeKey];
            Check(!prior.AwaitingJoin && prior.LeaderNet == prior.FollowerNet && prior.LeaderNet == -close.Side * close.Quantity,
                "Receipt scope proves the follower was already participating in the closing episode");
        }
        engine.CommitFrame(close.Instance, frame.Orders, frame.AtUtc);
        var previousAt = frame.AtUtc;
        int previousFilled = 0;
        foreach (var step in input.Timeline.Skip(1).TakeWhile(step => step != captured))
        {
            if (step.AtUtc <= previousAt || step.AtUtc >= captured.AtUtc)
                throw new InvalidOperationException("Captured reversal callbacks are out of order.");
            previousAt = step.AtUtc;
            if (step == empty)
            {
                engine.CommitFrame(close.Instance, empty.Orders, empty.AtUtc);
                engine.Tick(empty.AtUtc); journal.Flush();
                Check(engine.Ready(empty.AtUtc, 16).Length == 0, "A still-working leader reversal cannot place follower orders");
                continue;
            }
            var partial = step.Observation;
            Check(step.Type == "ObserveCombined" && partial.AtUtc == step.AtUtc && partial.State == MirrorState.Working &&
                partial.BrokerKey == physical.BrokerKey && partial.PhysicalFingerprint == physical.PhysicalFingerprint &&
                partial.Terms.SameTerms(physical.Terms) && previousFilled < partial.Filled && partial.Filled < physical.Filled,
                "The recorded partial must advance the same physical market reversal");
            previousFilled = partial.Filled;
            var closingQuantity = Math.Min(close.Quantity, partial.Filled);
            MirrorOrder matched;
            Check(engine.ObserveCombinedReversal(partial, out matched) && matched.Key == open.Key &&
                engine.Routes.All(route => route.Trades[close.TradeKey].LeaderNet == -close.Side * (close.Quantity - closingQuantity) &&
                    route.Trades[open.TradeKey].LeaderNet == open.Side * (partial.Filled - closingQuantity)),
                "The recorded partial fills the old episode before allocating anything to the new episode");
            engine.Tick(step.AtUtc); journal.Flush();
            Check(engine.Ready(step.AtUtc, 16).Length == 0, "A working combined reversal cannot release a follower order");
        }
        MirrorOrder accepted;
        Check(engine.ObserveCombinedReversal(physical, out accepted) && accepted.Key == open.Key,
            "The installed Paper Trader physical fill is attributable to both authored market legs");
        engine.Tick(captured.AtUtc); journal.Flush();
        var closes = engine.Ready(captured.AtUtc, 16);
        Check(closes.Length == 2 && closes.All(command => command.OrderKey == close.Key && command.Order.Quantity == close.Quantity),
            "One close per follower is queued, with no opposite entry before a follower close");
        foreach (var command in closes.OrderBy(order => order.Route))
        {
            var route = engine.GetRoute(command.Route);
            AcknowledgeReplayFill(engine, route, command, "close", physical);
            engine.Tick(captured.AtUtc.AddMilliseconds(100)); journal.Flush();
            var entry = engine.Ready(captured.AtUtc.AddMilliseconds(100), 16).Single();
            Check(entry.Route == route.Key && entry.OrderKey == open.Key && entry.Order.Quantity == open.Quantity,
                "The other follower stays blocked until its own close fills");
            AcknowledgeReplayFill(engine, route, entry, "open", physical);
        }
        engine.Tick(captured.AtUtc.AddMilliseconds(200)); journal.Flush();
        Check(engine.Ready(captured.AtUtc.AddMilliseconds(200), 16).Length == 0 &&
            engine.Routes.All(route => route.Trades[close.TradeKey].FollowerNet == 0 &&
                route.Trades[open.TradeKey].FollowerNet == open.Side * open.Quantity),
            "The counterfactual replay produces exact independent follower exposures without duplicate dispatch");
        if (empty.AtUtc > captured.AtUtc)
        {
            engine.CommitFrame(close.Instance, empty.Orders, empty.AtUtc);
            engine.Tick(empty.AtUtc); journal.Flush();
            Check(engine.Ready(empty.AtUtc, 16).Length == 0 &&
                engine.Routes.All(route => route.Trades[close.TradeKey].FollowerNet == 0 &&
                    route.Trades[open.TradeKey].FollowerNet == open.Side * open.Quantity),
                "The recorded later empty frame cannot revive either reversal order");
        }
        Console.WriteLine("Captured Paper Trader combined reversal replay passed " + checks + ". Follower receipts were synthetic.");
    }

    private static void AcknowledgeReplayFill(MirrorEngine engine, MirrorRoute route, MirrorCommand command, string leg, MirrorObservation physical)
    {
        string key = route.Destination + "|synthetic-" + leg;
        engine.Sent(command.Id, key);
        engine.ObserveFollower(route.Key, command.OrderKey, new MirrorObservation { BrokerKey = key, PhysicalFingerprint = key,
            State = MirrorState.Filled, Terms = command.Order.Copy(), AtUtc = physical.AtUtc, AverageTicks = physical.AverageTicks,
            Filled = command.Order.Quantity, Sequence = engine.NextObservationSequence() });
    }

    private static void ReplayBracket(CapturedReplay input, MirrorEngine engine, MemoryJournal journal)
    {
        var route = engine.GetRoute(input.Route);
        var recorded = new Dictionary<string, MirrorCommand>();
        var sent = new HashSet<string>();
        var released = new HashSet<string>();
        int first = journal.Records.Count;
        long prior = 0;
        foreach (var step in input.Timeline)
        {
            Check(step.Envelope >= prior, "Recorded reducer transitions must retain journal order");
            prior = step.Envelope;
            switch (step.Type)
            {
                case "Frame": engine.CommitFrame(route.Instance, step.Orders, step.AtUtc, step.NativeInstructions); break;
                case "Native":
                    var rule = route.NativeInstructions[step.Order.NativeKind.Value.ToString()];
                    var entries = route.Tickets.Values.Where(ticket => ticket.Desired.Trade == rule.Trade && !ticket.Desired.Exit).ToArray();
                    var exposure = route.Trades[step.Order.TradeKey];
                    MirrorTicket previous;
                    route.Tickets.TryGetValue(step.Order.Key, out previous);
                    var matched = MirrorNativeMatcher.Match(rule, route.Instance, step.NativeName, step.Order,
                        exposure.LeaderNet, entries.Sum(ticket => ticket.LeaderFillValue) / entries.Sum(ticket => ticket.LeaderFilled),
                        previous == null ? null : previous.Desired);
                    Check(matched.Key == step.Order.Key && matched.Revision == step.Order.Revision && matched.SameTerms(step.Order),
                        "Installed native acceptance must match its authored instruction and reconstructed primary fill basis");
                    engine.CommitNativeAcceptance(matched, step.AtUtc);
                    break;
                case "Tif": engine.ResolveSourceTif(step.Key, step.Order.Tif, step.Order.Expiry); break;
                case "Leader": engine.ObserveLeader(step.Observation); break;
                case "Follower": engine.ObserveFollower(input.Route, step.Key, step.Observation); break;
                case "Command":
                    engine.Tick(step.AtUtc, active => active == route);
                    var actual = engine.Commands.SingleOrDefault(command => command.OrderKey == step.Key &&
                        command.Route == input.Route && command.Action == step.Expected.Action && !command.Taken &&
                        command.Correction == step.Expected.Correction && command.Order.SameTerms(step.Expected.Order));
                    Check(actual != null, "Missing expected " + step.Expected.Action + " for " + step.Key + " at " + prior);
                    recorded.Add(step.Expected.Id, actual);
                    break;
                case "Sent":
                    journal.Flush();
                    var pending = recorded[step.Expected.Id];
                    if (!released.Contains(pending.Id))
                        foreach (var eligible in engine.Ready(step.AtUtc, 128, active => active == route))
                            released.Add(eligible.Id);
                    Check(released.Contains(pending.Id) && engine.Dispatchable(pending.Id, step.AtUtc) &&
                        pending.PlacementGroup == step.SourcePlacementGroup && sent.Add(pending.Id),
                        "Recorded submission must have the same eligible group and dispatch exactly once at " + prior);
                    engine.Sent(pending.Id, step.Physical);
                    break;
                case "KeepPair":
                    Check(input.Format == 5 && ReferenceEquals(step, input.Timeline.Last()) &&
                        step.Expected.Action == MirrorAction.Cancel && step.Expected.BrokerKey == route.Tickets[step.Key].FollowerKey,
                        "The counterfactual starts at the captured cancellation of a specific physical leg");
                    engine.Tick(step.AtUtc, active => active == route); journal.Flush();
                    var activeTrade = route.Trades[input.Trade];
                    var exits = route.Tickets.Values.Where(t => t.Desired.TradeKey == input.Trade && t.Desired.Exit).ToArray();
                    Check(activeTrade.Terminal && activeTrade.LeaderNet == 0 && activeTrade.FollowerNet == input.ExpectedNet &&
                        exits.Length == 2 && exits.All(t => t.FollowerKey != null && t.FollowerFilled == 0 && !t.Closed) &&
                        exits.Sum(t => t.LeaderFilled) == 1 && sent.Count == 3 && !route.Paused &&
                        !engine.Commands.Any(cmd => cmd.Action == MirrorAction.Cancel || cmd.Correction) && engine.Ready(step.AtUtc, 128).Length == 0,
                        "Both mapped exits must survive the primary fill while the remaining follower position can still close locally");
                    Console.WriteLine("Recorded OCO exit replay passed at journal envelope " + step.Envelope +
                        ". Three original placements matched; the router withheld the captured sibling cancellation. " +
                        "No subsequent follower fill is assumed. No SDK calls.");
                    return;
                default: throw new InvalidDataException("Unknown captured transition " + step.Type);
            }
        }
        engine.Tick(input.Timeline.Last().AtUtc, active => active == route); journal.Flush();
        var ledger = route.Trades[input.Trade];
        var prepared = journal.Records.Skip(first).Select(MirrorCodec.Read<MirrorRecord>)
            .Where(row => row.Command != null && !row.Command.Taken).Select(row => row.Command.Id).Distinct().ToArray();
        Check(new HashSet<string>(prepared).SetEquals(recorded.Values.Select(cmd => cmd.Id)) && sent.Count == prepared.Length,
            "The physical replay must account for every command, including unsent or duplicate exits");
        Check(ledger.Terminal == (input.ExpectedNet == 0) && ledger.LeaderNet == input.ExpectedNet &&
            ledger.FollowerNet == input.ExpectedNet && !ledger.External && !ledger.AwaitingJoin &&
            !route.Paused && !route.Disconnected && !engine.Commands.Any(cmd => cmd.Route == input.Route),
            "Both strategy ledgers must match the captured exposure without further commands or recovery");
        Console.WriteLine("Captured " + (input.Timeline.Any(step => step.Type == "Native") ? "native" : "managed") +
            " bracket replay passed. " + input.Timeline.Length + " recorded transitions, " +
            sent.Count + " matched dispatches, zero outstanding commands, final leader/follower " +
            ledger.LeaderNet + "/" + ledger.FollowerNet + ". No SDK calls.");
    }

    private static void EpisodeCompletionAcrossFollowers()
    {
        var f = new Fixture(); var second = f.Engine.Register("VWAP", "Paper|SIM003", new CorrectionPolicy());
        var order = Order(); order.Trade = "1";
        f.Engine.CommitFrame("VWAP", new[] { order }, Now); f.Engine.ObserveLeader(Leader(order, 1));
        f.Engine.DetachTrade(f.Route.Key, "VWAP/1");
        Check(!f.Engine.EpisodeTerminal("VWAP", 1), "Detaching one follower cannot advance the healthy follower's active episode");
        f.Engine.DetachTrade(second.Key, "VWAP/1");
        Check(f.Engine.EpisodeTerminal("VWAP", 1) && !f.Engine.EpisodeTerminal("unknown", 1),
            "A source episode completes only when every retained route has completed it");
    }

    private static void CompactWireIdentity()
    {
        var order = Order(new string('x', 200), "aaa387957b874932a5648ff69a9d0814");
        string tag = MirrorWireIdentity.For(order);
        Check(tag.Length == 31 && tag.All(c => char.IsLetterOrDigit(c) || c == '-' || c == '_'),
            "Installed 31-character name boundary preserves the complete compact ASCII tag");
        var revision = order.Copy(); revision.Revision++; revision.Quantity++;
        Check(MirrorWireIdentity.For(revision) == tag && MirrorWireIdentity.For(order.Copy()) == tag,
            "Wire identity survives revision changes and state replay");
        var other = order.Copy(); other.Instance = "aaa387957b874932a5648ff69a9d0815";
        Check(MirrorWireIdentity.For(other) != tag && !MirrorWireIdentity.BelongsTo(tag, other.Instance) &&
            MirrorWireIdentity.BelongsTo(tag, order.Instance), "Strategies sharing a human order name retain separate tags");
        other = order.Copy(); other.Trade += "2";
        Check(MirrorWireIdentity.For(other) != tag, "Distinct trade episodes cannot reuse a source tag");
        other = order.Copy(); other.Name += "#2";
        Check(MirrorWireIdentity.For(other) != tag, "Withdrawn and reintroduced generations get a distinct source tag");
        var tags = new HashSet<string>();
        for (int n = 0; n < 10000; ++n) { other = order.Copy(); other.Name += n.ToString(CultureInfo.InvariantCulture); tags.Add(MirrorWireIdentity.For(other)); }
        Check(tags.Count == 10000, "Ten thousand source identities remain distinct within the installed name limit");
    }

    private static void IndexedPhysicalOwnership()
    {
        var fixture = new Fixture(); var first = Order("first"); var second = Order("second");
        fixture.Engine.CommitFrame("VWAP", new[] { first, second }, Now);
        var source = Leader(first); source.PhysicalFingerprint = "fixture-source-fingerprint";
        fixture.Engine.ObserveLeader(source); fixture.Engine.ObserveLeader(Leader(second));
        Check(fixture.Engine.MappedSource("VWAP", source.BrokerKey, source.PhysicalFingerprint).Key == first.Key &&
            fixture.Engine.MappedSource("OTHER", source.BrokerKey, source.PhysicalFingerprint) == null &&
            fixture.Engine.MappedSource("VWAP", source.BrokerKey, "reused-physical-id") == null,
            "Indexed source ownership requires both its selected instance and retained physical fingerprint");
        var commands = fixture.Dispatch();
        fixture.Engine.Sent(commands.Single(command => command.OrderKey == first.Key).Id, "Paper|SIM002|401");
        MirrorRoute indexedRoute; MirrorTicket indexedTicket;
        Check(fixture.Engine.MappedFollower("Paper|SIM002|401", out indexedRoute, out indexedTicket) &&
            indexedRoute.Key == fixture.Route.Key && indexedTicket.Desired.Key == first.Key,
            "A broker-returned physical follower ID immediately indexes its pending logical ticket");
        fixture.Engine.Sent(commands.Single(command => command.OrderKey == second.Key).Id, "Paper|SIM002|401");
        Check(fixture.Route.Paused && fixture.Route.Tickets[second.Key].FollowerKey == null &&
            fixture.Engine.Commands.Single(command => command.OrderKey == second.Key).CandidateKeys.Single() == "Paper|SIM002|401",
            "A duplicate returned physical ID quarantines the new command and retains the candidate without overwriting the existing mapping");
        var recovered = new MirrorEngine(fixture.Journal, false);
        Check(recovered.MappedFollower("Paper|SIM002|401", out indexedRoute, out indexedTicket) && indexedTicket.Desired.Key == first.Key &&
            recovered.MappedSource("VWAP", source.BrokerKey, source.PhysicalFingerprint).Key == first.Key,
            "Replay reconstructs the physical indexes once while preserving unresolved duplicate-ID evidence");
    }

    private static void ExecutedAuthoredMarketExit()
    {
        foreach (bool native in new[] { false, true })
        {
            var fixture = new Fixture(); var entry = Order();
            fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now); fixture.Engine.ObserveLeader(Leader(entry, 4));
            fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
            var exit = Order(native ? "native:SessionExit#1" : "Close", "VWAP", -1); exit.Exit = true;
            if (native)
            {
                exit.NativeKind = MirrorNativeKind.SessionExit;
                fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now.AddSeconds(2), new[] { new MirrorNativeDirective {
                    Instance = "VWAP", Trade = "trade1", Kind = MirrorNativeKind.SessionExit, ChartPointValue = 2, Tick = .25, Revision = 1 } });
                fixture.Engine.CommitNativeAcceptance(exit, Now.AddSeconds(3));
            }
            else
            {
                fixture.Engine.CommitFrame("VWAP", new[] { entry, exit }, Now.AddSeconds(2));
                // The first broker fill can arrive after this one-shot Send
                // disappeared from the next complete strategy frame.
                fixture.Engine.CommitFrame("VWAP", new MirrorOrder[0], Now.AddSeconds(3));
            }
            var execution = Leader(exit, 4, 4); fixture.Engine.ObserveLeader(execution);
            var command = fixture.Dispatch(execution.AtUtc).Single();
            Check(!command.Correction && command.Order.Name == exit.Name && command.Order.Kind == MirrorKind.Market &&
                command.Order.Quantity == 4 && !command.Order.Withdrawn && command.Order.NativeKind == exit.NativeKind,
                "An executed authored market/session exit mirrors its own four-contract action even with optional corrections disabled");
            fixture.Engine.Sent(command.Id, "copied-exit");
            fixture.Engine.ObserveFollower(command.Route, command.OrderKey, new MirrorObservation { BrokerKey = "copied-exit", Terms = command.Order.Copy(),
                Filled = 1, State = MirrorState.Working, Sequence = 10, AtUtc = Now.AddSeconds(5) });
            Check(fixture.Dispatch(Now.AddSeconds(20)).Length == 0 && fixture.Route.Trades.Values.Single().FollowerNet == 3,
                "A mapped, partially executing market exit is retained after the new-submission deadline instead of being canceled or duplicated");
        }
        var expired = new Fixture(); var initial = Order(); var close = Order("Close", "VWAP", -1); close.Exit = true;
        expired.Engine.CommitFrame("VWAP", new[] { initial }, Now); expired.Engine.ObserveLeader(Leader(initial, 4));
        expired.Acknowledge(expired.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        expired.Engine.CommitFrame("VWAP", new[] { close }, Now.AddSeconds(2));
        expired.Engine.ObserveLeader(Leader(close, 4, 3));
        Check(expired.Dispatch(Now.AddSeconds(20)).Length == 0 && expired.Route.Trades.Values.Single().FollowerNet == 4,
            "An expired unsubmitted market exit remains a discrepancy governed by the explicit exit-correction policy");
        var restored = new MirrorEngine(expired.Journal, false); var route = restored.Routes.Single();
        Check(route.Trades.Values.Single().AwaitingJoin && route.Tickets[close.Key].LeaderEventUtc == Now.AddSeconds(3),
            "Restart preserves the actual source event clock and marks terminal leader trades with remaining follower exposure for recovery");
        restored.Connection(route.Destination, true); restored.Resume(route.Key); restored.Tick(Now.AddSeconds(4));
        Check(restored.Ready(Now.AddSeconds(4), 10).Length == 0,
            "Reconnection cannot replay a missed authored market exit through the fresh continuous-coverage path");
    }

    private static void ExecutedAuthoredPricedExit()
    {
        foreach (var kind in new[] { MirrorKind.Limit, MirrorKind.Stop, MirrorKind.StopLimit })
        {
            var fixture = new Fixture(); var entry = Order();
            fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now); fixture.Engine.ObserveLeader(Leader(entry, 4));
            fixture.Acknowledge(fixture.Dispatch().Single(), "priced-entry", 4, MirrorState.Filled);
            var exit = Order("PricedClose", "VWAP", -1); exit.Exit = true; exit.Kind = kind;
            exit.StopTicks = kind == MirrorKind.Limit ? 0 : 108080;
            exit.LimitTicks = kind == MirrorKind.Stop ? 0 : 108076;
            fixture.Engine.CommitFrame("VWAP", new[] { entry, exit }, Now.AddSeconds(2));
            fixture.Engine.CommitFrame("VWAP", new MirrorOrder[0], Now.AddSeconds(3));
            var execution = Leader(exit, 4, 4); fixture.Engine.ObserveLeader(execution);
            var copies = fixture.Dispatch(execution.AtUtc);
            Check(copies.Length == 1, "A freshly executed authored priced exit still produces its own copy after the leader trade became terminal");
            var command = copies.Single();
            Check(!command.Correction && command.Order.Kind == kind && command.Order.Quantity == 4 &&
                command.Order.StopTicks == exit.StopTicks && command.Order.LimitTicks == exit.LimitTicks && !command.Order.Withdrawn,
                "A fast source exit preserves its exact stop/limit terms without requiring or inventing a market correction");
            fixture.Acknowledge(command, "priced-close", 4, MirrorState.Filled);
            Check(fixture.Route.Trades.Values.Single().FollowerNet == 0, "The priced exit settles its own attributed follower exposure");
        }

        var blocked = new Fixture(); var initial = Order();
        blocked.Engine.CommitFrame("VWAP", new[] { initial }, Now); blocked.Engine.ObserveLeader(Leader(initial, 4));
        blocked.Acknowledge(blocked.Dispatch().Single(), "barrier-entry", 4, MirrorState.Filled);
        var stop = Order("SL", "VWAP", -1); stop.Exit = true; stop.Kind = MirrorKind.Stop; stop.StopTicks = 108000; stop.Group = "exits";
        blocked.Engine.CommitFrame("VWAP", new[] { initial, stop }, Now.AddSeconds(2)); blocked.Engine.ObserveLeader(Leader(stop, 0, 2));
        blocked.Acknowledge(blocked.Dispatch(Now.AddSeconds(2)).Single(), "barrier-stop");
        var target = Order("TP", "VWAP", -1); target.Exit = true; target.Kind = MirrorKind.Limit; target.LimitTicks = 108176; target.Group = "exits";
        blocked.Engine.CommitFrame("VWAP", new[] { initial, stop, target }, Now.AddSeconds(3));
        blocked.Engine.ObserveLeader(Leader(target, 4, 3));
        var cancel = blocked.Dispatch(Now.AddSeconds(3)).Single();
        Check(cancel.Action == MirrorAction.Cancel && cancel.Order.Name == stop.Name,
            "A source-filled priced exit waits for cancellation of a different working follower exit");
        blocked.Engine.ObserveFollower(cancel.Route, cancel.OrderKey, new MirrorObservation {
            BrokerKey = "barrier-stop", Terms = cancel.Order.Copy(), Filled = 1, State = MirrorState.Cancelled,
            Sequence = 2, AtUtc = Now.AddSeconds(4), AverageTicks = 108000 });
        var remainder = blocked.Dispatch(Now.AddSeconds(4)).Single();
        Check(remainder.Order.Kind == MirrorKind.Limit && remainder.Order.Name == target.Name && remainder.Order.Quantity == 3,
            "A cancellation-race fill reduces the copied priced exit to the actual remaining strategy exposure");

        var expired = new Fixture(); var entryExpired = Order();
        expired.Engine.CommitFrame("VWAP", new[] { entryExpired }, Now); expired.Engine.ObserveLeader(Leader(entryExpired, 4));
        expired.Acknowledge(expired.Dispatch().Single(), "expired-entry", 4, MirrorState.Filled);
        expired.Engine.CommitFrame("VWAP", new[] { target }, Now.AddSeconds(2)); expired.Engine.ObserveLeader(Leader(target, 4, 3));
        Check(expired.Dispatch(Now.AddSeconds(20)).Length == 0 && expired.Route.Trades.Values.Single().FollowerNet == 4,
            "An expired unsubmitted priced exit remains a discrepancy, without an unrequested market correction");
        var replay = new MirrorEngine(expired.Journal, false); var recovered = replay.Routes.Single();
        replay.Connection(recovered.Destination, true); replay.Resume(recovered.Key); replay.Tick(Now.AddSeconds(4));
        Check(recovered.Trades.Values.Single().AwaitingJoin && replay.Ready(Now.AddSeconds(4), 10).Length == 0,
            "Recovered priced exits cannot masquerade as fresh continuously observed transactions");

        var bounded = new Fixture(); bounded.Route.Policy.Exits = true; bounded.Route.Policy.ExitDelayMs = 1000;
        bounded.Engine.CommitFrame("VWAP", new[] { initial }, Now); bounded.Engine.ObserveLeader(Leader(initial, 4));
        bounded.Acknowledge(bounded.Dispatch().Single(), "bounded-entry", 4, MirrorState.Filled);
        bounded.Engine.CommitFrame("VWAP", new[] { target }, Now.AddSeconds(2));
        var targetFill = Leader(target, 4, 3); targetFill.AverageTicks = 108176; bounded.Engine.ObserveLeader(targetFill);
        bounded.Engine.Quote("Paper", target.Contract, new MirrorQuote { BidTicks = 108176, AskTicks = 108177, AtUtc = Now.AddSeconds(3) });
        var priced = bounded.Dispatch(Now.AddSeconds(3)).Single();
        Check(!priced.Correction && priced.Order.Kind == MirrorKind.Limit,
            "Configured correction grace preserves the actual priced exit before a market correction is eligible");
        bounded.Acknowledge(priced, "bounded-target");
        bounded.Engine.Quote("Paper", target.Contract, new MirrorQuote { BidTicks = 108176, AskTicks = 108177, AtUtc = Now.AddSeconds(5) });
        var withdraw = bounded.Dispatch(Now.AddSeconds(5)).Single();
        Check(withdraw.Action == MirrorAction.Cancel && withdraw.Order.Kind == MirrorKind.Limit,
            "An eligible market correction first cancels the mapped priced exit to avoid a duplicate close");
        bounded.Engine.ObserveFollower(withdraw.Route, withdraw.OrderKey, new MirrorObservation {
            BrokerKey = "bounded-target", Terms = withdraw.Order.Copy(), State = MirrorState.Cancelled, Sequence = 2, AtUtc = Now.AddSeconds(5) });
        bounded.Engine.Quote("Paper", target.Contract, new MirrorQuote { BidTicks = 108176, AskTicks = 108177, AtUtc = Now.AddSeconds(6) });
        var correction = bounded.Dispatch(Now.AddSeconds(6)).Single();
        Check(correction.Correction && correction.Order.Kind == MirrorKind.Market && correction.Order.Quantity == 4,
            "A source-filled priced exit still permits an explicitly enabled, bounded market correction after cancellation acknowledgement");
    }

    private static void SettlingLocalExitPair()
    {
        foreach (bool correction in new[] { false, true })
        {
            var fixture = new Fixture();
            var entry = Order("Short", "VWAP", -1, 1);
            if (correction)
                fixture.Engine.Configure(fixture.Route.Key, new CorrectionPolicy { Exits = true, ExitDelayMs = 5000,
                    MaximumAgeMs = 30000, QuoteAgeMs = 1000, MaximumDeviationTicks = 4 });
            fixture.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
            fixture.Engine.ObserveLeader(Leader(entry, 1));
            fixture.Acknowledge(fixture.Dispatch().Single(), "local-short", 1, MirrorState.Filled);
            var stop = Order("Stop", "VWAP", 1, 1);
            stop.Exit = true; stop.Group = "exits"; stop.Kind = MirrorKind.Stop; stop.StopTicks = 108081;
            var target = stop.Copy();
            target.Name = "Target"; target.Kind = MirrorKind.Limit; target.StopTicks = 0; target.LimitTicks = 108070;
            fixture.Engine.CommitFrame(entry.Instance, new[] { stop, target }, Now.AddSeconds(2));
            foreach (var order in new[] { stop, target })
            {
                var accepted = Leader(order, 0, 2); accepted.GroupKey = "primary-oco";
                fixture.Engine.ObserveLeader(accepted);
            }
            var placed = fixture.Dispatch(Now.AddSeconds(2));
            Check(placed.Length == 2 && placed.All(command => command.PlacementGroup == "primary-oco"),
                "The follower pair is placed together after both leader acknowledgements");
            foreach (var command in placed)
            {
                fixture.Engine.Sent(command.Id, command.Order.Name);
                if (command.Order.Kind == MirrorKind.Limit)
                    fixture.Engine.ObserveFollower(command.Route, command.OrderKey, new MirrorObservation {
                        BrokerKey = command.Order.Name, Terms = command.Order.Copy(), GroupKey = "follower-oco",
                        State = MirrorState.Working, Sequence = 3, AtUtc = Now.AddSeconds(3) });
            }
            var executed = Leader(stop, 1, 4); executed.GroupKey = "primary-oco";
            fixture.Engine.ObserveLeader(executed);
            var cancelled = Leader(target, 0, 5); cancelled.GroupKey = "primary-oco"; cancelled.State = MirrorState.Cancelled;
            fixture.Engine.ObserveLeader(cancelled);
            Check(fixture.Dispatch(Now.AddSeconds(5)).Length == 0,
                "The losing follower leg stays intact while its mapped sibling is still awaiting a working acknowledgement");
            fixture.Engine.ObserveFollower(fixture.Route.Key, stop.Key, new MirrorObservation {
                BrokerKey = stop.Name, Terms = stop.Copy(), GroupKey = "follower-oco",
                State = MirrorState.Working, Sequence = 6, AtUtc = Now.AddSeconds(6) });
            var trade = fixture.Route.Trades[stop.TradeKey];
            Check(fixture.Dispatch(Now.AddSeconds(7)).Length == 0 && trade.Terminal && trade.FollowerNet == -1,
                "The broker's local OCO can settle the remaining follower position during the correction grace window");
            var next = Now.AddSeconds(10);
            fixture.Engine.Quote("Paper", stop.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = next });
            if (correction)
            {
                fixture.Engine.Tick(next);
                fixture.Journal.Flush();
                Check(fixture.Engine.Commands.Count(command => command.Action == MirrorAction.Cancel) == 2,
                    "An eligible quote can prepare both group cancellations");
                var moved = next.AddMilliseconds(1);
                fixture.Engine.Quote("Paper", stop.Contract, new MirrorQuote { BidTicks = 108091, AskTicks = 108092, AtUtc = moved });
                Check(fixture.Engine.Ready(moved, 100).Length == 0 && fixture.Dispatch(moved).Length == 0 &&
                    !fixture.Engine.Commands.Any(),
                    "A quote outside the correction policy invalidates pending cancellations of the follower exits");
                next = moved.AddMilliseconds(1);
                fixture.Engine.Quote("Paper", stop.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = next });
                var withdrawals = fixture.Dispatch(next);
                Check(withdrawals.Length == 2 && withdrawals.All(command => command.Action == MirrorAction.Cancel),
                    "The configured correction takes priority after its grace period and cancels conflicting orders before sending");
                foreach (var command in withdrawals)
                    fixture.Engine.ObserveFollower(command.Route, command.OrderKey, new MirrorObservation {
                        BrokerKey = command.Order.Name, Terms = command.Order.Copy(), GroupKey = "follower-oco",
                        State = MirrorState.Cancelled, Sequence = 12, AtUtc = next });
                var catchup = fixture.Dispatch(next).Single();
                Check(catchup.Correction && catchup.Order.Exit && catchup.Order.Quantity == 1 && catchup.Order.Kind == MirrorKind.Market,
                    "A bounded exit correction closes only the remaining contract after all local cancels are reconciled");
            }
            else
            {
                fixture.Engine.ObserveFollower(fixture.Route.Key, stop.Key, new MirrorObservation {
                    BrokerKey = stop.Name, Terms = stop.Copy(), GroupKey = "follower-oco", Filled = 1, AverageTicks = 108081,
                    State = MirrorState.Filled, Sequence = 11, AtUtc = next });
                fixture.Engine.ObserveFollower(fixture.Route.Key, target.Key, new MirrorObservation {
                    BrokerKey = target.Name, Terms = target.Copy(), GroupKey = "follower-oco",
                    State = MirrorState.Cancelled, Sequence = 12, AtUtc = next });
                Check(fixture.Dispatch(next).Length == 0 && trade.FollowerNet == 0 && !fixture.Route.Paused,
                    "The original follower stop fill and broker-native sibling cancellation settle exactly once");
            }
        }
    }

    private static void BothFollowerOcoExitsExecute()
    {
        foreach (string policy in new[] { "disabled", "outside price", "eligible" })
        foreach (bool targetFirst in new[] { false, true })
        {
            var fixture = new Fixture();
            fixture.Engine.Configure(fixture.Route.Key, new CorrectionPolicy { Exits = policy != "disabled",
                ExitDelayMs = 1000, MaximumAgeMs = 5000, QuoteAgeMs = 1000, MaximumDeviationTicks = 2 });
            var peer = fixture.Engine.Register("Peer", fixture.Route.Destination, new CorrectionPolicy());
            var entry = Order();
            var otherEntry = Order("Peer long", "Peer");
            foreach (var opened in new[] { entry, otherEntry })
            {
                fixture.Engine.CommitFrame(opened.Instance, new[] { opened }, Now);
                fixture.Engine.ObserveLeader(Leader(opened, 4));
                fixture.Acknowledge(fixture.Dispatch(Now.AddSeconds(1)).Single(), "fill-" + opened.Instance, 4, MirrorState.Filled);
            }

            var stop = Order("SL", side: -1);
            stop.Exit = true; stop.Kind = MirrorKind.Stop; stop.StopTicks = 108000; stop.Group = "exits";
            var target = Order("TP", side: -1);
            target.Exit = true; target.Kind = MirrorKind.Limit; target.LimitTicks = 108081; target.Group = "exits";
            fixture.Engine.CommitFrame(entry.Instance, new[] { stop, target }, Now.AddSeconds(2));
            foreach (var exit in new[] { stop, target })
            {
                var acknowledgement = Leader(exit, 0, 2); acknowledgement.GroupKey = "leader-oco";
                fixture.Engine.ObserveLeader(acknowledgement);
            }
            var pair = fixture.Dispatch(Now.AddSeconds(2));
            Check(pair.Length == 2 && pair.All(command => command.PlacementGroup == "leader-oco"),
                "Both exit legs are initially working as a mapped follower OCO");
            foreach (var member in pair)
            {
                fixture.Engine.Sent(member.Id, member.Order.Name);
                fixture.Engine.ObserveFollower(member.Route, member.OrderKey, new MirrorObservation {
                    BrokerKey = member.Order.Name, Terms = member.Order.Copy(), GroupKey = "follower-oco",
                    State = MirrorState.Working, Sequence = 3, AtUtc = Now.AddSeconds(3) });
            }
            var leaderFill = Leader(target, 4, 4); leaderFill.GroupKey = "leader-oco";
            var leaderCancel = Leader(stop, 0, 5); leaderCancel.GroupKey = "leader-oco"; leaderCancel.State = MirrorState.Cancelled;
            fixture.Engine.ObserveLeader(leaderFill);
            fixture.Engine.ObserveLeader(leaderCancel);

            var first = targetFirst ? target : stop;
            var second = targetFirst ? stop : target;
            fixture.Engine.ObserveFollower(fixture.Route.Key, first.Key, new MirrorObservation {
                BrokerKey = first.Name, Terms = first.Copy(), GroupKey = "follower-oco", Filled = 4, AverageTicks = 108081,
                State = MirrorState.Filled, Sequence = 6, AtUtc = Now.AddSeconds(6) });
            fixture.Engine.ObserveFollower(fixture.Route.Key, second.Key, new MirrorObservation {
                BrokerKey = second.Name, Terms = second.Copy(), GroupKey = "follower-oco",
                State = MirrorState.Cancelled, Sequence = 8, AtUtc = Now.AddSeconds(7) });
            var lateAt = Now.AddSeconds(8);
            var late = new MirrorObservation { BrokerKey = second.Name, Terms = second.Copy(), GroupKey = "follower-oco",
                Filled = 4, AverageTicks = 108081, State = MirrorState.Filled, Sequence = 7, AtUtc = lateAt };
            fixture.Engine.ObserveFollower(fixture.Route.Key, second.Key, late);
            fixture.Engine.ObserveFollower(fixture.Route.Key, second.Key, late);
            var trade = fixture.Route.Trades[entry.TradeKey];
            var peerTrade = peer.Trades[otherEntry.TradeKey];
            Check(trade.Terminal && trade.LeaderNet == 0 && trade.FollowerNet == -4 && peerTrade.FollowerNet == 4 &&
                fixture.Engine.AccountExposures(true).Single().Net == 0,
                "Both executions are allocated once to their original trade even when the unrelated trade offsets the account exposure");
            var replay = new MirrorEngine(fixture.Journal, false);
            Check(replay.Routes.Single(route => route.Instance == entry.Instance).Trades[entry.TradeKey].FollowerNet == -4 &&
                replay.Routes.Single(route => route.Instance == otherEntry.Instance).Trades[otherEntry.TradeKey].FollowerNet == 4,
                "The two strategy exposures reconcile separately after replay");

            var dispatchAt = lateAt.AddSeconds(1);
            fixture.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = lateAt });
            Check(!fixture.Dispatch(lateAt.AddMilliseconds(500)).Any(), "The unexpected follower reversal cannot bypass the exit correction delay");
            fixture.Engine.Quote("Paper", entry.Contract, new MirrorQuote {
                BidTicks = 108081, AskTicks = policy == "outside price" ? 108090 : 108082, AtUtc = dispatchAt });
            var orders = fixture.Dispatch(dispatchAt);
            if (policy == "eligible")
            {
                var correction = orders.Single();
                Check(correction.Route == fixture.Route.Key && correction.Correction && correction.Action == MirrorAction.Place &&
                    correction.Order.Exit && correction.Order.TradeKey == trade.Key && correction.Order.Kind == MirrorKind.Market &&
                    correction.Order.Side == 1 && correction.Order.Quantity == 4,
                    "Only the configured bounded exit correction covers the unintended short from the two follower exits");
                fixture.Acknowledge(correction, "oco-overfill-recovery", 4, MirrorState.Filled);
                Check(trade.FollowerNet == 0 && peerTrade.FollowerNet == 4 && fixture.Engine.AccountExposures(true).Single().Net == 4,
                    "Settling the affected trade leaves the other strategy's exact exposure intact");
            }
            else
            {
                string expected = policy == "disabled" ? "Exit market correction disabled for this trade" : "Adverse price deviation exceeds limit";
                Check(orders.Length == 0 && fixture.Engine.CorrectionStatus(fixture.Route, trade, dispatchAt) == expected,
                    "An unauthorized reversal stays visible without a market correction");
            }
        }
    }

    private static void BothLeaderOcoExitsExecute()
    {
        var fixture = new Fixture();
        fixture.Engine.Configure(fixture.Route.Key, new CorrectionPolicy { Entries = true, Exits = true,
            MaximumAgeMs = 5000, QuoteAgeMs = 1000, MaximumDeviationTicks = 2 });
        var entry = Order();
        fixture.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
        fixture.Engine.ObserveLeader(Leader(entry, 4));
        fixture.Acknowledge(fixture.Dispatch(Now.AddSeconds(1)).Single(), "entry", 4, MirrorState.Filled);

        var stop = Order("SL", side: -1);
        stop.Exit = true; stop.Kind = MirrorKind.Stop; stop.StopTicks = 108000; stop.Group = "exits";
        var target = Order("TP", side: -1);
        target.Exit = true; target.Kind = MirrorKind.Limit; target.LimitTicks = 108081; target.Group = "exits";
        fixture.Engine.CommitFrame(entry.Instance, new[] { stop, target }, Now.AddSeconds(2));
        foreach (var exit in new[] { stop, target })
        {
            var accepted = Leader(exit, 0, 2); accepted.GroupKey = "leader-oco";
            fixture.Engine.ObserveLeader(accepted);
        }
        foreach (var member in fixture.Dispatch(Now.AddSeconds(2)))
        {
            fixture.Engine.Sent(member.Id, member.Order.Name);
            fixture.Engine.ObserveFollower(member.Route, member.OrderKey, new MirrorObservation {
                BrokerKey = member.Order.Name, Terms = member.Order.Copy(), GroupKey = "follower-oco",
                State = MirrorState.Working, Sequence = 3, AtUtc = Now.AddSeconds(3) });
        }
        var closed = Leader(target, 4, 4); closed.GroupKey = "leader-oco";
        fixture.Engine.ObserveLeader(closed);
        var cancelled = Leader(stop, 0, 5); cancelled.GroupKey = "leader-oco"; cancelled.State = MirrorState.Cancelled;
        fixture.Engine.ObserveLeader(cancelled);
        fixture.Engine.ObserveFollower(fixture.Route.Key, target.Key, new MirrorObservation {
            BrokerKey = target.Name, Terms = target.Copy(), GroupKey = "follower-oco", Filled = 4, AverageTicks = 108081,
            State = MirrorState.Filled, Sequence = 6, AtUtc = Now.AddSeconds(6) });
        fixture.Engine.ObserveFollower(fixture.Route.Key, stop.Key, new MirrorObservation {
            BrokerKey = stop.Name, Terms = stop.Copy(), GroupKey = "follower-oco",
            State = MirrorState.Cancelled, Sequence = 7, AtUtc = Now.AddSeconds(7) });
        var late = Leader(stop, 4, 8); late.GroupKey = "leader-oco";
        fixture.Engine.ObserveLeader(late);
        fixture.Engine.ObserveLeader(late);
        var trade = fixture.Route.Trades[entry.TradeKey];
        Check(trade.Terminal && trade.LeaderNet == -4 && trade.FollowerNet == 0,
            "A second leader exit stays allocated to its terminal episode and is recorded once");
        fixture.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = late.AtUtc });
        Check(!fixture.Dispatch(late.AtUtc).Any(), "A second leader exit must not open exposure for a closed follower trade");
        Check(fixture.Engine.CorrectionStatus(fixture.Route, trade, late.AtUtc) == "Leader trade closed; reconcile exposure before entering",
            "The terminal leader's unexpected position remains visible for reconciliation");
    }

    private static void PartialExitOrderQuantity()
    {
        var fixture = new Fixture(); var entry = Order();
        fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now); fixture.Engine.ObserveLeader(Leader(entry, 4));
        fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        var target = Order("TP", "VWAP", -1); target.Exit = true; target.Kind = MirrorKind.Limit; target.LimitTicks = 108100;
        fixture.Engine.CommitFrame("VWAP", new[] { target }, Now.AddSeconds(2)); fixture.Engine.ObserveLeader(Leader(target));
        fixture.Acknowledge(fixture.Dispatch().Single(), "target");
        fixture.Engine.ObserveLeader(Leader(target, 1, 3));
        Check(fixture.Dispatch(Now.AddSeconds(3)).Length == 0 && fixture.Route.Tickets[target.Key].Accepted.Quantity == 4,
            "A leader's partial target execution does not subtract fills that the follower has not received from its original total order quantity");
        var stop = target.Copy(); stop.Name = "SL"; stop.Kind = MirrorKind.Stop; stop.StopTicks = 108000; stop.LimitTicks = 0; stop.Group = "bracket";
        target = target.Copy(); target.Group = "bracket"; target.Revision++;
        // A distinct fixture isolates cancellation attribution from the partial
        // target quantity example above.
        var terminal = new Fixture(); entry = Order();
        terminal.Engine.CommitFrame("VWAP", new[] { entry }, Now); terminal.Engine.ObserveLeader(Leader(entry, 4));
        terminal.Acknowledge(terminal.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        terminal.Engine.CommitFrame("VWAP", new[] { stop, target }, Now.AddSeconds(2));
        terminal.Engine.ObserveLeader(Leader(stop)); terminal.Engine.ObserveLeader(Leader(target));
        foreach (var command in terminal.Dispatch()) terminal.Acknowledge(command, command.Order.Name);
        var market = Order("Close", "VWAP", -1); market.Exit = true;
        terminal.Engine.CommitFrame("VWAP", new[] { stop, target, market }, Now.AddSeconds(3));
        foreach (var order in new[] { stop, target }) { var cancelled = Leader(order, 0, 4); cancelled.State = MirrorState.Cancelled; terminal.Engine.ObserveLeader(cancelled); }
        terminal.Engine.ObserveLeader(Leader(market, 4, 5));
        var cancellations = terminal.Dispatch(Now.AddSeconds(5));
        Check(!terminal.Route.Trades.Values.Single().External && cancellations.Length == 2 && cancellations.All(command => command.Action == MirrorAction.Cancel),
            "An authored market close proves its sibling cancellations and waits for both conflicting follower exits to settle");
        foreach (var command in cancellations) terminal.Acknowledge(command, command.Order.Name, 0, MirrorState.Cancelled);
        var copied = terminal.Dispatch(Now.AddSeconds(6)).Single();
        Check(copied.Order.Name == market.Name && copied.Order.Quantity == 4 && !copied.Correction,
            "The original market close follows confirmed bracket cancellation without creating a simultaneous over-close risk");
    }

    private static void FollowerOcoReductionProof()
    {
        var fixture = new Fixture(); var entry = Order();
        fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now); fixture.Engine.ObserveLeader(Leader(entry, 4));
        fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        var stop = Order("SL", "VWAP", -1); stop.Exit = true; stop.Kind = MirrorKind.Stop; stop.Group = "source-bracket"; stop.StopTicks = 108000;
        var target = Order("TP", "VWAP", -1); target.Exit = true; target.Kind = MirrorKind.Limit; target.Group = "source-bracket"; target.LimitTicks = 108100;
        fixture.Engine.CommitFrame("VWAP", new[] { stop, target }, Now.AddSeconds(2));
        fixture.Engine.ObserveLeader(Leader(stop)); fixture.Engine.ObserveLeader(Leader(target));
        foreach (var command in fixture.Dispatch())
        {
            fixture.Engine.Sent(command.Id, command.Order.Name);
            fixture.Engine.ObserveFollower(command.Route, command.OrderKey, new MirrorObservation { BrokerKey = command.Order.Name,
                Terms = command.Order.Copy(), State = MirrorState.Working, GroupKey = "follower-oco", Sequence = 10, AtUtc = Now.AddSeconds(3) });
        }
        var reduction = new MirrorObservation { BrokerKey = "SL", Terms = stop.Copy(), State = MirrorState.Working,
            GroupKey = "follower-oco", Sequence = 20, AtUtc = Now.AddSeconds(4) }; reduction.Terms.Quantity = 3;
        Check(!fixture.Engine.ProvesFollowerReduction(fixture.Route.Key, stop.Key, reduction) &&
            fixture.Engine.CouldBeFollowerReduction(fixture.Route.Key, stop.Key, reduction),
            "A reduced follower stop waits for actual sibling fills instead of treating OCO membership alone as proof");
        var partial = new MirrorObservation { BrokerKey = "TP", Terms = target.Copy(), Filled = 1, State = MirrorState.Working,
            GroupKey = "follower-oco", Sequence = 21, AtUtc = Now.AddSeconds(4) };
        fixture.Engine.ObserveFollower(fixture.Route.Key, target.Key, partial);
        Check(fixture.Engine.ProvesFollowerReduction(fixture.Route.Key, stop.Key, reduction),
            "Exact retained follower OCO membership and a one-contract sibling fill prove a four-to-three stop reduction");
        reduction.OcoReduction = true; fixture.Engine.ObserveFollower(fixture.Route.Key, stop.Key, reduction);
        Check(fixture.Route.Tickets[stop.Key].FollowerOcoWatermarks["SL"] == 1 && !fixture.Route.Paused,
            "A proven reduction advances its own physical-order execution watermark without isolating a healthy follower");
        partial.Filled = 2; partial.Sequence = 22; fixture.Engine.ObserveFollower(fixture.Route.Key, target.Key, partial);
        reduction.Terms.Quantity = 2; reduction.Sequence = 23;
        Check(fixture.Engine.ProvesFollowerReduction(fixture.Route.Key, stop.Key, reduction),
            "Repeated partial fills use the latest watermark instead of subtracting cumulative peer fills twice");
        fixture.Engine.ObserveFollower(fixture.Route.Key, stop.Key, reduction);
        reduction.Terms.Quantity = 1;
        Check(!fixture.Engine.ProvesFollowerReduction(fixture.Route.Key, stop.Key, reduction),
            "A further size change without a new sibling execution cannot borrow an old fill as authorization");
        reduction.GroupKey = "unrelated-group";
        Check(!fixture.Engine.CouldBeFollowerReduction(fixture.Route.Key, stop.Key, reduction),
            "Another OCO group's fills cannot justify changing this physical order");
        var restored = new MirrorEngine(fixture.Journal, false); var ticket = restored.Routes.Single().Tickets[stop.Key];
        Check(ticket.FollowerOcoWatermarks["SL"] == 2 && ticket.FollowerOcoIds["SL"] == "follower-oco" &&
            ticket.FollowerPhysicalTerms["SL"].Quantity == 2,
            "Recovery retains physical OCO membership, accepted terms and execution watermarks");
        reduction.GroupKey = "follower-oco";
        partial.Filled = 4; partial.State = MirrorState.Filled; partial.Sequence = 24;
        fixture.Engine.ObserveFollower(fixture.Route.Key, target.Key, partial);
        reduction.Sequence = 25;
        Check(fixture.Engine.ProvesFollowerReduction(fixture.Route.Key, stop.Key, reduction),
            "A coalesced full peer fill proves the intermediate one-contract stop reduction seen in the installed paper capture");
        fixture.Engine.ObserveFollower(fixture.Route.Key, stop.Key, reduction);
        Check(fixture.Route.Tickets[stop.Key].FollowerOcoWatermarks["SL"] == 3,
            "An intermediate reduction consumes only its own fill credit and retains credit for a later coalesced reduction");
        reduction.Terms.Quantity = 0; reduction.State = MirrorState.Cancelled; reduction.Sequence = 26;
        Check(fixture.Engine.ProvesFollowerReduction(fixture.Route.Key, stop.Key, reduction),
            "The remaining already-proven peer execution can explain the final zero-size cancellation");
        fixture.Engine.ObserveFollower(fixture.Route.Key, stop.Key, reduction);
        Check(fixture.Route.Tickets[stop.Key].FollowerOcoWatermarks["SL"] == 4 && !fixture.Route.Paused,
            "Coalesced reductions preserve the execution watermark without pausing the follower");
        var finalRecovery = new MirrorEngine(fixture.Journal, false).Routes.Single().Tickets[stop.Key];
        Check(finalRecovery.FollowerOcoWatermarks["SL"] == 4 && finalRecovery.FollowerPhysicalTerms["SL"].Quantity == 0,
            "Recovery preserves the consumed coalesced-fill credit and terminal cancellation terms");
    }

    private static void NativeIntentPersistence()
    {
        var fixture = new Fixture(); var entry = Order();
        var rule = new MirrorNativeDirective { Instance = "VWAP", Trade = "trade1", Kind = MirrorNativeKind.StopLoss,
            Mode = MirrorNativeMode.PerContract, Amount = 100, ChartPointValue = 20, Tick = .25, Revision = 1 };
        fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now, new[] { rule });
        rule.Amount = 999;
        Check(fixture.Route.NativeInstructions["StopLoss"].Amount == 100 && fixture.Route.Tickets.Count == 1,
            "Native authoring freezes its actual chart units without inventing an accepted priced order or independent protection obligation");
        fixture.Engine.ObserveLeader(Leader(entry, 4)); fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now.AddSeconds(2), new MirrorNativeDirective[0]);
        var withdrawn = fixture.Route.NativeInstructions["StopLoss"];
        Check(!withdrawn.Wanted && withdrawn.Generation == 1 && withdrawn.Revision == 2 && fixture.Dispatch().Length == 0,
            "A completed decision with no native instruction records withdrawal without creating a mandatory replacement stop");
        var again = withdrawn.Copy(); again.Wanted = true; again.Generation = 2; again.Revision = 3; again.Amount = 125;
        fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now.AddSeconds(3), new[] { again });
        fixture.Engine.Configure(fixture.Route.Key, new CorrectionPolicy { MaximumDeviationTicks = 7 });
        var replayed = new MirrorEngine(fixture.Journal, false);
        Check(replayed.Routes.Single().NativeInstructions["StopLoss"].Generation == 2 && replayed.Routes.Single().NativeInstructions["StopLoss"].Amount == 125,
            "Native re-creation has a distinct generation and survives ordinary state deltas and replay");
        var invalidEntry = entry.Copy(); invalidEntry.Contract = "other-contract";
        var invalidFrameRule = again.Copy(); invalidFrameRule.Amount = 200; invalidFrameRule.Revision = 4;
        bool invalid = false;
        try { fixture.Engine.CommitFrame("VWAP", new[] { invalidEntry }, Now, new[] { invalidFrameRule }); }
        catch (InvalidOperationException) { invalid = true; }
        Check(invalid && fixture.Route.NativeInstructions["StopLoss"].Amount == 125,
            "A rejected managed frame cannot partially commit its native instructions");
        var otherSlot = invalidEntry.Copy(); otherSlot.Name = "Second contract in this trade";
        invalid = false;
        try { fixture.Engine.CommitFrame("VWAP", new[] { entry, otherSlot }, Now, new[] { invalidFrameRule }); }
        catch (InvalidOperationException) { invalid = true; }
        Check(invalid && fixture.Route.NativeInstructions["StopLoss"].Amount == 125 && !fixture.Route.Tickets.ContainsKey(otherSlot.Key),
            "A new order slot cannot change the contract of a retained trade or publish part of its rejected decision");
        var fresh = new Fixture();
        invalid = false;
        try { fresh.Engine.CommitFrame("VWAP", new[] { entry, otherSlot }, Now, new[] { invalidFrameRule }); }
        catch (InvalidOperationException) { invalid = true; }
        Check(invalid && fresh.Route.Tickets.Count == 0 && fresh.Route.Trades.Count == 0 && fresh.Route.NativeInstructions.Count == 0,
            "A mixed-contract first decision leaves no partially admitted trade, ticket or instruction");
        fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now.AddSeconds(4), new MirrorNativeDirective[0]);
        replayed = new MirrorEngine(fixture.Journal, false);
        Check(!replayed.Routes.Single().NativeInstructions["StopLoss"].Wanted,
            "Native withdrawal is durable even when no managed order terms change");
        for (int trade = 1; trade <= 20; ++trade)
        {
            var next = again.Copy(); next.Trade = trade.ToString(CultureInfo.InvariantCulture); next.Generation = 1; next.Revision = 1;
            fixture.Engine.CommitFrame("VWAP", new MirrorOrder[0], Now, new[] { next });
        }
        Check(fixture.Route.NativeInstructions.Count == 1 && fixture.Route.NativeInstructions["StopLoss"].Trade == "20",
            "Native policy tombstones retain at most one record per kind instead of growing with historical trade count");
    }

    private static void AccountRoutingCycles()
    {
        var journal = new MemoryJournal(); var engine = new MirrorEngine(journal);
        var contract = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", new DateTime(2026, 12, 18), .25, 1, 2);
        var policy = new CorrectionPolicy();
        Action<string, string, string> bind = (instance, leader, follower) => {
            engine.ConfigureFollowers(instance, new[] { "Paper|" + follower }, policy,
                new MirrorSourceContext { Profile = "Paper", Account = leader, Contract = contract });
            engine.BindSource(instance, "Paper", leader, contract);
        };
        bind("One", "A", "B"); bind("Two", "B", "C"); bind("Three", "D", "C");
        var source = new MirrorSourceContext { Profile = "Paper", Account = "C", Contract = contract };
        int count = journal.Records.Count;
        foreach (string closing in new[] { "A", "B", "C" })
        {
            bool rejected = false;
            try { engine.ConfigureFollowers("Cycle", new[] { "Paper|Free", "Paper|" + closing }, policy, source); }
            catch (InvalidOperationException error) { rejected = error.Message.Contains("routing cycle"); }
            Check(rejected && journal.Records.Count == count && !engine.RoutesFor("Cycle").Any(),
                "Self, reciprocal and longer cycles reject the entire selection before recording any member");
        }
        engine.ConfigureFollowers("Two", new string[0], policy);
        bind("Cycle", "C", "A");
        var restarted = new MirrorEngine(journal);
        bool blocked = false;
        try { restarted.ConfigureFollowers("Two", new[] { "Paper|C" }, policy); }
        catch (InvalidOperationException error) { blocked = error.Message.Contains("routing cycle"); }
        Check(blocked && restarted.RoutesFor("Two").Single().Disabled, "Reactivating a historical edge rechecks the recovered graph");
        var next = MirrorContractIdentity.Future("MNQH7", "MNQ", "CME", "USD", new DateTime(2027, 3, 19), .25, 1, 2);
        restarted.ConfigureFollowers("Other expiry", new[] { "Paper|C" }, policy,
            new MirrorSourceContext { Profile = "Paper", Account = "B", Contract = next });
        restarted.BindSource("Other expiry", "Paper", "B", next);
        Check(restarted.RoutesFor("Other expiry").Single().SourceContext.Contract.Symbol == "MNQH7",
            "Independent dated contracts, deselected memberships and shared followers do not create a routing cycle");
    }

    private static void RetainedSourceContext()
    {
        var journal = new MemoryJournal(); var engine = new MirrorEngine(journal, false);
        var a = engine.Register("Source", "Paper|A", new CorrectionPolicy());
        var b = engine.Register("Source", "Paper|B", new CorrectionPolicy());
        var contract = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", new DateTime(2026, 12, 18), 25, .01, 2);
        engine.BindSource("Source", "Paper", "Lead", contract);
        contract.Tick = 9;
        Check(a.SourceContext.Contract.Tick == .25 && b.SourceContext.Contract.Tick == .25 &&
            !ReferenceEquals(a.SourceContext.Contract, b.SourceContext.Contract), "Source contract admission snapshots caller metadata independently for every retained follower");
        var entry = Order("entry", "Source", 1, 1); entry.Contract = a.SourceContext.Contract.Key;
        engine.CommitFrame("Source", new[] { entry }, Now);
        var ack = Leader(entry); ack.BrokerKey = "Paper|Lead|1"; engine.ObserveLeader(ack);
        bool rejected = false;
        try { engine.BindSource("Source", "Paper", "Other", a.SourceContext.Contract); }
        catch (InvalidOperationException) { rejected = true; }
        Check(rejected && a.SourceContext.Account == "Lead" && b.SourceContext.Account == "Lead", "Retained source history cannot be rebound to another primary even after a strategy callback stops");
        var next = MirrorContractIdentity.Future("MNQH7", "MNQ", "CME", "USD", new DateTime(2027, 3, 19), 25, .01, 2);
        rejected = false; try { engine.BindSource("Source", "Paper", "Lead", next); } catch (InvalidOperationException) { rejected = true; }
        Check(rejected && a.SourceContext.Contract.Symbol == "MNQZ6", "A different contract cannot reinterpret retained physical orders under the same source identity");
        engine.RouteConnection(a.Key, false);
        Check(a.Disconnected && !b.Disconnected, "A source-specific connection failure does not disconnect another route merely sharing its coordinator");
        var recovered = new MirrorEngine(journal, false);
        Check(recovered.Routes.All(route => route.SourceContext.Account == "Lead" && route.SourceContext.Contract.Tick == .25) &&
            recovered.Routes.Sum(route => route.Tickets.Count) == 2, "Journal replay retains pure contract and source account evidence with the mapped order history");
        var empty = engine.Register("Empty", "Paper|A", new CorrectionPolicy());
        engine.BindSource("Empty", "Paper", "Old", a.SourceContext.Contract); engine.BindSource("Empty", "Paper", "New", a.SourceContext.Contract);
        Check(empty.SourceContext.Account == "New", "An empty source configuration can correct its primary before it has authored or mapped an order");
    }

    private static void RetainedFollowerSelection()
    {
        var fixture = new Fixture(); var second = fixture.Engine.Register("VWAP", "Paper|SIM003", new CorrectionPolicy());
        var entry = Order(quantity: 2); fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        fixture.Engine.ObserveLeader(Leader(entry, 1));
        foreach (var command in fixture.Dispatch()) fixture.Acknowledge(command, command.Route + "-entry", 1, MirrorState.Working);
        var exit = Order("exit", side: -1, quantity: 1); exit.Exit = true;
        fixture.Engine.CommitFrame("VWAP", new[] { exit }, Now.AddSeconds(1));
        var cancelled = Leader(entry, 1, 2); cancelled.State = MirrorState.Cancelled; fixture.Engine.ObserveLeader(cancelled);
        fixture.Engine.ObserveLeader(Leader(exit, 1));
        for (int pass = 0; pass < 3; ++pass)
            foreach (var command in fixture.Dispatch(Now.AddSeconds(2)))
                fixture.Acknowledge(command, command.Action == MirrorAction.Cancel ? command.BrokerKey : command.Route + "-exit", 1,
                    command.Action == MirrorAction.Cancel ? MirrorState.Cancelled : MirrorState.Filled, 3 + pass);
        Check(fixture.Engine.Routes.All(route => route.Trades.Values.Single().FollowerNet == 0),
            "Follower selection fixture closes the partial entry and confirms its remaining quantity cancelled");
        string retained = second.Tickets[entry.Key].FollowerKey;
        fixture.Engine.ConfigureFollowers("VWAP", new[] { fixture.Route.Destination }, new CorrectionPolicy());
        var fresh = Order("fresh", quantity: 1); fresh.Trade = "trade2";
        fixture.Engine.CommitFrame("VWAP", new[] { fresh }, Now.AddSeconds(2)); fixture.Engine.ObserveLeader(Leader(fresh, 1));
        var commands = fixture.Dispatch(Now.AddSeconds(3));
        Check(commands.Length == 1 && commands[0].Route == fixture.Route.Key && second.Disabled && !second.Tickets.ContainsKey(fresh.Key),
            "A deselected retained follower receives no future strategy orders or ledger targets");
        MirrorRoute mappedRoute; MirrorTicket mappedTicket;
        Check(fixture.Engine.MappedFollower(retained, out mappedRoute, out mappedTicket) && ReferenceEquals(mappedRoute, second),
            "Deselecting a settled follower preserves physical ownership and audit history");
        fixture.Engine.ObserveFollower(second.Key, entry.Key, new MirrorObservation { BrokerKey = retained, Terms = entry.Copy(),
            State = MirrorState.Filled, Filled = 2, AverageTicks = 108081, Sequence = 10, AtUtc = Now.AddSeconds(3) });
        Check(second.Trades.Values.Single().FollowerNet == 1 && mappedTicket.FollowerSequence == 10 && second.Paused && !fixture.Route.Paused,
            "A legal late execution of a deselected cancelled remainder still updates its retained ledger and isolates only that destination");
        bool rejected = false;
        try { fixture.Engine.ConfigureFollowers("VWAP", new[] { "Paper|NEW" }, new CorrectionPolicy()); }
        catch (InvalidOperationException) { rejected = true; }
        Check(rejected && !fixture.Route.Disabled && second.Disabled && !fixture.Engine.Routes.Any(route => route.Destination == "Paper|NEW"),
            "Changing follower membership with active source exposure rejects before any selection or new route is partially saved");
        fixture.Journal.Flush(); var replay = new MirrorEngine(fixture.Journal, false);
        var inactive = replay.Routes.Single(route => route.Key == second.Key);
        Check(inactive.Disabled && inactive.Tickets.Count == 2 && replay.MappedFollower(retained, out mappedRoute, out mappedTicket),
            "Deselection and retained physical ownership survive journal recovery");
    }

    private static void SeparateMarketReversalLegs()
    {
        foreach (int side in new[] { 1, -1 })
        foreach (bool openingFirst in new[] { true, false })
        {
            var f = new Fixture();
            var entry = Order("Entry", side: side, quantity: 2); entry.Trade = "1";
            f.Engine.CommitFrame("VWAP", new[] { entry }, Now);
            f.Engine.ObserveLeader(Leader(entry, 2));
            f.Acknowledge(f.Dispatch().Single(), "entry", 2, MirrorState.Filled);
            var close = Order("RevExit", side: -side, quantity: 2); close.Exit = true; close.Trade = "1";
            var open = Order("RevEntry", side: -side, quantity: 1); open.Trade = "2";
            Check(f.Engine.ReversalEpisode("VWAP", side * 2, close.Name, open.Name) == 1, "Attributed reversal source");
            close.BaseName = close.Name; open.BaseName = open.Name;
            close.ReversalPeer = open.Key; open.ReversalPeer = close.Key;
            bool unpairedRejected = false;
            try { f.Engine.CommitFrame("VWAP", new[] { open }, Now.AddSeconds(2)); }
            catch (ArgumentException) { unpairedRejected = true; }
            Check(unpairedRejected && !f.Route.Tickets.ContainsKey(open.Key), "One reversal leg cannot authorize a paired order");
            f.Engine.CommitFrame("VWAP", new[] { close, open }, Now.AddSeconds(2));
            var reversalRecord = new MirrorRecord { Sequence = 1, Route = f.Route };
            var packed = MirrorBinary.Write(new[] { 1L }, new[] { reversalRecord });
            var retained = MirrorBinary.Read(packed).Records.Single().Route.Tickets;
            Check(retained[close.Key].Desired.ReversalPeer == open.Key && retained[open.Key].Desired.ReversalPeer == close.Key,
                "Binary journal retains the exact reciprocal order identities of the reversal");
            Check(f.Engine.ReversalEpisode("VWAP", side * 2, close.Name, open.Name) == 1,
                "A renewed pending reversal keeps the original two leg identities");
            bool rejected = false;
            try { f.Engine.ReversalEpisode("VWAP", side * 2, "UnrelatedExit", open.Name); }
            catch (InvalidOperationException) { rejected = true; }
            Check(rejected, "A new pair cannot appropriate the pending entry of a different pair");
            foreach (var leg in openingFirst ? new[] { open, close } : new[] { close, open })
                f.Engine.ObserveLeader(Leader(leg, leg.Quantity, 3));
            var commands = f.Dispatch(Now.AddSeconds(3));
            Check(commands.Length == 2 && commands.All(c => c.Action == MirrorAction.Place && c.Order.Side == -side) &&
                commands.Single(c => c.Order.Exit).Order.Trade == "1" && commands.Single(c => !c.Order.Exit).Order.Trade == "2",
                "The accepted closing and opening orders each reach the follower once regardless of leader event order");
            foreach (var c in commands.Reverse())
                f.Acknowledge(c, "follower-" + c.Order.Name, c.Order.Quantity, MirrorState.Filled, 4);
            f.Engine.ObserveLeader(Leader(close, 2, 5)); f.Engine.ObserveLeader(Leader(open, 1, 5));
            Check(f.Dispatch(Now.AddSeconds(5)).Length == 0 &&
                f.Route.Trades[close.TradeKey].Terminal && f.Route.Trades[close.TradeKey].LeaderNet == 0 &&
                f.Route.Trades[close.TradeKey].FollowerNet == 0 && !f.Route.Trades[open.TradeKey].Terminal &&
                f.Route.Trades[open.TradeKey].LeaderNet == -side && f.Route.Trades[open.TradeKey].FollowerNet == -side,
                "The original episode settles flat while the reversal entry remains open at the requested size");
            var replay = new MirrorEngine(f.Journal, false);
            var replayed = replay.Routes.Single().Tickets;
            Check(replay.CurrentEpisode("VWAP") == 2 && replayed[close.Key].Desired.ReversalPeer == open.Key &&
                replayed[open.Key].Desired.ReversalPeer == close.Key, "Reversal ownership survives recovery");
        }
    }

    private static void CombinedMarketReversalTerms()
    {
        var close = Order("Q.CloseLong", side: -1, quantity: 2);
        close.Trade = "1"; close.Exit = true;
        var open = Order("Q.Short", side: -1, quantity: 1);
        open.Trade = "2";
        close.ReversalPeer = open.Key; open.ReversalPeer = close.Key;
        close.Tif = open.Tif = "PLATFORM";
        close.SourceTifPending = open.SourceTifPending = true;
        var actual = open.Copy(); actual.Quantity = 3; actual.Tif = "GTC"; actual.SourceTifPending = false;
        var physical = new MirrorObservation { BrokerKey = "Paper|Leader|342", PhysicalFingerprint = "342-generation",
            Terms = actual, AverageTicks = 27245.916666666668 / 0.25 };
        MirrorOrder closeTerms, openTerms;
        int closing;
        for (int filled = 0; filled <= 3; ++filled)
        {
            physical.Filled = filled; physical.State = filled == 3 ? MirrorState.Filled : MirrorState.Working;
            Check(MirrorEngine.TryMatchCombinedReversal(close, open, physical, out closeTerms, out openTerms, out closing) &&
                closing == Math.Min(2, filled) && filled - closing == Math.Max(0, filled - 2) &&
                closeTerms.Key == close.Key && closeTerms.Exit && closeTerms.Quantity == 2 &&
                openTerms.Key == open.Key && !openTerms.Exit && openTerms.Quantity == 1 &&
                closeTerms.Tif == "GTC" && openTerms.Tif == "GTC" && !openTerms.SourceTifPending,
                "Combined reversal assigns cumulative fills to the old episode before the opposite entry");
        }
        close.Withdrawn = open.Withdrawn = true;
        Check(MirrorEngine.TryMatchCombinedReversal(close, open, physical, out closeTerms, out openTerms, out closing) &&
            close.Withdrawn && open.Withdrawn && !closeTerms.Withdrawn && !openTerms.Withdrawn,
            "A later empty frame preserves prior authored terms when the accepted combined fill arrives afterward");
        physical.External = true;
        Check(!MirrorEngine.TryMatchCombinedReversal(close, open, physical, out closeTerms, out openTerms, out closing),
            "Manual changes cannot be accepted as a combined reversal");
        physical.External = false; actual.Quantity = 4;
        Check(!MirrorEngine.TryMatchCombinedReversal(close, open, physical, out closeTerms, out openTerms, out closing),
            "The combination must have exactly the two authored quantities");
        actual.Quantity = 3; close.ReversalPeer = null;
        Check(!MirrorEngine.TryMatchCombinedReversal(close, open, physical, out closeTerms, out openTerms, out closing),
            "An unrelated market order cannot authorize the missing reversal leg");
    }

    private static MirrorObservation BeginCombinedReversal(Fixture f, int side, out MirrorOrder close, out MirrorOrder open,
        MirrorNativeDirective[] native = null)
    {
        var entry = Order("Original", side: side, quantity: 2); entry.Trade = "1";
        if (f.Route.SourceContext != null) entry.Contract = f.Route.SourceContext.Contract.Key;
        f.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        var sourceFill = Leader(entry, 2); sourceFill.PhysicalFingerprint = "original-leader";
        f.Engine.ObserveLeader(sourceFill);
        var opening = f.Dispatch().Single();
        f.Engine.Sent(opening.Id, "paper-original");
        f.Engine.ObserveFollower(opening.Route, opening.OrderKey, new MirrorObservation { BrokerKey = "paper-original",
            PhysicalFingerprint = "original-follower", Terms = opening.Order.Copy(), Filled = 2, State = MirrorState.Filled,
            Sequence = 1, AtUtc = Now.AddSeconds(1), AverageTicks = 108081 });
        close = entry.Copy(); close.Name = "Q.Close"; close.Side = -side; close.Exit = true;
        open = entry.Copy(); open.Name = "Q.Opposite"; open.Side = -side; open.Quantity = 1; open.Trade = "2";
        close.ReversalPeer = open.Key; open.ReversalPeer = close.Key;
        close.Tif = open.Tif = "PLATFORM"; close.SourceTifPending = open.SourceTifPending = true;
        f.Engine.CommitFrame("VWAP", new[] { close, open }, Now.AddSeconds(1), native);
        f.Engine.CommitFrame("VWAP", new MirrorOrder[0], Now.AddSeconds(2));
        Check(f.Dispatch(Now.AddSeconds(2)).Length == 0 && f.Route.Tickets[close.Key].Closed && f.Route.Tickets[open.Key].Closed,
            "The next chart frame withdraws both market legs before the broker delivers acceptance");
        var actual = open.Copy(); actual.Quantity = 3; actual.Tif = "GTC"; actual.SourceTifPending = false;
        return new MirrorObservation { BrokerKey = "Paper|Leader|342", PhysicalFingerprint = "full-date-physical-342",
            AtUtc = Now.AddSeconds(3), Terms = actual, Filled = 3, State = MirrorState.Filled, AverageTicks = 108983.66666666667 };
    }

    private static void CombinedReversalEntryBasis()
    {
        var f = new Fixture();
        var contract = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", Now.AddDays(18), 25, .01, 2);
        f.Engine.BindSource("VWAP", "Paper", "Leader", contract);
        var target = new MirrorNativeDirective { Instance = "VWAP", Trade = "1", Kind = MirrorNativeKind.ProfitTarget,
            Amount = 2, ChartPointValue = 2, Tick = .25, Mode = MirrorNativeMode.PerContract, Generation = 2, Revision = 3 };
        MirrorOrder close, open, accepted;
        var physical = BeginCombinedReversal(f, 1, out close, out open, new[] { target });
        Check(MirrorEngine.NativeInstruction(f.Route, target.Kind).Trade == "1" &&
            MirrorEngine.NativeInstruction(f.Route, target.Kind, "2") == null &&
            f.Engine.CombinedEntryRequest("VWAP", open.Key, physical.AtUtc) == null,
            "A reversal decision alone neither rolls over a native instruction nor authorizes an entry-price observation");
        Check(f.Engine.ObserveCombinedReversal(physical, out accepted), "Authenticated combined physical fill");
        var activeTarget = MirrorEngine.NativeInstruction(f.Route, target.Kind);
        Check(activeTarget.Trade == "2" && activeTarget.Generation == 1 && activeTarget.Amount == target.Amount &&
            MirrorEngine.NativeInstruction(f.Route, MirrorNativeKind.StopLoss) == null,
            "The filled pair scopes only the explicitly authored target to the new episode");
        var request = f.Engine.CombinedEntryRequest("VWAP", open.Key, physical.AtUtc.AddMilliseconds(10));
        Check(request != null && request.SignedPosition == -1 && request.BrokerKey == physical.BrokerKey &&
            request.Fingerprint == physical.PhysicalFingerprint, "The request carries the unique physical opening and exact signed position");
        var substitute = new MirrorCombinedEntryRequest { OrderKey = request.OrderKey, BrokerKey = request.BrokerKey,
            Fingerprint = "reused order ID", SignedPosition = request.SignedPosition, FilledUtc = request.FilledUtc, DeadlineUtc = request.DeadlineUtc };
        int prior = f.Journal.Records.Count;
        Check(!f.Engine.ObserveCombinedEntryBasis("VWAP", request, 1, 108982, physical.AtUtc) &&
            !f.Engine.ObserveCombinedEntryBasis("VWAP", request, -1, 108982, physical.AtUtc.AddTicks(-1)) &&
            !f.Engine.ObserveCombinedEntryBasis("VWAP", request, -1, 108982, request.DeadlineUtc.AddTicks(1)) &&
            !f.Engine.ObserveCombinedEntryBasis("VWAP", substitute, -1, 108982, physical.AtUtc) &&
            !f.Engine.ObserveCombinedEntryBasis("VWAP", request, -1, double.NaN, physical.AtUtc) &&
            f.Journal.Records.Count == prior, "Wrong quantities, stale observations and substituted fingerprints cannot change either leg");
        var observedAt = physical.AtUtc.AddMilliseconds(250);
        Check(f.Engine.ObserveCombinedEntryBasis("VWAP", request, -1, 108982, observedAt) &&
            f.Journal.Records.Count == prior + 1, "Both priced allocations are recorded atomically on the route");
        var opening = f.Route.Tickets[open.Key]; var closing = f.Route.Tickets[close.Key];
        Check(opening.LeaderFillValue == 108982 && Math.Abs(closing.LeaderFillValue - 217969) < .000001 &&
            opening.UnpricedLeaderFilled == 0 && closing.UnpricedLeaderFilled == 0 &&
            f.Route.Trades[open.TradeKey].ReferenceTicks == 108982 &&
            Math.Abs(f.Route.Trades[close.TradeKey].ReferenceTicks.Value - 108984.5) < .000001,
            "The post-reversal position supplies the new entry price and the two legs reconcile to the physical total");
        Check(f.Engine.CombinedEntryRequest("VWAP", open.Key, observedAt) == null &&
            !f.Engine.ObserveCombinedEntryBasis("VWAP", request, -1, 108982, observedAt), "A proved basis is immutable on replay");
        var raw = Order("native", side: 1, quantity: 1); raw.Trade = "2"; raw.Exit = true; raw.Contract = contract.Key;
        raw.Kind = MirrorKind.Limit; raw.LimitTicks = 108978;
        var matched = MirrorNativeMatcher.Match(activeTarget, "VWAP", "Profit Target", raw, -1, opening.LeaderFillValue, null);
        f.Engine.CommitNativeAcceptance(matched, observedAt);
        Check(f.Route.Tickets[matched.Key].Desired.LimitTicks == 108978 && matched.Trade == "2",
            "The native target matches the new entry basis and is retained on the opening episode");
        var batch = MirrorBinary.Read(MirrorBinary.Write(new[] { 1L }, new[] { new MirrorRecord { Sequence = 1, Route = f.Route } }));
        var roundTrip = batch.Records.Single().Route;
        Check(roundTrip.Tickets[close.Key].StrategyBrokerBasisUtc == observedAt &&
            roundTrip.Tickets[open.Key].StrategyBrokerBasisUtc == observedAt &&
            roundTrip.Tickets[open.Key].LeaderValues[physical.BrokerKey] == 108982 &&
            MirrorEngine.NativeInstruction(roundTrip, target.Kind).Trade == "2",
            "Binary recovery preserves the proven price, observation time, and authored native scope");
        var flatten = f.Dispatch(observedAt).Single();
        Check(flatten.Order.Key == close.Key, "The follower only closes first");
        f.Engine.Sent(flatten.Id, "paper-follower-close");
        f.Engine.ObserveFollower(flatten.Route, flatten.OrderKey, new MirrorObservation { BrokerKey = "paper-follower-close",
            PhysicalFingerprint = "follower-close-proof", Terms = flatten.Order.Copy(), Filled = 2, State = MirrorState.Filled,
            Sequence = 2, AtUtc = observedAt, AverageTicks = 108984 });
        string directory = Path.Combine(Path.GetTempPath(), "aq-reversal-native-" + Guid.NewGuid().ToString("N"));
        try
        {
            var history = new MirrorHistoryStore(directory, null);
            Check(f.Engine.ArchiveSettled(history) == 0 && !f.Engine.RetirementPending,
                "A flat prior episode remains available while it authenticates the linked native exit");
            f.Engine.CommitFrame("VWAP", new MirrorOrder[0], Now.AddSeconds(4), new MirrorNativeDirective[0]);
            Check(MirrorEngine.NativeInstruction(f.Route, target.Kind) == null && f.Route.Tickets[matched.Key].Desired.Withdrawn,
                "A later authored withdrawal removes the carried target");
            f.Engine.ArchiveSettled(history);
            Check(f.Engine.RetirementPending, "The old settled episode can retire after the native instruction is withdrawn");
            for (int step = 0; step < 32 && history.ProcessOne(); ++step) { }
            Check(f.Engine.ArchiveSettled(history) == 1 && !f.Route.Trades.ContainsKey(close.TradeKey),
                "The old episode is archived without accumulating inactive native scope");
        }
        finally { if (Directory.Exists(directory)) Directory.Delete(directory, true); }
    }

    private static void CombinedMarketReversalLifecycle()
    {
        foreach (int side in new[] { -1, 1 })
        {
            var f = new Fixture();
            MirrorOrder close, open, accepted;
            var physical = BeginCombinedReversal(f, side, out close, out open);
            int before = f.Journal.Records.Count;
            Check(f.Engine.ObserveCombinedReversal(physical, out accepted) && accepted.Key == open.Key &&
                f.Journal.Records.Count == before + 1, "One physical fill persists both reversal episodes in one route record");
            var oldTrade = f.Route.Trades[close.TradeKey];
            var newTrade = f.Route.Trades[open.TradeKey];
            var oldTicket = f.Route.Tickets[close.Key];
            var newTicket = f.Route.Tickets[open.Key];
            Check(oldTrade.Terminal && oldTrade.LeaderNet == 0 && newTrade.LeaderNet == -side &&
                oldTicket.LeaderKey == newTicket.LeaderKey && oldTicket.LeaderFills[physical.BrokerKey] == 2 &&
                newTicket.LeaderFills[physical.BrokerKey] == 1, "The old position closes before the new leader episode receives its fill");
            Check(!oldTrade.ReferenceTicks.HasValue && !newTrade.ReferenceTicks.HasValue &&
                oldTicket.UnpricedLeaderFilled == 2 && newTicket.UnpricedLeaderFilled == 1 &&
                newTicket.CombinedReversalValue == physical.AverageTicks * 3,
                "An aggregate-only execution records the physical value without inventing per-leg prices");
            var batch = MirrorBinary.Read(MirrorBinary.Write(new[] { 1L }, new[] { new MirrorRecord { Sequence = 1, Route = f.Route } }));
            var roundTrip = batch.Records.Single().Route.Tickets;
            Check(roundTrip[open.Key].CombinedReversalFilled == 3 && roundTrip[close.Key].UnpricedLeaderFilled == 2 &&
                roundTrip[open.Key].LeaderAccepted.CombinedReversalQuantity == 3,
                "Binary journal retains both allocations and the canonical physical cumulative state");
            var replay = new MirrorEngine(f.Journal, false);
            Check(replay.MappedSource("VWAP", physical.BrokerKey, physical.PhysicalFingerprint).Key == open.Key &&
                replay.Routes.Single().Trades[open.TradeKey].AwaitingJoin,
                "Recovery keeps the opening wire owner and requires a missed-entry choice while disconnected");
            before = f.Journal.Records.Count;
            Check(f.Engine.ObserveCombinedReversal(physical, out accepted) && f.Journal.Records.Count == before,
                "A duplicate fill cannot create a second ledger update or change the window");
            var flatten = f.Dispatch(physical.AtUtc).Single();
            Check(flatten.Order.Key == close.Key && flatten.Order.Quantity == 2 && flatten.Order.Tif == "GTC",
                "Only the proved closing follower order is dispatched initially");
            Check(f.Dispatch(physical.AtUtc.AddMilliseconds(250)).Length == 0, "An in-flight close blocks the opposite follower entry");
            f.Acknowledge(flatten, "paper-close", 1, MirrorState.Working, 5);
            Check(f.Dispatch(physical.AtUtc.AddMilliseconds(500)).Length == 0, "A partial follower close still blocks the entry");
            f.Engine.ObserveFollower(f.Route.Key, close.Key, new MirrorObservation { BrokerKey = "paper-close", Terms = flatten.Order.Copy(),
                AtUtc = physical.AtUtc, State = MirrorState.Filled, Filled = 2, AverageTicks = 108980, Sequence = 6 });
            var next = f.Dispatch(physical.AtUtc.AddMilliseconds(700)).Single();
            Check(next.Order.Key == open.Key && next.Order.Quantity == 1 && next.Order.Side == -side,
                "Only after the old follower episode is flat may the exact opposite entry be sent");
            f.Acknowledge(next, "paper-reversal-opening", 1, MirrorState.Filled, 7);
            Check(oldTrade.FollowerNet == 0 && newTrade.FollowerNet == -side && f.Dispatch(physical.AtUtc.AddSeconds(1)).Length == 0,
                "Both strategy ledgers converge without a second dispatch");
            physical.PhysicalFingerprint = "reused-local-id";
            Check(f.Engine.ObserveCombinedReversal(physical, out accepted) && oldTrade.External && newTrade.External &&
                oldTrade.LeaderNet == 0 && newTrade.LeaderNet == -side && f.Dispatch(physical.AtUtc.AddSeconds(2)).Length == 0,
                "A substituted physical order isolates both legs without fabricating new exposure");
        }
    }

    private static void PartiallyFilledCombinedReversal()
    {
        var f = new Fixture();
        MirrorOrder close, open, accepted;
        var physical = BeginCombinedReversal(f, 1, out close, out open);
        physical.Filled = 1; physical.State = MirrorState.Working; physical.AverageTicks = 108985;
        Check(f.Engine.ObserveCombinedReversal(physical, out accepted) && f.Route.Trades[close.TradeKey].LeaderNet == 1 &&
            f.Route.Trades[open.TradeKey].LeaderNet == 0 && f.Dispatch(physical.AtUtc).Length == 0,
            "A working combined market cannot overclose a follower before the accepted closing quantity settles");
        var restart = new MirrorEngine(f.Journal, false);
        physical.State = MirrorState.Cancelled; physical.AtUtc = Now.AddSeconds(4);
        Check(restart.ObserveCombinedReversal(physical, out accepted) && restart.Routes.Single().Trades[close.TradeKey].LeaderNet == 1 &&
            restart.Routes.Single().Trades[open.TradeKey].LeaderNet == 0,
            "Recovery preserves the partial execution on the old episode when the combined remainder cancels");
        Check(f.Engine.ObserveCombinedReversal(physical, out accepted), "The withdrawn combined remainder settles");
        var copy = f.Dispatch(physical.AtUtc).Single();
        Check(copy.Order.Key == close.Key && copy.Order.Quantity == 1 && copy.Order.Exit,
            "An attributed terminal partial fill authorizes only its executed reduction");
        f.Acknowledge(copy, "paper-partial-close", 1, MirrorState.Filled);
        Check(f.Route.Trades[close.TradeKey].FollowerNet == 1 && !f.Route.Trades[close.TradeKey].Terminal &&
            !f.Route.Trades[open.TradeKey].External && f.Dispatch(physical.AtUtc.AddSeconds(1)).Length == 0,
            "An unfilled new episode cannot emit a follower entry or duplicate the proved reduction");
    }

    private static void ExpiredCombinedReversalOpening()
    {
        var f = new Fixture();
        MirrorOrder close, open, accepted;
        var physical = BeginCombinedReversal(f, 1, out close, out open);
        Check(f.Engine.ObserveCombinedReversal(physical, out accepted), "The combined leader reversal is accepted");
        var flatten = f.Dispatch(physical.AtUtc).Single();
        f.Acknowledge(flatten, "slow-close", 0, MirrorState.Working, 5);
        DateTime late = physical.AtUtc.AddMilliseconds(f.Route.Policy.CommandTimeoutMs + 1);
        f.Engine.ObserveFollower(f.Route.Key, close.Key, new MirrorObservation { BrokerKey = "slow-close", Terms = flatten.Order.Copy(),
            AtUtc = late, State = MirrorState.Filled, Filled = 2, AverageTicks = 108980, Sequence = 6 });
        Check(f.Dispatch(late).Length == 0 && f.Route.Trades[close.TradeKey].FollowerNet == 0 &&
            f.Route.Trades[open.TradeKey].AwaitingJoin && f.Route.Trades[open.TradeKey].FollowerNet == 0,
            "A late old-position settlement cannot silently enter the missed reversal");
    }

    private static void DeselectedFollowerEpisodes()
    {
        var f = new Fixture();
        var removed = f.Engine.Register("VWAP", "Paper|SIM003", new CorrectionPolicy());
        f.Engine.ConfigureFollowers("VWAP", new[] { f.Route.Destination }, new CorrectionPolicy());
        var entry = Order(quantity: 1); entry.Trade = "11";
        f.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        f.Engine.ObserveLeader(Leader(entry, 1));
        f.Acknowledge(f.Dispatch().Single(), "episode11-entry", 1, MirrorState.Filled);
        Check(!f.Engine.EpisodeTerminal("VWAP", 11), "Selected active trade prevents episode completion");
        var exit = Order("exit", side: -1, quantity: 1); exit.Trade = "11"; exit.Exit = true;
        f.Engine.CommitFrame("VWAP", new[] { exit }, Now.AddSeconds(2));
        f.Engine.ObserveLeader(Leader(exit, 1));
        f.Acknowledge(f.Dispatch(Now.AddSeconds(2)).Single(), "episode11-exit", 1, MirrorState.Filled);
        Check(f.Engine.EpisodeTerminal("VWAP", 11),
            "A deselected route that never participated cannot block a completed source episode");
        Check(f.Engine.CurrentEpisode("VWAP") == 12 && f.Engine.CurrentEpisode("new-source") == 1,
            "Next episode is derived centrally from the completed trade and starts at one for a new source");
        f.Engine.ConfigureFollowers("VWAP", new[] { f.Route.Destination, "Paper|NEW" }, new CorrectionPolicy());
        Check(f.Engine.CurrentEpisode("VWAP") == 12,
            "Adding a follower after a settled trade cannot reopen that historical episode");
        Check(f.Engine.ArchiveSettled() == 0 && f.Engine.CurrentEpisode("VWAP") == 12,
            "A memory-only fixture cannot erase settled physical history without a durable archive");
        var next = Order("next", quantity: 1); next.Trade = "12";
        f.Engine.CommitFrame("VWAP", new[] { next }, Now.AddSeconds(3));
        f.Engine.ObserveLeader(Leader(next, 1));
        Check(f.Engine.CurrentEpisode("VWAP") == 12 && !f.Engine.EpisodeTerminal("VWAP", 12),
            "The next accepted entry owns a distinct active episode");
        f.Journal.Flush();
        Check(new MirrorEngine(f.Journal, false).CurrentEpisode("VWAP") == 12,
            "Episode selection survives journal replay without reusing the closed trade identity");
        Check(removed.Disabled && removed.LastEpisode == 0 && removed.Trades.Count == 0,
            "Episode completion preserves the deselected route without inventing participation");
    }

    private static void PausedFollowerMissedEntry()
    {
        foreach (bool pauseBeforeFrame in new[] { true, false })
        {
            var f = new Fixture();
            var healthy = f.Engine.Register("VWAP", "Paper|Healthy", new CorrectionPolicy());
            var entry = Order(quantity: 1);
            if (pauseBeforeFrame) f.Engine.Pause(f.Route.Key, "Follower isolated");
            f.Engine.CommitFrame("VWAP", new[] { entry }, Now);
            if (!pauseBeforeFrame) f.Engine.Pause(f.Route.Key, "Follower isolated");
            f.Engine.ObserveLeader(Leader(entry, 1));
            Check(f.Route.Trades.Values.Single().AwaitingJoin,
                "An isolated connected follower that misses an entry needs an explicit trade choice");
            var command = f.Dispatch().Single();
            Check(command.Route == healthy.Key, "A healthy follower continues while its peer misses an entry");
            f.Acknowledge(command, "healthy-entry", 1, MirrorState.Filled);
            f.Engine.Resume(f.Route.Key);
            Check(f.Dispatch(Now.AddSeconds(2)).Length == 0,
                "Resuming a route does not implicitly enter its missed trade");
            f.Engine.Recover(f.Route.Key, "VWAP/trade1", RecoveryChoice.Skip, Now.AddSeconds(2));
            Check(f.Dispatch(Now.AddSeconds(3)).Length == 0 && healthy.Trades.Values.Single().FollowerNet == 1,
                "Skipping a missed trade preserves the healthy strategy allocation");
        }
    }

    private static void QueuedMissedEntry()
    {
        var f = new Fixture(); var entry = Order(quantity: 1);
        f.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        f.Engine.ObserveLeader(Leader(entry));
        f.Engine.Tick(Now); f.Journal.Flush();
        Check(f.Engine.Commands.Count() == 1 && !f.Engine.Commands.Single().Taken,
            "The entry is durably queued before any broker call begins");
        f.Engine.Pause(f.Route.Key, "Follower isolated");
        f.Engine.ObserveLeader(Leader(entry, 1, 2));
        f.Engine.Resume(f.Route.Key);
        Check(f.Dispatch(Now.AddSeconds(3)).Length == 0 && !f.Engine.Commands.Any() &&
            f.Route.Trades.Values.Single().AwaitingJoin,
            "A queued unsent entry is retired when the isolated follower misses its fill, preserving the explicit choice");
        f.Engine.Recover(f.Route.Key, "VWAP/trade1", RecoveryChoice.Skip, Now.AddSeconds(3));
        Check(f.Dispatch(Now.AddSeconds(4)).Length == 0, "Skipping the missed entry cannot revive its earlier queued command");
    }

    private static void CancelledFollowerMissedEntry()
    {
        foreach (bool lateOriginalFill in new[] { false, true })
        {
            var f = new Fixture();
            var peer = f.Engine.Register("VWAP", "Paper|Healthy", new CorrectionPolicy());
            f.Engine.Configure(f.Route.Key, new CorrectionPolicy { Entries = true, MaximumAgeMs = 120000 });
            var entry = Order(quantity: 2);
            f.Engine.CommitFrame("VWAP", new[] { entry }, Now);
            f.Engine.ObserveLeader(Leader(entry, 2));
            var orders = f.Dispatch(Now.AddSeconds(1));
            f.Acknowledge(orders.Single(command => command.Route == f.Route.Key), "unfilled-market");
            f.Acknowledge(orders.Single(command => command.Route == peer.Key), "filled-market", 2, MirrorState.Filled);
            var time = Now.AddMinutes(1);
            f.Engine.CommitFrame("VWAP", new MirrorOrder[0], time);
            var cancel = f.Dispatch(time).Single();
            Check(cancel.Action == MirrorAction.Cancel && cancel.BrokerKey == "unfilled-market",
                "The next completed decision only withdraws the pending original entry");
            f.Acknowledge(cancel, "unfilled-market", 0, MirrorState.Cancelled, 2);
            f.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = time });
            var trade = f.Route.Trades[entry.TradeKey];
            Check(f.Dispatch(time).Length == 0 && trade.AwaitingJoin && trade.FollowerNet == 0 &&
                peer.Trades[entry.TradeKey].FollowerNet == 2 && !peer.Trades[entry.TradeKey].AwaitingJoin,
                "A confirmed, entirely missed entry requires a choice even with entry correction enabled");
            if (lateOriginalFill)
            {
                f.Engine.ObserveFollower(f.Route.Key, entry.Key, new MirrorObservation {
                    BrokerKey = "unfilled-market", Terms = entry.Copy(), Filled = 2, State = MirrorState.Filled,
                    Sequence = 3, AtUtc = time.AddSeconds(1), AverageTicks = 108081 });
                Check(f.Dispatch(time.AddSeconds(1)).Length == 0 && trade.FollowerNet == 2 && !trade.AwaitingJoin,
                    "A definitive late fill of the original order reconciles the missed entry without a duplicate");
            }
            else
            {
                f.Engine.Recover(f.Route.Key, trade.Key, RecoveryChoice.Join, time);
                var join = f.Dispatch(time).Single();
                Check(join.Correction && join.Route == f.Route.Key && join.Order.Quantity == 2,
                    "Only the explicit choice can submit a bounded new order for the missed entry");
            }
        }
    }

    private static void DispatchMissedEntryRace()
    {
        var f = new Fixture(); var entry = Order(quantity: 1);
        f.Engine.CommitFrame("VWAP", new[] { entry }, Now); f.Engine.ObserveLeader(Leader(entry));
        f.Engine.Tick(Now); f.Journal.Flush();
        var broker = new Broker();
        broker.CapabilityCheck = () => {
            f.Engine.Pause(f.Route.Key, "Follower isolated during SDK capability lookup");
            f.Engine.ObserveLeader(Leader(entry, 1, 2));
            f.Engine.Resume(f.Route.Key);
        };
        var dispatcher = new MirrorDispatcher(f.Engine, broker);
        Check(dispatcher.Pump(Now.AddSeconds(3)) == 0 && broker.Calls.Count == 0,
            "Dispatch revalidation cannot enter a missed trade when isolation and its fill occur during a native capability call");
        Check(f.Dispatch(Now.AddSeconds(4)).Length == 0 && !f.Engine.Commands.Any() && f.Route.Trades.Values.Single().AwaitingJoin,
            "The reservation returns to the unsent queue and retires without a broker call, preserving the explicit trade choice");
    }

    private static void QuietRouteWakeup()
    {
        var fixture = new Fixture();
        var stop = Order(); stop.Kind = MirrorKind.Stop; stop.StopTicks = 108100;
        fixture.Engine.CommitFrame("VWAP", new[] { stop }, Now);
        fixture.Engine.ObserveLeader(Leader(stop));
        fixture.Acknowledge(fixture.Dispatch().Single(), "stable-stop");
        fixture.Engine.Tick(Now);
        Check(fixture.Route.AwaitingEvent, "A balanced working order can wait for a broker or strategy event");
        int records = fixture.Journal.Records.Count;
        for (int i = 0; i < 100; ++i) fixture.Engine.Tick(Now.AddMilliseconds(50 * i));
        Check(fixture.Journal.Records.Count == records && !fixture.Engine.Commands.Any(), "Idle timers leave the resting order and journal untouched");
        ++stop.StopTicks; ++stop.Revision;
        fixture.Engine.CommitFrame("VWAP", new[] { stop }, Now.AddSeconds(6));
        Check(!fixture.Route.AwaitingEvent, "An authored amendment wakes its route");
        fixture.Engine.ObserveLeader(Leader(stop, 0, 3));
        var amend = fixture.Dispatch(Now.AddSeconds(6)).Single();
        fixture.Engine.Sent(amend.Id, "stable-stop");
        var peer = fixture.Engine.Register("Peer", fixture.Route.Destination, new CorrectionPolicy());
        fixture.Engine.Tick(Now.AddSeconds(20));
        Check(fixture.Route.Paused && fixture.Route.Reason.Contains("uncertain"), "An unacknowledged dispatch still reaches its timeout without a new event");
        Check(peer.Paused && amend.Failure != null, "A timed-out amendment isolates other strategies on the affected follower");
        bool blocked = false;
        try { fixture.Engine.Resume(peer.Key); } catch (InvalidOperationException) { blocked = true; }
        Check(blocked, "Reconnection or resume cannot bypass an unknown account outcome");
        fixture.Engine.ObserveFollower(fixture.Route.Key, stop.Key, new MirrorObservation {
            BrokerKey = "stable-stop", Terms = stop.Copy(), State = MirrorState.Working,
            AtUtc = Now.AddSeconds(21), Sequence = 4 });
        fixture.Engine.Resume(peer.Key);
        Check(!peer.Paused && fixture.Route.Paused && !fixture.Engine.Commands.Any(),
            "A late matching broker acknowledgement resolves the timeout and permits explicit per-route resumption");
        var failed = new Fixture();
        failed.Engine.Tick(Now); failed.Journal.Failure = "disk error"; failed.Engine.Tick(Now);
        Check(failed.Route.Paused && failed.Route.Reason.Contains("disk error"), "Writer failure wakes idle routes and stops dispatch");
        var full = new Fixture();
        var other = full.Engine.Register("Twin", "Paper|SIM003", new CorrectionPolicy());
        var working = Order();
        full.Engine.CommitFrame("VWAP", new[] { working }, Now);
        full.Engine.ObserveLeader(Leader(working));
        var reserved = full.Dispatch().Single();
        full.Journal.Failure = "queue capacity";
        bool rejected = false;
        try { full.Engine.Sent(reserved.Id, "paper-order"); } catch (IOException) { rejected = true; }
        Check(rejected && full.Route.Paused && other.Paused && other.Reason.Contains("queue capacity"),
            "A failed append isolates every route sharing that journal immediately, including other strategies");
        int saved = full.Journal.Records.Count;
        full.Engine.Tick(Now.AddMinutes(1));
        Check(full.Journal.Records.Count == saved && !full.Engine.Dispatchable(reserved.Id, Now) &&
            full.Engine.Ready(Now, 100).Length == 0,
            "After the shared journal fails, timers preserve the unresolved intent without writes or transmission");
    }

    private static void FrameCapacityUpdates()
    {
        var f = new Fixture();
        for (int index = 1; index < 10; ++index)
            f.Engine.Register("VWAP", "Paper|Capacity" + index, new CorrectionPolicy());
        var frame = Enumerable.Range(0, 100).Select(index => Order("capacity" + index)).ToArray();
        f.Engine.CommitFrame("VWAP", frame, Now);
        ++frame[0].Revision; ++frame[0].Quantity;
        f.Engine.CommitFrame("VWAP", frame, Now.AddSeconds(1));
        Check(f.Engine.Routes.All(route => route.Tickets.Count == 100 && route.Tickets[frame[0].Key].Desired.Quantity == 5),
            "A full-capacity router continues to accept changes to existing logical orders");
        bool rejected = false;
        try { f.Engine.CommitFrame("VWAP", frame.Concat(new[] { Order("over-capacity") }), Now.AddSeconds(2)); }
        catch (InvalidOperationException) { rejected = true; }
        Check(rejected && f.Engine.Routes.All(route => route.Tickets.Count == 100 && !route.Tickets[frame[0].Key].Desired.Withdrawn),
            "Capacity rejects a new logical order atomically while preserving existing orders");
        var close = Order("capacity exit", side: -1); close.Exit = true;
        f.Engine.CommitFrame("VWAP", frame.Concat(new[] { close }), Now.AddSeconds(3));
        Check(f.Engine.Routes.All(route => route.Tickets.ContainsKey(close.Key)), "A full entry book retains bounded admission for an authored exit on all ten followers");
    }

    private static void ExplicitFollowerCloseAllocation()
    {
        var fixture = new Fixture(); var entry = Order();
        fixture.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
        fixture.Engine.ObserveLeader(Leader(entry, 4));
        fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        fixture.Engine.Pause(fixture.Route.Key, "Unmapped explicit cleanup close");
        var terms = Order("manual", "ignored", -1, 4); terms.Exit = true;
        var proof = new MirrorObservation { BrokerKey = fixture.Route.Destination + "|90", PhysicalFingerprint = "verified-close-90",
            Terms = terms, State = MirrorState.Filled, Filled = 4, AverageTicks = 108000, Sequence = 10, AtUtc = Now.AddSeconds(4) };
        foreach (string invalid in new[] { "choice", "account", "contract", "fingerprint", "pending", "overclose", "side", "price" })
        {
            var bad = new MirrorObservation { BrokerKey = proof.BrokerKey, PhysicalFingerprint = proof.PhysicalFingerprint,
                Terms = proof.Terms.Copy(), State = proof.State, Filled = proof.Filled, AverageTicks = proof.AverageTicks,
                Sequence = proof.Sequence, AtUtc = proof.AtUtc };
            if (invalid == "account") bad.BrokerKey = "Paper|OTHER|90";
            if (invalid == "contract") bad.Terms.Contract = "other-contract";
            if (invalid == "fingerprint") bad.PhysicalFingerprint = null;
            if (invalid == "pending") bad.State = MirrorState.Working;
            if (invalid == "overclose") bad.Filled = bad.Terms.Quantity = 5;
            if (invalid == "side") bad.Terms.Side = 1;
            if (invalid == "price") bad.AverageTicks = null;
            bool rejected = false;
            try { fixture.Engine.AttributeFollowerClose(fixture.Route.Key, entry.Instance + "/" + entry.Trade, bad, invalid != "choice"); }
            catch (InvalidOperationException) { rejected = true; }
            Check(rejected && fixture.Route.Trades.Values.Single().FollowerNet == 4 && fixture.Engine.Commands.Count() == 0,
                "Unproven operator close " + invalid + " changes no ledger or broker command");
        }
        string trade = entry.Instance + "/" + entry.Trade;
        Check(fixture.Engine.AttributeFollowerClose(fixture.Route.Key, trade, proof, true) &&
            fixture.Route.Trades[trade].FollowerNet == 0 && fixture.Route.Trades[trade].LeaderNet == 4 && fixture.Route.Paused,
            "A verified manual follower close reduces only the explicitly selected ledger without resuming or changing the leader target");
        Check(!fixture.Engine.AttributeFollowerClose(fixture.Route.Key, trade, proof, true) && fixture.Engine.Commands.Count() == 0,
            "Repeating the same physical allocation is idempotent and creates no financial command");
        var replay = new MirrorEngine(fixture.Journal, false);
        MirrorRoute recoveredRoute; MirrorTicket recoveredTicket;
        Check(replay.Routes.Single().Trades[trade].FollowerNet == 0 && replay.MappedFollower(proof.BrokerKey, out recoveredRoute, out recoveredTicket),
            "The operator allocation and its physical mapping survive the ordinary execution journal");
        Check(replay.Routes.Single().Tickets.Values.Single(ticket => ticket.External).FollowerFillValue == 432000,
            "The verified operator close's actual execution notional is retained in recovery evidence");
        proof.PhysicalFingerprint = "reused-identity";
        bool reused = false;
        try { fixture.Engine.AttributeFollowerClose(fixture.Route.Key, trade, proof, true); }
        catch (InvalidOperationException) { reused = true; }
        Check(reused && fixture.Route.Trades[trade].FollowerNet == 0,
            "A reused physical ID cannot borrow an earlier operator allocation");
        fixture.Engine.DetachTrade(fixture.Route.Key, trade);
        fixture.Engine.Resume(fixture.Route.Key);
        Check(fixture.Route.ExposureStatus == "Equal" && fixture.Route.Status == "Synchronized",
            "A detached, explicitly closed follower does not inherit the excluded manual leader action's historical target difference");
    }

    private static void NativeOcoTopologyReplacement()
    {
        foreach (bool followerCancelledFirst in new[] { false, true })
        foreach (bool oldSourceCancelledFirst in new[] { false, true })
        {
            var fixture = new Fixture(); var entry = Order();
            var stopRule = new MirrorNativeDirective { Instance = entry.Instance, Trade = entry.Trade,
                Kind = MirrorNativeKind.StopLoss, Amount = 100, ChartPointValue = 20, Tick = .25, Revision = 1 };
            var targetRule = stopRule.Copy(); targetRule.Kind = MirrorNativeKind.ProfitTarget; targetRule.Amount = 200;
            fixture.Engine.CommitFrame(entry.Instance, new[] { entry }, Now, new[] { stopRule, targetRule });
            fixture.Engine.ObserveLeader(Leader(entry, 4));
            fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
            var stopPhysical = entry.Copy(); stopPhysical.Exit = true; stopPhysical.Side = -1;
            stopPhysical.Kind = MirrorKind.Stop; stopPhysical.StopTicks = 108061; stopPhysical.Group = "native-oco:source-group";
            var stop = MirrorNativeMatcher.Match(stopRule, entry.Instance, "Stop Loss", stopPhysical, 4, 108081, null);
            var targetPhysical = stopPhysical.Copy(); targetPhysical.Kind = MirrorKind.Limit;
            targetPhysical.StopTicks = 0; targetPhysical.LimitTicks = 108121;
            var target = MirrorNativeMatcher.Match(targetRule, entry.Instance, "Profit Target", targetPhysical, 4, 108081, null);
            foreach (var order in new[] { stop, target })
            {
                fixture.Engine.CommitNativeAcceptance(order, Now);
                var source = Leader(order); source.GroupKey = "source-group";
                fixture.Engine.ObserveLeader(source);
                if (order == stop) Check(fixture.Dispatch().Length == 0,
                    "The first native working OCO child waits for its declared peer's physical acceptance");
            }
            var initial = fixture.Dispatch();
            foreach (var command in initial)
            {
                fixture.Engine.Sent(command.Id, command.Order.Name);
                fixture.Engine.ObserveFollower(command.Route, command.OrderKey, new MirrorObservation {
                    BrokerKey = command.Order.Name, Terms = command.Order.Copy(), GroupKey = "follower-group",
                    State = MirrorState.Working, Sequence = 2, AtUtc = Now.AddSeconds(2) });
            }
            fixture.Engine.CommitFrame(entry.Instance, new[] { entry }, Now.AddSeconds(3), new[] { stopRule });
            var targetCancel = Leader(target, 0, 10); targetCancel.State = MirrorState.Cancelled; targetCancel.GroupKey = "source-group";
            fixture.Engine.ObserveLeader(targetCancel);
            var oldCancel = Leader(stop, 0, 11); oldCancel.State = MirrorState.Cancelled; oldCancel.GroupKey = "source-group";
            if (followerCancelledFirst)
            {
                // The broker can cancel the retained ReduceSize sibling when
                // the explicitly withdrawn target is cancelled.
                var command = fixture.Dispatch(Now.AddSeconds(3)).Single();
                fixture.Acknowledge(command, target.Name, 0, MirrorState.Cancelled, fixture.Engine.NextObservationSequence());
                fixture.Engine.ObserveFollower(fixture.Route.Key, stop.Key, new MirrorObservation {
                    BrokerKey = stop.Name, Terms = stop.Copy(), GroupKey = "follower-group",
                    State = MirrorState.Cancelled, Sequence = 12, AtUtc = Now.AddSeconds(3) });
            }
            if (oldSourceCancelledFirst) fixture.Engine.ObserveLeader(oldCancel);
            var replacementPhysical = stopPhysical.Copy(); replacementPhysical.Group = null;
            var replacement = MirrorNativeMatcher.Match(stopRule, entry.Instance, "Stop Loss", replacementPhysical, 4, 108081, stop);
            Check(!MirrorNativeTopology.AuthorizesGroupChange(stop, replacement, new[] { stopRule, targetRule }),
                "A manual loss of OCO membership cannot borrow two still-active native instructions as authorship");
            Check(MirrorNativeTopology.AuthorizesGroupChange(stop, replacement, fixture.Route.NativeInstructions.Values),
                "The actually withdrawn optional peer authorizes the retained native leg's pair-to-single shape");
            var unexplainedPair = stop.Copy(); unexplainedPair.Group = "native-oco:unrelated";
            Check(!MirrorNativeTopology.AuthorizesGroupChange(stop, unexplainedPair, new[] { stopRule, targetRule }),
                "An unexplained new OCO ID with unchanged authored terms remains external");
            Check(replacement.Key == stop.Key && replacement.Revision == stop.Revision + 1,
                "A native physical replacement continues its logical revision instead of restarting at one");
            fixture.Engine.CommitNativeAcceptance(replacement, Now.AddSeconds(4));
            var replacementAccepted = Leader(replacement, 0, 20); replacementAccepted.BrokerKey = "replacement-native-stop";
            fixture.Engine.ObserveLeader(replacementAccepted);
            if (!oldSourceCancelledFirst) fixture.Engine.ObserveLeader(oldCancel);
            var ready = fixture.Dispatch(Now.AddSeconds(4));
            foreach (var cancel in ready.Where(value => value.Action == MirrorAction.Cancel))
                fixture.Acknowledge(cancel, cancel.Order.Name, 0, MirrorState.Cancelled, fixture.Engine.NextObservationSequence());
            ready = ready.Where(value => value.Action == MirrorAction.Place).Concat(fixture.Dispatch(Now.AddSeconds(4))).ToArray();
            Check(ready.Length == 1 && ready[0].Action == MirrorAction.Place && ready[0].Order.Key == stop.Key &&
                ready[0].Order.Group == null && ready[0].Order.StopTicks == 108061 && ready[0].Order.Quantity == 4,
                "An authored native pair-to-single transition restores only its retained stop after the old pair settles");
            fixture.Acknowledge(ready[0], "replacement-follower-stop", sequence: fixture.Engine.NextObservationSequence());
            var late = oldCancel; late.Filled = 1; late.AverageTicks = 108060; late.Sequence = 40;
            fixture.Engine.ObserveLeader(late); fixture.Engine.ObserveLeader(late);
            Check(fixture.Route.Trades.Values.Single().LeaderNet == 3 &&
                fixture.Route.Tickets[stop.Key].LeaderKey == "replacement-native-stop",
                "A late old-native execution is allocated once without reverting the current physical replacement");
            Check(!fixture.Route.Trades.Values.Single().External && fixture.Route.Trades.Values.Single().FollowerNet == 4 &&
                fixture.Route.Tickets[stop.Key].LeaderKey == "replacement-native-stop" && !fixture.Route.Paused,
                "Replacement acknowledgement and old-source cancellation order do not manufacture intervention or exposure");
            var replay = new MirrorEngine(fixture.Journal, false).Routes.Single();
            Check(replay.Tickets[stop.Key].Desired.Group == null && replay.Tickets[stop.Key].FollowerKey == "replacement-follower-stop" &&
                replay.Tickets[stop.Key].LeaderPhysicalTerms.ContainsKey(oldCancel.BrokerKey),
                "Native topology replacement and the retired physical source mapping survive recovery");
        }
    }

    private static void NativeAcceptance()
    {
        var zeroFixture = new Fixture(); var zeroEntry = Order();
        var zeroRule = new MirrorNativeDirective { Instance = zeroEntry.Instance, Trade = zeroEntry.Trade, Kind = MirrorNativeKind.StopLoss,
            Amount = 0, ChartPointValue = 20, Tick = .25, Revision = 1 };
        zeroFixture.Engine.CommitFrame(zeroEntry.Instance, new[] { zeroEntry }, Now, new[] { zeroRule });
        zeroFixture.Engine.ObserveLeader(Leader(zeroEntry, 4));
        zeroFixture.Acknowledge(zeroFixture.Dispatch().Single(), "zero-entry", 4, MirrorState.Filled);
        Check(zeroFixture.Dispatch().Length == 0,
            "Capturing a zero native amount invents no protective order when the host creates none");
        var zeroPhysical = zeroEntry.Copy(); zeroPhysical.Exit = true; zeroPhysical.Side = -1;
        zeroPhysical.Kind = MirrorKind.Stop; zeroPhysical.StopTicks = 108081;
        var zeroAccepted = MirrorNativeMatcher.Match(zeroRule, zeroEntry.Instance, "Stop Loss", zeroPhysical, 4, 108081, null);
        zeroFixture.Engine.CommitNativeAcceptance(zeroAccepted, Now); zeroFixture.Engine.ObserveLeader(Leader(zeroAccepted));
        Check(zeroFixture.Dispatch().Single().Order.StopTicks == 108081,
            "An actually accepted zero-distance native stop remains attributable instead of assuming zero disables it");
        var fixture = new Fixture(); var entry = Order();
        var stop = new MirrorNativeDirective { Instance = entry.Instance, Trade = entry.Trade, Kind = MirrorNativeKind.StopLoss,
            Amount = 100, ChartPointValue = 20, Tick = .25, Revision = 1 };
        fixture.Engine.CommitFrame(entry.Instance, new[] { entry }, Now, new[] { stop });
        fixture.Engine.ObserveLeader(Leader(entry, 4));
        fixture.Acknowledge(fixture.Dispatch().Single(), "native-entry", 4, MirrorState.Filled);
        var physical = entry.Copy(); physical.Name = "Stop Loss"; physical.Exit = true; physical.Side = -1;
        physical.Kind = MirrorKind.Stop; physical.StopTicks = 108061; physical.Tif = "GTC"; physical.Group = "native-oco";
        var accepted = MirrorNativeMatcher.Match(stop, entry.Instance, "Stop Loss", physical, 4, 108081, null);
        fixture.Engine.CommitNativeAcceptance(accepted, Now.AddSeconds(2));
        fixture.Engine.ObserveLeader(Leader(accepted));
        var command = fixture.Dispatch().Single();
        Check(command.Order.NativeKind == MirrorNativeKind.StopLoss && command.Order.StopTicks == 108061 && command.Order.Quantity == 4,
            "A native cash stop requires actual matching acceptance before it creates a follower order");
        fixture.Acknowledge(command, "native-stop");
        fixture.Engine.CommitFrame(entry.Instance, new[] { entry }, Now.AddSeconds(3), new[] { stop });
        Check(fixture.Dispatch().Length == 0 && !fixture.Route.Tickets[accepted.Key].Desired.Withdrawn,
            "A complete managed frame retains native orders whose separate source instruction remains active");
        Check(MirrorNativeMatcher.Match(stop, entry.Instance, "Stop Loss", physical, 4, 108081, accepted).Revision == accepted.Revision,
            "Repeated identical native acknowledgements preserve one logical revision");
        foreach (string mismatch in new[] { "owner", "name", "price", "quantity", "side", "category", "basis", "withdrawn" })
        {
            var changed = physical.Copy(); var instruction = stop.Copy();
            if (mismatch == "price") ++changed.StopTicks;
            if (mismatch == "quantity") changed.Quantity = 3;
            if (mismatch == "side") changed.Side = 1;
            if (mismatch == "category") changed.Kind = MirrorKind.Limit;
            if (mismatch == "withdrawn") instruction.Wanted = false;
            bool rejected = false;
            try { MirrorNativeMatcher.Match(instruction, mismatch == "owner" ? "unrelated" : entry.Instance,
                mismatch == "name" ? "Manual Stop" : "Stop Loss", changed, 4, mismatch == "basis" ? double.NaN : 108081, accepted); }
            catch (InvalidOperationException) { rejected = true; }
            Check(rejected && !fixture.Route.Trades.Values.Single().External,
                "Unproven native " + mismatch + " cannot authorize follower changes");
        }
        var target = stop.Copy(); target.Kind = MirrorNativeKind.ProfitTarget; target.Mode = MirrorNativeMode.PerPosition;
        var shortTarget = physical.Copy(); shortTarget.Side = 1; shortTarget.Kind = MirrorKind.Limit; shortTarget.StopTicks = 0; shortTarget.LimitTicks = 108076;
        Check(MirrorNativeMatcher.Match(target, entry.Instance, "Profit Target", shortTarget, -4, 108081, null).LimitTicks == 108076,
            "A short native per-position target divides the declared cash amount by the actual trade quantity");
        target.Amount = 110;
        bool offGrid = false;
        try { MirrorNativeMatcher.Match(target, entry.Instance, "Profit Target", shortTarget, -4, 108081, null); }
        catch (InvalidOperationException) { offGrid = true; }
        Check(offGrid, "Native rounding is unresolved rather than guessing the host's off-grid convention");
        var session = stop.Copy(); session.Kind = MirrorNativeKind.SessionExit; session.Amount = 0;
        var sessionOrder = physical.Copy(); sessionOrder.Kind = MirrorKind.Market; sessionOrder.StopTicks = 0; sessionOrder.Group = null;
        Check(MirrorNativeMatcher.Match(session, entry.Instance, "End of Day Exit", sessionOrder, 4, double.NaN, null).NativeKind == MirrorNativeKind.SessionExit,
            "The installed host's observed native EOD label matches only an authored session-exit instruction");
        bool inventedLabel = false;
        try { MirrorNativeMatcher.Match(session, entry.Instance, "Exit on Close", sessionOrder, 4, double.NaN, null); }
        catch (InvalidOperationException) { inventedLabel = true; }
        Check(inventedLabel, "An assumed EOD name cannot substitute for the observed installed-host native label");
        fixture.Engine.CommitFrame(entry.Instance, new[] { entry }, Now.AddSeconds(4), new MirrorNativeDirective[0]);
        var cancel = fixture.Dispatch().Single();
        Check(cancel.Action == MirrorAction.Cancel && cancel.BrokerKey == "native-stop",
            "Withdrawing a native source instruction cancels only its corresponding follower native order");
        fixture.Journal.Flush();
        var replay = new MirrorEngine(fixture.Journal, false);
        Check(replay.Routes.Single().Tickets[accepted.Key].Desired.NativeKind == MirrorNativeKind.StopLoss &&
            replay.Routes.Single().Tickets[accepted.Key].Desired.Withdrawn,
            "Native logical identity and withdrawal survive recovery");
    }

    private static void PhysicalRecoveryIdentity()
    {
        string identity = MirrorPhysicalIdentity.Fingerprint("Paper", "A", "mc-1", "broker-1", "MNQZ6", Now);
        Check(identity != MirrorPhysicalIdentity.Fingerprint("Paper", "A", "mc-1", "broker-2", "MNQZ6", Now) &&
            identity != MirrorPhysicalIdentity.Fingerprint("Paper", "B", "mc-1", "broker-1", "MNQZ6", Now) &&
            identity != MirrorPhysicalIdentity.Fingerprint("Paper", "A", "mc-1", "broker-1", "MNQZ6", Now.AddTicks(1)),
            "Physical identity covers broker ID, account and generation time independently of reused local IDs");
        bool incomplete = false;
        try { MirrorPhysicalIdentity.Fingerprint("Paper", "A", "mc-1", "", "MNQZ6", Now); }
        catch (InvalidOperationException) { incomplete = true; }
        Check(incomplete, "Missing broker identity remains unresolved rather than authorizing local-ID-only recovery");
        var fixture = new Fixture(); var entry = Order();
        fixture.Engine.Register(entry.Instance, "Paper|Other", new CorrectionPolicy());
        fixture.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
        var leader = Leader(entry, 4); leader.PhysicalFingerprint = "source-physical-1";
        fixture.Engine.ObserveLeader(leader);
        var commands = fixture.Dispatch();
        var command = commands.Single(value => value.Route == fixture.Route.Key);
        fixture.Engine.Sent(command.Id, "Paper|SIM002|7");
        var follower = new MirrorObservation { BrokerKey = "Paper|SIM002|7", PhysicalFingerprint = identity,
            Terms = command.Order.Copy(), State = MirrorState.Working, Sequence = 2, AtUtc = Now.AddSeconds(2) };
        fixture.Engine.ObserveFollower(command.Route, command.OrderKey, follower);
        follower.PhysicalFingerprint = "different-physical-order"; follower.Filled = 4; follower.State = MirrorState.Filled; follower.Sequence = 3;
        fixture.Engine.ObserveFollower(command.Route, command.OrderKey, follower);
        Check(fixture.Route.Paused && fixture.Route.Trades.Values.Single().FollowerNet == 0 &&
            !fixture.Engine.Routes.Single(value => value.Destination == "Paper|Other").Paused,
            "Reused follower identity cannot allocate another order's fills and isolates only the affected account");
        int identityPauseRecords = fixture.Journal.Records.Count;
        for (int snapshot = 0; snapshot < 100; ++snapshot)
            fixture.Engine.ObserveFollower(command.Route, command.OrderKey, follower);
        Check(fixture.Journal.Records.Count == identityPauseRecords,
            "Repeated unresolved follower identity observations do not grow the journal");
        follower.PhysicalFingerprint = identity;
        fixture.Engine.ObserveFollower(command.Route, command.OrderKey, follower);
        Check(fixture.Route.Trades.Values.Single().FollowerNet == 4 && fixture.Route.Paused,
            "An isolated follower still reconciles its proven existing physical order and exposure");
        leader.PhysicalFingerprint = "reused-source-physical"; leader.Filled = 8; leader.Sequence = 4;
        fixture.Engine.ObserveLeader(leader);
        Check(fixture.Route.Trades.Values.Single().External && fixture.Route.Trades.Values.Single().LeaderNet == 4,
            "A source local-ID collision cannot contaminate the selected strategy's fill ledger");
        fixture.Journal.Flush(); var recovered = new MirrorEngine(fixture.Journal, false);
        var restored = recovered.Routes.Single(value => value.Key == fixture.Route.Key).Tickets[entry.Key];
        Check(restored.FollowerFingerprints["Paper|SIM002|7"] == identity && restored.LeaderFingerprints[leader.BrokerKey] == "source-physical-1",
            "Leader and follower physical identities survive journal replay");
        var legacy = new Fixture(); var oldEntry = Order();
        legacy.Engine.CommitFrame(oldEntry.Instance, new[] { oldEntry }, Now); legacy.Engine.ObserveLeader(Leader(oldEntry, 4));
        legacy.Acknowledge(legacy.Dispatch().Single(), "old-local-id"); legacy.Journal.Flush();
        var strict = new MirrorEngine(legacy.Journal);
        var route = strict.Routes.Single(); var oldTicket = route.Tickets[oldEntry.Key];
        Check(oldTicket.UnprovenLeaderIds.Count == 1 && oldTicket.UnprovenFollowerIds.Count == 1,
            "Legacy journals remain readable but their old local IDs do not become verified physical mappings");
        var afterRestart = new MirrorObservation { BrokerKey = "old-local-id", PhysicalFingerprint = "observed-after-restart",
            Terms = oldEntry.Copy(), Filled = 4, State = MirrorState.Filled, Sequence = 10, AtUtc = Now.AddSeconds(4) };
        strict.ObserveFollower(route.Key, oldEntry.Key, afterRestart);
        Check(route.Paused && route.Trades.Values.Single().FollowerNet == 0,
            "The first post-restart local-ID match cannot silently adopt an unverified physical order's fills");
        bool unconfirmed = false;
        try { strict.BindRecoveredPhysicalIdentity(route.Key, oldEntry.Key, false, "old-local-id", "observed-after-restart", false); }
        catch (InvalidOperationException) { unconfirmed = true; }
        Check(unconfirmed, "Legacy physical binding requires an explicit verified recovery decision");
        strict.BindRecoveredPhysicalIdentity(route.Key, oldEntry.Key, false, "old-local-id", "observed-after-restart", true);
        strict.BindRecoveredPhysicalIdentity(route.Key, oldEntry.Key, true, Leader(oldEntry).BrokerKey, "source-after-restart", true);
        strict.ObserveFollower(route.Key, oldEntry.Key, afterRestart);
        Check(route.Trades.Values.Single().FollowerNet == 4 && route.Paused && route.Trades.Values.Single().AwaitingJoin,
            "Verified legacy binding reconciles existing fills without resuming copying or approving a missed entry");
    }

    private static void ReconcileRestoredCancelledEntry()
    {
        var fixture = new Fixture(); var engine = fixture.Engine; var route = fixture.Route;
        var contract = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", new DateTime(2026, 12, 18), 1, .25, 2);
        engine.BindSource(route.Instance, "Paper", "Lead", contract);
        var entry = Order(quantity: 1); entry.Contract = contract.Key;
        entry.Kind = MirrorKind.Limit; entry.LimitTicks = 107507;
        engine.CommitFrame(entry.Instance, new[] { entry }, Now);
        var leader = Leader(entry);
        leader.BrokerKey = "Paper|Lead|306"; leader.GroupKey = "";
        leader.PhysicalFingerprint = MirrorPhysicalIdentity.Fingerprint("Paper", "Lead", "source-306", "3061", "MNQZ6", Now);
        engine.ObserveLeader(leader);
        var command = fixture.Dispatch().Single();
        string followerKey = "Paper|SIM002|308";
        string originalFollower = MirrorPhysicalIdentity.Fingerprint("Paper", "SIM002", "copy-308", "3081", "MNQZ6", Now);
        engine.Sent(command.Id, followerKey);
        var follower = new MirrorObservation { BrokerKey = followerKey, Terms = command.Order.Copy(), GroupKey = "",
            PhysicalFingerprint = originalFollower, State = MirrorState.Working, AtUtc = Now.AddSeconds(1), Sequence = 2 };
        engine.ObserveFollower(route.Key, entry.Key, follower);
        string originalLeader = leader.PhysicalFingerprint;
        engine.RouteConnection(route.Key, false); engine.RouteConnection(route.Key, true);
        follower.PhysicalFingerprint = MirrorPhysicalIdentity.Fingerprint("Paper", "SIM002", "copy-308", "3081", "MNQZ6", Now.AddSeconds(10));
        follower.Sequence = 3; engine.ObserveFollower(route.Key, entry.Key, follower);
        var trade = route.Trades[entry.TradeKey]; var ticket = route.Tickets[entry.Key];
        string review = MirrorEngine.CancellationReview(engine.CancellableRecoveryTickets(route, trade));
        Check(route.Paused && trade.AwaitingJoin && review.Contains(followerKey), "A rebuilt working row remains isolated and can be reviewed after terminal settlement");
        leader.PhysicalFingerprint = MirrorPhysicalIdentity.Fingerprint("Paper", "Lead", "source-306", "3061", "MNQZ6", Now.AddSeconds(10));
        leader.State = MirrorState.Cancelled; leader.Sequence = 4;
        var evidence = new Dictionary<string, MirrorObservation> { { leader.BrokerKey, leader }, { followerKey, follower } };
        foreach (string invalid in new[] { "working", "missing", "filled", "reused", "malformed", "revised", "group", "stale" })
        {
            var rows = new Dictionary<string, MirrorObservation>(evidence);
            var copy = new MirrorObservation { BrokerKey = followerKey, State = MirrorState.Cancelled, Terms = follower.Terms.Copy(),
                GroupKey = follower.GroupKey, PhysicalFingerprint = follower.PhysicalFingerprint };
            rows[followerKey] = copy;
            if (invalid == "working") copy.State = MirrorState.Working;
            if (invalid == "missing") rows.Remove(followerKey);
            if (invalid == "filled") copy.Filled = 1;
            if (invalid == "reused") copy.PhysicalFingerprint = MirrorPhysicalIdentity.Fingerprint("Paper", "SIM002", "copy-308", "other", "MNQZ6", Now);
            if (invalid == "malformed") copy.PhysicalFingerprint = originalFollower + "x";
            if (invalid == "revised") copy.Terms.LimitTicks++;
            if (invalid == "group") copy.GroupKey = "other-group";
            bool rejected = false;
            try { engine.ReconcileCancelledEntries(route.Key, trade.Key, invalid == "stale" ? "old review" : review, rows, Now); }
            catch (InvalidOperationException) { rejected = true; }
            Check(rejected && !trade.Terminal && ticket.CancellationReviewedUtc == null && route.Paused,
                "Incomplete cancellation evidence leaves the original isolated ledger intact: " + invalid);
        }
        follower.State = MirrorState.Cancelled; follower.Sequence = 5;
        engine.ReconcileCancelledEntries(route.Key, trade.Key, review, evidence, Now.AddSeconds(10));
        Check(route.Paused && trade.Terminal && trade.Detached && !trade.AwaitingJoin && !engine.Commands.Any() &&
            ticket.LeaderState == MirrorState.Cancelled && ticket.FollowerState == MirrorState.Cancelled,
            "An explicit cancellation review settles an unfilled episode without orders or implicit resume");
        Check(ticket.LeaderFingerprints[leader.BrokerKey] == originalLeader && ticket.FollowerFingerprints[followerKey] == originalFollower &&
            ticket.ReviewedLeaderCancellation == leader.PhysicalFingerprint && ticket.ReviewedFollowerCancellation == follower.PhysicalFingerprint,
            "Original ownership and the current cancellation evidence remain distinct");
        var batch = MirrorBinary.Read(MirrorBinary.Write(new[] { 1L }, new[] { new MirrorRecord { Sequence = 1, Route = route } }));
        var reopened = batch.Records.Single().Route.Tickets[entry.Key];
        Check(reopened.CancellationReviewedUtc == Now.AddSeconds(10) && MirrorEngine.RepeatsReviewedCancellation(reopened, false, follower),
            "Binary replay retains the review and recognizes an exact repeated cancellation");
        engine.Resume(route.Key); engine.ObserveFollower(route.Key, entry.Key, follower);
        Check(!route.Paused && !engine.Commands.Any(), "A duplicate cancellation cannot re-isolate an explicitly resumed follower");
        leader.State = MirrorState.Working; leader.Sequence = 6;
        engine.ObserveLeader(leader);
        bool resumeBlocked = false;
        try { engine.Resume(route.Key); } catch (InvalidOperationException) { resumeBlocked = true; }
        Check(resumeBlocked && route.Paused && ticket.LeaderState == MirrorState.Unknown &&
            engine.MappedSource(entry.Instance, leader.BrokerKey, leader.PhysicalFingerprint) == null,
            "New leader activity on a reviewed alias blocks Resume without adopting the alias as authored");
        leader.State = MirrorState.Cancelled; leader.Sequence = 7;
        engine.ObserveLeader(leader);
        Check(ticket.LeaderState == MirrorState.Unknown, "A terminal repeat cannot clear a newer cancellation-review discrepancy");
        follower.Filled = 1; follower.State = MirrorState.Filled; follower.Sequence = 6;
        engine.ObserveFollower(route.Key, entry.Key, follower);
        var pending = fixture.Dispatch(Now.AddSeconds(11));
        Check(route.Paused && ticket.FollowerState == MirrorState.Unknown && trade.FollowerNet == 0 && pending.Length == 0 && !engine.Commands.Any(),
            "Later activity on the rebuilt identity requires a fresh review and queues no orders");
    }

    private static void SupportedHostPumpOwnership()
    {
        var election = new MirrorPumpElection(2);
        election.Register("chart-A"); election.Register("chart-B");
        MirrorPumpLease first, other;
        Check(election.TryEnter("chart-A", out first) && election.Owner == "chart-A",
            "The first supported host callback elects one SDK pump owner");
        Check(!election.TryEnter("chart-A", out other) && !election.TryEnter("chart-B", out other),
            "Reentrant callbacks and another study cannot overlap the active owner's SDK pump");
        Check(election.Retire("chart-A", true) == null && !election.TryEnter("chart-B", out other) && election.Owner == "chart-A",
            "Stopping a host defers ownership transfer until its existing SDK call and feed cleanup finish");
        long epoch = first.Epoch; first.Dispose();
        Check(election.TryEnter("chart-B", out other) && other.Epoch > epoch && election.Owner == "chart-B",
            "A surviving study acquires a new pump epoch after the old lease completes");
        first.Dispose();
        MirrorPumpLease blocked;
        Check(!election.TryEnter("chart-B", out blocked), "Disposing an old lease twice cannot release a newer owner's pump");
        other.Dispose(); election.Retire("chart-B");
        Check(election.Owner == null && !election.TryEnter("chart-A", out blocked),
            "Removed hosts cannot resume pumping or retain ownership after removal");
        election.Register("chart-C"); election.Register("chart-D");
        bool full = false; try { election.Register("overflow"); } catch (InvalidOperationException) { full = true; }
        Check(full, "The coordinator refuses registrations above its bounded host capacity");

        var idle = new MirrorPumpElection(); idle.Register("idle-A"); idle.Register("standby-B");
        Check(idle.TryEnter("idle-A", out first), "The chart creates its SDK context in an elected callback");
        epoch = first.Epoch; first.Dispose();
        var closing = idle.Retire("idle-A", true);
        Check(closing != null && closing.Epoch == epoch && idle.Owner == "idle-A" && !idle.TryEnter("standby-B", out other),
            "An idle chart retains its election lease while its SDK context closes");
        Check(idle.Retire("idle-A", true) == null && !idle.TryEnter("idle-A", out other) && !idle.TryEnter("standby-B", out other),
            "Repeated stops and callbacks cannot bypass idle SDK cleanup");
        closing.Dispose();
        Check(idle.TryEnter("standby-B", out other) && other.Epoch > epoch,
            "The standby can open a new SDK context after idle cleanup finishes");
        other.Dispose(); idle.Retire("standby-B");

        var contested = new MirrorPumpElection(); contested.Register("A"); contested.Register("B");
        int current = 0, peak = 0, acquired = 0;
        var start = new ManualResetEvent(false);
        var threads = new[] { "A", "B" }.Select(id => new Thread(delegate() {
            start.WaitOne();
            for (int n = 0; n < 2000; ++n)
            {
                MirrorPumpLease lease;
                if (!contested.TryEnter(id, out lease)) { Thread.Yield(); continue; }
                int entered = Interlocked.Increment(ref current);
                if (entered > peak) Interlocked.Exchange(ref peak, entered);
                Interlocked.Increment(ref acquired); Thread.SpinWait(10);
                Interlocked.Decrement(ref current); lease.Dispose();
            }
        })).ToArray();
        foreach (var thread in threads) thread.Start(); start.Set();
        foreach (var thread in threads) thread.Join(); start.Dispose();
        Check(acquired > 0 && current == 0 && peak == 1,
            "Contending host callbacks preserve exactly one active pump lease");
    }

    private static void LegacyJournalBatches()
    {
        // Immutable payloads emitted by the pre-native-instruction writer under
        // typed-journal-focused; this is a compatibility oracle, not new encoding.
        string[] payloads = { "AQM1:H4sIAAAAAAAEE2NkYGBgBGJ2IAYBJhDxHwpggox8QMGc1PTE5EqHgMSC1KIaRza4CEgRVBDIggKQASBjocCglIGBBch+wczAIKAOEwXSIHUA1mcpzYMAAAA=", "AQP1:AQZ2:H4sIAAAAAAAEE61TTW8TMRDF+dhNmlD1woFfgDiwmxIkBKrUCSSHQiOlSYQ4IY28Q2Kxawfb2zQRB1opiIgD5/xDfga73g2HHml98nw9z8x7hsdDobXS71SqJcbBmLjS0Ru0fH5aOYtuGidzaxevw9DwOSVogggtciWtRm4DpWfh807nRdh5GfbixRwvUjI2KCCFnDWZeFrWL5fLYNndVxyHH4fnEwf5TEhjUXJqsnX31mOJ4FoZ9dkGXCX5S93wuBNOSAuMxRqtUDIEv+jZ5P3+rJzWJmJNN9AumihiLlQF/61KEpRRUJUi/sHgKLMXMVmKbgXqfYotbuBwTIm6pGgq+BeypqhrMnz1H332tMaVYfBwj6kxovuBrI9VaskNWYNWP6NASLcc56rv/BEuSH/rQbsvTEaeJJ7NvIHGWbl6l+ftvJhmyFdQfU8r5/J3h6Vrj9A6R2MHC2FURNfgjTA1OZI3UrHgRVHD7TXf81QklHU2NL+OnoA/yEQjyGygnd9W2YpxNTTX0BpcCfvPqudWnjTEK5GkSW9GWX0nhUelo0+Xwg2Xk2K2NTi4SJWlIu9PlYE3JjRK7kn2S/LcQM1CHt/vyKE3deQ5yIN7gWTQmNDXlLJ/sPXB/0DaZOLeVhiD5j5QKLxVKvxOI1Q/1WIlZ+w38x8Uh7G/0CXARwsEAAA=" };
        foreach (string payload in payloads)
        {
            string directory = Path.Combine(Path.GetTempPath(), "aq-legacy-mirror-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(directory);
            try
            {
                string path = Path.Combine(directory, "orders.journal");
                string envelope = "7\t" + Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes(payload));
                string checksum;
                using (var hash = System.Security.Cryptography.SHA256.Create())
                    checksum = Convert.ToBase64String(hash.ComputeHash(System.Text.Encoding.UTF8.GetBytes(envelope)));
                File.WriteAllText(path, envelope + "\t" + checksum + "\n");
                using (var journal = new MirrorJournal(path))
                {
                    var engine = new MirrorEngine(journal, false);
                    Check(engine.Routes.Single().Key == "legacy@Paper|A" && engine.Routes.Single().NativeInstructions.Count == 0,
                        "Pre-native typed-v1 and packed binary-XML journal batches retain their original route and acquire no fabricated native instructions");
                }
            }
            finally { Directory.Delete(directory, true); }
        }
    }

    private static void MissingDurableSequence()
    {
        string directory = Path.Combine(Path.GetTempPath(), "aq-sequence-gap-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            string path = Path.Combine(directory, "orders.journal");
            using (var journal = new MirrorJournal(path))
                for (int i = 1; i <= 3; ++i)
                {
                    ((IMirrorRecordJournal)journal).AppendRecord(new MirrorRecord { Sequence = i });
                    AwaitDurable(journal);
                }
            string[] lines = File.ReadAllLines(path);
            Check(lines.Length == 3 && MirrorJournal.ReadSnapshot(path).TailSequence == 3,
                "Three individually checksummed journal envelopes replay in sequence");
            File.WriteAllLines(path, new[] { lines[0], lines[2] });
            bool rejected = false;
            try { using (var recovered = new MirrorJournal(path)) { } } catch (IOException) { rejected = true; }
            Check(rejected, "Recovery rejects a missing complete envelope even when the remaining checksums are correct");

            // First two physical envelopes from the MC 17 qualification account.
            // The v6 writer coalesced changes: [1,2] is followed by [5,6].
            File.WriteAllLines(path, new[] {
                "2\tQVFNMTpINHNJQUFBQUFBQUVBR05qWUdCZ0FtSkdJQVlCTVBzL0ZNQUVHYjJCTWdhSlNhYUpSa1ptaG9rV0ppYXBKaWxBZHFxcHBabFpza21TWllxbHNabURZNkNDYjJaUlVYNlJRbUJwWWs1bVdtWnlZa2xtZmw0TlVEd3cxTkZId2MzZng4Yy8zRFZJd1ZHQkNPTzBnR3FJTnhHb0dBcEFUb2U1R3loa1VNckF3QUtrWHpBek1BaW93eFF4TUlDVWdRbVFoMEVBeGVNd1FTcDczRWtCYUJHaGNDVEo0MDRncDBNQXFSNEhBRGRVamNiNkFRQUE=\tmjjT4pzuwlqUNQ4i+eM5Duq9FBcEyaM/f/jiMJqDszg=",
                "6\tQVFNMTpINHNJQUFBQUFBQUVBR05qWUdCZ0FtSldJQVlCRUp2eFB4VEFCQm05Z2FJR2lVbW1pVVpHWm9hSkZpWW1xU1lwUUhhcXFhV1pXYkpKa21XS3BiR1pnMk9nZ205bVVWRitrVUpnYVdKT1pscG1jbUpKWm41ZURWQThNTlRSUjhITjM4ZkhQOXcxU01GUmdRamp0SUJxaURjUnFCZ0tSSUcwVzM1T1RuNTVhcEZDU21aeGNuNWVYbXB5U1dvS0kwd0YwQ3VsREF3c1FPNExaZ1lHQVhXRU9NamJEQ0NDRFNxR0Vob3dRU3FIaHBNQzBESkNnVXRTYURnaGZFU1YwQUFBM1o4RUJpUUNBQUE9\t7KHyafnynpxV9M+iYh4FfVoixGKGpzv8AJGxdRG8LO8="
            });
            var legacy = MirrorJournal.ReadSnapshot(path);
            Check(legacy.TailSequence == 6 && legacy.Routes.Length == 2 && legacy.Commands.Length == 0,
                "Historical coalesced paper journals retain their verified state after the sequence-integrity upgrade");

            // A compacted journal can start at 41. It must still contain 42
            // between that first retained record and a durable tail of 43.
            string payload = MirrorBinary.Write(new long[] { 41, 43 }, new[] { new MirrorRecord(), new MirrorRecord() });
            string body = "43\t" + Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes(payload));
            using (var hash = System.Security.Cryptography.SHA256.Create())
                File.WriteAllText(path, body + "\t" + Convert.ToBase64String(hash.ComputeHash(System.Text.Encoding.UTF8.GetBytes(body))) + "\n");
            rejected = false;
            try { MirrorJournal.ReadSnapshot(path); } catch (IOException) { rejected = true; }
            Check(rejected, "A missing member inside the first retained batch also invalidates a snapshot");
        }
        finally { Directory.Delete(directory, true); }
    }

    private static void ActualContractIdentity()
    {
        DateTime expiry = new DateTime(2026, 12, 18);
        var source = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", expiry, 25, .01, 2);
        var follower = MirrorContractIdentity.Future("MNQZ26", "MNQ", "CME", "USD", expiry, 1, .25, 2);
        Check(source.Tick == .25 && source.PointValue == 2 && source.SameContract(follower) && source.Key == follower.Key,
            "Explicit dated metadata resolves vendor year-code aliases to the same actual contract and fractional SDK tick");
        Check(!source.SameContract(MirrorContractIdentity.Future("NQZ6", "NQ", "CME", "USD", expiry, 25, .01, 20)),
            "NQ and MNQ cannot be treated as the same contract just because their prices and ticks agree");
        Check(!source.SameContract(MirrorContractIdentity.Future("MNQH7", "MNQ", "CME", "USD", new DateTime(2027, 3, 19), 25, .01, 2)),
            "A contract rollover cannot silently retarget an existing dated trade");
        Check(!source.SameContract(MirrorContractIdentity.Future("MNQZ6", "MNQ", "OTHER", "USD", expiry, 25, .01, 2)),
            "Same symbol and expiry on another exchange do not borrow a contract binding");
        foreach (string alias in new[] { "MNQ", "MNQ.FRONT", "MNQZ7" })
        {
            bool rejected = false;
            try { MirrorContractIdentity.Future(alias, "MNQ", "CME", "USD", expiry, 25, .01, 2); }
            catch (InvalidOperationException) { rejected = true; }
            Check(rejected, "A moving alias or inconsistent contract code cannot substitute for verified dated metadata");
        }
        bool placeholder = false;
        try { MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", new DateTime(1899, 12, 30), 25, .01, 2); }
        catch (ArgumentException) { placeholder = true; }
        Check(placeholder, "The native mapping API's placeholder expiry cannot be used as contract identity");
    }

    private static void TypedBinaryRecovery()
    {
        var order = Order(); order.Tif = "GTD"; order.Expiry = Now.AddDays(1); order.BaseName = "base"; order.Group = "oco";
        order.Generation = 4; order.Revision = 37; order.StopTicks = 108000; order.LimitTicks = 108004;
        order.Exit = order.Withdrawn = order.SourceTifPending = true; order.Kind = MirrorKind.StopLimit;
        order.NativeKind = MirrorNativeKind.StopLoss;
        var policy = new CorrectionPolicy { Entries = true, Exits = true, EntryDelayMs = 3, ExitDelayMs = 7,
            MaximumAgeMs = 10007, MaximumDeviationTicks = 19, QuoteAgeMs = 811, CommandTimeoutMs = 6007 };
        var ticket = new MirrorTicket { Desired = order, Accepted = order, LeaderAccepted = order,
            LeaderKey = "leader", FollowerKey = "follower", Pending = "command", LeaderFilled = 3, FollowerFilled = 2,
            LeaderFillValue = 324001.75, FollowerFillValue = 216003.5, LeaderSequence = 13, FollowerSequence = 17,
            LeaderState = MirrorState.Rejected, FollowerState = MirrorState.Unknown, LeaderSeen = true, FollowerSeen = true,
            External = true, Closed = true, Correction = true, Replacements = 11, HistoricalFilled = 29, EntryCorrectionFilled = 7,
            ReplaceAfterCancel = true, PendingLeaderCancellation = true, JoinSuppressed = true, LeaderCancellationEligible = true, ChangedUtc = Now };
        ticket.LeaderFills.Add("leader", 3); ticket.LeaderValues.Add("leader", 324001.75);
        ticket.FollowerFills.Add("follower", 2); ticket.LeaderPhysicalTerms.Add("leader", order);
        ticket.LeaderFingerprints.Add("leader", "source-fingerprint"); ticket.FollowerFingerprints.Add("follower", "follower-fingerprint");
        ticket.LeaderEventUtc = Now.AddSeconds(5); ticket.LeaderOcoIds.Add("leader", "source-oco");
        ticket.FollowerOcoIds.Add("follower", "follower-oco"); ticket.FollowerPhysicalTerms.Add("follower", order);
        ticket.FollowerOcoWatermarks.Add("follower", 5);
        var nextPrice = order.Copy(); ++nextPrice.Revision; ++nextPrice.StopTicks;
        ticket.WorkingAmendments = new[] { order, nextPrice };
        var trade = new MirrorTrade { Key = "trade", Contract = order.Contract, LeaderNet = -3, FollowerNet = 2,
            External = true, AwaitingJoin = true, Skipped = true, Terminal = true, Detached = true, JoinApproved = true,
            Correcting = true, JoinAtUtc = Now.AddSeconds(2), JoinPolicy = policy.Copy(), ChangedUtc = Now.AddSeconds(3),
            ReferenceTicks = 108003.5, Policy = policy };
        var route = new MirrorRoute { Key = "route", Instance = "instance", Destination = "Paper|A", LastEpisode = 97,
            Paused = true, Disconnected = true, Disabled = true, Reason = "unicode \u2713", Policy = policy };
        route.SourceContext = new MirrorSourceContext { Profile = "Paper", Account = "Lead",
            Contract = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", new DateTime(2026, 12, 18), 25, .01, 2) };
        route.Tickets.Add(order.Key, ticket); route.Trades.Add("trade", trade);
        route.NativeInstructions.Add("StopLoss", new MirrorNativeDirective { Instance = "instance", Trade = "trade", Kind = MirrorNativeKind.StopLoss,
            Mode = MirrorNativeMode.PerPosition, Amount = 400, ChartPointValue = 20, Tick = .25, Revision = 19, Generation = 3, Wanted = false });
        route.NativeInstructions.Add("SessionExit", new MirrorNativeDirective { Instance = "instance", Trade = "trade", Kind = MirrorNativeKind.SessionExit,
            Mode = MirrorNativeMode.PerContract, Amount = 0, ChartPointValue = 20, Tick = .25, Revision = 1 });
        var record = new MirrorRecord { Delta = true, Sequence = 123, Route = route, RemovedTickets = new[] { "old order" },
            RemovedTrades = new[] { "old trade" }, CompletedCommand = "completed", Command = new MirrorCommand {
                Id = "command", Route = route.Key, OrderKey = order.Key, BrokerKey = "physical", Action = MirrorAction.Modify,
                Order = order, AtUtc = Now.AddSeconds(4), Correction = true, Taken = true, Failure = "uncertain", DurableSequence = 101,
                CandidateKeys = new[] { "Paper|A|31", "Paper|A|32" } } };
        string packed = MirrorBinary.Write(new long[] { 7, 8 }, new[] { record, new MirrorRecord { Sequence = 124 } });
        var restored = MirrorBinary.Read(packed);
        Check(restored.Sequences.SequenceEqual(new long[] { 7, 8 }) && MirrorCodec.Write(record) == MirrorCodec.Write(restored.Records[0]),
            "Typed recovery preserves every populated contract field against the independent DataContract JSON reference");
        var recoveredTicket = restored.Records[0].Route.Tickets.Values.Single();
        Check(ReferenceEquals(recoveredTicket.Desired, recoveredTicket.Accepted) &&
            ReferenceEquals(recoveredTicket.Desired, restored.Records[0].Command.Order) &&
            ReferenceEquals(recoveredTicket.Desired, recoveredTicket.LeaderPhysicalTerms["leader"]),
            "Typed batches preserve shared immutable order definitions instead of multiplying active order memory");
        Check(restored.Records[1].Route == null && restored.Records[1].RemovedTickets == null,
            "Typed recovery distinguishes absent fields from empty collections");
        bool bounded = false;
        try { MirrorBinary.Write(new long[257], new MirrorRecord[257]); } catch (ArgumentException) { bounded = true; }
        Check(bounded, "Typed batches retain their 256-record admission bound");
        foreach (int mode in new[] { 0, 1, 2 })
        {
            byte[] raw;
            using (var input = new MemoryStream(Convert.FromBase64String(packed.Substring(5))))
            using (var gzip = new System.IO.Compression.GZipStream(input, System.IO.Compression.CompressionMode.Decompress))
            using (var output = new MemoryStream()) { gzip.CopyTo(output); raw = output.ToArray(); }
            if (mode == 0) raw[0] = 99;
            if (mode == 1) Array.Resize(ref raw, raw.Length + 1);
            if (mode == 2) Array.Resize(ref raw, raw.Length - 1);
            string invalid;
            using (var output = new MemoryStream())
            {
                using (var gzip = new System.IO.Compression.GZipStream(output, System.IO.Compression.CompressionLevel.Fastest, true)) gzip.Write(raw, 0, raw.Length);
                invalid = "AQM1:" + Convert.ToBase64String(output.ToArray());
            }
            bool rejected = false;
            try { MirrorBinary.Read(invalid); } catch (IOException) { rejected = true; }
            Check(rejected, "Unknown versions, trailing data and truncated typed records reject before recovery");
        }
    }

    private static void PlatformSourceTif()
    {
        var fixture = new Fixture(); var order = Order(); order.Tif = "PLATFORM"; order.SourceTifPending = true;
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order));
        Check(fixture.Dispatch().Length == 0, "An unresolved platform TIF cannot authorize a follower order even after a source notification");
        fixture = new Fixture(); fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
        fixture.Engine.ResolveSourceTif(order.Key, "GTC", null);
        var accepted = order.Copy(); accepted.Tif = "GTC"; accepted.SourceTifPending = false;
        fixture.Engine.ObserveLeader(Leader(accepted));
        var command = fixture.Dispatch().Single();
        Check(command.Order.Tif == "GTC" && !command.Order.SourceTifPending,
            "First accepted platform TIF is frozen durably before dispatch rather than guessed as DAY");
        fixture.Acknowledge(command, "follower");
        var manualTif = accepted.Copy(); manualTif.Tif = "DAY";
        fixture.Engine.ResolveSourceTif(order.Key, "DAY", null);
        fixture.Engine.ObserveLeader(Leader(manualTif, 0, 2));
        Check(fixture.Route.Trades.Values.Single().External && fixture.Dispatch().Length == 0,
            "Resolving defaults again cannot adopt a later unmatched manual TIF edit");
        fixture = new Fixture(); fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
        foreach (DateTime? missing in new DateTime?[] { null, DateTime.MinValue })
        {
            bool invalid = false;
            try { fixture.Engine.ResolveSourceTif(order.Key, "GTD", missing); } catch (ArgumentException) { invalid = true; }
            Check(invalid && fixture.Route.Tickets.Values.Single().Desired.SourceTifPending && fixture.Dispatch().Length == 0,
                "A missing or default GTD expiry cannot resolve an authored order or authorize a command");
        }
        DateTime expiry = Now.AddDays(1);
        fixture.Engine.ResolveSourceTif(order.Key, "GTD", expiry);
        accepted.Tif = "GTD"; accepted.Expiry = expiry;
        fixture.Engine.ObserveLeader(Leader(accepted));
        var dated = fixture.Dispatch().Single();
        Check(dated.Order.Tif == "GTD" && dated.Order.Expiry == expiry && !dated.Order.SourceTifPending,
            "The first accepted GTD expiry reaches the exact follower command");
        var reopened = new MirrorEngine(fixture.Journal, false);
        Check(reopened.Routes.Single().Tickets.Values.Single().Desired.Expiry == expiry &&
            reopened.Commands.Single().Order.Expiry == expiry, "The accepted and submitted GTD date survives journal replay");
    }

    private static void BasicLifecycle()
    {
        foreach (MirrorKind kind in Enum.GetValues(typeof(MirrorKind)))
        {
            var fixture = new Fixture();
            var order = Order(); order.Kind = kind; order.StopTicks = 108080; order.LimitTicks = 108090;
            fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
            Check(fixture.Dispatch().Length == 0, "An authored request waits for leader acceptance");
            fixture.Engine.ObserveLeader(Leader(order));
            var command = fixture.Dispatch().Single();
            Check(command.Order.Kind == kind && command.Order.Quantity == 4, "The complete entry definition is mirrored");
            fixture.Acknowledge(command, "follower1");
            Check(fixture.Route.Status == "Synchronized", "Acknowledged matching orders synchronize");
            Check(fixture.Dispatch().Length == 0, "Repeated callbacks cannot duplicate an entry");
            var revision = order.Copy(); revision.Revision = 2; revision.Quantity = 3; revision.StopTicks += 4;
            fixture.Engine.CommitFrame("VWAP", new[] { revision }, Now.AddSeconds(2));
            Check(fixture.Dispatch().Length == 0, "A revision waits for the corresponding leader update");
            fixture.Engine.ObserveLeader(Leader(revision, 0, 2));
            var modify = fixture.Dispatch().Single();
            Check(modify.Action == MirrorAction.Modify && modify.Order.Quantity == 3, "The acknowledged revision modifies the mapped order");
            fixture.Acknowledge(modify, "follower1");
            fixture.Engine.CommitFrame("VWAP", new MirrorOrder[0], Now.AddSeconds(3));
            var cancel = fixture.Dispatch().Single();
            Check(cancel.Action == MirrorAction.Cancel, "A complete frame withdraws an omitted working order");
            fixture.Acknowledge(cancel, "follower1", 0, MirrorState.Cancelled);
            Check(fixture.Dispatch().Length == 0, "A canceled order never gets resubmitted");
        }
    }

    private static void ConsecutivePriceRevisions()
    {
        var fixture = new Fixture();
        var order = Order(); order.Kind = MirrorKind.Stop; order.StopTicks = 100;
        fixture.Engine.CommitFrame(order.Instance, new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order));
        fixture.Acknowledge(fixture.Dispatch().Single(), "f");
        foreach (int price in new[] { 101, 102, 100 })
        {
            ++order.Revision; order.StopTicks = price;
            fixture.Engine.CommitFrame(order.Instance, new[] { order }, Now);
            fixture.Engine.ObserveLeader(Leader(order, 0, order.Revision));
        }
        Check(fixture.Route.OrderStatus != "Synchronized", "Returning to the first price cannot hide intermediate amendments");
        var frozen = fixture.Route.Tickets[order.Key].Copy();
        foreach (int price in new[] { 101, 102, 100 })
        {
            var cmd = fixture.Dispatch().Single();
            Check(cmd.Action == MirrorAction.Modify && cmd.Order.StopTicks == price &&
                fixture.Engine.Dispatchable(cmd.Id, Now), "Send each confirmed price to the same working physical order in order");
            fixture.Acknowledge(cmd, "f", sequence: cmd.Order.Revision + 10);
        }
        Check(frozen.WorkingAmendments.Length == 3 && fixture.Dispatch().Length == 0 && fixture.Route.OrderStatus == "Synchronized",
            "Immutable snapshots retain unacknowledged prices; synchronization requires all three acknowledgements");
        ++order.Revision; order.StopTicks = 103;
        fixture.Engine.CommitFrame(order.Instance, new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order, 0, order.Revision));
        fixture.Engine.Tick(Now); fixture.Journal.Flush();
        fixture.Engine.CommitFrame(order.Instance, new MirrorOrder[0], Now);
        Check(fixture.Engine.Ready(Now, 10).Length == 0, "A withdrawal supersedes a durable unsent amendment");
        Check(fixture.Dispatch().Single().Action == MirrorAction.Cancel, "A superseded amendment leaves the working order eligible for cancellation");
    }

    private static void AmendmentsBeforeFirstFollowerAcknowledgement()
    {
        var f = new Fixture();
        var order = Order(); order.Kind = MirrorKind.Stop; order.StopTicks = 100;
        f.Engine.CommitFrame(order.Instance, new[] {order}, Now);
        f.Engine.ObserveLeader(Leader(order));
        var placement = f.Dispatch().Single();
        f.Engine.Sent(placement.Id, "f");
        foreach (int price in new[] {101, 102, 100})
        {
            order.StopTicks = price; ++order.Revision;
            f.Engine.CommitFrame(order.Instance, new[] {order}, Now);
            f.Engine.ObserveLeader(Leader(order, 0, order.Revision));
        }
        Check(f.Dispatch().Length == 0, "Wait for the returned physical order's first acknowledgement");
        f.Engine.ObserveFollower(f.Route.Key, order.Key, new MirrorObservation { BrokerKey = "f", Terms = placement.Order,
            State = MirrorState.Working, Sequence = 1, AtUtc = Now });
        foreach (int price in new[] {101, 102, 100})
        {
            var edit = f.Dispatch().Single();
            Check(edit.Action == MirrorAction.Modify && edit.BrokerKey == "f" && edit.Order.StopTicks == price,
                "An SDK submission awaiting first acknowledgement retains every confirmed leader price");
            f.Acknowledge(edit, "f", sequence: edit.Order.Revision);
        }
        Check(f.Dispatch().Length == 0 && f.Route.OrderStatus == "Synchronized", "All pre-acknowledgement edits settled");
    }

    private static void ConsecutiveWorkingQuantitiesAndTifs()
    {
        var f = new Fixture(); var order = Order(); order.Kind = MirrorKind.Limit; order.LimitTicks = 100;
        f.Engine.CommitFrame(order.Instance, new[] {order}, Now);
        f.Engine.ObserveLeader(Leader(order));
        f.Acknowledge(f.Dispatch().Single(), "f");
        var expected = new List<MirrorOrder>();
        foreach (int size in new[] {2, 3, 4})
        {
            ++order.Revision; order.Quantity = size; order.Tif = size == 3 ? "GTC" : "DAY";
            expected.Add(order.Copy());
            f.Engine.CommitFrame(order.Instance, new[] {order}, Now);
            f.Engine.ObserveLeader(Leader(order, 0, order.Revision));
        }
        string physical = "f";
        foreach (var terms in expected)
        {
            var edit = f.Dispatch().Single();
            Check(edit.Action == MirrorAction.Modify && edit.BrokerKey == physical &&
                edit.Order.SameTerms(terms) && f.Engine.Dispatchable(edit.Id, Now),
                "Each confirmed working quantity and TIF must reach the same mapped order in source order");
            if (terms.Quantity == 2)
            {
                f.Engine.ReplaceUnsupportedModification(edit.Id, Now);
                var cancel = f.Dispatch().Single();
                Check(cancel.Action == MirrorAction.Cancel && cancel.BrokerKey == physical && f.Dispatch().Length == 0,
                    "Cancellation is acknowledged before replacing a queued working revision");
                f.Acknowledge(cancel, physical, state: MirrorState.Cancelled, sequence: 2);
                edit = f.Dispatch().Single();
                Check(edit.Action == MirrorAction.Place && edit.Order.SameTerms(terms) && f.Engine.Dispatchable(edit.Id, Now),
                    "A replacement places the earliest confirmed terms even when newer quantities are queued");
                physical = "replacement";
            }
            f.Acknowledge(edit, physical, sequence: edit.Order.Revision + 2);
        }
        Check(f.Dispatch().Length == 0 && f.Route.OrderStatus == "Synchronized", "All working terms have been acknowledged");
    }

    private static void AmendmentDurabilityAfterLegacyRecovery()
    {
        var journal = new MemoryJournal();
        journal.Append(MirrorCodec.Write(new MirrorRecord { Sequence = 500 })); journal.Flush();
        var engine = new MirrorEngine(journal, false);
        var route = engine.Register("VWAP", "Paper|A", new CorrectionPolicy());
        var order = Order(); order.Kind = MirrorKind.Stop; order.StopTicks = 100;
        engine.CommitFrame(order.Instance, new[] { order }, Now); engine.ObserveLeader(Leader(order));
        engine.Tick(Now); journal.Flush(); var entry = engine.Ready(Now, 1).Single();
        engine.Sent(entry.Id, "f");
        engine.ObserveFollower(route.Key, order.Key, new MirrorObservation { BrokerKey = "f", Terms = order.Copy(),
            State = MirrorState.Working, AtUtc = Now, Sequence = 2 });
        ++order.Revision; ++order.StopTicks;
        engine.CommitFrame(order.Instance, new[] { order }, Now); engine.ObserveLeader(Leader(order, 0, 3));
        engine.Tick(Now);
        Check(engine.Ready(Now, 1).Length == 0, "An amendment cannot run before its writer receipt is durable");
        journal.Flush(); var amendment = engine.Ready(Now, 1).Single();
        Check(amendment.DurableSequence == journal.Records.Count && amendment.DurableSequence < 500 &&
            engine.Dispatchable(amendment.Id, Now), "A legacy reducer ordinal cannot withhold an already-durable amendment");
    }

    private static void NativeIdentityAttribution()
    {
        string first = Guid.NewGuid().ToString("N"), second = Guid.NewGuid().ToString("N");
        var registry = new MirrorSourceIdentityRegistry(3);
        var source = new MirrorSourceIdentity { Profile = "Paper", Account = "A", Workspace = "Qualification", ChartId = 120, StrategyId = "120" };
        var order = Order(instance: first); order.Trade = "1";
        string wire = MirrorWireIdentity.For(order);
        Check(registry.Owner(source, false) == null, "An unknown native identity cannot claim a strategy by its display name");
        Check(!registry.BindAuthored(source, wire, true, MirrorState.Working, order, order), "Manual creation cannot bootstrap ownership even with an exact wire name");
        Check(!registry.BindAuthored(source, wire, false, MirrorState.Pending, order, order), "A pending source submission is insufficient ownership evidence");
        Check(!registry.BindAuthored(source, wire, false, MirrorState.Rejected, order, order), "A rejected source submission is insufficient ownership evidence");
        var edited = order.Copy(); edited.Quantity++;
        Check(!registry.BindAuthored(source, wire, false, MirrorState.Working, order, edited), "An unmatched manual edit cannot establish an accepted strategy identity");
        Check(!registry.BindAuthored(source, "Long", false, MirrorState.Working, order, order), "A shared class or base order name cannot establish ownership");
        Check(registry.BindAuthored(source, wire, false, MirrorState.Filled, order, order) && registry.Owner(source, false) == first,
            "An exactly matched, uniquely tagged filled source order establishes its activation owner");
        Check(registry.Owner(source, true) == null, "Manual orders remain excluded after that native identity is known");
        var otherAccount = new MirrorSourceIdentity { Profile = "Paper", Account = "B", Workspace = "Qualification", ChartId = 120, StrategyId = "120" };
        Check(registry.Owner(otherAccount, false) == null, "The same integer in a different account cannot borrow attribution");
        var otherWorkspace = new MirrorSourceIdentity { Profile = "Paper", Account = "A", Workspace = "Other", ChartId = 120, StrategyId = "120" };
        Check(registry.Owner(otherWorkspace, false) == null, "The same integer in a different workspace cannot borrow attribution");
        var otherSource = new MirrorSourceIdentity { Profile = "Paper", Account = "A", Workspace = "Qualification", ChartId = 121, StrategyId = "121" };
        var other = order.Copy(); other.Instance = second;
        Check(registry.BindAuthored(otherSource, MirrorWireIdentity.For(other), false, MirrorState.Working, other, other) && registry.Owner(source, false) == first,
            "Overlapping instances with the same order/class names retain separate activation owners");
        bool collision = false;
        try { registry.BindAuthored(source, MirrorWireIdentity.For(other), false, MirrorState.Working, other, other); }
        catch (InvalidOperationException) { collision = true; }
        bool ambiguousOwner = false;
        try { registry.Owner(source, false); } catch (InvalidOperationException) { ambiguousOwner = true; }
        Check(collision && ambiguousOwner, "Conflicting claims poison native ownership instead of leaving the first registrant able to claim either strategy's children");
        bool cannotReassert = false;
        try { registry.BindAuthored(source, wire, false, MirrorState.Working, order, order); }
        catch (InvalidOperationException) { cannotReassert = true; }
        Check(cannotReassert && registry.Owner(source, true) == null,
            "Reasserting the first claim cannot erase native ambiguity, while unrelated manual orders remain excluded");
        var restarted = new MirrorSourceIdentity { Profile = "Paper", Account = "A", Workspace = "Qualification", ChartId = 122, StrategyId = "122" };
        Check(registry.Owner(restarted, false) == null && registry.BindAuthored(restarted, wire, false, MirrorState.Working, order, order),
            "A new activation needs fresh authored proof even for a persisted strategy instance");
        bool capacity = false;
        try { registry.BindAuthored(otherAccount, wire, false, MirrorState.Working, order, order); }
        catch (InvalidOperationException) { capacity = true; }
        Check(capacity && registry.Count == 3, "Attribution capacity fails closed without evicting live identity evidence");
    }

    private static void InstalledChartPriceGrid()
    {
        Check(MirrorPrices.ChartTick(25, 100) == .25,
            "Installed host NQ chart settings resolve to quarter-point ticks, not 2500 points");
        Check(MirrorPrices.ChartTick(1, 32) == .03125,
            "Chart scale denominators support fractional instrument ticks");
        foreach (double scale in new[] { 0.0, -100, double.NaN, double.PositiveInfinity })
        {
            bool rejected = false;
            try { MirrorPrices.ChartTick(25, scale); } catch (ArgumentException) { rejected = true; }
            Check(rejected, "Invalid chart scale cannot produce a tradable tick grid");
        }
    }

    private static void SeparateSyncMeasurements()
    {
        var fixture = new Fixture(); var order = Order();
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now); fixture.Engine.ObserveLeader(Leader(order));
        var command = fixture.Dispatch().Single();
        Check(fixture.Route.OrderStatus == "Awaiting acknowledgement" && fixture.Route.ExposureStatus == "Equal",
            "Equal current exposure does not conceal an unacknowledged order");
        fixture.Acknowledge(command, "physical", 0);
        fixture.Engine.ObserveLeader(Leader(order, 2, 2));
        Check(fixture.Route.OrderStatus == "Synchronized" && fixture.Route.ExposureStatus == "Exposure differs",
            "Matching working orders do not conceal different attributed fills");
        fixture.Engine.ObserveFollower(fixture.Route.Key, order.Key, new MirrorObservation { BrokerKey = "physical", Terms = order.Copy(),
            Filled = 2, State = MirrorState.Working, Sequence = 2, AtUtc = Now, AverageTicks = 108081 });
        Check(fixture.Route.ExposureStatus == "Equal", "Matched fills restore the separate exposure measurement");
        fixture.Engine.Connection(fixture.Route.Destination, false);
        Check(fixture.Route.OrderStatus.Contains("unverified") && fixture.Route.ExposureStatus.Contains("unverified"),
            "Disconnected observations cannot display either measurement as current and synchronized");
    }

    private static void DetachedOrderMeasurements()
    {
        var fixture = new Fixture(); var order = Order(); order.Kind = MirrorKind.Stop; order.StopTicks = 108000;
        fixture.Engine.CommitFrame(order.Instance, new[] { order }, Now); fixture.Engine.ObserveLeader(Leader(order));
        fixture.Acknowledge(fixture.Dispatch().Single(), "retained-stop");
        var revised = order.Copy(); ++revised.Revision; ++revised.StopTicks;
        fixture.Engine.CommitFrame(order.Instance, new[] { revised }, Now.AddSeconds(1));
        fixture.Engine.External(fixture.Route, order.Instance + "/" + order.Trade, "Manual source intervention");
        fixture.Engine.DetachTrade(fixture.Route.Key, order.Instance + "/" + order.Trade);
        Check(fixture.Route.OrderStatus == "Detached orders retained" && fixture.Route.Status == "Detached orders retained",
            "Detached working orders stay visible without being reported as a managed-order mismatch");
        fixture.Engine.ObserveFollower(fixture.Route.Key, order.Key, new MirrorObservation {
            BrokerKey = "retained-stop", Terms = order.Copy(), State = MirrorState.Cancelled,
            Sequence = 2, AtUtc = Now.AddSeconds(2) });
        Check(fixture.Route.OrderStatus == "Synchronized" && fixture.Route.ExposureStatus == "Equal",
            "Terminal detached physical orders do not leave a permanent false Orders differ status");
        var active = Order("fresh-stop"); active.Trade = "trade2"; active.Kind = MirrorKind.Stop; active.StopTicks = 108002;
        fixture.Engine.CommitFrame(active.Instance, new[] { active }, Now.AddSeconds(3)); fixture.Engine.ObserveLeader(Leader(active));
        Check(fixture.Route.OrderStatus == "Orders differ",
            "Ignoring detached history does not hide an unmatched active strategy order");
    }

    private static void NoProtectionAndDurability()
    {
        var fixture = new Fixture(); var order = Order();
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order, 4));
        fixture.Engine.Tick(Now);
        Check(fixture.Engine.Ready(Now, 10).Length == 0, "An order cannot transmit before its intent is durable");
        fixture.Journal.Flush();
        var command = fixture.Engine.Ready(Now, 10).Single();
        fixture.Acknowledge(command, "entry", 4, MirrorState.Filled);
        Check(fixture.Dispatch().Length == 0 && fixture.Route.Tickets.Count == 1,
            "A position with no authored TP/SL creates zero protective orders");
        fixture.Engine.ObserveLeader(Leader(order, 4));
        Check(fixture.Route.Trades.Values.Single().LeaderNet == 4, "A duplicate leader fill is allocated once");
        Check(fixture.Route.Trades.Values.Single().FollowerNet == 4, "The follower position comes from mapped fills");
    }

    private static void ObservationOnlyRouting()
    {
        var f = new Fixture(); var order = Order();
        order.Kind = MirrorKind.Limit; order.LimitTicks = 104000;
        var broker = new Broker(); bool enabled = false;
        var dispatcher = new MirrorDispatcher(f.Engine, broker, null, route => enabled);
        f.Engine.CommitFrame(order.Instance, new[] { order }, Now);
        f.Engine.ObserveLeader(Leader(order));
        dispatcher.Pump(Now);
        Check(!f.Engine.Commands.Any() && !broker.Calls.Any(), "A preview working order creates no durable outbound command");
        f.Engine.CommitFrame(order.Instance, new MirrorOrder[0], Now.AddSeconds(1));
        var cancel = Leader(order, 0, 2); cancel.State = MirrorState.Cancelled;
        f.Engine.ObserveLeader(cancel); dispatcher.Pump(Now.AddSeconds(2));
        Check(!f.Engine.Commands.Any() && f.Route.Tickets[order.Key].Closed, "A withdrawn preview order settles without follower work");

        var missed = Order("new entry"); missed.Trade = "other";
        f.Engine.CommitFrame(missed.Instance, new[] { missed }, Now.AddSeconds(3));
        f.Engine.ObserveLeader(Leader(missed, missed.Quantity));
        dispatcher.Pump(Now.AddSeconds(4)); f.Journal.Flush();
        enabled = true; dispatcher.Pump(Now.AddSeconds(5));
        Check(f.Route.Trades[missed.TradeKey].AwaitingJoin && !f.Engine.Commands.Any() && !broker.Calls.Any(),
            "Enabling a previewed route cannot implicitly join an already filled leader entry");

        var active = new Fixture(); active.Engine.CommitFrame(order.Instance, new[] { order }, Now);
        active.Engine.ObserveLeader(Leader(order)); active.Engine.Tick(Now);
        Check(active.Engine.Commands.Count() == 1, "Fixture prepares an unsent command");
        active.Engine.Tick(Now, route => false);
        Check(!active.Engine.Commands.Any() && active.Route.Tickets[order.Key].Pending == null,
            "Turning off transmission retires only the still-owned unsent command");
        var inFlight = active.Dispatch().Single();
        active.Engine.Tick(Now, route => false);
        Check(active.Engine.Commands.Single().Id == inFlight.Id, "Turning off transmission retains an in-flight command");
        active.Acknowledge(inFlight, "late-preview-receipt", 4, MirrorState.Filled);
        Check(!active.Engine.Commands.Any() && active.Route.Trades[order.TradeKey].FollowerNet == 4,
            "The actual late receipt still reconciles on the observed follower");
    }

    private static void GtdCancellationNeedsCause()
    {
        var fixture = new Fixture();
        var order = Order();
        order.Kind = MirrorKind.Limit;
        order.LimitTicks = 108081;
        order.Tif = "GTD";
        DateTime expiry = Now.AddMinutes(2);
        order.Expiry = expiry;
        fixture.Engine.CommitFrame(order.Instance, new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order));
        fixture.Acknowledge(fixture.Dispatch().Single(), "working-gtd");

        var cancellation = Leader(order, 0, 2);
        cancellation.State = MirrorState.Cancelled;
        cancellation.AtUtc = expiry;
        fixture.Engine.ObserveLeader(cancellation);

        Check(fixture.Route.Trades[order.TradeKey].External,
            "An unclassified GTD cancellation at its exact deadline still requires review");
        Check(fixture.Dispatch(expiry).Length == 0 && !fixture.Engine.Commands.Any() &&
            fixture.Route.Tickets[order.Key].FollowerState == MirrorState.Working,
            "A matching expiry timestamp alone cannot cancel or replace the follower's working order");
    }

    private static void ManualActions()
    {
        foreach (bool cancelled in new[] { false, true })
        {
            var fixture = new Fixture(); var order = Order();
            fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
            fixture.Engine.ObserveLeader(Leader(order));
            fixture.Acknowledge(fixture.Dispatch().Single(), "entry");
            var manual = Leader(order, 0, 2);
            if (cancelled) manual.State = MirrorState.Cancelled;
            else manual.Terms.LimitTicks = 123;
            fixture.Engine.ObserveLeader(manual);
            Check(fixture.Route.Trades.Values.Single().External, "An unmatched edit/cancellation is external intervention");
            Check(fixture.Dispatch().Length == 0, "Excluded leader intervention cannot change follower orders");
        }
        var close = new Fixture(); var entry = Order();
        close.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        close.Engine.ObserveLeader(Leader(entry, 4));
        close.Acknowledge(close.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        close.Engine.External(close.Route, "VWAP/trade1", "Manual leader Close Position");
        Check(close.Dispatch().Length == 0 && close.Route.Trades.Values.Single().FollowerNet == 4,
            "A manual leader close retains the follower's attributed position");
        var missed = new Fixture();
        missed.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        missed.Engine.External(missed.Route, entry.TradeKey, "Leader intervention before follower submission");
        missed.Engine.ObserveLeader(Leader(entry, 4));
        Check(missed.Route.Trades[entry.TradeKey].AwaitingJoin && missed.Dispatch().Length == 0,
            "A strategy entry filled during intervention retains an explicit missed-entry choice");
    }

    private static void OverlappingTrades()
    {
        var fixture = new Fixture("A");
        var second = fixture.Engine.Register("B", "Paper|SIM002", new CorrectionPolicy());
        var a = Order("entry", "A", 1, 4); var b = Order("entry", "B", -1, 2);
        fixture.Engine.CommitFrame("A", new[] { a }, Now);
        fixture.Engine.CommitFrame("B", new[] { b }, Now);
        fixture.Engine.ObserveLeader(Leader(a, 4)); fixture.Engine.ObserveLeader(Leader(b, 2));
        var account = fixture.Engine.AccountExposures(false).Single();
        Check(account.Net == 0 && account.Routes.Count == 2, "A shared account starts flat before follower acknowledgements");
        foreach (var command in fixture.Dispatch()) fixture.Acknowledge(command, command.Route, command.Order.Quantity, MirrorState.Filled);
        Check(fixture.Route.Trades.Values.Single().FollowerNet == 4 && second.Trades.Values.Single().FollowerNet == -2,
            "Opposing strategies retain separate signed positions on the same follower");
        fixture.Engine.ReconcileAccount("Paper|SIM002", a.Contract, 2, Now);
        Check(account.Net == 2 && ReferenceEquals(account, fixture.Engine.AccountExposures(false).Single()),
            "Mapped opposing fills update the existing account total without rescanning retained trades");
        Check(!fixture.Route.Paused && !second.Paused, "The net account matches the combined strategy ledger");
        var exit = Order("close", "A", -1, 4); exit.Exit = true;
        fixture.Engine.CommitFrame("A", new[] { exit }, Now.AddSeconds(2));
        fixture.Engine.ObserveLeader(Leader(exit));
        var sell = fixture.Dispatch().Single();
        Check(sell.Order.Quantity == 4, "A's close is not clipped to the account net of two");
        fixture.Acknowledge(sell, "closeA", 4, MirrorState.Filled);
        Check(account.Net == -2 && fixture.Engine.AccountExposures(true).Single().Net == -2,
            "A closes its own four while the incremental account total agrees with a fresh full ledger reconciliation");
        fixture.Engine.ReconcileAccount("Paper|SIM002", a.Contract, -2, Now.AddSeconds(3));
        Check(second.Trades.Values.Single().FollowerNet == -2 && !second.Paused, "B remains short after A closes");
        fixture.Engine.ReconcileAccount("Paper|SIM002", a.Contract, 0, Now.AddSeconds(4));
        fixture.Engine.ReconcileAccount("Paper|SIM002", a.Contract, 0, Now.AddSeconds(7));
        int persisted = fixture.Journal.Records.Count;
        for (int poll = 0; poll < 100; ++poll)
            fixture.Engine.ReconcileAccount("Paper|SIM002", a.Contract, 0, Now.AddSeconds(8 + poll));
        Check(fixture.Route.Paused && second.Paused && persisted == fixture.Journal.Records.Count,
            "A persistent account discrepancy isolates all affected ledgers without writing the same pause on every timer poll");
        bool refused = false;
        try { fixture.Engine.Resume(fixture.Route.Key); }
        catch (InvalidOperationException) { refused = true; }
        Check(refused && fixture.Route.Paused, "Resume cannot bypass a known physical account discrepancy between SDK polls");
        fixture.Engine.ReconcileAccount("Paper|SIM002", a.Contract, -2, Now.AddSeconds(109));
        fixture.Engine.Resume(fixture.Route.Key);
        Check(!fixture.Route.Paused && second.Paused, "After the observed net reconciles, explicit resume affects only the selected route");
    }

    private static void NovemberIncident()
    {
        // Time offsets preserve the supplied Order and Position Tracker export.
        // The historical manual-display entry is assumed to be explicitly
        // attributed. The export alone cannot prove its ownership.
        foreach (string mode in new[] { "permitted", "cancel first", "first sighting", "disabled", "outside deviation", "expired",
            "manual close", "stop only", "changed stop", "unexpected cancellation fill", "different OCO" })
        {
            var fixture = new Fixture(); var entry = Order(); entry.Tif = "GTC";
            fixture.Route.Policy.Exits = mode != "disabled";
            fixture.Route.Policy.ExitDelayMs = 1000;
            fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now.AddMilliseconds(154));
            var entered = Leader(entry, 4); entered.BrokerKey = "Paper|SIM001|5";
            entered.AtUtc = Now.AddMilliseconds(1227); entered.AverageTicks = 108081;
            fixture.Engine.ObserveLeader(entered);
            // The new router waits for attributable source acceptance. Seed
            // the original already-open follower ledger before replaying exits.
            var open = fixture.Dispatch(entered.AtUtc).Single();
            fixture.Engine.Sent(open.Id, "Paper|SIM002|4");
            fixture.Engine.ObserveFollower(fixture.Route.Key, entry.Key, new MirrorObservation {
                Terms = open.Order.Copy(), BrokerKey = "Paper|SIM002|4", State = MirrorState.Filled, Filled = 4,
                AverageTicks = 108081, Sequence = 2, AtUtc = Now.AddMilliseconds(1106) });
            var tp = Order("Long TP", "VWAP", -1, 4); tp.Exit = true; tp.Kind = MirrorKind.Limit;
            tp.LimitTicks = 108176; tp.Tif = "GTC"; tp.Group = "exit-pair";
            // The strategy requests its open quantity on both legs. The export
            // gives only the terminal stop quantity and no intermediate updates.
            var sl = Order("Long SL", "VWAP", -1, 4); sl.Exit = true; sl.Kind = MirrorKind.Stop;
            sl.StopTicks = 107887; sl.Tif = "GTC"; sl.Group = tp.Group;
            if (mode == "stop only")
            {
                sl.Group = null;
                fixture.Engine.CommitFrame("VWAP", new[] { sl }, Now.AddMilliseconds(60094));
                var acceptedStop = Leader(sl, 0, 3); acceptedStop.BrokerKey = "Paper|SIM001|7";
                acceptedStop.AtUtc = Now.AddMilliseconds(61000);
                fixture.Engine.ObserveLeader(acceptedStop);
                var stopCopy = fixture.Dispatch(acceptedStop.AtUtc).Single();
                Check(!stopCopy.Correction && stopCopy.Order.Kind == MirrorKind.Stop && stopCopy.Order.Quantity == 4,
                    "An authored stop alone produces only the mapped four-contract stop");
                fixture.Acknowledge(stopCopy, "Paper|SIM002|stop");
                var atTargetPrice = Now.AddMilliseconds(80854);
                fixture.Engine.Quote("Paper", sl.Contract, new MirrorQuote { BidTicks = 108176, AskTicks = 108177, AtUtc = atTargetPrice });
                Check(fixture.Dispatch(atTargetPrice).Length == 0 && !fixture.Route.Tickets.ContainsKey(tp.Key),
                    "A price at the historical target cannot create an unauthored target or correction");
                continue;
            }
            if (mode == "first sighting") { sl.SourceTifPending = true; sl.Tif = "PLATFORM"; }
            fixture.Engine.CommitFrame("VWAP", new[] { tp, sl }, Now.AddMilliseconds(60094));
            if (mode == "manual close")
            {
                var manualTime = Now.AddMilliseconds(80854);
                fixture.Engine.External(fixture.Route, entry.TradeKey, "Manual leader Close Position");
                fixture.Engine.CommitFrame("VWAP", new MirrorOrder[0], manualTime);
                var afterManual = manualTime.AddMilliseconds(2000);
                fixture.Engine.Quote("Paper", tp.Contract, new MirrorQuote { BidTicks = 108176, AskTicks = 108177, AtUtc = afterManual });
                var retained = fixture.Route.Trades[entry.TradeKey];
                Check(fixture.Dispatch(afterManual).Length == 0 && retained.External && retained.FollowerNet == 4,
                    "A manual leader close cannot trigger the enabled four-contract exit correction");
                continue;
            }
            var target = Leader(tp, 4, 3); target.BrokerKey = "Paper|SIM001|6"; target.GroupKey = "local-34361910";
            target.AtUtc = Now.AddMilliseconds(80854); target.AverageTicks = 108176;
            var cancelled = Leader(sl, 0, 4); cancelled.BrokerKey = "Paper|SIM001|7"; cancelled.GroupKey = target.GroupKey;
            cancelled.State = MirrorState.Cancelled; cancelled.AtUtc = Now.AddMilliseconds(81914); cancelled.AverageTicks = null;
            cancelled.Terms.Quantity = 3;
            cancelled.Terms.Tif = "GTC"; cancelled.Terms.SourceTifPending = false;
            if (mode == "changed stop") ++cancelled.Terms.StopTicks;
            if (mode == "unexpected cancellation fill") { cancelled.Filled = 1; cancelled.AverageTicks = 107887; }
            if (mode == "different OCO") cancelled.GroupKey = "unrelated-group";
            if (mode == "cancel first")
            {
                fixture.Engine.ObserveLeader(cancelled);
                Check(fixture.Dispatch(cancelled.AtUtc).Length == 0 && fixture.Route.Tickets[sl.Key].PendingLeaderCancellation,
                    "A smaller terminal stop waits for its physical peer even when the callbacks are delivered in reverse order");
            }
            fixture.Engine.ObserveLeader(target);
            if (mode != "cancel first") fixture.Engine.ObserveLeader(cancelled);
            // No follower bracket ever appeared. Resume reconciliation after
            // the eligible window for submitting the original priced exit,
            // while the market-correction age is still within the captured policy.
            var resumed = Now.AddMilliseconds(mode == "expired" ? 112000 : 92000);
            var quote = new MirrorQuote { BidTicks = mode == "outside deviation" ? 108171 : 108176,
                AskTicks = 108177, AtUtc = resumed };
            fixture.Engine.Quote("Paper", tp.Contract, quote);
            var actions = fixture.Dispatch(resumed);
            var trade = fixture.Route.Trades[entry.TradeKey];
            if (mode == "first sighting")
                Check(fixture.Route.Tickets[sl.Key].Desired.SourceTifPending && fixture.Route.Tickets[sl.Key].FollowerKey == null,
                    "Observing a cancelled peer cannot bind its working time-in-force or place a new stop");
            if (mode == "changed stop" || mode == "unexpected cancellation fill" || mode == "different OCO")
            {
                Check(actions.Length == 0 && trade.External && trade.LeaderNet == 0 && trade.FollowerNet == 4,
                    "An unexplained terminal stop change permits no follower correction: " + mode);
                continue;
            }
            Check(trade.LeaderNet == 0 && trade.FollowerNet == 4 && !trade.External,
                "The actual four-contract TP and three-contract sibling SL cancellation leave four open on the follower");
            if (mode == "disabled" || mode == "outside deviation" || mode == "expired")
            {
                string reason = fixture.Engine.CorrectionStatus(fixture.Route, trade, resumed);
                string expected = mode == "disabled" ? "Exit market correction disabled for this trade" :
                    mode == "expired" ? "Maximum correction age exceeded" : "Adverse price deviation exceeds limit";
                Check(actions.Length == 0 && reason == expected,
                    "The four-contract discrepancy remains visible with its captured reason: " + reason);
                continue;
            }
            var correction = actions.Single();
            Check(correction.Correction && correction.Order.Exit && correction.Order.Side == -1 && correction.Order.Quantity == 4,
                "A confirmed leader TP with missing follower exits produces the exact four-contract close");
            fixture.Engine.Sent(correction.Id, "Paper|SIM002|correction");
            fixture.Engine.ObserveFollower(correction.Route, correction.OrderKey, new MirrorObservation { BrokerKey = "Paper|SIM002|correction",
                Terms = correction.Order.Copy(), Filled = 4, State = MirrorState.Filled, Sequence = 5, AtUtc = resumed.AddMilliseconds(100), AverageTicks = 108176 });
            Check(trade.FollowerNet == 0 && fixture.Dispatch(resumed.AddSeconds(1)).Length == 0,
                "The counterfactual correction fill closes the follower once without a reversal");
        }
    }

    private static void RecoveryAndIsolation()
    {
        var fixture = new Fixture(); var order = Order();
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order, 4));
        var sent = fixture.Dispatch().Single();
        fixture.Engine.Uncertain(sent.Id, "Transport result unknown");
        var other = fixture.Engine.Register("Other", "Paper|Healthy", new CorrectionPolicy());
        var healthy = Order("entry", "Other"); fixture.Engine.CommitFrame("Other", new[] { healthy }, Now);
        fixture.Engine.ObserveLeader(Leader(healthy));
        Check(fixture.Dispatch().Single().Route == other.Key, "An uncertain follower does not block a healthy account");
        fixture.Engine.ResolveCommand(sent.Id, null, true);
        fixture.Engine.Connection(fixture.Route.Destination, false);
        fixture.Engine.Connection(fixture.Route.Destination, true);
        Check(fixture.Dispatch().Length == 0, "A reconnect cannot silently enter a missed trade");
        fixture.Engine.Resume(fixture.Route.Key);
        fixture.Engine.Recover(fixture.Route.Key, "VWAP/trade1", RecoveryChoice.Skip);
        Check(fixture.Dispatch().Length == 0, "An explicit skip remains excluded from copying");
        var skipped = fixture.Route.Trades[order.TradeKey];
        Check(fixture.Route.ExposureStatus == "Leader trade skipped" && fixture.Route.Status != "Synchronized" &&
            fixture.Engine.CorrectionStatus(fixture.Route, skipped, Now) == "Skipped by operator",
            "A leader position intentionally skipped on a flat follower must show the explicit choice");
        var recovered = new MirrorEngine(fixture.Journal, false);
        Check(recovered.Routes.Single(route => route.Key == fixture.Route.Key).Trades.Values.Single().Skipped,
            "The missed-trade exclusion survives restart");

        var preview = new Fixture();
        var contract = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", new DateTime(2026, 12, 18), 25, .01, 2);
        preview.Engine.BindSource("VWAP", "Paper", "SIM001", contract);
        var missed = Order(); missed.Contract = contract.Key;
        preview.Engine.Pause(preview.Route.Key, "Isolated");
        preview.Engine.CommitFrame("VWAP", new[] { missed }, Now);
        preview.Engine.ObserveLeader(Leader(missed, 4));
        preview.Engine.Resume(preview.Route.Key);
        var pending = preview.Route.Trades[missed.TradeKey];
        var refresh = Now.AddSeconds(5);
        var quote = new MirrorQuote { BidTicks = 108080, AskTicks = 108082, AtUtc = refresh.AddMilliseconds(-250) };
        preview.Engine.Quote("Other", contract.Key, quote);
        Check(preview.Engine.CorrectionStatus(preview.Route, pending, refresh).Contains("No bid/ask"),
            "The Join preview cannot borrow a quote from another broker profile");
        preview.Engine.Quote("Paper", contract.Key, quote);
        int records = preview.Journal.Records.Count;
        string details = preview.Engine.CorrectionStatus(preview.Route, pending, refresh);
        Check(details.Contains("Leader fill reference 27020.25") && details.Contains("4 s ago") &&
            details.Contains("Bid 27020, ask 27020.5") && details.Contains("250 ms old at refresh"),
            "Before joining, the operator sees physical prices, the latest attributed position change and quote age");
        Check(preview.Engine.CorrectionStatus(preview.Route, pending, refresh.AddSeconds(1)).Contains("No bid/ask") &&
            preview.Engine.CorrectionStatus(preview.Route, pending, refresh.AddSeconds(-1)).Contains("No bid/ask") &&
            preview.Journal.Records.Count == records && preview.Dispatch(refresh).Length == 0 && pending.AwaitingJoin,
            "Refreshing the missed entry excludes stale and future quotes and leaves the decision outstanding");
    }

    private static void SharedDestinationRestart()
    {
        var fixture = new Fixture();
        string destination = fixture.Route.Destination;
        var peer = fixture.Engine.Register("Other", destination, new CorrectionPolicy());
        var healthy = fixture.Engine.Register("Other", "Paper|Healthy", new CorrectionPolicy());
        var entry = Order();
        fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        fixture.Engine.ObserveLeader(Leader(entry, 4));
        var unresolved = fixture.Dispatch().Single();

        // Restart after durable preparation, before any broker result made it to the journal.
        var engine = new MirrorEngine(fixture.Journal);
        engine.Connection(destination, true);
        engine.Connection(healthy.Destination, true);
        var added = engine.Register("NewChart", destination, new CorrectionPolicy());
        Check(engine.GetRoute(peer.Key).Paused && added.Paused && !engine.GetRoute(healthy.Key).Paused,
            "An unresolved command must isolate existing and new strategies on that follower across restart");
        var another = Order("another", "Other", quantity: 1);
        engine.CommitFrame("Other", new[] { another }, Now);
        engine.ObserveLeader(Leader(another, 1, engine.NextObservationSequence()));
        engine.Tick(Now); fixture.Journal.Flush();
        var eligible = engine.Ready(Now, 10).Single();
        Check(eligible.Route == healthy.Key && engine.GetRoute(peer.Key).Trades.Values.Single().AwaitingJoin,
            "Only the healthy destination transmits while the isolated peer records the missed entry");
        engine.ResolveCommand(unresolved.Id, null, true);
        engine.Resume(peer.Key);
        engine.Tick(Now); fixture.Journal.Flush();
        Check(engine.Ready(Now, 10).Length == 0, "Resolving another strategy's command cannot approve this missed entry");
        engine.Recover(peer.Key, another.TradeKey, RecoveryChoice.Skip);
        Check(engine.GetRoute(peer.Key).Trades[another.TradeKey].Skipped, "The explicit skip belongs to the affected strategy trade");
    }

    private static void JournalRecovery()
    {
        string directory = Path.Combine(Path.GetTempPath(), "aq-mirror-" + Guid.NewGuid().ToString("N"));
        string path = Path.Combine(directory, "orders.journal");
        Directory.CreateDirectory(directory);
        try
        {
            using (var journal = new MirrorJournal(path))
            {
                var engine = new MirrorEngine(journal, false);
                engine.Register("VWAP", "Paper|SIM002", new CorrectionPolicy());
                var order = Order(); engine.CommitFrame("VWAP", new[] { order }, Now); engine.ObserveLeader(Leader(order, 0, 50000));
                engine.Tick(Now);
                var deadline = DateTime.UtcNow.AddSeconds(3);
                while (journal.DurableThrough < 4 && DateTime.UtcNow < deadline) Thread.Sleep(1);
                Check(journal.DurableThrough >= 4, "The background writer acknowledges flushed records");
                bool locked = false;
                try { using (var competing = new MirrorJournal(path)) {} } catch (IOException) { locked = true; }
                Check(locked, "A second coordinator cannot acquire the same journal lease");
                byte[] before = ReadSharedJournal(path);
                var audit = MirrorJournal.ReadSnapshot(path);
                Check(audit.Routes.Single().Tickets.Count == 1 && audit.Commands.Length == 1 && audit.TailSequence == journal.DurableThrough &&
                    before.SequenceEqual(ReadSharedJournal(path)),
                    "Read-only audit exports the durable intents while the writer lease is held, without changing journal or recovery state");
            }
            using (var journal = new MirrorJournal(path))
            {
                var recovered = new MirrorEngine(journal, false);
                Check(recovered.Commands.Single().Taken && recovered.Routes.Single().Paused,
                    "An intent surviving a crash is uncertain and cannot be resent blindly");
                Check(recovered.Ready(Now, 10).Length == 0, "Restart never dispatches an uncertain old command");
            }
            long beforeCompact = MirrorJournal.ReadSnapshot(path).TailSequence;
            MirrorJournal.Compact(path);
            using (var journal = new MirrorJournal(path))
            {
                var recovered = new MirrorEngine(journal, false);
                Check(journal.DurableThrough == beforeCompact && recovered.Commands.Count() == 1,
                    "Offline compaction preserves the journal high-water mark and unresolved commands");
                long resumed = recovered.NextObservationSequence();
                Check(resumed > 50000, "Observation ordinals resume above retained SDK outcomes after compaction");
                var revised = Order(); revised.Revision = 2; revised.Quantity = 3;
                recovered.CommitFrame("VWAP", new[] { revised }, Now);
                recovered.ObserveLeader(Leader(revised, 0, resumed));
                Check(recovered.Routes.Single().Tickets[revised.Key].LeaderAccepted.Quantity == 3,
                    "The first valid source revision after restart is accepted instead of dropped as an old per-study ordinal");
            }
            File.AppendAllText(path, "corrupt-tail\n");
            bool corrupt = false;
            try { using (var journal = new MirrorJournal(path)) {} } catch (IOException) { corrupt = true; }
            Check(corrupt, "A corrupt journal requires recovery instead of assuming successful execution");
            bool auditCorrupt = false;
            try { MirrorJournal.ReadSnapshot(path); } catch (IOException) { auditCorrupt = true; }
            Check(auditCorrupt, "Audit export rejects corruption through the same replay validator");
        }
        finally { Directory.Delete(directory, true); }
    }

    private static byte[] ReadSharedJournal(string path)
    {
        using (var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
        using (var copy = new MemoryStream())
        {
            stream.CopyTo(copy);
            return copy.ToArray();
        }
    }

    private static void LiveJournalCheckpoint()
    {
        string directory = Path.Combine(Path.GetTempPath(), "aq-live-journal-checkpoint-" + Guid.NewGuid().ToString("N"));
        try
        {
            string path = Path.Combine(directory, "orders.journal");
            using (var journal = new MirrorJournal(path))
            {
                var engine = new MirrorEngine(journal);
                var route = engine.Register("fixture-only", "Paper|A", new CorrectionPolicy());
                AwaitDurable(journal);
                using (var reader = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                {
                    var original = MirrorJournal.ReadSnapshot(path);
                    Check(original.TailSequence == 1 && original.Routes.Single().Key == route.Key,
                        "A live reader can verify the durable prefix during an idle append interval");
                    // A large valid legacy envelope forces the normal online checkpoint.
                    journal.Append(MirrorCodec.Write(new MirrorRecord { Sequence = 2 }) + new string(' ', 7 * 1024 * 1024));
                    AwaitDurable(journal);
                    var deadline = Stopwatch.StartNew();
                    while (!File.Exists(path + ".previous") && deadline.ElapsedMilliseconds < 10000 && journal.Failure == null)
                        Thread.Sleep(5);
                    Check(journal.Failure == null && File.Exists(path + ".previous") && reader.Length > new FileInfo(path).Length,
                        "Checkpoint replacement retains the prior file for a simultaneous reader and reopens the active path");
                    var updated = MirrorReplay.Header(route);
                    updated.Paused = true; updated.Reason = "after checkpoint";
                    ((IMirrorRecordJournal)journal).AppendRecord(new MirrorRecord { Sequence = 3, Route = updated });
                    AwaitDurable(journal);
                    var current = MirrorJournal.ReadSnapshot(path);
                    Check(current.TailSequence == 3 && current.Routes.Single().Reason == updated.Reason &&
                        MirrorJournal.ReadSnapshot(path + ".previous").TailSequence == 2,
                        "Post-checkpoint writes advance the replacement and preserve the archived tail");
                }
            }
        }
        finally { if (Directory.Exists(directory)) Directory.Delete(directory, true); }
    }

    private static void CompactShortJournal()
    {
        string directory = Path.Combine(Path.GetTempPath(), "aq-short-checkpoint-" + Guid.NewGuid().ToString("N"));
        string path = Path.Combine(directory, "orders.journal");
        try
        {
            var route = new MirrorRoute { Key = "s@Paper|A", Instance = "s", Destination = "Paper|A", Policy = new CorrectionPolicy() };
            var command = new MirrorCommand { Id = "c", Route = route.Key, Order = Order(), AtUtc = Now };
            using (var journal = new MirrorJournal(path))
                journal.Append(MirrorCodec.Write(new MirrorRecord { Sequence = 1, Route = route, Command = command }));
            MirrorJournal.Compact(path);
            var state = MirrorJournal.ReadSnapshot(path);
            Check(state.TailSequence == 1 && state.Commands.Single().Id == command.Id && state.Routes.Single().Key == route.Key,
                "A single durable event can contain both a retained route and its unresolved command");
            string cleared = Path.Combine(directory, "cleared.journal");
            using (var journal = new MirrorJournal(cleared))
            {
                journal.Append(MirrorCodec.Write(new MirrorRecord { Sequence = 1, Command = command }));
                journal.Append(MirrorCodec.Write(new MirrorRecord { Sequence = 2, CompletedCommand = command.Id }));
            }
            MirrorJournal.Compact(cleared);
            state = MirrorJournal.ReadSnapshot(cleared);
            Check(state.TailSequence == 2 && state.Commands.Length == 0 && state.Routes.Length == 0,
                "An empty recovered state preserves its original durable cursor");
        }
        finally { if (Directory.Exists(directory)) Directory.Delete(directory, true); }
    }

    private static void CorrectionDeadlineDuringCancellation()
    {
        foreach (string acknowledgement in new[] { "expired-before-send", "expired-after-send", "within-window" })
        {
            var fixture = new Fixture();
            var entry = Order();
            fixture.Engine.Configure(fixture.Route.Key, new CorrectionPolicy { Exits = true, MaximumAgeMs = 2000 });
            fixture.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
            fixture.Engine.ObserveLeader(Leader(entry, 4));
            fixture.Acknowledge(fixture.Dispatch().Single(), "window-entry", 4, MirrorState.Filled);

            var target = Order("window-target", side: -1);
            target.Exit = true; target.Kind = MirrorKind.Limit; target.LimitTicks = 108081;
            fixture.Engine.CommitFrame(entry.Instance, new[] { target }, Now.AddSeconds(2));
            fixture.Engine.ObserveLeader(Leader(target, 0, 2));
            fixture.Acknowledge(fixture.Dispatch(Now.AddSeconds(2)).Single(), "window-target");
            var executed = Leader(target, 4, 3);
            fixture.Engine.ObserveLeader(executed);
            var cancelAt = executed.AtUtc.AddSeconds(1);
            fixture.Engine.Quote("Paper", target.Contract, new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = cancelAt });
            if (acknowledgement == "expired-before-send")
            {
                fixture.Engine.Tick(cancelAt);
                Check(fixture.Engine.Commands.Single().Action == MirrorAction.Cancel,
                    "The initially eligible market correction prepares a cancellation of the standalone target.");
                var expiredAt = executed.AtUtc.AddMilliseconds(2100);
                fixture.Engine.Quote("Paper", target.Contract, new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = expiredAt });
                Check(fixture.Dispatch(expiredAt).Length == 0 && !fixture.Engine.Commands.Any(),
                    "Expiry before dispatch must retain the working standalone exit and drop the unsent cancellation.");
                fixture.Engine.ObserveFollower(fixture.Route.Key, target.Key, new MirrorObservation {
                    BrokerKey = "window-target", Terms = target.Copy(), Filled = 4, AverageTicks = 108081,
                    State = MirrorState.Filled, Sequence = 4, AtUtc = expiredAt });
                Check(fixture.Route.Trades[entry.TradeKey].FollowerNet == 0 && fixture.Dispatch(expiredAt).Length == 0,
                    "The retained standalone exit can settle the follower without a market correction.");
                continue;
            }
            var cancel = fixture.Dispatch(cancelAt).Single();
            Check(cancel.Action == MirrorAction.Cancel, "Conflicting exit must cancel before a market correction");
            bool expired = acknowledgement == "expired-after-send";
            var acknowledgedAt = executed.AtUtc.AddMilliseconds(expired ? 2100 : 1500);
            fixture.Engine.ObserveFollower(cancel.Route, cancel.OrderKey, new MirrorObservation {
                BrokerKey = "window-target", Terms = cancel.Order.Copy(), Filled = 1, AverageTicks = 108081,
                State = MirrorState.Cancelled, Sequence = 4, AtUtc = acknowledgedAt });
            fixture.Engine.Quote("Paper", target.Contract, new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = acknowledgedAt });
            var commands = fixture.Dispatch(acknowledgedAt);
            var trade = fixture.Route.Trades[entry.TradeKey];
            Check(trade.FollowerNet == 3 && trade.LeaderNet == 0, "The racing fill reconciles exactly once");
            if (expired)
            {
                Check(commands.Length == 0 && fixture.Engine.CorrectionStatus(fixture.Route, trade, acknowledgedAt) == "Maximum correction age exceeded",
                    "A late partial fill reducing the same mismatch cannot reopen an expired automatic correction window");
                var restored = new MirrorEngine(fixture.Journal, false).Routes.Single().Trades[entry.TradeKey];
                Check(restored.ChangedUtc == executed.AtUtc, "The original divergence deadline survives journal replay");
            }
            else
            {
                var correction = commands.Single();
                Check(correction.Correction && correction.Order.Quantity == 3 &&
                    fixture.Engine.Dispatchable(correction.Id, acknowledgedAt, true) &&
                    fixture.Route.Tickets[correction.OrderKey].CorrectionCheck.WindowStartUtcTicks == executed.AtUtc.Ticks,
                    "A timely partial fill reduces the correction quantity within the original deadline");
            }
        }
    }

    private static void CorrectionCancellationProtectsWorkingEntry()
    {
        foreach (string change in new[] { "expiry", "price", "matched", "matched-after-expiry" })
        {
            var fixture = new Fixture(); var order = Order();
            order.Kind = MirrorKind.Limit; order.LimitTicks = 108080;
            fixture.Engine.CommitFrame(order.Instance, new[] { order }, Now);
            fixture.Engine.ObserveLeader(Leader(order, 1));
            fixture.Acknowledge(fixture.Dispatch().Single(), "partially-filled-entry", 1);
            fixture.Engine.Connection(fixture.Route.Destination, false);
            fixture.Engine.ObserveLeader(Leader(order, 2, 2));
            fixture.Engine.Connection(fixture.Route.Destination, true);
            DateTime approvedAt = Now.AddSeconds(3);
            fixture.Engine.Recover(fixture.Route.Key, order.TradeKey, RecoveryChoice.Join, approvedAt);
            fixture.Engine.Quote("Paper", order.Contract, new MirrorQuote {
                BidTicks = 108080, AskTicks = 108081, AtUtc = approvedAt });
            fixture.Engine.Tick(approvedAt);
            var cancellation = fixture.Engine.Commands.Single();
            Check(cancellation.Action == MirrorAction.Cancel && cancellation.BrokerKey == "partially-filled-entry",
                "An eligible Join prepares a cancellation of the existing working entry remainder");
            fixture.Journal.Flush();
            var reloaded = new MirrorEngine(fixture.Journal, false).Commands.Single();
            Check(reloaded.Id == cancellation.Id && reloaded.Correction,
                "The durable cancellation keeps its correction purpose through restart");
            var trade = fixture.Route.Trades[order.TradeKey];
            if (change == "expiry" || change == "matched-after-expiry")
            {
                DateTime expired = approvedAt.AddMilliseconds(trade.JoinPolicy.MaximumAgeMs + 1);
                fixture.Engine.Quote("Paper", order.Contract, new MirrorQuote {
                    BidTicks = 108080, AskTicks = 108081, AtUtc = expired });
                Check(fixture.Engine.Ready(expired, 100).Length == 0,
                    "A decline at the durable claim boundary must leave the partial entry in place after Join expires");
                Check(fixture.Dispatch(expired).Length == 0 && trade.AwaitingJoin,
                    "Expiry clears the unsent cancellation and requires a fresh Join choice");
                if (change == "matched-after-expiry")
                {
                    fixture.Engine.ObserveFollower(fixture.Route.Key, order.Key, new MirrorObservation {
                        BrokerKey = "partially-filled-entry", Terms = order.Copy(), Filled = 2, AverageTicks = 108081,
                        State = MirrorState.Working, Sequence = 2, AtUtc = expired });
                    Check(!trade.AwaitingJoin && fixture.Dispatch(expired).Length == 0,
                        "An exact working-order fill that closes the gap after expiry removes the stale Join choice");
                }
            }
            else
            {
                Check(fixture.Engine.Ready(approvedAt, 100).Single().Id == cancellation.Id,
                    "The cancellation can be claimed while the Join is still eligible");
                if (change == "price")
                    fixture.Engine.Quote("Paper", order.Contract, new MirrorQuote {
                        BidTicks = 108099, AskTicks = 108100, AtUtc = approvedAt });
                else
                    fixture.Engine.ObserveFollower(fixture.Route.Key, order.Key, new MirrorObservation {
                        BrokerKey = "partially-filled-entry", Terms = order.Copy(), Filled = 2, AverageTicks = 108081,
                        State = MirrorState.Working, Sequence = 2, AtUtc = approvedAt });
                Check(!fixture.Engine.Dispatchable(cancellation.Id, approvedAt, true),
                    "The SDK boundary must preserve a working entry when price or fills remove the need for a permitted correction");
                fixture.Engine.Defer(cancellation.Id);
                Check(fixture.Dispatch(approvedAt).Length == 0,
                    "The declined cancellation must not reappear while its reason is invalid");
            }
            var ticket = fixture.Route.Tickets[order.Key];
            Check(!fixture.Engine.Commands.Any() && ticket.Pending == null && !ticket.ReplaceAfterCancel && !ticket.Closed &&
                ticket.FollowerKey == "partially-filled-entry" && ticket.FollowerState == MirrorState.Working &&
                trade.FollowerNet == (change == "matched" || change == "matched-after-expiry" ? 2 : 1),
                "A declined cancellation preserves the working physical order and its attributable exposure");
            if (change == "expiry")
            {
                DateTime withdrawnAt = approvedAt.AddMilliseconds(trade.JoinPolicy.MaximumAgeMs + 2);
                fixture.Engine.CommitFrame(order.Instance, new MirrorOrder[0], withdrawnAt);
                var withdrawn = Leader(order, 2, 3);
                withdrawn.State = MirrorState.Cancelled;
                withdrawn.AtUtc = withdrawnAt;
                fixture.Engine.ObserveLeader(withdrawn);
                var authoredCancel = fixture.Dispatch(withdrawnAt).Single();
                Check(authoredCancel.Action == MirrorAction.Cancel && !authoredCancel.Correction &&
                    authoredCancel.Id != cancellation.Id && fixture.Engine.Dispatchable(authoredCancel.Id, withdrawnAt),
                    "A strategy-authored withdrawal still cancels the exact remainder after the Join expired");
            }
        }
    }

    private static void CorrectionLimits()
    {
        var fixture = new Fixture(); var entry = Order();
        fixture.Route.Policy.Entries = true;
        fixture.Route.Policy.EntryDelayMs = 1000;
        fixture.Route.Policy.MaximumDeviationTicks = 2;
        fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        fixture.Engine.ObserveLeader(Leader(entry, 4));
        var command = fixture.Dispatch().Single();
        fixture.Acknowledge(command, "entry", 0, MirrorState.Cancelled);
        fixture.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = Now.AddSeconds(1) });
        Check(fixture.Dispatch(Now.AddMilliseconds(1500)).Length == 0, "Entry correction respects the configured grace delay");
        fixture.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108084, AskTicks = 108085, AtUtc = Now.AddSeconds(2) });
        Check(fixture.Dispatch(Now.AddSeconds(2)).Length == 0, "An adverse quote beyond the tick limit prevents correction");
        fixture.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = Now });
        Check(fixture.Dispatch(Now.AddSeconds(2)).Length == 0, "A stale quote cannot justify a market correction");
        fixture.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = Now.AddSeconds(2) });
        fixture.Engine.Tick(Now.AddSeconds(2));
        fixture.Journal.Flush();
        fixture.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108090, AskTicks = 108091, AtUtc = Now.AddSeconds(2) });
        Check(fixture.Engine.Ready(Now.AddSeconds(2), 10).Length == 0,
            "Deviation is rechecked after the journal barrier immediately before dispatch");
        Check(fixture.Dispatch(Now.AddMinutes(1)).Length == 0, "Expired correction opportunities never execute late");
    }

    private static void JournalFrozenHandoff()
    {
        string directory = Path.Combine(Path.GetTempPath(), "aq-mirror-frozen-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            string path = Path.Combine(directory, "orders.journal");
            var first = new MirrorRecord { Sequence = 1, Delta = true, Route = new MirrorRoute {
                Key = "VWAP@Paper|SIM002", Instance = "VWAP", Destination = "Paper|SIM002", Policy = new CorrectionPolicy() } };
            var second = new MirrorRecord { Sequence = 2, Delta = true, Route = new MirrorRoute {
                Key = first.Route.Key, Instance = "VWAP", Destination = "Paper|SIM002", Policy = new CorrectionPolicy() } };
            var a = Order("A"); var b = Order("B");
            first.Route.Tickets.Add(a.Key, new MirrorTicket { Desired = a, ChangedUtc = Now });
            second.Route.Tickets.Add(b.Key, new MirrorTicket { Desired = b, ChangedUtc = Now });
            string originalFirst = MirrorCodec.Write(first), originalSecond = MirrorCodec.Write(second);
            using (var journal = new MirrorJournal(path))
            {
                // A legacy JSON delta followed by a native record exercises mixed
                // old/new replay without letting the worker mutate either input.
                journal.Append(originalFirst);
                ((IMirrorRecordJournal)journal).AppendRecord(second);
                DateTime deadline = DateTime.UtcNow.AddSeconds(3);
                while (journal.DurableThrough < 2 && DateTime.UtcNow < deadline) Thread.Sleep(1);
                Check(journal.DurableThrough == 2, "Mixed legacy and packed records cross the same durable barrier");
                Check(MirrorCodec.Write(first) == originalFirst && MirrorCodec.Write(second) == originalSecond,
                    "Journal replay caching and coalescing cannot mutate producer-owned frozen snapshots");
                Check(new MirrorEngine(journal, false).Routes.Single().Tickets.Count == 2,
                    "Mixed JSON and packed-binary replay retains independent logical orders");
                var writer = (IMirrorRecordJournal)journal;
                for (int revision = 2; revision <= 18; ++revision)
                {
                    var changed = a.Copy(); changed.Revision = revision; changed.Withdrawn = revision % 2 == 0;
                    var route = MirrorReplay.Header(first.Route);
                    route.Tickets.Add(a.Key, new MirrorTicket { Desired = changed, ChangedUtc = Now });
                    writer.AppendRecord(new MirrorRecord { Sequence = revision + 1, Delta = true, Route = route });
                }
                AwaitDurable(journal);
                var revisions = ((IMirrorRecordReader)journal).ReplayRecords().Where(item => item.Sequence > 2)
                    .Select(item => item.Route.Tickets[a.Key].Desired).ToArray();
                Check(revisions.Select(item => (int)item.Revision).SequenceEqual(Enumerable.Range(2, 17)) &&
                    revisions.All(item => item.Withdrawn == (item.Revision % 2 == 0)),
                    "Batching preserves each authored withdrawal and resubmission in its original causal order");
                var oldView = journal.CaptureAuditExporter(new[] { first.Route.Key });
                string peerKey = "OTHER@Paper|SIM002";
                writer.AppendRecord(new MirrorRecord { Sequence = 20, Route = new MirrorRoute {
                    Key = peerKey, Destination = "Paper|SIM002", Instance = "OTHER", Policy = new CorrectionPolicy() } });
                var pending = new MirrorCommand { Id = "correlated-command", Route = first.Route.Key, Action = MirrorAction.Place,
                    Order = a, OrderKey = a.Key, AtUtc = Now };
                writer.AppendRecord(new MirrorRecord { Sequence = 21, Command = pending });
                writer.AppendRecord(new MirrorRecord { Sequence = 22, CompletedCommand = pending.Id });
                AwaitDurable(journal);
                string previousPath = Path.Combine(directory, "earlier.jsonl");
                Check(oldView(first.Route.Key, previousPath) == 19 && File.ReadAllLines(previousPath).Length == 20,
                    "A route audit stops at its captured durable sequence even when new activity follows");
                var currentView = journal.CaptureAuditExporter(new[] { first.Route.Key });
                string export = Path.Combine(directory, "route.jsonl");
                Check(currentView(first.Route.Key, export) == 22, "Audit identifies its exact durable end");
                var lines = File.ReadAllLines(export);
                var audit = lines.Skip(1).Select(MirrorCodec.Read<MirrorRecord>).ToArray();
                Check(lines[0].Contains("AlphaQuest.RouteAudit.v1") && !File.ReadAllText(export).Contains("OTHER") &&
                    !audit.Any(item => item.Sequence == 20) && audit[audit.Length - 2].Command.Id == pending.Id &&
                    audit.Last().CompletedCommand == pending.Id, "Route audit correlates command and acknowledgement while excluding another strategy sharing that account");
                bool denied = false, existing = false;
                try { currentView(peerKey, Path.Combine(directory, "peer.jsonl")); } catch (InvalidOperationException) { denied = true; }
                try { currentView(first.Route.Key, previousPath); } catch (IOException) { existing = true; }
                Check(denied && existing && !File.Exists(Path.Combine(directory, "peer.jsonl")) &&
                    File.ReadAllLines(previousPath).Length == 20, "The picker can export only its admitted routes and preserves existing exports");
            }
            MirrorJournal.Compact(path);
            using (var journal = new MirrorJournal(path))
                Check(new MirrorEngine(journal, false).Routes.Single(route => route.Instance == "VWAP").Tickets.Count == 2,
                    "Checkpointing mixed payload formats preserves all active mappings");
        }
        finally { Directory.Delete(directory, true); }
    }

    private static void ExitResizedDuringDispatch()
    {
        foreach (int siblingFill in new[] { 2, 4 })
        {
            var fixture = new Fixture();
            var entry = Order();
            fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now);
            fixture.Engine.ObserveLeader(Leader(entry, 4));
            fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
            var target = Order("TP", "VWAP", -1); target.Exit = true;
            target.Kind = MirrorKind.Limit; target.LimitTicks = 108100;
            fixture.Engine.CommitFrame("VWAP", new[] { target }, Now);
            fixture.Engine.ObserveLeader(Leader(target));
            fixture.Acknowledge(fixture.Dispatch().Single(), "target");
            var stop = Order("SL", "VWAP", -1); stop.Exit = true;
            stop.Kind = MirrorKind.Stop; stop.StopTicks = 108000;
            fixture.Engine.CommitFrame("VWAP", new[] { target, stop }, Now);
            fixture.Engine.ObserveLeader(Leader(stop));
            var broker = new Broker();
            broker.CapabilityCheck = delegate {
                broker.CapabilityCheck = null;
                fixture.Engine.ObserveFollower(fixture.Route.Key, target.Key, new MirrorObservation {
                    BrokerKey = "target", Terms = target.Copy(), Filled = siblingFill,
                    State = siblingFill == 4 ? MirrorState.Filled : MirrorState.Working, Sequence = 2, AtUtc = Now });
            };
            var dispatcher = new MirrorDispatcher(fixture.Engine, broker);
            dispatcher.Pump(Now); fixture.Journal.Flush(); dispatcher.Pump(Now);
            Check(!broker.Calls.Any(), "A sibling execution during capability lookup invalidates the unsent four-contract stop");
            for (int tick = 0; tick < 4; ++tick) { fixture.Journal.Flush(); dispatcher.Pump(Now); }
            Check(siblingFill == 4 ? broker.Calls.Count == 0 : broker.Calls.SequenceEqual(new[] { "place 2" }),
                "The next timer can place only the remaining trade-specific exit quantity");
        }
    }

    private static void FollowerExitsBeforeLeader()
    {
        var fixture = new Fixture();
        var entry = Order(); fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        fixture.Engine.ObserveLeader(Leader(entry, 4)); fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        var stop = Order("SL", "VWAP", -1); stop.Exit = true; stop.Kind = MirrorKind.Stop; stop.StopTicks = 108000;
        var target = Order("TP", "VWAP", -1); target.Exit = true; target.Kind = MirrorKind.Limit; target.LimitTicks = 108100;
        fixture.Engine.CommitFrame("VWAP", new[] { stop, target }, Now);
        fixture.Engine.ObserveLeader(Leader(stop)); fixture.Engine.ObserveLeader(Leader(target));
        foreach (var command in fixture.Dispatch()) fixture.Acknowledge(command, command.Order.Name);
        var earlyExitAt = Now.AddSeconds(4);
        fixture.Engine.ObserveFollower(fixture.Route.Key, target.Key, new MirrorObservation {
            BrokerKey = "TP", Terms = target, Filled = 4, AverageTicks = 108100,
            State = MirrorState.Filled, Sequence = 2, AtUtc = earlyExitAt });
        var cancel = fixture.Dispatch(earlyExitAt).Single();
        Check(cancel.Action == MirrorAction.Cancel && cancel.BrokerKey == "SL", "An independent resting exit cannot remain active on a flat follower trade");
        fixture.Acknowledge(cancel, "SL", 0, MirrorState.Cancelled, 3);
        var trade = fixture.Route.Trades.Values.Single();
        Check(!fixture.Dispatch(earlyExitAt).Any() && trade.LeaderNet == 4 && trade.FollowerNet == 0,
            "Leader exposure remains independently tracked after the follower's early exit");
        Check(trade.ChangedUtc == earlyExitAt, "A follower fill creating a fresh divergence starts its own grace window");
    }

    private sealed class Broker : IMirrorBroker
    {
        public readonly List<string> Calls = new List<string>();
        public bool ModifySupported, Reject;
        public Action CapabilityCheck;
        public Func<string, MirrorOrder, bool> SupportsOrder;
        public Action<string, string, MirrorOrder> OnModify;
        public Action<string> OnCancel;
        public object StateGate;
        public string[] OcoResult;
        public bool Supports(string destination, MirrorOrder order, out string reason)
        {
            OutsideState();
            if (CapabilityCheck != null) CapabilityCheck();
            bool supported = SupportsOrder == null || SupportsOrder(destination, order);
            reason = supported ? null : "Fixture capability rejected the terms.";
            return supported;
        }
        private void OutsideState()
        { if (StateGate != null && Monitor.IsEntered(StateGate)) throw new Exception("SDK call held shared state lock"); }
        public bool CanModify(string destination, string brokerKey, MirrorOrder order) { return ModifySupported; }
        public bool TryPlace(string destination, MirrorOrder order, Func<bool> authorize, out string brokerKey)
        {
            OutsideState();
            brokerKey = null;
            if (!authorize()) return false;
            if (Reject) throw new IOException("Fixture transport uncertainty");
            int prior = Calls.Count(call => call.StartsWith("place ", StringComparison.Ordinal));
            Calls.Add("place " + order.Quantity);
            brokerKey = prior == 0 ? "placed" : "placed-" + (prior + 1);
            return true;
        }
        public bool TryPlaceOco(string destination, MirrorOrder[] orders, bool reduceSize, Func<bool> authorize, out string[] brokerKeys)
        {
            brokerKeys = null;
            if (!authorize()) return false;
            Calls.Add("oco " + orders.Length);
            brokerKeys = OcoResult ?? orders.Select((order, index) => "oco" + index).ToArray();
            return true;
        }
        public bool TryModify(string destination, string brokerKey, MirrorOrder order, Func<bool> authorize)
        {
            if (!authorize()) return false;
            if (OnModify != null) OnModify(destination, brokerKey, order); else Calls.Add("modify " + order.Quantity);
            return true;
        }
        public bool TryCancel(string destination, string brokerKey, Func<bool> authorize)
        {
            if (!authorize()) return false;
            if (OnCancel != null) OnCancel(brokerKey); else Calls.Add("cancel");
            return true;
        }
    }

    private static void PendingArchiveObservation()
    {
        var fixture = new Fixture();
        var other = fixture.Engine.Register("VWAP", "Paper|SIM003", new CorrectionPolicy());
        var order = Order();
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order, 4));
        bool waiting = false;
        var broker = new Broker();
        var dispatcher = new MirrorDispatcher(fixture.Engine, broker, null, route => true, () => Now,
            route => route != fixture.Route || !waiting);
        dispatcher.Pump(Now);
        fixture.Journal.Flush();
        waiting = true;
        dispatcher.Pump(Now);
        Check(broker.Calls.SequenceEqual(new[] { "place 4" }) &&
            fixture.Engine.Commands.Single(command => command.Route == other.Key).Taken &&
            !fixture.Engine.Commands.Single(command => command.Route == fixture.Route.Key).Taken,
            "An unresolved historical receipt holds only its follower's already-durable placement");
        Check(!fixture.Route.Trades[order.TradeKey].AwaitingJoin,
            "A temporary observation hold cannot classify an admitted order as missed");
        waiting = false;
        dispatcher.Pump(Now); fixture.Journal.Flush(); dispatcher.Pump(Now);
        Check(broker.Calls.SequenceEqual(new[] { "place 4", "place 4" }) &&
            fixture.Engine.Commands.Count() == 2 && !fixture.Route.Trades[order.TradeKey].AwaitingJoin,
            "Completed observation releases the original authored order once");
    }

    private static void UnsupportedOrderBeforeSubmission()
    {
        var fixture = new Fixture();
        var sameFollower = fixture.Engine.Register("Other", fixture.Route.Destination, new CorrectionPolicy());
        var healthy = fixture.Engine.Register("VWAP", "Paper|SIM003", new CorrectionPolicy());
        var resting = Order("resting", "Other", 1, 1);
        resting.Kind = MirrorKind.Stop; resting.StopTicks = 108100;
        fixture.Engine.CommitFrame("Other", new[] { resting }, Now);
        fixture.Engine.ObserveLeader(Leader(resting));
        fixture.Acknowledge(fixture.Dispatch().Single(), "existing-stop");
        var dated = Order("dated", "VWAP", 1, 1);
        dated.Kind = MirrorKind.Limit; dated.LimitTicks = 108081; dated.Tif = "GTD"; dated.Expiry = Now.AddDays(1);
        fixture.Engine.CommitFrame("VWAP", new[] { dated }, Now);
        fixture.Engine.ObserveLeader(Leader(dated, 1));
        var broker = new Broker { SupportsOrder = (destination, order) => destination != fixture.Route.Destination || order.Tif != "GTD" };
        var dispatcher = new MirrorDispatcher(fixture.Engine, broker);
        dispatcher.Pump(Now); fixture.Journal.Flush(); dispatcher.Pump(Now);
        Check(broker.Calls.SequenceEqual(new[] { "place 1" }) && fixture.Engine.Commands.Any(command => command.Route == healthy.Key),
            "An unsupported dated order sends nothing to the affected follower and the healthy follower continues");
        Check(fixture.Route.Paused && sameFollower.Paused && !healthy.Paused && fixture.Route.Trades[dated.TradeKey].AwaitingJoin &&
            fixture.Engine.Commands.All(command => command.Route != fixture.Route.Key),
            "Known unsent admission isolates the destination and leaves the missed entry subject to an explicit decision");
        fixture.Engine.ObserveFollower(sameFollower.Key, resting.Key, new MirrorObservation { BrokerKey = "existing-stop",
            Terms = resting, Filled = 1, State = MirrorState.Filled, AverageTicks = 108100, Sequence = 2, AtUtc = Now.AddSeconds(2) });
        fixture.Journal.Flush();
        var replay = new MirrorEngine(fixture.Journal, false);
        Check(replay.GetRoute(sameFollower.Key).Trades[resting.TradeKey].FollowerNet == 1 &&
            replay.GetRoute(fixture.Route.Key).Trades[dated.TradeKey].AwaitingJoin && replay.Commands.All(command => command.Route != fixture.Route.Key),
            "Replay keeps the observed existing fill and the unsupported entry's known-unsent decision");
        fixture.Engine.Resume(fixture.Route.Key);
        broker.SupportsOrder = null;
        dispatcher.Pump(Now); fixture.Journal.Flush(); dispatcher.Pump(Now);
        Check(broker.Calls.Count == 1 && fixture.Route.Trades[dated.TradeKey].AwaitingJoin,
            "Resuming a now-capable follower still requires an explicit decision for the missed entry");

        var pair = new Fixture();
        var entry = Order();
        pair.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        pair.Engine.ObserveLeader(Leader(entry, 4));
        pair.Acknowledge(pair.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        var stop = Order("paired-stop", "VWAP", -1);
        var target = Order("paired-limit", "VWAP", -1);
        stop.Exit = target.Exit = true; stop.Group = target.Group = "exits";
        stop.Kind = MirrorKind.Stop; stop.StopTicks = 108000;
        target.Kind = MirrorKind.Limit; target.LimitTicks = 108200; target.Tif = "GTD"; target.Expiry = Now.AddDays(1);
        pair.Engine.CommitFrame("VWAP", new[] { stop, target }, Now);
        pair.Engine.ObserveLeader(Leader(stop)); pair.Engine.ObserveLeader(Leader(target));
        var mixed = new Broker { SupportsOrder = (destination, order) => order.Tif != "GTD" };
        var dispatchPair = new MirrorDispatcher(pair.Engine, mixed);
        dispatchPair.Pump(Now); pair.Journal.Flush(); dispatchPair.Pump(Now);
        Check(!mixed.Calls.Any() && !pair.Engine.Commands.Any() && pair.Route.Paused && pair.Route.Trades[entry.TradeKey].FollowerNet == 4,
            "One unsupported OCO leg prevents submission of both legs and preserves the existing strategy exposure");
    }

    private static void DispatchAndReplacement()
    {
        foreach (bool withdraw in new[] { false, true })
        {
            var guarded = new Fixture(); var guardedOrder = Order();
            guarded.Engine.CommitFrame("VWAP", new[] { guardedOrder }, Now); guarded.Engine.ObserveLeader(Leader(guardedOrder));
            var gate = new object();
            var guardedBroker = new Broker { StateGate = gate, CapabilityCheck = delegate {
                lock (gate)
                {
                    if (withdraw) guarded.Engine.CommitFrame("VWAP", new MirrorOrder[0], Now);
                    else guarded.Engine.Pause(guarded.Route.Key, "Host disconnected during capability lookup");
                }
            } };
            var guardedDispatch = new MirrorDispatcher(guarded.Engine, guardedBroker, gate);
            guardedDispatch.Pump(Now); guarded.Journal.Flush(); guardedDispatch.Pump(Now);
            Check(guardedBroker.Calls.Count == 0 && guarded.Engine.Commands.All(command => command.Failure == null),
                "An intervening withdrawal or pause prevents SDK submission without inventing transport uncertainty");
            Check(guarded.Engine.Commands.All(command => !command.Taken), "An unsent revalidated intent can be reconsidered safely");
        }
        foreach (bool modify in new[] { false, true })
        {
            var fixture = new Fixture(); var order = Order(); order.Kind = MirrorKind.Stop; order.StopTicks = 108081;
            fixture.Engine.CommitFrame("VWAP", new[] { order }, Now); fixture.Engine.ObserveLeader(Leader(order));
            var broker = new Broker { ModifySupported = modify }; var dispatcher = new MirrorDispatcher(fixture.Engine, broker);
            dispatcher.Pump(Now); fixture.Journal.Flush(); dispatcher.Pump(Now);
            var placed = fixture.Engine.Commands.Single();
            fixture.Engine.ObserveFollower(placed.Route, placed.OrderKey, new MirrorObservation {
                BrokerKey = "placed", Terms = order.Copy(), Filled = 2, State = MirrorState.Working,
                Sequence = 1, AverageTicks = 108081, AtUtc = Now });
            var revised = order.Copy(); revised.Revision = 2; revised.Quantity = 5;
            fixture.Engine.CommitFrame("VWAP", new[] { revised }, Now); fixture.Engine.ObserveLeader(Leader(revised, 2, 2));
            dispatcher.Pump(Now); fixture.Journal.Flush(); dispatcher.Pump(Now);
            if (modify) Check(broker.Calls.Last() == "modify 5", "A qualified broker uses native quantity modification");
            else
            {
                fixture.Journal.Flush(); dispatcher.Pump(Now);
                Check(broker.Calls.Last() == "cancel", "An unsupported modification first cancels the old order");
                fixture.Engine.ObserveFollower(fixture.Route.Key, order.Key, new MirrorObservation {
                    BrokerKey = "placed", Terms = order.Copy(), Filled = 3, State = MirrorState.Cancelled,
                    Sequence = 2, AtUtc = Now });
                dispatcher.Pump(Now); fixture.Journal.Flush(); dispatcher.Pump(Now);
                Check(broker.Calls.Last() == "place 2", "A late third fill leaves only two contracts to replace");
                Check(fixture.Route.Trades.Values.Single().FollowerNet == 3, "Replacement retains every original fill in the trade ledger");
            }
        }
        var groupFixture = new Fixture(); var stop = Order("SL", "VWAP", -1); var target = Order("TP", "VWAP", -1);
        var entry = Order();
        groupFixture.Engine.CommitFrame("VWAP", new[] { entry }, Now); groupFixture.Engine.ObserveLeader(Leader(entry, 4));
        groupFixture.Acknowledge(groupFixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        stop.Exit = target.Exit = true; stop.Group = target.Group = "exits";
        stop.Kind = MirrorKind.Stop; target.Kind = MirrorKind.Limit;
        groupFixture.Engine.CommitFrame("VWAP", new[] { stop, target }, Now);
        groupFixture.Engine.ObserveLeader(Leader(stop)); groupFixture.Engine.ObserveLeader(Leader(target));
        var groupBroker = new Broker(); var grouped = new MirrorDispatcher(groupFixture.Engine, groupBroker);
        grouped.Pump(Now); groupFixture.Journal.Flush(); grouped.Pump(Now, 2);
        Check(grouped.NextIntervalMs == 8, "A full batch schedules an early continuation");
        grouped.Pump(Now);
        Check(grouped.NextIntervalMs == MirrorEngine.NormalPumpIntervalMs,
            "Waiting for broker acknowledgements restores the ordinary timer");
        Check(groupBroker.Calls.Single() == "oco 2", "Both durable bracket intents transmit as one OCO request");
        Check(groupFixture.Engine.Commands.Count() == 2, "Submission keeps both legs pending broker acknowledgement");
        var failed = new Fixture(); var market = Order();
        failed.Engine.CommitFrame("VWAP", new[] { market }, Now); failed.Engine.ObserveLeader(Leader(market));
        var failedBroker = new Broker { Reject = true }; var failedDispatch = new MirrorDispatcher(failed.Engine, failedBroker);
        failedDispatch.Pump(Now); failed.Journal.Flush(); failedDispatch.Pump(Now);
        Check(failed.Route.Paused && failed.Engine.Commands.Single().Failure != null,
            "Transport uncertainty preserves the command and isolates the affected account");
    }

    private static void WithdrawnSlotBarrier()
    {
        var fixture = new Fixture(); var old = Order("old-stop"); old.Kind = MirrorKind.Stop; old.StopTicks = 108100;
        fixture.Engine.CommitFrame("VWAP", new[] { old }, Now); fixture.Engine.ObserveLeader(Leader(old));
        fixture.Acknowledge(fixture.Dispatch().Single(), "old-physical");
        var replacement = Order("new-limit"); replacement.Kind = MirrorKind.Limit; replacement.LimitTicks = 108000;
        fixture.Engine.CommitFrame("VWAP", new[] { replacement }, Now); fixture.Engine.ObserveLeader(Leader(replacement));
        var cancel = fixture.Dispatch().Single();
        Check(cancel.Action == MirrorAction.Cancel && cancel.OrderKey == old.Key,
            "A replacement slot waits while the withdrawn physical order is still live");
        fixture.Engine.Sent(cancel.Id, "old-physical");
        Check(fixture.Dispatch().Length == 0, "Sending a cancellation is insufficient to release the replacement slot");
        fixture.Engine.ObserveFollower(fixture.Route.Key, old.Key, new MirrorObservation { BrokerKey = "old-physical", Terms = old.Copy(),
            Filled = 0, State = MirrorState.Cancelled, Sequence = 2, AtUtc = Now });
        Check(fixture.Dispatch().Single().OrderKey == replacement.Key, "Confirmed terminal state releases the new slot");
    }

    private static void ReducedQuantityBelowFollowerFills()
    {
        var fixture = new Fixture(); var order = Order("sized-stop", "VWAP", 1, 10);
        order.Kind = MirrorKind.Stop; order.StopTicks = 108100;
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now); fixture.Engine.ObserveLeader(Leader(order, 1));
        fixture.Acknowledge(fixture.Dispatch().Single(), "physical", 8);
        var reduced = order.Copy(); reduced.Quantity = 3; reduced.Revision = 2;
        fixture.Engine.CommitFrame("VWAP", new[] { reduced }, Now); fixture.Engine.ObserveLeader(Leader(reduced, 1, 2));
        var cancel = fixture.Dispatch().Single();
        Check(cancel.Action == MirrorAction.Cancel && cancel.BrokerKey == "physical",
            "A reduced total below the follower's actual fills cancels the excess working remainder");
        fixture.Acknowledge(cancel, "physical", 8, MirrorState.Cancelled);
        Check(fixture.Dispatch().Length == 0 && fixture.Route.Trades.Values.Single().FollowerNet == 8,
            "Cancellation preserves actual fills and never resubmits a negative remainder or an unpermitted market correction");
    }

    private static void SeparatePrimaryAcknowledgements()
    {
        foreach (string actualGroup in new[] { "local-primary-group", "" })
        {
            var fixture = new Fixture();
            var first = Order("breakout-up"); var second = Order("breakout-down", "VWAP", -1);
            first.Group = second.Group = "entries"; first.Kind = second.Kind = MirrorKind.Stop;
            first.StopTicks = 109000; second.StopTicks = 107000;
            fixture.Engine.CommitFrame("VWAP", new[] { first, second }, Now);
            var up = Leader(first); up.GroupKey = actualGroup;
            fixture.Engine.ObserveLeader(up);
            if (actualGroup.Length != 0)
                Check(fixture.Dispatch().Length == 0, "An accepted OCO entry cannot go out standalone while its peer is awaiting acceptance");
            var down = Leader(second); down.GroupKey = actualGroup;
            fixture.Engine.ObserveLeader(down);
            var ready = fixture.Dispatch();
            Check(ready.Length == 2 && ready.All(member => member.PlacementGroup == (actualGroup.Length == 0 ? null : actualGroup)),
                "Initial placement uses the independently observed broker group, including two standalone primary orders");
            foreach (var member in ready) fixture.Engine.Defer(member.Id);
            var broker = new Broker();
            var dispatcher = new MirrorDispatcher(fixture.Engine, broker);
            Check(dispatcher.Pump(Now) == 2 &&
                broker.Calls.SequenceEqual(actualGroup.Length == 0 ? new[] { "place 4", "place 4" } : new[] { "oco 2" }),
                "The follower broker receives exactly the grouping acknowledged on the primary");
        }
    }

    private static void StaleOcoMember()
    {
        foreach (bool reversed in new[] { false, true })
        {
            var fixture = new Fixture(); var first = Order("first-stop"); var second = Order("second-stop", "VWAP", -1);
            first.Kind = second.Kind = MirrorKind.Stop; first.Group = second.Group = "paired-entries";
            first.StopTicks = 108100; second.StopTicks = 107900;
            fixture.Engine.CommitFrame("VWAP", reversed ? new[] { second, first } : new[] { first, second }, Now);
            fixture.Engine.ObserveLeader(Leader(first)); fixture.Engine.ObserveLeader(Leader(second));
            fixture.Engine.Tick(Now); fixture.Journal.Flush();
            fixture.Engine.CommitFrame("VWAP", new[] { first }, Now);
            fixture.Journal.Flush();
            var ready = fixture.Engine.Ready(Now, 100);
            Check(ready.Length == 1 && ready[0].OrderKey == first.Key,
                "Every OCO leg is revalidated before dispatch even when a valid sibling is visited first");
            Check(!fixture.Engine.Commands.Any(command => command.OrderKey == second.Key),
                "A withdrawn unsubmitted OCO sibling is durably completed and never transmitted");
        }
    }

    private static void PartialOcoIdentities()
    {
        foreach (string[] result in new[] { new[] { "Paper|SIM002|41" }, new[] { "Paper|SIM002|41", "Paper|SIM002|41" },
            new[] { "", "Paper|SIM002|42" } })
        {
            var fixture = new Fixture();
            var first = Order("OCO-A"); var second = Order("OCO-B", "VWAP", -1);
            first.Group = second.Group = "entry-group"; first.Kind = second.Kind = MirrorKind.Stop;
            first.StopTicks = 109000; second.StopTicks = 107000;
            fixture.Engine.CommitFrame("VWAP", new[] { first, second }, Now);
            fixture.Engine.ObserveLeader(Leader(first)); fixture.Engine.ObserveLeader(Leader(second));
            var broker = new Broker { OcoResult = result }; var dispatch = new MirrorDispatcher(fixture.Engine, broker);
            dispatch.Pump(Now); fixture.Journal.Flush(); dispatch.Pump(Now);
            string[] expected = result.Where(value => !string.IsNullOrWhiteSpace(value)).Distinct().ToArray();
            Check(fixture.Route.Paused && fixture.Engine.Commands.All(command => command.Failure != null && command.CandidateKeys.SequenceEqual(expected)),
                "An ambiguous OCO retains every returned physical candidate and isolates the follower");
            fixture.Journal.Flush(); dispatch.Pump(Now);
            Check(broker.Calls.Count == 1, "Partial OCO outcomes are never blindly retried");
            var recovered = new MirrorEngine(fixture.Journal, false);
            Check(recovered.Commands.All(command => command.CandidateKeys.SequenceEqual(expected)),
                "Partial OCO identity evidence survives journal replay");
            var pending = recovered.Commands.ToArray();
            recovered.ResolveCommand(pending[0].Id, expected[0], false);
            bool duplicateRejected = false;
            try { recovered.ResolveCommand(pending[1].Id, expected[0], false); }
            catch (InvalidOperationException) { duplicateRejected = true; }
            Check(duplicateRejected && recovered.Commands.Single().Id == pending[1].Id,
                "Recovery cannot bind two OCO legs to the same physical order");
        }
    }

    private static void LateFollowerReplacementFill()
    {
        var fixture = new Fixture(); var order = Order(); order.Kind = MirrorKind.Stop;
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order));
        fixture.Acknowledge(fixture.Dispatch().Single(), "physical-1", 2);
        var revised = order.Copy(); revised.Revision = 2; revised.Quantity = 5;
        fixture.Engine.CommitFrame("VWAP", new[] { revised }, Now);
        fixture.Engine.ObserveLeader(Leader(revised, 2, 2));
        var modify = fixture.Dispatch().Single();
        fixture.Engine.ReplaceUnsupportedModification(modify.Id, Now);
        var cancel = fixture.Dispatch().Single();
        fixture.Acknowledge(cancel, "physical-1", 2, MirrorState.Cancelled);
        var replacement = fixture.Dispatch().Single();
        fixture.Acknowledge(replacement, "physical-2", 1);
        var late = new MirrorObservation { BrokerKey = "physical-1", Terms = order.Copy(), Filled = 3,
            Sequence = 3, State = MirrorState.Cancelled, AtUtc = Now.AddSeconds(2) };
        fixture.Engine.ObserveFollower(fixture.Route.Key, order.Key, late);
        fixture.Engine.ObserveFollower(fixture.Route.Key, order.Key, late);
        var ticket = fixture.Route.Tickets[order.Key];
        Check(fixture.Route.Trades.Values.Single().FollowerNet == 4 && ticket.HistoricalFilled == 3,
            "A late execution on a retired follower ID is allocated exactly once after its replacement starts");
        Check(ticket.FollowerKey == "physical-2" && ticket.FollowerFilled == 1 && ticket.Accepted.Quantity == 3,
            "An old physical order cannot overwrite the current replacement's state or acknowledgement");
        var resize = fixture.Dispatch().Single();
        Check(resize.Action == MirrorAction.Modify && resize.Order.Quantity == 2,
            "The active replacement is resized after an additional retired-order fill");
        var restored = new MirrorEngine(fixture.Journal, false);
        Check(restored.Routes.Single().Tickets[order.Key].FollowerFills["physical-1"] == 3,
            "Physical follower fill deduplication survives journal replay");
        int before = fixture.Journal.Records.Count;
        fixture.Engine.Connection(fixture.Route.Destination, true);
        Check(fixture.Journal.Records.Count == before, "An unchanged connection status does not enqueue redundant journal writes");
        fixture.Engine.Pause(fixture.Route.Key, "Repeated callback fault");
        before = fixture.Journal.Records.Count;
        for (int repeat = 0; repeat < 100; ++repeat) fixture.Engine.Pause(fixture.Route.Key, "Repeated callback fault");
        Check(fixture.Journal.Records.Count == before, "Repeated identical isolation reports cannot grow the journal on every callback");
    }

    private static void OcoCancellationAcrossPumps()
    {
        foreach (bool lateFill in new[] { true, false })
        {
            var fixture = new Fixture();
            fixture.Engine.Configure(fixture.Route.Key, new CorrectionPolicy { Entries = true, Exits = true, CommandTimeoutMs = 250 });
            var entry = Order(); fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now); fixture.Engine.ObserveLeader(Leader(entry, 4));
            fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
            var stop = Order("SL", "VWAP", -1); stop.Exit = true; stop.Kind = MirrorKind.Stop; stop.Group = "exits"; stop.StopTicks = 108000;
            var target = Order("TP", "VWAP", -1); target.Exit = true; target.Kind = MirrorKind.Limit; target.Group = "exits"; target.LimitTicks = 108100;
            fixture.Engine.CommitFrame("VWAP", new[] { stop, target }, Now);
            fixture.Engine.ObserveLeader(Leader(stop)); fixture.Engine.ObserveLeader(Leader(target));
            foreach (MirrorCommand command in fixture.Dispatch()) fixture.Acknowledge(command, command.Order.Name);
            var cancel = Leader(stop, 0, 3); cancel.State = MirrorState.Cancelled;
            fixture.Engine.ObserveLeader(cancel);
            Check(fixture.Dispatch(cancel.AtUtc).Length == 0 && !fixture.Route.Trades.Values.Single().External &&
                fixture.Route.OrderStatus == "Leader cancellation awaiting attribution",
                "A cancellation arriving before its OCO fill across separate pumps retains prior follower intent and reports pending attribution");
            var recovered = new MirrorEngine(fixture.Journal, false);
            var restored = recovered.Routes.Single().Tickets[stop.Key];
            Check(restored.PendingLeaderCancellation && restored.ChangedUtc == cancel.AtUtc,
                "The bounded cancellation-attribution wait and its original clock survive journal recovery");
            if (lateFill)
            {
                var fill = Leader(target, 4, 4); fill.AtUtc = cancel.AtUtc.AddMilliseconds(50);
                fixture.Engine.ObserveLeader(fill);
                fixture.Engine.Tick(fill.AtUtc);
                Check(!fixture.Route.Tickets[stop.Key].PendingLeaderCancellation && !fixture.Route.Trades.Values.Single().External &&
                    fixture.Route.Trades.Values.Single().Terminal, "A later OCO fill resolves attribution without misclassifying it as manual intervention");
            }
            else
            {
                fixture.Engine.Configure(fixture.Route.Key, new CorrectionPolicy { CommandTimeoutMs = 100000 });
                fixture.Engine.Tick(cancel.AtUtc.AddMilliseconds(249));
                Check(!fixture.Route.Trades.Values.Single().External, "Unresolved cancellation retains its bounded grace period");
                fixture.Engine.Tick(cancel.AtUtc.AddMilliseconds(250));
                Check(fixture.Route.Trades.Values.Single().External && !fixture.Route.Tickets[stop.Key].PendingLeaderCancellation &&
                    fixture.Engine.Ready(cancel.AtUtc.AddMilliseconds(251), 100).Length == 0,
                    "An unproven cancellation isolates that trade at its captured deadline without mirroring it or adopting a later policy");
            }
        }
    }

    private static void OcoCancellationOrdering()
    {
        foreach (bool cancelFirst in new[] { false, true })
        {
            var fixture = new Fixture(); var entry = Order();
            fixture.Engine.CommitFrame("VWAP", new[] { entry }, Now); fixture.Engine.ObserveLeader(Leader(entry, 4));
            fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
            var stop = Order("SL", "VWAP", -1); stop.Exit = true; stop.Kind = MirrorKind.Stop; stop.Group = "exits";
            var target = Order("TP", "VWAP", -1); target.Exit = true; target.Kind = MirrorKind.Limit; target.Group = "exits";
            fixture.Engine.CommitFrame("VWAP", new[] { stop, target }, Now);
            fixture.Engine.ObserveLeader(Leader(stop)); fixture.Engine.ObserveLeader(Leader(target));
            foreach (MirrorCommand command in fixture.Dispatch()) fixture.Acknowledge(command, command.Order.Name);
            var cancelled = Leader(stop, 0, 3); cancelled.State = MirrorState.Cancelled;
            var filled = Leader(target, 4, 2);
            if (cancelFirst) fixture.Engine.ObserveLeader(cancelled);
            fixture.Engine.ObserveLeader(filled);
            if (!cancelFirst) fixture.Engine.ObserveLeader(cancelled);
            fixture.Engine.Tick(Now);
            Check(!fixture.Route.Trades.Values.Single().External, "A confirmed OCO cancellation is not misclassified as a manual edit in either batch order");
            Check(fixture.Route.Trades.Values.Single().LeaderNet == 0, "The leader TP execution closes exactly its own trade");
        }
        var source = new Fixture(); var order = Order();
        source.Engine.CommitFrame("VWAP", new[] { order }, Now);
        source.Engine.ObserveLeader(Leader(order, 2));
        var replacement = Leader(order, 2, 2); replacement.BrokerKey = "replacement";
        source.Engine.ObserveLeader(replacement);
        Check(source.Route.Trades.Values.Single().LeaderNet == 4, "Separate physical leader order IDs allocate their partial fills once");
        source.Engine.ObserveLeader(replacement);
        Check(source.Route.Trades.Values.Single().LeaderNet == 4, "A duplicate replacement fill cannot add exposure twice");
    }

    private static void LateLeaderReplacementFill()
    {
        var fixture = new Fixture(); var order = Order(); order.Kind = MirrorKind.Stop; order.StopTicks = 108000;
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order, 1));
        var revised = order.Copy(); revised.Revision = 2; revised.Quantity = 5; ++revised.StopTicks;
        fixture.Engine.CommitFrame("VWAP", new[] { revised }, Now);
        var replacement = Leader(revised, 1, 2); replacement.BrokerKey = "leader-replacement";
        fixture.Engine.ObserveLeader(replacement);
        var late = Leader(order, 2, 3);
        fixture.Engine.ObserveLeader(late); fixture.Engine.ObserveLeader(late);
        var ticket = fixture.Route.Tickets[order.Key];
        Check(fixture.Route.Trades.Values.Single().LeaderNet == 3 && !fixture.Route.Trades.Values.Single().External,
            "A retired source order's late execution uses its own accepted revision and is counted once");
        Check(ticket.LeaderKey == "leader-replacement" && ticket.LeaderAccepted.Revision == 2 && ticket.LeaderState == MirrorState.Working,
            "A retired source execution cannot overwrite the live replacement's terms or state");
    }

    private static void ExplicitCommandRecovery()
    {
        var fixture = new Fixture(); var order = Order();
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order, 4));
        var command = fixture.Dispatch().Single();
        fixture.Engine.Uncertain(command.Id, "Submission unknown");
        fixture.Engine.ResolveCommand(command.Id, null, true);
        Check(fixture.Route.Paused && new MirrorEngine(fixture.Journal, false).Routes.Single().Paused,
            "Resolving the last command retains isolation in memory and after restart");
        Check(fixture.Route.Trades.Values.Single().AwaitingJoin && fixture.Dispatch().Length == 0,
            "Proving an uncertain entry was not accepted never automatically enters the missed trade");

        var bound = new Fixture();
        bound.Engine.CommitFrame("VWAP", new[] { order }, Now); bound.Engine.ObserveLeader(Leader(order, 4));
        var uncertain = bound.Dispatch().Single(); bound.Engine.Uncertain(uncertain.Id, "Unknown order identity");
        bool foreign = false;
        try { bound.Engine.ResolveCommand(uncertain.Id, "Paper|Other|77", false); }
        catch (ArgumentException) { foreign = true; }
        Check(foreign, "Recovery cannot bind an order from another follower account");
        bound.Engine.ResolveCommand(uncertain.Id, "Paper|SIM002|77", false);
        Check(bound.Dispatch().Length == 0, "Binding an identity waits for broker observation instead of modifying unknown terms");
        bool earlyJoin = false;
        try { bound.Engine.Recover(bound.Route.Key, "VWAP/trade1", RecoveryChoice.Join); }
        catch (InvalidOperationException) { earlyJoin = true; }
        Check(earlyJoin, "A recovery join waits for the bound broker order to reconcile");
        bound.Engine.ObserveFollower(bound.Route.Key, order.Key, new MirrorObservation {
            BrokerKey = "Paper|SIM002|77", Terms = order.Copy(), Filled = 4, State = MirrorState.Filled,
            Sequence = 2, AtUtc = Now.AddSeconds(2) });
        Check(bound.Route.Paused, "A recovered physical fill reconciles while its follower remains isolated");
        bound.Engine.Resume(bound.Route.Key);
        Check(bound.Route.Trades.Values.Single().FollowerNet == 4 && bound.Dispatch().Length == 0,
            "The recovered broker fill synchronizes exposure without another placement");
        int records = bound.Journal.Records.Count;
        bound.Engine.CommitFrame("VWAP", new[] { order }, Now.AddSeconds(3));
        Check(bound.Journal.Records.Count == records, "An unchanged complete decision frame does not enqueue a journal write");
        var flip = order.Copy(); ++flip.Revision; flip.Side = -1;
        bool identity = false;
        try { bound.Engine.CommitFrame("VWAP", new[] { flip }, Now); }
        catch (InvalidOperationException) { identity = true; }
        Check(identity, "Changing an order's side requires a fresh identity so old fills keep their original meaning");
    }

    private static void SharedRevisionReplay()
    {
        string directory = Path.Combine(Path.GetTempPath(), "aq-shared-revision-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            string path = Path.Combine(directory, "orders.journal");
            using (var journal = new MirrorJournal(path))
            {
                var e = new MirrorEngine(journal); var first = e.Register("VWAP", "Paper|A", new CorrectionPolicy());
                var second = e.Register("VWAP", "Paper|B", new CorrectionPolicy());
                var order = Order(); order.Kind = MirrorKind.Stop; order.StopTicks = 100;
                e.CommitFrame("VWAP", new[] { order }, Now);
                e.ObserveLeader(LoadLeader(order, 0, e.NextObservationSequence()));
                e.Tick(Now); AwaitDurable(journal);
                foreach (var command in e.Ready(Now, 10))
                {
                    var key = e.GetRoute(command.Route).Destination + "|1";
                    e.Sent(command.Id, key);
                    e.ObserveFollower(command.Route, order.Key, new MirrorObservation { BrokerKey = key,
                        Terms = command.Order, PhysicalFingerprint = key, Sequence = e.NextObservationSequence(),
                        State = MirrorState.Working, AtUtc = Now });
                }
                AwaitDurable(journal);
                long original = journal.DurableThrough;
                order.StopTicks = 101; ++order.Revision;
                e.CommitFrame("VWAP", new[] { order }, Now.AddSeconds(1)); AwaitDurable(journal);
                Check(journal.DurableThrough == original + 1, "Two subscribed followers share one durable authored amendment");
                e.ObserveLeader(LoadLeader(order, 0, e.NextObservationSequence())); AwaitDurable(journal);
                Check(journal.DurableThrough == original + 2, "One broker acceptance durably wakes both mapped followers");
                foreach (var route in new[] {first, second})
                {
                    string file = Path.Combine(directory, route.Destination.EndsWith("A") ? "a.jsonl" : "b.jsonl");
                    journal.CaptureAuditExporter(new[] {route.Key})(route.Key, file);
                    var rows = File.ReadAllLines(file);
                    var delta = MirrorCodec.Read<MirrorRecord>(rows.Last());
                    Check(delta.Version == 2 && delta.Delta && delta.Route.Key == route.Key &&
                        delta.Route.Tickets[order.Key].Desired.StopTicks == 101 &&
                        delta.Route.Tickets[order.Key].WorkingAmendments.Single().Revision == 2 && delta.RevisionRoutes == null &&
                        !File.ReadAllText(file).Contains(route == first ? second.Destination : first.Destination),
                        "A shared amendment exports through the original private per-route audit format");
                }
                e.Tick(Now); AwaitDurable(journal);
                var edit = e.Ready(Now, 10).Single(cmd => cmd.Route == first.Key);
                string physical = first.Tickets[order.Key].FollowerKey;
                e.Sent(edit.Id, physical);
                AwaitDurable(journal);
                var sentState = MirrorJournal.ReadSnapshot(path).Commands.Single(cmd => cmd.Id == edit.Id);
                Check(sentState.Taken && sentState.BrokerKey == physical && sentState.DurableSequence == edit.DurableSequence &&
                    sentState.AtUtc == edit.AtUtc && ((IMirrorRecordReader)journal).ReplayRecords().Last().Version == 6,
                    "A compact submission receipt preserves the physical order and its original durable command");
                e.ObserveFollower(first.Key, order.Key, new MirrorObservation { BrokerKey = physical,
                    Terms = edit.Order, PhysicalFingerprint = physical, Sequence = e.NextObservationSequence(),
                    State = MirrorState.Working, AtUtc = Now });
                AwaitDurable(journal);
                var raw = ((IMirrorRecordReader)journal).ReplayRecords().Last();
                Check(raw.Version == 5 && raw.CompletedCommand == edit.Id && raw.AcknowledgedTerms.StopTicks == 101,
                    "An ordinary physical acknowledgement records its command, price and fingerprint once");
                var records = ((IMirrorRecordReader)journal).ReplayRecords().ToArray();
                var frozen = records.Select(MirrorCodec.Write).ToArray();
                var checkpoint = new Dictionary<string, MirrorRoute>();
                var checkpointCommands = new Dictionary<string, MirrorCommand>();
                foreach (var record in records) MirrorReplay.Apply(record, checkpoint, checkpointCommands, true);
                var privateTicket = checkpoint[first.Key].Tickets[order.Key];
                Check(records.Select(MirrorCodec.Write).SequenceEqual(frozen) && privateTicket.Accepted.StopTicks == 101 &&
                    privateTicket.Pending == null && checkpoint[second.Key].Tickets[order.Key].Pending != null,
                    "Updating the writer's checkpoint must leave every earlier shared journal record immutable");
                foreach (var route in new[] { first, second })
                {
                    string file = Path.Combine(directory, route == first ? "ack-a.jsonl" : "ack-b.jsonl");
                    journal.CaptureAuditExporter(new[] {route.Key})(route.Key, file);
                    var lines = File.ReadAllLines(file).Skip(1).Select(MirrorCodec.Read<MirrorRecord>).ToArray();
                    Check(lines.Any(row => row.CompletedCommand == edit.Id) == (route == first) &&
                        lines.All(row => row.Version <= 2), "Only the acknowledged follower exports the resolved command");
                }
            }
            using (var journal = new MirrorJournal(path))
            {
                var e = new MirrorEngine(journal);
                var a = e.Routes.Single(r => r.Destination == "Paper|A").Tickets.Values.Single();
                var b = e.Routes.Single(r => r.Destination == "Paper|B").Tickets.Values.Single();
                Check(a.Desired.Revision == 2 && b.Desired.Revision == 2 && a.ChangedUtc == Now.AddSeconds(1) &&
                    b.ChangedUtc == a.ChangedUtc && a.Accepted.StopTicks == 101 && a.WorkingAmendments == null &&
                    a.Pending == null && b.WorkingAmendments.Single().StopTicks == 101 && b.Pending != null,
                    "Binary replay restores each destination's independent acknowledgement and remaining price sequence");
            }
        }
        finally { Directory.Delete(directory, true); }
    }

    private static void AdoptConfirmedRevision()
    {
        var f = new Fixture();
        var contract = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", new DateTime(2026, 12, 18), 25, .01, 2);
        f.Engine.BindSource("VWAP", "Paper", "Lead", contract);
        var o = Order(); o.Kind = MirrorKind.Stop; o.StopTicks = 100; o.Contract = contract.Key;
        Action<long> accept = sequence => {
            var observed = Leader(o, 0, sequence); observed.BrokerKey = "Paper|Lead|10"; observed.PhysicalFingerprint = "lead10";
            f.Engine.ObserveLeader(observed);
        };
        f.Engine.CommitFrame("VWAP", new[] {o}, Now); accept(1);
        var cmd = f.Dispatch().Single();
        f.Engine.Sent(cmd.Id, "Paper|SIM002|11");
        f.Engine.ObserveFollower(f.Route.Key, o.Key, new MirrorObservation { Terms = cmd.Order.Copy(),
            BrokerKey = "Paper|SIM002|11", PhysicalFingerprint = "follower11", State = MirrorState.Working,
            Sequence = 2, AtUtc = Now });
        var trade = f.Route.Trades[o.TradeKey];
        f.Engine.External(f.Route, trade.Key, "manual edit");
        Check(f.Engine.AdoptableRevision(f.Route, trade) == null, "The pre-intervention revision cannot be adopted");
        o.StopTicks = 102; ++o.Revision; f.Engine.CommitFrame("VWAP", new[] {o}, Now);
        Check(f.Engine.AdoptableRevision(f.Route, trade) == null, "Source authorship alone is insufficient for adoption");
        accept(3);
        var proposal = f.Engine.AdoptableRevision(f.Route, trade);
        Check(proposal != null && proposal.Contains("stop 102") && f.Dispatch().Length == 0,
            "A fresh physically confirmed revision is reviewable while follower orders remain untouched");
        var partialJournal = new MemoryJournal(); partialJournal.Records.AddRange(f.Journal.Records);
        var partial = new MirrorEngine(partialJournal, false);
        var isolated = partial.Routes.Single();
        partial.RouteConnection(isolated.Key, true);
        var fill = Leader(o, 1, 4); fill.BrokerKey = "Paper|Lead|10"; fill.PhysicalFingerprint = "lead10";
        partial.ObserveLeader(fill);
        Check(partial.AdoptableRevision(isolated, isolated.Trades[trade.Key]) == null,
            "A missed partial fill cannot enter through revision adoption");
        bool stale = false;
        f.Engine.External(f.Route, trade.Key, "manual edit");
        try { f.Engine.AdoptRevision(f.Route.Key, trade.Key, proposal); } catch (InvalidOperationException) { stale = true; }
        Check(stale && trade.External, "A second manual edit invalidates an open review, even for the same reason");
        o.StopTicks = 103; ++o.Revision; f.Engine.CommitFrame("VWAP", new[] {o}, Now); accept(4);
        var e = new MirrorEngine(f.Journal, false); var route = e.Routes.Single();
        Check(e.AdoptableRevision(route, route.Trades[trade.Key]) == null, "Restart requires a connected baseline before adoption");
        e.RouteConnection(route.Key, true);
        var current = e.AdoptableRevision(route, route.Trades[trade.Key]);
        Check(current != null && current != proposal, "Intervention watermarks and the new confirmed terms survive replay");
        e.AdoptRevision(route.Key, trade.Key, current); e.Tick(Now);
        Check(route.Paused && !route.Trades[trade.Key].External && !e.Commands.Any(), "Adoption records the choice and keeps the follower isolated");
        e.Resume(route.Key); e.Tick(Now); f.Journal.Flush();
        var change = e.Ready(Now, 8).Single();
        Check(change.Action == MirrorAction.Modify && change.Order.StopTicks == 103 && change.BrokerKey == "Paper|SIM002|11",
            "Resuming applies precisely the reviewed strategy terms to its mapped follower");
    }

    private static void ExplicitDetachment()
    {
        var fixture = new Fixture(); var order = Order();
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now); fixture.Engine.ObserveLeader(Leader(order, 4));
        fixture.Acknowledge(fixture.Dispatch().Single(), "entry", 4, MirrorState.Filled);
        fixture.Engine.External(fixture.Route, "VWAP/trade1", "Manual leader close");
        fixture.Engine.DetachTrade(fixture.Route.Key, "VWAP/trade1");
        Check(fixture.Dispatch().Length == 0 && fixture.Route.Trades["VWAP/trade1"].FollowerNet == 4,
            "Explicit detachment retains follower exposure without placing or canceling orders");
        Check(fixture.Route.Status == "Detached exposure retained", "Detached exposure is visible separately from unresolved intervention");
        var next = Order(); next.Trade = "trade2"; next.Quantity = 1;
        fixture.Engine.CommitFrame("VWAP", new[] { next }, Now); fixture.Engine.ObserveLeader(Leader(next, 1, 2));
        Check(fixture.Dispatch().Single().Order.Trade == "trade2",
            "A detached old trade does not prevent a fresh strategy trade with its own identity");
        var pending = new Fixture(); pending.Engine.CommitFrame("VWAP", new[] { order }, Now); pending.Engine.ObserveLeader(Leader(order));
        pending.Dispatch();
        bool blocked = false;
        try { pending.Engine.DetachTrade(pending.Route.Key, "VWAP/trade1"); }
        catch (InvalidOperationException) { blocked = true; }
        Check(blocked, "An in-flight command must be resolved before explicit detachment");
    }

    private static void DeltaReplay()
    {
        var fixture = new Fixture(); var a = Order("A"); var b = Order("B");
        fixture.Engine.CommitFrame("VWAP", new[] { a, b }, Now);
        fixture.Engine.ObserveLeader(Leader(a, 1));
        fixture.Engine.ObserveLeader(Leader(b, 2));
        var replayed = new MirrorEngine(fixture.Journal, false);
        var restored = replayed.Routes.Single();
        Check(restored.Tickets.Count == 2 && restored.Trades.Values.Single().LeaderNet == 3,
            "Delta replay retains unchanged orders and the complete shared trade ledger");
        var snapshot = restored.Trades.Values.Single();
        Check(snapshot.AwaitingJoin, "Replay retains the explicit missed-trade recovery choice");
        var oldPolicy = snapshot.Policy.MaximumDeviationTicks;
        replayed.Configure(restored.Key, new CorrectionPolicy { MaximumDeviationTicks = 10 });
        Check(snapshot.Policy.MaximumDeviationTicks == oldPolicy && restored.Policy.MaximumDeviationTicks == 10,
            "A new correction policy applies to future trades and preserves the captured open-trade policy");
    }

    private sealed class CountingJournal : IMirrorJournal, IMirrorRecordJournal
    {
        public long DurableThrough { get; private set; }
        public string Failure { get { return null; } }
        public long Bytes;
        public long Append(string record) { Bytes += System.Text.Encoding.UTF8.GetByteCount(record); return ++DurableThrough; }
        long IMirrorRecordJournal.AppendRecord(MirrorRecord record) { return ++DurableThrough; }
        public IEnumerable<string> Replay() { return new string[0]; }
        public void Dispose() {}
    }

    private static int WarmLoadMappings(MirrorEngine engine, IMirrorJournal journal, int expected = 1000)
    {
        // These are simulated SDK acknowledgements, never native orders. The
        // load must include real physical ownership indexes and retained terms;
        // desired tickets alone are not 1,000 mapped follower orders.
        int nextId = 0;
        var warmup = Stopwatch.StartNew();
        while (warmup.ElapsedMilliseconds < 15000)
        {
            engine.Tick(Now);
            foreach (var command in engine.Ready(Now, 1000))
            {
                if (command.Action != MirrorAction.Place) throw new Exception("Unexpected load warmup command.");
                var route = engine.Routes.Single(value => value.Key == command.Route);
                string key = route.Destination + "|load-" + (++nextId).ToString(CultureInfo.InvariantCulture);
                engine.Sent(command.Id, key);
                engine.ObserveFollower(route.Key, command.OrderKey, new MirrorObservation {
                    BrokerKey = key, PhysicalFingerprint = "load-fixture:" + key, Terms = command.Order.Copy(),
                    State = MirrorState.Working, Sequence = engine.NextObservationSequence(), AtUtc = Now });
            }
            if (journal.Failure != null) throw new IOException(journal.Failure);
            int mapped = engine.Routes.Sum(route => route.Tickets.Values.Count(ticket => ticket.FollowerKey != null &&
                ticket.FollowerSeen && ticket.FollowerState == MirrorState.Working && ticket.Pending == null));
            if (mapped == expected) return mapped;
            Thread.Sleep(2);
        }
        throw new Exception("Load warmup did not establish all expected physical follower mappings.");
    }

    private static MirrorObservation LoadLeader(MirrorOrder order, int filled, long sequence)
    {
        var observation = Leader(order, filled, sequence);
        observation.BrokerKey = "Paper|" + order.Instance + "|" + order.Name;
        observation.PhysicalFingerprint = "load-fixture:" + observation.BrokerKey;
        return observation;
    }

    private static List<MirrorOrder[]> LoadFrames(MirrorEngine engine, MirrorContractIdentity soakContract = null, int instances = 10, int followers = 10,
        CorrectionPolicy quantityPolicy = null)
    {
        var frames = new List<MirrorOrder[]>();
        for (int strategy = 0; strategy < instances; ++strategy)
        {
            string instance = "Strategy" + strategy;
            for (int follower = 0; follower < followers; ++follower) engine.Register(instance, "Paper|SIM" + follower, quantityPolicy ?? new CorrectionPolicy());
            if (soakContract != null) engine.BindSource(instance, "Paper", "Leader" + strategy, soakContract);
            int count = soakContract != null && strategy == 0 ? 9 : 10;
            MirrorOrder[] frame = Enumerable.Range(0, count).Select(index => {
                var order = Order("order" + index, instance, 1, 1); order.Kind = MirrorKind.Stop; order.StopTicks = 108000 + index;
                if (soakContract != null) order.Contract = soakContract.Key;
                return order;
            }).ToArray();
            frames.Add(frame);
            engine.CommitFrame(instance, frame, Now);
            foreach (MirrorOrder order in frame) engine.ObserveLeader(LoadLeader(order, 0, engine.NextObservationSequence()));
        }
        return frames;
    }

    private static void SettlementSoak(int minutes, int intervalMs)
    {
        if (minutes < 1 || minutes > 480 || intervalMs < 1000 || intervalMs > 60000)
            throw new ArgumentOutOfRangeException("Use 1–480 minutes with a 1–60 second round-trip interval.");
        string directory = Path.Combine(Path.GetTempPath(), "aq-soak-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            using (var process = Process.GetCurrentProcess())
            {
                process.Refresh(); long initialBytes = process.PrivateMemorySize64;
                using (var journal = new MirrorJournal(Path.Combine(directory, "orders.journal")))
                {
                    var engine = new MirrorEngine(journal);
                    var contract = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", new DateTime(2026, 12, 18), .25, 1, 2);
                    var frames = LoadFrames(engine, contract);
                    WarmLoadMappings(engine, journal, 990);
                    // Keep 990 acknowledged resting orders on ten strategies and ten
                    // followers. Round trips on the remaining slot bring this to 1,000.
                    for (int warm = 1; warm <= 3; ++warm)
                        SettleRoundTrip(engine, journal, frames[0], contract.Key, "warm" + warm);
                    GC.Collect(); GC.WaitForPendingFinalizers(); GC.Collect(); process.Refresh();
                    long baselineBytes = process.PrivateMemorySize64;
                    TimeSpan startCpu = process.TotalProcessorTime;
                    var elapsed = Stopwatch.StartNew();
                    long due = 0, nextSample = 0;
                    int cycles = 0;
                    while (elapsed.Elapsed.TotalMinutes < minutes)
                    {
                        if (elapsed.ElapsedMilliseconds >= due)
                        {
                            SettleRoundTrip(engine, journal, frames[0], contract.Key, "cycle" + (++cycles));
                            due += intervalMs;
                        }
                        engine.Tick(DateTime.UtcNow);
                        if (engine.Commands.Any() || journal.Failure != null) throw new Exception("Unexpected pending or failed soak state.");
                        if (elapsed.ElapsedMilliseconds >= nextSample)
                        {
                            SoakSample(process, engine, journal, elapsed, startCpu, initialBytes, baselineBytes, cycles, false);
                            nextSample += 60000;
                        }
                        Thread.Sleep(MirrorEngine.NormalPumpIntervalMs);
                    }
                    SoakSample(process, engine, journal, elapsed, startCpu, initialBytes, baselineBytes, cycles, true);
                }
            }
        }
        finally { Directory.Delete(directory, true); }
    }

    private static void SettleRoundTrip(MirrorEngine engine, MirrorJournal journal, MirrorOrder[] standing, string contract, string episode)
    {
        foreach (bool exit in new[] { false, true })
        {
            var order = Order(exit ? "close" : "open", "Strategy0", exit ? -1 : 1, 1);
            order.Trade = episode; order.Contract = contract; order.Exit = exit;
            var now = DateTime.UtcNow;
            engine.CommitFrame(order.Instance, standing.Concat(new[] { order }), now);
            var execution = Leader(order, 1, engine.NextObservationSequence());
            execution.BrokerKey = "Paper|Leader0|" + episode + order.Name;
            execution.AtUtc = now; execution.PhysicalFingerprint = execution.BrokerKey;
            engine.ObserveLeader(execution);
            engine.Tick(now); AwaitDurable(journal);
            var commands = engine.Ready(now, 100);
            if (commands.Length != 10) throw new Exception("Round trip must reach all ten followers.");
            foreach (var command in commands)
            {
                if (command.Action != MirrorAction.Place || command.Order.Key != order.Key)
                    throw new Exception("Unrelated order in settlement soak.");
                string physical = engine.GetRoute(command.Route).Destination + "|" + episode + order.Name;
                engine.Sent(command.Id, physical);
                engine.ObserveFollower(command.Route, command.OrderKey, new MirrorObservation { Terms = command.Order.Copy(),
                    BrokerKey = physical, PhysicalFingerprint = physical, Filled = 1, AverageTicks = 108081,
                    State = MirrorState.Filled, Sequence = engine.NextObservationSequence(), AtUtc = now });
            }
        }
        engine.Tick(DateTime.UtcNow); AwaitDurable(journal);
        var limit = Stopwatch.StartNew();
        int retired = 0;
        while (retired < 10 && limit.ElapsedMilliseconds < 15000)
        {
            retired += engine.ArchiveSettled();
            if (retired < 10) Thread.Sleep(2);
        }
        if (retired != 10 || engine.Routes.Any(route => route.Paused || route.Trades.ContainsKey("Strategy0/" + episode)))
            throw new Exception("Every settled ledger must retire durably.");
        AwaitDurable(journal);
    }

    private static void SoakSample(Process process, MirrorEngine engine, MirrorJournal journal, Stopwatch elapsed,
        TimeSpan initialCpu, long initialBytes, long baselineBytes, int cycles, bool complete)
    {
        long managed = GC.GetTotalMemory(true);
        process.Refresh();
        int tickets = engine.Routes.Sum(route => route.Tickets.Count);
        if (tickets != 990 || engine.Routes.Count() != 100) throw new Exception("Active membership changed during settlement soak.");
        Console.WriteLine(string.Format(CultureInfo.InvariantCulture,
            "{{\"scope\":\"standalone reducer, real journal and retirement, synthetic fills\",\"utc\":\"{0:o}\",\"elapsed_seconds\":{1:F3},\"complete\":{2},\"settled_ledgers\":{3},\"hot_tickets\":{4},\"private_bytes\":{5},\"private_delta_after_warmup\":{6},\"managed_bytes\":{7},\"one_core_cpu_pct\":{8:F3},\"durable_sequence\":{9},\"private_delta_from_start\":{10}}}",
            DateTime.UtcNow, elapsed.Elapsed.TotalSeconds, complete ? "true" : "false", cycles * 10, tickets,
            initialBytes > 0 ? process.PrivateMemorySize64.ToString(CultureInfo.InvariantCulture) : "null",
            initialBytes > 0 ? (process.PrivateMemorySize64 - baselineBytes).ToString(CultureInfo.InvariantCulture) : "null", managed,
            (process.TotalProcessorTime - initialCpu).TotalMilliseconds / elapsed.Elapsed.TotalMilliseconds * 100, journal.DurableThrough,
            initialBytes > 0 ? (process.PrivateMemorySize64 - initialBytes).ToString(CultureInfo.InvariantCulture) : "null"));
        Console.Out.Flush();
    }

    [System.Runtime.InteropServices.DllImport("kernel32.dll")]
    private static extern uint GetCurrentThreadId();

    private static TimeSpan? WindowsCallbackCpu()
    {
        if (Environment.OSVersion.Platform != PlatformID.Win32NT) return null;
        int id = checked((int)GetCurrentThreadId());
        using (var process = Process.GetCurrentProcess())
        {
            foreach (ProcessThread thread in process.Threads)
                using (thread) if (thread.Id == id) return thread.TotalProcessorTime;
        }
        return null;
    }

    private static void MixedLoad(int rate, int seconds, int instances, int followers)
    {
        if (instances < 1 || instances > MirrorEngine.MaximumInstances || followers < 1 || followers > MirrorEngine.MaximumFollowersPerInstance)
            throw new ArgumentOutOfRangeException("Choose one to ten sources and one to ten followers.");
        int routesExpected = instances * followers;
        int lifecycleEvents = 2 * instances;
        int total = rate * seconds;
        int expectedAmendments = (total - lifecycleEvents) * followers;
        string directory = Path.Combine(Path.GetTempPath(), "aq-mixed-burst-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            using (var journal = new MirrorJournal(Path.Combine(directory, "orders.journal")))
            {
                var engine = new MirrorEngine(journal, false);
                var frames = LoadFrames(engine, null, instances, followers);
                int mapped = WarmLoadMappings(engine, journal, routesExpected * 10);
                AwaitDurable(journal);
                var receipts = new List<MirrorObservation>();
                int amendments = 0, withdrawals = 0, fills = 0;
                var lastPrice = engine.Routes.SelectMany(route => route.Tickets.Values)
                    .ToDictionary(ticket => ticket.FollowerKey, ticket => ticket.Accepted.StopTicks);
                var submittedAt = frames.SelectMany(frame => frame)
                    .ToDictionary(order => order.Key, order => new Dictionary<long, long>());
                var dispatchMs = new List<double>();
                Action<MirrorOrder> dispatched = order => dispatchMs.Add(
                    (Stopwatch.GetTimestamp() - submittedAt[order.Key][order.Revision]) * 1000.0 / Stopwatch.Frequency);
                var broker = new Broker { ModifySupported = true };
                broker.OnModify = (destination, key, order) => {
                    // Every nonterminal source revision for this fixture raises its
                    // own stop by exactly one tick. Counts alone miss swaps or repeats.
                    if (order.StopTicks != lastPrice[key] + 1)
                        throw new InvalidOperationException("Skipped, repeated or reordered stop change for " + key);
                    lastPrice[key] = order.StopTicks;
                    dispatched(order);
                    receipts.Add(new MirrorObservation { BrokerKey = key, Terms = order, State = MirrorState.Working });
                    ++amendments;
                };
                broker.OnCancel = key => {
                    MirrorRoute route; MirrorTicket ticket;
                    if (!engine.MappedFollower(key, out route, out ticket)) throw new Exception("Unmapped cancellation in burst.");
                    dispatched(ticket.Desired);
                    receipts.Add(new MirrorObservation { BrokerKey = key, Terms = ticket.Accepted.Copy(), State = MirrorState.Cancelled });
                    ++withdrawals;
                };
                var clock = new Stopwatch();
                var dispatcher = new MirrorDispatcher(engine, broker, null, route => !route.Disabled, () => Now.Add(clock.Elapsed));
                var callbacks = new List<double>();
                int submitted = 0;
                double lastPublishMs = 0, maxPublishLagMs = 0;
                long nextPump = 0;
                TimeSpan cpuStart = Process.GetCurrentProcess().TotalProcessorTime;
                clock.Start();
                try
                {
                    while (clock.ElapsedMilliseconds < seconds * 1000 + 35000)
                    {
                        long tick = clock.ElapsedMilliseconds;
                        if (submitted < total && tick >= submitted * 1000L / rate)
                        {
                            long started = Stopwatch.GetTimestamp();
                            // One source fill and one withdrawal per instance, spread across the interval.
                            int eventNumber = submitted * lifecycleEvents / total;
                            bool lifecycle = (submitted + 1) * lifecycleEvents / total != eventNumber;
                            var frame = frames[lifecycle ? eventNumber / 2 : submitted % frames.Count];
                            bool execute = lifecycle && eventNumber % 2 == 0;
                            var order = frame[lifecycle ? (execute ? 8 : 9) : submitted / frames.Count % 8];
                            if (!execute)
                            {
                                ++order.Revision;
                                submittedAt[order.Key].Add(order.Revision, started);
                                if (lifecycle) order.Withdrawn = true;
                                else ++order.StopTicks;
                                engine.CommitFrame(order.Instance, frame, Now.Add(clock.Elapsed));
                            }
                            var fact = LoadLeader(order, execute ? 1 : 0, engine.NextObservationSequence());
                            fact.AtUtc = Now.Add(clock.Elapsed);
                            if (lifecycle && !execute) fact.State = MirrorState.Cancelled;
                            engine.ObserveLeader(fact);
                            if (execute) foreach (var route in engine.RoutesFor(order.Instance))
                            {
                                var ticket = route.Tickets[order.Key];
                                receipts.Add(new MirrorObservation { BrokerKey = ticket.FollowerKey, Terms = ticket.Accepted.Copy(),
                                    Filled = 1, AverageTicks = order.StopTicks, State = MirrorState.Filled });
                            }
                            callbacks.Add((Stopwatch.GetTimestamp() - started) * 1000.0 / Stopwatch.Frequency);
                            lastPublishMs = clock.Elapsed.TotalMilliseconds;
                            maxPublishLagMs = Math.Max(maxPublishLagMs, lastPublishMs - submitted * 1000.0 / rate);
                            ++submitted;
                        }
                        if (tick >= nextPump)
                        {
                            foreach (var receipt in receipts)
                            {
                                MirrorRoute route; MirrorTicket ticket;
                                if (!engine.MappedFollower(receipt.BrokerKey, out route, out ticket)) throw new Exception("Lost mapped burst receipt.");
                                receipt.Sequence = engine.NextObservationSequence(); receipt.AtUtc = Now.Add(clock.Elapsed);
                                receipt.PhysicalFingerprint = "load-fixture:" + receipt.BrokerKey;
                                engine.ObserveFollower(route.Key, ticket.Desired.Key, receipt);
                                if (receipt.Filled != 0) ++fills;
                            }
                            receipts.Clear();
                            dispatcher.Pump(Now.Add(clock.Elapsed), 128);
                            nextPump = clock.ElapsedMilliseconds + dispatcher.NextIntervalMs;
                        }
                        if (journal.Failure != null) break;
                        if (submitted == total && !engine.Commands.Any() && receipts.Count == 0 &&
                            engine.Routes.All(route => route.Tickets.Values.All(ticket => ticket.Desired.Withdrawn ?
                                ticket.FollowerState == MirrorState.Cancelled : ticket.Desired.SameTerms(ticket.Accepted)))) break;
                        if (clock.ElapsedMilliseconds < nextPump && (submitted == total || clock.ElapsedMilliseconds < submitted * 1000L / rate)) Thread.Sleep(1);
                    }
                }
                catch (IOException)
                {
                    if (journal.Failure == null) throw;
                }
                if (journal.Failure == null) AwaitDurable(journal);
                double elapsedMs = clock.Elapsed.TotalMilliseconds;
                double cpu = (Process.GetCurrentProcess().TotalProcessorTime - cpuStart).TotalMilliseconds / elapsedMs * 100;
                callbacks.Sort();
                dispatchMs.Sort();
                var routes = engine.Routes.ToArray();
                int balanced = routes.Count(route => route.Trades.Values.Sum(trade => trade.FollowerNet) == 1 &&
                    route.Trades.Values.Sum(trade => trade.LeaderNet) == 1);
                int settled = routes.Sum(route => route.Tickets.Values.Count(ticket => ticket.Desired.Withdrawn ?
                    ticket.FollowerState == MirrorState.Cancelled : ticket.Desired.SameTerms(ticket.Accepted)));
                Console.WriteLine(string.Format(CultureInfo.InvariantCulture,
                    "{{\"scope\":\"synthetic paced source changes, including fills and withdrawals\",\"instances\":{18},\"followers_per_instance\":{19},\"target_hz\":{14},\"mapped\":{0},\"published\":{1},\"last_publish_ms\":{2:F3},\"max_publish_lag_ms\":{3:F3},\"amendments\":{4},\"expected_amendments\":{15},\"cancellations\":{5},\"follower_fills\":{6},\"balanced_routes\":{7},\"settled_tickets\":{8},\"pending\":{9},\"paused_routes\":{10},\"peak_journal_queue\":{11},\"reducer_p99_ms\":{12:F3},\"elapsed_ms\":{13:F3},\"one_core_cpu_pct\":{16:F3},\"event_to_dispatch_p99_ms\":{17:F3}",
                    mapped, submitted, lastPublishMs, maxPublishLagMs, amendments, withdrawals, fills, balanced, settled, engine.Commands.Count(),
                    routes.Count(route => route.Paused), journal.PeakQueued,
                    callbacks.Count == 0 ? -1 : callbacks[(int)Math.Ceiling(callbacks.Count * .99) - 1], elapsedMs, rate,
                    expectedAmendments, cpu, dispatchMs.Count == 0 ? -1 : dispatchMs[(int)Math.Ceiling(dispatchMs.Count * .99) - 1], instances, followers) + "}");
                if (journal.Failure != null || submitted != total || amendments != expectedAmendments || withdrawals != routesExpected || fills != routesExpected ||
                    dispatchMs.Count != amendments + withdrawals ||
                    balanced != routesExpected || settled != mapped || engine.Commands.Any() || receipts.Count != 0 || routes.Any(route => route.Paused))
                    throw new Exception("The mixed burst did not mirror every admitted event. " + journal.Failure);
            }
        }
        finally { Directory.Delete(directory, true); }
    }

    private static void IdleLoad(int seconds)
    {
        if (seconds < 1 || seconds > 300) throw new ArgumentOutOfRangeException("seconds");
        string directory = Path.Combine(Path.GetTempPath(), "aq-mirror-idle-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            using (var process = Process.GetCurrentProcess())
            {
                long processBaseline = process.PrivateMemorySize64;
                using (var journal = new MirrorJournal(Path.Combine(directory, "orders.journal")))
                {
                    var engine = new MirrorEngine(journal, false);
                    LoadFrames(engine);
                    int mapped = WarmLoadMappings(engine, journal);
                    AwaitDurable(journal);
                    var timer = Stopwatch.StartNew();
                    var dispatcher = new MirrorDispatcher(engine, new Broker(), null, route => !route.Disabled, () => Now.Add(timer.Elapsed));
                    int dispatches = dispatcher.Pump(Now), callbacks = 0;
                    GC.GetTotalMemory(true);
                    process.Refresh();
                    long privateAtStart = process.PrivateMemorySize64;
                    TimeSpan cpuStart = process.TotalProcessorTime;
                    timer.Restart();
                    while (timer.Elapsed.TotalSeconds < seconds)
                    {
                        Thread.Sleep(dispatcher.NextIntervalMs);
                        dispatches += dispatcher.Pump(Now.Add(timer.Elapsed));
                        ++callbacks;
                    }
                    timer.Stop();
                    process.Refresh();
                    double cpu = (process.TotalProcessorTime - cpuStart).TotalMilliseconds * 100 / timer.Elapsed.TotalMilliseconds;
                    if (mapped != 1000 || dispatches != 0 || engine.Commands.Any() || engine.Routes.Any(route => route.Paused))
                        throw new InvalidOperationException("Idle paper fixture changed its mapped orders.");
                    Console.WriteLine(string.Format(CultureInfo.InvariantCulture,
                        "{{\"scope\":\"idle adaptive dispatcher with 1000 mapped working orders and a real journal, no SDK installation or market data\",\"mapped\":{0},\"timer_callbacks\":{1},\"elapsed_ms\":{2:F3},\"one_core_cpu_pct\":{3:F3},\"private_delta_after_mapping\":{4},\"private_delta_during_idle\":{5},\"dispatches\":{6}}}",
                        mapped, callbacks, timer.Elapsed.TotalMilliseconds, cpu, privateAtStart - processBaseline,
                        process.PrivateMemorySize64 - privateAtStart, dispatches));
                }
            }
        }
        finally { Directory.Delete(directory, true); }
    }

    private static void DispatchLoad(int seconds)
    {
        if (seconds < 1 || seconds > 120) throw new ArgumentOutOfRangeException("seconds");
        string directory = Path.Combine(Path.GetTempPath(), "aq-mirror-dispatch-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            using (var journal = new MirrorJournal(Path.Combine(directory, "orders.journal")))
            {
                var engine = new MirrorEngine(journal, false);
                var frames = LoadFrames(engine);
                int mapped = WarmLoadMappings(engine, journal);
                AwaitDurable(journal);
                var sentAt = new Dictionary<string, Dictionary<long, long>>();
                foreach (var frame in frames) foreach (var order in frame) sentAt.Add(order.Key, new Dictionary<long, long>());
                var timings = new List<double>();
                var frameTimings = new List<double>();
                var observationTimings = new List<double>();
                var eligible = new List<double>();
                var acknowledgements = new List<KeyValuePair<string, MirrorOrder>>();
                var broker = new Broker { ModifySupported = true };
                var elapsed = new Stopwatch();
                broker.OnModify = (destination, key, order) => {
                    long start = sentAt[order.Key][order.Revision];
                    eligible.Add((Stopwatch.GetTimestamp() - start) * 1000.0 / Stopwatch.Frequency);
                    acknowledgements.Add(new KeyValuePair<string, MirrorOrder>(key, order));
                };
                var dispatcher = new MirrorDispatcher(engine, broker, null, route => !route.Disabled, () => Now.Add(elapsed.Elapsed));
                int published = 0, expected = seconds * 100, dispatched = 0;
                long nextPump = dispatcher.NextIntervalMs, maxPhysicalPending = 0;
                long beforeBytes = GC.GetTotalMemory(true);
                int[] beforeGc = Enumerable.Range(0, 3).Select(GC.CollectionCount).ToArray();
                var callbackBefore = WindowsCallbackCpu();
                TimeSpan beforeCpu = Process.GetCurrentProcess().TotalProcessorTime;
                long ackTicks = 0, pumpTicks = 0;
                int overTwoMs = 0, overTwoMsWithCollection = 0;
                elapsed.Start();
                while (elapsed.ElapsedMilliseconds < seconds * 1000 + 15000)
                {
                    long when = elapsed.ElapsedMilliseconds;
                    if (published < expected && when >= published * 10)
                    {
                        var frame = frames[published % frames.Count]; var order = frame[(published / frames.Count) % frame.Length];
                        ++order.Revision; ++order.StopTicks;
                        int collectionsBeforePublish = GC.CollectionCount(0);
                        long started = Stopwatch.GetTimestamp();
                        sentAt[order.Key].Add(order.Revision, started);
                        engine.CommitFrame(order.Instance, frame, Now.AddMilliseconds(when));
                        long frameEnd = Stopwatch.GetTimestamp();
                        var update = LoadLeader(order, 0, engine.NextObservationSequence()); update.AtUtc = Now.AddMilliseconds(when);
                        engine.ObserveLeader(update);
                        long end = Stopwatch.GetTimestamp();
                        double publishMs = (end - started) * 1000.0 / Stopwatch.Frequency;
                        timings.Add(publishMs);
                        if (publishMs >= 2)
                        {
                            ++overTwoMs;
                            if (GC.CollectionCount(0) != collectionsBeforePublish) ++overTwoMsWithCollection;
                        }
                        frameTimings.Add((frameEnd - started) * 1000.0 / Stopwatch.Frequency);
                        observationTimings.Add((end - frameEnd) * 1000.0 / Stopwatch.Frequency);
                        ++published;
                    }
                    if (when >= nextPump)
                    {
                        // Model acknowledgements on the next elected timer. Broker blocking is zero.
                        long ackStart = Stopwatch.GetTimestamp();
                        foreach (var ack in acknowledgements)
                        {
                            MirrorRoute route; MirrorTicket ticket;
                            if (!engine.MappedFollower(ack.Key, out route, out ticket)) throw new Exception("Missing synthetic mapping");
                            engine.ObserveFollower(route.Key, ticket.Desired.Key, new MirrorObservation { BrokerKey = ack.Key,
                                PhysicalFingerprint = "load-fixture:" + ack.Key, Terms = ack.Value, State = MirrorState.Working,
                                Sequence = engine.NextObservationSequence(), AtUtc = Now.Add(elapsed.Elapsed) });
                        }
                        acknowledgements.Clear();
                        long pumpStart = Stopwatch.GetTimestamp();
                        ackTicks += pumpStart - ackStart;
                        dispatched += dispatcher.Pump(Now.Add(elapsed.Elapsed), 128);
                        pumpTicks += Stopwatch.GetTimestamp() - pumpStart;
                        maxPhysicalPending = Math.Max(maxPhysicalPending, acknowledgements.Count);
                        nextPump = elapsed.ElapsedMilliseconds + dispatcher.NextIntervalMs;
                    }
                    if (journal.Failure != null) throw new IOException(journal.Failure);
                    if (published == expected && acknowledgements.Count == 0 && !engine.Commands.Any() &&
                        engine.Routes.All(route => route.Tickets.Values.All(ticket => ticket.Desired.SameTerms(ticket.Accepted)))) break;
                    if (elapsed.ElapsedMilliseconds < nextPump && (published == expected || elapsed.ElapsedMilliseconds < published * 10)) Thread.Sleep(1);
                }
                AwaitDurable(journal);
                elapsed.Stop();
                double cpu = (Process.GetCurrentProcess().TotalProcessorTime - beforeCpu).TotalMilliseconds / elapsed.Elapsed.TotalMilliseconds * 100;
                var callbackCpu = WindowsCallbackCpu() - callbackBefore;
                double? callbackPct = callbackCpu.HasValue ? (double?)(callbackCpu.Value.TotalMilliseconds * 100 / elapsed.Elapsed.TotalMilliseconds) : null;
                int[] gc = Enumerable.Range(0, 3).Select(i => GC.CollectionCount(i) - beforeGc[i]).ToArray();
                double retained = GC.GetTotalMemory(true) - beforeBytes;
                int lagging = engine.Routes.Sum(route => route.Tickets.Values.Count(ticket => !ticket.Desired.SameTerms(ticket.Accepted)));
                eligible.Sort(); timings.Sort(); frameTimings.Sort(); observationTimings.Sort();
                int percentile = (int)Math.Ceiling(timings.Count * .99) - 1;
                string componentTimings = string.Format(CultureInfo.InvariantCulture,
                    ",\"authored_frame_p99_ms\":{0:F3},\"accepted_observation_p99_ms\":{1:F3},\"callbacks_at_least_2ms\":{2},\"slow_callbacks_overlapping_collection\":{3}",
                    frameTimings[percentile], observationTimings[percentile], overTwoMs, overTwoMsWithCollection);
                Console.WriteLine(string.Format(CultureInfo.InvariantCulture,
                    "{{\"scope\":\"adaptive host timer, real journal and dispatcher, synthetic next-timer acknowledgements, amendments only\",\"mapped\":{0},\"updates\":{1},\"expected_amendments\":{2},\"dispatched\":{3},\"unsettled_tickets\":{4},\"reducer_p99_ms\":{5:F3},\"event_to_dispatch_p99_ms\":{6:F3},\"one_core_cpu_pct\":{7:F3},\"elapsed_ms\":{8:F3},\"gc_collections\":[{9}],\"managed_retained_delta_bytes\":{10},\"largest_ack_batch\":{11},\"callback_thread_cpu_pct\":{12},\"other_threads_cpu_pct\":{13},\"publish_wall_ms\":{14:F3},\"ack_wall_ms\":{15:F3},\"pump_wall_ms\":{16:F3}",
                    mapped, published, expected * 10, dispatched, lagging, timings[(int)Math.Ceiling(timings.Count * .99) - 1],
                    eligible.Count == 0 ? -1 : eligible[(int)Math.Ceiling(eligible.Count * .99) - 1], cpu, elapsed.Elapsed.TotalMilliseconds,
                    string.Join(",", gc), retained, maxPhysicalPending,
                    callbackPct.HasValue ? callbackPct.Value.ToString("F3", CultureInfo.InvariantCulture) : "null",
                    callbackPct.HasValue ? (cpu - callbackPct.Value).ToString("F3", CultureInfo.InvariantCulture) : "null",
                    timings.Sum(), ackTicks * 1000.0 / Stopwatch.Frequency, pumpTicks * 1000.0 / Stopwatch.Frequency) + componentTimings + "}");
                if (published != expected || dispatched != expected * 10 || eligible.Count != dispatched || lagging != 0 ||
                    engine.Commands.Any() || acknowledgements.Count != 0 || engine.Routes.Any(route => route.Paused))
                    throw new Exception("Synthetic dispatch load did not reconcile every physical amendment.");
            }
        }
        finally { Directory.Delete(directory, true); }
    }

    private static void Benchmark()
    {
        var journal = new CountingJournal();
        var engine = new MirrorEngine(journal, false);
        var frames = LoadFrames(engine);
        int mappedOrders = WarmLoadMappings(engine, journal);
        GC.Collect();
        long before = GC.GetTotalMemory(true);
        var elapsed = Stopwatch.StartNew();
        var timings = new double[1000];
        long startBytes = journal.Bytes;
        for (int update = 0; update < timings.Length; ++update)
        {
            MirrorOrder[] frame = frames[update % frames.Count];
            MirrorOrder order = frame[(update / frames.Count) % frame.Length];
            ++order.Revision; ++order.StopTicks;
            long start = Stopwatch.GetTimestamp();
            engine.CommitFrame(order.Instance, frame, Now.AddMilliseconds(update));
            engine.ObserveLeader(LoadLeader(order, 0, engine.NextObservationSequence()));
            timings[update] = (Stopwatch.GetTimestamp() - start) * 1000.0 / Stopwatch.Frequency;
        }
        elapsed.Stop();
        long retained = GC.GetTotalMemory(true) - before;
        Array.Sort(timings);
        Console.WriteLine(string.Format(CultureInfo.InvariantCulture,
            "{{\"scope\":\"local reducer and immutable record handoff, excluding journal serialization, SDK dispatch and IO\",\"mapping_source\":\"simulated SDK acknowledgements\",\"strategies\":10,\"followers\":10,\"mapped_orders\":{3},\"updates\":1000,\"elapsed_ms\":{0:F3},\"p99_ms\":{1:F3},\"retained_delta_bytes\":{2}}}",
            elapsed.Elapsed.TotalMilliseconds, timings[989], retained, mappedOrders));
    }

    private static void JournalLoad(int seconds)
    {
        if (seconds < 1 || seconds > 3600) throw new ArgumentOutOfRangeException("seconds");
        string directory = Path.Combine(Path.GetTempPath(), "aq-mirror-load-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            using (var journal = new MirrorJournal(Path.Combine(directory, "orders.journal")))
            {
                var engine = new MirrorEngine(journal, false);
                var frames = LoadFrames(engine);
                int mappedOrders = WarmLoadMappings(engine, journal);
                var warmup = Stopwatch.StartNew();
                while (journal.DurableThrough < journal.EnqueuedThrough && journal.Failure == null && warmup.ElapsedMilliseconds < 15000) Thread.Sleep(5);
                if (journal.Failure != null || journal.DurableThrough < journal.EnqueuedThrough) throw new IOException("Journal warmup did not drain: " + journal.Failure);
                int updates = seconds * 100;
                var callbacks = new double[updates];
                var durableLags = new List<double>();
                var awaiting = new Queue<Tuple<long, long>>();
                GC.Collect(); long memoryBefore = GC.GetTotalMemory(true);
                TimeSpan cpuBefore = Process.GetCurrentProcess().TotalProcessorTime;
                var elapsed = Stopwatch.StartNew();
                for (int index = 0; index < updates; ++index)
                {
                    int sleep = (int)(index * 10 - elapsed.ElapsedMilliseconds);
                    if (sleep > 0) Thread.Sleep(sleep);
                    MirrorOrder[] frame = frames[index % frames.Count];
                    MirrorOrder order = frame[(index / frames.Count) % frame.Length];
                    ++order.Revision; ++order.StopTicks;
                    long start = Stopwatch.GetTimestamp();
                    engine.CommitFrame(order.Instance, frame, Now.AddMilliseconds(index * 10));
                    engine.ObserveLeader(LoadLeader(order, 0, engine.NextObservationSequence()));
                    callbacks[index] = (Stopwatch.GetTimestamp() - start) * 1000.0 / Stopwatch.Frequency;
                    awaiting.Enqueue(Tuple.Create(journal.EnqueuedThrough, start));
                    while (awaiting.Count > 0 && awaiting.Peek().Item1 <= journal.DurableThrough)
                        durableLags.Add((Stopwatch.GetTimestamp() - awaiting.Dequeue().Item2) * 1000.0 / Stopwatch.Frequency);
                    if (journal.Failure != null) throw new IOException(journal.Failure);
                }
                while (awaiting.Count > 0 && elapsed.ElapsedMilliseconds < seconds * 1000 + 15000)
                {
                    while (awaiting.Count > 0 && awaiting.Peek().Item1 <= journal.DurableThrough)
                        durableLags.Add((Stopwatch.GetTimestamp() - awaiting.Dequeue().Item2) * 1000.0 / Stopwatch.Frequency);
                    if (journal.Failure != null) throw new IOException(journal.Failure);
                    Thread.Sleep(2);
                }
                elapsed.Stop();
                double cpu = (Process.GetCurrentProcess().TotalProcessorTime - cpuBefore).TotalMilliseconds / elapsed.Elapsed.TotalMilliseconds * 100;
                long retained = GC.GetTotalMemory(true) - memoryBefore;
                Array.Sort(callbacks); durableLags.Sort();
                Console.WriteLine(string.Format(CultureInfo.InvariantCulture,
                    "{{\"scope\":\"local reducer plus real journal worker, checksums, fsync and automatic compaction; no SDK or broker\",\"mapping_source\":\"simulated SDK acknowledgements\",\"leader_changes_per_second\":100,\"mapped_orders\":{8},\"updates\":{0},\"elapsed_ms\":{1:F3},\"callback_p99_ms\":{2:F3},\"durability_p99_ms\":{3:F3},\"cpu_percent_one_core\":{4:F3},\"retained_delta_bytes\":{5},\"peak_queue_including_warmup\":{6},\"undrained_updates\":{7}}}",
                    updates, elapsed.Elapsed.TotalMilliseconds, callbacks[(int)(updates * .99) - 1],
                    durableLags.Count == 0 ? -1 : durableLags[(int)Math.Ceiling(durableLags.Count * .99) - 1], cpu, retained, journal.PeakQueued, awaiting.Count, mappedOrders));
                if (awaiting.Count != 0) throw new IOException("Journal load did not drain.");
            }
        }
        finally { Directory.Delete(directory, true); }
    }

    private sealed class DeferredJournal : IMirrorJournal, IMirrorRecordJournal
    {
        public readonly List<MirrorRecord> Records = new List<MirrorRecord>();
        public long DurableThrough { get { return 0; } }
        public string Failure { get { return null; } }
        public long Append(string record) { throw new Exception("Expected a frozen record handoff."); }
        long IMirrorRecordJournal.AppendRecord(MirrorRecord record) { Records.Add(record); return Records.Count; }
        public IEnumerable<string> Replay() { return new string[0]; }
        public void Dispose() {}
    }

    private static void FrozenJournalRecords()
    {
        var journal = new DeferredJournal(); var engine = new MirrorEngine(journal, false);
        var route = engine.Register("VWAP", "Paper|SIM002", new CorrectionPolicy());
        var order = Order(); engine.CommitFrame("VWAP", new[] { order }, Now);
        MirrorRecord beforeFill = journal.Records.Last();
        engine.ObserveLeader(Leader(order, 2));
        MirrorRecord afterFill = journal.Records.Last();
        engine.ObserveLeader(Leader(order, 4, 2));
        Check(beforeFill.Route.Tickets.Values.Single().LeaderFilled == 0,
            "Later fills cannot mutate a queued decision record before the writer serializes it");
        Check(afterFill.Route.Tickets.Values.Single().LeaderFilled == 2 && afterFill.Route.Tickets.Values.Single().LeaderFills.Values.Single() == 2,
            "Queued per-order fill dictionaries are independent of live mutable state");
        var prior = afterFill.Route.Tickets.Values.Single();
        var latest = journal.Records.Last().Route.Tickets.Values.Single();
        Check(ReferenceEquals(prior.FollowerFills, latest.FollowerFills) && !ReferenceEquals(prior.LeaderFills, latest.LeaderFills) &&
            prior.LeaderFills.Values.Single() == 2 && latest.LeaderFills.Values.Single() == 4,
            "A revision shares only unchanged frozen dictionaries and an earlier fill stays immutable");
        var restored = latest.Copy(); restored.FollowerFills.Add("new", 1);
        Check(!latest.FollowerFills.ContainsKey("new"), "Restoring a hot copy never mutates a frozen dictionary");
        engine.Configure(route.Key, new CorrectionPolicy { MaximumDeviationTicks = 20 });
        Check(afterFill.Route.Policy.MaximumDeviationTicks == 4 && route.Policy.MaximumDeviationTicks == 20,
            "Queued policy snapshots remain immutable across configuration edits");
    }

    private static void AwaitHistory(MirrorHistoryStore.Work work)
    {
        var elapsed = Stopwatch.StartNew();
        while (!work.Complete && elapsed.ElapsedMilliseconds < 5000) Thread.Sleep(2);
        Check(work.Complete && work.Failure == null, "Cold-history work must finish on the existing journal writer: " + work.Failure);
    }

    private static void AwaitDurable(MirrorJournal journal)
    {
        var elapsed = Stopwatch.StartNew();
        while (journal.DurableThrough < journal.EnqueuedThrough && journal.Failure == null && elapsed.ElapsedMilliseconds < 5000) Thread.Sleep(2);
        Check(journal.Failure == null && journal.DurableThrough == journal.EnqueuedThrough, "Execution records must reach the durable barrier");
    }

    private static void DurableRetirementAndLateFill()
    {
        string directory = Path.Combine(Path.GetTempPath(), "aq-mirror-retire-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory); string path = Path.Combine(directory, "orders.journal");
        try
        {
          using (var journal = new MirrorJournal(path))
          {
            var engine = new MirrorEngine(journal); var route = engine.Register("VWAP", "Paper|A", new CorrectionPolicy());
            var contract = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", new DateTime(2026, 12, 18), .25, 1, 2);
            engine.BindSource("VWAP", "Paper", "Lead", contract);
            var entry = Order(quantity: 1); entry.Trade = "1"; entry.Contract = contract.Key;
            Action<MirrorOrder, int, string, MirrorState> leader = (order, filled, key, state) => engine.ObserveLeader(new MirrorObservation {
                Terms = order.Copy(), BrokerKey = "Paper|Lead|" + key, PhysicalFingerprint = "source-" + key,
                Filled = filled, AverageTicks = 108000, State = state, AtUtc = Now, Sequence = engine.NextObservationSequence() });
            Action<MirrorCommand, string, int, MirrorState> follower = (command, key, filled, state) => {
                engine.Sent(command.Id, "Paper|A|" + key);
                engine.ObserveFollower(route.Key, command.OrderKey, new MirrorObservation { Terms = command.Order.Copy(),
                    BrokerKey = "Paper|A|" + key, PhysicalFingerprint = "follower-" + key, Filled = filled,
                    AverageTicks = 108000, State = state, AtUtc = Now, Sequence = engine.NextObservationSequence() }); };
            Func<MirrorCommand> take = () => { engine.Tick(Now); AwaitDurable(journal); return engine.Ready(Now, 10).Single(); };
            engine.CommitFrame("VWAP", new[] { entry }, Now); leader(entry, 1, "1", MirrorState.Filled);
            follower(take(), "2", 1, MirrorState.Filled);
            var stop = Order("stop", side: -1, quantity: 1); stop.Trade = "1"; stop.Contract = contract.Key;
            stop.Exit = true; stop.Kind = MirrorKind.Stop; stop.StopTicks = 107900;
            engine.CommitFrame("VWAP", new[] { entry, stop }, Now); leader(stop, 0, "3", MirrorState.Working);
            var stopCommand = take(); follower(stopCommand, "4", 0, MirrorState.Working);
            var exit = Order("close", side: -1, quantity: 1); exit.Trade = "1"; exit.Contract = contract.Key; exit.Exit = true;
            engine.CommitFrame("VWAP", new[] { exit }, Now); leader(exit, 1, "5", MirrorState.Filled);
            leader(stop, 0, "3", MirrorState.Cancelled);
            // The authored withdrawal/cancellation barrier precedes the market
            // close. Acknowledge every physical cancellation before its fill.
            var first = take();
            if (first.Action == MirrorAction.Cancel)
            { follower(first, "4", 0, MirrorState.Cancelled); first = take(); }
            follower(first, "6", 1, MirrorState.Filled);
            engine.Tick(Now); AwaitDurable(journal);
            Check(engine.ArchiveSettled() == 0 && route.Trades.Count == 1,
                "Retirement queues durable ownership without immediately erasing hot state");
            engine.ObserveFollower(route.Key, stop.Key, new MirrorObservation { Terms = stopCommand.Order.Copy(),
                BrokerKey = "Paper|A|4", PhysicalFingerprint = "follower-4", Filled = 1, AverageTicks = 107900,
                State = MirrorState.Filled, AtUtc = Now, Sequence = engine.NextObservationSequence() });
            for (int retry = 0; retry < 100; ++retry) { engine.ArchiveSettled(); Thread.Sleep(2); }
            Check(route.Trades[entry.TradeKey].FollowerNet == -1 && route.Tickets.ContainsKey(stop.Key),
                "A late fill during the disk write prevents an old settled snapshot from erasing live exposure");
            engine.Pause(route.Key, "Explicit late-fill cleanup");
            var cleanup = entry.Copy(); cleanup.Name = "manual-close"; cleanup.Exit = true;
            engine.AttributeFollowerClose(route.Key, entry.TradeKey, new MirrorObservation { Terms = cleanup,
                BrokerKey = "Paper|A|7", PhysicalFingerprint = "follower-7", Filled = 1, AverageTicks = 108000,
                State = MirrorState.Filled, AtUtc = Now, Sequence = engine.NextObservationSequence() }, true);
            int retired = 0; var elapsed = Stopwatch.StartNew();
            while (retired == 0 && elapsed.ElapsedMilliseconds < 5000) { retired += engine.ArchiveSettled(); Thread.Sleep(2); }
            Check(retired == 1 && route.Tickets.Count == 0 && route.Trades.Count == 0 && engine.CurrentEpisode("VWAP") == 2,
                "Verified cold ownership allows settled hot state to retire while retaining the episode high-water mark");
            AwaitDurable(journal);
            bool rebound = false;
            try { engine.BindSource("VWAP", "Paper", "AnotherLead", contract); } catch (InvalidOperationException) { rebound = true; }
            Check(rebound, "Retired history still prevents silent source-account rebinding");
            var lookup = journal.History.Find(true, "Paper|Lead|3", "source-3"); AwaitHistory(lookup);
            Check(lookup.Matches.Single().Tickets[stop.Key].FollowerFilled == 1,
                "Cold ownership selects the latest verified snapshot rather than an earlier uncommitted retirement attempt");
          }
          using (var journal = new MirrorJournal(path))
          {
            var engine = new MirrorEngine(journal); var route = engine.Routes.Single();
            Check(route.Trades.Count == 0 && route.Tickets.Count == 0 && engine.CurrentEpisode("VWAP") == 2,
                "A fresh reducer recovers the durable removal and episode high-water mark");
            var lookup = journal.History.Find(true, "Paper|Lead|3", "source-3"); AwaitHistory(lookup);
            var snapshot = lookup.Matches.Single(); var tradeKey = snapshot.Trades.Keys.Single();
            Check(engine.RestoreHistoricalTrade(snapshot) && route.Paused,
                "Late activity after restart restores its exact old ledger in isolation");
            long next = engine.NextObservationSequence();
            Check(snapshot.Tickets.Values.All(ticket => next > ticket.FollowerSequence && next > ticket.LeaderSequence),
                "Restoring cold tickets after restart advances the physical observation clock past their watermarks");
            var observation = new MirrorObservation { Terms = engine.MappedSource("VWAP", "Paper|Lead|3", "source-3"),
                BrokerKey = "Paper|Lead|3", PhysicalFingerprint = "source-3", State = MirrorState.Filled,
                AtUtc = Now, AverageTicks = 107900, Sequence = next, Filled = 1 };
            engine.ObserveLeader(observation); engine.ObserveLeader(observation);
            Check(route.Trades[tradeKey].LeaderNet == -1 && route.Trades[tradeKey].FollowerNet == 0 && !engine.Commands.Any(),
                "A late retired source fill is allocated once and creates no automatic follower trade");
            engine.ArchiveSettled();
            // A lookup on the same writer acts as a FIFO barrier for any
            // retirement erroneously queued while the late exposure is open.
            AwaitHistory(journal.History.Find(false, "Paper|A|4", "follower-4"));
            Check(engine.ArchiveSettled() == 0 && route.Trades.ContainsKey(tradeKey),
                "A late execution reopening source exposure remains under active reconciliation");
          }
        }
        finally { Directory.Delete(directory, true); }
    }

    private static void ColdPhysicalHistory()
    {
        string directory = Path.Combine(Path.GetTempPath(), "aq-mirror-cold-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory); string path = Path.Combine(directory, "orders.journal");
        var entry = Order(quantity: 1); var route = new MirrorRoute { Key = "VWAP@Paper|A", Instance = "VWAP", Destination = "Paper|A", Policy = new CorrectionPolicy() };
        var trade = new MirrorTrade { Key = entry.TradeKey, Contract = entry.Contract, LeaderNet = 0, FollowerNet = 0, Terminal = true, Policy = new CorrectionPolicy() };
        route.Trades.Add(trade.Key, trade);
        var ticket = new MirrorTicket { Desired = entry.Copy(), Accepted = entry.Copy(), LeaderAccepted = entry.Copy(),
            LeaderKey = "Paper|Lead|1", FollowerKey = "Paper|A|2", LeaderFilled = 1, FollowerFilled = 1,
            LeaderState = MirrorState.Filled, FollowerState = MirrorState.Filled, LeaderSeen = true, FollowerSeen = true, Closed = true };
        ticket.LeaderFingerprints.Add(ticket.LeaderKey, "source-proof"); ticket.FollowerFingerprints.Add(ticket.FollowerKey, "follower-proof");
        ticket.LeaderFills.Add(ticket.LeaderKey, 1); ticket.FollowerFills.Add(ticket.FollowerKey, 1);
        ticket.LeaderPhysicalTerms.Add(ticket.LeaderKey, entry.Copy()); ticket.FollowerPhysicalTerms.Add(ticket.FollowerKey, entry.Copy());
        route.Tickets.Add(entry.Key, ticket);
        var exit = entry.Copy(); exit.Name = "close"; exit.Side = -1; exit.Exit = true;
        var exitTicket = new MirrorTicket { Desired = exit, Accepted = exit, LeaderAccepted = exit,
            LeaderKey = "Paper|Lead|3", FollowerKey = "Paper|A|4", LeaderFilled = 1, FollowerFilled = 1,
            LeaderState = MirrorState.Filled, FollowerState = MirrorState.Filled, LeaderSeen = true, FollowerSeen = true, Closed = true };
        exitTicket.LeaderFingerprints.Add(exitTicket.LeaderKey, "source-exit-proof"); exitTicket.FollowerFingerprints.Add(exitTicket.FollowerKey, "follower-exit-proof");
        exitTicket.LeaderFills.Add(exitTicket.LeaderKey, 1); exitTicket.FollowerFills.Add(exitTicket.FollowerKey, 1);
        exitTicket.LeaderPhysicalTerms.Add(exitTicket.LeaderKey, exit); exitTicket.FollowerPhysicalTerms.Add(exitTicket.FollowerKey, exit);
        route.Tickets.Add(exit.Key, exitTicket);
        try
        {
            using (var journal = new MirrorJournal(path))
            {
                var missing = journal.History.Find(false, ticket.FollowerKey, "follower-proof"); AwaitHistory(missing);
                Check(missing.Matches.Length == 0 && journal.History.IsCurrentMiss(missing), "Missing cold history is explicit before any retirement");
                var retained = journal.History.Retain(route, 17); AwaitHistory(retained);
                Check(!journal.History.IsCurrentMiss(missing), "A previously unallocated physical order cannot be allocated after its original trade retires");
                Check(journal.EnqueuedThrough == 0 && retained.PayloadHash.Length == 64,
                    "Writing cold ownership alone cannot erase or acknowledge active execution records");
                var follower = journal.History.Find(false, ticket.FollowerKey, "follower-proof"); AwaitHistory(follower);
                Check(follower.Matches.Length == 1 && follower.Matches[0].Tickets[entry.Key].FollowerFills[ticket.FollowerKey] == 1,
                    "Cold lookup recovers exact strategy/trade ownership and execution watermarks, invalidating an earlier cached miss");
                var source = journal.History.Find(true, ticket.LeaderKey, "source-proof"); AwaitHistory(source);
                Check(source.Matches.Single().Instance == "VWAP", "The leader's physical proof has its own independent lookup");
                var reread = journal.History.Find(true, ticket.LeaderKey, "source-proof"); AwaitHistory(reread);
                Check(!ReferenceEquals(reread, source), "Completed lookups leave the heavy trade graph with its requester only");
                var reused = journal.History.Find(false, ticket.FollowerKey, "different-generation"); AwaitHistory(reused);
                Check(reused.Matches.Length == 0, "Reused local IDs cannot borrow retired ownership without the matching fingerprint");
            }
            using (var journal = new MirrorJournal(path))
            {
                var reopened = journal.History.Find(false, ticket.FollowerKey, "follower-proof"); AwaitHistory(reopened);
                Check(reopened.Matches.Single().Trades[trade.Key].Terminal,
                    "Cold physical ownership survives closing and reopening the ordinary journal");
            }
            string physical = new MirrorHistoryStore(path + ".history", null).PhysicalDirectory(false, ticket.FollowerKey, "follower-proof");
            File.AppendAllText(Directory.GetFiles(physical, "*.aqm").Single(), "corrupt");
            using (var journal = new MirrorJournal(path))
            {
                var corrupt = journal.History.Find(false, ticket.FollowerKey, "follower-proof");
                var elapsed = Stopwatch.StartNew(); while (!corrupt.Complete && elapsed.ElapsedMilliseconds < 5000) Thread.Sleep(2);
                Check(corrupt.Complete && corrupt.Failure != null && corrupt.Failure.Contains("checksum"),
                    "Corrupt cold data fails visibly instead of returning an empty or invented ownership proof");
            }
        }
        finally { Directory.Delete(directory, true); }
    }

    private static void ColdLookupDuringStartupIndex()
    {
        string directory = Path.Combine(Path.GetTempPath(), "aq-mirror-index-" + Guid.NewGuid().ToString("N"));
        var initial = new MirrorHistoryStore(directory, null);
        try
        {
            for (int i = 0; i < 160; ++i)
                Directory.CreateDirectory(initial.PhysicalDirectory(false, "Paper|A|" + i, "settled-proof"));
            var reopened = new MirrorHistoryStore(directory, null);
            try
            {
                const string missingKey = "Paper|A|new-physical";
                const string missingFingerprint = "new-proof";
                Check(reopened.MayContain(false, missingKey, missingFingerprint),
                    "The incomplete archive index does not waive an exact physical ownership check");
                var lookup = reopened.Find(false, missingKey, missingFingerprint);
                for (int i = 0; i < 3; ++i) reopened.ProcessOne();
                Check(lookup.Complete && lookup.Failure == null && lookup.Matches.Length == 0 && reopened.IsCurrentMiss(lookup),
                    "An exact ownership lookup must finish without waiting for every archive directory to be indexed");
                Check(reopened.MayContain(false, missingKey, missingFingerprint),
                    "Cold absence is still checked exactly while startup indexing is in progress");
                for (int i = 0; i < 8; ++i) reopened.ProcessOne();
                Check(!reopened.MayContain(false, missingKey, missingFingerprint) &&
                    reopened.MayContain(false, "Paper|A|159", "settled-proof"),
                    "Indexing continues after the exact lookup and preserves old physical candidates");
            }
            finally { reopened.Close(); }
        }
        finally { initial.Close(); Directory.Delete(directory, true); }
    }

    private static void CachedOrderIdentity()
    {
        var order = Order(); string original = order.Key;
        Check(ReferenceEquals(original, order.Key) && order.TradeKey == "VWAP/trade1",
            "Repeated identity reads reuse their bounded per-order cached strings");
        var copy = order.Copy(); copy.Name = "changed";
        Check(copy.Key == "VWAP/trade1/changed" && order.Key == original,
            "Changing a copied logical name cannot reuse its parent's cached key");
        copy.Trade = "trade2"; copy.Instance = "Other";
        Check(copy.TradeKey == "Other/trade2" && copy.Key == "Other/trade2/changed",
            "Trade and instance changes invalidate both derived identity strings");
        var replay = MirrorCodec.Read<MirrorOrder>(MirrorCodec.Write(copy));
        Check(replay.Key == copy.Key && replay.TradeKey == copy.TradeKey,
            "Derived identity caches do not change the durable order contract");
    }

    private static void CorrectedEntryCannotReplay()
    {
        var f = new Fixture(); var entry = Order();
        f.Engine.Configure(f.Route.Key, new CorrectionPolicy { Entries = true, EntryDelayMs = 0 });
        f.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        f.Engine.ObserveLeader(Leader(entry, 4));
        DateTime at = Now.AddSeconds(2);
        f.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = at });
        var correction = f.Dispatch(at).Single();
        Check(correction.Correction, "The configured entry correction handles the confirmed missing execution");
        f.Acknowledge(correction, "automatic-entry-correction", 4, MirrorState.Filled);
        Check(f.Dispatch(at).Length == 0,
            "A filled automatic entry correction must not replay the original fully executed entry");
    }

    private static void ReconnectedWorkingEntry()
    {
        foreach (bool restart in new[] { false, true })
        foreach (string evidence in new[] { "matched", "missing", "reused", "extraFill", "sibling" })
        {
            var f = new Fixture(); var stop = Order();
            stop.Kind = MirrorKind.Stop; stop.StopTicks = 108090;
            f.Engine.CommitFrame("VWAP", new[] { stop }, Now);
            var lead = Leader(stop, 1); lead.PhysicalFingerprint = "source incarnation";
            f.Engine.ObserveLeader(lead);
            var cmd = f.Dispatch().Single();
            f.Engine.Sent(cmd.Id, "follower-stop");
            f.Engine.ObserveFollower(f.Route.Key, stop.Key, new MirrorObservation {
                BrokerKey = "follower-stop", PhysicalFingerprint = "follower incarnation", Terms = stop.Copy(),
                State = MirrorState.Working, Filled = 1, AverageTicks = 108080, AtUtc = Now, Sequence = 1 });
            f.Engine.Connection(f.Route.Destination, false);
            var engine = restart ? new MirrorEngine(f.Journal) : f.Engine;
            var route = engine.Routes.Single(); var trade = route.Trades[stop.TradeKey];
            var amend = stop.Copy(); amend.Revision++; amend.StopTicks++;
            var sibling = stop.Copy(); sibling.Name = "Uncopied entry";
            var frame = evidence == "sibling" ? new[] { amend, sibling } : new[] { amend };
            engine.CommitFrame("VWAP", frame, Now.AddSeconds(2));
            lead = Leader(amend, 1, 2); lead.PhysicalFingerprint = "source incarnation";
            engine.ObserveLeader(lead);
            engine.RouteConnection(route.Key, true);
            Check(trade.AwaitingJoin, "Connectivity alone cannot prove entry participation");
            engine.ConfirmRecoveredParticipation(route, (key, fingerprint, state, filled) =>
                state == MirrorState.Working && (key == lead.BrokerKey && fingerprint == "source incarnation" && filled == 1 ||
                key == "follower-stop" && evidence != "missing" &&
                fingerprint == (evidence == "reused" ? "reused incarnation" : "follower incarnation") &&
                filled == (evidence == "extraFill" ? 2 : 1)));
            engine.Tick(Now.AddSeconds(3)); f.Journal.Flush();
            var commands = engine.Ready(Now.AddSeconds(3), 8);
            if (evidence == "matched")
                Check(!trade.AwaitingJoin && commands.Length == 1 && commands[0].Action == MirrorAction.Modify &&
                    commands[0].BrokerKey == "follower-stop" && commands[0].Order.StopTicks == amend.StopTicks &&
                    commands[0].Order.Quantity == 4, "Recovered, independently verified partial orders keep their mapped amendment");
            else Check(trade.AwaitingJoin && commands.Length == 0,
                "Incomplete, contradictory or missing sibling participation leaves the explicit choice intact");
        }
    }

    private static void JoinWorkingEntryRemainder()
    {
        var healthy = new Fixture(); var ordinary = Order();
        ordinary.Kind = MirrorKind.Limit; ordinary.LimitTicks = 108081;
        healthy.Engine.CommitFrame("VWAP", new[] { ordinary }, Now);
        healthy.Engine.ObserveLeader(Leader(ordinary, 2));
        foreach (RecoveryChoice choice in new[] { RecoveryChoice.Join, RecoveryChoice.Skip })
        {
            bool rejected = false;
            try { healthy.Engine.Recover(healthy.Route.Key, ordinary.TradeKey, choice, Now.AddSeconds(3)); }
            catch (InvalidOperationException) { rejected = true; }
            var healthyTrade = healthy.Route.Trades[ordinary.TradeKey];
            Check(rejected && !healthyTrade.AwaitingJoin && !healthyTrade.JoinApproved && !healthyTrade.Skipped &&
                !healthy.Route.Tickets[ordinary.Key].JoinSuppressed,
                "A recovery action from a stale dialog must preserve the healthy partially filled limit order");
        }
        var untouched = new Fixture(); var stop = Order();
        stop.Kind = MirrorKind.Stop; stop.StopTicks = 108100;
        untouched.Engine.CommitFrame("VWAP", new[] { stop }, Now);
        untouched.Engine.ObserveLeader(Leader(stop));
        untouched.Engine.Connection(untouched.Route.Destination, false);
        untouched.Engine.Connection(untouched.Route.Destination, true);
        untouched.Engine.Recover(untouched.Route.Key, "VWAP/trade1", RecoveryChoice.Join, Now.AddSeconds(3));
        var working = untouched.Dispatch(Now.AddSeconds(3));
        Check(working.Length == 1 && !working[0].Correction && working[0].Order.SameTerms(stop),
            "Explicitly joining an unfilled working entry must copy its resting terms without a market correction");

        var partial = new Fixture(); var limit = Order();
        limit.Kind = MirrorKind.Limit; limit.LimitTicks = 108080;
        partial.Engine.CommitFrame("VWAP", new[] { limit }, Now);
        partial.Engine.ObserveLeader(Leader(limit, 2));
        partial.Engine.Connection(partial.Route.Destination, false);
        partial.Engine.Connection(partial.Route.Destination, true);
        DateTime at = Now.AddSeconds(3);
        partial.Engine.Recover(partial.Route.Key, "VWAP/trade1", RecoveryChoice.Join, at);
        partial.Engine.Quote("Paper", limit.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = at });
        var join = partial.Dispatch(at).Single();
        Check(join.Correction && join.Order.Quantity == 2,
            "A partial missed entry joins only the leader's confirmed filled quantity");
        partial.Acknowledge(join, "partial-join", 2, MirrorState.Filled);
        var remaining = partial.Dispatch(at);
        Check(remaining.Length == 1 && !remaining[0].Correction && remaining[0].Order.Kind == MirrorKind.Limit &&
            remaining[0].Order.Quantity == 2 && remaining[0].Order.LimitTicks == limit.LimitTicks,
            "After joining confirmed fills, copy the still-working remainder at its original limit without replaying the filled portion");
        partial.Acknowledge(remaining[0], "remaining-limit");
        var revised = limit.Copy(); revised.Revision++; revised.LimitTicks--;
        partial.Engine.CommitFrame("VWAP", new[] { revised }, at);
        partial.Engine.ObserveLeader(Leader(revised, 2, 2));
        var amend = partial.Dispatch(at).Single();
        Check(amend.Action == MirrorAction.Modify && amend.Order.Quantity == 2 && amend.Order.LimitTicks == revised.LimitTicks,
            "Authored amendments retain the recovery fill allocation instead of restoring the original full quantity");
        partial.Acknowledge(amend, "remaining-limit", 0, MirrorState.Working, 2);
        partial.Engine.ObserveLeader(Leader(revised, 4, 3));
        partial.Engine.ObserveFollower(partial.Route.Key, limit.Key, new MirrorObservation { BrokerKey = "remaining-limit",
            Terms = amend.Order.Copy(), Filled = 2, State = MirrorState.Filled, AverageTicks = 108080,
            AtUtc = at, Sequence = 3 });
        Check(partial.Route.Trades.Values.Single().FollowerNet == 4 && partial.Dispatch(at).Length == 0,
            "Joined fills and the resting remainder produce exactly the original total exposure");

        var existing = new Fixture(); var existingEntry = limit.Copy();
        existing.Engine.CommitFrame("VWAP", new[] { existingEntry }, Now);
        existing.Engine.ObserveLeader(Leader(existingEntry, 1));
        var original = existing.Dispatch().Single();
        existing.Acknowledge(original, "old-partial", 1);
        existing.Engine.Connection(existing.Route.Destination, false);
        existing.Engine.ObserveLeader(Leader(existingEntry, 2, 2));
        existing.Engine.Connection(existing.Route.Destination, true);
        existing.Engine.Recover(existing.Route.Key, "VWAP/trade1", RecoveryChoice.Join, at);
        existing.Engine.Quote("Paper", limit.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = at });
        var cancel = existing.Dispatch(at).Single();
        Check(cancel.Action == MirrorAction.Cancel && cancel.BrokerKey == "old-partial",
            "A partial recovery cancels the existing remainder before placing its market correction");
        existing.Acknowledge(cancel, "old-partial", 1, MirrorState.Cancelled, 2);
        var correction = existing.Dispatch(at).Single();
        Check(correction.Correction && correction.Order.Quantity == 1,
            "The recovery correction excludes the follower's already attributed partial fill");
        existing.Acknowledge(correction, "existing-join", 1, MirrorState.Filled);
        var restored = existing.Dispatch(at).Single();
        Check(restored.Action == MirrorAction.Place && !restored.Correction && restored.Order.Quantity == 2 &&
            existing.Route.Tickets[existingEntry.Key].HistoricalFilled == 1,
            "The replacement remainder excludes both the old partial fill and its separately allocated recovery fill");
    }

    private static void CorrectionsUseFollowerProfileQuotes()
    {
        var f = new Fixture();
        var second = f.Engine.Register("VWAP", "Other|SIM002", new CorrectionPolicy());
        var entry = Order();
        f.Engine.CommitFrame("VWAP", new[] { entry }, Now);
        f.Engine.ObserveLeader(Leader(entry, 4));
        var at = Now.AddMinutes(1);
        foreach (var route in new[] { f.Route, second })
        {
            f.Engine.Connection(route.Destination, false);
            f.Engine.Connection(route.Destination, true);
            f.Engine.Recover(route.Key, entry.TradeKey, RecoveryChoice.Join, at);
        }
        var eligible = new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = at };
        f.Engine.Quote("Paper", entry.Contract, eligible);
        f.Engine.Quote("Other", entry.Contract, new MirrorQuote { BidTicks = 108100, AskTicks = 108101, AtUtc = at });
        var first = f.Dispatch(at).Single();
        Check(first.Route == f.Route.Key && first.Correction, "Only the follower whose own ask is within the permitted deviation may join");
        f.Engine.Quote("Paper", entry.Contract, null);
        f.Engine.Quote("Other", entry.Contract, eligible);
        Check(!f.Engine.Dispatchable(first.Id, at), "A newly eligible price on the other profile cannot release a taken correction");
        var next = f.Dispatch(at).Single();
        Check(next.Route == second.Key && next.Correction && f.Engine.Dispatchable(next.Id, at),
            "Loss of the first profile's price leaves the second follower eligible on its own quote");
    }

    private static void CorrectionQuoteAndFillAudit()
    {
        foreach (int side in new[] { 1, -1 })
        {
            var f = new Fixture(); var order = Order("entry", "VWAP", side);
            f.Engine.Configure(f.Route.Key, new CorrectionPolicy { EntryDelayMs = 10, MaximumAgeMs = 1234,
                MaximumDeviationTicks = 3, QuoteAgeMs = 234 });
            f.Engine.CommitFrame("VWAP", new[] { order }, Now);
            f.Engine.ObserveLeader(Leader(order, 4));
            f.Engine.Connection(f.Route.Destination, false); f.Engine.Connection(f.Route.Destination, true);
            var start = Now.AddSeconds(2); var at = start.AddMilliseconds(15);
            f.Engine.Recover(f.Route.Key, order.TradeKey, RecoveryChoice.Join, start);
            var otherPrice = new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = start };
            f.Engine.Quote("Other profile", order.Contract, otherPrice);
            Check(f.Dispatch(at).Length == 0 && !f.Route.Tickets.Values.Any(t => t.Correction),
                "A fresh same-contract quote on another profile cannot admit a correction");
            f.Engine.Quote("Paper", order.Contract, otherPrice);
            f.Engine.Quote("Other profile", order.Contract, null);
            var broker = new Broker { CapabilityCheck = delegate {
                f.Engine.Quote("Paper", order.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108083, AtUtc = at });
            }};
            var dispatcher = new MirrorDispatcher(f.Engine, broker, null, null, () => at);
            dispatcher.Pump(at); f.Journal.Flush();
            Check(dispatcher.Pump(at) == 1, "The bounded join sends one market order");
            var ticket = f.Route.Tickets.Values.Single(t => t.Correction);
            var check = ticket.CorrectionCheck;
            Check(check != null && check.CheckedUtcTicks == at.Ticks && check.QuoteUtcTicks == at.Ticks &&
                check.WindowStartUtcTicks == start.Ticks && check.BidTicks == 108080 && check.AskTicks == 108083 &&
                check.ReferenceTicks == 108081 && check.GraceMs == 10 && check.MaximumAgeMs == 1234 &&
                check.MaximumDeviationTicks == 3 && check.MaximumQuoteAgeMs == 234 && check.ExplicitJoin &&
                !check.AverageFillTicks.HasValue, "The persisted check uses the quote after the native capability lookup");
            double executable = side > 0 ? check.AskTicks : check.BidTicks;
            var fill = new MirrorObservation { BrokerKey = "placed", Terms = ticket.Desired.Copy(), Filled = 4,
                State = MirrorState.Filled, Sequence = 3, AtUtc = at.AddSeconds(1), AverageTicks = executable + side * 1.5 };
            f.Engine.ObserveFollower(f.Route.Key, ticket.Desired.Key, fill);
            Check(ticket.CorrectionCheck.SlippageTicks == 1.5 && ticket.CorrectionCheck.AverageFillTicks == fill.AverageTicks &&
                !check.SlippageTicks.HasValue, "Actual adverse slippage is positive on either side and leaves the dispatch snapshot intact");
            fill.AverageTicks = executable - side * 0.25; ++fill.Sequence;
            f.Engine.ObserveFollower(f.Route.Key, ticket.Desired.Key, fill);
            Check(ticket.CorrectionCheck.SlippageTicks == -0.25 && f.Route.Trades[order.TradeKey].FollowerNet == side * 4,
                "A corrected cumulative average updates reported slippage without adding exposure");
            var batch = MirrorBinary.Write(new long[] { 1 }, new[] { new MirrorRecord { Sequence = 1, Route = f.Route } });
            var retained = MirrorBinary.Read(batch).Records[0].Route.Tickets[ticket.Desired.Key].CorrectionCheck;
            Check(MirrorCodec.Write(retained) == MirrorCodec.Write(ticket.CorrectionCheck),
                "The ordered journal retains the policy window, reference, executable quote and measured slippage");
        }
    }

    private static void ExpiredJoinNeedsNewConsent()
    {
        var f = new Fixture(); var order = Order();
        f.Engine.CommitFrame("VWAP", new[] { order }, Now);
        f.Engine.ObserveLeader(Leader(order, 4));
        f.Engine.Connection(f.Route.Destination, false);
        f.Engine.Connection(f.Route.Destination, true);
        var trade = f.Route.Trades[order.TradeKey];
        var at = Now.AddMinutes(1);
        f.Engine.Recover(f.Route.Key, trade.Key, RecoveryChoice.Join, at);
        var deadline = at.AddMilliseconds(trade.JoinPolicy.MaximumAgeMs);
        Check(f.Dispatch(deadline).Length == 0 && trade.JoinApproved && !trade.AwaitingJoin,
            "The original join remains eligible through its inclusive deadline while waiting for a quote");
        var expired = deadline.AddMilliseconds(1);
        f.Engine.Quote("Paper", order.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = expired });
        Check(f.Dispatch(expired).Length == 0 && trade.AwaitingJoin && !trade.JoinApproved,
            "An expired unsubmitted join must reopen the explicit choice even if a good quote arrives");
        var checkpoint = new MemoryJournal();
        checkpoint.Records.AddRange(f.Journal.Replay()); checkpoint.Flush();
        var restored = new MirrorEngine(checkpoint, true);
        var reopened = restored.GetRoute(f.Route.Key).Trades[trade.Key];
        Check(reopened.AwaitingJoin && !reopened.JoinApproved && reopened.JoinAtUtc == at,
            "A restart retains the expired consent and its original decision time");
        restored.Connection(f.Route.Destination, true);
        restored.Recover(f.Route.Key, trade.Key, RecoveryChoice.Skip, expired);
        restored.Quote("Paper", order.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = expired });
        restored.Tick(expired); checkpoint.Flush();
        Check(reopened.Skipped && restored.Ready(expired, 10).Length == 0,
            "Explicit Skip after expiry keeps the missed position flat");

        f.Engine.Recover(f.Route.Key, trade.Key, RecoveryChoice.Join, expired);
        var join = f.Dispatch(expired).Single();
        f.Acknowledge(join, "renewed-join", 1);
        Check(f.Dispatch(expired).Length == 0 && trade.FollowerNet == 1 && trade.JoinApproved,
            "The already working three-contract remainder needs no replacement or cancellation");
        var later = expired.AddMinutes(1);
        Check(f.Dispatch(later).Length == 0 && !trade.AwaitingJoin,
            "Expiry cannot offer another join while the first market order is still working");
        f.Engine.ObserveFollower(join.Route, join.OrderKey, new MirrorObservation {
            BrokerKey = "renewed-join", Terms = join.Order.Copy(), Filled = 4, State = MirrorState.Filled,
            Sequence = 2, AtUtc = later, AverageTicks = 108081 });
        Check(f.Dispatch(later).Length == 0 && trade.FollowerNet == trade.LeaderNet && !trade.JoinApproved,
            "The late final fill completes only the original joined position");
    }

    private static void LeaderClosesDuringJoin()
    {
        foreach (int filledBeforeClose in new[] { 0, 1 })
        foreach (int filledAtCancel in new[] { 0, 1, 4 }.Where(quantity => quantity >= filledBeforeClose))
        {
            var f = new Fixture();
            var entry = Order();
            f.Engine.CommitFrame("VWAP", new[] { entry }, Now);
            f.Engine.ObserveLeader(Leader(entry, 4));
            f.Engine.Connection(f.Route.Destination, false);
            f.Engine.Connection(f.Route.Destination, true);
            var trade = f.Route.Trades[entry.TradeKey];
            DateTime at = Now.AddSeconds(3);
            f.Engine.Recover(f.Route.Key, trade.Key, RecoveryChoice.Join, at);
            f.Engine.Quote("Paper", entry.Contract, new MirrorQuote { BidTicks = 108080, AskTicks = 108081, AtUtc = at });
            var join = f.Dispatch(at).Single();
            f.Acknowledge(join, "working-join", filledBeforeClose);
            var exit = Order("flat", "VWAP", -1);
            exit.Exit = true;
            at = at.AddSeconds(2);
            f.Engine.CommitFrame("VWAP", new[] { exit }, at);
            var closed = Leader(exit, 4, 2); closed.AtUtc = at;
            f.Engine.ObserveLeader(closed);
            var pending = f.Dispatch(at);
            Check(pending.Length == 1 && pending[0].Action == MirrorAction.Cancel && pending[0].BrokerKey == "working-join" &&
                !trade.JoinApproved, "A leader close must revoke Join and withdraw its outstanding market remainder without a fresh quote");
            Check(f.Dispatch(at).Length == 0, "Await the actual cancellation or fill before sizing the authored exit");
            f.Acknowledge(pending[0], "working-join", filledAtCancel,
                filledAtCancel == 4 ? MirrorState.Filled : MirrorState.Cancelled, 3);
            var exits = f.Dispatch(at);
            if (filledAtCancel != 0)
            {
                Check(exits.Length == 1 && !exits[0].Correction && exits[0].Order.Exit && exits[0].Order.Quantity == filledAtCancel,
                    "Copy the authored market exit for exactly the correction fills that reached the follower");
                f.Acknowledge(exits[0], "actual-exit", filledAtCancel, MirrorState.Filled);
            }
            else Check(exits.Length == 0, "A cancelled, unfilled Join leaves no follower exit to send");
            Check(f.Dispatch(at).Length == 0 && trade.Terminal && trade.LeaderNet == 0 && trade.FollowerNet == 0,
                "The Join cancellation race must reconcile to flat without another order");
        }
    }

    private static void ExplicitJoinAndTerminalRace()
    {
        var fixture = new Fixture(); var order = Order();
        fixture.Engine.CommitFrame("VWAP", new[] { order }, Now);
        fixture.Engine.ObserveLeader(Leader(order, 4));
        fixture.Engine.Connection(fixture.Route.Destination, false);
        fixture.Engine.Connection(fixture.Route.Destination, true);
        DateTime joinAt = Now.AddHours(1);
        fixture.Engine.Recover(fixture.Route.Key, "VWAP/trade1", RecoveryChoice.Join, joinAt);
        fixture.Engine.Quote("Paper", order.Contract, new MirrorQuote { BidTicks = 108081, AskTicks = 108082, AtUtc = joinAt });
        MirrorCommand join = fixture.Dispatch(joinAt).Single();
        Check(join.Correction && join.Order.Quantity == 4, "An explicit recovery join uses a new bounded correction instead of replaying the old entry");
        fixture.Acknowledge(join, "join", 4, MirrorState.Filled);
        Check(fixture.Dispatch(joinAt).Length == 0, "A successful join cannot replay the original entry afterward");
        bool skipHeld = false;
        try { fixture.Engine.Recover(fixture.Route.Key, "VWAP/trade1", RecoveryChoice.Skip); }
        catch (InvalidOperationException) { skipHeld = true; }
        Check(skipHeld, "Skip missed trade cannot silently abandon an already held follower position");

        var race = new Fixture(); var entry = Order();
        race.Engine.CommitFrame("VWAP", new[] { entry }, Now); race.Engine.ObserveLeader(Leader(entry, 4));
        race.Engine.Tick(Now); // Entry intent is queued but has not crossed the durability barrier.
        var exit = Order("exit", "VWAP", -1); exit.Exit = true;
        race.Engine.CommitFrame("VWAP", new[] { exit }, Now); race.Engine.ObserveLeader(Leader(exit, 4, 2));
        race.Journal.Flush();
        Check(race.Engine.Ready(Now, 10).Length == 0, "A queued entry is invalidated when the leader closes before dispatch");
        Check(!race.Engine.Commands.Any(), "An unsent stale command leaves no uncertain broker submission");
    }
}
