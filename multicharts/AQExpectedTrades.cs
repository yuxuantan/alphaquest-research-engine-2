// MultiCharts .NET Signal for the separate AlphaQuest audit charts only.
// This has no order, broker, routing, window or network operations.
using System;
using System.Globalization;
using System.IO;
using System.Text;
using PowerLanguage;

namespace PowerLanguage.Strategy
{
    [IOGMode(IOGMode.Disabled)]
    public class AQExpectedTrades : SignalObject
    {
        [Input] public string AuditKey { get; set; }
        private DateTime first;
        private bool unsafeRun;
        private static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

        public AQExpectedTrades(object context) : base(context) { AuditKey = ""; }

        protected override void StartCalc()
        {
            first = DateTime.MinValue;
            unsafeRun = false;
        }

        private static string Clock(DateTime t) { return t.ToString("yyyy-MM-ddTHH:mm:ss", Inv); }

        private static void Row(StringBuilder text, params object[] values)
        {
            for (int i = 0; i < values.Length; ++i)
            {
                string value = Convert.ToString(values[i], Inv) ?? "";
                if (value.IndexOfAny(new char[] {'\r', '\n', '\t', '\0'}) >= 0)
                    throw new InvalidDataException("Invalid field in strategy history");
                if (i > 0) text.Append('\t');
                text.Append(value);
            }
            text.Append('\n');
        }

        private static void Leg(StringBuilder text, string role, ITradeOrder order)
        {
            Row(text, role, Clock(order.Time), order.Action, order.Name, order.Contracts,
                order.Price.ToString("R", Inv), order.BarNumber, order.Category);
        }

        private string Snapshot()
        {
            if (unsafeRun) throw new InvalidOperationException("Recalculate with Auto Trading off on an audit copy");
            IStrategy target = null;
            var signals = StrategyInfo.Signals;
            foreach (var s in signals)
                if (s.Name.StartsWith("OFB_", StringComparison.Ordinal)) target = s;
            if (signals.Length != 2 || target == null)
                throw new InvalidOperationException("Expected one OFB strategy and the audit signal");

            var text = new StringBuilder();
            Row(text, "AQPositions1", AuditKey, target.Name, Clock(first), Clock(Bars.TimeValue),
                target.TotalTrades, target.CurrentPosition.OpenLots, "ATOff", "Charting");
            for (int n = 1; n <= MaxDataStream; ++n)
            {
                var series = BarsOfData(n);
                var info = series.Info;
                Row(text, "Data", n, info.Name, info.DataFeed, info.Exchange, info.Resolution.Type,
                    info.Resolution.Size, info.TimeZone, info.QuoteField, info.SessionName, Clock(series.TimeValue));
            }
            foreach (var p in target.GetType().GetProperties())
                if (p.IsDefined(typeof(InputAttribute), true))
                    Row(text, "Input", p.Name, p.GetValue(target, null));

            // Read the entire collection on every refresh. CurrentPosition is not appended
            // separately. The independent closed trade and open lot totals guard completeness.
            int count = 0;
            var positions = target.Positions;
            for (int i = positions.Count - 1; i >= 0; --i)
            {
                foreach (var t in positions[i].ClosedTrades)
                {
                    Leg(text, "Entry", t.EntryOrder);
                    Leg(text, "Exit", t.ExitOrder);
                    ++count;
                }
                foreach (var t in positions[i].OpenTrades)
                {
                    Leg(text, "Entry", t.EntryOrder);
                    ++count;
                }
            }
            Row(text, "End", count);
            return text.ToString();
        }

        // Timer callbacks never publish a forming bar. A one-shot request is
        // consumed before recalculation since StartCalc resets study fields.
        private bool ConsumeRefresh(string path)
        {
            if (unsafeRun) return false;
            ExecControl.RecalcLastBarAfter(TimeSpan.FromSeconds(5));
            string request = path + ".refresh";
            if (!File.Exists(request)) return false;
            var age = DateTime.UtcNow - File.GetLastWriteTimeUtc(request);
            if (age < TimeSpan.Zero || age > TimeSpan.FromSeconds(60) ||
                new FileInfo(request).Length != 64 || File.ReadAllText(request) != AuditKey)
                return false;
            var signals = StrategyInfo.Signals;
            if (signals.Length != 2) return false;
            foreach (var s in signals)
            {
                if (!s.Name.StartsWith("OFB_", StringComparison.Ordinal)) continue;
                var mirror = s.GetType().GetProperty("MultiAccountOrderMirroring");
                if (mirror == null || !Object.Equals(mirror.GetValue(s, null), false)) return false;
                File.Delete(request);
                return true;
            }
            return false;
        }

        protected override void CalcBar()
        {
            if (Environment.Optimizing || Environment.ApplicationCode != EApplicationCode.Charting) return;
            if (String.IsNullOrEmpty(AuditKey) || AuditKey.Length != 64 ||
                !System.Text.RegularExpressions.Regex.IsMatch(AuditKey, "^[a-f0-9]{64}$")) return;
            unsafeRun |= Environment.IsAutoTradingMode || Environment.SimulatedTradingMode != ESimulatedTradingMode.None;
            if (first == DateTime.MinValue) first = Bars.TimeValue;
            if (!Bars.LastBarOnChart) return;
            string root = Path.Combine(System.Environment.GetFolderPath(
                System.Environment.SpecialFolder.LocalApplicationData), "AlphaQuest", "ExpectedTrades");
            string path = Path.Combine(root, AuditKey + ".aqtrades");
            bool refresh = false;
            try { refresh = ConsumeRefresh(path); }
            catch (Exception ex) { Output.WriteLine("AQExpectedTrades refresh error: " + ex.Message); }
            if (refresh)
            {
                // MultiCharts unwinds CalcBar to restart the chart. The SDK's
                // recalculation exception must reach the host unhandled.
                ExecControl.Recalculate();
                return;
            }
            if (Environment.CalcReason == CalculationReason.Timer || Bars.Status != EBarState.Close) return;
            string temp = path + "." + Guid.NewGuid().ToString("N");
            try
            {
                string body;
                try { body = Snapshot(); }
                catch (Exception ex)
                {
                    body = "Error\t" + ex.Message.Replace('\n',' ').Replace('\r',' ').Replace('\t',' ') + "\n";
                }
                Directory.CreateDirectory(root);
                File.WriteAllText(temp, body, new UTF8Encoding(false));
                if (File.Exists(path)) File.Replace(temp, path, null);
                else File.Move(temp, path);
            }
            catch (Exception ex) { Output.WriteLine("AQExpectedTrades file error: " + ex.Message); }
            finally { if (File.Exists(temp)) File.Delete(temp); }
        }
    }
}
