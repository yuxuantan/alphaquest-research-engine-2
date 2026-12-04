namespace AlphaQuest.Mirroring
{
    using System;
    using System.Collections.Generic;

    // Coordinates supported host callbacks. This never creates an SDK worker,
    // steals ownership after a timeout, or overlaps an old owner's SDK call
    // with a new owner's. The host releases its feed on the retiring callback
    // before completing that callback's lease.
    public sealed class MirrorPumpElection
    {
        private readonly object gate = new object();
        private readonly HashSet<string> members = new HashSet<string>();
        private readonly int capacity;
        private volatile string owner;
        private bool entered, retiring;
        private long epoch;
        public MirrorPumpElection(int capacity = MirrorEngine.MaximumRoutes)
        { if (capacity < 1) throw new ArgumentOutOfRangeException("capacity"); this.capacity = capacity; }
        public string Owner { get { return owner; } }
        // A hint for a registered standby. Only TryEnter grants an SDK lease.
        internal bool HasOtherOwner(string id)
        {
            string current = owner;
            return current != null && current != id;
        }
        public void Register(string id)
        {
            if (string.IsNullOrWhiteSpace(id)) throw new ArgumentException("Host registration identity is required.");
            lock (gate)
            {
                if (members.Contains(id)) throw new InvalidOperationException("Duplicate host registration.");
                if (members.Count >= capacity) throw new InvalidOperationException("Host pump capacity reached.");
                members.Add(id);
            }
        }
        public bool TryEnter(string id, out MirrorPumpLease lease)
        {
            lease = null;
            lock (gate)
            {
                if (!members.Contains(id) || entered || retiring) return false;
                if (owner == null) { owner = id; ++epoch; }
                if (owner != id) return false;
                entered = true;
                lease = new MirrorPumpLease(this, id, epoch);
                return true;
            }
        }
        public void Retire(string id) { Retire(id, false); }

        internal MirrorPumpLease Retire(string id, bool holdIdleOwnerForCleanup)
        {
            lock (gate)
            {
                members.Remove(id);
                if (owner != id) return null;
                if (entered) { retiring = true; return null; }
                if (holdIdleOwnerForCleanup)
                {
                    entered = retiring = true;
                    return new MirrorPumpLease(this, id, epoch);
                }
                owner = null; retiring = false;
                return null;
            }
        }
        internal void Leave(string id, long version)
        {
            lock (gate)
            {
                if (!entered || owner != id || epoch != version)
                    throw new InvalidOperationException("Host pump lease is stale.");
                entered = false;
                if (retiring) { owner = null; retiring = false; }
            }
        }
    }

    public sealed class MirrorPumpLease : IDisposable
    {
        private MirrorPumpElection election;
        public readonly string Host;
        public readonly long Epoch;
        internal MirrorPumpLease(MirrorPumpElection election, string host, long epoch)
        { this.election = election; Host = host; Epoch = epoch; }
        public void Dispose()
        {
            // Disposing a lease twice does not release a newer owner's lease.
            var current = System.Threading.Interlocked.Exchange(ref election, null);
            if (current != null) current.Leave(Host, Epoch);
        }
    }
}
