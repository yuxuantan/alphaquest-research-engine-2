// Shared C# 5 code for the AQMultiAccountRouting function assembly.
namespace AlphaQuest.Mirroring
{
    using System;
    using System.Collections.Generic;
    using System.IO;
    using System.Linq;
    using System.Runtime.Serialization;
    using System.Runtime.Serialization.Json;
    using System.Text;
    using System.Xml;
    using System.IO.Compression;

    public enum MirrorKind { Market, Stop, Limit, StopLimit }
    public enum MirrorState { Working, Filled, Cancelled, Rejected, Unknown, Pending }
    public enum MirrorAction { Place, Modify, Cancel }
    public enum RecoveryChoice { ContinuePaused, Join, Skip }
    public enum MirrorUiAction { Read, Configure, Recover, Resolve, Resume, Detach, AttributeFollowerClose, NewCopyIdentity, AdoptRevision, ReconcileCancelledEntries }
    public enum MirrorNativeKind { StopLoss, ProfitTarget, SessionExit }
    public enum MirrorNativeMode { PerContract, PerPosition }
    public enum MirrorQuantityMode { CopyLeader, FixedInitial, Multiplier }

    // Installed MC 17 truncates managed order names at 31 characters. Keep the
    // complete logical identity in the journal; use a stable 128-bit digest on
    // the wire. Revisions retain the tag, new generations/episodes do not.
    public static class MirrorWireIdentity
    {
        private static string Token(string value)
        {
            using (var hash = System.Security.Cryptography.SHA256.Create())
                return Convert.ToBase64String(hash.ComputeHash(Encoding.UTF8.GetBytes(value)), 0, 16)
                    .TrimEnd('=').Replace('+', '-').Replace('/', '_');
        }
        internal static string Prefix(string instance) { return "AQ" + Token(instance).Substring(0, 6) + "_"; }
        public static string For(MirrorOrder order)
        {
            if (order == null || string.IsNullOrEmpty(order.Instance) || string.IsNullOrEmpty(order.Trade) || string.IsNullOrEmpty(order.Name))
                throw new ArgumentException("A wire tag requires the complete logical order identity.");
            return Prefix(order.Instance) + Token(order.Key);
        }
        public static bool BelongsTo(string name, string instance)
        { return name != null && name.StartsWith(Prefix(instance), StringComparison.Ordinal); }
    }

    [DataContract]
    public sealed class MirrorNativeDirective
    {
        [DataMember] public string Instance, Trade;
        [DataMember] public MirrorNativeKind Kind;
        [DataMember] public MirrorNativeMode Mode;
        [DataMember] public double Amount, ChartPointValue, Tick;
        [DataMember] public long Revision;
        [DataMember] public int Generation = 1;
        [DataMember] public bool Wanted = true;
        [DataMember(EmitDefaultValue = false)] internal string ReversalOpeningKey;
        public string Key { get { return Instance + "/" + Trade + "/native:" + Kind + "#" + Generation; } }
        public MirrorNativeDirective Copy() { return (MirrorNativeDirective)MemberwiseClone(); }
        public bool SameTerms(MirrorNativeDirective other)
        {
            return other != null && Instance == other.Instance && Trade == other.Trade && Kind == other.Kind && Mode == other.Mode &&
                Amount == other.Amount && ChartPointValue == other.ChartPointValue && Tick == other.Tick && Generation == other.Generation && Wanted == other.Wanted;
        }
        public void Validate()
        {
            if (string.IsNullOrWhiteSpace(Instance) || string.IsNullOrWhiteSpace(Trade) || Revision < 1 || Generation < 1 ||
                !Enum.IsDefined(typeof(MirrorNativeKind), Kind) || !Enum.IsDefined(typeof(MirrorNativeMode), Mode) ||
                double.IsNaN(Amount) || double.IsInfinity(Amount) || Amount < 0 ||
                ChartPointValue <= 0 || double.IsNaN(ChartPointValue) || double.IsInfinity(ChartPointValue) ||
                Tick <= 0 || double.IsNaN(Tick) || double.IsInfinity(Tick))
                throw new ArgumentException("Native directive requires explicit source identity, mode, amount and chart units.");
        }
    }

    public static class MirrorPrices
    {
        public static double ChartTick(double minimumMove, double scaleDenominator)
        {
            // IInstrumentSettings observed on the 17.0.30471 host reports
            // NQ as MinMove=25, PriceScale=100. This is distinct from the
            // fractional scale described for MTPA_MCSymbolInfo2 in SDK docs.
            double tick = minimumMove / scaleDenominator;
            if (minimumMove <= 0 || scaleDenominator <= 0 || tick <= 0 ||
                double.IsNaN(tick) || double.IsInfinity(tick) || double.IsInfinity(scaleDenominator))
                throw new ArgumentException("Chart instrument settings require a finite positive tick size.");
            return tick;
        }
    }

    public sealed class MirrorUiRequest
    {
        public MirrorUiAction Action;
        internal long CreatedTimestamp = System.Diagnostics.Stopwatch.GetTimestamp();
        internal bool LookupExpired
        {
            get { return System.Diagnostics.Stopwatch.GetTimestamp() - CreatedTimestamp >= 10L * System.Diagnostics.Stopwatch.Frequency; }
        }
        public string Route, Trade, Command, BrokerKey, DuplicateInstance, RevisionChoice;
        public DateTime? ObservedJoinAtUtc;
        internal MirrorHistoryStore.Lookup CloseHistory;
        public bool ProvenNotSent, OperatorConfirmed;
        public RecoveryChoice Choice;
        public CorrectionPolicy Policy;
        public Action<MirrorUiState> Reply;
    }

    public sealed class MirrorUiState
    {
        public MirrorRoute[] Routes = new MirrorRoute[0];
        public Dictionary<string, string> OrderStatuses = new Dictionary<string, string>();
        public Dictionary<MirrorTrade, string> CorrectionStatuses = new Dictionary<MirrorTrade, string>();
        public Dictionary<MirrorTrade, string> AdoptableRevisions = new Dictionary<MirrorTrade, string>();
        public Dictionary<MirrorTrade, string> CancellationReviews = new Dictionary<MirrorTrade, string>();
        public MirrorCommand[] Commands = new MirrorCommand[0];
        public Func<string, string, long> ExportAudit;
        public string Message;
        public string DuplicateInstance;
        public bool ObservationOnly = true;
    }

    [DataContract]
    public sealed class MirrorOrder
    {
        [DataMember] public string Instance, Trade, Name, Contract, Tif = "DAY", Group, BaseName;
        [DataMember(EmitDefaultValue = false)] public string ReversalPeer;
        [DataMember(EmitDefaultValue = false)] public int CombinedReversalQuantity;
        [DataMember] public int Generation = 1;
        [DataMember] public long Revision, StopTicks, LimitTicks;
        [DataMember] public int Side, Quantity;
        [DataMember] public bool Exit, Withdrawn;
        // Projection metadata for a queued revision, not a source broker term.
        [DataMember(EmitDefaultValue = false)] public bool FullFollowerExit;
        [DataMember] public bool SourceTifPending;
        [DataMember] public MirrorKind Kind;
        [DataMember] public MirrorNativeKind? NativeKind;
        [DataMember] public DateTime? Expiry;
        private string cachedInstance, cachedTrade, cachedName, cachedTradeKey, cachedKey;
        public string TradeKey
        {
            get
            {
                if (cachedTradeKey == null || cachedInstance != Instance || cachedTrade != Trade)
                {
                    cachedInstance = Instance; cachedTrade = Trade;
                    cachedTradeKey = Instance + "/" + Trade; cachedKey = null;
                }
                return cachedTradeKey;
            }
        }
        public string Key
        {
            get
            {
                string tradeKey = TradeKey;
                if (cachedKey == null || cachedName != Name)
                { cachedName = Name; cachedKey = tradeKey + "/" + Name; }
                return cachedKey;
            }
        }
        public MirrorOrder Copy() { return (MirrorOrder)MemberwiseClone(); }
        public bool SameTerms(MirrorOrder other)
        {
            return SameNonPriceTerms(other) && StopTicks == other.StopTicks && LimitTicks == other.LimitTicks;
        }
        internal bool SameNonPriceTerms(MirrorOrder other)
        {
            return other != null && Contract == other.Contract && Tif == other.Tif &&
                Group == other.Group && Expiry == other.Expiry && Side == other.Side && Quantity == other.Quantity &&
                Exit == other.Exit && Kind == other.Kind && NativeKind == other.NativeKind && Withdrawn == other.Withdrawn;
        }
        internal bool SameWorkingSlot(MirrorOrder other)
        {
            return other != null && !Withdrawn && !other.Withdrawn && !SourceTifPending && !other.SourceTifPending &&
                Key == other.Key && Kind == other.Kind && NativeKind == other.NativeKind && Contract == other.Contract &&
                Side == other.Side && Exit == other.Exit && Group == other.Group;
        }
        public void Validate()
        {
            if (string.IsNullOrWhiteSpace(Instance) || string.IsNullOrWhiteSpace(Trade) || string.IsNullOrWhiteSpace(Name) ||
                string.IsNullOrWhiteSpace(Contract) || string.IsNullOrWhiteSpace(Tif) ||
                Side != 1 && Side != -1 || Quantity <= 0 || Revision < 1)
                throw new ArgumentException("An order needs identity, contract, side, quantity and revision.");
            if (Tif == "GTD" && Expiry.GetValueOrDefault() == DateTime.MinValue)
                throw new ArgumentException("A GTD order needs its strategy-authored expiry.");
            if (NativeKind.HasValue && (!Exit || !Enum.IsDefined(typeof(MirrorNativeKind), NativeKind.Value)))
                throw new ArgumentException("Native instructions can authorize exit orders only.");
        }
    }

    public static class MirrorNativeTopology
    {
        // Removing/adding an optional native peer can make MultiCharts cancel
        // the old OCO pair and accept a new physical order for the retained leg.
        // A new group ID alone is never proof of an authored change.
        public static bool AuthorizesGroupChange(MirrorOrder previous, MirrorOrder actual,
            IEnumerable<MirrorNativeDirective> instructions)
        {
            if (previous == null || actual == null || !previous.NativeKind.HasValue ||
                previous.NativeKind == MirrorNativeKind.SessionExit || previous.Group == actual.Group) return false;
            int wanted = 0;
            foreach (var rule in instructions)
                if (rule.Wanted && rule.Instance == previous.Instance && rule.Trade == previous.Trade &&
                    (rule.Kind == MirrorNativeKind.StopLoss || rule.Kind == MirrorNativeKind.ProfitTarget)) ++wanted;
            bool pair = actual.Group != null;
            if (wanted < 1 || wanted > 2 || pair != (wanted == 2)) return false;
            // The exact owner, price, quantity and current cash instruction
            // must independently pass Match before invoking this predicate.
            return (previous.Group != null) != pair || previous.Quantity != actual.Quantity ||
                previous.StopTicks != actual.StopTicks || previous.LimitTicks != actual.LimitTicks;
        }

    }

    [DataContract]
    public sealed class CorrectionPolicy
    {
        [DataMember] public bool Entries, Exits;
        [DataMember] public int EntryDelayMs, ExitDelayMs, MaximumAgeMs = 30000;
        [DataMember] public int MaximumDeviationTicks = 4, QuoteAgeMs = 1000, CommandTimeoutMs = 10000;
        [DataMember(EmitDefaultValue = false)] public MirrorQuantityMode QuantityMode;
        [DataMember(EmitDefaultValue = false)] public int FixedQuantity = 1, MultiplierThousandths = 1000;
        public CorrectionPolicy Copy() { return (CorrectionPolicy)MemberwiseClone(); }
        public void Validate()
        {
            if (!Enum.IsDefined(typeof(MirrorQuantityMode), QuantityMode) ||
                QuantityMode == MirrorQuantityMode.FixedInitial && (FixedQuantity < 1 || FixedQuantity > 100000) ||
                QuantityMode == MirrorQuantityMode.Multiplier && (MultiplierThousandths < 1 || MultiplierThousandths > 1000000))
                throw new ArgumentException("Choose copy leader, 1–100,000 initial contracts, or a multiplier from 0.001 to 1,000.");
            if (EntryDelayMs < 0 || ExitDelayMs < 0 || MaximumAgeMs < Math.Max(EntryDelayMs, ExitDelayMs) ||
                MaximumDeviationTicks < 0 || QuoteAgeMs <= 0 || CommandTimeoutMs <= 0)
                throw new ArgumentException("Invalid correction delay, age, deviation or acknowledgement deadline.");
        }
    }

    public sealed class MirrorQuote
    {
        public long BidTicks, AskTicks;
        public DateTime AtUtc;
    }

    [DataContract]
    public sealed class MirrorCorrectionCheck
    {
        [DataMember] public long CheckedUtcTicks, QuoteUtcTicks, WindowStartUtcTicks, BidTicks, AskTicks;
        [DataMember] public double ReferenceTicks;
        [DataMember] public int GraceMs, MaximumAgeMs, MaximumQuoteAgeMs, MaximumDeviationTicks;
        [DataMember] public bool ExplicitJoin;
        [DataMember(EmitDefaultValue = false)] public double? AverageFillTicks, SlippageTicks;

        internal MirrorCorrectionCheck WithFill(int side, double? average)
        {
            var copy = (MirrorCorrectionCheck)MemberwiseClone();
            copy.AverageFillTicks = average;
            copy.SlippageTicks = side * (average - (side > 0 ? AskTicks : BidTicks));
            return copy;
        }
    }

    public sealed class MirrorObservation
    {
        public string BrokerKey;
        public string PhysicalFingerprint;
        public string GroupKey;
        public MirrorOrder Terms;
        public long Sequence;
        public int Filled;
        public double? AverageTicks;
        public MirrorState State;
        public DateTime AtUtc;
        public bool External;
        public bool OcoReduction;
    }

    internal sealed class MirrorCombinedEntryRequest
    {
        public string OrderKey, BrokerKey, Fingerprint;
        public int SignedPosition;
        public DateTime FilledUtc, DeadlineUtc;
    }

    [DataContract]
    public sealed class MirrorCommand
    {
        [IgnoreDataMember] internal string PlacementGroup;
        [DataMember] public string Id, Route, OrderKey, BrokerKey;
        [DataMember] public MirrorAction Action;
        [DataMember] public MirrorOrder Order;
        [DataMember] public DateTime AtUtc;
        [DataMember] public bool Correction, Taken;
        [DataMember] public string Failure;
        [DataMember] public long DurableSequence;
        [DataMember] public string[] CandidateKeys;
        public MirrorCommand Copy()
        {
            var copy = (MirrorCommand)MemberwiseClone();
            copy.Order = Order.Copy();
            copy.CandidateKeys = CandidateKeys == null ? null : (string[])CandidateKeys.Clone();
            return copy;
        }
    }

    [DataContract]
    public sealed class MirrorTicket
    {
        [IgnoreDataMember] public bool Dirty = true;
        [IgnoreDataMember] public HashSet<string> UnprovenLeaderIds = new HashSet<string>();
        [IgnoreDataMember] public HashSet<string> UnprovenFollowerIds = new HashSet<string>();
        [DataMember] public MirrorOrder Desired, Accepted, LeaderAccepted;
        [DataMember(EmitDefaultValue = false)] public int SizingIndex;
        [DataMember(EmitDefaultValue = false)] public bool FullPositionExit;
        // Copy on write so journal records handed to the writer keep their exact sequence.
        internal const int MaximumWorkingAmendments = 128;
        [DataMember(Name = "PriceAmendments", EmitDefaultValue = false)] public MirrorOrder[] WorkingAmendments;
        internal void PopWorkingAmendment()
        {
            WorkingAmendments = WorkingAmendments.Length == 1 ? null : WorkingAmendments.Skip(1).ToArray();
            Dirty = true;
        }
        internal void QueueWorkingAmendment()
        {
            if (WorkingAmendments == null && Desired.SameTerms(LeaderAccepted)) return;
            int count = WorkingAmendments == null ? 0 : WorkingAmendments.Length;
            if (count >= MaximumWorkingAmendments) throw new InvalidOperationException("Confirmed amendment backlog is full.");
            var next = new MirrorOrder[count + 1];
            if (count != 0) Array.Copy(WorkingAmendments, next, count);
            next[count] = FullPositionExit ? Desired.Copy() : Desired;
            if (FullPositionExit) next[count].FullFollowerExit = true;
            WorkingAmendments = next;
        }
        [DataMember] public string LeaderKey, FollowerKey, Pending;
        [DataMember] public int LeaderFilled, FollowerFilled;
        [DataMember] public double LeaderFillValue, FollowerFillValue;
        [DataMember(EmitDefaultValue = false)] public double? CombinedReversalValue;
        [DataMember(EmitDefaultValue = false)] public int CombinedReversalFilled;
        [DataMember(EmitDefaultValue = false)] public int UnpricedLeaderFilled;
        [DataMember(EmitDefaultValue = false)] public DateTime? StrategyBrokerBasisUtc;
        [DataMember(EmitDefaultValue = false)] public MirrorCorrectionCheck CorrectionCheck;
        [DataMember] public long LeaderSequence, FollowerSequence;
        [DataMember] public MirrorState LeaderState, FollowerState;
        [DataMember] public bool LeaderSeen, FollowerSeen, External, Closed, Correction;
        [DataMember] public int Replacements, HistoricalFilled;
        [DataMember] public bool ReplaceAfterCancel;
        [DataMember] public bool PendingLeaderCancellation;
        [DataMember] public bool JoinSuppressed;
        // Confirmed recovery fills allocated to this entry replace its missed
        // executions, while its unfilled remainder retains the authored terms.
        [DataMember] public int EntryCorrectionFilled;
        [DataMember] public bool LeaderCancellationEligible;
        [DataMember] public Dictionary<string, int> LeaderFills = new Dictionary<string, int>();
        [DataMember] public Dictionary<string, double> LeaderValues = new Dictionary<string, double>();
        [DataMember] public Dictionary<string, int> FollowerFills = new Dictionary<string, int>();
        [DataMember] public Dictionary<string, MirrorOrder> LeaderPhysicalTerms = new Dictionary<string, MirrorOrder>();
        [DataMember] public Dictionary<string, string> LeaderFingerprints = new Dictionary<string, string>();
        [DataMember] public Dictionary<string, string> FollowerFingerprints = new Dictionary<string, string>();
        [DataMember] public Dictionary<string, string> LeaderOcoIds = new Dictionary<string, string>();
        // Broker ReduceSize updates are not new strategy instructions. Retain
        // the last acknowledged authored terms and consume each peer fill once.
        [DataMember(EmitDefaultValue = false)] public MirrorOrder LeaderAuthored;
        [DataMember] public Dictionary<string, int> LeaderOcoWatermarks = new Dictionary<string, int>();
        [DataMember] public Dictionary<string, string> FollowerOcoIds = new Dictionary<string, string>();
        [DataMember] public Dictionary<string, MirrorOrder> FollowerPhysicalTerms = new Dictionary<string, MirrorOrder>();
        [DataMember] public Dictionary<string, int> FollowerOcoWatermarks = new Dictionary<string, int>();
        [DataMember] public DateTime? LeaderEventUtc;
        [DataMember] public DateTime ChangedUtc;
        [DataMember(EmitDefaultValue = false)] public DateTime? CancellationReviewedUtc;
        [DataMember(EmitDefaultValue = false)] public string ReviewedLeaderCancellation, ReviewedFollowerCancellation;
        private MirrorTicket lastJournalSnapshot;

        public MirrorTicket Copy() { return Snapshot(null); }

        // Full journal records can still be held by the live reducer. The
        // checkpoint writer owns these two maps before applying compact
        // amendments in place. Every other map is read-only in that path.
        internal MirrorTicket ForCheckpoint()
        {
            var copy = (MirrorTicket)MemberwiseClone();
            copy.lastJournalSnapshot = null;
            if (LeaderPhysicalTerms != null) copy.LeaderPhysicalTerms = new Dictionary<string, MirrorOrder>(LeaderPhysicalTerms);
            if (FollowerPhysicalTerms != null) copy.FollowerPhysicalTerms = new Dictionary<string, MirrorOrder>(FollowerPhysicalTerms);
            return copy;
        }

        internal MirrorTicket CopyForSourceAcceptance()
        {
            var copy = (MirrorTicket)MemberwiseClone();
            copy.lastJournalSnapshot = null;
            copy.LeaderPhysicalTerms = new Dictionary<string, MirrorOrder>(LeaderPhysicalTerms);
            return copy;
        }
        internal MirrorTicket CopyForFollowerAcceptance()
        {
            var copy = (MirrorTicket)MemberwiseClone();
            copy.lastJournalSnapshot = null;
            copy.FollowerPhysicalTerms = new Dictionary<string, MirrorOrder>(FollowerPhysicalTerms);
            return copy;
        }
        internal MirrorTicket WithPendingAmendment(MirrorCommand command, bool owned = false)
        {
            if (Pending != null || FollowerKey == null || FollowerKey != command.BrokerKey ||
                Desired.Key != command.OrderKey || command.Action != MirrorAction.Modify || command.Taken || command.Failure != null)
                throw new IOException("Durable amendment intent differs from its working physical order.");
            var copy = owned ? this : (MirrorTicket)MemberwiseClone();
            copy.lastJournalSnapshot = null; copy.Pending = command.Id;
            return copy;
        }

        internal MirrorTicket ReplayRevision(MirrorOrder order, DateTime atUtc, bool owned)
        {
            if (order.Key != Desired.Key || order.Contract != Desired.Contract || order.Side != Desired.Side ||
                order.Exit != Desired.Exit || order.Revision <= Desired.Revision)
                throw new IOException("Source revision differs from its retained order identity or sequence.");
            var copy = owned ? this : (MirrorTicket)MemberwiseClone();
            copy.lastJournalSnapshot = null; copy.Desired = order; copy.ChangedUtc = atUtc;
            return copy;
        }

        internal MirrorTicket FreezeForJournal()
        {
            lastJournalSnapshot = Snapshot(lastJournalSnapshot);
            return lastJournalSnapshot;
        }

        private static Dictionary<string, T> FreezeMap<T>(Dictionary<string, T> current, Dictionary<string, T> previous)
        {
            if (previous != null && current.Count == previous.Count)
            {
                bool same = true;
                foreach (var pair in current)
                {
                    T value;
                    if (previous.TryGetValue(pair.Key, out value) && EqualityComparer<T>.Default.Equals(value, pair.Value)) continue;
                    same = false;
                    break;
                }
                if (same) return previous;
            }
            return new Dictionary<string, T>(current);
        }

        private MirrorTicket Snapshot(MirrorTicket previous)
        {
            var copy = (MirrorTicket)MemberwiseClone();
            // Only the live ticket retains its latest immutable journal view.
            // Breaking this reference also bounds memory across long revision histories.
            copy.lastJournalSnapshot = null;
            copy.LeaderFills = FreezeMap(LeaderFills, previous == null ? null : previous.LeaderFills);
            copy.LeaderValues = FreezeMap(LeaderValues, previous == null ? null : previous.LeaderValues);
            copy.FollowerFills = FreezeMap(FollowerFills, previous == null ? null : previous.FollowerFills);
            copy.LeaderPhysicalTerms = FreezeMap(LeaderPhysicalTerms, previous == null ? null : previous.LeaderPhysicalTerms);
            copy.LeaderFingerprints = FreezeMap(LeaderFingerprints, previous == null ? null : previous.LeaderFingerprints);
            copy.FollowerFingerprints = FreezeMap(FollowerFingerprints, previous == null ? null : previous.FollowerFingerprints);
            copy.LeaderOcoIds = FreezeMap(LeaderOcoIds, previous == null ? null : previous.LeaderOcoIds);
            copy.LeaderOcoWatermarks = LeaderOcoWatermarks == null ? new Dictionary<string, int>() :
                FreezeMap(LeaderOcoWatermarks, previous == null ? null : previous.LeaderOcoWatermarks);
            copy.FollowerOcoIds = FreezeMap(FollowerOcoIds, previous == null ? null : previous.FollowerOcoIds);
            copy.FollowerPhysicalTerms = FreezeMap(FollowerPhysicalTerms, previous == null ? null : previous.FollowerPhysicalTerms);
            copy.FollowerOcoWatermarks = FreezeMap(FollowerOcoWatermarks, previous == null ? null : previous.FollowerOcoWatermarks);
            return copy;
        }
    }

    [DataContract]
    public sealed class MirrorTrade
    {
        [IgnoreDataMember] public bool Dirty = true;
        [DataMember] public string Key, Contract;
        [DataMember] public int LeaderNet, FollowerNet;
        // Zero denominator is the historical 1:1 law. Once bound, these integers
        // and the policy are immutable for this episode, including after restart.
        [DataMember(EmitDefaultValue = false)] public int SizeNumerator, SizeDenominator, InitialLeaderQuantity;
        [DataMember(EmitDefaultValue = false)] public int LeaderEntered, LeaderExited, EntrySide;
        public int ScaleQuantity(int quantity)
        {
            if (quantity < 0) throw new ArgumentOutOfRangeException("quantity");
            return SizeDenominator == 0 ? quantity : checked((int)((long)quantity * SizeNumerator / SizeDenominator));
        }
        public int ExpectedFollowerNet
        {
            get { return SizeDenominator == 0 ? LeaderNet : checked(EntrySide * (ScaleQuantity(LeaderEntered) - ScaleQuantity(LeaderExited))); }
        }
        internal void BindQuantity(MirrorOrder accepted)
        {
            if (accepted.Exit || SizeDenominator != 0 || Policy.QuantityMode == MirrorQuantityMode.CopyLeader) return;
            InitialLeaderQuantity = accepted.Quantity;
            SizeNumerator = Policy.QuantityMode == MirrorQuantityMode.FixedInitial ? Policy.FixedQuantity : Policy.MultiplierThousandths;
            SizeDenominator = Policy.QuantityMode == MirrorQuantityMode.FixedInitial ? accepted.Quantity : 1000;
            EntrySide = accepted.Side;
            Dirty = true;
        }
        internal void RecordLeaderFill(MirrorOrder order, int delta)
        {
            LeaderNet = checked(LeaderNet + order.Side * delta);
            if (SizeDenominator != 0)
            {
                // Opposing resting entry alternatives can be acknowledged in
                // either order. Direction comes from the first executing leg.
                if (LeaderEntered == 0 && LeaderExited == 0) EntrySide = order.Side;
                if (order.Side == EntrySide) LeaderEntered = checked(LeaderEntered + delta);
                else LeaderExited = checked(LeaderExited + delta);
            }
        }
        [DataMember] public bool External, AwaitingJoin, Skipped, Terminal;
        [DataMember] public bool Detached;
        [DataMember] public Dictionary<string, long> InterventionRevisions;
        [DataMember] public long InterventionObservation;
        [DataMember] public bool JoinApproved;
        [DataMember] public bool Correcting;
        [DataMember] public DateTime? JoinAtUtc;
        [DataMember] public CorrectionPolicy JoinPolicy;
        [DataMember] public DateTime ChangedUtc;
        [DataMember] public double? ReferenceTicks;
        [DataMember] public CorrectionPolicy Policy;
        public MirrorTrade Copy()
        {
            var copy = (MirrorTrade)MemberwiseClone();
            copy.Policy = Policy.Copy();
            copy.JoinPolicy = JoinPolicy == null ? null : JoinPolicy.Copy();
            if (InterventionRevisions != null) copy.InterventionRevisions = new Dictionary<string, long>(InterventionRevisions);
            return copy;
        }
    }

    [DataContract]
    public sealed class MirrorRoute
    {
        [IgnoreDataMember] internal bool AwaitingEvent;
        [IgnoreDataMember] internal string FollowerProfile;
        [IgnoreDataMember] internal bool? LastTransmissionPermission;
        [DataMember] public string Key, Instance, Destination;
        [DataMember] public long LastEpisode;
        [DataMember] public bool Paused, Disconnected, Disabled;
        [DataMember] public string Reason;
        [DataMember] public CorrectionPolicy Policy;
        [DataMember] public Dictionary<string, MirrorTicket> Tickets = new Dictionary<string, MirrorTicket>();
        [DataMember] public MirrorSourceContext SourceContext;
        [DataMember] public Dictionary<string, MirrorTrade> Trades = new Dictionary<string, MirrorTrade>();
        [DataMember] public Dictionary<string, MirrorNativeDirective> NativeInstructions = new Dictionary<string, MirrorNativeDirective>();
        private bool Managed(MirrorTicket ticket)
        {
            MirrorTrade trade;
            return !Trades.TryGetValue(ticket.Desired.TradeKey, out trade) || !trade.Detached;
        }
        private bool HasDetachedOrders
        {
            get { return Tickets.Values.Any(ticket => !Managed(ticket) && ticket.FollowerKey != null && !ticket.Closed &&
                ticket.FollowerState != MirrorState.Filled && ticket.FollowerState != MirrorState.Cancelled && ticket.FollowerState != MirrorState.Rejected); }
        }
        private bool HasSkippedExposure
        {
            get { return Trades.Values.Any(trade => trade.Skipped && trade.ExpectedFollowerNet != trade.FollowerNet); }
        }
        public string OrderStatus
        {
            get
            {
                if (Disconnected) return "Disconnected; order state unverified";
                if (Trades.Values.Any(trade => trade.External && !trade.Detached)) return "External intervention; prior intent retained";
                if (Tickets.Values.Any(ticket => Managed(ticket) && ticket.PendingLeaderCancellation)) return "Leader cancellation awaiting attribution";
                if (Tickets.Values.Any(ticket => Managed(ticket) && ticket.Pending != null)) return "Awaiting acknowledgement";
                if (Tickets.Values.Any(ticket => Managed(ticket) && ticket.WorkingAmendments != null)) return "Order amendments pending";
                if (Tickets.Values.Any(ticket => Managed(ticket) && !ticket.Closed && ticket.FollowerKey != null &&
                    (ticket.FollowerState == MirrorState.Unknown || ticket.FollowerState == MirrorState.Rejected))) return "Unresolved order state";
                if (Tickets.Values.Any(ticket => Managed(ticket) && !ticket.Closed && (!MirrorEngine.FollowerTermsMatch(this, ticket) || ticket.FollowerKey != null && !ticket.FollowerSeen))) return "Orders differ";
                if (HasDetachedOrders) return "Detached orders retained";
                return "Synchronized";
            }
        }
        public string ExposureStatus
        {
            get
            {
                if (Disconnected) return "Disconnected; exposure unverified";
                if (Trades.Values.Any(trade => trade.External && !trade.Detached)) return "External intervention; target unresolved";
                if (Trades.Values.Any(trade => trade.Detached && trade.FollowerNet != 0)) return "Detached exposure retained";
                if (Trades.Values.Any(trade => trade.AwaitingJoin)) return "Missed trade needs a choice";
                if (Trades.Values.Any(trade => !trade.Skipped && !trade.Detached && trade.ExpectedFollowerNet != trade.FollowerNet)) return "Exposure differs";
                if (HasSkippedExposure) return "Leader trade skipped";
                return "Equal";
            }
        }
        public string Status
        {
            get
            {
                if (Paused || Disconnected) return Reason ?? "Paused";
                if (Trades.Values.Any(trade => trade.External && !trade.Detached)) return "External intervention";
                if (Tickets.Values.Any(ticket => Managed(ticket) && ticket.PendingLeaderCancellation)) return "Leader cancellation awaiting attribution";
                if (Trades.Values.Any(trade => trade.Detached && trade.FollowerNet != 0)) return "Detached exposure retained";
                if (Trades.Values.Any(trade => trade.AwaitingJoin)) return "Missed trade needs a choice";
                if (Trades.Values.Any(trade => !trade.Skipped && !trade.Detached && trade.ExpectedFollowerNet != trade.FollowerNet)) return "Exposure differs";
                if (Tickets.Values.Any(ticket => Managed(ticket) && (ticket.Pending != null || ticket.WorkingAmendments != null || !ticket.Closed &&
                    (!MirrorEngine.FollowerTermsMatch(this, ticket) || ticket.FollowerKey != null && !ticket.FollowerSeen)))) return "Orders pending";
                if (HasDetachedOrders) return "Detached orders retained";
                if (HasSkippedExposure) return "Leader trade skipped";
                return "Synchronized";
            }
        }
    }

