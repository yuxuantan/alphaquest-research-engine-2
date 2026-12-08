// Read-only study for installed-host qualification. It never places, modifies,
// cancels or closes orders. Use the explicit profile/account inputs to scope it.
namespace PowerLanguage.Indicator
{
    using System;
    using System.IO;
    using System.Linq;
    using System.Runtime.Serialization;
    using AlphaQuest.Mirroring;
    using PowerLanguage.Function;
    using ATCenterProxy.interop;
    using System.Threading;
    using PowerLanguage.TradeManager;

    public class AQMirrorAttributionProbe : IndicatorObject
    {
        [DataContract]
        private sealed class Capture
        {
            [DataMember] public int Schema = 1;
            [DataMember] public DateTime ObservedUtc, Generated;
            [DataMember] public string LocalTimeZone, Profile, Account, ChartSymbol, BrokerSymbol, Name, Strategy, Workspace;
            [DataMember] public string OrderId, BrokerId, Oco, State, Category, Tif, Action, RawType, RawProperties, Event;
            [DataMember] public uint? SourceOwner;
            [DataMember] public int? SourceOrder;
            [DataMember] public int? NativeChartId;
            [DataMember] public string NativeStrategyId, NativeStrategyIdType;
            [DataMember] public string MappedSymbolName, MappedSymbolRoot, MappedExchange, MappedBrokerSymbol, MappingError;
            [DataMember] public DateTime? MappedExpiry;
            [DataMember] public double MappedMinimumMove, MappedPriceScale;
            [DataMember] public string MappingProfileId, MappingProfileOuterId;
            [DataMember] public string CatalogSymbolName, CatalogRoot, CatalogExchange, MappedUnsupportedFields;
            [DataMember] public DateTime? CatalogExpiry;
            [DataMember] public int CatalogMatches;
            [DataMember] public double CatalogMinimumMove, CatalogPriceScale, CatalogPointValue;
            [DataMember] public string SdkCurrentAccount, SelectionProfileA, SelectionProfileB;
            [DataMember] public string SelectionBeforeA, SelectionBeforeB, SelectionBAfterA, SelectionAAfterB, SelectionBAfterB;
            [DataMember] public string SelectionSymbolA, SelectionSymbolB;
            [DataMember] public bool SelectionIsolated;
            [DataMember] public string QualifiedContractKey, QualifiedSubmissionSymbol;
            [DataMember] public int Quantity, Filled, Left, HistoryDays, LocalOrderId;
            [DataMember] public int EventCachedQuantity;
            [DataMember] public double? EventCachedStop, EventCachedLimit;
            [DataMember] public double? Stop, Limit, Fill;
            [DataMember] public double MinimumMove, PriceScale;
            [DataMember] public double SymbolMinimumMove, SymbolPriceScale;
            [DataMember] public string SymbolName, SymbolRoot, SymbolExchange;
            [DataMember] public DateTime? SymbolExpiry;
            [DataMember] public int StrategyFilterId, ProbeDataNumber, HostProcessId, HostThreadId;
            [DataMember] public int[] AvailableStrategyIds;
            [DataMember] public bool Manual, CoverageIncomplete;
            [DataMember] public string Baseline;
        }

