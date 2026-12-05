#if !AQ_ROUTING_TEST
namespace PowerLanguage.Function
{
    using System;
    using System.Collections.Generic;
    using System.Linq;
    using System.Reflection;
    using System.Globalization;
    using ATCenterProxy.interop;
    using PowerLanguage.TradeManager;
    using AlphaQuest.Mirroring;

    // ITradingProfile.Accounts delegates to native ManualTrading.Accounts in
    // this installed SDK. It admits manual follower submissions, not the
    // strategy-selected primary account. Primary ownership is established by
    // the configured source identity and its attributed accepted orders.
    public sealed class MirrorSdkProfileSnapshot
    {
        private readonly Dictionary<string, string[]> connected = new Dictionary<string, string[]>(StringComparer.Ordinal);
        public static MirrorSdkProfileSnapshot Capture(IEnumerable<ITradingProfile> profiles)
        {
            var result = new MirrorSdkProfileSnapshot();
            foreach (var profile in profiles)
                if (profile.ConnectionState == ETM_ConnectionChanged.eTM_CC_Connected)
                    result.connected.Add(profile.Name, (profile.Accounts ?? new string[0]).ToArray());
            return result;
        }
        public bool SourceConnected(string profile) { return connected.ContainsKey(profile); }
        public bool FollowerAvailable(string profile, string account)
        {
            string[] accounts;
            return connected.TryGetValue(profile, out accounts) && accounts.Contains(account);
        }
    }

    public static class MirrorSdkStates
    {
        public static MirrorState Convert(ETM_OrderState state)
        {
            switch (state)
            {
                case ETM_OrderState.eTM_OS_Submitted:
                case ETM_OrderState.eTM_OS_PartiallyFilled: return MirrorState.Working;
                case ETM_OrderState.eTM_OS_Filled: return MirrorState.Filled;
                case ETM_OrderState.eTM_OS_Cancelled: return MirrorState.Cancelled;
                case ETM_OrderState.eTM_OS_Rejected:
                case ETM_OrderState.eTM_OS_Ignored: return MirrorState.Rejected;
                case ETM_OrderState.eTM_OS_Saved: return MirrorState.Unknown;
                default: return MirrorState.Pending;
            }
        }
    }

    public static class MirrorSdkTerms
    {
        public static MirrorOrder Read(MirrorSdkOrder snapshot, MirrorOrder identity, double tick)
        {
            return ReadFields(snapshot.Category, snapshot.Action, snapshot.Type, snapshot.TIF, snapshot.Contracts,
                snapshot.StopPrice, snapshot.LimitPrice, snapshot.TIFDate, identity, tick);
        }

        public static MirrorOrder ReadFollower(MirrorSdkOrder snapshot, MirrorOrder identity, double tick)
        {
            // Unmanaged SDK transactions are shown as manual entries by the
            // platform. Their selected strategy/trade exit role comes from the
            // durable physical mapping, not that display classification.
            return ReadFields(snapshot.Category, snapshot.Action, snapshot.Type, snapshot.TIF, snapshot.Contracts,
                snapshot.StopPrice, snapshot.LimitPrice, snapshot.TIFDate, identity, tick, true);
        }

        internal static MirrorObservation ReadCancellationEvidence(MirrorSdkOrder row, MirrorOrder previous, MirrorContractIdentity contract, bool leader)
        {
            if (row.MCSymbol != contract.Symbol && row.BrokerSymbol != contract.Symbol)
                throw new InvalidOperationException("The cancelled order belongs to a different contract.");
            return new MirrorObservation { BrokerKey = row.Profile + "|" + row.Account + "|" + row.OrderID,
                PhysicalFingerprint = row.PhysicalFingerprint,
                Terms = leader ? Read(row, previous, contract.Tick) : ReadFollower(row, previous, contract.Tick),
                GroupKey = row.OCOGroupID ?? string.Empty, State = MirrorSdkStates.Convert(row.State), Filled = row.FilledContracts };
        }

        internal static bool RepeatsReviewedCancellation(MirrorTicket ticket, bool leader, MirrorSdkOrder row, MirrorContractIdentity contract)
        {
            if (row.State != ETM_OrderState.eTM_OS_Cancelled || row.FilledContracts != 0 || contract == null) return false;
            var previous = leader ? ticket.LeaderAccepted : ticket.Accepted;
            if (previous == null) return false;
            try { return MirrorEngine.RepeatsReviewedCancellation(ticket, leader, ReadCancellationEvidence(row, previous, contract, leader)); }
            catch (ArgumentException) { return false; }
            catch (InvalidOperationException) { return false; }
            catch (OverflowException) { return false; }
        }

