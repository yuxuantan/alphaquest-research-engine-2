#if !AQ_ROUTING_TEST
namespace PowerLanguage.Function
{
    using System;
    using System.Linq;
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
            MTPA_MCSymbolInfo2 mapped; string broker;
            native.AutoFitBrokerSymbol(chart.symbol, out mapped, out broker);
            var catalogue = catalogueLookup(mapped.SymbolName);
            if (catalogue == null || catalogue.Length > 2048) throw new ArgumentException("Contract catalogue is missing or exceeds capacity.");
            var matches = catalogue.Where(value => value.SymbolName == mapped.SymbolName && value.SymbolExchange == mapped.SymbolExchange &&
                value.SymbolCategory == mapped.SymbolCategory).ToArray();
            if (matches.Length != 1 || mapped.SymbolCategory != MTPA_MCSymbolCategories.eMTPA_MCSC_FUTURE)
                throw new InvalidOperationException("The mapped actual futures contract needs one unambiguous catalogue record.");
            var actual = matches[0];
            var identity = MirrorContractIdentity.Future(actual.SymbolName, actual.SymbolRoot, actual.SymbolExchange,
                actual.SymbolCurrency.ToString(), actual.SymbolExpiry, actual.MinMove, actual.PriceScale, actual.BigPointValue);
            // Submit the resolved contract, not its moving chart alias. Verify
            // that doing so does not apply a second, different symbol mapping.
            MTPA_MCSymbolInfo2 direct; string directBroker;
            native.AutoFitBrokerSymbol(actual, out direct, out directBroker);
            if (direct.SymbolName != actual.SymbolName || direct.SymbolExchange != actual.SymbolExchange || direct.SymbolCategory != actual.SymbolCategory ||
                string.IsNullOrEmpty(directBroker)) throw new InvalidOperationException("Resolved contract changes under a second profile mapping.");
            return new MirrorContractBinding(identity, new MCSymbolInfo { symbol = actual, data_feed = chart.data_feed }, native.OuterID, directBroker);
        }
    }

}
#endif
