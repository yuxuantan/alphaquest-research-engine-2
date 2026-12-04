namespace AlphaQuest.Mirroring
{
    using System;
    using System.Collections.Generic;
    using System.IO;
    using System.Linq;
    using System.Security.Cryptography;
    using System.Text;
    using System.Threading;
    using System.Runtime.Serialization;

    [DataContract]
    public sealed class MirrorAuditSnapshot
    {
        [DataMember] public int Format = 1;
        [DataMember] public long TailSequence;
        [DataMember] public MirrorRoute[] Routes;
        [DataMember] public MirrorCommand[] Commands;
    }

    // A single writer owns the journal. Its exclusive lease survives compaction.
    public sealed class MirrorJournal : IMirrorJournal, IMirrorRecordJournal, IMirrorRecordReader
    {
        private const int MaximumBatch = 256;
        [DataContract]
        private sealed class RouteAuditHeader
        {
            [DataMember] public string Format = "AlphaQuest.RouteAudit.v1";
            [DataMember] public string Route;
            [DataMember] public long FirstRetainedSequence, DurableThrough;
        }
        [DataContract]
        private sealed class RecordBatch
        {
            [DataMember] public long[] Sequences;
            [DataMember] public MirrorRecord[] Records;
        }
        private sealed class Pending { public long Sequence; public string Text; public MirrorRecord Record; public bool Urgent; }
        private readonly string path;
        private readonly int capacity;
        private readonly bool mirrorRecords;
        private readonly object gate = new object();
        private readonly Queue<Pending> pending = new Queue<Pending>();
        private readonly Dictionary<string, MirrorRoute> checkpointRoutes = new Dictionary<string, MirrorRoute>();
        private readonly Dictionary<string, MirrorCommand> checkpointCommands = new Dictionary<string, MirrorCommand>();
        private bool historyPending;
        private readonly FileStream lease;
        private readonly Thread writer;
        private volatile bool closing;
        private long next, durable, checkpointGeneration;
        private int peakQueued;
        private int urgentQueued;
        private volatile string failure;
        public MirrorHistoryStore History { get; private set; }
        public long DurableThrough { get { return Interlocked.Read(ref durable); } }
        public long EnqueuedThrough { get { return Interlocked.Read(ref next); } }
        public int Queued { get { lock (gate) return pending.Count; } }
        public int PeakQueued { get { lock (gate) return peakQueued; } }
        public string Failure { get { return failure; } }

        public MirrorJournal(string path, int capacity = 4096, bool mirrorRecords = true)
        {
            if (capacity < 1) throw new ArgumentOutOfRangeException("capacity");
            this.path = Path.GetFullPath(path);
            this.capacity = capacity;
            this.mirrorRecords = mirrorRecords;
            Directory.CreateDirectory(Path.GetDirectoryName(this.path));
            lease = new FileStream(this.path + ".lease", FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None);
            try
            {
                foreach (var record in ReadRecords())
                {
                    next = Math.Max(next, record.Sequence);
                    if (mirrorRecords) MirrorReplay.Apply(record.Record ?? MirrorCodec.Read<MirrorRecord>(record.Text), checkpointRoutes, checkpointCommands, true);
                }
                durable = next;
                History = new MirrorHistoryStore(this.path + ".history", WakeHistory);
                writer = new Thread(Run) { IsBackground = true, Name = "AQ mirror journal" };
                writer.Start();
            }
            catch { lease.Dispose(); throw; }
        }

        public IEnumerable<string> Replay()
        {
            foreach (Pending record in ReadRecords()) yield return record.Text ?? MirrorCodec.Write(record.Record);
        }

        IEnumerable<MirrorRecord> IMirrorRecordReader.ReplayRecords()
        {
            return ReadCapturedRecords(path).Select(row => row.Value);
        }

        internal static IEnumerable<KeyValuePair<long, MirrorRecord>> ReadCapturedRecords(string snapshotPath)
        {
            foreach (Pending record in ReadRecords(snapshotPath))
                yield return new KeyValuePair<long, MirrorRecord>(record.Sequence, record.Record ?? MirrorCodec.Read<MirrorRecord>(record.Text));
        }

        public long Append(string record)
        { return Enqueue(new Pending { Text = record }); }

        long IMirrorRecordJournal.AppendRecord(MirrorRecord record)
        { return Enqueue(new Pending { Record = record }); }

        private long Enqueue(Pending item)
        {
            lock (gate)
            {
                if (closing || failure != null) throw new IOException(failure ?? "Journal is closed.");
                if (pending.Count >= capacity)
                {
                    failure = "Journal queue capacity reached. New commands are paused.";
                    throw new IOException(failure);
                }
                long sequence = ++next;
                item.Sequence = sequence;
                // A working-price ACK changes no exposure and issues no broker
                // command. A subsequent prepared command flushes all preceding
                // receipts in FIFO order at its ordinary durability barrier.
                item.Urgent = item.Record == null || item.Record.Command != null ||
                    item.Record.CompletedCommand != null && item.Record.Version != 5 ||
                    item.Record.Route != null && item.Record.Route.Trades.Count != 0;
                bool wake = pending.Count == 0;
                pending.Enqueue(item);
                bool firstUrgent = item.Urgent && ++urgentQueued == 1;
                if (wake || firstUrgent || pending.Count == Math.Min(MaximumBatch, capacity))
                    Monitor.Pulse(gate);
                peakQueued = Math.Max(peakQueued, pending.Count);
                return sequence;
            }
        }

        private void WakeHistory()
        {
            lock (gate) { historyPending = true; Monitor.Pulse(gate); }
        }

        private static string Hash(string value)
        {
            using (var hash = SHA256.Create())
                return Convert.ToBase64String(hash.ComputeHash(Encoding.UTF8.GetBytes(value)));
        }

        private static string Encode(Pending item, SHA256 checksum)
        {
            if (item.Text == null) item.Text = MirrorCodec.WriteBinary(item.Record);
            string data = item.Sequence.ToString(System.Globalization.CultureInfo.InvariantCulture) + "\t" +
                Convert.ToBase64String(Encoding.UTF8.GetBytes(item.Text));
            return data + "\t" + Convert.ToBase64String(checksum.ComputeHash(Encoding.UTF8.GetBytes(data)));
        }

        public static MirrorAuditSnapshot ReadSnapshot(string snapshotPath)
        {
            var routes = new Dictionary<string, MirrorRoute>();
            var commands = new Dictionary<string, MirrorCommand>();
            long tail = 0;
            foreach (Pending item in ReadRecords(snapshotPath))
            {
                MirrorReplay.Apply(item.Record ?? MirrorCodec.Read<MirrorRecord>(item.Text), routes, commands);
                tail = item.Sequence;
            }
            if (tail == 0) throw new IOException("Snapshot contains no durable router records.");
            return new MirrorAuditSnapshot { TailSequence = tail, Routes = routes.Values.OrderBy(route => route.Key).ToArray(),
                Commands = commands.Values.OrderBy(command => command.AtUtc).ToArray() };
        }

        // Capture only the path, permissions and durable boundary on the study
        // callback. Reading, checksum validation and export run on user request.
        internal Func<string, string, long> CaptureAuditExporter(IEnumerable<string> permitted)
        {
            var allowed = new HashSet<string>(permitted, StringComparer.Ordinal);
            long generation = Interlocked.Read(ref checkpointGeneration);
            long through = DurableThrough;
            return (route, output) => {
                if (!allowed.Contains(route)) throw new InvalidOperationException("Choose a follower route in this strategy.");
                ExportRoute(path, through, route, output, () => !closing && generation % 2 == 0 &&
                    Interlocked.Read(ref checkpointGeneration) == generation);
                return through;
            };
        }

        private static void ExportRoute(string source, long through, string route, string destination, Func<bool> sameCheckpoint)
        {
            if (!sameCheckpoint()) throw new IOException("Journal checkpoint changed. Refresh the route before exporting.");
            string output = Path.GetFullPath(destination);
            if (File.Exists(output)) throw new IOException("Choose a new audit filename.");
            string temporary = Path.Combine(Path.GetDirectoryName(output), Guid.NewGuid().ToString("N") + ".tmp");
            long last = 0; bool found = false;
            var pendingIds = new HashSet<string>(StringComparer.Ordinal);
            var projected = new Dictionary<string, MirrorRoute>();
            var projectedCommands = new Dictionary<string, MirrorCommand>();
            try
            {
                using (var stream = new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                {
                    foreach (var item in ReadRecords(source))
                    {
                        if (item.Sequence > through) break;
                        if (last == 0) MirrorCodec.WriteLine(stream, new RouteAuditHeader {
                            Route = route, FirstRetainedSequence = item.Sequence, DurableThrough = through });
                        last = item.Sequence;
                        var record = item.Record ?? MirrorCodec.Read<MirrorRecord>(item.Text);
                        if (record.Version == 7)
                        {
                            var edit = record.Command;
                            if (edit.Route != route) continue;
                            var current = projected[route];
                            var delta = MirrorReplay.Header(current);
                            delta.NativeInstructions = null;
                            delta.Tickets.Add(edit.OrderKey, current.Tickets[edit.OrderKey].WithPendingAmendment(edit));
                            record = new MirrorRecord { Sequence = last, Route = delta, Delta = true, Command = edit };
                        }
                        if (record.Version == 6)
                        {
                            MirrorCommand prepared;
                            if (!projectedCommands.TryGetValue(record.SentAmendment, out prepared)) continue;
                            record = new MirrorRecord { Sequence = last, Command = record.ApplySent(prepared) };
                        }
                        if (record.Version == 5)
                        {
                            MirrorCommand acknowledged;
                            if (!projectedCommands.TryGetValue(record.CompletedCommand, out acknowledged)) continue;
                            var current = projected[route];
                            var delta = MirrorReplay.Header(current);
                            delta.NativeInstructions = null;
                            delta.Tickets.Add(acknowledged.OrderKey,
                                record.ApplyAcknowledgement(current.Tickets[acknowledged.OrderKey], acknowledged, false));
                            record = new MirrorRecord { Sequence = last, Route = delta, Delta = true, CompletedCommand = acknowledged.Id };
                        }
                        if (record.Version == 3 || record.Version == 4)
                        {
                            if (record.RevisionRoutes.Contains(route))
                            {
                                var current = projected[route];
                                var delta = MirrorReplay.Header(current);
                                delta.NativeInstructions = null;
                                string key = record.SourceRevision.Key;
                                delta.Tickets.Add(key, record.ApplyRevision(current.Tickets[key], false));
                                record = new MirrorRecord { Sequence = last, Route = delta, Delta = true };
                            }
                        }
                        var state = record.Route != null && record.Route.Key == route ? record.Route : null;
                        var command = record.Command != null && record.Command.Route == route ? record.Command : null;
                        if (command != null) pendingIds.Add(command.Id);
                        string completed = record.CompletedCommand;
                        if (completed != null && !pendingIds.Remove(completed) && state == null) completed = null;
                        if (state != null || command != null || completed != null)
                        {
                            found = true;
                            var row = new MirrorRecord { Sequence = last, Version = record.Version,
                                Delta = record.Delta, Route = state, Command = command, CompletedCommand = completed,
                                RemovedTickets = state == null ? null : record.RemovedTickets, RemovedTrades = state == null ? null : record.RemovedTrades };
                            MirrorReplay.Apply(row, projected, projectedCommands);
                            MirrorCodec.WriteLine(stream, row);
                            if (stream.Position > 64L * 1024 * 1024) throw new IOException("Route export exceeds 64 MiB.");
                        }
                        if (last == through) break; // An in-progress append is outside this durable view.
                    }
                    if (!found || last != through || !sameCheckpoint())
                        throw new IOException("The selected durable view is unavailable. Refresh the route and export again.");
                    stream.Flush(true);
                }
                File.Move(temporary, output);
            }
            finally { if (File.Exists(temporary)) File.Delete(temporary); }
        }

        private IEnumerable<Pending> ReadRecords() { return ReadRecords(path); }

        private static void RequireNext(long preceding, long sequence)
        {
            // An atomic checkpoint can start above one. Its retained members
            // and all subsequent appends are consecutive across envelopes.
            if (sequence <= 0 || preceding != 0 && sequence - preceding != 1)
                throw new IOException("Missing durable journal sequence. Broker reconciliation is required.");
        }

        private static IEnumerable<Pending> ReadRecords(string path)
        {
            if (!File.Exists(path)) yield break;
            using (var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
            using (var reader = new StreamReader(stream, Encoding.UTF8))
            {
                long previous = 0;
                string line;
                while ((line = reader.ReadLine()) != null)
                {
                    string[] fields = line.Split('\t');
                    long sequence;
                    if (fields.Length != 3 || !long.TryParse(fields[0], out sequence) || sequence <= previous ||
                        fields[2] != Hash(fields[0] + "\t" + fields[1]))
                        throw new IOException("Journal is incomplete or corrupt. Broker reconciliation is required.");
                    string text;
                    try { text = Encoding.UTF8.GetString(Convert.FromBase64String(fields[1])); }
                    catch (FormatException) { throw new IOException("Journal contains invalid payload encoding."); }
                    long preceding = previous;
                    previous = sequence;
                    if (text.StartsWith("AQM1:", StringComparison.Ordinal))
                    {
                        MirrorBinary.Batch batch = MirrorBinary.Read(text);
                        if (batch.Sequences[batch.Sequences.Length - 1] != sequence)
                            throw new IOException("Mirror binary batch envelope is invalid.");
                        for (int index = 0; index < batch.Sequences.Length; ++index)
                        {
                            long member = batch.Sequences[index];
                            // Through version 9, the writer could merge state
                            // deltas before flushing and retain only their final
                            // sequence numbers. Newer writers retain every record.
                            if (batch.Version >= 10) RequireNext(preceding, member);
                            if (member <= preceding || member > sequence) throw new IOException("Mirror binary batch sequence is invalid.");
                            preceding = member;
                            yield return new Pending { Sequence = member, Record = batch.Records[index] };
                        }
                    }
                    else if (text.StartsWith("AQP1:", StringComparison.Ordinal))
                    {
                        RecordBatch batch = MirrorCodec.Read<RecordBatch>(text.Substring(5));
                        if (batch.Sequences == null || batch.Records == null || batch.Sequences.Length == 0 ||
                            batch.Sequences.Length > 256 || batch.Sequences.Length != batch.Records.Length || batch.Sequences.Last() != sequence)
                            throw new IOException("Journal batch envelope is invalid.");
                        for (int index = 0; index < batch.Sequences.Length; ++index)
                        {
                            long member = batch.Sequences[index];
                            if (member <= preceding || member > sequence || batch.Records[index] == null)
                                throw new IOException("Journal batch sequence is invalid.");
                            preceding = member;
                            yield return new Pending { Sequence = member, Record = batch.Records[index] };
                        }
                    }
                    else yield return new Pending { Sequence = sequence, Text = text };
                }
            }
        }

        private void Run()
        {
            const long checkpointInterval = 8L * 1024 * 1024;
            long nextCheckpoint = checkpointInterval;
            FileStream stream = null;
            StreamWriter output = null;
            try
            {
                using (var checksum = SHA256.Create())
                using (var encoder = new MirrorBinary.BatchEncoder())
                while (true)
                {
                    Pending[] batch;
                    lock (gate)
                    {
                        while (pending.Count == 0 && !closing && !historyPending) Monitor.Wait(gate);
                        if (pending.Count == 0 && closing) break;
                        // Fan-out can enqueue many commands on one timer. Give a
                        // small urgent batch one group-commit window. Shutdown,
                        // capacity or a newly urgent price batch wakes the writer.
                        // Dispatch always requires the resulting flush-to-disk.
                        if (pending.Count > 0 && pending.Count < Math.Min(MaximumBatch, capacity) &&
                            mirrorRecords && !closing) Monitor.Wait(gate, urgentQueued == 0 ? 20 : 2);
                        int count = Math.Min(pending.Count, MaximumBatch);
                        if (count == 0) historyPending = false;
                        batch = new Pending[count];
                        for (int index = 0; index < count; ++index)
                        {
                            batch[index] = pending.Dequeue();
                            if (batch[index].Urgent) --urgentQueued;
                        }
                    }
                    if (batch.Length == 0)
                    {
                        if (History.ProcessOne()) WakeHistory();
                        continue;
                    }
                    // One compressed write preserves every accepted transition in FIFO order.
                    if (output == null)
                    {
                        stream = new FileStream(path, FileMode.Append, FileAccess.Write, FileShare.Read);
                        output = new StreamWriter(stream, new UTF8Encoding(false));
                    }
                    if (mirrorRecords && batch.All(item => item.Record != null))
                        output.WriteLine(Encode(new Pending { Sequence = batch[batch.Length - 1].Sequence,
                            Text = encoder.Write(batch.Select(item => item.Sequence).ToArray(), batch.Select(item => item.Record).ToArray()) }, checksum));
                    else foreach (Pending item in batch) output.WriteLine(Encode(item, checksum));
                    if (mirrorRecords) foreach (Pending item in batch)
                        MirrorReplay.Apply(item.Record ?? MirrorCodec.Read<MirrorRecord>(item.Text), checkpointRoutes, checkpointCommands, true);
                    output.Flush();
                    stream.Flush(true);
                    long length = stream.Position;
                    Interlocked.Exchange(ref durable, batch[batch.Length - 1].Sequence);
                    // Metadata and replay readers share the append stream. Close
                    // it before atomic replacement and between raw diagnostic batches.
                    bool checkpoint = mirrorRecords && length > nextCheckpoint;
                    if (checkpoint || !mirrorRecords)
                    {
                        output.Dispose();
                        output = null;
                        stream = null;
                    }
                    if (checkpoint)
                    {
                        Checkpoint(checksum);
                        nextCheckpoint = new FileInfo(path).Length + checkpointInterval;
                    }
                    if (!mirrorRecords && length > 64 * 1024 * 1024)
                        throw new IOException("Diagnostic capture reached its size limit. Start a new capture.");
                }
            }
            catch (Exception ex) { lock (gate) failure = ex.Message; }
            finally
            {
                try
                {
                    if (output != null) output.Dispose();
                    else if (stream != null) stream.Dispose();
                }
                catch (Exception ex) { lock (gate) if (failure == null) failure = ex.Message; }
                finally { History.Close(); }
            }
        }

        private void Checkpoint(SHA256 checksum)
        {
            // The writer maintains one bounded active snapshot. Re-reading the
            // entire event file at each checkpoint causes long GC/IO stalls.
            long last = DurableThrough;
            string temporary = path + ".checkpoint";
            var records = checkpointRoutes.Values.Select(route => new MirrorRecord { Route = route }).ToList();
            var headers = records.ToDictionary(record => record.Route.Key);
            foreach (var command in checkpointCommands.Values)
            {
                MirrorRecord header;
                if (headers.TryGetValue(command.Route, out header) && header.Command == null) header.Command = command;
                else records.Add(new MirrorRecord { Command = command });
            }
            if (last > 0 && records.Count == 0) records.Add(new MirrorRecord());
            long sequence = last - records.Count;
            if (sequence < 0) throw new IOException("Checkpoint cannot represent the retained state at its durable sequence.");
            using (var stream = new FileStream(temporary, FileMode.Create, FileAccess.Write, FileShare.None))
            using (var output = new StreamWriter(stream, new UTF8Encoding(false)))
            {
                foreach (var record in records)
                {
                    record.Sequence = ++sequence;
                    output.WriteLine(Encode(new Pending { Sequence = sequence,
                        Text = MirrorBinary.Write(new[] { sequence }, new[] { record }) }, checksum));
                }
                output.Flush();
                stream.Flush(true);
            }
            if (new FileInfo(temporary).Length > 64 * 1024 * 1024)
                throw new IOException("Active journal checkpoint exceeds capacity. New commands are paused.");
            Interlocked.Increment(ref checkpointGeneration);
            try
            {
                if (File.Exists(path)) File.Replace(temporary, path, path + ".previous");
                else File.Move(temporary, path);
            }
            finally { Interlocked.Increment(ref checkpointGeneration); }
        }

        // Invoke only with the coordinator stopped. Retain the latest route state
        // and unresolved commands, then atomically replace the closed journal.
        public static void Compact(string path)
        {
            using (var journal = new MirrorJournal(path))
            {
                journal.StopWriter();
                using (var checksum = SHA256.Create()) journal.Checkpoint(checksum);
            }
        }

        private void StopWriter()
        {
            lock (gate) { closing = true; Monitor.Pulse(gate); }
            if (!writer.Join(5000)) throw new IOException("Journal writer has not drained. Keep the execution lease held.");
        }

        public void Dispose()
        {
            StopWriter();
            lease.Dispose();
        }
    }
}