        // Relationship and broker-contract admission are separate proofs. Do
        // not invent either from the order's category or its display symbol.
        public static MirrorOrder ReadFields(ETM_OrderCategory category, ETM_OrderAction action, ETM_OrderType type, ETM_OrderTIF tif,
            int quantity, double? stop, double? limit, DateTime? expiry, MirrorOrder identity, double tick, bool mappedFollowerRole = false)
        {
            if (tick <= 0 || double.IsInfinity(tick) || double.IsNaN(tick)) throw new ArgumentException("Invalid observed tick.");
            var result = identity.Copy();
            switch (category)
            {
                case ETM_OrderCategory.eTM_OC_Market: result.Kind = MirrorKind.Market; break;
                case ETM_OrderCategory.eTM_OC_Stop: result.Kind = MirrorKind.Stop; break;
                case ETM_OrderCategory.eTM_OC_Limit: result.Kind = MirrorKind.Limit; break;
                case ETM_OrderCategory.eTM_OC_StopLimit: result.Kind = MirrorKind.StopLimit; break;
                default: throw new InvalidOperationException("Observed order category is not qualified for mirroring.");
            }
            if (action != ETM_OrderAction.eTM_OA_Buy && action != ETM_OrderAction.eTM_OA_Sell)
                throw new InvalidOperationException("Observed order action is unsupported.");
            result.Side = action == ETM_OrderAction.eTM_OA_Buy ? 1 : -1;
            if (type != ETM_OrderType.eTM_OT_Entry && type != ETM_OrderType.eTM_OT_Exit)
                throw new InvalidOperationException("Observed source order role is unsupported.");
            result.Exit = mappedFollowerRole ? identity.Exit : type == ETM_OrderType.eTM_OT_Exit;
            switch (tif)
            {
                case ETM_OrderTIF.eTM_TIF_DAY: result.Tif = "DAY"; break;
                case ETM_OrderTIF.eTM_TIF_GTC: result.Tif = "GTC"; break;
                case ETM_OrderTIF.eTM_TIF_GTD: result.Tif = "GTD"; break;
                case ETM_OrderTIF.eTM_TIF_IOC: result.Tif = "IOC"; break;
                case ETM_OrderTIF.eTM_TIF_FOK: result.Tif = "FOK"; break;
                case ETM_OrderTIF.eTM_TIF_AON: result.Tif = "AON"; break;
                default: throw new InvalidOperationException("Observed source TIF is unresolved or unsupported.");
            }
            result.Expiry = result.Tif == "GTD" ? expiry : null;
            result.Quantity = quantity; result.SourceTifPending = false;
            result.StopTicks = result.Kind == MirrorKind.Stop || result.Kind == MirrorKind.StopLimit ? Ticks(stop, tick) : 0;
            result.LimitTicks = result.Kind == MirrorKind.Limit || result.Kind == MirrorKind.StopLimit ? Ticks(limit, tick) : 0;
            result.Validate();
            return result;
        }
        private static long Ticks(double? price, double tick)
        {
            if (!price.HasValue || price.Value <= 0 || double.IsNaN(price.Value) || double.IsInfinity(price.Value))
                throw new ArgumentException("Observed priced order has no valid price.");
            long ticks = checked((long)Math.Round(price.Value / tick));
            if (Math.Abs(ticks * tick - price.Value) > tick * .000001)
                throw new ArgumentException("Observed order price is off the mapped contract's tick grid.");
            return ticks;
        }
    }

    public sealed class MirrorSdkPosition
    {
        public readonly string Profile, Account, MCSymbol, BrokerSymbol;
        public readonly int Net;
        public MirrorSdkPosition(Position value)
        { Profile = value.Profile; Account = value.Account; MCSymbol = value.MCSymbol; BrokerSymbol = value.BrokerSymbol; Net = value.Value; }
    }

    // A private, host-thread SDK context keeps the coordinator's collection
    // filters and command selections separate from chart/manual contexts. No
    // background thread creates, pumps or disposes this native manager.
    public sealed class MirrorSdkSession : IDisposable
    {
        public readonly PowerLanguage.TradeManager.TradeManager Manager;
        public readonly MirrorSdkFeed Feed;
        private readonly long key;
        private bool disposed;
        private bool positionsReloading;
        public MirrorSdkSession()
        {
            key = PowerLanguage.TradeManager.TradeManager.GetUniqueID;
            Manager = PowerLanguage.TradeManager.TradeManager.TMForStudiesInstance(key);
            try
            {
                Manager.TradingData.Positions.ReloadStarted += PositionsReload;
                Manager.TradingData.Positions.ReloadFinished += PositionsReady;
                Feed = new MirrorSdkFeed(Manager, false, false);
                // Include all possible retained MultiCharts history rather than
                // silently dropping an old still-working physical order.
                // The installed native date filter rejects year 2100. Keep a
                // finite future interval and fail coverage before it expires.
                Manager.TradingData.Orders.IntervalFltr.Set(new DateTime(2000, 1, 1), DateTime.Today.AddYears(1));
                Manager.TradingData.Orders.StrategyIDFltr.CurrentValue = -1;
            }
            catch { Dispose(); throw; }
        }
        private void PositionsReload(object sender, EventArgs args)
        { positionsReloading = true; Feed.RequireSnapshot(); }
        private void PositionsReady(object sender, EventArgs args)
        { positionsReloading = false; Feed.RequireSnapshot(); }
        public bool CompleteScope()
        {
            var orders = Manager.TradingData.Orders; var positions = Manager.TradingData.Positions;
            return !positionsReloading && orders.ProfileFltr.CurrentIsAll && orders.AccountFltr.CurrentIsAll &&
                orders.SymbolFltr.CurrentIsAll && orders.StatesFilter.CurrentIsAll &&
                (orders.StrategyIDFltr.CurrentIsAll || orders.StrategyIDFltr.CurrentValue == -1) &&
                orders.IntervalFltr.From <= new DateTime(2000, 1, 1) && orders.IntervalFltr.To >= DateTime.Now.AddDays(1) &&
                positions.ProfileFltr.CurrentIsAll && positions.AccountFltr.CurrentIsAll && positions.SymbolFltr.CurrentIsAll;
        }
        public string ScopeDescription()
        {
            var orders = Manager.TradingData.Orders; var positions = Manager.TradingData.Positions;
            return string.Join(";", new[] { "orders", Scope(orders.ProfileFltr), Scope(orders.AccountFltr),
                Scope(orders.SymbolFltr), Scope(orders.StatesFilter), Scope(orders.StrategyIDFltr),
                "positions", Scope(positions.ProfileFltr), Scope(positions.AccountFltr), Scope(positions.SymbolFltr),
                "from=" + orders.IntervalFltr.From.ToString("o"), "to=" + orders.IntervalFltr.To.ToString("o"),
                "positionsReloading=" + positionsReloading.ToString(), "ordersBaselinePending=" + Feed.NeedsSnapshot.ToString(),
                "complete=" + CompleteScope().ToString() });
        }
        private static string Scope<T>(IBaseFilter<T> filter)
        { return filter.CurrentIsAll ? "all" : Convert.ToString(filter.CurrentValue, CultureInfo.InvariantCulture); }
        public MirrorSdkPosition[] Positions()
        {
            var positions = ReadPositionsIfComplete();
            if (positions == null) throw new InvalidOperationException("Private SDK collection coverage is incomplete: " + ScopeDescription());
            return positions;
        }
        internal MirrorSdkPosition[] ReadPositionsIfComplete()
        {
            if (!CompleteScope()) return null;
            Position[] positions = Manager.TradingData.Positions.Items;
            if (positions.Length > 8192) throw new InvalidOperationException("Position collection exceeded the bounded reconciliation capacity.");
            return positions.Select(value => new MirrorSdkPosition(value)).ToArray();
        }
        public void Dispose()
        {
            if (Manager == null || disposed) return;
            disposed = true;
            Manager.TradingData.Positions.ReloadStarted -= PositionsReload;
            Manager.TradingData.Positions.ReloadFinished -= PositionsReady;
            if (Feed != null) Feed.Dispose();
            PowerLanguage.TradeManager.TradeManager.StudyUnsubscribeTM(key);
        }
    }

