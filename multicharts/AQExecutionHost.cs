#if !AQ_ROUTING_TEST
namespace PowerLanguage.Function
{
    using System;
    using System.Collections.Generic;
    using System.Linq;
    using AlphaQuest.Mirroring;
    using PowerLanguage.Strategy;
    using PowerLanguage.TradeManager;
    using ATCenterProxy.interop;

    // Opt in only for single-account signals that support the chart's native economics.
    public interface IExactInstrumentPrimary { }

    public partial class AQMultiAccountRouting
    {
        private static readonly ExecutionBook primaryBook = new ExecutionBook();
        private static readonly TimeZoneInfo chicagoZone = TimeZoneInfo.FindSystemTimeZoneById("Central Standard Time");
        private ExecutionGuard guard;
        private MirrorSdkSession observer;
        private MirrorSdkQuoteSession prices;
        private MirrorContractBinding binding;
        private string primaryProfile, primaryAccount, notice;
        private int? executionLimit;
        private int lastGuardBar;
        private DateTime lastResolution;
        private readonly Dictionary<int, MirrorSdkOrder> working = new Dictionary<int, MirrorSdkOrder>();
        private readonly HashSet<int> manualExecutions = new HashSet<int>();
        private readonly List<MirrorSdkOrder> lostExits = new List<MirrorSdkOrder>();

        private void ReleaseExecution()
        {
            if (guard != null) guard.Leave();
            guard = null;
            notice = null;
            binding = null;
            lastGuardBar = -1;
            working.Clear();
            manualExecutions.Clear();
            lostExits.Clear();
            var prior = observer;
            var quotes = prices;
            observer = null;
            prices = null;
            try { if (quotes != null) quotes.Dispose(); }
            finally { if (prior != null) prior.Dispose(); }
        }

        private void Status(string reason)
        {
            if (notice == reason) return;
            notice = reason;
            signal.Output.WriteLine("Execution guard | {0} | {1}", signal.GetType().Name,
                reason ?? "Entry checks passed");
        }

        private void ResolveExecution(SignalObject owner, DateTime now)
        {
            var info = owner.Bars.Info;
            var symbol = new MCSymbolInfo { symbol = info.ASymbolInfo2, data_feed = info.DataFeed };
            var raw = symbol.symbol;
            bool future = raw.SymbolCategory == MTPA_MCSymbolCategories.eMTPA_MCSC_FUTURE;
            if (raw.SymbolName != info.Name || (!future && !(owner is IExactInstrumentPrimary)) ||
                (!string.IsNullOrEmpty(info.RTSymbolName) && info.RTSymbolName != info.Name) ||
                (!string.IsNullOrEmpty(info.RTDataFeed) && info.RTDataFeed != info.DataFeed) ||
                (!string.IsNullOrEmpty(info.RTExchange) && info.RTExchange != info.Exchange))
                throw new InvalidOperationException("Use the same explicit supported instrument for history and real time.");
            var today = TimeZoneInfo.ConvertTimeFromUtc(now, chicagoZone);
            MirrorContractBinding mapped;
            if (future)
            {
                var chart = MirrorContractIdentity.Future(raw.SymbolName, raw.SymbolRoot, raw.SymbolExchange,
                    raw.SymbolCurrency.ToString(), raw.SymbolExpiry, raw.MinMove, raw.PriceScale, raw.BigPointValue);
                mapped = MirrorSdkContracts.Resolve(owner.TradeManager, primaryProfile, symbol,
                    name => owner.SymbolStorage.GetSymbols(symbol.data_feed, name));
                ExecutionGuard.RequirePair(chart, mapped.Identity, today);
            }
            else
            {
                mapped = MirrorSdkContracts.ResolveExact(owner.TradeManager, primaryProfile, symbol,
                    owner.SymbolStorage.GetSymbols(symbol.data_feed, raw.SymbolName), today);
            }
            if (binding != null && (!binding.Identity.SameContract(mapped.Identity) ||
                binding.Identity.Symbol != mapped.Identity.Symbol || binding.NativeBrokerSymbol != mapped.NativeBrokerSymbol))
                throw new InvalidOperationException("Broker mapping changed during automation. Stop and reconcile.");
            if (binding == null)
            {
                binding = mapped;
                guard = new ExecutionGuard(primaryBook, primaryProfile.Length + ":" + primaryProfile +
                    primaryAccount.Length + ":" + primaryAccount + mapped.Identity.Key);
            }
            lastResolution = now;
        }