    [DataContract]
    internal sealed class MirrorRecord
    {
        [DataMember] public int Version = 2;
        [DataMember] public bool Delta;
        [DataMember] public string[] RemovedTickets, RemovedTrades;
        [DataMember] public long Sequence;
        [DataMember] public MirrorRoute Route;
        [DataMember] public MirrorCommand Command;
        [DataMember] public string CompletedCommand;
        [DataMember(EmitDefaultValue = false)] public MirrorOrder SourceRevision;
        [DataMember(EmitDefaultValue = false)] public string[] RevisionRoutes;
        [DataMember(EmitDefaultValue = false)] public DateTime RevisionUtc;
        [DataMember(EmitDefaultValue = false)] public string AcceptedBrokerKey, AcceptedFingerprint;
        [DataMember(EmitDefaultValue = false)] public long AcceptanceSequence;
        [DataMember(EmitDefaultValue = false)] public MirrorOrder AcknowledgedTerms;
        [DataMember(EmitDefaultValue = false)] public string SentAmendment;
        [DataMember(EmitDefaultValue = false)] public long SentIntentSequence;
        internal MirrorCommand ApplySent(MirrorCommand prepared)
        {
            if (prepared.Id != SentAmendment || prepared.Action != MirrorAction.Modify || prepared.Taken ||
                prepared.Failure != null || prepared.BrokerKey == null || SentIntentSequence <= 0)
                throw new IOException("Submission receipt differs from the prepared amendment.");
            var sent = prepared.Copy();
            sent.AtUtc = RevisionUtc; sent.Taken = true; sent.DurableSequence = SentIntentSequence;
            return sent;
        }
        internal MirrorTicket ApplyAcknowledgement(MirrorTicket ticket, MirrorCommand command, bool live)
        {
            string fingerprint;
            if (command.Id != CompletedCommand || command.Action != MirrorAction.Modify || ticket.Pending != command.Id ||
                ticket.FollowerKey != AcceptedBrokerKey || command.BrokerKey != AcceptedBrokerKey ||
                !ticket.FollowerFingerprints.TryGetValue(AcceptedBrokerKey, out fingerprint) || fingerprint != AcceptedFingerprint ||
                AcceptanceSequence < ticket.FollowerSequence || AcknowledgedTerms == null ||
                AcknowledgedTerms.Key != command.OrderKey || !AcknowledgedTerms.SameTerms(command.Order))
                throw new IOException("Amendment acknowledgement differs from its physical command.");
            var next = live ? ticket : ticket.CopyForFollowerAcceptance();
            next.Accepted = AcknowledgedTerms; next.FollowerSequence = AcceptanceSequence;
            next.FollowerPhysicalTerms[AcceptedBrokerKey] = AcknowledgedTerms;
            if (next.WorkingAmendments != null && next.WorkingAmendments[0].Revision == command.Order.Revision)
                next.PopWorkingAmendment();
            next.Pending = null;
            return next;
        }
        internal MirrorTicket ApplyRevision(MirrorTicket ticket, bool live)
        {
            if (Version == 3) return ticket.ReplayRevision(SourceRevision, RevisionUtc, live);
            string fingerprint;
            if (Version != 4 || ticket.LeaderKey != AcceptedBrokerKey || ticket.LeaderSequence >= AcceptanceSequence ||
                !ticket.LeaderFingerprints.TryGetValue(AcceptedBrokerKey, out fingerprint) || fingerprint != AcceptedFingerprint ||
                ticket.Desired.Revision != SourceRevision.Revision || !ticket.Desired.SameTerms(SourceRevision) ||
                !ticket.Desired.SameNonPriceTerms(ticket.LeaderAccepted))
                throw new IOException("Shared broker acceptance differs from its retained order.");
            // In-place callers own their maps. Audit projections preserve
            // the preceding snapshot until its full record has been exported.
            var next = live ? ticket : ticket.CopyForSourceAcceptance();
            next.QueueWorkingAmendment();
            next.LeaderSequence = AcceptanceSequence;
            next.LeaderAccepted = SourceRevision; next.LeaderEventUtc = RevisionUtc;
            next.LeaderAuthored = null;
            next.LeaderPhysicalTerms[AcceptedBrokerKey] = SourceRevision;
            return next;
        }
    }

    internal static class MirrorReplay
    {
        public static MirrorRoute Header(MirrorRoute route)
        {
            return new MirrorRoute { Key = route.Key, Instance = route.Instance, Destination = route.Destination,
                Policy = route.Policy.Copy(), Paused = route.Paused, Disconnected = route.Disconnected,
                Reason = route.Reason, LastEpisode = route.LastEpisode, Disabled = route.Disabled,
                SourceContext = route.SourceContext == null ? null : route.SourceContext.Copy(),
                NativeInstructions = route.NativeInstructions == null ? null : new Dictionary<string, MirrorNativeDirective>(route.NativeInstructions) };
        }
        public static void Apply(MirrorRecord record, IDictionary<string, MirrorRoute> routes, IDictionary<string, MirrorCommand> commands,
            bool checkpointWriter = false)
        {
            if (record.Version == 7)
            {
                var edit = record.Command;
                MirrorRoute route; MirrorTicket ticket;
                if (edit == null || edit.Order == null || edit.Order.Key != edit.OrderKey ||
                    commands.ContainsKey(edit.Id) || !routes.TryGetValue(edit.Route, out route) ||
                    !route.Tickets.TryGetValue(edit.OrderKey, out ticket)) throw new IOException("Invalid durable physical amendment.");
                route.Tickets[edit.OrderKey] = ticket.WithPendingAmendment(edit, checkpointWriter);
                commands.Add(edit.Id, edit);
                return;
            }
            if (record.Version == 6)
            {
                MirrorCommand prepared;
                if (record.SentAmendment == null || !commands.TryGetValue(record.SentAmendment, out prepared) ||
                    record.SentIntentSequence <= 0)
                    throw new IOException("Submission receipt has no durable amendment.");
                commands[prepared.Id] = record.ApplySent(prepared);
                return;
            }
            if (record.Version == 5)
            {
                MirrorCommand command; MirrorRoute route; MirrorTicket ticket;
                if (record.CompletedCommand == null || !commands.TryGetValue(record.CompletedCommand, out command) ||
                    !routes.TryGetValue(command.Route, out route) || !route.Tickets.TryGetValue(command.OrderKey, out ticket))
                    throw new IOException("Amendment acknowledgement has no pending physical order.");
                route.Tickets[command.OrderKey] = record.ApplyAcknowledgement(ticket, command, checkpointWriter);
                commands.Remove(command.Id);
                return;
            }
            if (record.Version == 3 || record.Version == 4)
            {
                if (record.SourceRevision == null || record.RevisionRoutes == null || record.RevisionRoutes.Length < 1 ||
                    record.RevisionRoutes.Length > MirrorEngine.MaximumFollowersPerInstance || record.Route != null ||
                    record.Command != null || record.CompletedCommand != null) throw new IOException("Invalid journaled source revision.");
                foreach (string key in record.RevisionRoutes)
                {
                    MirrorRoute route; MirrorTicket ticket;
                    if (!routes.TryGetValue(key, out route) || route.Instance != record.SourceRevision.Instance ||
                        !route.Tickets.TryGetValue(record.SourceRevision.Key, out ticket)) throw new IOException("Missing source revision ownership.");
                    route.Tickets[record.SourceRevision.Key] = record.ApplyRevision(ticket, checkpointWriter);
                }
                return;
            }
            if (record.Version != 1 && record.Version != 2) throw new IOException("Unsupported mirror journal version.");
            if (record.Route != null)
            {
                var update = record.Route;
                MirrorRoute current;
                if (record.Delta && routes.TryGetValue(update.Key, out current))
                {
                    // The replay dictionary owns this header. Delta members are
                    // frozen at append or freshly decoded by the reader.
                    current.Instance = update.Instance; current.Destination = update.Destination;
                    current.Policy = update.Policy; current.SourceContext = update.SourceContext;
                    current.Paused = update.Paused; current.Disconnected = update.Disconnected;
                    current.Reason = update.Reason; current.LastEpisode = update.LastEpisode; current.Disabled = update.Disabled;
                    if (update.NativeInstructions != null) current.NativeInstructions = new Dictionary<string, MirrorNativeDirective>(update.NativeInstructions);
                    foreach (var item in update.Tickets) current.Tickets[item.Key] = checkpointWriter ? item.Value.ForCheckpoint() : item.Value;
                    foreach (var item in update.Trades) current.Trades[item.Key] = item.Value;
                    if (record.RemovedTickets != null) foreach (string key in record.RemovedTickets) current.Tickets.Remove(key);
                    if (record.RemovedTrades != null) foreach (string key in record.RemovedTrades) current.Trades.Remove(key);
                }
                else
                {
                    current = Header(update);
                    current.Tickets = checkpointWriter ? update.Tickets.ToDictionary(pair => pair.Key, pair => pair.Value.ForCheckpoint()) :
                        new Dictionary<string, MirrorTicket>(update.Tickets);
                    current.Trades = new Dictionary<string, MirrorTrade>(update.Trades);
                    if (current.NativeInstructions == null) current.NativeInstructions = new Dictionary<string, MirrorNativeDirective>();
                    routes[current.Key] = current;
                }
            }
            if (record.Command != null) commands[record.Command.Id] = record.Command;
            if (record.CompletedCommand != null) commands.Remove(record.CompletedCommand);
        }
    }

    // This interface is also used by deterministic crash/durability fixtures.
    public interface IMirrorJournal : IDisposable
    {
        long Append(string record);
        long DurableThrough { get; }
        string Failure { get; }
        IEnumerable<string> Replay();
    }

    internal interface IMirrorRecordJournal
    {
        long AppendRecord(MirrorRecord record);
    }

    internal interface IMirrorRecordReader
    {
        IEnumerable<MirrorRecord> ReplayRecords();
    }

    public sealed class MirrorCodec
    {
        [ThreadStatic] private static Dictionary<Type, DataContractJsonSerializer> serializers;
        [ThreadStatic] private static Dictionary<Type, DataContractSerializer> binarySerializers;
        private static DataContractSerializer BinarySerializer(Type type)
        {
            if (binarySerializers == null) binarySerializers = new Dictionary<Type, DataContractSerializer>();
            DataContractSerializer serializer;
            if (!binarySerializers.TryGetValue(type, out serializer)) binarySerializers.Add(type, serializer = new DataContractSerializer(type,
                new DataContractSerializerSettings { PreserveObjectReferences = true, MaxItemsInObjectGraph = 200000 }));
            return serializer;
        }
        private static DataContractJsonSerializer Serializer(Type type)
        {
            if (serializers == null) serializers = new Dictionary<Type, DataContractJsonSerializer>();
            DataContractJsonSerializer serializer;
            if (!serializers.TryGetValue(type, out serializer)) serializers.Add(type, serializer = new DataContractJsonSerializer(type));
            return serializer;
        }
        public static string Write<T>(T value)
        {
            using (var stream = new MemoryStream())
            {
                Serializer(typeof(T)).WriteObject(stream, value);
                return Encoding.UTF8.GetString(stream.ToArray());
            }
        }
        internal static void WriteLine<T>(Stream output, T value)
        {
            Serializer(typeof(T)).WriteObject(output, value);
            output.WriteByte(10);
        }
        public static T Read<T>(string value)
        {
            if (value.StartsWith("AQB1:", StringComparison.Ordinal) || value.StartsWith("AQZ1:", StringComparison.Ordinal) || value.StartsWith("AQZ2:", StringComparison.Ordinal))
            {
                byte[] data = Convert.FromBase64String(value.Substring(5));
                if (value.StartsWith("AQZ1:", StringComparison.Ordinal) || value.StartsWith("AQZ2:", StringComparison.Ordinal))
                {
                    using (var compressed = new MemoryStream(data))
                    using (var gzip = new GZipStream(compressed, CompressionMode.Decompress))
                    using (var expanded = new MemoryStream())
                    {
                        var buffer = new byte[8192];
                        int read;
                        while ((read = gzip.Read(buffer, 0, buffer.Length)) > 0)
                        {
                            if (expanded.Length + read > 16 * 1024 * 1024) throw new SerializationException("Journal record exceeds decoded size capacity.");
                            expanded.Write(buffer, 0, read);
                        }
                        data = expanded.ToArray();
                    }
                }
                var quotas = new XmlDictionaryReaderQuotas { MaxDepth = 64, MaxArrayLength = 20000,
                    MaxStringContentLength = 1024 * 1024, MaxNameTableCharCount = 1024 * 1024, MaxBytesPerRead = 8192 };
                using (var reader = XmlDictionaryReader.CreateBinaryReader(data, quotas))
                    return (T)BinarySerializer(typeof(T)).ReadObject(reader);
            }
            using (var stream = new MemoryStream(Encoding.UTF8.GetBytes(value)))
                return (T)Serializer(typeof(T)).ReadObject(stream);
        }
        public static string WriteBinary<T>(T value)
        {
            using (var stream = new MemoryStream())
            {
                using (var writer = XmlDictionaryWriter.CreateBinaryWriter(stream))
                    BinarySerializer(typeof(T)).WriteObject(writer, value);
                byte[] data = stream.ToArray();
                if (data.Length > 16 * 1024 * 1024) throw new SerializationException("Journal record exceeds decoded size capacity.");
                using (var compressed = new MemoryStream())
                {
                    using (var gzip = new GZipStream(compressed, CompressionLevel.Fastest, true))
                    {
                        gzip.Write(data, 0, data.Length);
                    }
                    return "AQZ2:" + Convert.ToBase64String(compressed.ToArray());
                }
            }
        }
    }

    // Pure reducer. Call from the coordinator owner thread. SDK calls are returned
    // as durable commands and executed by its host adapter outside reducer locks.
    public sealed class MirrorEngine
    {
        public const int NormalPumpIntervalMs = 50;
        public const int MaximumInstances = 10, MaximumFollowersPerInstance = 10;
        public const int MaximumRoutes = 100, MaximumAuthoredTickets = 1000, MaximumActiveTickets = 2000;
        private readonly IMirrorJournal journal;
        private readonly Dictionary<string, MirrorRoute> routes = new Dictionary<string, MirrorRoute>();
        private readonly Dictionary<string, List<MirrorRoute>> routesByInstance = new Dictionary<string, List<MirrorRoute>>(StringComparer.Ordinal);
        private readonly Dictionary<string, MirrorCommand> commands = new Dictionary<string, MirrorCommand>();
        private readonly Dictionary<Tuple<string, string>, MirrorQuote> quotes = new Dictionary<Tuple<string, string>, MirrorQuote>();
        private readonly Dictionary<Tuple<string, string>, DateTime> netDrift = new Dictionary<Tuple<string, string>, DateTime>();
        internal sealed class AccountExposure
        {
            public string Destination, Contract;
            public Tuple<string, string> Key;
            public MirrorRoute Representative;
            public long Net;
            public bool AccountSelected;
            public readonly List<MirrorRoute> Routes = new List<MirrorRoute>();
        }
        private Dictionary<Tuple<string, string>, AccountExposure> accountExposures;
        private readonly Dictionary<string, Dictionary<string, MirrorTicket>> sourcePhysical = new Dictionary<string, Dictionary<string, MirrorTicket>>();
        private readonly Dictionary<string, KeyValuePair<MirrorRoute, MirrorTicket>> followerPhysical = new Dictionary<string, KeyValuePair<MirrorRoute, MirrorTicket>>();
        private long sequence;
        private long observationSequence;
        private MirrorHistoryStore.Retention retirement;
        private MirrorTrade retiringTrade;
        private bool retirementChanged;
        public IEnumerable<MirrorRoute> Routes { get { return routes.Values; } }
        public IEnumerable<MirrorCommand> Commands { get { return commands.Values; } }
        internal MirrorRoute GetRoute(string key) { return routes[key]; }

        public MirrorEngine(IMirrorJournal journal, bool requireRecoveredFingerprints = true)
        {
            this.journal = journal;
            var reader = journal as IMirrorRecordReader;
            IEnumerable<MirrorRecord> records = reader == null ? journal.Replay().Select(line => MirrorCodec.Read<MirrorRecord>(line)) : reader.ReplayRecords();
            foreach (MirrorRecord record in records)
            {
                sequence = Math.Max(sequence, record.Sequence);
                MirrorReplay.Apply(record, routes, commands);
            }
            foreach (MirrorRoute route in routes.Values)
            {
                IndexRoute(route);
                if (route.NativeInstructions == null) route.NativeInstructions = new Dictionary<string, MirrorNativeDirective>();
                foreach (MirrorTicket ticket in route.Tickets.Values)
                {
                    RecordEpisode(route, ticket.Desired.Trade);
                    observationSequence = Math.Max(observationSequence, Math.Max(ticket.LeaderSequence, ticket.FollowerSequence));
                    if (ticket.LeaderFills == null) ticket.LeaderFills = new Dictionary<string, int>();
                    if (ticket.LeaderValues == null) ticket.LeaderValues = new Dictionary<string, double>();
                    if (ticket.FollowerFills == null) ticket.FollowerFills = new Dictionary<string, int>();
                    if (ticket.LeaderPhysicalTerms == null) ticket.LeaderPhysicalTerms = new Dictionary<string, MirrorOrder>();
                    if (ticket.LeaderFingerprints == null) ticket.LeaderFingerprints = new Dictionary<string, string>();
                    if (ticket.FollowerFingerprints == null) ticket.FollowerFingerprints = new Dictionary<string, string>();
                    if (ticket.LeaderOcoIds == null) ticket.LeaderOcoIds = new Dictionary<string, string>();
                    if (ticket.LeaderOcoWatermarks == null) ticket.LeaderOcoWatermarks = new Dictionary<string, int>();
                    if (ticket.FollowerOcoIds == null) ticket.FollowerOcoIds = new Dictionary<string, string>();
                    if (ticket.FollowerPhysicalTerms == null) ticket.FollowerPhysicalTerms = new Dictionary<string, MirrorOrder>();
                    if (ticket.FollowerOcoWatermarks == null) ticket.FollowerOcoWatermarks = new Dictionary<string, int>();
                    if (ticket.FollowerKey != null && ticket.Accepted != null && !ticket.FollowerPhysicalTerms.ContainsKey(ticket.FollowerKey))
                        ticket.FollowerPhysicalTerms[ticket.FollowerKey] = ticket.Accepted.Copy();
                    if (ticket.FollowerKey != null && !ticket.FollowerFills.ContainsKey(ticket.FollowerKey))
                        ticket.FollowerFills[ticket.FollowerKey] = ticket.FollowerFilled;
                    if (ticket.LeaderKey != null && ticket.LeaderFills.Count == 0)
                    {
                        ticket.LeaderFills[ticket.LeaderKey] = ticket.LeaderFilled;
                        ticket.LeaderValues[ticket.LeaderKey] = ticket.LeaderFillValue;
                    }
                    if (ticket.LeaderKey != null && ticket.LeaderAccepted != null && !ticket.LeaderPhysicalTerms.ContainsKey(ticket.LeaderKey))
                        ticket.LeaderPhysicalTerms[ticket.LeaderKey] = ticket.LeaderAccepted.Copy();
                    ticket.UnprovenLeaderIds = new HashSet<string>(requireRecoveredFingerprints ?
                        ticket.LeaderPhysicalTerms.Keys.Where(key => !ticket.LeaderFingerprints.ContainsKey(key)) : Enumerable.Empty<string>());
                    ticket.UnprovenFollowerIds = new HashSet<string>(requireRecoveredFingerprints ?
                        ticket.FollowerFills.Keys.Where(key => !ticket.FollowerFingerprints.ContainsKey(key)) : Enumerable.Empty<string>());
                    IndexTicket(route, ticket);
                }
                route.Disconnected = true;
                route.Reason = "Recover broker orders before resuming";
                foreach (MirrorTrade trade in route.Trades.Values)
                    if (!trade.Skipped && (!trade.Terminal || trade.FollowerNet != 0 || route.Tickets.Values.Any(ticket =>
                        ticket.Desired.TradeKey == trade.Key && (Working(ticket) || ticket.Pending != null)))) trade.AwaitingJoin = true;
            }
            // A durable intent may already have reached the broker before a crash.
            const string recoveryReason = "Uncertain after restart. Resolve using broker evidence.";
            var uncertainDestinations = new HashSet<string>(StringComparer.Ordinal);
            foreach (MirrorCommand command in commands.Values)
            {
                command.Taken = true;
                command.Failure = recoveryReason;
                uncertainDestinations.Add(routes[command.Route].Destination);
            }
            foreach (var route in routes.Values.Where(r => uncertainDestinations.Contains(r.Destination)))
            { route.Paused = true; route.Reason = recoveryReason; }
        }

        public MirrorRoute Register(string instance, string destination, CorrectionPolicy policy)
        {
            if (string.IsNullOrWhiteSpace(instance) || string.IsNullOrWhiteSpace(destination))
                throw new ArgumentException("A route requires a strategy instance and destination.");
            policy.Validate();
            string key = instance + "@" + destination;
            MirrorRoute route;
            if (routes.TryGetValue(key, out route)) return route;
            if (routes.Count >= MaximumRoutes) throw new InvalidOperationException("Mirror route capacity reached.");
            route = new MirrorRoute { Key = key, Instance = instance, Destination = destination, Policy = policy.Copy() };
            if (UnresolvedOnDestination(destination))
            { route.Paused = true; route.Reason = "Resolve uncertain account commands before resuming."; }
            routes.Add(key, route); IndexRoute(route);
            Save(route, null, null);
            return route;
        }

        private void IndexRoute(MirrorRoute route)
        {
            accountExposures = null;
            int separator = route.Destination.IndexOf('|');
            route.FollowerProfile = separator > 0 ? route.Destination.Substring(0, separator) : null;
            List<MirrorRoute> members;
            if (!routesByInstance.TryGetValue(route.Instance, out members))
                routesByInstance.Add(route.Instance, members = new List<MirrorRoute>());
            members.Add(route);
        }

        internal IEnumerable<MirrorRoute> RoutesFor(string instance)
        {
            List<MirrorRoute> members;
            return instance != null && routesByInstance.TryGetValue(instance, out members) ? members : Enumerable.Empty<MirrorRoute>();
        }

        public void BindSource(string instance, string profile, string account, MirrorContractIdentity contract)
        { ValidateSourceBinding(instance, profile, account, contract, true); }

        public void ValidateSource(string instance, string profile, string account, MirrorContractIdentity contract)
        { ValidateSourceBinding(instance, profile, account, contract, false); }

        private void ValidateSourceBinding(string instance, string profile, string account, MirrorContractIdentity contract, bool apply)
        {
            if (string.IsNullOrWhiteSpace(instance) || string.IsNullOrWhiteSpace(profile) || string.IsNullOrWhiteSpace(account) ||
                profile.Contains("|") || account.Contains("|") || contract == null)
                throw new ArgumentException("A source binding requires its exact profile, account and dated contract.");
            // Validate/copy caller-owned metadata before touching any route.
            var actual = MirrorContractIdentity.Future(contract.Symbol, contract.Root, contract.Exchange, contract.Currency,
                contract.Expiry, contract.Tick, 1, contract.PointValue);
            var context = new MirrorSourceContext { Profile = profile, Account = account, Contract = actual };
            var retained = RoutesFor(instance).ToArray();
            if (retained.Length == 0 && apply) throw new ArgumentException("Register the source followers before binding its contract.");
            string prefix = profile + "|" + account + "|";
            foreach (var route in retained)
            {
                bool history = route.LastEpisode != 0 || route.Tickets.Count != 0 || route.Trades.Count != 0;
                if (history && route.SourceContext != null && !route.SourceContext.Same(context) ||
                    route.Tickets.Values.Any(ticket => ticket.Desired.Contract != actual.Key ||
                        ticket.LeaderFills.Keys.Concat(ticket.LeaderFingerprints.Keys).Concat(ticket.LeaderPhysicalTerms.Keys)
                            .Any(key => !key.StartsWith(prefix, StringComparison.Ordinal)) ||
                        ticket.LeaderKey != null && !ticket.LeaderKey.StartsWith(prefix, StringComparison.Ordinal)) ||
                    route.Trades.Values.Any(trade => trade.Contract != actual.Key))
                    throw new InvalidOperationException("Retained source orders belong to another account or contract. Preserve their identity and reconcile before using a new source identity.");
            }
            if (!apply) return;
            ValidateRoutingCycle(instance, context, retained.Where(route => !route.Disabled).Select(route => route.Destination));
            foreach (var route in retained)
            {
                if (route.SourceContext != null && route.SourceContext.Same(context)) continue;
                route.SourceContext = context.Copy(); accountExposures = null; Save(route, null, null);
            }
        }

        // A source may share a follower with its peers. Reject a selection
        // only when an outgoing edge can return to this primary on the same
        // dated contract. This runs at configuration time, outside event flow.
        private void ValidateRoutingCycle(string instance, MirrorSourceContext source, IEnumerable<string> destinations)
        {
            if (source == null) return;
            string primary = source.Profile + "|" + source.Account;
            var edges = routes.Values.Where(route => route.Instance != instance && !route.Disabled && route.SourceContext != null &&
                route.SourceContext.Contract.Key == source.Contract.Key)
                .ToLookup(route => route.SourceContext.Profile + "|" + route.SourceContext.Account, route => route.Destination);
            var queue = new Queue<string>(destinations);
            var visited = new HashSet<string>(StringComparer.Ordinal);
            while (queue.Count != 0)
            {
                string account = queue.Dequeue();
                if (account == primary) throw new InvalidOperationException("Follower selection creates a routing cycle back to " + primary + " on " + source.Contract.Symbol + ".");
                if (visited.Add(account)) foreach (string follower in edges[account]) queue.Enqueue(follower);
            }
        }

        public void ConfigureFollowers(string instance, IEnumerable<string> destinations, CorrectionPolicy policy)
        { ConfigureFollowers(instance, destinations, policy, null); }

        internal void ConfigureFollowers(string instance, IEnumerable<string> destinations, CorrectionPolicy policy, MirrorSourceContext source)
        {
            if (string.IsNullOrWhiteSpace(instance) || destinations == null || policy == null)
                throw new ArgumentException("A follower selection requires a source identity, destinations and policy.");
            policy.Validate();
            string[] requested = destinations.ToArray();
            var selected = new HashSet<string>(requested, StringComparer.Ordinal);
            if (requested.Length != selected.Count || selected.Count > MaximumFollowersPerInstance || selected.Any(string.IsNullOrWhiteSpace))
                throw new ArgumentException("Choose at most ten distinct follower destinations.");
            var retained = RoutesFor(instance).ToArray();
            ValidateRoutingCycle(instance, source ?? retained.Select(route => route.SourceContext).FirstOrDefault(value => value != null), selected);
            int additions = selected.Count(destination => !routes.ContainsKey(instance + "@" + destination));
            if (routes.Count + additions > MaximumRoutes)
                throw new InvalidOperationException("Mirror route capacity reached. No follower selection was partially registered.");
            bool changed = additions != 0 || retained.Any(route => route.Disabled == selected.Contains(route.Destination));
            if (!changed) return;
            if (retained.Any(route => commands.Values.Any(command => command.Route == route.Key) ||
                route.Trades.Values.Any(trade => trade.FollowerNet != 0 || !trade.Detached && trade.LeaderNet != 0 || trade.AwaitingJoin) ||
                route.Tickets.Values.Any(ticket => Working(ticket) || ticket.Pending != null || ticket.PendingLeaderCancellation ||
                    ticket.UnprovenLeaderIds.Count != 0 || ticket.UnprovenFollowerIds.Count != 0)))
                throw new InvalidOperationException("Reconcile existing orders, exposure and recovery choices before changing follower membership.");
            foreach (string destination in selected) Register(instance, destination, policy);
            foreach (var route in RoutesFor(instance))
            {
                bool disabled = !selected.Contains(route.Destination);
                if (route.Disabled == disabled) continue;
                route.Disabled = disabled; accountExposures = null;
                Save(route, null, null);
            }
        }

        // The elected coordinator uses one ordinal across source and follower
        // consumers. Resume above all retained observations after restart or
        // checkpoint compaction; a per-study counter restarting at zero would
        // silently discard valid price/state updates as old notifications.
        public long NextObservationSequence() { return checked(++observationSequence); }

        private void IndexTicket(MirrorRoute route, MirrorTicket ticket)
        {
            foreach (var binding in ticket.LeaderPhysicalTerms)
                if (!binding.Value.Exit || binding.Value.CombinedReversalQuantity == 0)
                    IndexSource(route.Instance, binding.Key, ticket);
            foreach (string key in ticket.FollowerFills.Keys.Concat(ticket.FollowerKey == null ? Enumerable.Empty<string>() : new[] { ticket.FollowerKey }).Distinct())
            {
                KeyValuePair<MirrorRoute, MirrorTicket> prior;
                if (followerPhysical.TryGetValue(key, out prior) && !ReferenceEquals(prior.Value, ticket))
                    throw new InvalidOperationException("Recovered physical follower identity belongs to two logical orders.");
                followerPhysical[key] = new KeyValuePair<MirrorRoute, MirrorTicket>(route, ticket);
            }
        }

