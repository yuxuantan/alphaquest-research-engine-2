namespace AlphaQuest.Mirroring
{
    using System;
    using System.Collections.Generic;
    using System.IO;
    using System.IO.Compression;
    using System.Text;

    // Typed, versioned journal batches avoid DataContract reflection on the
    // sustained event path. Old JSON/binary-XML records remain readable.
    internal static class MirrorBinary
    {
        internal sealed class Batch { public int Version; public long[] Sequences; public MirrorRecord[] Records; }
        private const int MaximumBytes = 16 * 1024 * 1024, MaximumMembers = 20000;
        private static readonly Encoding Utf8 = new UTF8Encoding(false, true);
        private sealed class LimitedStream : MemoryStream
        {
            public override void Write(byte[] bytes, int offset, int count)
            {
                if (count > MaximumBytes - Position) throw new IOException("Mirror binary payload exceeds capacity.");
                base.Write(bytes, offset, count);
            }
            public override void WriteByte(byte value)
            {
                if (Position >= MaximumBytes) throw new IOException("Mirror binary payload exceeds capacity.");
                base.WriteByte(value);
            }
        }
        public static string Write(long[] sequences, MirrorRecord[] records)
        {
            using (var encoder = new BatchEncoder()) return encoder.Write(sequences, records);
        }

        // Owned by one journal writer. The immutable encoded text may outlive
        // this call. The staging buffers and order-reference table may not.
        internal sealed class BatchEncoder : IDisposable
        {
            private readonly LimitedStream stream = new LimitedStream();
            private readonly MemoryStream compressed = new MemoryStream();
            public string Write(long[] sequences, MirrorRecord[] records)
            {
                if (sequences == null || records == null || records.Length == 0 || records.Length > 256 || records.Length != sequences.Length)
                    throw new ArgumentException("Invalid mirror binary batch.");
                stream.SetLength(0);
                compressed.SetLength(0);
                var writer = new Writer(new BinaryWriter(stream, Utf8, true));
                // Version 24 retains source OCO fill credits and authored terms;
                // version 23 introduced the independent follower quantity law.
                writer.Output.Write(24); writer.Output.Write(records.Length);
                for (int index = 0; index < records.Length; ++index)
                {
                    if (records[index] == null || sequences[index] <= 0 || index > 0 && sequences[index] <= sequences[index - 1])
                        throw new ArgumentException("Invalid mirror binary sequence.");
                    writer.Output.Write(sequences[index]); writer.Record(records[index]);
                }
                using (var gzip = new GZipStream(compressed, CompressionLevel.Fastest, true))
                { gzip.Write(stream.GetBuffer(), 0, checked((int)stream.Length)); }
                string text = "AQM1:" + Convert.ToBase64String(compressed.GetBuffer(), 0, checked((int)compressed.Length));
                // A large checkpoint must not establish a permanent allocation
                // floor for the small live acknowledgement batches.
                TrimLargeBuffer(stream); TrimLargeBuffer(compressed);
                return text;
            }
            private static void TrimLargeBuffer(MemoryStream buffer)
            {
                if (buffer.Capacity <= 128 * 1024) return;
                buffer.SetLength(0); buffer.Capacity = 0;
            }
            public void Dispose() { stream.Dispose(); compressed.Dispose(); }
        }
        public static Batch Read(string text)
        {
            if (!text.StartsWith("AQM1:", StringComparison.Ordinal) || text.Length > MaximumBytes * 2)
                throw new IOException("Invalid mirror binary envelope.");
            using (var packed = new MemoryStream(Convert.FromBase64String(text.Substring(5))))
            using (var gzip = new GZipStream(packed, CompressionMode.Decompress))
            using (var stream = new LimitedStream())
            {
                gzip.CopyTo(stream); stream.Position = 0;
                var input = new BinaryReader(stream, Utf8, true);
                int version = input.ReadInt32();
                if (version < 1 || version > 24) throw new IOException("Unsupported mirror binary version.");
                var reader = new Reader(input, version);
                int count = reader.Count(256);
                if (count < 1) throw new IOException("Empty mirror binary batch.");
                var batch = new Batch { Version = version, Sequences = new long[count], Records = new MirrorRecord[count] };
                for (int index = 0; index < count; ++index)
                {
                    batch.Sequences[index] = reader.Input.ReadInt64(); batch.Records[index] = reader.Record();
                    if (batch.Sequences[index] <= 0 || index > 0 && batch.Sequences[index] <= batch.Sequences[index - 1])
                        throw new IOException("Invalid mirror binary sequence.");
                }
                if (stream.Position != stream.Length) throw new IOException("Trailing mirror binary content.");
                return batch;
            }
        }
        private sealed class Writer
        {
            internal readonly BinaryWriter Output;
            private readonly Dictionary<MirrorOrder, int> orders = new Dictionary<MirrorOrder, int>();
            private readonly byte[] textBuffer = new byte[512];
            private readonly Action<int> integerValue;
            private readonly Action<double> doubleValue;
            private readonly Action<string> textValue;
            private readonly Action<MirrorOrder> orderValue;
            private readonly Action<MirrorTicket> ticketValue;
            private readonly Action<MirrorTrade> tradeValue;
            private readonly Action<MirrorNativeDirective> nativeValue;
            internal Writer(BinaryWriter output)
            {
                Output = output; integerValue = output.Write; doubleValue = output.Write; textValue = Text;
                orderValue = Order; ticketValue = Ticket; tradeValue = Trade; nativeValue = Native;
            }
            private void Text(string value)
            {
                if (value == null) { Output.Write(-1); return; }
                if (value.Length > 1024 * 1024) throw new IOException("Mirror binary string exceeds capacity.");
                // Most values are short repeated names, keys and tags. Reuse the
                // writer's buffer while preserving the original UTF-8 wire bytes.
                if (value.Length <= textBuffer.Length / 3)
                {
                    int length = Utf8.GetBytes(value, 0, value.Length, textBuffer, 0);
                    Output.Write(length); Output.Write(textBuffer, 0, length);
                    return;
                }
                byte[] bytes = Utf8.GetBytes(value);
                if (bytes.Length > 1024 * 1024) throw new IOException("Mirror binary string exceeds capacity.");
                Output.Write(bytes.Length); Output.Write(bytes);
            }
            private void Date(DateTime? value) { Output.Write(value.HasValue); if (value.HasValue) Output.Write(value.Value.ToBinary()); }
            private void Number(double? value) { Output.Write(value.HasValue); if (value.HasValue) Output.Write(value.Value); }
            private void Strings(string[] values)
            {
                if (values == null) { Output.Write(-1); return; }
                Count(values.Length); foreach (string value in values) Text(value);
            }
            private void Count(int count)
            { if (count < 0 || count > MaximumMembers) throw new IOException("Mirror binary collection exceeds capacity."); Output.Write(count); }
            private void Map<T>(Dictionary<string, T> map, Action<T> write)
            {
                if (map == null) { Output.Write(-1); return; }
                Count(map.Count); foreach (var item in map) { Text(item.Key); write(item.Value); }
            }
            private void Order(MirrorOrder order)
            {
                if (order == null) { Output.Write(0); return; }
                int id;
                if (orders.TryGetValue(order, out id)) { Output.Write(id); return; }
                if (orders.Count >= MaximumMembers) throw new IOException("Mirror binary order graph exceeds capacity.");
                orders.Add(order, id = orders.Count + 1); Output.Write(-id);
                Text(order.Instance); Text(order.Trade); Text(order.Name); Text(order.Contract); Text(order.Tif); Text(order.Group); Text(order.BaseName);
                Output.Write(order.Generation); Output.Write(order.Revision); Output.Write(order.StopTicks); Output.Write(order.LimitTicks);
                Output.Write(order.Side); Output.Write(order.Quantity); Output.Write(order.Exit); Output.Write(order.Withdrawn);
                Output.Write(order.SourceTifPending); Output.Write((int)order.Kind); Date(order.Expiry);
                Output.Write(order.NativeKind.HasValue); if (order.NativeKind.HasValue) Output.Write((int)order.NativeKind.Value);
                Text(order.ReversalPeer);
                if (order.ReversalPeer != null) Output.Write(order.CombinedReversalQuantity);
                Output.Write(order.FullFollowerExit);
            }
            private void Policy(CorrectionPolicy value)
            {
                Output.Write(value != null); if (value == null) return;
                Output.Write(value.Entries); Output.Write(value.Exits); Output.Write(value.EntryDelayMs); Output.Write(value.ExitDelayMs);
                Output.Write(value.MaximumAgeMs); Output.Write(value.MaximumDeviationTicks); Output.Write(value.QuoteAgeMs); Output.Write(value.CommandTimeoutMs);
                Output.Write((int)value.QuantityMode); Output.Write(value.FixedQuantity); Output.Write(value.MultiplierThousandths);
            }
            private void Ticket(MirrorTicket value)
            {
                Order(value.Desired); Order(value.Accepted); Order(value.LeaderAccepted);
                Output.Write(value.SizingIndex); Output.Write(value.FullPositionExit);
                if (value.Desired.ReversalPeer != null)
                {
                    Number(value.CombinedReversalValue); Output.Write(value.CombinedReversalFilled); Output.Write(value.UnpricedLeaderFilled);
                    Date(value.StrategyBrokerBasisUtc);
                }
                Text(value.LeaderKey); Text(value.FollowerKey); Text(value.Pending);
                Output.Write(value.LeaderFilled); Output.Write(value.FollowerFilled); Output.Write(value.LeaderFillValue); Output.Write(value.FollowerFillValue);
                Output.Write(value.LeaderSequence); Output.Write(value.FollowerSequence); Output.Write((int)value.LeaderState); Output.Write((int)value.FollowerState);
                Output.Write(value.LeaderSeen); Output.Write(value.FollowerSeen); Output.Write(value.External); Output.Write(value.Closed); Output.Write(value.Correction);
                Output.Write(value.Replacements); Output.Write(value.HistoricalFilled); Output.Write(value.ReplaceAfterCancel);
                Output.Write(value.PendingLeaderCancellation); Output.Write(value.JoinSuppressed); Output.Write(value.LeaderCancellationEligible);
                Map(value.LeaderFills, integerValue); Map(value.LeaderValues, doubleValue); Map(value.FollowerFills, integerValue); Map(value.LeaderPhysicalTerms, orderValue);
                Output.Write(value.ChangedUtc.ToBinary());
                Map(value.LeaderFingerprints, textValue); Map(value.FollowerFingerprints, textValue);
                Date(value.LeaderEventUtc);
                Map(value.LeaderOcoIds, textValue); Map(value.FollowerOcoIds, textValue); Map(value.FollowerPhysicalTerms, orderValue);
                Map(value.FollowerOcoWatermarks, integerValue);
                Output.Write(value.EntryCorrectionFilled);
                var amendments = value.WorkingAmendments;
                Count(amendments == null ? 0 : amendments.Length);
                if (amendments != null) foreach (var order in amendments) Order(order);
                if (value.Correction)
                {
                    var check = value.CorrectionCheck;
                    Output.Write(check != null);
                    if (check != null)
                    {
                        Output.Write(check.CheckedUtcTicks); Output.Write(check.QuoteUtcTicks); Output.Write(check.WindowStartUtcTicks);
                        Output.Write(check.BidTicks); Output.Write(check.AskTicks); Output.Write(check.ReferenceTicks);
                        Output.Write(check.GraceMs); Output.Write(check.MaximumAgeMs); Output.Write(check.MaximumQuoteAgeMs);
                        Output.Write(check.MaximumDeviationTicks); Output.Write(check.ExplicitJoin);
                        Number(check.AverageFillTicks); Number(check.SlippageTicks);
                    }
                }
                Date(value.CancellationReviewedUtc);
                if (value.CancellationReviewedUtc.HasValue)
                {
                    Text(value.ReviewedLeaderCancellation); Text(value.ReviewedFollowerCancellation);
                }
                Order(value.LeaderAuthored); Map(value.LeaderOcoWatermarks, integerValue);
            }
            private void Trade(MirrorTrade value)
            {
                Text(value.Key); Text(value.Contract); Output.Write(value.LeaderNet); Output.Write(value.FollowerNet);
                Output.Write(value.External); Output.Write(value.AwaitingJoin); Output.Write(value.Skipped); Output.Write(value.Terminal);
                Output.Write(value.Detached); Output.Write(value.JoinApproved); Output.Write(value.Correcting);
                Date(value.JoinAtUtc); Policy(value.JoinPolicy); Output.Write(value.ChangedUtc.ToBinary()); Number(value.ReferenceTicks); Policy(value.Policy);
                Map(value.InterventionRevisions, Output.Write); Output.Write(value.InterventionObservation);
                Output.Write(value.SizeNumerator); Output.Write(value.SizeDenominator); Output.Write(value.InitialLeaderQuantity);
                Output.Write(value.LeaderEntered); Output.Write(value.LeaderExited); Output.Write(value.EntrySide);
            }
            private void Route(MirrorRoute value)
            {
                Output.Write(value != null); if (value == null) return;
                Text(value.Key); Text(value.Instance); Text(value.Destination); Output.Write(value.LastEpisode);
                Output.Write(value.Paused); Output.Write(value.Disconnected); Text(value.Reason); Policy(value.Policy);
                Map(value.Tickets, ticketValue); Map(value.Trades, tradeValue);
                Map(value.NativeInstructions, nativeValue);
                Output.Write(value.Disabled);
                Output.Write(value.SourceContext != null);
                if (value.SourceContext != null)
                {
                    Text(value.SourceContext.Profile); Text(value.SourceContext.Account);
                    var contract = value.SourceContext.Contract;
                    Text(contract.Symbol); Text(contract.Root); Text(contract.Exchange); Text(contract.Currency);
                    Output.Write(contract.Expiry.ToBinary()); Output.Write(contract.Tick); Output.Write(contract.PointValue);
                }
            }
            private void Native(MirrorNativeDirective value)
            {
                Text(value.Instance); Text(value.Trade); Output.Write((int)value.Kind); Output.Write((int)value.Mode);
                Output.Write(value.Amount); Output.Write(value.ChartPointValue); Output.Write(value.Tick); Output.Write(value.Revision);
                Output.Write(value.Generation); Output.Write(value.Wanted);
                Text(value.ReversalOpeningKey);
            }
            private void Command(MirrorCommand value)
            {
                Output.Write(value != null); if (value == null) return;
                Text(value.Id); Text(value.Route); Text(value.OrderKey); Text(value.BrokerKey); Output.Write((int)value.Action);
                Order(value.Order); Output.Write(value.AtUtc.ToBinary()); Output.Write(value.Correction); Output.Write(value.Taken);
                Text(value.Failure); Output.Write(value.DurableSequence); Strings(value.CandidateKeys);
            }
            internal void Record(MirrorRecord value)
            {
                Output.Write(value.Version);
                if (value.Version == 7) { Output.Write(value.Sequence); Command(value.Command); return; }
                if (value.Version == 6)
                {
                    Output.Write(value.Sequence); Text(value.SentAmendment);
                    Output.Write(value.RevisionUtc.ToBinary()); Output.Write(value.SentIntentSequence); return;
                }
                if (value.Version == 5)
                {
                    Output.Write(value.Sequence); Text(value.CompletedCommand); Order(value.AcknowledgedTerms);
                    Text(value.AcceptedBrokerKey); Text(value.AcceptedFingerprint); Output.Write(value.AcceptanceSequence);
                    return;
                }
                if (value.Version == 3 || value.Version == 4)
                {
                    Output.Write(value.Sequence); Order(value.SourceRevision); Strings(value.RevisionRoutes);
                    Output.Write(value.RevisionUtc.ToBinary());
                    if (value.Version == 4)
                    {
                        Text(value.AcceptedBrokerKey); Text(value.AcceptedFingerprint);
                        Output.Write(value.AcceptanceSequence);
                    }
                    return;
                }
                Output.Write(value.Delta); Strings(value.RemovedTickets); Strings(value.RemovedTrades);
                Output.Write(value.Sequence); Route(value.Route); Command(value.Command); Text(value.CompletedCommand);
            }
        }
        private sealed class Reader
        {
            internal readonly BinaryReader Input;
            private readonly int version;
            private readonly List<MirrorOrder> orders = new List<MirrorOrder>();
            internal Reader(BinaryReader input, int version) { Input = input; this.version = version; }
            internal int Count(int maximum = MaximumMembers, bool nullable = false)
            {
                int count = Input.ReadInt32();
                if (count < (nullable ? -1 : 0) || count > maximum) throw new IOException("Invalid mirror binary collection size.");
                return count;
            }
            private string Text()
            {
                int size = Count(1024 * 1024, true); if (size == -1) return null;
                byte[] bytes = Input.ReadBytes(size); if (bytes.Length != size) throw new EndOfStreamException();
                return Utf8.GetString(bytes);
            }
            private DateTime? Date() { return Input.ReadBoolean() ? DateTime.FromBinary(Input.ReadInt64()) : (DateTime?)null; }
            private double? Number() { return Input.ReadBoolean() ? Input.ReadDouble() : (double?)null; }
            private string[] Strings()
            {
                int count = Count(MaximumMembers, true); if (count == -1) return null;
                var result = new string[count]; for (int index = 0; index < count; ++index) result[index] = Text(); return result;
            }
            private Dictionary<string, T> Map<T>(Func<T> read)
            {
                int count = Count(MaximumMembers, true); if (count == -1) return null;
                var result = new Dictionary<string, T>(count, StringComparer.Ordinal);
                for (int index = 0; index < count; ++index) result.Add(Text(), read()); return result;
            }
            private T EnumValue<T>()
            {
                int number = Input.ReadInt32();
                if (!Enum.IsDefined(typeof(T), number)) throw new IOException("Invalid mirror binary enum.");
                return (T)Enum.ToObject(typeof(T), number);
            }
            private MirrorOrder Order()
            {
                int id = Input.ReadInt32(); if (id == 0) return null;
                if (id > 0)
                {
                    if (id > orders.Count) throw new IOException("Invalid mirror binary order reference.");
                    return orders[id - 1];
                }
                if (id != -(orders.Count + 1) || orders.Count >= MaximumMembers) throw new IOException("Invalid mirror binary order identity.");
                var order = new MirrorOrder { Instance = Text(), Trade = Text(), Name = Text(), Contract = Text(), Tif = Text(), Group = Text(), BaseName = Text(),
                    Generation = Input.ReadInt32(), Revision = Input.ReadInt64(), StopTicks = Input.ReadInt64(), LimitTicks = Input.ReadInt64(),
                    Side = Input.ReadInt32(), Quantity = Input.ReadInt32(), Exit = Input.ReadBoolean(), Withdrawn = Input.ReadBoolean(),
                    SourceTifPending = Input.ReadBoolean(), Kind = EnumValue<MirrorKind>(), Expiry = Date() };
                if (version >= 3 && Input.ReadBoolean()) order.NativeKind = EnumValue<MirrorNativeKind>();
                if (version >= 20) order.ReversalPeer = Text();
                if (version >= 21 && order.ReversalPeer != null) order.CombinedReversalQuantity = Input.ReadInt32();
                if (version >= 23) order.FullFollowerExit = Input.ReadBoolean();
                orders.Add(order); return order;
            }
            private CorrectionPolicy Policy()
            {
                if (!Input.ReadBoolean()) return null;
                var policy = new CorrectionPolicy { Entries = Input.ReadBoolean(), Exits = Input.ReadBoolean(), EntryDelayMs = Input.ReadInt32(), ExitDelayMs = Input.ReadInt32(),
                    MaximumAgeMs = Input.ReadInt32(), MaximumDeviationTicks = Input.ReadInt32(), QuoteAgeMs = Input.ReadInt32(), CommandTimeoutMs = Input.ReadInt32() };
                if (version >= 23) { policy.QuantityMode = EnumValue<MirrorQuantityMode>(); policy.FixedQuantity = Input.ReadInt32(); policy.MultiplierThousandths = Input.ReadInt32(); }
                policy.Validate();
                return policy;
            }
            private MirrorTicket Ticket()
            {
                MirrorOrder desired = Order(), accepted = Order(), leaderAccepted = Order();
                int sizingIndex = version >= 23 ? Input.ReadInt32() : 0;
                bool fullPositionExit = version >= 23 && Input.ReadBoolean();
                double? combined = null;
                int combinedFilled = 0, unpriced = 0;
                DateTime? strategyBrokerBasis = null;
                if (version >= 21 && desired.ReversalPeer != null)
                {
                    combined = Number(); combinedFilled = Input.ReadInt32(); unpriced = Input.ReadInt32();
                    if (version >= 22) strategyBrokerBasis = Date();
                }
                var ticket = new MirrorTicket { Desired = desired, Accepted = accepted, LeaderAccepted = leaderAccepted,
                    SizingIndex = sizingIndex, FullPositionExit = fullPositionExit,
                    CombinedReversalValue = combined, CombinedReversalFilled = combinedFilled, UnpricedLeaderFilled = unpriced,
                    StrategyBrokerBasisUtc = strategyBrokerBasis,
                    LeaderKey = Text(), FollowerKey = Text(), Pending = Text(),
                    LeaderFilled = Input.ReadInt32(), FollowerFilled = Input.ReadInt32(), LeaderFillValue = Input.ReadDouble(), FollowerFillValue = Input.ReadDouble(),
                    LeaderSequence = Input.ReadInt64(), FollowerSequence = Input.ReadInt64(), LeaderState = EnumValue<MirrorState>(), FollowerState = EnumValue<MirrorState>(),
                    LeaderSeen = Input.ReadBoolean(), FollowerSeen = Input.ReadBoolean(), External = Input.ReadBoolean(), Closed = Input.ReadBoolean(), Correction = Input.ReadBoolean(),
                    Replacements = Input.ReadInt32(), HistoricalFilled = Input.ReadInt32(), ReplaceAfterCancel = Input.ReadBoolean(), PendingLeaderCancellation = Input.ReadBoolean(),
                    JoinSuppressed = Input.ReadBoolean(), LeaderCancellationEligible = Input.ReadBoolean(), LeaderFills = Map(Input.ReadInt32),
                    LeaderValues = Map(Input.ReadDouble), FollowerFills = Map(Input.ReadInt32), LeaderPhysicalTerms = Map(Order), ChangedUtc = DateTime.FromBinary(Input.ReadInt64()) };
                if (version >= 4) { ticket.LeaderFingerprints = Map(Text); ticket.FollowerFingerprints = Map(Text); }
                if (version >= 5)
                {
                    ticket.LeaderEventUtc = Date();
                    ticket.LeaderOcoIds = Map(Text); ticket.FollowerOcoIds = Map(Text); ticket.FollowerPhysicalTerms = Map(Order);
                }
                if (version >= 6) ticket.FollowerOcoWatermarks = Map(Input.ReadInt32);
                if (version >= 9) ticket.EntryCorrectionFilled = Input.ReadInt32();
                if (version >= 12)
                {
                    int count = Count(MirrorTicket.MaximumWorkingAmendments);
                    if (count > 0)
                    {
                        ticket.WorkingAmendments = new MirrorOrder[count];
                        for (int i = 0; i < count; ++i)
                        {
                            var order = Order();
                            if (order == null || order.Key != ticket.Desired.Key ||
                                (i > 0 && order.Revision <= ticket.WorkingAmendments[i - 1].Revision))
                                throw new IOException("Invalid retained working amendment.");
                            ticket.WorkingAmendments[i] = order;
                        }
                    }
                }
                if (version >= 18 && ticket.Correction && Input.ReadBoolean())
                    ticket.CorrectionCheck = new MirrorCorrectionCheck {
                        CheckedUtcTicks = Input.ReadInt64(), QuoteUtcTicks = Input.ReadInt64(), WindowStartUtcTicks = Input.ReadInt64(),
                        BidTicks = Input.ReadInt64(), AskTicks = Input.ReadInt64(), ReferenceTicks = Input.ReadDouble(),
                        GraceMs = Input.ReadInt32(), MaximumAgeMs = Input.ReadInt32(), MaximumQuoteAgeMs = Input.ReadInt32(),
                        MaximumDeviationTicks = Input.ReadInt32(), ExplicitJoin = Input.ReadBoolean(),
                        AverageFillTicks = Number(), SlippageTicks = Number() };
                if (version >= 19)
                {
                    ticket.CancellationReviewedUtc = Date();
                    if (ticket.CancellationReviewedUtc.HasValue)
                    {
                        ticket.ReviewedLeaderCancellation = Text(); ticket.ReviewedFollowerCancellation = Text();
                    }
                }
                if (version >= 24) { ticket.LeaderAuthored = Order(); ticket.LeaderOcoWatermarks = Map(Input.ReadInt32); }
                return ticket;
            }
            private MirrorTrade Trade()
            {
                var trade = new MirrorTrade { Key = Text(), Contract = Text(), LeaderNet = Input.ReadInt32(), FollowerNet = Input.ReadInt32(),
                    External = Input.ReadBoolean(), AwaitingJoin = Input.ReadBoolean(), Skipped = Input.ReadBoolean(), Terminal = Input.ReadBoolean(),
                    Detached = Input.ReadBoolean(), JoinApproved = Input.ReadBoolean(), Correcting = Input.ReadBoolean(), JoinAtUtc = Date(), JoinPolicy = Policy(),
                    ChangedUtc = DateTime.FromBinary(Input.ReadInt64()), ReferenceTicks = Number(), Policy = Policy() };
                if (version >= 10) { trade.InterventionRevisions = Map(Input.ReadInt64); trade.InterventionObservation = Input.ReadInt64(); }
                if (version >= 23)
                {
                    trade.SizeNumerator = Input.ReadInt32(); trade.SizeDenominator = Input.ReadInt32(); trade.InitialLeaderQuantity = Input.ReadInt32();
                    trade.LeaderEntered = Input.ReadInt32(); trade.LeaderExited = Input.ReadInt32(); trade.EntrySide = Input.ReadInt32();
                }
                return trade;
            }
            private MirrorRoute Route()
            {
                if (!Input.ReadBoolean()) return null;
                var route = new MirrorRoute { Key = Text(), Instance = Text(), Destination = Text(), LastEpisode = Input.ReadInt64(),
                    Paused = Input.ReadBoolean(), Disconnected = Input.ReadBoolean(), Reason = Text(), Policy = Policy(), Tickets = Map(Ticket), Trades = Map(Trade) };
                route.NativeInstructions = version >= 2 ? Map(Native) : null;
                route.Disabled = version >= 7 && Input.ReadBoolean();
                if (version >= 8 && Input.ReadBoolean())
                    route.SourceContext = new MirrorSourceContext { Profile = Text(), Account = Text(),
                        Contract = new MirrorContractIdentity { Symbol = Text(), Root = Text(), Exchange = Text(), Currency = Text(),
                            Expiry = DateTime.FromBinary(Input.ReadInt64()), Tick = Input.ReadDouble(), PointValue = Input.ReadDouble() } };
                return route;
            }
            private MirrorNativeDirective Native()
            {
                var result = new MirrorNativeDirective { Instance = Text(), Trade = Text(), Kind = EnumValue<MirrorNativeKind>(), Mode = EnumValue<MirrorNativeMode>(),
                    Amount = Input.ReadDouble(), ChartPointValue = Input.ReadDouble(), Tick = Input.ReadDouble(), Revision = Input.ReadInt64(),
                    Generation = Input.ReadInt32(), Wanted = Input.ReadBoolean() };
                if (version >= 22) result.ReversalOpeningKey = Text();
                return result;
            }
            private MirrorCommand Command()
            {
                if (!Input.ReadBoolean()) return null;
                return new MirrorCommand { Id = Text(), Route = Text(), OrderKey = Text(), BrokerKey = Text(), Action = EnumValue<MirrorAction>(),
                    Order = Order(), AtUtc = DateTime.FromBinary(Input.ReadInt64()), Correction = Input.ReadBoolean(), Taken = Input.ReadBoolean(),
                    Failure = Text(), DurableSequence = Input.ReadInt64(), CandidateKeys = Strings() };
            }
            internal MirrorRecord Record()
            {
                int recordVersion = Input.ReadInt32();
                if (recordVersion == 7 && version >= 16)
                    return new MirrorRecord { Version = 7, Sequence = Input.ReadInt64(), Command = Command() };
                if (recordVersion == 6 && version >= 15)
                    return new MirrorRecord { Version = 6, Sequence = Input.ReadInt64(), SentAmendment = Text(),
                        RevisionUtc = DateTime.FromBinary(Input.ReadInt64()), SentIntentSequence = Input.ReadInt64() };
                if (recordVersion == 5 && version >= 14)
                    return new MirrorRecord { Version = 5, Sequence = Input.ReadInt64(), CompletedCommand = Text(),
                        AcknowledgedTerms = Order(), AcceptedBrokerKey = Text(), AcceptedFingerprint = Text(),
                        AcceptanceSequence = Input.ReadInt64() };
                if (recordVersion == 3 && version >= 11 || recordVersion == 4 && version >= 13)
                {
                    var record = new MirrorRecord { Version = recordVersion, Sequence = Input.ReadInt64(), SourceRevision = Order(),
                        RevisionRoutes = Strings(), RevisionUtc = DateTime.FromBinary(Input.ReadInt64()) };
                    if (recordVersion == 4)
                    {
                        record.AcceptedBrokerKey = Text(); record.AcceptedFingerprint = Text();
                        record.AcceptanceSequence = Input.ReadInt64();
                    }
                    return record;
                }
                return new MirrorRecord { Version = recordVersion, Delta = Input.ReadBoolean(), RemovedTickets = Strings(), RemovedTrades = Strings(),
                    Sequence = Input.ReadInt64(), Route = Route(), Command = Command(), CompletedCommand = Text() };
            }
        }
    }
}