        private bool Matches(string broker, string mc)
        {
            return broker == binding.NativeBrokerSymbol || broker == binding.Identity.Symbol ||
                string.IsNullOrEmpty(broker) && mc == binding.Identity.Symbol;
        }

        private void ObserveOrders(MirrorSdkOrder[] rows, bool baseline, int position, DateTime now)
        {
            bool rejected = false, cancelled = false;
            if (baseline)
            {
                working.Clear();
                manualExecutions.Clear();
            }
            foreach (var row in rows)
            {
                if (row.Profile != primaryProfile || row.Account != primaryAccount ||
                    !Matches(row.BrokerSymbol, row.MCSymbol)) continue;
                var state = MirrorSdkStates.Convert(row.State);
                if (state == MirrorState.Filled && row.IsManual && row.FilledContracts > 0 &&
                    manualExecutions.Add(row.OrderID) && !baseline)
                {
                    if (row.Action == ETM_OrderAction.eTM_OA_Buy || row.Action == ETM_OrderAction.eTM_OA_Sell)
                        guard.ManualExecution(row.Action == ETM_OrderAction.eTM_OA_Buy ? row.FilledContracts : -row.FilledContracts, now);
                    else guard.Stop("Unknown manual execution direction. Check broker positions.");
                }
                if (MirrorSdkFeed.Outstanding(row.State))
                {
                    if (baseline || row.IsManual) guard.Stop("Working order at activation, reload or manual intervention. Reconcile before restarting.");
                    working[row.OrderID] = row;
                }
                else
                {
                    working.Remove(row.OrderID);
                    if (baseline) continue;
                    rejected |= state == MirrorState.Rejected;
                    if (state == MirrorState.Cancelled && row.Type == ETM_OrderType.eTM_OT_Exit &&
                        !row.IsManual && position != 0 && guard.Halt == null &&
                        (string.IsNullOrEmpty(row.StrategyName) || row.StrategyName == signal.GetType().Name))
                    {
                        if (lostExits.Count >= 32) guard.Stop("Repeated exit cancellations. Inspect working protection.");
                        else lostExits.Add(row);
                        cancelled = true;
                    }
                }
            }
            if (position == 0) lostExits.Clear();
            else lostExits.RemoveAll(old => working.Values.Any(order => !order.IsManual &&
                order.Type == ETM_OrderType.eTM_OT_Exit && MirrorSdkStates.Convert(order.State) == MirrorState.Working &&
                ExecutionGuard.SameExit(MirrorHostRegistration.SourceIdentity(old), MirrorHostRegistration.SourceIdentity(order),
                    (int)old.Category, (int)order.Category, (int)old.Action, (int)order.Action,
                    Math.Abs(position), order.LeftContracts)));
            guard.Protection(now, cancelled, lostExits.Count != 0, rejected);
        }

