// Offline host doubles only. Reject ambiguous intrabar sequences in these fixtures.
// No MultiCharts, SDK connection, account, clock or external data provider.
using System;
using System.Globalization;
using System.Collections.Generic;
using PowerLanguage.Strategy;

internal static class Program
{
    static OFB_EventStack_Signal signal;
    static DateTime at;
    static int position;

    static void Fill(string name, double price, int quantity)
    {
        bool entry = !name.StartsWith("LX-") && !name.StartsWith("SX-");
        int direction = name == "OPEX-" || name.StartsWith("LX-") ? -1 : 1;
        if (entry)
        {
            if (position != 0) throw new Exception("Duplicate entry");
            signal.StrategyInfo.AvgEntryPrice = price;
        }
        else if (position * direction >= 0 || quantity > Math.Abs(position))
            throw new Exception("Invalid exit");
        position += direction * quantity;
        signal.StrategyInfo.MarketPosition = position;
        Console.WriteLine("{0:yyyy-MM-ddTHH:mm},{1},{2},{3},{4:F2}", at, name,
                          direction > 0 ? "Buy" : "Sell", quantity, price);
    }

    public static int Main(string[] args)
    {
        try { Run(args); return 0; }
        catch (Exception error) { Console.Error.WriteLine("{0} {1}", at, error); return 1; }
    }

    static void Run(string[] args)
    {
        System.Threading.Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        signal = new OFB_EventStack_Signal(null);
        signal.Bars.Info.Name = args.Length > 0 ? args[0] : "MNQ";
        signal.Bars.Info.BigPointValue = args.Length > 1 ? Double.Parse(args[1]) : 2;
        if (args.Length > 2) signal.Bars.Info.MinMove = Double.Parse(args[2]);
        signal.Bars.Info.Resolution.Size = 1;
        signal.Initialize();
        string line;
        int seen = 0;
        var working = new List<string>();
        while ((line = Console.ReadLine()) != null)
        {
            string[] r = line.Split(',');
            at = DateTime.ParseExact(r[0], "yyyy-MM-ddTHH:mm", CultureInfo.InvariantCulture);
            double open = Double.Parse(r[1]), high = Double.Parse(r[2]), low = Double.Parse(r[3]), close = Double.Parse(r[4]);
            if (++seen <= 5) continue;
            bool hit = false;
            foreach (string order in working)
            {
                string[] x = order.Split(' ');
                if (x[1] == "market") Fill(x[0], open, Int32.Parse(x[2]));
                else
                {
                    bool upper = x[0] == "REB+" || x[0] == "LX-P" || x[0] == "SX-S";
                    double level = Double.Parse(x[1]);
                    if (upper ? high < level : low > level) continue;
                    if (hit) throw new Exception("Fixture touches competing levels");
                    Fill(x[0], upper ? Math.Max(open, level) : Math.Min(open, level), Int32.Parse(x[2]));
                }
                hit = true;
            }
            working.Clear();
            signal.Bars.Add(at, open, high, low, close);
            signal.Calculate();
            signal.Calculate(); // Repeated callback at the same close.
            foreach (string order in signal.OrderCreator.Sent)
            {
                string[] x = order.Split(' ');
                if (x[1] == "this") Fill(x[0], close, Int32.Parse(x[3]));
                else working.Add(order);
            }
            if (position == 0) working.RemoveAll(o => o.StartsWith("LX-") || o.StartsWith("SX-"));
            signal.OrderCreator.Sent.Clear();
        }
        if (position != 0 || working.Count != 0) throw new Exception("Unfinished synthetic history");
    }
}
