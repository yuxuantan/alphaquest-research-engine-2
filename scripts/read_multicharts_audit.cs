// Standalone, private SDK history reader. No trading controllers or order commands.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Web.Script.Serialization;
using AlphaQuest.Mirroring;
using ATCenterProxy.interop;
using PowerLanguage.TradeManager;

internal static class ReadMultiChartsAudit
{
    [STAThread]
    static int Main(string[] args)
    {
        var sdk = Environment.GetEnvironmentVariable("ALPHAQUEST_MC_SDK") ??
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), @"TS Support\MultiCharts .NET64");
        AppDomain.CurrentDomain.AssemblyResolve += (sender, e) => {
            string file = Path.Combine(sdk, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(file) ? Assembly.LoadFrom(file) : null;
        };
        try
        {
            if (args.Length > 2) throw new ArgumentException("Pass UTC start and end (Z), a UTC end, or --fills.");
            bool fills = args.Length == 1 && args[0] == "--fills";
            DateTime now = DateTime.UtcNow;
            DateTime end = fills || args.Length == 0 ? now : ParseUtc(args[args.Length - 1]);
            DateTime start = args.Length == 2 ? ParseUtc(args[0]) : end.AddHours(-24);
            if (start.Year < 2000 || start >= end || end > now)
                throw new ArgumentException("Choose a positive UTC interval from 2000 onward ending by now.");
            if (!Process.GetProcessesByName("MultiCharts64").Any(p => p.SessionId == Process.GetCurrentProcess().SessionId))
                throw new InvalidOperationException("Open MultiCharts in the same Windows desktop session as the reader.");
            Console.OutputEncoding = new System.Text.UTF8Encoding(false);
            Console.WriteLine(new JavaScriptSerializer { MaxJsonLength = 67108864 }.Serialize(Capture(start, end, fills)));
            return 0;
        }
        catch (Exception error) { Console.Error.WriteLine(error.Message); return 1; }
    }

    static DateTime ParseUtc(string value)
    {
        DateTime result;
        if (!value.EndsWith("Z", StringComparison.Ordinal) ||
            !DateTime.TryParse(value, CultureInfo.InvariantCulture, DateTimeStyles.AdjustToUniversal, out result))
            throw new ArgumentException("Use ISO 8601 UTC timestamps ending in Z.");
        return result;
    }

    static string Stamp(DateTime t) { return t.ToUniversalTime().ToString("o", CultureInfo.InvariantCulture); }

    // Supplementary information only. An unsupported broker field must not hide a fill.
    static object FillTerms(Order order)
    {
        try
        {
            var info = order.Object as ITC_StrategyInfo;
            if (info == null || order.IsManual) return null;
            double value = info.BigPointValue;
            return new {
                chart = info.ChartID, strategy_id = Convert.ToString(info.ID, CultureInfo.InvariantCulture),
                resolution = order.Resolution, currency = info.StrategyCurrency,
                instrument_currency = info.CurrencyOf1stInstrument,
                point_value = value > 0 && !double.IsInfinity(value) ? (double?)value : null
            };
        }
        catch (Exception) { return null; }
    }

    sealed class Ledger
    {
        public MirrorRoute[] Routes;
        public MirrorHistoryStore History;
    }

    static IEnumerable<object> Bindings(IEnumerable<Ledger> ledgers, Order order)
    {
        string key = order.Profile + "|" + order.Account + "|" + order.OrderID;
        string fingerprint;
        try { fingerprint = MirrorPhysicalIdentity.Fingerprint(order.Profile, order.Account, order.MCBasedID,
            order.BrokerBasedID, order.BrokerSymbol, order.GeneratedDT); }
        catch (InvalidOperationException) { yield break; }
        foreach (var ledger in ledgers)
        foreach (bool source in new[] { true, false })
        {
            var routes = ledger.Routes.AsEnumerable();
            if (ledger.History != null)
            {
                var lookup = ledger.History.Find(source, key, fingerprint);
                while (!lookup.Complete && ledger.History.ProcessOne()) { }
                if (!lookup.Complete || lookup.Failure != null) throw new IOException(lookup.Failure ?? "Incomplete archived ownership lookup.");
                routes = routes.Concat(lookup.Matches);
            }
            foreach (var route in routes)
            foreach (var ticket in route.Tickets.Values)
            {
                var ids = source ? ticket.LeaderFingerprints : ticket.FollowerFingerprints;
                string exact;
                if (!ids.TryGetValue(key, out exact) || exact != fingerprint) continue;
                MirrorOrder terms;
                (source ? ticket.LeaderPhysicalTerms : ticket.FollowerPhysicalTerms).TryGetValue(key, out terms);
                var contract = route.SourceContext == null ? null : route.SourceContext.Contract;
                var trade = route.Trades[ticket.Desired.TradeKey];
                var tickets = route.Tickets.Values.Where(t => t.Desired.TradeKey == trade.Key).ToArray();
                // Compare both sides, including a completely missed round trip that ends flat.
                int expectedBuys = trade.SizeDenominator == 0 ? tickets.Where(t => t.Desired.Side > 0).Sum(t => t.LeaderFilled) :
                    trade.ScaleQuantity(trade.EntrySide > 0 ? trade.LeaderEntered : trade.LeaderExited);
                int expectedSells = trade.SizeDenominator == 0 ? tickets.Where(t => t.Desired.Side < 0).Sum(t => t.LeaderFilled) :
                    trade.ScaleQuantity(trade.EntrySide > 0 ? trade.LeaderExited : trade.LeaderEntered);
                yield return new {
                    role = source ? "leader" : "follower", instance = route.Instance, signal = ticket.Desired.BaseName ?? ticket.Desired.Name,
                    logical_order = ticket.Desired.Key, quantity = terms == null ? (int?)null : terms.Quantity,
                    intervention = ticket.External || ticket.Correction,
                    allocation = trade.SizeDenominator == 0 ? "CopyLeader 1/1" :
                        trade.Policy.QuantityMode + " " + trade.SizeNumerator + "/" + trade.SizeDenominator,
                    leader_filled = ticket.LeaderFilled, follower_state = ticket.FollowerState.ToString(),
                    follower_pending = !string.IsNullOrEmpty(ticket.Pending),
                    allocated_fill = ticket.External || ticket.Correction || trade.Detached || trade.External ||
                        trade.Skipped || trade.Correcting || trade.AwaitingJoin || trade.JoinApproved ||
                        ticket.HistoricalFilled != 0 || ticket.EntryCorrectionFilled != 0 ||
                        ticket.Desired.CombinedReversalQuantity != 0 ||
                        ticket.UnprovenLeaderIds.Count != 0 || ticket.UnprovenFollowerIds.Count != 0 ? (int?)null :
                        MirrorEngine.AllocatedQuantity(route, ticket, trade, ticket.Desired, ticket.LeaderFilled),
                    ticket_filled = ticket.FollowerFilled,
                    leader_profile = route.SourceContext == null ? null : route.SourceContext.Profile,
                    leader_account = route.SourceContext == null ? null : route.SourceContext.Account,
                    destination = route.Destination, episode = trade.Key, expected_buys = expectedBuys, expected_sells = expectedSells,
                    follower_buys = tickets.Where(t => t.Desired.Side > 0).Sum(t => t.FollowerFilled),
                    follower_sells = tickets.Where(t => t.Desired.Side < 0).Sum(t => t.FollowerFilled),
                    route_review = trade.Detached || trade.External || trade.Skipped || trade.AwaitingJoin || trade.JoinApproved || trade.Correcting,
                    side = terms == null ? null : terms.Side == 1 ? "Buy" : "Sell",
                    symbol = contract == null ? null : contract.Symbol, kind = terms == null ? null : terms.Kind.ToString(),
                    order_role = terms == null ? null : terms.Exit ? "Exit" : "Entry",
                    stop = terms == null || contract == null || terms.Kind != MirrorKind.Stop && terms.Kind != MirrorKind.StopLimit
                        ? (double?)null : terms.StopTicks * contract.Tick,
                    limit = terms == null || contract == null || terms.Kind != MirrorKind.Limit && terms.Kind != MirrorKind.StopLimit
                        ? (double?)null : terms.LimitTicks * contract.Tick
                };
            }
        }
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    static object Capture(DateTime start, DateTime end, bool fills)
    {
        var ledgers = new List<Ledger>();
        var warnings = new List<string>();
        var local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        try
        {
            foreach (string scope in new[] { "Mirroring", "MirrorRoutingQualification" })
            {
                var path = Path.Combine(local, "AlphaQuest", scope, "orders.journal");
                if (!File.Exists(path)) { warnings.Add(scope + " journal unavailable."); continue; }
                var snapshot = MirrorJournal.ReadSnapshot(path);
                ledgers.Add(new Ledger { Routes = snapshot.Routes, History = Directory.Exists(path + ".history") ?
                    new MirrorHistoryStore(path + ".history", null) : null });
            }
            using (var manager = new TradeManager(true))
            {
                var orders = manager.TradingData.Orders;
                // The SDK filters by order history. Include orders created before the window.
                orders.IntervalFltr.Set(new DateTime(2000, 1, 1), DateTime.Today.AddYears(1));
                orders.StrategyIDFltr.CurrentValue = -1;
                var native = manager.Com_StrategyOrders;
                var filters = (ITC_OrderListFilter)native;
                filters.ApplySync(1);
                if (!orders.AccountFltr.CurrentIsAll || !orders.ProfileFltr.CurrentIsAll || !orders.SymbolFltr.CurrentIsAll ||
                    !orders.StatesFilter.CurrentIsAll || !filters.SourceFilter.CurrentIsDefault || filters.OnlyActive ||
                    filters.NoATMOrders || orders.StrategyIDFltr.CurrentValue != -1 || native.Count >= native.MaxCount)
                    throw new InvalidOperationException("MultiCharts returned a restricted order history.");
                var profiles = manager.TradingProfiles.Select(p => new { name = p.Name, accounts = p.Accounts ?? new string[0],
                    history_from = new Dictionary<string, string>(StringComparer.Ordinal),
                    retained_accounts = new SortedSet<string>(StringComparer.Ordinal), connection = p.ConnectionState.ToString() }).ToArray();
                var inventory = profiles.ToDictionary(p => p.name);
                if (profiles.Length == 0) throw new InvalidOperationException("No MultiCharts profiles in this Windows session.");
                var rows = new List<object>();
                var terms = new List<object>();
                int count = native.Count;
                for (int index = 0; index < count; index++)
                {
                    var item = native.Item[index];
                    // Alert polling needs no account-history inventory for old terminal orders.
                    // Keep working orders of any age, including prior-day partial fills.
                    object terminal = fills ? item.DeathdayGMT : null;
                    if (terminal != null)
                    {
                        var death = DateTime.SpecifyKind(Convert.ToDateTime(terminal), DateTimeKind.Utc);
                        if (death.Year >= 2000 && death < start) continue;
                    }
                    var o = new Order(item);
                    if (fills && o.FilledContracts == 0) continue;
                    if (inventory.ContainsKey(o.Profile) && !string.IsNullOrEmpty(o.Account))
                        inventory[o.Profile].retained_accounts.Add(o.Account);
                    if (item.BirthdayGMT == null || o.FinalDT.HasValue && item.DeathdayGMT == null)
                        throw new InvalidOperationException("MultiCharts returned an order without its UTC lifecycle time.");
                    var generated = DateTime.SpecifyKind(Convert.ToDateTime(item.BirthdayGMT), DateTimeKind.Utc);
                    if (inventory.ContainsKey(o.Profile) && !string.IsNullOrEmpty(o.Account))
                    {
                        var history = inventory[o.Profile].history_from;
                        string prior, current = Stamp(generated);
                        if (!history.TryGetValue(o.Account, out prior) || string.CompareOrdinal(current, prior) < 0)
                            history[o.Account] = current;
                    }
                    var final = o.FinalDT.HasValue ? (DateTime?)DateTime.SpecifyKind(Convert.ToDateTime(item.DeathdayGMT), DateTimeKind.Utc) : null;
                    if (generated >= end || final < start) continue;
                    if (fills) terms.Add(FillTerms(o));
                    rows.Add(new { id = o.OrderID, profile = o.Profile, account = o.Account, strategy = o.StrategyName,
                        workspace = o.Workspace, name = o.Name, manual = o.IsManual, broker_id = o.BrokerBasedID,
                        oco = string.IsNullOrWhiteSpace(o.OCOGroupID) ? null : o.OCOGroupID,
                        symbol = o.BrokerSymbol, chart_symbol = o.MCSymbol, side = o.Action.ToString().Replace("eTM_OA_", ""),
                        kind = o.Category.ToString().Replace("eTM_OC_", ""), state = o.State.ToString().Replace("eTM_OS_", ""),
                        role = o.Type.ToString().Replace("eTM_OT_", ""), quantity = o.Contracts, filled = o.FilledContracts,
                        price = o.ExecPrice, limit = o.LimitPrice, stop = o.StopPrice, generated = Stamp(generated),
                        final = final.HasValue ? Stamp(final.Value) : null, bindings = Bindings(ledgers, o).Distinct().ToArray(),
                        declaration = o.IsManual ? null : SignalDeclarations.Find(o.StrategyName, o.Name) });
                }
                if (count != native.Count) throw new InvalidOperationException("Order history changed during capture. Retry.");
                if (fills) return new { format = "alphaquest-multicharts-fills-v2", terms,
                    start = Stamp(start), end = Stamp(end), captured = Stamp(DateTime.UtcNow), profiles, warnings, rows };
                return new { format = "alphaquest-multicharts-orders-v1",
                    start = Stamp(start), end = Stamp(end),
                    captured = Stamp(DateTime.UtcNow), profiles, warnings, rows };
            }
        }
        finally { foreach (var ledger in ledgers) if (ledger.History != null) ledger.History.Close(); }
    }
}