        private void SampleExecution(SignalObject owner, bool decision)
        {
            DateTime now = DateTime.UtcNow;
            if (owner.Environment.CalcReason == CalculationReason.Default)
            {
                if (string.IsNullOrWhiteSpace(owner.Profile) || string.IsNullOrWhiteSpace(owner.Account))
                    throw new InvalidOperationException("Waiting for the primary broker profile and account.");
                if (binding != null && (primaryProfile != owner.Profile || primaryAccount != owner.Account))
                {
                    guard.Stop("Primary account changed. Stop and reconcile.");
                    throw new InvalidOperationException(guard.Halt);
                }
                primaryProfile = owner.Profile;
                primaryAccount = owner.Account;
                if (binding == null || decision || now - lastResolution >= TimeSpan.FromMinutes(1))
                {
                    // A failed refresh must invalidate the previous approval
                    // even if the next close arrives on a timer.
                    lastResolution = DateTime.MinValue;
                    ResolveExecution(owner, now);
                }
            }
            if (binding == null) throw new InvalidOperationException("Waiting for a primary chart callback.");
            if (observer == null) observer = new MirrorSdkSession();
            // A price outage must not blind the manual-close observer.
            string quoteError = null;
            try
            {
                if (prices == null) prices = MirrorSdkQuoteSession.Open(primaryProfile, binding.SubmissionSymbol, binding.Identity.Tick);
                prices.Pump();
            }
            catch (Exception error)
            {
                quoteError = error.Message;
                var failed = prices;
                prices = null;
                if (failed != null) failed.Dispose();
            }
            var changes = observer.Feed.Pump();
            if (!observer.CompleteScope() || !observer.Manager.TradingProfiles.Any(p =>
                p.Name == primaryProfile && p.ConnectionState == ETM_ConnectionChanged.eTM_CC_Connected))
            {
                observer.Feed.RequireSnapshot();
                throw new InvalidOperationException("Broker connection or order visibility is incomplete.");
            }
            var strategy = owner.StrategyInfo;
            if (strategy.Signals == null || strategy.Signals.Length != 1)
                throw new InvalidOperationException("Use one signal per automated chart.");
            int chart = strategy.MarketPosition;
            if (observer.Feed.NeedsSnapshot)
            {
                MirrorSdkOrder[] snapshot;
                long token;
                if (!observer.Feed.TrySnapshot(out snapshot, out token) || !observer.Feed.AcknowledgeSnapshot(token))
                    throw new InvalidOperationException("Waiting for the complete broker order snapshot.");
                ObserveOrders(snapshot, true, chart, now);
            }
            else ObserveOrders(changes, false, chart, now);
            if (!observer.Feed.CurrentForReview)
                throw new InvalidOperationException("Waiting for pending broker updates.");
            var rows = observer.Positions().Where(p => p.Profile == primaryProfile && p.Account == primaryAccount &&
                Matches(p.BrokerSymbol, p.MCSymbol)).ToArray();
            if (rows.Length > 1) throw new InvalidOperationException("Ambiguous broker position rows.");
            guard.Reconcile(now, chart, strategy.MarketPositionAtBrokerForTheStrategy,
                strategy.MarketPositionAtBroker, rows.Length == 0 ? 0 : rows[0].Net);
            if (decision)
            {
                now = DateTime.UtcNow;
                if (now < lastResolution || now - lastResolution > TimeSpan.FromMinutes(1))
                    throw new InvalidOperationException("Waiting for a fresh contract mapping check.");
                ExecutionEntryAllowed = guard.Entries(now, TimeZoneInfo.ConvertTimeFromUtc(now, chicagoZone),
                    owner.Bars.Time[0], owner.Bars.CurrentBar, owner.Bars.LastBarInSession, prices == null ? null : prices.Latest,
                    binding.Identity.Tick, owner.Bars.Close[0], executionLimit.Value);
                Status(guard.Halt ?? quoteError ?? guard.Block);
            }
            else if (guard.Halt != null) Status(guard.Halt);
        }

        // SDK contexts stay on the calculation thread. The private quote
        // subscription must drain more often than its 250 ms freshness bound.
        private bool GuardCallback(SignalObject owner, bool serviced)
        {
            var env = owner.Environment;
            ExecutionEntryAllowed = true;
            ExecutionCutoff = false;
            if (!env.IsAutoTradingMode || env.ApplicationCode != EApplicationCode.Charting || env.Optimizing)
            {
                if (binding != null) ReleaseExecution();
                return serviced;
            }
            if (!executionLimit.HasValue) return serviced; // Monitor and scripted qualification sources.
            ExecutionEntryAllowed = false;
            bool timer = env.CalcReason == CalculationReason.Timer;
            if (!env.IsRealTimeCalc && (!timer || binding == null)) return serviced;
            signal = owner;
            bool close = env.IsRealTimeCalc && owner.Bars.Status == EBarState.Close && owner.Bars.CurrentBar > lastGuardBar;
            if (close) lastGuardBar = owner.Bars.CurrentBar;
            try
            {
                if (close) ExecutionCutoff = ExecutionGuard.Restricted(owner.Bars.Time[0]);
                SampleExecution(owner, close);
            }
            catch (Exception ex)
            {
                ExecutionEntryAllowed = false;
                if (guard != null) guard.Unavailable(ex.Message);
                Status(ex.Message);
            }
            owner.ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(100));
            if (guard != null && guard.ExternalFlat)
            {
                if (mirrorRegistration != null && mirrorFault == null)
                    CaptureFault(new InvalidOperationException(guard.Halt));
                return true;
            }
            // A timer can be the first and only callback for a closing bar.
            return serviced && !(timer && close && !Preview && router == null);
        }
    }
}
#endif
