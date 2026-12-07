using System;
using System.Linq;
using AlphaQuest.Mirroring;

internal static partial class Program
{
    // Installed Paper Trader exposed a cancelled, never-filled attempt keeping
    // its old denominator when the strategy subsequently submitted a new entry.
    private static void CancelledEpisodeChecks()
    {
        var f = new Fixture();
        f.Engine.Configure(f.Route.Key, FixedSize(1));
        var entry = ReplacementEntry(MirrorKind.Limit); entry.Trade = "1";
        f.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
        var accepted = Leader(entry); accepted.PhysicalFingerprint = "source-generation";
        f.Engine.ObserveLeader(accepted);
        f.Acknowledge(f.Dispatch().Single(), "cancelled-copy");
        f.Engine.CommitFrame(entry.Instance, new MirrorOrder[0], Now.AddSeconds(3));
        var cancelled = Leader(entry, 0, 2); cancelled.State = MirrorState.Cancelled;
        cancelled.PhysicalFingerprint = accepted.PhysicalFingerprint;
        f.Engine.ObserveLeader(cancelled);
        var cancel = f.Dispatch(Now.AddSeconds(4)).Single();
        Check(cancel.Action == MirrorAction.Cancel, "Authored withdrawal cancels only the existing follower entry");
        f.Acknowledge(cancel, "cancelled-copy", 0, MirrorState.Cancelled, 2);
        Check(f.Dispatch(Now.AddSeconds(5)).Length == 0 &&
            f.Route.Trades[entry.TradeKey].LeaderNet == 0 &&
            f.Route.Trades[entry.TradeKey].FollowerNet == 0,
            "Cancelled unfilled attempt leaves no order command or attributed exposure");
        Check(f.Engine.ConfirmWithdrawnUnfilledSources((key, fingerprint, state, filled) => false, Now.AddSeconds(6)) == 0 &&
            f.Engine.CurrentEpisode(entry.Instance) == 1,
            "Missing current broker proof cannot release a retained sizing episode");
        Check(f.Engine.ConfirmWithdrawnUnfilledSources((key, fingerprint, state, filled) =>
            key == accepted.BrokerKey && fingerprint == accepted.PhysicalFingerprint &&
            state == MirrorState.Cancelled && filled == 0, Now.AddSeconds(7)) == 1,
            "Exact cancellation proof settles the withdrawn source episode without inventing a fill");
        Check(f.Engine.CurrentEpisode(entry.Instance) == 2,
            "A fully withdrawn unfilled attempt must not carry its old sizing denominator into the next opportunity");
        var replayed = new MirrorEngine(f.Journal, false);
        Check(replayed.CurrentEpisode(entry.Instance) == 2 &&
            replayed.Routes.Single().Trades[entry.TradeKey].SizeDenominator == 4,
            "Durable settlement advances identity without rewriting the original sizing ratio");
        var next = ReplacementEntry(MirrorKind.Limit); next.Trade = "2"; next.Quantity = 2;
        f.Engine.CommitFrame(next.Instance, new[] { next }, Now.AddSeconds(8));
        var nextAccepted = Leader(next); nextAccepted.PhysicalFingerprint = "next-source-generation";
        f.Engine.ObserveLeader(nextAccepted);
        Check(f.Dispatch(Now.AddSeconds(9)).Single().Order.Quantity == 1 &&
            f.Route.Trades[next.TradeKey].SizeDenominator == 2,
            "A genuinely new two-contract opportunity captures Fixed 1 with a fresh denominator of two");
        CancelledReplacementGenerations();
        CancelledAlternativeEntries();
        CancelledFollowerIsolation();
        CancelledEpisodeLateFills();
        ManualCancellationDoesNotSettle();
    }

