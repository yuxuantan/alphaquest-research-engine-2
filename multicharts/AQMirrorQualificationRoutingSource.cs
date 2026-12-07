// Controlled source for the isolated qualification Function, never a production
// strategy. The Function independently rejects every non-qualification account.
using System;
using System.IO;
using System.Linq;
using System.Globalization;
using System.Text;
using PowerLanguage;
using PowerLanguage.Function;
using AlphaQuest.Qualification;
using Command = AlphaQuest.Qualification.QualificationRoutingCommand;

namespace PowerLanguage.Strategy
{
    [MouseEvents]
    [IOGMode(IOGMode.Disabled)]
    public class AQMirrorQualificationRoutingSource : SignalObject
    {
        [Input] public bool Armed { get; set; }
        [Input] public bool QualificationTransmit { get; set; }
        [Input] public string Label { get; set; }
        [Input] public string MultiAccountInstanceId { get; set; }
        [Input] public string MultiAccountFollowers { get; set; }
        [Input] public bool MultiAccountMirrorPreview { get; set; }
        private AQMirrorQualificationRouting router;
        private IOrderMarket buy, sell, closeLong, closeShort;
        private IOrderPriced buyStop, sellStop, buyLimit, sellLimit;
        private IOrderPriced longStop, longTarget, shortStop, shortTarget;
        private IOrderStopLimit buyStopLimit, sellStopLimit;
        private Command wanted, bracket;
        private string directory, lastClaim, log;
        private int lastBar, lastTimerClosedBar, bracketInitialLots;
        private string cachedProfile = "", cachedAccount = "";
        private double nativeStop, nativeTarget;
        private bool exitOnClose;
        private static readonly QualificationInboxRegistry inboxes = new QualificationInboxRegistry();
        private string leasedLabel;

        public AQMirrorQualificationRoutingSource(object context) : base(context)
        {
            Label = "RouteSourceA";
            MultiAccountInstanceId = string.Empty;
            MultiAccountFollowers = "AQ Mirror Qualification|AQ QUAL FOLLOWER A;AQ Mirror Qualification|AQ QUAL FOLLOWER B";
            MultiAccountMirrorPreview = true;
        }
        protected override void Create()
        {
            router = new AQMirrorQualificationRouting(this);
            buy = router.MirrorMarketNextBar(Contracts.UserSpecified, "Q.Long", EOrderAction.Buy);
            sell = router.MirrorMarketNextBar(Contracts.UserSpecified, "Q.Short", EOrderAction.SellShort);
            closeLong = router.MirrorMarketNextBar(Contracts.UserSpecified, "Q.CloseLong", EOrderAction.Sell, OrderExit.Total);
            closeShort = router.MirrorMarketNextBar(Contracts.UserSpecified, "Q.CloseShort", EOrderAction.BuyToCover, OrderExit.Total);
            buyStop = router.MirrorStop(Contracts.UserSpecified, "Q.StopLong", EOrderAction.Buy);
            sellStop = router.MirrorStop(Contracts.UserSpecified, "Q.StopShort", EOrderAction.SellShort);
            buyLimit = router.MirrorLimit(Contracts.UserSpecified, "Q.LimitLong", EOrderAction.Buy);
            sellLimit = router.MirrorLimit(Contracts.UserSpecified, "Q.LimitShort", EOrderAction.SellShort);
            longStop = router.MirrorStop(Contracts.UserSpecified, "Long SL", EOrderAction.Sell, OrderExit.Total);
            longTarget = router.MirrorLimit(Contracts.UserSpecified, "Long TP", EOrderAction.Sell, OrderExit.Total);
            shortStop = router.MirrorStop(Contracts.UserSpecified, "Short SL", EOrderAction.BuyToCover, OrderExit.Total);
            shortTarget = router.MirrorLimit(Contracts.UserSpecified, "Short TP", EOrderAction.BuyToCover, OrderExit.Total);
            buyStopLimit = router.MirrorStopLimit(Contracts.UserSpecified, "Q.StopLimitLong", EOrderAction.Buy);
            sellStopLimit = router.MirrorStopLimit(Contracts.UserSpecified, "Q.StopLimitShort", EOrderAction.SellShort);
        }
        protected override void StartCalc()
        {
            if (string.IsNullOrWhiteSpace(Label) || Label.Length > 24 || Label.Any(value => !char.IsLetterOrDigit(value)))
                throw new ArgumentException("Qualification Label requires 1–24 letters or digits.");
            if (Environment.ApplicationCode != EApplicationCode.Charting || Environment.Optimizing)
                throw new InvalidOperationException("Use a dedicated qualification chart only.");
            inboxes.Release(leasedLabel, this); leasedLabel = null;
            inboxes.Acquire(Label, this); leasedLabel = Label;
            directory = @"C:\ProgramData\AlphaQuest\MirrorQualification\routing-source";
            Directory.CreateDirectory(directory);
            log = Path.Combine(directory, Label + "-" + DateTime.UtcNow.ToString("yyyyMMdd-HHmmss") + "-" + Guid.NewGuid().ToString("N") + ".tsv");
            lastBar = lastTimerClosedBar = bracketInitialLots = 0; wanted = bracket = null; lastClaim = null; nativeStop = nativeTarget = 0; exitOnClose = false;
            cachedProfile = cachedAccount = "";
            router.StartPicker(this);
            Write("start", null);
            ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(50));
        }
        protected override void StopCalc()
        {
            inboxes.Release(leasedLabel, this); leasedLabel = null;
            base.StopCalc();
        }
        protected override void Destroy()
        {
            inboxes.Release(leasedLabel, this); leasedLabel = null;
            base.Destroy();
        }
        protected override void OnMouseEvent(MouseClickArgs args)
        { if (!router.OpenPicker(args)) base.OnMouseEvent(args); }

