namespace PowerLanguage.Function
{
    using System;
    using System.Collections.Concurrent;
    using System.Collections.Generic;
    using System.Globalization;
    using System.Linq;
    using System.Reflection;
    using System.Threading;
    using AlphaQuest.Mirroring;
    using PowerLanguage.Strategy;
    using PowerLanguage.TradeManager;
    using ATCenterProxy.interop;

    // Instrument the actual managed order Send calls. A complete decision frame
    // carries both repeated working orders and explicit strategy withdrawals.
    public partial class AQMultiAccountRouting
    {
        partial void AuditBegin();
        partial void AuditEnd(bool complete);
        partial void AuditOrder(object handle, int quantity, double? price, double? limit);
        partial void AuditReversal(bool enabled);
        partial void AuditCloseOrder(object handle);
        partial void AuditNative(MirrorNativeKind kind, double amount, ESpecOrdersMode mode);
        partial void AuditReset();
        partial void AuditContext(string trigger, string label, double value, string second, double other,
            string third, double last);

        // Optional observation of values already calculated by the strategy.
        // Builds without the recorder compile out the partial method.
        public void DecisionContext(string trigger, string label, double value, string second = null,
            double other = 0, string third = null, double last = 0)
        {
            AuditContext(trigger, label, value, second, other, third, last);
        }
        private readonly Dictionary<object, MirrorOrder> mirrorDefinitions = new Dictionary<object, MirrorOrder>();
        private readonly Dictionary<string, MirrorOrder> mirrorFrame = new Dictionary<string, MirrorOrder>();
        private readonly Dictionary<string, MirrorOrder> previousFrame = new Dictionary<string, MirrorOrder>();
        private readonly Dictionary<string, MirrorOrder> lastAuthored = new Dictionary<string, MirrorOrder>();
        private readonly Dictionary<object, string> wireNames = new Dictionary<object, string>();
        private readonly Dictionary<MirrorNativeKind, MirrorNativeDirective> nativeFrame = new Dictionary<MirrorNativeKind, MirrorNativeDirective>();
        private readonly Dictionary<MirrorNativeKind, MirrorNativeDirective> previousNative = new Dictionary<MirrorNativeKind, MirrorNativeDirective>();
        private string mirrorInstance;
        private long mirrorEpisode = 1;
        private bool mirrorDecision;
        private bool mirrorCaptureReady;
        private bool mirrorIdentityReady;
        private bool mirrorRetainedChecked;
        private int mirrorLastClosingBar;
        private string mirrorPrimaryProfile = "", mirrorPrimaryAccount = "";
        private MirrorHostRegistration mirrorRegistration;
        private string mirrorFault;
        public string MirrorDiagnosticStatus
        { get { return mirrorFault ?? (mirrorRegistration == null ? "Source has no active mirror registration" : mirrorRegistration.Description); } }

        private void SuspendMirrorPump()
        {
            if (mirrorRegistration != null) mirrorRegistration.SuspendPump();
        }

        private void ReleaseMirror()
        {
            if (mirrorRegistration == null) { MirrorHostRegistration.ReleaseSettings(signal); return; }
            mirrorRegistration.Dispose();
            mirrorRegistration = null;
        }

        private bool Preview
        {
            get
            {
                return InputBoolean(signal, "MultiAccountMirrorPreview") || InputBoolean(signal, "MultiAccountOrderMirroring");
            }
        }

        private static bool InputBoolean(SignalObject owner, string name)
        {
            var input = owner.GetType().GetProperty(name);
            return input != null && (bool)input.GetValue(owner, null);
        }

        // Existing preview charts stay observation-only. The new explicit input
        // selects the strategy-scoped transmitter without changing legacy defaults.
        internal static bool TransmissionRequested(SignalObject owner)
        {
            return owner != null && InputBoolean(owner, "MultiAccountOrderMirroring") && !InputBoolean(owner, "MultiAccountMirrorPreview");
        }

        private string Instance()
        {
            if (mirrorInstance == null) mirrorInstance = ReadMirrorIdentity(signal, null);
            return mirrorInstance;
        }

        private static string InputString(SignalObject owner, string name)
        {
            PropertyInfo input = owner.GetType().GetProperty(name);
            return input == null ? null : (string)input.GetValue(owner, null);
        }

        internal static string ReadMirrorIdentity(SignalObject owner, string current)
        {
            string pin = InputString(owner, "MultiAccountInstanceId");
            if (!string.IsNullOrWhiteSpace(pin) && current != null && !string.Equals(current, pin.Trim(), StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("The running study already owns a different mirror identity. Stop copying and verify the saved chart binding.");
            string data = FollowerSelection.EnsureMirrorIdentity(owner.PersistData, InputString(owner, "MultiAccountFollowers"),
                string.IsNullOrWhiteSpace(pin) ? current : pin);
            if (string.IsNullOrEmpty(owner.PersistData) && !string.IsNullOrWhiteSpace(pin))
            {
                string saved = MirrorHostRegistration.SavedFollowers(data.Split('\n')[1]);
                if (saved != null) data = FollowerSelection.Encode(saved, data);
            }
            owner.PersistData = data;
            return data.Split('\n')[1];
        }

        private SOrderParameters Parameters(Contracts contracts, string name, EOrderAction action, OrderExit exit)
        {
            return exit == null ? new SOrderParameters(contracts, name, action) : new SOrderParameters(contracts, name, action, exit);
        }

        private T Definition<T>(T order, string name, EOrderAction action, OrderExit exit, MirrorKind kind) where T : class
        {
            mirrorDefinitions.Add(order, new MirrorOrder { Name = name, BaseName = name,
                Side = action == EOrderAction.Buy || action == EOrderAction.BuyToCover ? 1 : -1,
                Exit = exit != null, Kind = kind, Revision = 1, Quantity = 1,
                SourceTifPending = true, Tif = "PLATFORM" });
            return order;
        }

        public IOrderMarket MirrorMarketNextBar(Contracts contracts, string name, EOrderAction action, OrderExit exit = null)
        {
            return Definition(signal.OrderCreator.MarketNextBar(Parameters(contracts, name, action, exit)), name, action, exit, MirrorKind.Market);
        }
        public IOrderMarket MirrorMarketThisBar(Contracts contracts, string name, EOrderAction action, OrderExit exit = null)
        {
            var order = Definition(signal.OrderCreator.MarketThisBar(Parameters(contracts, name, action, exit)), name, action, exit, MirrorKind.Market);
            AuditCloseOrder(order);
            return order;
        }
        public IOrderPriced MirrorStop(Contracts contracts, string name, EOrderAction action, OrderExit exit = null)
        {
            return Definition(signal.OrderCreator.Stop(Parameters(contracts, name, action, exit)), name, action, exit, MirrorKind.Stop);
        }
        public IOrderPriced MirrorLimit(Contracts contracts, string name, EOrderAction action, OrderExit exit = null)
        {
            return Definition(signal.OrderCreator.Limit(Parameters(contracts, name, action, exit)), name, action, exit, MirrorKind.Limit);
        }
        public IOrderStopLimit MirrorStopLimit(Contracts contracts, string name, EOrderAction action, OrderExit exit = null)
        {
            return Definition(signal.OrderCreator.StopLimit(Parameters(contracts, name, action, exit)), name, action, exit, MirrorKind.StopLimit);
        }

        public void MirrorSend(IOrderMarket order, int quantity)
        {
            TryAuthor(order, quantity, null);
            AuditOrder(order, quantity, null, null);
            if (mirrorDecision) order.Send(WireName(order), quantity);
            else order.Send(quantity);
        }
        public void MirrorReverse(IOrderMarket close, int closeQuantity, IOrderMarket open, int openQuantity)
        {
            if (mirrorDecision)
            {
                try
                {
                    MirrorOrder closing = mirrorDefinitions[close], opening = mirrorDefinitions[open];
                    if (!closing.Exit || opening.Exit || closing.Side != opening.Side || closing.BaseName == opening.BaseName ||
                        closeQuantity <= 0 || openQuantity <= 0)
                        throw new InvalidOperationException("Reversal requires a full close and an opposite entry.");
                    mirrorEpisode = mirrorRegistration.ReversalEpisode(-closing.Side * closeQuantity, closing.BaseName, opening.BaseName);
                    Author(close, closeQuantity, null, null, reversal: true);
                    mirrorEpisode = checked(mirrorEpisode + 1);
                    Author(open, openQuantity, null, null, reversal: true);
                    var closeLeg = mirrorFrame[closing.BaseName];
                    var openLeg = mirrorFrame[opening.BaseName];
                    closeLeg.ReversalPeer = openLeg.Key;
                    openLeg.ReversalPeer = closeLeg.Key;
                }
                catch (Exception error) { CaptureFault(error); }
            }
            AuditReversal(true);
            AuditOrder(close, closeQuantity, null, null);
            AuditOrder(open, openQuantity, null, null);
            AuditReversal(false);
            if (mirrorDecision)
            {
                close.Send(WireName(close), closeQuantity);
                open.Send(WireName(open), openQuantity);
            }
            else
            {
                close.Send(closeQuantity);
                open.Send(openQuantity);
            }
        }

        public void MirrorSend(IOrderPriced order, double price, int quantity)
        {
            TryAuthor(order, quantity, price);
            AuditOrder(order, quantity, price, null);
            if (mirrorDecision) order.Send(WireName(order), price, quantity);
            else order.Send(price, quantity);
        }
        public void MirrorSend(IOrderStopLimit order, double stopPrice, double limitPrice, int quantity)
        {
            TryAuthor(order, quantity, stopPrice, limitPrice);
            AuditOrder(order, quantity, stopPrice, limitPrice);
            if (mirrorDecision) order.Send(WireName(order), stopPrice, limitPrice, quantity);
            else order.Send(stopPrice, limitPrice, quantity);
        }

        private string WireName(object handle)
        {
            return wireNames[handle];
        }

        public void RecordNativeStopLoss(double amount, ESpecOrdersMode mode) { RecordNative(MirrorNativeKind.StopLoss, amount, mode); }
        public void RecordNativeProfitTarget(double amount, ESpecOrdersMode mode) { RecordNative(MirrorNativeKind.ProfitTarget, amount, mode); }
        public void RecordNativeExitOnClose() { RecordNative(MirrorNativeKind.SessionExit, 0, ESpecOrdersMode.PerContract); }
        private void RecordNative(MirrorNativeKind kind, double amount, ESpecOrdersMode mode)
        {
            AuditNative(kind, amount, mode);
            if (!mirrorDecision || mirrorRegistration == null) return;
            // Capture the exact Generate call, including zero. Only an actual
            // accepted matching native order can create a follower order; no
            // assumption about the host's zero-amount behavior is needed.
            try
            {
                if (mode != ESpecOrdersMode.PerContract && mode != ESpecOrdersMode.PerPosition)
                    throw new InvalidOperationException("This native order calculation mode is not qualified.");
                var value = new MirrorNativeDirective { Instance = Instance(), Trade = mirrorEpisode.ToString(CultureInfo.InvariantCulture),
                    Kind = kind, Amount = amount, Mode = mode == ESpecOrdersMode.PerContract ? MirrorNativeMode.PerContract : MirrorNativeMode.PerPosition,
                    Tick = mirrorRegistration.Tick, ChartPointValue = signal.Bars.Info.BigPointValue, Revision = 1 };
                MirrorNativeDirective prior;
                if (previousNative.TryGetValue(kind, out prior) && prior.Trade == value.Trade)
                {
                    value.Generation = prior.Generation + (prior.Wanted ? 0 : 1);
                    value.Revision = prior.Revision + (value.SameTerms(prior) ? 0 : 1);
                }
                value.Validate();
                MirrorNativeDirective repeated;
                if (nativeFrame.TryGetValue(kind, out repeated) && !value.SameTerms(repeated))
                    throw new InvalidOperationException("Conflicting native instructions in one decision require host qualification.");
                nativeFrame[kind] = value;
#if !AQ_ROUTING_TEST
                mirrorRegistration.CaptureNativePriceBasis(value);
#endif
            }
            catch (Exception ex) { CaptureFault(ex); }
        }

        private void TryAuthor(object handle, int quantity, double? price, double? limit = null)
        {
            try { Author(handle, quantity, price, limit); }
            catch (Exception ex) { CaptureFault(ex); }
        }

        private void CaptureFault(Exception error)
        {
            mirrorDecision = false;
            bool firstFault = mirrorFault == null;
            mirrorFault = error.Message;
            if (mirrorRegistration != null) mirrorRegistration.CaptureFault(error.Message, sourceDecisionFailed: true);
            if (firstFault) signal.Output.WriteLine("Mirror capture paused. {0}", error.Message);
        }

        private long ManagedPriceTicks(double price, bool roundUp)
        {
            double tick = mirrorRegistration.Tick;
            double scaled = price / tick;
            long ticks = checked((long)Math.Round(scaled));
            if (Math.Abs(ticks * tick - price) <= tick * 0.000001) return ticks;
            return checked((long)(roundUp ? Math.Ceiling(scaled) : Math.Floor(scaled)));
        }

        private void Author(object handle, int quantity, double? price, double? limit, bool reversal = false)
        {
            if (!mirrorDecision || mirrorRegistration == null) return;
            MirrorOrder order;
            if (!mirrorDefinitions.TryGetValue(handle, out order))
                throw new InvalidOperationException("Managed order was not registered with the mirror factory.");
            order = order.Copy();
            order.Instance = Instance();
            order.Trade = mirrorEpisode.ToString(CultureInfo.InvariantCulture);
            order.Contract = mirrorRegistration.Contract;
            order.Quantity = quantity;
            if (price.HasValue)
            {
                bool stopTrigger = order.Kind == MirrorKind.Stop || order.Kind == MirrorKind.StopLimit;
                long ticks = ManagedPriceTicks(price.Value, stopTrigger ? order.Side > 0 : order.Side < 0);
                if (stopTrigger) order.StopTicks = ticks;
                else order.LimitTicks = ticks;
            }
            if (limit.HasValue)
                // MC 17 Paper Trader rounds both components of a stop-limit
                // in the stop direction. The primary still receives both raw
                // prices and follower admission requires exact accepted terms.
                order.LimitTicks = ManagedPriceTicks(limit.Value, order.Side > 0);
            if (order.Exit && order.Kind != MirrorKind.Market) order.Group = "exits";
            if (!order.Exit && order.Kind == MirrorKind.Stop) order.Group = "entries";
            MirrorOrder prior, latest;
            bool continuing = previousFrame.TryGetValue(order.BaseName, out prior) && prior.Trade == order.Trade &&
                (prior.ReversalPeer != null) == reversal;
            if (continuing)
            {
                order.Name = prior.Name;
                order.Generation = Math.Max(1, prior.Generation);
            }
            else if (lastAuthored.TryGetValue(order.BaseName, out latest) && latest.Trade == order.Trade)
            {
                order.Generation = Math.Max(1, latest.Generation) + 1;
                order.Name = order.BaseName + "#" + order.Generation.ToString(CultureInfo.InvariantCulture);
            }
            string wire = MirrorWireIdentity.For(order);
            mirrorRegistration.ApplySourceDefaults(wire, order);
            if (continuing) order.Revision = prior.Revision + (order.SameTerms(prior) ? 0 : 1);
            wireNames[handle] = wire;
            mirrorFrame[order.BaseName] = order;
        }

        public sealed class MirrorDecision : IDisposable
        {
            private AQMultiAccountRouting owner;
            private bool complete;
            public MirrorDecision(AQMultiAccountRouting owner) { this.owner = owner; }
            public void Complete() { complete = true; }
            public void Dispose()
            {
                if (owner == null) return;
                owner.EndMirrorDecision(complete);
                owner = null;
            }
        }

        public MirrorDecision BeginMirrorDecision()
        {
            AuditBegin();
            mirrorFrame.Clear();
            nativeFrame.Clear();
            mirrorDecision = mirrorCaptureReady && mirrorRegistration != null && mirrorFault == null;
            if (mirrorDecision) mirrorEpisode = mirrorRegistration.CurrentEpisode;
            return new MirrorDecision(this);
        }

        private void EndMirrorDecision(bool complete)
        {
            AuditEnd(complete);
            if (!mirrorDecision) return;
            mirrorDecision = false;
            if (!complete)
            {
                CaptureFault(new InvalidOperationException("Strategy decision did not complete; reconcile generated leader orders before resuming."));
                return;
            }
            bool retainedFrame;
            try { retainedFrame = mirrorRegistration.Commit(mirrorFrame.Values, nativeFrame.Values); }
            catch (Exception ex) { CaptureFault(ex); return; }
            previousFrame.Clear();
            foreach (var item in mirrorFrame)
            {
                previousFrame.Add(item.Key, item.Value.Copy());
                lastAuthored[item.Key] = item.Value.Copy();
            }
            if (retainedFrame) mirrorRegistration.RefreshNativeInstructions(previousNative);
            else previousNative.Clear();
        }

        public void ServiceMirrorMonitor(SignalObject owner)
        {
            if (owner.Environment.IsAutoTradingMode)
                throw new InvalidOperationException("Keep Auto Trading off on the order mirror monitor.");
            if (!owner.Environment.IsRealTimeCalc && owner.Environment.CalcReason != CalculationReason.Timer) return;
            try
            {
                if (mirrorRegistration == null) mirrorRegistration = MirrorHostRegistration.ObserveCoordinator(owner);
                if (mirrorRegistration != null) mirrorRegistration.Pump();
            }
            catch (Exception error) { CaptureFault(error); }
            owner.ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(mirrorRegistration == null ? 1000 : mirrorRegistration.PumpIntervalMs));
        }

        public bool ExecutionEntryAllowed { get; private set; }
        public bool ExecutionCutoff { get; private set; }

        public void ObserveBreakoutLevels(double high, double low, bool holding)
        {
#if !AQ_ROUTING_TEST
            if (guard != null) guard.ObserveSwings(high, low, holding);
#endif
        }

        public bool AllowBreakout(bool buy, double price)
        {
#if !AQ_ROUTING_TEST
            if (guard != null && !guard.Breakout(DateTime.UtcNow, buy, price))
            {
                if (ExecutionEntryAllowed) Status("Skipping pre-activation, used or already crossed breakout level.");
                return false;
            }
#endif
            return ExecutionEntryAllowed;
        }

        public bool ServiceMirror(SignalObject owner, string destinations)
        {
            bool serviced = ServiceRouting(owner, destinations);
#if AQ_ROUTING_TEST
            ExecutionEntryAllowed = true;
            return serviced;
#else
            var reason = owner.Environment.CalcReason;
            if (reason == CalculationReason.LeftMouseClick || reason == CalculationReason.RightMouseClick)
            {
                ExecutionEntryAllowed = false;
                return serviced;
            }
            return GuardCallback(owner, serviced);
#endif
        }

        private bool ServiceRouting(SignalObject owner, string destinations)
        {
            mirrorCaptureReady = false;
            var reason = owner.Environment.CalcReason;
            // Inspection callbacks can expose an incomplete trading context.
            // Preserve commentary behavior without suspending the coordinator
            // or publishing an authored frame on a chart click.
            if (reason == CalculationReason.LeftMouseClick || reason == CalculationReason.RightMouseClick) return false;
            if (!Preview) { MirrorHostRegistration.ProcessRequests(owner); return Service(owner, destinations); }
            signal = owner;
            Active = false; // Legacy derived-bracket calls must not also transmit.
            bool timer = owner.Environment.CalcReason == CalculationReason.Timer;
            if (reason == CalculationReason.Default)
            {
                mirrorPrimaryProfile = owner.Profile ?? "";
                mirrorPrimaryAccount = owner.Account ?? "";
                mirrorIdentityReady = owner.Environment.IsAutoTradingMode && owner.Environment.IsRealTimeCalc &&
                    mirrorPrimaryProfile.Length != 0 && mirrorPrimaryAccount.Length != 0;
            }
            // This host can deliver the actual bar-close calculation with
            // reason Timer and never deliver Default/Close for that bar. Do
            // not turn that first closing calculation into inspection. Each
            // signal keeps its own once-per-bar guard as well.
            bool closing = mirrorIdentityReady && owner.Environment.IsAutoTradingMode && owner.Environment.IsRealTimeCalc &&
                owner.Bars.Status == EBarState.Close && owner.Bars.CurrentBar > mirrorLastClosingBar;
            if (closing) mirrorLastClosingBar = owner.Bars.CurrentBar;
            bool primaryTimer = timer && closing;
            if (!primaryTimer)
            {
                MirrorHostRegistration.ProcessRequests(owner, UseNewCopyIdentity);
                if (picker != null) picker.Process(destinations, SaveFollowers, mirrorPrimaryProfile, mirrorPrimaryAccount);
            }
            string selected;
            if (FollowerSelection.TryRead(owner.PersistData, out selected)) destinations = selected;
            bool inactive = !owner.Environment.IsAutoTradingMode || !owner.Environment.IsRealTimeCalc && !timer;
            if (inactive || string.IsNullOrWhiteSpace(destinations))
            {
                if (inactive) mirrorIdentityReady = false;
                try
                {
                    if ((owner.Environment.IsRealTimeCalc || timer) && !primaryTimer)
                    {
                        if (mirrorRegistration == null && !mirrorRetainedChecked)
                        {
                            mirrorRegistration = MirrorHostRegistration.ObserveRetained(owner, Instance());
                            mirrorRetainedChecked = true;
                        }
                        if (mirrorRegistration != null)
                        {
                            mirrorRegistration.SuspendSource();
                            if (timer) mirrorRegistration.Pump();
                            owner.ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(mirrorRegistration.PumpIntervalMs));
                        }
                    }
                }
                catch (Exception ex) { CaptureFault(ex); }
                return timer && !primaryTimer;
            }
            try
            {
                if (mirrorRegistration != null && !mirrorRegistration.SourceActive && reason == CalculationReason.Default && mirrorIdentityReady)
                {
                    // Recreate the private owner on this supported callback.
                    // Durable context admission prevents rebinding old trades
                    // to another account or a moving contract alias.
                    mirrorRegistration.Dispose(); mirrorRegistration = null;
                }
                if (mirrorRegistration == null && mirrorFault == null && reason == CalculationReason.Default && mirrorIdentityReady)
                {
                    Instance();
                    var symbol = new MCSymbolInfo { symbol = owner.Bars.Info.ASymbolInfo2, data_feed = owner.Bars.Info.DataFeed };
                    mirrorRegistration = MirrorHostRegistration.Register(owner, mirrorInstance, symbol, destinations,
                        mirrorPrimaryProfile, mirrorPrimaryAccount);
                    mirrorEpisode = mirrorRegistration.CurrentEpisode;
                    string currentTrade = mirrorEpisode.ToString(CultureInfo.InvariantCulture);
                    string priorTrade = (mirrorEpisode - 1).ToString(CultureInfo.InvariantCulture);
                    foreach (MirrorOrder restored in mirrorRegistration.AuthoredOrders())
                    {
                        string baseName = restored.BaseName ?? restored.Name;
                        lastAuthored[baseName] = restored;
                        previousFrame.Remove(baseName);
                        // A pending same-bar reversal can still renew the closing
                        // order on the prior trade. Author checks the exact trade.
                        if (!restored.Withdrawn && (restored.Trade == currentTrade ||
                            restored.Trade == priorTrade && restored.Exit && restored.Kind == MirrorKind.Market))
                            previousFrame[baseName] = restored;
                    }
                    mirrorRegistration.RefreshNativeInstructions(previousNative);
                }
                if (mirrorRegistration != null && mirrorIdentityReady)
                {
                    // Avoid native event draining, settings SDK lookups and
                    // unstable identity getters on a primary Timer/Close.
                    // The following repeated/inside Timer can pump normally.
                    if (reason == CalculationReason.Default)
                        mirrorRegistration.CheckPrimary(mirrorPrimaryProfile, mirrorPrimaryAccount);
                    else if (!primaryTimer)
                    {
#if !AQ_ROUTING_TEST
                        if (timer)
                        {
                            mirrorRegistration.CaptureCombinedEntryBasis();
                            mirrorRegistration.CaptureNativePriceBasis();
                        }
#endif
                        mirrorRegistration.Pump();
                    }
                    mirrorCaptureReady = mirrorFault == null;
                }
            }
            catch (Exception ex) { CaptureFault(ex); }
            owner.ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(mirrorRegistration == null ? MirrorEngine.NormalPumpIntervalMs : mirrorRegistration.PumpIntervalMs));
            return timer && !primaryTimer;
        }