    // A separate quote context pins one actual contract for its entire lifetime.
    // Command account/symbol selection must never relabel queued quote events.
    // Age is local SDK receipt age: this API supplies bid/ask but no exchange
    // timestamp. After a callback gap discard the first drained batch.
    public sealed class MirrorSdkQuoteSession : IDisposable
    {
        private readonly ITradeManager manager;
        private readonly ITradingProfile profile;
        private readonly MCSymbolInfo symbol;
        private readonly double tick;
        private readonly Func<DateTime> clock;
        private readonly long? ownedKey;
        public delegate bool ReadPrices(out double bid, out double ask);
        private readonly ReadPrices readPrices;
        private DateTime sampledAt, bidChanged, askChanged;
        private long sampledBid, sampledAsk;
        private DateTime lastPump;
        private const int MaximumDrainGapMs = 250;
        private bool collecting, connected, disposed, receivedEvent;
        public MirrorQuote Latest { get; private set; }
        public static MirrorSdkQuoteSession Open(string profile, MCSymbolInfo symbol, double tick)
        {
            long key = PowerLanguage.TradeManager.TradeManager.GetUniqueID;
            try
            {
                var manager = PowerLanguage.TradeManager.TradeManager.TMForStudiesInstance(key);
                ReadPrices read = null;
                if (manager.TradingProfiles.Single(p => p.Name == profile).PluginName == "Paper Trader")
                {
                    var native = ((ITC_TradingProfileS)manager.Com_Profiles).Profiles[0].Cast<ITC_TradingProfile>().Single(p => p.Name == profile);
                    var manual = native.ManualTrading;
                    read = delegate(out double bid, out double ask) {
                        object b = manual.CurrentBid, a = manual.CurrentAsk;
                        bid = b is double ? (double)b : 0; ask = a is double ? (double)a : 0;
                        return b is double && a is double && b.Equals(manual.CurrentBid) && a.Equals(manual.CurrentAsk);
                    };
                }
                return new MirrorSdkQuoteSession(manager, profile, symbol, tick, () => DateTime.UtcNow, key, read);
            }
            catch { PowerLanguage.TradeManager.TradeManager.StudyUnsubscribeTM(key); throw; }
        }
        public MirrorSdkQuoteSession(ITradeManager manager, string profileName, MCSymbolInfo symbol, double tick,
            Func<DateTime> clock, long? ownedKey = null, ReadPrices readPrices = null)
        {
            if (tick <= 0 || double.IsNaN(tick) || double.IsInfinity(tick)) throw new ArgumentException("Invalid quote tick.");
            this.manager = manager; this.symbol = symbol; this.tick = tick; this.clock = clock; this.ownedKey = ownedKey;
            this.readPrices = readPrices;
            profile = manager.TradingProfiles.Single(value => value.Name == profileName);
            profile.CurrentSymbol = symbol;
            connected = profile.ConnectionState == ETM_ConnectionChanged.eTM_CC_Connected;
            profile.RT += Quote; profile.Connection += Connection;
        }
        private void Connection(ETM_ConnectionChanged state)
        { connected = state == ETM_ConnectionChanged.eTM_CC_Connected; ResetPrices(); collecting = false; }
        private void ResetPrices()
        { Latest = null; sampledAt = bidChanged = askChanged = default(DateTime); }
        private bool TryTicks(double bid, double ask, out long bidTicks, out long askTicks)
        {
            bidTicks = askTicks = 0;
            if (bid <= 0 || ask < bid || double.IsNaN(bid) || double.IsNaN(ask) || double.IsInfinity(bid) || double.IsInfinity(ask)) return false;
            double b = Math.Round(bid / tick), a = Math.Round(ask / tick);
            if (b >= (double)long.MaxValue || a >= (double)long.MaxValue || Math.Abs(b * tick - bid) > tick * .000001 || Math.Abs(a * tick - ask) > tick * .000001) return false;
            bidTicks = (long)b; askTicks = (long)a; return true;
        }
        private void Quote(double bid, double ask)
        {
            if (!collecting || !connected) return;
            receivedEvent = true;
            ResetPrices();
            long b, a;
            if (TryTicks(bid, ask, out b, out a))
                Latest = new MirrorQuote { BidTicks = b, AskTicks = a, AtUtc = clock() };
        }
        private void SamplePrices(DateTime now)
        {
            double bid, ask; long b, a;
            if (!readPrices(out bid, out ask) || !TryTicks(bid, ask, out b, out a)) { ResetPrices(); return; }
            if (Latest != null && (Latest.BidTicks != b || Latest.AskTicks != a)) Latest = null;
            if (sampledAt != default(DateTime) && (b != sampledBid || a != sampledAsk))
            {
                // A changed side arrived after the preceding read began. Use
                // the older bound, so neither side borrows freshness from its peer.
                if (b != sampledBid) bidChanged = sampledAt;
                if (a != sampledAsk) askChanged = sampledAt;
                Latest = bidChanged == default(DateTime) || askChanged == default(DateTime) ? null :
                    new MirrorQuote { BidTicks = b, AskTicks = a, AtUtc = bidChanged < askChanged ? bidChanged : askChanged };
            }
            sampledAt = now; sampledBid = b; sampledAsk = a;
        }
        private void RequireSelectedSymbol()
        {
            if (!MirrorSdkContracts.SameSelectedContract(symbol, profile.CurrentSymbol))
                throw new InvalidOperationException("Quote contract selection changed; discard this quote context.");
        }
        public void Pump() { Pump(true); }
        public void Pump(bool needsCorrectionPrice)
        {
            if (disposed) throw new ObjectDisposedException("MirrorSdkQuoteSession");
            DateTime now = clock();
            collecting = lastPump != default(DateTime) && now >= lastPump && (now - lastPump).TotalMilliseconds <= MaximumDrainGapMs;
            if (!collecting || !needsCorrectionPrice && sampledAt != default(DateTime)) ResetPrices();
            receivedEvent = false;
            lastPump = now;
            bool completed = false;
            try
            {
                RequireSelectedSymbol();
                connected = profile.ConnectionState == ETM_ConnectionChanged.eTM_CC_Connected;
                if (!connected) ResetPrices();
                manager.ProcessEvents(TimeSpan.FromMilliseconds(2));
                bool sampled = needsCorrectionPrice && readPrices != null && connected && !receivedEvent;
                if (sampled)
                {
                    RequireSelectedSymbol();
                    SamplePrices(now);
                }
                // Price events carry no contract identity. Confirm the binding
                // before retaining a sample or publishing a usable quote.
                if (sampled || Latest != null) RequireSelectedSymbol();
                completed = true;
            }
            finally
            {
                collecting = false;
                DateTime finished = clock();
                // RT supplies prices only. A blocked or interrupted SDK call
                // can deliver queued prices just before control returns.
                if (!completed || finished < now || (finished - now).TotalMilliseconds > MaximumDrainGapMs)
                {
                    ResetPrices();
                    lastPump = default(DateTime);
                }
            }
        }
        public void Dispose()
        {
            if (disposed) return; disposed = true; Latest = null;
            profile.RT -= Quote; profile.Connection -= Connection;
            if (ownedKey.HasValue) PowerLanguage.TradeManager.TradeManager.StudyUnsubscribeTM(ownedKey.Value);
        }
    }