        private string ReadCommand()
        {
            try
            {
                using (var file = new FileStream(Path.Combine(directory, "routing-source-" + Label + ".txt"), FileMode.Open,
                    FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                {
                    var bytes = new byte[4097]; int count = 0;
                    while (count < bytes.Length) { int next = file.Read(bytes, count, bytes.Length - count); if (next == 0) break; count += next; }
                    if (count > 4096) throw new IOException("Qualification command exceeds 4 KiB.");
                    return count == 0 ? null : new UTF8Encoding(false, true).GetString(bytes, 0, count).TrimStart('\ufeff');
                }
            }
            catch (FileNotFoundException) { return null; }
            catch (IOException error) { if ((error.HResult & 65535) == 32 || (error.HResult & 65535) == 33) return null; throw; }
        }
        private bool Claim(Command command)
        {
            if (command.Id == lastClaim) return false;
            lastClaim = command.Id;
            string identity = PersistData.Split('\n')[1];
            string path = Path.Combine(directory, Label + "-" + identity + "-" + command.Id + ".claimed");
            if (File.Exists(path)) return false;
            using (var file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.Read))
            { byte[] bytes = Encoding.UTF8.GetBytes(command.Text); file.Write(bytes, 0, bytes.Length); file.Flush(true); }
            Write("claimed-before-source-send", command); return true;
        }
        private string NativePriceBasis()
        {
            try
            {
                var strategy = StrategyInfo;
                return ";strategyPosition=" + strategy.MarketPosition.ToString(CultureInfo.InvariantCulture) +
                    ";strategyAverage=" + strategy.AvgEntryPrice.ToString("R", CultureInfo.InvariantCulture) +
                    ";brokerStrategyPosition=" + strategy.MarketPositionAtBrokerForTheStrategy.ToString(CultureInfo.InvariantCulture) +
                    ";brokerStrategyAverage=" + strategy.AvgEntryPriceAtBrokerForTheStrategy.ToString("R", CultureInfo.InvariantCulture) +
                    ";signalCount=" + (strategy.Signals == null ? "unknown" : strategy.Signals.Length.ToString(CultureInfo.InvariantCulture));
            }
            catch (InvalidOperationException) { return ";nativePriceBasis=unavailable"; }
            catch (System.Runtime.InteropServices.COMException) { return ";nativePriceBasis=unavailable"; }
        }
        private void Write(string action, Command command, string context = "")
        {
            if (new FileInfo(log).Exists && new FileInfo(log).Length > 64L * 1024 * 1024) throw new IOException("Qualification source log reached capacity.");
            File.AppendAllText(log, string.Join("\t", new[] { DateTime.UtcNow.ToString("o"), action, Label,
                command == null ? "" : command.Text, cachedProfile, cachedAccount, PersistData == null ? "" : PersistData.Replace('\n', '|'),
                System.Threading.Thread.CurrentThread.ManagedThreadId.ToString(CultureInfo.InvariantCulture),
                Environment.CalcReason.ToString(), Armed.ToString(), Environment.IsAutoTradingMode.ToString(),
                router.MirrorDiagnosticStatus.Replace('\r', ' ').Replace('\n', ' ').Replace('\t', ' '),
                "sourceAssembly=" + GetType().Assembly.ManifestModule.ModuleVersionId.ToString("N"),
                "routerAssembly=" + router.GetType().BaseType.Assembly.ManifestModule.ModuleVersionId.ToString("N"),
                "routerLocation=" + router.GetType().BaseType.Assembly.Location,
                "virtualNet=" + (action == "start" ? "not-evaluated" : StrategyInfo.MarketPosition.ToString(CultureInfo.InvariantCulture)),
                "openLots=" + (action == "start" ? "not-evaluated" : CurrentPosition.OpenLots.ToString(CultureInfo.InvariantCulture)),
                "qualificationTransmit=" + QualificationTransmit + ";" + context +
                    (action == "source-frame-complete" || action == "report" ? NativePriceBasis() : "") }) + "\n", new UTF8Encoding(false));
        }
        protected override void CalcBar()
        {
            if (Environment.CalcReason == CalculationReason.Default) { cachedProfile = Profile ?? ""; cachedAccount = Account ?? ""; }
            bool timerClose = Environment.CalcReason == CalculationReason.Timer && Environment.IsRealTimeCalc &&
                Bars.Status == EBarState.Close && Bars.CurrentBar != lastTimerClosedBar;
            if (timerClose)
            {
                lastTimerClosedBar = Bars.CurrentBar;
                Write("timer-close-before-service", null, "bar=" + lastTimerClosedBar + ";time=" + Bars.Time[0].ToString("o") + ";lastBar=" + lastBar);
            }
            bool decisionCallback = Environment.CalcReason == CalculationReason.Default;
            int callbackBar = decisionCallback ? Bars.CurrentBar : 0;
            if (decisionCallback) Write("default-before-service", null, "bar=" + callbackBar + ";time=" + Bars.Time[0].ToString("o") + ";status=" + Bars.Status + ";realtime=" + Environment.IsRealTimeCalc + ";lastBar=" + lastBar + ";wanted=" + (wanted == null ? "none" : wanted.Id));
            bool timer = router.ServiceMirror(this, MultiAccountFollowers);
            if (timerClose) Write("timer-close-after-service", null, "bar=" + Bars.CurrentBar + ";time=" + Bars.Time[0].ToString("o") + ";status=" + Bars.Status + ";lastBar=" + lastBar + ";timer=" + timer);
            if (decisionCallback) Write("default-after-service", null, "beforeBar=" + callbackBar + ";bar=" + Bars.CurrentBar + ";time=" + Bars.Time[0].ToString("o") + ";status=" + Bars.Status + ";realtime=" + Environment.IsRealTimeCalc + ";lastBar=" + lastBar + ";timer=" + timer);
            if (!Environment.IsRealTimeCalc && !timer) return;
            string text = ReadCommand();
            Command command = text == null ? null : Command.Parse(text, AQMirrorQualificationRouting.ChartTick(Bars.Info.MinMove, Bars.Info.PriceScale), !QualificationTransmit);
            if (command != null && command.Action == "Report")
            { if (Claim(command)) Write("report", command); command = null; }
            if (timer || !Armed || !Environment.IsAutoTradingMode ||
                Environment.CalcReason != CalculationReason.Default && Environment.CalcReason != CalculationReason.Timer ||
                Bars.Status != EBarState.Close || Bars.CurrentBar <= lastBar)
            { ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(50)); return; }
            lastBar = Bars.CurrentBar;
            using (var frame = router.BeginMirrorDecision())
            {
                if (command != null && Claim(command))
                {
                    nativeStop = command.NativeStop; nativeTarget = command.NativeTarget;
                    if (command.Action == "Bracket")
                    {
                        bracket = command;
                        bracketInitialLots = Math.Abs(checked((int)StrategyInfo.MarketPosition));
                    }
                    else if (command.Action == "Withdraw" || command.Action == "Flat" || command.Action == "Reverse" ||
                             command.Action == "Market" || command.Action == "MarketEod") bracket = null;
                    exitOnClose = command.Action == "MarketEod" || command.Action == "NativeEod";
                    if (command.Action == "Stop" || command.Action == "Limit" || command.Action == "StopLimit") wanted = command;
                    else if (command.Action == "Withdraw" || command.Action == "Market" || command.Action == "MarketEod" || command.Action == "Flat" || command.Action == "Reverse") wanted = null;
                }
                else command = null;
                CurSpecOrdersMode = ESpecOrdersMode.PerContract;
                if (nativeStop > 0) { router.RecordNativeStopLoss(nativeStop, ESpecOrdersMode.PerContract); GenerateStopLoss(nativeStop); }
                if (nativeTarget > 0) { router.RecordNativeProfitTarget(nativeTarget, ESpecOrdersMode.PerContract); GenerateProfitTarget(nativeTarget); }
                if (exitOnClose) { router.RecordNativeExitOnClose(); GenerateExitOnClose(); }
                int position = checked((int)StrategyInfo.MarketPosition);
                if (command != null && (command.Action == "Market" || command.Action == "MarketEod"))
                    router.MirrorSend(command.Side > 0 ? buy : sell, command.Quantity);
                if (command != null && (command.Action == "Flat" || command.Action == "Reverse") && position != 0)
                {
                    var close = position > 0 ? closeLong : closeShort;
                    if (command.Action == "Reverse") router.MirrorReverse(close, Math.Abs(position), position > 0 ? sell : buy, command.Quantity);
                    else router.MirrorSend(close, Math.Abs(position));
                }
                if (bracket != null && position != 0)
                {
                    if (Math.Sign(position) != bracket.Side)
                        throw new InvalidOperationException("Named bracket side does not match the paper position.");
                    if (bracketInitialLots == 0) bracketInitialLots = Math.Abs(position);
                    int quantity = bracket.RemainingBracketQuantity(bracketInitialLots, Math.Abs(position));
                    if (quantity == 0) bracket = null;
                    else
                    {
                        if (bracket.Limit > 0) router.MirrorSend(position > 0 ? longTarget : shortTarget, bracket.Limit, quantity);
                        if (bracket.Stop > 0) router.MirrorSend(position > 0 ? longStop : shortStop, bracket.Stop, quantity);
                    }
                }
                if (position == 0 && command == null) bracket = null;
                if (wanted != null)
                {
                    if (position != 0) wanted = null;
                    else if (wanted.Action == "StopLimit") router.MirrorSend(wanted.Side > 0 ? buyStopLimit : sellStopLimit, wanted.Stop, wanted.Limit, wanted.Quantity);
                    else router.MirrorSend(wanted.Action == "Stop" ? (wanted.Side > 0 ? buyStop : sellStop) :
                        (wanted.Side > 0 ? buyLimit : sellLimit), wanted.Action == "Stop" ? wanted.Stop : wanted.Limit, wanted.Quantity);
                }
                frame.Complete();
            }
            Write("source-frame-complete", command, "bar=" + lastBar + ";wanted=" + (wanted == null ? "none" : wanted.Id));
            ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(50));
        }
    }
}
