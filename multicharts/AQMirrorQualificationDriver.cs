// Controlled source strategy for installed-host PAPER qualification only.
// It cannot trade a different profile/account, and is unarmed by default.
namespace AlphaQuest.Qualification
{
    using System;
    using System.Globalization;

    public static class QualificationScope
    {
        public static void Require(bool armed, bool autoTrading, string profile, string account, string plugin,
            bool connectedAccount, bool confirmationRequired)
        {
            if (!armed || !autoTrading || profile != "AQ Mirror Qualification" || account != "AQ QUAL LEADER" ||
                plugin != "Paper Trader" || !connectedAccount || confirmationRequired)
                throw new InvalidOperationException("Qualification source requires an armed dedicated Paper Trader leader with confirmation disabled.");
        }
    }

    internal sealed class QualificationCommand
    {
        public string Id, Action;
        public int Side, Quantity;
        public double Stop, Limit, NativeStop, NativeTarget;
        public string Canonical()
        {
            return string.Join("|", new[] { Id, Action, Side.ToString(CultureInfo.InvariantCulture), Quantity.ToString(CultureInfo.InvariantCulture),
                Stop.ToString("R", CultureInfo.InvariantCulture), Limit.ToString("R", CultureInfo.InvariantCulture),
                NativeStop.ToString("R", CultureInfo.InvariantCulture), NativeTarget.ToString("R", CultureInfo.InvariantCulture) });
        }
        public static QualificationCommand Parse(string text, double tick)
        {
            if (text == null || text.Length > 4096 || tick <= 0 || double.IsNaN(tick) || double.IsInfinity(tick))
                throw new ArgumentException("Invalid qualification command size or tick.");
            string[] fields = text.Trim().Split('|');
            Guid id;
            if (fields.Length != 8 || !Guid.TryParseExact(fields[0], "N", out id))
                throw new ArgumentException("Command requires GUID|Action|Side|Qty|Stop|Limit|NativeStopAmount|NativeTargetAmount.");
            var command = new QualificationCommand { Id = fields[0], Action = fields[1],
                Side = int.Parse(fields[2], CultureInfo.InvariantCulture), Quantity = int.Parse(fields[3], CultureInfo.InvariantCulture),
                Stop = double.Parse(fields[4], CultureInfo.InvariantCulture), Limit = double.Parse(fields[5], CultureInfo.InvariantCulture),
                NativeStop = double.Parse(fields[6], CultureInfo.InvariantCulture), NativeTarget = double.Parse(fields[7], CultureInfo.InvariantCulture) };
            if (Array.IndexOf(new[] { "Report", "Market", "MarketCash", "MarketEod", "Stop", "Limit", "StopLimit", "Native", "NativeCash", "NativeEod", "Withdraw", "Flat" }, command.Action) < 0 ||
                command.Side != 1 && command.Side != -1 || command.Quantity < 1 || command.Quantity > 2)
                throw new ArgumentException("Unsupported qualification action, side or quantity (1-2 only).");
            foreach (double value in new[] { command.Stop, command.Limit, command.NativeStop, command.NativeTarget })
                if (value < 0 || value > 100000000 || double.IsNaN(value) || double.IsInfinity(value) || Math.Abs(value / tick - Math.Round(value / tick)) > .000001)
                    throw new ArgumentException("Qualification prices/distances require bounded nonnegative whole ticks.");
            if ((command.Action == "Stop" || command.Action == "StopLimit") && command.Stop <= 0 ||
                (command.Action == "Limit" || command.Action == "StopLimit") && command.Limit <= 0)
                throw new ArgumentException("Resting qualification orders require a positive price.");
            return command;
        }
    }
}

#if !AQ_QUALIFICATION_TEST
namespace PowerLanguage.Strategy
{
    using System;
    using System.Globalization;
    using System.IO;
    using System.Linq;
    using System.Text;
    using System.Text.RegularExpressions;
    using ATCenterProxy.interop;
    using Command = AlphaQuest.Qualification.QualificationCommand;

