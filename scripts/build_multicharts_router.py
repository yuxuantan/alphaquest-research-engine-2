"""Bundle the routing Function, read-only probe or guarded paper qualification transmitter."""

import argparse
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCES = [
    "AQMultiAccountRouting.cs",
    "AQOrderMirrorCore.cs",
    "AQOrderMirrorPump.cs",
    "AQOrderMirrorJournal.cs", "AQOrderMirrorHistory.cs",
    "AQOrderMirrorBinary.cs",
    "AQOrderMirrorDispatch.cs",
    "AQOrderMirrorAttribution.cs",
    "AQOrderMirrorHost.cs",
    "AQExecutionGuard.cs",
    "AQExecutionHost.cs",
    "AQSignalAudit.cs",
    "AQOrderMirrorFeed.cs",
    "AQOrderMirrorSdk.cs",
    "AQOrderMirrorContracts.cs",
    "AQOrderMirrorSettings.cs",
]
PROBE_SOURCES = [
    "AQOrderMirrorCore.cs", "AQOrderMirrorJournal.cs", "AQOrderMirrorHistory.cs", "AQOrderMirrorBinary.cs", "AQOrderMirrorAttribution.cs", "AQOrderMirrorContracts.cs", "AQOrderMirrorFeed.cs",
    "AQMirrorAttributionProbe.cs",
]
SDK_DRIVER_SOURCES = [
    "AQOrderMirrorCore.cs", "AQOrderMirrorJournal.cs", "AQOrderMirrorHistory.cs", "AQOrderMirrorBinary.cs", "AQOrderMirrorDispatch.cs",
    "AQOrderMirrorAttribution.cs", "AQOrderMirrorContracts.cs", "AQOrderMirrorSdk.cs", "AQOrderMirrorFeed.cs",
    "AQMirrorQualificationSdkDriver.cs",
]


def insert_once(source, marker, replacement):
    if source.count(marker) != 1:
        raise ValueError(f"Cannot locate unique paper timing boundary {marker!r}")
    return source.replace(marker, replacement)


def withhold_qualification_target(code, instance):
    """Simulate one missed follower target before any broker command is prepared."""
    placement = "if (PlacementBlocked(route, ticket)) continue;\n                        Prepare(route, ticket, MirrorAction.Place, effective, false, atUtc);"
    code = insert_once(code, placement, placement.replace(
        "Prepare(route, ticket", "if (WithholdQualificationTarget(route, ticket, trade, effective, atUtc)) continue;"
        "\n                        Prepare(route, ticket"))
    marker = "        private void Correct(MirrorRoute route, MirrorTrade trade, DateTime atUtc)"
    helper = r'''        private string heldQualificationTarget;

        private static bool IsQualificationTargetToHold(string sourceInstance, string destination,
            MirrorSourceContext source, MirrorOrder order, int followerNet)
        {
            return sourceInstance == "@INSTANCE@" && destination == "AQ Mirror Qualification|AQ QUAL FOLLOWER A" &&
                source != null && source.Contract != null && source.Profile == "AQ Mirror Qualification" && source.Account == "AQ QUAL LEADER" &&
                source.Contract.Symbol == "MNQZ6" && order.Instance == sourceInstance && order.Contract == source.Contract.Key &&
                order.Trade == "1" && order.Exit && order.Side == -1 && order.Quantity == 1 && order.Kind == MirrorKind.Limit &&
                (order.NativeKind == MirrorNativeKind.ProfitTarget || !order.NativeKind.HasValue && order.BaseName == "Long TP") && followerNet == 1;
        }

        private bool WithholdQualificationTarget(MirrorRoute route, MirrorTicket ticket, MirrorTrade trade,
            MirrorOrder order, DateTime atUtc)
        {
            if (!IsQualificationTargetToHold(route.Instance, route.Destination, route.SourceContext, order, trade.FollowerNet))
                return false;
            if (heldQualificationTarget == null)
            {
                const string directory = @"C:\ProgramData\AlphaQuest\MirrorQualification\withheld-targets";
                System.IO.Directory.CreateDirectory(directory);
                string path = System.IO.Path.Combine(directory, "@INSTANCE@.tsv");
                using (var file = new System.IO.FileStream(path, System.IO.FileMode.CreateNew, System.IO.FileAccess.Write, System.IO.FileShare.Read))
                using (var receipt = new System.IO.StreamWriter(file))
                    receipt.WriteLine(string.Join("\t", atUtc.ToString("o"), route.Key, order.Key, ticket.LeaderKey,
                        ticket.LeaderFilled.ToString(System.Globalization.CultureInfo.InvariantCulture),
                        order.LimitTicks.ToString(System.Globalization.CultureInfo.InvariantCulture)));
                heldQualificationTarget = order.Key;
            }
            if (heldQualificationTarget != order.Key)
                throw new InvalidOperationException("The paper qualification can withhold only one mapped target.");
            return true;
        }

'''.replace("@INSTANCE@", instance)
    return insert_once(code, marker, helper + marker)


