#if AQ_INSTALLED_SDK_TEST
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Runtime.Serialization;
using AlphaQuest.Mirroring;
using ATCenterProxy.interop;
using PowerLanguage.Function;
using PowerLanguage.TradeManager;

internal static class SdkProgram
{
    private static int checks;
    private static void Check(bool condition, string message) { ++checks; if (!condition) throw new Exception(message); }
    private sealed class Profile : ITradingProfile
    {
        public string Name { get { return "Paper"; } }
        public string PluginName { get { return "Fixture"; } }
        public string[] ManualAccounts = new[] { "A", "B" };
        public ETM_ConnectionChanged State = ETM_ConnectionChanged.eTM_CC_Connected;
        public string[] Accounts { get { return ManualAccounts; } }
        public ETM_ConnectionChanged ConnectionState { get { return State; } }
        public string CurrentAccount { get; set; }
        private MCSymbolInfo currentSymbol;
        public bool IgnoreSymbolSelection;
        public MCSymbolInfo CurrentSymbol
        {
            get { return currentSymbol; }
            set { if (!IgnoreSymbolSelection) currentSymbol = value; }
        }
        public MTPA_ModifiableOrderFields ModifiableFields { get; set; }
        public event TRealtime RT;
        public event TConnection Connection;
        public OrderParams Last;
        public string SelectedAccount, SelectedContract;
        public int Calls, Modified, Cancelled;
        public int[] PartialOco;
        public int PlaceOrder(OrderParams order)
        { Last = order; SelectedAccount = CurrentAccount; SelectedContract = CurrentSymbol.data_feed; return ++Calls; }
        public int[] PlaceOCOOrders(MTPA_OCOGroupType group, params OrderParams[] orders)
        { if (PartialOco != null) return PartialOco; var ids = new List<int>(); foreach (var order in orders) ids.Add(PlaceOrder(order)); return ids.ToArray(); }
        public void ModifyOrder(int id, OrderParams order, MTPA_ModifiableOrderFields fields) { Last = order; Modified = id; SelectedAccount = CurrentAccount; }
        public void CancelOrder(int id) { Cancelled = id; SelectedAccount = CurrentAccount; }
        public void ExerciseDelegates()
        { if (RT != null) RT(1, 2); if (Connection != null) Connection(ConnectionState); }
        public void EmitQuote(double bid, double ask) { if (RT != null) RT(bid, ask); }
        public void EmitConnection(ETM_ConnectionChanged state) { if (Connection != null) Connection(state); }
    }
    private sealed class Manager : ITradeManager
    {
        public readonly Profile Profile = new Profile();
        public readonly Data Data = new Data();
        public ITradingProfile[] TradingProfiles { get { return new ITradingProfile[] { Profile }; } }
        public ITradingData TradingData { get { return Data; } }
        public Action OnProcess;
        public void ProcessEvents() {}
        public void ProcessEvents(TimeSpan maximum) { if (OnProcess != null) OnProcess(); }
    }
    private sealed class Data : ITradingData
    {
        public readonly Orders OrdersFixture = new Orders();
        public IAccounts Accounts { get { throw new NotSupportedException(); } }
        public IPositions Positions { get { throw new NotSupportedException(); } }
        public IOrders Orders { get { return OrdersFixture; } }
        public ILogs Logs { get { throw new NotSupportedException(); } }
    }
    private sealed class Orders : IOrders
    {
        private PowerLanguage.TradeManager.Order[] items;
        public int Reads;
        public Action OnRead;
        public PowerLanguage.TradeManager.Order[] Items
        {
            get { ++Reads; if (OnRead != null) OnRead(); return items; }
            set { items = value; }
        }
        public IListFilter<string> ProfileFltr { get { throw new NotSupportedException(); } }
        public IListFilter<string> AccountFltr { get { throw new NotSupportedException(); } }
        public IListFilter<string> SymbolFltr { get { throw new NotSupportedException(); } }
        public IListFilter<ETM_FilterOrdersStates> StatesFilter { get { throw new NotSupportedException(); } }
        public IDateTimeFilter IntervalFltr { get { throw new NotSupportedException(); } }
        public IListFilter<int> StrategyIDFltr { get { throw new NotSupportedException(); } }
        public bool UseMapping { get; set; }
        public event EventHandler StartChanging, FinishChanging, ReloadStarted, ReloadFinished, DeletedAll;
        public event TItemsChanged<PowerLanguage.TradeManager.Order> Added, Changed, Deleted;
        public int Subscribers { get { return Count(StartChanging) + Count(FinishChanging) + Count(ReloadStarted) + Count(ReloadFinished) + Count(DeletedAll) + Count(Added) + Count(Changed) + Count(Deleted); } }
        private static int Count(Delegate callback) { return callback == null ? 0 : callback.GetInvocationList().Length; }
        public Orders() { Items = new PowerLanguage.TradeManager.Order[0]; }
        public void SuspendFilterApply() {}
        public void ResumeFilterApply() {}
        public int CompareToByID(PowerLanguage.TradeManager.Order left, PowerLanguage.TradeManager.Order right) { throw new NotSupportedException(); }
        public void BeginReload() { if (ReloadStarted != null) ReloadStarted(this, EventArgs.Empty); }
        public void EndReload() { if (ReloadFinished != null) ReloadFinished(this, EventArgs.Empty); }
        public void Clear() { if (DeletedAll != null) DeletedAll(this, EventArgs.Empty); }
        public void ExerciseUnusedEvents()
        {
            if (StartChanging != null) StartChanging(this, EventArgs.Empty);
            if (FinishChanging != null) FinishChanging(this, EventArgs.Empty);
            if (Added != null) Added(Items); if (Changed != null) Changed(Items); if (Deleted != null) Deleted(Items);
        }
    }
    private static MirrorOrder Order()
    { return new MirrorOrder { Instance = "source", Trade = "1", Name = "stop", Contract = "MNQZ6", Side = 1, Quantity = 4,
        Revision = 1, Kind = MirrorKind.StopLimit, StopTicks = 108000, LimitTicks = 108004, Tif = "GTC" }; }

    private static void TypedObservedTerms()
    {
        var identity = Order(); identity.Tif = "PLATFORM"; identity.SourceTifPending = true;
        var observed = MirrorSdkTerms.ReadFields(ETM_OrderCategory.eTM_OC_StopLimit, ETM_OrderAction.eTM_OA_Buy,
            ETM_OrderType.eTM_OT_Entry, ETM_OrderTIF.eTM_TIF_GTC, 4, 27000, 27001, null, identity, .25);
        Check(observed.Tif == "GTC" && !observed.SourceTifPending && observed.StopTicks == 108000 && observed.LimitTicks == 108004,
            "Observed platform terms preserve accepted GTC and both exact stop-limit prices");
        var date = new DateTime(2026, 12, 4);
        var dated = MirrorSdkTerms.ReadFields(ETM_OrderCategory.eTM_OC_StopLimit, ETM_OrderAction.eTM_OA_Buy,
            ETM_OrderType.eTM_OT_Entry, ETM_OrderTIF.eTM_TIF_GTD, 4, 27000, 27001, date, identity, .25);
        Check(dated.Tif == "GTD" && dated.Expiry == date && !dated.SourceTifPending,
            "An accepted GTD stop-limit retains the observed broker expiry");
        foreach (DateTime? missing in new DateTime?[] { null, DateTime.MinValue })
        {
            bool rejected = false;
            try { MirrorSdkTerms.ReadFields(ETM_OrderCategory.eTM_OC_StopLimit, ETM_OrderAction.eTM_OA_Buy,
                ETM_OrderType.eTM_OT_Entry, ETM_OrderTIF.eTM_TIF_GTD, 4, 27000, 27001, missing, identity, .25); }
            catch (ArgumentException) { rejected = true; }
            Check(rejected, "A native GTD snapshot without a meaningful expiry cannot become accepted terms");
        }
        var manager = new Manager();
        int probes = 0;
        bool advertiseGtd = false;
        var broker = new MirrorSdkBroker(manager, (destination, order) => new MCSymbolInfo { data_feed = order.Contract },
            (destination, order) => .25, (profile, category) => {
                Check(profile == "Paper" && category == MTPA_OrdrCtgry.eMTPA_OC_StopLimit && manager.Profile.CurrentAccount == "A" &&
                    manager.Profile.CurrentSymbol.data_feed == dated.Contract, "The GTD capability read uses the selected destination and order category");
                ++probes;
                return new[] { (int)(advertiseGtd ? MTPA_OrdrTimeInForce.eMTPA_TIF_GTD : MTPA_OrdrTimeInForce.eMTPA_TIF_GTC) };
            });
        string reason;
        Check(broker.Supports("Paper|A", observed, out reason) && probes == 0,
            "Ordinary supported order paths do not invoke the native GTD reader");
        Check(!broker.Supports("Paper|A", dated, out reason) && reason.Contains("GTD") && manager.Profile.Calls == 0,
            "A follower without advertised GTD is refused before the routed SDK call");
        advertiseGtd = true;
        Check(broker.Supports("Paper|A", dated, out reason) && reason == null && probes == 2 && manager.Profile.Calls == 0,
            "A follower advertising GTD for the exact order category passes the routed preflight");
        string physical = broker.Place("Paper|A", dated);
        Check(manager.Profile.Last.tif == MTPA_OrdrTimeInForce.eMTPA_TIF_GTD && manager.Profile.Last.gtd == date &&
            manager.Profile.Last.stop_price == 27000 && manager.Profile.Last.limit_price == 27001,
            "The GTD date and both prices reach the installed follower SDK parameters together");
        var later = dated.Copy(); later.Expiry = date.AddDays(1);
        manager.Profile.ModifiableFields = MTPA_ModifiableOrderFields.eMTPA_MOF_Price;
        Check(!broker.CanModify("Paper|A", physical, later), "A changed expiry requires the profile's TIF modification capability");
        manager.Profile.ModifiableFields = MTPA_ModifiableOrderFields.eMTPA_MOF_TimeInForce;
        Check(broker.CanModify("Paper|A", physical, later), "The installed SDK flags allow an expiry amendment only when advertised");
        var edited = MirrorSdkTerms.ReadFields(ETM_OrderCategory.eTM_OC_Limit, ETM_OrderAction.eTM_OA_Sell,
            ETM_OrderType.eTM_OT_Exit, ETM_OrderTIF.eTM_TIF_DAY, 2, null, 27002, null, identity, .25);
        Check(edited.Kind == MirrorKind.Limit && edited.Side == -1 && edited.Exit && edited.Quantity == 2 && edited.StopTicks == 0,
            "SDK category/action/role edits cannot inherit the original authored terms and evade attribution checks");
        foreach (double? invalid in new double?[] { null, double.NaN, double.PositiveInfinity, 27000.1 })
        {
            bool rejected = false;
            try { MirrorSdkTerms.ReadFields(ETM_OrderCategory.eTM_OC_Stop, ETM_OrderAction.eTM_OA_Buy,
                ETM_OrderType.eTM_OT_Entry, ETM_OrderTIF.eTM_TIF_GTC, 1, invalid, null, null, identity, .25); }
            catch (ArgumentException) { rejected = true; }
            Check(rejected, "Invalid observed prices cannot be silently rounded into an authored revision");
        }
        bool unknownTif = false;
        try { MirrorSdkTerms.ReadFields(ETM_OrderCategory.eTM_OC_Market, ETM_OrderAction.eTM_OA_Buy,
            ETM_OrderType.eTM_OT_Entry, ETM_OrderTIF.eTM_TIF_UNSPECIFIED, 1, null, null, null, identity, .25); }
        catch (InvalidOperationException) { unknownTif = true; }
        Check(unknownTif, "Unresolved native TIF is never silently replaced with DAY");
        var exit = identity.Copy(); exit.Exit = true;
        var mapped = MirrorSdkTerms.ReadFields(ETM_OrderCategory.eTM_OC_Market, ETM_OrderAction.eTM_OA_Sell,
            ETM_OrderType.eTM_OT_Entry, ETM_OrderTIF.eTM_TIF_GTC, 4, null, null, null, exit, .25, true);
        Check(mapped.Exit && mapped.Side == -1 && mapped.Quantity == 4,
            "A physically mapped SDK follower transaction retains its strategy-trade exit allocation despite the manual-entry display role");
        Check(!MirrorSdkTerms.ReadFields(ETM_OrderCategory.eTM_OC_Market, ETM_OrderAction.eTM_OA_Sell,
            ETM_OrderType.eTM_OT_Entry, ETM_OrderTIF.eTM_TIF_GTC, 4, null, null, null, exit, .25).Exit,
            "Source-role observations still use actual platform provenance and cannot inherit the follower's ledger-role override");
    }

    private static void PinnedQuoteSession()
    {
        var manager = new Manager(); DateTime now = DateTime.UtcNow;
        var symbol = new MCSymbolInfo { data_feed = "Fixture", symbol = new MTPA_MCSymbolInfo2 { SymbolName = "MNQZ6", SymbolExchange = "CME" } };
        using (var quotes = new MirrorSdkQuoteSession(manager, "Paper", symbol, .25, () => now))
        {
            manager.OnProcess = () => manager.Profile.EmitQuote(27000, 27000.25);
            quotes.Pump(); Check(quotes.Latest == null, "Startup quote drain cannot manufacture a fresh quote");
            now = now.AddMilliseconds(50); quotes.Pump();
            Check(quotes.Latest.BidTicks == 108000 && quotes.Latest.AskTicks == 108001 && quotes.Latest.AtUtc == now,
                "Installed SDK bid/ask argument order and actual-contract tick conversion are preserved");
            manager.OnProcess = () => { now = now.AddSeconds(2); manager.Profile.EmitQuote(27010, 27010.25); };
            now = now.AddMilliseconds(50); quotes.Pump();
            Check(quotes.Latest == null, "A stalled SDK call cannot renew a buffered quote's freshness");
            manager.OnProcess = () => manager.Profile.EmitQuote(27000, 27000.25);
            now = now.AddMilliseconds(50); quotes.Pump();
            Check(quotes.Latest == null, "The first drain after a stalled quote call cannot provide a correction price");
            now = now.AddMilliseconds(50); quotes.Pump();
            Check(quotes.Latest != null, "Regular quote delivery resumes after the stalled batch is drained");
            manager.Profile.EmitQuote(27020, 27020.25);
            Check(quotes.Latest.AskTicks == 108001, "An event outside the scoped SDK call cannot change the last validated quote");
            now = now.AddSeconds(2); quotes.Pump(); Check(quotes.Latest == null, "A stalled owner discards the first queued quote batch");
            now = now.AddMilliseconds(50); quotes.Pump();
            manager.Profile.EmitConnection(ETM_ConnectionChanged.eTM_CC_Disconnected);
            Check(quotes.Latest == null, "Disconnect invalidates the last quote immediately");
            manager.OnProcess = () => manager.Profile.EmitQuote(27001, 27000);
            now = now.AddMilliseconds(50); quotes.Pump(); Check(quotes.Latest == null, "Crossed quotes cannot support correction admission");
            manager.Profile.CurrentSymbol = new MCSymbolInfo { data_feed = "Fixture", symbol = new MTPA_MCSymbolInfo2 { SymbolName = "NQZ6", SymbolExchange = "CME" } };
            bool rejected = false; try { quotes.Pump(); } catch (InvalidOperationException) { rejected = true; }
            Check(rejected && quotes.Latest == null, "A changed quote contract is rejected rather than relabelled");
        }
    }

    private static void QuoteContractChangesDuringPriceRead()
    {
        foreach (string mode in new[] { "event", "sampled-warm", "sampled-cold" })
        {
            bool sampled = mode != "event";
            bool cold = mode == "sampled-cold";
            var manager = new Manager();
            var now = DateTime.UtcNow;
            var symbol = new MCSymbolInfo { data_feed = "Fixture", symbol = new MTPA_MCSymbolInfo2 {
                SymbolName = "MNQZ6", SymbolRoot = "MNQ", SymbolExchange = "CME",
                SymbolExpiry = new DateTime(2026, 12, 18) } };
            var changed = symbol;
            if (sampled) changed.symbol.SymbolRoot = "NQ";
            else { changed.symbol.SymbolName = "MNQH7"; changed.symbol.SymbolExpiry = new DateTime(2027, 3, 19); }
            double bid = 27000;
            bool drift = false;
            MirrorSdkQuoteSession.ReadPrices read = delegate(out double b, out double a) {
                if (drift) manager.Profile.CurrentSymbol = changed;
                b = bid; a = bid + .25; return true;
            };
            if (!sampled) manager.OnProcess = () => {
                if (drift) manager.Profile.CurrentSymbol = changed;
                manager.Profile.EmitQuote(bid, bid + .25);
            };
            using (var quotes = new MirrorSdkQuoteSession(manager, "Paper", symbol, .25, () => now, null, sampled ? read : null))
            {
                if (!cold)
                {
                    quotes.Pump();
                    bid += .25; now = now.AddMilliseconds(50); quotes.Pump();
                    Check(quotes.Latest != null, "The control must establish a usable quote on the original pinned contract");
                }
                drift = true;
                bid += .25; now = now.AddMilliseconds(50);
                bool rejected = false;
                try { quotes.Pump(); } catch (InvalidOperationException) { rejected = true; }
                Check(rejected && quotes.Latest == null,
                    "Quote publication must reject a contract change during the SDK price read");
                if (cold)
                {
                    manager.Profile.CurrentSymbol = symbol;
                    drift = false;
                    bid += .25; now = now.AddMilliseconds(50); quotes.Pump();
                    Check(quotes.Latest == null, "A rejected first sample must leave no freshness state to borrow");
                    bid += .25; now = now.AddMilliseconds(50); quotes.Pump();
                    Check(quotes.Latest != null, "The restored contract establishes its own fresh two-sided price");
                }
            }
        }
    }

    private static void SampledPaperQuote()
    {
        var manager = new Manager();
        var first = DateTime.UtcNow;
        var now = first;
        var symbol = new MCSymbolInfo { data_feed = "Fixture", symbol = new MTPA_MCSymbolInfo2 { SymbolName = "MNQZ6", SymbolExchange = "CME" } };
        double bid = 100, ask = 100.50;
        bool coherent = true; int reads = 0;
        MirrorSdkQuoteSession.ReadPrices prices = delegate(out double b, out double a) { ++reads; b = bid; a = ask; return coherent; };
        using (var quotes = new MirrorSdkQuoteSession(manager, "Paper", symbol, .25, () => now, null, prices))
        {
            quotes.Pump(false);
            Check(reads == 0 && quotes.Latest == null, "A prewarmed balanced profile performs no native price reads");
            quotes.Pump();
            now = now.AddMilliseconds(50); quotes.Pump();
            Check(quotes.Latest == null, "Repeated cached prices do not establish freshness");
            bid += .25; now = now.AddMilliseconds(50); quotes.Pump();
            Check(quotes.Latest == null, "One changing side cannot refresh both quotes");
            ask += .25; now = now.AddMilliseconds(50); quotes.Pump();
            Check(quotes.Latest != null && quotes.Latest.AtUtc == first.AddMilliseconds(50) &&
                quotes.Latest.AskTicks == 403 && quotes.Latest.BidTicks == 401, "Each sampled side needs an independently bounded change");
            now = now.AddMilliseconds(50); quotes.Pump();
            Check(quotes.Latest.AtUtc == first.AddMilliseconds(50), "Repeated reads preserve the original freshness bound");
            coherent = false; now = now.AddMilliseconds(50); quotes.Pump();
            Check(quotes.Latest == null, "Inconsistent consecutive native reads invalidate the quote");
            coherent = true; now = now.AddMilliseconds(50); quotes.Pump();
            now = now.AddSeconds(1); bid += .25; ask += .25; quotes.Pump();
            Check(quotes.Latest == null, "A price change across a polling gap is ineligible");
            now = now.AddMilliseconds(50); bid += .25; ask += .25; quotes.Pump();
            Check(quotes.Latest != null, "Fresh sampled prices resume after establishing a new baseline");
            int before = reads;
            now = now.AddMilliseconds(50); quotes.Pump(false);
            Check(reads == before && quotes.Latest == null, "A settled difference retires sampled prices without polling the broker");
            manager.OnProcess = () => manager.Profile.CurrentSymbol = new MCSymbolInfo();
            now = now.AddMilliseconds(50); bool rejected = false;
            try { quotes.Pump(); } catch (InvalidOperationException) { rejected = true; }
            Check(rejected && quotes.Latest == null, "A contract change during the drain invalidates the sampled pair");
        }
    }

    private static void SourceAndManualAccountAvailability()
    {
        var profile = new Profile { ManualAccounts = new[] { "A" } };
        var snapshot = MirrorSdkProfileSnapshot.Capture(new ITradingProfile[] { profile });
        Check(snapshot.SourceConnected("Paper") && !snapshot.FollowerAvailable("Paper", "Leader"),
            "A connected strategy primary need not appear in the separate manual-trading account catalogue");
        Check(snapshot.FollowerAvailable("Paper", "A") && !snapshot.FollowerAvailable("Paper", "B"),
            "SDK follower submissions still require the exact destination in the manual-trading account catalogue");
        profile.ManualAccounts[0] = "B";
        Check(snapshot.FollowerAvailable("Paper", "A") && !snapshot.FollowerAvailable("Paper", "B"),
            "A profile-account refresh cannot mutate an already captured admission snapshot");
        profile.ManualAccounts = null;
        var empty = MirrorSdkProfileSnapshot.Capture(new ITradingProfile[] { profile });
        Check(empty.SourceConnected("Paper") && !empty.FollowerAvailable("Paper", "A"),
            "An unavailable manual account catalogue blocks follower dispatch without inventing a source disconnect");
        profile.State = ETM_ConnectionChanged.eTM_CC_Disconnected;
        var disconnected = MirrorSdkProfileSnapshot.Capture(new ITradingProfile[] { profile });
        Check(!disconnected.SourceConnected("Paper") && !disconnected.FollowerAvailable("Paper", "A"),
            "A disconnected source profile and follower remain unavailable");
        Check(!snapshot.SourceConnected("Other") && !snapshot.FollowerAvailable("Other", "A"),
            "Another connected profile cannot satisfy the source or follower identity");
    }

