using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;
using ATCenterProxy.interop;
using AlphaQuest.Mirroring;
using PowerLanguage;
using PowerLanguage.Function;
using PowerLanguage.Strategy;
using PowerLanguage.TradeManager;

internal static class Program
{
    private static int checks;
    private static readonly AccountBracket Bracket = new AccountBracket(null, null, 2, 4, true);
    private static readonly AccountBracket NoBracket = new AccountBracket(null, null, null, null, true);

    private static void Check(bool condition, string message)
    {
        ++checks;
        if (!condition) throw new Exception(message);
    }

    private static AccountRouter Router(TestBroker broker, string routes, List<string> log, string strategy = null)
    {
        return new AccountRouter(broker, new MCSymbolInfo(), "MNQ", 0.25, routes, "Primary", "Lead", log.Add, strategy);
    }

    private static void Main()
    {
        EntryAndPartialFills();
        DelayedAndGapProtection();
        StopPairReplacement();
        CompetingEntryFills();
        FlattenAndReverse();
        SharedFollowerHandoff();
        CompetingSharedEntries();
        DetachedFollowerHandoff();
        RejectionsAndIsolation();
        ConfigurationAndCallbacks();
        PickerWorkspaceSelection();
        PickerBeforeHostReportsPrimary();
        PickerReconfiguration();
        ManagedStopLimitForwarding();
        MonitorSchedulesStartupTimer();
        MirroringTransmissionOptIn();
        MirrorInspectionCallbacks();
        MirrorDecisionContextIsolation();
        RestoreNativeInstructionsAcrossFollowers();
        SourceCaptureFaultRequiresRestart();
        StandbyCallbackAndHandoff();
        MirrorCompletedBarOnTimer();
        MirrorMarketReversal();
        PersistedMirrorIdentity();
        RecoverCopiedChartIdentity();
        DurableTransmissionIdentity();
        DurableFollowerSelection();
        Console.WriteLine("MultiCharts routing checks passed: " + checks);
    }

    private static void MonitorSchedulesStartupTimer()
    {
        var broker = new TestBroker();
        var monitor = new PowerLanguage.Strategy.AQOrderMirrorMonitor(null);
        monitor.TradeManager = broker;
        monitor.NativeIdentityRead = name => { throw new InvalidOperationException("Monitor startup must not read a primary identity"); };
        monitor.Initialize();
        Check(monitor.ExecControl.Timers == 1 && monitor.ExecControl.LastInterval == TimeSpan.FromMilliseconds(50) && broker.EventPumps == 0,
            "The actual monitor study schedules its first supported timer while Auto Trading is off, before any SDK work");
        monitor.Restart();
        Check(monitor.ExecControl.Timers == 2, "A restarted monitor also schedules a first timer without waiting for a live strategy bar");
    }

