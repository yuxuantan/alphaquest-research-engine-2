using System;
using System.Collections.Generic;
using AlphaQuest.Mirroring;
using AlphaQuest.Twin;

// Offline. No vendor, broker, accounts or order API.
internal static class Program
{
    static readonly DateTime Now = new DateTime(2026, 12, 15, 23, 15, 0, DateTimeKind.Utc);
    static readonly DateTime Bar = Now.AddHours(-6);
    static int count;

    static void Check(bool value, string label)
    {
        if (!value) throw new Exception(label);
        Console.WriteLine("PASS  " + label);
        ++count;
    }

    static void Reject(Action check, string label)
    {
        try { check(); }
        catch (InvalidOperationException) { Check(true, label); return; }
        throw new Exception(label);
    }

    static MirrorContractIdentity Future(string symbol, string root, int year, int month, int day)
    {
        return MirrorContractIdentity.Future(symbol, root, "CME", "USD",
            new DateTime(year, month, day), 25, .01, root == "MNQ" ? 2 : 20);
    }

    static void Mapping()
    {
        var dec = Future("MNQZ6", "MNQ", 2026, 12, 18);
        var march = Future("NQH7", "NQ", 2027, 3, 19);
        ExecutionGuard.RequirePair(march, Future("MNQH7", "MNQ", 2027, 3, 19), Bar);
        ExecutionGuard.RequirePair(dec, dec, Bar);
        Check(true, "Matching dated contracts");
        Reject(() => Future("NQ", "NQ", 2026, 12, 18), "Continuous NQ even with dated description");
        Reject(() => ExecutionGuard.RequirePair(march, dec, Bar), "March versus December");
        Reject(() => ExecutionGuard.RequirePair(dec, dec, dec.Expiry), "Expiration day");
        Reject(() => ExecutionGuard.RequirePair(Future("ESH7","ES",2027,3,19), march, Bar), "Different underlying");
    }

    static bool Entry(ExecutionGuard g, int bar, MirrorQuote quote, double close, int limit = 16)
    {
        g.Reconcile(Now, 0, 0, 0, 0);
        return g.Entries(Now, Bar, Bar, bar, false, quote, .25, close, limit);
    }

    static void Prices()
    {
        var g = new ExecutionGuard(new ExecutionBook(), "one");
        var q = new MirrorQuote {BidTicks=103149, AskTicks=103150, AtUtc=Now};
        g.ObserveSwings(26717,25907.50,false);
        Check(!Entry(g, 1, q, 25787.50), "Initial bar suppressed");
        Check(!Entry(g, 2, q, 26056.50), "18:15 chart versus broker gap");
        Check(!Entry(g, 3, null, 25787.50), "Unknown quote");
        q.AtUtc = Now.AddMilliseconds(-2001);
        Check(!Entry(g, 4, q, 25787.50), "Stale quote");
        q.AtUtc = Now.AddMilliseconds(1);
        Check(!Entry(g, 5, q, 25787.50), "Future quote");
        q.AtUtc = Now;
        Check(!Entry(g, 6, q, 25787.50, 0), "Zero tolerance cannot disable checks");
        Check(!Entry(g, 7, q, 25791.50), "One tick beyond bid limit");
        Check(Entry(g, 8, q, 25791.25), "Exactly sixteen ticks from bid");
        Check(!g.Entries(Now,Bar,Bar.AddMinutes(-2),9,false,q,.25,25787.5,16), "Stale completed bar");
        Check(Entry(g, 10, q, 25787.5), "Fresh data restores entry eligibility");
        Check(!g.Breakout(Now,true,26717), "Existing high on restart");
        Check(!g.Breakout(Now,false,25907.50), "Marketable short on restart");
        Check(!g.Breakout(Now,true,25787.50) && !g.Breakout(Now,false,25787.25), "Touching ask or bid");
        Check(g.Breakout(Now,true,25787.75) && g.Breakout(Now,false,25787), "New nonmarketable stops");
        g.ObserveSwings(25787.75,25787,true);
        Check(!g.Breakout(Now,false,25787), "Used swing after close");
        var restart = new ExecutionGuard(new ExecutionBook(), "one");
        restart.ObserveSwings(26717,25740,false);
        Check(!Entry(restart, 1, q, 25787.25) && Entry(restart, 2, q, 25787.25) &&
            !restart.Breakout(Now,false,25740), "Old untriggered short cannot rearm on second bar");
    }