    // SDK Order wraps a live COM object. Copy inside its event callback, before
    // ProcessEvents can mutate that same object for the next notification.
    public sealed class MirrorSdkOrder
    {
        private static readonly object TypeGate = new object();
        private static readonly Dictionary<Type, string> PropertyNames = new Dictionary<Type, string>();
        public readonly DateTime ObservedUtc, GeneratedDT;
        public readonly string Event, Profile, Account, MCSymbol, BrokerSymbol, Name, StrategyName, Workspace;
        public readonly string MCBasedID, BrokerBasedID, OCOGroupID, RawType, RawProperties;
        public readonly int OrderID, Contracts, FilledContracts, LeftContracts;
        public readonly int EventCachedContracts;
        public readonly double? EventCachedStopPrice, EventCachedLimitPrice;
        public readonly bool IsManual, IsDead;
        public readonly ETM_OrderState State;
        public readonly ETM_OrderCategory Category;
        public readonly ETM_OrderTIF TIF;
        public readonly ETM_OrderAction Action;
        public readonly ETM_OrderType Type;
        public readonly DateTime? TIFDate;
        public readonly double? StopPrice, LimitPrice, ExecPrice;
        public readonly uint? SourceOwner;
        public readonly int? SourceOrder;
        public readonly int? NativeChartId;
        public readonly string NativeStrategyId, NativeStrategyIdType;
        private string physicalFingerprint;
        public string PhysicalFingerprint
        {
            get
            {
                if (physicalFingerprint == null)
                    physicalFingerprint = MirrorPhysicalIdentity.Fingerprint(Profile, Account, MCBasedID, BrokerBasedID, BrokerSymbol, GeneratedDT);
                return physicalFingerprint;
            }
        }