    [IOGMode(IOGMode.Disabled)]
    public class AQMirrorQualificationDriver : SignalObject
    {
        private const string ProfileName = "AQ Mirror Qualification", AccountName = "AQ QUAL LEADER";
        private string instance, directory, lastCommand, slot, logFile;
        private Command wanted;
        private double nativeStop, nativeTarget, lastPosition = double.NaN;
        private bool nativeCash;
        private bool nativeExitOnClose;
        private bool canInspectTrades;
        private bool scopeBlocked;
        private IOrderMarket buy, sell, exitLong, exitShort;
        private IOrderPriced buyStop, sellStop, buyLimit, sellLimit;
        private IOrderStopLimit buyStopLimit, sellStopLimit;

        [Input] public bool Armed { get; set; }
        [Input] public string Label { get; set; }

        public AQMirrorQualificationDriver(object context) : base(context) { Armed = false; Label = "SourceA"; }

        protected override void Create()
        {
            buy = OrderCreator.MarketNextBar(new SOrderParameters(Contracts.Default, "AQ-Q-Buy", EOrderAction.Buy));
            sell = OrderCreator.MarketNextBar(new SOrderParameters(Contracts.Default, "AQ-Q-Sell", EOrderAction.SellShort));
            exitLong = OrderCreator.MarketNextBar(new SOrderParameters(Contracts.Default, "AQ-Q-ExitL", EOrderAction.Sell, OrderExit.Total));
            exitShort = OrderCreator.MarketNextBar(new SOrderParameters(Contracts.Default, "AQ-Q-ExitS", EOrderAction.BuyToCover, OrderExit.Total));
            buyStop = OrderCreator.Stop(new SOrderParameters(Contracts.Default, "AQ-Q-StopL", EOrderAction.Buy));
            sellStop = OrderCreator.Stop(new SOrderParameters(Contracts.Default, "AQ-Q-StopS", EOrderAction.SellShort));
            buyLimit = OrderCreator.Limit(new SOrderParameters(Contracts.Default, "AQ-Q-LimitL", EOrderAction.Buy));
            sellLimit = OrderCreator.Limit(new SOrderParameters(Contracts.Default, "AQ-Q-LimitS", EOrderAction.SellShort));
            buyStopLimit = OrderCreator.StopLimit(new SOrderParameters(Contracts.Default, "AQ-Q-SLL", EOrderAction.Buy));
            sellStopLimit = OrderCreator.StopLimit(new SOrderParameters(Contracts.Default, "AQ-Q-SLS", EOrderAction.SellShort));
        }