    private static void StandbyCallbackAndHandoff()
    {
        var first = new Study { Profile = "Paper", Account = "Leader", TradeManager = new TestBroker() };
        var secondBroker = new TestBroker();
        var second = new Study { Profile = "Paper", Account = "OtherLeader", TradeManager = secondBroker };
        first.Bars.Info.Name = second.Bars.Info.Name = "MNQ";
        string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-standby-" + Guid.NewGuid().ToString("N"));
        MirrorHostRegistration.TestStateDirectory = directory;
        try
        {
            using (var primary = MirrorHostRegistration.Register(first, Guid.NewGuid().ToString("N"), new MCSymbolInfo(), "Paper|Follower"))
            using (var standby = MirrorHostRegistration.Register(second, Guid.NewGuid().ToString("N"), new MCSymbolInfo(), "Paper|Follower"))
            {
                first.Environment.CalcReason = second.Environment.CalcReason = CalculationReason.Timer;
                primary.Pump();
                standby.Pump();
                Check(primary.PumpIntervalMs == 50 && standby.PumpIntervalMs == 100 && secondBroker.EventPumps == 0,
                    "Only the elected callback requests the normal SDK service cadence");

                // Simulate another callback holding the reducer during reconciliation.
                var gate = typeof(MirrorHostRegistration).GetField("Gate",
                    System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.NonPublic).GetValue(null);
                Task<string> idle;
                bool finished;
                lock (gate)
                {
                    idle = Task.Factory.StartNew(() => {
                        MirrorHostRegistration.ProcessRequests(second);
                        standby.Pump();
                        return standby.Description;
                    }, System.Threading.CancellationToken.None, TaskCreationOptions.LongRunning, TaskScheduler.Default);
                    finished = idle.Wait(2000);
                }
                string publishedStatus = idle.GetAwaiter().GetResult();
                Check(finished && publishedStatus.Contains("Paper|Follower") && secondBroker.EventPumps == 0,
                    "An idle standby can read published status, check settings and service its timer while the reducer is occupied");
                primary.SuspendPump();
                standby.Pump();
                Check(standby.PumpIntervalMs == 50 && secondBroker.EventPumps == 1,
                    "After explicit retirement the next standby timer acquires the SDK lease and restores the normal cadence");
            }
        }
        finally
        {
            MirrorHostRegistration.TestStateDirectory = null;
            if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true);
        }
    }

    private static void MirroringTransmissionOptIn()
    {
        Check(!AQMultiAccountRouting.TransmissionRequested(null), "An absent source cannot authorize transmission");
        var study = new Study();
        Check(!AQMultiAccountRouting.TransmissionRequested(study), "Existing chart defaults do not opt into the new transmitter");
        study.MultiAccountMirrorPreview = true;
        Check(!AQMultiAccountRouting.TransmissionRequested(study), "Existing preview charts remain observation-only");
        study.MultiAccountOrderMirroring = true;
        Check(!AQMultiAccountRouting.TransmissionRequested(study), "Explicit preview takes precedence over transmission opt-in");
        study.MultiAccountMirrorPreview = false;
        Check(AQMultiAccountRouting.TransmissionRequested(study), "The distinct mirroring input requests the strategy-scoped transmitter");
        study.MultiAccountOrderMirroring = false;
        Check(!AQMultiAccountRouting.TransmissionRequested(study), "Removing the opt-in removes transmission permission");
    }

    private static void MirrorInspectionCallbacks()
    {
        foreach (var reason in new[] { CalculationReason.LeftMouseClick, CalculationReason.RightMouseClick })
        {
            var study = new Study();
            study.Environment.IsAutoTradingMode = study.Environment.IsRealTimeCalc = true;
            study.Environment.CalcReason = reason;
            var routing = new AQMultiAccountRouting(study);
            Check(!routing.ServiceMirror(study, "Paper|A") && !routing.Active && study.ExecControl.Timers == 0 && study.PersistData == null,
                "Chart inspection leaves commentary available without touching missing primary/account SDK context or routing identity");
        }
    }

    private static void RestoreNativeInstructionsAcrossFollowers()
    {
        var study = new Study { Profile = "Paper", Account = "Leader", TradeManager = new TestBroker() };
        study.Bars.Info.Name = "MNQ";
        string instance = Guid.NewGuid().ToString("N");
        string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-native-refresh-" + instance);
        MirrorHostRegistration.TestStateDirectory = directory;
        try
        {
            using (var registration = MirrorHostRegistration.Register(study, instance, new MCSymbolInfo(), "Paper|Follower;Paper|Other"))
            {
                var engine = (MirrorEngine)typeof(MirrorHostRegistration).GetField("engine",
                    System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.NonPublic).GetValue(null);
                var routes = engine.RoutesFor(instance).ToArray();
                var noOrders = new MirrorOrder[0];
                var noNative = new MirrorNativeDirective[0];
                Check(!registration.Commit(noOrders, noNative), "A quiet chart with no retained state has no frame to publish or restore");
                var stop = new MirrorNativeDirective { Instance = instance, Trade = "9", Revision = 5,
                    Kind = MirrorNativeKind.StopLoss, Amount = 20, Tick = 0.25, ChartPointValue = 2 };
                var target = stop.Copy(); target.Kind = MirrorNativeKind.ProfitTarget; target.Trade = "10";
                var laterStop = stop.Copy(); laterStop.Trade = "10"; laterStop.Revision = 1;
                var laterTarget = target.Copy(); ++laterTarget.Revision; laterTarget.Wanted = false;
                routes[0].NativeInstructions.Add("StopLoss", stop);
                routes[0].NativeInstructions.Add("ProfitTarget", target);
                routes[1].NativeInstructions.Add("StopLoss", laterStop);
                routes[1].NativeInstructions.Add("ProfitTarget", laterTarget);
                routes[1].Disabled = true;

                var restored = new Dictionary<MirrorNativeKind, MirrorNativeDirective>();
                registration.RefreshNativeInstructions(restored);
                Check(restored.Count == 2 && restored[MirrorNativeKind.StopLoss].SameTerms(laterStop) &&
                    restored[MirrorNativeKind.StopLoss].Revision == 1 && !restored[MirrorNativeKind.ProfitTarget].Wanted &&
                    restored[MirrorNativeKind.ProfitTarget].Revision == 6,
                    "Native refresh selects the newest numeric episode before revision and retains withdrawals on inactive routes");
                restored[MirrorNativeKind.StopLoss].Amount = 99;
                Check(laterStop.Amount == 20, "Refreshing the chart does not expose mutable reducer state");
                Check(registration.Commit(noOrders, noNative) && !routes[0].NativeInstructions["StopLoss"].Wanted &&
                    !routes[0].NativeInstructions["ProfitTarget"].Wanted && routes[1].NativeInstructions["StopLoss"].Wanted,
                    "An empty frame still withdraws selected native orders and preserves deselected history");
                foreach (var route in routes) route.NativeInstructions.Clear();
                registration.RefreshNativeInstructions(restored);
                Check(restored.Count == 0, "A source with no retained native state clears the reused chart dictionary");
                var entry = new MirrorOrder { Instance = instance, Trade = "11", Contract = "MNQ", Name = "Entry",
                    Kind = MirrorKind.Stop, StopTicks = 108000, Quantity = 1, Side = 1, Revision = 1, Tif = "GTC" };
                registration.Commit(new[] { entry }, null);
                Check(registration.Commit(noOrders, noNative) && routes[0].Tickets[entry.Key].Desired.Withdrawn,
                    "An empty frame still withdraws a retained managed order");
            }
        }
        finally
        {
            MirrorHostRegistration.TestStateDirectory = null;
            if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true);
        }
    }

    private static void SourceCaptureFaultRequiresRestart()
    {
        var broker = new TestBroker();
        var study = new Study { Profile = "Paper", Account = "Leader", TradeManager = broker, MultiAccountMirrorPreview = true };
        study.PersistData = FollowerSelection.EnsureMirrorIdentity(null, "Paper|Follower");
        study.Environment.IsAutoTradingMode = study.Environment.IsRealTimeCalc = true;
        study.Bars.Info.Name = "MNQ";
        string instance = study.PersistData.Split('\n')[1];
        string route = instance + "@Paper|Follower";
        string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-source-fault-" + Guid.NewGuid().ToString("N"));
        MirrorHostRegistration.TestStateDirectory = directory;
        MirrorHostRegistration registration = null;
        try
        {
            registration = MirrorHostRegistration.Register(study, instance, new MCSymbolInfo(), "Paper|Follower");
            var routing = new AQMultiAccountRouting(study);
            var entry = routing.MirrorMarketNextBar(Contracts.UserSpecified, "BeforeFault", EOrderAction.Buy);
            study.Environment.CalcReason = CalculationReason.Default;
            routing.ServiceMirror(study, "Paper|Follower");
            using (var frame = routing.BeginMirrorDecision()) { routing.MirrorSend(entry, 1); frame.Complete(); }
            using (routing.BeginMirrorDecision()) { }
            Check(routing.MirrorDiagnosticStatus.Contains("did not complete"), "Incomplete decisions fault the source capture");
            study.Environment.CalcReason = CalculationReason.Timer;
            routing.ServiceMirror(study, "Paper|Follower");
            Check(broker.EventPumps == 1 && registration.AuthoredOrders().Single().Name == "BeforeFault",
                "The faulted source still pumps its retained orders");

            study.Environment.CalcReason = CalculationReason.Default;
            MirrorUiState result = null;
            Action<MirrorUiAction> request = action => {
                MirrorHostRegistration.QueueRequest(study, new MirrorUiRequest { Action = action, Route = route, Reply = value => result = value });
                MirrorHostRegistration.ProcessRequests(study);
            };
            request(MirrorUiAction.Resume);
            Check(result.Message != null && result.Message.Contains("Restart the source study"),
                "Resume must reject a route while its strategy capture remains faulted");
            Check(registration.SourceActive && !registration.HasActiveCapture, "The dispatcher cannot use the retained source registration for transmission");
            request(MirrorUiAction.Read);
            Check(result.Routes.Length == 1 && result.Routes[0].Paused, "Rejected Resume leaves the durable follower route paused");

            routing.StartPicker(study);
            routing.ServiceMirror(study, "Paper|Follower");
            var previous = registration;
            registration = MirrorHostRegistration.Register(study, instance, new MCSymbolInfo(), "Paper|Follower");
            Check(!ReferenceEquals(previous, registration) && registration.AuthoredOrders().Single().Name == "BeforeFault",
                "Restart rebinds the same identity without dropping its prior authored orders");
            Check(registration.HasActiveCapture, "A freshly rebound source can publish after completing its normal identity checks");
            request(MirrorUiAction.Read);
            Check(result.Routes.Length == 1 && result.Routes[0].Paused, "Rebinding alone does not resume the follower");
            var engine = (MirrorEngine)typeof(MirrorHostRegistration).GetField("engine", System.Reflection.BindingFlags.Static |
                System.Reflection.BindingFlags.NonPublic).GetValue(null);
            engine.Connection("Paper|Follower", true);
            request(MirrorUiAction.Resume);
            Check(result.Routes.Length == 1 && !result.Routes[0].Paused,
                "Explicit Resume can proceed after healthy capture and broker coverage are restored");
            var next = routing.MirrorMarketNextBar(Contracts.UserSpecified, "AfterRestart", EOrderAction.Buy);
            using (var frame = routing.BeginMirrorDecision()) { routing.MirrorSend(next, 1); frame.Complete(); }
            Check(registration.AuthoredOrders().Any(order => order.Name == "AfterRestart"),
                "The restarted source captures fresh authored orders under its original identity");
        }
        finally
        {
            if (registration != null) registration.Dispose();
            MirrorHostRegistration.TestStateDirectory = null;
            if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true);
        }
    }

    private static void DurableFollowerSelection()
    {
        string instance = Guid.NewGuid().ToString("N");
        string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-selection-" + Guid.NewGuid().ToString("N"));
        MirrorHostRegistration.TestStateDirectory = directory;
        var source = new Study { MultiAccountMirrorPreview = true, MultiAccountInstanceId = instance, Routes = "Paper|OldInput" };
        try
        {
            using (var observer = MirrorHostRegistration.ObserveRetained(source, instance, "Paper|Chosen"))
                Check(observer != null, "First picker save creates durable membership even without an existing route");
            var reopened = new Study { MultiAccountMirrorPreview = true, MultiAccountInstanceId = instance, Routes = "Paper|OldInput" };
            Check(AQMultiAccountRouting.ReadMirrorIdentity(reopened, null) == instance &&
                reopened.PersistData.EndsWith("\nPaper|Chosen"), "Restart restores journal membership rather than the old input fallback");
            using (var observer = MirrorHostRegistration.ObserveRetained(reopened, instance, "")) { }
            reopened.PersistData = null;
            Check(AQMultiAccountRouting.ReadMirrorIdentity(reopened, null) == instance && reopened.PersistData.EndsWith("\n"),
                "Explicit empty selection survives restart instead of re-enabling input followers");
        }
        finally { MirrorHostRegistration.TestStateDirectory = null; if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true); }
    }

    private static void DurableTransmissionIdentity()
    {
        string instance = Guid.NewGuid().ToString("N");
        var source = new Study { MultiAccountOrderMirroring = true, Profile = "Paper", Account = "Leader",
            TradeManager = new TestBroker() };
        foreach (string pin in new[] { (string)null, "", "invalid", Guid.Empty.ToString("N"), Guid.NewGuid().ToString("N") })
        {
            source.MultiAccountInstanceId = pin;
            bool rejected = false;
            try { MirrorHostRegistration.Register(source, instance, new MCSymbolInfo(), "Paper|Follower"); }
            catch (InvalidOperationException error) { rejected = error.Message.StartsWith("Save this strategy ID"); }
            Check(rejected && source.PersistData == null,
                "A transmitting source rejects missing, malformed or mismatched durable identity before registration");
        }
        string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-durable-" + Guid.NewGuid().ToString("N"));
        MirrorHostRegistration.TestStateDirectory = directory;
        try
        {
            source.MultiAccountInstanceId = instance.ToUpperInvariant();
            using (var registration = MirrorHostRegistration.Register(source, instance, new MCSymbolInfo(), "Paper|Follower"))
                Check(registration != null, "A matching saved identity admits registration without submitting orders");
        }
        finally { MirrorHostRegistration.TestStateDirectory = null; if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true); }
    }

    private static void PersistedMirrorIdentity()
    {
        string first = FollowerSelection.EnsureMirrorIdentity(null, "Paper|A;Paper|B");
        string selected; Guid identity;
        Check(Guid.TryParseExact(first.Split('\n')[1], "N", out identity) &&
            FollowerSelection.TryRead(first, out selected) && selected == "Paper|A;Paper|B",
            "A new mirror identity is persisted with its current follower selection before trading");
        Check(FollowerSelection.EnsureMirrorIdentity(first, "Paper|Other") == first,
            "Reloading an existing mirror identity preserves its exact GUID and saved followers");
        string migrated = FollowerSelection.EnsureMirrorIdentity(FollowerSelection.Encode("Paper|Saved"), "Paper|Fallback");
        Check(FollowerSelection.TryRead(migrated, out selected) && selected == "Paper|Saved" && migrated.StartsWith("AlphaQuest.Followers.v2\n"),
            "Legacy selections migrate without reverting to the input fallback");
        foreach (string invalid in new[] { "Other study workspace data", "AlphaQuest.Followers.v2\ninvalid\nPaper|A", "AlphaQuest.Followers.v2\n" })
        {
            bool rejected = false;
            try { FollowerSelection.EnsureMirrorIdentity(invalid, "Paper|A"); }
            catch (Exception ex) { rejected = ex is ArgumentException || ex is InvalidOperationException; }
            Check(rejected, "Unrelated or corrupt workspace storage cannot be overwritten with a new mirror identity");
        }
        Check(FollowerSelection.EnsureMirrorIdentity(FollowerSelection.Encode(""), "Paper|Fallback").EndsWith("\n"),
            "An explicitly empty saved follower selection remains empty when its identity is assigned");
        const string pinned = "99b3d363915d4ce19cff88737023110a";
        var reopened = new Study { MultiAccountInstanceId = pinned.ToUpperInvariant() };
        Check(AQMultiAccountRouting.ReadMirrorIdentity(reopened, null) == pinned &&
            reopened.PersistData.Split('\n')[1] == pinned, "A saved signal input restores its exact instance when the host discards PersistData");
        string saved = reopened.PersistData;
        foreach (string incorrect in new[] { "invalid", Guid.Empty.ToString("N"), Guid.NewGuid().ToString("N") })
        {
            reopened.MultiAccountInstanceId = incorrect;
            bool rejected = false;
            try { AQMultiAccountRouting.ReadMirrorIdentity(reopened, null); }
            catch (InvalidOperationException) { rejected = true; }
            Check(rejected && reopened.PersistData == saved, "An invalid or conflicting pin cannot replace the saved source identity");
        }
    }

    private static void RecoverCopiedChartIdentity()
    {
        var broker = new TestBroker();
        var source = new Study { MultiAccountMirrorPreview = true, TradeManager = broker, Profile = "Paper", Account = "Leader",
            PersistData = FollowerSelection.EnsureMirrorIdentity(null, "Paper|Follower") };
        source.Environment.IsAutoTradingMode = source.Environment.IsRealTimeCalc = true;
        source.Bars.Info.Name = "MNQ";
        string original = source.PersistData.Split('\n')[1];
        var copy = new Study { MultiAccountMirrorPreview = true, TradeManager = broker,
            PersistData = FollowerSelection.Encode("Paper|CopyFollower", source.PersistData) };
        var router = new AQMultiAccountRouting(copy);
        var directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-duplicate-" + Guid.NewGuid().ToString("N"));
        MirrorHostRegistration.TestStateDirectory = directory;
        try
        {
            using (var registration = MirrorHostRegistration.Register(source, original, new MCSymbolInfo(), "Paper|Follower"))
            {
                MirrorUiState result = null;
                Action<MirrorUiRequest> send = request => {
                    request.Reply = value => result = value; MirrorHostRegistration.QueueRequest(copy, request);
                    router.ServiceMirror(copy, "Paper|CopyFollower");
                };
                send(new MirrorUiRequest());
                Check(result.DuplicateInstance == original && result.Routes.Length == 0, "A copied chart cannot read or reconfigure the original owner's routes");
                copy.MultiAccountInstanceId = original;
                send(new MirrorUiRequest { Action = MirrorUiAction.NewCopyIdentity, DuplicateInstance = original, OperatorConfirmed = true });
                Check(result.Routes.Length == 0 && copy.PersistData.Split('\n')[1] == original && result.Message.Contains("distinct"),
                    "A pinned duplicate cannot replace the other chart or silently generate an ID that its saved input would overwrite");
                copy.MultiAccountInstanceId = "";
                send(new MirrorUiRequest { Action = MirrorUiAction.NewCopyIdentity, DuplicateInstance = "stale", OperatorConfirmed = true });
                Check(copy.PersistData.Split('\n')[1] == original, "A stale selection cannot change the copied chart identity");
                send(new MirrorUiRequest { Action = MirrorUiAction.NewCopyIdentity, DuplicateInstance = original, OperatorConfirmed = true });
                string assigned = copy.PersistData.Split('\n')[1];
                Check(assigned != original && source.PersistData.Split('\n')[1] == original && result.Routes.Single().Instance == assigned &&
                    result.Message.Contains("MultiAccountInstanceId") &&
                    result.Routes.Single().Destination == "Paper|CopyFollower" && !result.Routes.Single().Trades.Any() &&
                    result.Commands.Length == 0 && broker.Placed.Count == 0, "Only the copy receives a new identity and a fresh ledger with its selected follower");
                MirrorUiState owned = null;
                MirrorHostRegistration.QueueRequest(source, new MirrorUiRequest { Reply = value => owned = value });
                MirrorHostRegistration.ProcessRequests(source);
                Check(owned.Routes.Single().Instance == original && !owned.Routes.Single().Disabled &&
                    owned.Routes.Single().Destination == "Paper|Follower", "Reading the duplicate's settings preserves the active chart's follower selection");
            }
        }
        finally { MirrorHostRegistration.TestStateDirectory = null; if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true); }
    }

    private static void MirrorDecisionContextIsolation()
    {
        var broker = new TestBroker();
        var early = new Study { MultiAccountMirrorPreview = true, TradeManager = broker };
        early.Environment.IsAutoTradingMode = early.Environment.IsRealTimeCalc = true;
        early.Environment.CalcReason = CalculationReason.Timer;
        int unsafeReads = 0;
        early.NativeIdentityRead = name => { ++unsafeReads; throw new InvalidOperationException("Unsafe Timer identity read: " + name); };
        var earlyRouting = new AQMultiAccountRouting(early);
        Check(earlyRouting.ServiceMirror(early, "Paper|Follower") && unsafeReads == 0 && broker.EventPumps == 0 && early.PersistData == null,
            "A Timer before the first ordinary source calculation neither reads unstable identity nor creates a registration or SDK context");
        var study = new Study { Profile = "Paper", Account = "Leader", TradeManager = broker, MultiAccountMirrorPreview = true };
        study.PersistData = FollowerSelection.EnsureMirrorIdentity(null, "Paper|Follower");
        study.Environment.IsAutoTradingMode = study.Environment.IsRealTimeCalc = true;
        study.Bars.Info.Name = "MNQ";
        broker.OnProcessEvents = () => study.Environment.CalcReason = CalculationReason.Timer;
        string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-host-context-" + Guid.NewGuid().ToString("N"));
        MirrorHostRegistration.TestStateDirectory = directory;
        MirrorHostRegistration registration = null;
        try
        {
            registration = MirrorHostRegistration.Register(study, study.PersistData.Split('\n')[1], new MCSymbolInfo(), "Paper|Follower");
            var routing = new AQMultiAccountRouting(study);
            study.Environment.CalcReason = CalculationReason.Default;
            int accountReads = 0, profileReads = 0;
            study.NativeIdentityRead = property => {
                if (property == "Account") ++accountReads;
                if (property == "Profile") ++profileReads;
            };
            routing.ServiceMirror(study, "Paper|Follower");
            study.NativeIdentityRead = null;
            Check(accountReads == 1 && profileReads == 1,
                "The admission, follower exclusion and primary check use the same ordinary-callback identity sample");
            Check(broker.EventPumps == 0 && study.Environment.CalcReason == CalculationReason.Default,
                "A primary decision keeps its native calculation context even when the SDK pump would change that context");
            var entry = routing.MirrorMarketNextBar(Contracts.UserSpecified, "ContextEntry", EOrderAction.Buy);
            using (var frame = routing.BeginMirrorDecision()) { routing.MirrorSend(entry, 1); frame.Complete(); }
            Check(registration.AuthoredOrders().Single().Name == "ContextEntry" && broker.EventPumps == 0 && broker.Placed.Count == 0,
                "The first primary order is durably authored before a timer baseline without pumping or transmitting through the SDK");
            var rejectedOrder = registration.AuthoredOrders().Single().Copy();
            rejectedOrder.Name = "InvalidOrder"; rejectedOrder.SourceTifPending = false; rejectedOrder.Tif = "GTC";
            rejectedOrder.Quantity = 0;
            bool invalidFrame = false;
            try { registration.Commit(new[] { rejectedOrder }, null); }
            catch (ArgumentException) { invalidFrame = true; }
            var probe = rejectedOrder.Copy(); probe.SourceTifPending = true; probe.Tif = "PLATFORM";
            registration.ApplySourceDefaults(MirrorWireIdentity.For(rejectedOrder), probe);
            Check(invalidFrame && probe.SourceTifPending && probe.Tif == "PLATFORM",
                "Rejected source terms cannot supply a wire identity or time in force to a future broker observation");
            var active = registration.AuthoredOrders().Single().Copy();
            ++active.Revision; active.SourceTifPending = false; active.Tif = "GTC";
            registration.Commit(new[] { active }, null);
            var stale = active.Copy(); --stale.Revision; stale.Tif = "DAY";
            registration.Commit(new[] { stale }, null);
            registration.ApplySourceDefaults(MirrorWireIdentity.For(stale), probe);
            Check(probe.Tif == "GTC", "An older observed decision cannot replace the accepted revision in the wire lookup");
            study.Environment.CalcReason = CalculationReason.Timer;
            study.NativeIdentityRead = name => {
                if (study.Environment.CalcReason == CalculationReason.Timer) { ++unsafeReads; throw new InvalidOperationException("Unsafe Timer identity read: " + name); }
            };
            routing.ServiceMirror(study, "Paper|Follower");
            Check(broker.EventPumps == 1 && unsafeReads == 0, "The timer drains SDK events using captured source identity without reading unstable signal strings");
            Check(routing.MirrorDiagnosticStatus.Contains("Paper|Follower") && !routing.MirrorDiagnosticStatus.Contains("Awaiting complete broker coverage"),
                "An empty SDK event batch still refreshes status from the current selected route");
            bool timerRegistrationRejected = false;
            try { MirrorHostRegistration.Register(study, Guid.NewGuid().ToString("N"), new MCSymbolInfo(), "Paper|Follower"); }
            catch (InvalidOperationException) { timerRegistrationRejected = true; }
            Check(timerRegistrationRejected && unsafeReads == 0,
                "A direct Timer registration is rejected before touching native source identity or publishing another route");
            study.Environment.CalcReason = CalculationReason.Default;
            registration.Pump();
            Check(broker.EventPumps == 1 && study.Environment.CalcReason == CalculationReason.Default,
                "Primary decisions remain isolated after the coordinator has established its event pump");
            study.Account = "Other";
            bool rejected = false;
            try { registration.Pump(); } catch (InvalidOperationException) { rejected = true; }
            Check(rejected && broker.EventPumps == 1,
                "A primary account change still rejects on a decision callback without draining SDK events");
            study.Account = "Leader";
            study.Environment.IsAutoTradingMode = false;
            study.Profile = study.Account = "";
            routing.ServiceMirror(study, "Paper|Follower");
            Check(!registration.SourceActive && registration.AuthoredOrders().Single().Name == "ContextEntry",
                "Turning off Auto Trading suspends source publication while retaining its authored order intent");
            typeof(MirrorHostRegistration).GetField("lastPump", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)
                .SetValue(registration, DateTime.MinValue);
            study.Environment.CalcReason = CalculationReason.Timer;
            routing.ServiceMirror(study, "Paper|Follower");
            using (var frame = routing.BeginMirrorDecision()) { frame.Complete(); }
            Check(broker.EventPumps == 2 && unsafeReads == 0 && registration.AuthoredOrders().Single().Name == "ContextEntry" && broker.Placed.Count == 0,
                "An inactive source continues its supported timer observation without unstable account reads, authored withdrawals or follower submissions");
            var saveSelection = typeof(AQMultiAccountRouting).GetMethod("SaveFollowers", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic);
            saveSelection.Invoke(routing, new object[] { study, "" });
            string selected;
            var engine = (MirrorEngine)typeof(MirrorHostRegistration).GetField("engine", System.Reflection.BindingFlags.Static |
                System.Reflection.BindingFlags.NonPublic).GetValue(null);
            Check(FollowerSelection.TryRead(study.PersistData, out selected) && selected == "" && engine.Routes.Single().Disabled &&
                unsafeReads == 0, "Clearing the last follower on a stopped chart disables its durable route without reading Timer account getters");
            study.Environment.IsAutoTradingMode = true;
            typeof(MirrorHostRegistration).GetField("lastPump", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)
                .SetValue(registration, DateTime.MinValue);
            routing.ServiceMirror(study, "Paper|Follower");
            Check(broker.EventPumps == 3 && !registration.SourceActive && broker.Placed.Count == 0,
                "An empty saved selection still services retained orders and the elected observer when chart trading resumes");
            study.Environment.IsAutoTradingMode = false;
            saveSelection.Invoke(routing, new object[] { study, "Paper|Follower" });
            engine.ObserveLeader(new MirrorObservation { BrokerKey = "Paper|Leader|42", PhysicalFingerprint = "entry-42",
                Sequence = engine.NextObservationSequence(), Terms = active, State = MirrorState.Filled, Filled = 1,
                AverageTicks = 400, AtUtc = DateTime.UtcNow });
            bool removalRejected = false;
            try { saveSelection.Invoke(routing, new object[] { study, "" }); }
            catch (System.Reflection.TargetInvocationException error)
            { removalRejected = error.InnerException is InvalidOperationException && error.InnerException.Message.Contains("Reconcile"); }
            Check(removalRejected && FollowerSelection.TryRead(study.PersistData, out selected) && selected == "Paper|Follower" &&
                !engine.Routes.Single().Disabled && engine.Routes.Single().Trades.Values.Single().LeaderNet == 1,
                "An unresolved entry prevents removal through the picker and preserves both saved membership and the ledger");
            registration.Dispose();
            registration = MirrorHostRegistration.ObserveRetained(study, study.PersistData.Split('\n')[1]);
            Check(registration != null && !registration.SourceActive && registration.AuthoredOrders().Single().Name == "ContextEntry",
                "A stopped chart can reopen its retained coordinator for observation after module or workspace recovery");
            registration.Dispose(); registration = null;
            var monitorStudy = new Study { TradeManager = broker };
            monitorStudy.Environment.IsRealTimeCalc = true;
            monitorStudy.Environment.CalcReason = CalculationReason.Timer;
            monitorStudy.NativeIdentityRead = name => { throw new InvalidOperationException("Monitor must not read a primary identity"); };
            var monitor = new AQMultiAccountRouting(monitorStudy);
            monitor.ServiceMirrorMonitor(monitorStudy);
            registration = MirrorHostRegistration.ObserveCoordinator(monitorStudy);
            Check(!registration.SourceActive && broker.EventPumps == 4 && broker.Placed.Count == 0,
                "A dedicated monitor pumps retained history after the final source registration is removed without publishing or submitting orders");
            monitorStudy.Environment.IsAutoTradingMode = true;
            bool monitorRejected = false;
            try { monitor.ServiceMirrorMonitor(monitorStudy); } catch (InvalidOperationException) { monitorRejected = true; }
            Check(monitorRejected && broker.EventPumps == 4,
                "The monitor refuses Auto Trading before SDK work or source registration");
        }
        finally
        {
            if (registration != null) registration.Dispose();
            MirrorHostRegistration.TestStateDirectory = null;
            if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true);
        }
    }

    private static void MirrorCompletedBarOnTimer()
    {
        var broker = new TestBroker();
        var study = new Study { Profile = "Paper", Account = "Leader", TradeManager = broker, MultiAccountMirrorPreview = true };
        study.PersistData = FollowerSelection.EnsureMirrorIdentity(null, "Paper|Follower");
        study.Environment.IsAutoTradingMode = study.Environment.IsRealTimeCalc = true;
        study.Bars.Info.Name = "MNQ"; study.Bars.CurrentBar = 1; study.Bars.Status = EBarState.Close;
        string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-host-timer-close-" + Guid.NewGuid().ToString("N"));
        MirrorHostRegistration.TestStateDirectory = directory;
        MirrorHostRegistration registration = null;
        try
        {
            registration = MirrorHostRegistration.Register(study, study.PersistData.Split('\n')[1], new MCSymbolInfo(), "Paper|Follower");
            var routing = new AQMultiAccountRouting(study);
            study.Environment.CalcReason = CalculationReason.Default;
            Check(!routing.ServiceMirror(study, "Paper|Follower"), "An ordinary completed source bar stays a strategy decision");
            var stop = routing.MirrorStop(Contracts.UserSpecified, "RetainedStop", EOrderAction.Buy);
            using (var frame = routing.BeginMirrorDecision()) { routing.MirrorSend(stop, 28600, 1); frame.Complete(); }
            study.Environment.CalcReason = CalculationReason.Timer;
            study.NativeIdentityRead = name => { throw new InvalidOperationException("Unstable timer identity read: " + name); };
            // The preceding bar already ran. A repeated close is inspection.
            Check(routing.ServiceMirror(study, "Paper|Follower") && broker.EventPumps == 1,
                "A repeated timer close drains the SDK without replaying an already processed strategy bar");
            study.Bars.CurrentBar = 2;
            int pumps = broker.EventPumps;
            Check(!routing.ServiceMirror(study, "Paper|Follower") && broker.EventPumps == pumps,
                "The first actual completed bar on Timer is preserved without SDK calls or unsafe identity reads");
            using (var frame = routing.BeginMirrorDecision()) { routing.MirrorSend(stop, 28600, 1); frame.Complete(); }
            Check(registration.AuthoredOrders().Single().Revision == 1 && !registration.AuthoredOrders().Single().Withdrawn,
                "A timer-delivered primary close renews the same authored working order instead of withdrawing or duplicating it");
            Check(routing.ServiceMirror(study, "Paper|Follower") && broker.Placed.Count == 0,
                "Subsequent timers on that completed bar do not generate a second strategy decision or SDK order");
            study.Environment.CalcReason = CalculationReason.Default;
            study.NativeIdentityRead = null; study.Bars.CurrentBar = 3; study.Bars.Status = EBarState.Open;
            Check(!routing.ServiceMirror(study, "Paper|Follower"), "Ordinary intrabar callbacks retain their existing signal guards");
            study.Environment.CalcReason = CalculationReason.Timer;
            Check(routing.ServiceMirror(study, "Paper|Follower"), "An intrabar timer remains inspection-only");
            study.Environment.CalcReason = CalculationReason.Default;
            study.Bars.CurrentBar = 4; study.Bars.Status = EBarState.Close;
            routing.ServiceMirror(study, "Paper|Follower");
            var stopLimit = routing.MirrorStopLimit(Contracts.UserSpecified, "Fractional", EOrderAction.Buy);
            using (var frame = routing.BeginMirrorDecision())
            {
                routing.MirrorSend(stopLimit, 27870.21, 27870.57, 1);
                frame.Complete();
            }
            var authored = registration.AuthoredOrders().Single(order => order.BaseName == "Fractional");
            Check(authored.StopTicks == 111481 && authored.LimitTicks == 111483 &&
                study.OrderCreator.Sent.Last().EndsWith(" stop 27870.21 limit 27870.57 1"),
                "A tagged stop-limit keeps both raw primary prices and captures a separate on-grid candidate for each leg");
            var buyCap = routing.MirrorLimit(Contracts.UserSpecified, "ShortTarget", EOrderAction.BuyToCover, OrderExit.Total);
            var sellPair = routing.MirrorStopLimit(Contracts.UserSpecified, "SellPair", EOrderAction.SellShort);
            var buyTrigger = routing.MirrorStop(Contracts.UserSpecified, "BuyTrigger", EOrderAction.Buy);
            using (var frame = routing.BeginMirrorDecision())
            {
                routing.MirrorSend(buyCap, 26658.94, 1);
                routing.MirrorSend(sellPair, 100.19, 99.29, 1);
                routing.MirrorSend(buyTrigger, 100.04, 1);
                frame.Complete();
            }
            var candidates = registration.AuthoredOrders().Where(item => !item.Withdrawn).ToDictionary(item => item.BaseName);
            Check(candidates["ShortTarget"].LimitTicks == 106635 && candidates["BuyTrigger"].StopTicks == 401 &&
                candidates["SellPair"].StopTicks == 400 && candidates["SellPair"].LimitTicks == 397,
                "Standalone limits round in the limit direction and both stop-limit fields round in the stop direction");
            Check(broker.Placed.Count == 0,
                "Normalizing a fractional authored price cannot submit a follower without a matching physical acceptance");
        }
        finally
        {
            if (registration != null) registration.Dispose();
            MirrorHostRegistration.TestStateDirectory = null;
            if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true);
        }
    }

    private static void MirrorMarketReversal()
    {
        foreach (int side in new[] { 1, -1 })
        {
            var study = new Study { Profile = "Paper", Account = "Lead", TradeManager = new TestBroker(), MultiAccountMirrorPreview = true };
            study.PersistData = FollowerSelection.EnsureMirrorIdentity(null, "Paper|Follower");
            study.Environment.IsAutoTradingMode = study.Environment.IsRealTimeCalc = true;
            study.Environment.CalcReason = CalculationReason.Default;
            study.Bars.Info.Name = "MNQ"; study.Bars.Status = EBarState.Close;
            string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-reversal-" + Guid.NewGuid().ToString("N"));
            MirrorHostRegistration.TestStateDirectory = directory;
            try
            {
                string instance = study.PersistData.Split('\n')[1];
                using (var registration = MirrorHostRegistration.Register(study, instance, new MCSymbolInfo(), "Paper|Follower"))
                {
                    var routing = new AQMultiAccountRouting(study);
                    routing.ServiceMirror(study, "Paper|Follower");
                    var entry = routing.MirrorMarketNextBar(Contracts.UserSpecified, "Entry", side > 0 ? EOrderAction.Buy : EOrderAction.SellShort);
                    var close = routing.MirrorMarketNextBar(Contracts.UserSpecified, "RevExit", side > 0 ? EOrderAction.Sell : EOrderAction.BuyToCover, OrderExit.Total);
                    var reverse = routing.MirrorMarketNextBar(Contracts.UserSpecified, "RevEntry", side > 0 ? EOrderAction.SellShort : EOrderAction.Buy);
                    using (var frame = routing.BeginMirrorDecision()) { routing.MirrorSend(entry, 2); frame.Complete(); }
                    var engine = (MirrorEngine)typeof(MirrorHostRegistration).GetField("engine",
                        System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.NonPublic).GetValue(null);
                    var first = registration.AuthoredOrders().Single();
                    var utc = DateTime.UtcNow;
                    engine.ObserveLeader(new MirrorObservation { BrokerKey = "lead-entry", Terms = first, Filled = 2,
                        AverageTicks = 10000, State = MirrorState.Filled, Sequence = 1, AtUtc = utc });
                    using (var frame = routing.BeginMirrorDecision())
                    {
                        routing.MirrorReverse(close, 2, reverse, 1);
                        frame.Complete();
                    }
                    var orders = registration.AuthoredOrders().Where(order => !order.Withdrawn).ToDictionary(order => order.BaseName);
                    Check(orders.Count == 2 && orders["RevExit"].Trade == first.Trade && orders["RevEntry"].Trade == "2" &&
                        orders["RevExit"].Side == -side && orders["RevEntry"].Side == -side &&
                        orders["RevExit"].Quantity == 2 && orders["RevEntry"].Quantity == 1,
                        "A market reversal must close the existing episode and open a separately attributable episode");
                    var reopened = new AQMultiAccountRouting(study);
                    reopened.ServiceMirror(study, "Paper|Follower");
                    var resumedClose = reopened.MirrorMarketNextBar(Contracts.UserSpecified, "RevExit", side > 0 ? EOrderAction.Sell : EOrderAction.BuyToCover, OrderExit.Total);
                    var resumedEntry = reopened.MirrorMarketNextBar(Contracts.UserSpecified, "RevEntry", side > 0 ? EOrderAction.SellShort : EOrderAction.Buy);
                    using (var frame = reopened.BeginMirrorDecision())
                    {
                        reopened.MirrorReverse(resumedClose, 2, resumedEntry, 1);
                        frame.Complete();
                    }
                    var renewed = registration.AuthoredOrders().Where(order => !order.Withdrawn).ToDictionary(order => order.BaseName);
                    Check(renewed.Count == 2 && renewed["RevExit"].Key == orders["RevExit"].Key &&
                        renewed["RevEntry"].Key == orders["RevEntry"].Key &&
                        study.OrderCreator.Sent.Skip(study.OrderCreator.Sent.Count - 2).SequenceEqual(new[] {
                            MirrorWireIdentity.For(orders["RevExit"]) + " market 2", MirrorWireIdentity.For(orders["RevEntry"]) + " market 1" }),
                        "Reloading a pending reversal must preserve both physical order tags on renewal");
                }
            }
            finally
            {
                MirrorHostRegistration.TestStateDirectory = null;
                if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true);
            }
        }
    }

    private static void ManagedStopLimitForwarding()
    {
        var study = new Study();
        var routing = new AQMultiAccountRouting(study);
        var order = routing.MirrorStopLimit(Contracts.UserSpecified, "qualified-stop-limit", EOrderAction.Buy);
        routing.MirrorSend(order, 27000.25, 27001.75, 2);
        Check(study.OrderCreator.Sent.Single() == "qualified-stop-limit stop 27000.25 limit 27001.75 2",
            "The managed stop-limit wrapper preserves both leader prices and the exact quantity when mirroring is inactive");
    }

    private static void EntryAndPartialFills()
    {
        var broker = new TestBroker();
        broker.AddProfile("First", "PartialA", "PartialB");
        broker.AddProfile("Second", "PartialC");
        var router = Router(broker, "First|PartialA;First|PartialB;Second|PartialC", new List<string>());
        router.Service(7, true);
        router.Update(new[] { new AccountEntry(1, 2, null, Bracket) }, false, false);
        Check(broker.Placed.Select(ticket => ticket.Snapshot.Account).SequenceEqual(new[] { "PartialA", "PartialB", "PartialC" }),
            "Each account receives one independent request, including those on one shared profile");
        Check(broker.Placed.All(ticket => ticket.Parameters.category == MTPA_OrdrCtgry.eMTPA_OC_Market &&
            ticket.Parameters.contracts == 2), "The direct market request uses the strategy quantity");
        router.Service(8, false);
        router.Service(8, false);
        Check(broker.Placed.Count == 3, "Polling cannot resend a pending market entry");

        broker.Fill(broker.Placed[0], 1, 100, false);
        router.Service(8, false);
        var bracket = broker.Placed.Skip(3).ToArray();
        Check(bracket.Length == 2 && bracket.All(order => order.Snapshot.Account == "PartialA" &&
            order.Group == MTPA_OCOGroupType.eMTPA_OCOGT_ReduceSize && order.Parameters.contracts == 1),
            "Only the filled account gets a size-one native OCO bracket");
        Check(bracket[0].Parameters.stop_price == 98 && bracket[1].Parameters.limit_price == 104,
            "First bracket uses the first follower fill");
        broker.Fill(broker.Placed[0], 2, 100.5, true);
        broker.Fill(broker.Placed[1], 2, 102, true);
        router.Service(8, false);
        Check(broker.Placed[5].Parameters.stop_price == 99 && broker.Placed[6].Parameters.limit_price == 105 &&
            broker.Placed[5].Parameters.contracts == 1, "The second bracket protects only the new fill at 101");
        Check(broker.Placed[7].Parameters.stop_price == 100 && broker.Placed[8].Parameters.limit_price == 106 &&
            broker.Placed[7].Parameters.contracts == 2, "The second account uses its own fill and quantity");
        Check(broker.Placed.Count == 9, "The third account still awaits its entry fill");
        router.Release();
    }

    private static void DelayedAndGapProtection()
    {
        var broker = new TestBroker();
        broker.AddProfile("Paper", "Delay");
        var router = Router(broker, "Paper|Delay", new List<string>());
        router.Service(10, true);
        var delayed = new AccountBracket(99, 106, null, null, false);
        router.Update(new[] { new AccountEntry(1, 1, null, delayed) }, false, false);
        broker.Fill(broker.Placed[0], 1, 100, true);
        router.Service(10, true);
        router.Service(11, false);
        Check(broker.Placed.Count == 1, "A delayed strategy waits until the next completed bar");
        router.Service(11, true);
        Check(broker.Placed.Count == 3 && broker.Placed[1].Parameters.stop_price == 99 &&
            broker.Placed[2].Parameters.limit_price == 106, "The delayed bracket preserves absolute signal prices");
        router.Release();

        broker = new TestBroker();
        broker.AddProfile("Paper", "Gap");
        router = Router(broker, "Paper|Gap", new List<string>());
        router.Service(10, true);
        router.Update(new[] { new AccountEntry(1, 1, null, new AccountBracket(99, 106, null, null, true)) }, false, false);
        broker.Fill(broker.Placed[0], 1, 98, true);
        router.Service(11, false);
        router.Service(11, false);
        Check(broker.Placed.Count == 2 && broker.Placed[1].Parameters.category == MTPA_OrdrCtgry.eMTPA_OC_Market &&
            broker.Placed[1].Parameters.action == MTPA_OrdrActn.eMTPA_OA_Sell,
            "A fill through a frozen absolute stop produces a close instead of an invalid bracket");
        router.Release();
    }

    private static void StopPairReplacement()
    {
        var broker = new TestBroker();
        broker.AddProfile("Paper", "TwinRefresh");
        var router = Router(broker, "Paper|TwinRefresh", new List<string>());
        var entries = new[] { new AccountEntry(1, 1, 101, Bracket), new AccountEntry(-1, 1, 99, Bracket) };
        router.Service(1, true);
        router.Update(entries, true, false);
        Check(broker.Placed.Count == 2 && broker.Placed.All(order =>
            order.Group == MTPA_OCOGroupType.eMTPA_OCOGT_CancellOthers && order.GroupSize == 2),
            "Both Twin stop entries are issued in one OCO group on the account");
        router.Update(entries, true, false);
        Check(broker.Placed.Count == 2 && broker.Placed.All(order => !order.CancellationRequested),
            "An unchanged stop pair stays working");
        var changed = new[] { new AccountEntry(1, 1, 101.5, Bracket) };
        router.Update(changed, true, false);
        Check(broker.Placed.Count == 2 && broker.Placed.All(order => order.CancellationRequested),
            "Both old legs must be cancelled before a replacement");
        router.Service(2, false);
        Check(broker.Placed.Count == 2, "Cancellation requests are not terminal acknowledgements");
        broker.AcknowledgeCancellations();
        router.Service(2, false);
        Check(broker.Placed.Count == 3 && broker.Placed[2].Parameters.stop_price == 101.5,
            "The latest replacement is placed once after confirmed cancellations");
        router.Update(new AccountEntry[0], true, false);
        Check(broker.Placed[2].CancellationRequested, "An expired stop intent cancels the working entry");
        router.Update(new[] { new AccountEntry(-1, 1, null, Bracket) }, false, false);
        Check(broker.Placed.Count == 3, "A market signal can't overlap a previously working stop entry");
        broker.AcknowledgeCancellations();
        router.Service(2, false);
        Check(broker.Placed.Count == 4 && broker.Placed[3].Parameters.category == MTPA_OrdrCtgry.eMTPA_OC_Market,
            "The fresh market signal can follow an acknowledged stop cancellation");
        router.Release();
    }

    private static void CompetingEntryFills()
    {
        var broker = new TestBroker();
        broker.AddProfile("Paper", "Twin");
        var log = new List<string>();
        var router = Router(broker, "Paper|Twin", log);
        router.Service(1, true);
        router.Update(new[] { new AccountEntry(1, 2, 101, Bracket),
            new AccountEntry(-1, 2, 99, Bracket) }, true, false);
        broker.Fill(broker.Placed[0], 2, 101, true);
        broker.Fill(broker.Placed[1], 1, 99, false);
        router.Service(2, false);
        Check(broker.Placed.Count == 2 && broker.Placed[1].CancellationRequested,
            "A dual OCO fill triggers cancellation before neutralizing the remainder");
        broker.AcknowledgeCancellations();
        router.Service(2, false);
        Check(broker.Placed.Count == 3 && broker.Placed[2].Parameters.contracts == 1 &&
            broker.Placed[2].Parameters.action == MTPA_OrdrActn.eMTPA_OA_Sell,
            "A dual OCO fill closes only the unmatched exposure");
        broker.Fill(broker.Placed[2], 1, 100, true);
        router.Service(2, false);
        router.Update(new[] { new AccountEntry(1, 1, null, Bracket) }, false, false);
        Check(broker.Placed.Count == 3 && log.Any(message => message.Contains("HALTED")),
            "The account stays halted after clearing both OCO fills");
        router.Release();
    }

    private static void FlattenAndReverse()
    {
        var broker = new TestBroker();
        broker.AddProfile("Paper", "Reverse");
        var router = Router(broker, "Paper|Reverse", new List<string>());
        router.Service(1, true);
        router.Update(new[] { new AccountEntry(1, 2, null, Bracket) }, false, false);
        broker.Fill(broker.Placed[0], 2, 100, true);
        router.Service(2, false);
        router.Update(new[] { new AccountEntry(-1, 1, null, Bracket) }, false, true);
        Check(broker.Placed.Count == 3 && broker.Placed.Skip(1).All(order => order.CancellationRequested),
            "Reversal first clears both sides of the old protective bracket");
        broker.AcknowledgeCancellations();
        router.Service(2, false);
        Check(broker.Placed.Count == 4 && broker.Placed[3].Parameters.contracts == 2 &&
            broker.Placed[3].Parameters.action == MTPA_OrdrActn.eMTPA_OA_Sell,
            "Close size is confirmed exposure, not the requested reversal size");
        router.Service(2, false);
        Check(broker.Placed.Count == 4, "No reverse entry while the closing order is pending");
        broker.Fill(broker.Placed[3], 2, 101, true);
        router.Service(2, false);
        Check(broker.Placed.Count == 5 && broker.Placed[4].Parameters.contracts == 1 &&
            broker.Placed[4].Parameters.action == MTPA_OrdrActn.eMTPA_OA_Sell,
            "Opposite entry follows only after the position is confirmed flat");

        broker.Fill(broker.Placed[4], 1, 101, true);
        router.Service(3, false);
        var stop = broker.Placed[5];
        var target = broker.Placed[6];
        Check(stop.Parameters.stop_price == 103 && target.Parameters.limit_price == 97,
            "Short brackets use the correct side and distances");
        broker.Fill(target, 1, 97, true);
        stop.Snapshot.State = ETM_OrderState.eTM_OS_Cancelled;
        router.Service(3, false);
        Check(broker.Placed.Count == 7, "A completed OCO exit never emits another close");
        router.Release();
    }

    private static void RejectionsAndIsolation()
    {
        var broker = new TestBroker();
        broker.AddProfile("Bad", "BadSend").RejectSubmission = true;
        broker.AddProfile("Paper", "B", "C");
        var log = new List<string>();
        var router = Router(broker, "Bad|BadSend;Paper|B;Paper|C", log);
        broker.Positions.Add(new Position { Profile="Paper", Account="C", MCSymbol="MNQ", Value=1 });
        router.Service(1, true);
        router.Update(new[] { new AccountEntry(1, 1, null, Bracket) }, false, false);
        Check(broker.Placed.Count == 1 && broker.Placed[0].Snapshot.Account == "B",
            "A transport failure and a non-flat startup do not prevent the healthy follower from routing");
        Check(log.Count(entry => entry.Contains("HALTED")) == 2, "Each failed route is identified in the log");
        broker.Fill(broker.Placed[0], 1, 100, true);
        router.Service(2, false);
        broker.Placed[1].Snapshot.State = ETM_OrderState.eTM_OS_Rejected;
        router.Service(2, false);
        Check(broker.Placed[2].CancellationRequested, "A protective stop rejection cancels the sibling");
        broker.AcknowledgeCancellations();
        router.Service(2, false);
        Check(broker.Placed.Count == 4 && broker.Placed[3].Parameters.category == MTPA_OrdrCtgry.eMTPA_OC_Market,
            "Confirmed exposure is flattened on protective-order rejection");
        broker.Fill(broker.Placed[3], 1, 100, true);
        router.Service(2, false);
        router.Update(new[] { new AccountEntry(1, 1, null, Bracket) }, false, false);
        Check(broker.Placed.Count == 4 && log.Any(message => message.Contains("Risk incident cleared")),
            "A rejected bracket cannot silently start another trade after the emergency close");
        router.Release();
    }

    private static void SharedFollowerHandoff()
    {
        var broker = new TestBroker();
        broker.AddProfile("Paper", "SharedAccount");
        var firstLog = new List<string>();
        var secondLog = new List<string>();
        var first = Router(broker, "Paper|SharedAccount", firstLog, "FirstStudy");
        var second = Router(broker, "Paper|SharedAccount", secondLog, "SecondStudy");
        var buy = new[] { new AccountEntry(1, 1, null, Bracket) };
        var sell = new[] { new AccountEntry(-1, 1, null, Bracket) };
        first.Service(1, true);
        first.Update(buy, false, false);
        second.Service(1, true);
        Check(firstLog.Any(message => message.Contains("armed")) && secondLog.Any(message => message.Contains("armed")),
            "Both strategies can arm the shared account even while the first has a pending entry");

        second.Update(sell, false, true);
        Check(broker.Placed.Count == 1 && !broker.Placed[0].CancellationRequested &&
            secondLog.Any(message => message.Contains("SecondStudy") && message.Contains("busy with FirstStudy")),
            "A standby strategy logs the skipped reversal without canceling or adding orders");

        broker.Fill(broker.Placed[0], 1, 100, true);
        first.Service(1, false);
        Check(broker.Placed.Count == 3, "The first strategy protects the shared fill with its own bracket");
        second.Flatten(0);
        Check(broker.Placed.Skip(1).All(order => !order.CancellationRequested),
            "A standby strategy cannot cancel the owner's protection");
        first.Flatten(0);
        Check(broker.Placed.Skip(1).All(order => order.CancellationRequested),
            "Only the owner cancels its protection to flatten");
        broker.AcknowledgeCancellations();
        first.Service(2, false);
        second.Update(sell, false, false);
        Check(broker.Placed.Count == 4 && broker.Placed[3].Parameters.contracts == 1 &&
            broker.Placed[3].Parameters.action == MTPA_OrdrActn.eMTPA_OA_Sell,
            "The pending close keeps ownership and covers only the owner's exposure");

        broker.Fill(broker.Placed[3], 1, 101, true);
        first.Service(2, false);
        second.Service(2, false);
        Check(broker.Placed.Count == 4, "The shared follower does not replay skipped entries after becoming flat");
        second.Update(sell, false, false);
        Check(broker.Placed.Count == 5 && broker.Placed[4].Parameters.action == MTPA_OrdrActn.eMTPA_OA_Sell,
            "A fresh second strategy entry trades after the confirmed handoff");
        first.Flatten(0);
        first.RequireIdleForReconfiguration();
        Check(!broker.Placed[4].CancellationRequested, "The previous owner can change selection without affecting the new order");
        broker.Placed[4].Snapshot.State = ETM_OrderState.eTM_OS_Cancelled;
        second.Service(3, false);
        first.Release();
        second.Release();
    }

    private static void DetachedFollowerHandoff()
    {
        var broker = new TestBroker();
        var profile = broker.AddProfile("Paper", "DetachedAccount", "LaggedAccount", "UnconfirmedAccount");
        var log = new List<string>();
        var buy = new[] { new AccountEntry(1, 1, null, NoBracket) };
        var departing = Router(broker, "Paper|DetachedAccount;Paper|LaggedAccount", log, "DepartingStudy");
        var waiting = Router(broker, "Paper|DetachedAccount;Paper|LaggedAccount", log, "WaitingStudy");
        departing.Service(1, true);
        departing.Update(buy, false, false);
        departing.Release();
        waiting.Service(1, true);
        waiting.Update(buy, false, false);
        Check(broker.Placed.Count == 2, "Removing a study retains ownership for both outstanding entries");

        broker.Placed[0].Snapshot.State = ETM_OrderState.eTM_OS_Cancelled;
        broker.Fill(broker.Placed[1], 1, 100, true);
        broker.Positions.Clear(); // The execution arrived before the position snapshot.
        waiting.Service(1, false);
        Check(broker.Placed.Count == 2, "A detached account still needs a fresh request after the final cancellation");
        waiting.Update(buy, false, false);
        Check(broker.Placed.Count == 3 && broker.Placed[2].Snapshot.Account == "DetachedAccount",
            "A detached account with an unclosed fill stays reserved even while its position snapshot looks flat");
        broker.Placed[2].Snapshot.State = ETM_OrderState.eTM_OS_Cancelled;
        waiting.Service(2, false);
        waiting.Release();

        var uncertain = Router(broker, "Paper|UnconfirmedAccount", log, "UncertainStudy");
        var replacement = Router(broker, "Paper|UnconfirmedAccount", log, "ReplacementStudy");
        profile.RejectSubmission = true;
        uncertain.Service(1, true);
        uncertain.Update(buy, false, false);
        uncertain.Release();
        profile.RejectSubmission = false;
        replacement.Service(1, true);
        replacement.Update(buy, false, false);
        Check(broker.Placed.Count == 3 && log.Any(message => message.Contains("busy with UncertainStudy")),
            "A submission with unknown status keeps ownership even with an empty tracker");
        replacement.Release();
    }

    private static void CompetingSharedEntries()
    {
        // Each study can still see a flat tracker before either order is acknowledged.
        var firstView = new TestBroker();
        var secondView = new TestBroker();
        firstView.AddProfile("Paper", "CompetingAccount");
        secondView.AddProfile("Paper", "CompetingAccount");
        var first = Router(firstView, "Paper|CompetingAccount", new List<string>());
        var second = Router(secondView, "Paper|CompetingAccount", new List<string>());
        var buy = new[] { new AccountEntry(1, 1, null, NoBracket) };
        first.Service(1, true);
        second.Service(1, true);
        Parallel.Invoke(() => first.Update(buy, false, false), () => second.Update(buy, false, false));
        Check(firstView.Placed.Count + secondView.Placed.Count == 1,
            "Concurrent entries cannot both acquire the same account while their broker views show flat");
        foreach (var order in firstView.Placed.Concat(secondView.Placed))
            order.Snapshot.State = ETM_OrderState.eTM_OS_Cancelled;
        first.Service(2, false);
        second.Service(2, false);
        first.Release();
        second.Release();
    }

    private sealed class Study : SignalObject
    {
        private AQMultiAccountRouting routing;
        public bool MultiAccountMirrorPreview { get; set; }
        public bool MultiAccountOrderMirroring { get; set; }
        public string MultiAccountInstanceId { get; set; }
        public string MultiAccountFollowers { get { return Routes; } set { Routes = value; } }
        public string Routes;
        public bool EmitEntry;
        public int Decisions;
        public Study() : base(null) {}
        protected override void Create() { routing = new AQMultiAccountRouting(this); }
        protected override void StartCalc() { routing.StartPicker(this); }
        protected override void OnMouseEvent(MouseClickArgs args)
        {
            if (!routing.OpenPicker(args)) base.OnMouseEvent(args);
        }
        protected override void CalcBar()
        {
            if (routing.Service(this,Routes)) return;
            ++Decisions;
            if (EmitEntry) routing.Enter(1,1,NoBracket);
        }
    }

    private static Study PickerStudy(TestBroker broker, string routes, string saved = null)
    {
        var study = new Study {
            Routes=routes, PersistData=saved, Profile="Paper", Account="Primary",
            TradeManager=broker, EmitEntry=true
        };
        study.Bars.Info.Name = "MNQ";
        study.Environment.ApplicationCode = EApplicationCode.Charting;
        study.Initialize();
        return study;
    }

    private static FollowerPickerState Pick(Study study, bool save, FollowerRoute[] selection = null)
    {
        study.FollowerWindow.Submit(save, selection);
        int decisions = study.Decisions;
        study.Environment.CalcReason = CalculationReason.Timer;
        study.Calculate();
        study.Environment.CalcReason = CalculationReason.Default;
        Check(study.Decisions == decisions, "A picker timer cannot trigger a new strategy decision");
        return study.FollowerWindow.Latest;
    }

    private static void PickerWorkspaceSelection()
    {
        var broker = new TestBroker();
        broker.AddProfile("Paper", "Primary", "PickerA", "PickerB", "PickerC");
        broker.AddProfile("Other", Enumerable.Range(0,20).Select(n => "Other" + n).ToArray());
        var disconnected = broker.AddProfile("Offline", "PickerMissing");
        disconnected.ConnectionState = ETM_ConnectionChanged.eTM_CC_Disconnected;
        var study = PickerStudy(broker,"Paper|PickerA|BrokerMNQ;Offline|PickerMissing");
        Check(study.FollowerWindow.Opens == 0, "Chart initialization opens no window");
        study.Click(new MouseClickArgs { keys=Keys.None, buttons=MouseButtons.Left });
        study.Click(new MouseClickArgs { keys=Keys.ControlKey, buttons=MouseButtons.Right });
        Check(study.FollowerWindow.Opens == 0, "Ordinary clicks do not open the account picker");
        study.Click(new MouseClickArgs { keys=Keys.ControlKey, buttons=MouseButtons.Left });
        study.Environment.CalcReason = CalculationReason.Timer;
        study.Calculate();
        study.Environment.CalcReason = CalculationReason.Default;
        var state = study.FollowerWindow.Latest;
        Check(study.FollowerWindow.Opens == 1 && state.Saved.Length == 2 && study.Decisions == 0,
            "Ctrl+left-click opens the picker and loads saved routes without evaluating a trade");
        Check(state.PrimaryAccount == "Primary" && state.Available.Length == 23 &&
            state.Available.All(route => route.Account != "Primary"), "The current inventory excludes the primary");
        Check(state.Draft.Any(route => route.Key == "Offline|PickerMissing") &&
            FollowerSelection.Missing(state.Draft,state.Available).SequenceEqual(new[] { "Offline|PickerMissing" }),
            "A disconnected saved follower remains visible and is flagged");
        Check(!Pick(study,true,state.Draft).Applied && string.IsNullOrEmpty(study.PersistData),
            "An unavailable account cannot be silently saved or removed");

        var draft = state.Draft.Where(route => route.Profile != "Offline")
            .Concat(state.Available.Where(route => route.Profile == "Other")).ToArray();
        Check(Pick(study,false,draft).Draft.Length == 21 && string.IsNullOrEmpty(study.PersistData),
            "Refreshing keeps pending choices without persisting them");
        Check(Pick(study,false).Draft.Length == 2, "Reopening after Cancel loads the original selection");
        state = Pick(study,true,draft);
        string destinations;
        Check(state.Applied && FollowerSelection.TryRead(study.PersistData,out destinations) &&
            destinations.Contains("Paper|PickerA|BrokerMNQ"), "Saving preserves an existing broker-symbol override");
        Check(broker.Placed.Count == 0 && state.Saved.Length == 21, "A variable number of selected accounts saves without orders");

        var restored = PickerStudy(broker,"Paper|PickerC",study.PersistData);
        Check(Pick(restored,false).Saved.Length == 21,
            "A recreated signal restores its workspace selection");
        Check(Pick(restored,true,new FollowerRoute[0]).Applied, "The picker supports saving without followers");
        restored.Environment.IsAutoTradingMode = restored.Environment.IsRealTimeCalc = true;
        restored.Calculate();
        Check(broker.Placed.Count == 0, "An explicitly empty workspace selection overrides legacy text");
        int decisions = restored.Decisions;
        restored.Environment.CalcReason = CalculationReason.Timer;
        restored.Calculate();
        Check(restored.Decisions == decisions, "A late picker timer with no pending request remains broker-only");

        var stale = PickerStudy(broker,"", FollowerSelection.Encode("Paper|PickerB;Offline|PickerMissing"));
        stale.Environment.IsAutoTradingMode = stale.Environment.IsRealTimeCalc = true;
        bool rejected = false;
        try { stale.Calculate(); }
        catch (InvalidOperationException ex) { rejected = ex.Message.Contains("Offline|PickerMissing"); }
        Check(rejected && broker.Placed.Count == 0,
            "A saved selection that went offline blocks follower startup instead of silently starting a subset");
    }

    private static void PickerBeforeHostReportsPrimary()
    {
        var broker = new TestBroker();
        broker.AddProfile("Paper", "Primary", "PendingPrimaryFollower");
        var study = PickerStudy(broker,"");
        study.Profile = study.Account = "";
        var state = Pick(study,false);
        Check(state.Editable && state.Available.Length == 2,
            "Connected accounts remain selectable while Auto Trading is off and the primary is unreported");
        Check(Pick(study,true,state.Available.Where(route => route.Account == "PendingPrimaryFollower").ToArray()).Applied &&
            broker.Placed.Count == 0, "Saving followers with an unreported primary does not send orders");

        study.Environment.IsAutoTradingMode = study.Environment.IsRealTimeCalc = true;
        bool missingPrimary = false;
        try { study.Calculate(); }
        catch (InvalidOperationException ex) { missingPrimary = ex.Message.Contains("primary Auto Trading profile and account"); }
        Check(missingPrimary && broker.Placed.Count == 0, "Routing requires the actual chart primary at startup");

        study.Profile = "Paper";
        study.Account = "Primary";
        study.Calculate();
        Check(broker.Placed.Count == 1 && broker.Placed[0].Snapshot.Account == "PendingPrimaryFollower",
            "Routing uses the saved follower after the primary becomes known");

        var collision = PickerStudy(broker,"");
        collision.Profile = collision.Account = "";
        var primaryChoice = Pick(collision,false).Available.Where(route => route.Account == "Primary").ToArray();
        Check(Pick(collision,true,primaryChoice).Applied, "The picker can save a draft before knowing which account is primary");
        collision.Profile = "Paper";
        collision.Account = "Primary";
        collision.Environment.IsAutoTradingMode = collision.Environment.IsRealTimeCalc = true;
        bool duplicatePrimary = false;
        try { collision.Calculate(); }
        catch (ArgumentException ex) { duplicatePrimary = ex.Message.Contains("Remove the primary account"); }
        Check(duplicatePrimary && broker.Placed.Count == 1,
            "A selected follower that turns out to be the primary blocks routing before a duplicate order");
    }

    private static void PickerReconfiguration()
    {
        var broker = new TestBroker();
        broker.AddProfile("Paper", "Primary", "ChangeA", "ChangeB");
        var study = PickerStudy(broker,"",FollowerSelection.Encode("Paper|ChangeA"));
        var state = Pick(study,false);
        var next = state.Available.Where(route => route.Account == "ChangeB").ToArray();

        study.FollowerWindow.Submit(true,next);
        study.Environment.IsAutoTradingMode = true;
        study.Environment.CalcReason = CalculationReason.Timer;
        study.Calculate();
        Check(!study.FollowerWindow.Latest.Applied && study.PersistData.EndsWith("Paper|ChangeA"),
            "Saving is blocked if Auto Trading is switched on before the request reaches the calculation thread");
        study.Environment.IsRealTimeCalc = true;
        study.Environment.CalcReason = CalculationReason.Default;
        study.Calculate();
        Check(broker.Placed.Count == 1 && broker.Placed[0].Snapshot.Account == "ChangeA",
            "Trading uses the last saved follower");
        study.Environment.IsAutoTradingMode = false;
        study.Profile = study.Account = "";
        Check(!Pick(study,true,next).Applied && study.PersistData.EndsWith("Paper|ChangeA") &&
            study.FollowerWindow.Latest.Message.Contains("unconfirmed orders"),
            "Replacing followers waits while an old route still has working orders");
        broker.Placed[0].Snapshot.State = ETM_OrderState.eTM_OS_Cancelled;
        Check(Pick(study,true,next).Applied && study.PersistData.EndsWith("Paper|ChangeB") &&
            broker.Placed.Count == 1, "Clearing the old route permits editing without a new order");
        study.Profile = "Paper";
        study.Account = "Primary";
        study.Environment.IsAutoTradingMode = true;
        study.Calculate();
        Check(broker.Placed.Count == 2 && broker.Placed[1].Snapshot.Account == "ChangeB",
            "The next real-time decision uses the new saved follower");
    }

    private static void ConfigurationAndCallbacks()
    {
        var broker = new TestBroker();
        broker.AddProfile("Paper", "A");
        var log = new List<string>();
        foreach (string invalid in new[] { "Paper|Lead", "Paper|A;Second|a", "Paper|", "Paper" })
        {
            bool rejected = false;
            try { Router(broker,invalid,log); }
            catch (ArgumentException) { rejected = true; }
            Check(rejected, "Malformed, duplicate and primary account routes are rejected");
        }

        var study = new Study { Routes="Paper|A", Profile="Primary", Account="Lead", TradeManager=broker, EmitEntry=true };
        study.Bars.Info.Name = "MNQ";
        study.Initialize();
        study.Calculate();
        study.Environment.IsAutoTradingMode = true;
        study.Calculate();
        study.Environment.IsRealTimeCalc = true;
        study.Environment.CalcReason = CalculationReason.LeftMouseClick;
        study.Calculate();
        Check(broker.Placed.Count == 0 && study.ExecControl.Timers == 0,
            "Historical, automation-off and commentary callbacks never route");
        study.Environment.CalcReason = CalculationReason.Default;
        study.Calculate();
        Check(broker.Placed.Count == 1 && study.ExecControl.Timers == 1, "A real-time decision routes and schedules tracking");
        int decisions = study.Decisions;
        study.Environment.CalcReason = CalculationReason.Timer;
        study.Calculate();
        Check(study.Decisions == decisions && broker.Placed.Count == 1,
            "Timer services broker state without evaluating the strategy again");
    }
}