        private void IndexSource(string instance, string key, MirrorTicket ticket)
        {
            Dictionary<string, MirrorTicket> map;
            if (!sourcePhysical.TryGetValue(key, out map)) sourcePhysical.Add(key, map = new Dictionary<string, MirrorTicket>());
            MirrorTicket prior;
            if (map.TryGetValue(instance, out prior) && prior.Desired.Key != ticket.Desired.Key)
                throw new InvalidOperationException("Source physical identity belongs to two logical orders.");
            map[instance] = ticket;
        }

        internal IEnumerable<string> SourceOwners(string brokerKey)
        {
            Dictionary<string, MirrorTicket> map;
            return sourcePhysical.TryGetValue(brokerKey, out map) ? map.Keys : Enumerable.Empty<string>();
        }

        public MirrorOrder MappedSource(string instance, string brokerKey, string fingerprint)
        {
            Dictionary<string, MirrorTicket> map; MirrorTicket ticket; string expected;
            MirrorOrder physical;
            return sourcePhysical.TryGetValue(brokerKey, out map) && map.TryGetValue(instance, out ticket) &&
                ticket.LeaderFingerprints.TryGetValue(brokerKey, out expected) && expected == fingerprint &&
                ticket.LeaderPhysicalTerms.TryGetValue(brokerKey, out physical) ? physical : null;
        }

        internal MirrorOrder KnownCombinedSource(string instance, string brokerKey)
        {
            Dictionary<string, MirrorTicket> map;
            MirrorTicket owner;
            MirrorOrder terms;
            return sourcePhysical.TryGetValue(brokerKey, out map) && map.TryGetValue(instance, out owner) &&
                owner.LeaderPhysicalTerms.TryGetValue(brokerKey, out terms) && terms.CombinedReversalQuantity != 0 ? terms : null;
        }

        internal string RetainedSourceOrderKey(string instance, string brokerKey)
        {
            Dictionary<string, MirrorTicket> map; MirrorTicket ticket;
            return sourcePhysical.TryGetValue(brokerKey, out map) && map.TryGetValue(instance, out ticket) ? ticket.Desired.Key : null;
        }

        public bool SettledSourceSnapshot(string instance, string brokerKey, int filled)
        {
            Dictionary<string, MirrorTicket> map; MirrorTicket ticket; int prior;
            return sourcePhysical.TryGetValue(brokerKey, out map) && map.TryGetValue(instance, out ticket) && ticket.LeaderKey == brokerKey &&
                Final(ticket.LeaderState) && ticket.LeaderFills.TryGetValue(brokerKey, out prior) && filled <= prior;
        }

        public bool MappedFollower(string brokerKey, out MirrorRoute route, out MirrorTicket ticket)
        {
            KeyValuePair<MirrorRoute, MirrorTicket> entry;
            bool found = followerPhysical.TryGetValue(brokerKey, out entry);
            route = found ? entry.Key : null; ticket = found ? entry.Value : null; return found;
        }

        // Managed Send does not carry the chart's TIF. Resolve that platform
        // default from its first exactly matched accepted physical revision,
        // before that revision can authorize a follower command. Later TIF
        // edits remain ordinary unmatched external changes.
        public void ResolveSourceTif(string orderKey, string tif, DateTime? expiry)
        {
            if (new[] { "DAY", "GTC", "GTD", "IOC", "FOK", "AON" }.All(value => value != tif) ||
                tif == "GTD" && expiry.GetValueOrDefault() == DateTime.MinValue)
                throw new ArgumentException("Unsupported source TIF or missing GTD expiry.");
            foreach (MirrorRoute route in routes.Values)
            {
                MirrorTicket ticket;
                if (!route.Tickets.TryGetValue(orderKey, out ticket) || !ticket.Desired.SourceTifPending) continue;
                if (ticket.LeaderSeen || ticket.FollowerKey != null || ticket.Pending != null)
                    throw new InvalidOperationException("Source defaults must resolve before leader acceptance or follower dispatch.");
                ticket.Desired = ticket.Desired.Copy();
                ticket.Desired.Tif = tif; ticket.Desired.Expiry = expiry; ticket.Desired.SourceTifPending = false;
                ticket.Dirty = true;
                Save(route, null, null);
            }
        }

        public void Configure(string routeKey, CorrectionPolicy policy)
        {
            policy.Validate();
            MirrorRoute route = routes[routeKey];
            route.Policy = policy.Copy();
            Save(route, null, null);
        }

        public long CurrentEpisode(string instance)
        {
            // Include inactive history in the high-water mark to prevent identity
            // reuse after changing destinations or recovering a workspace.
            long latest = RoutesFor(instance)
                .Select(route => route.LastEpisode).DefaultIfEmpty(0).Max();
            if (latest == 0) return 1;
            return EpisodeTerminal(instance, latest) ? checked(latest + 1) : latest;
        }

        private sealed class WithdrawnSourceEpisode
        {
            public string Key;
            public MirrorRoute[] Members;
            public Dictionary<string, string> Physical;
        }

        // A source episode ends independently of follower execution/recovery.
        // Keep every participant and its physical ownership; only the source's
        // cancelled, never-filled intent is settled here.
        private IEnumerable<WithdrawnSourceEpisode> WithdrawnSourceEpisodes()
        {
            var candidates = routes.Values.SelectMany(route => route.Trades.Values
                .Where(trade => !trade.Terminal && trade.LeaderNet == 0)
                .Select(trade => new { route.Instance, trade.Key })).Distinct().ToArray();
            foreach (var candidate in candidates)
            {
                var members = RoutesFor(candidate.Instance).Where(route => route.Trades.ContainsKey(candidate.Key)).ToArray();
                var tickets = members.SelectMany(route => route.Tickets.Values
                    .Where(ticket => !ticket.Correction && ticket.Desired.TradeKey == candidate.Key)).ToArray();
                if (tickets.Length == 0 || !tickets.Any(ticket => !ticket.Desired.Exit) ||
                    members.Any(route => route.Trades[candidate.Key].LeaderNet != 0) ||
                    tickets.Any(ticket => ticket.LeaderFilled != 0 || ticket.LeaderFills.Values.Any(fill => fill != 0) ||
                        ticket.UnprovenLeaderIds.Count != 0 || ticket.Desired.CombinedReversalQuantity != 0)) continue;
                // Deselected followers can retain an older authored revision.
                // Require the latest revision of every source slot to be a
                // withdrawal; do not turn a manual cancellation into intent.
                var slots = tickets.GroupBy(ticket => ticket.Desired.Key).ToArray();
                if (slots.Any(slot => slot.Where(ticket => ticket.Desired.Revision == slot.Max(value => value.Desired.Revision))
                    .Any(ticket => !ticket.Desired.Withdrawn) || !slot.Any(ticket => ticket.LeaderFingerprints.Count != 0))) continue;
                var physical = new Dictionary<string, string>(StringComparer.Ordinal);
                bool conflict = false;
                foreach (var ticket in tickets)
                    foreach (var pair in ticket.LeaderFingerprints)
                    {
                        string prior;
                        if (string.IsNullOrEmpty(pair.Value) || physical.TryGetValue(pair.Key, out prior) && prior != pair.Value)
                        { conflict = true; break; }
                        physical[pair.Key] = pair.Value;
                    }
                if (!conflict && physical.Count != 0)
                    yield return new WithdrawnSourceEpisode { Key = candidate.Key, Members = members, Physical = physical };
            }
        }

        internal Dictionary<string, string> WithdrawnUnfilledSourceKeys()
        {
            return WithdrawnSourceEpisodes().SelectMany(episode => episode.Physical.Keys
                .Select(key => new { Key = key, Instance = episode.Members[0].Instance }))
                .GroupBy(value => value.Key).Where(group => group.Select(value => value.Instance).Distinct().Count() == 1)
                .ToDictionary(group => group.Key, group => group.First().Instance, StringComparer.Ordinal);
        }

        internal int ConfirmWithdrawnUnfilledSources(Func<string, string, MirrorState, int, bool> observed, DateTime atUtc)
        {
            if (journal.Failure != null || observed == null) return 0;
            int completed = 0;
            foreach (var episode in WithdrawnSourceEpisodes())
            {
                if (!episode.Physical.All(pair => observed(pair.Key, pair.Value, MirrorState.Cancelled, 0))) continue;
                foreach (var route in episode.Members)
                {
                    var trade = route.Trades[episode.Key];
                    if (trade.Terminal) continue;
                    trade.Terminal = trade.Dirty = true;
                    trade.ChangedUtc = atUtc;
                    // Do not clear isolation, joins, actual follower exposure or
                    // working orders. Existing cancellation/recovery owns them.
                    Save(route, null, null);
                }
                ++completed;
            }
            return completed;
        }

        // The chart explicitly submitted a full close and an opposite entry together.
        // Use this source's evidenced position; a shared account net can include peers.
        internal long ReversalEpisode(string instance, int position, string closingName, string openingName)
        {
            long closing = 0, latest = 0;
            foreach (var route in RoutesFor(instance))
            {
                latest = Math.Max(latest, route.LastEpisode);
                if (route.Disabled) continue;
                foreach (var trade in route.Trades.Values)
                {
                    if (trade.Terminal || trade.Detached || trade.External || trade.LeaderNet != position) continue;
                    long episode;
                    if (!long.TryParse(trade.Key.Substring(instance.Length + 1), out episode) ||
                        episode <= 0 || closing != 0 && closing != episode)
                        throw new InvalidOperationException("Reversal has ambiguous source trade ownership.");
                    closing = episode;
                }
            }
            if (closing == 0)
                throw new InvalidOperationException("Await the attributed full source position before mirroring its reversal.");
            long opening = checked(closing + 1);
            if (latest < opening) return closing;
            // A later frame can renew the same still-pending pair. It cannot use a
            // new entry or a settled/rejected entry from a different episode.
            if (latest != opening)
                throw new InvalidOperationException("A later episode already owns the next reversal identity.");
            var culture = System.Globalization.CultureInfo.InvariantCulture;
            string oldKey = instance + "/" + closing.ToString(culture), newKey = instance + "/" + opening.ToString(culture);
            bool pendingPair = false;
            foreach (var route in RoutesFor(instance))
            {
                MirrorTrade pending;
                if (route.Disabled || !route.Trades.TryGetValue(newKey, out pending) || pending.Detached || pending.External) continue;
                if (pending.Terminal || pending.LeaderNet != 0 ||
                    !route.Tickets.Values.Any(ticket => PendingReversalLeg(ticket, oldKey, closingName, true, position)) ||
                    !route.Tickets.Values.Any(ticket => PendingReversalLeg(ticket, newKey, openingName, false, position)))
                    throw new InvalidOperationException("The proposed reversal entry identity is already in use.");
                pendingPair = true;
            }
            if (!pendingPair) throw new InvalidOperationException("The proposed reversal entry identity has already been used.");
            return closing;
        }

        private static bool PendingReversalLeg(MirrorTicket ticket, string trade, string name, bool exit, int position)
        {
            var order = ticket.Desired;
            return order.TradeKey == trade && order.BaseName == name && order.Exit == exit && order.Kind == MirrorKind.Market &&
                order.Side == -Math.Sign(position) && !ticket.Closed && !order.Withdrawn && !Final(ticket.LeaderState);
        }

        public bool EpisodeTerminal(string instance, long episode)
        {
            string key = instance + "/" + episode.ToString(System.Globalization.CultureInfo.InvariantCulture);
            // Former followers without this episode cannot hold it open. Retain
            // participants even after deselection so their history still counts.
            var selected = RoutesFor(instance).Where(route => route.Trades.ContainsKey(key) || route.LastEpisode >= episode).ToArray();
            return selected.Length != 0 && selected.All(route => route.Trades.ContainsKey(key)
                ? route.Trades[key].Terminal : route.LastEpisode >= episode);
        }

        public void Pause(string routeKey, string reason)
        {
            MirrorRoute route = routes[routeKey];
            if (route.Paused && route.Reason == reason) return;
            route.Paused = true;
            route.Reason = reason;
            Save(route, null, null);
        }

        public void Resume(string routeKey)
        {
            MirrorRoute route = routes[routeKey];
            if (journal.Failure != null || route.Disconnected || UnresolvedOnDestination(route.Destination))
                throw new InvalidOperationException("Resolve journal, connection and uncertain account commands before resuming.");
            if (netDrift.Count != 0 && AccountExposures(false).Any(scope => scope.Destination == route.Destination &&
                (scope.AccountSelected || scope.Net != 0) && netDrift.ContainsKey(scope.Key)))
                throw new InvalidOperationException("The follower's last observed position differs from its attributed fills. Reconcile it before resuming.");
            if (route.Tickets.Values.Any(ticket => ticket.UnprovenLeaderIds.Count != 0 || ticket.UnprovenFollowerIds.Count != 0))
                throw new InvalidOperationException("Verify recovered physical identities before resuming legacy order mappings.");
            if (route.Tickets.Values.Any(ticket => ticket.FollowerKey != null &&
                (ticket.FollowerState == MirrorState.Unknown || ticket.FollowerState == MirrorState.Rejected)))
                throw new InvalidOperationException("Recover the current broker order states before resuming.");
            if (route.Tickets.Values.Any(ticket => ticket.CancellationReviewedUtc.HasValue && ticket.LeaderState == MirrorState.Unknown))
                throw new InvalidOperationException("Review the leader order that changed after its verified cancellation before resuming.");
            route.Paused = false;
            route.Reason = null;
            Save(route, null, null);
        }

        private bool UnresolvedOnDestination(string destination)
        { return commands.Values.Any(command => command.Failure != null && routes[command.Route].Destination == destination); }

        public void CommitFrame(string instance, IEnumerable<MirrorOrder> authored, DateTime atUtc)
        { CommitFrame(instance, authored, atUtc, null); }

        public void CommitFrame(string instance, IEnumerable<MirrorOrder> authored, DateTime atUtc,
            IEnumerable<MirrorNativeDirective> nativeInstructions)
        {
            MirrorOrder[] frame = authored.Select(order => order.Copy()).ToArray();
            MirrorNativeDirective[] native = nativeInstructions == null ? null : nativeInstructions.Select(value => value.Copy()).ToArray();
            if (native != null)
            {
                if (native.Length > 3 || native.Select(value => value.Kind).Distinct().Count() != native.Length)
                    throw new ArgumentException("A complete source frame may declare at most one of each native instruction.");
                foreach (var value in native) { value.Validate(); if (value.Instance != instance) throw new ArgumentException("Native directive belongs to another source."); }
            }
            var keys = new string[frame.Length];
            var present = new HashSet<string>(StringComparer.Ordinal);
            bool hasReversal = false;
            for (int slot = 0; slot < frame.Length; ++slot)
            {
                MirrorOrder order = frame[slot];
                order.Validate();
                if (order.Instance != instance) throw new ArgumentException("Frame belongs to another strategy instance.");
                if (order.NativeKind.HasValue) throw new ArgumentException("Native exits require independently matched source acceptance.");
                hasReversal |= order.ReversalPeer != null;
                keys[slot] = order.Key;
                if (!present.Add(keys[slot]))
                    throw new ArgumentException("A logical order can occur only once in a decision frame.");
            }
            if (hasReversal)
            {
                var byKey = frame.ToDictionary(order => order.Key, StringComparer.Ordinal);
                foreach (var order in frame)
                {
                    if (order.ReversalPeer == null) continue;
                    MirrorOrder peer;
                    if (!byKey.TryGetValue(order.ReversalPeer, out peer) || !IsReversalPair(order, peer))
                        throw new ArgumentException("A reversal needs two reciprocal market legs in the same authored frame.");
                }
                if (native != null)
                    foreach (var rule in native)
                    {
                        var close = frame.SingleOrDefault(order => order.Exit && order.ReversalPeer != null && order.Trade == rule.Trade);
                        if (close != null) rule.ReversalOpeningKey = close.ReversalPeer;
                    }
            }
            MirrorRoute[] subscribers = RoutesFor(instance).Where(value => !value.Disabled).ToArray();
            int addedTickets = 0, addedEntries = 0;
            bool revisionOnly = subscribers.Length > 1 && (native == null || native.Length == 0);
            MirrorOrder revised = null;
            var changedRoutes = new List<MirrorRoute>();
            // Usually all followers still refer to the same immutable source
            // terms. Validate each distinct prior object against this frame.
            var validatedPrior = new MirrorOrder[frame.Length];
            foreach (MirrorRoute route in subscribers)
            {
                if (revisionOnly && (native != null && route.NativeInstructions.Count != 0 ||
                    route.Trades.Values.Any(t => t.Dirty)))
                    revisionOnly = false;
                if (native != null) foreach (var value in native)
                {
                    MirrorNativeDirective prior;
                    if (route.NativeInstructions.TryGetValue(value.Kind.ToString(), out prior) && prior.Trade == value.Trade &&
                        (value.Generation < prior.Generation || value.Revision < prior.Revision || value.Revision == prior.Revision && !value.SameTerms(prior)))
                        throw new InvalidOperationException("Stale or conflicting native instruction revision.");
                }
                int priorAdditions = addedTickets;
                for (int slot = 0; slot < frame.Length; ++slot)
                {
                    MirrorOrder order = frame[slot];
                    MirrorTicket existing;
                    if (!route.Tickets.TryGetValue(keys[slot], out existing))
                    { ++addedTickets; if (!order.Exit) ++addedEntries; continue; }
                    if (existing.Dirty || native != null && existing.Desired.NativeKind.HasValue && !existing.Desired.Withdrawn)
                        revisionOnly = false;
                    if (!ReferenceEquals(validatedPrior[slot], existing.Desired))
                    {
                        if (order.Contract != existing.Desired.Contract || order.Side != existing.Desired.Side || order.Exit != existing.Desired.Exit)
                            throw new InvalidOperationException("A new contract, side or entry/exit role requires a new logical order identity.");
                        if (order.ReversalPeer != existing.Desired.ReversalPeer)
                            throw new InvalidOperationException("A different reversal peer requires a new logical order identity.");
                        if (order.Revision == existing.Desired.Revision && !order.SameTerms(existing.Desired))
                            throw new InvalidOperationException("Conflicting terms for the same authored revision.");
                        validatedPrior[slot] = existing.Desired;
                    }
                    if (revisionOnly && order.Revision > existing.Desired.Revision)
                    {
                        if (revised == null) revised = order;
                        if (revised != order || existing.Desired.Withdrawn || existing.Closed) revisionOnly = false;
                        else changedRoutes.Add(route);
                    }
                }
                if (revisionOnly && (addedTickets != priorAdditions || route.Tickets.Count != frame.Length) &&
                    route.Tickets.Values.Any(t => t.Dirty ||
                        native != null && t.Desired.NativeKind.HasValue && !t.Desired.Withdrawn ||
                        !t.Closed && !t.Correction && !t.Desired.NativeKind.HasValue &&
                        !t.Desired.Withdrawn && !present.Contains(t.Desired.Key))) revisionOnly = false;
            }
            if (revisionOnly && addedTickets == 0 && changedRoutes.Count == 0) return;
            if (revisionOnly && addedTickets == 0 && changedRoutes.Count > 1)
            {
                var record = new MirrorRecord { Version = 3, Sequence = ++sequence, SourceRevision = revised,
                    RevisionUtc = atUtc, RevisionRoutes = changedRoutes.Select(route => route.Key).ToArray() };
                Append(record);
                foreach (var route in changedRoutes)
                {
                    var ticket = route.Tickets[revised.Key];
                    ticket.Desired = revised; ticket.ChangedUtc = atUtc; route.AwaitingEvent = false;
                    if (retirement != null && retirement.Snapshot.Key == route.Key && retiringTrade.Key == revised.TradeKey)
                        retirementChanged = true;
                }
                return;
            }
            CheckOrderCapacity(addedTickets, addedEntries);
            if (addedTickets != 0)
            {
                var contracts = new Dictionary<string, string>(StringComparer.Ordinal);
                foreach (var order in frame)
                {
                    string contract;
                    if (contracts.TryGetValue(order.TradeKey, out contract) && contract != order.Contract)
                        throw new InvalidOperationException("A trade changed contract.");
                    contracts[order.TradeKey] = order.Contract;
                }
                foreach (var route in subscribers)
                    foreach (var pair in contracts)
                    {
                        MirrorTrade trade;
                        if (route.Trades.TryGetValue(pair.Key, out trade) && trade.Contract != pair.Value)
                            throw new InvalidOperationException("A trade changed contract.");
                    }
            }
            foreach (MirrorRoute route in subscribers)
            {
                bool nativeChanged = false;
                if (native != null)
                {
                    var nextNative = native.ToDictionary(value => value.Kind.ToString());
                    foreach (var prior in route.NativeInstructions)
                        if (!nextNative.ContainsKey(prior.Key))
                        {
                            var withdrawn = prior.Value.Copy();
                            if (withdrawn.Wanted) { withdrawn.Wanted = false; ++withdrawn.Revision; }
                            nextNative.Add(prior.Key, withdrawn);
                        }
                    nativeChanged = nextNative.Count != route.NativeInstructions.Count || nextNative.Any(value =>
                        !route.NativeInstructions.ContainsKey(value.Key) || !route.NativeInstructions[value.Key].SameTerms(value.Value) ||
                        route.NativeInstructions[value.Key].ReversalOpeningKey != value.Value.ReversalOpeningKey ||
                        route.NativeInstructions[value.Key].Revision != value.Value.Revision);
                    if (nativeChanged) route.NativeInstructions = nextNative;
                }
                foreach (MirrorOrder order in frame)
                {
                    MirrorTicket ticket;
                    if (!route.Tickets.TryGetValue(order.Key, out ticket))
                    {
                        ticket = new MirrorTicket { Desired = order, ChangedUtc = atUtc, SizingIndex = NextSizingIndex(route, order.TradeKey) };
                        route.Tickets.Add(order.Key, ticket);
                        Trade(route, order, atUtc);
                    }
                    else if (order.Revision > ticket.Desired.Revision)
                    {
                        ticket.Desired = order;
                        ticket.ChangedUtc = atUtc;
                        ticket.Dirty = true;
                    }
                }
                foreach (var item in route.Tickets.Where(item => !item.Value.Closed && !item.Value.Correction &&
                    !item.Value.Desired.NativeKind.HasValue && !present.Contains(item.Key)))
                {
                    MirrorTicket ticket = item.Value;
                    if (ticket.Desired.Withdrawn) continue;
                    ticket.Desired = ticket.Desired.Copy();
                    ticket.Desired.Withdrawn = true;
                    ticket.Dirty = true;
                    ++ticket.Desired.Revision;
                    ticket.ChangedUtc = atUtc;
                }
                if (native != null) foreach (var ticket in route.Tickets.Values.Where(value => value.Desired.NativeKind.HasValue && !value.Desired.Withdrawn))
                {
                    var order = ticket.Desired;
                    var instruction = NativeInstruction(route, order.NativeKind.Value, order.Trade);
                    if (instruction != null && instruction.Generation == order.Generation) continue;
                    ticket.Desired = order.Copy(); ticket.Desired.Withdrawn = true; ++ticket.Desired.Revision;
                    ticket.Dirty = true; ticket.ChangedUtc = atUtc;
                }
                if (nativeChanged || route.Tickets.Values.Any(ticket => ticket.Dirty) || route.Trades.Values.Any(trade => trade.Dirty))
                    Save(route, null, null, null, null, nativeChanged);
            }
        }

        // A Generate call before the reversal still belongs to the old trade
        // until the exact authored close and opposite opening have both filled.
        internal static MirrorNativeDirective NativeInstruction(MirrorRoute route, MirrorNativeKind kind, string tradeId = null)
        {
            MirrorNativeDirective rule;
            if (!route.NativeInstructions.TryGetValue(kind.ToString(), out rule) || !rule.Wanted) return null;
            if (rule.ReversalOpeningKey != null && tradeId != rule.Trade)
            {
                MirrorTicket opening, closing;
                MirrorTrade oldTrade;
                if (route.Tickets.TryGetValue(rule.ReversalOpeningKey, out opening) && opening.LeaderFilled > 0 &&
                    opening.LeaderAccepted != null && (tradeId == null || tradeId == opening.Desired.Trade) &&
                    route.Tickets.TryGetValue(opening.Desired.ReversalPeer, out closing) &&
                    closing.LeaderAccepted != null && IsReversalPair(closing.LeaderAccepted, opening.LeaderAccepted) &&
                    closing.Desired.Trade == rule.Trade && closing.LeaderFilled == closing.LeaderAccepted.Quantity &&
                    route.Trades.TryGetValue(closing.Desired.TradeKey, out oldTrade) && oldTrade.Terminal && oldTrade.LeaderNet == 0)
                {
                    rule = rule.Copy();
                    rule.Trade = opening.Desired.Trade;
                    rule.Generation = 1;
                    rule.Revision = 1;
                    rule.ReversalOpeningKey = null;
                }
            }
            return tradeId == null || rule.Trade == tradeId ? rule : null;
        }

        internal static IEnumerable<MirrorNativeDirective> NativeInstructionsForTrade(MirrorRoute route, string tradeId)
        {
            foreach (var original in route.NativeInstructions.Values)
            {
                var rule = NativeInstruction(route, original.Kind, tradeId);
                if (rule != null) yield return rule;
            }
        }

        internal static bool IsReversalPair(MirrorOrder order, MirrorOrder peer)
        {
            if (peer == null || order.ReversalPeer != peer.Key || peer.ReversalPeer != order.Key ||
                order.Instance != peer.Instance || order.Contract != peer.Contract || order.Side != peer.Side ||
                order.Exit == peer.Exit || order.Kind != MirrorKind.Market || peer.Kind != MirrorKind.Market ||
                order.NativeKind.HasValue || peer.NativeKind.HasValue || order.Group != null || peer.Group != null)
                return false;
            MirrorOrder close = order.Exit ? order : peer;
            MirrorOrder open = order.Exit ? peer : order;
            long closeEpisode, openEpisode;
            return long.TryParse(close.Trade, out closeEpisode) && long.TryParse(open.Trade, out openEpisode) &&
                closeEpisode > 0 && openEpisode > closeEpisode && openEpisode - closeEpisode == 1;
        }

        // MultiCharts can combine the two same-side market instructions into
        // one physical entry carrying the opening leg's emitted identity.
        internal static bool TryMatchCombinedReversal(MirrorOrder close, MirrorOrder open, MirrorObservation physical,
            out MirrorOrder closeTerms, out MirrorOrder openTerms, out int closeFilled)
        {
            closeTerms = openTerms = null;
            closeFilled = 0;
            MirrorOrder actual = physical.Terms;
            if (!close.Exit || open.Exit || !IsReversalPair(close, open) || physical.External || actual == null ||
                string.IsNullOrEmpty(physical.BrokerKey) || string.IsNullOrEmpty(physical.PhysicalFingerprint) ||
                !string.IsNullOrEmpty(physical.GroupKey) || actual.Key != open.Key || actual.Exit ||
                physical.State != MirrorState.Working && !Final(physical.State) ||
                actual.Quantity != (long)close.Quantity + open.Quantity || physical.Filled < 0 ||
                physical.Filled > actual.Quantity || (physical.State == MirrorState.Filled) != (physical.Filled == actual.Quantity) ||
                physical.Filled != 0 && !ValidFill(physical.AverageTicks))
                return false;

            var matchedClose = CombinedReversalTerms(close, actual);
            var matchedOpen = CombinedReversalTerms(open, actual);
            if (matchedClose == null || matchedOpen == null) return false;
            matchedClose.CombinedReversalQuantity = matchedOpen.CombinedReversalQuantity = actual.Quantity;
            closeTerms = matchedClose;
            openTerms = matchedOpen;
            closeFilled = Math.Min(close.Quantity, physical.Filled);
            return true;
        }

        private static MirrorOrder CombinedReversalTerms(MirrorOrder authored, MirrorOrder actual)
        {
            var accepted = authored.Copy();
            accepted.Withdrawn = false;
            if (accepted.SourceTifPending)
            {
                accepted.Tif = actual.Tif;
                accepted.Expiry = actual.Expiry;
                accepted.SourceTifPending = false;
            }
            var physicalLeg = actual.Copy();
            physicalLeg.Quantity = authored.Quantity;
            physicalLeg.Exit = authored.Exit;
            return accepted.SameTerms(physicalLeg) ? accepted : null;
        }

        // The host first verifies the non-manual opening wire name and the actual
        // dated source contract. Both logical updates then share one route record.
        internal bool ObserveCombinedReversal(MirrorObservation physical, out MirrorOrder openingAccepted)
        {
            openingAccepted = null;
            var actual = physical.Terms;
            if (actual.ReversalPeer == null) return false;
            var owner = KnownCombinedSource(actual.Instance, physical.BrokerKey) ??
                MappedSource(actual.Instance, physical.BrokerKey, physical.PhysicalFingerprint);
            bool combined = owner != null && owner.CombinedReversalQuantity != 0;
            if (actual.Exit && !combined) return false;
            foreach (var route in RoutesFor(actual.Instance))
            {
                MirrorTicket open, close;
                if (!route.Tickets.TryGetValue(actual.Key, out open) || open.Desired.ReversalPeer == null ||
                    !combined && actual.Quantity <= open.Desired.Quantity) continue;
                combined = true;
                MirrorOrder openTerms, closeTerms;
                int closeFilled;
                if (!route.Tickets.TryGetValue(open.Desired.ReversalPeer, out close))
                {
                    if (DuplicateCombinedReversal(open, actual, physical)) { openingAccepted = open.LeaderAccepted; continue; }
                    External(route, open.Desired.TradeKey, "Combined leader reversal is missing its authored closing episode");
                    continue;
                }
                if (!TryMatchCombinedReversal(close.Desired, open.Desired, physical, out closeTerms, out openTerms, out closeFilled) ||
                    !CanBindCombinedLeg(close, physical) || !CanBindCombinedLeg(open, physical) ||
                    owner != null && owner.Key != open.Desired.Key && owner.Key != close.Desired.Key)
                {
                    FlagCombinedReversal(route, close, open, "Combined leader reversal differs from its authored pair or physical identity");
                    continue;
                }
                if (open.CombinedReversalValue.HasValue && physical.Filled > 0 && physical.Filled == open.CombinedReversalFilled &&
                    Math.Abs(open.CombinedReversalValue.Value - physical.Filled * physical.AverageTicks.Value) > 0.000001)
                {
                    FlagCombinedReversal(route, close, open, "Combined reversal fill price changed without a new execution");
                    continue;
                }
                if (physical.Filled < open.CombinedReversalFilled || DuplicateCombinedReversal(open, actual, physical))
                { openingAccepted = open.LeaderAccepted; continue; }
                if (open.LeaderKey != null && Final(open.LeaderState) && physical.Filled == open.CombinedReversalFilled && !Final(physical.State)) continue;
                if (physical.Filled == 0 && Final(physical.State) && open.LeaderKey == null)
                {
                    FlagCombinedReversal(route, close, open, "Unaccepted combined reversal ended without a provable execution");
                    continue;
                }
                var oldTrade = route.Trades[close.Desired.TradeKey];
                var newTrade = route.Trades[open.Desired.TradeKey];
                int openFilled = physical.Filled - closeFilled;
                int closeDelta = closeFilled - close.LeaderFilled, openDelta = openFilled - open.LeaderFilled;
                if (closeDelta < 0 || openDelta < 0 || closeDelta > 0 && oldTrade.LeaderNet != -close.Desired.Side * (close.Desired.Quantity - close.LeaderFilled))
                {
                    FlagCombinedReversal(route, close, open, "Combined reversal no longer agrees with the closing strategy exposure");
                    continue;
                }
                double value = physical.Filled == 0 ? 0 : physical.Filled * physical.AverageTicks.Value;
                double delta = value - (open.CombinedReversalValue ?? 0);
                if (closeDelta + openDelta > 0 && !ValidFill(delta))
                {
                    FlagCombinedReversal(route, close, open, "Combined reversal has an inconsistent cumulative fill value");
                    continue;
                }
                // The physical average alone cannot price two legs when the
                // same update fills both. Keep the aggregate and withhold the
                // unproven leg reference from market correction and native exits.
                double? knownValue = closeDelta > 0 && openDelta > 0 ? (double?)null : delta;
                long seen = NextObservationSequence();
                ApplyCombinedLeg(route, close, oldTrade, closeTerms, physical, closeFilled, knownValue, seen);
                ApplyCombinedLeg(route, open, newTrade, openTerms, physical, openFilled, knownValue, seen);
                open.CombinedReversalValue = value;
                open.CombinedReversalFilled = physical.Filled;
                IndexSource(route.Instance, physical.BrokerKey, open);
                if (physical.State == MirrorState.Cancelled && (!close.Desired.Withdrawn || !open.Desired.Withdrawn))
                    FlagCombinedReversal(route, close, open, "Combined leader reversal was cancelled outside its authored withdrawal");
                if (physical.State == MirrorState.Rejected)
                    FlagCombinedReversal(route, close, open, "Combined leader reversal was rejected; reconcile both episodes");
                Save(route, null, null);
                openingAccepted = openTerms;
            }
            return combined;
        }

