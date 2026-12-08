#if !AQ_ROUTING_TEST
namespace PowerLanguage.Function
{
    using System;
    using System.Collections.Generic;
    using System.Globalization;
    using System.Linq;
    using AlphaQuest.Mirroring;
    using ATCenterProxy.interop;
    using PowerLanguage.TradeManager;

    // Executed only by the elected study-thread coordinator. The symbol resolver
    // must return the registered source contract's qualified broker mapping.
    public sealed class MirrorSdkBroker : IMirrorBroker
    {
        private readonly ITradeManager manager;
        private readonly Func<string, MirrorOrder, MCSymbolInfo> symbols;
        private readonly Func<string, MirrorOrder, double> tickSizes;
        private readonly Func<string, MTPA_OrdrCtgry, int[]> supportedTifs;
        private static readonly object RegistryGate = new object();
        private static readonly Dictionary<string, object> ProfileGates = new Dictionary<string, object>();
        private readonly Dictionary<string, MirrorOrder> accepted = new Dictionary<string, MirrorOrder>();

        public MirrorSdkBroker(ITradeManager manager, Func<string, MirrorOrder, MCSymbolInfo> symbols,
            Func<string, MirrorOrder, double> tickSizes)
            : this(manager, symbols, tickSizes, null) { }

        internal MirrorSdkBroker(ITradeManager manager, Func<string, MirrorOrder, MCSymbolInfo> symbols,
            Func<string, MirrorOrder, double> tickSizes, Func<string, MTPA_OrdrCtgry, int[]> supportedTifs)
        {
            this.manager = manager; this.symbols = symbols; this.tickSizes = tickSizes;
            this.supportedTifs = supportedTifs ?? ReadSupportedTifs;
        }

        private int[] ReadSupportedTifs(string profile, MTPA_OrdrCtgry category)
        {
            var nativeManager = manager as PowerLanguage.TradeManager.TradeManager;
            if (nativeManager == null) throw new InvalidOperationException("Native follower time-in-force capabilities are unavailable.");
            var native = ((ITC_TradingProfileS)nativeManager.Com_Profiles).Profiles[0].Cast<ITC_TradingProfile>()
                .Single(value => value.Name == profile);
            if (!native.IsConnected) throw new InvalidOperationException("Native follower profile disconnected before the time-in-force check.");
            return native.ManualTrading.GetSupportedTIFs(category);
        }

        private ITradingProfile Profile(string destination)
        {
            string[] parts = destination.Split('|');
            if (parts.Length != 2) throw new ArgumentException("Destination requires Profile|Account.");
            var profile = manager.TradingProfiles.SingleOrDefault(value => value.Name == parts[0]);
            if (profile == null || profile.ConnectionState != ETM_ConnectionChanged.eTM_CC_Connected ||
                profile.Accounts == null || !profile.Accounts.Contains(parts[1]))
                throw new InvalidOperationException("Follower profile/account is unavailable.");
            return profile;
        }

        private static object ProfileGate(string profile)
        {
            lock (RegistryGate)
            {
                object gate;
                if (!ProfileGates.TryGetValue(profile, out gate)) ProfileGates.Add(profile, gate = new object());
                return gate;
            }
        }

        private void Select(ITradingProfile profile, string destination, MirrorOrder order)
        {
            var expected = symbols(destination, order);
            string account = destination.Split('|')[1];
            profile.CurrentSymbol = expected;
            profile.CurrentAccount = account;
            if (profile.CurrentAccount != account) throw new InvalidOperationException("Follower account selection was not accepted.");
            if (!MirrorSdkContracts.SameSelectedContract(expected, profile.CurrentSymbol))
                throw new InvalidOperationException("Follower contract selection differs from the resolved contract; no SDK order call was made.");
        }

        private static MTPA_ModifiableOrderFields Fields(MirrorOrder previous, MirrorOrder next)
        {
            MTPA_ModifiableOrderFields fields = 0;
            if (previous.StopTicks != next.StopTicks || previous.LimitTicks != next.LimitTicks) fields |= MTPA_ModifiableOrderFields.eMTPA_MOF_Price;
            if (previous.Quantity != next.Quantity) fields |= MTPA_ModifiableOrderFields.eMTPA_MOF_Quantity;
            if (previous.Kind != next.Kind) fields |= MTPA_ModifiableOrderFields.eMTPA_MOF_Category;
            if (previous.Tif != next.Tif || previous.Expiry != next.Expiry) fields |= MTPA_ModifiableOrderFields.eMTPA_MOF_TimeInForce;
            return fields;
        }

