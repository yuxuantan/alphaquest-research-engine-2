namespace AlphaQuest.Mirroring
{
    using System;
    using System.Collections.Generic;
    using System.Linq;

    // Some SDK group calls return only a subset of their local identities.
    // Preserve every reported candidate without guessing its leg or retrying.
    public sealed class MirrorSubmissionUncertainException : Exception
    {
        public readonly string[] CandidateKeys;
        public MirrorSubmissionUncertainException(string message, IEnumerable<string> candidates) : base(message)
        { CandidateKeys = candidates.Where(value => !string.IsNullOrWhiteSpace(value)).Distinct().ToArray(); }
    }

    // Implementations must pin the selected profile/account/symbol for the whole
    // call, and invoke their SDK only from a supported host execution context.
    // Return false only when authorization stopped the call before submission.
    public interface IMirrorBroker
    {
        bool Supports(string destination, MirrorOrder order, out string reason);
        bool CanModify(string destination, string brokerKey, MirrorOrder order);
        bool TryPlace(string destination, MirrorOrder order, Func<bool> authorize, out string brokerKey);
        bool TryPlaceOco(string destination, MirrorOrder[] orders, bool reduceSize, Func<bool> authorize, out string[] brokerKeys);
        bool TryModify(string destination, string brokerKey, MirrorOrder order, Func<bool> authorize);
        bool TryCancel(string destination, string brokerKey, Func<bool> authorize);
    }

    public sealed class MirrorDispatcher
    {
        public int NextIntervalMs { get; private set; }
        private readonly MirrorEngine engine;
        private readonly IMirrorBroker broker;
        private readonly object stateGate;
        private readonly Func<MirrorRoute, bool> permitted;
        private readonly Func<MirrorRoute, bool> observed;
        private readonly Func<DateTime> clock;
        public MirrorDispatcher(MirrorEngine engine, IMirrorBroker broker, object stateGate = null,
            Func<MirrorRoute, bool> permitted = null, Func<DateTime> clock = null, Func<MirrorRoute, bool> observed = null)
        { this.engine = engine; this.broker = broker; this.stateGate = stateGate ?? new object(); this.permitted = permitted; this.clock = clock; this.observed = observed; NextIntervalMs = MirrorEngine.NormalPumpIntervalMs; }

        private bool CanDispatch(MirrorRoute route)
        { return (permitted == null || permitted(route)) && (observed == null || observed(route)); }

        private bool Revalidate(MirrorCommand[] group, DateTime atUtc, bool recordCorrectionCheck = false)
        {
            lock (stateGate)
            {
                if (group.All(command => CanDispatch(engine.GetRoute(command.Route)) &&
                    engine.Dispatchable(command.Id, clock == null ? atUtc : clock(), recordCorrectionCheck))) return true;
                foreach (var command in group) engine.Defer(command.Id);
                return false;
            }
        }

        private string UnsupportedReason(string destination, MirrorCommand[] group)
        {
            try
            {
                foreach (MirrorCommand member in group)
                {
                    string reason;
                    if (member.Action != MirrorAction.Cancel && !broker.Supports(destination, member.Order, out reason))
                        return "Unsupported mirror command. " + reason;
                }
                return null;
            }
            catch (Exception ex) { return "Could not verify mirror command support. " + ex.Message; }
        }

        public int Pump(DateTime atUtc, int maximum = 32)
        {
            MirrorCommand[] commands;
            lock (stateGate)
            {
                engine.Tick(atUtc, permitted, observed);
                commands = engine.Ready(atUtc, maximum, observed == null ? permitted : CanDispatch);
                // A newly prepared command can finish fsync between two ordinary timers.
                // Bound faster callbacks to its first 100 ms, including any group peers.
                NextIntervalMs = engine.Commands.Any(command => {
                    if (command.Taken || command.Failure != null || atUtc < command.AtUtc || (atUtc - command.AtUtc).TotalMilliseconds >= 100) return false;
                    var route = engine.GetRoute(command.Route);
                    return !route.Disabled && !route.Paused && !route.Disconnected && CanDispatch(route);
                }) ? 15 : MirrorEngine.NormalPumpIntervalMs;
                // A full dispatch batch can leave older eligible commands waiting.
                if (maximum > 0 && commands.Length == maximum) NextIntervalMs = 8;
            }
            var consumed = new HashSet<string>();
            int sent = 0;
            foreach (MirrorCommand command in commands)
            {
                if (!consumed.Add(command.Id)) continue;
                string destination;
                lock (stateGate) destination = engine.GetRoute(command.Route).Destination;
                var group = command.Action == MirrorAction.Place && command.PlacementGroup != null ? commands.Where(value =>
                    value.Action == MirrorAction.Place && value.Route == command.Route && value.Order.Trade == command.Order.Trade &&
                    value.Order.Group == command.Order.Group && value.PlacementGroup == command.PlacementGroup).ToArray() : new[] { command };
                foreach (MirrorCommand member in group) consumed.Add(member.Id);
                if (!Revalidate(group, atUtc)) continue;
                string unsupported = UnsupportedReason(destination, group);
                if (unsupported != null)
                {
                    lock (stateGate)
                    {
                        if (Revalidate(group, atUtc)) engine.RejectUnsent(group, unsupported);
                    }
                    continue;
                }
                try
                {
                    // Capability lookup and profile binding can both block in
                    // the native host. Authorize after binding, before the SDK
                    // send, without holding the shared state lock across it.
                    Func<bool> authorize = () => Revalidate(group, atUtc, true);
                    if (group.Length > 1)
                    {
                        string[] ids;
                        if (!broker.TryPlaceOco(destination, group.Select(value => value.Order.Copy()).ToArray(), command.Order.Exit,
                            authorize, out ids)) continue;
                        if (ids == null || ids.Length != group.Length || ids.Any(string.IsNullOrWhiteSpace) || ids.Distinct().Count() != ids.Length)
                            throw new MirrorSubmissionUncertainException("OCO submission returned ambiguous identities. Inspect all legs before recovery.", ids ?? new string[0]);
                        lock (stateGate) for (int index = 0; index < group.Length; ++index) engine.Sent(group[index].Id, ids[index]);
                        sent += group.Length;
                    }
                    else if (command.Action == MirrorAction.Place)
                    {
                        string id;
                        if (!broker.TryPlace(destination, command.Order.Copy(), authorize, out id)) continue;
                        lock (stateGate) engine.Sent(command.Id, id);
                        ++sent;
                    }
                    else if (command.Action == MirrorAction.Cancel)
                    {
                        if (!broker.TryCancel(destination, command.BrokerKey, authorize)) continue;
                        lock (stateGate) engine.Sent(command.Id, command.BrokerKey);
                        ++sent;
                    }
                    else
                    {
                        if (!broker.CanModify(destination, command.BrokerKey, command.Order))
                        {
                            lock (stateGate)
                            {
                                if (Revalidate(group, atUtc)) engine.ReplaceUnsupportedModification(command.Id, atUtc);
                            }
                            continue;
                        }
                        if (!broker.TryModify(destination, command.BrokerKey, command.Order.Copy(), authorize)) continue;
                        lock (stateGate) engine.Sent(command.Id, command.BrokerKey);
                        ++sent;
                    }
                }
                catch (Exception ex)
                {
                    // A failed call can have transmitted some or all of a group.
                    // Keep its durable intents until broker evidence resolves it.
                    var partial = ex as MirrorSubmissionUncertainException;
                    lock (stateGate) foreach (MirrorCommand member in group) engine.Uncertain(member.Id, ex.Message, partial == null ? null : partial.CandidateKeys);
                }
            }
            return sent;
        }
    }
}