        // The same signal which authored the reversal can independently report
        // its strategy-specific broker average. The physical pair still owns
        // the quantity, identity and timing of the execution.
        internal MirrorCombinedEntryRequest CombinedEntryRequest(string instance, string orderKey, DateTime now)
        {
            MirrorCombinedEntryRequest request = null;
            foreach (var route in RoutesFor(instance))
            {
                MirrorTicket ticket;
                MirrorTrade trade;
                if (!TryCombinedOpeningForBasis(route, orderKey, out ticket, out trade)) continue;
                var fillTime = ticket.LeaderEventUtc.Value;
                var deadline = fillTime.AddMilliseconds(trade.Policy.CommandTimeoutMs);
                if (now < fillTime || now > deadline) continue;
                string fingerprint = ticket.LeaderFingerprints[ticket.LeaderKey];
                if (request == null)
                    request = new MirrorCombinedEntryRequest { OrderKey = orderKey, BrokerKey = ticket.LeaderKey, Fingerprint = fingerprint,
                        SignedPosition = trade.LeaderNet, FilledUtc = fillTime, DeadlineUtc = deadline };
                else if (request.BrokerKey != ticket.LeaderKey || request.Fingerprint != fingerprint ||
                    request.FilledUtc != fillTime || request.SignedPosition != trade.LeaderNet) return null;
                else if (deadline > request.DeadlineUtc) request.DeadlineUtc = deadline;
            }
            return request;
        }

        private static bool TryCombinedOpeningForBasis(MirrorRoute route, string orderKey, out MirrorTicket ticket, out MirrorTrade trade)
        {
            ticket = null;
            trade = null;
            if (route.Disabled || !route.Tickets.TryGetValue(orderKey, out ticket) || !IsCombinedOpening(ticket) ||
                ticket.UnpricedLeaderFilled == 0 || ticket.LeaderFilled == 0 || !Final(ticket.LeaderState) ||
                ticket.LeaderState == MirrorState.Rejected || !ticket.LeaderEventUtc.HasValue || !ticket.CombinedReversalValue.HasValue ||
                ticket.LeaderKey == null || ticket.UnprovenLeaderIds.Count != 0 || !ticket.LeaderFingerprints.ContainsKey(ticket.LeaderKey) ||
                !route.Trades.TryGetValue(ticket.Desired.TradeKey, out trade) || trade.External || trade.Detached || trade.Terminal ||
                trade.LeaderNet != ticket.Desired.Side * ticket.LeaderFilled) return false;
            var opening = ticket;
            var tradeKey = trade.Key;
            // Matching net alone cannot attribute the position to this fill.
            return !route.Tickets.Values.Any(other => other != opening && other.Desired.TradeKey == tradeKey && other.LeaderFilled != 0);
        }

        internal bool ObserveCombinedEntryBasis(string instance, MirrorCombinedEntryRequest request, int signedPosition, double averageTicks, DateTime atUtc)
        {
            if (signedPosition != request.SignedPosition || !ValidFill(averageTicks) || atUtc < request.FilledUtc || atUtc > request.DeadlineUtc)
                return false;
            bool applied = false;
            foreach (var route in RoutesFor(instance))
            {
                MirrorTicket opening;
                MirrorTrade newTrade;
                if (!TryCombinedOpeningForBasis(route, request.OrderKey, out opening, out newTrade) ||
                    opening.LeaderKey != request.BrokerKey || opening.LeaderFingerprints[request.BrokerKey] != request.Fingerprint ||
                    opening.LeaderEventUtc != request.FilledUtc || newTrade.LeaderNet != signedPosition ||
                    atUtc > request.FilledUtc.AddMilliseconds(newTrade.Policy.CommandTimeoutMs)) continue;
                double openingValue = averageTicks * opening.LeaderFilled;
                double closingValue = opening.CombinedReversalValue.Value - openingValue;
                if (!ValidFill(openingValue) || !ValidFill(closingValue) || !FitsCombinedLegValue(opening, request.BrokerKey, openingValue)) continue;
                MirrorTicket closing;
                if (route.Tickets.TryGetValue(opening.LeaderAccepted.ReversalPeer, out closing))
                {
                    if (closing.LeaderKey != request.BrokerKey || closing.LeaderFilled + opening.LeaderFilled != opening.CombinedReversalFilled ||
                        !FitsCombinedLegValue(closing, request.BrokerKey, closingValue)) continue;
                    ApplyCombinedBasis(closing, route.Trades[closing.Desired.TradeKey], request.BrokerKey, closingValue, atUtc);
                }
                ApplyCombinedBasis(opening, newTrade, request.BrokerKey, openingValue, atUtc);
                Save(route, null, null);
                applied = true;
            }
            return applied;
        }

        private static bool FitsCombinedLegValue(MirrorTicket ticket, string brokerKey, double value)
        {
            double known;
            ticket.LeaderValues.TryGetValue(brokerKey, out known);
            return ticket.UnpricedLeaderFilled != 0 ? value > known : Math.Abs(value - known) <= 0.000001;
        }

        private static void ApplyCombinedBasis(MirrorTicket ticket, MirrorTrade trade, string brokerKey, double value, DateTime atUtc)
        {
            if (ticket.UnpricedLeaderFilled == 0) return;
            double known;
            ticket.LeaderValues.TryGetValue(brokerKey, out known);
            double missing = value - known;
            // Preserve the last genuine incremental reference if another fill
            // already established it after the ambiguous combined update.
            if (!trade.ReferenceTicks.HasValue) { trade.ReferenceTicks = missing / ticket.UnpricedLeaderFilled; trade.Dirty = true; }
            ticket.LeaderValues[brokerKey] = value;
            ticket.LeaderFillValue += missing;
            ticket.UnpricedLeaderFilled = 0;
            ticket.StrategyBrokerBasisUtc = atUtc;
            ticket.Dirty = true;
        }

        private static bool CanBindCombinedLeg(MirrorTicket ticket, MirrorObservation physical)
        {
            return (ticket.LeaderKey == null || ticket.LeaderKey == physical.BrokerKey &&
                ticket.LeaderAccepted != null && ticket.LeaderAccepted.CombinedReversalQuantity == physical.Terms.Quantity) &&
                ticket.UnprovenLeaderIds.Count == 0 && FingerprintMatches(ticket.LeaderFingerprints, physical);
        }

        private static bool DuplicateCombinedReversal(MirrorTicket open, MirrorOrder actual, MirrorObservation physical)
        {
            return !physical.External && open.LeaderKey == physical.BrokerKey && open.LeaderAccepted != null &&
                open.LeaderAccepted.CombinedReversalQuantity == actual.Quantity && physical.Filled == open.CombinedReversalFilled &&
                open.LeaderState == physical.State && FingerprintMatches(open.LeaderFingerprints, physical) &&
                string.IsNullOrEmpty(physical.GroupKey) && CombinedReversalTerms(open.LeaderAccepted, actual) != null;
        }

        private static void ApplyCombinedLeg(MirrorRoute route, MirrorTicket ticket, MirrorTrade trade, MirrorOrder accepted,
            MirrorObservation physical, int filled, double? value, long seen)
        {
            BindSizing(ticket, trade, accepted);
            int delta = filled - ticket.LeaderFilled;
            if (delta > 0)
            {
                trade.RecordLeaderFill(accepted, delta);
                trade.ChangedUtc = physical.AtUtc;
                trade.ReferenceTicks = value.HasValue ? value / delta : null;
                if (value.HasValue)
                {
                    double prior;
                    ticket.LeaderValues.TryGetValue(physical.BrokerKey, out prior);
                    ticket.LeaderValues[physical.BrokerKey] = prior + value.Value;
                    ticket.LeaderFillValue += value.Value;
                }
                else ticket.UnpricedLeaderFilled += delta;
                if (accepted.Exit && trade.LeaderNet == 0) trade.Terminal = true;
                if (!accepted.Exit && ticket.FollowerKey == null && (route.Paused || route.Disconnected || trade.External)) trade.AwaitingJoin = true;
                trade.Dirty = true;
            }
            if (ticket.Desired.SourceTifPending)
            {
                ticket.Desired = ticket.Desired.Copy();
                ticket.Desired.Tif = accepted.Tif;
                ticket.Desired.Expiry = accepted.Expiry;
                ticket.Desired.SourceTifPending = false;
            }
            ticket.LeaderAccepted = accepted;
            ticket.LeaderKey = physical.BrokerKey;
            ticket.LeaderFilled = filled;
            ticket.LeaderFills[physical.BrokerKey] = filled;
            ticket.LeaderPhysicalTerms[physical.BrokerKey] = accepted;
            ticket.LeaderFingerprints[physical.BrokerKey] = physical.PhysicalFingerprint;
            ticket.LeaderState = filled == accepted.Quantity ? MirrorState.Filled : physical.State;
            ticket.LeaderSeen = true;
            ticket.LeaderSequence = seen;
            if (delta > 0 || !ticket.LeaderEventUtc.HasValue) ticket.LeaderEventUtc = physical.AtUtc;
            if (delta > 0 && ticket.FollowerKey == null) ticket.Closed = false;
            ticket.Dirty = true;
        }

        private void FlagCombinedReversal(MirrorRoute route, MirrorTicket close, MirrorTicket open, string reason)
        {
            External(route, close.Desired.TradeKey, reason);
            External(route, open.Desired.TradeKey, reason);
        }

        internal void ExternalCombinedSource(MirrorOrder opening, string reason)
        {
            foreach (var route in RoutesFor(opening.Instance))
            {
                MirrorTicket closing;
                if (route.Tickets.TryGetValue(opening.ReversalPeer, out closing)) External(route, closing.Desired.TradeKey, reason);
                External(route, opening.TradeKey, reason);
            }
        }

        // Call only after the native matcher proves ownership, instruction,
        // exposure and price. Physical acceptance still goes through the same
        // leader reducer and durable dispatch barrier as named managed orders.
        private void CheckOrderCapacity(int additions, int entries)
        {
            if (additions == 0) return;
            int retained = routes.Values.Sum(route => route.Tickets.Count);
            // Keep the remaining bounded slots available for authored exits,
            // corrections and reconciliation at full entry admission.
            if (retained + additions > MaximumActiveTickets || entries > 0 && retained + entries > MaximumAuthoredTickets)
                throw new InvalidOperationException("Order capacity reached. Archive settled trades before admitting more orders.");
        }

        public void CommitNativeAcceptance(MirrorOrder matched, DateTime atUtc)
        {
            matched.Validate();
            if (!matched.NativeKind.HasValue) throw new ArgumentException("Missing native instruction kind.");
            MirrorRoute[] subscribers = RoutesFor(matched.Instance).Where(value => !value.Disabled).ToArray();
            int additions = subscribers.Count(route => !route.Tickets.ContainsKey(matched.Key));
            CheckOrderCapacity(additions, 0);
            foreach (var route in subscribers)
            {
                var rule = NativeInstruction(route, matched.NativeKind.Value, matched.Trade);
                if (rule == null || rule.Generation != matched.Generation ||
                    matched.Name != "native:" + rule.Kind + "#" + rule.Generation.ToString(System.Globalization.CultureInfo.InvariantCulture))
                    throw new InvalidOperationException("Native acceptance has no current authored instruction.");
                MirrorTicket prior;
                if (route.Tickets.TryGetValue(matched.Key, out prior) &&
                    (matched.Contract != prior.Desired.Contract || matched.Side != prior.Desired.Side || matched.NativeKind != prior.Desired.NativeKind ||
                    matched.Revision < prior.Desired.Revision || matched.Revision == prior.Desired.Revision && !matched.SameTerms(prior.Desired)))
                    throw new InvalidOperationException("Native acceptance conflicts with its authored revision.");
                if (prior != null && matched.Group != prior.Desired.Group &&
                    !MirrorNativeTopology.AuthorizesGroupChange(prior.Desired, matched, NativeInstructionsForTrade(route, matched.Trade)))
                    throw new InvalidOperationException("Native OCO membership changed without an authored topology or terms change.");
                MirrorTrade trade;
                if (!route.Trades.TryGetValue(matched.TradeKey, out trade) || trade.Contract != matched.Contract)
                    throw new InvalidOperationException("Native acceptance requires an existing source trade on the same actual contract.");
            }
            foreach (var route in subscribers)
            {
                MirrorTicket ticket;
                if (!route.Tickets.TryGetValue(matched.Key, out ticket))
                {
                    ticket = new MirrorTicket { Desired = matched.Copy(), ChangedUtc = atUtc, SizingIndex = NextSizingIndex(route, matched.TradeKey) };
                    route.Tickets.Add(matched.Key, ticket); Trade(route, matched, atUtc);
                }
                else if (matched.Revision > ticket.Desired.Revision)
                {
                    bool changedGroup = matched.Group != ticket.Desired.Group;
                    ticket.Desired = matched.Copy(); ticket.ChangedUtc = atUtc; ticket.Dirty = true;
                    ticket.Closed = false;
                    if (changedGroup && ticket.FollowerKey != null)
                    {
                        ticket.ReplaceAfterCancel = true;
                        if (Final(ticket.FollowerState) && ticket.Pending == null) RetireFollower(ticket);
                    }
                }
                else continue;
                Save(route, null, null);
            }
        }

        private static void RecordEpisode(MirrorRoute route, string trade)
        {
            long episode;
            if (long.TryParse(trade, out episode)) route.LastEpisode = Math.Max(route.LastEpisode, episode);
        }

        private static int NextSizingIndex(MirrorRoute route, string tradeKey)
        {
            int latest = -1;
            foreach (var ticket in route.Tickets.Values)
                if (!ticket.Correction && ticket.Desired.TradeKey == tradeKey) latest = Math.Max(latest, ticket.SizingIndex);
            return checked(latest + 1);
        }

        private MirrorTrade Trade(MirrorRoute route, MirrorOrder order, DateTime atUtc)
        {
            string key = order.TradeKey;
            MirrorTrade trade;
            if (!route.Trades.TryGetValue(key, out trade))
            {
                RecordEpisode(route, order.Trade);
                trade = new MirrorTrade { Key = key, Contract = order.Contract,
                    ChangedUtc = atUtc, Policy = route.Policy.Copy(), AwaitingJoin = route.Disconnected };
                route.Trades.Add(key, trade);
                accountExposures = null;
            }
            if (trade.Contract != order.Contract) throw new InvalidOperationException("A trade changed contract.");
            return trade;
        }

        private bool SharePriceAcceptance(MirrorObservation observation, MirrorOrder order)
        {
            if (observation.State != MirrorState.Working || observation.External || observation.OcoReduction ||
                order.Withdrawn || string.IsNullOrEmpty(observation.PhysicalFingerprint)) return false;
            var subscribers = RoutesFor(order.Instance).ToArray();
            if (subscribers.Length < 2 || subscribers.Length > MaximumFollowersPerInstance) return false;
            Dictionary<string, MirrorTicket> owners; MirrorTicket mapped;
            if (!sourcePhysical.TryGetValue(observation.BrokerKey, out owners) ||
                !owners.TryGetValue(order.Instance, out mapped) || mapped.Desired.Key != order.Key) return false;
            foreach (var route in subscribers)
            {
                MirrorTicket ticket; MirrorTrade trade; int filled; string fingerprint;
                string physicalGroup;
                if (route.Disabled || route.Paused || route.Disconnected || !route.Tickets.TryGetValue(order.Key, out ticket) ||
                    !route.Trades.TryGetValue(order.TradeKey, out trade) || trade.External || trade.Terminal || trade.Detached ||
                    ticket.Dirty || ticket.Closed || ticket.PendingLeaderCancellation || ticket.LeaderCancellationEligible ||
                    !ticket.LeaderSeen || ticket.LeaderState != MirrorState.Working || ticket.LeaderKey != observation.BrokerKey ||
                    ticket.LeaderSequence >= observation.Sequence || !ticket.FollowerSeen || !Working(ticket) || ticket.ReplaceAfterCancel ||
                    ticket.UnprovenLeaderIds.Count != 0 || !ticket.LeaderFingerprints.TryGetValue(observation.BrokerKey, out fingerprint) ||
                    fingerprint != observation.PhysicalFingerprint || !GroupMatches(ticket.LeaderOcoIds, observation) ||
                    !ticket.LeaderFills.TryGetValue(observation.BrokerKey, out filled) || filled != observation.Filled ||
                    !order.SameTerms(ticket.Desired) || order.Revision != ticket.Desired.Revision ||
                    !order.SameNonPriceTerms(ticket.LeaderAccepted) || order.SameTerms(ticket.LeaderAccepted) ||
                    ticket.LeaderOcoIds.TryGetValue(observation.BrokerKey, out physicalGroup) && !string.IsNullOrEmpty(physicalGroup) ||
                    ticket.WorkingAmendments != null && ticket.WorkingAmendments.Length == MirrorTicket.MaximumWorkingAmendments) return false;
            }
            var record = new MirrorRecord { Version = 4, Sequence = ++sequence, SourceRevision = order,
                RevisionRoutes = subscribers.Select(route => route.Key).ToArray(), RevisionUtc = observation.AtUtc,
                AcceptanceSequence = observation.Sequence, AcceptedBrokerKey = observation.BrokerKey,
                AcceptedFingerprint = observation.PhysicalFingerprint };
            Append(record);
            foreach (var route in subscribers)
            {
                record.ApplyRevision(route.Tickets[order.Key], true);
                route.AwaitingEvent = false;
                if (retirement != null && retirement.Snapshot.Key == route.Key && retiringTrade.Key == order.TradeKey)
                    retirementChanged = true;
            }
            return true;
        }

        public void ObserveLeader(MirrorObservation observation)
        {
            observationSequence = Math.Max(observationSequence, observation.Sequence);
            if (observation.Terms == null) throw new ArgumentException("Leader observation needs logical identity.");
            MirrorOrder receivedTerms = observation.Terms.Copy();
            if (SharePriceAcceptance(observation, receivedTerms)) return;
            foreach (MirrorRoute route in RoutesFor(observation.Terms.Instance))
            {
                MirrorTicket ticket;
                if (!route.Tickets.TryGetValue(observation.Terms.Key, out ticket)) continue;
                if (ticket.LeaderAccepted != null && ticket.LeaderAccepted.CombinedReversalQuantity != 0 &&
                    observation.BrokerKey != ticket.LeaderKey)
                {
                    MirrorTicket peer;
                    if (route.Tickets.TryGetValue(ticket.LeaderAccepted.ReversalPeer, out peer))
                        External(route, peer.Desired.TradeKey, "A separate leader order conflicts with the accepted combined reversal");
                    External(route, ticket.Desired.TradeKey, "A separate leader order conflicts with the accepted combined reversal");
                    continue;
                }
                if (RepeatsReviewedCancellation(ticket, true, observation)) continue;
                if (MatchesReviewedAlias(ticket, true, observation.BrokerKey, observation.PhysicalFingerprint))
                { FlagChangedReviewedCancellation(route, ticket, true); continue; }
                MirrorTrade trade = Trade(route, ticket.Desired, observation.AtUtc);
                Dictionary<string, MirrorTicket> physicalMap; MirrorTicket priorOwner;
                if (sourcePhysical.TryGetValue(observation.BrokerKey, out physicalMap) && physicalMap.TryGetValue(route.Instance, out priorOwner) &&
                    priorOwner.Desired.Key != ticket.Desired.Key)
                { External(route, trade.Key, "Leader physical order is already attributed to another logical order"); continue; }
                if (ticket.UnprovenLeaderIds.Contains(observation.BrokerKey) || !FingerprintMatches(ticket.LeaderFingerprints, observation))
                { External(route, trade.Key, "Leader physical identity changed; local order ID may have been reused"); continue; }
                int previousFill;
                if (!ticket.LeaderFills.TryGetValue(observation.BrokerKey, out previousFill)) previousFill = 0;
                MirrorOrder physicalTerms;
                if (observation.BrokerKey != ticket.LeaderKey && ticket.LeaderPhysicalTerms.TryGetValue(observation.BrokerKey, out physicalTerms))
                {
                    if (observation.Filled <= previousFill) continue;
                    if (observation.External || !observation.Terms.SameTerms(physicalTerms) || !ValidFill(observation.AverageTicks))
                    {
                        External(route, trade.Key, "Retired leader order execution requires attribution review");
                        continue;
                    }
                    int late = observation.Filled - previousFill;
                    double previousValue;
                    ticket.LeaderValues.TryGetValue(observation.BrokerKey, out previousValue);
                    double value = observation.Filled * observation.AverageTicks.Value;
                    trade.ReferenceTicks = (value - previousValue) / late;
                    FlagLateCancelledEpisodeFill(route, trade, true);
                    trade.RecordLeaderFill(physicalTerms, late);
                    trade.ChangedUtc = observation.AtUtc;
                    if (physicalTerms.Exit && trade.LeaderNet == 0) trade.Terminal = true;
                    ticket.LeaderFillValue += value - previousValue;
                    ticket.LeaderValues[observation.BrokerKey] = value;
                    ticket.LeaderFills[observation.BrokerKey] = observation.Filled;
                    CaptureFingerprint(ticket.LeaderFingerprints, observation);
                    ticket.LeaderFilled += late;
                    ticket.LeaderEventUtc = observation.AtUtc;
                    RememberGroup(ticket.LeaderOcoIds, observation);
                    ticket.Dirty = trade.Dirty = true;
                    Save(route, null, null);
                    continue;
                }
                if (ticket.LeaderSeen && !observation.External && observation.BrokerKey == ticket.LeaderKey &&
                    observation.Filled == previousFill && observation.State == ticket.LeaderState &&
                    observation.Terms.SameTerms(ticket.LeaderAccepted) && GroupMatches(ticket.LeaderOcoIds, observation) &&
                    (!ticket.Desired.Exit || string.IsNullOrEmpty(observation.GroupKey) ||
                     ticket.LeaderOcoWatermarks.ContainsKey(observation.BrokerKey))) continue;
                if (observation.Sequence <= ticket.LeaderSequence && observation.Filled <= previousFill) continue;
                if (observation.Filled < previousFill) continue;
                if (observation.BrokerKey == ticket.LeaderKey && Final(ticket.LeaderState) && !Final(observation.State) && observation.Filled <= previousFill) continue;
                bool cancellation = observation.State == MirrorState.Cancelled;
                bool validWithdrawal = cancellation && ticket.Desired.Withdrawn;
                bool termsMatch = observation.Terms.SameTerms(ticket.Desired);
                bool ocoReduction = ProvesLeaderReduction(route, ticket, observation);
                bool reducedAmendment = MatchesReducedSourceAmendment(ticket, observation);
                int reducedBy = ocoReduction ? ticket.LeaderAccepted.Quantity - receivedTerms.Quantity : 0;
                bool acceptedQuantityChanged = ticket.LeaderAccepted == null || ticket.LeaderAccepted.Quantity != receivedTerms.Quantity;
                string priorSourceGroup;
                bool sourceGroupChanged = !string.IsNullOrEmpty(observation.GroupKey) &&
                    ticket.LeaderOcoIds.TryGetValue(observation.BrokerKey, out priorSourceGroup) &&
                    !string.IsNullOrEmpty(priorSourceGroup) && priorSourceGroup != observation.GroupKey;
                bool priorFill = observation.Filled > previousFill && observation.Terms.SameTerms(ticket.LeaderAccepted);
                // A first broker acknowledgement/fill may arrive after the
                // completed strategy frame already withdrew its working slot.
                // The withdrawal changes intent, not the provenance of a
                // transaction executing that exact earlier authored order.
                bool lateAuthored = false;
                if (ticket.Desired.Withdrawn)
                {
                    var beforeWithdrawal = ticket.Desired.Copy(); beforeWithdrawal.Withdrawn = false;
                    lateAuthored = observation.Terms.SameTerms(beforeWithdrawal);
                }
                bool groupedCancellation = cancellation && (ticket.Desired.Group != null || ticket.Desired.Exit &&
                    (route.Tickets.Values.Any(value => value != ticket && value.Desired.Trade == ticket.Desired.Trade &&
                        value.Desired.Exit && value.Desired.Kind == MirrorKind.Market && !value.Desired.Withdrawn) ||
                     NativeInstruction(route, MirrorNativeKind.SessionExit, ticket.Desired.Trade) != null));
                bool acceptedCancellation = cancellation && observation.BrokerKey == ticket.LeaderKey &&
                    observation.Terms.SameTerms(ticket.LeaderAccepted);
                // A priced amendment can be implemented by MultiCharts as
                // cancel-old then acknowledge-new, across separate SDK pumps.
                // Committed changed terms justify waiting, never cancelling a
                // follower. Only the actual replacement ack releases this wait;
                // the existing durable cancellation deadline handles no ack.
                var acknowledgedAuthored = ticket.LeaderAuthored ?? ticket.LeaderAccepted;
                bool replacementCancellation = acceptedCancellation && !observation.External &&
                    observation.Filled == previousFill && ticket.LeaderState == MirrorState.Working &&
                    ticket.Desired.Kind != MirrorKind.Market && !ticket.Desired.Withdrawn &&
                    ticket.Desired.Revision > acknowledgedAuthored.Revision &&
                    ticket.Desired.SameWorkingSlot(acknowledgedAuthored) &&
                    !ticket.Desired.SameTerms(acknowledgedAuthored);
                // Named exits can have actual platform OCO membership without
                // an explicit logical Group in the strategy API. A cancellation
                // waits for its OWN mapped peer's execution; it never borrows
                // unrelated account fills as proof of an automatic action.
                groupedCancellation |= cancellation && observation.Filled == previousFill &&
                    (acceptedCancellation || ocoReduction) && HasPhysicalLeaderPeer(route, ticket, observation);
                bool terminalPeer = groupedCancellation && observation.Filled == previousFill &&
                    !string.IsNullOrEmpty(observation.GroupKey) && MatchesTerminalPeer(ticket.Desired, observation.Terms);
                bool changedCancelGroup = cancellation && ticket.LeaderOcoIds.ContainsKey(observation.BrokerKey) &&
                    !GroupMatches(ticket.LeaderOcoIds, observation);
                if (observation.External || changedCancelGroup || sourceGroupChanged && ticket.Desired.Group == null ||
                    !(termsMatch || priorFill || lateAuthored || acceptedCancellation || terminalPeer || ocoReduction || reducedAmendment) ||
                    cancellation && !validWithdrawal && !groupedCancellation && !replacementCancellation)
                {
                    External(route, trade.Key, "Leader changed outside its authored revision");
                    continue;
                }
                int fill = observation.Filled - previousFill;
                if (fill > 0 && !ValidFill(observation.AverageTicks))
                {
                    External(route, trade.Key, "Leader fill reference is missing");
                    continue;
                }
                if (reducedAmendment) ticket.LeaderAuthored = ticket.Desired.Copy();
                else if (ocoReduction)
                {
                    if (ticket.Desired.SameTerms(ticket.LeaderAccepted)) ticket.LeaderAuthored = ticket.Desired.Copy();
                    else if (ticket.LeaderAuthored == null) ticket.LeaderAuthored = ticket.LeaderAccepted.Copy();
                }
                else if (termsMatch) ticket.LeaderAuthored = null;
                if (!ocoReduction && !reducedAmendment && observation.State != MirrorState.Rejected && observation.State != MirrorState.Unknown)
                    BindSizing(ticket, trade, receivedTerms);
                if (fill > 0)
                {
                    double totalValue = observation.Filled * observation.AverageTicks.Value;
                    double previousValue;
                    if (!ticket.LeaderValues.TryGetValue(observation.BrokerKey, out previousValue)) previousValue = 0;
                    trade.ReferenceTicks = (totalValue - previousValue) / fill;
                    FlagLateCancelledEpisodeFill(route, trade, true);
                    trade.RecordLeaderFill(ticket.Desired, fill);
                    trade.ChangedUtc = observation.AtUtc;
                    ticket.LeaderFillValue += totalValue - previousValue;
                    ticket.LeaderValues[observation.BrokerKey] = totalValue;
                    if (ticket.Desired.Exit && trade.LeaderNet == 0) trade.Terminal = true;
                    if (!ticket.Desired.Exit && ticket.FollowerKey == null && (route.Paused || route.Disconnected || trade.External))
                        trade.AwaitingJoin = true;
                }
                ticket.Dirty = true;
                if (fill > 0) trade.Dirty = true;
                ticket.LeaderFills[observation.BrokerKey] = observation.Filled;
                ticket.LeaderFilled += fill;
                ticket.LeaderKey = observation.BrokerKey;
                ticket.LeaderSequence = observation.Sequence;
                ticket.LeaderEventUtc = observation.AtUtc;
                bool workingRevision = !ocoReduction && observation.State == MirrorState.Working &&
                    (ticket.LeaderState == MirrorState.Working ||
                     ticket.PendingLeaderCancellation && ticket.LeaderState == MirrorState.Cancelled) &&
                    fill == 0 && (termsMatch || reducedAmendment) && !ticket.Desired.Withdrawn && !trade.Terminal &&
                    !trade.External && !route.Paused && !route.Disconnected && !route.Disabled &&
                    (HasSubmittedFollower(ticket) || ticket.Replacements > 0 && ticket.WorkingAmendments != null) &&
                    (!ticket.ReplaceAfterCancel || ticket.WorkingAmendments != null) &&
                    ticket.Desired.SameWorkingSlot(ticket.LeaderAccepted) && !ticket.Desired.SameTerms(ticket.LeaderAccepted);
                if (workingRevision)
                {
                    var queued = ticket.WorkingAmendments;
                    if (queued != null && queued.Length == MirrorTicket.MaximumWorkingAmendments)
                        External(route, trade.Key, "Confirmed amendment backlog exceeded capacity; review working orders");
                    else ticket.QueueWorkingAmendment();
                }
                else if (!replacementCancellation && ticket.WorkingAmendments != null &&
                    (observation.State != MirrorState.Working || fill != 0 || !receivedTerms.SameWorkingSlot(ticket.WorkingAmendments[0])))
                    ticket.WorkingAmendments = null;
                ticket.LeaderState = observation.State;
                ticket.LeaderAccepted = receivedTerms;
                ticket.Dirty = true;
                ticket.LeaderPhysicalTerms[observation.BrokerKey] = receivedTerms;
                IndexSource(route.Instance, observation.BrokerKey, ticket);
                CaptureFingerprint(ticket.LeaderFingerprints, observation);
                RememberGroup(ticket.LeaderOcoIds, observation);
                if (ticket.Desired.Exit && !string.IsNullOrEmpty(observation.GroupKey))
                {
                    int watermark;
                    if (ocoReduction)
                    {
                        ticket.LeaderOcoWatermarks.TryGetValue(observation.BrokerKey, out watermark);
                        ticket.LeaderOcoWatermarks[observation.BrokerKey] = checked(watermark + reducedBy);
                    }
                    else if (termsMatch && observation.State == MirrorState.Working && (acceptedQuantityChanged || sourceGroupChanged) ||
                        !ticket.LeaderOcoWatermarks.ContainsKey(observation.BrokerKey))
                        ticket.LeaderOcoWatermarks[observation.BrokerKey] = SiblingLeaderFills(route, ticket, observation.GroupKey);
                }
                ticket.PendingLeaderCancellation = (groupedCancellation || replacementCancellation) && !validWithdrawal;
                if (ticket.PendingLeaderCancellation) ticket.ChangedUtc = observation.AtUtc;
                ticket.LeaderCancellationEligible = validWithdrawal;
                ticket.LeaderSeen = observation.State == MirrorState.Working || observation.State == MirrorState.Filled || observation.State == MirrorState.Cancelled;
                if (observation.State == MirrorState.Rejected)
                {
                    route.Paused = true;
                    route.Reason = "Leader rejected an authored order";
                }
                Save(route, null, null);
            }
        }