    static void Positions()
    {
        var book = new ExecutionBook();
        var twin = new ExecutionGuard(book,"shared");
        var peer = new ExecutionGuard(book,"shared");
        var other = new ExecutionGuard(book,"other");
        other.Reconcile(Now, 5,5,5,5);
        twin.Reconcile(Now,-1,-1,-1,-1);
        peer.Reconcile(Now,1,1,0,0);
        twin.Reconcile(Now,-1,-1,0,0);
        Check(twin.Block == null && peer.Block == null && !twin.ExternalFlat, "Offset strategies reconcile independently");
        twin.Reconcile(Now.AddSeconds(3),-1,-1,0,0);
        Check(twin.Block != null && !twin.ExternalFlat, "Stale peer blocks entries without stripping protection");
        peer.Leave();
        twin.Reconcile(Now.AddSeconds(4),-1,-1,-1,-1);
        twin.Reconcile(Now.AddSeconds(5),-1,-1,0,0);
        twin.Reconcile(Now.AddMilliseconds(5200),-1,-1,-1,-1);
        Check(twin.Block == null, "Transient position update clears");
        twin.ManualExecution(1,Now.AddSeconds(6));
        twin.Reconcile(Now.AddSeconds(6),-1,-1,0,0);
        twin.Reconcile(Now.AddSeconds(7),-1,-1,0,0);
        Check(twin.ExternalFlat && twin.Halt != null, "Separate buy flattened short while strategy remained short");
        twin.Reconcile(Now.AddSeconds(8),0,0,0,0);
        Check(twin.Block != null, "No automatic restart after manual execution");
        twin.Leave();
        var unknown = new ExecutionGuard(book,"shared");
        unknown.Reconcile(Now,1,1,1,1);
        unknown.Reconcile(Now.AddSeconds(1),1,1,0,0);
        unknown.Reconcile(Now.AddSeconds(3),1,1,0,0);
        Check(unknown.Halt != null && !unknown.ExternalFlat, "Ambiguous net mismatch keeps held protection");
        var partial = new ExecutionGuard(book,"partial");
        partial.Reconcile(Now,2,2,2,2);
        partial.ManualExecution(-1,Now);
        partial.Reconcile(Now,2,2,1,1);
        partial.Reconcile(Now.AddSeconds(2),2,2,1,1);
        Check(!partial.ExternalFlat && partial.Halt != null, "Partial close is never inferred flat");
    }

    static void Orders()
    {
        var g = new ExecutionGuard(new ExecutionBook(),"orders");
        var owner = new MirrorSourceIdentity { Profile="Paper", Account="A", Workspace="Test", StrategyId="19", ChartId=1 };
        var sibling = new MirrorSourceIdentity { Profile="Paper", Account="A", Workspace="Test", StrategyId="19", ChartId=2 };
        Check(ExecutionGuard.SameExit(owner,owner,2,2,1,1,2,2), "Replacement from same strategy");
        Check(!ExecutionGuard.SameExit(owner,sibling,2,2,1,1,2,2), "Sibling cannot replace another chart's stop");
        Check(!ExecutionGuard.SameExit(owner,owner,2,2,1,1,2,1) &&
            !ExecutionGuard.SameExit(owner,owner,2,3,1,1,2,2) &&
            !ExecutionGuard.SameExit(owner,null,2,2,1,1,2,2), "Incomplete or unowned replacement");
        g.Protection(Now,true,true,false);
        g.Protection(Now.AddSeconds(1),false,false,false);
        g.Protection(Now.AddSeconds(3),false,false,false);
        Check(g.Halt == null, "Normal bracket handoff");
        g.Protection(Now.AddSeconds(4),true,true,false);
        g.Protection(Now.AddSeconds(6),false,true,false);
        Check(g.Halt != null, "Missing replacement latches");
        var rms = new ExecutionGuard(new ExecutionBook(),"rms");
        rms.Protection(Now,false,false,true);
        Check(rms.Halt != null, "RMS rejection latches");
        Check(!ExecutionGuard.Restricted(Bar.Date.AddHours(15).AddMinutes(43)) &&
            ExecutionGuard.Restricted(Bar.Date.AddHours(15).AddMinutes(44)) &&
            ExecutionGuard.Restricted(Bar.Date.AddHours(16).AddMinutes(59)) &&
            !ExecutionGuard.Restricted(Bar.Date.AddHours(17)), "Chicago cutoff boundaries");

        var orders = new List<TwinOrder> {
            new TwinOrder("BO-S",null,"SellShort","stop",25907.5,1),
            new TwinOrder("BO-L",null,"Buy","stop",26717,1)
        };
        TwinOrderRouting.Guard(orders,0,null,true,(buy,price) => buy,false);
        var entries = TwinOrderRouting.Active(orders,0,null);
        var plan = TwinProtectionPlan.ForPendingEntries(new TwinCore { AtrU=100, StpL=25907.5 },entries);
        Check(entries.Count == 1 && entries[0].Name == "BO-L" && plan.SwingStops.Count == 1 &&
            plan.SwingStops[0].Entry == "BO-L", "No conditional bracket for blocked side");
        TwinOrderRouting.Guard(orders,0,null,false,null,false);
        Check(orders.Count == 0, "Quote fault removes pending entry");
        orders.Add(new TwinOrder("BO-SS","BO-S","BuyToCover","stop",26717,1));
        TwinOrderRouting.Guard(orders,-1,"BO",false,null,false);
        Check(TwinOrderRouting.Active(orders,-1,"BO")[0].Name == "BO-SS", "Quote fault keeps actual short protection");
        TwinOrderRouting.Guard(orders,-1,"BO",false,null,true);
        var close = TwinOrderRouting.Active(orders,-1,"BO");
        Check(close.Count == 1 && close[0].Name == "BO-SX", "Single early exit instead of renewing bracket at cutoff");
    }

    static void Main()
    {
        Mapping();
        Prices();
        Positions();
        Orders();
        Console.WriteLine(count + " offline execution checks passed.");
    }
}
