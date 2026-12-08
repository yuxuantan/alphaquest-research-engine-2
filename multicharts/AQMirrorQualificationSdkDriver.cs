// Dedicated Paper Trader qualification only. Never install this Indicator in a
// trading workspace. Commands are explicit, durably claimed once and not retried.
namespace AlphaQuest.SdkQualification.Harness
{
    using System;
    using System.Globalization;
    using System.IO;

    public static class QualificationCommandFile
    {
        public static string Read(string path)
        {
            try
            {
                using (var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                {
                    var bytes = new byte[4097]; int length = 0;
                    while (length < bytes.Length)
                    { int count = file.Read(bytes, length, bytes.Length - length); if (count == 0) break; length += count; }
                    if (length > 4096) throw new IOException("Qualification command exceeds 4 KiB.");
                    return length == 0 ? null : new System.Text.UTF8Encoding(false, true).GetString(bytes, 0, length).TrimStart('\ufeff');
                }
            }
            catch (FileNotFoundException) { return null; }
            catch (IOException ex)
            {
                int code = ex.HResult & 65535;
                if (code == 32 || code == 33) return null;
                throw;
            }
        }
    }
    public static class QualificationSdkScope
    {
        public static void Require(bool armed, string profile, string account, string plugin, bool connected)
        {
            if (!armed || profile != "AQ Mirror Qualification" || plugin != "Paper Trader" || !connected ||
                account != "AQ QUAL FOLLOWER A" && account != "AQ QUAL FOLLOWER B")
                throw new InvalidOperationException("SDK qualification permits only the two dedicated connected Paper Trader followers.");
        }
        public static void RequireExposure(string root, int quantity, double net, bool market, int side)
        {
            if (root != "MNQ" || quantity < 1 || quantity > 2 || side != 1 && side != -1 ||
                double.IsNaN(net) || double.IsInfinity(net) || net != Math.Truncate(net) ||
                (market ? Math.Abs(net + side * quantity) > 2 : net != 0))
                throw new InvalidOperationException("SDK qualification requires whole MNQ exposure capped at two contracts; resting tests start flat.");
        }
        public static void RequireClosingPair(string root, int quantity, double net, int side)
        {
            if (root != "MNQ" || quantity != 2 || Math.Abs(net) != 2 || side != -Math.Sign(net))
                throw new InvalidOperationException("The closing OCO qualification requires an existing two-MNQ position and its exact opposite side.");
        }
    }
    public sealed class QualificationSdkCommand
    {
        public string Id, Action, Tif;
        public int Side, Quantity;
        public double Stop, Limit;
        public DateTime? Expiry;
        public static QualificationSdkCommand Parse(string text, double tick)
        {
            string[] f = text.Trim().Split('|'); Guid id;
            if (f.Length != 8 || !Guid.TryParseExact(f[0], "N", out id)) throw new ArgumentException("Expected GUID|Action|Side|Qty|Stop|Limit|TIF|Expiry.");
            var c = new QualificationSdkCommand { Id = f[0], Action = f[1], Side = int.Parse(f[2], CultureInfo.InvariantCulture),
                Quantity = int.Parse(f[3], CultureInfo.InvariantCulture), Stop = double.Parse(f[4], CultureInfo.InvariantCulture),
                Limit = double.Parse(f[5], CultureInfo.InvariantCulture), Tif = f[6] };
            if (Array.IndexOf(new[] { "Report", "Stop", "Limit", "StopLimit", "Market", "Modify", "Withdraw", "Pair", "ClosePair", "TakeOne", "CancelAll" }, c.Action) < 0 ||
                c.Side != 1 && c.Side != -1 || c.Quantity < 1 || c.Quantity > 2 || tick <= 0 || double.IsNaN(tick) || double.IsInfinity(tick))
                throw new ArgumentException("Unsupported qualification command or quantity.");
            foreach (double p in new[] { c.Stop, c.Limit })
                if (double.IsNaN(p) || double.IsInfinity(p) || p < 0 || p > 10000000 || Math.Abs(p / tick - Math.Round(p / tick)) > .000001)
                    throw new ArgumentException("Qualification prices require bounded whole ticks.");
            if ((c.Action == "Stop" || c.Action == "StopLimit" || c.Action == "Pair" || c.Action == "ClosePair") && c.Stop <= 0 ||
                (c.Action == "Limit" || c.Action == "StopLimit" || c.Action == "Pair" || c.Action == "ClosePair" || c.Action == "TakeOne") && c.Limit <= 0)
                throw new ArgumentException("Missing resting qualification price.");
            if (c.Action == "ClosePair" && c.Quantity != 2 || c.Action == "TakeOne" && (c.Quantity != 1 || c.Stop != 0))
                throw new ArgumentException("Closing OCO uses two MNQ; its controlled partial exit uses one limit contract.");
            if (c.Action == "Market" && (c.Stop != 0 || c.Limit != 0)) throw new ArgumentException("Market qualification has no resting prices.");
            if (c.Tif != "DAY" && c.Tif != "GTC" && c.Tif != "GTD") throw new ArgumentException("Qualification TIF must be explicit.");
            if (c.Tif == "GTD") c.Expiry = DateTime.ParseExact(f[7], "o", CultureInfo.InvariantCulture, DateTimeStyles.RoundtripKind);
            else if (f[7].Length != 0) throw new ArgumentException("Expiry is permitted only with GTD.");
            return c;
        }
    }
}

#if !AQ_QUALIFICATION_TEST
namespace PowerLanguage.Indicator
{
    using System;
    using System.IO;
    using System.Linq;
    using System.Collections.Generic;
    using System.Globalization;
    using System.Runtime.Serialization;
    using AlphaQuest.Mirroring;
    using AlphaQuest.SdkQualification.Harness;
    using PowerLanguage.Function;
    using PowerLanguage.TradeManager;
    using ATCenterProxy.interop;