        protected override void StartCalc()
        {
            canInspectTrades = false;
            if (Environment.Optimizing || Environment.ApplicationCode != EApplicationCode.Charting)
                throw new InvalidOperationException("Qualification driver requires a chart, not optimization or Portfolio Trader.");
            if (!Regex.IsMatch(Label ?? "", "^[A-Za-z0-9_-]{1,24}$")) throw new ArgumentException("Use a short alphanumeric Label.");
            const string prefix = "AQQualification.v1\n";
            instance = PersistData != null && PersistData.StartsWith(prefix, StringComparison.Ordinal) ? PersistData.Substring(prefix.Length) : Guid.NewGuid().ToString("N");
            Guid checkedId;
            if (!Guid.TryParseExact(instance, "N", out checkedId)) throw new ArgumentException("Invalid qualification instance identity.");
            PersistData = prefix + instance;
            directory = Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.CommonApplicationData), "AlphaQuest", "MirrorQualification", "driver");
            Directory.CreateDirectory(directory);
            logFile = Path.Combine(directory, "source-" + Label + "-" + DateTime.UtcNow.ToString("yyyyMMdd-HHmmss") + "-" + Guid.NewGuid().ToString("N") + ".tsv");
            lastCommand = slot = null; wanted = null; nativeStop = nativeTarget = 0; lastPosition = double.NaN;
            nativeCash = false;
            nativeExitOnClose = false;
            scopeBlocked = false;
            TradeManager.TradingData.Orders.ProfileFltr.CurrentValue = ProfileName;
            TradeManager.TradingData.Orders.AccountFltr.CurrentValue = AccountName;
            Record("start", null, null);
            Output.WriteLine("Qualification driver {0} is {1}; command file {2}. Only {3}|{4} is permitted.",
                Label, Armed ? "armed" : "unarmed", Path.Combine(directory, "command-" + Label + ".txt"), ProfileName, AccountName);
        }

        private double Tick()
        {
            double value = Bars.Info.MinMove / Bars.Info.PriceScale;
            if (value <= 0 || double.IsNaN(value) || double.IsInfinity(value)) throw new ArgumentException("Invalid chart tick.");
            return value;
        }

        private Command ReadCommand()
        {
            string path = Path.Combine(directory, "command-" + Label + ".txt");
            if (!File.Exists(path)) return null;
            if (new FileInfo(path).Length > 4096) throw new IOException("Qualification command exceeds 4 KiB.");
            Command command = Command.Parse(File.ReadAllText(path), Tick());
            return command.Id == lastCommand ? null : command;
        }

        private void RequirePaperScope()
        {
            var profile = TradeManager.TradingProfiles.SingleOrDefault(value => value.Name == ProfileName);
            AlphaQuest.Qualification.QualificationScope.Require(Armed, Environment.IsAutoTradingMode, Profile, Account,
                profile == null ? null : profile.PluginName, profile != null && profile.ConnectionState == ETM_ConnectionChanged.eTM_CC_Connected &&
                profile.Accounts.Contains(AccountName), Environment.OrderConfirmationRequired);
        }

        private bool Claim(Command command)
        {
            lastCommand = command.Id;
            string marker = Path.Combine(directory, instance + "-" + command.Id + ".claimed");
            if (File.Exists(marker)) { Record("already-claimed-no-replay", command, null); return false; }
            using (var stream = new FileStream(marker, FileMode.CreateNew, FileAccess.Write, FileShare.Read))
            {
                byte[] bytes = Encoding.UTF8.GetBytes(Label + "\n" + command.Canonical() + "\n" + DateTime.UtcNow.ToString("o"));
                stream.Write(bytes, 0, bytes.Length); stream.Flush(true);
            }
            Record("claimed-before-send", command, null);
            return true;
        }

        protected override void CalcBar()
        {
            canInspectTrades = true;
            if (!Environment.IsRealTimeCalc && Environment.CalcReason != CalculationReason.Timer) return;
            TradeManager.ProcessEvents(TimeSpan.FromMilliseconds(5));
            double position = StrategyInfo.MarketPosition;
            if (position != lastPosition) { lastPosition = position; Record("position", null, null); }
            var command = ReadCommand();
            if (command != null && command.Action == "Report")
            {
                if (Claim(command)) Record("report", command, null);
                command = null;
            }
            if (!Armed || !Environment.IsAutoTradingMode) { ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(100)); return; }
            try { RequirePaperScope(); }
            catch (InvalidOperationException error)
            {
                // During activation/deactivation the host can clear Account
                // before its Auto Trading flag changes. Refuse all generation
                // and Send calls without turning this transition into an error.
                if (!scopeBlocked) { Output.WriteLine("Qualification source blocked; no order sent. {0}", error.Message); scopeBlocked = true; }
                ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(100));
                return;
            }
            scopeBlocked = false;
            if (Environment.CalcReason != CalculationReason.Default || Bars.Status != EBarState.Close)
            { ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(100)); return; }
            if (command != null && Claim(command))
            {
                nativeStop = command.NativeStop; nativeTarget = command.NativeTarget;
                nativeCash = command.Action == "MarketCash" || command.Action == "NativeCash";
                nativeExitOnClose = command.Action == "MarketEod" || command.Action == "NativeEod";
                if (command.Action == "Stop" || command.Action == "Limit" || command.Action == "StopLimit")
                {
                    if (wanted == null || wanted.Action != command.Action || wanted.Side != command.Side)
                        slot = "Q-" + instance.Substring(0, 8) + "-" + command.Id.Substring(0, 8);
                    wanted = command;
                }
                else if (command.Action == "Withdraw") wanted = null;
            }
            else command = null;

            Record("native-directives", command, null);
            CurSpecOrdersMode = ESpecOrdersMode.PerContract;
            if (nativeStop > 0) { if (nativeCash) GenerateStopLoss(nativeStop); else GenerateStopLossPt(nativeStop); }
            if (nativeTarget > 0) { if (nativeCash) GenerateProfitTarget(nativeTarget); else GenerateProfitTargetPt(nativeTarget); }
            if (nativeExitOnClose) GenerateExitOnClose();
            if (command != null && (command.Action == "Market" || command.Action == "MarketCash" || command.Action == "MarketEod"))
            {
                wanted = null;
                var order = command.Side > 0 ? buy : sell;
                Record("before-market", command, order);
                order.Send("Q-" + instance.Substring(0, 8) + "-" + command.Id.Substring(0, 8), command.Quantity);
                Record("after-market", command, order);
            }
            else if (command != null && command.Action == "Flat")
            {
                wanted = null;
                if (position != 0)
                {
                    var order = position > 0 ? exitLong : exitShort;
                    Record("before-flat", command, order);
                    order.Send("Q-X-" + command.Id.Substring(0, 8), command.Quantity);
                    Record("after-flat", command, order);
                }
            }
            if (wanted != null)
            {
                bool filled = TradeManager.TradingData.Orders.Items.Any(order => order.Profile == ProfileName && order.Account == AccountName &&
                    order.Name == slot && order.FilledContracts >= wanted.Quantity);
                if (filled) wanted = null;
                else if (wanted.Action == "StopLimit")
                {
                    var order = wanted.Side > 0 ? buyStopLimit : sellStopLimit;
                    Record("before-priced", wanted, order); order.Send(slot, wanted.Stop, wanted.Limit, wanted.Quantity); Record("after-priced", wanted, order);
                }
                else
                {
                    var order = wanted.Action == "Stop" ? (wanted.Side > 0 ? buyStop : sellStop) : (wanted.Side > 0 ? buyLimit : sellLimit);
                    Record("before-priced", wanted, order);
                    order.Send(slot, wanted.Action == "Stop" ? wanted.Stop : wanted.Limit, wanted.Quantity);
                    Record("after-priced", wanted, order);
                }
            }
            ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(100));
        }

        private void Record(string action, Command command, object order)
        {
            if (new FileInfo(logFile).Exists && new FileInfo(logFile).Length > 64L * 1024 * 1024)
                throw new IOException("Qualification source log reached 64 MiB.");
            var managed = order as IOrderObject;
            string row = string.Join("\t", new[] { DateTime.UtcNow.ToString("o"), action, Label, instance,
                command == null ? "" : command.Id, command == null ? "" : command.Action,
                managed == null ? "" : managed.ID.ToString(CultureInfo.InvariantCulture),
                Host.host_id.ToInt64().ToString(CultureInfo.InvariantCulture), parent_host_id.ToInt64().ToString(CultureInfo.InvariantCulture),
                Profile ?? "", Account ?? "", StrategyInfo.MarketPosition.ToString(CultureInfo.InvariantCulture),
                Bars.CurrentBar.ToString(CultureInfo.InvariantCulture), Environment.CalcReason.ToString(),
                nativeStop.ToString(CultureInfo.InvariantCulture), nativeTarget.ToString(CultureInfo.InvariantCulture),
                string.Join(",", TradeManager.TradingData.Orders.StrategyIDFltr.Values.Select(value => value.ToString(CultureInfo.InvariantCulture))),
                Armed.ToString(), Environment.IsAutoTradingMode.ToString(), command == null ? "" : command.Canonical(), slot ?? "",
                nativeCash ? "USD_per_contract" : "Pt_argument",
                StrategyInfo.MarketPositionAtBroker.ToString(CultureInfo.InvariantCulture),
                StrategyInfo.MarketPositionAtBrokerForTheStrategy.ToString(CultureInfo.InvariantCulture),
                StrategyInfo.Signals.Length.ToString(CultureInfo.InvariantCulture),
                canInspectTrades ? string.Join(",", StrategyInfo.Signals.Select(value => value.CurrentPosition.Value.ToString(CultureInfo.InvariantCulture))) : "outside_CalcBar",
                Environment.ChartWindowHWND.ToInt64().ToString(CultureInfo.InvariantCulture),
                System.Threading.Thread.CurrentThread.ManagedThreadId.ToString(CultureInfo.InvariantCulture),
                nativeExitOnClose.ToString() });
            File.AppendAllText(logFile, row + "\n", new UTF8Encoding(false));
        }
    }
}

#endif