def instrument_paper_host(code):
    phase = "AlphaQuest.Qualification.QualificationPhaseTiming"
    field = "private bool qualificationAccountPending = true;"
    code = insert_once(code, field, f"public {phase} PhaseTiming {{ get; set; }}\n        " + field)
    markers = [
        ("Scope", "verified = qualificationScope.Check(owner, destinations, out checkedProfile, out checkedAccount);"),
        ("Selection", "if (FollowerSelection.TryRead(owner.PersistData, out selected)) destinations = selected;"),
        ("Registration", "mirrorCaptureReady = mirrorFault == null;"),
        ("Schedule", "owner.ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(mirrorRegistration == null ? MirrorEngine.NormalPumpIntervalMs : mirrorRegistration.PumpIntervalMs));"),
        ("BeginDecision", "if (mirrorDecision) mirrorEpisode = mirrorRegistration.CurrentEpisode;"),
        ("Commit", "catch (Exception ex) { CaptureFault(ex); return; }\n            previousFrame.Clear();"),
        ("RestoreNative", "else previousNative.Clear();\n        }"),
    ]
    for name, marker in markers:
        mark = f"if (PhaseTiming != null) PhaseTiming.Mark({phase}.Phase.{name});"
        if name == "RestoreNative":
            replacement = marker.replace("\n        }", "\n            " + mark + "\n        }")
        elif name == "Commit":
            replacement = marker.replace("previousFrame.Clear();", mark + "\n            previousFrame.Clear();")
        else:
            replacement = marker + "\n            " + mark
        code = insert_once(code, marker, replacement)
    return code


