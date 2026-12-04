namespace AlphaQuest.Mirroring
{
    using System;
    using System.Collections.Generic;
    using System.Runtime.Serialization;
    using System.Globalization;

    public static class MirrorPhysicalIdentity
    {
        public static string Fingerprint(string profile, string account, string mcId, string brokerId, string brokerSymbol, DateTime generated)
        {
            if (string.IsNullOrWhiteSpace(profile) || string.IsNullOrWhiteSpace(account) || string.IsNullOrWhiteSpace(mcId) ||
                string.IsNullOrWhiteSpace(brokerId) || string.IsNullOrWhiteSpace(brokerSymbol) || generated.Year < 1970)
                throw new InvalidOperationException("Physical order identity is incomplete; do not recover it by local ID alone.");
            return Part(profile) + Part(account) + Part(mcId) + Part(brokerId) + Part(brokerSymbol) +
                generated.Ticks.ToString(CultureInfo.InvariantCulture);
        }
        private static string Part(string value) { return value.Length.ToString(CultureInfo.InvariantCulture) + ":" + value; }

        // Only a terminal operator review may compare the stable fields of
        // different generations. Live order binding requires the full identity.
        internal static bool SameBrokerIdentity(string original, string restored)
        {
            int first = IdentityEnd(original), second = IdentityEnd(restored);
            return first > 0 && first == second &&
                string.CompareOrdinal(original, 0, restored, 0, first) == 0;
        }

        private static int IdentityEnd(string fingerprint)
        {
            if (string.IsNullOrEmpty(fingerprint)) return -1;
            int offset = 0;
            for (int field = 0; field < 5; field++)
            {
                int separator = fingerprint.IndexOf(':', offset), length;
                if (separator < offset || !int.TryParse(fingerprint.Substring(offset, separator - offset),
                    NumberStyles.None, CultureInfo.InvariantCulture, out length) || length <= 0 ||
                    length > fingerprint.Length - separator - 1) return -1;
                offset = separator + 1 + length;
            }
            long ticks;
            return long.TryParse(fingerprint.Substring(offset), NumberStyles.None, CultureInfo.InvariantCulture, out ticks) &&
                ticks >= new DateTime(1970, 1, 1).Ticks && ticks <= DateTime.MaxValue.Ticks ? offset : -1;
        }
    }

    // Native IDs are activation-scoped, not the persisted strategy instance ID.
    // Bootstrap them only from an accepted, exactly matching authored wire order.
    [DataContract]
    public sealed class MirrorSourceIdentity
    {
        [DataMember] public string Profile, Account, Workspace, StrategyId;
        [DataMember] public int ChartId;
        public string Key
        {
            get
            {
                if (string.IsNullOrWhiteSpace(Profile) || string.IsNullOrWhiteSpace(Account) ||
                    string.IsNullOrWhiteSpace(Workspace) || string.IsNullOrWhiteSpace(StrategyId) || ChartId <= 0)
                    throw new ArgumentException("Native source identity is incomplete.");
                // Length prefixes avoid collisions in user-supplied names.
                return Part(Profile) + Part(Account) + Part(Workspace) + Part(StrategyId) + ChartId.ToString(CultureInfo.InvariantCulture);
            }
        }
        private static string Part(string value) { return value.Length.ToString(CultureInfo.InvariantCulture) + ":" + value; }
    }

    public sealed class MirrorSourceIdentityRegistry
    {
        private readonly int capacity;
        private readonly Dictionary<string, HashSet<string>> owners = new Dictionary<string, HashSet<string>>(StringComparer.Ordinal);
        public MirrorSourceIdentityRegistry(int capacity = 4096)
        {
            if (capacity < 1) throw new ArgumentOutOfRangeException("capacity");
            this.capacity = capacity;
        }
        public int Count { get { return owners.Count; } }

        public bool BindAuthored(MirrorSourceIdentity source, string wireName, bool manual,
            MirrorState state, MirrorOrder authored, MirrorOrder observed)
        {
            if (manual || state != MirrorState.Working && state != MirrorState.Filled ||
                authored == null || observed == null || authored.Withdrawn ||
                authored.Key != observed.Key || !authored.SameTerms(observed)) return false;
            Guid instance;
            if (!Guid.TryParseExact(authored.Instance, "N", out instance) ||
                wireName != MirrorWireIdentity.For(authored)) return false;
            string key = source.Key;
            HashSet<string> existing;
            if (owners.TryGetValue(key, out existing))
            {
                if (!existing.Contains(authored.Instance) && existing.Count >= MirrorEngine.MaximumRoutes)
                    throw new InvalidOperationException("Ambiguous native source claimant capacity reached.");
                existing.Add(authored.Instance);
                if (existing.Count != 1)
                    throw new InvalidOperationException("Native source identity is ambiguous across strategy instances; native exits cannot be attributed to either claimant.");
                return true;
            }
            if (owners.Count >= capacity)
                throw new InvalidOperationException("Native source identity capacity reached; retain unresolved attribution until settled epochs can be archived.");
            owners.Add(key, new HashSet<string> { authored.Instance });
            return true;
        }

        // This establishes an owner only. The caller must independently match a
        // native order against that owner's authored instruction and trade.
        public string Owner(MirrorSourceIdentity source, bool manual)
        {
            if (manual || source == null) return null;
            HashSet<string> candidates;
            if (!owners.TryGetValue(source.Key, out candidates)) return null;
            if (candidates.Count != 1)
                throw new InvalidOperationException("Native source identity is ambiguous; do not attribute a native exit by first registration.");
            foreach (string candidate in candidates) return candidate;
            return null;
        }
    }

    // Ownership is necessary but insufficient: a physical native exit must also
    // match a current authored instruction and the selected trade's own fills.
    // No price rounding convention is guessed. Unsupported off-grid distances
    // remain unresolved until the installed host's convention is qualified.
    public static class MirrorNativeMatcher
    {
        public static MirrorOrder Match(MirrorNativeDirective instruction, string attributedOwner,
            string physicalName, MirrorOrder actual, int leaderNet, double entryAverageTicks, MirrorOrder previous)
        {
            instruction.Validate();
            string expectedName = instruction.Kind == MirrorNativeKind.StopLoss ? "Stop Loss" :
                instruction.Kind == MirrorNativeKind.ProfitTarget ? "Profit Target" : "End of Day Exit";
            if (!instruction.Wanted || attributedOwner != instruction.Instance || physicalName != expectedName ||
                actual == null || actual.Instance != instruction.Instance || actual.Trade != instruction.Trade ||
                !actual.Exit || leaderNet == 0 || actual.Side != -Math.Sign(leaderNet) ||
                actual.Quantity != Math.Abs((long)leaderNet) || actual.Withdrawn || actual.SourceTifPending)
                throw new InvalidOperationException("Native exit does not match the authored instruction and attributed trade exposure.");
            MirrorKind category = instruction.Kind == MirrorNativeKind.StopLoss ? MirrorKind.Stop :
                instruction.Kind == MirrorNativeKind.ProfitTarget ? MirrorKind.Limit : MirrorKind.Market;
            if (actual.Kind != category) throw new InvalidOperationException("Native exit category differs from its instruction.");
            if (instruction.Kind != MirrorNativeKind.SessionExit)
            {
                if (double.IsNaN(entryAverageTicks) || double.IsInfinity(entryAverageTicks) || entryAverageTicks <= 0)
                    throw new InvalidOperationException("Native exit needs an attributable entry price basis.");
                double distance = instruction.Amount / (instruction.ChartPointValue * instruction.Tick);
                if (instruction.Mode == MirrorNativeMode.PerPosition) distance /= Math.Abs((long)leaderNet);
                double expected = entryAverageTicks + Math.Sign(leaderNet) * distance *
                    (instruction.Kind == MirrorNativeKind.ProfitTarget ? 1 : -1);
                long ticks = checked((long)Math.Round(expected));
                if (Math.Abs(expected - ticks) > .000001 || ticks <= 0 ||
                    (category == MirrorKind.Stop ? actual.StopTicks : actual.LimitTicks) != ticks)
                    throw new InvalidOperationException("Native exit price differs from the source instruction; rounding or an external edit requires review.");
            }
            var result = actual.Copy();
            result.BaseName = "native:" + instruction.Kind;
            result.Name = result.BaseName + "#" + instruction.Generation.ToString(CultureInfo.InvariantCulture);
            result.Generation = instruction.Generation;
            result.NativeKind = instruction.Kind;
            result.Revision = previous == null ? 1 : previous.Revision + (previous.SameTerms(result) ? 0 : 1);
            if (previous != null && previous.Key != result.Key)
                throw new InvalidOperationException("A new native generation requires a new logical identity.");
            result.Validate();
            return result;
        }
    }

    // Initial qualified contract admission is explicit, dated futures. A root
    // alias or a synthetic native mapping key is insufficient contract proof.
    [DataContract]
    public sealed class MirrorContractIdentity
    {
        [DataMember] public string Symbol, Root, Exchange, Currency;
        [DataMember] public DateTime Expiry;
        [DataMember] public double Tick, PointValue;
        public string Key { get { return Part(Exchange) + Part(Root) + Expiry.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) + Part(Currency); } }
        private static string Part(string value) { return value.Length.ToString(CultureInfo.InvariantCulture) + ":" + value; }
        public static MirrorContractIdentity Future(string symbol, string root, string exchange, string currency,
            DateTime expiry, double minimumMove, double fractionalScale, double pointValue)
        {
            double tick = minimumMove * fractionalScale;
            if (string.IsNullOrWhiteSpace(symbol) || string.IsNullOrWhiteSpace(root) || string.IsNullOrWhiteSpace(exchange) ||
                string.IsNullOrWhiteSpace(currency) || expiry.Year < 1970 || minimumMove <= 0 || fractionalScale <= 0 ||
                tick <= 0 || double.IsNaN(tick) || double.IsInfinity(tick) || pointValue <= 0 || double.IsNaN(pointValue) || double.IsInfinity(pointValue))
                throw new ArgumentException("Actual futures contract metadata is incomplete.");
            string year = expiry.Year.ToString("0000", CultureInfo.InvariantCulture);
            string month = "FGHJKMNQUVXZ".Substring(expiry.Month - 1, 1);
            bool explicitName = symbol == root + month + year.Substring(3) || symbol == root + month + year.Substring(2) || symbol == root + month + year;
            if (!explicitName)
                throw new InvalidOperationException("Map the chart to an explicit dated futures contract; this symbol naming convention has not been qualified.");
            return new MirrorContractIdentity { Symbol = symbol, Root = root, Exchange = exchange, Currency = currency,
                Expiry = DateTime.SpecifyKind(expiry.Date, DateTimeKind.Unspecified), Tick = tick, PointValue = pointValue };
        }
        public bool SameContract(MirrorContractIdentity other)
        {
            return other != null && Root == other.Root && Exchange == other.Exchange && Expiry == other.Expiry &&
                Currency == other.Currency && Tick == other.Tick && PointValue == other.PointValue;
        }
        public MirrorContractIdentity Copy()
        { return (MirrorContractIdentity)MemberwiseClone(); }
    }

    // Pure, durable admission evidence. No chart, SDK manager or native symbol
    // object is retained to interpret a follower's already mapped executions.
    [DataContract]
    public sealed class MirrorSourceContext
    {
        [DataMember] public string Profile, Account;
        [DataMember] public MirrorContractIdentity Contract;
        public MirrorSourceContext Copy()
        { return new MirrorSourceContext { Profile = Profile, Account = Account, Contract = Contract.Copy() }; }
        public bool Same(MirrorSourceContext other)
        { return other != null && Profile == other.Profile && Account == other.Account && Contract.Symbol == other.Contract.Symbol && Contract.SameContract(other.Contract); }
    }
}