        public MirrorSdkOrder(Order notification, string eventName, bool refreshNative = false)
        {
            EventCachedContracts = notification.Contracts;
            EventCachedStopPrice = notification.StopPrice; EventCachedLimitPrice = notification.LimitPrice;
            // Native diagnostic metadata is qualification-only. SrcEventID
            // is not an actor/order identity and adds a cross-process COM read
            // to every event, so the production feed does not request it.
            object raw = notification.Object;
            var native = raw as ITC_OrderItem;
            // Qualification can compare the event's SDK cache against a fresh
            // public native view. Keep the extra COM reads off the normal path.
            Order order = !refreshNative || native == null ? notification : new Order(native);
            ObservedUtc = DateTime.UtcNow; Event = eventName;
            GeneratedDT = order.GeneratedDT; Profile = order.Profile; Account = order.Account;
            MCSymbol = order.MCSymbol; BrokerSymbol = order.BrokerSymbol; Name = order.Name;
            StrategyName = order.StrategyName; Workspace = order.Workspace;
            MCBasedID = order.MCBasedID; BrokerBasedID = order.BrokerBasedID; OCOGroupID = order.OCOGroupID;
            OrderID = order.OrderID; Contracts = order.Contracts; FilledContracts = order.FilledContracts;
            LeftContracts = order.LeftContracts; IsManual = order.IsManual; IsDead = order.IsDead;
            State = order.State; Category = order.Category; TIF = order.TIF; Action = order.Action; Type = order.Type;
            TIFDate = order.TIFDate; StopPrice = order.StopPrice; LimitPrice = order.LimitPrice; ExecPrice = order.ExecPrice;
            if (raw != null && (!IsManual || refreshNative))
            {
                var strategy = raw as ITC_StrategyInfo;
                if (strategy != null)
                {
                    object identity = strategy.ID;
                    NativeStrategyId = Convert.ToString(identity, CultureInfo.InvariantCulture);
                    NativeStrategyIdType = identity == null ? null : identity.GetType().FullName;
                    NativeChartId = strategy.ChartID;
                }
            }
            if (refreshNative && raw != null)
            {
                Type type = raw.GetType();
                RawType = type.FullName;
                lock (TypeGate)
                {
                    string names;
                    if (!PropertyNames.TryGetValue(type, out names))
                    {
                        names = string.Join(",", type.GetProperties(BindingFlags.Instance | BindingFlags.Public).Select(property => property.Name));
                        PropertyNames.Add(type, names);
                    }
                    RawProperties = names;
                }
                if (native != null)
                {
                    uint source; int sourceOrder;
                    native.get_SrcEventID(out source, out sourceOrder);
                    SourceOwner = source; SourceOrder = sourceOrder;
                }
            }
        }
    }

    // The history writer does all file reads. Preserve notification order within
    // each account while an exact archived ownership check is outstanding.
    internal sealed class MirrorArchivedObservations
    {
        private sealed class Pending
        {
            public MirrorSdkOrder Order;
            public string Key, Fingerprint;
            public bool Check;
            public MirrorHistoryStore.Lookup Proof;
            public DateTime RetryAfter;
        }
        private const int Capacity = 8192;
        private readonly bool source;
        private readonly Dictionary<string, Queue<Pending>> pending = new Dictionary<string, Queue<Pending>>(StringComparer.Ordinal);
        private readonly HashSet<string> overflow = new HashSet<string>(StringComparer.Ordinal);
        private int pendingCount;
        internal MirrorArchivedObservations(bool source) { this.source = source; }
        internal bool Waiting(string account) { return pending.ContainsKey(account) || overflow.Contains(account); }
        internal bool Busy { get { return pendingCount != 0 || overflow.Count != 0; } }
        internal bool NeedsSnapshot { get { return overflow.Count != 0; } }

        internal MirrorSdkOrder[] Review(MirrorEngine engine, MirrorHistoryStore history, MirrorSdkOrder[] orders,
            ISet<string> accounts, Action<string, string> isolate, bool baseline = false)
        {
            if (!Busy && (orders.Length == 0 || history.NoPhysicalHistory)) return orders;
            if (baseline && overflow.Count != 0)
            {
                // The affected accounts were durably paused on overflow. Rebuild
                // their observation queues from the new complete broker snapshot.
                foreach (string account in overflow)
                {
                    Queue<Pending> prior;
                    if (pending.TryGetValue(account, out prior)) { pendingCount -= prior.Count; pending.Remove(account); }
                }
                overflow.Clear();
            }
            var ready = new List<MirrorSdkOrder>();
            foreach (var order in orders)
            {
                string account = order.Profile + "|" + order.Account;
                if (!accounts.Contains(account) || overflow.Contains(account) || MirrorSdkStates.Convert(order.State) == MirrorState.Pending) continue;
                string key = account + "|" + order.OrderID;
                string fingerprint;
                try { fingerprint = order.PhysicalFingerprint; }
                catch (InvalidOperationException error) { isolate(account, error.Message); continue; }
                bool check = history.MayContain(source, key, fingerprint);
                Queue<Pending> queue;
                if (!pending.TryGetValue(account, out queue))
                {
                    if (!check) { ready.Add(order); continue; }
                    pending.Add(account, queue = new Queue<Pending>());
                }
                if (pendingCount == Capacity)
                {
                    overflow.Add(account);
                    isolate(account, "Archived order review reached broker snapshot capacity. Reconcile this account before resuming.");
                    continue;
                }
                queue.Enqueue(new Pending { Order = order, Key = key, Fingerprint = fingerprint, Check = check });
                ++pendingCount;
            }
            DateTime now = DateTime.UtcNow;
            int requests = Math.Min(4, 6 - pending.Values.Count(q => q.Count != 0 && q.Peek().Proof != null && !q.Peek().Proof.Complete));
            foreach (string account in pending.Keys.ToArray())
            {
                var queue = pending[account];
                while (queue.Count != 0 && !overflow.Contains(account))
                {
                    var item = queue.Peek();
                    if (now < item.RetryAfter) break;
                    try
                    {
                        if (item.Check && item.Proof == null)
                        {
                            if (!history.MayContain(source, item.Key, item.Fingerprint)) item.Check = false;
                            else
                            {
                                if (requests <= 0) break;
                                --requests;
                                item.Proof = history.Find(source, item.Key, item.Fingerprint);
                            }
                        }
                        if (item.Check && !item.Proof.Complete) break;
                        if (!item.Check || Admit(engine, item)) ready.Add(item.Order);
                    }
                    catch (Exception error)
                    {
                        // Keep the original receipt. Other accounts can drain
                        // while this physical identity awaits a readable archive.
                        isolate(account, "Archived physical ownership requires review for " + item.Key + ". " + error.Message);
                        item.RetryAfter = now.AddSeconds(5); item.Proof = null;
                        break;
                    }
                    queue.Dequeue(); --pendingCount;
                }
                if (queue.Count == 0) pending.Remove(account);
            }
            return ready.ToArray();
        }

