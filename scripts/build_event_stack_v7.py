"""Build a single MC study for the existing v7 Function. No installation or broker access."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

MC = Path(__file__).resolve().parents[1] / "multicharts"
BASE = MC / "signals/event_stack"
SIGNAL = "OFB_EventStack_Signal.cs"
NS = "PowerLanguage.Function.EventStackV7"


def change(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Review the v7 adapter at {before!r}")
    return text.replace(before, after)


def section(text, start, end):
    if text.count(start) != 1:
        raise ValueError(f"Review the shared implementation at {start!r}")
    pos = text.index(start)
    return text[pos:text.index(end, pos)]


def build():
    # Keep the standard signal and order calls intact. Only substitute the adapter
    # and give its observer the same lifetime as the study.
    source = (BASE / SIGNAL).read_text(encoding="utf-8")
    signal = change(source, "private AQMultiAccountRouting multiAccount;", f"private {NS}.Router multiAccount;")
    signal = change(signal, ", IExactInstrumentPrimary", f", {NS}.IExactInstrumentPrimary")
    signal = change(signal, "new AQMultiAccountRouting(this)", f"new {NS}.Router(this)")
    signal = change(signal, "        protected override void StartCalc()", """        protected override void StopCalc()
        {
            try { if (multiAccount != null) multiAccount.Stop(); }
            finally { base.StopCalc(); }
        }

        protected override void StartCalc()""")
    host = (MC / "AQOrderMirrorHost.cs").read_text()
    function = (MC / "AQMultiAccountRouting.cs").read_text()
    guard = (MC / "AQExecutionGuard.cs").read_text()
    execution = (MC / "AQExecutionHost.cs").read_text()
    audit = (MC / "AQSignalAudit.cs").read_text()
    feed = (MC / "AQOrderMirrorFeed.cs").read_text()
    # Only the new primary-only mapping code travels with the study. V7
    # remains responsible for resolving dated futures as before.
    contracts = (MC / "AQOrderMirrorContracts.cs").read_text()
    mapping = (section(contracts, "#if !AQ_ROUTING_TEST", "    public sealed class MirrorContractBinding")
               + section(contracts, "    public static class MirrorSdkContracts", "        internal static bool SameSelectedContract")
               + section(contracts, "        // For primary-only execution", "        // The chart snapshots")
               + "    }\n}\n#endif\n")
    mapping = change(mapping, "namespace PowerLanguage.Function", "namespace " + NS)
    mapping = change(mapping, "public static class MirrorSdkContracts", "internal static class ExactMapping")
    execution = change(execution, "MirrorSdkContracts.ResolveExact(", "ExactMapping.ResolveExact(")
    bridge = (BASE / "EventStackV7.cs.txt").read_text()
    guard = change(guard, "namespace AlphaQuest.Mirroring\n{", "namespace " + NS + "\n{\n    using AlphaQuest.Mirroring;")
    # V7 owns the broker feed. Its pending-event check is internal. Require
    # the exact property and fail closed on unavailability or getter errors.
    execution = change(execution, "observer.Feed.CurrentForReview", "(bool)review.GetValue(observer.Feed, null)")
    execution = change(execution, "            signal = owner;", "            if (owner != signal) throw new InvalidOperationException();")
    execution = change(execution, "MirrorSdkFeed.Outstanding(row.State)", "Outstanding(row.State)")
    execution = execution.replace("MirrorHostRegistration.SourceIdentity(", "SourceIdentity(")
    execution = change(execution, """                if (mirrorRegistration != null && mirrorFault == null)
                    CaptureFault(new InvalidOperationException(guard.Halt));
""", "")
    execution = change(execution, "timer && close && !Preview && router == null", "timer && close && !installed.Active")
    # V7 runs only the primary chart. The wire name is always the native name.
    audit = change(audit, """                item.wire = mirrorDecision ? WireName(handle) : item.name;
                if (mirrorDecision) item.logical = mirrorFrame[item.name].Key;""", "                item.wire = item.name;")

    def local(text):
        return change(change(text, "namespace PowerLanguage.Function", "namespace " + NS),
                      "public partial class AQMultiAccountRouting", "public sealed partial class Router")

    common = [
        section(host, "        partial void AuditBegin();", "        private readonly Dictionary<string, MirrorOrder> mirrorFrame"),
        section(host, "        private static bool InputBoolean(", "        private string Instance()"),
        section(host, "        private static string InputString(", "        internal static string ReadMirrorIdentity("),
        section(host, "        private T Definition<T>(", "        public IOrderMarket MirrorMarketNextBar("),
        section(host, "        public bool ExecutionEntryAllowed", "        public bool ServiceMirror("),
        section(host, "        internal static MirrorSourceIdentity SourceIdentity(MirrorSdkOrder order)", "        private static void BindObservedSource("),
        section(feed, "        internal static bool Outstanding(ETM_OrderState value)", "\n        }") + "\n        }\n",
    ]
    identity = section(function, "    internal static class FollowerSelection", "        public static FollowerRoute[] ConnectedAccounts")
    support = ("namespace " + NS + "\n{\n    using PowerLanguage.Strategy;\n    using AlphaQuest.Mirroring;\n"
               "    using ATCenterProxy.interop;\n    using System.Reflection;\n"
               "    public sealed partial class Router\n    {\n" + "".join(common) + "    }\n" + identity + "    }\n}\n")
    return "\n".join([signal, bridge, support, guard, mapping, local(execution), local(audit)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=False)
    output = args.destination / SIGNAL
    output.write_text(build(), encoding="utf-8")
    manifest = dict(router="AQOrderMirrorRuntime_27c1c6c8e0dc", single_account=True,
                    source_sha256=sha256((BASE / SIGNAL).read_bytes()).hexdigest(),
                    study_sha256=sha256(output.read_bytes()).hexdigest())
    (args.destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(output)


if __name__ == "__main__":
    main()
