namespace AlphaQuest.Mirroring
{
    using System;
    using System.Collections.Generic;

    // One registration per running chart in the shared runtime. Never infer a
    // chart's position by assigning it the net of a shared account.
    internal sealed class ExecutionBook
    {
        private sealed class Member
        {
            public string Scope;
            public int Position;
            public DateTime At;
            public bool Agrees;
        }

        private readonly Dictionary<object, Member> members = new Dictionary<object, Member>();

        public void Leave(object owner) { lock (members) members.Remove(owner); }

        public bool Read(object owner, string scope, DateTime now, int chart, int strategy,
            out int expected, out bool soleOpen)
        {
            lock (members)
            {
                Member current;
                if (!members.TryGetValue(owner, out current))
                    members.Add(owner, current = new Member());
                current.Scope = scope;
                current.At = now;
                current.Position = strategy;
                current.Agrees = chart == strategy;
                expected = 0;
                soleOpen = strategy != 0;
                foreach (var peer in members.Values)
                {
                    if (peer.Scope != scope) continue;
                    if (!peer.Agrees || now < peer.At || now - peer.At > TimeSpan.FromSeconds(2)) return false;
                    expected = checked(expected + peer.Position);
                    if (peer != current && peer.Position != 0) soleOpen = false;
                }
                return true;
            }
        }
    }

    internal sealed class ExecutionGuard
    {
        private readonly ExecutionBook book;
        private readonly string scope;
        private DateTime? drift, missingExit;
        private int previouslyOwned;
        private int manualFill;
        private DateTime manualAt;
        private double bid, ask;
        private DateTime quotedAt;
        private int firstBar = -1;
        private double blockedHigh, blockedLow;
        private bool initialized;
        public string Halt { get; private set; }
        public bool ExternalFlat { get; private set; }
        public string Block { get; private set; }

        public ExecutionGuard(ExecutionBook book, string scope)
        {
            this.book = book;
            this.scope = scope;
            Block = "Waiting for verified execution data";
        }

        public void Leave() { book.Leave(this); }

        public static void RequirePair(MirrorContractIdentity chart, MirrorContractIdentity target, DateTime date)
        {
            if (chart == null || target == null || chart.Expiry.Date != target.Expiry.Date ||
                chart.Expiry.Date <= date.Date || chart.Tick != target.Tick ||
                chart.Exchange != target.Exchange || chart.Currency != target.Currency ||
                !(chart.SameContract(target) || chart.Root == "NQ" && target.Root == "MNQ" &&
                    chart.PointValue == 20 && target.PointValue == 2 && chart.Tick == .25))
                throw new InvalidOperationException("Use explicit, unexpired matching futures. Check NQ/MNQ expiry and Symbol Mapping.");
        }

        public void Stop(string message)
        {
            Halt = Halt ?? message;
            Block = Halt;
        }

        public void Unavailable(string message)
        {
            Block = Halt ?? message;
            drift = null;
            previouslyOwned = manualFill = 0;
        }

        public void ManualExecution(int signedQuantity, DateTime now)
        {
            manualAt = now;
            manualFill = signedQuantity;
            Stop("Manual execution on the shared contract. Reconcile every chart and working order.");
        }

        public static bool SameExit(MirrorSourceIdentity cancelled, MirrorSourceIdentity replacement,
            int oldCategory, int newCategory, int oldAction, int newAction, int required, int working)
        {
            return cancelled != null && replacement != null && cancelled.Key == replacement.Key &&
                oldCategory == newCategory && oldAction == newAction && required > 0 && required == working;
        }

        // A cancellation can be a normal OCO fill or bracket handoff. Allow
        // those updates to settle before latching a missing-protection alarm.
        public void Protection(DateTime now, bool cancelledExit, bool missing, bool rejected)
        {
            if (rejected) Stop("Order rejected. Check broker exposure and protection immediately.");
            if (!missing) missingExit = null;
            else if (cancelledExit && !missingExit.HasValue) missingExit = now;
            if (missingExit.HasValue && (now - missingExit.Value).TotalSeconds >= 2)
                Stop("Cancelled exit without a working replacement. Check protection immediately.");
        }

        public void Reconcile(DateTime now, int chart, int strategy, int broker, int tracker)
        {
            int expected;
            bool sole;
            if (!book.Read(this, scope, now, chart, strategy, out expected, out sole) || tracker != broker)
            {
                Block = "Strategy or broker snapshots disagree or a peer is stale";
                drift = null;
                return;
            }
            if (broker == expected)
            {
                drift = null;
                previouslyOwned = sole ? strategy : 0;
                Block = Halt;
                return;
            }
            Block = "Broker net differs from the sum of strategy positions";
            if (!drift.HasValue) drift = now;
            if ((now - drift.Value).TotalSeconds >= 1) Stop(Block);
            // Offset strategies can be legitimately net flat. Suppress stale
            // exits only with a corroborated, full external close of the sole
            // open chart. Never submit a corrective trade.
            if (sole && strategy == previouslyOwned && broker == 0 && manualFill == -strategy &&
                now >= manualAt && (now - manualAt).TotalSeconds <= 10)
            {
                ExternalFlat = true;
                Halt = Block = "Broker flat after external close. Strategy still holds a position. Do NOT confirm Close Position while flat.";
            }
        }

        public bool Entries(DateTime now, DateTime chicago, DateTime barTime, int bar,
            bool lastInSession, MirrorQuote quote, double tick, double close, int maxGapTicks)
        {
            if (firstBar < 0) firstBar = bar;
            if (Block != null || Halt != null) return false;
            if (bar <= firstBar) Block = "Waiting for a completed bar after activation";
            else if (lastInSession || Restricted(chicago) || Restricted(barTime))
                Block = "Session cutoff";
            else if (Math.Abs((chicago - barTime).TotalSeconds) > 60)
                Block = "Stale bar or chart clock is not Chicago time";
            else if (maxGapTicks < 1 || maxGapTicks > 100 || !(tick > 0) ||
                !(close > 0) || double.IsInfinity(close) || quote == null ||
                quote.BidTicks <= 0 || quote.AskTicks < quote.BidTicks ||
                now < quote.AtUtc || (now - quote.AtUtc).TotalSeconds > 2)
                Block = "Missing, stale or invalid broker quote or gap limit";
            else
            {
                bid = quote.BidTicks * tick;
                ask = quote.AskTicks * tick;
                quotedAt = quote.AtUtc;
                if (!(Math.Max(Math.Abs(close - bid), Math.Abs(close - ask)) <= maxGapTicks * tick))
                    Block = "Chart and execution prices differ beyond ExecutionMaxGapTicks";
            }
            return Block == null;
        }

        public static bool Restricted(DateTime time)
        {
            int clock = time.Hour * 100 + time.Minute;
            return clock >= 1544 && clock < 1700;
        }

        // Do not recycle a swing already armed on activation, used by a
        // position, or crossed while the chart and broker were out of step.
        public void ObserveSwings(double high, double low, bool holding)
        {
            if (!initialized || holding)
            {
                initialized = true;
                blockedHigh = high;
                blockedLow = low;
            }
        }

        public bool Breakout(DateTime now, bool buy, double level)
        {
            if (!initialized || Block != null || Halt != null || !(level > 0) || double.IsInfinity(level) ||
                now < quotedAt || (now - quotedAt).TotalSeconds > 2) return false;
            if (buy ? level <= ask : level >= bid)
            {
                if (buy) blockedHigh = level;
                else blockedLow = level;
                return false;
            }
            return level != (buy ? blockedHigh : blockedLow);
        }
    }
}