        public void External(MirrorRoute route, string tradeKey, string reason)
        {
            MirrorTrade trade;
            if (route.Trades.TryGetValue(tradeKey, out trade))
            {
                var tickets = route.Tickets.Values.Where(t => t.Desired.TradeKey == tradeKey).ToArray();
                foreach (var ticket in tickets.Where(t => t.WorkingAmendments != null))
                { ticket.WorkingAmendments = null; ticket.Dirty = true; }
                long observed = tickets.Select(t => t.LeaderSequence).DefaultIfEmpty().Max();
                if (trade.External && route.Reason == reason && trade.InterventionObservation == observed &&
                    trade.InterventionRevisions != null && trade.InterventionRevisions.Count == tickets.Length &&
                    tickets.All(t => { long revision; return trade.InterventionRevisions.TryGetValue(t.Desired.Key, out revision) &&
                        revision == t.Desired.Revision; })) return;
                trade.InterventionRevisions = tickets.ToDictionary(t => t.Desired.Key, t => t.Desired.Revision);
                trade.InterventionObservation = observed;
                trade.External = true; trade.Dirty = true;
            }
            route.Reason = reason;
            Save(route, null, null);
        }

        public string AdoptableRevision(MirrorRoute route, MirrorTrade trade)
        {
            if (!trade.External || trade.Detached || trade.Terminal || trade.Skipped || trade.Correcting || trade.JoinApproved ||
                trade.InterventionRevisions == null || trade.ExpectedFollowerNet != trade.FollowerNet || route.Disabled || route.Disconnected ||
                route.SourceContext == null || route.SourceContext.Contract.Key != trade.Contract ||
                commands.Values.Any(c => routes[c.Route].Destination == route.Destination)) return null;
            var choices = new List<string>();
            var tickets = route.Tickets.Values.Where(t => t.Desired.TradeKey == trade.Key).OrderBy(t => t.Desired.Key, StringComparer.Ordinal).ToArray();
            foreach (var instruction in NativeInstructionsForTrade(route, trade.Key.Substring(route.Instance.Length + 1)))
                if (!tickets.Any(t => t.Desired.NativeKind == instruction.Kind && t.Desired.Generation == instruction.Generation &&
                    !t.Desired.Withdrawn && t.LeaderSeen && t.LeaderState == MirrorState.Working)) return null;
            foreach (var group in tickets.Where(t => t.Desired.Group != null && !t.Desired.Withdrawn && !Final(t.LeaderState)).GroupBy(t => t.Desired.Group))
            {
                var legs = group.ToArray();
                if (legs.Length < 2 || legs.Any(t => t.LeaderKey == null || t.FollowerKey == null ||
                    !t.LeaderOcoIds.ContainsKey(t.LeaderKey) || string.IsNullOrEmpty(t.LeaderOcoIds[t.LeaderKey]) ||
                    !t.FollowerOcoIds.ContainsKey(t.FollowerKey) || string.IsNullOrEmpty(t.FollowerOcoIds[t.FollowerKey])) ||
                    legs.Select(t => t.LeaderOcoIds[t.LeaderKey]).Distinct().Count() != 1 ||
                    legs.Select(t => t.FollowerOcoIds[t.FollowerKey]).Distinct().Count() != 1) return null;
            }
            foreach (var t in tickets)
            {
                if (t.External || t.Correction || t.PendingLeaderCancellation || t.ReplaceAfterCancel ||
                    AllocatedQuantity(route, t, trade, t.Desired, t.LeaderFilled) != t.FollowerFilled || t.UnprovenLeaderIds.Count != 0 || t.UnprovenFollowerIds.Count != 0) return null;
                if (t.LeaderKey == null || !t.LeaderKey.StartsWith(route.SourceContext.Profile + "|" + route.SourceContext.Account + "|", StringComparison.Ordinal) ||
                    !t.LeaderSeen || !t.LeaderFingerprints.ContainsKey(t.LeaderKey)) return null;
                if (t.FollowerKey != null && (!t.FollowerKey.StartsWith(route.Destination + "|", StringComparison.Ordinal) ||
                    !t.FollowerSeen || !t.FollowerFingerprints.ContainsKey(t.FollowerKey))) return null;
                if (Final(t.LeaderState))
                {
                    if (t.FollowerKey != null && !Final(t.FollowerState) || t.LeaderState == MirrorState.Rejected ||
                        t.FollowerKey != null && t.FollowerState != t.LeaderState || t.LeaderState == MirrorState.Cancelled && !t.Desired.Withdrawn) return null;
                    continue;
                }
                long prior;
                trade.InterventionRevisions.TryGetValue(t.Desired.Key, out prior);
                if (t.LeaderState != MirrorState.Working || t.Desired.Withdrawn || t.Desired.Kind == MirrorKind.Market ||
                    t.Closed || t.LeaderSequence <= trade.InterventionObservation || t.Desired.Revision <= prior ||
                    !t.Desired.SameTerms(t.LeaderAccepted) || t.Desired.Revision != t.LeaderAccepted.Revision ||
                    t.FollowerKey == null || t.FollowerState != MirrorState.Working || t.Accepted == null ||
                    t.Accepted.Group != t.Desired.Group || t.Accepted.Side != t.Desired.Side || t.Accepted.Contract != t.Desired.Contract) return null;
                string primaryGroup, followerGroup;
                if (t.Desired.Group == null && (t.LeaderOcoIds.TryGetValue(t.LeaderKey, out primaryGroup) && !string.IsNullOrEmpty(primaryGroup) ||
                    t.FollowerOcoIds.TryGetValue(t.FollowerKey, out followerGroup) && !string.IsNullOrEmpty(followerGroup))) return null;
                choices.Add(string.Format(System.Globalization.CultureInfo.InvariantCulture,
                    "{0} revision {1}, {2} {3} {4}, stop {5} limit {6} ticks, leader {7}, follower {8}, filled {9}, observation {10}/{11}",
                    t.Desired.Name, t.Desired.Revision, t.Desired.Side > 0 ? "buy" : "sell", t.Desired.Quantity, t.Desired.Kind,
                    t.Desired.StopTicks, t.Desired.LimitTicks, t.LeaderKey, t.FollowerKey, t.LeaderFilled, t.LeaderSequence, t.FollowerSequence));
            }
            return choices.Count == 0 ? null : string.Join(Environment.NewLine, choices);
        }

        public void AdoptRevision(string routeKey, string tradeKey, string reviewedChoice)
        {
            var route = routes[routeKey]; var trade = route.Trades[tradeKey];
            if (string.IsNullOrEmpty(reviewedChoice) || reviewedChoice != AdoptableRevision(route, trade))
                throw new InvalidOperationException("Refresh and review the currently confirmed strategy revision before adoption.");
            // Every retained execution was matched separately and every live
            // order already has a follower. No missed entry is admitted here.
            trade.External = false; trade.AwaitingJoin = false; trade.Dirty = true;
            route.Paused = true;
            route.Reason = "Operator adopted " + reviewedChoice + ". Review and resume the reconciled follower.";
            Save(route, null, null);
        }

        // This records a real, explicitly selected manual follower close. It
        // never creates a broker command, changes a leader target, or resumes
        // the isolated route. A signed balance edit is not recovery evidence.
        public bool AttributeFollowerClose(string routeKey, string tradeKey, MirrorObservation proof, bool operatorConfirmed)
        {
            if (!operatorConfirmed || proof == null || proof.Terms == null || string.IsNullOrWhiteSpace(proof.BrokerKey) ||
                string.IsNullOrWhiteSpace(proof.PhysicalFingerprint) || !ValidFill(proof.AverageTicks))
                throw new InvalidOperationException("Explicit operator choice and a verified physical fill are required.");
            var route = routes[routeKey]; var trade = route.Trades[tradeKey];
            if (!proof.BrokerKey.StartsWith(route.Destination + "|", StringComparison.Ordinal) ||
                proof.Terms.Contract != trade.Contract || proof.State != MirrorState.Filled || proof.Filled <= 0 ||
                proof.Filled != proof.Terms.Quantity || proof.Terms.Side != 1 && proof.Terms.Side != -1)
                throw new InvalidOperationException("Choose a fully filled physical close on this follower and actual contract.");
            KeyValuePair<MirrorRoute, MirrorTicket> mapped;
            if (followerPhysical.TryGetValue(proof.BrokerKey, out mapped))
            {
                var ticket = mapped.Value;
                if (mapped.Key.Key == routeKey && ticket.Desired.TradeKey == tradeKey &&
                    ticket.External && ticket.Correction && ticket.FollowerFilled == proof.Filled &&
                    ticket.FollowerFingerprints.ContainsKey(proof.BrokerKey) &&
                    ticket.FollowerFingerprints[proof.BrokerKey] == proof.PhysicalFingerprint) return false;
                throw new InvalidOperationException("This physical order is already allocated; it cannot close another strategy ledger.");
            }
            if (route.Disconnected || !route.Paused && !trade.External && !trade.Detached ||
                trade.FollowerNet == 0 || Math.Sign(trade.FollowerNet) == proof.Terms.Side ||
                proof.Filled > Math.Abs((long)trade.FollowerNet) || commands.Values.Any(command =>
                    command.Route == routeKey && command.Order.TradeKey == tradeKey))
                throw new InvalidOperationException("Isolate and reconcile the trade first; an allocated close cannot increase or reverse its exposure.");
            if (routes.Values.Sum(value => value.Tickets.Count) >= MaximumActiveTickets)
                throw new InvalidOperationException("Recovery ticket capacity reached; archive settled history before allocating another close.");
            var order = proof.Terms.Copy(); order.Instance = route.Instance;
            order.Trade = tradeKey.Substring(route.Instance.Length + 1);
            order.Name = "operator-close:" + proof.BrokerKey; order.BaseName = order.Name;
            order.Revision = 1; order.Generation = 1; order.Exit = true; order.Withdrawn = true;
            order.NativeKind = null; order.Group = null; order.SourceTifPending = false; order.Validate();
            var allocation = new MirrorTicket { Desired = order, FollowerKey = proof.BrokerKey,
                FollowerFillValue = proof.Filled * proof.AverageTicks.Value,
                External = true, Correction = true, Closed = true, ChangedUtc = proof.AtUtc };
            allocation.FollowerFills.Add(proof.BrokerKey, 0);
            route.Tickets.Add(order.Key, allocation); IndexTicket(route, allocation);
            ObserveFollower(routeKey, order.Key, new MirrorObservation { BrokerKey = proof.BrokerKey,
                PhysicalFingerprint = proof.PhysicalFingerprint, Terms = order.Copy(), State = proof.State,
                Filled = proof.Filled, AverageTicks = proof.AverageTicks, Sequence = proof.Sequence, AtUtc = proof.AtUtc });
            return true;
        }

        public void DetachTrade(string routeKey, string tradeKey)
        {
            MirrorRoute route = routes[routeKey];
            MirrorTrade trade = route.Trades[tradeKey];
            if (commands.Values.Any(command => command.Route == routeKey &&
                command.Order.TradeKey == tradeKey))
                throw new InvalidOperationException("Resolve in-flight trade commands before detaching.");
            trade.External = true;
            trade.Detached = true;
            trade.Terminal = true;
            trade.AwaitingJoin = false;
            trade.Dirty = true;
            route.Reason = "Trade detached by operator; follower orders and exposure retained";
            Save(route, null, null);
        }

        internal MirrorTicket[] CancellableRecoveryTickets(MirrorRoute route, MirrorTrade trade)
        {
            if (!route.Paused || route.Disconnected || route.Disabled || route.SourceContext == null ||
                trade.LeaderNet != 0 || trade.FollowerNet != 0 || trade.JoinApproved || trade.Correcting ||
                commands.Values.Any(command => command.Route == route.Key && command.Order.TradeKey == trade.Key))
                return new MirrorTicket[0];
            var tickets = route.Tickets.Values.Where(ticket => ticket.Desired.TradeKey == trade.Key)
                .OrderBy(ticket => ticket.Desired.Key, StringComparer.Ordinal).ToArray();
            if (tickets.Any(ticket => ticket.Correction || ticket.Desired.Exit || ticket.Pending != null ||
                ticket.LeaderFilled != 0 || ticket.FollowerFilled != 0 || ticket.HistoricalFilled != 0 ||
                ticket.LeaderFills.Values.Any(fill => fill != 0) || ticket.FollowerFills.Values.Any(fill => fill != 0) ||
                ticket.UnprovenLeaderIds.Count != 0 || ticket.UnprovenFollowerIds.Count != 0))
                return new MirrorTicket[0];
            var unsettled = tickets.Where(ticket => !ticket.Closed || !Final(ticket.LeaderState) ||
                ticket.FollowerKey != null && !Final(ticket.FollowerState)).ToArray();
            string primary = route.SourceContext.Profile + "|" + route.SourceContext.Account + "|";
            if (unsettled.Any(ticket => ticket.LeaderKey == null || ticket.FollowerKey == null ||
                !ticket.LeaderKey.StartsWith(primary, StringComparison.Ordinal) ||
                !ticket.FollowerKey.StartsWith(route.Destination + "|", StringComparison.Ordinal) ||
                ticket.LeaderFingerprints.Count != 1 || !ticket.LeaderFingerprints.ContainsKey(ticket.LeaderKey) ||
                ticket.FollowerFingerprints.Count != 1 || !ticket.FollowerFingerprints.ContainsKey(ticket.FollowerKey) ||
                !ticket.LeaderFills.ContainsKey(ticket.LeaderKey) || !ticket.FollowerFills.ContainsKey(ticket.FollowerKey) ||
                ticket.LeaderAccepted == null || ticket.Accepted == null)) return new MirrorTicket[0];
            return unsettled;
        }

        internal static string CancellationReview(IEnumerable<MirrorTicket> tickets)
        {
            return string.Join(Environment.NewLine, tickets.Select(ticket => string.Format(
                System.Globalization.CultureInfo.InvariantCulture, "{0} revision {1} | Leader {2} | Follower {3}",
                ticket.Desired.Name, ticket.Desired.Revision, ticket.LeaderKey, ticket.FollowerKey)));
        }

        internal void ReconcileCancelledEntries(string routeKey, string tradeKey, string reviewed,
            IDictionary<string, MirrorObservation> evidence, DateTime reviewedUtc)
        {
            var route = routes[routeKey]; var trade = route.Trades[tradeKey];
            var tickets = CancellableRecoveryTickets(route, trade);
            if (journal.Failure != null || tickets.Length == 0 || reviewed != CancellationReview(tickets) ||
                evidence == null || evidence.Count != tickets.Length * 2)
                throw new InvalidOperationException("The cancellation review is stale or incomplete. Refresh the selected trade.");
            bool reidentified = false;
            foreach (var ticket in tickets)
            {
                MirrorObservation leader, follower;
                if (!evidence.TryGetValue(ticket.LeaderKey, out leader) || !evidence.TryGetValue(ticket.FollowerKey, out follower) ||
                    !ProvesCancelledEntry(ticket, true, leader) || !ProvesCancelledEntry(ticket, false, follower))
                    throw new InvalidOperationException("Each mapped order must have matching broker IDs and terms, a confirmed cancellation and zero fills.");
                reidentified |= ticket.LeaderFingerprints[ticket.LeaderKey] != leader.PhysicalFingerprint ||
                    ticket.FollowerFingerprints[ticket.FollowerKey] != follower.PhysicalFingerprint;
            }
            if (!reidentified) throw new InvalidOperationException("No rebuilt broker order identity requires this review.");
            foreach (var ticket in tickets)
            {
                ticket.ReviewedLeaderCancellation = evidence[ticket.LeaderKey].PhysicalFingerprint;
                ticket.ReviewedFollowerCancellation = evidence[ticket.FollowerKey].PhysicalFingerprint;
                ticket.CancellationReviewedUtc = reviewedUtc;
                ticket.LeaderState = ticket.FollowerState = MirrorState.Cancelled;
                ticket.LeaderSeen = ticket.FollowerSeen = ticket.Closed = ticket.Dirty = true;
                ticket.PendingLeaderCancellation = ticket.ReplaceAfterCancel = false;
                ticket.WorkingAmendments = null;
            }
            trade.Terminal = trade.Detached = trade.Dirty = true;
            trade.AwaitingJoin = false;
            route.Reason = "Cancelled entries reconciled. Review and resume this follower when ready.";
            Save(route, null, null);
        }

        private static bool ProvesCancelledEntry(MirrorTicket ticket, bool leader, MirrorObservation observation)
        {
            string key = leader ? ticket.LeaderKey : ticket.FollowerKey;
            var groups = leader ? ticket.LeaderOcoIds : ticket.FollowerOcoIds;
            var original = leader ? ticket.LeaderFingerprints : ticket.FollowerFingerprints;
            var accepted = leader ? ticket.LeaderAccepted : ticket.Accepted;
            return observation != null && observation.BrokerKey == key && observation.State == MirrorState.Cancelled &&
                observation.Filled == 0 && accepted.SameTerms(observation.Terms) && GroupMatches(groups, observation) &&
                MirrorPhysicalIdentity.SameBrokerIdentity(original[key], observation.PhysicalFingerprint);
        }

        internal static bool RepeatsReviewedCancellation(MirrorTicket ticket, bool leader, MirrorObservation observation)
        {
            string fingerprint = leader ? ticket.ReviewedLeaderCancellation : ticket.ReviewedFollowerCancellation;
            return fingerprint != null && observation != null && observation.PhysicalFingerprint == fingerprint && ProvesCancelledEntry(ticket, leader, observation);
        }

        internal static bool MatchesReviewedAlias(MirrorTicket ticket, bool leader, string key, string fingerprint)
        {
            string reviewed = leader ? ticket.ReviewedLeaderCancellation : ticket.ReviewedFollowerCancellation;
            if (key == null || reviewed == null || reviewed != fingerprint || key != (leader ? ticket.LeaderKey : ticket.FollowerKey)) return false;
            string original;
            return (leader ? ticket.LeaderFingerprints : ticket.FollowerFingerprints).TryGetValue(key, out original) && original != reviewed;
        }

        internal void FlagChangedReviewedCancellation(MirrorRoute route, MirrorTicket ticket, bool leader)
        {
            string key = leader ? ticket.LeaderKey : ticket.FollowerKey;
            string reason = "Activity after verified cancellation requires order review: " + key;
            MirrorState state = leader ? ticket.LeaderState : ticket.FollowerState;
            if (state == MirrorState.Unknown && route.Paused && route.Reason == reason) return;
            if (leader) ticket.LeaderState = MirrorState.Unknown;
            else ticket.FollowerState = MirrorState.Unknown;
            ticket.Dirty = true;
            route.Paused = true; route.Reason = reason;
            Save(route, null, null);
        }

        public void ObserveFollower(string routeKey, string orderKey, MirrorObservation observation)
        {
            observationSequence = Math.Max(observationSequence, observation.Sequence);
            MirrorRoute route = routes[routeKey];
            MirrorTicket ticket = route.Tickets[orderKey];
            if (RepeatsReviewedCancellation(ticket, false, observation)) return;
            if (MatchesReviewedAlias(ticket, false, observation.BrokerKey, observation.PhysicalFingerprint))
            { FlagChangedReviewedCancellation(route, ticket, false); return; }
            if (observation.Terms != null && observation.Terms.Side != ticket.Desired.Side)
            {
                foreach (var affected in routes.Values.Where(value => value.Destination == route.Destination))
                    Pause(affected.Key, "Follower physical side changed; execution allocation requires review");
                return;
            }
            bool current = observation.BrokerKey == ticket.FollowerKey;
            int previousFill;
            bool known = ticket.FollowerFills.TryGetValue(observation.BrokerKey, out previousFill);
            if (!current && !known)
                throw new InvalidOperationException("Follower observation belongs to an unmapped order.");
            if (IsolateUnverifiedFollower(route, ticket, observation)) return;
            if (!known) previousFill = ticket.FollowerFilled;
            if (observation.Filled < previousFill || current && observation.Sequence < ticket.FollowerSequence && observation.Filled <= previousFill) return;
            // Retired physical IDs can report a late execution after their
            // cancellation and replacement. Allocate it once without changing
            // the current order's acknowledgement/state.
            if (!current)
            {
                int late = observation.Filled - previousFill;
                if (late == 0) return;
                MirrorTrade lateTrade = Trade(route, ticket.Desired, observation.AtUtc);
                ApplyFollowerFill(route, lateTrade, ticket.Desired.Side * late, observation.AtUtc);
                lateTrade.Dirty = ticket.Dirty = true;
                ticket.HistoricalFilled += late;
                ticket.FollowerFills[observation.BrokerKey] = observation.Filled;
                CaptureFingerprint(ticket.FollowerFingerprints, observation);
                RememberGroup(ticket.FollowerOcoIds, observation);
                IsolateDeselectedFill(route);
                Save(route, null, null);
                return;
            }
            if (Final(ticket.FollowerState) && !Final(observation.State) && observation.Filled <= previousFill) return;
            bool updatedAverage = ticket.CorrectionCheck != null && observation.Filled > 0 && ValidFill(observation.AverageTicks) &&
                observation.AverageTicks != ticket.CorrectionCheck.AverageFillTicks;
            if (!updatedAverage && ticket.FollowerSeen && !observation.External && observation.Filled == ticket.FollowerFilled &&
                observation.State == ticket.FollowerState && observation.Terms != null &&
                observation.Terms.SameTerms(ticket.Accepted) && ticket.Pending == null && GroupMatches(ticket.FollowerOcoIds, observation)) return;
            int fill = observation.Filled - previousFill;
            bool reducedPending = false;
            MirrorCommand pendingCommand = null;
            if (observation.OcoReduction && ticket.Pending != null && commands.TryGetValue(ticket.Pending, out pendingCommand))
                reducedPending = ProvesFollowerReduction(route, ticket, observation, pendingCommand.Order);
            MirrorTrade trade = Trade(route, ticket.Desired, observation.AtUtc);
            if (fill == 0 && current && known && !ticket.Dirty && !trade.Dirty && !trade.JoinApproved && !trade.Correcting &&
                !ticket.ReplaceAfterCancel && !observation.External && !observation.OcoReduction &&
                observation.State == MirrorState.Working && ticket.FollowerSeen && ticket.FollowerState == MirrorState.Working &&
                !string.IsNullOrEmpty(observation.PhysicalFingerprint) && ticket.FollowerFingerprints.ContainsKey(observation.BrokerKey) &&
                GroupMatches(ticket.FollowerOcoIds, observation) && observation.Terms != null && ticket.Pending != null &&
                commands.TryGetValue(ticket.Pending, out pendingCommand) && pendingCommand.Taken && pendingCommand.Failure == null &&
                pendingCommand.Action == MirrorAction.Modify && observation.Terms.Key == pendingCommand.OrderKey &&
                observation.Terms.SameTerms(pendingCommand.Order))
            {
                var record = new MirrorRecord { Version = 5, Sequence = ++sequence, CompletedCommand = pendingCommand.Id,
                    AcknowledgedTerms = observation.Terms.Copy(), AcceptedBrokerKey = observation.BrokerKey,
                    AcceptedFingerprint = observation.PhysicalFingerprint, AcceptanceSequence = observation.Sequence };
                Append(record);
                record.ApplyAcknowledgement(ticket, pendingCommand, true);
                commands.Remove(pendingCommand.Id); ticket.Dirty = false; route.AwaitingEvent = false;
                return;
            }
            ticket.Dirty = true;
            if (fill > 0) trade.Dirty = true;
            if (ticket.CorrectionCheck != null && (fill > 0 || updatedAverage))
                ticket.CorrectionCheck = ticket.CorrectionCheck.WithFill(ticket.Desired.Side,
                    ValidFill(observation.AverageTicks) ? observation.AverageTicks : null);
            bool resolvedMissedEntry = false;
            if (fill > 0)
            {
                ApplyFollowerFill(route, trade, ticket.Desired.Side * fill, observation.AtUtc);
                if (ticket.Correction && !ticket.Desired.Exit)
                    AllocateEntryCorrection(route, trade, ticket.Desired.Side, fill);
                bool workingEntryFilled = ticket.FollowerSeen && ticket.FollowerState == MirrorState.Working &&
                    (observation.State == MirrorState.Working || observation.State == MirrorState.Filled);
                bool withdrawnEntryFilled = ticket.Desired.Withdrawn && ticket.FollowerState == MirrorState.Cancelled &&
                    observation.State == MirrorState.Filled;
                resolvedMissedEntry = trade.AwaitingJoin && !route.Paused && !route.Disconnected && !observation.External &&
                    !trade.External && !trade.Detached && !trade.Skipped && !ticket.Correction && !ticket.Desired.Exit &&
                    (workingEntryFilled || withdrawnEntryFilled) && observation.Filled == AllocatedQuantity(route, ticket, trade, ticket.Desired, ticket.LeaderFilled) &&
                    trade.LeaderNet != 0 && trade.ExpectedFollowerNet == trade.FollowerNet;
                if (resolvedMissedEntry)
                    trade.AwaitingJoin = false;
            }
            ticket.FollowerFilled = observation.Filled;
            ticket.FollowerFills[observation.BrokerKey] = observation.Filled;
            CaptureFingerprint(ticket.FollowerFingerprints, observation);
            RememberGroup(ticket.FollowerOcoIds, observation);
            if (observation.OcoReduction)
            {
                int watermark;
                ticket.FollowerOcoWatermarks.TryGetValue(observation.BrokerKey, out watermark);
                var basis = reducedPending ? pendingCommand.Order : ticket.Accepted;
                ticket.FollowerOcoWatermarks[observation.BrokerKey] =
                    checked(watermark + basis.Quantity - observation.Terms.Quantity);
            }
            ticket.FollowerSequence = observation.Sequence;
            ticket.FollowerState = observation.State;
            ticket.FollowerSeen = observation.State == MirrorState.Working || observation.State == MirrorState.Filled || observation.State == MirrorState.Cancelled;
            if (observation.Terms != null)
            {
                ticket.Accepted = observation.Terms.Copy();
                ticket.FollowerPhysicalTerms[observation.BrokerKey] = ticket.Accepted;
            }
            if (fill > 0) IsolateDeselectedFill(route);
            if (observation.State == MirrorState.Unknown || observation.State == MirrorState.Rejected || observation.External)
            {
                route.Paused = true;
                route.Reason = "Follower order outcome requires reconciliation";
            }
            string completed = null;
            if (ticket.Pending != null && commands.ContainsKey(ticket.Pending))
            {
                MirrorCommand command = commands[ticket.Pending];
                bool confirmed = command.Action == MirrorAction.Cancel
                    ? observation.State == MirrorState.Cancelled || observation.State == MirrorState.Filled
                    : observation.Terms != null && (observation.Terms.SameTerms(command.Order) || reducedPending);
                if (confirmed && observation.State != MirrorState.Unknown && observation.State != MirrorState.Rejected && observation.State != MirrorState.Pending)
                {
                    if (command.Action == MirrorAction.Cancel && command.Correction && command.Taken && !observation.External &&
                        observation.State == MirrorState.Cancelled)
                    {
                        // An unsent correction must leave the authored order intact.
                        if (ticket.Desired.Exit)
                            ticket.ReplaceAfterCancel |= !ticket.Desired.Withdrawn && !trade.Terminal && !ticket.LeaderCancellationEligible;
                        else ticket.JoinSuppressed = ticket.Closed = true;
                    }
                    if (command.Action != MirrorAction.Cancel && ticket.WorkingAmendments != null &&
                        ticket.WorkingAmendments[0].Revision == command.Order.Revision) ticket.PopWorkingAmendment();
                    completed = ClearPending(ticket);
                }
            }
            bool replacementCancelled = ticket.ReplaceAfterCancel && observation.State == MirrorState.Cancelled &&
                fill == 0 && !observation.External && ticket.Pending == null;
            if (fill > 0 || Final(observation.State) && !replacementCancelled || observation.External) ticket.WorkingAmendments = null;
            if (ticket.ReplaceAfterCancel && (observation.State == MirrorState.Cancelled || observation.State == MirrorState.Filled) && ticket.Pending == null)
                RetireFollower(ticket, replacementCancelled);
            if (trade.ExpectedFollowerNet == trade.FollowerNet && (trade.JoinApproved || trade.Correcting || resolvedMissedEntry))
            {
                FinishJoin(route, trade);
                trade.Correcting = false; trade.Dirty = true;
            }
            Save(route, null, completed);
        }

