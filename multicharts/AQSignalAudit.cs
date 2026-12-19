namespace PowerLanguage.Function
{
    using System;
    using System.Collections.Concurrent;
    using System.Collections.Generic;
    using System.Globalization;
    using System.IO;
    using System.Runtime.Serialization.Json;
    using System.Threading;
    using AlphaQuest.Mirroring;

    public partial class AQMultiAccountRouting
    {
        // Only immutable value snapshots cross the study thread boundary.
        public sealed class AuditEvent
        {
            public string run, at, bar, instance, profile, account, strategy, symbol, contract, action;
            public string name, wire, logical, kind, side, role, timing, mode;
            public string trigger, diagnostics;
            public int sequence, number, minutes, quantity, position;
            public double? stop, limit, amount;
            public bool legacy, reversal, preview, mirroring;
            public AuditEvent Copy() { return (AuditEvent)MemberwiseClone(); }
        }

        private readonly HashSet<object> auditAtClose = new HashSet<object>();
        private AuditEvent auditFrame;
        private string auditRun;
        private int auditSequence;

        partial void AuditReset()
        {
            auditRun = null;
            auditFrame = null;
            auditSequence = 0;
        }

        partial void AuditCloseOrder(object handle) { auditAtClose.Add(handle); }

        partial void AuditContext(string trigger, string label, double value, string second, double other,
            string third, double last)
        {
            if (auditFrame == null) return;
            try
            {
                var items = new List<string>(3);
                AddMetric(items, label, value);
                AddMetric(items, second, other);
                AddMetric(items, third, last);
                auditFrame.trigger = trigger;
                auditFrame.diagnostics = string.Join(" | ", items);
            }
            catch (Exception) { auditFrame.trigger = auditFrame.diagnostics = null; }
        }

        private static void AddMetric(List<string> items, string label, double value)
        {
            if (!string.IsNullOrWhiteSpace(label) && !double.IsNaN(value) && !double.IsInfinity(value))
                items.Add(label + " " + value.ToString("0.########", CultureInfo.InvariantCulture));
        }

        partial void AuditReversal(bool enabled)
        {
            if (auditFrame != null) auditFrame.reversal = enabled;
        }

        partial void AuditBegin()
        {
            auditFrame = null;
            try
            {
                var env = signal.Environment;
                if (!env.IsRealTimeCalc || !env.IsAutoTradingMode || env.Optimizing ||
                    env.ApplicationCode != EApplicationCode.Charting ||
                    (env.CalcReason != CalculationReason.Default && env.CalcReason != CalculationReason.Timer)) return;
                if (auditRun == null) auditRun = Guid.NewGuid().ToString("N");
                string pin = InputString(signal, "MultiAccountInstanceId");
                string saved = signal.PersistData;
                string instance = null;
                if (!string.IsNullOrWhiteSpace(pin) || (saved != null && saved.StartsWith("AlphaQuest.Followers.v2\n", StringComparison.Ordinal)))
                    instance = FollowerSelection.EnsureMirrorIdentity(saved, "", pin).Split('\n')[1];
                var info = signal.Bars.Info;
                auditFrame = new AuditEvent {
                    run = auditRun, instance = instance, strategy = signal.GetType().Name,
                    profile = env.CalcReason == CalculationReason.Timer ? mirrorPrimaryProfile : signal.Profile,
                    account = env.CalcReason == CalculationReason.Timer ? mirrorPrimaryAccount : signal.Account,
                    symbol = info.Name, contract = InputString(signal, "AuditBrokerSymbol"),
                    bar = signal.Bars.Time[0].ToString("yyyy-MM-ddTHH:mm:ss.fffffff", CultureInfo.InvariantCulture),
                    number = signal.Bars.CurrentBar, legacy = Active, position = (int)signal.StrategyInfo.MarketPosition,
                    preview = InputBoolean(signal, "MultiAccountMirrorPreview"),
                    mirroring = TransmissionRequested(signal),
                    minutes = info.Resolution.Type == EResolution.Minute ? (int)info.Resolution.Size : 0
                };
                AuditPublish(auditFrame.Copy(), "begin");
            }
            catch (Exception) { auditFrame = null; ++auditSequence; }
        }

        private void AuditPublish(AuditEvent item, string action)
        {
            item.sequence = ++auditSequence;
            item.action = action;
            item.at = DateTime.UtcNow.ToString("o", CultureInfo.InvariantCulture);
            SignalAuditWriter.Enqueue(item);
        }

        partial void AuditOrder(object handle, int quantity, double? price, double? limit)
        {
            if (auditFrame == null) return;
            try
            {
                var definition = mirrorDefinitions[handle];
                var item = auditFrame.Copy();
                item.name = definition.BaseName;
                item.wire = mirrorDecision ? WireName(handle) : item.name;
                if (mirrorDecision) item.logical = mirrorFrame[item.name].Key;
                item.kind = definition.Kind.ToString();
                item.side = definition.Side > 0 ? "Buy" : "Sell";
                item.role = definition.Exit ? "Exit" : "Entry";
                item.timing = auditAtClose.Contains(handle) ? "close" : "next";
                item.quantity = quantity;
                item.limit = definition.Kind == MirrorKind.Limit ? price : limit;
                item.stop = definition.Kind == MirrorKind.Limit ? null : price;
                AuditPublish(item, "order");
            }
            catch (Exception) { ++auditSequence; }
        }

        partial void AuditNative(MirrorNativeKind kind, double amount, ESpecOrdersMode mode)
        {
            if (auditFrame == null) return;
            try
            {
                var item = auditFrame.Copy();
                item.name = kind.ToString();
                item.mode = mode.ToString();
                item.amount = amount;
                item.role = "Exit";
                if (item.position != 0)
                {
                    item.quantity = Math.Abs(item.position);
                    item.side = item.position > 0 ? "Sell" : "Buy";
                }
                AuditPublish(item, "native");
            }
            catch (Exception) { ++auditSequence; }
        }

        partial void AuditEnd(bool complete)
        {
            if (auditFrame == null) return;
            try { AuditPublish(auditFrame.Copy(), complete ? "complete" : "fault"); }
            catch (Exception) { ++auditSequence; }
            finally { auditFrame = null; }
        }

#if AQ_AUDIT_TEST
        public static bool WaitForAuditWriter()
        {
            return SpinWait.SpinUntil(() => SignalAuditWriter.Idle, 5000);
        }
#endif
        private static class SignalAuditWriter
        {
            private static readonly ConcurrentQueue<AuditEvent> Queue = new ConcurrentQueue<AuditEvent>();
            private static int queued, writing;
#if AQ_AUDIT_TEST
            public static bool Idle { get { return Volatile.Read(ref writing) == 0 && Queue.IsEmpty; } }
#endif

            public static void Enqueue(AuditEvent item)
            {
                // A dropped sequence breaks coverage. Never wait for disk on an order callback.
                if (Interlocked.Increment(ref queued) > 8192)
                {
                    Interlocked.Decrement(ref queued);
                    return;
                }
                Queue.Enqueue(item);
                if (Interlocked.CompareExchange(ref writing, 1, 0) == 0)
                    ThreadPool.QueueUserWorkItem(Drain);
            }

            private static void Drain(object unused)
            {
                do
                {
                    AuditEvent item;
                    while (Queue.TryDequeue(out item))
                    {
                        Interlocked.Decrement(ref queued);
                        try
                        {
#if AQ_ROUTING_TEST
                            string directory = System.Environment.GetEnvironmentVariable("AQ_TEST_AUDIT_DIR");
                            if (string.IsNullOrEmpty(directory)) continue;
#else
                            string directory = Path.Combine(System.Environment.GetFolderPath(
                                System.Environment.SpecialFolder.LocalApplicationData), "AlphaQuest", "SignalAudit");
#endif
                            Directory.CreateDirectory(directory);
                            string path = Path.Combine(directory, item.at.Substring(0, 10) + "-" + item.run + ".jsonl");
                            using (var buffer = new MemoryStream())
                            {
                                new DataContractJsonSerializer(typeof(AuditEvent)).WriteObject(buffer, item);
                                buffer.WriteByte(10);
                                using (var file = new FileStream(path, FileMode.Append, FileAccess.Write, FileShare.ReadWrite))
                                    buffer.WriteTo(file);
                            }
                        }
                        catch (Exception) { /* A missing event or stale stream is a visible coverage gap. */ }
                    }
                    Interlocked.Exchange(ref writing, 0);
                } while (!Queue.IsEmpty && Interlocked.CompareExchange(ref writing, 1, 0) == 0);
            }
        }
    }
}