def timed_paper_signal(code, phases=False):
    calc = "protected override void CalcBar()"
    stop = "protected override void StopCalc()\n        {"
    decision = "using (var mirrorDecision = multiAccount.BeginMirrorDecision())"
    if code.count(calc) != 1 or code.count(stop) > 1 or code.count(decision) != 1:
        raise ValueError("Cannot identify the paper study callbacks")
    code = code.replace(decision, "measuredBarDecision = true;\n            " + decision)
    capture = r"""
        [Input] public bool QualificationMeasureCallbacks { get; set; }
        private bool measuredBarDecision;
        private AlphaQuest.Qualification.QualificationCallbackTiming callbackTiming;
        private void SaveCallbackTiming()
        {
            if (callbackTiming == null) return;
            try { callbackTiming.Save(@"C:\ProgramData\AlphaQuest\MirrorQualification\callback-timing",
                GetType().Name, MultiAccountInstanceId); }
            catch (System.IO.IOException ex) { Output.WriteLine("Paper callback measurement failed: " + ex.Message); }
            catch (System.UnauthorizedAccessException ex) { Output.WriteLine("Paper callback measurement failed: " + ex.Message); }
            finally { callbackTiming = null; }
        }
        protected override void CalcBar()
        {
            // A synchronous nested host callback must not replace its caller's
            // decision marker, including callbacks excluded from measurement.
            bool previousDecision = measuredBarDecision;
            measuredBarDecision = false;
            try { MeasurePaperCallback(); }
            finally { measuredBarDecision = previousDecision; }
        }
        private void MeasurePaperCallback()
        {
            if (!QualificationMeasureCallbacks || !Environment.IsAutoTradingMode)
            { CalculatePaperBar(); return; }
            var reason = Environment.CalcReason;
            bool timer = reason == CalculationReason.Timer;
            if (!timer && (reason != CalculationReason.Default || !Environment.IsRealTimeCalc))
            { CalculatePaperBar(); return; }
            if (callbackTiming == null) callbackTiming = new AlphaQuest.Qualification.QualificationCallbackTiming();
            long barTicks = Bars.Time[0].Ticks;
            int bar = Bars.CurrentBar, status = (int)Bars.Status;
            long start = System.Diagnostics.Stopwatch.GetTimestamp();
            try { CalculatePaperBar(); }
            finally { callbackTiming.Add(barTicks, bar, status, timer, System.Diagnostics.Stopwatch.GetTimestamp() - start, measuredBarDecision); }
        }
        private void CalculatePaperBar()"""
    if phases:
        phase = "AlphaQuest.Qualification.QualificationPhaseTiming"
        capture = insert_once(capture, "try { CalculatePaperBar(); }", f"""if (multiAccount.PhaseTiming == null) multiAccount.PhaseTiming = new {phase}();
            multiAccount.PhaseTiming.Begin(start);
            try {{ CalculatePaperBar(); }}""")
        capture = insert_once(capture, "callbackTiming.Add(barTicks, bar, status, timer, System.Diagnostics.Stopwatch.GetTimestamp() - start, measuredBarDecision);", """long duration = System.Diagnostics.Stopwatch.GetTimestamp() - start;
                multiAccount.PhaseTiming.Finish(barTicks, bar, status, timer, duration, measuredBarDecision);
                callbackTiming.Add(barTicks, bar, status, timer, duration, measuredBarDecision);""")
        capture = insert_once(capture, "GetType().Name, MultiAccountInstanceId); }", r'''GetType().Name, MultiAccountInstanceId);
                if (multiAccount.PhaseTiming != null)
                    multiAccount.PhaseTiming.Save(@"C:\ProgramData\AlphaQuest\MirrorQualification\callback-phases", GetType().Name, MultiAccountInstanceId); }''')
        for name, statement, before in (("Service", "if (multiAccount.ServiceMirror(this, MultiAccountFollowers)) return;", False),
                                        ("Strategy", "mirrorDecision.Complete();", True)):
            mark = f"if (multiAccount.PhaseTiming != null) multiAccount.PhaseTiming.Mark({phase}.Phase.{name});"
            code = insert_once(code, statement, (mark + "\n                " + statement) if before else (statement + "\n            " + mark))
    if stop in code:
        code = code.replace(stop, stop + "\n            SaveCallbackTiming();")
    else:
        capture = "protected override void StopCalc() { try { SaveCallbackTiming(); } finally { base.StopCalc(); } }\n" + capture
    return code.replace(calc, capture)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--qualification-probe", action="store_true",
                        help="Build a separately named read-only Indicator with isolated support namespaces")
    parser.add_argument("--qualification-sdk-driver", action="store_true",
                        help="Build a guarded transmitter restricted to the dedicated paper follower accounts")
    parser.add_argument("--qualification-router", action="store_true",
                        help="Build an isolated paper-only routing Function plus five renamed signal copies")
    parser.add_argument("--shared-runtime", action="store_true",
                        help="Emit a thin Function wrapper and a shared runtime library source")
    parser.add_argument("--qualification-phase-timing", action="store_true",
                        help="Build a diagnostic paper router with per-decision phase timing; use a separate output directory")
    parser.add_argument("--qualification-withhold-target-instance", metavar="STRATEGY_ID",
                        help="Withhold one native or named Long TP target from paper follower A for this pinned qualification strategy")
    args = parser.parse_args()
    held_target = args.qualification_withhold_target_instance
    if held_target is not None and (not args.qualification_router or
                                   not re.fullmatch(r"[0-9a-f]{32}", held_target) or not int(held_target, 16)):
        parser.error("Withholding a target requires the isolated paper router and a nonzero lowercase 32-digit strategy ID")
    if args.qualification_phase_timing and not args.qualification_router:
        parser.error("Phase timing requires the isolated paper router")
    if args.qualification_phase_timing:
        SOURCES.append("AQMirrorQualificationPhases.cs")
    if args.shared_runtime and (args.qualification_probe or args.qualification_sdk_driver):
        parser.error("Shared runtime packaging applies to the router Function")
    if sum((args.qualification_probe, args.qualification_sdk_driver, args.qualification_router)) > 1:
        parser.error("Choose one qualification bundle kind")
    if args.qualification_router:
        SOURCES.append("AQMirrorQualificationScope.cs")
        targets = [args.output, args.output.with_suffix(".manifest.json")]
        targets.append(args.output.parent / "AQMirrorQualificationRoutingSource.cs")
        targets.append(args.output.parent / "AQMirrorQualificationMonitor.cs")
        targets += [args.output.parent / ("AQQual_" + signal.stem.removeprefix("OFB_") + ".cs")
                    for signal in (ROOT / "multicharts/signals").glob("*/*.cs")]
        if any(target.exists() for target in targets):
            raise FileExistsError("Qualification package artifacts already exist; choose a new output directory.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    kind = "qualification-router" if args.qualification_router else "qualification-sdk-driver" if args.qualification_sdk_driver else "qualification-probe" if args.qualification_probe else "router-function"
    manifest = {"format": 1, "kind": kind, "sources": {}}
    parts = ["// Generated by scripts/build_multicharts_router.py\n"]
    if args.qualification_router:
        parts.append("using PowerLanguage;\n")
    for name in SDK_DRIVER_SOURCES if args.qualification_sdk_driver else PROBE_SOURCES if args.qualification_probe else SOURCES:
        path = ROOT / "multicharts" / name
        source = path.read_bytes()
        manifest["sources"][str(path.relative_to(ROOT))] = hashlib.sha256(source).hexdigest()
        parts.append(f'\n#line 1 "{name}"\n')
        # Match the multiline insertion points on CRLF checkouts too. The
        # manifest above still records the original source bytes.
        code = source.decode("utf-8").replace("\r\n", "\n")
        if args.qualification_probe:
            code = code.replace("AlphaQuest.Mirroring", "AlphaQuest.Qualification.Mirroring")
            code = code.replace("PowerLanguage.Function", "AlphaQuest.Qualification")
            code = code.replace("AQMirrorAttributionProbe", "AQMirrorQualificationProbe")
        elif args.qualification_sdk_driver:
            code = code.replace("AlphaQuest.Mirroring", "AlphaQuest.SdkQualification.Mirroring")
            code = code.replace("PowerLanguage.Function", "AlphaQuest.SdkQualification")
        elif args.qualification_router:
            code = code.replace("AlphaQuest.Mirroring", "AlphaQuest.RoutingQualification.Mirroring")
            code = code.replace("namespace PowerLanguage.Function", "namespace AlphaQuest.RoutingQualification")
            code = code.replace(": FunctionSimple<int>", ": PowerLanguage.Function.FunctionSimple<int>")
            code = code.replace('"AlphaQuest", "Mirroring"', '"AlphaQuest", "MirrorRoutingQualification"')
            if name == "AQOrderMirrorHost.cs":
                diagnostic = 'if (firstFault) signal.Output.WriteLine("Mirror capture paused. {0}", error.Message);'
                if code.count(diagnostic) != 1:
                    raise RuntimeError("Qualification fault capture insertion point changed")
                code = code.replace(diagnostic, diagnostic + '\n            if (firstFault) { string folder = @"C:\\ProgramData\\AlphaQuest\\MirrorQualification\\routing-faults"; System.IO.Directory.CreateDirectory(folder); System.IO.File.WriteAllText(System.IO.Path.Combine(folder, DateTime.UtcNow.ToString("yyyyMMdd-HHmmss") + "-" + Guid.NewGuid().ToString("N") + ".txt"), error.ToString()); }')
                switch = "private bool TransmissionEnabled { get { return TransmissionQualified && AQMultiAccountRouting.TransmissionRequested(owner); } }"
                if code.count(switch) != 1:
                    raise RuntimeError("Qualification transmission switch insertion point changed")
                code = code.replace(switch, """internal volatile bool QualificationAccountPending;
        private bool TransmissionEnabled { get { var setting = owner.GetType().GetProperty("QualificationTransmit"); return !QualificationAccountPending && setting != null && (bool)setting.GetValue(owner, null); } }""")
                marker = "private bool ServiceRouting(SignalObject owner, string destinations)\n        {"
                if code.count(marker) != 1:
                    raise RuntimeError("Qualification service guard insertion point changed")
                code = code.replace(marker, """private readonly QualificationRoutingScope qualificationScope = new QualificationRoutingScope();
        private bool qualificationAccountPending = true;
        """ + marker + """
            string checkedProfile, checkedAccount;
            bool? verified;
            try
            {
                if (!Preview) throw new InvalidOperationException("Qualification requires the isolated strategy-scoped router.");
                verified = qualificationScope.Check(owner, destinations, out checkedProfile, out checkedAccount);
            }
            catch (Exception error)
            {
                qualificationAccountPending = true;
                if (mirrorRegistration != null)
                {
                    mirrorRegistration.QualificationAccountPending = true;
                    mirrorRegistration.CaptureFault("Paper source scope failed: " + error.Message);
                }
                throw;
            }
            if (verified.HasValue)
            {
                bool lostIdentity = !verified.Value && !qualificationAccountPending;
                qualificationAccountPending = !verified.Value;
                if (mirrorRegistration != null)
                {
                    mirrorRegistration.QualificationAccountPending = qualificationAccountPending;
                    if (lostIdentity) mirrorRegistration.CaptureFault("Paper source identity unavailable; reconcile this strategy before resuming.");
                }
            }
            if (qualificationAccountPending && owner.Environment.IsAutoTradingMode && owner.Environment.IsRealTimeCalc)
            {
                mirrorCaptureReady = false;
                mirrorIdentityReady = false;
                // An ordinary callback with a missing identity cannot validate an
                // active registration. The elected timer can still observe orders.
                if (mirrorRegistration != null && owner.Environment.CalcReason == CalculationReason.Timer)
                    mirrorRegistration.Pump();
                owner.ExecControl.RecalcLastBarAfter(TimeSpan.FromMilliseconds(MirrorEngine.NormalPumpIntervalMs));
                return true;
            }""")
                for field in ("Profile", "Account"):
                    read = "mirrorPrimary" + field + ' = owner.' + field + ' ?? "";'
                    if code.count(read) != 1:
                        raise RuntimeError("Qualification primary identity sample point changed")
                    code = code.replace(read, "mirrorPrimary" + field + " = verified.HasValue ? checked" + field +
                                        " : (owner." + field + ' ?? "");')
                for call in ("TryAuthor(order, quantity, null);", "TryAuthor(order, quantity, price);", "TryAuthor(order, quantity, stopPrice, limitPrice);"):
                    if code.count(call) != 1:
                        raise RuntimeError("Qualification quantity guard insertion point changed")
                    code = code.replace(call, "QualificationRoutingScope.Quantity(signal, quantity); " + call)
        if args.qualification_phase_timing and name == "AQOrderMirrorHost.cs":
            code = instrument_paper_host(code)
        if held_target is not None and name == "AQOrderMirrorCore.cs":
            code = withhold_qualification_target(code, held_target)
        parts.append(code)
        parts.append("\n")
    if args.qualification_router:
        qualification_wrapper = """namespace PowerLanguage.Function
{
    public sealed class AQMirrorQualificationRouting : AlphaQuest.RoutingQualification.AQMultiAccountRouting
    { public AQMirrorQualificationRouting(PowerLanguage.CStudyControl master) : base(master) { } }
}
"""
        if not args.shared_runtime:
            parts.append(qualification_wrapper)
        parts.append(r'''
namespace AlphaQuest.RoutingQualification
{
    using System;
    using System.Linq;
    using PowerLanguage.Strategy;
    using ATCenterProxy.interop;
    internal sealed class QualificationRoutingScope
    {
        private string validatedAccount, validatedWorkspaceSelection, validatedInput;

        internal bool? Check(SignalObject owner, string destinations, out string sourceProfile, out string sourceAccount)
        {
            sourceProfile = sourceAccount = null;
            // Native signal identity strings are not reliable on this host's
            // Timer callbacks. No registration is admitted there; validate the
            // actual primary on its ordinary source calculation instead.
            if (owner.Environment.CalcReason == PowerLanguage.CalculationReason.Timer) return null;
            if (owner.Environment.CalcReason == PowerLanguage.CalculationReason.LeftMouseClick ||
                owner.Environment.CalcReason == PowerLanguage.CalculationReason.RightMouseClick) return null;
            // MultiCharts can set Auto Trading before replaying historical
            // bars, while Account is still unset. Admit only a live callback.
            if (!owner.Environment.IsAutoTradingMode || !owner.Environment.IsRealTimeCalc) return null;
            var profile = owner.TradeManager.TradingProfiles.SingleOrDefault(value => value.Name == "AQ Mirror Qualification");
            // Read each native property used by the scope checks once.
            sourceProfile = owner.Profile; sourceAccount = owner.Account;
            string plugin = profile == null ? "missing" : profile.PluginName;
            var connection = profile == null ? (ETM_ConnectionChanged?)null : profile.ConnectionState;
            bool confirmation = owner.Environment.OrderConfirmationRequired;
            var application = owner.Environment.ApplicationCode;
            string root = owner.Bars.Info.ASymbolInfo2.SymbolRoot;
            bool listed = sourceProfile == "AQ Mirror Qualification";
            if (!listed)
            {
                string observedProfile = sourceProfile;
                listed = owner.TradeManager.TradingProfiles.Any(value => value.Name == observedProfile);
            }
            if (application == PowerLanguage.EApplicationCode.Charting && root == "MNQ" &&
                AlphaQuest.Qualification.QualificationRoutingAccounts.AwaitingPrimary(sourceProfile, sourceAccount, plugin,
                    connection == ETM_ConnectionChanged.eTM_CC_Connected, confirmation, listed)) return false;
            if (!AlphaQuest.Qualification.QualificationRoutingAccounts.SourceAllowed(sourceProfile, sourceAccount, plugin,
                    connection == ETM_ConnectionChanged.eTM_CC_Connected, confirmation) ||
                application != PowerLanguage.EApplicationCode.Charting || root != "MNQ")
            {
                // The broker account list is diagnostic context, so only read it on rejection.
                var accounts = profile == null ? null : profile.Accounts;
                string detail = "Qualification routing scope mismatch: profile=" + sourceProfile + ";account=" + sourceAccount + ";plugin=" + plugin +
                    ";connected=" + connection + ";confirmation=" + confirmation + ";application=" + application + ";root=" + root +
                    ";accounts=[" + (accounts == null ? "" : string.Join(",", accounts)) + "];reason=" + owner.Environment.CalcReason +
                    ";realtime=" + owner.Environment.IsRealTimeCalc + ";thread=" + System.Threading.Thread.CurrentThread.ManagedThreadId;
                string directory = @"C:\ProgramData\AlphaQuest\MirrorQualification\routing-faults";
                System.IO.Directory.CreateDirectory(directory);
                if (System.IO.Directory.GetFiles(directory, "qualification-scope-*.txt").Length < 32)
                    System.IO.File.WriteAllText(System.IO.Path.Combine(directory, "qualification-scope-" + DateTime.UtcNow.ToString("yyyyMMdd-HHmmss") + "-" + Guid.NewGuid().ToString("N") + ".txt"), detail);
                throw new InvalidOperationException(detail);
            }
            ValidateFollowers(sourceAccount, owner.PersistData, destinations);
            return true;
        }

        internal void ValidateFollowers(string sourceAccount, string workspaceSelection, string input)
        {
            // Cache only the deterministic selection check. Every ordinary
            // callback still samples and validates the native source above.
            if (validatedAccount != null && validatedAccount == sourceAccount &&
                validatedWorkspaceSelection == workspaceSelection && validatedInput == input) return;
            string saved;
            string destinations = FollowerSelection.TryRead(workspaceSelection, out saved) ? saved : input;
            foreach (var route in FollowerRoute.Parse(destinations, sourceAccount))
                if (!AlphaQuest.Qualification.QualificationRoutingAccounts.FollowerAllowed(sourceAccount, route.Profile, route.Account, route.BrokerSymbol))
                    throw new InvalidOperationException("Qualification followers must be the two dedicated paper accounts without symbol overrides.");
            validatedAccount = sourceAccount;
            validatedWorkspaceSelection = workspaceSelection;
            validatedInput = input;
        }
        internal static void Quantity(SignalObject owner, int quantity)
        {
            if (owner.Environment.IsAutoTradingMode && (quantity < 1 || quantity > 4))
                throw new InvalidOperationException("Qualification primary orders are capped at four contracts.");
        }
    }
}
''')
        manifest["qualification_constraints"] = {
            "profile": "AQ Mirror Qualification", "plugin": "Paper Trader", "leader": "AQ QUAL LEADER",
            "permitted_primaries": ["AQ QUAL LEADER", "AQ QUAL FOLLOWER B"],
            "secondary_primary_followers": ["AQ QUAL FOLLOWER A"],
            "followers": ["AQ QUAL FOLLOWER A", "AQ QUAL FOLLOWER B"], "maximum_primary_order_quantity": 4,
            "transmission": "explicit QualificationTransmit input; dedicated Paper Trader scope enforced; legacy fallback disabled", "journal_directory": "AlphaQuest/MirrorRoutingQualification",
        }
        if held_target is not None:
            manifest["qualification_constraints"]["withheld_native_target"] = {
                "instance": held_target, "account": "AQ QUAL FOLLOWER A", "contract": "MNQZ6",
                "receipt_directory": "C:/ProgramData/AlphaQuest/MirrorQualification/withheld-targets",
            }
            manifest["qualification_constraints"]["withheld_named_target"] = {
                "instance": held_target, "account": "AQ QUAL FOLLOWER A", "contract": "MNQZ6", "name": "Long TP",
                "receipt_directory": "C:/ProgramData/AlphaQuest/MirrorQualification/withheld-targets",
            }
        manifest["signal_copies"] = {}
        source_driver = ROOT / "multicharts/AQMirrorQualificationRoutingSource.cs"
        source_copy = args.output.parent / source_driver.name
        source_copy.write_bytes(source_driver.read_bytes())
        manifest["qualification_source"] = {"source": str(source_driver.relative_to(ROOT)),
                                             "sha256": hashlib.sha256(source_copy.read_bytes()).hexdigest()}
        monitor = ROOT / "multicharts/AQOrderMirrorMonitor.cs"
        code = monitor.read_text().replace("AQOrderMirrorMonitor", "AQMirrorQualificationMonitor")
        code = code.replace("AQMultiAccountRouting", "AQMirrorQualificationRouting")
        monitor_copy = args.output.parent / "AQMirrorQualificationMonitor.cs"
        monitor_copy.write_text(code)
        manifest["qualification_monitor"] = {"source": str(monitor.relative_to(ROOT)),
                                               "sha256": hashlib.sha256(monitor.read_bytes()).hexdigest()}
        for signal in sorted((ROOT / "multicharts/signals").glob("*/*.cs")):
            original = signal.read_bytes()
            renamed = "AQQual_" + signal.stem.removeprefix("OFB_")
            code = original.decode("utf-8").replace("\r\n", "\n").replace(signal.stem, renamed)
            # The native editor can compile existing and qualification signals
            # into one assembly. Isolate their file-local support namespaces too.
            for namespace in ("AlphaQuest.MarketCalendars", "AlphaQuest.Twin"):
                code = code.replace(namespace, namespace.replace("AlphaQuest.", "AlphaQuest.RoutingQualification."))
            preview_input = "[Input] public bool MultiAccountMirrorPreview { get; set; }"
            if code.count(preview_input) != 1:
                raise RuntimeError("Qualification signal transmission input insertion point changed: " + signal.name)
            code = code.replace(preview_input, "[Input] public bool QualificationTransmit { get; set; }\n        " + preview_input)
            code = re.sub(r"\bAQMultiAccountRouting\b", "AQMirrorQualificationRouting", code)
            for helper in ("AccountBracket", "AccountEntry"):
                code = re.sub(r"\b" + helper + r"\b", "AlphaQuest.RoutingQualification." + helper, code)
            code = code.replace("MultiAccountFollowers = string.Empty;",
                                'MultiAccountFollowers = "AQ Mirror Qualification|AQ QUAL FOLLOWER A;AQ Mirror Qualification|AQ QUAL FOLLOWER B";\n            MultiAccountMirrorPreview = true;')
            code = timed_paper_signal(code, args.qualification_phase_timing)
            target = args.output.parent / (renamed + ".cs")
            if target.exists():
                raise FileExistsError(target)
            target.write_text("// Generated isolated paper qualification copy; production strategy logic follows.\n" + code,
                              encoding="utf-8")
            manifest["signal_copies"][target.name] = {
                "source": str(signal.relative_to(ROOT)), "source_sha256": hashlib.sha256(original).hexdigest(),
                "copy_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            }
    package = "".join(parts)
    if args.shared_runtime:
        runtime_name = "AQMirrorQualificationRuntime" if args.qualification_router else "AQOrderMirrorRuntime"
        runtime_source = args.output.parent / (runtime_name + ".cs")
        if runtime_source.exists() or args.output.exists():
            raise FileExistsError("Choose a new shared-runtime package directory")
        if args.qualification_router:
            wrapper = qualification_wrapper
        else:
            package = re.sub(r"\bAQMultiAccountRouting\b", "AQRoutingRuntime", package)
            wrapper = """using PowerLanguage;
namespace PowerLanguage.Function
{
    public sealed class AQMultiAccountRouting : AQRoutingRuntime
    { public AQMultiAccountRouting(CStudyControl master) : base(master) { } }
}
"""
        runtime_source.write_text(package, encoding="utf-8")
        runtime_hash = hashlib.sha256(runtime_source.read_bytes()).hexdigest()
        manifest["shared_runtime"] = {"source": runtime_source.name, "source_sha256": runtime_hash,
                                      "dll": runtime_name + "_" + runtime_hash[:12] + ".dll"}
        package = wrapper
    args.output.write_text(package, encoding="utf-8")
    manifest["bundle_sha256"] = hashlib.sha256(args.output.read_bytes()).hexdigest()
    args.output.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(args.output)


if __name__ == "__main__":
    main()