    private static Fixture CancelledAttempt(out MirrorOrder entry)
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(1));
        entry = ReplacementEntry(MirrorKind.Limit); entry.Trade = "1";
        f.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
        var leader = Leader(entry); leader.PhysicalFingerprint = "source-generation";
        f.Engine.ObserveLeader(leader); f.Acknowledge(f.Dispatch().Single(), "cancelled-copy");
        f.Engine.CommitFrame(entry.Instance, new MirrorOrder[0], Now.AddSeconds(3));
        leader = Leader(entry, 0, 2); leader.State = MirrorState.Cancelled; leader.PhysicalFingerprint = "source-generation";
        f.Engine.ObserveLeader(leader);
        f.Acknowledge(f.Dispatch(Now.AddSeconds(4)).Single(), "cancelled-copy", 0, MirrorState.Cancelled, 2);
        f.Dispatch(Now.AddSeconds(5));
        return f;
    }

    private static void CancelledReplacementGenerations()
    {
        var f = new Fixture(); f.Engine.Configure(f.Route.Key, FixedSize(1));
        var entry = ReplacementEntry(MirrorKind.Limit); entry.Trade = "1";
        f.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
        var leader = Leader(entry); leader.PhysicalFingerprint = "original-generation";
        f.Engine.ObserveLeader(leader); f.Acknowledge(f.Dispatch().Single(), "replaced-copy");
        var revised = ReplacementRevision(entry);
        f.Engine.CommitFrame(entry.Instance, new[] { revised }, Now.AddSeconds(3));
        leader = Leader(entry, 0, 2); leader.State = MirrorState.Cancelled; leader.PhysicalFingerprint = "original-generation";
        f.Engine.ObserveLeader(leader);
        var replacement = Leader(revised, 0, 3); replacement.BrokerKey = "replacement";
        replacement.PhysicalFingerprint = "replacement-generation";
        f.Engine.ObserveLeader(replacement);
        f.Acknowledge(f.Dispatch(Now.AddSeconds(4)).Single(), "replaced-copy", 0, MirrorState.Cancelled, 2);
        f.Engine.CommitFrame(entry.Instance, new MirrorOrder[0], Now.AddSeconds(5));
        replacement.State = MirrorState.Cancelled; replacement.Sequence = 4; f.Engine.ObserveLeader(replacement);
        f.Dispatch(Now.AddSeconds(6));
        Check(f.Engine.WithdrawnUnfilledSourceKeys().Count == 2,
            "Cancellation settlement retains both physical source generations after amendment");
        Check(f.Engine.ConfirmWithdrawnUnfilledSources((key, fingerprint, state, fill) => key == "replacement", Now.AddSeconds(7)) == 0,
            "A final current generation cannot hide an unproved retired generation");
        Check(f.Engine.ConfirmWithdrawnUnfilledSources((key, fingerprint, state, fill) =>
            key == replacement.BrokerKey && fingerprint == replacement.PhysicalFingerprint ||
            key == leader.BrokerKey && fingerprint == leader.PhysicalFingerprint, Now.AddSeconds(8)) == 1 &&
            f.Engine.CurrentEpisode(entry.Instance) == 2,
            "All exact cancelled generation proofs settle the original frozen-size attempt");
        leader.Filled = 4; leader.State = MirrorState.Filled; leader.Sequence = 5; leader.AtUtc = Now.AddSeconds(9);
        f.Engine.ObserveLeader(leader);
        Check(f.Route.Paused && f.Route.Trades[entry.TradeKey].External &&
            f.Route.Trades[entry.TradeKey].LeaderNet == 4 && !f.Route.Trades[entry.TradeKey].Terminal &&
            f.Dispatch(Now.AddSeconds(10)).Length == 0,
            "A retired generation's late fill remains owned, reopens source exposure and requires review without a duplicate entry");
    }

    private static void CancelledAlternativeEntries()
    {
        var f = new Fixture(); var buy = ReplacementEntry(MirrorKind.Stop); buy.Trade = "1";
        var sell = buy.Copy(); sell.Name = "Short"; sell.Side = -1;
        f.Engine.CommitFrame(buy.Instance, new[] { buy, sell }, Now);
        var longAck = Leader(buy); longAck.PhysicalFingerprint = "long-generation";
        var shortAck = Leader(sell); shortAck.PhysicalFingerprint = "short-generation";
        f.Engine.ObserveLeader(longAck); f.Engine.ObserveLeader(shortAck);
        foreach (var placed in f.Dispatch()) f.Acknowledge(placed, "copy-" + placed.Order.Name);
        f.Engine.CommitFrame(buy.Instance, new[] { sell }, Now.AddSeconds(2));
        longAck.State = MirrorState.Cancelled; longAck.Sequence = 2; f.Engine.ObserveLeader(longAck);
        foreach (var cancel in f.Dispatch(Now.AddSeconds(3))) f.Acknowledge(cancel, "copy-" + cancel.Order.Name, 0, MirrorState.Cancelled, 2);
        Check(f.Engine.ConfirmWithdrawnUnfilledSources((key, fingerprint, state, fill) => true, Now.AddSeconds(4)) == 0,
            "Withdrawing one alternative cannot end the still-working opposing source opportunity");
        f.Engine.CommitFrame(buy.Instance, new MirrorOrder[0], Now.AddSeconds(5));
        shortAck.State = MirrorState.Cancelled; shortAck.Sequence = 2; f.Engine.ObserveLeader(shortAck);
        foreach (var cancel in f.Dispatch(Now.AddSeconds(6))) f.Acknowledge(cancel, "copy-" + cancel.Order.Name, 0, MirrorState.Cancelled, 2);
        Check(f.Engine.ConfirmWithdrawnUnfilledSources((key, fingerprint, state, fill) =>
            key == longAck.BrokerKey && fingerprint == longAck.PhysicalFingerprint ||
            key == shortAck.BrokerKey && fingerprint == shortAck.PhysicalFingerprint, Now.AddSeconds(7)) == 1,
            "The complete withdrawn alternative set ends one unfilled source episode");
    }

    private static void CancelledFollowerIsolation()
    {
        var f = new Fixture(); var other = f.Engine.Register("VWAP", "Paper|Other", FixedSize(1));
        var entry = ReplacementEntry(MirrorKind.Limit); entry.Trade = "1";
        f.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
        var accepted = Leader(entry); accepted.PhysicalFingerprint = "shared-source-generation";
        f.Engine.ObserveLeader(accepted);
        foreach (var command in f.Dispatch()) f.Acknowledge(command, "copy-" + command.Route);
        f.Engine.RouteConnection(other.Key, false);
        f.Engine.CommitFrame(entry.Instance, new MirrorOrder[0], Now.AddSeconds(2));
        accepted.State = MirrorState.Cancelled; accepted.Sequence = 2; f.Engine.ObserveLeader(accepted);
        Check(f.Engine.ConfirmWithdrawnUnfilledSources((key, fingerprint, state, fill) =>
            key == accepted.BrokerKey && fingerprint == accepted.PhysicalFingerprint, Now.AddSeconds(3)) == 1 &&
            f.Engine.CurrentEpisode(entry.Instance) == 2,
            "An isolated follower cannot hold the proved source cancellation and healthy follower's future sizing hostage");
        Check(other.Disconnected && other.Trades[entry.TradeKey].Terminal &&
            other.Tickets[entry.Key].FollowerKey != null && other.Tickets[entry.Key].FollowerState == MirrorState.Working,
            "Source settlement preserves the disconnected follower's actual working order and isolation for reconciliation");
    }

    private static void CancelledEpisodeLateFills()
    {
        foreach (bool source in new[] { true, false })
        {
            MirrorOrder entry; var f = CancelledAttempt(out entry);
            f.Engine.ConfirmWithdrawnUnfilledSources((key, fingerprint, state, fill) => true, Now.AddSeconds(6));
            if (source)
            {
                var late = Leader(entry, 4, 3); late.PhysicalFingerprint = "source-generation";
                f.Engine.ObserveLeader(late);
            }
            else
            {
                var ticket = f.Route.Tickets[entry.Key];
                f.Engine.ObserveFollower(f.Route.Key, entry.Key, new MirrorObservation {
                    BrokerKey = ticket.FollowerKey, Terms = ticket.Accepted.Copy(), Filled = 1,
                    State = MirrorState.Filled, Sequence = 3, AtUtc = Now.AddSeconds(7), AverageTicks = 108081 });
            }
            var trade = f.Route.Trades[entry.TradeKey];
            Check(f.Route.Paused && trade.External && trade.LeaderNet == (source ? 4 : 0) &&
                trade.FollowerNet == (source ? 0 : 1) && trade.Terminal == !source &&
                f.Dispatch(Now.AddSeconds(8)).Length == 0,
                "A late " + (source ? "source" : "follower") + " fill retains real ownership and isolates copying without fabricating a correction");
        }
    }

    private static void ManualCancellationDoesNotSettle()
    {
        var f = new Fixture(); var entry = ReplacementEntry(MirrorKind.Limit); entry.Trade = "1";
        f.Engine.CommitFrame(entry.Instance, new[] { entry }, Now);
        var leader = Leader(entry); leader.PhysicalFingerprint = "manual-cancel-generation";
        f.Engine.ObserveLeader(leader); f.Acknowledge(f.Dispatch().Single(), "untouched-copy");
        leader.State = MirrorState.Cancelled; leader.Sequence = 2; f.Engine.ObserveLeader(leader);
        Check(f.Engine.ConfirmWithdrawnUnfilledSources((key, fingerprint, state, fill) => true, Now.AddSeconds(3)) == 0 &&
            !f.Route.Trades[entry.TradeKey].Terminal && f.Route.Trades[entry.TradeKey].External &&
            f.Dispatch(Now.AddSeconds(4)).Length == 0 && f.Route.Tickets[entry.Key].FollowerState == MirrorState.Working,
            "A manual primary cancellation cannot settle source intent or cancel its follower");
    }
}