        private void UseNewCopyIdentity(string identity)
        {
            mirrorInstance = identity;
            mirrorRetainedChecked = false;
            mirrorFault = null;
            mirrorEpisode = 1;
            mirrorLastClosingBar = 0;
            previousFrame.Clear(); lastAuthored.Clear(); previousNative.Clear();
        }
    }

    internal sealed class MirrorHostRegistration : IDisposable
    {
        private static readonly object Gate = new object();
        private static readonly Dictionary<string, MirrorHostRegistration> Instances = new Dictionary<string, MirrorHostRegistration>();
        private static readonly ConcurrentDictionary<SignalObject, MirrorUiRequest> Requests =
            new ConcurrentDictionary<SignalObject, MirrorUiRequest>();
        private static MirrorEngine engine;
        private static readonly MirrorPumpElection pumpElection = new MirrorPumpElection();
        private static int activePumps;
        private static MirrorJournal journal;
#if AQ_ROUTING_TEST
        internal static string TestStateDirectory;
#endif
#if !AQ_ROUTING_TEST
        private static MirrorSourceIdentityRegistry sourceIdentities = new MirrorSourceIdentityRegistry();
        private sealed class SourceEntry
        {
            internal string Instance, Trade, PhysicalKey, Fingerprint;
            internal DateTime Generated;
        }
        // At most one entry per qualified activation in the bounded identity registry.
        // A full broker baseline rebuilds these proofs after a process restart.
        private static readonly Dictionary<string, SourceEntry> sourceEntries = new Dictionary<string, SourceEntry>();
        private static List<MirrorSdkOrder> retainedNativePending = new List<MirrorSdkOrder>();
        private static DateTime nextRetainedReview;
        private static readonly List<MirrorSdkOrder> followerPending = new List<MirrorSdkOrder>();
        private static readonly HashSet<string> ocoPausedRoutes = new HashSet<string>();
        private static readonly HashSet<MirrorHostRegistration> newSources = new HashSet<MirrorHostRegistration>();
        private static MirrorArchivedObservations archivedSources = new MirrorArchivedObservations(true);
        private static MirrorArchivedObservations archivedFollowers = new MirrorArchivedObservations(false);
        private static DateTime nextRetirement;
        private static long lastRetentionSequence = -1;
        private volatile MirrorCombinedEntryRequest pendingCombinedBasis;
        private DateTime nextCombinedBasisRead;
        private sealed class NativePriceBasis
        {
            internal MirrorNativeDirective Instruction;
            internal int Position;
            internal long AverageTicks;
        }
        // Only the two current price specials; no per-tick/history collection.
        private NativePriceBasis nativeStopBasis, nativeTargetBasis;
        private DateTime nextNativeBasisRead;
        private DateTime nextWithdrawalReview;
        private long lastWithdrawalReview = -1;
        private const string OcoWaitReason = "Awaiting a mapped follower OCO execution before accepting its reduced size";
        private sealed class AttributionOverflow : InvalidOperationException
        { public AttributionOverflow() : base("Follower attribution inbox reached capacity; a complete broker baseline is required.") { } }
#endif
        private readonly SignalObject owner;
        private readonly string instance;
        private readonly string pumpId = Guid.NewGuid().ToString("N");
        private readonly string sourceProfile, sourceAccount;
        private volatile bool sourceActive = true;
        private bool sourceCaptureFailed;
        public bool SourceActive { get { return sourceActive; } }
        internal bool HasActiveCapture { get { return sourceActive && !sourceCaptureFailed; } }
        private volatile bool pumpRegistered;
        private bool pumping;
        private volatile string pendingStatus = "Awaiting complete broker coverage";
        private readonly Dictionary<string, MirrorOrder> known = new Dictionary<string, MirrorOrder>();
        private DateTime lastPump, lastDiagnostics, lastLedgerVerification;
        public int PumpIntervalMs
        {
            get
            {
                // Standbys only need a bounded opportunity to take over after
                // retirement. Each chart still authors on its normal decisions.
                if (pumpRegistered && pumpElection.HasOtherOwner(pumpId))
                    return 2 * MirrorEngine.NormalPumpIntervalMs;
#if !AQ_ROUTING_TEST
                if (dispatcher != null) return dispatcher.NextIntervalMs;
#endif
                return MirrorEngine.NormalPumpIntervalMs;
            }
        }
        private static DateTime lastStatusRefresh;
        private string lastStatus, sdkScopeStatus, quoteStatus;
        public string Description { get { return pendingStatus; } }
#if !AQ_ROUTING_TEST
        private MirrorSdkFeed feed;
        private MirrorSdkSession sdkSession;
        private MirrorSdkBroker sdkBroker;
        private MirrorDispatcher dispatcher;
        private bool coverageEstablished;
        // Qualified transmitter; each strategy still requires its explicit opt-in.
        // Preview always takes precedence over that opt-in.
        private const bool TransmissionQualified = true;
        private bool TransmissionEnabled { get { return TransmissionQualified && AQMultiAccountRouting.TransmissionRequested(owner); } }
        private static bool CanTransmitRoute(MirrorRoute route)
        {
            lock (Gate)
            {
                MirrorHostRegistration source;
                return !route.Disabled && Instances.TryGetValue(route.Instance, out source) && source.HasActiveCapture &&
                    !newSources.Contains(source) && source.TransmissionEnabled;
            }
        }
        private static bool ArchiveReviewComplete(MirrorRoute route)
        {
            return !archivedFollowers.Waiting(route.Destination) &&
                (!archivedSources.Busy || route.SourceContext == null ||
                 !archivedSources.Waiting(route.SourceContext.Profile + "|" + route.SourceContext.Account));
        }

        private static void PauseArchivedSource(string account, string reason)
        {
            foreach (var route in engine.Routes)
                if (route.SourceContext != null && route.SourceContext.Profile + "|" + route.SourceContext.Account == account)
                    engine.Pause(route.Key, reason);
        }

        private static void RetireObservedTrades(DateTime now)
        {
            if (now < nextRetirement) return;
            nextRetirement = now.AddSeconds(1);
            long durable = journal.DurableThrough;
            if (durable != journal.EnqueuedThrough) return;
            if (!engine.RetirementPending && durable == lastRetentionSequence && !archivedSources.Busy && !archivedFollowers.Busy) return;
            lastRetentionSequence = archivedSources.Busy || archivedFollowers.Busy ? -1 : durable;
            MirrorRoute archived;
            if (engine.ArchiveSettled(journal.History, route => !route.Paused && !route.Disconnected && ArchiveReviewComplete(route), out archived) == 0) return;
            lastRetentionSequence = -1;
            MirrorHostRegistration registration;
            if (!Instances.TryGetValue(archived.Instance, out registration)) return;
            foreach (var ticket in archived.Tickets.Values)
                if (!engine.RoutesFor(archived.Instance).Any(route => route.Tickets.ContainsKey(ticket.Desired.Key)))
                    registration.known.Remove(MirrorWireIdentity.For(ticket.Desired));
        }
        private List<MirrorSdkOrder> sourcePending = new List<MirrorSdkOrder>();
        private DateTime lastBaselineAttempt;
        private readonly Dictionary<string, MirrorContractBinding> contractBindings = new Dictionary<string, MirrorContractBinding>();
        private readonly Dictionary<Tuple<string, string>, MirrorSdkQuoteSession> quoteSessions = new Dictionary<Tuple<string, string>, MirrorSdkQuoteSession>();
        private readonly Dictionary<Tuple<string, string>, DateTime> quoteRetryAt = new Dictionary<Tuple<string, string>, DateTime>();
#endif
        public string Contract { get; private set; }
        public double Tick { get; private set; }

        private MirrorHostRegistration(SignalObject owner, string instance, MirrorSourceContext context)
        {
            this.owner = owner; this.instance = instance; sourceActive = false;
            sourceProfile = context == null ? null : context.Profile;
            sourceAccount = context == null ? null : context.Account;
            Contract = context == null ? null : context.Contract.Key;
            Tick = context == null ? 0 : context.Contract.Tick;
        }

        private const string MonitorInstance = "monitor";
        public static MirrorHostRegistration ObserveCoordinator(SignalObject owner)
        {
            lock (Gate)
            {
                MirrorHostRegistration existing;
                if (Instances.TryGetValue(MonitorInstance, out existing))
                {
                    if (!ReferenceEquals(existing.owner, owner)) throw new InvalidOperationException("An order mirror monitor is already running in this process.");
                    return existing;
                }
                if (engine == null && !System.IO.File.Exists(System.IO.Path.Combine(StateDirectory, "orders.journal"))) return null;
                OpenState();
                var context = engine.Routes.Select(route => route.SourceContext).FirstOrDefault(value => value != null);
                var monitor = new MirrorHostRegistration(owner, MonitorInstance, context);
                Instances.Add(MonitorInstance, monitor);
                return monitor;
            }
        }

        internal static string SavedFollowers(string instance)
        {
#if AQ_ROUTING_TEST
            if (string.IsNullOrEmpty(TestStateDirectory)) return null;
#endif
            lock (Gate)
            {
                if (engine == null && !System.IO.File.Exists(System.IO.Path.Combine(StateDirectory, "orders.journal"))) return null;
                OpenState();
                var routes = engine.RoutesFor(instance).ToArray();
                if (routes.Length == 0) { CloseUnusedJournal(); return null; }
                string selected = string.Join(";", routes.Where(route => !route.Disabled).Select(route => route.Destination).OrderBy(value => value, StringComparer.Ordinal));
                CloseUnusedJournal();
                return selected;
            }
        }

        public static MirrorHostRegistration ObserveRetained(SignalObject owner, string instance, string stoppedSelection = null)
        {
            lock (Gate)
            {
                if (stoppedSelection != null && owner.Environment.IsAutoTradingMode)
                    throw new InvalidOperationException("Turn off Auto Trading to change followers.");
                MirrorHostRegistration existing;
                if (Instances.TryGetValue(instance, out existing))
                {
                    if (!ReferenceEquals(existing.owner, owner)) throw new InvalidOperationException("Duplicate strategy instance identity.");
                    if (stoppedSelection != null) existing.ConfigureStoppedFollowers(stoppedSelection);
                    return existing;
                }
                if (stoppedSelection == null && engine == null && !System.IO.File.Exists(System.IO.Path.Combine(StateDirectory, "orders.journal"))) return null;
                OpenState();
                if (stoppedSelection != null)
                    engine.ConfigureFollowers(instance, FollowerRoute.Parse(stoppedSelection, null).Select(route => route.Key), new CorrectionPolicy());
                var routes = engine.RoutesFor(instance).ToArray();
                if (routes.Length == 0) { CloseUnusedJournal(); return null; }
                if (Instances.Keys.Count(key => key != MonitorInstance) >= MirrorEngine.MaximumInstances) throw new InvalidOperationException("Mirror observer capacity reached.");
                var context = routes.Select(route => route.SourceContext).FirstOrDefault(value => value != null);
                var observer = new MirrorHostRegistration(owner, instance, context);
                Instances.Add(instance, observer);
                foreach (var route in routes.Where(value => !value.Paused)) engine.Pause(route.Key, "Source inactive; observing existing follower orders");
                return observer;
            }
        }

        private MirrorHostRegistration(SignalObject owner, string instance, MCSymbolInfo symbol, FollowerRoute[] followers,
            string profileName, string accountName)
        {
            this.owner = owner; this.instance = instance;
            sourceProfile = profileName; sourceAccount = accountName;
            Contract = owner.Bars.Info.DataFeed + "|" + owner.Bars.Info.Name;
            Tick = AQMultiAccountRouting.ChartTick(owner.Bars.Info.MinMove, owner.Bars.Info.PriceScale);
            if (Tick <= 0 || double.IsInfinity(Tick) || double.IsNaN(Tick)) throw new ArgumentException("Invalid tick size.");
#if !AQ_ROUTING_TEST
            Func<string, MTPA_MCSymbolInfo2[]> lookup = name => owner.SymbolStorage.GetSymbols(symbol.data_feed, name);
            var source = MirrorSdkContracts.Resolve(owner.TradeManager, sourceProfile, symbol, lookup);
            if (source.Identity.Tick != Tick)
                throw new InvalidOperationException("Chart and actual source-contract tick sizes differ; this mapping needs separate qualification.");
            Contract = source.Identity.Key;
            contractBindings.Add(sourceProfile, source);
            foreach (var profile in followers.Select(value => value.Profile).Distinct())
            {
                if (contractBindings.ContainsKey(profile)) continue;
                var follower = MirrorSdkContracts.Resolve(owner.TradeManager, profile, source.SubmissionSymbol, lookup);
                if (!source.Identity.SameContract(follower.Identity))
                    throw new InvalidOperationException("Follower mapping differs from the leader's actual dated contract.");
                contractBindings.Add(profile, follower);
            }
#endif
        }

        public static MirrorHostRegistration Register(SignalObject owner, string instance, MCSymbolInfo symbol, string destinations,
            string profileName = null, string accountName = null)
        {
            // PersistData can be discarded when the installed host reopens a
            // workspace. A transmitting production source needs its durable input.
            if (AQMultiAccountRouting.TransmissionRequested(owner))
            {
                var binding = owner.GetType().GetProperty("MultiAccountInstanceId");
                string pinned = binding == null ? null : (string)binding.GetValue(owner, null);
                Guid saved;
                if (string.IsNullOrWhiteSpace(pinned) || !Guid.TryParseExact(pinned.Trim(), "N", out saved) ||
                    saved == Guid.Empty || !string.Equals(saved.ToString("N"), instance, StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException("Save this strategy ID in MultiAccountInstanceId on the stopped chart before enabling order mirroring.");
            }
            if (owner.Environment.CalcReason != CalculationReason.Default)
                throw new InvalidOperationException("Capture a source registration on its ordinary calculation callback, not a Timer callback.");
            if (profileName == null && accountName == null) { profileName = owner.Profile; accountName = owner.Account; }
            if (string.IsNullOrWhiteSpace(profileName) || string.IsNullOrWhiteSpace(accountName))
                throw new InvalidOperationException("A source registration needs an identified primary account and profile.");
            var followers = FollowerRoute.Parse(destinations, accountName);
            if (followers.Length == 0) throw new InvalidOperationException("Choose at least one distinct follower account.");
            if (followers.Length > MirrorEngine.MaximumFollowersPerInstance)
                throw new InvalidOperationException("This mirroring build supports at most ten followers per strategy instance.");
            if (followers.Any(follower => follower.BrokerSymbol != null))
                throw new InvalidOperationException("Order mirroring requires qualified identical actual contracts. Remove legacy symbol overrides first.");
            // Mapping can call the native SDK; do it on this supported callback,
            // outside the global state lock and before publishing registration.
            var registration = new MirrorHostRegistration(owner, instance, symbol, followers, profileName, accountName);
            lock (Gate)
            {
                MirrorHostRegistration existing;
                if (Instances.TryGetValue(instance, out existing))
                {
                    if (ReferenceEquals(existing.owner, owner)) { existing.CheckPrimary(profileName, accountName); return existing; }
                    throw new InvalidOperationException("Duplicate strategy instance identity. Recreate the copied chart's mirror identity before trading.");
                }
                if (Instances.Keys.Count(key => key != MonitorInstance) >= MirrorEngine.MaximumInstances)
                    throw new InvalidOperationException("This mirroring build supports at most ten registered strategy instances.");
                OpenState();
#if !AQ_ROUTING_TEST
                engine.ValidateSource(instance, registration.sourceProfile, registration.sourceAccount,
                    registration.contractBindings[registration.sourceProfile].Identity);
#endif
                MirrorSourceContext sourceContext = null;
#if !AQ_ROUTING_TEST
                sourceContext = new MirrorSourceContext { Profile = registration.sourceProfile, Account = registration.sourceAccount,
                    Contract = registration.contractBindings[registration.sourceProfile].Identity };
#endif
                engine.ConfigureFollowers(instance, followers.Select(follower => follower.Key), new CorrectionPolicy(), sourceContext);
#if !AQ_ROUTING_TEST
                engine.BindSource(instance, registration.sourceProfile, registration.sourceAccount,
                    registration.contractBindings[registration.sourceProfile].Identity);
                newSources.Add(registration);
#endif
                Instances.Add(instance, registration);
                return registration;
            }
        }

        internal long ReversalEpisode(int position, string closingName, string openingName)
        {
            lock (Gate) return engine.ReversalEpisode(instance, position, closingName, openingName);
        }

        public long CurrentEpisode
        {
            get
            {
                lock (Gate)
                {
                    return engine.CurrentEpisode(instance);
                }
            }
        }

        public bool Commit(IEnumerable<MirrorOrder> orders, IEnumerable<MirrorNativeDirective> nativeInstructions)
        {
            lock (Gate)
            {
                var frame = orders as ICollection<MirrorOrder> ?? orders.ToArray();
                if (frame.Count == 0)
                {
                    var instructions = nativeInstructions as ICollection<MirrorNativeDirective>;
                    // Retained work, including a deselected route's native
                    // revisions, must still go through the complete frame.
                    if ((nativeInstructions == null || instructions != null && instructions.Count == 0) &&
                        !engine.RoutesFor(instance).Any(route => route.Tickets.Count != 0 || route.Trades.Count != 0 ||
                            route.NativeInstructions.Count != 0)) return false;
                    engine.CommitFrame(instance, frame, DateTime.UtcNow, nativeInstructions);
                    return true;
                }
                var pending = new Dictionary<string, MirrorOrder>(frame.Count, StringComparer.Ordinal);
                foreach (var order in frame)
                {
                    string wire = MirrorWireIdentity.For(order);
                    if (ShouldRemember(wire, order)) pending.Add(wire, order.Copy());
                }
                engine.CommitFrame(instance, frame, DateTime.UtcNow, nativeInstructions);
                foreach (var pair in pending) known[pair.Key] = pair.Value;
                return true;
            }
        }

        private bool ShouldRemember(string wire, MirrorOrder order)
        {
            MirrorOrder prior;
            if (!known.TryGetValue(wire, out prior)) return true;
            if (prior.Key != order.Key)
                throw new InvalidOperationException("Source wire-tag collision; source attribution requires operator reconciliation.");
            return order.Revision > prior.Revision || order.Revision == prior.Revision &&
                (prior.SourceTifPending || !order.SourceTifPending);
        }

        public MirrorOrder[] AuthoredOrders()
        {
            lock (Gate)
            {
                MirrorOrder[] orders = engine.RoutesFor(instance)
                    .SelectMany(route => route.Tickets.Values).Where(ticket => !ticket.Correction)
                    .Select(ticket => ticket.Desired).GroupBy(order => order.Key)
                    .Select(group => group.OrderByDescending(order => order.Revision).First().Copy())
                    .OrderBy(order => EpisodeNumber(order.Trade)).ThenBy(order => order.Generation).ToArray();
                foreach (MirrorOrder order in orders)
                {
                    string wire = MirrorWireIdentity.For(order);
                    if (ShouldRemember(wire, order)) known[wire] = order.Copy();
                }
                return orders;
            }
        }

        internal void RefreshNativeInstructions(Dictionary<MirrorNativeKind, MirrorNativeDirective> destination)
        {
            // Retained routes can have different revisions while a follower is inactive.
            // Restore the latest episode and then the latest revision of each native kind.
            lock (Gate)
            {
                destination.Clear();
                foreach (var route in engine.RoutesFor(instance))
                    foreach (var value in route.NativeInstructions.Values)
                    {
                        MirrorNativeDirective prior;
                        if (!destination.TryGetValue(value.Kind, out prior))
                        {
                            destination.Add(value.Kind, value.Copy());
                            continue;
                        }
                        int episodes = value.Trade == prior.Trade ? 0 : EpisodeNumber(value.Trade).CompareTo(EpisodeNumber(prior.Trade));
                        if (episodes > 0 || episodes == 0 && value.Revision > prior.Revision)
                            destination[value.Kind] = value.Copy();
                    }
            }
        }
        private static long EpisodeNumber(string value) { long result; return long.TryParse(value, out result) ? result : 0; }

        public void ApplySourceDefaults(string wire, MirrorOrder authored)
        {
            lock (Gate)
            {
                MirrorOrder prior;
                if (known.TryGetValue(wire, out prior) && !prior.SourceTifPending)
                {
                    authored.Tif = prior.Tif; authored.Expiry = prior.Expiry; authored.SourceTifPending = false;
                }
            }
        }

        public void CaptureFault(string reason, bool sourceDecisionFailed = false)
        {
            lock (Gate)
            {
                // A failed decision disables transmission until this study restarts.
                // Keep its registration so the observer can reconcile retained orders.
                if (sourceDecisionFailed) sourceCaptureFailed = true;
                foreach (MirrorRoute route in engine.RoutesFor(instance))
                {
                    try { engine.Pause(route.Key, reason); }
                    catch (System.IO.IOException) { /* The in-memory pause still prevents dispatch when the journal is unavailable. */ }
                }
            }
        }

        public void ConfigureStoppedFollowers(string destinations)
        {
            if (owner.Environment.IsAutoTradingMode) throw new InvalidOperationException("Turn off Auto Trading to change followers.");
            var followers = FollowerRoute.Parse(destinations, sourceAccount);
            if (followers.Any(follower => follower.BrokerSymbol != null))
                throw new InvalidOperationException("Order mirroring requires qualified identical actual contracts. Remove legacy symbol overrides first.");
            SuspendSource();
            lock (Gate)
                engine.ConfigureFollowers(instance, followers.Select(follower => follower.Key), new CorrectionPolicy());
        }

        public void SuspendSource()
        {
            if (!sourceActive) return;
            lock (Gate)
            {
                if (!sourceActive) return;
                sourceActive = false;
                foreach (var route in engine.Routes.Where(value => value.Instance == instance && !value.Paused))
                    engine.Pause(route.Key, "Source inactive; observing existing follower orders");
            }
        }

        public void SuspendPump()
        {
            MirrorPumpLease closingLease = null;
            try
            {
                lock (Gate)
                {
                    if (!pumpRegistered) return;
                    closingLease = pumpElection.Retire(pumpId, true);
                    pumpRegistered = false;
                    if (closingLease != null) { pumping = true; ++activePumps; }
                    foreach (var route in engine.Routes.Where(value => value.Instance == instance && !value.Paused))
                        engine.Pause(route.Key, "Source callback stopped; reconcile existing follower orders before resuming copying");
                    if (Instances.Values.All(value => !value.pumpRegistered))
                        foreach (var destination in engine.Routes.Select(value => value.Destination).Distinct().ToArray())
                            engine.Connection(destination, false);
                }
            }
            finally { if (closingLease != null) FinishPump(closingLease); }
        }

        internal void CheckPrimary(string profile, string account)
        {
            if (sourceActive && (profile != sourceProfile || account != sourceAccount))
                throw new InvalidOperationException("Primary account changed during a mirror registration; reconcile before changing its identity.");
        }

#if !AQ_ROUTING_TEST
        internal void CaptureCombinedEntryBasis()
        {
            var request = pendingCombinedBasis;
            if (request == null || !owner.Environment.IsRealTimeCalc) return;
            var now = DateTime.UtcNow;
            if (now > request.DeadlineUtc)
            {
                lock (Gate)
                    if (pendingCombinedBasis == request) pendingCombinedBasis = null;
                return;
            }
            if (now < nextCombinedBasisRead) return;
            nextCombinedBasisRead = now.AddMilliseconds(MirrorEngine.NormalPumpIntervalMs);
            double averageTicks;
            try
            {
                // These properties belong to the chart strategy. A chart
                // running multiple signals cannot prove a per-signal price.
                var strategy = owner.StrategyInfo;
                var signals = strategy == null ? null : strategy.Signals;
                if (signals == null || signals.Length != 1 ||
                    strategy.MarketPositionAtBrokerForTheStrategy != request.SignedPosition) return;
                averageTicks = strategy.AvgEntryPriceAtBrokerForTheStrategy / Tick;
                if (strategy.MarketPositionAtBrokerForTheStrategy != request.SignedPosition) return;
            }
            catch (InvalidOperationException)
            {
                // Trading context can be briefly unavailable during a reload.
                // The existing native attribution deadline still applies.
                return;
            }
            catch (System.Runtime.InteropServices.COMException) { return; }
            lock (Gate)
                if (sourceActive && !sourceCaptureFailed && pendingCombinedBasis == request &&
                    engine.ObserveCombinedEntryBasis(instance, request, request.SignedPosition, averageTicks, DateTime.UtcNow))
                    pendingCombinedBasis = null;
        }

        private static NativePriceBasis NativeBasis(MirrorNativeDirective instruction, int signals, int position, double averageTicks)
        {
            if (instruction == null || !instruction.Wanted || instruction.Kind == MirrorNativeKind.SessionExit || signals != 1 ||
                position == 0 || Math.Abs((long)position) > int.MaxValue || double.IsNaN(averageTicks) ||
                double.IsInfinity(averageTicks) || averageTicks <= 0 || averageTicks >= long.MaxValue ||
                Math.Abs(averageTicks - Math.Round(averageTicks)) > .000001) return null;
            instruction.Validate();
            return new NativePriceBasis { Instruction = instruction.Copy(), Position = position,
                AverageTicks = checked((long)Math.Round(averageTicks)) };
        }

        internal void CaptureNativePriceBasis(MirrorNativeDirective instruction)
        {
            if (!HasActiveCapture || instruction.Instance != instance || instruction.Kind == MirrorNativeKind.SessionExit) return;
            int signals, position;
            double average;
            if (!ReadNativeChartBasis(out signals, out position, out average) || position == 0) return;
            var basis = NativeBasis(instruction, signals, position, average);
            lock (Gate)
            {
                if (!HasActiveCapture) return;
                if (instruction.Kind == MirrorNativeKind.StopLoss) nativeStopBasis = basis;
                else nativeTargetBasis = basis;
            }
        }

        private bool ReadNativeChartBasis(out int signals, out int position, out double average)
        {
            signals = position = 0; average = 0;
            try
            {
                var strategy = owner.StrategyInfo;
                var members = strategy.Signals;
                signals = members == null ? 0 : members.Length;
                position = strategy.MarketPosition;
                average = strategy.AvgEntryPrice / Tick;
                return position == strategy.MarketPosition;
            }
            catch (InvalidOperationException) { return false; }
            catch (System.Runtime.InteropServices.COMException) { return false; }
        }

        internal void CaptureNativePriceBasis(bool decision = false)
        {
            var now = DateTime.UtcNow;
            if (!HasActiveCapture || !decision && now < nextNativeBasisRead) return;
            nextNativeBasisRead = now.AddMilliseconds(MirrorEngine.NormalPumpIntervalMs);
            MirrorNativeDirective[] rules;
            lock (Gate)
                rules = engine.RoutesFor(instance).Where(route => !route.Disabled)
                    .SelectMany(route => new[] { MirrorEngine.NativeInstruction(route, MirrorNativeKind.StopLoss),
                        MirrorEngine.NativeInstruction(route, MirrorNativeKind.ProfitTarget) })
                    .Where(rule => rule != null).GroupBy(rule => rule.Kind).Select(group => group.First().Copy()).ToArray();
            if (rules.Length == 0) return;
            int position, signals;
            double average;
            if (!ReadNativeChartBasis(out signals, out position, out average)) return;
            // Preserve the last authored price through its own late close
            // acknowledgements. A new trade/revision cannot reuse that proof.
            if (position == 0) return;
            lock (Gate)
            {
                if (!HasActiveCapture) return;
                foreach (var rule in rules)
                {
                    var current = engine.RoutesFor(instance).Where(route => !route.Disabled)
                        .Select(route => MirrorEngine.NativeInstruction(route, rule.Kind)).FirstOrDefault(value => value != null);
                    if (current == null || !current.SameTerms(rule) || current.Revision != rule.Revision) continue;
                    var basis = NativeBasis(rule, signals, position, average);
                    if (rule.Kind == MirrorNativeKind.StopLoss) nativeStopBasis = basis;
                    else nativeTargetBasis = basis;
                }
            }
        }
#endif

        public void Pump()
        {
            if (owner.Environment.CalcReason != CalculationReason.Timer)
            {
                if (sourceActive) CheckPrimary(owner.Profile, owner.Account);
                return;
            }
            // Keep primary decisions free of SDK event draining and any native
            // callbacks it may deliver while the decision is being evaluated.
            // Authored frames remain eligible before the first timer baseline;
            // connection/coverage checks still gate every follower command.
            PrintStatus();
            if (pumpRegistered && pumpElection.HasOtherOwner(pumpId)) return;
            if ((DateTime.UtcNow - lastPump).TotalMilliseconds < PumpIntervalMs) return;
            MirrorPumpLease lease;
            lock (Gate)
            {
                if (pumping) return;
                if (!pumpRegistered) { pumpElection.Register(pumpId); pumpRegistered = true; }
                if (!pumpElection.TryEnter(pumpId, out lease)) return;
                pumping = true; ++activePumps;
            }
            try
            {
                lastPump = DateTime.UtcNow;
#if !AQ_ROUTING_TEST
                if (sdkSession == null)
                {
                    sdkSession = new MirrorSdkSession(); feed = sdkSession.Feed;
                    sdkBroker = new MirrorSdkBroker(sdkSession.Manager,
                        (destination, order) => CommandBinding(destination, order).SubmissionSymbol,
                        (destination, order) => CommandBinding(destination, order).Identity.Tick);
                    dispatcher = new MirrorDispatcher(engine, sdkBroker, Gate, CanTransmitRoute, () => DateTime.UtcNow, ArchiveReviewComplete);
                    sdkScopeStatus = "Private mirror SDK context: " + sdkSession.ScopeDescription();
                }
                var orders = feed.Pump();
                if ((DateTime.UtcNow - lastDiagnostics).TotalSeconds >= 1)
                {
                    sdkScopeStatus = "Private mirror SDK context: " + sdkSession.ScopeDescription();
                    lastDiagnostics = DateTime.UtcNow;
                }
                // A null snapshot means the private filters did not cover positions.
                var positions = sdkSession.ReadPositionsIfComplete();
                bool completeScope = positions != null;
                if (!completeScope) feed.RequireSnapshot();
                var connectedProfiles = MirrorSdkProfileSnapshot.Capture(sdkSession.Manager.TradingProfiles);
                MirrorSdkOrder[] baseline = null;
                long baselineToken = 0;
                bool completeBaseline = false;
                if (completeScope && feed.NeedsSnapshot && (DateTime.UtcNow - lastBaselineAttempt).TotalSeconds >= 1)
                { lastBaselineAttempt = DateTime.UtcNow; completeBaseline = feed.TrySnapshot(out baseline, out baselineToken); }
                Dictionary<string, MirrorSdkOrder> baselineOrders = null;
                MirrorSdkOrder[] followerOrders = orders;
#else
                owner.TradeManager.ProcessEvents();
                var orders = owner.TradeManager.TradingData.Orders.Items;
#endif
                lock (Gate)
                {
#if !AQ_ROUTING_TEST
                    if (feed.NeedsSnapshot || !completeScope)
                        foreach (var destination in engine.Routes.Select(route => route.Destination).Distinct().ToArray())
                            engine.Connection(destination, false);
                    if (completeBaseline)
                    {
                        baselineOrders = IndexBaseline(baseline, out orders);
                        followerOrders = orders;
                    }
                    bool reconciled = true;
#endif
                    // One elected SDK consumer covers all registered sources.
                    // Other studies publish frames and print their own status
                    // on their own callbacks; their SDK contexts are not pumped.
#if !AQ_ROUTING_TEST
                    MirrorSdkOrder[] sourceOrders = orders;
                    if (archivedSources.Busy || archivedFollowers.Busy || orders.Length != 0 && !journal.History.NoPhysicalHistory)
                    {
                        var primaryAccounts = new HashSet<string>(engine.Routes.Where(route => route.SourceContext != null)
                            .Select(route => route.SourceContext.Profile + "|" + route.SourceContext.Account));
                        var destinations = new HashSet<string>(engine.Routes.Select(route => route.Destination));
                        try
                        {
                            sourceOrders = archivedSources.Review(engine, journal.History, orders, primaryAccounts, PauseArchivedSource, completeBaseline);
                            followerOrders = archivedFollowers.Review(engine, journal.History, orders, destinations, PauseDestination, completeBaseline);
                            if (archivedSources.NeedsSnapshot || archivedFollowers.NeedsSnapshot)
                            {
                                feed.RequireSnapshot(); reconciled = false;
                            }
                        }
                        catch
                        {
                            feed.RequireSnapshot();
                            foreach (var route in engine.Routes) engine.RouteConnection(route.Key, false);
                            throw;
                        }
                    }
                    var sourceBatches = sourceOrders.Length == 0 ? null : GroupSourceUpdates(sourceOrders);
#endif
                    foreach (var registration in Instances.Values.Where(value => value.sourceActive))
                    {
                        try {
#if !AQ_ROUTING_TEST
                            List<MirrorSdkOrder> batch;
                            registration.ObserveBatch(sourceBatches != null && sourceBatches.TryGetValue(registration, out batch) ? batch.ToArray() : NoSourceUpdates);
#else
                            registration.ObserveBatch(orders);
#endif
                        }
                        catch (Exception ex)
                        {
#if !AQ_ROUTING_TEST
                            reconciled = false;
#endif
                            registration.CaptureFault(ex.Message);
                            registration.pendingStatus = "Mirror observation paused. " + ex.Message;
                        }
                    }
#if !AQ_ROUTING_TEST
                    try { ObserveRetainedSourceBatch(sourceOrders); ObserveFollowerBatch(followerOrders); }
                    catch
                    {
                        feed.RequireSnapshot();
                        foreach (var destination in engine.Routes.Select(route => route.Destination).Distinct().ToArray()) engine.Connection(destination, false);
                        throw;
                    }
                    if (completeBaseline && reconciled && completeScope)
                    {
                        ReconcileBaseline(baselineOrders);
                        if (!feed.AcknowledgeSnapshot(baselineToken))
                            throw new InvalidOperationException("Order baseline changed during reconciliation; copying remains disconnected.");
                    }
                    if (!feed.NeedsSnapshot && completeScope)
                    {
                        var now = DateTime.UtcNow;
                        bool baselineCheck = completeBaseline || !coverageEstablished;
                        bool verifyLedgers = baselineCheck || (now - lastLedgerVerification).TotalMinutes >= 1;
                        ReconcilePositions(positions, baselineCheck, verifyLedgers, now);
                        if (verifyLedgers) lastLedgerVerification = now;
                        foreach (var route in engine.Routes)
                        {
                            string[] parts = route.Destination.Split('|');
                            bool available = connectedProfiles.FollowerAvailable(parts[0], parts[1]);
                            MirrorHostRegistration source;
                            if (Instances.TryGetValue(route.Instance, out source) && source.sourceActive)
                                available &= connectedProfiles.SourceConnected(source.sourceProfile);
                            engine.RouteConnection(route.Key, available);
                            if (available && baselineOrders != null && ArchiveReviewComplete(route))
                                engine.ConfirmRecoveredParticipation(route, (key, fingerprint, state, fill) => {
                                    MirrorSdkOrder actual;
                                    return baselineOrders.TryGetValue(key, out actual) && actual != null &&
                                        actual.PhysicalFingerprint == fingerprint && actual.FilledContracts == fill &&
                                        MirrorSdkStates.Convert(actual.State) == state;
                                });
                        }
                        coverageEstablished = true;
                    }
#endif
                }
#if !AQ_ROUTING_TEST
                RestoreSdkBindings(followerOrders);
                // Primary decision callbacks publish only. SDK transmission is
                // confined to the elected host-supported timer callback.
                if (owner.Environment.CalcReason == CalculationReason.Timer)
                {
                    ReviewNewSources(completeBaseline ? baseline : null);
                    RefreshQuotes();
                    dispatcher.Pump(DateTime.UtcNow, 128);
                    ProcessCloseLookup();
                    ProcessResumeLookup();
                    ReviewWithdrawnSourceEpisodes(connectedProfiles);
                    if (completeScope && !feed.NeedsSnapshot) lock (Gate) RetireObservedTrades(DateTime.UtcNow);
                }
#endif
            }
            finally { FinishPump(lease); }
            lock (Gate)
            {
                if ((DateTime.UtcNow - lastStatusRefresh).TotalSeconds >= 1)
                {
                    lastStatusRefresh = DateTime.UtcNow;
                    // The elected observer owns both SDK and quote sessions.
                    // Publish its diagnostics once for all strategy callbacks.
                    string diagnostics = (sdkScopeStatus == null ? "" : " | " + sdkScopeStatus) +
                        (quoteStatus == null ? "" : " | " + quoteStatus);
                    foreach (var registration in Instances.Values)
                        registration.pendingStatus = (registration.sourceActive ? "" : "Source inactive. ") +
                            string.Join("; ", engine.RoutesFor(registration.instance).Where(route => !route.Disabled)
                                .Select(route => route.Destination + " " + route.Status)) + diagnostics;
                }
            }
            PrintStatus();
        }

        private void FinishPump(MirrorPumpLease lease)
        {
#if !AQ_ROUTING_TEST
            MirrorSdkSession retired;
            lock (Gate)
            {
                // Decide whether to release or close while holding the same
                // guard used by SuspendPump. A later stop acquires its own
                // cleanup lease if this callback has already released ours.
                if (pumpRegistered) { ReleasePumpLease(lease); return; }
                retired = sdkSession;
                sdkSession = null; feed = null; sdkBroker = null; dispatcher = null; coverageEstablished = false;
            }
            try
            {
                try { if (retired != null) retired.Dispose(); }
                finally { CloseQuoteSessions(); }
            }
            finally { lock (Gate) ReleasePumpLease(lease); }
#else
            lock (Gate) ReleasePumpLease(lease);
#endif
        }

        // Caller holds Gate.
        private void ReleasePumpLease(MirrorPumpLease lease)
        {
            pumping = false; --activePumps; lease.Dispose();
            CloseUnusedJournal();
        }

        private void PrintStatus()
        {
            string status = Description;
            if (status != lastStatus) { owner.Output.WriteLine("{0}", status); lastStatus = status; }
        }

#if !AQ_ROUTING_TEST
        private void CloseQuoteSessions()
        {
            var retired = quoteSessions.ToArray(); quoteSessions.Clear(); quoteRetryAt.Clear(); quoteStatus = null;
            lock (Gate) if (engine != null) foreach (var item in retired) engine.Quote(item.Key.Item1, item.Key.Item2, null);
            foreach (var item in retired) item.Value.Dispose();
        }

        private void RefreshQuotes()
        {
            // A follower correction must use a quote from its own profile for
            // the resolved dated contract. Accounts on that profile can share it.
            var needed = new Dictionary<Tuple<string, string>, MirrorContractBinding>();
            var mismatched = new HashSet<Tuple<string, string>>();
            var errors = new List<string>();
            lock (Gate)
            {
                foreach (var source in Instances.Values)
                {
                    if (!source.sourceActive) continue;
                    foreach (var route in engine.RoutesFor(source.instance))
                    {
                        if (route.Disabled || route.Paused || route.Disconnected) continue;
                        bool subscribe = false, needsCorrection = false;
                        foreach (var trade in route.Trades.Values)
                        {
                            if (trade.Detached || trade.External || trade.Skipped ||
                                trade.Terminal && trade.ExpectedFollowerNet == trade.FollowerNet ||
                                !trade.Policy.Entries && !trade.Policy.Exits && !trade.JoinApproved &&
                                !(trade.AwaitingJoin && !trade.Terminal && trade.ExpectedFollowerNet != trade.FollowerNet)) continue;
                            subscribe = true;
                            if (trade.ExpectedFollowerNet != trade.FollowerNet) { needsCorrection = true; break; }
                        }
                        if (!subscribe) continue;
                        MirrorContractBinding binding;
                        if (route.FollowerProfile == null || !source.contractBindings.TryGetValue(route.FollowerProfile, out binding))
                        { errors.Add("Missing follower contract binding for " + route.Destination); continue; }
                        var scope = Tuple.Create(route.FollowerProfile, source.Contract);
                        needed[scope] = binding;
                        if (needsCorrection) mismatched.Add(scope);
                    }
                }
            }
            // Keep the original ten-session resource bound even across brokers.
            // Prefer an actual exposure difference to a prewarmed subscription.
            const int maximum = 10;
            int waiting = Math.Max(0, needed.Count - maximum);
            if (waiting != 0)
            {
                var deferred = needed.Keys.OrderByDescending(mismatched.Contains).ThenByDescending(quoteSessions.ContainsKey)
                    .ThenBy(key => key.Item1, StringComparer.Ordinal).ThenBy(key => key.Item2, StringComparer.Ordinal)
                    .Skip(maximum).ToArray();
                foreach (var key in deferred) needed.Remove(key);
            }
            foreach (var key in quoteSessions.Keys.Where(key => !needed.ContainsKey(key)).ToArray())
            {
                var retired = quoteSessions[key]; quoteSessions.Remove(key);
                lock (Gate) engine.Quote(key.Item1, key.Item2, null);
                retired.Dispose();
            }
            foreach (var key in quoteRetryAt.Keys.Where(key => !needed.ContainsKey(key)).ToArray()) quoteRetryAt.Remove(key);
            foreach (var pair in needed)
            {
                var key = pair.Key;
                MirrorSdkQuoteSession quotes;
                try
                {
                    if (!quoteSessions.TryGetValue(key, out quotes))
                    {
                        DateTime retry;
                        if (quoteRetryAt.TryGetValue(key, out retry) && DateTime.UtcNow < retry) continue;
                        var binding = pair.Value;
                        quotes = MirrorSdkQuoteSession.Open(key.Item1, binding.SubmissionSymbol, binding.Identity.Tick);
                        quoteSessions.Add(key, quotes);
                    }
                    quotes.Pump(mismatched.Contains(key));
                    lock (Gate) engine.Quote(key.Item1, key.Item2, quotes.Latest);
                }
                catch (Exception error)
                {
                    lock (Gate) engine.Quote(key.Item1, key.Item2, null);
                    if (quoteSessions.TryGetValue(key, out quotes)) { quoteSessions.Remove(key); quotes.Dispose(); }
                    quoteRetryAt[key] = DateTime.UtcNow.AddSeconds(1);
                    errors.Add(key.Item1 + " " + key.Item2 + ": " + error.Message);
                }
            }
            if (waiting != 0) errors.Add(waiting + " follower profile/contract quote subscriptions awaiting capacity");
            quoteStatus = errors.Count == 0 ? (needed.Count == 0 ? null : "Follower correction quote contexts=" + quoteSessions.Count)
                : "Corrections awaiting quotes: " + string.Join("; ", errors);
        }

        private static readonly MirrorSdkOrder[] NoSourceUpdates = new MirrorSdkOrder[0];
        private string wirePrefix;

        private static Dictionary<MirrorHostRegistration, List<MirrorSdkOrder>> GroupSourceUpdates(MirrorSdkOrder[] orders)
        {
            var result = new Dictionary<MirrorHostRegistration, List<MirrorSdkOrder>>();
            if (orders.Length == 0) return result;
            var byAccount = Instances.Values.Where(source => source.sourceActive)
                .ToLookup(source => Tuple.Create(source.sourceProfile, source.sourceAccount));
            var seen = new HashSet<string>(StringComparer.Ordinal);
            foreach (var order in orders)
            {
                var subscribers = byAccount[Tuple.Create(order.Profile, order.Account)];
                if (!subscribers.Any()) continue;
                string physical = PhysicalKey(order);
                var owners = engine.SourceOwners(physical);
                // Unmapped or native orders may acquire their ownership earlier in
                // this same batch. Deliver them in original order to that primary's
                // subscribers. A known physical order also reaches its owner when a
                // manual intervention changes or removes its emitted name.
                bool scoped = seen.Add(physical) && !NativeName(order.Name) && owners.Any();
                foreach (var source in subscribers)
                {
                    if (scoped && !owners.Contains(source.instance))
                    {
                        if (source.wirePrefix == null) source.wirePrefix = MirrorWireIdentity.Prefix(source.instance);
                        if (order.Name == null || !order.Name.StartsWith(source.wirePrefix, StringComparison.Ordinal)) continue;
                    }
                    List<MirrorSdkOrder> batch;
                    if (!result.TryGetValue(source, out batch)) result.Add(source, batch = new List<MirrorSdkOrder>());
                    batch.Add(order);
                }
            }
            return result;
        }

        private void ObserveBatch(MirrorSdkOrder[] orders)
#else
        private void ObserveBatch(Order[] orders)
#endif
        {
#if !AQ_ROUTING_TEST
            if (sourcePending == null) sourcePending = new List<MirrorSdkOrder>();
            if (orders.Length == 0 && sourcePending.Count == 0) return;
            if (sourcePending.Count != 0)
            { orders = sourcePending.Concat(orders).ToArray(); sourcePending.Clear(); }
            var nativeOrders = new List<MirrorSdkOrder>();
#endif
            foreach (var snapshot in orders)
            {
                if (snapshot.Profile != sourceProfile || snapshot.Account != sourceAccount) continue;
#if !AQ_ROUTING_TEST
                string name = snapshot.Name;
                bool manual = snapshot.IsManual;
#else
                string name = Read(snapshot, "Name") as string;
                bool manual = Convert.ToBoolean(Read(snapshot, "IsManual") ?? false);
#endif
                // Unrelated manual orders, including account-level Close
                // Position, do not change a selected strategy's fill ledger.
                // A change to a mapped strategy order is evaluated below
                // against its authored terms (IsManual remains false).
#if !AQ_ROUTING_TEST
                // Test physical ownership before creation provenance/name. A
                // manual cancellation cascade can relabel a formerly managed
                // order. Ignoring it would allow a later empty strategy frame
                // to cancel followers indirectly on the manual close's behalf.
                MirrorOrder physical = MappedSourceOrder(snapshot);
                if (MirrorSdkStates.Convert(snapshot.State) != MirrorState.Pending)
                {
                    var combined = physical ?? engine.KnownCombinedSource(instance, PhysicalKey(snapshot));
                    if (combined != null && combined.CombinedReversalQuantity != 0 &&
                        (physical == null || manual || name != ExpectedSourceName(combined)))
                    {
                        engine.ExternalCombinedSource(combined, "Combined reversal identity or manual leader intervention requires reconciliation");
                        continue;
                    }
                }
                if (physical == null && ReviewSourceCancellationAlias(instance, snapshot)) continue;
                if (manual)
                {
                    if (physical != null && MirrorSdkStates.Convert(snapshot.State) != MirrorState.Pending)
                        foreach (var route in engine.RoutesFor(instance))
                            engine.External(route, physical.TradeKey,
                                "Manual leader intervention; retain existing follower intent until explicit reconciliation");
                    else if (name != null && known.ContainsKey(name) && MirrorSdkStates.Convert(snapshot.State) != MirrorState.Pending)
                        foreach (var route in engine.RoutesFor(instance))
                            engine.External(route, known[name].Instance + "/" + known[name].Trade,
                                "Selected source order was manually changed before physical acceptance; explicit reconciliation required");
                    else if (MirrorWireIdentity.BelongsTo(name, instance))
                        DeferSource(snapshot, true);
                    continue;
                }
                if (NativeName(name) || physical != null && physical.NativeKind.HasValue)
                { nativeOrders.Add(snapshot); continue; }
#else
                if (manual) continue;
#endif
                MirrorOrder intent = null;
                if (name != null) known.TryGetValue(name, out intent);
#if !AQ_ROUTING_TEST
                if (intent == null && physical != null && !physical.NativeKind.HasValue && name == MirrorWireIdentity.For(physical))
                    intent = physical;
#endif
                if (intent == null)
                {
#if !AQ_ROUTING_TEST
                    if (physical != null && !physical.NativeKind.HasValue)
                        foreach (var route in engine.RoutesFor(instance))
                            engine.External(route, physical.TradeKey,
                                "Mapped leader order name changed outside its authored identity");
                    if (MirrorWireIdentity.BelongsTo(name, instance))
                        DeferSource(snapshot, true);
#endif
                    continue;
                }
#if !AQ_ROUTING_TEST
                object sourceContract = snapshot.BrokerSymbol;
#else
                object sourceContract = Read(snapshot, "BrokerSymbol");
#endif
                if (sourceContract == null) continue;
                MirrorOrder observed;
#if !AQ_ROUTING_TEST
                MirrorState state = MirrorSdkStates.Convert(snapshot.State);
                if (state == MirrorState.Pending) continue;
                RequireContract(snapshot, sourceProfile);
                observed = MirrorSdkTerms.Read(snapshot, intent, Tick);
                if (engine.AwaitingLeaderReduction(new MirrorObservation {
                    BrokerKey = PhysicalKey(snapshot), PhysicalFingerprint = snapshot.PhysicalFingerprint,
                    GroupKey = snapshot.OCOGroupID ?? string.Empty, Terms = observed, State = state,
                    Filled = snapshot.FilledContracts, AtUtc = snapshot.ObservedUtc }))
                { DeferSource(snapshot, true); continue; }
                if (ObserveCombinedReversal(snapshot, intent, observed, state, Tick)) continue;
                if (intent.SourceTifPending && (state == MirrorState.Working || state == MirrorState.Filled))
                {
                    MirrorOrder managed = observed.Copy(); managed.Tif = intent.Tif; managed.Expiry = intent.Expiry;
                    if (managed.SameTerms(intent))
                    {
                        engine.ResolveSourceTif(intent.Key, observed.Tif, observed.Expiry);
                        intent = intent.Copy(); intent.Tif = observed.Tif; intent.Expiry = observed.Expiry; intent.SourceTifPending = false;
                        known[name] = intent;
                    }
                }
#else
                observed = intent.Copy();
                observed.Quantity = Convert.ToInt32(Read(snapshot, "Contracts") ?? intent.Quantity);
                object stop = Read(snapshot, "StopPrice"), limit = Read(snapshot, "LimitPrice");
                if (stop != null) observed.StopTicks = (long)Math.Round(Convert.ToDouble(stop) / Tick);
                if (limit != null) observed.LimitTicks = (long)Math.Round(Convert.ToDouble(limit) / Tick);
                MirrorState state = snapshot.State == ETM_OrderState.eTM_OS_Submitted ? MirrorState.Working :
                    snapshot.State == ETM_OrderState.eTM_OS_Filled ? MirrorState.Filled :
                    snapshot.State == ETM_OrderState.eTM_OS_Cancelled ? MirrorState.Cancelled : MirrorState.Rejected;
#endif
                engine.ObserveLeader(new MirrorObservation { BrokerKey = sourceProfile + "|" + sourceAccount + "|" + snapshot.OrderID,
#if !AQ_ROUTING_TEST
                    PhysicalFingerprint = snapshot.PhysicalFingerprint,
                    GroupKey = snapshot.OCOGroupID ?? string.Empty,
#endif
                    Terms = observed, Filled = snapshot.FilledContracts, AverageTicks = snapshot.ExecPrice / Tick,
                    State = state,
                    Sequence = engine.NextObservationSequence(), AtUtc = DateTime.UtcNow });
#if !AQ_ROUTING_TEST
                BindObservedSource(snapshot, intent, observed, state);
#endif
            }

#if !AQ_ROUTING_TEST
            // Native children can precede their parent's fill in one delivered
            // batch. Resolve all authored parents before considering children.
            // A sibling fill in this batch can explain an earlier size reduction,
            // even on the first callback after the acknowledgement deadline.
            // Preserve each physical order's own update sequence across the retry.
            List<MirrorSdkOrder> retry = null;
            HashSet<string> pendingKeys = null;
            foreach (var snapshot in RetireUnfilledNativeSnapshots(nativeOrders))
            {
                string key = pendingKeys == null ? null : PhysicalKey(snapshot) + "|" + snapshot.PhysicalFingerprint;
                if (key == null || !pendingKeys.Contains(key))
                {
                    if (ObserveNative(snapshot)) continue;
                    if (nativeOrders.Count == 1 || MappedSourceOrder(snapshot) == null)
                    { DeferSource(snapshot, false); continue; }
                }
                if (retry == null) { retry = new List<MirrorSdkOrder>(); pendingKeys = new HashSet<string>(); }
                if (retry.Count >= 256) throw new InvalidOperationException("Native attribution inbox reached capacity; reconcile a complete baseline before copying.");
                retry.Add(snapshot);
                pendingKeys.Add(key ?? PhysicalKey(snapshot) + "|" + snapshot.PhysicalFingerprint);
            }
            if (retry != null)
            {
                pendingKeys.Clear();
                foreach (var snapshot in retry)
                {
                    string key = PhysicalKey(snapshot) + "|" + snapshot.PhysicalFingerprint;
                    if (!pendingKeys.Contains(key) && ObserveNative(snapshot)) continue;
                    if (DeferSource(snapshot, false)) pendingKeys.Add(key);
                }
            }
#endif

        }

#if !AQ_ROUTING_TEST
        private static bool NativeName(string name)
        { return name == "Stop Loss" || name == "Profit Target" || name == "End of Day Exit"; }

        internal static MirrorSourceIdentity SourceIdentity(MirrorSdkOrder order)
        {
            return order.NativeChartId.GetValueOrDefault() > 0 && !string.IsNullOrWhiteSpace(order.NativeStrategyId) &&
                !string.IsNullOrWhiteSpace(order.Workspace) && !string.IsNullOrWhiteSpace(order.Profile) && !string.IsNullOrWhiteSpace(order.Account) ?
                new MirrorSourceIdentity { Profile = order.Profile, Account = order.Account, Workspace = order.Workspace,
                    ChartId = order.NativeChartId.Value, StrategyId = order.NativeStrategyId } : null;
        }

        private static void BindObservedSource(MirrorSdkOrder row, MirrorOrder intent, MirrorOrder actual, MirrorState state)
        {
            if (intent.NativeKind.HasValue || row.IsManual || state != MirrorState.Filled && state != MirrorState.Working) return;
            var identity = SourceIdentity(row);
            if (identity == null) return;
            string key = PhysicalKey(row);
            var accepted = engine.MappedSource(intent.Instance, key, row.PhysicalFingerprint);
            if (accepted == null || !accepted.SameTerms(actual) ||
                !sourceIdentities.BindAuthored(identity, row.Name, row.IsManual, state, intent, actual) ||
                intent.Exit) return;
            string activation = identity.Key;
            SourceEntry last;
            if (sourceEntries.TryGetValue(activation, out last))
            {
                if (row.GeneratedDT < last.Generated) return;
                if (row.GeneratedDT == last.Generated)
                {
                    if (last.Trade != intent.TradeKey) last.Trade = null;
                    return;
                }
            }
            sourceEntries[activation] = new SourceEntry { Instance = intent.Instance, Trade = intent.TradeKey, PhysicalKey = key,
                Fingerprint = row.PhysicalFingerprint, Generated = row.GeneratedDT };
        }

        private static bool ObserveCombinedReversal(MirrorSdkOrder row, MirrorOrder intent, MirrorOrder actual, MirrorState state, double tick)
        {
            if (row.IsManual || intent.Exit || intent.ReversalPeer == null || row.Name != MirrorWireIdentity.For(intent)) return false;
            actual.Withdrawn = false;
            MirrorOrder opening;
            var observation = new MirrorObservation { BrokerKey = PhysicalKey(row), PhysicalFingerprint = row.PhysicalFingerprint,
                GroupKey = row.OCOGroupID ?? string.Empty, Terms = actual, State = state, Filled = row.FilledContracts,
                AverageTicks = row.ExecPrice / tick, AtUtc = row.ObservedUtc };
            if (!engine.ObserveCombinedReversal(observation, out opening)) return false;
            if (opening != null)
            {
                BindObservedSource(row, opening, opening, state);
                MirrorHostRegistration registration;
                if ((row.Event == "added" || row.Event == "changed") &&
                    sourceIdentities.Owner(SourceIdentity(row), false) == opening.Instance &&
                    Instances.TryGetValue(opening.Instance, out registration) && registration.HasActiveCapture)
                {
                    var request = engine.CombinedEntryRequest(opening.Instance, opening.Key, DateTime.UtcNow);
                    if (request != null && (registration.pendingCombinedBasis == null ||
                        registration.pendingCombinedBasis.FilledUtc < request.FilledUtc))
                        registration.pendingCombinedBasis = request;
                }
            }
            return true;
        }

        private IEnumerable<MirrorSdkOrder> RetireUnfilledNativeSnapshots(List<MirrorSdkOrder> snapshots)
        {
            // A fast sibling execution can flatten the source before the
            // other child's first acknowledgement. Its later zero-fill final
            // state must retire the earlier deferred working view, rather than
            // leaving an impossible-to-attribute view to expire. Preserve every
            // execution and every already mapped physical lifecycle.
            var final = new Dictionary<string, MirrorSdkOrder>(StringComparer.Ordinal);
            foreach (var snapshot in snapshots)
            {
                var state = MirrorSdkStates.Convert(snapshot.State);
                if (snapshot.IsManual || snapshot.FilledContracts != 0 ||
                    state != MirrorState.Cancelled && state != MirrorState.Rejected || MappedSourceOrder(snapshot) != null) continue;
                var identity = SourceIdentity(snapshot);
                if (identity == null || sourceIdentities.Owner(identity, false) != instance) continue;
                RequireContract(snapshot, sourceProfile);
                final[PhysicalKey(snapshot)] = snapshot;
            }
            foreach (var snapshot in snapshots)
            {
                MirrorSdkOrder settled;
                var identity = SourceIdentity(snapshot);
                var state = MirrorSdkStates.Convert(snapshot.State);
                if (!snapshot.IsManual && snapshot.FilledContracts == 0 && state == MirrorState.Working &&
                    final.TryGetValue(PhysicalKey(snapshot), out settled) &&
                    snapshot.Name == settled.Name && snapshot.PhysicalFingerprint == settled.PhysicalFingerprint &&
                    identity != null && identity.Key == SourceIdentity(settled).Key &&
                    snapshot.ObservedUtc <= settled.ObservedUtc) continue;
                yield return snapshot;
            }
        }

        private bool DeferSource(MirrorSdkOrder snapshot, bool authored)
        {
            int deadline = engine.RoutesFor(instance).Select(route => route.Policy.CommandTimeoutMs).DefaultIfEmpty(10000).Max();
            if ((DateTime.UtcNow - snapshot.ObservedUtc).TotalMilliseconds > deadline)
            {
                bool owned = sourceIdentities.Owner(SourceIdentity(snapshot), false) == instance;
                MirrorOrder mapped = !authored && owned ? MappedSourceOrder(snapshot) : null;
                if (mapped != null && mapped.NativeKind.HasValue)
                {
                    RequireContract(snapshot, sourceProfile);
                    MarkNativeIntervention(mapped, "Unconfirmed native terms on " + PhysicalKey(snapshot) +
                        ", quantity " + snapshot.Contracts + ". The acknowledgement deadline expired without matching strategy exposure.");
                    return false;
                }
                if (authored || owned)
                    throw new InvalidOperationException("Source attribution did not complete before its acknowledgement deadline; reconcile the retained trade before copying.");
                return false; // No selected owner was ever established for this native record.
            }
            if (sourcePending.Count >= 256)
                throw new InvalidOperationException("Source attribution inbox reached its bounded capacity; reconcile a complete baseline before copying.");
            sourcePending.Add(snapshot);
            return true;
        }

        private void MarkNativeIntervention(MirrorOrder mapped, string reason)
        {
            foreach (var route in engine.RoutesFor(instance))
                if (route.Trades.ContainsKey(mapped.TradeKey)) engine.External(route, mapped.TradeKey, reason);
        }

        private bool ObserveNative(MirrorSdkOrder snapshot)
        {
            MirrorState state = MirrorSdkStates.Convert(snapshot.State);
            if (state == MirrorState.Pending) return true;
            MirrorOrder previous = MappedSourceOrder(snapshot);
            if (previous != null && state == MirrorState.Working && engine.SettledSourceSnapshot(instance, PhysicalKey(snapshot), snapshot.FilledContracts)) return true;
            if (!NativeName(snapshot.Name))
                throw new InvalidOperationException("Mapped native source order was renamed outside its authored identity.");
            MirrorSourceIdentity source = SourceIdentity(snapshot);
            if (source == null)
                throw new InvalidOperationException("Native exit lacks installed-host strategy identity; its ownership cannot be inferred from its label.");
            string attributed = sourceIdentities.Owner(source, snapshot.IsManual);
            if (attributed == null) return false;
            if (attributed != instance) return true;
            RequireContract(snapshot, sourceProfile);
            MirrorOrder matched;
            if (previous != null)
            {
                var actual = MirrorSdkTerms.Read(snapshot, previous, Tick);
                string group = string.IsNullOrEmpty(snapshot.OCOGroupID) ? null : "native-oco:" + snapshot.OCOGroupID;
                actual.Group = state == MirrorState.Cancelled || state == MirrorState.Rejected ? previous.Group : group;
                var priorQuantity = actual.Copy(); priorQuantity.Quantity = previous.Quantity;
                if (state == MirrorState.Cancelled || state == MirrorState.Rejected)
                {
                    // A sibling can execute before this already mapped native
                    // child's authored amendment reaches the SDK. Validate the
                    // final metadata against that instruction and owned close;
                    // do not infer intent from an arbitrary changed cancellation.
                    if (state == MirrorState.Cancelled && !priorQuantity.SameTerms(previous) &&
                        engine.RoutesFor(instance).Any(route => route.Trades.ContainsKey(previous.TradeKey) &&
                            ClosedNativeBasis(route, snapshot, previous, route.Trades[previous.TradeKey]) != null))
                    {
                        try
                        {
                            var finalMatch = MatchNative(snapshot, actual, previous, attributed);
                            if (finalMatch != null && finalMatch.Revision > previous.Revision)
                                engine.CommitNativeAcceptance(finalMatch, snapshot.ObservedUtc);
                        }
                        catch (InvalidOperationException error)
                        {
                            MarkNativeIntervention(previous, "Unmatched final native terms on " + PhysicalKey(snapshot) + ". " + error.Message);
                            return true;
                        }
                    }
                    engine.ObserveLeader(new MirrorObservation { BrokerKey = PhysicalKey(snapshot), PhysicalFingerprint = snapshot.PhysicalFingerprint,
                        GroupKey = snapshot.OCOGroupID ?? string.Empty, Terms = actual, State = state, Filled = snapshot.FilledContracts,
                        AverageTicks = snapshot.ExecPrice / Tick, Sequence = engine.NextObservationSequence(), AtUtc = snapshot.ObservedUtc });
                    return true;
                }
                if (actual.SameTerms(previous) || actual.Quantity < previous.Quantity && priorQuantity.SameTerms(previous) &&
                    engine.RoutesFor(instance).Any(route => route.Trades.ContainsKey(previous.TradeKey) &&
                        ClosedNativeBasis(route, snapshot, previous, route.Trades[previous.TradeKey]) != null)) matched = previous;
                else
                {
                    try { matched = MatchNative(snapshot, actual, previous, attributed); }
                    catch (InvalidOperationException error)
                    {
                        // The physical ID, fingerprint, source activation and
                        // contract already identify this trade. Preserve its
                        // last accepted terms and keep processing its peers.
                        string reason = "Unmatched native change on " + PhysicalKey(snapshot) +
                            ", stop " + actual.StopTicks + ", limit " + actual.LimitTicks + ", TIF " + actual.Tif + ". " + error.Message;
                        MarkNativeIntervention(previous, reason);
                        return true;
                    }
                }
            }
            else
            {
                // An unseen canceled order cannot authorize a follower order.
                // Its sibling's proven execution still reconciles normally.
                if (state == MirrorState.Cancelled || state == MirrorState.Rejected) return true;
                matched = MatchNative(snapshot, null, null, attributed);
                if (matched == null) return false;
            }
            if (matched == null) return false;
            if (previous == null || matched.Revision > previous.Revision)
                engine.CommitNativeAcceptance(matched, snapshot.ObservedUtc);
            engine.ObserveLeader(new MirrorObservation { BrokerKey = PhysicalKey(snapshot), PhysicalFingerprint = snapshot.PhysicalFingerprint,
                GroupKey = snapshot.OCOGroupID ?? string.Empty,
                Terms = MirrorSdkTerms.Read(snapshot, matched, Tick), State = state, Filled = snapshot.FilledContracts,
                AverageTicks = snapshot.ExecPrice / Tick, Sequence = engine.NextObservationSequence(), AtUtc = snapshot.ObservedUtc });
            return true;
        }

        private MirrorOrder MatchNative(MirrorSdkOrder snapshot, MirrorOrder actual, MirrorOrder previous, string attributed)
        {
            MirrorRoute route = null;
            var kind = NativeKind(snapshot.Name);
            foreach (var candidate in engine.RoutesFor(instance))
            {
                if (candidate.Disabled) continue;
                if (route == null) route = candidate;
                var instruction = MirrorEngine.NativeInstruction(candidate, kind, previous == null ? null : previous.Trade);
                MirrorTrade trade;
                if (instruction == null || !candidate.Trades.TryGetValue(instance + "/" + instruction.Trade, out trade) ||
                    trade.External || trade.Detached || trade.LeaderNet == 0 &&
                    ClosedNativeBasis(candidate, snapshot, previous, trade) == null) continue;
                route = candidate;
                break;
            }
            if (route == null) return null;
            var basis = kind == MirrorNativeKind.StopLoss ? nativeStopBasis : nativeTargetBasis;
            var rule = MirrorEngine.NativeInstruction(route, kind, previous == null ? null : previous.Trade);
            if (basis != null && (rule == null || !basis.Instruction.SameTerms(rule) || basis.Instruction.Revision != rule.Revision)) basis = null;
            try { return MatchNativePriceBasis(route, Contract, Tick, snapshot, actual, previous, attributed, basis); }
            catch (InvalidOperationException error)
            {
                // A pending entry can acquire its native children before the
                // next chart callback exposes a qualified strategy average.
                // The bounded attribution inbox retains it; mapped edits still
                // fail immediately and never become a guessed price change.
                if (previous == null && basis == null && error.Message ==
                    "Native exit price differs from the source instruction; rounding or an external edit requires review.") return null;
                throw;
            }
        }

        private static MirrorNativeKind NativeKind(string name)
        {
            return name == "Stop Loss" ? MirrorNativeKind.StopLoss :
                name == "Profit Target" ? MirrorNativeKind.ProfitTarget : MirrorNativeKind.SessionExit;
        }

        // Only an existing physical child may finish acknowledging its exact
        // authored terms after its own strategy's evidenced close. This is a
        // price-matching basis, never reopened source exposure or a new order.
        private static MirrorOrder ClosedNativeBasis(MirrorRoute route, MirrorSdkOrder snapshot,
            MirrorOrder previous, MirrorTrade trade)
        {
            var state = MirrorSdkStates.Convert(snapshot.State);
            if (previous == null || !previous.NativeKind.HasValue || previous.NativeKind == MirrorNativeKind.SessionExit ||
                !trade.Terminal || trade.External || trade.Detached || trade.LeaderNet != 0 || trade.LeaderEntered <= 0 ||
                snapshot.IsManual || snapshot.FilledContracts != 0 || snapshot.Contracts <= 0 ||
                state != MirrorState.Working && state != MirrorState.Cancelled || string.IsNullOrEmpty(snapshot.OCOGroupID)) return null;
            MirrorTicket ticket; string fingerprint, group;
            string key = PhysicalKey(snapshot);
            if (!route.Tickets.TryGetValue(previous.Key, out ticket) || ticket.LeaderKey != key || ticket.LeaderFilled != 0 ||
                ticket.UnprovenLeaderIds.Count != 0 || !ticket.LeaderFingerprints.TryGetValue(key, out fingerprint) ||
                fingerprint != snapshot.PhysicalFingerprint || !ticket.LeaderOcoIds.TryGetValue(key, out group) ||
                group != snapshot.OCOGroupID || previous.Group != "native-oco:" + group) return null;
            var basis = ticket.LeaderAuthored ?? ticket.Desired;
            if (!basis.Exit || basis.NativeKind != previous.NativeKind || basis.Side != -trade.EntrySide ||
                basis.Quantity <= 0 || basis.Quantity > trade.LeaderEntered || snapshot.Contracts > basis.Quantity ||
                basis.Group != previous.Group || basis.CombinedReversalQuantity != 0) return null;
            var peers = route.Tickets.Values.Where(peer => peer != ticket && peer.Desired.TradeKey == trade.Key &&
                peer.LeaderAccepted != null && peer.LeaderAccepted.Exit && peer.LeaderAccepted.Side == basis.Side &&
                peer.LeaderAccepted.Contract == basis.Contract);
            long closed = peers.SelectMany(peer => peer.LeaderFills.Where(fill => {
                string peerGroup;
                return fill.Value > 0 && (peer.LeaderOcoIds.TryGetValue(fill.Key, out peerGroup) && peerGroup == group ||
                    peer.LeaderAccepted.Kind == MirrorKind.Market);
            })).GroupBy(fill => fill.Key).Sum(fills => (long)fills.Max(fill => fill.Value));
            return closed >= basis.Quantity ? basis : null;
        }

        private static MirrorOrder MatchNative(MirrorRoute route, string contract, double tick, MirrorSdkOrder snapshot,
            MirrorOrder actual, MirrorOrder previous, string attributed)
        { return MatchNativePriceBasis(route, contract, tick, snapshot, actual, previous, attributed, null); }

        private static MirrorOrder MatchNativePriceBasis(MirrorRoute route, string contract, double tick, MirrorSdkOrder snapshot,
            MirrorOrder actual, MirrorOrder previous, string attributed, NativePriceBasis basis)
        {
            string instance = route.Instance;
            var kind = NativeKind(snapshot.Name);
            var instruction = MirrorEngine.NativeInstruction(route, kind, previous == null ? null : previous.Trade);
            if (!NativeName(snapshot.Name) || instruction == null)
                throw new InvalidOperationException("Attributed native exit has no matching current authored instruction; retain existing follower intent.");
            MirrorTrade trade;
            if (!route.Trades.TryGetValue(instance + "/" + instruction.Trade, out trade)) return null;
            var closedBasis = trade.LeaderNet == 0 ? ClosedNativeBasis(route, snapshot, previous, trade) : null;
            if (trade.LeaderNet == 0 && closedBasis == null) return null;
            int position = closedBasis == null ? trade.LeaderNet : checked(-closedBasis.Side * closedBasis.Quantity);
            var entries = route.Tickets.Values.Where(ticket => !ticket.Correction && !ticket.Desired.Exit &&
                ticket.Desired.Trade == instruction.Trade && ticket.LeaderFilled > 0).ToArray();
            int filled = entries.Sum(ticket => ticket.LeaderFilled);
            if (filled == 0) return null;
            if (kind != MirrorNativeKind.SessionExit && entries.Any(ticket => ticket.UnpricedLeaderFilled != 0)) return null;
            if (actual == null)
                actual = MirrorSdkTerms.Read(snapshot, new MirrorOrder { Instance = instance, Trade = instruction.Trade,
                    Name = "native", Contract = contract, Revision = 1, Exit = true,
                    Group = string.IsNullOrEmpty(snapshot.OCOGroupID) ? null : "native-oco:" + snapshot.OCOGroupID }, tick);
            // A peer partial execution can be delivered after its automatic
            // quantity reduction. Do not classify that size mismatch as an
            // external edit before the bounded attribution inbox sees its fill.
            if (closedBasis == null && actual.Quantity != Math.Abs((long)position)) return null;
            if (closedBasis != null)
            {
                actual = actual.Copy(); actual.Quantity = closedBasis.Quantity;
            }
            if (previous == null && instruction.ReversalOpeningKey != null && actual.Side == Math.Sign(trade.LeaderNet))
                return null;
            bool newPhysical = previous == null;
            if (previous == null)
            {
                string logicalKey = instance + "/" + instruction.Trade + "/native:" + instruction.Kind + "#" +
                    instruction.Generation.ToString(CultureInfo.InvariantCulture);
                MirrorTicket retained;
                if (route.Tickets.TryGetValue(logicalKey, out retained)) previous = retained.Desired;
            }
            // GenerateStopLoss/GenerateProfitTarget/GenerateExitOnClose
            // supply no TIF or expiry amendment to an existing native slot.
            if (previous != null && (previous.Tif != actual.Tif || previous.Expiry != actual.Expiry))
                throw new InvalidOperationException("Native order duration changed without an authored instruction.");
            var entryAverage = entries.Sum(ticket => ticket.LeaderFillValue) / filled;
            var priceInstruction = instruction;
            if (basis != null && kind != MirrorNativeKind.SessionExit)
            {
                if (snapshot.IsManual || !basis.Instruction.SameTerms(instruction) || basis.Instruction.Revision != instruction.Revision ||
                    Math.Sign(basis.Position) != Math.Sign(position) || Math.Abs((long)basis.Position) < Math.Abs((long)position) ||
                    Math.Abs((long)basis.Position) > filled)
                    throw new InvalidOperationException("Native price basis does not match this authored trade revision and owned entry fills.");
                // MC's chart strategy average and its raw broker fill average
                // are distinct values. The captured single-signal chart value
                // belongs to the Generate call. Qualify only whole chart ticks;
                // never approximate an unsupported fractional chart average.
                if (instruction.Mode == MirrorNativeMode.PerContract && entries.Length != 1)
                    throw new InvalidOperationException("Per-entry native prices require one attributed entry; multiple entries need explicit child attribution.");
                entryAverage = basis.AverageTicks;
                double distance = instruction.Amount / (instruction.ChartPointValue * instruction.Tick);
                if (instruction.Mode == MirrorNativeMode.PerPosition) distance /= Math.Abs((long)basis.Position);
                double nearest = Math.Round(distance);
                if (nearest > 0 && Math.Abs(distance - nearest) <= .000000001) distance = nearest;
                long ticks = checked((long)Math.Ceiling(distance));
                // Installed MC 17 MNQ probes round a positive fractional native
                // distance away from the entry. Normalize only the price check;
                // keep the original amount/mode in the authored journal.
                priceInstruction = instruction.Copy();
                priceInstruction.Mode = MirrorNativeMode.PerContract;
                priceInstruction.Amount = ticks * instruction.ChartPointValue * instruction.Tick;
            }
            var matched = MirrorNativeMatcher.Match(priceInstruction, attributed, snapshot.Name, actual, position, entryAverage, closedBasis ?? previous);
            if (previous != null && (newPhysical && matched.SameTerms(previous) || previous.Group != matched.Group &&
                !MirrorNativeTopology.AuthorizesGroupChange(previous, matched, MirrorEngine.NativeInstructionsForTrade(route, matched.Trade))))
                throw new InvalidOperationException("Native physical/OCO replacement has no new authored terms or topology; explicit attribution required.");
            return matched;
        }

        private static string PhysicalKey(MirrorSdkOrder order)
        { return order.Profile + "|" + order.Account + "|" + order.OrderID; }

        private static MirrorContractBinding CommandBinding(string destination, MirrorOrder order)
        {
            lock (Gate)
            {
                MirrorHostRegistration source; MirrorContractBinding binding;
                if (!Instances.TryGetValue(order.Instance, out source) ||
                    !source.contractBindings.TryGetValue(destination.Split('|')[0], out binding) ||
                    binding.Identity.Key != order.Contract)
                    throw new InvalidOperationException("Command has no currently registered exact contract binding.");
                return binding;
            }
        }

        private static void ReconcilePositions(MirrorSdkPosition[] positions, bool baseline, bool verifyLedgers, DateTime now)
        {
            foreach (var scope in engine.AccountExposures(verifyLedgers))
            {
                if (!scope.AccountSelected && scope.Net == 0) continue;
                if ((archivedFollowers.Busy || archivedSources.Busy) && scope.Routes.Any(route => !ArchiveReviewComplete(route))) continue;
                var parts = scope.Destination.Split('|');
                MirrorContractIdentity identity;
                try { identity = ObservationIdentity(scope.Representative, scope.Contract); }
                catch (InvalidOperationException ex) { PauseDestination(scope.Destination, ex.Message); continue; }
                int net = checked(positions.Where(position => position.Profile == parts[0] && position.Account == parts[1] &&
                    (position.MCSymbol == identity.Symbol || position.BrokerSymbol == identity.Symbol)).Sum(position => position.Net));
                if (baseline && net != scope.Net)
                    PauseDestination(scope.Destination, "Initial broker position differs from retained strategy ledgers; explicit attribution is required");
                engine.ReconcileAccount(scope, net, now);
            }
        }

        private void RestoreSdkBindings(MirrorSdkOrder[] orders)
        {
            foreach (var observed in orders)
            {
                string key = PhysicalKey(observed); MirrorOrder actual = null; string fingerprint = null;
                lock (Gate)
                {
                    MirrorRoute route; MirrorTicket ticket;
                    if (!engine.MappedFollower(key, out route, out ticket)) continue;
                    if (observed.IsDead) { sdkBroker.Forget(key); continue; }
                    MirrorHostRegistration source;
                    if (!Instances.TryGetValue(route.Instance, out source) || !source.sourceActive) continue;
                    if (key != ticket.FollowerKey || !ticket.FollowerSeen || ticket.External ||
                        !ticket.FollowerFingerprints.TryGetValue(key, out fingerprint) || fingerprint != observed.PhysicalFingerprint) continue;
                    var identity = ticket.Accepted ?? ticket.Desired;
                    var candidate = MirrorSdkTerms.ReadFollower(observed, identity, CommandBinding(route.Destination, identity).Identity.Tick);
                    var observation = new MirrorObservation { BrokerKey = key, Terms = candidate, GroupKey = observed.OCOGroupID ?? string.Empty,
                        Filled = observed.FilledContracts, PhysicalFingerprint = fingerprint };
                    if (engine.ExpectedFollowerTerms(route.Key, ticket.Desired.Key, observation)) actual = candidate;
                }
                if (actual != null) sdkBroker.Restore(key, actual, fingerprint, observed);
            }
        }

        // A stopped source can still receive executions. Bind a new native
        // child only to a proven entry and an existing authored directive.
        private static void ObserveRetainedSourceBatch(MirrorSdkOrder[] orders)
        {
            if (orders.Length == 0 && (retainedNativePending.Count == 0 || DateTime.UtcNow < nextRetainedReview)) return;
            int deferred = retainedNativePending.Count;
            List<MirrorSdkOrder> children = null;
            HashSet<string> childKeys = null;
            if (deferred != 0)
            {
                children = retainedNativePending;
                childKeys = new HashSet<string>(children.Select(PhysicalKey));
                retainedNativePending = new List<MirrorSdkOrder>();
            }
            foreach (var snapshot in orders)
            {
                var state = MirrorSdkStates.Convert(snapshot.State);
                if (state == MirrorState.Pending) continue;
                string key = PhysicalKey(snapshot);
                if (childKeys != null && childKeys.Contains(key) ||
                    !snapshot.IsManual && NativeName(snapshot.Name) && !engine.SourceOwners(key).Any())
                {
                    if (children == null) { children = new List<MirrorSdkOrder>(); childKeys = new HashSet<string>(); }
                    childKeys.Add(key);
                    children.Add(snapshot);
                }
                else
                {
                    ObserveMappedRetained(snapshot, key, state);
                    if (snapshot.Category == ETM_OrderCategory.eTM_OC_Market && snapshot.Type == ETM_OrderType.eTM_OT_Entry &&
                        !snapshot.IsManual && snapshot.Contracts > 1 && snapshot.Name != null && snapshot.Name.StartsWith("AQ", StringComparison.Ordinal) &&
                        !engine.SourceOwners(key).Any()) ObserveUnboundRetainedReversal(snapshot, state);
                }
            }
            if (children == null) return;
            Dictionary<string, SourceEntry> waiting = null;
            for (int index = 0; index < children.Count; ++index)
            {
                var child = children[index];
                string key = PhysicalKey(child);
                var state = MirrorSdkStates.Convert(child.State);
                SourceEntry pending;
                if (waiting != null && waiting.TryGetValue(key, out pending))
                {
                    if (retainedNativePending.Count < 256) retainedNativePending.Add(child);
                    else foreach (var route in engine.RoutesFor(pending.Instance))
                        engine.External(route, pending.Trade, "Stopped source order history exceeded its observation limit for " + key);
                    continue;
                }
                if (engine.SourceOwners(key).Any()) ObserveMappedRetained(child, key, state);
                else if (!child.IsManual && NativeName(child.Name) &&
                    (state == MirrorState.Working || state == MirrorState.Filled || child.FilledContracts > 0))
                {
                    pending = ObserveNewRetainedNative(child, index < deferred);
                    if (pending == null) continue;
                    if (waiting == null) waiting = new Dictionary<string, SourceEntry>();
                    waiting.Add(key, pending);
                }
            }
            nextRetainedReview = DateTime.UtcNow.AddSeconds(1);
        }

        private static void ObserveMappedRetained(MirrorSdkOrder snapshot, string physicalKey, MirrorState state)
        {
            foreach (string instance in engine.SourceOwners(physicalKey).ToArray())
            {
                MirrorHostRegistration registered;
                if (Instances.TryGetValue(instance, out registered) && registered.sourceActive) continue;
                var source = engine.RoutesFor(instance).FirstOrDefault(route => route.SourceContext != null);
                if (source == null) continue;
                var context = source.SourceContext;
                if (snapshot.Profile != context.Profile || snapshot.Account != context.Account) continue;
                var mapped = engine.MappedSource(source.Instance, physicalKey, snapshot.PhysicalFingerprint);
                if (mapped == null)
                {
                    var combined = engine.KnownCombinedSource(instance, physicalKey);
                    if (combined != null) engine.ExternalCombinedSource(combined, "Retained combined reversal physical identity changed");
                    else ReviewSourceCancellationAlias(instance, snapshot);
                    continue;
                }
                try
                {
                    var contract = context.Contract;
                    if (snapshot.MCSymbol != contract.Symbol && snapshot.BrokerSymbol != contract.Symbol)
                        throw new InvalidOperationException("Retained source differs from its dated contract");
                    if (snapshot.IsManual || snapshot.Name != ExpectedSourceName(mapped))
                        throw new InvalidOperationException("Manual intervention on a retained source order");
                    var actual = MirrorSdkTerms.Read(snapshot, mapped, contract.Tick);
                    if (engine.AwaitingLeaderReduction(new MirrorObservation {
                        BrokerKey = physicalKey, PhysicalFingerprint = snapshot.PhysicalFingerprint,
                        GroupKey = snapshot.OCOGroupID ?? string.Empty, Terms = actual, State = state,
                        Filled = snapshot.FilledContracts, AtUtc = snapshot.ObservedUtc }))
                    {
                        int deadline = engine.RoutesFor(instance).Select(route => route.Policy.CommandTimeoutMs).DefaultIfEmpty(10000).Max();
                        if ((DateTime.UtcNow - snapshot.ObservedUtc).TotalMilliseconds > deadline)
                            throw new InvalidOperationException("Source OCO reduction lacks mapped peer execution before its attribution deadline.");
                        if (retainedNativePending.Count >= 256)
                            throw new InvalidOperationException("Retained source attribution inbox reached its bounded capacity.");
                        retainedNativePending.Add(snapshot); continue;
                    }
                    if (ObserveCombinedReversal(snapshot, mapped, actual, state, contract.Tick)) continue;
                    if (mapped.NativeKind.HasValue && state != MirrorState.Cancelled && state != MirrorState.Rejected)
                        actual.Group = string.IsNullOrEmpty(snapshot.OCOGroupID) ? null : "native-oco:" + snapshot.OCOGroupID;
                    engine.ObserveLeader(new MirrorObservation { BrokerKey = physicalKey,
                        PhysicalFingerprint = snapshot.PhysicalFingerprint, GroupKey = snapshot.OCOGroupID ?? string.Empty,
                        Terms = actual, State = state, Filled = snapshot.FilledContracts,
                        AverageTicks = snapshot.ExecPrice / contract.Tick,
                        Sequence = engine.NextObservationSequence(), AtUtc = snapshot.ObservedUtc });
                    BindObservedSource(snapshot, mapped, actual, state);
                }
                catch (Exception error)
                {
                    if (mapped.CombinedReversalQuantity != 0) engine.ExternalCombinedSource(mapped, error.Message);
                    else foreach (var route in engine.RoutesFor(source.Instance)) engine.External(route, mapped.TradeKey, error.Message);
                }
            }
        }

        private static void ObserveUnboundRetainedReversal(MirrorSdkOrder row, MirrorState state)
        {
            MirrorOrder opening = null;
            MirrorContractIdentity contract = null;
            foreach (var route in engine.Routes)
            {
                MirrorHostRegistration registered;
                var context = route.SourceContext;
                if (context == null || context.Profile != row.Profile || context.Account != row.Account ||
                    context.Contract.Symbol != row.MCSymbol && context.Contract.Symbol != row.BrokerSymbol ||
                    Instances.TryGetValue(route.Instance, out registered) && registered.sourceActive) continue;
                foreach (var ticket in route.Tickets.Values)
                {
                    var order = ticket.Desired;
                    if (order.Exit || order.ReversalPeer == null || ticket.LeaderKey != null || row.Contracts <= order.Quantity ||
                        !route.Tickets.ContainsKey(order.ReversalPeer) || row.Name != MirrorWireIdentity.For(order)) continue;
                    if (opening != null && opening.Key != order.Key)
                        throw new InvalidOperationException("Retained reversal opening wire identity is ambiguous.");
                    opening = order;
                    contract = context.Contract;
                }
            }
            if (opening == null) return;
            try
            {
                var actual = MirrorSdkTerms.Read(row, opening, contract.Tick);
                ObserveCombinedReversal(row, opening, actual, state, contract.Tick);
            }
            catch (Exception error) { engine.ExternalCombinedSource(opening, error.Message); }
        }

        private static string ExpectedSourceName(MirrorOrder order)
        {
            return !order.NativeKind.HasValue ? MirrorWireIdentity.For(order) :
                order.NativeKind == MirrorNativeKind.StopLoss ? "Stop Loss" :
                order.NativeKind == MirrorNativeKind.ProfitTarget ? "Profit Target" : "End of Day Exit";
        }

        private static bool ReviewSourceCancellationAlias(string instance, MirrorSdkOrder snapshot)
        {
            if (MirrorSdkStates.Convert(snapshot.State) == MirrorState.Pending) return false;
            string key = PhysicalKey(snapshot), logicalKey = engine.RetainedSourceOrderKey(instance, key);
            if (logicalKey == null) return false;
            bool reviewed = false;
            foreach (var route in engine.RoutesFor(instance))
            {
                MirrorTicket ticket;
                if (!route.Tickets.TryGetValue(logicalKey, out ticket) ||
                    !MirrorEngine.MatchesReviewedAlias(ticket, true, key, snapshot.PhysicalFingerprint)) continue;
                if (!MirrorSdkTerms.RepeatsReviewedCancellation(ticket, true, snapshot, route.SourceContext.Contract))
                    engine.FlagChangedReviewedCancellation(route, ticket, true);
                reviewed = true;
            }
            return reviewed;
        }

        private static SourceEntry ObserveNewRetainedNative(MirrorSdkOrder row, bool deferred)
        {
            var identity = SourceIdentity(row);
            SourceEntry entry;
            if (identity == null || !sourceEntries.TryGetValue(identity.Key, out entry) || entry.Trade == null ||
                row.GeneratedDT < entry.Generated) return null;
            string instance = entry.Instance;
            MirrorHostRegistration registration;
            if (Instances.TryGetValue(instance, out registration) && registration.sourceActive)
            {
                if (deferred) registration.DeferSource(row, false);
                return null;
            }
            var parent = engine.MappedSource(instance, entry.PhysicalKey, entry.Fingerprint);
            if (parent == null || parent.TradeKey != entry.Trade) return null;
            var routes = engine.RoutesFor(instance);
            var route = routes.Where(value => !value.Disabled && value.SourceContext != null &&
                value.Trades.ContainsKey(entry.Trade) && value.Tickets.ContainsKey(parent.Key))
                .OrderBy(value => value.Trades[entry.Trade].External || value.Trades[entry.Trade].Detached).FirstOrDefault();
            if (route == null) return null;
            var context = route.SourceContext;
            var contract = context.Contract;
            if (context.Profile != row.Profile || context.Account != row.Account ||
                row.BrokerSymbol != contract.Symbol && row.MCSymbol != contract.Symbol) return null;
            try
            {
                if (sourceIdentities.Owner(identity, row.IsManual) != instance) return null;
                var trade = route.Trades[entry.Trade];
                if (trade.Detached) return null;
                if (trade.Terminal)
                {
                    if (row.FilledContracts > 0)
                        throw new InvalidOperationException("Unmapped native execution " + PhysicalKey(row) +
                            " followed a terminal stopped trade. Reconcile its physical orders and fills.");
                    return null;
                }
                int filled;
                if (!route.Tickets[parent.Key].LeaderFills.TryGetValue(entry.PhysicalKey, out filled) || filled <= 0)
                {
                    if (retainedNativePending.Count >= 256 ||
                        (DateTime.UtcNow - row.ObservedUtc).TotalMilliseconds > route.Policy.CommandTimeoutMs)
                        throw new InvalidOperationException("Native exit " + PhysicalKey(row) +
                            " arrived without a confirmed fill on its tagged parent. Reconcile the stopped trade.");
                    retainedNativePending.Add(row);
                    return entry;
                }
                if (trade.LeaderNet == 0) return null;
                var matched = MatchNative(route, contract.Key, contract.Tick, row, null, null, instance);
                if (matched == null || matched.TradeKey != entry.Trade)
                    throw new InvalidOperationException("Native child does not match the stopped source's retained entry and instruction.");
                engine.CommitNativeAcceptance(matched, row.ObservedUtc);
                engine.ObserveLeader(new MirrorObservation { BrokerKey = PhysicalKey(row), PhysicalFingerprint = row.PhysicalFingerprint,
                    GroupKey = row.OCOGroupID ?? string.Empty, Terms = MirrorSdkTerms.Read(row, matched, contract.Tick),
                    State = MirrorSdkStates.Convert(row.State), Filled = row.FilledContracts, AverageTicks = row.ExecPrice / contract.Tick,
                    Sequence = engine.NextObservationSequence(), AtUtc = row.ObservedUtc });
            }
            catch (Exception error)
            {
                foreach (var affected in routes) engine.External(affected, entry.Trade, error.Message);
            }
            return null;
        }

        // Follower fills remain attributable while their account is isolated.
        // Only retained physical mappings can supply a strategy/trade role;
        // arbitrary manual transactions must never inherit a route's identity.
        private static void ObserveFollowerBatch(MirrorSdkOrder[] orders)
        {
            if (orders.Length == 0 && followerPending.Count == 0) return;
            var batch = followerPending.Concat(orders).ToArray(); followerPending.Clear();
            var destinations = new HashSet<string>(engine.Routes.Where(route => !route.Disabled).Select(route => route.Destination));
            // An earlier size change can precede its sibling fill. Preserve
            // physical-order FIFO, while letting other legs supply the proof.
            for (int pass = 0; pass < 2; ++pass)
            {
              var blocked = new HashSet<string>();
              foreach (var order in batch)
              {
                MirrorRoute route; MirrorTicket ticket;
                MirrorState state = MirrorSdkStates.Convert(order.State);
                if (state == MirrorState.Pending) continue;
                if (!engine.MappedFollower(PhysicalKey(order), out route, out ticket))
                {
                    string destination = order.Profile + "|" + order.Account;
                    bool newExecution = order.FilledContracts > 0 && (order.Event == "added" || order.Event == "changed");
                    if (destinations.Contains(destination) && (state == MirrorState.Working || newExecution))
                        PauseDestination(destination, "Unmapped follower activity requires attribution before new copying: " + PhysicalKey(order));
                    continue;
                }
                if (blocked.Contains(PhysicalKey(order))) { HoldFollower(order, route); continue; }
                try
                {
                        if (ticket.ReviewedFollowerCancellation != null &&
                            MirrorEngine.MatchesReviewedAlias(ticket, false, PhysicalKey(order), order.PhysicalFingerprint))
                        {
                            if (!MirrorSdkTerms.RepeatsReviewedCancellation(ticket, false, order, route.SourceContext.Contract))
                                engine.FlagChangedReviewedCancellation(route, ticket, false);
                            continue;
                        }
                        MirrorOrder identity;
                        if (PhysicalKey(order) == ticket.FollowerKey || !ticket.FollowerPhysicalTerms.TryGetValue(PhysicalKey(order), out identity))
                            identity = ticket.Accepted ?? ticket.Desired;
                        var contract = ObservationIdentity(route, identity.Contract);
                        if (order.MCSymbol != contract.Symbol && order.BrokerSymbol != contract.Symbol)
                            throw new InvalidOperationException("Observed mapped follower differs from its retained dated contract.");
                        var observed = MirrorSdkTerms.ReadFollower(order, identity, contract.Tick);
                        var observation = new MirrorObservation {
                            BrokerKey = PhysicalKey(order), PhysicalFingerprint = order.PhysicalFingerprint,
                            GroupKey = order.OCOGroupID ?? string.Empty,
                            Terms = observed, State = state, Filled = order.FilledContracts,
                            AverageTicks = order.ExecPrice / contract.Tick,
                            Sequence = engine.NextObservationSequence(), AtUtc = order.ObservedUtc };
                        if (MirrorEngine.RepeatsReviewedCancellation(ticket, false, observation)) continue;
                        bool expected = engine.ExpectedFollowerTerms(route.Key, ticket.Desired.Key, observation);
                        if (!expected && engine.IsolateUnverifiedFollower(route, ticket, observation)) continue;
                        observation.OcoReduction = !expected && engine.ProvesFollowerReduction(route.Key, ticket.Desired.Key, observation);
                        if (!expected && !observation.OcoReduction && engine.CouldBeFollowerReduction(route.Key, ticket.Desired.Key, observation) &&
                            (DateTime.UtcNow - order.ObservedUtc).TotalMilliseconds < route.Trades[ticket.Desired.TradeKey].Policy.CommandTimeoutMs)
                        {
                            blocked.Add(PhysicalKey(order)); HoldFollower(order, route); continue;
                        }
                        observation.External = !expected && !observation.OcoReduction;
                        if (observation.External) PauseDestination(route.Destination, "Follower order changed without a matching command or proven OCO execution; explicit reconciliation required");
                        engine.ObserveFollower(route.Key, ticket.Desired.Key, observation);
                }
                catch (AttributionOverflow) { throw; }
                catch (Exception ex) { PauseDestination(route.Destination, "Follower observation requires reconciliation: " + ex.Message); }
              }
              if (pass == 0) { batch = followerPending.ToArray(); followerPending.Clear(); }
            }
            foreach (string key in ocoPausedRoutes.ToArray())
            {
                var route = engine.Routes.Single(value => value.Key == key);
                if (followerPending.Any(order => order.Profile + "|" + order.Account == route.Destination)) continue;
                if (route.Paused && route.Reason == OcoWaitReason)
                { try { engine.Resume(route.Key); } catch (InvalidOperationException) { /* Other recovery guards still require an explicit decision. */ } }
                ocoPausedRoutes.Remove(key);
            }
        }

        private static void HoldFollower(MirrorSdkOrder order, MirrorRoute route)
        {
            if (!followerPending.Any(prior => SameFollowerSnapshot(prior, order)))
            {
                if (followerPending.Count >= 512)
                    throw new AttributionOverflow();
                followerPending.Add(order);
            }
            foreach (var affected in engine.Routes.Where(value => value.Destination == route.Destination && !value.Paused))
            { engine.Pause(affected.Key, OcoWaitReason); ocoPausedRoutes.Add(affected.Key); }
        }

        private static MirrorContractIdentity ObservationIdentity(MirrorRoute route, string contract)
        {
            if (route.SourceContext != null && route.SourceContext.Contract.Key == contract)
                return route.SourceContext.Contract;
            // Compatibility for an older journal: another supported SDK owner
            // may provide exact contract metadata, never strategy attribution.
            // The retained physical mapping already establishes that identity.
            string profile = route.Destination.Split('|')[0];
            var candidates = Instances.Values.SelectMany(value => value.contractBindings)
                .Where(value => value.Key == profile && value.Value.Identity.Key == contract)
                .Select(value => value.Value.Identity).ToArray();
            if (candidates.Length == 0 || candidates.Any(value => value.Symbol != candidates[0].Symbol || !value.SameContract(candidates[0])))
                throw new InvalidOperationException("Retained follower contract metadata is unavailable or ambiguous; restore the original source binding before reconciliation.");
            return candidates[0];
        }

        private static bool SameFollowerSnapshot(MirrorSdkOrder first, MirrorSdkOrder second)
        {
            return first.Profile == second.Profile && first.Account == second.Account && first.OrderID == second.OrderID &&
                first.State == second.State && first.Contracts == second.Contracts && first.FilledContracts == second.FilledContracts &&
                first.StopPrice == second.StopPrice && first.LimitPrice == second.LimitPrice && first.ExecPrice == second.ExecPrice &&
                first.TIF == second.TIF && first.TIFDate == second.TIFDate && first.OCOGroupID == second.OCOGroupID &&
                first.Category == second.Category && first.Action == second.Action && first.Type == second.Type &&
                first.IsManual == second.IsManual && first.PhysicalFingerprint == second.PhysicalFingerprint;
        }

        private static void PauseDestination(string destination, string reason)
        {
            foreach (var affected in engine.Routes.Where(value => value.Destination == destination))
                engine.Pause(affected.Key, reason);
        }

        private void RequireContract(MirrorSdkOrder order, string profile)
        {
            MirrorContractBinding binding;
            if (!contractBindings.TryGetValue(profile, out binding) ||
                order.MCSymbol != binding.Identity.Symbol && order.BrokerSymbol != binding.Identity.Symbol)
                throw new InvalidOperationException("Observed physical order differs from the registered dated contract.");
        }

        // Incremental notifications may repeat an order. A full collection must
        // contain only one current row per profile/account/local order ID. Never
        // let collection iteration order select a fill when that identity collides.
        private static Dictionary<string, MirrorSdkOrder> IndexBaseline(MirrorSdkOrder[] orders, out MirrorSdkOrder[] unique,
            ISet<string> ambiguousRoutes = null)
        {
            var present = new Dictionary<string, MirrorSdkOrder>(StringComparer.Ordinal);
            var duplicates = false;
            foreach (var order in orders)
            {
                string key = PhysicalKey(order);
                if (present.ContainsKey(key)) { present[key] = null; duplicates = true; }
                else present.Add(key, order);
            }
            unique = orders;
            if (!duplicates) return present;
            var accepted = new List<MirrorSdkOrder>(present.Count);
            foreach (var order in orders)
            {
                string key = PhysicalKey(order);
                if (present[key] != null) { accepted.Add(order); continue; }
                string account = order.Profile + "|" + order.Account;
                var owners = engine.SourceOwners(key);
                // A newly observed order may not yet have a physical mapping.
                // An emitted wire tag identifies its source. A native child
                // also needs its primary context until its owner is established.
                foreach (var route in engine.Routes)
                {
                    var source = route.SourceContext;
                    bool primary = source != null && source.Profile == order.Profile && source.Account == order.Account;
                    bool authored = primary && (MirrorWireIdentity.BelongsTo(order.Name, route.Instance) || !order.IsManual && NativeName(order.Name) &&
                        (source.Contract.Symbol == order.MCSymbol || source.Contract.Symbol == order.BrokerSymbol) &&
                        route.NativeInstructions.Values.Any(instruction => instruction.Wanted));
                    if (route.Destination != account && !owners.Contains(route.Instance) && !authored) continue;
                    if (ambiguousRoutes != null) ambiguousRoutes.Add(route.Key);
                    engine.Pause(route.Key, "Duplicate physical order ID in the full broker snapshot; reconcile before copying: " + key);
                }
            }
            unique = accepted.ToArray();
            return present;
        }

        private static void ReconcileBaseline(Dictionary<string, MirrorSdkOrder> present)
        {
            foreach (var route in engine.Routes)
            {
                foreach (var ticket in route.Tickets.Values)
                {
                    if (ticket.FollowerKey != null && ticket.FollowerState != MirrorState.Filled && ticket.FollowerState != MirrorState.Cancelled &&
                        ticket.FollowerState != MirrorState.Rejected && !present.ContainsKey(ticket.FollowerKey))
                        PauseDestination(route.Destination, "Mapped working follower is absent from the complete order baseline; inspect broker evidence before recovery");
                    if (ticket.LeaderKey != null && ticket.LeaderState != MirrorState.Filled && ticket.LeaderState != MirrorState.Cancelled &&
                        ticket.LeaderState != MirrorState.Rejected && !present.ContainsKey(ticket.LeaderKey))
                        engine.Pause(route.Key, "Mapped working leader is absent from the complete order baseline; do not infer cancellation");
                }
                string reason = WorkingLeaderBlocker(route, present);
                if (reason != null) engine.Pause(route.Key, reason);
            }
        }

        private MirrorOrder MappedSourceOrder(MirrorSdkOrder snapshot)
        {
            string key = sourceProfile + "|" + sourceAccount + "|" + snapshot.OrderID;
            // Pending SDK records can lack broker identity and cannot bind a
            // logical order. Accepted records use the reducer's retained index.
            if (MirrorSdkStates.Convert(snapshot.State) == MirrorState.Pending) return null;
            return engine.MappedSource(instance, key, snapshot.PhysicalFingerprint);
        }
#endif

        public static void QueueRequest(SignalObject owner, MirrorUiRequest request)
        {
            lock (Gate) Requests[owner] = request;
            owner.ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(100));
        }

        public static void ProcessRequests(SignalObject owner, Action<string> newCopyIdentity = null)
        {
            MirrorUiRequest request;
            if (!Requests.TryGetValue(owner, out request)) return;
#if !AQ_ROUTING_TEST
            if (request.Action == MirrorUiAction.AttributeFollowerClose || request.Action == MirrorUiAction.Resume ||
                request.Action == MirrorUiAction.ReconcileCancelledEntries)
            {
                lock (Gate) if (pumpElection.Owner != null && !request.LookupExpired) return;
                FinishRequest(owner, request, null, "The SDK observer could not verify this request. Check its connection and refresh before retrying.");
                return;
            }
#endif
            FinishRequest(owner, request, null, null, null, newCopyIdentity);
        }

#if !AQ_ROUTING_TEST
        // A follower selected after the initial snapshot may already have a
        // working order. Query the elected SDK context only on admission or an
        // explicit recovery request. Ordinary timers never scan order history.
        private static string WorkingOrderBlocker(string destination, IEnumerable<MirrorSdkOrder> orders)
        {
            if (engine.Routes.Any(route => route.Destination == destination && !ArchiveReviewComplete(route)))
                return "Await the archived physical order review before copying.";
            var working = new HashSet<string>(StringComparer.Ordinal);
            foreach (var order in orders)
            {
                if (!MirrorSdkFeed.Outstanding(order.State) || order.Profile + "|" + order.Account != destination) continue;
                string key = PhysicalKey(order);
                if (!working.Add(key)) return "The broker reports duplicate working follower order IDs. Reconcile " + key;
                MirrorRoute route; MirrorTicket ticket; string fingerprint;
                if (!engine.MappedFollower(key, out route, out ticket) || route.Destination != destination || ticket.FollowerKey != key)
                    return "Reconcile the unallocated working follower order before copying: " + key;
                if (!ticket.FollowerSeen || ticket.FollowerState != MirrorState.Working || !ticket.FollowerFingerprints.TryGetValue(key, out fingerprint) ||
                    fingerprint != order.PhysicalFingerprint)
                    return "Await a verified working follower identity before copying: " + key;
                string review = "The current working follower terms or fills require review: " + key;
                var accepted = ticket.Accepted;
                string group;
                ticket.FollowerOcoIds.TryGetValue(key, out group);
                if (accepted == null || MirrorSdkStates.Convert(order.State) != MirrorState.Working ||
                    order.FilledContracts != ticket.FollowerFilled || (order.OCOGroupID ?? string.Empty) != (group ?? string.Empty))
                    return review;
                try
                {
                    var contract = ObservationIdentity(route, accepted.Contract);
                    if ((order.MCSymbol != contract.Symbol && order.BrokerSymbol != contract.Symbol) ||
                        !MirrorSdkTerms.ReadFollower(order, accepted, contract.Tick).SameTerms(accepted)) return review;
                }
                catch (ArgumentException) { return review; }
                catch (InvalidOperationException) { return review; }
                catch (OverflowException) { return review; }
            }
            foreach (var route in engine.Routes.Where(value => value.Destination == destination))
                foreach (var ticket in route.Tickets.Values)
                    if (ticket.FollowerKey != null && ticket.FollowerSeen && ticket.FollowerState == MirrorState.Working &&
                        !working.Contains(ticket.FollowerKey))
                        return "Reconcile the missing mapped working follower order before copying: " + ticket.FollowerKey;
            return null;
        }

        private static IEnumerable<MirrorTicket> WorkingLeaders(MirrorRoute route)
        {
            foreach (var ticket in route.Tickets.Values)
            {
                if (ticket.LeaderKey == null || ticket.LeaderState != MirrorState.Working && ticket.LeaderState != MirrorState.Unknown) continue;
                MirrorTrade trade;
                if (route.Trades.TryGetValue(ticket.Desired.TradeKey, out trade) && !trade.Detached && !trade.External && !trade.Skipped)
                    yield return ticket;
            }
        }

        private static string WorkingLeaderBlocker(MirrorRoute route, IDictionary<string, MirrorSdkOrder> orders)
        {
            var contract = route.SourceContext == null ? null : route.SourceContext.Contract;
            foreach (var ticket in WorkingLeaders(route))
            {
                MirrorSdkOrder row;
                if (!orders.TryGetValue(ticket.LeaderKey, out row) || row == null || contract == null || ticket.LeaderAccepted == null)
                    return "Recover the mapped working leader order before copying: " + ticket.LeaderKey;
                if (ticket.LeaderAccepted.CombinedReversalQuantity != 0)
                {
                    if (!MatchesWorkingCombinedReversal(route, ticket, row, contract))
                        return "The current combined leader reversal requires physical identity, terms and fill review: " + ticket.LeaderKey;
                    continue;
                }
                if (row.IsManual || row.Name != ExpectedSourceName(ticket.LeaderAccepted))
                    return "The broker no longer attributes this working leader order to the strategy: " + ticket.LeaderKey;
                string review = "The current working leader identity, terms or fills require review: " + ticket.LeaderKey;
                try
                {
                    string fingerprint, group;
                    ticket.LeaderOcoIds.TryGetValue(ticket.LeaderKey, out group);
                    if (!ticket.LeaderFingerprints.TryGetValue(ticket.LeaderKey, out fingerprint) || row.PhysicalFingerprint != fingerprint ||
                        ticket.LeaderState != MirrorState.Working || MirrorSdkStates.Convert(row.State) != MirrorState.Working ||
                        row.FilledContracts != ticket.LeaderFilled || (row.OCOGroupID ?? string.Empty) != (group ?? string.Empty) ||
                        row.MCSymbol != contract.Symbol && row.BrokerSymbol != contract.Symbol ||
                        !MirrorSdkTerms.Read(row, ticket.LeaderAccepted, contract.Tick).SameTerms(ticket.LeaderAccepted)) return review;
                }
                catch (ArgumentException) { return review; }
                catch (InvalidOperationException) { return review; }
                catch (OverflowException) { return review; }
            }
            return null;
        }

        private static bool MatchesWorkingCombinedReversal(MirrorRoute route, MirrorTicket ticket, MirrorSdkOrder row, MirrorContractIdentity contract)
        {
            MirrorTicket peer;
            if (row.IsManual || !route.Tickets.TryGetValue(ticket.LeaderAccepted.ReversalPeer, out peer) ||
                row.MCSymbol != contract.Symbol && row.BrokerSymbol != contract.Symbol) return false;
            var opening = ticket.Desired.Exit ? peer : ticket;
            var closing = ticket.Desired.Exit ? ticket : peer;
            if (opening.LeaderAccepted == null || closing.LeaderAccepted == null || opening.LeaderKey != closing.LeaderKey ||
                row.Name != ExpectedSourceName(opening.LeaderAccepted)) return false;
            string openFingerprint, closeFingerprint;
            if (!opening.LeaderFingerprints.TryGetValue(opening.LeaderKey, out openFingerprint) ||
                !closing.LeaderFingerprints.TryGetValue(closing.LeaderKey, out closeFingerprint) ||
                row.PhysicalFingerprint != openFingerprint || row.PhysicalFingerprint != closeFingerprint) return false;
            try
            {
                var state = MirrorSdkStates.Convert(row.State);
                var actual = MirrorSdkTerms.Read(row, opening.LeaderAccepted, contract.Tick);
                MirrorOrder closeTerms, openTerms;
                int closeFilled;
                return state == MirrorState.Working && MirrorEngine.TryMatchCombinedReversal(closing.LeaderAccepted,
                    opening.LeaderAccepted, new MirrorObservation { BrokerKey = PhysicalKey(row), PhysicalFingerprint = row.PhysicalFingerprint,
                        Terms = actual, State = state, GroupKey = row.OCOGroupID, Filled = row.FilledContracts, AverageTicks = row.ExecPrice / contract.Tick },
                    out closeTerms, out openTerms, out closeFilled) && closeFilled == closing.LeaderFilled &&
                    row.FilledContracts == opening.CombinedReversalFilled && row.FilledContracts - closeFilled == opening.LeaderFilled;
            }
            catch (ArgumentException) { return false; }
            catch (InvalidOperationException) { return false; }
            catch (OverflowException) { return false; }
        }

        private void ReviewNewSources(MirrorSdkOrder[] baseline)
        {
            MirrorHostRegistration[] sources;
            HashSet<string> destinations, leaderKeys;
            lock (Gate)
            {
                if (newSources.Count == 0 || !coverageEstablished || !feed.CurrentForReview) return;
                sources = newSources.Where(source => engine.RoutesFor(source.instance).All(ArchiveReviewComplete)).ToArray();
                if (sources.Length == 0) return;
                var routes = sources.SelectMany(source => engine.RoutesFor(source.instance)).Where(route => !route.Disabled).ToArray();
                destinations = new HashSet<string>(routes.Select(route => route.Destination));
                leaderKeys = new HashSet<string>(routes.SelectMany(WorkingLeaders).Select(ticket => ticket.LeaderKey));
            }
            MirrorSdkOrder[] orders = null;
            string lookupError = null;
            try
            {
                orders = baseline ?? feed.ReviewOrders(destinations,
                    new HashSet<string>(sources.Select(source => source.sourceProfile + "|" + source.sourceAccount)), leaderKeys);
            }
            catch (Exception ex) { lookupError = ex.Message; }
            lock (Gate)
            {
                var present = lookupError == null ? IndexBaseline(orders, out orders) : null;
                var current = sources.Where(newSources.Contains).SelectMany(source => engine.RoutesFor(source.instance))
                    .Where(route => !route.Disabled).GroupBy(route => route.Destination);
                foreach (var routes in current)
                {
                    string reason = lookupError;
                    try { if (reason == null) reason = WorkingOrderBlocker(routes.Key, orders); }
                    catch (Exception ex) { reason = ex.Message; }
                    if (reason != null) PauseDestination(routes.Key, reason);
                    else foreach (var route in routes)
                    {
                        string blocked;
                        try { blocked = WorkingLeaderBlocker(route, present); }
                        catch (Exception ex) { blocked = ex.Message; }
                        if (blocked != null) engine.Pause(route.Key, blocked);
                    }
                }
                foreach (var source in sources) newSources.Remove(source);
            }
        }

        private void ProcessResumeLookup()
        {
            SignalObject requester; MirrorUiRequest request; string destination = null;
            string primary = null;
            MirrorSourceContext context = null;
            MirrorTicket[] cancelled = null;
            HashSet<string> leaderKeys = null;
            lock (Gate)
            {
                if (Requests.Count == 0) return;
                var item = Requests.FirstOrDefault(row => row.Value.Action == MirrorUiAction.Resume ||
                    row.Value.Action == MirrorUiAction.ReconcileCancelledEntries);
                requester = item.Key; request = item.Value;
                if (request == null) return;
                var source = Instances.Values.SingleOrDefault(value => ReferenceEquals(value.owner, requester));
                var route = source == null ? null : engine.RoutesFor(source.instance).SingleOrDefault(value => value.Key == request.Route);
                if (route != null)
                {
                    destination = route.Destination;
                    if (route.SourceContext != null) primary = route.SourceContext.Profile + "|" + route.SourceContext.Account;
                    if (request.Action == MirrorUiAction.Resume)
                        leaderKeys = new HashSet<string>(WorkingLeaders(route).Select(ticket => ticket.LeaderKey));
                    if (request.Action == MirrorUiAction.ReconcileCancelledEntries && !source.sourceActive && request.OperatorConfirmed)
                    {
                        MirrorTrade trade;
                        if (route.Trades.TryGetValue(request.Trade ?? "", out trade))
                        {
                            context = route.SourceContext;
                            cancelled = engine.CancellableRecoveryTickets(route, trade).Select(ticket => ticket.Copy()).ToArray();
                        }
                    }
                }
            }
            string error = null;
            IDictionary<string, MirrorObservation> cancellations = null;
            try
            {
                if (destination == null || !coverageEstablished || request.LookupExpired)
                    throw new InvalidOperationException("Refresh the selected follower and its connected order baseline before resuming.");
                if (request.Action == MirrorUiAction.ReconcileCancelledEntries)
                    cancellations = LookupCancelledEntries(destination, context, cancelled, request.RevisionChoice);
                else
                {
                    var orders = feed.ReviewOrders(new HashSet<string> { destination }, new HashSet<string> { primary }, leaderKeys);
                    lock (Gate)
                    {
                        var conflicts = new HashSet<string>();
                        var present = IndexBaseline(orders, out orders, conflicts);
                        error = conflicts.Contains(request.Route) ? "A broker order ID is still ambiguous. Reconcile it before resuming." :
                            WorkingOrderBlocker(destination, orders) ?? WorkingLeaderBlocker(engine.GetRoute(request.Route), present);
                    }
                }
            }
            catch (Exception ex) { error = ex.Message; }
            FinishRequest(requester, request, null, error, this, cancellations: cancellations);
        }

        // Source cancellation settles an unused sizing episode. Read the existing
        // bounded SDK collection only after relevant journal activity, on the
        // elected timer, and require every retained source generation explicitly.
        private void ReviewWithdrawnSourceEpisodes(MirrorSdkProfileSnapshot profiles)
        {
            var now = DateTime.UtcNow;
            if (now < nextWithdrawalReview || feed == null || !feed.CurrentForReview) return;
            nextWithdrawalReview = now.AddSeconds(1);
            Dictionary<string, string> keys;
            HashSet<string> primaries;
            lock (Gate)
            {
                if (engine == null || journal == null || journal.Failure != null ||
                    lastWithdrawalReview == journal.EnqueuedThrough || retainedNativePending.Count != 0) return;
                keys = engine.WithdrawnUnfilledSourceKeys();
                if (keys.Count == 0) { lastWithdrawalReview = journal.EnqueuedThrough; return; }
                var instances = new HashSet<string>(keys.Values);
                if (Instances.Values.Any(source => instances.Contains(source.instance) && source.sourcePending.Count != 0)) return;
                primaries = new HashSet<string>(engine.Routes.Where(route => instances.Contains(route.Instance) && route.SourceContext != null)
                    .Select(route => route.SourceContext.Profile + "|" + route.SourceContext.Account));
            }
            MirrorSdkOrder[] rows;
            try
            {
                // Treat primaries as review accounts to include any outstanding
                // source order omitted from the retained physical-key set.
                rows = feed.ReviewOrders(primaries, new HashSet<string>(), new HashSet<string>(keys.Keys));
            }
            catch (InvalidOperationException) { return; } // Baseline changed; retry a current observation.
            var byKey = rows.GroupBy(PhysicalKey).ToDictionary(group => group.Key, group => group.ToArray());
            var owners = new HashSet<string>(keys.Values);
            var blocked = new HashSet<string>(owners.Where(instance => rows.Any(row =>
                MirrorSdkFeed.Outstanding(row.State) && !keys.ContainsKey(PhysicalKey(row)) && MirrorWireIdentity.BelongsTo(row.Name, instance))));
            lock (Gate)
            {
                if (engine == null || !feed.CurrentForReview) return;
                engine.ConfirmWithdrawnUnfilledSources((key, fingerprint, state, fill) => {
                    string instance; MirrorSdkOrder[] matches;
                    return keys.TryGetValue(key, out instance) && !blocked.Contains(instance) &&
                        byKey.TryGetValue(key, out matches) && matches.Length == 1 &&
                        profiles.SourceConnected(matches[0].Profile) && matches[0].PhysicalFingerprint == fingerprint &&
                        MirrorSdkStates.Convert(matches[0].State) == state && matches[0].FilledContracts == fill;
                }, now);
            }
        }

        private IDictionary<string, MirrorObservation> LookupCancelledEntries(string destination, MirrorSourceContext context,
            MirrorTicket[] tickets, string reviewed)
        {
            if (context == null || tickets == null || tickets.Length == 0 || reviewed != MirrorEngine.CancellationReview(tickets))
                throw new InvalidOperationException("Stop Auto Trading and refresh the cancelled entries on the selected isolated follower.");
            string primary = context.Profile + "|" + context.Account;
            string[] copy = destination.Split('|');
            var profiles = MirrorSdkProfileSnapshot.Capture(sdkSession.Manager.TradingProfiles);
            if (!profiles.SourceConnected(context.Profile) || !profiles.FollowerAvailable(copy[0], copy[1]))
                throw new InvalidOperationException("Both accounts must be connected for cancellation review.");
            var contract = context.Contract;
            var positions = sdkSession.Positions();
            if (positions.Any(position => position.Net != 0 &&
                (position.Profile + "|" + position.Account == primary || position.Profile + "|" + position.Account == destination) &&
                (position.MCSymbol == contract.Symbol || position.BrokerSymbol == contract.Symbol)))
                throw new InvalidOperationException("The leader and follower must be flat on this contract for unfilled entry recovery.");
            var keys = new HashSet<string>(tickets.SelectMany(ticket => new[] { ticket.LeaderKey, ticket.FollowerKey }));
            var rows = feed.ReviewOrders(new HashSet<string> { destination }, new HashSet<string> { primary }, keys)
                .Where(order => keys.Contains(PhysicalKey(order))).GroupBy(PhysicalKey).ToDictionary(group => group.Key, group => group.ToArray());
            if (rows.Count != keys.Count || rows.Values.Any(group => group.Length != 1))
                throw new InvalidOperationException("Both sides of each entry must have one unambiguous broker record.");
            var evidence = new Dictionary<string, MirrorObservation>();
            foreach (var ticket in tickets)
            {
                evidence.Add(ticket.LeaderKey, MirrorSdkTerms.ReadCancellationEvidence(rows[ticket.LeaderKey][0], ticket.LeaderAccepted, contract, true));
                evidence.Add(ticket.FollowerKey, MirrorSdkTerms.ReadCancellationEvidence(rows[ticket.FollowerKey][0], ticket.Accepted, contract, false));
            }
            return evidence;
        }

        // Read at most one operator-selected allocation from this SDK owner's
        // timer. The selected strategy owns the ledger, even during handoff.
        private void ProcessCloseLookup()
        {
            MirrorUiRequest request;
            SignalObject requester;
            MirrorHostRegistration source;
            MirrorContractIdentity contract = null;
            string destination = null;
            lock (Gate)
            {
                if (Requests.Count == 0) return;
                var item = Requests.FirstOrDefault(row => row.Value.Action == MirrorUiAction.AttributeFollowerClose);
                requester = item.Key; request = item.Value;
                if (request == null) return;
                if (request.CloseHistory != null && !request.CloseHistory.Complete && !request.LookupExpired) return;
                source = Instances.Values.SingleOrDefault(value => ReferenceEquals(value.owner, requester));
                var route = source == null ? null : engine.RoutesFor(source.instance).SingleOrDefault(value => value.Key == request.Route);
                MirrorTrade trade;
                if (route != null && route.Trades.TryGetValue(request.Trade ?? "", out trade))
                {
                    destination = route.Destination;
                    if (route.SourceContext != null && route.SourceContext.Contract.Key == trade.Contract)
                        contract = route.SourceContext.Contract.Copy();
                    else
                    {
                        MirrorContractBinding binding;
                        if (source.contractBindings.TryGetValue(destination.Split('|')[0], out binding) && binding.Identity.Key == trade.Contract)
                            contract = binding.Identity.Copy();
                    }
                }
            }
            MirrorObservation proof = null;
            string error = null;
            try
            {
                if (request.LookupExpired || !request.OperatorConfirmed || contract == null || !coverageEstablished || feed.NeedsSnapshot ||
                    request.BrokerKey == null || !request.BrokerKey.StartsWith(destination + "|", StringComparison.Ordinal))
                    throw new InvalidOperationException("Choose a retained trade, this follower's physical order ID and a complete connected baseline.");
                string[] parts = destination.Split('|');
                int id = int.Parse(request.BrokerKey.Substring(destination.Length + 1), CultureInfo.InvariantCulture);
                var snapshot = feed.LookupPhysicalOrder(parts[0], parts[1], id);
                if (!snapshot.IsManual || MirrorSdkStates.Convert(snapshot.State) != MirrorState.Filled ||
                    snapshot.MCSymbol != contract.Symbol && snapshot.BrokerSymbol != contract.Symbol)
                    throw new InvalidOperationException("Choose an externally created, fully filled close on this dated follower contract.");
                var history = journal.History;
                var prior = request.CloseHistory;
                if (prior == null || prior.Source || prior.PhysicalKey != request.BrokerKey || prior.Fingerprint != snapshot.PhysicalFingerprint ||
                    prior.Complete && prior.Failure == null && prior.Matches.Length == 0 && !history.IsCurrentMiss(prior))
                    request.CloseHistory = prior = history.Find(false, request.BrokerKey, snapshot.PhysicalFingerprint);
                if (!prior.Complete) return;
                if (prior.Failure != null) throw new InvalidOperationException("Cannot verify retired ownership. " + prior.Failure);
                if (prior.Matches.Length != 0)
                    throw new InvalidOperationException("This physical fill already belongs to a retired strategy trade.");
                var identity = new MirrorOrder { Instance = source.instance, Trade = request.Trade.Substring(source.instance.Length + 1),
                    Contract = contract.Key, Name = "operator-close", Revision = 1, Exit = true, Quantity = 1, Side = -1 };
                proof = new MirrorObservation { BrokerKey = request.BrokerKey, PhysicalFingerprint = snapshot.PhysicalFingerprint,
                    Terms = MirrorSdkTerms.ReadFollower(snapshot, identity, contract.Tick), Filled = snapshot.FilledContracts,
                    State = MirrorSdkStates.Convert(snapshot.State), AverageTicks = snapshot.ExecPrice / contract.Tick, AtUtc = snapshot.ObservedUtc };
            }
            catch (Exception ex) { error = ex.Message; }
            FinishRequest(requester, request, proof, error, this);
        }
#endif

        private static void FinishRequest(SignalObject owner, MirrorUiRequest request, MirrorObservation closeProof,
            string lookupError, MirrorHostRegistration lookupOwner = null, Action<string> newCopyIdentity = null,
            IDictionary<string, MirrorObservation> cancellations = null)
        {
            var result = new MirrorUiState();
            lock (Gate)
            {
                MirrorUiRequest current;
                if (!Requests.TryGetValue(owner, out current) || !ReferenceEquals(current, request)) return;
                Requests.TryRemove(owner, out current);
                MirrorHostRegistration registration = Instances.Values.SingleOrDefault(value => ReferenceEquals(value.owner, owner));
                try
                {
                    string selectedInstance;
                    MirrorRoute[] routes;
                    if (registration == null)
                    {
                        if (request.Action != MirrorUiAction.Read && request.Action != MirrorUiAction.Configure && request.Action != MirrorUiAction.NewCopyIdentity)
                            throw new InvalidOperationException("Recovery actions require a registered source and a reconciled installed-host baseline. Settings can be saved while Auto Trading is off.");
                        selectedInstance = AQMultiAccountRouting.ReadMirrorIdentity(owner, null);
                        string selection; FollowerSelection.TryRead(owner.PersistData, out selection);
                        if (Instances.ContainsKey(selectedInstance))
                        {
                            var pin = owner.GetType().GetProperty("MultiAccountInstanceId");
                            if (pin != null && !string.IsNullOrWhiteSpace((string)pin.GetValue(owner, null)))
                                throw new InvalidOperationException("Another study owns the selected MultiAccountInstanceId. Set a distinct strategy ID on the stopped copy.");
                            if (!owner.Environment.IsAutoTradingMode && newCopyIdentity != null) result.DuplicateInstance = selectedInstance;
                            if (request.Action != MirrorUiAction.NewCopyIdentity || !request.OperatorConfirmed ||
                                result.DuplicateInstance == null || request.DuplicateInstance != selectedInstance)
                                throw new InvalidOperationException("Another chart owns this strategy identity. Turn off Auto Trading on the copy to assign it a new identity.");
                            owner.PersistData = FollowerSelection.EnsureMirrorIdentity(null, selection);
                            selectedInstance = owner.PersistData.Split('\n')[1];
                            newCopyIdentity(selectedInstance);
                            result.DuplicateInstance = null;
                            result.Message = "Assigned a new strategy identity to this copy. Copy strategy ID into MultiAccountInstanceId on this stopped chart, then save the workspace.";
                        }
                        else if (request.Action == MirrorUiAction.NewCopyIdentity)
                            throw new InvalidOperationException("The other chart no longer owns this identity. Refresh before changing the copy.");
                        var followers = FollowerRoute.Parse(selection, null);
                        OpenState();
                        engine.ConfigureFollowers(selectedInstance, followers.Select(follower => follower.Key), new CorrectionPolicy());
                        var durableInput = owner.GetType().GetProperty("MultiAccountInstanceId");
                        if (result.Message == null && (durableInput == null || string.IsNullOrWhiteSpace((string)durableInput.GetValue(owner, null))))
                            result.Message = "Copy strategy ID into MultiAccountInstanceId on this stopped chart, then save the workspace before enabling mirroring.";
                        var selected = new HashSet<string>(followers.Select(follower => selectedInstance + "@" + follower.Key));
                        routes = engine.Routes.Where(route => selected.Contains(route.Key)).ToArray();
                    }
                    else
                    {
                        if (request.Action == MirrorUiAction.NewCopyIdentity)
                            throw new InvalidOperationException("This chart owns its current strategy identity.");
                        selectedInstance = registration.instance;
                        routes = engine.RoutesFor(selectedInstance).ToArray();
                    }
#if !AQ_ROUTING_TEST
                    result.ObservationOnly = registration == null || !registration.HasActiveCapture || !registration.TransmissionEnabled;
#endif
                    if (request.Action != MirrorUiAction.Read && request.Action != MirrorUiAction.NewCopyIdentity && !routes.Any(route => route.Key == request.Route))
                        throw new ArgumentException("Choose a route belonging to this strategy instance.");
                    if (request.Action == MirrorUiAction.Configure) engine.Configure(request.Route, request.Policy);
                    if (request.Action == MirrorUiAction.Recover)
                    {
                        if (engine.GetRoute(request.Route).Trades[request.Trade].JoinAtUtc != request.ObservedJoinAtUtc)
                            throw new InvalidOperationException("This trade has a newer recovery decision. Refresh before choosing again.");
                        engine.Recover(request.Route, request.Trade, request.Choice);
                    }
                    if (request.Action == MirrorUiAction.Resume)
                    {
                        if (registration.sourceCaptureFailed)
                            throw new InvalidOperationException("Restart the source study with its existing strategy identity before resuming this follower.");
#if !AQ_ROUTING_TEST
                        if (lookupError != null) throw new InvalidOperationException(lookupError);
                        if (lookupOwner == null || !lookupOwner.pumpRegistered || !lookupOwner.pumping || !lookupOwner.coverageEstablished ||
                            !lookupOwner.feed.CurrentForReview || request.LookupExpired || pumpElection.Owner != lookupOwner.pumpId)
                            throw new InvalidOperationException("Refresh this follower's current broker working orders before resuming.");
                        var destination = routes.Single(route => route.Key == request.Route).Destination;
                        if (followerPending.Any(order => order.Profile + "|" + order.Account == destination))
                            throw new InvalidOperationException("Wait for the pending OCO execution evidence or its reconciliation deadline before resuming this follower.");
#endif
                        engine.Resume(request.Route);
                    }
                    if (request.Action == MirrorUiAction.Detach) engine.DetachTrade(request.Route, request.Trade);
                    if (request.Action == MirrorUiAction.ReconcileCancelledEntries)
                    {
                        if (lookupError != null) throw new InvalidOperationException(lookupError);
#if !AQ_ROUTING_TEST
                        if (lookupOwner == null || !lookupOwner.pumpRegistered || !lookupOwner.pumping || !lookupOwner.coverageEstablished ||
                            !lookupOwner.feed.CurrentForReview || request.LookupExpired || registration.sourceActive ||
                            pumpElection.Owner != lookupOwner.pumpId)
                            throw new InvalidOperationException("Order coverage changed. Refresh the stopped strategy before reconciling cancelled entries.");
#endif
                        engine.ReconcileCancelledEntries(request.Route, request.Trade, request.RevisionChoice, cancellations, DateTime.UtcNow);
                        result.Message = "Verified cancellations recorded. The follower remains paused.";
                    }
                    if (request.Action == MirrorUiAction.AdoptRevision)
                    {
                        if (!request.OperatorConfirmed) throw new InvalidOperationException("Review the strategy revision before adopting.");
#if !AQ_ROUTING_TEST
                        var route = routes.Single(value => value.Key == request.Route);
                        if (!registration.sourceActive || registration.sourcePending.Count != 0 ||
                            followerPending.Any(order => order.Profile + "|" + order.Account == route.Destination))
                            throw new InvalidOperationException("Wait for the active strategy and its outstanding broker observations before adopting.");
#endif
                        engine.AdoptRevision(request.Route, request.Trade, request.RevisionChoice);
                    }
                    if (request.Action == MirrorUiAction.AttributeFollowerClose)
                    {
#if !AQ_ROUTING_TEST
                        if (lookupOwner != null && (request.LookupExpired || !lookupOwner.pumpRegistered || !lookupOwner.pumping ||
                            !lookupOwner.feed.CurrentForReview || !lookupOwner.coverageEstablished || pumpElection.Owner != lookupOwner.pumpId))
                            throw new InvalidOperationException("SDK observer changed during recovery. Refresh before allocating a close.");
#endif
                        if (lookupError != null) throw new InvalidOperationException(lookupError);
                        if (closeProof == null || !journal.History.IsCurrentMiss(request.CloseHistory) ||
                            request.CloseHistory.Source || request.CloseHistory.PhysicalKey != closeProof.BrokerKey ||
                            request.CloseHistory.Fingerprint != closeProof.PhysicalFingerprint)
                            throw new InvalidOperationException("Refresh and verify the physical fill and its retired ownership before allocation.");
                        closeProof.Sequence = engine.NextObservationSequence();
                        engine.AttributeFollowerClose(request.Route, request.Trade, closeProof, request.OperatorConfirmed);
                        result.Message = "Verified follower close allocated. No orders sent; copying remains isolated until explicitly resumed.";
                    }
                    if (request.Action == MirrorUiAction.Resolve)
                    {
                        if (!engine.Commands.Any(command => command.Id == request.Command && command.Route == request.Route))
                            throw new ArgumentException("Choose an unresolved command belonging to this route.");
                        engine.ResolveCommand(request.Command, request.BrokerKey, request.ProvenNotSent);
                    }
                    result.OrderStatuses = routes.ToDictionary(route => route.Key, route => route.OrderStatus);
                    DateTime refreshed = DateTime.UtcNow;
                    result.Routes = routes.Select(route => {
                        var summary = MirrorReplay.Header(route);
                        var corrections = route.Tickets.Values.Where(ticket => ticket.CorrectionCheck != null)
                            .GroupBy(ticket => ticket.Desired.TradeKey).ToDictionary(group => group.Key,
                                group => group.OrderByDescending(ticket => ticket.CorrectionCheck.CheckedUtcTicks).First());
                        foreach (var item in route.Trades)
                        {
                            var trade = item.Value.Copy();
                            summary.Trades.Add(item.Key, trade);
                            string correction = engine.CorrectionStatus(route, item.Value, refreshed);
                            MirrorTicket last;
                            if (corrections.TryGetValue(trade.Key, out last))
                            {
                                var check = last.CorrectionCheck;
                                string quote = string.Format(CultureInfo.InvariantCulture, "Last correction at {0:HH:mm:ss.fff} UTC: {1} {2} ticks",
                                    new DateTime(check.CheckedUtcTicks, DateTimeKind.Utc), last.Desired.Side > 0 ? "ask" : "bid",
                                    last.Desired.Side > 0 ? check.AskTicks : check.BidTicks);
                                if (check.SlippageTicks.HasValue) quote += string.Format(CultureInfo.InvariantCulture,
                                    ", average fill {0:0.###}, slippage {1:+0.###;-0.###;0} ticks", check.AverageFillTicks, check.SlippageTicks);
                                correction = correction == null ? quote : correction + " | " + quote;
                            }
                            if (correction != null) result.CorrectionStatuses.Add(trade, correction);
                            if (registration != null && !registration.sourceActive && route.Paused)
                            {
                                string review = MirrorEngine.CancellationReview(engine.CancellableRecoveryTickets(route, item.Value));
                                if (review.Length != 0) result.CancellationReviews.Add(trade, review);
                            }
                            if (trade.External)
                            {
                                string choice = engine.AdoptableRevision(route, item.Value);
                                if (choice != null) result.AdoptableRevisions.Add(trade, choice);
                            }
                        }
                        return summary;
                    }).ToArray();
                    result.Commands = engine.Commands.Where(command => result.OrderStatuses.ContainsKey(command.Route))
                        .Select(command => command.Copy()).ToArray();
                    result.ExportAudit = journal.CaptureAuditExporter(result.OrderStatuses.Keys);
                }
                catch (Exception ex) { result.Message = ex.Message; }
            }
            if (request.Reply != null) request.Reply(result);
        }

        public void Dispose()
        {
            SuspendPump();
            lock (Gate)
            {
                Instances.Remove(instance);
#if !AQ_ROUTING_TEST
                newSources.Remove(this);
#endif
                MirrorUiRequest removed;
                Requests.TryRemove(owner, out removed);
                CloseUnusedJournal();
            }
        }

        private static void OpenState()
        {
            if (engine != null) return;
            var opened = new MirrorJournal(System.IO.Path.Combine(StateDirectory, "orders.journal"));
            try { engine = new MirrorEngine(opened); journal = opened; }
            catch { opened.Dispose(); throw; }
        }

        private static string StateDirectory
        {
            get
            {
#if AQ_ROUTING_TEST
                if (string.IsNullOrEmpty(TestStateDirectory)) throw new InvalidOperationException("A host fixture requires an isolated journal directory.");
                return TestStateDirectory;
#else
                return System.IO.Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.LocalApplicationData), "AlphaQuest", "Mirroring");
#endif
            }
        }

        public static void ReleaseSettings(SignalObject owner)
        {
            lock (Gate)
            {
                MirrorUiRequest removed;
                if (owner != null) Requests.TryRemove(owner, out removed);
                CloseUnusedJournal();
            }
        }

        private static void CloseUnusedJournal()
        {
            if (Instances.Count != 0 || activePumps != 0 || journal == null) return;
            journal.Dispose(); journal = null; engine = null;
            lastStatusRefresh = DateTime.MinValue;
#if !AQ_ROUTING_TEST
            sourceIdentities = new MirrorSourceIdentityRegistry();
            sourceEntries.Clear();
            retainedNativePending.Clear(); nextRetainedReview = DateTime.MinValue;
            archivedSources = new MirrorArchivedObservations(true); archivedFollowers = new MirrorArchivedObservations(false);
            nextRetirement = DateTime.MinValue; lastRetentionSequence = -1;
            followerPending.Clear(); ocoPausedRoutes.Clear();
#endif
        }

        private static object Read(object value, string name)
        {
            PropertyInfo property = value.GetType().GetProperty(name);
            if (property != null) return property.GetValue(value, null);
            FieldInfo field = value.GetType().GetField(name);
            return field == null ? null : field.GetValue(value);
        }
    }
}
