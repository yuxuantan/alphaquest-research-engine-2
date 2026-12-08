using System;
using System.Linq;
using AlphaQuest.Mirroring;

internal static partial class Program
{
    // Installed Paper Trader replaces an amended priced entry with a new
    // physical ID. Its old cancellation can precede the replacement's ack.
    private static void AuthoredReplacementChecks()
    {
        foreach (var kind in new[] { MirrorKind.Limit, MirrorKind.Stop, MirrorKind.StopLimit })
        foreach (bool fixedOne in new[] { true, false })
        foreach (bool cancellationFirst in new[] { true, false })
        {
            var f = new Fixture();
            f.Engine.Configure(f.Route.Key, fixedOne ? FixedSize(1) : new CorrectionPolicy {
                QuantityMode = MirrorQuantityMode.Multiplier, MultiplierThousandths = 500 });
            var order = ReplacementEntry(kind);
            f.Engine.CommitFrame(order.Instance, new[] { order }, Now);
            var first = Leader(order); first.PhysicalFingerprint = "original-native-generation";
            f.Engine.ObserveLeader(first);
            var placed = f.Dispatch().Single();
            Check(placed.Order.Quantity == (fixedOne ? 1 : 2), "Original pending entry uses its independently specified size");
            f.Acknowledge(placed, "follower-original");
            var revised = ReplacementRevision(order);
            f.Engine.CommitFrame(order.Instance, new[] { revised }, Now.AddSeconds(3));
            var cancelled = Leader(order, 0, 2); cancelled.State = MirrorState.Cancelled;
            cancelled.PhysicalFingerprint = first.PhysicalFingerprint; cancelled.AtUtc = Now.AddSeconds(4);
            if (cancellationFirst)
            {
                f.Engine.ObserveLeader(cancelled);
                Check(!f.Route.Trades[order.TradeKey].External && f.Route.Tickets[order.Key].PendingLeaderCancellation &&
                    f.Dispatch(Now.AddSeconds(4)).Length == 0,
                    "An old-generation cancellation waits without changing followers before replacement acknowledgement");
                var replayed = new MirrorEngine(f.Journal, false).Routes.Single();
                Check(replayed.Tickets[order.Key].PendingLeaderCancellation && !replayed.Trades[order.TradeKey].External,
                    "The bounded cancellation wait survives durable replay");
            }
            var accepted = Leader(revised, 0, 3); accepted.BrokerKey = "replacement-native-id";
            accepted.PhysicalFingerprint = "replacement-native-generation"; accepted.AtUtc = Now.AddSeconds(5);
            f.Engine.ObserveLeader(accepted);
            if (!cancellationFirst) f.Engine.ObserveLeader(cancelled);
            var ticket = f.Route.Tickets[order.Key];
            Check(!f.Route.Trades[order.TradeKey].External && !ticket.PendingLeaderCancellation &&
                ticket.LeaderKey == accepted.BrokerKey && ticket.LeaderAccepted.SameTerms(revised),
                "Both delivery orders bind the actual acknowledged replacement without manufacturing intervention");
            Check(f.Route.Trades[order.TradeKey].SizeDenominator == (fixedOne ? 4 : 1000),
                "Replacing a pending source order preserves its first accepted sizing denominator");
            var change = f.Dispatch(Now.AddSeconds(5)).Single();
            Check(change.Action == (fixedOne ? MirrorAction.Cancel : MirrorAction.Modify) &&
                change.Order.Quantity == 1 && (fixedOne || change.Order.SameTerms(WithQuantity(revised, 1))),
                "Acknowledged leader two maps to cancel fixed-one, or amend half-size to one; never place zero");
        }
        foreach (bool revisedIntent in new[] { false, true })
        {
            var f = new Fixture(); var order = ReplacementEntry(MirrorKind.Limit);
            f.Engine.CommitFrame(order.Instance, new[] { order }, Now); f.Engine.ObserveLeader(Leader(order));
            f.Acknowledge(f.Dispatch().Single(), "untouched-follower");
            if (revisedIntent) f.Engine.CommitFrame(order.Instance, new[] { ReplacementRevision(order) }, Now.AddSeconds(3));
            var cancelled = Leader(order, 0, 2); cancelled.State = MirrorState.Cancelled; cancelled.AtUtc = Now.AddSeconds(4);
            f.Engine.ObserveLeader(cancelled);
            Check(f.Dispatch(Now.AddSeconds(4)).Length == 0, "A cancellation alone never cancels the follower's pending order");
            if (revisedIntent)
                Check(f.Route.Tickets[order.Key].PendingLeaderCancellation, "An unconfirmed revised slot waits for evidence only");
            else Check(f.Route.Trades[order.TradeKey].External, "A manual cancellation with unchanged strategy intent is external");
            if (revisedIntent)
            {
                var newer = ReplacementRevision(order); newer.Revision = 3; ++newer.LimitTicks;
                f.Engine.CommitFrame(order.Instance, new[] { newer }, Now.AddSeconds(13));
            }
            var restored = new MirrorEngine(f.Journal, false); restored.Tick(Now.AddSeconds(15)); f.Journal.Flush();
            Check(restored.Routes.Single().Trades[order.TradeKey].External &&
                !restored.Routes.Single().Tickets[order.Key].PendingLeaderCancellation &&
                restored.Ready(Now.AddSeconds(15), 10).Length == 0,
                "New strategy intent cannot extend the persisted cancellation deadline or touch the follower without an ack");
        }
    }

    private static MirrorOrder ReplacementEntry(MirrorKind kind)
    {
        var order = Order(); order.Kind = kind;
        order.StopTicks = kind == MirrorKind.Limit ? 0 : 108000;
        order.LimitTicks = kind == MirrorKind.Stop ? 0 : 108001;
        return order;
    }
    private static MirrorOrder ReplacementRevision(MirrorOrder order)
    {
        var revised = order.Copy(); revised.Revision = 2; revised.Quantity = 2;
        if (revised.StopTicks != 0) ++revised.StopTicks;
        if (revised.LimitTicks != 0) ++revised.LimitTicks;
        return revised;
    }
    private static MirrorOrder WithQuantity(MirrorOrder order, int quantity)
    { var copy = order.Copy(); copy.Quantity = quantity; return copy; }
}