        private bool Admit(MirrorEngine engine, Pending item)
        {
            if (item.Proof.Failure != null) throw new InvalidOperationException(item.Proof.Failure);
            if (item.Proof.Matches.Length == 0) return true;
            foreach (var archived in item.Proof.Matches.OrderBy(snapshot =>
                snapshot.Tickets.Values.Single(t => MirrorHistoryStore.HasBinding(t, source, item.Key, item.Fingerprint)).Desired.Exit ? 1 : 0))
            {
                var route = engine.GetRoute(archived.Key);
                var ticket = archived.Tickets.Values.Single(t => MirrorHistoryStore.HasBinding(t, source, item.Key, item.Fingerprint));
                if (MirrorEngine.MatchesReviewedAlias(ticket, source, item.Key, item.Fingerprint))
                {
                    if (MirrorSdkTerms.RepeatsReviewedCancellation(ticket, source, item.Order, archived.SourceContext.Contract)) continue;
                    engine.RestoreHistoricalTrade(archived);
                    engine.FlagChangedReviewedCancellation(route, route.Tickets[ticket.Desired.Key], source);
                    continue;
                }
                if (route.Trades.ContainsKey(archived.Trades.Keys.Single())) continue;
                if (UnchangedTerminal(engine, archived, ticket, item)) continue;
                engine.RestoreHistoricalTrade(archived);
            }
            if (source) return engine.SourceOwners(item.Key).Any(instance => engine.MappedSource(instance, item.Key, item.Fingerprint) != null);
            MirrorRoute owner; MirrorTicket mapped; string fingerprint;
            return engine.MappedFollower(item.Key, out owner, out mapped) && mapped.FollowerFingerprints.TryGetValue(item.Key, out fingerprint) &&
                fingerprint == item.Fingerprint;
        }

        private bool UnchangedCombinedTerminal(MirrorEngine engine, MirrorRoute archived, MirrorTicket ticket, Pending item)
        {
            var row = item.Order;
            if (row.IsManual || archived.SourceContext == null || archived.SourceContext.Contract == null) return false;
            var cohort = item.Proof.Matches.Where(snapshot => snapshot.Key == archived.Key)
                .SelectMany(snapshot => snapshot.Tickets.Values).ToDictionary(value => value.Desired.Key);
            var active = engine.GetRoute(archived.Key);
            MirrorTicket peer;
            if (ticket.Desired.ReversalPeer == null || !cohort.TryGetValue(ticket.Desired.ReversalPeer, out peer) &&
                !active.Tickets.TryGetValue(ticket.Desired.ReversalPeer, out peer) ||
                !MirrorHistoryStore.CombinedSourcePair(ticket, peer, item.Key)) return false;
            var open = ticket.Desired.Exit ? peer : ticket;
            var close = ticket.Desired.Exit ? ticket : peer;
            MirrorOrder accepted = open.LeaderPhysicalTerms[item.Key];
            int openingFill, closingFill;
            if (!open.LeaderFills.TryGetValue(item.Key, out openingFill) || !close.LeaderFills.TryGetValue(item.Key, out closingFill) ||
                openingFill + closingFill != row.FilledContracts || open.CombinedReversalFilled != row.FilledContracts ||
                !open.CombinedReversalValue.HasValue || row.FilledContracts > 0 &&
                (!row.ExecPrice.HasValue || Math.Abs(row.ExecPrice.Value / archived.SourceContext.Contract.Tick * row.FilledContracts -
                    open.CombinedReversalValue.Value) > .000001) ||
                row.Name != MirrorWireIdentity.For(accepted) || !string.IsNullOrEmpty(row.OCOGroupID)) return false;
            string fingerprint;
            if (!peer.LeaderFingerprints.TryGetValue(item.Key, out fingerprint) || fingerprint != item.Fingerprint) return false;
            var contract = archived.SourceContext.Contract;
            if (row.MCSymbol != contract.Symbol && row.BrokerSymbol != contract.Symbol) return false;
            try
            {
                var expected = accepted.Copy(); expected.Quantity = accepted.CombinedReversalQuantity; expected.Exit = false;
                var actual = MirrorSdkTerms.Read(row, expected, contract.Tick);
                MirrorOrder closeTerms, openTerms; int closeFilled;
                return actual.SameTerms(expected) && MirrorEngine.TryMatchCombinedReversal(close.LeaderPhysicalTerms[item.Key], accepted,
                    new MirrorObservation { Terms = actual, BrokerKey = item.Key, PhysicalFingerprint = item.Fingerprint,
                        State = MirrorSdkStates.Convert(row.State), Filled = row.FilledContracts,
                        AverageTicks = row.ExecPrice.HasValue ? row.ExecPrice.Value / contract.Tick : (double?)null },
                    out closeTerms, out openTerms, out closeFilled) && closeFilled == closingFill;
            }
            catch (ArgumentException) { return false; }
            catch (InvalidOperationException) { return false; }
            catch (OverflowException) { return false; }
        }

