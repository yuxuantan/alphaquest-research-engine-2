using System;
using System.Linq;
using AlphaQuest.Mirroring;

internal static partial class Program
{
    private static MirrorObservation SourceOco(MirrorOrder order, int filled, long sequence)
    {
        var value = Leader(order, filled, sequence);
        value.PhysicalFingerprint = "source-generation:" + value.BrokerKey;
        value.GroupKey = "observed-source-oco";
        if (filled > 0) value.AverageTicks = order.Kind == MirrorKind.Limit ? order.LimitTicks :
            order.Kind == MirrorKind.Stop ? order.StopTicks : 108081;
        return value;
    }

    private static Fixture NamedSourceBracket(int followerSize, out MirrorOrder entry, out MirrorOrder stop,
        out MirrorOrder target, out MirrorCommand[] legs)
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, followerSize == 1 ? FixedSize(1) :
            new CorrectionPolicy { QuantityMode = MirrorQuantityMode.Multiplier, MultiplierThousandths = 500 });
        entry = Order(); SizedEntry(f, entry, followerSize);
        stop = Order("Named SL", side: -1); stop.Exit = true; stop.Kind = MirrorKind.Stop; stop.StopTicks = 108000;
        target = Order("Named TP", side: -1); target.Exit = true; target.Kind = MirrorKind.Limit; target.LimitTicks = 108100;
        // The strategy exposes no logical OCO field. The platform's actual
        // working acknowledgements supply physical OCO membership instead.
        f.Engine.CommitFrame(entry.Instance, new[] { entry, stop, target }, Now.AddSeconds(2));
        f.Engine.ObserveLeader(SourceOco(stop, 0, 3));
        f.Engine.ObserveLeader(SourceOco(target, 0, 4));
        legs = f.Dispatch().ToArray();
        Check(legs.Length == 2 && legs.All(c => c.Order.Quantity == followerSize),
            "Both independent named follower exits are working before any source target execution");
        foreach (var leg in legs) f.Acknowledge(leg, "f-" + leg.Order.Name);
        return f;
    }

    private static void SourceOcoReductionChecks()
    {
        foreach (int size in new[] { 1, 2 })
        {
            MirrorOrder entry, stop, target; MirrorCommand[] legs;
            var f = NamedSourceBracket(size, out entry, out stop, out target, out legs);
            f.Engine.ObserveLeader(SourceOco(target, 4, 5));
            // The real SDK can coalesce the target's 3 + 1 executions while
            // retaining the stop's intermediate reduced quantity of one.
            var smaller = stop.Copy(); smaller.Quantity = 1;
            f.Engine.ObserveLeader(SourceOco(smaller, 0, 6));
            Check(!f.Route.Trades[entry.TradeKey].External,
                "Owned full target fills prove the intermediate sibling reduction even without a logical OCO group");
            var cancellation = SourceOco(smaller, 0, 7); cancellation.State = MirrorState.Cancelled;
            f.Engine.ObserveLeader(cancellation);
            f.Dispatch(Now.AddSeconds(8));
            Check(!f.Route.Trades[entry.TradeKey].External && !f.Route.Tickets[stop.Key].PendingLeaderCancellation,
                "The confirmed physical peer execution resolves the reduced sibling cancellation");
        }
        foreach (int size in new[] { 1, 2 })
        {
            MirrorOrder entry, stop, target; MirrorCommand[] legs;
            var f = NamedSourceBracket(size, out entry, out stop, out target, out legs);
            f.Engine.ObserveLeader(SourceOco(target, 2, 5));
            if (size == 2)
            {
                var copied = legs.Single(c => c.Order.Key == target.Key);
                f.Engine.ObserveFollower(f.Route.Key, target.Key, new MirrorObservation {
                    BrokerKey = "f-" + target.Name, Terms = copied.Order.Copy(), Filled = 1,
                    State = MirrorState.Working, Sequence = 6, AtUtc = Now.AddSeconds(6), AverageTicks = 108100 });
            }
            var smaller = stop.Copy(); smaller.Quantity = 2;
            f.Engine.ObserveLeader(SourceOco(smaller, 0, 7));
            Check(!f.Route.Trades[entry.TradeKey].External, "A mapped peer's partial fills prove the source's size reduction");
            var commands = f.Dispatch(Now.AddSeconds(8));
            Check(size == 1 ? commands.Length == 0 : commands.Length == 1 && commands[0].Action == MirrorAction.Modify &&
                commands[0].Order.Key == stop.Key && commands[0].Order.Quantity == 1,
                "A full-position follower stop covers its actual remaining allocation rather than flooring the reduced source size");
            var replayed = new MirrorEngine(f.Journal, false).Routes.Single();
            Check(!replayed.Trades[entry.TradeKey].External && replayed.Tickets[stop.Key].LeaderAccepted.Quantity == 2,
                "The accepted source reduction survives durable replay");
            var ticket = replayed.Tickets[stop.Key];
            Check(ticket.LeaderAuthored.Quantity == 4 && ticket.LeaderOcoWatermarks["leader-trade1-Named SL"] == 2,
                "Replay retains the authored four and separately records the consumed physical peer-fill credit");
            var typed = MirrorBinary.Read(MirrorBinary.Write(new long[] { 1 }, new[] {
                new MirrorRecord { Version = 1, Sequence = 1, Route = replayed } })).Records.Single().Route.Tickets[stop.Key];
            Check(typed.LeaderAuthored.Quantity == 4 && typed.LeaderAccepted.Quantity == 2 &&
                typed.LeaderOcoWatermarks["leader-trade1-Named SL"] == 2,
                "Typed persistence preserves both actual and authored source quantities without granting fresh OCO credit");
            var unexplained = smaller.Copy(); unexplained.Quantity = 1;
            f.Engine.ObserveLeader(SourceOco(unexplained, 0, 9));
            Check(f.Route.Trades[entry.TradeKey].External,
                "The same peer fill credit cannot authorize a subsequent manual size reduction");
        }
        foreach (string mutation in new[] { "price", "OCO group", "fingerprint", "missing peer fill" })
        {
            MirrorOrder entry, stop, target; MirrorCommand[] legs;
            var f = NamedSourceBracket(1, out entry, out stop, out target, out legs);
            if (mutation != "missing peer fill") f.Engine.ObserveLeader(SourceOco(target, 2, 5));
            var smaller = stop.Copy(); smaller.Quantity = 2;
            var changed = SourceOco(smaller, 0, 6);
            if (mutation == "price") ++changed.Terms.StopTicks;
            if (mutation == "OCO group") changed.GroupKey = "unrelated-oco";
            if (mutation == "fingerprint") changed.PhysicalFingerprint = "reused-local-id";
            Check(f.Engine.AwaitingLeaderReduction(changed) == (mutation == "missing peer fill"),
                "Only an otherwise identical retained OCO reduction may wait for a peer's pending fill notification");
            f.Engine.ObserveLeader(changed);
            Check(f.Route.Trades[entry.TradeKey].External && f.Dispatch(Now.AddSeconds(8)).Length == 0,
                "A source " + mutation + " cannot borrow quantity-only OCO proof to change followers");
        }
        {
            MirrorOrder entry, stop, target; MirrorCommand[] legs;
            var f = NamedSourceBracket(1, out entry, out stop, out target, out legs);
            f.Engine.ObserveLeader(SourceOco(target, 2, 5));
            var reduced = stop.Copy(); reduced.Quantity = 2;
            f.Engine.ObserveLeader(SourceOco(reduced, 0, 6));
            Check(f.Dispatch(Now.AddSeconds(7)).Length == 0, "A held one-contract follower retains its full stop after source partial fills");
            var amended = stop.Copy(); amended.Revision = 2; ++amended.StopTicks;
            f.Engine.CommitFrame(entry.Instance, new[] { entry, amended, target }, Now.AddSeconds(8));
            var actual = amended.Copy(); actual.Quantity = 2;
            f.Engine.ObserveLeader(SourceOco(actual, 0, 9));
            Check(!f.Route.Trades[entry.TradeKey].External,
                "An actual price acknowledgement can retain the already-proven broker-reduced quantity");
            var change = f.Dispatch(Now.AddSeconds(10)).Single();
            Check(change.Action == MirrorAction.Modify && change.Order.Key == stop.Key &&
                change.Order.Quantity == 1 && change.Order.StopTicks == amended.StopTicks,
                "The authored price change reaches the follower at its actual remaining size");
            Check(f.Route.Tickets[stop.Key].LeaderOcoWatermarks["leader-trade1-Named SL"] == 2,
                "A price-only acknowledgement cannot reset or manufacture source OCO fill credit");
        }
        {
            MirrorOrder entry, stop, target; MirrorCommand[] legs;
            var f = NamedSourceBracket(1, out entry, out stop, out target, out legs);
            f.Engine.ObserveLeader(SourceOco(target, 2, 5));
            var remaining = stop.Copy(); remaining.Quantity = 2;
            f.Engine.ObserveLeader(SourceOco(remaining, 0, 6));
            // The strategy now specifies the already-accepted remaining size.
            // No new SDK change is necessary to reaffirm identical terms.
            remaining.Revision = 2;
            f.Engine.CommitFrame(entry.Instance, new[] { entry, remaining, target }, Now.AddSeconds(7));
            f.Engine.ObserveLeader(SourceOco(target, 3, 8));
            var next = remaining.Copy(); next.Quantity = 1;
            f.Engine.ObserveLeader(SourceOco(next, 0, 9));
            Check(!f.Route.Trades[entry.TradeKey].External && f.Route.Tickets[stop.Key].LeaderAuthored.Quantity == 2 &&
                f.Dispatch(Now.AddSeconds(10)).Length == 0,
                "A further proven reduction retains the latest reaffirmed strategy size and the held follower's full stop");
        }
        {
            var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(3));
            var entry = Order(); SizedEntry(f, entry, 3);
            var stop = Order("Partial SL", side: -1, quantity: 2); stop.Exit = true;
            stop.Kind = MirrorKind.Stop; stop.StopTicks = 108000;
            var target = Order("Partial TP", side: -1, quantity: 2); target.Exit = true;
            target.Kind = MirrorKind.Limit; target.LimitTicks = 108100;
            f.Engine.CommitFrame(entry.Instance, new[] { entry, stop, target }, Now.AddSeconds(2));
            f.Engine.ObserveLeader(SourceOco(target, 0, 3)); f.Engine.ObserveLeader(SourceOco(stop, 0, 4));
            var paired = f.Dispatch().ToArray();
            Check(paired.Length == 2 && paired.All(c => c.Order.Quantity == 1),
                "Named physical OCO alternatives share one partial-tranche sizing boundary");
            foreach (var command in paired) f.Acknowledge(command, "partial-" + command.Order.Name);
            f.Engine.ObserveLeader(SourceOco(target, 2, 5));
            var cancellation = SourceOco(stop, 0, 6); cancellation.State = MirrorState.Cancelled;
            f.Engine.ObserveLeader(cancellation); f.Dispatch(Now.AddSeconds(7));
            Check(!f.Route.Trades[entry.TradeKey].External && !f.Route.Tickets[stop.Key].PendingLeaderCancellation &&
                f.Route.Trades[entry.TradeKey].LeaderNet == 2,
                "The completed physical OCO tranche explains its cancellation without requiring the entire parent trade to be flat");
        }
    }
}
