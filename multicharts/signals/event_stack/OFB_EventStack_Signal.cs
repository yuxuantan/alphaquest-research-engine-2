// Counterpart: alphaquest/strategies/event_stack.py. See docs/strategies/event_stack.md.
// Data1 one-minute Chicago closes. Manual Max Bars Back 5. No pyramiding.
using System;
using System.Collections.Generic;
using PowerLanguage;
using PowerLanguage.Function;

namespace PowerLanguage.Strategy
{
    [MouseEvents]
    [IOGMode(IOGMode.Disabled)]
    public class OFB_EventStack_Signal : SignalObject
#if !AQ_ROUTING_TEST
        , IExactInstrumentPrimary
#endif
    {
        [Input] public string MultiAccountFollowers { get; set; }
        [Input] public bool MultiAccountMirrorPreview { get; set; }
        [Input] public bool MultiAccountOrderMirroring { get; set; }
        [Input] public string MultiAccountInstanceId { get; set; }
        [Input] public string AuditBrokerSymbol { get; set; }
        [Input] public int ExecutionMaxGapTicks { get; set; }
        [Input] public bool UseFomc { get; set; }
        [Input] public bool UseMonday { get; set; }
        [Input] public bool UseOpex { get; set; }
        [Input] public bool UseRebound { get; set; }
        [Input] public bool UsePostOpex { get; set; }
        [Input] public double StopPoints { get; set; }
        [Input] public double TP1Points { get; set; }
        [Input] public double BETrigger { get; set; }
        [Input] public double BEOffset { get; set; }
        [Input] public double TrailStart { get; set; }
        [Input] public double TrailDist { get; set; }
        [Input] public double IBSMax { get; set; }
        [Input] public double DipATR { get; set; }
        [Input] public int ATRLen { get; set; }
        [Input] public int FirstEntryTime { get; set; }
        [Input] public int RebLastTime { get; set; }
        [Input] public int MornEntryTime { get; set; }
        [Input] public int FomcExitTime { get; set; }
        [Input] public int FlatTime { get; set; }
        [Input] public int MonTrendLen { get; set; }
        [Input] public int Qty { get; set; }

        // Supplied dates, 2027 tentative.
        private static readonly HashSet<int> Decisions = new HashSet<int> {
            20160127, 20160316, 20160427, 20160615, 20160727, 20160921, 20161102, 20161214,
            20170201, 20170315, 20170503, 20170614, 20170726, 20170920, 20171101, 20171213,
            20180131, 20180321, 20180502, 20180613, 20180801, 20180926, 20181108, 20181219,
            20190130, 20190320, 20190501, 20190619, 20190731, 20190918, 20191030, 20191211,
            20200129, 20200429, 20200610, 20200729, 20200916, 20201105, 20201216,
            20210127, 20210317, 20210428, 20210616, 20210728, 20210922, 20211103, 20211215,
            20220126, 20220316, 20220504, 20220615, 20220727, 20220921, 20221102, 20221214,
            20230201, 20230322, 20230503, 20230614, 20230726, 20230920, 20231101, 20231213,
            20240131, 20240320, 20240501, 20240612, 20240731, 20240918, 20241107, 20241218,
            20250129, 20250319, 20250507, 20250618, 20250730, 20250917, 20251029, 20251210,
            20260128, 20260318, 20260429, 20260617, 20260729, 20260916, 20261028, 20261209,
            20270127, 20270317, 20270428, 20270609, 20270728, 20270915, 20271117,
        };
        private AQMultiAccountRouting multiAccount;
        private IOrderMarket fomc, monday, opex, post, reclaim, longNew, shortNew, fedExit, longTime, shortTime;
        private IOrderPriced rebound, longStop, shortStop, longTarget, shortTarget;
        private readonly Queue<double> closes = new Queue<double>();
        private int lastBar, priorMinute, session, atrCount, signalSession, lastSide, originalQty;
        private DateTime previousDay;
        private bool holiday, fed, mon, expiry, afterExpiry, eveningDone, morningDone, monOK;
        private bool cashOpen, weak, touched, rebDone, targetDone;
        private double cashHigh, cashLow, cashClose, previousClose, atr, level, best, stop;
        private decimal tick;
        private string pending, active;

        public OFB_EventStack_Signal(object context) : base(context)
        {
            MultiAccountFollowers = MultiAccountInstanceId = AuditBrokerSymbol = String.Empty;
            ExecutionMaxGapTicks = 16;
            UseFomc = UseMonday = UseOpex = UseRebound = UsePostOpex = true;
            StopPoints = TP1Points = 60;
            BETrigger = 100;
            BEOffset = 25;
            TrailStart = 200;
            TrailDist = 150;
            IBSMax = DipATR = 0.4;
            ATRLen = 14;
            FirstEntryTime = 1705;
            RebLastTime = 1300;
            MornEntryTime = 830;
            FomcExitTime = 1255;
            FlatTime = 1510;
            MonTrendLen = 200;
            Qty = 6;
        }

        protected override void Create()
        {
            multiAccount = new AQMultiAccountRouting(this);
            fomc = multiAccount.MirrorMarketNextBar(Contracts.UserSpecified, "FOMC+", EOrderAction.Buy);
            monday = multiAccount.MirrorMarketNextBar(Contracts.UserSpecified, "MON+", EOrderAction.Buy);
            opex = multiAccount.MirrorMarketNextBar(Contracts.UserSpecified, "OPEX-", EOrderAction.SellShort);
            post = multiAccount.MirrorMarketNextBar(Contracts.UserSpecified, "POST+", EOrderAction.Buy);
            reclaim = multiAccount.MirrorMarketNextBar(Contracts.UserSpecified, "REB+M", EOrderAction.Buy);
            rebound = multiAccount.MirrorStop(Contracts.UserSpecified, "REB+", EOrderAction.Buy);
            longStop = multiAccount.MirrorStop(Contracts.UserSpecified, "LX-S", EOrderAction.Sell, OrderExit.Total);
            shortStop = multiAccount.MirrorStop(Contracts.UserSpecified, "SX-S", EOrderAction.BuyToCover, OrderExit.Total);
            longTarget = multiAccount.MirrorLimit(Contracts.UserSpecified, "LX-P", EOrderAction.Sell, OrderExit.Total);
            shortTarget = multiAccount.MirrorLimit(Contracts.UserSpecified, "SX-P", EOrderAction.BuyToCover, OrderExit.Total);
            longNew = multiAccount.MirrorMarketThisBar(Contracts.UserSpecified, "LX-N", EOrderAction.Sell, OrderExit.Total);
            shortNew = multiAccount.MirrorMarketThisBar(Contracts.UserSpecified, "SX-N", EOrderAction.BuyToCover, OrderExit.Total);
            fedExit = multiAccount.MirrorMarketThisBar(Contracts.UserSpecified, "LX-F", EOrderAction.Sell, OrderExit.Total);
            longTime = multiAccount.MirrorMarketThisBar(Contracts.UserSpecified, "LX-T", EOrderAction.Sell, OrderExit.Total);
            shortTime = multiAccount.MirrorMarketThisBar(Contracts.UserSpecified, "SX-T", EOrderAction.BuyToCover, OrderExit.Total);
        }

        protected override void StartCalc()
        {
            if (MultiAccountOrderMirroring || MultiAccountMirrorPreview || !String.IsNullOrWhiteSpace(MultiAccountFollowers))
                throw new ArgumentException("Event Stack partial exits require single-account operation.");
            if (Bars.Info.Resolution.Type != EResolution.Minute || Bars.Info.Resolution.Size != 1 ||
                String.IsNullOrWhiteSpace(Bars.Info.Name) || !(Bars.Info.BigPointValue > 0) ||
                Double.IsInfinity(Bars.Info.BigPointValue) || !(Bars.Info.MinMove > 0) || !(Bars.Info.PriceScale > 0))
                throw new ArgumentException("Use one-minute Chicago close labels and valid instrument metadata.");
            tick = (decimal)Bars.Info.MinMove / (decimal)Bars.Info.PriceScale;
            if (tick <= 0) throw new ArgumentException("Missing instrument tick size.");
            foreach (int t in new int[] { FirstEntryTime, RebLastTime, MornEntryTime, FomcExitTime, FlatTime })
                if (t < 0 || t > 2359 || t % 100 >= 60) throw new ArgumentException("Invalid Chicago HHMM.");
            foreach (double x in new double[] { StopPoints, TP1Points, BETrigger, BEOffset, TrailStart, TrailDist })
                if (x < 0 || Double.IsNaN(x) || Double.IsInfinity(x) || (decimal)x % tick != 0)
                    throw new ArgumentException("Point distances must be nonnegative whole ticks of " + tick + ".");
            if (Qty < 1 || ATRLen < 1 || StopPoints == 0 || MonTrendLen < 0 || MonTrendLen > 500 ||
                !(IBSMax >= 0 && IBSMax <= 1 && DipATR >= 0 && !Double.IsInfinity(DipATR)) ||
                FirstEntryTime < 1701 || MornEntryTime >= FlatTime || FlatTime > 1600 ||
                RebLastTime > FlatTime || FomcExitTime > 1600)
                throw new ArgumentException("Invalid Event Stack quantity, stop, lookback, filter or time window.");
            multiAccount.StartPicker(this, ExecutionMaxGapTicks);
            closes.Clear();
            priorMinute = signalSession = -1;
            lastBar = lastSide = session = atrCount = 0;
            previousDay = DateTime.MinValue;
            cashOpen = weak = touched = rebDone = false;
            monOK = true;
            pending = active = null;
        }

        protected override void OnMouseEvent(MouseClickArgs args)
        {
            if (!multiAccount.OpenPicker(args)) base.OnMouseEvent(args);
        }

        private static int Minute(int t)
        {
            return (t / 100 * 60 + t % 100 - 1021 + 1440) % 1440;
        }

        private static bool ThirdFriday(DateTime day)
        {
            return day.DayOfWeek == DayOfWeek.Friday && day.Day >= 15 && day.Day <= 21;
        }

        private static bool Excluded(DateTime day)
        {
            int y = day.Year, mo = day.Month, dm = day.Day, dw = (int)day.DayOfWeek;
            int a = y % 19, b = y / 100, c = y % 100, f = (b + 8) / 25, g = (b - f + 1) / 3;
            int h = (19 * a + b - b / 4 - g + 15) % 30;
            int l = (32 + 2 * (b % 4) + 2 * (c / 4) - h - c % 4) % 7;
            int n = h + l - 7 * ((a + 11 * h + 22 * l) / 451) + 114;
            return day == new DateTime(y, n / 31, n % 31 + 1).AddDays(-2) ||
                mo == 1 && dm <= 2 || dw == 1 && mo <= 2 && dm >= 15 && dm <= 21 ||
                dw == 1 && mo == 5 && dm >= 25 || mo == 6 && dm >= 19 && dm <= 20 ||
                mo == 7 && dm >= 3 && dm <= 5 || dw == 1 && mo == 9 && dm <= 7 ||
                mo == 11 && dw == 5 && dm >= 23 && dm <= 29 || mo == 12 && dm >= 24 && dm <= 26 ||
                mo == 11 && dw == 4 && dm >= 22 && dm <= 28 || mo == 6 && dm == 18 && dw == 5 && y >= 2022;
        }

        private void FinalizeCash(bool newSession)
        {
            double tr = atrCount == 0 ? cashHigh - cashLow :
                Math.Max(cashHigh, previousClose) - Math.Min(cashLow, previousClose);
            atr = atrCount == 0 ? tr : atr + (tr - atr) / ATRLen;
            weak = false;
            if (++atrCount > ATRLen && cashHigh > cashLow)
            {
                signalSession = newSession ? session : session + 1;
                weak = (cashClose - cashLow) / (cashHigh - cashLow) < IBSMax;
                if (weak)
                {
                    double ticks = (cashClose - DipATR * atr) / (double)tick;
                    // Remove floating-point noise at an exact tick before rounding upward.
                    if (Math.Abs(ticks - Math.Round(ticks)) < 1e-9) ticks = Math.Round(ticks);
                    level = (double)((decimal)Math.Ceiling(ticks) * tick);
                }
                touched = rebDone = false;
            }
            previousClose = cashClose;
            cashOpen = false;
            closes.Enqueue(cashClose);
            if (closes.Count > MonTrendLen) closes.Dequeue();
            monOK = true;
            if (MonTrendLen > 0 && closes.Count == MonTrendLen)
            {
                double sum = 0;
                foreach (double value in closes) sum += value;
                monOK = cashClose >= sum / MonTrendLen;
            }
        }

        private void Manage(int side, int quantity, int time, bool newSession)
        {
            double entry = StrategyInfo.AvgEntryPrice;
            if (lastSide != side)
            {
                originalQty = quantity;
                targetDone = false;
                best = entry;
                stop = entry - side * StopPoints;
            }
            else
            {
                if (quantity < originalQty) targetDone = true;
                best = side > 0 ? Math.Max(best, Bars.High[0]) : Math.Min(best, Bars.Low[0]);
                if (BETrigger > 0 && side * (best - entry) >= BETrigger && side * (stop - entry) < BEOffset)
                    stop = entry + side * BEOffset;
                if (TrailStart > 0 && side * (best - entry) >= TrailStart && side * (best - stop) > TrailDist)
                    stop = best - side * TrailDist;
            }
            multiAccount.DecisionContext("Event Stack " + active, "Entry", entry, "Stop", stop, "Held", quantity);
            if (newSession) multiAccount.MirrorSend(side > 0 ? longNew : shortNew, quantity);
            multiAccount.MirrorSend(side > 0 ? longStop : shortStop, stop, quantity);
            if (TP1Points > 0 && Qty / 2 > 0 && !targetDone)
                multiAccount.MirrorSend(side > 0 ? longTarget : shortTarget, entry + side * TP1Points, Math.Min(quantity, Qty / 2));
            if (side > 0 && active == "FOMC+" && time >= FomcExitTime && time <= 1600)
                multiAccount.MirrorSend(fedExit, quantity);
            if (time >= FlatTime && time <= 1600)
                multiAccount.MirrorSend(side > 0 ? longTime : shortTime, quantity);
        }

        protected override void CalcBar()
        {
            if (multiAccount.ServiceMirror(this, MultiAccountFollowers)) return;
            if (Bars.Status != EBarState.Close || Bars.CurrentBar <= lastBar) return;
            using (var mirrorDecision = multiAccount.BeginMirrorDecision())
            {
                lastBar = Bars.CurrentBar;
                DateTime stamp = Bars.Time[0];
                int time = stamp.Hour * 100 + stamp.Minute, sm = Minute(time);
                DateTime day = stamp.Date.AddDays(time > 1600 ? 1 : 0);
                bool newSession = priorMinute < 0 || sm < priorMinute;
                priorMinute = sm;
                if (newSession)
                {
                    session++;
                    eveningDone = morningDone = false;
                    holiday = Excluded(day);
                    fed = Decisions.Contains(day.Year * 10000 + day.Month * 100 + day.Day);
                    mon = day.DayOfWeek == DayOfWeek.Monday && !fed;
                    expiry = ThirdFriday(day);
                    afterExpiry = ThirdFriday(previousDay);
                }
                previousDay = day;
                int side = Math.Sign(StrategyInfo.MarketPosition);
                if (side != 0 && lastSide == 0)
                {
                    active = pending;
                    if (active == "REB+" || active == "REB+M") rebDone = true;
                }
                if (newSession && cashOpen) FinalizeCash(true);
                else if (time > 830 && time <= 1500)
                {
                    cashHigh = cashOpen ? Math.Max(cashHigh, Bars.High[0]) : Bars.High[0];
                    cashLow = cashOpen ? Math.Min(cashLow, Bars.Low[0]) : Bars.Low[0];
                    cashOpen = true;
                    cashClose = Bars.Close[0];
                    if (time == 1500) FinalizeCash(newSession);
                }
                bool candidate = weak && !rebDone && session == signalSession;
                // Pin any existing setup at activation. There is no short breakout level.
                multiAccount.ObserveBreakoutLevels(candidate ? level : double.NaN, double.NaN, side != 0);
                if (candidate && sm >= Minute(FirstEntryTime) && sm <= Minute(RebLastTime) && Bars.Low[0] <= level)
                    touched = true;
                bool eligible = side == 0 && !holiday && multiAccount.ExecutionEntryAllowed;
                IOrderMarket market = null;
                if (time > 1600 && sm >= Minute(FirstEntryTime) && !eveningDone)
                {
                    eveningDone = true;
                    if (eligible && UseFomc && fed) { market = fomc; pending = "FOMC+"; }
                    else if (eligible && UseMonday && mon && monOK) { market = monday; pending = "MON+"; }
                }
                if (time <= 1600 && sm >= Minute(MornEntryTime) && !morningDone)
                {
                    morningDone = true;
                    if (eligible && UseOpex && expiry) { market = opex; pending = "OPEX-"; }
                    else if (eligible && UsePostOpex && afterExpiry) { market = post; pending = "POST+"; }
                }
                if (market != null)
                {
                    multiAccount.DecisionContext("Event Stack " + pending, "CT", time, "Quantity", Qty);
                    multiAccount.MirrorSend(market, Qty);
                }
                else if (eligible && UseRebound && candidate && touched && sm + 1 <= Minute(RebLastTime))
                {
                    multiAccount.DecisionContext("Rebound", "Level", level, "ATR", atr, "Close", Bars.Close[0]);
                    if (Bars.Close[0] >= level)
                    {
                        pending = "REB+M";
                        multiAccount.MirrorSend(reclaim, Qty);
                    }
                    else if (multiAccount.AllowBreakout(true, level))
                    {
                        pending = "REB+";
                        multiAccount.MirrorSend(rebound, level, Qty);
                    }
                }
                if (side != 0) Manage(side, (int)Math.Abs(StrategyInfo.MarketPosition), time, newSession);
                lastSide = side;
                multiAccount.RecordNativeExitOnClose();
                GenerateExitOnClose();
                mirrorDecision.Complete();
            }
        }
    }
}