        private bool UnchangedTerminal(MirrorEngine engine, MirrorRoute archived, MirrorTicket ticket, Pending item)
        {
            var row = item.Order;
            var state = MirrorSdkStates.Convert(row.State);
            if (state != MirrorState.Cancelled && state != MirrorState.Filled && state != MirrorState.Rejected) return false;
            bool current = item.Key == (source ? ticket.LeaderKey : ticket.FollowerKey);
            if (current && state != (source ? ticket.LeaderState : ticket.FollowerState)) return false;
            if (source)
            {
                MirrorOrder combined;
                if (ticket.LeaderPhysicalTerms.TryGetValue(item.Key, out combined) && combined.CombinedReversalQuantity != 0)
                    return UnchangedCombinedTerminal(engine, archived, ticket, item);
            }
            int filled;
            if (!(source ? ticket.LeaderFills : ticket.FollowerFills).TryGetValue(item.Key, out filled) ||
                filled != row.FilledContracts || archived.SourceContext == null || archived.SourceContext.Contract == null) return false;
            var contract = archived.SourceContext.Contract;
            if (row.MCSymbol != contract.Symbol && row.BrokerSymbol != contract.Symbol) return false;
            MirrorOrder expected;
            if (!(source ? ticket.LeaderPhysicalTerms : ticket.FollowerPhysicalTerms).TryGetValue(item.Key, out expected))
                expected = current ? (source ? ticket.LeaderAccepted : ticket.Accepted) : null;
            if (expected == null || source && row.IsManual) return false;
            if (source)
            {
                string name = !expected.NativeKind.HasValue ? MirrorWireIdentity.For(expected) :
                    expected.NativeKind == MirrorNativeKind.StopLoss ? "Stop Loss" :
                    expected.NativeKind == MirrorNativeKind.ProfitTarget ? "Profit Target" : "End of Day Exit";
                if (name != row.Name) return false;
            }
            string group;
            (source ? ticket.LeaderOcoIds : ticket.FollowerOcoIds).TryGetValue(item.Key, out group);
            if (!string.Equals(group ?? string.Empty, row.OCOGroupID ?? string.Empty, StringComparison.Ordinal)) return false;
            if (source && filled > 0)
            {
                double value;
                if (!row.ExecPrice.HasValue || !ticket.LeaderValues.TryGetValue(item.Key, out value) ||
                    !(Math.Abs(row.ExecPrice.Value / contract.Tick - value / filled) <= .000001)) return false;
            }
            try
            {
                var actual = source ? MirrorSdkTerms.Read(row, expected, contract.Tick) : MirrorSdkTerms.ReadFollower(row, expected, contract.Tick);
                return actual.SameTerms(expected);
            }
            catch (ArgumentException) { return false; }
            catch (InvalidOperationException) { return false; }
            catch (OverflowException) { return false; }
        }
    }

    // Events are queued during ProcessEvents on the calling study thread.
    // No broker calls, serialization, or strategy decisions run in these handlers.
    public sealed class MirrorSdkFeed : IDisposable
    {
        private const int Capacity = 8192;
        private readonly ITradeManager manager;
        private readonly bool refreshNative;
        private readonly Queue<MirrorSdkOrder> changes = new Queue<MirrorSdkOrder>();
        private bool initial;
        private bool reloading;
        private long revision = 1, offeredRevision;
        private int coveredChanges;
        private bool readingSnapshot;
        public bool NeedsSnapshot { get; private set; }
        public MirrorSdkFeed(ITradeManager manager, bool refreshNative = false) : this(manager, refreshNative, true) { }

        // The coordinator obtains its initial collection through TrySnapshot
        // after validating the order and position filters. Independent probes
        // still receive their initial rows through Pump.
        internal MirrorSdkFeed(ITradeManager manager, bool refreshNative, bool emitInitialSnapshot)
        {
            initial = emitInitialSnapshot;
            this.manager = manager;
            this.refreshNative = refreshNative;
            NeedsSnapshot = true;
            manager.TradingData.Orders.Added += Added;
            manager.TradingData.Orders.Changed += Changed;
            manager.TradingData.Orders.Deleted += Deleted;
            manager.TradingData.Orders.ReloadStarted += Reload;
            manager.TradingData.Orders.ReloadFinished += ReloadFinished;
            manager.TradingData.Orders.DeletedAll += DeletedAll;
        }
        private void Added(Order[] orders) { Enqueue(orders, "added"); }
        private void Changed(Order[] orders) { Enqueue(orders, "changed"); }
        private void Enqueue(Order[] orders, string eventName)
        {
            if (readingSnapshot && orders.Length != 0) Invalidate();
            foreach (Order order in orders)
            {
                if (changes.Count == Capacity) { Invalidate(); return; }
                try { changes.Enqueue(new MirrorSdkOrder(order, eventName, refreshNative)); }
                catch { Invalidate(); }
            }
        }
        private void Invalidate() { NeedsSnapshot = true; ++revision; offeredRevision = 0; }
        public void RequireSnapshot() { Invalidate(); }
        private void Deleted(Order[] orders) { Enqueue(orders, "deleted"); Invalidate(); }
        private void DeletedAll(object sender, EventArgs args) { Invalidate(); }
        private void Reload(object sender, EventArgs args) { reloading = true; Invalidate(); }
        private void ReloadFinished(object sender, EventArgs args) { reloading = false; }

