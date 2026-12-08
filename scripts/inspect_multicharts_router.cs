// Reads a captured journal and, optionally, its adjacent saved order history.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Runtime.Serialization;
using AlphaQuest.Mirroring;

[DataContract]
internal sealed class RouterAuditExport
{
    [DataMember] public int Format = 1;
    [DataMember] public string SourceSha256;
    [DataMember] public MirrorAuditSnapshot State;
}

[DataContract]
internal sealed class ArchivedOrderExport
{
    [DataMember] public string JournalSha256;
    [DataMember] public long TailSequence;
    [DataMember] public string Side;
    [DataMember] public string PhysicalKey;
    [DataMember] public string Fingerprint;
    [DataMember] public MirrorRoute[] Owners;
}

[DataContract]
internal sealed class RetiredTrade
{
    [DataMember] public long Sequence;
    [DataMember] public MirrorRoute Owner;
}

[DataContract]
internal sealed class RetirementExport
{
    [DataMember] public string StartSha256, EndSha256;
    [DataMember] public long StartSequence, EndSequence;
    [DataMember] public List<RetiredTrade> Retirements = new List<RetiredTrade>();
}

[DataContract]
internal sealed class RouteConnectionChange
{
    [DataMember] public string Route, Reason;
    [DataMember] public long Sequence;
    [DataMember] public bool Disconnected;
}

[DataContract]
internal sealed class ConnectionExport
{
    [DataMember] public string StartSha256, EndSha256;
    [DataMember] public long StartSequence, EndSequence;
    [DataMember] public List<RouteConnectionChange> Changes = new List<RouteConnectionChange>();
}

[DataContract]
internal sealed class CommandWindowExport
{
    [DataMember] public string StartSha256, EndSha256;
    [DataMember] public long StartSequence, EndSequence;
    [DataMember] public List<long> CommandSequences = new List<long>();
}

internal static class InspectMultichartsRouter
{
    private static string Hash(string path)
    { using (var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) using (var hash = SHA256.Create()) return BitConverter.ToString(hash.ComputeHash(file)).Replace("-", "").ToLowerInvariant(); }

    private static void RequirePrefix(string first, string last)
    {
        using (var start = File.OpenRead(first))
        using (var end = File.OpenRead(last))
        {
            byte[] left = new byte[65536], right = new byte[left.Length];
            int count;
            while ((count = start.Read(left, 0, left.Length)) > 0)
            {
                for (int offset = 0; offset < count;)
                {
                    int got = end.Read(right, offset, count - offset);
                    if (got == 0) throw new EndOfStreamException("End capture precedes start capture.");
                    offset += got;
                }
                for (int i = 0; i < count; ++i)
                    if (left[i] != right[i]) throw new IOException("Start capture must be an exact prefix of end capture.");
            }
        }
    }

    private static RetirementExport ReadRetirements(string first, string last, string endHash)
    {
        var result = new RetirementExport { StartSha256 = Hash(first), EndSha256 = endHash };
        RequirePrefix(first, last);
        result.StartSequence = MirrorJournal.ReadSnapshot(first).TailSequence;
        var routes = new Dictionary<string, MirrorRoute>();
        var commands = new Dictionary<string, MirrorCommand>();
        foreach (var pair in MirrorJournal.ReadCapturedRecords(last))
        {
            result.EndSequence = pair.Key;
            var record = pair.Value;
            if (pair.Key > result.StartSequence && record.RemovedTrades != null && record.RemovedTrades.Length > 0)
            {
                if (!record.Delta || record.Route == null) throw new IOException("Invalid trade retirement delta.");
                var route = routes[record.Route.Key];
                var removed = new HashSet<string>(record.RemovedTickets ?? new string[0]);
                foreach (string key in record.RemovedTrades)
                {
                    var trade = route.Trades[key];
                    if (!trade.Terminal || trade.FollowerNet != 0 || trade.AwaitingJoin) throw new IOException("Unsettled retirement: " + key);
                    var owner = MirrorReplay.Header(route);
                    owner.Trades.Add(key, trade.Copy());
                    foreach (var ticket in route.Tickets.Where(t => t.Value.Desired.TradeKey == key))
                    {
                        if (!removed.Remove(ticket.Key)) throw new IOException("Incomplete ticket retirement.");
                        owner.Tickets.Add(ticket.Key, ticket.Value.Copy());
                    }
                    result.Retirements.Add(new RetiredTrade { Sequence = pair.Key, Owner = owner });
                }
                if (removed.Count != 0) throw new IOException("Removal also references an unrelated ticket.");
            }
            MirrorReplay.Apply(record, routes, commands);
        }
        if (Hash(first) != result.StartSha256) throw new IOException("Start capture changed during review.");
        return result;
    }