        private static void RetireFollower(MirrorTicket ticket, bool retainAmendments = false)
        {
            if (!retainAmendments) ticket.WorkingAmendments = null;
            ticket.HistoricalFilled += ticket.FollowerFilled;
            ticket.FollowerFilled = 0;
            ticket.FollowerKey = null;
            ticket.FollowerSeen = false;
            ticket.Accepted = null;
            ticket.ReplaceAfterCancel = false;
            ++ticket.Replacements;
            ticket.Dirty = true;
        }

        private static void AllocateEntryCorrection(MirrorRoute route, MirrorTrade trade, int side, int filled)
        {
            foreach (var entry in route.Tickets.Values.Where(value => !value.Desired.Exit && !value.Correction &&
                value.Desired.Side == side && value.Desired.TradeKey == trade.Key)
                .OrderBy(value => value.Desired.Key, StringComparer.Ordinal))
            {
                int missed = Math.Max(0, AllocatedQuantity(route, entry, trade, entry.Desired, entry.LeaderFilled) - entry.HistoricalFilled - entry.FollowerFilled - entry.EntryCorrectionFilled);
                int allocated = Math.Min(filled, missed);
                if (allocated == 0) continue;
                entry.EntryCorrectionFilled += allocated; entry.Dirty = true; filled -= allocated;
                if (filled == 0) break;
            }
        }

        private static void FinishJoin(MirrorRoute route, MirrorTrade trade)
        {
            foreach (var entry in route.Tickets.Values.Where(value => !value.Desired.Exit && !value.Correction &&
                value.Desired.TradeKey == trade.Key && value.JoinSuppressed))
            {
                if (entry.Desired.Withdrawn || entry.LeaderCancellationEligible || entry.LeaderState != MirrorState.Working ||
                    entry.Desired.Quantity <= entry.LeaderFilled) continue;
                if (entry.FollowerKey != null && Final(entry.FollowerState)) RetireFollower(entry);
                entry.JoinSuppressed = false; entry.Closed = false; entry.Dirty = true;
            }
            trade.JoinApproved = false; trade.Dirty = true;
        }

        private static bool FingerprintMatches(Dictionary<string, string> fingerprints, MirrorObservation observation)
        {
            string expected;
            return !fingerprints.TryGetValue(observation.BrokerKey, out expected) ||
                !string.IsNullOrEmpty(observation.PhysicalFingerprint) && expected == observation.PhysicalFingerprint;
        }

        internal bool IsolateUnverifiedFollower(MirrorRoute route, MirrorTicket ticket, MirrorObservation observation)
        {
            if (!ticket.UnprovenFollowerIds.Contains(observation.BrokerKey) &&
                FingerprintMatches(ticket.FollowerFingerprints, observation)) return false;
            foreach (var affected in routes.Values.Where(value => value.Destination == route.Destination))
                Pause(affected.Key, "Follower physical identity changed; reconcile reused local order ID");
            return true;
        }

        private static bool GroupMatches(Dictionary<string, string> groups, MirrorObservation observation)
        {
            string previous;
            return observation.GroupKey == null || groups.TryGetValue(observation.BrokerKey, out previous) &&
                (previous == observation.GroupKey || Final(observation.State) && observation.GroupKey == "");
        }

        private static void RememberGroup(Dictionary<string, string> groups, MirrorObservation observation)
        {
            if (observation.GroupKey == null || Final(observation.State) && observation.GroupKey == "" && groups.ContainsKey(observation.BrokerKey)) return;
            groups[observation.BrokerKey] = observation.GroupKey;
        }

        private static int SiblingFollowerFills(MirrorRoute route, MirrorTicket ticket, string ownKey, string group)
        {
            if (string.IsNullOrEmpty(group)) return 0;
            int result = 0;
            foreach (var sibling in route.Tickets.Values)
            {
                if (sibling.Desired.Trade != ticket.Desired.Trade || !sibling.Desired.Exit) continue;
                foreach (var fill in sibling.FollowerFills)
                {
                    string observed;
                    if (fill.Key != ownKey && sibling.FollowerOcoIds.TryGetValue(fill.Key, out observed) && observed == group)
                        result = checked(result + fill.Value);
                }
            }
            return result;
        }

        private static int SiblingLeaderFills(MirrorRoute route, MirrorTicket own, string group)
        {
            int total = 0;
            foreach (var peer in route.Tickets.Values)
            {
                if (peer == own || !peer.Desired.Exit || peer.Desired.TradeKey != own.Desired.TradeKey ||
                    peer.Desired.Side != own.Desired.Side) continue;
                foreach (var fill in peer.LeaderFills)
                {
                    string actual;
                    if (peer.LeaderOcoIds.TryGetValue(fill.Key, out actual) && actual == group)
                        total = checked(total + fill.Value);
                }
            }
            return total;
        }

        private static bool HasPhysicalLeaderPeer(MirrorRoute route, MirrorTicket own, MirrorObservation observation)
        {
            string group;
            if (!own.Desired.Exit || !own.LeaderOcoIds.TryGetValue(observation.BrokerKey, out group) ||
                string.IsNullOrEmpty(group) || !GroupMatches(own.LeaderOcoIds, observation)) return false;
            return route.Tickets.Values.Any(peer => peer != own && peer.Desired.Exit &&
                peer.Desired.TradeKey == own.Desired.TradeKey && peer.Desired.Side == own.Desired.Side &&
                peer.LeaderOcoIds.Values.Any(actual => actual == group));
        }

        private static bool CouldBeLeaderReduction(MirrorRoute route, MirrorTicket ticket, MirrorObservation observation)
        {
            var expected = ticket.LeaderAccepted; var actual = observation.Terms;
            int watermark; string fingerprint;
            if (observation.External || expected == null || actual == null || !expected.Exit ||
                actual.Quantity <= 0 || actual.Quantity >= expected.Quantity ||
                ticket.LeaderKey != observation.BrokerKey ||
                !ticket.LeaderOcoWatermarks.TryGetValue(observation.BrokerKey, out watermark) ||
                !ticket.LeaderFingerprints.TryGetValue(observation.BrokerKey, out fingerprint) ||
                string.IsNullOrEmpty(fingerprint) || fingerprint != observation.PhysicalFingerprint ||
                !HasPhysicalLeaderPeer(route, ticket, observation)) return false;
            var comparable = actual.Copy(); comparable.Quantity = expected.Quantity;
            return comparable.SameTerms(expected);
        }

        private static bool ProvesLeaderReduction(MirrorRoute route, MirrorTicket ticket, MirrorObservation observation)
        {
            if (!CouldBeLeaderReduction(route, ticket, observation)) return false;
            string group = ticket.LeaderOcoIds[observation.BrokerKey];
            int credit = SiblingLeaderFills(route, ticket, group) - ticket.LeaderOcoWatermarks[observation.BrokerKey];
            return credit > 0 && ticket.LeaderAccepted.Quantity - observation.Terms.Quantity <= credit;
        }

        // Called only on the SDK owner, before classifying a possible OCO
        // reduction. Hold it in the existing bounded source inbox while the
        // peer fill crosses a pump boundary; absence of proof never grants an
        // order command, and the existing attribution deadline still applies.
        public bool AwaitingLeaderReduction(MirrorObservation observation)
        {
            foreach (var route in RoutesFor(observation.Terms.Instance))
            {
                MirrorTicket ticket;
                if (route.Tickets.TryGetValue(observation.Terms.Key, out ticket) &&
                    CouldBeLeaderReduction(route, ticket, observation) && !ProvesLeaderReduction(route, ticket, observation))
                    return true;
            }
            return false;
        }

        private static bool LeaderTermsMatch(MirrorTicket ticket, MirrorOrder authored)
        {
            return authored.SameTerms(ticket.LeaderAccepted) ||
                ticket.LeaderAuthored != null && authored.SameTerms(ticket.LeaderAuthored);
        }

        private static bool MatchesReducedSourceAmendment(MirrorTicket ticket, MirrorObservation observation)
        {
            string fingerprint, group;
            if (observation.External || observation.State != MirrorState.Working ||
                ticket.LeaderAuthored == null || ticket.LeaderAccepted == null ||
                ticket.LeaderKey != observation.BrokerKey ||
                !ticket.Desired.SameWorkingSlot(ticket.LeaderAuthored) ||
                ticket.Desired.Quantity != ticket.LeaderAuthored.Quantity ||
                observation.Terms.Quantity != ticket.LeaderAccepted.Quantity ||
                !ticket.LeaderFingerprints.TryGetValue(observation.BrokerKey, out fingerprint) ||
                string.IsNullOrEmpty(fingerprint) || fingerprint != observation.PhysicalFingerprint ||
                !ticket.LeaderOcoIds.TryGetValue(observation.BrokerKey, out group) || string.IsNullOrEmpty(group) ||
                !GroupMatches(ticket.LeaderOcoIds, observation)) return false;
            // A new authored price/duration can retain the already-proven
            // physical reduction. It cannot change size or borrow new credit.
            var actual = observation.Terms.Copy(); actual.Quantity = ticket.Desired.Quantity;
            return actual.SameTerms(ticket.Desired);
        }

        private static bool ReductionShape(MirrorOrder expected, MirrorOrder actual)
        {
            if (expected == null || actual == null || !expected.Exit || expected.Group == null ||
                actual.Quantity < 0 || actual.Quantity >= expected.Quantity) return false;
            var comparison = actual.Copy(); comparison.Quantity = expected.Quantity;
            return comparison.SameTerms(expected);
        }

        private static bool MatchesTerminalPeer(MirrorOrder desired, MirrorOrder actual)
        {
            if (!desired.Exit || desired.Group == null || actual.Quantity <= 0 || actual.Quantity > desired.Quantity) return false;
            var comparable = actual.Copy();
            comparable.Quantity = desired.Quantity;
            // A first sighting can be the terminal callback. Ignore an as-yet
            // unbound platform default only for this no-new-fill observation.
            // This cannot bind TIF, submit an order or prove the peer execution.
            if (desired.SourceTifPending) { comparable.Tif = desired.Tif; comparable.Expiry = desired.Expiry; }
            return comparable.SameTerms(desired);
        }

        private static bool ProvesFollowerReduction(MirrorRoute route, MirrorTicket ticket, MirrorObservation observation, MirrorOrder expected)
        {
            int watermark; string priorGroup;
            if (!ReductionShape(expected, observation.Terms) || string.IsNullOrEmpty(observation.GroupKey) ||
                !ticket.FollowerOcoWatermarks.TryGetValue(observation.BrokerKey, out watermark) ||
                ticket.FollowerOcoIds.TryGetValue(observation.BrokerKey, out priorGroup) && !string.IsNullOrEmpty(priorGroup) && priorGroup != observation.GroupKey) return false;
            int executed = SiblingFollowerFills(route, ticket, observation.BrokerKey, observation.GroupKey) - watermark;
            // The SDK can coalesce several fills into one cumulative update
            // while retaining an earlier intermediate size on the other leg.
            // Consume only the reduction actually observed from that fill credit.
            return executed > 0 && expected.Quantity - observation.Terms.Quantity <= executed;
        }

        // A reduced size is not automatically an external edit: the broker can
        // shrink a mapped ReduceSize sibling after its peer executes. Require
        // exact retained OCO membership and sufficient cumulative fill evidence.
        public bool ProvesFollowerReduction(string routeKey, string orderKey, MirrorObservation observation)
        {
            var route = routes[routeKey]; var ticket = route.Tickets[orderKey]; MirrorCommand pending;
            return ProvesFollowerReduction(route, ticket, observation, ticket.Accepted) ||
                ticket.Pending != null && commands.TryGetValue(ticket.Pending, out pending) && ProvesFollowerReduction(route, ticket, observation, pending.Order);
        }

        public bool CouldBeFollowerReduction(string routeKey, string orderKey, MirrorObservation observation)
        {
            var ticket = routes[routeKey].Tickets[orderKey]; MirrorCommand pending; string group;
            return !string.IsNullOrEmpty(observation.GroupKey) &&
                (!ticket.FollowerOcoIds.TryGetValue(observation.BrokerKey, out group) || string.IsNullOrEmpty(group) || group == observation.GroupKey) &&
                (ReductionShape(ticket.Accepted, observation.Terms) ||
                ticket.Pending != null && commands.TryGetValue(ticket.Pending, out pending) && ReductionShape(pending.Order, observation.Terms));
        }

        public bool ExpectedFollowerTerms(string routeKey, string orderKey, MirrorObservation observation)
        {
            var ticket = routes[routeKey].Tickets[orderKey]; MirrorCommand pending; string group;
            if (observation.State == MirrorState.Working && ticket.FollowerOcoIds.TryGetValue(observation.BrokerKey, out group) &&
                !string.IsNullOrEmpty(group) && observation.GroupKey != null && group != observation.GroupKey) return false;
            MirrorOrder expected;
            if (observation.BrokerKey != ticket.FollowerKey && ticket.FollowerPhysicalTerms.TryGetValue(observation.BrokerKey, out expected))
                return observation.Terms != null && observation.Terms.SameTerms(expected);
            return observation.Terms != null && (observation.Terms.SameTerms(ticket.Accepted) ||
                ticket.Pending != null && commands.TryGetValue(ticket.Pending, out pending) && observation.Terms.SameTerms(pending.Order) ||
                ticket.Accepted == null && observation.Terms.SameTerms(ProjectedFollowerOrder(routes[routeKey], ticket)));
        }

        // Legacy journals can remain readable without granting permission to
        // reuse their old local IDs. The host's explicit recovery workflow must
        // inspect the current physical order/terms and record this binding.
        public void BindRecoveredPhysicalIdentity(string routeKey, string orderKey, bool leader,
            string brokerKey, string fingerprint, bool operatorConfirmed)
        {
            if (!operatorConfirmed || string.IsNullOrWhiteSpace(fingerprint))
                throw new InvalidOperationException("Explicit current physical-order verification is required.");
            var route = routes[routeKey]; var ticket = route.Tickets[orderKey];
            var missing = leader ? ticket.UnprovenLeaderIds : ticket.UnprovenFollowerIds;
            var bindings = leader ? ticket.LeaderFingerprints : ticket.FollowerFingerprints;
            if (!missing.Contains(brokerKey)) throw new InvalidOperationException("This identity is not awaiting legacy recovery.");
            bindings[brokerKey] = fingerprint; missing.Remove(brokerKey); ticket.Dirty = true;
            Save(route, null, null);
            // Identity proof does not resume a route or approve a missed entry.
        }
        private static void CaptureFingerprint(Dictionary<string, string> fingerprints, MirrorObservation observation)
        {
            if (!string.IsNullOrEmpty(observation.PhysicalFingerprint)) fingerprints[observation.BrokerKey] = observation.PhysicalFingerprint;
        }

        public void Quote(string profile, string contract, MirrorQuote quote)
        {
            if (string.IsNullOrWhiteSpace(profile) || string.IsNullOrWhiteSpace(contract))
                throw new ArgumentException("A correction quote requires a follower profile and an actual contract.");
            var key = Tuple.Create(profile, contract);
            if (quote == null) quotes.Remove(key); else quotes[key] = quote;
        }

        public void Connection(string destination, bool connected)
        {
            foreach (MirrorRoute route in routes.Values.Where(value => value.Destination == destination))
                RouteConnection(route.Key, connected);
        }

        public void RouteConnection(string routeKey, bool connected)
        {
            MirrorRoute route = routes[routeKey];
            {
                if (route.Disconnected == !connected) return;
                if (!connected)
                {
                    route.Disconnected = true;
                    route.Reason = "Follower disconnected";
                    foreach (MirrorTrade trade in route.Trades.Values.Where(value => !value.Terminal || value.FollowerNet != 0 ||
                        route.Tickets.Values.Any(ticket => ticket.Desired.TradeKey == value.Key && (Working(ticket) || ticket.Pending != null))))
                    {
                        trade.AwaitingJoin = true;
                        trade.Dirty = true;
                    }
                }
                else route.Disconnected = false;
                Save(route, null, null);
            }
        }

        // Only a complete, reconciled broker snapshot can establish that the
        // follower was already participating through a coverage gap.
        internal void ConfirmRecoveredParticipation(MirrorRoute route, Func<string, string, MirrorState, int, bool> observed)
        {
            if (route.Paused || route.Disabled || route.Disconnected || !route.Trades.Values.Any(trade => trade.AwaitingJoin)) return;
            bool changed = false;
            foreach (var group in route.Tickets.Values.GroupBy(ticket => ticket.Desired.TradeKey))
            {
                var trade = route.Trades[group.Key];
                if (!trade.AwaitingJoin || trade.Skipped || trade.Detached || trade.External || trade.Terminal ||
                    trade.Correcting || trade.JoinApproved || trade.ExpectedFollowerNet != trade.FollowerNet ||
                    !group.Any(ticket => !ticket.Desired.Exit) || !group.All(ticket => ConfirmedParticipation(route, trade, ticket, observed))) continue;
                trade.AwaitingJoin = false;
                trade.Dirty = true;
                changed = true;
            }
            if (changed) Save(route, null, null);
        }

        private static bool ConfirmedParticipation(MirrorRoute route, MirrorTrade trade, MirrorTicket ticket, Func<string, string, MirrorState, int, bool> observed)
        {
            if (ticket.Correction || ticket.External || ticket.Pending != null || ticket.PendingLeaderCancellation ||
                ticket.ReplaceAfterCancel || ticket.JoinSuppressed || ticket.UnprovenLeaderIds.Count != 0 ||
                ticket.UnprovenFollowerIds.Count != 0 || !ticket.LeaderSeen || !ticket.FollowerSeen ||
                ticket.LeaderKey == null || ticket.FollowerKey == null || ticket.LeaderState != ticket.FollowerState ||
                (ticket.LeaderState != MirrorState.Working && ticket.LeaderState != MirrorState.Filled) ||
                AllocatedQuantity(route, ticket, trade, ticket.Desired, ticket.LeaderFilled) != ticket.FollowerFilled || ticket.HistoricalFilled != 0 || ticket.EntryCorrectionFilled != 0)
                return false;
            string source, follower; int sourceFill, followerFill;
            return ticket.LeaderFingerprints.TryGetValue(ticket.LeaderKey, out source) && !string.IsNullOrEmpty(source) &&
                ticket.FollowerFingerprints.TryGetValue(ticket.FollowerKey, out follower) && !string.IsNullOrEmpty(follower) &&
                ticket.LeaderFills.TryGetValue(ticket.LeaderKey, out sourceFill) && ticket.FollowerFills.TryGetValue(ticket.FollowerKey, out followerFill) &&
                observed(ticket.LeaderKey, source, ticket.LeaderState, sourceFill) &&
                observed(ticket.FollowerKey, follower, ticket.FollowerState, followerFill);
        }

        public void Recover(string routeKey, string tradeKey, RecoveryChoice choice, DateTime? atUtc = null)
        {
            MirrorRoute route = routes[routeKey];
            MirrorTrade trade = route.Trades[tradeKey];
            if (choice == RecoveryChoice.ContinuePaused) return;
            if (!trade.AwaitingJoin)
                throw new InvalidOperationException("This trade has no pending missed-entry decision. Refresh the follower status.");
            if (route.Disconnected || route.Paused || trade.External || commands.Values.Any(command => command.Route == routeKey))
                throw new InvalidOperationException("Resolve connection, intervention and uncertain commands before joining or skipping.");
            if (choice == RecoveryChoice.Join && trade.Terminal) throw new InvalidOperationException("The leader trade is already closed.");
            if (route.Tickets.Values.Any(ticket => ticket.Desired.TradeKey == tradeKey &&
                ticket.FollowerKey != null && !ticket.FollowerSeen))
                throw new InvalidOperationException("Recover the bound broker orders before choosing how to join or skip.");
            if (choice == RecoveryChoice.Skip && (trade.FollowerNet != 0 || route.Tickets.Values.Any(ticket =>
                ticket.Desired.TradeKey == trade.Key && Working(ticket))))
                throw new InvalidOperationException("Resolve existing follower exposure and orders before skipping a missed entry.");
            trade.AwaitingJoin = false;
            trade.Dirty = true;
            trade.Skipped = choice == RecoveryChoice.Skip;
            trade.JoinApproved = choice == RecoveryChoice.Join;
            if (trade.JoinApproved)
            {
                trade.JoinAtUtc = atUtc ?? DateTime.UtcNow;
                trade.JoinPolicy = route.Policy.Copy();
                foreach (MirrorTicket ticket in route.Tickets.Values.Where(ticket => !ticket.Desired.Exit &&
                    !ticket.Correction && !Working(ticket) && ticket.Desired.TradeKey == trade.Key))
                { ticket.JoinSuppressed = true; ticket.Closed = true; ticket.Dirty = true; }
                if (trade.ExpectedFollowerNet == trade.FollowerNet) FinishJoin(route, trade);
            }
            Save(route, null, null);
        }

        private void ApplyFollowerFill(MirrorRoute route, MirrorTrade trade, int delta, DateTime atUtc)
        {
            int nextNet = checked(trade.FollowerNet + delta);
            if (Math.Abs((long)nextNet) > Math.Abs((long)trade.FollowerNet) ||
                nextNet != 0 && trade.FollowerNet != 0 && Math.Sign(nextNet) != Math.Sign(trade.FollowerNet))
                FlagLateCancelledEpisodeFill(route, trade, false);
            int previousDirection = trade.ExpectedFollowerNet.CompareTo(trade.FollowerNet);
            trade.FollowerNet = nextNet;
            // A fill that still leaves the same direction of divergence does
            // not restart its grace period or extend its maximum age.
            if (trade.ExpectedFollowerNet.CompareTo(trade.FollowerNet) != previousDirection) trade.ChangedUtc = atUtc;
            if (accountExposures != null) accountExposures[Tuple.Create(route.Destination, trade.Contract)].Net += delta;
        }

        private static void FlagLateCancelledEpisodeFill(MirrorRoute route, MirrorTrade trade, bool leader)
        {
            if (!trade.Terminal || trade.Detached || trade.LeaderNet != 0) return;
            var tickets = route.Tickets.Values.Where(ticket => !ticket.Correction && ticket.Desired.TradeKey == trade.Key).ToArray();
            if (tickets.Length == 0 || !tickets.Any(ticket => !ticket.Desired.Exit) ||
                tickets.Any(ticket => ticket.LeaderFilled != 0 || ticket.LeaderFills.Values.Any(fill => fill != 0) ||
                    ticket.Desired.CombinedReversalQuantity != 0)) return;
            // Retain and count the real execution. A source fill reopens its
            // source episode; a follower-only fill cannot reopen source intent.
            if (leader) trade.Terminal = false;
            trade.External = trade.Dirty = true;
            if (leader) trade.AwaitingJoin = true;
            trade.JoinApproved = false;
            trade.InterventionRevisions = tickets.ToDictionary(ticket => ticket.Desired.Key, ticket => ticket.Desired.Revision);
            trade.InterventionObservation = tickets.Select(ticket => ticket.LeaderSequence).DefaultIfEmpty().Max();
            route.Paused = true;
            route.Reason = "Late " + (leader ? "leader" : "follower") + " fill after a cancelled unfilled episode; reconcile retained ownership before resuming";
        }

        internal IEnumerable<AccountExposure> AccountExposures(bool verify)
        {
            if (accountExposures == null || verify)
            {
                var rebuilt = new Dictionary<Tuple<string, string>, AccountExposure>();
                var selected = new HashSet<string>(routes.Values.Where(route => !route.Disabled).Select(route => route.Destination));
                foreach (var route in routes.Values)
                {
                    var contracts = new HashSet<string>(route.Trades.Values.Select(trade => trade.Contract), StringComparer.Ordinal);
                    if (route.SourceContext != null) contracts.Add(route.SourceContext.Contract.Key);
                    foreach (string contract in contracts)
                    {
                        var key = Tuple.Create(route.Destination, contract);
                        AccountExposure exposure;
                        if (!rebuilt.TryGetValue(key, out exposure))
                            rebuilt.Add(key, exposure = new AccountExposure { Key = key, Destination = route.Destination, Contract = contract,
                                Representative = route, AccountSelected = selected.Contains(route.Destination) });
                        if (route.SourceContext != null && route.SourceContext.Contract.Key == contract) exposure.Representative = route;
                        exposure.Routes.Add(route);
                    }
                    foreach (var trade in route.Trades.Values) rebuilt[Tuple.Create(route.Destination, trade.Contract)].Net += trade.FollowerNet;
                }
                if (verify && accountExposures != null) foreach (var scope in rebuilt.Values)
                {
                    AccountExposure prior;
                    if (!accountExposures.TryGetValue(scope.Key, out prior) || prior.Net != scope.Net)
                        foreach (var route in scope.Routes) Pause(route.Key, "Attributed account total differs from its strategy ledgers");
                }
                accountExposures = rebuilt;
            }
            return accountExposures.Values;
        }

        public void ReconcileAccount(string destination, string contract, int brokerNet, DateTime atUtc)
        {
            AccountExposures(false);
            AccountExposure scope;
            if (accountExposures.TryGetValue(Tuple.Create(destination, contract), out scope)) ReconcileAccount(scope, brokerNet, atUtc);
        }

        internal void ReconcileAccount(AccountExposure scope, int brokerNet, DateTime atUtc)
        {
            var key = scope.Key;
            if (scope.Net == brokerNet) { netDrift.Remove(key); return; }
            DateTime first;
            if (!netDrift.TryGetValue(key, out first)) { netDrift[key] = atUtc; return; }
            if ((atUtc - first).TotalSeconds < 2) return;
            foreach (MirrorRoute route in scope.Routes)
            {
                Pause(route.Key, "Account net differs from attributed strategy fills");
            }
        }

        public void Tick(DateTime atUtc) { Tick(atUtc, null); }

