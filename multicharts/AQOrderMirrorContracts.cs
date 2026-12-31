#if !AQ_ROUTING_TEST
namespace PowerLanguage.Function
{
    using System;
    using System.Globalization;
    using System.IO;
    using System.Linq;
    using System.Reflection;
    using System.Runtime.InteropServices;
    using System.Runtime.Serialization;
    using System.Runtime.Serialization.Json;
    using System.Text;
    using AlphaQuest.Mirroring;
    using ATCenterProxy.interop;
    using PowerLanguage.TradeManager;

    public sealed class MirrorContractBinding
    {
        public readonly MirrorContractIdentity Identity;
        public readonly MCSymbolInfo SubmissionSymbol;
        public readonly string ProfileOuterId, NativeBrokerSymbol;
        public MirrorContractBinding(MirrorContractIdentity identity, MCSymbolInfo symbol, string outerId, string brokerSymbol)
        { Identity = identity; SubmissionSymbol = symbol; ProfileOuterId = outerId; NativeBrokerSymbol = brokerSymbol; }
    }

    public static class MirrorSdkContracts
    {
        [DataContract]
        private sealed class MappingTable
        {
            [DataMember(Name = "mapping", IsRequired = true)] public MappingRow[] Rows;
        }
        [DataContract]
        private sealed class MappingRow
        {
            [DataMember(Name = "mc_symbol", IsRequired = true)] public ChartKey Chart;
            [DataMember(Name = "broker_symbol", IsRequired = true)] public BrokerKey Broker;
        }
        [DataContract]
        private sealed class ChartKey
        {
            [DataMember(Name = "mc_name", IsRequired = true)] public string Name;
            [DataMember(Name = "mc_category", IsRequired = true)] public string Category;
            [DataMember(Name = "mc_exchange", IsRequired = true)] public string Exchange;
            [DataMember(Name = "mc_data_feed", IsRequired = true)] public string Feed;
        }
        [DataContract]
        private sealed class BrokerKey
        {
            [DataMember(Name = "br_name", IsRequired = true)] public string Name;
            [DataMember(Name = "br_category", IsRequired = true)] public string Category;
            [DataMember(Name = "br_exchange", IsRequired = true)] public string Exchange;
            [DataMember(Name = "br_data_feed", IsRequired = true)] public string Feed;
        }

        // The vendor mapping viewer exposes the saved rows as JSON. Profiles
        // must be enumerated before selecting one on a fresh private instance.
        private static MappingRow[] ReadMapping(string profile)
        {
            var type = Type.GetTypeFromProgID("SymbolMapping.SymbolMappingObj", true);
            var reader = Activator.CreateInstance(type);
            try
            {
                var profiles = (Array)type.InvokeMember("Profiles", BindingFlags.GetProperty, null, reader, null);
                if (profiles == null || profiles.Cast<object>().Count(name => Equals(name, profile)) != 1)
                    throw new InvalidOperationException("Saved symbol mapping profile is unavailable or ambiguous.");
                type.InvokeMember("CurrentProfile", BindingFlags.SetProperty, null, reader, new object[] { profile });
                if (!Equals(type.InvokeMember("CurrentProfile", BindingFlags.GetProperty, null, reader, null), profile))
                    throw new InvalidOperationException("Saved symbol mapping profile selection failed.");
                string json = (string)type.InvokeMember("CurrentMapping", BindingFlags.GetProperty, null, reader, null);
                if (string.IsNullOrWhiteSpace(json) || json.Length > 4 * 1024 * 1024)
                    throw new InvalidOperationException("Saved symbol mapping is unavailable or exceeds capacity.");
                using (var input = new MemoryStream(Encoding.UTF8.GetBytes(json)))
                {
                    var table = (MappingTable)new DataContractJsonSerializer(typeof(MappingTable)).ReadObject(input);
                    if (table == null || table.Rows == null || table.Rows.Any(r => r == null || r.Chart == null || r.Broker == null ||
                        string.IsNullOrWhiteSpace(r.Chart.Name) || string.IsNullOrWhiteSpace(r.Chart.Feed) ||
                        string.IsNullOrWhiteSpace(r.Chart.Category) || r.Chart.Exchange == null))
                        throw new InvalidOperationException("Incomplete saved symbol mapping.");
                    return table.Rows;
                }
            }
            finally { Marshal.FinalReleaseComObject(reader); }
        }

        private static BrokerKey SavedTarget(MappingRow[] rows, MCSymbolInfo chart)
        {
            string category = ((int)chart.symbol.SymbolCategory).ToString(CultureInfo.InvariantCulture);
            return rows.Where(r => r.Chart.Feed == chart.data_feed && r.Chart.Name == chart.symbol.SymbolName &&
                r.Chart.Exchange == chart.symbol.SymbolExchange && r.Chart.Category == category)
                .Select(r => r.Broker).SingleOrDefault();
        }

