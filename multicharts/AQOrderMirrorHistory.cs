namespace AlphaQuest.Mirroring
{
    using System;
    using System.Collections.Generic;
    using System.IO;
    using System.Globalization;
    using System.Linq;
    using System.Security.Cryptography;
    using System.Text;

    // Cold history is a recoverable ownership archive. It has no SDK context or
    // worker of its own. The existing journal writer performs at most one file
    // operation between checks for new journal work.
    public sealed class MirrorHistoryStore
    {
        public abstract class Work
        {
            internal volatile bool finished;
            public bool Complete { get { return finished; } }
            public string Failure { get; internal set; }
            internal abstract bool Step(MirrorHistoryStore store);
        }

        public sealed class Retention : Work
        {
            public readonly MirrorRoute Snapshot;
            public readonly long Sequence;
            public string PayloadHash { get; private set; }
            private string payload;
            private byte[] bytes;
            private Queue<string> paths;
            internal Retention(MirrorRoute snapshot, long sequence) { Snapshot = snapshot; Sequence = sequence; }
            internal override bool Step(MirrorHistoryStore store)
            {
                if (paths == null)
                {
                    var trade = Snapshot.Trades.Values.Single();
                    if (!trade.Terminal || trade.FollowerNet != 0 || trade.LeaderNet != 0 && !trade.Detached || trade.AwaitingJoin || trade.External && !trade.Detached ||
                        Snapshot.Tickets.Values.Any(ticket => ticket.Pending != null ||
                            ticket.FollowerKey != null && ticket.FollowerState != MirrorState.Filled && ticket.FollowerState != MirrorState.Cancelled && ticket.FollowerState != MirrorState.Rejected))
                        throw new IOException("Only settled trades without live follower orders can enter cold history.");
                    if (Snapshot.Tickets.Values.Sum(ticket => ticket.LeaderFills.Values.Sum() * ticket.Desired.Side) != trade.LeaderNet ||
                        Snapshot.Tickets.Values.Sum(ticket => ticket.FollowerFills.Values.Sum() * ticket.Desired.Side) != trade.FollowerNet)
                        throw new IOException("Cold history differs from its attributed execution ledger.");
                    if (Snapshot.Tickets.Values.Any(ticket => ticket.LeaderFills.Keys.Any(key => !ticket.LeaderFingerprints.ContainsKey(key)) ||
                        ticket.FollowerFills.Keys.Any(key => !ticket.FollowerFingerprints.ContainsKey(key))))
                        throw new IOException("Resolve unproven physical identities before retiring a trade.");
                    payload = MirrorBinary.Write(new[] { Sequence }, new[] { new MirrorRecord { Sequence = Sequence, Route = Snapshot } });
                    PayloadHash = Hash(payload);
                    bytes = Encoding.UTF8.GetBytes(PayloadHash + "\n" + payload);
                    if (bytes.Length > MaximumFileBytes) throw new IOException("A settled trade exceeds the qualified cold-history record size; retain it in active state.");
                    string identity = Hash(Snapshot.Key + "\n" + Snapshot.Trades.Values.Single().Key);
                    // A short location fits the installed Windows CLR's MAX_PATH.
                    // Full identities and payload checksums are verified on read.
                    string filename = Sequence.ToString("x16", System.Globalization.CultureInfo.InvariantCulture) + "-" + identity.Substring(0, 32) + ".aqm";
                    paths = new Queue<string>();
                    paths.Enqueue(Path.Combine(store.directory, "trades", identity.Substring(0, 2), filename));
                    foreach (var ticket in Snapshot.Tickets.Values)
                    {
                        foreach (var binding in ticket.LeaderFingerprints)
                            paths.Enqueue(Path.Combine(store.PhysicalDirectory(true, binding.Key, binding.Value, true), filename));
                        foreach (var binding in ticket.FollowerFingerprints)
                            paths.Enqueue(Path.Combine(store.PhysicalDirectory(false, binding.Key, binding.Value, true), filename));
                        if (MirrorEngine.MatchesReviewedAlias(ticket, true, ticket.LeaderKey, ticket.ReviewedLeaderCancellation))
                            paths.Enqueue(Path.Combine(store.PhysicalDirectory(true, ticket.LeaderKey, ticket.ReviewedLeaderCancellation, true), filename));
                        if (MirrorEngine.MatchesReviewedAlias(ticket, false, ticket.FollowerKey, ticket.ReviewedFollowerCancellation))
                            paths.Enqueue(Path.Combine(store.PhysicalDirectory(false, ticket.FollowerKey, ticket.ReviewedFollowerCancellation, true), filename));
                        if (paths.Count > MaximumBindings) throw new IOException("Settled physical history exceeds the qualified retirement batch.");
                    }
                    paths = new Queue<string>(paths.Distinct(StringComparer.Ordinal));
                    return false;
                }
                if (paths.Count == 0) { bytes = null; payload = null; store.InvalidateCompletedLookups(); return true; }
                string path = paths.Dequeue();
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                if (File.Exists(path))
                {
                    if (new FileInfo(path).Length != bytes.Length || !File.ReadAllBytes(path).SequenceEqual(bytes))
                        throw new IOException("Conflicting immutable cold-history record.");
                    return false;
                }
                string temporary = Path.Combine(Path.GetDirectoryName(path), Guid.NewGuid().ToString("N") + ".tmp");
                try
                {
                    using (var output = new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                    { output.Write(bytes, 0, bytes.Length); output.Flush(true); }
                    File.Move(temporary, path);
                }
                finally { if (File.Exists(temporary)) File.Delete(temporary); }
                return false;
            }
        }

        public sealed class Lookup : Work
        {
            public readonly bool Source;
            public readonly string PhysicalKey, Fingerprint;
            private Queue<string> files;
            private readonly Dictionary<string, KeyValuePair<long, MirrorRoute>> latest = new Dictionary<string, KeyValuePair<long, MirrorRoute>>();
            internal string CacheKey { get; private set; }
            public MirrorRoute[] Matches { get; private set; }
            internal Lookup(bool source, string physicalKey, string fingerprint, string cacheKey)
            { Source = source; PhysicalKey = physicalKey; Fingerprint = fingerprint; CacheKey = cacheKey; }
            internal override bool Step(MirrorHistoryStore store)
            {
                if (files == null)
                {
                    string path = store.PhysicalDirectory(Source, PhysicalKey, Fingerprint);
                    try { files = new Queue<string>(Directory.EnumerateFiles(path, "*.aqm").Take(MaximumBindings + 1)); }
                    catch (DirectoryNotFoundException) { files = new Queue<string>(); }
                    if (files.Count > MaximumBindings) throw new IOException("Cold physical history exceeds the qualified lookup envelope.");
                    return false;
                }
                if (files.Count == 0)
                {
                    Matches = latest.Values.Select(value => value.Value).ToArray();
                    var retainedOwners = Matches.Select(retained => retained.Tickets.Values.Single(ticket => HasBinding(ticket, Source, PhysicalKey, Fingerprint))).ToArray();
                    var logical = retainedOwners.GroupBy(ticket => ticket.Desired.Key).ToArray();
                    if (logical.Length > 1)
                    {
                        if (!Source || logical.Length != 2 || logical[0].Any(first => logical[1].Any(second =>
                            !CombinedSourcePair(first, second, PhysicalKey))))
                            throw new IOException("Ambiguous cold physical ownership across logical orders.");
                    }
                    return true;
                }
                string file = files.Dequeue();
                if (new FileInfo(file).Length > MaximumFileBytes) throw new IOException("Oversized cold-history record.");
                string text = File.ReadAllText(file, Encoding.UTF8); int split = text.IndexOf('\n');
                if (split != 64 || text.Substring(0, split) != Hash(text.Substring(split + 1))) throw new IOException("Cold-history checksum mismatch.");
                var batch = MirrorBinary.Read(text.Substring(split + 1));
                if (batch.Records.Length != 1 || batch.Records[0].Route == null || batch.Records[0].Sequence != batch.Sequences[0])
                    throw new IOException("Invalid cold-history record.");
                var snapshot = batch.Records[0].Route;
                if (snapshot.Trades.Count != 1 || snapshot.Tickets.Count > 100) throw new IOException("Invalid cold trade membership.");
                var owners = snapshot.Tickets.Values.Where(ticket => HasBinding(ticket, Source, PhysicalKey, Fingerprint)).Take(2).ToArray();
                if (owners.Length != 1 || owners[0].Desired.Instance != snapshot.Instance ||
                    owners[0].Desired.TradeKey != snapshot.Trades.Keys.Single())
                    throw new IOException("Cold-history ownership differs from its physical lookup.");
                string identity = snapshot.Key + "\n" + snapshot.Trades.Values.Single().Key;
                KeyValuePair<long, MirrorRoute> previous;
                if (!latest.TryGetValue(identity, out previous) || previous.Key < batch.Sequences[0])
                    latest[identity] = new KeyValuePair<long, MirrorRoute>(batch.Sequences[0], snapshot);
                if (!Source && latest.Count > 1 || Source && latest.Values.Select(value => value.Value.Instance).Distinct().Count() > 1)
                    throw new IOException("Ambiguous cold physical ownership.");
                if (latest.Count > MirrorEngine.MaximumFollowersPerInstance * (Source ? 2 : 1)) throw new IOException("Cold physical ownership exceeds the qualified follower envelope.");
                return false;
            }
        }

        // A host-combined market reversal is the only qualified source order
        // with two logical owners. Its immutable accepted terms retain the
        // mutual authored pair and the full physical quantity on both legs.
        internal static bool CombinedSourcePair(MirrorTicket first, MirrorTicket second, string key)
        {
            MirrorOrder a, b;
            if (!first.LeaderPhysicalTerms.TryGetValue(key, out a) || !second.LeaderPhysicalTerms.TryGetValue(key, out b) ||
                !MirrorEngine.IsReversalPair(a, b) || !MirrorEngine.IsReversalPair(first.Desired, second.Desired) ||
                a.Key != first.Desired.Key || b.Key != second.Desired.Key || a.Quantity <= 0 || b.Quantity <= 0 ||
                a.CombinedReversalQuantity != (long)a.Quantity + b.Quantity || a.CombinedReversalQuantity != b.CombinedReversalQuantity)
                return false;
            var leg = a.Copy(); leg.Quantity = b.Quantity; leg.Exit = b.Exit;
            return leg.SameTerms(b);
        }

        private const int MaximumFileBytes = 64 * 1024, MaximumBindings = 4096, MaximumWork = 32, MaximumLookups = 16;
        private readonly string directory;
        private readonly Action wake;
        private readonly object gate = new object();
        private readonly Queue<Work> pending = new Queue<Work>();
        private readonly Dictionary<string, Lookup> lookups = new Dictionary<string, Lookup>();
        private bool closed;
        // A negative answer avoids a disk lookup for a newly created order.
        // A positive answer always requires the full fingerprint and archive.
        private readonly uint[] physicalBits = new uint[32768];
        private bool indexReady, indexRequested, indexedAny;
        private sealed class IndexDirectories : Work, IDisposable
        {
            private IEnumerator<string> entries;
            private static IEnumerable<string> PhysicalHashes(string root)
            {
                foreach (var prefix in Directory.EnumerateDirectories(root))
                    foreach (var suffix in Directory.EnumerateDirectories(prefix))
                        yield return Path.GetFileName(prefix) + Path.GetFileName(suffix);
            }
            internal override bool Step(MirrorHistoryStore store)
            {
                if (entries == null) entries = PhysicalHashes(Path.Combine(store.directory, "p")).GetEnumerator();
                try
                {
                    for (int i = 0; i < 32; ++i)
                    {
                        if (!entries.MoveNext()) break;
                        store.Index(entries.Current);
                        if (i == 31) return false;
                    }
                }
                catch (DirectoryNotFoundException)
                {
                    // Only a genuinely absent root is an empty archive.
                    string root = Path.Combine(store.directory, "p");
                    try { File.GetAttributes(root); throw new IOException("Physical history directory changed during indexing."); }
                    catch (DirectoryNotFoundException) { }
                    catch (FileNotFoundException) { }
                }
                Dispose();
                lock (store.gate) store.indexReady = true;
                return true;
            }
            public void Dispose() { if (entries != null) { entries.Dispose(); entries = null; } }
        }
        public MirrorHistoryStore(string directory, Action wake)
        {
            this.directory = Path.GetFullPath(directory); this.wake = wake;
            try { File.GetAttributes(Path.Combine(this.directory, "p")); }
            catch (DirectoryNotFoundException) { indexReady = true; }
            catch (FileNotFoundException) { indexReady = true; }
        }

        internal bool NoPhysicalHistory { get { lock (gate) return indexReady && !indexedAny; } }

        internal static string Hash(string text)
        { using (var hash = SHA256.Create()) return BitConverter.ToString(hash.ComputeHash(Encoding.UTF8.GetBytes(text))).Replace("-", "").ToLowerInvariant(); }
        private static int Bit(string digest, int offset)
        { return int.Parse(digest.Substring(offset, 5), NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture); }
        private bool IsSet(int bit) { return (physicalBits[bit >> 5] & (1U << (bit & 31))) != 0; }
        private void Index(string digest)
        {
            if (digest.Length != 64) throw new IOException("Invalid archived physical identity digest.");
            int a = Bit(digest, 0), b = Bit(digest, 5);
            lock (gate)
            {
                indexedAny = true;
                physicalBits[a >> 5] |= 1U << (a & 31); physicalBits[b >> 5] |= 1U << (b & 31);
            }
        }
        internal bool MayContain(bool source, string key, string fingerprint)
        {
            bool start = false;
            lock (gate)
            {
                if (closed) throw new IOException("Cold history is closed.");
                if (indexReady)
                {
                    if (!indexedAny) return false;
                    string digest = Hash((source ? "source\n" : "follower\n") + key + "\n" + fingerprint);
                    return IsSet(Bit(digest, 0)) && IsSet(Bit(digest, 5));
                }
                if (!indexRequested) { Add(new IndexDirectories()); indexRequested = start = true; }
            }
            if (start && wake != null) wake();
            return true;
        }
        internal string PhysicalDirectory(bool source, string key, string fingerprint, bool retiring = false)
        {
            string digest = Hash((source ? "source\n" : "follower\n") + key + "\n" + fingerprint);
            if (retiring) Index(digest);
            return Path.Combine(directory, "p", digest.Substring(0, 2), digest.Substring(2));
        }
        internal static bool HasBinding(MirrorTicket ticket, bool source, string key, string fingerprint)
        {
            string value;
            return (source ? ticket.LeaderFingerprints : ticket.FollowerFingerprints).TryGetValue(key, out value) && value == fingerprint ||
                MirrorEngine.MatchesReviewedAlias(ticket, source, key, fingerprint);
        }

        public Retention Retain(MirrorRoute frozenSnapshot, long sequence)
        {
            if (frozenSnapshot == null || frozenSnapshot.Trades.Count != 1 || frozenSnapshot.Tickets.Count > 100 || sequence <= 0)
                throw new ArgumentException("Retire one bounded, frozen settled trade at a time.");
            var work = new Retention(frozenSnapshot, sequence); Enqueue(work); return work;
        }
        public Lookup Find(bool source, string physicalKey, string fingerprint)
        {
            if (string.IsNullOrWhiteSpace(physicalKey) || string.IsNullOrWhiteSpace(fingerprint))
                throw new ArgumentException("Cold ownership lookup requires a physical identity and fingerprint.");
            string key = (source ? "S\n" : "F\n") + physicalKey + "\n" + fingerprint;
            Lookup work;
            lock (gate)
            {
                if (closed) throw new IOException("Cold history is closed.");
                if (lookups.TryGetValue(key, out work)) return work;
                if (lookups.Count == MaximumLookups)
                {
                    var cachedMiss = lookups.Values.FirstOrDefault(item => item.Complete);
                    if (cachedMiss == null) throw new IOException("Cold-history lookup queue is full.");
                    lookups.Remove(cachedMiss.CacheKey);
                }
                work = new Lookup(source, physicalKey, fingerprint, key);
                Add(work); lookups.Add(key, work);
            }
            if (wake != null) wake();
            return work;
        }
        private void Add(Work work)
        {
            if (closed) throw new IOException("Cold history is closed.");
            if (pending.Count >= MaximumWork) throw new IOException("Cold-history work queue is full.");
            pending.Enqueue(work);
        }
        private void Enqueue(Work work)
        { lock (gate) Add(work); if (wake != null) wake(); }

        private void InvalidateCompletedLookups()
        {
            lock (gate)
            {
                foreach (string key in lookups.Where(item => item.Value.Complete).Select(item => item.Key).ToArray()) lookups.Remove(key);
            }
        }

        internal bool IsCurrentMiss(Lookup proof)
        {
            if (proof == null) return false;
            lock (gate)
            {
                Lookup cached;
                return !closed && proof.Complete && proof.Failure == null && proof.Matches.Length == 0 &&
                    lookups.TryGetValue(proof.CacheKey, out cached) && ReferenceEquals(cached, proof);
            }
        }

        // Only the existing journal writer may call this. File operations never
        // hold the queue lock or the execution reducer's lock.
        internal bool ProcessOne()
        {
            Work work;
            lock (gate) { if (pending.Count == 0) return false; work = pending.Peek(); }
            try
            {
                if (!work.Step(this))
                {
                    // Exact reads and retirement writes keep their FIFO order. The
                    // startup index can yield because it grants no negative proof
                    // until complete, and each retirement indexes its own paths.
                    if (work is IndexDirectories)
                        lock (gate)
                            if (pending.Count > 1) pending.Enqueue(pending.Dequeue());
                    return true;
                }
            }
            catch (Exception error) { work.Failure = error.Message; }
            var index = work as IndexDirectories;
            if (index != null) index.Dispose();
            lock (gate)
            {
                // Share in-flight work and cache misses. Only the requester
                // retains a completed trade graph, for the time it needs it.
                var lookup = work as Lookup;
                if (lookup != null && (lookup.Failure != null || lookup.Matches.Length != 0))
                    lookups.Remove(lookup.CacheKey);
                pending.Dequeue();
                work.finished = true;
            }
            return true;
        }
        internal void Close()
        {
            lock (gate)
            {
                closed = true;
                while (pending.Count != 0)
                {
                    var work = pending.Dequeue();
                    var index = work as IndexDirectories; if (index != null) index.Dispose();
                    work.Failure = "Journal closed before cold-history work completed."; work.finished = true;
                }
                lookups.Clear();
            }
        }
    }
}
