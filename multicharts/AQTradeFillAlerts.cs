// Build with scripts/build_multicharts_alerts.ps1 and paste the generated copy.
// One indicator for the desktop. No signal, broker or order-control references.
namespace PowerLanguage.Indicator
{
    using System;
    using System.Diagnostics;
    using System.IO;
    using System.Text;

    public class AQTradeFillAlerts : IndicatorObject
    {
        private const string Root = @"__ALPHAQUEST_ROOT__";
        private Process reader;
        private readonly object sync = new object();
        private string pending, status;
        private DateTime retry, nextAlert;
        private bool tested;

        [Input] public bool TestMessage { get; set; }

        public AQTradeFillAlerts(object context) : base(context) { }
        protected override void Create() { }

        protected override void StartCalc()
        {
            CloseReader();
            tested = false;
            retry = DateTime.MinValue;
            ExecControl.RecalcLastBarAfter(TimeSpan.FromSeconds(1));
        }

        private void StartReader()
        {
            var start = new ProcessStartInfo {
                FileName = Path.Combine(Root, @".venv\Scripts\python.exe"),
                WorkingDirectory = Root, Arguments = "-E -s -m alphaquest.multicharts_alerts",
                UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardInput = true, RedirectStandardOutput = true,
                StandardOutputEncoding = Encoding.UTF8
            };
            var process = new Process { StartInfo = start };
            process.OutputDataReceived += Receive;
            process.Start();
            reader = process;
            process.BeginOutputReadLine();
            Output.WriteLine("AQ fill alerts. Starting all-account reader.");
        }

        // Pipe callbacks never call the chart SDK.
        private void Receive(object sender, DataReceivedEventArgs e)
        {
            if (e.Data == null) return;
            lock (sync)
            {
                if (sender != reader) return;
                if (e.Data.StartsWith("ALERT ", StringComparison.Ordinal))
                    pending = e.Data.Substring(6).Replace('\t', '\n');
                else if (e.Data.StartsWith("STATUS ", StringComparison.Ordinal))
                    status = e.Data.Substring(7);
            }
        }

        protected override void CalcBar()
        {
            if (Environment.Optimizing || Environment.ApplicationCode != EApplicationCode.Charting ||
                !Bars.LastBarOnChart) return;
            ExecControl.RecalcLastBarAfter(TimeSpan.FromSeconds(1));
            if (!Environment.IsRealTimeCalc && Environment.CalcReason != CalculationReason.Timer) return;
            if (!Alerts.Enabled || !Alerts.CheckAlertLastBar) return;
            if (TestMessage)
            {
                if (!tested)
                {
                    Alerts.Alert("AQ TEST | MultiCharts fill alerts | Test mode only. No trade.");
                    tested = true;
                }
                return;
            }
            var now = DateTime.UtcNow;
            try
            {
                if (reader == null)
                {
                    if (now < retry) return;
                    StartReader();
                }
                string info, body;
                lock (sync)
                {
                    info = status;
                    status = null;
                    body = pending;
                }
                if (info != null) Output.WriteLine("AQ fill alerts. {0}", info);
                if (reader.HasExited) throw new IOException("Monitor stopped. Check the installation and use one chart only.");
                if (body == null || now < nextAlert) return;
                Alerts.Alert("{0}", body);
                nextAlert = now.AddSeconds(1.2);
                lock (sync) pending = null;
                // ACK means handed to MultiCharts. Telegram delivery is not observable.
                reader.StandardInput.WriteLine("ACK");
                reader.StandardInput.Flush();
            }
            catch (Exception error)
            {
                CloseReader();
                retry = now.AddSeconds(15);
                Output.WriteLine("AQ fill alerts paused. Retrying in 15 seconds. {0}", error.Message);
            }
        }

        private void CloseReader()
        {
            Process old;
            lock (sync)
            {
                old = reader;
                reader = null;
                pending = status = null;
            }
            if (old == null) return;
            old.OutputDataReceived -= Receive;
            try { old.StandardInput.Close(); } // EOF stops the worker after any in-flight capture.
            catch (IOException) { }
            old.Dispose();
        }

        protected override void StopCalc() { CloseReader(); base.StopCalc(); }
        protected override void Destroy() { CloseReader(); base.Destroy(); }
    }
}