    public class AQMirrorQualificationSdkDriver : IndicatorObject
    {
        private const string ProfileName = "AQ Mirror Qualification";
        [Input] public bool Armed { get; set; }
        [Input] public string FollowerAccount { get; set; }
        [Input] public string Label { get; set; }
        [DataContract] private sealed class Record
        {
            [DataMember] public int Schema = 2;
            [DataMember] public DateTime Utc = DateTime.UtcNow;
            [DataMember] public DateTime Generated;
            [DataMember] public DateTime? Expiry;
            [DataMember] public string Profile = "AQ Mirror Qualification";
            [DataMember] public string Event, Command, Account, Contract, Detail, BrokerKey, McId, BrokerId, RawName, Category, Action, Role, Tif, Oco, State, McSymbol, BrokerSymbol;
            [DataMember] public string ModifiableFields;
            [DataMember] public bool Manual;
            [DataMember] public int Quantity, Filled, HostProcess, Thread;
            [DataMember] public double? Stop, Limit, Average;
            [DataMember] public double Net;
        }
        private string directory, lastCommand, run;
        private MirrorJournal audit;
        private MirrorSdkFeed feed;
        private MirrorContractBinding binding;
        private MirrorSdkBroker broker;
        private readonly Dictionary<string, MirrorOrder> active = new Dictionary<string, MirrorOrder>();
        private readonly Dictionary<int, MirrorSdkOrder> observed = new Dictionary<int, MirrorSdkOrder>();
        public AQMirrorQualificationSdkDriver(object context) : base(context)
        { FollowerAccount = "AQ QUAL FOLLOWER A"; Label = "SdkA"; }
        protected override void Create() { }
        protected override void StartCalc()
        {
            Close();
            if (string.IsNullOrWhiteSpace(Label) || Label.Length > 24 || Label.Any(c => !char.IsLetterOrDigit(c)))
                throw new ArgumentException("Qualification label must contain 1–24 letters or digits.");
            directory = @"C:\ProgramData\AlphaQuest\MirrorQualification\sdk-driver";
            Directory.CreateDirectory(directory); run = Guid.NewGuid().ToString("N"); lastCommand = null;
            active.Clear(); observed.Clear();
            audit = new MirrorJournal(Path.Combine(directory, Label + "-" + run + ".journal"), 4096, false);
            TradeManager.TradingData.Orders.ProfileFltr.CurrentValue = ProfileName;
            TradeManager.TradingData.Orders.AccountFltr.CurrentValue = FollowerAccount;
            feed = new MirrorSdkFeed(TradeManager);
            // The installed host can call StartCalc before its native symbol
            // catalogue is ready. Bind on a real-time Default callback, just
            // as the production router does; timers cannot admit commands.
            binding = null; broker = null;
            Output.WriteLine("Dedicated SDK paper qualifier {0}: waiting for live instrument context; armed={1}.", Label, Armed);
            ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(100));
        }
        private void BindInstrument()
        {
            binding = MirrorSdkContracts.Resolve(TradeManager, ProfileName,
                new MCSymbolInfo { symbol = Bars.Info.ASymbolInfo2, data_feed = Bars.Info.DataFeed },
                name => SymbolStorage.GetSymbols(Bars.Info.DataFeed, name));
            broker = new MirrorSdkBroker(TradeManager, (destination, order) => binding.SubmissionSymbol,
                (destination, order) => binding.Identity.Tick);
            Write("start", null, binding.Identity.Symbol);
            Output.WriteLine("Dedicated SDK paper qualifier {0}: {1}; armed={2}. Command {3}", Label, FollowerAccount, Armed,
                Path.Combine(directory, "sdk-command-" + Label + ".txt"));
        }
        private void Scope()
        {
            var profile = TradeManager.TradingProfiles.Single(value => value.Name == ProfileName);
            QualificationSdkScope.Require(Armed, profile.Name, FollowerAccount, profile.PluginName,
                profile.ConnectionState == ETM_ConnectionChanged.eTM_CC_Connected && profile.Accounts.Contains(FollowerAccount));
        }
        private double Net()
        {
            var positions = TradeManager.TradingData.Positions.Items.Where(value => value.Profile == ProfileName && value.Account == FollowerAccount && value.Value != 0).ToArray();
            if (positions.Any(value => value.MCSymbol != binding.Identity.Symbol && value.BrokerSymbol != binding.Identity.Symbol))
                throw new InvalidOperationException("Another contract is present in this qualification account; inspect it explicitly.");
            return positions.Sum(value => value.Value);
        }
        private void Write(string kind, QualificationSdkCommand command, string detail)
        {
            using (var process = System.Diagnostics.Process.GetCurrentProcess())
                audit.Append(MirrorCodec.Write(new Record { Event = kind, Command = command == null ? null : command.Id, Account = FollowerAccount,
                    Contract = binding == null ? null : binding.Identity.Key, Detail = detail, HostProcess = process.Id,
                    ModifiableFields = TradeManager.TradingProfiles.Single(value => value.Name == ProfileName).ModifiableFields.ToString(),
                    Thread = System.Threading.Thread.CurrentThread.ManagedThreadId, Net = binding == null ? 0 : Net() }));
        }
        private void Capture(MirrorSdkOrder value)
        {
            if (value.Profile != ProfileName || value.Account != FollowerAccount) return;
            if (!observed.ContainsKey(value.OrderID) && observed.Count >= 8192) throw new IOException("Qualification history reached its bounded capacity.");
            observed[value.OrderID] = value;
            int hostProcess;
            using (var process = System.Diagnostics.Process.GetCurrentProcess()) hostProcess = process.Id;
            audit.Append(MirrorCodec.Write(new Record { HostProcess = hostProcess,
                Thread = System.Threading.Thread.CurrentThread.ManagedThreadId,
                Event = value.Event, Account = value.Account, Contract = binding.Identity.Key,
                BrokerKey = value.Profile + "|" + value.Account + "|" + value.OrderID, RawName = value.Name, Category = value.Category.ToString(),
                Action = value.Action.ToString(), Role = value.Type.ToString(), Tif = value.TIF.ToString(), Oco = value.OCOGroupID,
                State = value.State.ToString(), McSymbol = value.MCSymbol, BrokerSymbol = value.BrokerSymbol,
                Expiry = value.TIFDate,
                Generated = value.GeneratedDT, McId = value.MCBasedID, BrokerId = value.BrokerBasedID, Manual = value.IsManual,
                Quantity = value.Contracts, Filled = value.FilledContracts, Stop = value.StopPrice, Limit = value.LimitPrice, Average = value.ExecPrice,
                Detail = value.MCBasedID + "|" + value.BrokerBasedID + "|" + value.GeneratedDT.ToString("o"),
                Net = Net() }));
        }
        protected override void CalcBar()
        {
            if (feed == null) return;
            if (binding == null)
            {
                if (!Environment.IsRealTimeCalc || Environment.CalcReason != CalculationReason.Default)
                { ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(100)); return; }
                BindInstrument();
            }
            if (!Environment.IsRealTimeCalc && Environment.CalcReason != CalculationReason.Timer) return;
            foreach (var value in feed.Pump()) Capture(value);
            MirrorSdkOrder[] baseline; long token;
            if (feed.NeedsSnapshot && feed.TrySnapshot(out baseline, out token))
            {
                observed.Clear(); foreach (var value in baseline) Capture(value);
                if (!feed.AcknowledgeSnapshot(token)) throw new InvalidOperationException("Qualification baseline changed.");
                Write("baseline-complete", null, baseline.Length.ToString(CultureInfo.InvariantCulture));
            }
            string path = Path.Combine(directory, "sdk-command-" + Label + ".txt");
            string commandText = Armed && !feed.NeedsSnapshot ? QualificationCommandFile.Read(path) : null;
            if (commandText != null)
            {
                var command = QualificationSdkCommand.Parse(commandText, binding.Identity.Tick);
                if (command.Id != lastCommand)
                {
                    Scope(); lastCommand = command.Id;
                    string marker = Path.Combine(directory, Label + "-" + command.Id + ".claimed");
                    if (!File.Exists(marker))
                    {
                        using (var stream = new FileStream(marker, FileMode.CreateNew, FileAccess.Write, FileShare.Read))
                        { byte[] data = System.Text.Encoding.UTF8.GetBytes(FollowerAccount + "\n" + commandText); stream.Write(data, 0, data.Length); stream.Flush(true); }
                        try { Execute(command); }
                        catch (Exception ex)
                        {
                            var partial = ex as MirrorSubmissionUncertainException;
                            Write("uncertain-no-retry", command, ex + (partial == null ? "" : "\nReported candidates=" + string.Join(",", partial.CandidateKeys)));
                        }
                    }
                }
            }
            if (audit.Failure != null) throw new IOException(audit.Failure);
            ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(100));
        }
        private MirrorOrder Order(QualificationSdkCommand c)
        {
            return new MirrorOrder { Instance = run, Trade = "1", Name = "sdk-qualification", Contract = binding.Identity.Key,
                Side = c.Side, Quantity = c.Quantity, Revision = 1, Tif = c.Tif, Expiry = c.Expiry,
                StopTicks = checked((long)Math.Round(c.Stop / binding.Identity.Tick)), LimitTicks = checked((long)Math.Round(c.Limit / binding.Identity.Tick)),
                Kind = c.Action == "Stop" ? MirrorKind.Stop : c.Action == "Limit" ? MirrorKind.Limit : c.Action == "StopLimit" ? MirrorKind.StopLimit : MirrorKind.Market };
        }
        private void Execute(QualificationSdkCommand c)
        {
            Scope(); Write("claimed-before-sdk", c, c.Action);
            string destination = ProfileName + "|" + FollowerAccount;
            if (c.Action == "Report")
            { foreach (var value in observed.Values.ToArray()) Capture(value); Write("report", c, "active=" + string.Join(",", active.Keys)); return; }
            if (c.Action == "CancelAll")
            {
                var profile = TradeManager.TradingProfiles.Single(value => value.Name == ProfileName);
                foreach (var value in observed.Values.Where(value => !value.IsDead))
                {
                    if (value.MCSymbol != binding.Identity.Symbol && value.BrokerSymbol != binding.Identity.Symbol)
                        throw new InvalidOperationException("CancelAll refuses another contract.");
                    profile.CurrentAccount = FollowerAccount; profile.CurrentSymbol = binding.SubmissionSymbol;
                    profile.CancelOrder(value.OrderID);
                }
                Write("cancel-all-returned", c, null); return;
            }
            if (c.Action == "Withdraw")
            {
                foreach (var key in active.Keys)
                {
                    int id = int.Parse(key.Substring(key.LastIndexOf('|') + 1), CultureInfo.InvariantCulture);
                    MirrorSdkOrder current;
                    if (!observed.TryGetValue(id, out current) || !current.IsDead) broker.Cancel(destination, key);
                }
                Write("cancel-returned", c, string.Join(",", active.Keys)); return;
            }
            if (c.Action == "TakeOne")
            {
                QualificationSdkScope.RequireClosingPair(binding.Identity.Root, 2, Net(), c.Side);
                if (active.Count != 2 || active.Values.Any(value => !value.Exit || value.Side != c.Side || value.Quantity != 2))
                    throw new InvalidOperationException("TakeOne requires the existing exact two-contract closing pair.");
                var target = active.Single(value => value.Value.Kind == MirrorKind.Limit);
                var revised = target.Value.Copy(); revised.Quantity = 1; revised.LimitTicks = checked((long)Math.Round(c.Limit / binding.Identity.Tick));
                revised.Revision++;
                if (!broker.CanModify(destination, target.Key, revised)) throw new InvalidOperationException("Controlled partial exit fields are unsupported.");
                broker.Modify(destination, target.Key, revised); active[target.Key] = revised;
                Write("partial-target-modify-returned", c, target.Key); return;
            }
            if (c.Action == "Modify")
            {
                if (active.Count != 1) throw new InvalidOperationException("Modify requires one mapped qualification order.");
                var item = active.Single(); var revised = Order(c); revised.Kind = item.Value.Kind; revised.Revision = item.Value.Revision + 1;
                if (!broker.CanModify(destination, item.Key, revised)) throw new InvalidOperationException("Modification fields are unsupported; no replacement guessed.");
                broker.Modify(destination, item.Key, revised); active[item.Key] = revised;
                Write("modify-returned", c, item.Key); return;
            }
            if (observed.Values.Any(value => !value.IsDead)) throw new InvalidOperationException("Settle existing paper orders before another placement.");
            if (c.Action == "ClosePair") QualificationSdkScope.RequireClosingPair(binding.Identity.Root, c.Quantity, Net(), c.Side);
            else QualificationSdkScope.RequireExposure(binding.Identity.Root, c.Quantity, Net(), c.Action == "Market", c.Side);
            active.Clear(); var order = Order(c);
            if (c.Action == "Pair" || c.Action == "ClosePair")
            {
                bool closing = c.Action == "ClosePair";
                order.Kind = MirrorKind.Stop; order.Side = closing ? c.Side : 1; order.Exit = closing; order.Group = "qualification-oco"; order.LimitTicks = 0;
                var other = order.Copy(); other.Name = "sdk-opposite";
                if (closing) { other.Kind = MirrorKind.Limit; other.StopTicks = 0; other.LimitTicks = checked((long)Math.Round(c.Limit / binding.Identity.Tick)); }
                else { other.Side = -1; other.StopTicks = checked((long)Math.Round(c.Limit / binding.Identity.Tick)); }
                string[] keys = broker.PlaceOco(destination, new[] { order, other }, closing);
                active[keys[0]] = order; active[keys[1]] = other; Write("oco-returned", c, string.Join(",", keys));
            }
            else { string key = broker.Place(destination, order); active[key] = order; Write("place-returned", c, key); }
        }
        private void Close()
        { if (feed != null) { feed.Dispose(); feed = null; } if (audit != null) { audit.Dispose(); audit = null; } }
        protected override void StopCalc() { Close(); base.StopCalc(); }
        protected override void Destroy() { Close(); base.Destroy(); }
    }
}
#endif