        private MirrorSdkFeed feed;
        private MirrorJournal journal;
        private bool incomplete;
        private string baseline;
        private int hostProcessId;
#if AQ_EXPERIMENTAL_SDK_WORKER
        // Qualification-only experiment. Recompiling the probe with an active
        // independent consumer coincided with a CLR access violation in the
        // isolated host. Keep this out of the normal diagnostic/deployment build.
        private Thread consumer;
        private ManualResetEvent consumerStop;
        private volatile string consumerFailure;
#endif
        [Input] public string CaptureProfile { get; set; }
        [Input] public string CaptureAccount { get; set; }
        [Input] public string CaptureDirectory { get; set; }
        [Input] public int CaptureHistoryDays { get; set; }
        [Input] public int CaptureStrategyId { get; set; }
#if AQ_EXPERIMENTAL_SDK_WORKER
        [Input] public bool BackgroundConsumer { get; set; }
        [Input] public bool VerifySelectionIsolation { get; set; }
#endif
        public AQMirrorAttributionProbe(object context) : base(context)
        {
            CaptureProfile = "";
            CaptureAccount = "";
            CaptureHistoryDays = 7;
            CaptureStrategyId = -1;
            CaptureDirectory = Path.Combine(System.Environment.GetFolderPath(System.Environment.SpecialFolder.LocalApplicationData), "AlphaQuest", "MirrorQualification");
        }
        protected override void Create() { }
        protected override void StartCalc()
        {
            CloseCapture();
            using (var process = System.Diagnostics.Process.GetCurrentProcess()) hostProcessId = process.Id;
            if (string.IsNullOrWhiteSpace(CaptureProfile) || string.IsNullOrWhiteSpace(CaptureAccount))
                throw new ArgumentException("Set CaptureProfile and CaptureAccount to the qualification account.");
            if (CaptureHistoryDays < 1 || CaptureHistoryDays > 30)
                throw new ArgumentException("CaptureHistoryDays must be between 1 and 30.");
            if (CaptureStrategyId < -1)
                throw new ArgumentException("CaptureStrategyId must be -1 (all) or a nonnegative SDK filter ID.");
            string file = Path.Combine(CaptureDirectory, "attribution-" + DateTime.UtcNow.ToString("yyyyMMdd-HHmmss") + "-" + Guid.NewGuid().ToString("N") + ".journal");
            journal = new MirrorJournal(file, mirrorRecords: false);
            // The SDK starts this per-study consumer's history at today. Broaden
            // its range so earlier regression records are available for review.
            TradeManager.TradingData.Orders.IntervalFltr.From = DateTime.Today.AddDays(-CaptureHistoryDays);
            TradeManager.TradingData.Orders.StrategyIDFltr.CurrentValue = CaptureStrategyId;
            feed = new MirrorSdkFeed(TradeManager, refreshNative: true);
            incomplete = false;
            baseline = null;
            CaptureMapping();
#if AQ_EXPERIMENTAL_SDK_WORKER
            if (BackgroundConsumer) StartBackgroundConsumer();
#endif
            Output.WriteLine("Mirror attribution capture {0}", file);
        }
#if AQ_EXPERIMENTAL_SDK_WORKER
        private void StartBackgroundConsumer()
        {
            // Pass immutable chart/settings values. The worker never reads a
            // CStudyControl, Bars, Output, or other study-owned API.
            string profile = CaptureProfile, account = CaptureAccount, directory = CaptureDirectory;
            int history = CaptureHistoryDays, filter = CaptureStrategyId, process = hostProcessId;
            long key = PowerLanguage.TradeManager.TradeManager.GetUniqueID;
            bool verifySelection = VerifySelectionIsolation;
            long secondKey = PowerLanguage.TradeManager.TradeManager.GetUniqueID;
            var selectedSymbol = new MCSymbolInfo { symbol = Bars.Info.ASymbolInfo2, data_feed = Bars.Info.DataFeed };
            var alternateSymbol = selectedSymbol;
            if (verifySelection)
            {
                var alternate = SymbolStorage.GetSymbols(Bars.Info.DataFeed, "NQ").Single(value => value.SymbolName == "NQ");
                alternateSymbol = new MCSymbolInfo { symbol = alternate, data_feed = Bars.Info.DataFeed };
            }
            consumerStop = new ManualResetEvent(false); consumerFailure = null;
            var stop = consumerStop;
            consumer = new Thread(delegate()
            {
                PowerLanguage.TradeManager.TradeManager manager = null;
                try
                {
                    manager = PowerLanguage.TradeManager.TradeManager.TMForStudiesInstance(key);
                    var orders = manager.TradingData.Orders;
                    orders.ProfileFltr.CurrentValue = profile; orders.AccountFltr.CurrentValue = account;
                    orders.IntervalFltr.From = DateTime.Today.AddDays(-history); orders.StrategyIDFltr.CurrentValue = filter;
                    string file = Path.Combine(directory, "attribution-worker-" + DateTime.UtcNow.ToString("yyyyMMdd-HHmmss") + "-" + Guid.NewGuid().ToString("N") + ".journal");
                    using (var output = new MirrorJournal(file, mirrorRecords: false))
                    using (var feed = new MirrorSdkFeed(manager, refreshNative: true))
                    {
                        string baseline = null;
                        Action<string, bool> marker = delegate(string name, bool gap) {
                            output.Append(MirrorCodec.Write(new Capture { Event = name, Baseline = baseline, Profile = profile, Account = account,
                                ObservedUtc = DateTime.UtcNow, Generated = DateTime.Now, LocalTimeZone = TimeZoneInfo.Local.Id,
                                HostProcessId = process, HostThreadId = Thread.CurrentThread.ManagedThreadId, CoverageIncomplete = gap }));
                        };
                        marker("worker_started", true);
                        if (verifySelection)
                            output.Append(MirrorCodec.Write(CheckSelectionIsolation(manager, secondKey, selectedSymbol, alternateSymbol, profile, account, process)));
                        while (!stop.WaitOne(20))
                        {
                            MirrorSdkOrder[] batch = feed.Pump(), snapshot = null;
                            long token = 0;
                            bool complete = feed.NeedsSnapshot && feed.TrySnapshot(out snapshot, out token);
                            if (complete)
                            {
                                baseline = Guid.NewGuid().ToString("N"); marker("baseline_begin", true);
                                batch = snapshot;
                            }
                            foreach (var order in batch)
                            {
                                if (order.Profile != profile || order.Account != account) continue;
                                output.Append(MirrorCodec.Write(new Capture { Event = complete ? "baseline_snapshot" : order.Event,
                                    Baseline = baseline, Profile = profile, Account = account, ObservedUtc = order.ObservedUtc, Generated = order.GeneratedDT,
                                    OrderId = order.MCBasedID, LocalOrderId = order.OrderID, BrokerId = order.BrokerBasedID, BrokerSymbol = order.BrokerSymbol,
                                    ChartSymbol = order.MCSymbol, Name = order.Name, Strategy = order.StrategyName, Workspace = order.Workspace,
                                    Oco = order.OCOGroupID, Manual = order.IsManual, Quantity = order.Contracts, Filled = order.FilledContracts,
                                    Left = order.LeftContracts, Stop = order.StopPrice, Limit = order.LimitPrice, Fill = order.ExecPrice,
                                    Category = order.Category.ToString(), State = order.State.ToString(), Action = order.Action.ToString(), Tif = order.TIF.ToString(),
                                    NativeChartId = order.NativeChartId, NativeStrategyId = order.NativeStrategyId, NativeStrategyIdType = order.NativeStrategyIdType,
                                    SourceOwner = order.SourceOwner, SourceOrder = order.SourceOrder, HostProcessId = process,
                                    HostThreadId = Thread.CurrentThread.ManagedThreadId, CoverageIncomplete = feed.NeedsSnapshot,
                                    LocalTimeZone = TimeZoneInfo.Local.Id, HistoryDays = history, StrategyFilterId = filter }));
                            }
                            if (complete)
                            {
                                if (!feed.AcknowledgeSnapshot(token)) throw new IOException("Worker baseline changed during capture.");
                                marker("baseline_end", false);
                            }
                            if (output.Failure != null) throw new IOException(output.Failure);
                        }
                        marker("worker_stopped", feed.NeedsSnapshot);
                    }
                }
                catch (Exception ex) { consumerFailure = ex.GetType().FullName + ": " + ex.Message; }
                finally
                {
                    try { if (manager != null) PowerLanguage.TradeManager.TradeManager.StudyUnsubscribeTM(key); }
                    catch (Exception ex) { consumerFailure = "SDK consumer cleanup failed: " + ex.Message; }
                }
            }) { IsBackground = true, Name = "AQ read-only SDK qualification" };
            consumer.SetApartmentState(ApartmentState.STA); consumer.Start();
        }
        private static Capture CheckSelectionIsolation(PowerLanguage.TradeManager.TradeManager first, long secondKey,
            MCSymbolInfo selected, MCSymbolInfo alternate, string profile, string account, int process)
        {
            var result = new Capture { Event = "selection_isolation", Profile = profile, Account = account,
                ObservedUtc = DateTime.UtcNow, Generated = DateTime.Now, LocalTimeZone = TimeZoneInfo.Local.Id,
                HostProcessId = process, HostThreadId = Thread.CurrentThread.ManagedThreadId };
            PowerLanguage.TradeManager.TradeManager second = null;
            ITradingProfile a = null, b = null;
            string oldA = null, oldB = null;
            MCSymbolInfo oldSymbolA = default(MCSymbolInfo), oldSymbolB = default(MCSymbolInfo);
            try
            {
                if (profile != "AQ Mirror Qualification" || selected.symbol.SymbolName == alternate.symbol.SymbolName)
                    throw new InvalidOperationException("Selection check requires the dedicated paper profile and two different existing symbols.");
                second = PowerLanguage.TradeManager.TradeManager.TMForStudiesInstance(secondKey);
                a = first.TradingProfiles.Single(value => value.Name == profile);
                b = second.TradingProfiles.Single(value => value.Name == profile);
                foreach (ITradingProfile value in new[] { a, b })
                    if (value.PluginName != "Paper Trader" || value.ConnectionState != ETM_ConnectionChanged.eTM_CC_Connected ||
                        !value.Accounts.Contains("AQ QUAL FOLLOWER A") || !value.Accounts.Contains("AQ QUAL FOLLOWER B"))
                        throw new InvalidOperationException("Selection check is restricted to connected dedicated Paper Trader followers.");
                var nativeA = ((ITC_TradingProfileS)first.Com_Profiles).Profiles[0].Cast<ITC_TradingProfile>().Single(value => value.Name == profile);
                var nativeB = ((ITC_TradingProfileS)second.Com_Profiles).Profiles[0].Cast<ITC_TradingProfile>().Single(value => value.Name == profile);
                result.SelectionProfileA = nativeA.ID; result.SelectionProfileB = nativeB.ID;
                oldA = a.CurrentAccount; oldB = b.CurrentAccount;
                oldSymbolA = a.CurrentSymbol; oldSymbolB = b.CurrentSymbol;
                result.SelectionBeforeA = oldA; result.SelectionBeforeB = oldB;
                a.CurrentAccount = "AQ QUAL FOLLOWER A"; a.CurrentSymbol = selected;
                result.SelectionBAfterA = b.CurrentAccount;
                b.CurrentAccount = "AQ QUAL FOLLOWER B"; b.CurrentSymbol = alternate;
                result.SelectionAAfterB = a.CurrentAccount; result.SelectionBAfterB = b.CurrentAccount;
                result.SelectionSymbolA = a.CurrentSymbol.symbol.SymbolName; result.SelectionSymbolB = b.CurrentSymbol.symbol.SymbolName;
                result.SelectionIsolated = result.SelectionAAfterB == "AQ QUAL FOLLOWER A" && result.SelectionBAfterB == "AQ QUAL FOLLOWER B" &&
                    result.SelectionSymbolA == selected.symbol.SymbolName && result.SelectionSymbolB == alternate.symbol.SymbolName;
                if (!result.SelectionIsolated) result.MappingError = "SDK consumers share profile selection; command binding requires another qualified mechanism.";
            }
            catch (Exception ex) { result.MappingError = ex.GetType().FullName + ": " + ex.Message; }
            finally
            {
                try
                {
                    if (b != null && oldB != null) { b.CurrentAccount = oldB; if (!string.IsNullOrEmpty(oldSymbolB.symbol.SymbolName)) b.CurrentSymbol = oldSymbolB; }
                    if (a != null && oldA != null) { a.CurrentAccount = oldA; if (!string.IsNullOrEmpty(oldSymbolA.symbol.SymbolName)) a.CurrentSymbol = oldSymbolA; }
                }
                catch (Exception ex) { result.MappingError = (result.MappingError ?? "") + " Selection restore failed: " + ex.Message; }
                try { if (second != null) PowerLanguage.TradeManager.TradeManager.StudyUnsubscribeTM(secondKey); }
                catch (Exception ex) { result.MappingError = (result.MappingError ?? "") + " Consumer cleanup failed: " + ex.Message; }
            }
            return result;
        }
#endif
        private void CaptureMapping()
        {
            var capture = new Capture { ObservedUtc = DateTime.UtcNow, Generated = DateTime.Now,
                Event = "symbol_mapping", Profile = CaptureProfile, Account = CaptureAccount,
                LocalTimeZone = TimeZoneInfo.Local.Id, HostProcessId = hostProcessId,
                HostThreadId = System.Threading.Thread.CurrentThread.ManagedThreadId };
            try
            {
                var manager = TradeManager as PowerLanguage.TradeManager.TradeManager;
                if (manager == null) throw new InvalidOperationException("Native TradeManager implementation is unavailable.");
                var profiles = (ITC_TradingProfileS)manager.Com_Profiles;
                // TradingProfileS.Load in this installed SDK uses workspace 0
                // for the same read-only profile inventory.
                var native = profiles.Profiles[0].Cast<ITC_TradingProfile>().Single(value => value.Name == CaptureProfile);
                MTPA_MCSymbolInfo2 mapped;
                string broker;
                native.AutoFitBrokerSymbol(Bars.Info.ASymbolInfo2, out mapped, out broker);
                capture.MappingProfileId = native.ID; capture.MappingProfileOuterId = native.OuterID;
                capture.MappedBrokerSymbol = broker; capture.MappedSymbolName = mapped.SymbolName;
                capture.MappedSymbolRoot = mapped.SymbolRoot; capture.MappedExchange = mapped.SymbolExchange;
                capture.MappedExpiry = mapped.SymbolExpiry == DateTime.MinValue ? (DateTime?)null : mapped.SymbolExpiry;
                capture.MappedMinimumMove = mapped.MinMove; capture.MappedPriceScale = mapped.PriceScale;
                capture.MappedUnsupportedFields = mapped.UnsupportedFields.ToString();
                capture.SdkCurrentAccount = manager.TradingProfiles.Single(value => value.Name == CaptureProfile).CurrentAccount;
                var matches = SymbolStorage.GetSymbols(Bars.Info.DataFeed, mapped.SymbolName).Where(value =>
                    value.SymbolName == mapped.SymbolName && value.SymbolExchange == mapped.SymbolExchange &&
                    value.SymbolCategory == mapped.SymbolCategory).ToArray();
                capture.CatalogMatches = matches.Length;
                if (matches.Length == 1)
                {
                    var catalog = matches[0];
                    capture.CatalogSymbolName = catalog.SymbolName; capture.CatalogRoot = catalog.SymbolRoot;
                    capture.CatalogExchange = catalog.SymbolExchange; capture.CatalogExpiry = catalog.SymbolExpiry;
                    capture.CatalogMinimumMove = catalog.MinMove; capture.CatalogPriceScale = catalog.PriceScale;
                    capture.CatalogPointValue = catalog.BigPointValue;
                }
                var qualified = MirrorSdkContracts.Resolve(TradeManager, CaptureProfile,
                    new MCSymbolInfo { symbol = Bars.Info.ASymbolInfo2, data_feed = Bars.Info.DataFeed },
                    SymbolStorage.GetSymbols(Bars.Info.DataFeed));
                capture.QualifiedContractKey = qualified.Identity.Key;
                capture.QualifiedSubmissionSymbol = qualified.SubmissionSymbol.symbol.SymbolName;
            }
            catch (Exception ex) { capture.MappingError = ex.Message; }
            journal.Append(MirrorCodec.Write(capture));
        }
        protected override void CalcBar()
        {
#if AQ_EXPERIMENTAL_SDK_WORKER
            if (consumerFailure != null) throw new IOException("Independent read-only SDK consumer failed. " + consumerFailure);
#endif
            if (feed == null) return;
            var batch = feed.Pump();
            MirrorSdkOrder[] snapshot;
            long token;
            if (feed.NeedsSnapshot && feed.TrySnapshot(out snapshot, out token))
            {
                baseline = Guid.NewGuid().ToString("N");
                Marker("baseline_begin", true);
                WriteOrders(snapshot, true);
                // This is a diagnostic collection baseline, not evidence of
                // the actors or executions missed before it. The queued end
                // marker must survive journal validation before use.
                if (!feed.AcknowledgeSnapshot(token)) throw new IOException("Attribution baseline changed during capture.");
                Marker("baseline_end", false);
                incomplete = false;
                batch = new MirrorSdkOrder[0];
            }
            WriteOrders(batch, feed.NeedsSnapshot);
            if (feed.NeedsSnapshot && !incomplete)
            {
                incomplete = true;
                Marker("coverage_gap", true);
                Output.WriteLine("Mirror attribution capture requires a new collection baseline; intervening actor/execution coverage is incomplete.");
            }
            if (journal.Failure != null) throw new IOException("Attribution capture failed. " + journal.Failure);
            ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(50));
        }
        private void Marker(string eventName, bool coverageIncomplete)
        {
            journal.Append(MirrorCodec.Write(new Capture { ObservedUtc = DateTime.UtcNow, Generated = DateTime.Now,
                Event = eventName, Baseline = baseline, Profile = CaptureProfile, Account = CaptureAccount,
                LocalTimeZone = TimeZoneInfo.Local.Id, CoverageIncomplete = coverageIncomplete,
                HostProcessId = hostProcessId, HostThreadId = System.Threading.Thread.CurrentThread.ManagedThreadId }));
        }
        private void WriteOrders(MirrorSdkOrder[] batch, bool coverageIncomplete)
        {
            int[] strategyIds = batch.Length == 0 ? null : TradeManager.TradingData.Orders.StrategyIDFltr.Values;
            if (strategyIds != null && strategyIds.Length > 1000)
                throw new InvalidOperationException("Qualification strategy-filter inventory exceeds its 1,000-ID bound.");
            var symbol = Bars.Info.ASymbolInfo2;
            foreach (var order in batch)
            {
                if (order.Profile != CaptureProfile || order.Account != CaptureAccount) continue;
                if (order.GeneratedDT < DateTime.Now.AddDays(-CaptureHistoryDays) && order.IsDead) continue;
                var capture = new Capture {
                    ObservedUtc = order.ObservedUtc, Generated = order.GeneratedDT, LocalTimeZone = TimeZoneInfo.Local.Id,
                    Profile = order.Profile, Account = order.Account, ChartSymbol = order.MCSymbol, BrokerSymbol = order.BrokerSymbol,
                    Name = order.Name, Strategy = order.StrategyName, Workspace = order.Workspace,
                    OrderId = order.MCBasedID, LocalOrderId = order.OrderID, BrokerId = order.BrokerBasedID, Oco = order.OCOGroupID,
                    State = order.State.ToString(), Category = order.Category.ToString(), Tif = order.TIF.ToString(), Action = order.Action.ToString(),
                    Quantity = order.Contracts, Filled = order.FilledContracts, Left = order.LeftContracts, HistoryDays = CaptureHistoryDays,
                    EventCachedQuantity = order.EventCachedContracts, EventCachedStop = order.EventCachedStopPrice, EventCachedLimit = order.EventCachedLimitPrice,
                    Stop = order.StopPrice, Limit = order.LimitPrice, Fill = order.ExecPrice, Manual = order.IsManual,
                    MinimumMove = Bars.Info.MinMove, PriceScale = Bars.Info.PriceScale,
                    SymbolMinimumMove = symbol.MinMove, SymbolPriceScale = symbol.PriceScale,
                    SymbolName = symbol.SymbolName, SymbolRoot = symbol.SymbolRoot, SymbolExchange = symbol.SymbolExchange,
                    SymbolExpiry = symbol.SymbolExpiry == DateTime.MinValue ? (DateTime?)null : symbol.SymbolExpiry,
                    StrategyFilterId = CaptureStrategyId, AvailableStrategyIds = strategyIds,
                    ProbeDataNumber = StudyDataNumber, HostProcessId = hostProcessId,
                    HostThreadId = System.Threading.Thread.CurrentThread.ManagedThreadId, CoverageIncomplete = coverageIncomplete,
                    Baseline = baseline,
                    RawType = order.RawType, RawProperties = order.RawProperties,
                    SourceOwner = order.SourceOwner, SourceOrder = order.SourceOrder, Event = order.Event };
                capture.NativeChartId = order.NativeChartId;
                capture.NativeStrategyId = order.NativeStrategyId;
                capture.NativeStrategyIdType = order.NativeStrategyIdType;
                journal.Append(MirrorCodec.Write(capture));
            }
        }
        protected override void StopCalc() { CloseCapture(); base.StopCalc(); }
        protected override void Destroy() { CloseCapture(); base.Destroy(); }
        private void CloseCapture()
        {
#if AQ_EXPERIMENTAL_SDK_WORKER
            if (consumer != null)
            {
                consumerStop.Set();
                if (!consumer.Join(2000)) throw new IOException("Read-only SDK consumer has not stopped; retain its context for inspection.");
                consumer = null; consumerStop.Dispose(); consumerStop = null;
            }
#endif
            if (feed != null) { feed.Dispose(); feed = null; }
            if (journal != null) { journal.Dispose(); journal = null; }
        }
    }
}