        private OrderParams Parameters(string destination, MirrorOrder order)
        {
            double tick = tickSizes(destination, order);
            if (tick <= 0 || double.IsInfinity(tick) || double.IsNaN(tick)) throw new InvalidOperationException("Invalid mapped symbol tick.");
            MTPA_OrdrCtgry category;
            switch (order.Kind)
            {
                case MirrorKind.Market: category = MTPA_OrdrCtgry.eMTPA_OC_Market; break;
                case MirrorKind.Stop: category = MTPA_OrdrCtgry.eMTPA_OC_Stop; break;
                case MirrorKind.Limit: category = MTPA_OrdrCtgry.eMTPA_OC_Limit; break;
                case MirrorKind.StopLimit: category = MTPA_OrdrCtgry.eMTPA_OC_StopLimit; break;
                default: throw new ArgumentOutOfRangeException("order.Kind");
            }
            return new OrderParams { action = order.Side > 0 ? MTPA_OrdrActn.eMTPA_OA_Buy : MTPA_OrdrActn.eMTPA_OA_Sell,
                category = category, contracts = order.Quantity, stop_price = order.StopTicks * tick,
                limit_price = order.LimitTicks * tick, tif = (MTPA_OrdrTimeInForce)Enum.Parse(typeof(MTPA_OrdrTimeInForce), "eMTPA_TIF_" + order.Tif),
                gtd = order.Expiry ?? default(DateTime) };
        }

        public bool Supports(string destination, MirrorOrder order, out string reason)
        {
            try
            {
                order.Validate();
                var profile = Profile(destination);
                var parameters = Parameters(destination, order);
                if (parameters.tif == MTPA_OrdrTimeInForce.eMTPA_TIF_GTD)
                {
                    lock (ProfileGate(profile.Name))
                    {
                        Select(profile, destination, order);
                        var options = supportedTifs(profile.Name, parameters.category);
                        if (options == null || !options.Contains((int)parameters.tif))
                        {
                            reason = "Follower profile does not advertise GTD for " + order.Kind + " on the selected contract.";
                            return false;
                        }
                    }
                }
                reason = null;
                return true;
            }
            catch (Exception ex) { reason = ex.Message; return false; }
        }

        public bool CanModify(string destination, string brokerKey, MirrorOrder order)
        {
            Id(destination, brokerKey);
            MirrorOrder previous;
            if (!accepted.TryGetValue(brokerKey, out previous) || previous.Key != order.Key || previous.Exit != order.Exit ||
                previous.Side != order.Side || previous.Contract != order.Contract || previous.Group != order.Group) return false;
            MTPA_ModifiableOrderFields fields = Fields(previous, order);
            return (Profile(destination).ModifiableFields & fields) == fields;
        }

        public string Place(string destination, MirrorOrder order)
        {
            string key;
            TryPlace(destination, order, null, out key);
            return key;
        }

        public bool TryPlace(string destination, MirrorOrder order, Func<bool> authorize, out string brokerKey)
        {
            brokerKey = null;
            ITradingProfile profile = Profile(destination);
            lock (ProfileGate(profile.Name))
            {
                Select(profile, destination, order);
                var parameters = Parameters(destination, order);
                if (authorize != null && !authorize()) return false;
                int id = profile.PlaceOrder(parameters);
                if (id <= 0) throw new InvalidOperationException("Invalid broker order identity.");
                brokerKey = destination + "|" + id.ToString(CultureInfo.InvariantCulture);
                accepted[brokerKey] = order.Copy();
                return true;
            }
        }

        public string[] PlaceOco(string destination, MirrorOrder[] orders, bool reduceSize)
        {
            string[] keys;
            TryPlaceOco(destination, orders, reduceSize, null, out keys);
            return keys;
        }