        internal static bool SameSelectedContract(MCSymbolInfo expected, MCSymbolInfo selected)
        {
            var wanted = expected.symbol;
            var actual = selected.symbol;
            return expected.data_feed == selected.data_feed && wanted.SymbolName == actual.SymbolName &&
                wanted.SymbolRoot == actual.SymbolRoot && wanted.SymbolExchange == actual.SymbolExchange &&
                wanted.SymbolCategory == actual.SymbolCategory && wanted.SymbolCurrency == actual.SymbolCurrency &&
                wanted.SymbolExpiry.Date == actual.SymbolExpiry.Date && wanted.BigPointValue == actual.BigPointValue &&
                wanted.MinMove * wanted.PriceScale == actual.MinMove * actual.PriceScale;
        }

        // For primary-only execution with no symbol substitution. Other studies
        // and all follower paths continue to use the dated-futures resolver.
        internal static bool ExactInstrument(MTPA_MCSymbolInfo2 a, MTPA_MCSymbolInfo2 b)
        {
            return a.SymbolName == b.SymbolName && a.SymbolExchange == b.SymbolExchange &&
                a.SymbolCategory == b.SymbolCategory && a.SymbolRoot == b.SymbolRoot &&
                a.SymbolCurrency == b.SymbolCurrency && a.SymbolExpiry == b.SymbolExpiry &&
                a.StrikePrice == b.StrikePrice && a.PutOrCall == b.PutOrCall &&
                a.MinMove == b.MinMove && a.PriceScale == b.PriceScale && a.BigPointValue == b.BigPointValue;
        }

        internal static MirrorContractIdentity PrimaryIdentity(MTPA_MCSymbolInfo2 raw, DateTime today)
        {
            var category = raw.SymbolCategory;
            double tick = raw.MinMove * raw.PriceScale;
            bool option = category == MTPA_MCSymbolCategories.eMTPA_MCSC_STOCKOPTION ||
                category == MTPA_MCSymbolCategories.eMTPA_MCSC_FUTUREOPTION ||
                category == MTPA_MCSymbolCategories.eMTPA_MCSC_INDEXOPTION ||
                category == MTPA_MCSymbolCategories.eMTPA_MCSC_CURROPTION;
            if (!Enum.IsDefined(typeof(MTPA_MCSymbolCategories), category) ||
                category == MTPA_MCSymbolCategories.eMTPA_MCSC_FUTURE ||
                category == MTPA_MCSymbolCategories.eMTPA_MCSC_CUSTOM_FUTURES ||
                String.IsNullOrWhiteSpace(raw.SymbolName) || String.IsNullOrWhiteSpace(raw.SymbolExchange) ||
                raw.MinMove <= 0 || !(tick > 0) || Double.IsInfinity(tick) ||
                !(raw.BigPointValue > 0) || Double.IsInfinity(raw.BigPointValue) ||
                ((option || raw.SymbolExpiry.Year >= 1970) && raw.SymbolExpiry.Date <= today.Date) ||
                (option && (String.IsNullOrWhiteSpace(raw.SymbolRoot) || Double.IsNaN(raw.StrikePrice) || Double.IsInfinity(raw.StrikePrice))))
                throw new InvalidOperationException("Require an unexpired, explicit instrument with valid price metadata.");
            string key = ((int)category).ToString(CultureInfo.InvariantCulture) + "|" + raw.SymbolName +
                "|" + raw.SymbolRoot + "|" + raw.PutOrCall + "|" + raw.StrikePrice.ToString("R", CultureInfo.InvariantCulture);
            return new MirrorContractIdentity { Symbol = raw.SymbolName, Root = key, Exchange = raw.SymbolExchange,
                Currency = raw.SymbolCurrency.ToString(), Expiry = raw.SymbolExpiry.Date, Tick = tick, PointValue = raw.BigPointValue };
        }

        internal static MirrorContractBinding ResolveExact(ITradeManager manager, string profile, MCSymbolInfo symbol,
            MTPA_MCSymbolInfo2[] catalogue, DateTime today)
        {
            var raw = symbol.symbol;
            var identity = PrimaryIdentity(raw, today);
            var nativeManager = manager as PowerLanguage.TradeManager.TradeManager;
            if (nativeManager == null || String.IsNullOrWhiteSpace(symbol.data_feed) ||
                catalogue == null || catalogue.Length > 2048 ||
                catalogue.Count(x => x.SymbolName == raw.SymbolName && x.SymbolExchange == raw.SymbolExchange &&
                    x.SymbolCategory == raw.SymbolCategory) != 1 || !catalogue.Any(x => ExactInstrument(raw, x)))
                throw new InvalidOperationException("Need one matching native symbol and quote catalogue entry.");
            var saved = SavedTarget(ReadMapping(profile), symbol);
            if (saved != null && (saved.Name != raw.SymbolName || saved.Exchange != raw.SymbolExchange ||
                saved.Feed != symbol.data_feed || saved.Category != ((int)raw.SymbolCategory).ToString(CultureInfo.InvariantCulture)))
                throw new InvalidOperationException("Cross-instrument mappings are unsupported for this product.");
            var native = ((ITC_TradingProfileS)nativeManager.Com_Profiles).Profiles[0].Cast<ITC_TradingProfile>()
                .Single(p => p.Name == profile);
            MTPA_MCSymbolInfo2 direct;
            string broker;
            native.AutoFitBrokerSymbol(raw, out direct, out broker);
            if (!ExactInstrument(raw, direct) || String.IsNullOrWhiteSpace(broker))
                throw new InvalidOperationException("The broker identity differs from the chart instrument.");
            return new MirrorContractBinding(identity, symbol, native.OuterID, broker);
        }