    private static void Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--native-chart-basis")
        { HostNativeChartPriceBasis(); Console.WriteLine("Native chart price basis checks passed " + checks); return; }
        if (args.Length == 1 && args[0] == "--mapped-native-after-close")
        { HostMappedNativeAmendmentAfterClose(); Console.WriteLine("Mapped native after-close checks passed " + checks); return; }
        if (args.Length == 2 && args[0] == "--replay-stopped-native")
        { ReplayStoppedNative(args[1]); return; }
        if (args.SequenceEqual(new[] { "--profile-observations" })) { HostSourceBatches(true); return; }
        if (args.Length != 0) throw new ArgumentException("Unknown SDK fixture arguments.");
        SourceAndManualAccountAvailability();
        PinnedQuoteSession();
        QuoteContractChangesDuringPriceRead();
        SampledPaperQuote();
        TypedObservedTerms();
        CorrectionRechecksAfterNativeSelection();
        FollowerContractSelectionMismatchIsolated();
        HostManualActionIsolation();
        HostManualCloseWithSharedAccounts();
        HostSourceBatches();
        HostFollowerAndBaseline();
        HostDeselectedAccountActivity();
        HostStoppedSourceFollower();
        HostOperatorCloseOnMonitor();
        HostSettlementAndLateFill();
        HostSettlementAndLateFill(true);
        HostStoppedSourceLeader();
        HostStoppedSourceNativeExit();
        HostAuthoredInboxAndNative();
        ColdCombinedSourceHistory();
        HostCombinedReversalNativeTarget();
        HostNativeCancelledBeforeAttribution();
        HostMappedNativeAmendmentAfterClose();
        HostNativeChartPriceBasis();
        HostFollowerOcoOrdering();
        HostFollowerOcoOrdering(true);
        HostFollowerExpiryMismatch(false);
        HostFollowerExpiryMismatch(true);
        HostAmendmentAfterPartialFollowerFill();
        Check(MirrorSdkStates.Convert(ETM_OrderState.eTM_OS_Submitted) == MirrorState.Working &&
            MirrorSdkStates.Convert(ETM_OrderState.eTM_OS_PartiallyFilled) == MirrorState.Working, "Only qualified accepted states are working");
        foreach (var state in new[] { ETM_OrderState.eTM_OS_PreSubmitted, ETM_OrderState.eTM_OS_PreChanged,
            ETM_OrderState.eTM_OS_PreCancelled, ETM_OrderState.eTM_OS_Sent })
            Check(MirrorSdkStates.Convert(state) == MirrorState.Pending, "Pre-acknowledgement state cannot admit a follower revision: " + state);
        Check(MirrorSdkStates.Convert(ETM_OrderState.eTM_OS_Saved) == MirrorState.Unknown,
            "Saved broker state is unresolved, not proof of cancellation or acknowledgement");
        Check(MirrorSdkStates.Convert(ETM_OrderState.eTM_OS_Filled) == MirrorState.Filled &&
            MirrorSdkStates.Convert(ETM_OrderState.eTM_OS_Cancelled) == MirrorState.Cancelled &&
            MirrorSdkStates.Convert(ETM_OrderState.eTM_OS_Rejected) == MirrorState.Rejected &&
            MirrorSdkStates.Convert(ETM_OrderState.eTM_OS_Ignored) == MirrorState.Rejected, "Explicit native terminal states retain their meanings");
        var manager = new Manager();
        var broker = new MirrorSdkBroker(manager, (destination, order) => new MCSymbolInfo { data_feed = order.Contract },
            (destination, order) => 0.25);
        var orderA = Order();
        string reason;
        Check(broker.Supports("Paper|A", orderA, out reason), "Installed SDK supports the requested stop-limit definition");
        string a = broker.Place("Paper|A", orderA);
        Check(manager.Profile.SelectedAccount == "A" && manager.Profile.SelectedContract == "MNQZ6", "Account and contract selected before submission");
        Check(manager.Profile.Last.category == MTPA_OrdrCtgry.eMTPA_OC_StopLimit && manager.Profile.Last.stop_price == 27000 &&
            manager.Profile.Last.limit_price == 27001 && manager.Profile.Last.tif == MTPA_OrdrTimeInForce.eMTPA_TIF_GTC,
            "Exact prices, order type and TIF reach the installed SDK structure");
        var orderB = Order(); orderB.Quantity = 2;
        string b = broker.Place("Paper|B", orderB);
        Check(manager.Profile.SelectedAccount == "B", "A second follower selects its own account on the shared profile");
        manager.Profile.ModifiableFields = MTPA_ModifiableOrderFields.eMTPA_MOF_Quantity | MTPA_ModifiableOrderFields.eMTPA_MOF_Price;
        var changed = orderA.Copy(); changed.Quantity = 5; changed.StopTicks = 108001;
        Check(broker.CanModify("Paper|A", a, changed), "Modification capability uses the actual SDK flags");
        broker.Modify("Paper|A", a, changed);
        Check(manager.Profile.Modified == 1 && manager.Profile.SelectedAccount == "A" && manager.Profile.Last.contracts == 5,
            "The mapped order and account receive the modification");
        broker.Cancel("Paper|B", b);
        Check(manager.Profile.Cancelled == 2 && manager.Profile.SelectedAccount == "B", "Cancellation is scoped to the mapped follower");
        bool crossAccount = false;
        try { broker.Cancel("Paper|A", b); } catch (ArgumentException) { crossAccount = true; }
        Check(crossAccount, "A foreign account's order cannot be canceled");
        manager.Profile.ModifiableFields = 0;
        Check(!broker.CanModify("Paper|A", a, orderA), "Unsupported modification flags are reported to the replacement reducer");
        var replacement = orderA.Copy(); replacement.Quantity = 6; replacement.StopTicks = 108002;
        string replacementKey = broker.Place("Paper|A", replacement);
        Check(broker.CanModify("Paper|A", replacementKey, replacement),
            "Replacement capability compares its exact physical order, not an earlier order sharing the logical name");
        var wrongIdentity = replacement.Copy(); wrongIdentity.Name = "unrelated";
        Check(!broker.CanModify("Paper|A", replacementKey, wrongIdentity), "A physical ID cannot authorize modification of a different logical order");
        bool wrongModify = false;
        try { broker.Modify("Paper|A", replacementKey, wrongIdentity); } catch (InvalidOperationException) { wrongModify = true; }
        Check(wrongModify && manager.Profile.Modified == 1, "Direct modification rejects a wrong identity before calling the broker");
        bool foreignModify = false;
        try { broker.CanModify("Paper|B", replacementKey, replacement); } catch (ArgumentException) { foreignModify = true; }
        Check(foreignModify, "Modification capability cannot borrow another account's physical identity");
        manager.Profile.ExerciseDelegates();
        manager.Profile.PartialOco = new[] { 81, 0, 81 };
        bool retained = false;
        try { broker.PlaceOco("Paper|A", new[] { orderA, orderB }, false); }
        catch (MirrorSubmissionUncertainException ex) { retained = ex.CandidateKeys.Length == 1 && ex.CandidateKeys[0] == "Paper|A|81"; }
        Check(retained, "An ambiguous SDK OCO result retains valid local IDs without guessing their legs");
        int guardedCalls = 0;
        Func<bool> decline = () => {
            Check(manager.Profile.CurrentAccount == "A" && manager.Profile.CurrentSymbol.data_feed == replacement.Contract,
                "Authorization sees the final selected follower account and contract.");
            ++guardedCalls;
            return false;
        };
        string[] withheld;
        Check(!broker.TryPlaceOco("Paper|A", new[] { orderA, orderB }, false, decline, out withheld) && withheld == null,
            "The SDK must withhold the whole OCO when authorization changes during preparation.");
        Check(!broker.TryModify("Paper|A", replacementKey, replacement, decline) && manager.Profile.Modified == 1 &&
            !broker.TryCancel("Paper|A", replacementKey, decline) && manager.Profile.Cancelled == 2 && guardedCalls == 3,
            "A declined SDK amendment or cancellation leaves the mapped order untouched.");
        var source = manager.Data.OrdersFixture;
        var feed = new MirrorSdkFeed(manager);
        MirrorSdkOrder[] snapshot; long token;
        Check(feed.NeedsSnapshot && source.Subscribers == 6, "A new SDK consumer requires a baseline and subscribes to reload completion");
        Check(feed.TrySnapshot(out snapshot, out token) && snapshot.Length == 0 && token != 0, "An empty but complete collection is a valid baseline");
        source.BeginReload();
        Check(!feed.AcknowledgeSnapshot(token) && !feed.TrySnapshot(out snapshot, out token), "A reload invalidates a previously offered token and blocks snapshots until finished");
        source.EndReload();
        Check(feed.NeedsSnapshot, "Reload completion alone cannot restore event coverage");
        Check(feed.TrySnapshot(out snapshot, out token) && feed.AcknowledgeSnapshot(token) && !feed.NeedsSnapshot,
            "Only explicit reconciliation accepts a completed collection baseline");
        Check(!feed.AcknowledgeSnapshot(token), "Baseline acknowledgement is single-use");
        source.Clear();
        Check(feed.NeedsSnapshot && feed.TrySnapshot(out snapshot, out token), "Deleted-all requires another baseline");
        source.Items = new PowerLanguage.TradeManager.Order[8193];
        Check(!feed.TrySnapshot(out snapshot, out token), "An oversized collection is never accepted as a complete snapshot");
        source.Items = new PowerLanguage.TradeManager.Order[0];
        Check(feed.TrySnapshot(out snapshot, out token), "A bounded collection can be re-offered after overflow");
        source.Clear();
        Check(!feed.AcknowledgeSnapshot(token), "Another invalidation rejects the stale offered revision");
        feed.Dispose();
        Check(source.Subscribers == 0, "Disposal unsubscribes every SDK callback");
        using (var coordinatorFeed = new MirrorSdkFeed(manager, false, false))
        {
            source.OnRead = source.Clear;
            Check(!coordinatorFeed.TrySnapshot(out snapshot, out token) && token == 0 && coordinatorFeed.NeedsSnapshot,
                "A native invalidation while enumerating broker orders cannot produce a baseline token");
            source.OnRead = null;
            int reads = source.Reads;
            Check(coordinatorFeed.Pump().Length == 0 && source.Reads == reads && coordinatorFeed.NeedsSnapshot,
                "The coordinator waits for its verified complete scope before first reading broker order history");
            Check(coordinatorFeed.TrySnapshot(out snapshot, out token) && coordinatorFeed.AcknowledgeSnapshot(token) &&
                source.Reads == reads + 1, "Initial coordinator reconciliation takes one physical collection snapshot");
            coordinatorFeed.RequireSnapshot();
            var changes = (Queue<MirrorSdkOrder>)typeof(MirrorSdkFeed).GetField("changes",
                BindingFlags.Instance | BindingFlags.NonPublic).GetValue(coordinatorFeed);
            var old = SourceSnapshot("old", false, 108, ETM_OrderState.eTM_OS_Submitted, DateTime.UtcNow);
            var fill = SourceSnapshot("fill", false, 108, ETM_OrderState.eTM_OS_Filled, DateTime.UtcNow);
            changes.Enqueue(old);
            Check(coordinatorFeed.TrySnapshot(out snapshot, out token), "A snapshot covers already queued order changes");
            long firstOffer = token;
            Check(coordinatorFeed.TrySnapshot(out snapshot, out token) && token != firstOffer &&
                !coordinatorFeed.AcknowledgeSnapshot(firstOffer), "Only the latest concrete snapshot may be acknowledged");
            changes.Enqueue(fill);
            Check(coordinatorFeed.AcknowledgeSnapshot(token) && coordinatorFeed.Pump().SequenceEqual(new[] { fill }),
                "A fill delivered after the snapshot is preserved when older covered notifications are removed");

            var accounts = new[] { "Lead", "A", "A" };
            var cancelled = accounts.Select((account, index) => {
                var row = FormatterServices.GetUninitializedObject(typeof(PowerLanguage.TradeManager.Order));
                Set(row, "<Profile>k__BackingField", "Paper"); Set(row, "<Account>k__BackingField", account);
                Set(row, "<OrderID>k__BackingField", 306 + index);
                Set(row, "<State>k__BackingField", ETM_OrderState.eTM_OS_Cancelled);
                return (PowerLanguage.TradeManager.Order)row;
            }).ToArray();
            source.Items = cancelled;
            var primary = new HashSet<string> { "Paper|Lead" };
            var follower = new HashSet<string> { "Paper|A" };
            var reviewed = new HashSet<string> { "Paper|Lead|306", "Paper|A|307" };
            var normalReview = coordinatorFeed.ReviewOrders(follower, primary);
            var cancellationReview = coordinatorFeed.ReviewOrders(follower, primary, reviewed);
            Check(normalReview.Length == 0 && cancellationReview.Select(row => row.OrderID).OrderBy(id => id).SequenceEqual(new[] { 306, 307 }),
                "Cancellation review includes the named settled leader and follower while skipping unrelated terminal orders");
            source.Items = new[] { cancelled[0], cancelled[1], cancelled[1] };
            Check(coordinatorFeed.ReviewOrders(follower, primary, reviewed).Count(row => row.OrderID == 307) == 2,
                "Two terminal records for one mapped order remain visible to the cancellation review");
            source.OnRead = source.Clear;
            bool staleReview = false;
            try { coordinatorFeed.ReviewOrders(follower, primary, reviewed); }
            catch (InvalidOperationException) { staleReview = true; }
            Check(staleReview && coordinatorFeed.NeedsSnapshot, "An SDK reload invalidates the cancellation review before it can reach the ledger");
            source.OnRead = null;
            source.Items = new PowerLanguage.TradeManager.Order[0];
        }
        using (var observer = new MirrorSdkFeed(manager))
        {
            int reads = source.Reads;
            observer.Pump();
            Check(source.Reads == reads + 1, "Independent SDK observers still capture initial broker orders");
        }
        Console.WriteLine("Installed SDK adapter checks passed " + checks + ". Profiles are fixtures. No live trading objects or orders were created.");
    }

    private sealed class FixtureJournal : IMirrorJournal
    {
        private readonly List<string> records = new List<string>();
        public long DurableThrough { get { return records.Count; } }
        public string Failure { get { return null; } }
        public long Append(string record) { records.Add(record); return records.Count; }
        public IEnumerable<string> Replay() { return records.ToArray(); }
        public void Dispose() { }
    }

    private static void CorrectionRechecksAfterNativeSelection()
    {
        foreach (bool expire in new[] { true, false })
        {
            var started = new DateTime(2026, 12, 3, 14, 0, 0, DateTimeKind.Utc);
            var clock = started;
            var engine = new MirrorEngine(new FixtureJournal());
            var order = Order();
            order.Kind = MirrorKind.Market; order.StopTicks = order.LimitTicks = 0;
            var route = engine.Register(order.Instance, "Paper|A", new CorrectionPolicy { MaximumAgeMs = 250,
                QuoteAgeMs = 200, MaximumDeviationTicks = 2 });
            engine.CommitFrame(order.Instance, new[] { order }, started);
            engine.ObserveLeader(new MirrorObservation { Terms = order, BrokerKey = "Paper|Lead|1", Filled = 4,
                AverageTicks = 108000, State = MirrorState.Filled, Sequence = 1, AtUtc = started });
            engine.Connection(route.Destination, false);
            engine.Connection(route.Destination, true);
            engine.Recover(route.Key, order.TradeKey, RecoveryChoice.Join, started);
            engine.Quote("Paper", order.Contract, new MirrorQuote { BidTicks = 108000, AskTicks = 108001, AtUtc = clock });
            var manager = new Manager();
            int selections = 0;
            var broker = new MirrorSdkBroker(manager, (destination, terms) => {
                ++selections;
                clock = started.AddMilliseconds(expire ? 251 : selections);
                engine.Quote("Paper", order.Contract, new MirrorQuote { BidTicks = 108000,
                    AskTicks = !expire && selections == 1 ? 108003 : 108001, AtUtc = clock });
                return new MCSymbolInfo { data_feed = terms.Contract };
            }, (destination, terms) => .25);
            var dispatcher = new MirrorDispatcher(engine, broker, clock: () => clock);
            dispatcher.Pump(clock);
            Check(selections == 1 && manager.Profile.Calls == 0,
                "A correction must recheck its deadline and executable price after SDK selection before PlaceOrder.");
            var unsent = engine.Commands.Single();
            Check(!unsent.Taken && !route.Paused && route.Tickets[unsent.OrderKey].CorrectionCheck == null,
                "A correction declined before native placement is deferred without a submission audit or an uncertain route.");
            if (expire)
            {
                dispatcher.Pump(clock); dispatcher.Pump(clock);
                Check(route.Trades[order.TradeKey].AwaitingJoin && manager.Profile.Calls == 0,
                    "Expiry during selection must restore explicit missed-trade consent.");
            }
            else
            {
                engine.Quote("Paper", order.Contract, new MirrorQuote { BidTicks = 108000, AskTicks = 108001, AtUtc = clock });
                Check(dispatcher.Pump(clock) == 1 && manager.Profile.Calls == 1 && selections == 2,
                    "An unexpired approval can submit once when the selected follower price returns within bounds.");
                var check = route.Tickets[unsent.OrderKey].CorrectionCheck;
                Check(check.CheckedUtcTicks == clock.Ticks && check.QuoteUtcTicks == clock.Ticks && check.AskTicks == 108001,
                    "The audit retains the time and price checked after native selection.");
            }
        }
    }

    private static void FollowerContractSelectionMismatchIsolated()
    {
        var clock = new DateTime(2026, 12, 3, 14, 0, 0, DateTimeKind.Utc);
        var engine = new MirrorEngine(new FixtureJournal());
        var order = Order();
        var affected = engine.Register(order.Instance, "Paper|A", new CorrectionPolicy());
        var healthy = engine.Register(order.Instance, "Paper|B", new CorrectionPolicy());
        var manager = new Manager();
        var requested = new MCSymbolInfo { data_feed = "Rithmic", symbol = new MTPA_MCSymbolInfo2 {
            SymbolName = "MNQZ6", SymbolRoot = "MNQ", SymbolExchange = "CME",
            SymbolCategory = MTPA_MCSymbolCategories.eMTPA_MCSC_FUTURE, SymbolExpiry = new DateTime(2026, 12, 18) } };
        var stale = requested; stale.symbol.SymbolName = "MNQH7"; stale.symbol.SymbolExpiry = new DateTime(2027, 3, 19);
        var broker = new MirrorSdkBroker(manager, (destination, terms) => {
            manager.Profile.IgnoreSymbolSelection = false;
            if (destination == affected.Destination) manager.Profile.CurrentSymbol = stale;
            manager.Profile.IgnoreSymbolSelection = destination == affected.Destination;
            return requested;
        }, (destination, terms) => .25);
        engine.CommitFrame(order.Instance, new[] { order }, clock);
        engine.ObserveLeader(new MirrorObservation { Terms = order, BrokerKey = "Paper|Lead|1", Filled = 0,
            State = MirrorState.Working, Sequence = 1, AtUtc = clock });
        var dispatcher = new MirrorDispatcher(engine, broker, clock: () => clock);
        Check(dispatcher.Pump(clock) == 1 && manager.Profile.Calls == 1 && manager.Profile.SelectedAccount == "B",
            "A stale selected native contract must never receive a follower order, while the healthy account can continue.");
        Check(affected.Paused && affected.Reason.Contains("Follower contract selection") && !healthy.Paused,
            "A contract readback mismatch isolates the affected follower only.");
    }

    private static void Set(object target, string name, object value)
    {
        target.GetType().GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).SetValue(target, value);
    }
    private static MirrorSdkOrder SourceSnapshot(string wire, bool manual, int id, ETM_OrderState state, DateTime generated)
    {
        // Only immutable transport records are fabricated. No vendor Order,
        // TradeManager, SignalObject, COM consumer or broker call is constructed.
        var value = (MirrorSdkOrder)FormatterServices.GetUninitializedObject(typeof(MirrorSdkOrder));
        Set(value, "Profile", "Paper"); Set(value, "Account", "Lead"); Set(value, "BrokerSymbol", "MNQZ6");
        Set(value, "MCBasedID", "fixture-mc-" + id); Set(value, "BrokerBasedID", "fixture-broker-" + id);
        Set(value, "Name", wire); Set(value, "IsManual", manual); Set(value, "OrderID", id); Set(value, "GeneratedDT", generated);
        Set(value, "ObservedUtc", generated); Set(value, "Contracts", 1); Set(value, "StopPrice", (double?)27000);
        Set(value, "Category", ETM_OrderCategory.eTM_OC_Stop); Set(value, "Action", ETM_OrderAction.eTM_OA_Buy);
        Set(value, "Type", ETM_OrderType.eTM_OT_Entry); Set(value, "TIF", ETM_OrderTIF.eTM_TIF_GTC); Set(value, "State", state);
        return value;
    }
    private static void HostSourceBatches(bool profile = false)
    {
        var clock = DateTime.UtcNow;
        var engine = new MirrorEngine(new FixtureJournal());
        var type = typeof(MirrorHostRegistration);
        var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = field.GetValue(null);
        var instances = (IDictionary<string, MirrorHostRegistration>)type.GetField("Instances", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        var sources = new List<MirrorHostRegistration>();
        var ids = new List<string>();
        var orders = new List<MirrorSdkOrder>();
        try
        {
            field.SetValue(null, engine);
            for (int n = 0; n < 10; ++n)
            {
                string instance = Guid.NewGuid().ToString("N");
                string account = n == 9 ? "Other" : "Lead";
                var source = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(type);
                Set(source, "instance", instance); Set(source, "sourceProfile", "Paper"); Set(source, "sourceAccount", account); Set(source, "sourceActive", true);
                instances.Add(instance, source); ids.Add(instance); sources.Add(source);
                var intent = Order(); intent.Instance = instance; intent.Kind = MirrorKind.Stop; intent.LimitTicks = 0;
                intent.Quantity = 1; var bindings = FixtureBindings(); intent.Contract = bindings["Paper"].Identity.Key;
                Set(source, "contractBindings", bindings); Set(source, "<Tick>k__BackingField", .25);
                Set(source, "known", new Dictionary<string, MirrorOrder> { { MirrorWireIdentity.For(intent), intent } });
                engine.Register(instance, "Paper|Shared", new CorrectionPolicy());
                engine.CommitFrame(instance, new[] { intent }, clock);
                var physical = SourceSnapshot(MirrorWireIdentity.For(intent), false, n + 1, ETM_OrderState.eTM_OS_Submitted, clock);
                Set(physical, "Account", account);
                engine.ObserveLeader(new MirrorObservation { BrokerKey = "Paper|" + account + "|" + (n + 1), PhysicalFingerprint = physical.PhysicalFingerprint,
                    Terms = intent, State = MirrorState.Working, Sequence = engine.NextObservationSequence(), AtUtc = clock });
                orders.Add(physical);
            }
            var group = (Func<MirrorSdkOrder[], Dictionary<MirrorHostRegistration, List<MirrorSdkOrder>>>)Delegate.CreateDelegate(
                typeof(Func<MirrorSdkOrder[], Dictionary<MirrorHostRegistration, List<MirrorSdkOrder>>>),
                type.GetMethod("GroupSourceUpdates", BindingFlags.Static | BindingFlags.NonPublic));
            var selected = group(orders.ToArray());
            Check(selected.Count == 10 && sources.Select((source, i) => selected[source].SequenceEqual(new[] { orders[i] })).All(match => match),
                "Ten known orders reach exactly their ten owners, including nine strategies sharing a primary");
            var renamed = SourceSnapshot("manually renamed", true, 1, ETM_OrderState.eTM_OS_Cancelled, clock);
            Check(group(new[] { renamed }).Keys.SequenceEqual(new[] { sources[0] }),
                "A relabeled mapped cancellation still reaches the owning strategy");
            var unknown = SourceSnapshot("Stop Loss", false, 11, ETM_OrderState.eTM_OS_Submitted, clock);
            var native = group(new[] { unknown, orders[0], renamed });
            Check(native.Count == 9 && native[sources[0]].SequenceEqual(new[] { unknown, orders[0], renamed }) &&
                !native.ContainsKey(sources[9]), "Native attribution retains primary scope and full physical event order");
            if (profile)
            {
                var batch = orders.ToArray();
                var observe = (Action<MirrorHostRegistration, MirrorSdkOrder[]>)Delegate.CreateDelegate(
                    typeof(Action<MirrorHostRegistration, MirrorSdkOrder[]>), type.GetMethod("ObserveBatch", BindingFlags.Instance | BindingFlags.NonPublic));
                Action original = () => { foreach (var source in sources) observe(source, batch); };
                Action indexed = () => { foreach (var pair in group(batch)) observe(pair.Key, pair.Value.ToArray()); };
                var contract = FixtureBindings()["Paper"].Identity.Key;
                var scopes = engine.AccountExposures(true).ToArray();
                Action scan = () => {
                    long net = engine.Routes.Where(route => route.Destination == "Paper|Shared").SelectMany(route => route.Trades.Values)
                        .Where(trade => trade.Contract == contract).Sum(trade => trade.FollowerNet);
                    if (net != 0) throw new Exception("Unexpected fixture position.");
                };
                Action read = () => { if (engine.AccountExposures(false).Single().Net != 0) throw new Exception("Unexpected account total."); };
                if (scopes.Length != 1) throw new Exception("Expected one account and dated contract.");
                Console.WriteLine("SDK fixture, ten strategies, ten duplicate working observations per batch, one shared follower, 1000 timed samples per path");
                Measure("prior_full_batch", original);
                Measure("owner_batch", indexed);
                Measure("scan_strategy_positions", scan);
                Measure("read_attributed_account", read);
            }
        }
        finally
        {
            foreach (string id in ids) instances.Remove(id);
            field.SetValue(null, previous);
        }
    }

    private static void Measure(string scenario, Action callback)
    {
        const int iterations = 1000;
        for (int i = 0; i < 30; ++i) callback();
        var samples = new long[iterations];
        for (int i = 0; i < iterations; ++i)
        {
            long start = System.Diagnostics.Stopwatch.GetTimestamp();
            callback(); samples[i] = System.Diagnostics.Stopwatch.GetTimestamp() - start;
        }
        Array.Sort(samples);
        double ms = 1000.0 / System.Diagnostics.Stopwatch.Frequency;
        Console.WriteLine(string.Format(System.Globalization.CultureInfo.InvariantCulture,
            "{0} p50_ms={1:F6} p99_ms={2:F6}", scenario, samples[499] * ms, samples[989] * ms));
    }

    private static void HostManualActionIsolation()
    {
        var clock = DateTime.UtcNow; var journal = new FixtureJournal(); var engine = new MirrorEngine(journal);
        string instance = Guid.NewGuid().ToString("N");
        var route = engine.Register(instance, "Paper|A", new CorrectionPolicy());
        var order = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = FixtureBindings()["Paper"].Identity.Key,
            Kind = MirrorKind.Stop, Side = 1, Quantity = 1, StopTicks = 108000, Tif = "GTC", Revision = 1 };
        engine.CommitFrame(instance, new[] { order }, clock);
        string wire = MirrorWireIdentity.For(order);
        var type = typeof(MirrorHostRegistration);
        var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = field.GetValue(null);
        try
        {
            field.SetValue(null, engine);
            var registration = FormatterServices.GetUninitializedObject(type);
            Set(registration, "instance", instance); Set(registration, "sourceProfile", "Paper"); Set(registration, "sourceAccount", "Lead");
            Set(registration, "<Tick>k__BackingField", .25);
            Set(registration, "known", new Dictionary<string, MirrorOrder> { { wire, order.Copy() } });
            Set(registration, "contractBindings", FixtureBindings());
            var observe = type.GetMethod("ObserveBatch", BindingFlags.Instance | BindingFlags.NonPublic);
            Action<MirrorSdkOrder> capture = value => observe.Invoke(registration, new object[] { new[] { value } });
            capture(SourceSnapshot(wire, false, 1, ETM_OrderState.eTM_OS_Submitted, clock));
            engine.Tick(clock); var command = engine.Ready(clock, 10).Single();
            engine.Sent(command.Id, "Paper|A|101");
            engine.ObserveFollower(route.Key, order.Key, new MirrorObservation { BrokerKey = "Paper|A|101", Terms = order.Copy(),
                State = MirrorState.Working, Sequence = engine.NextObservationSequence(), AtUtc = clock });
            capture(SourceSnapshot("Close Position", true, 77, ETM_OrderState.eTM_OS_Filled, clock));
            Check(!route.Trades.Values.Single().External,
                "Unrelated manual/Close Position orders do not inherit selected-strategy ownership by account alone");
            capture(SourceSnapshot("renamed-by-manual-cancellation", true, 1, ETM_OrderState.eTM_OS_Cancelled, clock));
            Check(route.Trades.Values.Single().External && route.Tickets[order.Key].FollowerState == MirrorState.Working,
                "A relabeled mapped manual cancellation quarantines its source trade and retains the follower's prior order");
            engine.CommitFrame(instance, new MirrorOrder[0], clock.AddSeconds(1));
            engine.Tick(clock.AddSeconds(1));
            Check(engine.Ready(clock.AddSeconds(1), 10).Length == 0 && route.Tickets[order.Key].FollowerKey == "Paper|A|101",
                "A later empty strategy frame cannot indirectly mirror the excluded manual cancellation cascade");
        }
        finally { field.SetValue(null, previous); }
    }

    private static void HostManualCloseWithSharedAccounts()
    {
        var clock = DateTime.UtcNow;
        var engine = new MirrorEngine(new FixtureJournal());
        var type = typeof(MirrorHostRegistration);
        var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = field.GetValue(null);
        var instances = (IDictionary<string, MirrorHostRegistration>)type.GetField("Instances", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        var group = type.GetMethod("GroupSourceUpdates", BindingFlags.Static | BindingFlags.NonPublic);
        var observe = type.GetMethod("ObserveBatch", BindingFlags.Instance | BindingFlags.NonPublic);
        Action<MirrorSdkOrder[]> capture = rows => {
            var batches = (Dictionary<MirrorHostRegistration, List<MirrorSdkOrder>>)group.Invoke(null, new object[] { rows });
            foreach (var batch in batches) observe.Invoke(batch.Key, new object[] { batch.Value.ToArray() });
        };
        var routes = new List<MirrorRoute>();
        var stops = new List<MirrorOrder>();
        try
        {
            field.SetValue(null, engine);
            for (int leg = 0; leg < 2; ++leg)
            {
                string instance = Guid.NewGuid().ToString("N");
                var bindings = FixtureBindings();
                var contract = bindings["Paper"].Identity;
                var route = engine.Register(instance, "Paper|A", new CorrectionPolicy { Exits = true });
                routes.Add(route);
                engine.BindSource(instance, "Paper", "Lead", contract);
                var entry = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = contract.Key,
                    Kind = MirrorKind.Market, Side = 1, Quantity = leg + 1, Tif = "GTC", Revision = 1 };
                var stop = new MirrorOrder { Instance = instance, Trade = "1", Name = "stop", Contract = contract.Key,
                    Kind = MirrorKind.Stop, Exit = true, Side = -1, Quantity = entry.Quantity, StopTicks = 108000, Tif = "GTC", Revision = 1 };
                stops.Add(stop);
                var registration = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(type);
                Set(registration, "instance", instance); Set(registration, "sourceProfile", "Paper");
                Set(registration, "sourceAccount", "Lead"); Set(registration, "sourceActive", true);
                Set(registration, "contractBindings", bindings); Set(registration, "<Tick>k__BackingField", .25);
                Set(registration, "known", new Dictionary<string, MirrorOrder> {
                    { MirrorWireIdentity.For(entry), entry }, { MirrorWireIdentity.For(stop), stop }
                });
                instances.Add(instance, registration);

                engine.CommitFrame(instance, new[] { entry }, clock);
                var leaderEntry = SourceSnapshot(MirrorWireIdentity.For(entry), false, 10 + leg, ETM_OrderState.eTM_OS_Filled, clock);
                Set(leaderEntry, "Category", ETM_OrderCategory.eTM_OC_Market); Set(leaderEntry, "StopPrice", null);
                Set(leaderEntry, "Contracts", entry.Quantity); Set(leaderEntry, "FilledContracts", entry.Quantity);
                Set(leaderEntry, "ExecPrice", (double?)27001);
                capture(new[] { leaderEntry });
                SettleSharedManualCloseFixtureOrder(engine, route, entry, "Paper|A|" + (110 + leg), MirrorState.Filled, clock);

                engine.CommitFrame(instance, new[] { stop }, clock);
                var leaderStop = SourceSnapshot(MirrorWireIdentity.For(stop), false, 20 + leg, ETM_OrderState.eTM_OS_Submitted, clock);
                Set(leaderStop, "Action", ETM_OrderAction.eTM_OA_Sell); Set(leaderStop, "Type", ETM_OrderType.eTM_OT_Exit);
                Set(leaderStop, "Contracts", stop.Quantity);
                capture(new[] { leaderStop });
                SettleSharedManualCloseFixtureOrder(engine, route, stop, "Paper|A|" + (120 + leg), MirrorState.Working, clock);
            }

            var manual = SourceSnapshot("Close Position", true, 99, ETM_OrderState.eTM_OS_Filled, clock.AddSeconds(1));
            Set(manual, "Category", ETM_OrderCategory.eTM_OC_Market); Set(manual, "StopPrice", null);
            Set(manual, "Action", ETM_OrderAction.eTM_OA_Sell); Set(manual, "Type", ETM_OrderType.eTM_OT_Exit);
            Set(manual, "Contracts", 3); Set(manual, "FilledContracts", 3);
            capture(new[] { manual });
            Check(routes.All(route => !route.Trades.Values.Single().External) && !engine.Commands.Any(),
                "A manual close on a shared primary belongs to neither strategy and emits no follower order");

            var first = SourceSnapshot("renamed-manual-cancellation", true, 20, ETM_OrderState.eTM_OS_Cancelled, clock);
            capture(new[] { first });
            Check(routes[0].Trades.Values.Single().External && !routes[1].Trades.Values.Single().External,
                "A relabeled manual cancellation is attributed only to its own strategy on the shared primary");
            var second = SourceSnapshot("renamed-manual-cancellation", true, 21, ETM_OrderState.eTM_OS_Cancelled, clock);
            capture(new[] { second, first, manual });
            foreach (var route in routes) engine.CommitFrame(route.Instance, new MirrorOrder[0], clock.AddSeconds(2));
            engine.Tick(clock.AddSeconds(2));
            Check(!engine.Commands.Any() && routes.Zip(stops, (route, stop) => {
                var trade = route.Trades[stop.TradeKey];
                var ticket = route.Tickets[stop.Key];
                return trade.External && trade.LeaderNet == stop.Quantity && trade.FollowerNet == stop.Quantity &&
                    ticket.FollowerState == MirrorState.Working && ticket.Accepted.SameTerms(stop);
            }).All(value => value), "The excluded manual cascade and empty source frames preserve both follower trades and working stops");
        }
        finally
        {
            foreach (var route in routes) instances.Remove(route.Instance);
            field.SetValue(null, previous);
        }
    }

    private static void SettleSharedManualCloseFixtureOrder(MirrorEngine engine, MirrorRoute route, MirrorOrder order,
        string follower, MirrorState state, DateTime clock)
    {
        engine.Tick(clock);
        var command = engine.Ready(clock, 10).Single();
        Check(command.Route == route.Key && command.Order.Key == order.Key, "The shared-account command retains its owning strategy");
        engine.Sent(command.Id, follower);
        engine.ObserveFollower(route.Key, order.Key, new MirrorObservation { BrokerKey = follower, Terms = order.Copy(),
            State = state, Filled = state == MirrorState.Filled ? order.Quantity : 0, AverageTicks = 108004,
            Sequence = engine.NextObservationSequence(), AtUtc = clock });
    }

    private static void HostFollowerAndBaseline()
    {
        var clock = DateTime.UtcNow; var engine = new MirrorEngine(new FixtureJournal());
        string instance = Guid.NewGuid().ToString("N");
        var first = engine.Register(instance, "Paper|A", new CorrectionPolicy());
        var second = engine.Register(instance, "Paper|B", new CorrectionPolicy());
        var bindings = FixtureBindings();
        engine.BindSource(instance, "Paper", "Lead", bindings["Paper"].Identity);
        var order = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = bindings["Paper"].Identity.Key,
            Kind = MirrorKind.Stop, Side = 1, Quantity = 1, StopTicks = 108000, Tif = "GTC", Revision = 1 };
        var source = SourceSnapshot(MirrorWireIdentity.For(order), false, 1, ETM_OrderState.eTM_OS_Submitted, clock);
        engine.CommitFrame(instance, new[] { order }, clock);
        engine.ObserveLeader(new MirrorObservation { Terms = order.Copy(), BrokerKey = "Paper|Lead|1", State = MirrorState.Working,
            PhysicalFingerprint = source.PhysicalFingerprint, GroupKey = "", Sequence = engine.NextObservationSequence(), AtUtc = clock });
        engine.Tick(clock);
        foreach (var command in engine.Ready(clock, 10)) engine.Sent(command.Id, command.Route == first.Key ? "Paper|A|101" : "Paper|B|102");
        var type = typeof(MirrorHostRegistration);
        var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic); var previous = field.GetValue(null);
        var instances = (IDictionary<string, MirrorHostRegistration>)type.GetField("Instances", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        var registration = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(type);
        Set(registration, "<Tick>k__BackingField", .25);
        Set(registration, "contractBindings", bindings);
        var observe = type.GetMethod("ObserveFollowerBatch", BindingFlags.Static | BindingFlags.NonPublic);
        var baseline = type.GetMethod("ReconcileBaseline", BindingFlags.Static | BindingFlags.NonPublic);
        var index = type.GetMethod("IndexBaseline", BindingFlags.Static | BindingFlags.NonPublic);
        var workingFollower = type.GetMethod("WorkingOrderBlocker", BindingFlags.Static | BindingFlags.NonPublic);
        Func<MirrorSdkOrder[], MirrorSdkOrder[]> review = rows => {
            var arguments = new object[] { rows, null, null };
            var present = index.Invoke(null, arguments);
            observe.Invoke(null, new object[] { (MirrorSdkOrder[])arguments[1] });
            baseline.Invoke(null, new object[] { present });
            return (MirrorSdkOrder[])arguments[1];
        };
        Func<string, int, ETM_OrderState, MirrorSdkOrder> snapshot = (account, id, state) => {
            var value = SourceSnapshot("", true, id, state, clock); Set(value, "Account", account);
            Set(value, "MCSymbol", "MNQZ6"); Set(value, "FilledContracts", state == ETM_OrderState.eTM_OS_Filled ? 1 : 0);
            Set(value, "ExecPrice", (double?)27000); return value;
        };
        try
        {
            field.SetValue(null, engine); instances.Add(instance, registration);
            var working = snapshot("A", 101, ETM_OrderState.eTM_OS_Submitted);
            observe.Invoke(null, new object[] { new[] { working } });
            Check(first.Tickets[order.Key].FollowerSeen && first.Tickets[order.Key].Pending == null,
                "The host adapter applies an actual mapped follower acknowledgement rather than leaving its command pending");
            Check(workingFollower.Invoke(null, new object[] { first.Destination, new[] { working } }) == null,
                "The fresh review accepts a working follower with matching accepted terms and fills");
            foreach (var change in new[] { "price", "quantity", "fill", "group", "tif" })
            {
                var changed = snapshot("A", 101, ETM_OrderState.eTM_OS_Submitted);
                if (change == "price") Set(changed, "StopPrice", (double?)27001);
                if (change == "quantity") Set(changed, "Contracts", 2);
                if (change == "fill") Set(changed, "FilledContracts", 1);
                if (change == "group") Set(changed, "OCOGroupID", "unreviewed-oco");
                if (change == "tif") Set(changed, "TIF", ETM_OrderTIF.eTM_TIF_DAY);
                Check(changed.PhysicalFingerprint == working.PhysicalFingerprint, "The recovery control retains the same physical identity");
                var blocked = (string)workingFollower.Invoke(null, new object[] { first.Destination, new[] { changed } });
                Check(blocked != null && blocked.Contains("terms or fills") && blocked.EndsWith("Paper|A|101", StringComparison.Ordinal),
                    "An exact physical identity with changed follower " + change + " cannot authorize Resume");
            }
            var filled = snapshot("A", 101, ETM_OrderState.eTM_OS_Filled);
            var healthy = snapshot("B", 102, ETM_OrderState.eTM_OS_Submitted);
            var unique = review(new[] { filled, source, healthy, working });
            Check(unique.SequenceEqual(new[] { source, healthy }) && first.Paused && !second.Paused &&
                first.Trades.Values.Single().FollowerNet == 0 && second.Tickets[order.Key].FollowerSeen,
                "Conflicting snapshot rows cannot book a follower fill; another destination still acknowledges its order");
            first.Paused = false;
            observe.Invoke(null, new object[] { new[] { filled, filled } });
            Check(first.Trades.Values.Single().FollowerNet == 1,
                "Duplicate manual-display SDK follower fills allocate exactly once to their retained strategy trade");
            var foreign = snapshot("A", 101, ETM_OrderState.eTM_OS_Filled); Set(foreign, "MCSymbol", "OTHER"); Set(foreign, "BrokerSymbol", "OTHER");
            observe.Invoke(null, new object[] { new[] { foreign } });
            Check(first.Paused && !second.Paused, "An observed follower contract mismatch isolates only that destination");
            observe.Invoke(null, new object[] { new[] { snapshot("B", 102, ETM_OrderState.eTM_OS_Filled) } });
            Check(second.Trades.Values.Single().FollowerNet == 1 && !second.Paused,
                "A healthy follower continues reconciling while another destination is isolated");
            first.Paused = false;
            var sourceBaseline = new[] { source };
            review(sourceBaseline);
            Check(!first.Paused && !second.Paused,
                "A complete baseline may omit terminal mapped follower orders without inventing a cancellation");
            second.Tickets[order.Key].FollowerState = MirrorState.Working;
            review(sourceBaseline);
            Check(second.Paused && second.Tickets[order.Key].FollowerState == MirrorState.Working,
                "An absent working physical order requires explicit recovery instead of an inferred broker cancellation");
            var peer = engine.Register("other-strategy", "Paper|A", new CorrectionPolicy());
            second.Tickets[order.Key].FollowerState = MirrorState.Filled;
            first.Paused = second.Paused = false;
            var rebuilt = SourceSnapshot("", true, 1, ETM_OrderState.eTM_OS_Submitted, clock.AddSeconds(15));
            review(new[] { rebuilt });
            Check(first.Paused && second.Paused && !peer.Paused && first.Reason.Contains("no longer attributes"),
                "A working source that became manual on reconnect isolates its routes and leaves another strategy on the same follower available");
            first.Paused = second.Paused = false;
            var revisedSource = SourceSnapshot(source.Name, false, 1, ETM_OrderState.eTM_OS_Submitted, clock);
            Set(revisedSource, "StopPrice", (double?)27001);
            review(new[] { revisedSource });
            Check(first.Paused && second.Paused && !peer.Paused && first.Reason.Contains("terms or fills"),
                "An exact working source identity with unmatched terms cannot authorize route resumption");
        }
        finally { instances.Remove(instance); field.SetValue(null, previous); }
    }

    private static void HostStoppedSourceLeader()
    {
      foreach (bool cold in new[] { false, true })
      {
        var clock = DateTime.UtcNow; var journal = new FixtureJournal(); var engine = new MirrorEngine(journal);
        string instance = Guid.NewGuid().ToString("N");
        var identity = FixtureBindings()["Paper"].Identity;
        var route = engine.Register(instance, "Paper|A", new CorrectionPolicy());
        engine.BindSource(instance, "Paper", "Lead", identity);
        var order = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = identity.Key,
            Kind = MirrorKind.Stop, Side = 1, Quantity = 1, StopTicks = 108000, Tif = "GTC", Revision = 1 };
        engine.CommitFrame(instance, new[] { order }, clock);
        string wire = MirrorWireIdentity.For(order);
        var working = SourceSnapshot(wire, false, 1, ETM_OrderState.eTM_OS_Submitted, clock);
        engine.ObserveLeader(new MirrorObservation { BrokerKey = "Paper|Lead|1", PhysicalFingerprint = working.PhysicalFingerprint,
            Terms = order.Copy(), State = MirrorState.Working, AtUtc = clock, Sequence = engine.NextObservationSequence() });
        engine.Pause(route.Key, "Source stopped");
        if (cold) { engine = new MirrorEngine(journal); route = engine.Routes.Single(); }
        var type = typeof(MirrorHostRegistration); var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = field.GetValue(null);
        var observe = type.GetMethod("ObserveRetainedSourceBatch", BindingFlags.Static | BindingFlags.NonPublic);
        Action<MirrorSdkOrder[]> capture = values => observe.Invoke(null, new object[] { values });
        try
        {
            field.SetValue(null, engine);
            var filled = SourceSnapshot(wire, false, 1, ETM_OrderState.eTM_OS_Filled, clock);
            Set(filled, "FilledContracts", 1); Set(filled, "ExecPrice", (double?)27000);
            capture(new[] { filled, filled });
            Check(route.Trades.Values.Single().LeaderNet == 1 && route.Trades.Values.Single().AwaitingJoin && route.Paused,
                "A retained source fill is reconciled exactly once while the source is absent without implicitly joining (cold=" + cold + ")");
            var unrelated = SourceSnapshot("Close Position", true, 77, ETM_OrderState.eTM_OS_Filled, clock);
            Set(unrelated, "FilledContracts", 1); Set(unrelated, "ExecPrice", (double?)27000);
            capture(new[] { unrelated });
            Check(!route.Trades.Values.Single().External && route.Trades.Values.Single().LeaderNet == 1,
                "A manual account close cannot inherit retained strategy ownership");
            var edited = SourceSnapshot("manually-renamed", true, 1, ETM_OrderState.eTM_OS_Cancelled, clock);
            capture(new[] { edited });
            Check(route.Trades.Values.Single().External && !engine.Commands.Any(),
                "A manual edit of a retained source isolates the trade and emits no follower action");
        }
        finally { field.SetValue(null, previous); }
      }
    }

    [DataContract]
    private sealed class CapturedPhysical
    {
        [DataMember] public string Profile, Account, McSymbol, BrokerSymbol, RawName, BrokerKey, BrokerId, McId, Oco;
        [DataMember] public string State, Role, Category, Tif, Action;
        [DataMember] public DateTime? Expiry;
        [DataMember] public int Quantity, Filled;
        [DataMember] public bool Manual;
        [DataMember] public double? Stop, Limit, Average;
    }

    [DataContract]
    private sealed class CapturedActivation
    {
        [DataMember] public CapturedPhysical Physical;
        [DataMember] public string Strategy, Workspace, GeneratedClock, Fingerprint;
        [DataMember] public DateTime ObservedUtc;
        [DataMember] public int Chart;

        public MirrorSdkOrder Snapshot()
        {
            var r = Physical;
            var value = (MirrorSdkOrder)FormatterServices.GetUninitializedObject(typeof(MirrorSdkOrder));
            Set(value, "Profile", r.Profile); Set(value, "Account", r.Account); Set(value, "MCSymbol", r.McSymbol);
            Set(value, "BrokerSymbol", r.BrokerSymbol); Set(value, "Name", r.RawName); Set(value, "IsManual", r.Manual);
            Set(value, "OrderID", int.Parse(r.BrokerKey.Split('|').Last(), System.Globalization.CultureInfo.InvariantCulture));
            Set(value, "MCBasedID", r.McId); Set(value, "BrokerBasedID", r.BrokerId); Set(value, "OCOGroupID", r.Oco);
            Set(value, "GeneratedDT", DateTime.Parse(GeneratedClock, System.Globalization.CultureInfo.InvariantCulture,
                System.Globalization.DateTimeStyles.RoundtripKind)); Set(value, "ObservedUtc", ObservedUtc);
            Set(value, "Contracts", r.Quantity); Set(value, "FilledContracts", r.Filled); Set(value, "LeftContracts", r.Quantity - r.Filled);
            Set(value, "StopPrice", r.Stop); Set(value, "LimitPrice", r.Limit); Set(value, "ExecPrice", r.Average); Set(value, "TIFDate", r.Expiry);
            Set(value, "State", Enum.Parse(typeof(ETM_OrderState), r.State)); Set(value, "Type", Enum.Parse(typeof(ETM_OrderType), r.Role));
            Set(value, "Action", Enum.Parse(typeof(ETM_OrderAction), r.Action)); Set(value, "Category", Enum.Parse(typeof(ETM_OrderCategory), r.Category));
            Set(value, "TIF", Enum.Parse(typeof(ETM_OrderTIF), r.Tif)); Set(value, "NativeChartId", (int?)Chart);
            Set(value, "Workspace", Workspace); Set(value, "NativeStrategyId", Strategy);
            Check(value.PhysicalFingerprint == Fingerprint, "Transport reconstruction changed the physical identity");
            return value;
        }
    }

    [DataContract]
    private sealed class RecordedHandoff
    {
        [DataMember] public string Route, Trade, ParentKey, Prefix, PrefixSha256;
        [DataMember] public long PrefixTail;
        [DataMember] public CapturedActivation[] Rows;
        [DataMember] public MirrorObservation[] ExpectedNative;
    }

    private static void ReplayStoppedNative(string path)
    {
        var input = MirrorCodec.Read<RecordedHandoff>(System.IO.File.ReadAllText(path));
        byte[] prefix = Convert.FromBase64String(input.Prefix);
        using (var hash = System.Security.Cryptography.SHA256.Create())
            Check(BitConverter.ToString(hash.ComputeHash(prefix)).Replace("-", "").ToLowerInvariant() == input.PrefixSha256,
                "Recorded source journal prefix differs");
        var directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-recorded-handoff-" + Guid.NewGuid().ToString("N"));
        System.IO.Directory.CreateDirectory(directory);
        var host = typeof(MirrorHostRegistration);
        var field = host.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var observe = host.GetMethod("ObserveRetainedSourceBatch", BindingFlags.Static | BindingFlags.NonPublic);
        try
        {
            var journalPath = System.IO.Path.Combine(directory, "orders.journal");
            System.IO.File.WriteAllBytes(journalPath, prefix);
            Check(MirrorJournal.ReadSnapshot(journalPath).TailSequence == input.PrefixTail, "Different recorded journal boundary");
            using (var journal = new MirrorJournal(journalPath))
            {
                var engine = new MirrorEngine(journal);
                var route = engine.GetRoute(input.Route);
                var parent = route.Tickets.Values.Single(ticket => ticket.LeaderKey == input.ParentKey);
                var trade = route.Trades[input.Trade];
                Check(parent.LeaderFilled == 1 && trade.LeaderNet == parent.Desired.Side && trade.FollowerNet == 0 &&
                    route.NativeInstructions.Count == 2 && !route.Tickets.Values.Any(ticket => ticket.Desired.NativeKind.HasValue),
                    "Replay must start after the tagged fill and before either physical native child was attributed");
                engine.Pause(route.Key, "Simulated source stop after recorded entry");
                field.SetValue(null, engine);
                var batch = input.Rows.Select(row => row.Snapshot()).ToArray();
                Check(batch.Length == 3 && input.ExpectedNative.Length == 2, "Expected the recorded entry and its two working native children");
                observe.Invoke(null, new object[] { batch });
                observe.Invoke(null, new object[] { batch });
                foreach (var expected in input.ExpectedNative)
                {
                    var actual = engine.MappedSource(route.Instance, expected.BrokerKey, expected.PhysicalFingerprint);
                    Check(actual != null && actual.Key == expected.Terms.Key && actual.SameTerms(expected.Terms),
                        "Replayed native physical mapping or accepted terms differ for " + expected.BrokerKey);
                }
                Check(route.Tickets.Count == 3 && route.Paused && !trade.External && trade.LeaderNet == parent.Desired.Side &&
                    trade.FollowerNet == 0 && !engine.Commands.Any(), "Replay changed exposure or produced an order command");
                Console.WriteLine("Recorded stopped-source replay passed. Journal {0}, parent {1}, both native orders attributed once. " +
                    "Follower stayed isolated. No SDK connections or orders.", input.PrefixTail, input.ParentKey);
            }
        }
        finally { field.SetValue(null, null); System.IO.Directory.Delete(directory, true); }
    }

    private static void HostStoppedSourceNativeExit()
    {
        var type = typeof(MirrorHostRegistration);
        var engineField = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = engineField.GetValue(null);
        var registry = type.GetField("sourceIdentities", BindingFlags.Static | BindingFlags.NonPublic);
        var oldRegistry = registry.GetValue(null);
        var observe = type.GetMethod("ObserveRetainedSourceBatch", BindingFlags.Static | BindingFlags.NonPublic);
        Action<MirrorSdkOrder[]> capture = rows => observe.Invoke(null, new object[] { rows });
        try
        {
            var now = DateTime.UtcNow;
            var journal = new FixtureJournal(); var engine = new MirrorEngine(journal);
            string instance = Guid.NewGuid().ToString("N");
            var contract = FixtureBindings()["Paper"].Identity;
            var route = engine.Register(instance, "Paper|A", new CorrectionPolicy());
            engine.BindSource(instance, "Paper", "Lead", contract);
            var order = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = contract.Key,
                Kind = MirrorKind.Stop, Side = 1, Quantity = 1, StopTicks = 108000, Tif = "GTC", Revision = 1 };
            var rule = new MirrorNativeDirective { Instance = instance, Trade = "1", Kind = MirrorNativeKind.ProfitTarget,
                Amount = 2, ChartPointValue = 2, Tick = .25, Mode = MirrorNativeMode.PerContract, Revision = 1 };
            engine.CommitFrame(instance, new[] { order }, now, new[] { rule });
            var parent = SourceSnapshot(MirrorWireIdentity.For(order), false, 30, ETM_OrderState.eTM_OS_Filled, now);
            Action<MirrorSdkOrder, int> activation = (row, id) => {
                Set(row, "Workspace", "stopped.wsp"); Set(row, "NativeStrategyId", id.ToString()); Set(row, "NativeChartId", (int?)id);
            };
            activation(parent, 80); Set(parent, "FilledContracts", 1); Set(parent, "ExecPrice", (double?)27000);
            engine.ObserveLeader(new MirrorObservation { BrokerKey = "Paper|Lead|30", PhysicalFingerprint = parent.PhysicalFingerprint,
                Terms = order, State = MirrorState.Working, AtUtc = now, Sequence = 1 });
            engine.Pause(route.Key, "Source stopped");
            engine = new MirrorEngine(journal); route = engine.Routes.Single();
            engineField.SetValue(null, engine); registry.SetValue(null, new MirrorSourceIdentityRegistry());
            Func<int, bool, DateTime, ETM_OrderState, MirrorSdkOrder> child = (id, manual, generated, state) => {
                var row = SourceSnapshot("Profit Target", manual, id, state, generated);
                activation(row, 80); Set(row, "Category", ETM_OrderCategory.eTM_OC_Limit);
                Set(row, "Type", ETM_OrderType.eTM_OT_Exit); Set(row, "Action", ETM_OrderAction.eTM_OA_Sell);
                Set(row, "LimitPrice", (double?)27001); Set(row, "StopPrice", null);
                if (state == ETM_OrderState.eTM_OS_Filled) { Set(row, "FilledContracts", 1); Set(row, "ExecPrice", (double?)27001); }
                return row;
            };
            var stale = child(31, false, now.AddSeconds(-1), ETM_OrderState.eTM_OS_Filled);
            var manualClose = child(32, true, now.AddSeconds(1), ETM_OrderState.eTM_OS_Filled);
            var unrelated = child(33, false, now.AddSeconds(1), ETM_OrderState.eTM_OS_Filled); activation(unrelated, 81);
            var beforeFill = SourceSnapshot(MirrorWireIdentity.For(order), false, 30, ETM_OrderState.eTM_OS_Submitted, now);
            activation(beforeFill, 80);
            capture(new[] { stale, manualClose, unrelated, beforeFill });
            Check(route.Tickets.Count == 1 && route.Trades[order.TradeKey].LeaderNet == 0 && !route.Trades[order.TradeKey].External,
                "An earlier native child, manual order and unrelated chart cannot close a stopped strategy");
            var working = child(34, false, now.AddSeconds(2), ETM_OrderState.eTM_OS_Submitted);
            var filled = child(34, false, now.AddSeconds(2), ETM_OrderState.eTM_OS_Filled);
            capture(new[] { working, filled, filled });
            Check(route.Tickets.Count == 1 && !route.Trades[order.TradeKey].External && !engine.Commands.Any(),
                "A new native child arriving before the tagged parent's execution remains deferred");
            capture(new[] { parent });
            var ticket = route.Tickets.Values.Single(value => value.Desired.NativeKind.HasValue);
            Check(ticket.LeaderKey == "Paper|Lead|34" && ticket.LeaderFilled == 1 &&
                route.Trades[order.TradeKey].LeaderNet == 0 && !route.Trades[order.TradeKey].External,
                "After restart the monitor binds a previously unseen native target to the exact retained entry and counts its fill once");
            Check(route.Paused && !engine.Commands.Any(), "A stopped strategy's native receipt cannot reactivate follower transmission");
            var extraFill = child(35, false, now.AddSeconds(3), ETM_OrderState.eTM_OS_Filled);
            capture(new[] { extraFill });
            Check(route.Trades[order.TradeKey].External && route.Trades[order.TradeKey].LeaderNet == 0 &&
                route.Reason.Contains("Paper|Lead|35") && !engine.Commands.Any(),
                "An additional unmapped execution after the stopped trade is flat requires explicit physical reconciliation");
        }
        finally { engineField.SetValue(null, previous); registry.SetValue(null, oldRegistry); }
    }

    private sealed class RecoverySignal : PowerLanguage.Strategy.SignalObject
    {
        public RecoverySignal(object context) : base(context) { }
        protected override void CalcBar() { }
    }

    private static void HostSettlementAndLateFill(bool reviewedCancellation = false)
    {
        string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-host-retire-" + Guid.NewGuid().ToString("N"));
        var fields = BindingFlags.Static | BindingFlags.NonPublic;
        var host = typeof(MirrorHostRegistration);
        var clock = DateTime.UtcNow;
        var contract = FixtureBindings()["Paper"].Identity;
        var intent = new MirrorOrder { Instance = "archived", Trade = "1", Name = "entry", Contract = contract.Key,
            Kind = MirrorKind.Stop, StopTicks = 108000, Tif = "GTC", Side = 1, Quantity = 1, Revision = 1 };
        var leader = SourceSnapshot(MirrorWireIdentity.For(intent), false, 5, ETM_OrderState.eTM_OS_Cancelled, clock);
        var follower = SourceSnapshot("", true, 6, ETM_OrderState.eTM_OS_Cancelled, clock);
        Set(follower, "Account", "A");
        DateTime rebuilt = clock.AddSeconds(2);
        var reviewedLeader = SourceSnapshot("", true, 5, ETM_OrderState.eTM_OS_Cancelled, rebuilt);
        var reviewedFollower = SourceSnapshot("", true, 6, ETM_OrderState.eTM_OS_Cancelled, rebuilt);
        Set(reviewedFollower, "Account", "A");
        string primaryKey = "Paper|Lead|5", followerKey = "Paper|A|6";
        var oldFields = new Dictionary<FieldInfo, object>();
        foreach (string name in new[] { "engine", "journal", "nextRetirement", "lastRetentionSequence" })
        { var field = host.GetField(name, fields); oldFields.Add(field, field.GetValue(null)); }
        try
        {
            using (var journal = new MirrorJournal(System.IO.Path.Combine(directory, "orders.journal")))
            {
                var engine = new MirrorEngine(journal);
                var route = engine.Register(intent.Instance, "Paper|A", new CorrectionPolicy());
                engine.BindSource(intent.Instance, "Paper", "Lead", contract);
                host.GetField("engine", fields).SetValue(null, engine); host.GetField("journal", fields).SetValue(null, journal);
                host.GetField("lastRetentionSequence", fields).SetValue(null, -1L);
                host.GetField("nextRetirement", fields).SetValue(null, DateTime.MinValue);
                var settled = new MirrorRoute { Key = route.Key, Instance = route.Instance, Destination = route.Destination,
                    SourceContext = route.SourceContext.Copy(), Policy = new CorrectionPolicy() };
                settled.Trades.Add(intent.TradeKey, new MirrorTrade { Key = intent.TradeKey, Contract = contract.Key,
                    Terminal = true, Policy = new CorrectionPolicy() });
                var ticket = new MirrorTicket { Desired = intent.Copy(), Accepted = intent.Copy(), LeaderAccepted = intent.Copy(),
                    LeaderKey = primaryKey, FollowerKey = followerKey, LeaderState = MirrorState.Cancelled,
                    FollowerState = MirrorState.Cancelled, LeaderSeen = true, FollowerSeen = true, Closed = true };
                ticket.LeaderFills.Add(primaryKey, 0); ticket.FollowerFills.Add(followerKey, 0);
                ticket.LeaderFingerprints.Add(primaryKey, leader.PhysicalFingerprint);
                ticket.FollowerFingerprints.Add(followerKey, follower.PhysicalFingerprint);
                ticket.LeaderPhysicalTerms.Add(primaryKey, intent.Copy()); ticket.FollowerPhysicalTerms.Add(followerKey, intent.Copy());
                if (reviewedCancellation)
                {
                    ticket.ReviewedLeaderCancellation = reviewedLeader.PhysicalFingerprint;
                    ticket.ReviewedFollowerCancellation = reviewedFollower.PhysicalFingerprint;
                    ticket.CancellationReviewedUtc = rebuilt;
                    ticket.LeaderOcoIds.Add(primaryKey, string.Empty);
                    ticket.FollowerOcoIds.Add(followerKey, string.Empty);
                    settled.Trades[intent.TradeKey].Detached = true;
                    Check(MirrorSdkTerms.RepeatsReviewedCancellation(ticket, true, reviewedLeader, contract) &&
                        MirrorSdkTerms.RepeatsReviewedCancellation(ticket, false, reviewedFollower, contract),
                        "The rebuilt broker rows contain the exact cancellation evidence before retirement");
                }
                settled.Tickets.Add(intent.Key, ticket);
                route.LastEpisode = 1;
                engine.RestoreHistoricalTrade(settled); engine.Resume(route.Key);
                var retire = host.GetMethod("RetireObservedTrades", fields); var wait = System.Diagnostics.Stopwatch.StartNew();
                while (route.Trades.Count != 0 && wait.ElapsedMilliseconds < 5000)
                {
                    retire.Invoke(null, new object[] { clock }); clock = clock.AddSeconds(2);
                    System.Threading.Thread.Sleep(5);
                }
                Check(route.Trades.Count == 0 && route.Tickets.Count == 0 && engine.CurrentEpisode(intent.Instance) == 2,
                    "The host timer retires a settled ledger and preserves the strategy episode high-water mark");
            }
            using (var journal = new MirrorJournal(System.IO.Path.Combine(directory, "orders.journal")))
            {
                var engine = new MirrorEngine(journal);
                var route = engine.GetRoute("archived@Paper|A"); engine.RouteConnection(route.Key, true);
                var healthy = engine.Register("independent", "Paper|B", new CorrectionPolicy());
                var lane = new MirrorArchivedObservations(false);
                var accounts = new HashSet<string> { "Paper|A", "Paper|B" };
                Action<string, string> unexpected = (account, error) => { throw new Exception(account + " " + error); };
                Func<MirrorEngine, MirrorSdkOrder[], MirrorSdkOrder[]> review = (target, rows) => {
                    var result = new List<MirrorSdkOrder>(lane.Review(target, journal.History, rows, accounts, unexpected));
                    var wait = System.Diagnostics.Stopwatch.StartNew();
                    while (lane.Busy && wait.ElapsedMilliseconds < 5000)
                    { System.Threading.Thread.Sleep(5); result.AddRange(lane.Review(target, journal.History, new MirrorSdkOrder[0], accounts, unexpected)); }
                    if (lane.Busy) throw new Exception("Archived observations failed to drain");
                    return result.ToArray();
                };
                if (reviewedCancellation)
                {
                    var sourceLane = new MirrorArchivedObservations(true);
                    var primaries = new HashSet<string> { "Paper|Lead" };
                    Action<MirrorSdkOrder> reviewSource = row => {
                        var seen = new List<MirrorSdkOrder>(sourceLane.Review(engine, journal.History, new[] { row }, primaries, unexpected));
                        var cancellationLookup = System.Diagnostics.Stopwatch.StartNew();
                        while (sourceLane.Busy && cancellationLookup.ElapsedMilliseconds < 5000)
                        { System.Threading.Thread.Sleep(5); seen.AddRange(sourceLane.Review(engine, journal.History, new MirrorSdkOrder[0], primaries, unexpected)); }
                        Check(!sourceLane.Busy && seen.Count == 0, "A reviewed source alias never becomes an authored observation");
                    };
                    reviewSource(reviewedLeader);
                    Check(review(engine, new[] { reviewedFollower }).Length == 0 && !route.Paused && route.Trades.Count == 0,
                        "Repeated reviewed cancellations on both sides leave the settled ledger archived and the route available");
                    var working = SourceSnapshot("", true, 5, ETM_OrderState.eTM_OS_Submitted, rebuilt);
                    reviewSource(working);
                    var restored = route.Tickets[intent.Key];
                    Check(route.Paused && restored.LeaderState == MirrorState.Unknown && restored.LeaderFingerprints[primaryKey] == leader.PhysicalFingerprint &&
                        engine.MappedSource(intent.Instance, primaryKey, working.PhysicalFingerprint) == null,
                        "A rebuilt working leader restores its retired trade for review without changing the original ownership");
                    var lateFill = SourceSnapshot("", true, 6, ETM_OrderState.eTM_OS_Filled, rebuilt);
                    Set(lateFill, "Account", "A"); Set(lateFill, "FilledContracts", 1); Set(lateFill, "ExecPrice", (double?)27000);
                    Check(review(engine, new[] { lateFill, lateFill }).Length == 0 && restored.FollowerState == MirrorState.Unknown &&
                        route.Trades[intent.TradeKey].FollowerNet == 0 && !engine.Commands.Any() && !healthy.Paused,
                        "A changed follower alias isolates the affected route without allocating a fill or placing an order");
                    Check(engine.ArchiveSettled() == 0 && !engine.RetirementPending, "Unresolved alias activity keeps the trade available for operator review");
                    return;
                }
                Check(review(engine, new[] { follower }).Length == 0 && !route.Paused && route.Trades.Count == 0,
                    "A repeated terminal baseline after process restart keeps settled ownership on disk");
                var corrected = SourceSnapshot("", true, 6, ETM_OrderState.eTM_OS_Cancelled, leader.GeneratedDT);
                Set(corrected, "Account", "A"); Set(corrected, "StopPrice", (double?)27000.25);
                var comparison = new MirrorEngine(new FixtureJournal());
                var changedRoute = comparison.Register(intent.Instance, "Paper|A", new CorrectionPolicy());
                comparison.BindSource(intent.Instance, "Paper", "Lead", contract);
                Check(review(comparison, new[] { corrected }).Single() == corrected && changedRoute.Paused &&
                    changedRoute.Trades.Count == 1 && !comparison.Commands.Any(),
                    "Changed terminal terms with the same fill count restore the original ledger for review");
                var late = SourceSnapshot("", true, 6, ETM_OrderState.eTM_OS_Filled, leader.GeneratedDT);
                Set(late, "Account", "A"); Set(late, "FilledContracts", 1); Set(late, "ExecPrice", (double?)27000);
                var changed = review(engine, new[] { late, late });
                Check(changed.Length == 2 && route.Paused && !healthy.Paused && route.Trades.Count == 1,
                    "A late physical fill restores only the affected account and preserves duplicate receipts in order");
                host.GetField("engine", fields).SetValue(null, engine);
                host.GetMethod("ObserveFollowerBatch", fields).Invoke(null, new object[] { changed });
                Check(route.Trades[intent.TradeKey].FollowerNet == 1 && !engine.Commands.Any(),
                    "Two archived notifications allocate one execution through the normal host observer");
                var sources = new MirrorArchivedObservations(true);
                var selected = new HashSet<string> { "Paper|Lead", "Paper|Other" };
                var lateLeader = SourceSnapshot(MirrorWireIdentity.For(intent), false, 5, ETM_OrderState.eTM_OS_Filled, leader.GeneratedDT);
                Set(lateLeader, "FilledContracts", 1); Set(lateLeader, "ExecPrice", (double?)27000);
                var unrelated = SourceSnapshot("other strategy", false, 8, ETM_OrderState.eTM_OS_Submitted, clock);
                Set(unrelated, "Account", "Other");
                string filename = System.IO.Directory.GetFiles(journal.History.PhysicalDirectory(true, primaryKey, leader.PhysicalFingerprint)).Single();
                byte[] original = System.IO.File.ReadAllBytes(filename);
                System.IO.File.WriteAllText(filename, "corrupt fixture record");
                string fault = null;
                Action<string, string> isolate = (account, reason) => {
                    Check(account == "Paper|Lead", "Archive failures are scoped to the original source"); fault = reason;
                };
                var received = new List<MirrorSdkOrder>(sources.Review(engine, journal.History, new[] { lateLeader, unrelated }, selected, isolate));
                var timeout = System.Diagnostics.Stopwatch.StartNew();
                while (fault == null && timeout.ElapsedMilliseconds < 5000)
                { System.Threading.Thread.Sleep(5); received.AddRange(sources.Review(engine, journal.History, new MirrorSdkOrder[0], selected, isolate)); }
                Check(fault != null && sources.Waiting("Paper|Lead") && !sources.Waiting("Paper|Other") &&
                    received.Count == 1 && received[0] == unrelated, "Unreadable archived ownership retains its original notification while another source is observed");
                System.IO.File.WriteAllBytes(filename, original);
                timeout.Restart();
                while (sources.Busy && timeout.ElapsedMilliseconds < 8000)
                { System.Threading.Thread.Sleep(10); received.AddRange(sources.Review(engine, journal.History, new MirrorSdkOrder[0], selected, unexpected)); }
                Check(!sources.Busy && received.Count == 2 && received[1] == lateLeader,
                    "Repairing archived evidence releases the retained source notification without a new market event");
                host.GetMethod("ObserveRetainedSourceBatch", fields).Invoke(null, new object[] { new[] { lateLeader, lateLeader } });
                Check(route.Trades[intent.TradeKey].LeaderNet == 1 && route.Trades[intent.TradeKey].FollowerNet == 1 && !healthy.Paused && !engine.Commands.Any(),
                    "The monitor attributes a late leader fill after archive recovery without copying a duplicate order");
            }
        }
        finally
        {
            foreach (var field in oldFields) field.Key.SetValue(null, field.Value);
            if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true);
        }
    }

    private static void HostOperatorCloseOnMonitor()
    {
        var type = typeof(MirrorHostRegistration);
        Func<string, FieldInfo> field = name => type.GetField(name, BindingFlags.Static | BindingFlags.NonPublic);
        var instances = (IDictionary<string, MirrorHostRegistration>)field("Instances").GetValue(null);
        var requests = (IDictionary<PowerLanguage.Strategy.SignalObject, MirrorUiRequest>)field("Requests").GetValue(null);
        var election = (MirrorPumpElection)field("pumpElection").GetValue(null);
        var previousEngine = field("engine").GetValue(null); var previousJournal = field("journal").GetValue(null);
        var owner = (RecoverySignal)FormatterServices.GetUninitializedObject(typeof(RecoverySignal));
        GC.SuppressFinalize(owner);
        string instance = Guid.NewGuid().ToString("N"), pumpId = "fixture-monitor";
        var source = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(type);
        Set(source, "owner", owner); Set(source, "instance", instance);
        var monitor = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(type);
        Set(monitor, "pumpId", pumpId); Set(monitor, "pumpRegistered", true); Set(monitor, "pumping", true);
        var manager = new Manager();
        string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-close-" + instance);
        try
        {
            using (var journal = new MirrorJournal(System.IO.Path.Combine(directory, "orders.journal")))
            using (var feed = new MirrorSdkFeed(manager))
            {
                var clock = DateTime.UtcNow;
                var engine = new MirrorEngine(journal);
                field("engine").SetValue(null, engine); field("journal").SetValue(null, journal);
                var route = engine.Register(instance, "Paper|A", new CorrectionPolicy());
                var contract = FixtureBindings()["Paper"].Identity;
                engine.BindSource(instance, "Paper", "Lead", contract);
                var entry = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = contract.Key,
                    Kind = MirrorKind.Market, Side = 1, Quantity = 1, Tif = "DAY", Revision = 1 };
                engine.CommitFrame(instance, new[] { entry }, clock);
                // An isolated retained allocation on a shared follower. Seed only the input exposure
                // so the lookup uses the native adapter, real request queue, reducer and journal.
                var trade = route.Trades[entry.TradeKey]; trade.FollowerNet = 1;
                engine.Pause(route.Key, "Operator recovery");
                var other = engine.Register("other", "Paper|A", new CorrectionPolicy());
                instances.Add(instance, source); instances.Add("monitor", monitor);
                election.Register(pumpId);
                MirrorPumpLease lease;
                Check(election.TryEnter(pumpId, out lease), "The monitor holds the SDK lease for this recovery");
                using (lease)
                {
                    Set(monitor, "feed", feed); Set(monitor, "coverageEstablished", true);
                    MirrorSdkOrder[] baseline; long token;
                    Check(feed.TrySnapshot(out baseline, out token) && feed.AcknowledgeSnapshot(token), "The monitor feed has a reconciled baseline");
                    var snapshot = SourceSnapshot("manual close", true, 90, ETM_OrderState.eTM_OS_Filled, clock);
                    Set(snapshot, "Account", "A"); Set(snapshot, "Action", ETM_OrderAction.eTM_OA_Sell);
                    Set(snapshot, "FilledContracts", 1); Set(snapshot, "ExecPrice", (double?)27000);
                    var physical = FormatterServices.GetUninitializedObject(typeof(PowerLanguage.TradeManager.Order));
                    foreach (var property in new[] { "Profile", "Account", "OrderID", "Name", "MCBasedID", "BrokerBasedID", "BrokerSymbol",
                        "GeneratedDT", "IsManual", "Contracts", "FilledContracts", "Category", "Action", "Type", "TIF", "StopPrice", "ExecPrice", "State" })
                        Set(physical, "<" + property + ">k__BackingField", typeof(MirrorSdkOrder).GetField(property).GetValue(snapshot));
                    manager.Data.OrdersFixture.Items = new[] { (PowerLanguage.TradeManager.Order)physical };
                    Check(manager.Data.OrdersFixture.Items[0].Account == "A" && manager.Data.OrdersFixture.Items[0].OrderID == 90, "Fixture SDK history retains the requested follower identity");
                    // Another strategy previously used a filled manual sell to close one
                    // contract. Its physical order is still present in the SDK history.
                    var retired = new MirrorRoute { Key = other.Key, Instance = other.Instance,
                        Destination = other.Destination, SourceContext = route.SourceContext.Copy(), Policy = new CorrectionPolicy() };
                    foreach (int side in new[] { 1, -1 })
                    {
                        var terms = entry.Copy(); terms.Instance = other.Instance; terms.Trade = "old";
                        terms.Side = side; terms.Exit = side < 0; terms.Name = terms.Exit ? "allocated close" : "prior entry";
                        string key = terms.Exit ? "Paper|A|90" : "Paper|A|89";
                        var allocation = new MirrorTicket { Desired = terms, Accepted = terms, FollowerKey = key,
                            FollowerState = MirrorState.Filled, FollowerFilled = 1, Closed = true };
                        allocation.FollowerFills[key] = 1;
                        allocation.FollowerFingerprints[key] = terms.Exit ? feed.LookupPhysicalOrder("Paper", "A", 90).PhysicalFingerprint : "other-entry";
                        retired.Tickets.Add(terms.Key, allocation);
                    }
                    string oldTrade = other.Instance + "/old";
                    retired.Trades.Add(oldTrade, new MirrorTrade { Key = oldTrade, Contract = contract.Key,
                        Terminal = true, Policy = new CorrectionPolicy() });
                    var retention = journal.History.Retain(retired, 1);
                    var processClose = type.GetMethod("ProcessCloseLookup", BindingFlags.Instance | BindingFlags.NonPublic);
                    var wait = System.Diagnostics.Stopwatch.StartNew();
                    while (!retention.Complete && wait.ElapsedMilliseconds < 5000) System.Threading.Thread.Sleep(2);
                    Check(retention.Complete && retention.Failure == null, "Prior owner has a durable complete settled ledger");
                    MirrorUiState reply = null;
                    var request = new MirrorUiRequest { Action = MirrorUiAction.AttributeFollowerClose, Route = route.Key, Trade = trade.Key,
                        BrokerKey = "Paper|A|90", OperatorConfirmed = true, Reply = result => reply = result };
                    requests.Add(owner, request);
                    wait.Restart();
                    while (reply == null && wait.ElapsedMilliseconds < 5000)
                    { processClose.Invoke(monitor, null); if (reply == null) System.Threading.Thread.Sleep(2); }
                    Check(reply != null && reply.Message.Contains("already belongs to a retired") && trade.FollowerNet == 1 &&
                        !requests.ContainsKey(owner) && !engine.Commands.Any(), "A retired manual close cannot be allocated again to an overlapping strategy");
                    Set(physical, "<OrderID>k__BackingField", 91);
                    Set(physical, "<GeneratedDT>k__BackingField", clock.AddSeconds(1));
                    manager.Data.OrdersFixture.Items = new[] { (PowerLanguage.TradeManager.Order)physical };
                    request = new MirrorUiRequest { Action = MirrorUiAction.AttributeFollowerClose, Route = route.Key, Trade = trade.Key,
                        BrokerKey = "Paper|A|91", OperatorConfirmed = true, Reply = result => reply = result };
                    reply = null;
                    requests.Add(owner, request);
                    MirrorHostRegistration.ProcessRequests(owner);
                    Check(reply == null && requests.ContainsKey(owner) && trade.FollowerNet == 1, "Source without its own SDK delegates its close lookup to the elected monitor");
                    wait.Restart();
                    while (reply == null && wait.ElapsedMilliseconds < 5000)
                    { processClose.Invoke(monitor, null); if (reply == null) System.Threading.Thread.Sleep(2); }
                    Check(reply != null && reply.Message.StartsWith("Verified follower close") && !requests.ContainsKey(owner) &&
                        trade.FollowerNet == 0 && route.Paused && !other.Tickets.Any() && !engine.Commands.Any(),
                        "Monitor evidence allocates one close to the requesting strategy and leaves the shared follower isolated: " + (reply == null ? "missing reply" : reply.Message));
                    request.CreatedTimestamp -= 11L * System.Diagnostics.Stopwatch.Frequency;
                    requests.Add(owner, request); reply = null;
                    MirrorHostRegistration.ProcessRequests(owner);
                    Check(reply != null && reply.Message.Contains("could not verify") && !requests.ContainsKey(owner) &&
                        trade.FollowerNet == 0, "An unavailable observer cannot strand the requesting dialog or allocate a stale close");
                    var observeFollowers = type.GetMethod("ObserveFollowerBatch", BindingFlags.Static | BindingFlags.NonPublic);
                    var limit = SourceSnapshot("operator limit", true, 93, ETM_OrderState.eTM_OS_Submitted, clock);
                    Set(limit, "Account", "A");
                    Set(physical, "<OrderID>k__BackingField", 93);
                    Set(physical, "<State>k__BackingField", ETM_OrderState.eTM_OS_Submitted);
                    Set(physical, "<FilledContracts>k__BackingField", 0);
                    manager.Data.OrdersFixture.Items = new[] { (PowerLanguage.TradeManager.Order)physical };
                    var healthy = engine.Register("healthy", "Paper|B", new CorrectionPolicy());
                    engine.Resume(route.Key);
                    var admissions = (HashSet<MirrorHostRegistration>)field("newSources").GetValue(null);
                    admissions.Add(source);
                    type.GetMethod("ReviewNewSources", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(monitor, new object[] { null });
                    Check(route.Paused && route.Reason.Contains("Paper|A|93") && !healthy.Paused && !admissions.Contains(source),
                        "A newly attached strategy detects an already-working unallocated order without pausing a healthy follower: " + route.Reason);
                    observeFollowers.Invoke(null, new object[] { new[] { limit } });
                    Action resume = delegate {
                        reply = null;
                        requests.Add(owner, new MirrorUiRequest { Action = MirrorUiAction.Resume, Route = route.Key, Reply = value => reply = value });
                        MirrorHostRegistration.ProcessRequests(owner);
                        Check(reply == null, "Only the elected SDK observer can verify a follower's working orders");
                        type.GetMethod("ProcessResumeLookup", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(monitor, null);
                    };
                    resume();
                    Check(route.Paused && reply != null && reply.Message.Contains("Paper|A|93") && !engine.Commands.Any(),
                        "Resume must identify the still-working unallocated follower order and keep this account isolated");
                    var terminal = FormatterServices.GetUninitializedObject(typeof(PowerLanguage.TradeManager.Order));
                    Set(terminal, "<Profile>k__BackingField", "Paper"); Set(terminal, "<Account>k__BackingField", "A");
                    Set(terminal, "<OrderID>k__BackingField", 93); Set(terminal, "<State>k__BackingField", ETM_OrderState.eTM_OS_Cancelled);
                    manager.Data.OrdersFixture.Items = new[] { (PowerLanguage.TradeManager.Order)physical, (PowerLanguage.TradeManager.Order)terminal };
                    resume();
                    Check(route.Paused && !healthy.Paused && reply.Message.Contains("still ambiguous") && !engine.Commands.Any(),
                        "A working and a terminal row sharing a follower ID block explicit Resume only on the affected destination: " + reply.Message);
                    Set(terminal, "<Account>k__BackingField", "Lead"); Set(terminal, "<Name>k__BackingField", MirrorWireIdentity.For(entry));
                    manager.Data.OrdersFixture.Items = new[] { (PowerLanguage.TradeManager.Order)terminal, (PowerLanguage.TradeManager.Order)terminal };
                    resume();
                    Check(route.Paused && !healthy.Paused && reply.Message.Contains("still ambiguous"),
                        "Duplicate terminal rows for an authored primary order block Resume even with an empty follower book: " + reply.Message);
                    manager.Data.OrdersFixture.OnRead = manager.Data.OrdersFixture.Clear;
                    manager.Data.OrdersFixture.Items = new PowerLanguage.TradeManager.Order[0];
                    resume();
                    Check(route.Paused && feed.NeedsSnapshot && reply.Message.Contains("baseline"),
                        "A reload during a clean-looking admission read cannot authorize Resume");
                    manager.Data.OrdersFixture.OnRead = null;
                    Check(feed.TrySnapshot(out baseline, out token) && feed.AcknowledgeSnapshot(token), "Recovery reviews resume after a fresh complete baseline");
                    var cancel = SourceSnapshot("operator limit", true, 93, ETM_OrderState.eTM_OS_Cancelled, clock);
                    Set(cancel, "Account", "A");
                    Set(physical, "<State>k__BackingField", ETM_OrderState.eTM_OS_Cancelled);
                    manager.Data.OrdersFixture.Items = new[] { (PowerLanguage.TradeManager.Order)physical };
                    observeFollowers.Invoke(null, new object[] { new[] { cancel } });
                    Check(route.Paused && other.Paused, "Cancelling the unallocated physical order does not resume either strategy");
                    resume();
                    Check(!route.Paused && other.Paused && !engine.Commands.Any(), "After cancellation only the explicitly resumed route can copy");
                    var missing = route.Tickets[entry.Key];
                    missing.FollowerKey = "Paper|A|94"; missing.FollowerSeen = true; missing.FollowerState = MirrorState.Working;
                    engine.Pause(route.Key, "Missing broker observation");
                    resume();
                    Check(route.Paused && !healthy.Paused && reply.Message.Contains("Paper|A|94"),
                        "Resume requires the broker to account for every retained working follower order");
                    var replacement = new MirrorUiRequest { Action = MirrorUiAction.Read };
                    requests.Add(owner, replacement); reply = null;
                    type.GetMethod("FinishRequest", BindingFlags.Static | BindingFlags.NonPublic)
                        .Invoke(null, new object[] { owner, request, null, "stale recovery", monitor, null, null });
                    Check(reply == null && ReferenceEquals(requests[owner], replacement), "A stale recovery completion cannot consume the next UI request");
                }
            }
        }
        finally
        {
            election.Retire(pumpId); instances.Remove(instance); instances.Remove("monitor"); requests.Remove(owner);
            field("engine").SetValue(null, previousEngine); field("journal").SetValue(null, previousJournal);
            if (System.IO.Directory.Exists(directory)) System.IO.Directory.Delete(directory, true);
        }
    }

    private static void HostStoppedSourceFollower()
    {
      foreach (bool cold in new[] { false, true })
      {
        var clock = DateTime.UtcNow; var journal = new FixtureJournal(); var engine = new MirrorEngine(journal);
        string instance = Guid.NewGuid().ToString("N"), other = Guid.NewGuid().ToString("N");
        var bindings = FixtureBindings(); var identity = bindings["Paper"].Identity;
        var route = engine.Register(instance, "Paper|A", new CorrectionPolicy());
        var order = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = identity.Key,
            Kind = MirrorKind.Stop, Side = 1, Quantity = 1, StopTicks = 108000, Tif = "GTC", Revision = 1 };
        if (cold) engine.BindSource(instance, "Paper", "Lead", identity);
        engine.CommitFrame(instance, new[] { order }, clock);
        engine.ObserveLeader(new MirrorObservation { Terms = order.Copy(), BrokerKey = "Paper|Lead|1", State = MirrorState.Working,
            Sequence = engine.NextObservationSequence(), AtUtc = clock });
        engine.Tick(clock); var command = engine.Ready(clock, 10).Single(); engine.Sent(command.Id, "Paper|A|101");
        engine.Pause(route.Key, "Source stopped; follower observation continues");
        var type = typeof(MirrorHostRegistration); var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = field.GetValue(null);
        var instances = (IDictionary<string, MirrorHostRegistration>)type.GetField("Instances", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        var remaining = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(type);
        Set(remaining, "contractBindings", bindings); Set(remaining, "<Contract>k__BackingField", identity.Key);
        var observe = type.GetMethod("ObserveFollowerBatch", BindingFlags.Static | BindingFlags.NonPublic);
        var working = SourceSnapshot("", true, 101, ETM_OrderState.eTM_OS_Submitted, clock); Set(working, "Account", "A");
        var filled = SourceSnapshot("", true, 101, ETM_OrderState.eTM_OS_Filled, clock); Set(filled, "Account", "A");
        Set(filled, "FilledContracts", 1); Set(filled, "ExecPrice", (double?)27000);
        if (cold)
        {
            // Crash after the physical acknowledgement is durably identified.
            // A send without an acknowledgement remains an M6 uncertain-command
            // recovery case and must not gain implicit proof from a local ID.
            engine.ObserveFollower(route.Key, order.Key, new MirrorObservation { BrokerKey = "Paper|A|101", Terms = order.Copy(),
                PhysicalFingerprint = working.PhysicalFingerprint, State = MirrorState.Working,
                Sequence = engine.NextObservationSequence(), AtUtc = clock });
            engine = new MirrorEngine(journal); route = engine.Routes.Single();
        }
        try
        {
            field.SetValue(null, engine); if (!cold) instances.Add(other, remaining);
            observe.Invoke(null, new object[] { new[] { working } });
            Check(route.Tickets[order.Key].FollowerSeen && route.Tickets[order.Key].Pending == null,
                "Mapped follower acknowledgement reconciles without its original source (cold=" + cold + ", reason=" + route.Reason + ")");
            observe.Invoke(null, new object[] { new[] { filled, filled } });
            Check(route.Trades.Values.Single().FollowerNet == 1 && route.Paused,
                "An isolated stopped source receives its late follower fill exactly once without resuming or copying a different strategy (cold=" + cold + ")");
            Check(!engine.Commands.Any(), "Follower reconciliation emits no financial command when its source is stopped");
            Set(filled, "MCSymbol", "MNQH7"); Set(filled, "BrokerSymbol", "MNQH7");
            observe.Invoke(null, new object[] { new[] { filled } });
            Check(route.Trades.Values.Single().FollowerNet == 1 && route.Reason.Contains("retained dated contract"),
                "A retained physical key cannot authorize a different dated contract while its source is absent");
        }
        finally { instances.Remove(other); field.SetValue(null, previous); }
      }
    }

    private static void HostDeselectedAccountActivity()
    {
        var engine = new MirrorEngine(new FixtureJournal()); string instance = Guid.NewGuid().ToString("N");
        var inactive = engine.Register(instance, "Paper|B", new CorrectionPolicy());
        var active = engine.Register(instance, "Paper|A", new CorrectionPolicy());
        engine.ConfigureFollowers(instance, new[] { active.Destination }, new CorrectionPolicy());
        var type = typeof(MirrorHostRegistration); var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = field.GetValue(null);
        var instances = (IDictionary<string, MirrorHostRegistration>)type.GetField("Instances", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        var registration = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(type);
        var bindings = FixtureBindings(); Set(registration, "contractBindings", bindings);
        Set(registration, "<Contract>k__BackingField", bindings["Paper"].Identity.Key); Set(registration, "<Tick>k__BackingField", .25);
        var position = (MirrorSdkPosition)FormatterServices.GetUninitializedObject(typeof(MirrorSdkPosition));
        Set(position, "Profile", "Paper"); Set(position, "Account", "B"); Set(position, "MCSymbol", "MNQZ6"); Set(position, "BrokerSymbol", "MNQZ6"); Set(position, "Net", 1);
        try
        {
            field.SetValue(null, engine); instances.Add(instance, registration);
            type.GetMethod("ReconcilePositions", BindingFlags.Static | BindingFlags.NonPublic)
                .Invoke(null, new object[] { new[] { position }, true, true, DateTime.UtcNow });
            Check(!inactive.Paused && !active.Paused,
                "A released account's unrelated primary position does not inherit the former follower account-net obligation");
            var primary = SourceSnapshot("another primary", false, 77, ETM_OrderState.eTM_OS_Submitted, DateTime.UtcNow);
            Set(primary, "Account", "B");
            type.GetMethod("ObserveFollowerBatch", BindingFlags.Static | BindingFlags.NonPublic).Invoke(null, new object[] { new[] { primary } });
            Check(!inactive.Paused && !active.Paused && inactive.Tickets.Count == 0,
                "Unmapped activity on a deselected account is ignored while retained physical mappings remain independently attributable");
        }
        finally { instances.Remove(instance); field.SetValue(null, previous); }
    }

    private static Dictionary<string, MirrorContractBinding> FixtureBindings()
    {
        var identity = MirrorContractIdentity.Future("MNQZ6", "MNQ", "CME", "USD", new DateTime(2026, 12, 18), 25, .01, 2);
        return new Dictionary<string, MirrorContractBinding> {
            { "Paper", new MirrorContractBinding(identity, new MCSymbolInfo(), "fixture-profile", "MNQZ6") } };
    }


    private static void HostNativeChartPriceBasis()
    {
        var host = typeof(MirrorHostRegistration);
        var create = host.GetMethod("NativeBasis", BindingFlags.Static | BindingFlags.NonPublic);
        var match = host.GetMethod("MatchNativePriceBasis", BindingFlags.Static | BindingFlags.NonPublic);
        var legacy = host.GetMethod("MatchNative", BindingFlags.Static | BindingFlags.NonPublic);
        foreach (int side in new[] {1,-1})
        foreach (var kind in new[] {MirrorNativeKind.StopLoss, MirrorNativeKind.ProfitTarget})
        foreach (var mode in new[] {MirrorNativeMode.PerContract, MirrorNativeMode.PerPosition})
        foreach (int index in new[] {0,1,2,3})
        foreach (bool partial in new[] {false,true})
        {
            var at = DateTime.UtcNow; string instance = Guid.NewGuid().ToString("N");
            var engine = new MirrorEngine(new FixtureJournal());
            var route = engine.Register(instance,"Paper|A",new CorrectionPolicy());
            var entry = new MirrorOrder {Instance=instance,Trade="1",Name="entry",Contract=FixtureBindings()["Paper"].Identity.Key,
                Kind=MirrorKind.Market,Side=side,Quantity=4,Tif="GTC",Revision=1};
            var rule = new MirrorNativeDirective {Instance=instance,Trade="1",Kind=kind,Mode=mode,ChartPointValue=2,Tick=.25,
                Amount=new[] {2000d,2000.1,2000.4,2000.25}[index],Revision=1};
            engine.CommitFrame(instance,new[] {entry},at,new[] {rule});
            engine.ObserveLeader(new MirrorObservation {Terms=entry,BrokerKey="Paper|Lead|1",PhysicalFingerprint="entry-1",
                Sequence=1,State=MirrorState.Filled,Filled=4,AverageTicks=106057.25,AtUtc=at});
            if(partial)
            {
                var exit=entry.Copy();exit.Name="partial";exit.Exit=true;exit.Side=-side;exit.Quantity=3;
                engine.CommitFrame(instance,new[] {exit},at,new[] {rule});
                engine.ObserveLeader(new MirrorObservation {Terms=exit,BrokerKey="Paper|Lead|2",PhysicalFingerprint="exit-2",
                    Sequence=2,State=MirrorState.Filled,Filled=3,AverageTicks=106060,AtUtc=at});
            }
            int quantity=partial?1:4;
            // Independent literals from the installed long/short native amount
            // probes. The per-position fixture uses its authored position of4.
            long distance=mode==MirrorNativeMode.PerContract ? (index==0?4000:4001) : (index==0?1000:1001);
            long price=106058+side*distance*(kind==MirrorNativeKind.ProfitTarget?1:-1);
            var row=SourceSnapshot(kind==MirrorNativeKind.StopLoss?"Stop Loss":"Profit Target",false,3,ETM_OrderState.eTM_OS_Submitted,at);
            Set(row,"Contracts",quantity);Set(row,"Type",ETM_OrderType.eTM_OT_Exit);
            Set(row,"Action",side>0?ETM_OrderAction.eTM_OA_Sell:ETM_OrderAction.eTM_OA_Buy);
            Set(row,"Category",kind==MirrorNativeKind.StopLoss?ETM_OrderCategory.eTM_OC_Stop:ETM_OrderCategory.eTM_OC_Limit);
            Set(row,"StopPrice",kind==MirrorNativeKind.StopLoss?(double?)(price*.25):null);
            Set(row,"LimitPrice",kind==MirrorNativeKind.ProfitTarget?(double?)(price*.25):null);
            Set(row,"OCOGroupID","native-basis-group");
            var basis=create.Invoke(null,new object[]{rule,1,side*4,106058d});
            Func<object,MirrorOrder> validate=b=> (MirrorOrder)match.Invoke(null,new object[]{route,entry.Contract,.25,row,null,null,instance,b});
            bool rejected=false;
            try{legacy.Invoke(null,new object[]{route,entry.Contract,.25,row,null,null,instance});}
            catch(TargetInvocationException error){rejected=error.InnerException is InvalidOperationException;}
            Check(rejected,"The old raw-broker-average matcher reproduces the fractional entry/rounding rejection");
            var original=rule.Copy();var accepted=validate(basis);
            Check(accepted!=null&&accepted.Quantity==quantity&&accepted.Side==-side&&accepted.NativeKind==kind,
                "A captured single-signal chart basis binds only the correct owned exposure");
            Check((kind==MirrorNativeKind.StopLoss?accepted.StopTicks:accepted.LimitTicks)==price,
                "The exact observed primary price is retained, including fractional distance rounding");
            Check(rule.SameTerms(original)&&rule.Revision==original.Revision&&!engine.Commands.Any(),
                "Price normalization does not rewrite the original native amount/mode or submit an order");
            string field=kind==MirrorNativeKind.StopLoss?"StopPrice":"LimitPrice";
            Set(row,field,(double?)((price+1)*.25));rejected=false;
            try{validate(basis);}catch(TargetInvocationException error){rejected=error.InnerException is InvalidOperationException;}
            Check(rejected,"A one-tick unrequested/manual price difference is rejected; there is no price tolerance");
            Set(row,field,(double?)(price*.25));
            if(side==1&&kind==MirrorNativeKind.StopLoss&&mode==MirrorNativeMode.PerContract&&index==0&&!partial)
            {
                foreach(var values in new[]{new object[]{2,4,106058d},new object[]{1,0,106058d},new object[]{1,4,double.NaN},
                    new object[]{1,4,double.PositiveInfinity},new object[]{1,4,0d},new object[]{1,4,106057.25}})
                    Check(create.Invoke(null,new[]{(object)rule,values[0],values[1],values[2]})==null,
                        "Ambiguous signal count, flat/invalid sample or fractional chart average cannot create a price proof");
                foreach(string variation in new[]{"instance","trade","revision","generation","amount","mode","tick","point value","opposite side","unfilled quantity","manual"})
                {
                    var other=rule.Copy();int signed=4;
                    if(variation=="instance")other.Instance="other";
                    if(variation=="trade")other.Trade="other";
                    if(variation=="revision")other.Revision++;
                    if(variation=="generation")other.Generation++;
                    if(variation=="amount")other.Amount++;
                    if(variation=="mode")other.Mode=MirrorNativeMode.PerPosition;
                    if(variation=="tick")other.Tick=.5;
                    if(variation=="point value")other.ChartPointValue=20;
                    if(variation=="opposite side")signed=-4;
                    if(variation=="unfilled quantity")signed=5;
                    if(variation=="manual")Set(row,"IsManual",true);
                    var wrong=create.Invoke(null,new object[]{other,1,signed,106058d});rejected=false;
                    try{validate(wrong);}catch(TargetInvocationException error){rejected=error.InnerException is InvalidOperationException;}
                    Check(rejected,"A native chart price proof cannot authorize "+variation);
                    Set(row,"IsManual",false);
                }
                var session=rule.Copy();session.Kind=MirrorNativeKind.SessionExit;
                Check(create.Invoke(null,new object[]{session,1,4,106058d})==null,"Session exits do not invent a price basis");
                var disabled=rule.Copy();disabled.Wanted=false;
                Check(create.Invoke(null,new object[]{disabled,1,4,106058d})==null,"A withdrawn native instruction cannot produce a new price proof");
                var addition=entry.Copy();addition.Name="second entry";addition.Quantity=1;
                engine.CommitFrame(instance,new[]{addition},at,new[]{rule});
                engine.ObserveLeader(new MirrorObservation{Terms=addition,BrokerKey="Paper|Lead|4",PhysicalFingerprint="entry-4",
                    Sequence=3,State=MirrorState.Filled,Filled=1,AverageTicks=106058,AtUtc=at});
                Set(row,"Contracts",5);var multiple=create.Invoke(null,new object[]{rule,1,5,106058d});rejected=false;
                try{validate(multiple);}catch(TargetInvocationException error){rejected=error.InnerException.Message.Contains("Per-entry native");}
                Check(rejected,"Multiple per-contract entry children require explicit entry attribution rather than a blended position price");
            }
        }
    }

    private static void HostMappedNativeAmendmentAfterClose()
    {
        foreach (int side in new[] { 1, -1 })
        foreach (var mode in new[] { MirrorNativeMode.PerContract, MirrorNativeMode.PerPosition })
        foreach (bool stopCloses in new[] { true, false })
        foreach (bool sameBatch in new[] { true, false })
        foreach (bool cancellationOnly in new[] { false, true })
        foreach (bool oldSiblingPrice in new[] { false, true })
        {
            var clock = DateTime.UtcNow; var engine = new MirrorEngine(new FixtureJournal());
            string instance = Guid.NewGuid().ToString("N");
            var route = engine.Register(instance, "Paper|A", new CorrectionPolicy { QuantityMode = MirrorQuantityMode.FixedInitial, FixedQuantity = 1 });
            var order = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = FixtureBindings()["Paper"].Identity.Key,
                Kind = MirrorKind.Market, Side = side, Quantity = 4, Tif = "GTC", Revision = 1 };
            var host = typeof(MirrorHostRegistration); var field = host.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
            var priorEngine = field.GetValue(null); var identities = host.GetField("sourceIdentities", BindingFlags.Static | BindingFlags.NonPublic);
            var priorIdentities = identities.GetValue(null);
            var registration = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(host);
            Set(registration, "instance", instance); Set(registration, "sourceProfile", "Paper"); Set(registration, "sourceAccount", "Lead");
            Set(registration, "<Tick>k__BackingField", .25); Set(registration, "<Contract>k__BackingField", order.Contract);
            Set(registration, "known", new Dictionary<string, MirrorOrder>()); Set(registration, "contractBindings", FixtureBindings());
            var observe = host.GetMethod("ObserveBatch", BindingFlags.Instance | BindingFlags.NonPublic);
            Action<MirrorSdkOrder[]> capture = rows => observe.Invoke(registration, new object[] { rows });
            Action<MirrorSdkOrder> metadata = row => { Set(row, "Workspace", "fixture.wsp"); Set(row, "NativeStrategyId", "123"); Set(row, "NativeChartId", (int?)123); };
            Func<bool, double, int, ETM_OrderState, MirrorSdkOrder> child = (stop, amount, quantity, state) => {
                var row = SourceSnapshot(stop ? "Stop Loss" : "Profit Target", false, stop ? 2 : 3, state, clock);
                metadata(row); Set(row, "Contracts", quantity); Set(row, "Type", ETM_OrderType.eTM_OT_Exit);
                Set(row, "Action", side > 0 ? ETM_OrderAction.eTM_OA_Sell : ETM_OrderAction.eTM_OA_Buy);
                Set(row, "Category", stop ? ETM_OrderCategory.eTM_OC_Stop : ETM_OrderCategory.eTM_OC_Limit);
                double distance = amount / 2 / (mode == MirrorNativeMode.PerPosition ? 4 : 1);
                double price = 27000 + side * distance * (stop ? -1 : 1);
                Set(row, "StopPrice", stop ? (double?)price : null); Set(row, "LimitPrice", stop ? null : (double?)price);
                Set(row, "OCOGroupID", "mapped-native-oco");
                if (state == ETM_OrderState.eTM_OS_Filled) { Set(row, "FilledContracts", quantity); Set(row, "ExecPrice", (double?)price); }
                return row;
            };
            try
            {
                field.SetValue(null, engine); identities.SetValue(null, new MirrorSourceIdentityRegistry());
                var stopRule = new MirrorNativeDirective { Instance = instance, Trade = "1", Kind = MirrorNativeKind.StopLoss,
                    Amount = 2000, ChartPointValue = 2, Tick = .25, Mode = mode, Revision = 1 };
                var targetRule = stopRule.Copy(); targetRule.Kind = MirrorNativeKind.ProfitTarget;
                registration.Commit(new[] { order }, new[] { stopRule, targetRule });
                var parent = SourceSnapshot(MirrorWireIdentity.For(order), false, 1, ETM_OrderState.eTM_OS_Filled, clock); metadata(parent);
                Set(parent, "Category", ETM_OrderCategory.eTM_OC_Market); Set(parent, "Contracts", 4);
                Set(parent, "Action", side > 0 ? ETM_OrderAction.eTM_OA_Buy : ETM_OrderAction.eTM_OA_Sell);
                Set(parent, "FilledContracts", 4); Set(parent, "ExecPrice", (double?)27000);
                capture(new[] { parent });
                capture(new[] { child(true, 2000, 4, ETM_OrderState.eTM_OS_Submitted), child(false, 2000, 4, ETM_OrderState.eTM_OS_Submitted) });
                Check(route.Tickets.Count == 3 && !route.Trades[order.TradeKey].External, "Both initial native children have exact physical ownership");
                stopRule.Amount = targetRule.Amount = 2; stopRule.Revision = targetRule.Revision = 2;
                registration.Commit(new MirrorOrder[0], new[] { stopRule, targetRule });
                var closed = child(stopCloses, 2, 4, ETM_OrderState.eTM_OS_Filled);
                double siblingAmount = oldSiblingPrice ? 2000 : 2;
                var amended = child(!stopCloses, siblingAmount, 4, ETM_OrderState.eTM_OS_Submitted);
                var reduced = child(!stopCloses, siblingAmount, 1, ETM_OrderState.eTM_OS_Submitted);
                var cancelled = child(!stopCloses, siblingAmount, 1, ETM_OrderState.eTM_OS_Cancelled);
                if (sameBatch) capture(cancellationOnly ? new[] { closed, cancelled } : new[] { closed, amended, reduced, cancelled });
                else { capture(new[] { closed }); if (!cancellationOnly) { capture(new[] { amended }); capture(new[] { reduced }); } capture(new[] { cancelled }); }
                var trade = route.Trades[order.TradeKey];
                var pending = (List<MirrorSdkOrder>)host.GetField("sourcePending", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(registration);
                Check(trade.Terminal && trade.LeaderNet == 0 && trade.FollowerNet == 0 && !trade.External && !route.Paused,
                    "A mapped native sibling's authored amendment/reduction/cancellation after its owned peer closes must retain healthy attribution");
                Check(pending.Count == 0 && !engine.Commands.Any(), "Closed native metadata creates no follower order and leaves no stale attribution inbox");
                var sibling = route.Tickets.Values.Single(ticket => ticket.Desired.NativeKind == (stopCloses ? MirrorNativeKind.ProfitTarget : MirrorNativeKind.StopLoss));
                Check(sibling.LeaderState == MirrorState.Cancelled && sibling.LeaderAccepted.Quantity == 1,
                    "Late native cancellation retains the actual reduced physical terms");
                engine.Tick(clock.AddSeconds(1));
                Check(!engine.Commands.Any() && !trade.External, "Reconciling closed metadata cannot create a follower order");
                if (side == 1 && mode == MirrorNativeMode.PerContract && stopCloses && !sameBatch && !cancellationOnly && !oldSiblingPrice)
                {
                    var match = host.GetMethod("MatchNative", BindingFlags.Static | BindingFlags.NonPublic);
                    var mapped = engine.MappedSource(instance, "Paper|Lead|3", cancelled.PhysicalFingerprint);
                    Func<MirrorSdkOrder, object> validate = row => match.Invoke(null, new object[] {
                        route, order.Contract, .25, row, MirrorSdkTerms.Read(row, mapped, .25), mapped, instance });
                    foreach (string variation in new[] { "manual", "missing group", "changed group", "reused ID", "unexpected fill", "increased quantity", "detached" })
                    {
                        var probe = child(false, 2, 4, ETM_OrderState.eTM_OS_Submitted);
                        if (variation == "manual") Set(probe, "IsManual", true);
                        if (variation == "missing group") Set(probe, "OCOGroupID", "");
                        if (variation == "changed group") Set(probe, "OCOGroupID", "other-group");
                        if (variation == "reused ID") Set(probe, "BrokerBasedID", "reused-order-ID");
                        if (variation == "unexpected fill") { Set(probe, "FilledContracts", 1); Set(probe, "ExecPrice", (double?)27001); }
                        if (variation == "increased quantity") Set(probe, "Contracts", 5);
                        bool detached = trade.Detached;
                        try { if (variation == "detached") trade.Detached = true;
                            Check(validate(probe) == null, "Closed native basis must not authorize " + variation);
                        } finally { trade.Detached = detached; }
                    }
                    foreach (string variation in new[] { "wrong price", "changed duration" })
                    {
                        var probe = child(false, 2, 4, ETM_OrderState.eTM_OS_Submitted);
                        if (variation == "wrong price") Set(probe, "LimitPrice", (double?)27001.25);
                        else Set(probe, "TIF", ETM_OrderTIF.eTM_TIF_DAY);
                        bool rejected = false;
                        try { validate(probe); }
                        catch (TargetInvocationException error) { rejected = error.InnerException is InvalidOperationException; }
                        Check(rejected, "Authored native evidence cannot bless " + variation);
                    }
                    var peer = route.Tickets.Values.Single(ticket => ticket.Desired.NativeKind == MirrorNativeKind.StopLoss);
                    var proof = peer.LeaderFills.ToArray(); peer.LeaderFills.Clear();
                    try { Check(validate(child(false, 2, 4, ETM_OrderState.eTM_OS_Submitted)) == null,
                        "Source flatness alone cannot replace an owned peer execution"); }
                    finally { foreach (var fill in proof) peer.LeaderFills.Add(fill.Key, fill.Value); }
                    Check(!engine.Commands.Any() && !trade.External && trade.LeaderNet == 0,
                        "Rejected closed-native metadata does not mutate ownership or issue an order");
                }

            }
            finally { field.SetValue(null, priorEngine); identities.SetValue(null, priorIdentities); }
        }
    }

    private static void HostNativeCancelledBeforeAttribution()
    {
      foreach (bool sameBatch in new[] { false, true })
      {
        var clock = DateTime.UtcNow; var engine = new MirrorEngine(new FixtureJournal());
        string instance = Guid.NewGuid().ToString("N"); var route = engine.Register(instance, "Paper|A", new CorrectionPolicy());
        var order = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = FixtureBindings()["Paper"].Identity.Key,
            Kind = MirrorKind.Stop, Side = 1, Quantity = 1, StopTicks = 108000, Tif = "GTC", Revision = 1 };
        string wire = MirrorWireIdentity.For(order);
        var type = typeof(MirrorHostRegistration); var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = field.GetValue(null);
        var identities = type.GetField("sourceIdentities", BindingFlags.Static | BindingFlags.NonPublic); var priorIdentities = identities.GetValue(null);
        var registration = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(type);
        Set(registration, "instance", instance); Set(registration, "sourceProfile", "Paper"); Set(registration, "sourceAccount", "Lead");
        Set(registration, "<Tick>k__BackingField", .25); Set(registration, "<Contract>k__BackingField", order.Contract);
        Set(registration, "known", new Dictionary<string, MirrorOrder>());
        Set(registration, "contractBindings", FixtureBindings());
        var observe = type.GetMethod("ObserveBatch", BindingFlags.Instance | BindingFlags.NonPublic);
        Action<MirrorSdkOrder[]> capture = values => observe.Invoke(registration, new object[] { values });
        Action<MirrorSdkOrder> metadata = value => { Set(value, "Workspace", "fixture.wsp"); Set(value, "NativeStrategyId", "123"); Set(value, "NativeChartId", (int?)123); };
        Func<ETM_OrderState, MirrorSdkOrder> target = state => {
            var value = SourceSnapshot("Profit Target", false, 3, state, clock); metadata(value);
            Set(value, "Type", ETM_OrderType.eTM_OT_Exit); Set(value, "Action", ETM_OrderAction.eTM_OA_Sell);
            Set(value, "Category", ETM_OrderCategory.eTM_OC_Limit); Set(value, "StopPrice", null); Set(value, "LimitPrice", (double?)27001);
            Set(value, "OCOGroupID", "fixture-bracket"); return value;
        };
        try
        {
            field.SetValue(null, engine); identities.SetValue(null, new MirrorSourceIdentityRegistry());
            var rule = new MirrorNativeDirective { Instance = instance, Trade = "1", Kind = MirrorNativeKind.ProfitTarget, Amount = 2,
                ChartPointValue = 2, Tick = .25, Mode = MirrorNativeMode.PerContract, Revision = 1 };
            var stopRule = rule.Copy(); stopRule.Kind = MirrorNativeKind.StopLoss; stopRule.Amount = 4;
            registration.Commit(new[] { order }, new[] { stopRule, rule });
            var parent = SourceSnapshot(wire, false, 1, ETM_OrderState.eTM_OS_Filled, clock); metadata(parent);
            Set(parent, "FilledContracts", 1); Set(parent, "ExecPrice", (double?)27000);
            capture(new[] { parent });
            // Reproduce the installed sequence: an attributed native stop has
            // already flattened the source before its sibling's first working
            // acknowledgement. No target exposure is available to authorize.
            var stop = SourceSnapshot("Stop Loss", false, 2, ETM_OrderState.eTM_OS_Filled, clock); metadata(stop);
            Set(stop, "Type", ETM_OrderType.eTM_OT_Exit); Set(stop, "Action", ETM_OrderAction.eTM_OA_Sell);
            Set(stop, "StopPrice", (double?)26998); Set(stop, "OCOGroupID", "fixture-bracket");
            Set(stop, "FilledContracts", 1); Set(stop, "ExecPrice", (double?)26997.5);
            capture(new[] { stop });
            Check(route.Trades.Values.Single().LeaderNet == 0, "The attributed native stop execution establishes source flatness before its sibling arrives");
            var working = target(ETM_OrderState.eTM_OS_Submitted); var cancelled = target(ETM_OrderState.eTM_OS_Cancelled);
            if (sameBatch) capture(new[] { working, cancelled });
            else { capture(new[] { working }); capture(new[] { cancelled }); }
            var pending = (List<MirrorSdkOrder>)type.GetField("sourcePending", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(registration);
            Check(pending.Count == 0 && route.Tickets.Count == 2,
                "An exact unfilled native cancellation retires its earlier deferred working snapshot without inventing a follower target (sameBatch=" + sameBatch + ")");
            capture(new MirrorSdkOrder[0]);
            Check(pending.Count == 0 && !route.Paused, "A terminal unseen native sibling cannot later time out from stale pending state");
            var changedPhysical = target(ETM_OrderState.eTM_OS_Submitted); Set(changedPhysical, "BrokerBasedID", "different-physical-order");
            capture(new[] { changedPhysical, cancelled });
            Check(pending.Count == 1, "A reused local ID cannot retire a different physical native order's unresolved acknowledgement");
            pending.Clear();
            var partial = target(ETM_OrderState.eTM_OS_PartiallyFilled); Set(partial, "FilledContracts", 1); Set(partial, "ExecPrice", (double?)27001);
            capture(new[] { partial, cancelled });
            Check(pending.Count == 1 && pending[0].FilledContracts == 1,
                "A zero-fill cancellation cannot erase an unresolved native execution");
            pending.Clear();
            var manual = target(ETM_OrderState.eTM_OS_Submitted); Set(manual, "IsManual", true); pending.Add(manual);
            capture(new[] { cancelled });
            Check(pending.Count == 0, "An unrelated manual native display record is ignored through the normal manual-action path");
        }
        finally { field.SetValue(null, previous); identities.SetValue(null, priorIdentities); }
      }
    }

    private static void ColdCombinedSourceHistory()
    {
        string directory = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "aq-combined-archive-" + Guid.NewGuid().ToString("N"));
        System.IO.Directory.CreateDirectory(directory);
        string path = System.IO.Path.Combine(directory, "orders.journal");
        var contract = FixtureBindings()["Paper"].Identity;
        var row = SourceSnapshot("", false, 374, ETM_OrderState.eTM_OS_Filled, DateTime.UtcNow);
        Set(row, "Category", ETM_OrderCategory.eTM_OC_Market); Set(row, "Action", ETM_OrderAction.eTM_OA_Sell);
        Set(row, "StopPrice", null); Set(row, "Contracts", 3); Set(row, "FilledContracts", 3); Set(row, "ExecPrice", (double?)27000);
        string key = "Paper|Lead|374";
        var close = new MirrorOrder { Instance = "archive-reversal", Trade = "1", Name = "Close", Contract = contract.Key,
            Kind = MirrorKind.Market, Side = -1, Quantity = 1, Tif = "GTC", Revision = 1, Exit = true, CombinedReversalQuantity = 3 };
        var opening = close.Copy(); opening.Trade = "2"; opening.Name = "Open"; opening.Quantity = 2; opening.Exit = false;
        close.ReversalPeer = opening.Key; opening.ReversalPeer = close.Key;
        Set(row, "Name", MirrorWireIdentity.For(opening));
        Func<MirrorOrder, string, MirrorRoute> snapshot = (terms, destination) => {
            var route = new MirrorRoute { Key = terms.Instance + "@" + destination, Instance = terms.Instance, Destination = destination,
                SourceContext = new MirrorSourceContext { Profile = "Paper", Account = "Lead", Contract = contract }, Policy = new CorrectionPolicy() };
            route.Trades.Add(terms.TradeKey, new MirrorTrade { Key = terms.TradeKey, Contract = contract.Key, Terminal = true, Policy = new CorrectionPolicy() });
            var ticket = new MirrorTicket { Desired = terms.Copy(), LeaderAccepted = terms.Copy(), LeaderKey = key,
                LeaderFilled = terms.Quantity, LeaderState = MirrorState.Filled, LeaderSeen = true, Closed = true,
                CombinedReversalFilled = terms.Exit ? 0 : 3, CombinedReversalValue = terms.Exit ? (double?)null : 324000 };
            ticket.LeaderFills.Add(key, terms.Quantity); ticket.LeaderFingerprints.Add(key, row.PhysicalFingerprint);
            ticket.LeaderPhysicalTerms.Add(key, terms.Copy()); ticket.LeaderValues.Add(key, terms.Quantity * 108000);
            route.Tickets.Add(terms.Key, ticket);
            var balance = terms.Copy(); balance.Name = "Balance"; balance.Side = 1; balance.Exit = !terms.Exit;
            balance.CombinedReversalQuantity = 0; balance.ReversalPeer = null;
            var opposite = new MirrorTicket { Desired = balance, LeaderAccepted = balance, LeaderKey = key + "-balance-" + terms.Trade,
                LeaderState = MirrorState.Filled, LeaderFilled = terms.Quantity, LeaderSeen = true, Closed = true };
            opposite.LeaderFills.Add(opposite.LeaderKey, terms.Quantity); opposite.LeaderFingerprints.Add(opposite.LeaderKey, "balance-proof");
            route.Tickets.Add(balance.Key, opposite);
            return route;
        };
        var snapshots = new[] { snapshot(close, "Paper|A"), snapshot(opening, "Paper|A"), snapshot(close, "Paper|B"), snapshot(opening, "Paper|B") };
        Action<MirrorHistoryStore.Work> wait = work => {
            var watch = System.Diagnostics.Stopwatch.StartNew();
            while (!work.Complete && watch.ElapsedMilliseconds < 5000) System.Threading.Thread.Sleep(2);
            if (!work.Complete || work.Failure != null) throw new Exception("Combined archive: " + work.Failure);
        };
        try
        {
            using (var journal = new MirrorJournal(path))
                for (int i = 0; i < snapshots.Length; ++i) wait(journal.History.Retain(snapshots[i], i + 1));
            using (var journal = new MirrorJournal(path))
            {
                var lookup = journal.History.Find(true, key, row.PhysicalFingerprint); wait(lookup);
                Check(lookup.Matches.Length == 4, "One physical reversal recovers its two authored legs on each selected follower");
                var engine = new MirrorEngine(new FixtureJournal());
                foreach (string destination in new[] { "Paper|A", "Paper|B" })
                { engine.Register(close.Instance, destination, new CorrectionPolicy()); engine.BindSource(close.Instance, "Paper", "Lead", contract); }
                Action<MirrorSdkOrder, bool> review = (observed, changed) => {
                    var lane = new MirrorArchivedObservations(true); var accounts = new HashSet<string> { "Paper|Lead" };
                    Action<string, string> isolate = (account, reason) => { throw new Exception(reason); };
                    var ready = new List<MirrorSdkOrder>(lane.Review(engine, journal.History, new[] { observed }, accounts, isolate));
                    var watch = System.Diagnostics.Stopwatch.StartNew();
                    while (lane.Busy && watch.ElapsedMilliseconds < 5000)
                    { System.Threading.Thread.Sleep(2); ready.AddRange(lane.Review(engine, journal.History, new MirrorSdkOrder[0], accounts, isolate)); }
                    Check(!lane.Busy && ready.Count == (changed ? 1 : 0), "Combined archive baseline releases only a changed physical receipt");
                };
                review(row, false);
                Check(engine.Routes.All(route => !route.Paused && route.Trades.Count == 0) && !engine.Commands.Any(),
                    "Unchanged cumulative three-contract reversal stays archived instead of resurrecting one- and two-contract legs");
                Set(row, "ExecPrice", (double?)27000.25); review(row, true);
                Check(engine.Routes.All(route => route.Paused && route.Trades.Count == 2) && !engine.Commands.Any(),
                    "A changed archived reversal restores both linked episodes for review without issuing commands");
            }
            // Two logical owners need mutual authored reversal proof; a coincident physical ID is insufficient.
            string negative = System.IO.Path.Combine(directory, "negative.journal");
            snapshots[1].Tickets[opening.Key].LeaderPhysicalTerms[key].ReversalPeer = "unrelated";
            using (var journal = new MirrorJournal(negative))
            {
                wait(journal.History.Retain(snapshots[0], 1)); wait(journal.History.Retain(snapshots[1], 2));
                var invalid = journal.History.Find(true, key, row.PhysicalFingerprint);
                var watch = System.Diagnostics.Stopwatch.StartNew();
                while (!invalid.Complete && watch.ElapsedMilliseconds < 5000) System.Threading.Thread.Sleep(2);
                Check(invalid.Complete && invalid.Failure != null, "Unrelated or mismatched source owners still fail closed");
            }
        }
        finally { System.IO.Directory.Delete(directory, true); }
    }

    private static void HostCombinedReversalNativeTarget()
    {
        var now = DateTime.UtcNow;
        string instance = Guid.NewGuid().ToString("N"), contract = FixtureBindings()["Paper"].Identity.Key;
        var engine = new MirrorEngine(new FixtureJournal());
        var isolated = engine.Register(instance, "Paper|B", new CorrectionPolicy());
        var route = engine.Register(instance, "Paper|A", new CorrectionPolicy());
        var entry = new MirrorOrder { Instance = instance, Trade = "1", Name = "Old", Contract = contract,
            Kind = MirrorKind.Market, Side = 1, Quantity = 1, Tif = "GTC", Revision = 1 };
        engine.CommitFrame(instance, new[] { entry }, now);
        engine.ObserveLeader(new MirrorObservation { Terms = entry, BrokerKey = "Paper|Lead|10",
            PhysicalFingerprint = "original-10", Sequence = 1, AtUtc = now, Filled = 1,
            AverageTicks = 108004, State = MirrorState.Filled });
        var close = entry.Copy(); close.Name = "Close"; close.Side = -1; close.Exit = true;
        var opening = entry.Copy(); opening.Name = "Open"; opening.Trade = "2"; opening.Side = -1;
        close.ReversalPeer = opening.Key; opening.ReversalPeer = close.Key;
        var target = new MirrorNativeDirective { Instance = instance, Trade = "1", Kind = MirrorNativeKind.ProfitTarget,
            Amount = 2, ChartPointValue = 2, Tick = .25, Mode = MirrorNativeMode.PerContract, Revision = 1 };
        engine.CommitFrame(instance, new[] { close, opening }, now.AddMilliseconds(100), new[] { target });

        var row = SourceSnapshot("Profit Target", false, 12, ETM_OrderState.eTM_OS_Submitted, now.AddMilliseconds(400));
        Set(row, "Type", ETM_OrderType.eTM_OT_Exit); Set(row, "Category", ETM_OrderCategory.eTM_OC_Limit);
        Set(row, "StopPrice", null); Set(row, "LimitPrice", (double?)26999);
        var match = typeof(MirrorHostRegistration).GetMethod("MatchNative", BindingFlags.Static | BindingFlags.NonPublic);
        Func<MirrorOrder> readTarget = () => (MirrorOrder)match.Invoke(null, new object[] { route, contract, .25, row, null, null, instance });
        Check(readTarget() == null, "An early buy exit cannot belong to the old long just because its size matches");

        var physical = opening.Copy(); physical.Quantity = 2;
        MirrorOrder accepted;
        string brokerKey = "Paper|Lead|11", fingerprint = "combined-11";
        var fillAt = now.AddMilliseconds(500);
        Check(engine.ObserveCombinedReversal(new MirrorObservation { Terms = physical, BrokerKey = brokerKey,
            PhysicalFingerprint = fingerprint, AtUtc = fillAt, Filled = 2, AverageTicks = 108001, State = MirrorState.Filled }, out accepted),
            "The host fixture has an authenticated combined reversal");
        Check(readTarget() == null && !route.Trades[opening.TradeKey].External,
            "A native target can wait for the split price without isolating the episode");
        engine.External(isolated, opening.TradeKey, "Unexplained position on follower B");
        var request = engine.CombinedEntryRequest(instance, opening.Key, fillAt);
        Check(request != null && engine.ObserveCombinedEntryBasis(instance, request, -1, 108000, fillAt.AddMilliseconds(200)),
            "A synthetic strategy broker sample supplies the independent opening price");
        var matched = readTarget();
        Check(matched != null && matched.Trade == opening.Trade && matched.Side == 1 && matched.Quantity == 1 &&
            matched.LimitTicks == 107996 && matched.NativeKind == target.Kind, "The SDK terms match the post-reversal target only");
        engine.CommitNativeAcceptance(matched, fillAt.AddMilliseconds(200));
        Check(route.Tickets.Values.Count(ticket => ticket.Desired.NativeKind.HasValue) == 1,
            "The host adapter retains the optional target without creating a stop");
        Check(isolated.Tickets[opening.Key].UnpricedLeaderFilled == 1,
            "The affected follower retains its unresolved ledger");
        var host = typeof(MirrorHostRegistration);
        var registration = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(host);
        Set(registration, "instance", instance); Set(registration, "<Tick>k__BackingField", .25);
        Set(registration, "<Contract>k__BackingField", contract);
        var engineField = host.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var prior = engineField.GetValue(null);
        try
        {
            engineField.SetValue(null, engine);
            var existing = (MirrorOrder)host.GetMethod("MatchNative", BindingFlags.Instance | BindingFlags.NonPublic)
                .Invoke(registration, new object[] { row, matched, matched, instance });
            Check(existing != null && existing.Key == matched.Key,
                "An isolated follower does not block independently matched native updates on the healthy route");
        }
        finally { engineField.SetValue(null, prior); }
    }

    private static void HostAuthoredInboxAndNative()
    {
      foreach (string scenario in new[] { "full fill", "partial fill", "delayed partial fill", "unmatched target quantity",
                                          "unmatched target price", "changed target TIF" })
      {
        int contracts = scenario.EndsWith("partial fill", StringComparison.Ordinal) || scenario == "unmatched target quantity" ? 2 : 1;
        var clock = DateTime.UtcNow; var engine = new MirrorEngine(new FixtureJournal());
        string instance = Guid.NewGuid().ToString("N");
        var policy = new CorrectionPolicy();
        if (scenario == "delayed partial fill" || scenario == "unmatched target quantity") policy.CommandTimeoutMs = 250;
        var inactive = engine.Register(instance, "Paper|Deselected", policy);
        var route = engine.Register(instance, "Paper|A", policy);
        engine.ConfigureFollowers(instance, new[] { "Paper|A" }, policy);
        var order = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = FixtureBindings()["Paper"].Identity.Key,
            Kind = MirrorKind.Stop, Side = 1, Quantity = contracts, StopTicks = 108000, Tif = "GTC", Revision = 1 };
        string wire = MirrorWireIdentity.For(order);
        var type = typeof(MirrorHostRegistration); var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = field.GetValue(null);
        var identities = type.GetField("sourceIdentities", BindingFlags.Static | BindingFlags.NonPublic); var priorIdentities = identities.GetValue(null);
        var registration = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(type);
        Set(registration, "instance", instance); Set(registration, "sourceProfile", "Paper"); Set(registration, "sourceAccount", "Lead");
        Set(registration, "<Tick>k__BackingField", .25); Set(registration, "<Contract>k__BackingField", order.Contract);
        Set(registration, "known", new Dictionary<string, MirrorOrder>());
        Set(registration, "contractBindings", FixtureBindings());
        var observe = type.GetMethod("ObserveBatch", BindingFlags.Instance | BindingFlags.NonPublic);
        Action<MirrorSdkOrder[]> capture = values => observe.Invoke(registration, new object[] { values });
        Action<MirrorSdkOrder> metadata = value => { Set(value, "Workspace", "fixture.wsp"); Set(value, "NativeStrategyId", "123"); Set(value, "NativeChartId", (int?)123); };
        var parent = SourceSnapshot(wire, false, 1, ETM_OrderState.eTM_OS_Submitted, clock); metadata(parent); Set(parent, "Contracts", contracts);
        try
        {
            field.SetValue(null, engine); identities.SetValue(null, new MirrorSourceIdentityRegistry());
            capture(new[] { parent });
            Check(route.Tickets.Count == 0 && ((List<MirrorSdkOrder>)type.GetField("sourcePending", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(registration)).Count == 1,
                "A source acknowledgement delivered before its complete authoring frame is retained, never silently dropped or dispatched");
            var stopRule = new MirrorNativeDirective { Instance = instance, Trade = "1", Kind = MirrorNativeKind.StopLoss, Amount = 4,
                ChartPointValue = 2, Tick = .25, Mode = MirrorNativeMode.PerContract, Revision = 1 };
            var targetRule = stopRule.Copy(); targetRule.Kind = MirrorNativeKind.ProfitTarget; targetRule.Amount = 2;
            registration.Commit(new[] { order }, new[] { stopRule, targetRule });
            capture(new MirrorSdkOrder[0]);
            Check(route.Tickets[order.Key].LeaderSeen,
                "The retained source acknowledgement is applied once its exact authored wire identity has committed");
            Func<string, int, bool, MirrorSdkOrder> native = (name, id, isTarget) => {
                var value = SourceSnapshot(name, false, id, ETM_OrderState.eTM_OS_Submitted, clock); metadata(value);
                Set(value, "MCBasedID", "native-mc-" + id); Set(value, "BrokerBasedID", "native-broker-" + id);
                Set(value, "Contracts", contracts);
                Set(value, "Type", ETM_OrderType.eTM_OT_Exit); Set(value, "Action", ETM_OrderAction.eTM_OA_Sell);
                Set(value, "Category", isTarget ? ETM_OrderCategory.eTM_OC_Limit : ETM_OrderCategory.eTM_OC_Stop);
                Set(value, "StopPrice", isTarget ? null : (double?)26998); Set(value, "LimitPrice", isTarget ? (double?)27001 : null);
                Set(value, "OCOGroupID", "fixture-bracket"); return value;
            };
            var stop = native("Stop Loss", 2, false); var target = native("Profit Target", 3, true);
            capture(new[] { stop, target });
            Check(route.Tickets.Count == 1,
                "Native children cannot infer entry exposure before their attributed parent's fill arrives");
            var fill = SourceSnapshot(wire, false, 1, ETM_OrderState.eTM_OS_Filled, clock); metadata(fill);
            Set(fill, "Contracts", contracts); Set(fill, "FilledContracts", contracts); Set(fill, "ExecPrice", (double?)27000);
            capture(new[] { fill });
            var nativeTickets = route.Tickets.Values.Where(ticket => ticket.Desired.NativeKind.HasValue).ToArray();
            Check(nativeTickets.Length == 2 && nativeTickets.All(ticket => ticket.LeaderSeen) && route.Trades.Values.Single().LeaderNet == contracts,
                "Previously deferred native children bind through exact activation identity, authored instructions and attributable entry cash basis");
            Check(inactive.Disabled && inactive.Tickets.Count == 0 && inactive.NativeInstructions.Count == 0,
                "The host native matcher uses a selected route even when an earlier retained route was deselected, and creates no inactive native children");
            Check(nativeTickets.Single(ticket => ticket.Desired.NativeKind == MirrorNativeKind.StopLoss).Desired.StopTicks == 107992 &&
                nativeTickets.Single(ticket => ticket.Desired.NativeKind == MirrorNativeKind.ProfitTarget).Desired.LimitTicks == 108004,
                "Host-native admission retains the actual stop and limit prices and their independently observed OCO relationship");
            if (scenario == "unmatched target price" || scenario == "changed target TIF" || scenario == "unmatched target quantity")
            {
                var original = nativeTickets.Single(ticket => ticket.Desired.NativeKind == MirrorNativeKind.ProfitTarget).Desired.Copy();
                if (scenario == "unmatched target price") Set(target, "LimitPrice", (double?)27001.25);
                else if (scenario == "changed target TIF") Set(target, "TIF", ETM_OrderTIF.eTM_TIF_DAY);
                else
                {
                    Set(target, "Contracts", 1);
                    Set(target, "ObservedUtc", DateTime.UtcNow);
                    capture(new[] { target });
                    Check(!route.Trades[original.TradeKey].External && !engine.Commands.Any(),
                        "A size reduction waits for the other native leg's potential partial execution");
                    System.Threading.Thread.Sleep(policy.CommandTimeoutMs + 10);
                }
                capture(scenario == "unmatched target quantity" ? new MirrorSdkOrder[0] : new[] { target });
                var trade = route.Trades[original.TradeKey];
                var retained = route.Tickets[original.Key];
                Check(trade.External && !route.Paused && retained.Desired.SameTerms(original) &&
                    retained.LeaderAccepted.SameTerms(original) && trade.LeaderNet == contracts && !engine.Commands.Any(),
                    "A mapped native " + scenario + " with IsManual=false isolates only its trade and retains the last authored terms");
                capture(new[] { target });
                Check(retained.Desired.Revision == original.Revision && engine.AdoptableRevision(route, trade) == null,
                    "A repeated unconfirmed native edit cannot supply a strategy revision");
                continue;
            }
            if (contracts == 2)
            {
                Set(stop, "Contracts", 1); Set(target, "FilledContracts", 1); Set(target, "ExecPrice", (double?)27001);
                if (scenario == "delayed partial fill")
                {
                    Set(stop, "ObservedUtc", DateTime.UtcNow);
                    capture(new[] { stop });
                    System.Threading.Thread.Sleep(policy.CommandTimeoutMs + 10);
                    Set(target, "ObservedUtc", DateTime.UtcNow);
                    capture(new[] { target });
                }
                else capture(new[] { stop, target });
                capture(new MirrorSdkOrder[0]);
                Check(!route.Trades.Values.Single().External && route.Trades.Values.Single().LeaderNet == 1 &&
                    nativeTickets.Single(ticket => ticket.Desired.NativeKind == MirrorNativeKind.StopLoss).Desired.Quantity == 1,
                    "A native source stop reduction delivered before its target's partial fill waits for the source exposure proof");
            }
            Set(stop, "State", ETM_OrderState.eTM_OS_Cancelled);
            Set(target, "State", ETM_OrderState.eTM_OS_Filled); Set(target, "FilledContracts", contracts); Set(target, "ExecPrice", (double?)27001);
            capture(new[] { stop, target }); engine.Tick(clock);
            Check(route.Trades.Values.Single().LeaderNet == 0 && !route.Trades.Values.Single().External &&
                !nativeTickets.Single(ticket => ticket.Desired.NativeKind == MirrorNativeKind.StopLoss).PendingLeaderCancellation,
                "A native target fill and earlier-delivered sibling cancellation reconcile through the strategy ledger without a manual-action false positive");
        }
        finally { field.SetValue(null, previous); identities.SetValue(null, priorIdentities); }
      }
    }

    private static void HostFollowerOcoOrdering(bool coalesced = false)
    {
        var clock = DateTime.UtcNow; var journal = new FixtureJournal(); var engine = new MirrorEngine(journal);
        string instance = Guid.NewGuid().ToString("N"); var route = engine.Register(instance, "Paper|A", new CorrectionPolicy());
        var shared = engine.Register("same-follower", "Paper|A", new CorrectionPolicy());
        var healthy = engine.Register("other-follower", "Paper|B", new CorrectionPolicy());
        var entry = new MirrorOrder { Instance = instance, Trade = "1", Name = "entry", Contract = FixtureBindings()["Paper"].Identity.Key,
            Kind = MirrorKind.Market, Side = 1, Quantity = 2, Tif = "GTC", Revision = 1 };
        engine.CommitFrame(instance, new[] { entry }, clock);
        engine.ObserveLeader(new MirrorObservation { Terms = entry.Copy(), BrokerKey = "Paper|Lead|1", Filled = 2, AverageTicks = 108000,
            State = MirrorState.Filled, Sequence = engine.NextObservationSequence(), AtUtc = clock });
        engine.Tick(clock); var entered = engine.Ready(clock, 10).Single(); engine.Sent(entered.Id, "Paper|A|101");
        engine.ObserveFollower(route.Key, entry.Key, new MirrorObservation { BrokerKey = "Paper|A|101", Terms = entry.Copy(), Filled = 2,
            State = MirrorState.Filled, Sequence = engine.NextObservationSequence(), AtUtc = clock });
        var stop = entry.Copy(); stop.Name = "stop"; stop.Side = -1; stop.Exit = true; stop.Kind = MirrorKind.Stop; stop.StopTicks = 107600; stop.Group = "source-exits";
        var target = stop.Copy(); target.Name = "target"; target.Kind = MirrorKind.Limit; target.StopTicks = 0; target.LimitTicks = 112000;
        engine.CommitFrame(instance, new[] { stop, target }, clock);
        foreach (var order in new[] { stop, target }) engine.ObserveLeader(new MirrorObservation { Terms = order.Copy(), BrokerKey = "source-" + order.Name,
            State = MirrorState.Working, Sequence = engine.NextObservationSequence(), AtUtc = clock });
        engine.Tick(clock); foreach (var command in engine.Ready(clock, 10)) engine.Sent(command.Id, command.Order.Name == "stop" ? "Paper|A|102" : "Paper|A|103");
        var type = typeof(MirrorHostRegistration); var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic); var previous = field.GetValue(null);
        var instances = (IDictionary<string, MirrorHostRegistration>)type.GetField("Instances", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        var pending = (List<MirrorSdkOrder>)type.GetField("followerPending", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        var paused = (HashSet<string>)type.GetField("ocoPausedRoutes", BindingFlags.Static | BindingFlags.NonPublic).GetValue(null);
        var registration = (MirrorHostRegistration)FormatterServices.GetUninitializedObject(type); Set(registration, "<Tick>k__BackingField", .25);
        Set(registration, "contractBindings", FixtureBindings());
        var observe = type.GetMethod("ObserveFollowerBatch", BindingFlags.Static | BindingFlags.NonPublic);
        Action<MirrorSdkOrder[]> capture = values => observe.Invoke(null, new object[] { values });
        Func<int, int, int, bool, MirrorSdkOrder> snapshot = (id, quantity, filled, isTarget) => {
            var value = SourceSnapshot("", true, id, filled == quantity ? ETM_OrderState.eTM_OS_Filled : ETM_OrderState.eTM_OS_Submitted, clock);
            Set(value, "Event", "changed"); Set(value, "Account", "A"); Set(value, "Contracts", quantity); Set(value, "FilledContracts", filled);
            Set(value, "Action", ETM_OrderAction.eTM_OA_Sell); Set(value, "OCOGroupID", "paper-oco"); Set(value, "ExecPrice", filled > 0 ? (double?)28000 : null);
            Set(value, "Category", isTarget ? ETM_OrderCategory.eTM_OC_Limit : ETM_OrderCategory.eTM_OC_Stop);
            Set(value, "StopPrice", isTarget ? null : (double?)26900); Set(value, "LimitPrice", isTarget ? (double?)28000 : null); return value;
        };
        try
        {
            field.SetValue(null, engine); instances.Add(instance, registration); pending.Clear(); paused.Clear();
            capture(new[] { snapshot(102, 2, 0, false), snapshot(103, 2, 0, true) });
            capture(new[] { snapshot(102, 1, 0, false) });
            Check(route.Paused && shared.Paused && !healthy.Paused && pending.Count == 1,
                "A size reduction delivered before its peer fill temporarily isolates that follower account while retaining the immutable event");
            capture(new[] { snapshot(103, 2, coalesced ? 2 : 1, true) });
            Check(!route.Paused && !shared.Paused && !healthy.Paused && pending.Count == 0 &&
                route.Tickets[stop.Key].Accepted.Quantity == 1 && route.Trades.Values.Single().FollowerNet == (coalesced ? 0 : 1),
                "The later peer execution proves the held reduction, updates exposure and clears only the temporary attribution pause");
            if (coalesced)
            {
                Check(route.Tickets[stop.Key].FollowerOcoWatermarks["Paper|A|102"] == 1,
                    "A coalesced full fill preserves the unused credit behind an intermediate reduced-size observation");
                var cancelled = snapshot(102, 1, 0, false);
                Set(cancelled, "State", ETM_OrderState.eTM_OS_Cancelled);
                capture(new[] { cancelled });
                Check(!route.Paused && !shared.Paused && !healthy.Paused && pending.Count == 0 &&
                    route.Tickets[stop.Key].FollowerState == MirrorState.Cancelled,
                    "The real paper sequence of a reduced stop then cancellation settles without leaving an attribution pause");
                return;
            }
            var manual = snapshot(102, 1, 0, false); Set(manual, "StopPrice", (double?)26901);
            capture(new[] { manual });
            Check(route.Paused && shared.Paused && !healthy.Paused,
                "An unmatched follower price edit isolates every strategy sharing that destination without stopping another follower");
            var rebuilt = snapshot(102, 1, 0, false);
            Set(rebuilt, "GeneratedDT", clock.AddSeconds(1)); Set(rebuilt, "StopPrice", (double?)26902);
            long beforeRebuild = journal.DurableThrough;
            capture(new[] { rebuilt });
            Check(journal.DurableThrough == beforeRebuild + 2 && pending.Count == 0 &&
                route.Reason.StartsWith("Follower physical identity changed") && shared.Reason == route.Reason && !healthy.Paused,
                "A rebuilt follower order with changed terms records one identity pause per affected route and never enters the OCO wait");
            long afterRebuild = journal.DurableThrough;
            for (int snapshotNumber = 0; snapshotNumber < 10; ++snapshotNumber) capture(new[] { rebuilt });
            Check(journal.DurableThrough == afterRebuild && pending.Count == 0 && route.Trades.Values.Single().FollowerNet == 1,
                "Repeated rebuilt follower rows neither rewrite pause reasons nor change retained exposure");
            capture(new[] { snapshot(103, 2, 2, true) });
            Check(route.Trades.Values.Single().FollowerNet == 0 && route.Paused,
                "A follower's existing mapped executions continue reconciling while it remains isolated");
            var unknown = snapshot(199, 1, 1, true); Set(unknown, "Account", "B");
            capture(new[] { unknown });
            Check(healthy.Paused, "A new unallocated follower execution is isolated immediately before an automatic correction can duplicate its exposure");
        }
        finally { pending.Clear(); paused.Clear(); instances.Remove(instance); field.SetValue(null, previous); }
    }

    private static void HostFollowerExpiryMismatch(bool changedDate)
    {
        var clock = DateTime.UtcNow;
        var expiry = clock.Date.AddDays(3);
        var journal = new FixtureJournal();
        var engine = new MirrorEngine(journal);
        var contract = FixtureBindings()["Paper"].Identity;
        var order = new MirrorOrder { Instance = "expiry-source", Trade = "1", Name = "dated-entry", Contract = contract.Key,
            Kind = MirrorKind.Limit, Side = 1, Quantity = 2, LimitTicks = 108000, Tif = "GTD", Expiry = expiry, Revision = 1 };
        var affected = engine.Register(order.Instance, "Paper|A", new CorrectionPolicy());
        var peer = engine.Register("another-strategy", affected.Destination, new CorrectionPolicy());
        var healthy = engine.Register(order.Instance, "Paper|B", new CorrectionPolicy());
        engine.BindSource(order.Instance, "Paper", "Lead", contract);
        Action<MirrorOrder> leaderAccepts = terms => engine.ObserveLeader(new MirrorObservation {
            Terms = terms, BrokerKey = "Paper|Lead|210", PhysicalFingerprint = "fixture-dated-leader", State = MirrorState.Working,
            Sequence = engine.NextObservationSequence(), AtUtc = clock });
        engine.CommitFrame(order.Instance, new[] { order }, clock);
        leaderAccepts(order);
        engine.Tick(clock);
        var byRoute = engine.Ready(clock, 10).ToDictionary(command => command.Route);
        engine.Sent(byRoute[affected.Key].Id, "Paper|A|211");
        engine.Sent(byRoute[healthy.Key].Id, "Paper|B|212");

        var type = typeof(MirrorHostRegistration);
        var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = field.GetValue(null);
        var observe = type.GetMethod("ObserveFollowerBatch", BindingFlags.Static | BindingFlags.NonPublic);
        Action<MirrorSdkOrder[]> capture = values => observe.Invoke(null, new object[] { values });
        Func<string, int, ETM_OrderTIF, DateTime?, int, MirrorSdkOrder> snapshot = (account, id, tif, date, filled) => {
            var value = SourceSnapshot("", true, id, filled == 0 ? ETM_OrderState.eTM_OS_Submitted : ETM_OrderState.eTM_OS_PartiallyFilled, clock);
            Set(value, "Event", "changed"); Set(value, "Account", account); Set(value, "Contracts", 2); Set(value, "FilledContracts", filled);
            Set(value, "Category", ETM_OrderCategory.eTM_OC_Limit); Set(value, "LimitPrice", (double?)27000);
            Set(value, "TIF", tif); Set(value, "TIFDate", date); Set(value, "ExecPrice", filled == 0 ? null : (double?)27000);
            return value;
        };
        var fallbackTif = changedDate ? ETM_OrderTIF.eTM_TIF_GTD : ETM_OrderTIF.eTM_TIF_GTC;
        DateTime? fallbackExpiry = changedDate ? (DateTime?)expiry.AddDays(1) : null;
        try
        {
            field.SetValue(null, engine);
            capture(new[] { snapshot("A", 211, fallbackTif, fallbackExpiry, 0), snapshot("B", 212, ETM_OrderTIF.eTM_TIF_GTD, expiry, 0) });
            var a = affected.Tickets[order.Key]; var b = healthy.Tickets[order.Key];
            Check(affected.Paused && peer.Paused && !healthy.Paused && a.Pending == byRoute[affected.Key].Id && b.Pending == null &&
                a.Desired.Expiry == expiry && a.Accepted.Expiry == fallbackExpiry && b.Accepted.Expiry == expiry,
                "A changed follower TIF or expiry isolates just that destination without confirming its authored order");
            var fill = snapshot("A", 211, fallbackTif, fallbackExpiry, 1);
            capture(new[] { fill, fill });
            Check(a.FollowerFilled == 1 && affected.Trades[order.TradeKey].FollowerNet == 1 && affected.Paused && a.Pending != null,
                "The mismatched follower's mapped physical fill is attributed once while new copying remains paused");
            var revision = order.Copy(); ++revision.Revision; ++revision.LimitTicks;
            engine.CommitFrame(order.Instance, new[] { revision }, clock);
            leaderAccepts(revision);
            engine.Tick(clock);
            var ready = engine.Ready(clock, 10).Single();
            Check(ready.Route == healthy.Key && ready.Action == MirrorAction.Modify && ready.Order.SameTerms(revision),
                "The healthy follower still receives an exact subsequent strategy amendment");
            var recovered = new MirrorEngine(journal);
            var retained = recovered.GetRoute(affected.Key);
            Check(retained.Paused && retained.Trades[order.TradeKey].FollowerNet == 1 &&
                recovered.Commands.Any(command => command.Id == a.Pending && command.Failure != null) &&
                recovered.Ready(clock, 10).Length == 0,
                "Restart retains the mismatched order and its known exposure without blindly retrying the submission");
        }
        finally { field.SetValue(null, previous); }
    }

    private static void HostAmendmentAfterPartialFollowerFill()
    {
        var clock = DateTime.UtcNow;
        var journal = new FixtureJournal();
        var engine = new MirrorEngine(journal);
        var contract = FixtureBindings()["Paper"].Identity;
        var order = new MirrorOrder { Instance = "partial-amendment-source", Trade = "1", Name = "working-entry",
            Contract = contract.Key, Kind = MirrorKind.Limit, Side = 1, Quantity = 4, LimitTicks = 108000, Tif = "GTC", Revision = 1 };
        var first = engine.Register(order.Instance, "Paper|A", new CorrectionPolicy());
        var second = engine.Register(order.Instance, "Paper|B", new CorrectionPolicy());
        engine.BindSource(order.Instance, "Paper", "Lead", contract);
        Action<MirrorOrder, int> leaderAccepts = (terms, filled) => engine.ObserveLeader(new MirrorObservation {
            Terms = terms, BrokerKey = "Paper|Lead|220", PhysicalFingerprint = "fixture-partial-amendment-leader",
            State = filled == terms.Quantity ? MirrorState.Filled : MirrorState.Working, Filled = filled, AverageTicks = 108000,
            Sequence = engine.NextObservationSequence(), AtUtc = clock });
        engine.CommitFrame(order.Instance, new[] { order }, clock);
        leaderAccepts(order, 2);
        engine.Tick(clock);
        foreach (var placement in engine.Ready(clock, 10))
            engine.Sent(placement.Id, placement.Route == first.Key ? "Paper|A|221" : "Paper|B|222");

        var type = typeof(MirrorHostRegistration);
        var field = type.GetField("engine", BindingFlags.Static | BindingFlags.NonPublic);
        var previous = field.GetValue(null);
        var observe = type.GetMethod("ObserveFollowerBatch", BindingFlags.Static | BindingFlags.NonPublic);
        Action<MirrorSdkOrder[]> capture = values => observe.Invoke(null, new object[] { values });
        Func<string, MirrorOrder, int, ETM_OrderState, MirrorSdkOrder> snapshot = (account, terms, filled, state) => {
            var value = SourceSnapshot("", true, account == "A" ? 221 : 222, state, clock);
            Set(value, "Event", "changed"); Set(value, "Account", account); Set(value, "Contracts", terms.Quantity);
            Set(value, "FilledContracts", filled); Set(value, "Category", ETM_OrderCategory.eTM_OC_Limit);
            Set(value, "LimitPrice", (double?)(terms.LimitTicks * contract.Tick)); Set(value, "ExecPrice", (double?)27000);
            return value;
        };
        try
        {
            field.SetValue(null, engine);
            capture(new[] { snapshot("A", order, 1, ETM_OrderState.eTM_OS_PartiallyFilled),
                            snapshot("B", order, 1, ETM_OrderState.eTM_OS_PartiallyFilled) });
            var firstTicket = first.Tickets[order.Key]; var secondTicket = second.Tickets[order.Key];
            Check(firstTicket.Pending == null && secondTicket.Pending == null && firstTicket.FollowerFilled == 1 &&
                secondTicket.FollowerFilled == 1 && firstTicket.Accepted.Quantity == 4 && secondTicket.Accepted.Quantity == 4,
                "SDK partial fills retain original total order size and cumulative fills separately");

            var revision = order.Copy(); ++revision.Revision; ++revision.LimitTicks; --revision.Quantity;
            engine.CommitFrame(order.Instance, new[] { revision }, clock);
            leaderAccepts(revision, 2);
            engine.Tick(clock);
            var amendments = engine.Ready(clock, 10).ToDictionary(command => command.Route);
            Check(amendments.Count == 2 && amendments.Values.All(command => command.Action == MirrorAction.Modify &&
                command.Order.SameTerms(revision)), "Amendments use the revised lifetime total on each still-working physical order");
            var direct = amendments[first.Key];
            engine.Sent(direct.Id, direct.BrokerKey);
            capture(new[] { snapshot("A", revision, 1, ETM_OrderState.eTM_OS_PreChanged) });
            Check(firstTicket.Pending == direct.Id && firstTicket.Accepted.Quantity == 4,
                "A PreChanged row cannot acknowledge the amendment or change accepted order quantity");
            var accepted = snapshot("A", revision, 1, ETM_OrderState.eTM_OS_PartiallyFilled);
            capture(new[] { accepted, accepted });
            Check(firstTicket.FollowerKey == direct.BrokerKey && firstTicket.Pending == null &&
                firstTicket.FollowerFilled == 1 && firstTicket.Accepted.Quantity - firstTicket.FollowerFilled == 2,
                "A working acknowledgement retains the physical ID and exactly two remaining contracts");

            engine.ReplaceUnsupportedModification(amendments[second.Key].Id, clock);
            var cancel = engine.Ready(clock, 10).Single();
            Check(cancel.Route == second.Key && cancel.Action == MirrorAction.Cancel && cancel.BrokerKey == "Paper|B|222",
                "Unsupported in-place amendment cancels only that follower's mapped physical order");
            engine.Sent(cancel.Id, cancel.BrokerKey);
            capture(new[] { snapshot("B", order, 2, ETM_OrderState.eTM_OS_PartiallyFilled) });
            engine.Tick(clock);
            Check(secondTicket.Pending == cancel.Id && engine.Ready(clock, 10).Length == 0,
                "A fill during cancellation is recorded while replacement still waits for the outcome");
            capture(new[] { snapshot("B", order, 2, ETM_OrderState.eTM_OS_Cancelled) });
            engine.Tick(clock);
            var replacement = engine.Ready(clock, 10).Single();
            Check(replacement.Route == second.Key && replacement.Action == MirrorAction.Place && replacement.Order.Quantity == 1 &&
                replacement.Order.LimitTicks == revision.LimitTicks && secondTicket.HistoricalFilled == 2,
                "After cancellation, replacement quantity excludes both fills on the original order");
            var late = snapshot("B", order, 3, ETM_OrderState.eTM_OS_Cancelled);
            capture(new[] { late, late });
            Check(!engine.Dispatchable(replacement.Id, clock) && secondTicket.HistoricalFilled == 3 &&
                second.Trades[order.TradeKey].FollowerNet == 3 && first.Trades[order.TradeKey].FollowerNet == 1,
                "A late cumulative fill on the cancelled physical ID is counted once and blocks an oversized replacement");
            engine.Defer(replacement.Id);
            engine.Tick(clock);
            Check(!engine.Commands.Any() && !first.Paused && !second.Paused && firstTicket.Accepted.SameTerms(revision),
                "Final reconciliation discards the stale replacement and preserves the healthy follower amendment");
            var replay = new MirrorEngine(journal);
            Check(!replay.Commands.Any() && replay.GetRoute(second.Key).Tickets[order.Key].HistoricalFilled == 3 &&
                replay.GetRoute(first.Key).Tickets[order.Key].FollowerFilled == 1,
                "Journal replay retains each follower's confirmed fill and never restores a stale replacement");
        }
        finally { field.SetValue(null, previous); }
    }
}
#endif