        public bool TryPlaceOco(string destination, MirrorOrder[] orders, bool reduceSize, Func<bool> authorize, out string[] brokerKeys)
        {
            brokerKeys = null;
            if (orders.Length < 2 || orders.Any(order => order.Contract != orders[0].Contract || order.Trade != orders[0].Trade))
                throw new ArgumentException("An OCO group requires one contract and strategy trade.");
            ITradingProfile profile = Profile(destination);
            lock (ProfileGate(profile.Name))
            {
                Select(profile, destination, orders[0]);
                var parameters = orders.Select(order => Parameters(destination, order)).ToArray();
                var group = reduceSize ? MTPA_OCOGroupType.eMTPA_OCOGT_ReduceSize : MTPA_OCOGroupType.eMTPA_OCOGT_CancellOthers;
                if (authorize != null && !authorize()) return false;
                int[] ids = profile.PlaceOCOOrders(group, parameters);
                if (ids == null || ids.Length != orders.Length || ids.Any(id => id <= 0) || ids.Distinct().Count() != ids.Length)
                    throw new MirrorSubmissionUncertainException("OCO outcome requires broker reconciliation.",
                        (ids ?? new int[0]).Where(id => id > 0).Select(id => destination + "|" + id.ToString(CultureInfo.InvariantCulture)));
                brokerKeys = ids.Select(id => destination + "|" + id.ToString(CultureInfo.InvariantCulture)).ToArray();
                for (int index = 0; index < brokerKeys.Length; ++index) accepted[brokerKeys[index]] = orders[index].Copy();
                return true;
            }
        }

        public void Modify(string destination, string brokerKey, MirrorOrder order)
        { TryModify(destination, brokerKey, order, null); }

        public bool TryModify(string destination, string brokerKey, MirrorOrder order, Func<bool> authorize)
        {
            if (!CanModify(destination, brokerKey, order))
                throw new InvalidOperationException("Modification requires this physical order's supported logical identity and fields.");
            MirrorOrder previous;
            if (!accepted.TryGetValue(brokerKey, out previous)) throw new InvalidOperationException("Recover prior order terms before modification.");
            ITradingProfile profile = Profile(destination);
            lock (ProfileGate(profile.Name))
            {
                Select(profile, destination, order);
                MTPA_ModifiableOrderFields fields = Fields(previous, order);
                if ((profile.ModifiableFields & fields) != fields) throw new InvalidOperationException("Broker cannot modify these fields.");
                int id = Id(destination, brokerKey);
                var parameters = Parameters(destination, order);
                if (authorize != null && !authorize()) return false;
                profile.ModifyOrder(id, parameters, fields);
                accepted[brokerKey] = order.Copy();
                return true;
            }
        }

        public void Cancel(string destination, string brokerKey)
        { TryCancel(destination, brokerKey, null); }

        public bool TryCancel(string destination, string brokerKey, Func<bool> authorize)
        {
            MirrorOrder order;
            if (!accepted.TryGetValue(brokerKey, out order)) throw new InvalidOperationException("Recover the mapped contract before cancellation.");
            ITradingProfile profile = Profile(destination);
            lock (ProfileGate(profile.Name))
            {
                Select(profile, destination, order);
                int id = Id(destination, brokerKey);
                if (authorize != null && !authorize()) return false;
                profile.CancelOrder(id);
                return true;
            }
        }

        public void Restore(string brokerKey, MirrorOrder order, string expectedFingerprint, MirrorSdkOrder observed)
        {
            if (observed == null) throw new ArgumentException("Recovery needs a current broker observation.");
            string destination = observed.Profile + "|" + observed.Account;
            if (Id(destination, brokerKey) != observed.OrderID || string.IsNullOrEmpty(expectedFingerprint) ||
                expectedFingerprint != observed.PhysicalFingerprint)
                throw new InvalidOperationException("Physical recovery identity differs; local order IDs alone cannot authorize a command.");
            var actual = MirrorSdkTerms.ReadFollower(observed, order, tickSizes(destination, order));
            if (!actual.SameTerms(order)) throw new InvalidOperationException("Recover actual accepted order terms before binding SDK commands.");
            accepted[brokerKey] = order.Copy();
        }
        public void Forget(string brokerKey) { accepted.Remove(brokerKey); }

        private static int Id(string destination, string key)
        {
            if (!key.StartsWith(destination + "|", StringComparison.Ordinal)) throw new ArgumentException("Order belongs to another destination.");
            return int.Parse(key.Substring(destination.Length + 1), CultureInfo.InvariantCulture);
        }
    }
}
#endif
