// Read-only installed-SDK check. Supply independently verified values from
// MultiCharts Symbol Mapping and QuoteManager. No chart or order is created.
using System;
using System.Globalization;
using System.Linq;
using System.Threading;
using ATCenterProxy.interop;
using PowerLanguage.Function;
using PowerLanguage.PLDataLoader;
using PowerLanguage.TradeManager;

internal static class VerifySavedMapping
{
    private static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }

    private static void RequireRejection(Action action, string message)
    {
        try { action(); }
        catch (InvalidOperationException) { return; }
        throw new Exception(message);
    }

    [STAThread]
    private static int Main(string[] args)
    {
        try
        {
            if (args.Length != 10)
                throw new ArgumentException("profile feed chart target root exchange expiry(yyyy-MM-dd) point-value tick broker-symbol");
            var culture = CultureInfo.InvariantCulture;
            using (var manager = new TradeManager(true))
            using (var storage = new CSymbolsStorage())
            {
                for (int i = 0; i < 15; i++)
                {
                    manager.ProcessEvents(TimeSpan.FromMilliseconds(10));
                    Thread.Sleep(100);
                }
                var chart = storage.GetSymbols(args[1], args[2]).Single(x =>
                    x.SymbolName == args[2] && x.SymbolExchange == args[5] &&
                    x.SymbolCategory == MTPA_MCSymbolCategories.eMTPA_MCSC_FUTURE);
                var source = new MCSymbolInfo { data_feed = args[1], symbol = chart };
                Func<string, MTPA_MCSymbolInfo2[]> catalogue = name => storage.GetSymbols(args[1], name);
                var binding = MirrorSdkContracts.Resolve(manager, args[0], source, catalogue);
                var actual = binding.SubmissionSymbol.symbol;
                Check(actual.SymbolName == args[3] && actual.SymbolRoot == args[4] && actual.SymbolExchange == args[5]
                    && actual.SymbolExpiry.Date == DateTime.ParseExact(args[6], "yyyy-MM-dd", culture).Date
                    && actual.BigPointValue == double.Parse(args[7], culture)
                    && binding.Identity.Tick == double.Parse(args[8], culture)
                    && binding.NativeBrokerSymbol == args[9] && binding.SubmissionSymbol.data_feed == args[1],
                    "Resolved submission identity differs from the independent mapping/catalogue values.");
                var direct = MirrorSdkContracts.Resolve(manager, args[0], binding.SubmissionSymbol, catalogue);
                Check(binding.Identity.SameContract(direct.Identity) && direct.NativeBrokerSymbol == binding.NativeBrokerSymbol,
                    "Direct contract maps to a different broker destination.");
                RequireRejection(() => MirrorSdkContracts.Resolve(manager, args[0], source, new MTPA_MCSymbolInfo2[0]),
                    "Missing mapped catalogue entry was accepted.");
                RequireRejection(() => MirrorSdkContracts.Resolve(manager, args[0], source, new[] { actual, actual }),
                    "Ambiguous mapped catalogue entries were accepted.");
                var incorrect = actual;
                incorrect.SymbolExchange = "Unrelated exchange";
                RequireRejection(() => MirrorSdkContracts.Resolve(manager, args[0], source, new[] { incorrect }),
                    "Wrong-exchange contract was accepted.");
                incorrect = actual;
                incorrect.SymbolRoot = actual.SymbolName;
                RequireRejection(() => MirrorSdkContracts.Resolve(manager, args[0], source, new[] { incorrect }),
                    "Undated root symbol was accepted.");
                if (chart.SymbolName != actual.SymbolName)
                    RequireRejection(() => MirrorSdkContracts.Resolve(manager, args[0], source, new[] { chart }),
                        "Chart alias was accepted in place of the missing mapped contract.");
                Console.WriteLine("{0} | {1}:{2} -> {3} | {4} | expiry {5:yyyy-MM-dd} | point value {6} | tick {7} | {8}",
                    args[0], args[1], chart.SymbolName, actual.SymbolName, binding.NativeBrokerSymbol, actual.SymbolExpiry,
                    actual.BigPointValue, binding.Identity.Tick, typeof(MirrorSdkContracts).Assembly.Location);
                Console.WriteLine("PASS: saved destination, direct lookup, and missing/ambiguous catalogue rejection.");
            }
            return 0;
        }
        catch (Exception e) { Console.Error.WriteLine(e); return 1; }
    }
}