        // The caller must reconcile this complete collection snapshot before
        // acknowledging it. A reload completion by itself proves no executions.
        // These methods and Pump run on the same verified SDK owner thread.
        public bool TrySnapshot(out MirrorSdkOrder[] snapshot, out long token)
        {
            snapshot = null; token = 0;
            if (!NeedsSnapshot || reloading || readingSnapshot) return false;
            long started = ++revision;
            offeredRevision = 0;
            readingSnapshot = true;
            try
            {
                Order[] items = manager.TradingData.Orders.Items;
                if (items.Length > Capacity) { Invalidate(); return false; }
                var result = new MirrorSdkOrder[items.Length];
                for (int index = 0; index < items.Length; ++index) result[index] = new MirrorSdkOrder(items[index], "baseline_snapshot", refreshNative);
                if (revision != started || reloading) return false;
                coveredChanges = changes.Count;
                snapshot = result; token = offeredRevision = started;
                return true;
            }
            catch { Invalidate(); return false; }
            finally { readingSnapshot = false; }
        }

        internal MirrorSdkOrder LookupPhysicalOrder(string profile, string account, int id)
        {
            RequireCurrentReview();
            var items = manager.TradingData.Orders.Items;
            if (items.Length > Capacity) throw new InvalidOperationException("Recovery lookup exceeds the qualified broker-history bound.");
            var matches = items.Where(value => value.Profile == profile && value.Account == account && value.OrderID == id).Take(2).ToArray();
            if (matches.Length != 1)
                throw new InvalidOperationException("The selected physical order is missing or ambiguous in this follower's broker history.");
            var result = new MirrorSdkOrder(matches[0], "operator_close_lookup");
            RequireCurrentReview();
            return result;
        }

        internal bool CurrentForReview { get { return !NeedsSnapshot && changes.Count == 0; } }

        private void RequireCurrentReview()
        {
            if (!CurrentForReview) throw new InvalidOperationException("Wait for the current broker order baseline and pending observations.");
        }

        // Only admission and operator recovery use this bounded collection read.
        // Include every row of a duplicated physical ID, even if one is terminal
        // or belongs to the primary. A working-only filter hides those collisions.
        internal MirrorSdkOrder[] ReviewOrders(ISet<string> destinations, ISet<string> primaries, ISet<string> retainedKeys = null)
        {
            RequireCurrentReview();
            var items = manager.TradingData.Orders.Items;
            if (items.Length > Capacity) throw new InvalidOperationException("Order review exceeds the qualified broker-history bound.");
            var groups = items.Select(item => new { Order = item, Account = item.Profile + "|" + item.Account })
                .Where(row => destinations.Contains(row.Account) || primaries.Contains(row.Account))
                .GroupBy(row => new { row.Account, row.Order.OrderID });
            var result = new List<MirrorSdkOrder>();
            foreach (var group in groups)
            {
                bool duplicate = group.Count() > 1;
                foreach (var row in group)
                    if (duplicate || destinations.Contains(row.Account) && Outstanding(row.Order.State) ||
                        retainedKeys != null && retainedKeys.Contains(row.Account + "|" + row.Order.OrderID))
                        result.Add(new MirrorSdkOrder(row.Order, "working_order_review"));
            }
            RequireCurrentReview();
            return result.ToArray();
        }

        internal static bool Outstanding(ETM_OrderState value)
        {
            var state = MirrorSdkStates.Convert(value);
            return state != MirrorState.Filled && state != MirrorState.Cancelled && state != MirrorState.Rejected;
        }

        public bool AcknowledgeSnapshot(long token)
        {
            if (!NeedsSnapshot || reloading || token == 0 || token != revision || token != offeredRevision) return false;
            // A native callback can enqueue newer terms while the host
            // reconciles the offered rows. Remove only the covered prefix.
            for (int index = 0; index < coveredChanges; ++index) changes.Dequeue();
            coveredChanges = 0; initial = false; NeedsSnapshot = false; offeredRevision = 0;
            return true;
        }
        public MirrorSdkOrder[] Pump()
        {
            // Draining the queue before acknowledging an offer makes its
            // covered prefix obsolete. The caller can request a fresh offer.
            if (readingSnapshot) Invalidate();
            offeredRevision = 0;
            manager.ProcessEvents(TimeSpan.FromMilliseconds(5));
            if (initial)
            {
                initial = false;
                changes.Clear();
                Order[] snapshot = manager.TradingData.Orders.Items;
                if (snapshot.Length > Capacity) Invalidate();
                var result = new List<MirrorSdkOrder>(Math.Min(snapshot.Length, Capacity));
                foreach (Order order in snapshot.Take(Capacity))
                {
                    try { result.Add(new MirrorSdkOrder(order, "snapshot", refreshNative)); }
                    catch { Invalidate(); }
                }
                return result.ToArray();
            }
            int count = Math.Min(changes.Count, 256);
            var batch = new MirrorSdkOrder[count];
            for (int index = 0; index < count; ++index) batch[index] = changes.Dequeue();
            return batch;
        }
        public void Dispose()
        {
            manager.TradingData.Orders.Added -= Added;
            manager.TradingData.Orders.Changed -= Changed;
            manager.TradingData.Orders.Deleted -= Deleted;
            manager.TradingData.Orders.ReloadStarted -= Reload;
            manager.TradingData.Orders.ReloadFinished -= ReloadFinished;
            manager.TradingData.Orders.DeletedAll -= DeletedAll;
            changes.Clear();
        }
    }
}
#endif