    // A connected endpoint on both sides of a native cycle does not prove
    // that running routes observed the gap. Inspect the durable transitions.
    private static ConnectionExport ReadConnections(string first, string last, string endHash)
    {
        RequirePrefix(first, last);
        var result = new ConnectionExport { StartSha256 = Hash(first), EndSha256 = endHash };
        var initial = MirrorJournal.ReadSnapshot(first);
        result.StartSequence = result.EndSequence = initial.TailSequence;
        var routes = initial.Routes.ToDictionary(route => route.Key);
        var commands = initial.Commands.ToDictionary(command => command.Id);
        foreach (var pair in MirrorJournal.ReadCapturedRecords(last))
        {
            if (pair.Key <= result.StartSequence) continue;
            var record = pair.Value;
            MirrorRoute previous = null;
            bool existing = record.Route != null && routes.TryGetValue(record.Route.Key, out previous);
            bool wasDisconnected = existing && previous.Disconnected;
            MirrorReplay.Apply(record, routes, commands);
            if (existing)
            {
                var current = routes[record.Route.Key];
                if (wasDisconnected != current.Disconnected)
                    result.Changes.Add(new RouteConnectionChange { Sequence = pair.Key, Route = current.Key,
                        Disconnected = current.Disconnected, Reason = current.Reason });
            }
            result.EndSequence = pair.Key;
        }
        if (Hash(first) != result.StartSha256) throw new IOException("Start capture changed during connection review.");
        return result;
    }

    private static CommandWindowExport ReadCommandWindow(string first, string last, string endHash)
    {
        var result = new CommandWindowExport { StartSha256 = Hash(first), EndSha256 = endHash };
        RequirePrefix(first, last);
        result.StartSequence = result.EndSequence = MirrorJournal.ReadSnapshot(first).TailSequence;
        foreach (var pair in MirrorJournal.ReadCapturedRecords(last))
        {
            if (pair.Key <= result.StartSequence) continue;
            result.EndSequence = pair.Key;
            var record = pair.Value;
            if (record.Command != null || record.CompletedCommand != null || record.SentAmendment != null)
                result.CommandSequences.Add(pair.Key);
        }
        if (Hash(first) != result.StartSha256) throw new IOException("Start capture changed during command review.");
        return result;
    }

    private static ArchivedOrderExport ReadArchived(string[] args, MirrorAuditSnapshot state, string hash)
    {
        string directory = args[0] + ".history";
        if (!Directory.Exists(directory)) throw new DirectoryNotFoundException("The saved order history is missing.");
        bool leader = args[2] == "leader";
        if (!leader && args[2] != "follower") throw new ArgumentException("Choose leader or follower.");
        // This private reader only queues a lookup. Its steps read the physical
        // index and verify archived payloads through the production history codec.
        var history = new MirrorHistoryStore(directory, null);
        try
        {
            var lookup = history.Find(leader, args[3], args[4]);
            while (!lookup.Complete && history.ProcessOne()) { }
            if (!lookup.Complete || lookup.Failure != null) throw new IOException(lookup.Failure ?? "Incomplete history lookup.");
            if (lookup.Matches.Length == 0) throw new IOException("No archived owner matched this physical key and fingerprint.");
            foreach (var owner in lookup.Matches)
            {
                string trade = owner.Trades.Keys.Single();
                if (state.Routes.Any(route => route.Key == owner.Key && route.Trades.ContainsKey(trade)))
                    throw new IOException("This trade is still in the active journal. Retirement is unconfirmed.");
            }
            return new ArchivedOrderExport { JournalSha256 = hash, TailSequence = state.TailSequence, Side = args[2],
                PhysicalKey = args[3], Fingerprint = args[4], Owners = lookup.Matches };
        }
        finally { history.Close(); }
    }

    private static int Main(string[] args)
    {
        try
        {
            bool retired = args.Length == 3 && args[1] == "--retired-since";
            bool connections = args.Length == 3 && args[1] == "--connections-since";
            bool commandWindow = args.Length == 3 && args[1] == "--commands-since";
            if ((args.Length != 1 && !retired && !connections && !commandWindow && (args.Length != 5 || args[1] != "--archived")) || !File.Exists(args[0]))
                throw new ArgumentException("Provide an end journal path, optionally followed by --retired-since <start-journal>, --connections-since <start-journal>, --commands-since <start-journal> or --archived leader|follower <physical-key> <fingerprint>.");
            string before = Hash(args[0]);
            string result;
            if (connections) result = MirrorCodec.Write(ReadConnections(args[2], args[0], before));
            else if (retired) result = MirrorCodec.Write(ReadRetirements(args[2], args[0], before));
            else if (commandWindow) result = MirrorCodec.Write(ReadCommandWindow(args[2], args[0], before));
            else
            {
                MirrorAuditSnapshot state = MirrorJournal.ReadSnapshot(args[0]);
                result = args.Length == 1 ? MirrorCodec.Write(new RouterAuditExport { SourceSha256 = before, State = state })
                    : MirrorCodec.Write(ReadArchived(args, state, before));
            }
            if (before != Hash(args[0])) throw new IOException("Capture changed during inspection; export a fresh immutable prefix.");
            Console.WriteLine(result);
            return 0;
        }
        catch (Exception error) { Console.Error.WriteLine(error.Message); return 1; }
    }
}
