// Minimal chart double for testing the real indicator/worker pipe without Telegram or a broker.
namespace PowerLanguage.Indicator
{
    using System;
    using System.Collections.Generic;
    using System.Diagnostics;
    using System.Threading;

    public class InputAttribute : Attribute { }
    public enum EApplicationCode { Charting }
    public enum CalculationReason { Default, Timer }
    public class IndicatorObject
    {
        public IndicatorObject(object context) {}
        public bool Optimizing, LastBarOnChart = true, Enabled = true, CheckAlertLastBar = true, IsRealTimeCalc;
        public CalculationReason CalcReason;
        public EApplicationCode ApplicationCode;
        public IndicatorObject Environment, ExecControl, Bars, Alerts, Output;
        protected virtual void StartCalc() {}
        protected virtual void Create() {}
        protected virtual void CalcBar() {}
        protected virtual void StopCalc() {}
        protected virtual void Destroy() {}
        public void RecalcLastBarAfter(TimeSpan delay) {}
        public void WriteLine(string text, params object[] args) { Console.WriteLine(text, args); }
        private List<string> sent = new List<string>();
        public void Alert(string text, params object[] args) { sent.Add(string.Format(text, args)); }

        public static int Main()
        {
            var study = new AQTradeFillAlerts(null);
            study.Environment = study.ExecControl = study.Bars = study.Alerts = study.Output = study;
            try
            {
                study.TestMessage = true;
                study.StartCalc();
                study.CalcBar();
                if (study.sent.Count != 0) return 1;
                study.IsRealTimeCalc = true;
                study.Enabled = false;
                study.CalcBar();
                if (study.sent.Count != 0) return 2;
                study.Enabled = true;
                study.CalcBar();
                study.CalcBar();
                if (study.sent.Count != 1 || !study.sent[0].StartsWith("AQ TEST")) return 3;
                study.TestMessage = false;
                study.StartCalc();
                var clock = Stopwatch.StartNew();
                while (study.sent.Count < 3 && clock.Elapsed.TotalSeconds < 12)
                {
                    study.CalcBar();
                    Thread.Sleep(25);
                }
                if (study.sent.Count != 3 || !study.sent[1].StartsWith("LONG ENTRY") ||
                    !study.sent[2].StartsWith("LONG EXIT") || !study.sent[2].Contains("\nNoise | Profit Target")) return 4;
                return 0;
            }
            finally { study.StopCalc(); study.Destroy(); }
        }
    }
}
