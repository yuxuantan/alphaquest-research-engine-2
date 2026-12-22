// Stand-in chart only. No broker or SDK connection.
using System;
using System.Collections.Generic;
namespace PowerLanguage
{
    public class InputAttribute : Attribute {}
    public enum IOGMode { Disabled }
    public class IOGModeAttribute : Attribute { public IOGModeAttribute(IOGMode mode) {} }
    public enum EApplicationCode { Charting }
    public enum ESimulatedTradingMode { None }
    public enum EBarState { Close }
    public enum CalculationReason { Normal, Timer }
    public sealed class RecalculateChart : Exception {}
    public class Context {
        public CalculationReason CalcReason;
        public int Recalculations;
        public bool TimerUnavailable;
        public void RecalcLastBarAfter(TimeSpan interval) {
            if (TimerUnavailable) throw new Exception("timer unavailable");
        }
        public void Recalculate() { ++Recalculations; throw new RecalculateChart(); }
        public bool Optimizing = false, IsAutoTradingMode;
        public EApplicationCode ApplicationCode = EApplicationCode.Charting;
        public ESimulatedTradingMode SimulatedTradingMode = ESimulatedTradingMode.None;
        public IStrategy[] Signals;
        public void WriteLine(string text) {
            if (text != "AQExpectedTrades refresh error: timer unavailable") throw new Exception(text);
        }
    }
    public class Instrument {
        public string Name = "MNQZ6", DataFeed = "feed", Exchange = "CME", Type = "Minute",
                      TimeZone = "Exchange", QuoteField = "Trade", SessionName = "Default";
        public int Size = 1;
        public Instrument Info { get { return this; } }
        public Instrument Resolution { get { return this; } }
        public bool LastBarOnChart;
        public EBarState Status = EBarState.Close;
        public DateTime TimeValue = new DateTime(2026,11,20);
    }
    public class ITradeOrder {
        public string Name, Action, Category = "Market";
        public int BarNumber = 1, Contracts = 2;
        public DateTime Time;
        public double Price;
    }
    public class Trade { public ITradeOrder EntryOrder, ExitOrder; }
    public class Position {
        public int OpenLots = 0;
        public List<Trade> ClosedTrades = new List<Trade>(), OpenTrades = new List<Trade>();
    }
    public class IStrategy {
        public string Name = "OFB_RelStrength_Signal";
        public int TotalTrades = 1;
        public Position CurrentPosition = new Position();
        public List<Position> Positions = new List<Position>();
        [Input] public int NumContracts { get { return 2; } }
        [Input] public bool MultiAccountOrderMirroring { get; set; }
        [Input] public bool MultiAccountMirrorPreview { get { return false; } }
        [Input] public string MultiAccountInstanceId { get { return ""; } }
        [Input] public string MultiAccountFollowers { get { return ""; } }
    }
    namespace Strategy {
        public class SignalObject {
            public Context ExecControl = new Context();
            public Context Environment = new Context(), Output = new Context(), StrategyInfo = new Context();
            public Instrument Bars = new Instrument();
            public int MaxDataStream = 2;
            public Instrument BarsOfData(int n) {
                return n == 1 ? Bars : new Instrument {Name="MESZ6",TimeValue=Bars.TimeValue};
            }
            public SignalObject(object ctx) {}
            protected virtual void StartCalc() {}
            protected virtual void CalcBar() {}
            static void Main(string[] args) {
                var s = new AQExpectedTrades(null) { AuditKey = args[0] };
                var target = new IStrategy();
                s.StrategyInfo.Signals = new [] {target, new IStrategy {Name="AQExpectedTrades"}};
                target.Positions.Add(target.CurrentPosition);
                var old = new Position();
                target.Positions.Add(old);
                old.ClosedTrades.Add(new Trade {
                    EntryOrder = new ITradeOrder {Name="RS.L", Action="Buy", Price=120, Time=new DateTime(2026,12,7,6,0,0)},
                    ExitOrder = new ITradeOrder {Name="Stop Loss", Action="Sell", Price=119, Time=new DateTime(2026,12,7,7,0,0)}
                });
                s.StartCalc();
                s.Environment.IsAutoTradingMode = args.Length > 1;
                s.CalcBar();
                s.Environment.IsAutoTradingMode = false;
                s.Bars.LastBarOnChart = true;
                s.Bars.TimeValue = new DateTime(2026,12,8,16,0,0);
                s.ExecControl.TimerUnavailable = true;
                s.CalcBar();
                s.ExecControl.TimerUnavailable = false;
                var file = System.IO.Path.Combine(System.Environment.CurrentDirectory, "AlphaQuest",
                    "ExpectedTrades", args[0] + ".aqtrades");
                string original = System.IO.File.ReadAllText(file);
                s.Environment.CalcReason = CalculationReason.Timer;
                s.Bars.TimeValue = s.Bars.TimeValue.AddMinutes(1);
                System.IO.File.WriteAllText(file + ".refresh", args[0]);
                target.MultiAccountOrderMirroring = true;
                s.CalcBar();
                if (s.ExecControl.Recalculations != 0) throw new Exception("Refreshed while mirroring");
                target.MultiAccountOrderMirroring = false;
                bool restarted = false;
                try { s.CalcBar(); }
                catch (RecalculateChart) { restarted = true; }
                if (restarted != (args.Length == 1)) throw new Exception("Wrong host restart state");
                s.CalcBar();
                if (s.ExecControl.Recalculations != (args.Length > 1 ? 0 : 1) ||
                    original != System.IO.File.ReadAllText(file)) throw new Exception("Unsafe refresh");
                System.IO.File.Delete(file + ".refresh");
            }
        }
    }
}