        // The chart snapshots its quote-manager catalogue on its supported
        // callback. The coordinator resolves each profile on its SDK owner.
        public static MirrorContractBinding Resolve(ITradeManager manager, string profileName, MCSymbolInfo chart,
            MTPA_MCSymbolInfo2[] catalogue)
        {
            return Resolve(manager, profileName, chart, name => catalogue);
        }

        public static MirrorContractBinding Resolve(ITradeManager manager, string profileName, MCSymbolInfo chart,
            Func<string, MTPA_MCSymbolInfo2[]> catalogueLookup)
        {
            if (catalogueLookup == null) throw new ArgumentNullException("catalogueLookup");
            var nativeManager = manager as PowerLanguage.TradeManager.TradeManager;
            if (nativeManager == null) throw new InvalidOperationException("Native symbol mapping is unavailable.");
            var native = ((ITC_TradingProfileS)nativeManager.Com_Profiles).Profiles[0].Cast<ITC_TradingProfile>()
                .Single(value => value.Name == profileName);
            var rows = ReadMapping(profileName);
            var target = SavedTarget(rows, chart);
            string name, exchange;
            if (target == null)
            {
                MTPA_MCSymbolInfo2 automatic; string automaticBroker;
                native.AutoFitBrokerSymbol(chart.symbol, out automatic, out automaticBroker);
                if (automatic.SymbolCategory != MTPA_MCSymbolCategories.eMTPA_MCSC_FUTURE)
                    throw new InvalidOperationException("Automatic broker symbol is not a future.");
                name = automatic.SymbolName; exchange = automatic.SymbolExchange;
            }
            else
            {
                if (target.Feed != chart.data_feed)
                    throw new InvalidOperationException("Saved broker mapping needs a different quote catalogue. Cross-feed mapping is unqualified.");
                if (target.Category != ((int)MTPA_MCSymbolCategories.eMTPA_MCSC_FUTURE).ToString(CultureInfo.InvariantCulture))
                    throw new InvalidOperationException("Saved broker symbol is not a future.");
                name = target.Name; exchange = target.Exchange;
            }
            if (string.IsNullOrWhiteSpace(name) || string.IsNullOrWhiteSpace(exchange))
                throw new InvalidOperationException("Missing target name or exchange in broker mapping.");
            var catalogue = catalogueLookup(name);
            if (catalogue == null || catalogue.Length > 2048) throw new ArgumentException("Contract catalogue is missing or exceeds capacity.");
            var matches = catalogue.Where(value => value.SymbolName == name && value.SymbolExchange == exchange &&
                value.SymbolCategory == MTPA_MCSymbolCategories.eMTPA_MCSC_FUTURE).ToArray();
            if (matches.Length != 1 || matches[0].SymbolName == matches[0].SymbolRoot)
                throw new InvalidOperationException("The mapped actual futures contract needs one unambiguous catalogue record.");
            var actual = matches[0];
            var identity = MirrorContractIdentity.Future(actual.SymbolName, actual.SymbolRoot, actual.SymbolExchange,
                actual.SymbolCurrency.ToString(), actual.SymbolExpiry, actual.MinMove, actual.PriceScale, actual.BigPointValue);
            // Submit the resolved contract, not its moving chart alias. Verify
            // that doing so does not apply a second, different symbol mapping.
            MTPA_MCSymbolInfo2 direct; string directBroker;
            var submission = new MCSymbolInfo { symbol = actual, data_feed = chart.data_feed };
            var finalTarget = SavedTarget(rows, submission);
            if (finalTarget != null && (finalTarget.Name != name || finalTarget.Exchange != exchange || finalTarget.Feed != submission.data_feed ||
                finalTarget.Category != ((int)actual.SymbolCategory).ToString(CultureInfo.InvariantCulture)))
                throw new InvalidOperationException("Resolved contract changes under a second saved profile mapping.");
            native.AutoFitBrokerSymbol(actual, out direct, out directBroker);
            if (direct.SymbolName != actual.SymbolName || direct.SymbolExchange != actual.SymbolExchange || direct.SymbolCategory != actual.SymbolCategory ||
                string.IsNullOrEmpty(directBroker)) throw new InvalidOperationException("Resolved contract changes under a second profile mapping.");
            return new MirrorContractBinding(identity, submission, native.OuterID, directBroker);
        }
    }

}
#endif