        internal void Tick(DateTime atUtc, Func<MirrorRoute, bool> permitted, Func<MirrorRoute, bool> observed = null)
        {
            string journalFailure = journal.Failure;
            if (journalFailure != null)
            {
                IsolateFailedJournal(journalFailure);
                return;
            }
            foreach (MirrorRoute route in routes.Values)
            {
                if (route.Disabled || observed != null && !observed(route)) continue;
                bool transmit = permitted == null || permitted(route);
                if (route.AwaitingEvent && route.LastTransmissionPermission == transmit) continue;
                route.LastTransmissionPermission = transmit;
                long startingSequence = sequence;
                foreach (MirrorTicket cancelled in route.Tickets.Values.Where(ticket => ticket.PendingLeaderCancellation).ToArray())
                {
                    var affected = Trade(route, cancelled.Desired, atUtc);
                    bool siblingFilled = ConfirmsPeerCancellation(cancelled, affected, route);
                    // Related broker notifications can cross pump boundaries.
                    // Retain the last valid intent while awaiting the OCO fill
                    // or authored withdrawal, with a bounded attribution wait.
                    if (!cancelled.Desired.Withdrawn && !siblingFilled &&
                        (atUtc - (cancelled.LeaderEventUtc ?? cancelled.ChangedUtc)).TotalMilliseconds < affected.Policy.CommandTimeoutMs) continue;
                    cancelled.PendingLeaderCancellation = false;
                    cancelled.Dirty = true;
                    if (!cancelled.Desired.Withdrawn && !siblingFilled)
                        External(route, cancelled.Desired.Instance + "/" + cancelled.Desired.Trade, "Leader cancellation has no authored or OCO cause");
                    else cancelled.LeaderCancellationEligible = true;
                }
                HashSet<string> cancellationTrades = null;
                foreach (MirrorTicket ticket in route.Tickets.Values)
                    if (ticket.PendingLeaderCancellation)
                    {
                        if (cancellationTrades == null) cancellationTrades = new HashSet<string>();
                        cancellationTrades.Add(ticket.Desired.Trade);
                    }
                if (transmit) foreach (MirrorTrade trade in route.Trades.Values) Correct(route, trade, atUtc);
                foreach (MirrorTicket ticket in route.Tickets.Values)
                {
                    MirrorTrade trade = Trade(route, ticket.Desired, atUtc);
                    if (ticket.WorkingAmendments != null && (trade.Terminal || trade.Skipped || trade.Detached || trade.External ||
                        ticket.Desired.Withdrawn || ticket.LeaderCancellationEligible || ticket.Closed || !transmit ||
                        !ticket.Desired.SameWorkingSlot(ticket.WorkingAmendments[0])))
                    { ticket.WorkingAmendments = null; ticket.Dirty = true; }
                    if (ticket.Pending != null)
                    {
                        MirrorCommand pending = commands[ticket.Pending];
                        if (!transmit && !pending.Taken && pending.Failure == null)
                        {
                            // The reducer still owns this unsent command. A command
                            // already handed to the broker needs its real receipt.
                            if (ticket.Correction)
                            {
                                ticket.Closed = true;
                                SetCorrecting(trade, false);
                            }
                            Complete(route, ticket);
                        }
                        else if (!pending.Taken && pending.Action == MirrorAction.Cancel &&
                            !CancellationPermitted(route, trade, ticket, pending, atUtc))
                        {
                            if (!pending.Correction) ticket.ReplaceAfterCancel = false;
                            Complete(route, ticket);
                        }
                        else if (!pending.Taken && !QuantityStillValid(route, pending, ticket, trade))
                            Complete(route, ticket);
                        else
                        {
                            if (pending.Taken && pending.Failure == null && (atUtc - pending.AtUtc).TotalMilliseconds > route.Policy.CommandTimeoutMs)
                                Uncertain(pending.Id, "Order acknowledgement uncertain");
                            continue;
                        }
                    }
                    if (ticket.Correction)
                    {
                        // A submitted market correction can remain partially filled.
                        // Reconcile its remainder before sending an order for the
                        // new exposure, including when the source closes first.
                        if (transmit && !route.Paused && !route.Disconnected && !trade.External && !trade.Detached &&
                            ticket.FollowerSeen && Working(ticket) && ticket.Accepted != null &&
                            (cancellationTrades == null || !cancellationTrades.Contains(ticket.Desired.Trade)) &&
                            (ticket.Accepted.Side * (ticket.Accepted.Quantity - ticket.FollowerFilled) != CorrectionDifference(trade) ||
                             ticket.Accepted.Exit != ReducesExposure(trade)))
                            Prepare(route, ticket, MirrorAction.Cancel, ticket.Accepted, false, atUtc);
                        continue;
                    }
                    if (!transmit && !ticket.Desired.Exit && !trade.Terminal && !trade.Detached &&
                        !trade.Skipped && !trade.AwaitingJoin && !trade.JoinApproved && ticket.FollowerKey == null &&
                        AllocatedQuantity(route, ticket, trade, ticket.Desired, ticket.LeaderFilled) > ticket.FollowerFilled && trade.ExpectedFollowerNet != trade.FollowerNet)
                    {
                        trade.AwaitingJoin = true;
                        trade.Dirty = true;
                    }
                    if (IsCombinedOpening(ticket) && ticket.LeaderFilled > 0 && ticket.FollowerKey == null && ticket.Pending == null &&
                        !trade.Terminal && !trade.AwaitingJoin && !trade.JoinApproved && !trade.Skipped && !AuthoredExecutionFresh(ticket, trade, atUtc))
                    { trade.AwaitingJoin = true; trade.Dirty = true; }
                    if (trade.External || route.Disconnected || route.Paused || ticket.Closed) continue;
                    if (cancellationTrades != null && cancellationTrades.Contains(ticket.Desired.Trade)) continue;
                    bool copiedExecution = ExecutedAuthoredExit(ticket, trade, atUtc) || ExecutedCombinedOpening(ticket, trade, atUtc);
                    if (ticket.Desired.Withdrawn && !copiedExecution || ticket.LeaderCancellationEligible ||
                        trade.Terminal && !copiedExecution || trade.Skipped)
                    {
                        if (Working(ticket) && ticket.Accepted != null)
                        {
                            if (transmit && !RetainWorkingExit(route, trade, ticket, atUtc))
                                Prepare(route, ticket, MirrorAction.Cancel, ticket.Accepted, false, atUtc);
                        }
                        else if (ticket.FollowerKey == null || Final(ticket.FollowerState)) { ticket.Closed = true; ticket.Dirty = true; }
                        continue;
                    }
                    if (!transmit || ticket.Desired.SourceTifPending || !ticket.LeaderSeen || !LeaderTermsMatch(ticket, ticket.Desired) && !copiedExecution || ticket.LeaderState == MirrorState.Rejected ||
                        ticket.LeaderState == MirrorState.Unknown) continue;
                    if (ticket.LeaderAccepted != null && ticket.LeaderAccepted.CombinedReversalQuantity != 0 && !Final(ticket.LeaderState)) continue;
                    if (trade.Correcting) continue;
                    if (!ticket.Desired.Exit && (trade.AwaitingJoin || trade.JoinApproved || ticket.JoinSuppressed)) continue;
                    if (ticket.ReplaceAfterCancel && Working(ticket) && ticket.Accepted != null)
                    {
                        Prepare(route, ticket, MirrorAction.Cancel, ticket.Accepted, false, atUtc);
                        continue;
                    }
                    var effective = NextWorkingOrder(route, ticket, trade, copiedExecution);
                    int quantity = effective.Quantity;
                    if (quantity <= ticket.FollowerFilled)
                    {
                        if (Working(ticket) && ticket.Accepted != null)
                        {
                            ticket.ReplaceAfterCancel = true;
                            Prepare(route, ticket, MirrorAction.Cancel, ticket.Accepted, false, atUtc);
                        }
                        continue;
                    }
                    if (ticket.FollowerKey == null)
                    {
                        // A new managed/native slot replacing a withdrawn slot
                        // must not coexist with its still-live physical order.
                        // The old cancellation can fill before acknowledgement.
                        if (PlacementBlocked(route, ticket)) continue;
                        Prepare(route, ticket, MirrorAction.Place, effective, false, atUtc);
                    }
                    else if (Working(ticket) && ticket.FollowerSeen && !effective.SameTerms(ticket.Accepted))
                        Prepare(route, ticket, MirrorAction.Modify, effective, false, atUtc);
                }
                if (transmit) foreach (MirrorTrade trade in route.Trades.Values) Correct(route, trade, atUtc);
                if (journal.Failure == null && (route.Tickets.Values.Any(ticket => ticket.Dirty) || route.Trades.Values.Any(trade => trade.Dirty)))
                    Save(route, null, null);
                // Every persisted mutation wakes the route. Keep ticking while
                // a timeout, deferred cancellation, quote or correction can act.
                route.AwaitingEvent = startingSequence == sequence &&
                    !route.Tickets.Values.Any(ticket => ticket.Pending != null || ticket.PendingLeaderCancellation) &&
                    (!transmit || !route.Trades.Values.Any(trade => trade.ExpectedFollowerNet != trade.FollowerNet || trade.Correcting || trade.JoinApproved));
            }
        }

        private void IsolateFailedJournal(string failure)
        {
            string reason = "Journal failure. " + failure;
            foreach (var route in routes.Values)
            {
                route.Paused = true;
                route.Reason = reason;
            }
        }

        private void IsolateDeselectedFill(MirrorRoute route)
        {
            if (!route.Disabled) return;
            foreach (var affected in routes.Values.Where(value => value.Destination == route.Destination))
                Pause(affected.Key, "A deselected follower reported a late execution; reconcile retained exposure before continuing.");
        }

        private static bool Final(MirrorState state)
        { return state == MirrorState.Filled || state == MirrorState.Cancelled || state == MirrorState.Rejected; }
        private static bool ValidFill(double? price)
        { return price.HasValue && !double.IsNaN(price.Value) && !double.IsInfinity(price.Value) && price.Value > 0; }
        private static MirrorOrder NextWorkingOrder(MirrorRoute route, MirrorTicket ticket, MirrorTrade trade, bool preserveExecution)
        {
            while (true)
            {
                var order = ticket.WorkingAmendments == null ? ticket.Desired : ticket.WorkingAmendments[0];
                int quantity = AuthoredQuantity(route, ticket, trade, order);
                if (quantity != order.Quantity || preserveExecution && order.Withdrawn)
                {
                    order = order.Copy(); order.Quantity = quantity;
                    if (preserveExecution) order.Withdrawn = false;
                }
                if (ticket.WorkingAmendments == null || !order.SameTerms(ticket.Accepted)) return order;
                ticket.PopWorkingAmendment(); ticket.Dirty = true;
            }
        }

        private static int AuthoredQuantity(MirrorRoute route, MirrorTicket ticket, MirrorTrade trade, MirrorOrder order)
        {
            int quantity = ticket.LeaderAccepted != null && ticket.LeaderAccepted.CombinedReversalQuantity != 0 ?
                Math.Min(order.Quantity, ticket.LeaderFilled) : order.Quantity;
            if (trade.SizeDenominator != 0 && !ticket.Correction)
            {
                if (order.Exit && (order.FullFollowerExit || order.Revision == ticket.Desired.Revision && ticket.FullPositionExit))
                    quantity = ticket.FollowerFilled + ticket.HistoricalFilled + Math.Abs(trade.FollowerNet);
                else quantity = AllocatedQuantity(route, ticket, trade, order, quantity);
            }
            if (!order.Exit) return quantity - ticket.HistoricalFilled - ticket.EntryCorrectionFilled;
            if (trade.FollowerNet == 0 || Math.Sign(trade.FollowerNet) == order.Side) return 0;
            return Math.Min(Math.Max(0, quantity - ticket.HistoricalFilled), ticket.FollowerFilled + Math.Abs(trade.FollowerNet));
        }

        private static void BindSizing(MirrorTicket ticket, MirrorTrade trade, MirrorOrder accepted)
        {
            trade.BindQuantity(accepted);
            if (trade.SizeDenominator != 0 && accepted.Exit &&
                (ticket.LeaderAccepted == null || accepted.Quantity != ticket.LeaderAccepted.Quantity))
                ticket.FullPositionExit = accepted.NativeKind.HasValue ||
                    accepted.Quantity >= (trade.LeaderNet == 0 ? trade.InitialLeaderQuantity : Math.Abs(trade.LeaderNet));
        }

        internal static int AllocatedQuantity(MirrorRoute route, MirrorTicket ticket, MirrorTrade trade, MirrorOrder order, int quantity)
        {
            if (trade.SizeDenominator == 0 || ticket.Correction) return quantity;
            // Whole-contract allocations use cumulative boundaries, not
            // independent rounding of each target or broker partial fill.
            int offset = 0;
            if (!order.Exit)
            {
                foreach (var peer in route.Tickets.Values)
                    if (!peer.Correction && peer.SizingIndex < ticket.SizingIndex && !peer.Desired.Exit &&
                        peer.Desired.TradeKey == order.TradeKey && peer.Desired.Side == order.Side)
                        offset = checked(offset + Math.Max(peer.LeaderFilled, peer.Desired.Withdrawn ? 0 : peer.Desired.Quantity));
            }
            else
            {
                // OCO stop/limit alternatives share an allocation. Distinct
                // groups (and ungrouped exits) consume successive boundaries.
                // Within a group, multiple targets of the same kind partition
                // its allocation; the protective alternative does not double it.
                var peers = route.Tickets.Values.Where(p => !p.Correction && !p.FullPositionExit && p.Desired.Exit &&
                    p.Desired.TradeKey == order.TradeKey && p.Desired.Side == order.Side).ToArray();
                string own = ExitAllocationGroup(ticket, order);
                int first = peers.Where(p => ExitAllocationGroup(p, p.Desired) == own)
                    .Select(p => p.SizingIndex).DefaultIfEmpty(ticket.SizingIndex).Min();
                foreach (var group in peers.GroupBy(p => ExitAllocationGroup(p, p.Desired)))
                {
                    if (group.Key == own)
                        offset = checked(offset + group.Where(p => p.SizingIndex < ticket.SizingIndex && p.Desired.Kind == order.Kind)
                            .Sum(p => Math.Max(p.LeaderFilled, p.Desired.Withdrawn ? 0 : p.Desired.Quantity)));
                    else if (group.Min(p => p.SizingIndex) < first)
                        offset = checked(offset + group.GroupBy(p => p.Desired.Kind)
                            .Max(kind => kind.Sum(p => Math.Max(p.LeaderFilled, p.Desired.Withdrawn ? 0 : p.Desired.Quantity))));
                }
            }
            return checked(trade.ScaleQuantity(checked(offset + quantity)) - trade.ScaleQuantity(offset));
        }

        private static string ExitAllocationGroup(MirrorTicket ticket, MirrorOrder order)
        {
            if (order.Group != null) return "group:" + order.Group;
            string actual;
            if (ticket.LeaderKey != null && ticket.LeaderOcoIds.TryGetValue(ticket.LeaderKey, out actual) &&
                !string.IsNullOrEmpty(actual)) return "source-oco:" + actual;
            return "order:" + order.Key;
        }

        internal static MirrorOrder ProjectedFollowerOrder(MirrorRoute route, MirrorTicket ticket)
        {
            var expected = ticket.Desired.Copy();
            expected.Quantity = AuthoredQuantity(route, ticket, route.Trades[expected.TradeKey], expected);
            return expected;
        }

        internal static bool FollowerTermsMatch(MirrorRoute route, MirrorTicket ticket)
        {
            var expected = ProjectedFollowerOrder(route, ticket);
            return expected.Quantity == 0 && ticket.FollowerKey == null || expected.SameTerms(ticket.Accepted);
        }

        private static bool QuantityStillValid(MirrorRoute route, MirrorCommand command, MirrorTicket ticket, MirrorTrade trade)
        {
            if (command.Correction || command.Action == MirrorAction.Cancel) return true;
            if (command.Action == MirrorAction.Modify && !Working(ticket)) return false;
            var queued = ticket.WorkingAmendments;
            var authored = queued != null && queued[0].Revision == command.Order.Revision ? queued[0] : ticket.Desired;
            return command.Order.Quantity > ticket.FollowerFilled && command.Order.Quantity == AuthoredQuantity(route, ticket, trade, authored);
        }

        private static bool Working(MirrorTicket ticket)
        { return ticket.FollowerKey != null && !Final(ticket.FollowerState); }
        private bool HasSubmittedFollower(MirrorTicket ticket)
        {
            if (!Working(ticket)) return false;
            if (ticket.FollowerSeen) return true;
            MirrorCommand placement;
            return ticket.Pending != null && commands.TryGetValue(ticket.Pending, out placement) &&
                placement.Action == MirrorAction.Place && placement.Taken && placement.Failure == null;
        }
        private static bool CurrentRevision(MirrorCommand command, MirrorTicket ticket)
        {
            if (command.Order.Revision == ticket.Desired.Revision) return true;
            return (command.Action == MirrorAction.Modify || command.Action == MirrorAction.Place && ticket.Replacements > 0) &&
                ticket.WorkingAmendments != null &&
                command.Order.Revision == ticket.WorkingAmendments[0].Revision &&
                ticket.WorkingAmendments[0].SameWorkingSlot(ticket.Desired) && ticket.LeaderState == MirrorState.Working;
        }
        private static bool ExecutedAuthoredExit(MirrorTicket ticket, MirrorTrade trade, DateTime atUtc)
        {
            if (ticket.Correction || !ticket.Desired.Exit || !ticket.LeaderSeen ||
                ticket.LeaderFilled == 0 || ticket.LeaderAccepted == null || trade.External || trade.Skipped) return false;
            var authored = ticket.Desired.Copy(); authored.Withdrawn = false;
            if (!LeaderTermsMatch(ticket, authored)) return false;
            // Continue an already mapped authored exit at its original terms. A
            // timeout or reconnection must not invent its cancellation.
            if (Working(ticket)) return true;
            return !trade.AwaitingJoin && AuthoredExecutionFresh(ticket, trade, atUtc);
        }

        private static bool IsCombinedOpening(MirrorTicket ticket)
        {
            return !ticket.Desired.Exit && ticket.LeaderAccepted != null && ticket.LeaderAccepted.CombinedReversalQuantity != 0;
        }

        private static bool ExecutedCombinedOpening(MirrorTicket ticket, MirrorTrade trade, DateTime atUtc)
        {
            return IsCombinedOpening(ticket) && ticket.LeaderFilled > 0 && Final(ticket.LeaderState) &&
                !trade.Terminal && !trade.External && !trade.Skipped && !trade.AwaitingJoin &&
                (Working(ticket) || AuthoredExecutionFresh(ticket, trade, atUtc));
        }

        private static bool AuthoredExecutionFresh(MirrorTicket ticket, MirrorTrade trade, DateTime atUtc)
        {
            return ticket.LeaderEventUtc.HasValue && ticket.LeaderEventUtc.Value.Year >= 1970 &&
                atUtc >= ticket.LeaderEventUtc.Value && (atUtc - ticket.LeaderEventUtc.Value).TotalMilliseconds <= trade.Policy.CommandTimeoutMs;
        }
        private static bool ConfirmsPeerCancellation(MirrorTicket cancelled, MirrorTrade trade, MirrorRoute route)
        {
            string group = null;
            bool hasPhysicalGroup = cancelled.LeaderKey != null && cancelled.LeaderOcoIds.TryGetValue(cancelled.LeaderKey, out group);
            if (cancelled.Desired.Exit && trade.Terminal && trade.LeaderNet == 0 && !string.IsNullOrEmpty(group) &&
                SiblingLeaderFills(route, cancelled, group) > 0) return true;
            int watermark;
            if (cancelled.Desired.Exit && cancelled.LeaderAccepted != null && !string.IsNullOrEmpty(group) &&
                cancelled.LeaderOcoWatermarks.TryGetValue(cancelled.LeaderKey, out watermark))
            {
                int peerFills = SiblingLeaderFills(route, cancelled, group);
                int remaining = Math.Max(0, cancelled.LeaderAccepted.Quantity - cancelled.LeaderFilled);
                if (peerFills > 0 && peerFills - watermark >= remaining) return true;
            }
            int executed = 0, groupQuantity = 0;
            bool peerExecuted = false;
            foreach (var ticket in route.Tickets.Values)
            {
                if (cancelled.Desired.Group == null || ticket.Desired.Group != cancelled.Desired.Group ||
                    ticket.Desired.Trade != cancelled.Desired.Trade || ticket.Desired.Exit != cancelled.Desired.Exit) continue;
                groupQuantity = Math.Max(groupQuantity, ticket.Desired.Quantity);
                int fills = ticket.LeaderFilled;
                if (hasPhysicalGroup)
                {
                    fills = 0;
                    foreach (var fill in ticket.LeaderFills)
                    {
                        string observed;
                        if (!string.IsNullOrEmpty(group) && ticket.LeaderOcoIds.TryGetValue(fill.Key, out observed) && observed == group)
                            fills = checked(fills + fill.Value);
                    }
                }
                executed = checked(executed + fills);
                if (ticket != cancelled && fills > 0) peerExecuted = true;
            }
            if (!cancelled.Desired.Exit) return peerExecuted;
            if (peerExecuted && (trade.Terminal && trade.LeaderNet == 0 || executed >= groupQuantity))
                return true;
            // A separate strategy-authored liquidation can also retire resting exits.
            return trade.Terminal && trade.LeaderNet == 0 && route.Tickets.Values.Any(ticket => ticket != cancelled &&
                ticket.Desired.Trade == cancelled.Desired.Trade && ticket.Desired.Exit && ticket.LeaderFilled > 0 &&
                (ticket.Desired.Kind == MirrorKind.Market || ticket.Desired.NativeKind == MirrorNativeKind.SessionExit));
        }

        private static string PlacementGroup(MirrorTicket ticket)
        {
            if (ticket.Desired.Group == null) return null;
            string actual;
            if (ticket.LeaderKey != null && ticket.LeaderOcoIds.TryGetValue(ticket.LeaderKey, out actual))
                return string.IsNullOrEmpty(actual) ? null : actual;
            return ticket.Desired.Group;
        }

        // Let the follower's mapped exit settle the remaining position. A
        // broker can withdraw the whole OCO when either member is cancelled.
        // Only an eligible market correction can displace the working exit.
        private bool RetainWorkingExit(MirrorRoute route, MirrorTrade trade, MirrorTicket sibling, DateTime atUtc)
        {
            if (!trade.Terminal || trade.LeaderNet != 0 || trade.FollowerNet == 0 ||
                !Working(sibling) || !sibling.Desired.Exit || sibling.LeaderKey == null) return false;
            bool keepThisExit = sibling.Desired.Side == -Math.Sign(trade.FollowerNet) && ExecutedAuthoredExit(sibling, trade, atUtc);
            if (keepThisExit && sibling.Accepted != null && sibling.Accepted.Quantity - sibling.FollowerFilled <= Math.Abs(trade.FollowerNet))
                return true;
            string leaderGroup;
            if (sibling.Desired.Group == null || !sibling.LeaderOcoIds.TryGetValue(sibling.LeaderKey, out leaderGroup) ||
                string.IsNullOrEmpty(leaderGroup)) return false;
            foreach (var exit in route.Tickets.Values)
            {
                if (exit == sibling || exit.Closed || !Working(exit) || exit.Desired.TradeKey != trade.Key ||
                    exit.Desired.Group != sibling.Desired.Group || exit.Desired.Side != -Math.Sign(trade.FollowerNet) ||
                    exit.LeaderKey == null || !ExecutedAuthoredExit(exit, trade, atUtc)) continue;
                string peerGroup;
                if (!exit.LeaderOcoIds.TryGetValue(exit.LeaderKey, out peerGroup) || peerGroup != leaderGroup) continue;
                string followerGroup, otherGroup;
                if (!sibling.FollowerOcoIds.TryGetValue(sibling.FollowerKey, out followerGroup) ||
                    !exit.FollowerOcoIds.TryGetValue(exit.FollowerKey, out otherGroup)) return true;
                if (!string.IsNullOrEmpty(followerGroup) && followerGroup == otherGroup) return true;
            }
            return false;
        }

        private static bool AwaitingOcoPeer(MirrorRoute route, MirrorTicket ticket)
        {
            string actual;
            if (ticket.Desired.Group == null || ticket.LeaderState != MirrorState.Working || ticket.LeaderKey == null ||
                !ticket.LeaderOcoIds.TryGetValue(ticket.LeaderKey, out actual) || string.IsNullOrEmpty(actual)) return false;
            if (ticket.Desired.NativeKind == MirrorNativeKind.StopLoss || ticket.Desired.NativeKind == MirrorNativeKind.ProfitTarget)
            {
                var peerKind = ticket.Desired.NativeKind == MirrorNativeKind.StopLoss ? MirrorNativeKind.ProfitTarget : MirrorNativeKind.StopLoss;
                var peer = NativeInstruction(route, peerKind, ticket.Desired.Trade);
                if (peer != null &&
                    !route.Tickets.Values.Any(other => other.Desired.NativeKind == peerKind && other.Desired.Trade == peer.Trade &&
                        other.Desired.Generation == peer.Generation && other.LeaderSeen)) return true;
            }
            return route.Tickets.Values.Any(other => other != ticket && other.Desired.Trade == ticket.Desired.Trade &&
                other.Desired.Group == ticket.Desired.Group && !other.Closed && !other.Desired.Withdrawn && !other.LeaderSeen);
        }

        private static bool PlacementBlocked(MirrorRoute route, MirrorTicket ticket)
        {
            // Separate SDK callbacks can acknowledge the two legs of one
            // primary OCO. An early follower submission would be standalone.
            if (AwaitingOcoPeer(route, ticket)) return true;
            if (ReversalOpeningBlocked(route, ticket)) return true;
            MirrorTrade trade;
            bool terminalExit = ticket.Desired.Exit &&
                route.Trades.TryGetValue(ticket.Desired.TradeKey, out trade) && trade.Terminal;
            return route.Tickets.Values.Any(other => !ReferenceEquals(other, ticket) && !other.Closed &&
                other.Desired.Trade == ticket.Desired.Trade && other.Desired.Contract == ticket.Desired.Contract && Working(other) &&
                (terminalExit || other.Correction || other.Desired.Exit == ticket.Desired.Exit && other.Desired.Withdrawn ||
                 ticket.Desired.Group != null && other.Desired.Group == ticket.Desired.Group && other.Accepted != null &&
                 other.Accepted.Group != other.Desired.Group));
        }

        private static bool ReversalOpeningBlocked(MirrorRoute route, MirrorTicket ticket)
        {
            MirrorTicket close;
            if (!IsCombinedOpening(ticket) || !route.Tickets.TryGetValue(ticket.LeaderAccepted.ReversalPeer, out close)) return false;
            var prior = route.Trades[close.Desired.TradeKey];
            return !prior.Terminal || prior.External || prior.Detached || prior.FollowerNet != 0 ||
                route.Tickets.Values.Any(other => other.Desired.TradeKey == prior.Key && (Working(other) || other.Pending != null));
        }

        private void Correct(MirrorRoute route, MirrorTrade trade, DateTime atUtc)
        {
            if (route.Paused || route.Disconnected || trade.External || trade.Detached || trade.Skipped) return;
            if (trade.Terminal && trade.JoinApproved) { trade.JoinApproved = false; trade.Dirty = true; }
            if (!trade.Correcting && trade.ExpectedFollowerNet == trade.FollowerNet) return;
            var tickets = route.Tickets.Values.Where(ticket => ticket.Desired.TradeKey == trade.Key).ToArray();
            if (tickets.Any(ticket => ReversalOpeningBlocked(route, ticket))) return;
            if (tickets.Any(ticket => ticket.PendingLeaderCancellation)) return;
            if (tickets.Any(ticket => ticket.Pending != null)) return;
            if (tickets.Any(ticket => Working(ticket) && ticket.Accepted == null)) return;
            if (tickets.Any(ticket => !ticket.Closed && ticket.Desired.Kind == MirrorKind.Market &&
                ExecutedAuthoredExit(ticket, trade, atUtc) && (ticket.FollowerKey == null || Working(ticket))))
            { SetCorrecting(trade, false); return; }
            if (trade.ExpectedFollowerNet == trade.FollowerNet || !trade.ReferenceTicks.HasValue)
            { SetCorrecting(trade, false); return; }
            int difference = CorrectionDifference(trade);
            bool entry = !ReducesExposure(trade);
            int side = Math.Sign(difference);
            // A partially filled correction can still supply the outstanding
            // quantity. Its submission deadline does not expire broker ownership.
            if (tickets.Any(ticket => ticket.Correction && Working(ticket))) return;
            // A fully missed entry can still have a terminal physical order ID.
            // Retain the definitive cancellation and require a new decision.
            if (entry && trade.FollowerNet == 0 && !trade.JoinApproved && !trade.AwaitingJoin &&
                tickets.Any(ticket => !ticket.Correction && !ticket.Desired.Exit && ticket.Desired.Withdrawn &&
                    ticket.LeaderFilled > 0 && ticket.FollowerKey != null && ticket.FollowerState == MirrorState.Cancelled) &&
                !tickets.Any(ticket => !ticket.Desired.Exit && (Working(ticket) || ticket.FollowerFilled > 0 || ticket.HistoricalFilled > 0)))
            {
                trade.AwaitingJoin = true;
                trade.Dirty = true;
                SetCorrecting(trade, false);
                return;
            }
            if (entry && trade.JoinApproved &&
                (atUtc - trade.JoinAtUtc.Value).TotalMilliseconds > trade.JoinPolicy.MaximumAgeMs)
            {
                trade.JoinApproved = false; trade.AwaitingJoin = true; trade.Dirty = true;
                SetCorrecting(trade, false);
                return;
            }
            if (CorrectionPolicyBlocker(route, trade, entry, side, atUtc) != null)
            { SetCorrecting(trade, false); return; }
            SetCorrecting(trade, true);
            var working = tickets.Where(Working).ToArray();
            if (working.Length > 0)
            {
                foreach (MirrorTicket ticket in working)
                    Prepare(route, ticket, MirrorAction.Cancel, ticket.Accepted, true, atUtc);
                return;
            }
            MirrorTicket origin = tickets.First();
            if (routes.Values.Sum(value => value.Tickets.Count) >= MaximumActiveTickets)
            {
                Pause(route.Key, "Correction history capacity reached. Reconcile and archive settled trades.");
                return;
            }
            string name = "$correction-" + Guid.NewGuid().ToString("N");
            var order = new MirrorOrder { Instance = origin.Desired.Instance, Trade = origin.Desired.Trade,
                Contract = trade.Contract, Name = name, Revision = 1, Side = side, Quantity = Math.Abs(difference), Exit = !entry };
            var correction = new MirrorTicket { Desired = order, LeaderSeen = true, Correction = true, ChangedUtc = atUtc };
            route.Tickets.Add(order.Key, correction);
            Prepare(route, correction, MirrorAction.Place, order, true, atUtc);
        }

        private static void SetCorrecting(MirrorTrade trade, bool value)
        {
            if (trade.Correcting == value) return;
            trade.Correcting = value;
            trade.Dirty = true;
        }

        private void Prepare(MirrorRoute route, MirrorTicket ticket, MirrorAction action, MirrorOrder order,
            bool correction, DateTime atUtc)
        {
            if (order == null) throw new InvalidOperationException("No confirmed order terms.");
            var command = new MirrorCommand { Id = Guid.NewGuid().ToString("N"), Route = route.Key,
                OrderKey = ticket.Desired.Key, BrokerKey = ticket.FollowerKey, Action = action,
                Order = order.Copy(), AtUtc = atUtc, Correction = correction };
            if (action == MirrorAction.Modify && Working(ticket) && !ticket.Dirty &&
                !route.Tickets.Values.Any(t => t.Dirty) && !route.Trades.Values.Any(t => t.Dirty))
            {
                // Only the writer's actual receipt identifies the fsync barrier.
                command.DurableSequence = Append(new MirrorRecord { Version = 7, Sequence = ++sequence, Command = command.Copy() });
                ticket.Pending = command.Id; commands.Add(command.Id, command); route.AwaitingEvent = false;
                return;
            }
            ticket.Pending = command.Id;
            ticket.Dirty = true;
            commands.Add(command.Id, command);
            command.DurableSequence = Save(route, command, null);
        }

        public MirrorCommand[] Ready(DateTime atUtc, int maximum, Func<MirrorRoute, bool> permitted = null)
        {
            if (journal.Failure != null) return new MirrorCommand[0];
            var ready = new List<MirrorCommand>();
            foreach (MirrorCommand command in commands.Values.OrderBy(value => value.Order.Exit ? 0 : 1).ThenBy(value => value.AtUtc).ToArray())
            {
                if (!commands.ContainsKey(command.Id)) continue;
                MirrorRoute route = routes[command.Route];
                if (permitted != null && !permitted(route)) continue;
                MirrorTrade trade = Trade(route, command.Order, atUtc);
                if (command.Taken || command.DurableSequence > journal.DurableThrough || route.Disabled || route.Paused || route.Disconnected || trade.External) continue;
                if (CancellationPending(route, trade)) continue;
                MirrorTicket ticket = route.Tickets[command.OrderKey];
                if (command.Action == MirrorAction.Cancel && !CancellationPermitted(route, trade, ticket, command, atUtc))
                {
                    if (command.Correction) Complete(route, ticket);
                    continue;
                }
                bool copiedExecutedExit = ExecutedAuthoredExit(ticket, trade, atUtc);
                bool copiedExecution = copiedExecutedExit || ExecutedCombinedOpening(ticket, trade, atUtc);
                if (ticket.UnprovenLeaderIds.Count != 0 || ticket.UnprovenFollowerIds.Count != 0) continue;
                if (command.Action == MirrorAction.Place && !command.Order.Exit && !command.Correction && trade.AwaitingJoin)
                {
                    // An unsent entry cannot become an implicit join merely
                    // because the destination has resumed or reconnected.
                    Complete(route, ticket);
                    continue;
                }
                if (command.Action != MirrorAction.Cancel && !command.Correction &&
                    (trade.Terminal && !copiedExecutedExit || trade.Skipped || ticket.Desired.Withdrawn && !copiedExecution || !CurrentRevision(command, ticket)))
                {
                    Complete(route, ticket);
                    if (!Working(ticket) && (trade.Terminal && !copiedExecutedExit || trade.Skipped || ticket.Desired.Withdrawn && !copiedExecution)) ticket.Closed = true;
                    ticket.Dirty = true;
                    Save(route, null, null);
                    continue;
                }
                if (command.Correction && command.Action != MirrorAction.Cancel && !CorrectionPermitted(route, trade, command.Order, atUtc))
                {
                    ticket.Closed = true;
                    SetCorrecting(trade, false);
                    Complete(route, ticket);
                    continue;
                }
                string placementGroup = command.Action == MirrorAction.Place ? PlacementGroup(ticket) : null;
                if (placementGroup == null)
                {
                    if (ready.Count >= maximum || command.Action == MirrorAction.Place && PlacementBlocked(route, ticket)) continue;
                    command.Taken = true;
                    command.PlacementGroup = null;
                    command.AtUtc = atUtc;
                    ready.Add(command);
                    continue;
                }
                var group = commands.Values.Where(value => value.Route == command.Route && value.Order.Trade == command.Order.Trade &&
                    value.Order.Group == command.Order.Group && value.Action == MirrorAction.Place && !value.Taken &&
                    PlacementGroup(route.Tickets[value.OrderKey]) == placementGroup).ToArray();
                // Validate every leg, not only whichever command was visited
                // first. An authored frame may withdraw/revise a sibling while
                // the group's earlier durable intents wait for dispatch.
                foreach (MirrorCommand member in group)
                {
                    MirrorTicket memberTicket = route.Tickets[member.OrderKey];
                    if (member.Action == MirrorAction.Cancel || member.Correction ||
                        (!trade.Terminal || ExecutedAuthoredExit(memberTicket, trade, atUtc)) && !trade.Skipped &&
                        (!memberTicket.Desired.Withdrawn || ExecutedAuthoredExit(memberTicket, trade, atUtc)) &&
                        CurrentRevision(member, memberTicket)) continue;
                    Complete(route, memberTicket);
                    if (trade.Terminal || trade.Skipped || memberTicket.Desired.Withdrawn) memberTicket.Closed = true;
                    memberTicket.Dirty = true;
                    Save(route, null, null);
                }
                group = group.Where(member => commands.ContainsKey(member.Id)).ToArray();
                if (!commands.ContainsKey(command.Id)) continue;
                if (group.Any(member => member.Action == MirrorAction.Place && PlacementBlocked(route, route.Tickets[member.OrderKey]))) continue;
                if (group.Any(value => value.DurableSequence > journal.DurableThrough) || ready.Count + group.Length > maximum) continue;
                foreach (MirrorCommand member in group)
                {
                    member.Taken = true;
                    member.PlacementGroup = placementGroup;
                    member.AtUtc = atUtc;
                    ready.Add(member);
                }
            }
            return ready.ToArray();
        }

        private static bool CancellationPending(MirrorRoute route, MirrorTrade trade)
        {
            foreach (var ticket in route.Tickets.Values)
                if (ticket.PendingLeaderCancellation && ticket.Desired.TradeKey == trade.Key) return true;
            return false;
        }

        private bool CancellationPermitted(MirrorRoute route, MirrorTrade trade, MirrorTicket ticket, MirrorCommand command, DateTime atUtc)
        {
            if (!command.Correction) return !RetainWorkingExit(route, trade, ticket, atUtc);
            if (trade.Skipped || trade.External || trade.Detached || trade.ExpectedFollowerNet == trade.FollowerNet ||
                ticket.FollowerKey != command.BrokerKey || !Working(ticket)) return false;
            return CorrectionPolicyBlocker(route, trade, !ReducesExposure(trade), Math.Sign(CorrectionDifference(trade)), atUtc) == null;
        }

        private bool CorrectionPermitted(MirrorRoute route, MirrorTrade trade, MirrorOrder order, DateTime atUtc)
        {
            bool entry = !order.Exit;
            return !trade.Skipped && !trade.External && trade.ExpectedFollowerNet != trade.FollowerNet &&
                order.Contract == trade.Contract && entry != ReducesExposure(trade) &&
                CorrectionDifference(trade) == order.Side * order.Quantity && CorrectionPolicyBlocker(route, trade, entry, order.Side, atUtc) == null;
        }

        private string CorrectionPolicyBlocker(MirrorRoute route, MirrorTrade trade, bool entry, int side, DateTime atUtc)
        {
            if (entry && trade.Terminal) return "Leader trade closed; reconcile exposure before entering";
            if (entry && trade.AwaitingJoin) return "Missed entry requires an explicit choice";
            CorrectionPolicy policy = entry && trade.JoinApproved ? trade.JoinPolicy : trade.Policy;
            if (entry && !trade.JoinApproved && !policy.Entries) return "Entry market correction disabled for this trade";
            if (!entry && !policy.Exits) return "Exit market correction disabled for this trade";
            if (!trade.ReferenceTicks.HasValue) return "No attributed execution reference price";
            double age = (atUtc - (entry && trade.JoinApproved ? trade.JoinAtUtc.Value : trade.ChangedUtc)).TotalMilliseconds;
            if (age < (entry ? policy.EntryDelayMs : policy.ExitDelayMs)) return "Waiting for correction grace period";
            if (age > policy.MaximumAgeMs) return "Maximum correction age exceeded";
            MirrorQuote quote;
            if (!FreshQuote(route, trade, atUtc, policy.QuoteAgeMs, out quote))
                return "Current bid and ask unavailable within permitted quote age";
            double price = side > 0 ? quote.AskTicks : quote.BidTicks;
            return (price - trade.ReferenceTicks.Value) * side > policy.MaximumDeviationTicks ? "Adverse price deviation exceeds limit" : null;
        }

        private bool FreshQuote(MirrorRoute route, MirrorTrade trade, DateTime atUtc, int maxAgeMs, out MirrorQuote quote)
        {
            return quotes.TryGetValue(Tuple.Create(route.FollowerProfile, trade.Contract), out quote) &&
                quote.AtUtc <= atUtc && (atUtc - quote.AtUtc).TotalMilliseconds <= maxAgeMs &&
                quote.BidTicks > 0 && quote.AskTicks >= quote.BidTicks;
        }

        private string MissedEntryReview(MirrorRoute route, MirrorTrade trade, DateTime atUtc)
        {
            var culture = System.Globalization.CultureInfo.InvariantCulture;
            double tick = route.SourceContext == null ? 1 : route.SourceContext.Contract.Tick;
            string unit = route.SourceContext == null ? " ticks" : "";
            string reference = trade.ReferenceTicks.HasValue ? (trade.ReferenceTicks.Value * tick).ToString("0.########", culture) + unit : "unavailable";
            string observation = string.Format(culture, "Leader fill reference {0}, correction reference time {1:HH:mm:ss} UTC ({2:0} s ago)",
                reference, trade.ChangedUtc, Math.Max(0, (atUtc - trade.ChangedUtc).TotalSeconds));
            MirrorQuote quote;
            if (!FreshQuote(route, trade, atUtc, route.Policy.QuoteAgeMs, out quote))
                return observation + string.Format(culture, " | No bid/ask within {0} ms at refresh", route.Policy.QuoteAgeMs);
            return observation + string.Format(culture, " | Bid {0:0.########}{2}, ask {1:0.########}{2} at {3:HH:mm:ss.fff} UTC ({4:0} ms old at refresh)",
                quote.BidTicks * tick, quote.AskTicks * tick, unit, quote.AtUtc, (atUtc - quote.AtUtc).TotalMilliseconds);
        }

        internal string CorrectionStatus(MirrorRoute route, MirrorTrade trade, DateTime atUtc)
        {
            if (trade.ExpectedFollowerNet == trade.FollowerNet) return null;
            if (trade.Skipped) return "Skipped by operator";
            if (trade.Detached || trade.External) return "Trade retained outside automatic correction";
            if (route.Disconnected || route.Paused || route.Disabled) return "Follower unavailable for correction";
            var tickets = route.Tickets.Values.Where(ticket => ticket.Desired.TradeKey == trade.Key);
            if (tickets.Any(ticket => ticket.Pending != null || ticket.PendingLeaderCancellation || Working(ticket) && ticket.Accepted == null))
                return "Awaiting order reconciliation";
            if (tickets.Any(ticket => !ticket.Closed && ticket.Desired.Kind == MirrorKind.Market &&
                ExecutedAuthoredExit(ticket, trade, atUtc) && (ticket.FollowerKey == null || Working(ticket))))
                return "Strategy-authored market exit is being mirrored";
            bool entry = !ReducesExposure(trade);
            string blocker = CorrectionPolicyBlocker(route, trade, entry, Math.Sign(CorrectionDifference(trade)), atUtc);
            if (entry && trade.AwaitingJoin && !trade.Terminal)
                return blocker + " | " + MissedEntryReview(route, trade, atUtc);
            return blocker ?? (tickets.Any(Working) ? "Conflicting working orders must settle first" : "Market correction eligible at refresh");
        }

        private static bool ReducesExposure(MirrorTrade trade)
        {
            return trade.FollowerNet != 0 && (trade.ExpectedFollowerNet == 0 || Math.Sign(trade.ExpectedFollowerNet) != Math.Sign(trade.FollowerNet) ||
                Math.Abs(trade.FollowerNet) > Math.Abs(trade.ExpectedFollowerNet));
        }

        private static int CorrectionDifference(MirrorTrade trade)
        {
            if (ReducesExposure(trade) && Math.Sign(trade.ExpectedFollowerNet) != Math.Sign(trade.FollowerNet)) return -trade.FollowerNet;
            return trade.ExpectedFollowerNet - trade.FollowerNet;
        }

        public void ReplaceUnsupportedModification(string commandId, DateTime atUtc)
        {
            MirrorCommand command = commands[commandId];
            if (command.Action != MirrorAction.Modify) throw new ArgumentException("Only an unsent modification can be replaced.");
            MirrorRoute route = routes[command.Route];
            MirrorTicket ticket = route.Tickets[command.OrderKey];
            Complete(route, ticket);
            ticket.ReplaceAfterCancel = true;
            Prepare(route, ticket, MirrorAction.Cancel, ticket.Accepted, false, atUtc);
        }

        public void Sent(string commandId, string brokerKey)
        {
            MirrorCommand command = commands[commandId];
            MirrorRoute route = routes[command.Route];
            MirrorTicket ticket = route.Tickets[command.OrderKey];
            if (command.Action == MirrorAction.Place)
            {
                if (string.IsNullOrWhiteSpace(brokerKey)) { Uncertain(commandId, "Submission returned no order identity"); return; }
                KeyValuePair<MirrorRoute, MirrorTicket> existing;
                if (followerPhysical.TryGetValue(brokerKey, out existing) && !ReferenceEquals(existing.Value, ticket))
                { Uncertain(commandId, "Submission returned another logical order's retained physical identity", new[] { brokerKey }); return; }
                ticket.FollowerKey = brokerKey;
                ticket.FollowerFills[brokerKey] = 0;
                ticket.FollowerFilled = 0;
                ticket.FollowerSequence = 0;
                ticket.FollowerState = MirrorState.Working;
                ticket.Dirty = true;
                followerPhysical[brokerKey] = new KeyValuePair<MirrorRoute, MirrorTicket>(route, ticket);
            }
            if (command.Action != MirrorAction.Cancel)
            {
                string group; ticket.FollowerOcoIds.TryGetValue(brokerKey, out group);
                int watermark = SiblingFollowerFills(route, ticket, brokerKey, group);
                int prior;
                if (!ticket.FollowerOcoWatermarks.TryGetValue(brokerKey, out prior) || prior != watermark)
                {
                    ticket.FollowerOcoWatermarks[brokerKey] = watermark;
                    ticket.Dirty = true;
                }
            }
            if (command.Action == MirrorAction.Modify && command.Taken && command.Failure == null &&
                brokerKey == command.BrokerKey && !ticket.Dirty && !route.Tickets.Values.Any(t => t.Dirty) &&
                !route.Trades.Values.Any(t => t.Dirty))
            {
                Append(new MirrorRecord { Version = 6, Sequence = ++sequence, SentAmendment = command.Id,
                    RevisionUtc = command.AtUtc, SentIntentSequence = command.DurableSequence });
                route.AwaitingEvent = false;
            }
            else Save(route, command, null);
        }

        public void Uncertain(string commandId, string reason, IEnumerable<string> candidates = null)
        {
            MirrorCommand command = commands[commandId];
            command.Failure = reason;
            MirrorRoute route = routes[command.Route];
            if (candidates != null)
            {
                var known = candidates.Where(value => !string.IsNullOrWhiteSpace(value)).Distinct().Take(2001).ToArray();
                if (known.Length > 2000 || known.Any(value => !value.StartsWith(route.Destination + "|", StringComparison.Ordinal)))
                    throw new ArgumentException("Uncertain identities must remain bounded and belong to the affected destination.");
                command.CandidateKeys = known;
            }
            foreach (MirrorRoute affected in routes.Values.Where(value => value.Destination == route.Destination))
            {
                affected.Paused = true;
                affected.Reason = reason;
                Save(affected, affected == route ? command : null, null);
            }
        }

        // Dispatch has validated the complete batch and has not called the broker.
        internal void RejectUnsent(MirrorCommand[] group, string reason)
        {
            var route = routes[group[0].Route];
            foreach (MirrorRoute affected in routes.Values.Where(value => value.Destination == route.Destination))
                Pause(affected.Key, reason);
            foreach (MirrorCommand command in group)
            {
                var ticket = route.Tickets[command.OrderKey];
                var trade = Trade(route, ticket.Desired, command.AtUtc);
                if (command.Correction)
                {
                    ticket.Closed = true;
                    SetCorrecting(trade, false);
                }
                else if (command.Action == MirrorAction.Place && ticket.FollowerKey == null && !ticket.Desired.Exit &&
                    !trade.Terminal && trade.ExpectedFollowerNet != trade.FollowerNet && !trade.JoinApproved)
                {
                    trade.AwaitingJoin = true;
                    trade.Dirty = true;
                }
                Complete(route, ticket);
            }
        }

        public bool Dispatchable(string commandId, DateTime atUtc, bool recordCorrectionCheck = false)
        {
            MirrorCommand command;
            if (journal.Failure != null || !commands.TryGetValue(commandId, out command) ||
                !command.Taken || command.DurableSequence > journal.DurableThrough || command.Failure != null) return false;
            MirrorRoute route = routes[command.Route];
            MirrorTicket ticket = route.Tickets[command.OrderKey];
            MirrorTrade trade = Trade(route, command.Order, atUtc);
            if (route.Disabled || route.Paused || route.Disconnected || trade.External || CancellationPending(route, trade) ||
                ticket.UnprovenLeaderIds.Count != 0 || ticket.UnprovenFollowerIds.Count != 0) return false;
            if (command.Action == MirrorAction.Cancel) return CancellationPermitted(route, trade, ticket, command, atUtc);
            if (command.Correction)
            {
                if (!CorrectionPermitted(route, trade, command.Order, atUtc)) return false;
                if (recordCorrectionCheck)
                {
                    var quote = quotes[Tuple.Create(route.FollowerProfile, trade.Contract)];
                    bool join = !command.Order.Exit && trade.JoinApproved;
                    var policy = join ? trade.JoinPolicy : trade.Policy;
                    ticket.CorrectionCheck = new MirrorCorrectionCheck { CheckedUtcTicks = atUtc.Ticks,
                        QuoteUtcTicks = quote.AtUtc.Ticks, WindowStartUtcTicks = (join ? trade.JoinAtUtc.Value : trade.ChangedUtc).Ticks,
                        BidTicks = quote.BidTicks, AskTicks = quote.AskTicks, ReferenceTicks = trade.ReferenceTicks.Value,
                        GraceMs = command.Order.Exit ? policy.ExitDelayMs : policy.EntryDelayMs, MaximumAgeMs = policy.MaximumAgeMs,
                        MaximumQuoteAgeMs = policy.QuoteAgeMs, MaximumDeviationTicks = policy.MaximumDeviationTicks, ExplicitJoin = join };
                    ticket.Dirty = true;
                }
                return true;
            }
            if (!QuantityStillValid(route, command, ticket, trade)) return false;
            if (command.Action == MirrorAction.Place && !command.Order.Exit && trade.AwaitingJoin) return false;
            bool copiedExit = ExecutedAuthoredExit(ticket, trade, atUtc);
            bool copiedExecution = copiedExit || ExecutedCombinedOpening(ticket, trade, atUtc);
            return (!trade.Terminal || copiedExit) && !trade.Skipped && (!ticket.Desired.Withdrawn || copiedExecution) &&
                CurrentRevision(command, ticket) &&
                (command.Action != MirrorAction.Place || command.PlacementGroup == PlacementGroup(ticket) && !PlacementBlocked(route, ticket));
        }

        public void Defer(string commandId)
        { MirrorCommand command; if (commands.TryGetValue(commandId, out command) && command.Failure == null) command.Taken = false; }

        public void ResolveCommand(string commandId, string brokerKey, bool provenNotSent)
        {
            MirrorCommand command = commands[commandId];
            MirrorRoute route = routes[command.Route];
            MirrorTicket ticket = route.Tickets[command.OrderKey];
            if (!command.Taken || command.Failure == null && !route.Paused)
                throw new InvalidOperationException("Only an uncertain dispatched command can be resolved manually.");
            if (!provenNotSent && string.IsNullOrWhiteSpace(brokerKey))
                throw new ArgumentException("Provide the broker order identity or evidence it was never sent.");
            if (!provenNotSent && brokerKey.Contains("|") && !brokerKey.StartsWith(route.Destination + "|", StringComparison.Ordinal))
                throw new ArgumentException("The broker identity belongs to another follower account.");
            if (command.Action == MirrorAction.Place)
            {
                if (provenNotSent)
                {
                    if (ticket.FollowerSeen || ticket.FollowerFilled != 0)
                        throw new InvalidOperationException("An acknowledged order cannot be marked never sent.");
                    ticket.FollowerKey = null;
                    ticket.Accepted = null;
                    MirrorTrade trade = Trade(route, ticket.Desired, command.AtUtc);
                    if (!ticket.Desired.Exit && trade.ExpectedFollowerNet != trade.FollowerNet)
                    { trade.AwaitingJoin = true; trade.Dirty = true; }
                }
                else
                {
                    if (routes.Values.Where(value => value.Destination == route.Destination).SelectMany(value => value.Tickets.Values)
                        .Any(value => !ReferenceEquals(value, ticket) && (value.FollowerKey == brokerKey || value.FollowerFills.ContainsKey(brokerKey))))
                        throw new InvalidOperationException("This physical order is already mapped to a different logical order.");
                    ticket.FollowerKey = brokerKey;
                    if (!ticket.FollowerFills.ContainsKey(brokerKey)) ticket.FollowerFills[brokerKey] = 0;
                    ticket.FollowerState = MirrorState.Pending;
                    ticket.FollowerSeen = false;
                    followerPhysical[brokerKey] = new KeyValuePair<MirrorRoute, MirrorTicket>(route, ticket);
                }
            }
            // Resolving one broker command establishes its outcome. Only Resume
            // checks the entire destination's current eligibility to transmit.
            string resolved = ClearPending(ticket);
            route.Paused = true;
            route.Reason = commands.Values.Any(value => value.Route == route.Key && value.Failure != null)
                ? "Other commands remain unresolved" : "Command resolved. Review the follower and resume when reconciled.";
            Save(route, null, resolved);
        }

        private void Complete(MirrorRoute route, MirrorTicket ticket)
        {
            Save(route, null, ClearPending(ticket));
        }

        private string ClearPending(MirrorTicket ticket)
        {
            string id = ticket.Pending;
            ticket.Pending = null;
            ticket.Dirty = true;
            commands.Remove(id);
            return id;
        }

        public int ArchiveSettled()
        {
            var durable = journal as MirrorJournal;
            if (durable == null) return 0;
            return ArchiveSettled(durable.History);
        }

        private static MirrorRoute RetentionSnapshot(MirrorRoute route, MirrorTrade trade)
        {
            if (route.SourceContext == null || !trade.Terminal || trade.FollowerNet != 0 || trade.LeaderNet != 0 && !trade.Detached ||
                trade.External && !trade.Detached || trade.AwaitingJoin) return null;
            var tickets = route.Tickets.Where(item => item.Value.Desired.TradeKey == trade.Key).OrderBy(item => item.Key, StringComparer.Ordinal).ToArray();
            // The closing half still authenticates a working physical reversal
            // and any native instruction linked by that reversal decision.
            if (tickets.Any(item =>
            {
                var accepted = item.Value.LeaderAccepted;
                MirrorTicket peer;
                if (accepted == null || !accepted.Exit || accepted.ReversalPeer == null ||
                    !route.Tickets.TryGetValue(accepted.ReversalPeer, out peer)) return false;
                bool pending = !Final(peer.LeaderState);
                if (accepted.CombinedReversalQuantity != 0 && pending) return true;
                MirrorTrade openingTrade;
                return route.Trades.TryGetValue(peer.Desired.TradeKey, out openingTrade) && !openingTrade.Terminal &&
                    route.NativeInstructions.Values.Any(rule => rule.Wanted && rule.ReversalOpeningKey == peer.Desired.Key);
            })) return null;
            if (tickets.Length > 100 || tickets.Any(item => Working(item.Value) || item.Value.Pending != null ||
                item.Value.LeaderKey != null && !Final(item.Value.LeaderState) || item.Value.PendingLeaderCancellation ||
                item.Value.UnprovenLeaderIds.Count != 0 || item.Value.UnprovenFollowerIds.Count != 0 ||
                item.Value.LeaderFills.Keys.Any(key => !item.Value.LeaderFingerprints.ContainsKey(key)) ||
                item.Value.FollowerFills.Keys.Any(key => !item.Value.FollowerFingerprints.ContainsKey(key)))) return null;
            var snapshot = new MirrorRoute { Key = route.Key, Instance = route.Instance, Destination = route.Destination,
                SourceContext = route.SourceContext.Copy(), Policy = trade.Policy.Copy() };
            snapshot.Trades.Add(trade.Key, trade.Copy());
            foreach (var item in tickets) snapshot.Tickets.Add(item.Key, item.Value.Copy());
            return snapshot;
        }

        // A completed disk write is required before removing any hot ownership.
        // Recheck the complete settled state after the asynchronous write so a
        // concurrent late fill can never be erased by an old retirement job.
        public int ArchiveSettled(MirrorHistoryStore history)
        {
            MirrorRoute archived;
            return ArchiveSettled(history, null, out archived);
        }

        internal bool RetirementPending { get { return retirement != null; } }
        internal int ArchiveSettled(MirrorHistoryStore history, Func<MirrorRoute, bool> eligible, out MirrorRoute archived)
        {
            archived = null;
            if (history == null) throw new ArgumentNullException("history");
            if (retirement != null)
            {
                if (!retirement.Complete) return 0;
                var completed = retirement;
                var original = retiringTrade;
                retirement = null; retiringTrade = null;
                MirrorRoute route;
                if (!routes.TryGetValue(completed.Snapshot.Key, out route)) return 0;
                if (completed.Failure != null)
                {
                    Pause(route.Key, "Cold history needs review. " + completed.Failure); return 0;
                }
                MirrorTrade trade;
                string key = completed.Snapshot.Trades.Keys.Single();
                if (retirementChanged || eligible != null && !eligible(route) || !route.Trades.TryGetValue(key, out trade) || !ReferenceEquals(original, trade) ||
                    route.SourceContext == null || !route.SourceContext.Same(completed.Snapshot.SourceContext)) return 0;
                string[] removed = completed.Snapshot.Tickets.Keys.ToArray();
                foreach (string name in removed)
                {
                    var ticket = route.Tickets[name];
                    route.Tickets.Remove(name);
                    UnindexRetired(route, ticket);
                }
                route.Trades.Remove(key);
                accountExposures = null;
                Save(route, null, null, removed, new[] { key });
                archived = completed.Snapshot;
                return 1;
            }
            foreach (var route in routes.Values)
            {
                if (eligible != null && !eligible(route)) continue;
                if (route.Reason != null && route.Reason.StartsWith("Cold history needs review.", StringComparison.Ordinal)) continue;
                foreach (var trade in route.Trades.Values)
                {
                    var snapshot = RetentionSnapshot(route, trade);
                    if (snapshot == null) continue;
                    retirement = history.Retain(snapshot, Math.Max(1, sequence));
                    retiringTrade = trade; retirementChanged = false;
                    return 0;
                }
            }
            return 0;
        }

        private void UnindexRetired(MirrorRoute route, MirrorTicket ticket)
        {
            foreach (string key in ticket.FollowerFills.Keys) followerPhysical.Remove(key);
            if (ticket.FollowerKey != null) followerPhysical.Remove(ticket.FollowerKey);
            Dictionary<string, MirrorTicket> sources;
            foreach (string key in ticket.LeaderPhysicalTerms.Keys)
            {
                MirrorTicket indexed;
                if (!sourcePhysical.TryGetValue(key, out sources) || !sources.TryGetValue(route.Instance, out indexed) || !ReferenceEquals(indexed, ticket)) continue;
                sources.Remove(route.Instance);
                // The same primary execution can still be mapped on another follower.
                foreach (var peer in RoutesFor(route.Instance))
                {
                    MirrorTicket remaining;
                    if (peer.Tickets.TryGetValue(ticket.Desired.Key, out remaining) && remaining.LeaderPhysicalTerms.ContainsKey(key))
                    { sources.Add(route.Instance, remaining); break; }
                }
                if (sources.Count == 0) sourcePhysical.Remove(key);
            }
        }

        public bool RestoreHistoricalTrade(MirrorRoute snapshot)
        {
            MirrorRoute route;
            if (snapshot == null || snapshot.Trades.Count != 1 || !routes.TryGetValue(snapshot.Key, out route) ||
                route.Instance != snapshot.Instance || route.Destination != snapshot.Destination ||
                route.SourceContext == null || snapshot.SourceContext == null || !route.SourceContext.Same(snapshot.SourceContext))
                throw new InvalidOperationException("Cold ownership differs from the retained source/account/contract binding.");
            string tradeKey = snapshot.Trades.Keys.Single();
            if (route.Trades.ContainsKey(tradeKey)) return false;
            if (routes.Values.Sum(value => value.Tickets.Count) + snapshot.Tickets.Count > MaximumActiveTickets)
                throw new InvalidOperationException("Reconciliation history capacity reached; isolate before restoring more retired ownership.");
            foreach (var item in snapshot.Tickets)
            {
                if (route.Tickets.ContainsKey(item.Key) || item.Value.Desired.Instance != route.Instance || item.Value.Desired.TradeKey != tradeKey)
                    throw new InvalidOperationException("Cold logical identity conflicts with current execution state.");
                foreach (var binding in item.Value.FollowerFingerprints)
                    if (followerPhysical.ContainsKey(binding.Key))
                        throw new InvalidOperationException("Cold follower identity collides with current ownership; inspect reused broker IDs.");
                Dictionary<string, MirrorTicket> sources;
                foreach (var binding in item.Value.LeaderFingerprints)
                {
                    MirrorTicket existing; string fingerprint;
                    MirrorOrder accepted, live;
                    if (sourcePhysical.TryGetValue(binding.Key, out sources) && sources.TryGetValue(route.Instance, out existing) &&
                        (!existing.LeaderFingerprints.TryGetValue(binding.Key, out fingerprint) || fingerprint != binding.Value ||
                         existing.Desired.Key != item.Key && !(item.Value.LeaderPhysicalTerms.TryGetValue(binding.Key, out accepted) &&
                         existing.LeaderPhysicalTerms.TryGetValue(binding.Key, out live) && accepted.Exit && accepted.CombinedReversalQuantity != 0 &&
                         accepted.CombinedReversalQuantity == live.CombinedReversalQuantity && IsReversalPair(accepted, live))))
                        throw new InvalidOperationException("Cold source identity collides with current ownership; inspect reused broker IDs.");
                }
            }
            route.Trades.Add(tradeKey, snapshot.Trades[tradeKey].Copy()); route.Trades[tradeKey].Dirty = true;
            accountExposures = null;
            foreach (var item in snapshot.Tickets)
            {
                var ticket = item.Value.Copy();
                observationSequence = Math.Max(observationSequence, Math.Max(ticket.FollowerSequence, ticket.LeaderSequence));
                ticket.Dirty = true; route.Tickets.Add(item.Key, ticket); IndexTicket(route, ticket);
            }
            route.Paused = true; route.Reason = "Late activity on retired trade; reconcile its retained physical ownership before resuming";
            Save(route, null, null);
            return true;
        }

        private long Save(MirrorRoute route, MirrorCommand command, string completed,
            string[] removedTickets = null, string[] removedTrades = null, bool nativeChanged = false)
        {
            route.AwaitingEvent = false;
            long next = ++sequence;
            var snapshot = new MirrorRoute { Key = route.Key, Instance = route.Instance, Destination = route.Destination,
                Paused = route.Paused, Disconnected = route.Disconnected, Disabled = route.Disabled, Reason = route.Reason, Policy = route.Policy.Copy(), LastEpisode = route.LastEpisode,
                SourceContext = route.SourceContext == null ? null : route.SourceContext.Copy(),
                NativeInstructions = nativeChanged ? new Dictionary<string, MirrorNativeDirective>(route.NativeInstructions) : null };
            foreach (var item in route.Tickets)
                if (item.Value.Dirty) snapshot.Tickets.Add(item.Key, item.Value.FreezeForJournal());
            foreach (var item in route.Trades)
                if (item.Value.Dirty) snapshot.Trades.Add(item.Key, item.Value.Copy());
            // Only one retirement can be outstanding. Journaled changes to that
            // ledger invalidate its frozen disk copy, including a remove/re-add.
            // Unrelated activity can continue without delaying settlement.
            if (retirement != null && retirement.Snapshot.Key == route.Key && !retirementChanged)
                retirementChanged = snapshot.Trades.ContainsKey(retiringTrade.Key) ||
                    snapshot.Tickets.Values.Any(ticket => ticket.Desired.TradeKey == retiringTrade.Key) ||
                    removedTrades != null && removedTrades.Contains(retiringTrade.Key) ||
                    removedTickets != null && removedTickets.Any(retirement.Snapshot.Tickets.ContainsKey);
            var record = new MirrorRecord {
                Sequence = next, Route = snapshot, Delta = true, Command = command == null ? null : command.Copy(), CompletedCommand = completed,
                RemovedTickets = removedTickets, RemovedTrades = removedTrades };
            long appended = Append(record);
            foreach (string key in snapshot.Tickets.Keys) route.Tickets[key].Dirty = false;
            foreach (string key in snapshot.Trades.Keys) route.Trades[key].Dirty = false;
            return appended;
        }

        private long Append(MirrorRecord record)
        {
            var deferred = journal as IMirrorRecordJournal;
            try { return deferred == null ? journal.Append(MirrorCodec.Write(record)) : deferred.AppendRecord(record); }
            catch (IOException)
            {
                string failure = journal.Failure;
                if (failure != null) IsolateFailedJournal(failure);
                throw;
            }
        }
    }
}
