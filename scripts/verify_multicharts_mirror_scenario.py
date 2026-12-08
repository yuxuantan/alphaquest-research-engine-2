"""Verify dedicated Paper Trader captures against predeclared scenarios."""

import argparse
import base64
import hashlib
import hmac
import json
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path, PureWindowsPath
from zoneinfo import ZoneInfo

from read_multicharts_capture import records as attribution_records


WORKING_ORDER_STATES = frozenset(("eTM_OS_Submitted", "eTM_OS_PartiallyFilled"))
ACCEPTED_ORDER_STATES = WORKING_ORDER_STATES | {"eTM_OS_Filled"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text())


def saved_chart_sections(data):
    # The installed MC 17 writer stores study IDs with a control-character
    # prefix and the plugin's default order account as UTF-16LE hex bytes.
    sections = {}
    for match in re.finditer(rb"^\[([^\]\r\n]+)\]\r?\n((?:(?!^\[)[\s\S])*)", data, re.M):
        key = match[1].decode("latin-1")
        require(key not in sections, "Duplicate workspace section")
        sections[key] = match[2]

    def field(section, name):
        values = re.findall(rb"^\s*" + re.escape(name.encode("ascii")) + rb" = '([^'\r\n]*)'\r?$", sections[section], re.M)
        require(len(values) == 1, f"Missing or ambiguous workspace value: {section} {name}")
        return values[0].decode("latin-1")

    at_sections = [key for key in sections if key.endswith(r"\Strategy\StrategyATPersistHelper")]
    require(at_sections and all(field(key, flag) == "False" for key in at_sections for flag in ("ATOn", "NeedActivateAT")),
            "Saved paper workspace contains a chart prepared to trade on reopen")
    return sections, field, at_sections


def saved_primary(sections, field, strategy, profile):
    proxy, = [key for key in sections if key.startswith(strategy + r"\MCBroker\MCBrokerObject\PluginsProxies" + "\\") and
              re.search(r"\\MCPluginProxiesCollection\\Item_\d+$", key) and field(key, "Name") == profile]
    setting = sections[proxy + r"\Proxy\MCPluginProxy\AdditionalInfo"]
    block, = re.findall(rb"PluginData = \{([0-9A-Fa-f\s]+)\}", setting)
    return bytes.fromhex(block.decode("ascii")).decode("utf-16-le")


def verify_saved_workspace(directory, workspace, *, qualification_transmit=True):
    case = read(directory / "expected-native-lifecycle.json")
    manifest = read(Path(case["workspace_manifest"]))
    data = workspace.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    require(digest == manifest["clone_sha256"], "Saved workspace differs from the declared paper copy")
    sections, field, at_sections = saved_chart_sections(data)
    profile, study = case["profile"], case["study"]
    sizing = {"AQQual_RelStrength_Signal": {"NumContracts": "1"},
              "AQQual_OvernightBiasORB_Signal": {"NumContracts": "1"},
              "AQQual_Noise_Signal": {"ContractsPerTrade": "1"},
              "AQQual_TwinContinuation_Signal": {"Qty": "1"},
              "AQQual_VwapPullbackADX_Signal": {"UseVolSizing": "False", "PositionSize": "1"}}
    require(profile == "AQ Mirror Qualification" and study in sizing, "Unexpected qualification profile or study")
    at, = [key for key in at_sections if field(key, "StrategyName") == study]
    require(field(at, "Profile") == profile, "Strategy Auto Trading profile differs from declaration")
    require(field(at, "SymbolName").split(" - ", 1)[0] == case["contract"], "Saved primary chart contract differs")
    require(re.fullmatch(r"[0-9a-f]{32}", case["instance"]) and int(case["instance"], 16) != 0, "Invalid pinned strategy instance")
    strategy = at.rsplit("\\", 1)[0]
    settings = strategy + r"\MCBroker\MCBrokerObject\TradingSettings\TradingSettingsCache"
    require(all(field(settings, key) == profile for key in ("OriginalSystemName", "SystemName")),
            "Saved strategy execution profile differs from Auto Trading profile")
    chart, = [key for key in sections if re.fullmatch(re.escape(strategy) + r"\\SignalObject_\d+", key)
              and field(key, "IdName") == "\x07s_" + study]
    enabled = [key for key in sections if re.fullmatch(re.escape(strategy) + r"\\SignalObject_\d+", key)
               and field(key, "Status") == "1"]
    require(enabled == [chart], "Target chart must have exactly the declared qualification signal enabled")
    primary = saved_primary(sections, field, strategy, profile)
    accounts = {"AQ QUAL LEADER", "AQ QUAL FOLLOWER A", "AQ QUAL FOLLOWER B"}
    followers = case["followers"]
    require(primary == case["primary"] and primary in accounts and followers and
            len(set(followers)) == len(followers) and set(followers) <= accounts - {primary}, "Unexpected default order account or follower")
    inputs = chart + r"\SignalHelper\InputHelper\Input_"
    expected = {"MultiAccountInstanceId": case["instance"], "MultiAccountMirrorPreview": "True",
                "QualificationTransmit": str(qualification_transmit),
                "MultiAccountFollowers": ";".join(profile + "|" + name for name in followers),
                **sizing[study]}
    clocks = {
        "AQQual_RelStrength_Signal": (("DecideHHMM", "decision_central"), ("FlatHHMM", "flat_central")),
        "AQQual_VwapPullbackADX_Signal": (("EntryStartTime", "decision_central"), ("EntryEndTime", "entry_end_central"),
                                          ("EODFlatTime", "flat_central")),
        "AQQual_Noise_Signal": (("FirstEvalTime", "decision_central"), ("LastEntryTime", "entry_end_central"),
                                ("FlatSignalTime", "flat_central")),
        "AQQual_OvernightBiasORB_Signal": (("OREnd", "decision_central"), ("LastEntry", "entry_end_central"),
                                           ("FlatTime", "flat_central")),
    }
    for field_name, clock in clocks.get(study, ()):
        if clock in case:
            expected[field_name] = str(int(case[clock].replace(":", "")))
    if study == "AQQual_TwinContinuation_Signal" and "signals" in manifest:
        row, = [v for v in manifest["signals"].values() if v["study"] == study]
        shift = int(field(inputs + "ClockShift", "Value"))
        require(shift == row["inputs"]["ClockShift"], "Twin clock shift differs from the declaration")
        def chart_minutes(name):
            raw = int(field(inputs + name, "Value"))
            require(raw == row["inputs"][name] and 0 <= raw // 100 <= 23 and 0 <= raw % 100 < 60,
                    "Twin session clock differs from the declaration")
            return (raw // 100 * 60 + raw % 100 - shift) % 1440
        start = min(chart_minutes("BO_SessionOpen"), chart_minutes("MO_WindowStart"))
        finish = max(chart_minutes("BO_LastFill"), chart_minutes("MO_WindowEnd"))
        for key, minutes in (("decision_central", start), ("entry_end_central", finish)):
            if key in case:
                require(case[key] == f"{minutes // 60:02}:{minutes % 60:02}", "Incorrect Twin observation window")
    for name, value in expected.items():
        require(field(inputs + name, "Value") == value, f"Saved {name} differs from the declared scenario")
    if "runtime_observer" in case:
        candidates = [key for key in sections if re.search(r"\\Strategy\\SignalObject_\d+$", key) and
                      field(key, "IdName") == "\x07s_AQMirrorQualificationRoutingSource" and field(key, "Status") == "1"]
        require(len(candidates) == 1, "Expected one enabled paper runtime observer")
        observer_fields = candidates[0] + r"\SignalHelper\InputHelper\Input_"
        observer_settings = {"Label": case["runtime_observer"], "Armed": "False", "QualificationTransmit": "False",
                             "MultiAccountFollowers": "", "MultiAccountMirrorPreview": "True"}
        require(all(field(observer_fields + key, "Value") == value for key, value in observer_settings.items()),
                "Saved runtime observer differs from the disarmed declaration")
    if "attribution_probe" in case:
        observers = [key.rsplit("\\", 1)[0] for key in sections if key.endswith(r"\ShortTechInfo")
                     and field(key, "IdName") == "\x01i_AQMirrorQualificationProbe"]
        prefix = r"\IndicatorHelper\InputHelper\Input_"
        observer, = [key for key in observers if field(key + prefix + "CaptureAccount", "Value") == primary]
        settings = observer + prefix
        if "attribution_probes" in manifest:
            scope = Path(case["workspace_manifest"]).parent.name
            folder = manifest["attribution_probes"][primary]
            require(re.fullmatch(r"attribution-[a-z]+", folder), "Unexpected shared attribution folder")
            target = "C:\\ProgramData\\AlphaQuest\\MirrorQualification\\" + scope + "\\" + folder
        else:
            target = "C:\\ProgramData\\AlphaQuest\\MirrorQualification\\" + directory.name + "\\attribution"
        require(case["attribution_probe"] == {"profile": profile, "account": primary, "directory": target} and
                field(observer, "Status") == "1" and
                all(field(settings + key, "Value") == value for key, value in
                    (("CaptureProfile", profile), ("CaptureAccount", primary), ("CaptureDirectory", target),
                     ("CaptureStrategyId", "-1"), ("CaptureHistoryDays", "1"))),
                "Read-only attribution study differs from the declared primary paper account")
    return {"scope": "Stopped saved paper workspace", "sha256": digest, "study": study, "strategy_primary": primary,
            "followers": followers, "stopped_charts": len(at_sections), "inputs": expected}



def verify_probe_workspace(directory, workspace):
    plan = read(directory / "plan.json")
    data = workspace.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    require(digest == plan["sha256"] and plan["study"] == "AQMirrorQualificationRoutingSource" and
            plan["profile"] == "AQ Mirror Qualification" and plan["plugin"] == "Paper Trader" and
            plan["primary"] == "AQ QUAL FOLLOWER B" and plan["follower_transmission"] is False,
            "Probe must use the declared observation-only paper configuration")
    sections, field, at_sections = saved_chart_sections(data)
    study_id = "\x07s_" + plan["study"]
    chart, = [key for key in sections if re.search(r"\\Strategy\\SignalObject_\d+$", key)
              and field(key, "IdName") == study_id and field(key, "Status") == "1"
              and field(key + r"\SignalHelper\InputHelper\Input_Label", "Value") == plan["label"]]
    strategy = chart.rsplit("\\", 1)[0]
    at = strategy + r"\StrategyATPersistHelper"
    require(at in at_sections and field(at, "Profile") == plan["profile"] and field(at, "StrategyName") == plan["study"]
            and field(at, "SymbolName").split(" - ", 1)[0] == plan["contract"] == "MNQZ6", "Probe chart binding differs")
    require(saved_primary(sections, field, strategy, plan["profile"]) == plan["primary"], "Unexpected probe order account")
    enabled = [key for key in sections if re.fullmatch(re.escape(strategy) + r"\\SignalObject_\d+", key)
               and field(key, "Status") == "1"]
    require(enabled == [chart], "A second strategy on the probe chart is enabled")
    inputs = {"Armed": "True", "QualificationTransmit": "False", "MultiAccountMirrorPreview": "True",
              "MultiAccountFollowers": "AQ Mirror Qualification|AQ QUAL FOLLOWER A"}
    for name, value in inputs.items():
        require(field(chart + r"\SignalHelper\InputHelper\Input_" + name, "Value") == value, f"Probe {name} differs")
    return {"scope": "Saved observation-only paper price probe", "study": plan["study"], "primary": plan["primary"],
            "transmit_followers": False, "stopped_charts": len(at_sections), "sha256": digest}


def physical_rows(stage, label):
    directory = Path(stage["sdk"][label])
    data = (directory / "capture.snapshot.journal").read_bytes()
    manifest = read(directory / "manifest.json")
    require(hashlib.sha256(data).hexdigest() == manifest["SHA256"], "Capture checksum differs")
    rows = []
    accounts = {"SdkSource": "AQ QUAL LEADER", "SdkA": "AQ QUAL FOLLOWER A", "SdkB": "AQ QUAL FOLLOWER B"}
    for number, line in enumerate(data.splitlines(), 1):
        fields = line.split(b"\t")
        require(len(fields) == 3 and int(fields[0]) == number, "Capture sequence differs")
        digest = hashlib.sha256(b"\t".join(fields[:2])).digest()
        require(hmac.compare_digest(base64.b64decode(fields[2], validate=True), digest), "Record checksum differs")
        row = json.loads(base64.b64decode(fields[1], validate=True))
        require(row["Schema"] == 2 and row["Profile"] == "AQ Mirror Qualification", "Unexpected paper profile or capture schema")
        require(row["Account"] == accounts[label], "Capture belongs to another account")
        rows.append(row)
    require(len(rows) == manifest["Records"] and rows, "Incomplete capture")
    return rows


LEGACY_SDK_ORDER_HOST_OMISSION_SOURCE = "62e5649466d10f9fdb65db3c3327fa46c4f4ed487cd2146c6f54c1bf749b7886"


def verify_sdk_observer_host(rows, process_id, *, legacy_source_sha256=None):
    """Bind an immutable SDK journal to its start, without rewriting raw rows.

    One installed schema-2 driver stamped Write records but omitted process and
    thread on Capture records. Accept that exact historical source only when
    its single start and every context still match; another positive PID, an
    unstamped control record or a changed account/contract must always reject.
    The caller separately verifies the journal checksum, sequence and cohort.
    """
    require(type(process_id) is int and process_id > 0, "Invalid SDK observer process")
    require(rows and rows[0].get("Event") == "start"
            and sum(row.get("Event") == "start" for row in rows) == 1,
            "SDK observer requires one initial start record")
    start = rows[0]
    context = ("Profile", "Account", "Contract")
    require(all(isinstance(start.get(key), str) and start[key] for key in context)
            and start["Profile"] == "AQ Mirror Qualification", "Invalid SDK observer binding")
    require(start.get("HostProcess") == process_id and type(start.get("Thread")) is int
            and start["Thread"] > 0, "SDK observer start belongs to another process")
    missing = 0
    for row in rows:
        require(row.get("Schema") == 2 and all(row.get(key) == start[key] for key in context),
                "SDK observer account, profile, contract or schema changed")
        if row.get("HostProcess") == process_id:
            require(type(row.get("Thread")) is int and row["Thread"] > 0,
                    "Stamped SDK record lacks its thread")
            continue
        key = row.get("BrokerKey")
        prefix = start["Profile"] + "|" + start["Account"] + "|"
        require(legacy_source_sha256 == LEGACY_SDK_ORDER_HOST_OMISSION_SOURCE
                and row.get("HostProcess") == 0 and row.get("Thread") == 0
                and row.get("Event") in {"added", "changed", "deleted", "snapshot", "baseline_snapshot"}
                and isinstance(key, str) and key.startswith(prefix)
                and key[len(prefix):].isdigit() and int(key[len(prefix):]) > 0,
                "SDK observer record belongs to another process or lacks proven legacy context")
        missing += 1
    require(any(row.get("Event") == "baseline-complete" for row in rows),
            "SDK observer lacks a completed initial baseline")
    return {"host_process": process_id, "legacy_order_rows_without_process_metadata": missing,
            "basis": "single stamped start, immutable journal cohort and matching record context",
            "legacy_source_sha256": legacy_source_sha256 if missing else None}


def physical(stage, label):
    rows = physical_rows(stage, label)
    return rows[-1]["Net"], {row["BrokerKey"]: row for row in rows if row.get("BrokerKey")}


def router_state(stage):
    capture = Path(stage["router"])
    audit = read(capture / "audit.json")["Audit"]
    digest = hashlib.sha256((capture / "capture.snapshot.journal").read_bytes()).hexdigest()
    if digest != audit["SourceSha256"] or stage["tail"] != audit["State"]["TailSequence"]:
        raise ValueError("Router capture differs from the recorded journal boundary")
    return audit["State"], digest


def reviewed_routes(directory, phase, start, end, state, digest):
    """Include settled tickets at their recorded removal for this offline review."""
    path = directory / (phase + ".retirements.json")
    if not path.exists():
        return state["Routes"]
    proof = read(path)
    _, first_hash = router_state(start)
    require((proof["StartSha256"], proof["EndSha256"], proof["StartSequence"], proof["EndSequence"]) ==
            (first_hash, digest, start["tail"], end["tail"]), "Retirements came from a different capture interval")
    # Current route health always comes from the terminal audit. Extend only
    # the order and execution collections on private review copies.
    routes = {r["Key"]: {**r, "Trades": list(r["Trades"]), "Tickets": list(r["Tickets"])} for r in state["Routes"]}
    def context(route):
        source = route["SourceContext"]
        contract = source["Contract"].copy()
        # PowerShell drops the optional DataContract display offset. Preserve
        # the instant, which also detects a replay in the wrong host timezone.
        expiry = re.fullmatch(r"/Date\((-?\d+)(?:[+-]\d{4})?\)/", contract["Expiry"])
        require(expiry, "Expected an actual dated contract expiry")
        contract["Expiry"] = int(expiry[1])
        return {**source, "Contract": contract}

    prior = start["tail"]
    for removal in proof["Retirements"]:
        owner = removal["Owner"]
        seq = removal["Sequence"]
        require(start["tail"] < seq <= end["tail"] and seq >= prior, "Retirement lies outside the review window")
        prior = seq
        route = routes[owner["Key"]]
        require(all(owner[k] == route[k] for k in ("Instance", "Destination")) and context(owner) == context(route),
                "Retired orders disagree with the registered route identity")
        item, = owner["Trades"]
        trade = item["Value"]
        require(item["Key"] == trade["Key"] and trade["Terminal"] and trade["FollowerNet"] == 0
                and not trade["AwaitingJoin"], "Unsettled historical trade")
        for ticket in owner["Tickets"]:
            terms = ticket["Value"]["Desired"]
            require(terms["Instance"] == route["Instance"] and item["Key"] == terms["Instance"] + "/" + terms["Trade"],
                    "Retired ticket belongs to a different trade")
        for field in ("Trades", "Tickets"):
            existing = {row["Key"] for row in route[field]}
            for row in owner[field]:
                require(row["Key"] not in existing, "Conflicting active or repeated retired trade ownership")
                existing.add(row["Key"])
                route[field].append(row)
    return list(routes.values())


def verify_registration(stage_path, instance, primary, followers, contract):
    state, digest = router_state(read(stage_path))
    profile = "AQ Mirror Qualification"
    routes = [r for r in state["Routes"] if r["Instance"] == instance and not r["Disabled"]]
    destinations = {profile + "|" + name for name in followers}
    if not routes or {r["Destination"] for r in routes} != destinations:
        raise ValueError("Selected instance has different follower accounts")
    for route in routes:
        source = route.get("SourceContext") or {}
        if (source.get("Profile"), source.get("Account"), (source.get("Contract") or {}).get("Symbol")) != (profile, primary, contract):
            raise ValueError(f"Unexpected strategy primary or contract: {source}")
        if route["Paused"] or route["Disconnected"]:
            raise ValueError(f"Selected route is unavailable: {route['Reason']}")
    return {"scope": "Recorded paper strategy registration", "instance": instance, "primary": primary,
            "contract": contract, "followers": sorted(followers), "tail": state["TailSequence"], "journal_sha256": digest}


def wire_token(value):
    return base64.urlsafe_b64encode(hashlib.sha256(value.encode()).digest()[:16]).decode().rstrip("=")


def verify_copied_identity(directory, stage_name, repaired):
    plan = read(directory / "manifest.json")
    data = (directory / "AQMirrorQualification.wsp").read_bytes()
    require(hashlib.sha256(data).hexdigest() == plan["workspace_sha256"] and
            plan["armed"] is False and plan["transmission"] is False, "Unexpected duplicate-identity paper workspace")
    sections, field, _ = saved_chart_sections(data)
    sources = sorted(plan["sources"].items(), key=lambda row: row[1]["window"])
    pins = []
    for label, row in sources:
        strategy = "Wsp\\Window_" + str(row["window"]) + r"\ChartManager\Strategy"
        signal = strategy + r"\SignalObject_0"
        inputs = signal + r"\SignalHelper\InputHelper\Input_"
        require(field(signal, "Status") == "1" and field(signal, "IdName") == "\x07s_" + plan["study"] and
                field(inputs + "Label", "Value") == label and field(inputs + "Armed", "Value") == "False" and
                field(inputs + "QualificationTransmit", "Value") == "False" and
                field(inputs + "MultiAccountInstanceId", "Value") == row["instance"] and
                saved_primary(sections, field, strategy, plan["profile"]) == row["primary"],
                "Saved chart settings do not match the identity declaration")
        pins.append(row["instance"])
    require(len(sources) == 2 and (pins[0] != pins[1]) == repaired, "The two paper pins have the wrong relationship")
    stage = read(directory / (stage_name + ".json"))
    registrations = [verify_registration(directory / (stage_name + ".json"), row["instance"], row["primary"],
                                          row["followers"], plan["contract"]) for _, row in (sources if repaired else sources[:1])]
    baseline = read(directory / "baseline.json")
    counts = {}
    for label in ("SdkSource", "SdkA", "SdkB"):
        before, after = physical(baseline, label), physical(stage, label)
        def terms(orders):
            return {key: {k: v for k, v in row.items() if k not in ("Utc", "Event", "Thread", "HostProcess")}
                    for key, row in orders.items()}
        require(before[0] == after[0] == 0 and terms(before[1]) == terms(after[1]), "Paper order terms or exposure changed")
        require(all(row["Event"] in ("start", "snapshot", "baseline_snapshot", "baseline-complete") for row in physical_rows(stage, label)),
                "The final observation-only account stream contains an order event")
        if not repaired:
            require(physical_rows(stage, label) == physical_rows(read(directory / "owner-active.json"), label),
                    "The paper order stream changed during the copy inspection")
        counts[label] = len(after[1])
    state, digest = router_state(stage)
    require(not state["Commands"], "Identity review left an order command pending")
    if not repaired:
        original = read(directory / "verified-original-owner.json")
        require(router_state(read(directory / (original["stage"] + ".json")))[1] == digest,
                "Inspecting the stopped copy changed the original router journal")
        rejection = read(directory / "copy-rejected.json")
        expected = "Another study owns the selected MultiAccountInstanceId. Set a distinct strategy ID on the stopped copy."
        require(rejection["message"] == expected and any(row["Name"] == expected for row in rejection["form"]),
                "The stopped copy did not display the duplicate identity")
    return {"scope": "Installed paper chart copy identity", "repaired": repaired, "registrations": registrations,
            "unchanged_paper_order_counts": counts, "pending_commands": 0, "router_sha256": digest}


def verify_running_runtime(directory, trace_path):
    """Connect an actual StartCalc/callback to a reviewed paper build."""
    identity = read(directory / "runtime-identity.json")
    case_path = directory / "expected-native-lifecycle.json"
    require(hashlib.sha256(case_path.read_bytes()).hexdigest() == identity["case_sha256"],
            "Runtime declaration belongs to another scenario")
    case = read(case_path)
    bindings_path = Path(identity["compiled_evidence"])
    staged_path = Path(identity["staged_evidence"])
    for path, key in ((bindings_path, "binding_evidence_sha256"), (staged_path, "staged_evidence_sha256")):
        require(hashlib.sha256(path.read_bytes()).hexdigest() == identity[key], "Reviewed Windows evidence changed")
    binding_report = read(bindings_path)
    compiled = binding_report["Compiled"]
    manifest_path = bindings_path.parent / "routing-qualification" / "AQMirrorQualificationRouting.manifest.json"
    require(hashlib.sha256(manifest_path.read_bytes()).hexdigest() == binding_report["ManifestSha256"],
            "Build manifest differs from the Windows binding verification")
    manifest = read(manifest_path)
    staged = read(staged_path)
    require(staged["SourceSha256"] == manifest["shared_runtime"]["source_sha256"] == identity["source_sha256"] and
            compiled["RuntimeSha256"] == staged["Runtime"]["Sha256"] == identity["runtime_sha256"] and
            compiled["Module"] == identity["compiled_module"] and compiled["RuntimeModule"] == identity["runtime_module"] and
            any(item["Signal"] == "PowerLanguage.Strategy." + case["study"] for item in compiled["Bindings"]),
            "Scenario study or runtime differs from its installed CLR binding")
    trace = read(trace_path)
    require(trace["SourceHash"].lower() == manifest["qualification_source"]["sha256"],
            "Installed callback source differs from its reviewed source")
    expected = ["sourceAssembly=" + compiled["Module"].replace("-", ""),
                "routerAssembly=" + compiled["RuntimeModule"].replace("-", ""),
                "routerLocation=" + staged["Runtime"]["Path"]]
    matches = [line.split("\t") for line in trace["Lines"]]
    require(matches and all(len(row) >= 15 and row[12:15] == expected and
                            row[0] >= case["declared_utc"][:19] for row in matches),
            "No current callback from the expected compiled study module and router")
    observer = case.get("runtime_observer")
    verify_declared_runtime_source(case, identity, matches[0][0])
    if observer is not None:
        workspace_manifest = read(Path(case["workspace_manifest"]))
        require(workspace_manifest["runtime_sha256"] == identity["runtime_sha256"],
                "Installed runtime binary differs from the declared workspace")
        verify_disarmed_runtime_observer(trace, matches, observer, case["profile"])
    opened = directory / "opened-paper-workspace.json"
    open_bound = read(opened).get("opened_after") if opened.exists() else None
    if open_bound:
        earliest = datetime.fromisoformat(open_bound.replace("Z", "+00:00")).replace(microsecond=0)
        session = re.search(r"-(\d{8}-\d{6})-[0-9a-f]{32}\.tsv$", trace["File"])
        require(session and datetime.strptime(session[1], "%Y%m%d-%H%M%S").replace(tzinfo=ZoneInfo("UTC")) >= earliest
                and all(datetime.fromisoformat(row[0].replace("Z", "+00:00")) >= earliest for row in matches),
                "Probe session predates the opening of this paper workspace")
    result = {"scope": "Running qualification chart and compiled signal binding", "study": case["study"],
              "runtime_sha256": compiled["RuntimeSha256"], "runtime_module": compiled["RuntimeModule"],
              "source_module": compiled["Module"], "latest_callback": matches[-1][0]}
    if observer is not None:
        result.update(scope="Running paper observer and compiled target study binding", runtime_observer=observer)
    return result


def verify_declared_runtime_source(case, identity, first_callback):
    source = case.get("runtime_source_sha256")
    if source is None or source == identity["source_sha256"]:
        return
    # Historical cases can retain an explicitly dated correction alongside the original scenario.
    if ("runtime_observer" not in case and identity.get("previous_source_sha256") == source and
            identity.get("reason") and identity.get("declared_utc")):
        original = datetime.fromisoformat(case["declared_utc"])
        corrected = datetime.fromisoformat(identity["declared_utc"])
        callback = datetime.fromisoformat(first_callback)
        if original < corrected <= callback < scheduled_paper_time(case, "decision_central"):
            return
    raise ValueError("Installed runtime source differs from the declared scenario")


def verify_disarmed_runtime_observer(trace, rows, label, profile):
    require(re.fullmatch(r"[A-Za-z0-9]{1,24}", label) is not None, "Invalid paper runtime observer label")
    directory = r"C:\ProgramData\AlphaQuest\MirrorQualification\routing-source" + "\\"
    require(re.fullmatch(re.escape(directory + label) + r"-\d{8}-\d{6}-[0-9a-f]{32}\.tsv", trace["File"]) is not None,
            "Runtime trace belongs to another paper observer")
    require(all(row[2] == label and not row[3] and row[9:11] == ["False", "False"] for row in rows) and
            any(row[1] in ("default-before-service", "default-after-service") and row[4] == profile for row in rows),
            "Runtime observer lacked a paper callback or showed a command, arming or Auto Trading")


def scheduled_paper_time(case, field):
    central = datetime.fromisoformat(case["declared_utc"]).astimezone(ZoneInfo("America/Chicago"))
    hour, minute = map(int, case[field].split(":"))
    # A paper window can be declared on the preceding Chicago calendar day.
    decision_date = date.fromisoformat(case.get("decision_date_central", central.date().isoformat()))
    return central.replace(year=decision_date.year, month=decision_date.month, day=decision_date.day,
                           hour=hour, minute=minute, second=0, microsecond=0)


def verify_quarantined_cancelled_peers(stage, receipt_path):
    """Verify that a prior working-order reconnect remains isolated and physically settled."""
    receipt = read(receipt_path)
    labels = ("SdkSource", "SdkA", "SdkB")
    require(set(receipt["orders"]) == set(labels) and receipt["physical_accounts_flat"] and
            not receipt["working_orders"] and not receipt["commands_pending"] and not receipt["identity_rebound"],
            "Prior reconnect has no independently settled paper cancellation receipt")
    stage_name = receipt["capture"]
    require(re.fullmatch(r"[a-z0-9-]+", stage_name), "Invalid prior paper settlement capture")
    previous = read(receipt_path.parent / (stage_name + ".json"))
    prior, digest = router_state(previous)
    state, _ = router_state(stage)
    require(digest == receipt["journal_sha256"] and prior["TailSequence"] <= state["TailSequence"] and
            not prior["Commands"] and not state["Commands"], "Prior settlement or current command state differs")
    archived = {route["Key"]: route for route in prior["Routes"]}
    live = {route["Key"]: route for route in state["Routes"]}
    prior_orders, latest_orders = {}, {}
    for label in labels:
        key = receipt["orders"][label]
        for capture, result in ((previous, prior_orders), (stage, latest_orders)):
            net, orders = physical(capture, label)
            require(not net and key in orders and orders[key]["State"] == "eTM_OS_Cancelled" and not orders[key]["Filled"],
                    "Missing flat zero-fill cancellation evidence in " + label)
            result.update(orders)
    result = set()
    for route_key in receipt["quarantined_routes"]:
        route = live.get(route_key)
        require(route is not None and route == archived.get(route_key) and route["Paused"],
                "A prior quarantined route changed since physical settlement")
        follower = next((receipt["orders"][label] for label in labels[1:]
                         if receipt["orders"][label].rsplit("|", 1)[0] == route["Destination"]), None)
        pending = [item["Value"] for item in route["Trades"] if not item["Value"]["Terminal"]]
        require(follower and len(pending) == 1 and not pending[0]["LeaderNet"] and not pending[0]["FollowerNet"] and
                pending[0]["AwaitingJoin"] and not pending[0]["JoinApproved"] and not pending[0]["Correcting"],
                "Prior quarantine no longer represents an isolated unfilled trade")
        trade = pending[0]["Key"]
        tickets = [item["Value"] for item in route["Tickets"] if item["Key"].rsplit("/", 1)[0] == trade]
        require(sum(ticket["LeaderKey"] == receipt["orders"]["SdkSource"] and ticket["FollowerKey"] == follower
                    for ticket in tickets) == 1, "Prior paper limits have no unique retained mapping")
        for ticket in tickets:
            require(not ticket["Pending"] and not ticket["LeaderFilled"] and not ticket["FollowerFilled"],
                    "Prior trade has commands or fills")
            for key in (ticket["LeaderKey"], ticket["FollowerKey"]):
                require(key in prior_orders and key in latest_orders and
                        all(orders[key]["State"] == "eTM_OS_Cancelled" and not orders[key]["Filled"]
                            for orders in (prior_orders, latest_orders)) and
                        physical_fingerprint(prior_orders[key]) == physical_fingerprint(latest_orders[key]),
                        "Prior trade did not retain its exact zero-fill terminal orders")
        result.add((route_key, trade))
    require(len(result) == 2, "Expected two independently isolated reconnect routes")
    return result


def verify_preflight(directory, trace_path, shared_stage=None, prior_cancelled_peers=None):
    case = read(directory / "expected-native-lifecycle.json")
    declared = datetime.fromisoformat(case["declared_utc"])
    decision = scheduled_paper_time(case, "decision_central")
    workspace = verify_saved_workspace(directory, directory / "AQMirrorQualification.wsp")
    runtime = verify_running_runtime(directory, trace_path)
    callback = datetime.fromisoformat(runtime["latest_callback"].replace("Z", "+00:00"))
    require(declared <= callback < decision, "Callback falls outside the pre-entry interval")
    ready = directory / "ready.json"
    registration = verify_registration(ready, case["instance"], case["primary"], case["followers"], case["contract"])
    coverage = None
    if shared_stage is not None:
        coverage, selected = shared_strategy_coverage(directory, "ready", shared_stage, case)
        require(not selected["physical_order_ids"], "The selected strategy has already submitted an order")
    histories, isolated = {}, {}
    quarantined = {}
    for name in ("baseline", "ready"):
        stage = read(directory / (name + ".json"))
        state, _ = router_state(stage)
        require(not state["Commands"], "Pending commands at " + name)
        verified_peers = verify_quarantined_cancelled_peers(stage, prior_cancelled_peers) if prior_cancelled_peers else set()
        quarantined[name] = sorted(verified_peers)
        held = []
        for route in state["Routes"]:
            for item in route["Trades"]:
                trade = item["Value"]
                if name == "ready" and coverage and any(peer["instance"] == route["Instance"] and
                        trade["Key"] in peer["trades"] for peer in coverage["strategies"].values()):
                    continue  # Every fill and the signed account totals were checked against independent streams.
                require(trade["FollowerNet"] == 0 and (trade["LeaderNet"] == 0 or trade["Terminal"] and trade["Detached"]),
                        "Open strategy exposure at " + name)
                if not trade["Terminal"]:
                    key = (route["Key"], trade["Key"])
                    require(route["Instance"] != case["instance"] and route["Paused"] and trade["AwaitingJoin"] and
                            (trade["External"] or key in verified_peers),
                            "Unsettled active strategy at " + name)
                    held.append(key)
        isolated[name] = sorted(held)
        for label in ("SdkSource", "SdkA", "SdkB"):
            rows = physical_rows(stage, label)
            manifest = read(Path(stage["sdk"][label]) / "manifest.json")
            capture = datetime.fromisoformat(manifest["CapturedUtc"].replace("Z", "+00:00"))
            stamp = re.fullmatch(r"/Date\((\d+)\)/", rows[0]["Utc"])
            require(stamp and declared.timestamp() <= int(stamp[1]) / 1000 <= capture.timestamp() < decision.timestamp()
                    and rows[0]["Event"] == "start" and rows[0]["Detail"] == case["contract"]
                    and any(row["Event"] == "baseline-complete" for row in rows),
                    f"{label} lacks a fresh initialized monitor at {name}")
            orders = {row["BrokerKey"]: row for row in rows if row.get("BrokerKey")}
            if name == "ready" and coverage:
                continue
            require(rows[-1]["Net"] == 0 and all(row["State"] in ("eTM_OS_Cancelled", "eTM_OS_Filled", "eTM_OS_Rejected")
                                                  for row in orders.values()), f"{label} is open at {name}")
            facts = {key: (physical_fingerprint(row), row["State"], row["Filled"], row["Average"]) for key, row in orders.items()}
            require(label not in histories or facts == histories[label], f"{label} changed before the decision")
            histories[label] = facts
    require(isolated["baseline"] == isolated["ready"], "Another strategy's recovery state changed before entry")
    require(quarantined["baseline"] == quarantined["ready"], "Prior cancellation quarantine changed before entry")
    result = {"scope": "Verified pre-entry paper evidence", "workspace_sha256": workspace["sha256"],
            "running_runtime": runtime, "registration": registration,
            "other_isolated_flat_trades_awaiting_choice": isolated["ready"],
            "flat_account_order_counts": {key: len(value) for key, value in histories.items()}}
    if coverage is not None:
        result["shared_account_readiness"] = coverage
    if prior_cancelled_peers:
        result["verified_peers_with_cancelled_orders"] = quarantined["ready"]
        result["prior_cancellation_receipt_sha256"] = hashlib.sha256(prior_cancelled_peers.read_bytes()).hexdigest()
    return result


def physical_fingerprint(row):
    parts = [row[key] for key in ("Profile", "Account", "McId", "BrokerId", "BrokerSymbol")]
    require(all(isinstance(part, str) and part for part in parts), "Physical identity is incomplete")
    prefix = parts[2] + "|" + parts[3] + "|"
    detail = row["Detail"]
    require(detail.startswith(prefix), "SDK record and its identity detail disagree")
    stamp = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\.(\d{7})(?:Z|[+-]\d\d:\d\d)?", detail[len(prefix):])
    require(stamp is not None, "Missing full-resolution SDK generation timestamp")
    # DateTime.Ticks uses the clock fields of the recorded DateTime verbatim.
    delta = datetime.fromisoformat(stamp[1]) - datetime.min
    ticks = (delta.days * 86400 + delta.seconds) * 10_000_000 + int(stamp[2])
    return "".join(f"{len(part.encode('utf-16-le')) // 2}:{part}" for part in parts) + str(ticks)


def verify_probe_case(directory, number):
    plan = read(directory / "plan.json")
    verify_probe_workspace(directory, directory / "AQMirrorQualification.wsp")
    cases = plan["cases"]
    if number > len(cases):
        extension = read(directory / "additional-cases.json")
        require(extension["parent_plan_sha256"] == hashlib.sha256((directory / "plan.json").read_bytes()).hexdigest(),
                "Additional probe cases belong to a different paper plan")
        cases = cases + extension["cases"]
    case = cases[number - 1]
    evidence = read(directory / f"case-{number}-result.json")
    prior = read(directory / ("armed.json" if number == 1 else f"case-{number - 1}-withdrawn.json"))
    working, withdrawn = (read(directory / f"case-{number}-{phase}.json") for phase in ("working", "withdrawn"))
    instance = None
    for phase, expected in (("submitted", case), ("withdrawn", {"action": "Withdraw", "side": 1, "stop": 0, "limit": 0})):
        line = evidence[phase].split("\t")
        require(line[1:3] == ["source-frame-complete", plan["label"]] and line[4:6] == [plan["profile"], plan["primary"]]
                and line[9:11] == ["True", "True"] and "routerLocation=" + plan["runtime"]["Path"] in line,
                "Source frame has a different identity, mode or runtime")
        request = line[3].split("|")
        require(len(request) == 8 and re.fullmatch("[0-9a-f]{32}", request[0]) and request[1] == expected["action"]
                and list(map(Decimal, request[2:])) == [expected["side"], 1, Decimal(str(expected["stop"])),
                                                         Decimal(str(expected["limit"])), 0, 0], "Source command differs from raw plan")
        identity = line[6].split("|")
        require(len(identity) == 4 and re.fullmatch("[0-9a-f]{32}", identity[1]) and identity[2:] ==
                [plan["profile"], "AQ QUAL FOLLOWER A"] and (instance is None or instance == identity[1]), "Source instance changed")
        instance = identity[1]
    states = [router_state(stage)[0] for stage in (prior, working, withdrawn)]
    require(states[0]["TailSequence"] < states[1]["TailSequence"] < states[2]["TailSequence"], "Missing source transitions")
    physical_order = None
    for label in ("SdkA", "SdkSource", "SdkB"):
        (net0, before), (net1, active), (net2, after) = [physical(stage, label) for stage in (prior, working, withdrawn)]
        require(net0 == net1 == net2 == 0 and before.keys() <= active.keys() == after.keys(), "Unrelated physical changes")
        for key, row in before.items():
            for other in (active[key], after[key]):
                require(row["State"] in ("eTM_OS_Cancelled", "eTM_OS_Filled", "eTM_OS_Rejected")
                        and (row["State"], row["Filled"], row["Average"], physical_fingerprint(row)) ==
                        (other["State"], other["Filled"], other["Average"], physical_fingerprint(other)), "Pre-existing order changed")
        added = active.keys() - before.keys()
        if label != "SdkB":
            require(not added, "Order appeared on another paper account")
            continue
        key, = added
        physical_order = row = active[key]
        final = after[key]
        require(physical_fingerprint(row) == physical_fingerprint(final) and row["State"] == "eTM_OS_Submitted" and
                final["State"] == "eTM_OS_Cancelled" and row["BrokerSymbol"] == plan["contract"] and not row["Manual"] and
                row["Quantity"] == 1 and row["Filled"] == final["Filled"] == 0 and row["Category"] == "eTM_OC_" + case["action"][5:]
                and row["Action"] == ("eTM_OA_Buy" if case["side"] > 0 else "eTM_OA_Sell") and
                all(row[k] == final[k] for k in ("RawName", "Stop", "Limit", "Category", "Action", "Quantity")),
                "Expected one unchanged, strategy-created resting order and its confirmed withdrawal")
    route, = [r for r in states[1]["Routes"] if r["Instance"] == instance and r["Destination"] == plan["profile"] + "|AQ QUAL FOLLOWER A"]
    require(route["SourceContext"]["Account"] == plan["primary"] and route["SourceContext"]["Contract"]["Symbol"] == plan["contract"],
            "Router registration differs from the paper chart")
    slot, = [t for t in route["Tickets"] if physical_order["RawName"] == "AQ" + wire_token(instance)[:6] + "_" + wire_token(t["Key"])]
    desired = slot["Value"]["Desired"]
    require(desired["BaseName"] == "Q." + case["action"][5:] + ("Long" if case["side"] > 0 else "Short") and
            desired["Contract"] == physical_order["Contract"] and desired["Quantity"] == 1, "Unexpected strategy order identity")
    prices = [physical_order[key] or 0 for key in ("Stop", "Limit")]
    return {"case": number, "action": case["action"], "side": case["side"], "raw": [case["stop"], case["limit"]],
            "observed": prices, "matches_candidate": prices == [case["expected_stop"], case["expected_limit"]],
            "order": physical_order["BrokerKey"], "withdrawn": True, "follower_orders": 0}


def verify_preview_recovery(directory, probe_directory):
    plan = read(probe_directory / "plan.json")
    cases = read(probe_directory / "all-prices.json")["cases"]
    require(len(cases) == 8, "Incomplete calibration capture")
    for number in range(1, len(cases) + 1):
        require(verify_probe_case(probe_directory, number) == cases[number - 1], "Calibration replay differs")
    instance = read(directory / "manifest.json")["probe_instance"]
    destination = plan["profile"] + "|AQ QUAL FOLLOWER A"
    stages = [read(path) for path in (probe_directory / "case-8-withdrawn.json", directory / "baseline.json",
                                       directory / "confirmed.json")]
    states = [router_state(stage)[0] for stage in stages]
    commands = states[0]["Commands"]
    require(commands and commands == states[1]["Commands"] and not states[2]["Commands"], "Command recovery differs")
    for label in ("SdkA", "SdkB", "SdkSource"):
        original = None
        for stage in stages:
            net, physical_orders = physical(stage, label)
            require(net == 0 and all(row["State"] in ("eTM_OS_Cancelled", "eTM_OS_Filled", "eTM_OS_Rejected")
                                     for row in physical_orders.values()), "Paper account has open exposure")
            observed = {key: (physical_fingerprint(row), row["State"], row["Filled"], row["Average"])
                        for key, row in physical_orders.items()}
            require(original is None or observed == original, "Physical paper order history changed during recovery")
            original = observed
    for index, state in enumerate(states):
        route, = [row for row in state["Routes"] if row["Instance"] == instance and row["Destination"] == destination]
        tickets = {item["Key"]: item["Value"] for item in route["Tickets"]}
        for command in commands:
            ticket = tickets[command["OrderKey"]]
            require(command["Route"] == route["Key"] and command["Action"] == 0 and not command["Taken"] and
                    not command["Failure"] and not command["CandidateKeys"] and ticket["Desired"]["Withdrawn"] and
                    ticket["LeaderFilled"] == ticket["FollowerFilled"] == 0 and not ticket["FollowerSeen"] and
                    not ticket["FollowerFills"] and not ticket["FollowerKey"] and
                    ticket["Pending"] == (None if index == 2 else command["Id"]), "Recovered command lacks non-submission evidence")
    return {"scope": "Observation-only paper command recovery", "instance": instance,
            "resolved": [command["Id"] for command in commands], "new_physical_orders": 0}


def verify_recovered_close(directory, broker_key, phases=None):
    case = read(directory / "expected-native-lifecycle.json")
    follower, = case["followers"]
    destination = case["profile"] + "|" + follower
    require(broker_key.startswith(destination + "|"), "Recovered ID belongs to another follower")
    phases = phases or ("baseline", "allocated", "detached")
    stages = [read(directory / (phase + ".json")) for phase in phases]
    before, allocated, detached = [router_state(stage)[0] for stage in stages]
    require(before["TailSequence"] < allocated["TailSequence"] < detached["TailSequence"], "Missing recovery transitions")
    require(all(not state["Commands"] for state in (before, allocated, detached)), "Unresolved commands during recovery")
    fill = None
    for label in ("SdkA", "SdkB", "SdkSource"):
        accounts = [physical(stage, label) for stage in stages]
        initial = accounts[0][1]
        for net, orders in accounts:
            require(net == 0 and orders.keys() == initial.keys(), "Physical exposure or order membership changed during recovery")
            for key, row in orders.items():
                require(row["State"] in ("eTM_OS_Filled", "eTM_OS_Cancelled", "eTM_OS_Rejected") and
                        (row["State"], row["Filled"], row["Average"]) == (initial[key]["State"], initial[key]["Filled"], initial[key]["Average"]) and
                        physical_fingerprint(row) == physical_fingerprint(initial[key]),
                        f"Physical order changed during recovery: {key}")
        if broker_key in initial:
            fill = initial[broker_key]
    require(fill and fill["Manual"] and fill["State"] == "eTM_OS_Filled" and fill["BrokerSymbol"] == case["contract"]
            and fill["Filled"] == fill["Quantity"] > 0, "No matching filled manual paper execution")
    trades = []
    for index, state in enumerate((before, allocated, detached)):
        route, = [r for r in state["Routes"] if r["Instance"] == case["instance"] and r["Destination"] == destination]
        require(route["Paused"] and not route["Disconnected"], "Recovery requires a connected, isolated route")
        owners = [(r, item["Value"]) for r in state["Routes"] for item in r["Tickets"]
                  if any(pair["Key"] == broker_key for pair in item["Value"]["FollowerFingerprints"])]
        if index == 0:
            require(not owners, "Recovery fill already had an owner before allocation")
        else:
            owner, ticket = owners[0] if len(owners) == 1 else (None, None)
            require(owner is route and ticket["External"] and ticket["Correction"] and ticket["Desired"]["Exit"],
                    "Recovery fill lacks unique operator allocation to the selected route")
            require(ticket["FollowerFingerprints"] == [{"Key": broker_key, "Value": physical_fingerprint(fill)}] and
                    ticket["FollowerKey"] == broker_key and ticket["FollowerFilled"] == fill["Filled"] and
                    ticket["Desired"]["Contract"] == fill["Contract"], "Allocation differs from the physical fill")
            trade_key = case["instance"] + "/" + ticket["Desired"]["Trade"]
            if index == 1:
                first_route, = [r for r in before["Routes"] if r["Key"] == route["Key"]]
                trades.append(next(item["Value"] for item in first_route["Trades"] if item["Key"] == trade_key))
            trade, = [item["Value"] for item in route["Trades"] if item["Key"] == trade_key]
            trades.append(trade)
    original, recovered, final = trades
    require(len({trade["Key"] for trade in trades}) == 1 and len({trade["LeaderNet"] for trade in trades}) == 1,
            "Recovery changed trade identity or the attributed leader ledger")
    side = {"eTM_OA_Buy": 1, "eTM_OA_Sell": -1}[fill["Action"]]
    require(original["FollowerNet"] + side * fill["Filled"] == recovered["FollowerNet"] == final["FollowerNet"] == 0
            and not original["Detached"] and not recovered["Detached"] and final["Detached"] and final["Terminal"],
            "The recovered execution and subsequent detach do not reconcile")
    return {"scope": "Paper close allocation and detach", "trade": final["Key"], "order": broker_key,
            "attributed_leader_net": final["LeaderNet"], "attributed_follower_net": final["FollowerNet"]}


def verify_observed_bracket(baseline, stage, label, orders, entry_key, target_key=None, *, quantity=1):
    """Find both legs working at once in one account's original ordered SDK feed."""
    require(type(quantity) is int and quantity > 0, "Expected a positive whole entry quantity")
    initial = physical_rows(baseline, label)
    events = physical_rows(stage, label)
    require(events[:len(initial)] == initial, f"{label} monitor changed since the pre-entry baseline")
    rest = {key for key, row in orders.items() if row["Category"] != "eTM_OC_Market"}
    require(len(rest) == 2, f"{label} needs two distinct resting physical orders")
    if target_key is not None:
        require(target_key in rest and orders[target_key]["Category"] == "eTM_OC_Limit", f"{label} has no designated target")
    observed = {}
    entry_fill = working = None
    working_since = target_fill_utc = last_utc = None
    working_intervals = []

    def observed_utc_ms(row):
        stamp = re.fullmatch(r"/Date\((\d+)\)/", row["Utc"])
        require(stamp is not None, f"{label} has no absolute UTC observer timestamp")
        return int(stamp[1])

    for index, row in enumerate(events[len(initial):], len(initial) + 1):
        require(row["Event"] not in ("start", "baseline-complete", "baseline_snapshot", "snapshot"),
                f"{label} monitor reinitialized during the round trip")
        key = row.get("BrokerKey")
        if key not in orders:
            continue
        require(physical_fingerprint(row) == physical_fingerprint(orders[key]), f"{label} reused a physical order ID")
        if target_key is not None:
            instant = observed_utc_ms(row)
            require(last_utc is None or instant >= last_utc, f"{label} observer UTC moved backwards")
            last_utc = instant
        if key == entry_key and row["State"] == "eTM_OS_Filled" and row["Filled"] == quantity and entry_fill is None:
            entry_fill = index
        if key == target_key and row["Filled"] > 0 and target_fill_utc is None:
            target_fill_utc = instant
        observed[key] = row
        both_working = False
        if entry_fill is not None and target_fill_utc is None and rest <= observed.keys():
            legs = [observed[key] for key in rest]
            both_working = (all(leg["State"] == "eTM_OS_Submitted" and leg["Filled"] == 0 for leg in legs)
                            and bool(legs[0]["Oco"]) and legs[0]["Oco"] == legs[1]["Oco"])
        if both_working and working is None:
            working = index
        if target_key is not None:
            if both_working and working_since is None:
                working_since = instant
            elif not both_working and working_since is not None:
                if working_since < instant:
                    working_intervals.append((working_since, instant))
                working_since = None
    require(entry_fill is not None and working is not None and entry_fill < working,
            f"{label} lacks a confirmed entry followed by two simultaneously working OCO legs")
    result = {"entry_fill_record": entry_fill, "both_legs_working_record": working}
    if target_key is not None:
        require(target_fill_utc is not None and working_intervals,
                f"{label} lacks a target execution after both exits were working")
        result.update(both_legs_working_utc_ms=working_intervals[0][0], working_intervals_utc_ms=working_intervals,
                      target_fill_observed_utc_ms=target_fill_utc)
    return result


def verify_targets_after_both_brackets(observations):
    accounts = list(observations.values())
    require(len(accounts) >= 2, "A bracket comparison requires a leader and followers")
    first_fill = min(account["target_fill_observed_utc_ms"] for account in accounts)
    overlaps = accounts[0]["working_intervals_utc_ms"]
    for account in accounts[1:]:
        common = []
        for start, end in overlaps:
            for other_start, other_end in account["working_intervals_utc_ms"]:
                overlap_start = max(start, other_start)
                overlap_end = min(end, other_end, first_fill)
                if overlap_start < overlap_end:
                    common.append((overlap_start, overlap_end))
        overlaps = common
    if overlaps:
        return first_fill - overlaps[0][0]
    raise ValueError("Both paper brackets must be working at the same time before the first observed target fill")


def verify_no_entry(directory, shared_stage=None):
    """Classify a completed observation window without claiming a lifecycle pass."""
    case = read(directory / "expected-native-lifecycle.json")
    ready = read(directory / "ready.json")
    final = read(directory / "final-audit.json")
    registration = verify_registration(directory / "ready.json", case["instance"], case["primary"],
                                       case["followers"], case["contract"])
    coverage = None
    if shared_stage is not None:
        coverage, selected = shared_strategy_coverage(directory, "final-audit", shared_stage, case)
        require(not selected["physical_order_ids"] and not selected["trades"],
                "The selected chart submitted physical orders during this paper batch")
    orders = {}
    terminal = {"eTM_OS_Filled", "eTM_OS_Cancelled", "eTM_OS_Rejected"}
    for label in ("SdkSource", "SdkA", "SdkB"):
        start = read(Path(ready["sdk"][label]) / "manifest.json")
        end = read(Path(final["sdk"][label]) / "manifest.json")
        require(start["Source"] == end["Source"], f"{label} observer identity changed")
        zone = ZoneInfo("America/Chicago")
        def local_time(manifest):
            return datetime.fromisoformat(manifest["CapturedUtc"].replace("Z", "+00:00")).astimezone(zone)
        begin, finish = local_time(start), local_time(end)
        require(begin < scheduled_paper_time(case, "decision_central")
                and finish.replace(second=0, microsecond=0) > scheduled_paper_time(case, "entry_end_central"),
                f"{label} captures do not span entry eligibility")
        initial = physical_rows(ready, label)
        events = physical_rows(final, label)
        require(events[:len(initial)] == initial, f"{label} history differs from the ready capture")
        net, seen = physical(final, label)
        if coverage is None:
            require(events == initial, f"{label} received additional SDK events; inspect its order lifecycle")
            require(net == 0 and all(row["State"] in terminal for row in seen.values()), f"{label} has outstanding exposure")
        orders[label] = len(seen)
    state, digest = router_state(final)
    require(not state["Commands"], "Unresolved router commands after the entry window")
    verify_registration(directory / "final-audit.json", case["instance"], case["primary"], case["followers"], case["contract"])
    result = {"status": "inconclusive", "reason": "No new physical orders observed during the declared entry window",
            "study": case["study"], "instance": registration["instance"], "existing_order_counts": orders,
            "final_router_sha256": digest}
    if coverage is not None:
        result.update(reason="No physical orders from this strategy during the declared entry window",
                      other_strategy_physical_orders=coverage["physical_orders"], account_net=coverage["account_net"])
    return result


def native_ownership(directory, phase, case, primary_orders):
    path = directory / (phase + ".attribution.journal")
    manifest = read(directory / (phase + ".attribution.manifest.json"))
    require(hashlib.sha256(path.read_bytes()).hexdigest() == manifest["sha256"], "Attribution journal checksum differs")
    owners = {}
    baseline = None
    ready = False
    for event in attribution_records(path):
        require((event["Profile"], event["Account"]) == (case["profile"], case["primary"]), "Unexpected observer account")
        if event["Event"] == "baseline_begin":
            require(not ready and baseline is None and event["Baseline"], "Attribution feed restarted")
            baseline = event["Baseline"]
        elif event["Event"] == "baseline_end":
            require(baseline and event["Baseline"] == baseline and not event["CoverageIncomplete"], "Invalid attribution baseline")
            ready = True
        elif ready:
            require(not event["CoverageIncomplete"] and event["Event"] != "coverage_gap", "Gap in recorded attribution")
            key = case["profile"] + "|" + case["primary"] + "|" + str(event["LocalOrderId"])
            if key not in primary_orders or event["State"] not in ACCEPTED_ORDER_STATES:
                continue
            sdk = primary_orders[key]
            require(event["OrderId"] == sdk["McId"] and event["BrokerId"] == sdk["BrokerId"] and
                    event["Generated"] == sdk["Generated"] and event["Name"] == sdk["RawName"] and
                    event["BrokerSymbol"] == sdk["BrokerSymbol"] and not event["Manual"], "Physical attribution identity differs")
            require(event["Strategy"] == case["study"] and event["Workspace"] == "AQMirrorQualification",
                    "The observed order belongs to a different installed signal or workspace")
            owner = (event["Workspace"], event["NativeChartId"], event["NativeStrategyId"])
            require(all(owner) and (key not in owners or owners[key] == owner), "Missing or changing native order owner")
            owners[key] = owner
    require(ready and owners.keys() == primary_orders.keys() and len(set(owners.values())) == 1,
            "Orders do not have one independently recorded chart, strategy and workspace owner")
    workspace, chart, strategy = next(iter(owners.values()))
    return {"workspace": workspace, "chart": chart, "strategy": strategy, "journal_sha256": manifest["sha256"]}


def accepted_order_history(initial, final, key):
    fields = ("Action", "BrokerSymbol", "Contract", "Category", "Quantity", "Stop", "Limit", "Tif", "Expiry")
    require(final[:len(initial)] == initial, "Physical journal changed since the ready snapshot")
    history = []
    for row in final[len(initial):]:
        require(row["Event"] not in ("start", "baseline-complete", "baseline_snapshot", "snapshot"),
                "SDK observer restarted during the trade")
        if row.get("BrokerKey") != key or row["State"] not in ACCEPTED_ORDER_STATES:
            continue
        terms = tuple(row[field] for field in fields)
        if not history or history[-1] != terms:
            history.append(terms)
    require(history, f"Missing accepted physical terms for {key}")
    return history


def verify_flat_initializations(before, after):
    """Compare complete flat account inventories across a pre-trade observer restart."""
    def inventory(rows):
        require(rows[0]["Event"] == "start" and rows[-1]["Event"] == "baseline-complete" and
                all(row["Net"] == 0 for row in rows), "The account was not flat throughout initialization")
        snapshots = {"snapshot": {}, "baseline_snapshot": {}}
        for row in rows[1:-1]:
            kind, key = row["Event"], row["BrokerKey"]
            require(kind in snapshots and key and key not in snapshots[kind] and row["State"] in
                    ("eTM_OS_Filled", "eTM_OS_Cancelled", "eTM_OS_Rejected"),
                    "Only complete inventories of previously settled orders can bridge a pre-trade restart")
            snapshots[kind][key] = (physical_fingerprint(row), *(row[k] for k in (
                "Contract", "Action", "Role", "Category", "Quantity", "Filled", "State", "Average", "Stop", "Limit",
                "Tif", "Expiry", "Oco", "RawName", "Manual")))
        require(snapshots["snapshot"] == snapshots["baseline_snapshot"], "The account changed during initialization")
        return snapshots["snapshot"]

    require(not router_state(before)[0]["Commands"] and not router_state(after)[0]["Commands"] and
            before["tail"] <= after["tail"], "Baseline captures contain unresolved or reversed router state")
    evidence = {}
    for label in ("SdkSource", "SdkA", "SdkB"):
        old, new = (physical_rows(stage, label) for stage in (before, after))
        previous, next_inventory = inventory(old), inventory(new)
        require(previous == next_inventory, "Previously settled physical orders changed on " + label)
        stamps = [int(re.fullmatch(r"/Date\((\d+)\)/", row["Utc"])[1]) for row in (old[0], new[0])]
        require(stamps[0] <= stamps[1], "The replacement observer predates the original")
        evidence[label] = {"orders": len(previous), "initial_start_ms": stamps[0], "active_start_ms": stamps[1]}
    return evidence


def combined_leader_leg(ticket_key, ticket, tickets, row):
    """Verify one of the two exact logical allocations of a filled paper market reversal."""
    physical = {item["Key"]: item["Value"] for item in ticket["LeaderPhysicalTerms"]}
    terms = physical[row["BrokerKey"]]
    peer_key = terms.get("ReversalPeer")
    peer = tickets.get(peer_key)
    require(peer is not None and ticket_key != peer_key and ticket["Desired"].get("ReversalPeer") == peer_key and
            peer["Desired"].get("ReversalPeer") == ticket_key and peer["LeaderKey"] == ticket["LeaderKey"] == row["BrokerKey"],
            "The combined reversal must retain both reciprocal authored legs")
    peer_terms = {item["Key"]: item["Value"] for item in peer["LeaderPhysicalTerms"]}.get(row["BrokerKey"])
    require(peer_terms and peer_terms.get("CombinedReversalQuantity") == terms["CombinedReversalQuantity"] == row["Quantity"] and
            terms["Quantity"] + peer_terms["Quantity"] == row["Filled"] == row["Quantity"] and
            terms["Side"] == peer_terms["Side"] and terms["Exit"] != peer_terms["Exit"] and
            terms["Kind"] == peer_terms["Kind"] == 0 and terms["Contract"] == peer_terms["Contract"] == row["Contract"] and
            terms["Tif"] == peer_terms["Tif"] == row["Tif"].removeprefix("eTM_TIF_") and
            not row["Manual"] and not row["Oco"] and row["Role"] == "eTM_OT_Entry" and
            row["Category"] == "eTM_OC_Market" and row["State"] == "eTM_OS_Filled",
            "The combined physical market order differs from its two accepted legs")
    for leg, accepted in ((ticket, terms), (peer, peer_terms)):
        key = row["BrokerKey"]
        require(leg["LeaderFilled"] == accepted["Quantity"] and
                {k["Key"]: k["Value"] for k in leg["LeaderFills"]}.get(key) == accepted["Quantity"] and
                {k["Key"]: k["Value"] for k in leg["LeaderFingerprints"]}.get(key) == physical_fingerprint(row),
                "Either combined reversal allocation disagrees with the physical generation or fill quantity")
    closing, opening = (terms, peer_terms) if terms["Exit"] else (peer_terms, terms)
    require(closing["Trade"].isdigit() and opening["Trade"].isdigit() and int(opening["Trade"]) == int(closing["Trade"]) + 1,
            "The combined reversal legs must belong to consecutive episodes")
    return (peer_key if terms["Exit"] else ticket_key), terms["Quantity"]


def verify_shared_order_coverage(directory, first, last, *, independent_fills=False, combined_reversal=False):
    """Reconcile a batch of paper strategies from a flat start, including an offsetting shared account."""
    declaration = read(directory / "manifest.json")
    sources = declaration.get("signals") or declaration["sources"]
    require(hashlib.sha256((directory / "AQMirrorQualification.wsp").read_bytes()).hexdigest() ==
            declaration["workspace_sha256"], "Shared paper workspace changed")
    start, end = read(directory / (first + ".json")), read(directory / (last + ".json"))
    initialization = None
    # Arming the primary chart can restart its account studies. Keep both
    # initializations. Enforce continuous raw records from the second one for
    # every subsequent working order, intervention and execution.
    if first == "baseline" and (directory / "armed-flat.json").exists():
        armed = read(directory / "armed-flat.json")
        initialization = verify_flat_initializations(start, armed)
        start = armed
    state, digest = router_state(end)
    require(not state["Commands"], "Await settled order acknowledgements")
    labels = {"AQ QUAL LEADER": "SdkSource", "AQ QUAL FOLLOWER A": "SdkA", "AQ QUAL FOLLOWER B": "SdkB"}
    streams, new, physical_nets = {}, {}, {}
    filled_by_account = dict.fromkeys(labels, 0)
    for account, label in labels.items():
        initial, final = physical_rows(start, label), physical_rows(end, label)
        require(initial[-1]["Net"] == 0 and final[:len(initial)] == initial, "Missing flat, continuous account baseline")
        prior = {row["BrokerKey"]: row for row in initial if row.get("BrokerKey")}
        require(all(row["State"] in ("eTM_OS_Filled", "eTM_OS_Rejected", "eTM_OS_Cancelled") for row in prior.values()),
                "A physical order was working at the start of the batch")
        changes = final[len(initial):]
        require(all(row["Event"] not in ("start", "baseline-complete", "baseline_snapshot", "snapshot") for row in changes),
                "Account observer restarted during the batch")
        for row in changes:
            before = prior.get(row.get("BrokerKey"))
            if before:
                require(physical_fingerprint(before) == physical_fingerprint(row) and
                        all(before[k] == row[k] for k in ("State", "Filled", "Average", "Quantity", "Action", "Stop", "Limit")),
                        "A pre-existing physical order changed")
        streams[account] = initial, final
        new[account] = {row["BrokerKey"]: row for row in changes if row.get("BrokerKey") and row["BrokerKey"] not in prior}
        physical_nets[account] = final[-1]["Net"]
    consumed, reports = {}, {}
    primary_groups, follower_groups = {}, {}
    routes = reviewed_routes(directory, last, start, end, state, digest)

    def verify_route(route, instance, primary, follower):
        context = route.get("SourceContext") or {}
        require(route["Destination"] == declaration["profile"] + "|" + follower and context.get("Account") == primary and
                context.get("Profile") == declaration["profile"] and context["Contract"]["Symbol"] == declaration["contract"],
                "Registered source or destination differs from the declared batch")
        totals, pairs, combined = {}, {}, {}
        tickets = {item["Key"]: item["Value"] for item in route["Tickets"]}
        for item in route["Tickets"]:
            ticket = item["Value"]
            desired = ticket["Desired"]
            owned = []
            for side, account in (("Leader", primary), ("Follower", follower)):
                ids = {v["Key"]: v["Value"] for v in ticket[side + "Fingerprints"] if v["Key"] in new[account]}
                fills = {v["Key"]: v["Value"] for v in ticket[side + "Fills"]}
                physical_orders = []
                for key, fingerprint in ids.items():
                    row = new[account][key]
                    primary_key, leg_filled = item["Key"], row["Filled"]
                    if side == "Leader" and combined_reversal and any(term["Key"] == key and term["Value"].get("CombinedReversalQuantity")
                                                                     for term in ticket["LeaderPhysicalTerms"]):
                        primary_key, leg_filled = combined_leader_leg(item["Key"], ticket, tickets, row)
                        combined[item["Key"]] = {"primary_order": key, "opening": primary_key, "filled": leg_filled}
                    require(physical_fingerprint(row) == fingerprint and leg_filled == fills.get(key, 0)
                            and row["Contract"] == desired["Contract"] and row["BrokerSymbol"] == declaration["contract"],
                            "Physical identity, cumulative execution or contract disagrees with the ledger")
                    if side == "Leader":
                        raw = ("AQ" + wire_token(instance)[:6] + "_" + wire_token(primary_key) if desired["NativeKind"] is None
                               else ("Stop Loss", "Profit Target", "End of Day Exit")[desired["NativeKind"]])
                        require(row["RawName"] == raw and not row["Manual"] and
                                row["Role"] == ("eTM_OT_Exit" if desired["Exit"] and item["Key"] not in combined else "eTM_OT_Entry"),
                                "The primary physical order disagrees with its authored role")
                    require(row["Action"] == ("eTM_OA_Buy" if desired["Side"] == 1 else "eTM_OA_Sell"),
                            "Order direction disagrees with the selected strategy")
                    owner = (instance, primary_key, side)
                    if key in consumed:
                        require(side == "Leader" and consumed[key] == owner, "Physical order allocated twice")
                    else:
                        consumed[key] = owner
                        filled_by_account[account] += desired["Side"] * row["Filled"]
                    physical_orders.append({**row, "Filled": leg_filled} if leg_filled != row["Filled"] else row)
                owned.append(sorted(physical_orders, key=lambda row: row["Detail"].rsplit("|", 1)[-1]))
            if not any(owned):
                continue
            require(all(owned) and desired["Instance"] == instance and not ticket["Correction"],
                    "Missing strategy order on one side or unexpected corrective action")
            def lifecycle(account, orders):
                # Physical IDs and broker OCO IDs are specific to each account.
                if independent_fills:
                    return [(accepted_order_history(*streams[account], r["BrokerKey"]), bool(r["Oco"])) for r in orders]
                return [(accepted_order_history(*streams[account], r["BrokerKey"]), r["State"], r["Filled"], bool(r["Oco"]))
                        for r in orders]
            if item["Key"] in combined:
                require(len(owned[0]) == len(owned[1]) == 1, "A combined reversal must reconcile to one exact follower market order per leg")
                leader_history = accepted_order_history(*streams[primary], owned[0][0]["BrokerKey"])
                follower_history = accepted_order_history(*streams[follower], owned[1][0]["BrokerKey"])
                quantity = combined[item["Key"]]["filled"]
                require(len(leader_history) == len(follower_history) == 1 and
                        tuple(leader_history[0][:4]) + (quantity,) + tuple(leader_history[0][5:]) == tuple(follower_history[0]) and
                        owned[1][0]["State"] == "eTM_OS_Filled" and owned[1][0]["Filled"] == quantity and not owned[1][0]["Oco"],
                        "The follower market terms or fill differ from the combined reversal allocation")
            else:
                require(lifecycle(primary, owned[0]) == lifecycle(follower, owned[1]), "Accepted order lifecycle differs: " + item["Key"])
            for lead, follow in zip(*owned):
                if lead["Oco"]:
                    lg, fg = (primary, lead["Oco"]), (follower, follow["Oco"])
                    require(primary_groups.setdefault((lg, follower), fg) == fg and follower_groups.setdefault(fg, lg) == lg,
                            "Independent OCO groups were merged or split on a paper account")
            episode = instance + "/" + desired["Trade"]
            total = totals.setdefault(episode, [0, 0])
            for index, orders in enumerate(owned):
                total[index] += desired["Side"] * sum(row["Filled"] for row in orders)
            pairs[item["Key"]] = [[row["BrokerKey"] for row in orders] for orders in owned]
        for episode, net in totals.items():
            trade, = [t["Value"] for t in route["Trades"] if t["Key"] == episode]
            require(net == [trade["LeaderNet"], trade["FollowerNet"]] and not any(trade[field] for field in
                    ("External", "AwaitingJoin", "Detached")) and not route["Paused"] and not route["Disconnected"],
                    "Independent trade executions disagree with the strategy ledger or require review")
        result = {"instance": instance, "trades": totals, "physical_order_ids": pairs}
        if combined:
            for key, leg in combined.items():
                if key == leg["opening"]:
                    continue
                opening = combined.get(leg["opening"])
                require(opening and opening["primary_order"] == leg["primary_order"], "The combined reversal is missing its mapped opposite entry")
                close_id, opening_id = pairs[key][1][0], pairs[leg["opening"]][1][0]
                _, history = streams[follower]
                close_fills = [index for index, row in enumerate(history) if row.get("BrokerKey") == close_id and row["State"] == "eTM_OS_Filled"]
                entries = [index for index, row in enumerate(history) if row.get("BrokerKey") == opening_id and row["State"] in ACCEPTED_ORDER_STATES]
                require(close_fills and entries and min(close_fills) < min(entries),
                        "The new follower episode was accepted before its prior episode closed")
            result["combined_leader_legs"] = combined
        return result

    for name, source in sources.items():
        instance, primary = source["instance"], source["primary"]
        matching = [r for r in routes if r["Instance"] == instance and not r["Disabled"]]
        if not matching:
            continue  # Any physical orders it generated must still be accounted for below.
        followers = source["followers"]
        expected = [declaration["profile"] + "|" + account for account in followers]
        actual = {r["Destination"]: r for r in matching}
        require(followers and primary not in followers and len(set(expected)) == len(expected) == len(matching) and
                set(actual) == set(expected), "Registered follower accounts differ from the declaration")
        by_follower = {account: verify_route(actual[destination], instance, primary, account)
                       for account, destination in zip(followers, expected)}
        first_route = by_follower[followers[0]]
        if len(followers) == 1:
            reports[name] = first_route
        else:
            leader_orders = {key: ids[0] for key, ids in first_route["physical_order_ids"].items()}
            for observed in by_follower.values():
                same_primary_net = {trade: net[0] for trade, net in observed["trades"].items()} == {
                    trade: net[0] for trade, net in first_route["trades"].items()}
                require({key: ids[0] for key, ids in observed["physical_order_ids"].items()} == leader_orders and
                        observed.get("combined_leader_legs") == first_route.get("combined_leader_legs") and
                        (same_primary_net if independent_fills else observed["trades"] == first_route["trades"]),
                        "Follower ledgers disagree about the primary episode")
            reports[name] = {"instance": instance, "followers": by_follower}
    require(set(consumed) == {key for orders in new.values() for key in orders} and filled_by_account == physical_nets,
            "Unallocated physical orders or exposure remain in the batch")
    result = {"scope": "Shared paper account order and execution coverage", "observed_activity": bool(consumed),
            "start": first, "end": last,
            "strategies": reports, "account_net": physical_nets, "physical_orders": len(consumed), "journal_sha256": digest}
    if initialization is not None:
        result.update(continuous_start="armed-flat", pre_trade_inventories=initialization)
    return result


def verify_working_time_in_force(directory, first, last, tif, expiry_date):
    """Require the declared TIF on one still-working authored order and its two copies."""
    declaration = read(directory / "manifest.json")
    require(declaration["profile"] == "AQ Mirror Qualification" and declaration["contract"] == "MNQZ6" and
            (tif == "GTD") == (expiry_date is not None), "The paper TIF or expiry date is incomplete")
    result = verify_shared_order_coverage(directory, first, last)
    require(result["physical_orders"] == 3 and all(net == 0 for net in result["account_net"].values()),
            "Expected one unfilled paper order per account")
    stage = read(directory / (last + ".json"))
    captured = {}
    expiry = None
    for label in ("SdkSource", "SdkA", "SdkB"):
        net, orders = physical(stage, label)
        working = [row for row in orders.values() if row["State"] not in
                   ("eTM_OS_Filled", "eTM_OS_Cancelled", "eTM_OS_Rejected")]
        require(net == 0 and len(working) == 1, "Expected a single working order on " + label)
        row, = working
        require(row["State"] == "eTM_OS_Submitted" and row["Category"] in ("eTM_OC_Limit", "eTM_OC_StopLimit") and
                row["Quantity"] == 1 and not row["Filled"] and row["Tif"] == "eTM_TIF_" + tif,
                "Physical order does not have the declared working TIF on " + label)
        if label == "SdkSource":
            expiry = row["Expiry"]
            if expiry_date is not None:
                stamp = re.fullmatch(r"/Date\((\d+)(?:[+-]\d{4})?\)/", expiry or "")
                require(stamp is not None and datetime.fromtimestamp(int(stamp[1]) / 1000,
                        ZoneInfo("America/Chicago")).date() == expiry_date, "Working leader GTD date differs from the declaration")
            else:
                require(expiry is None, "The working non-GTD order carries an expiry")
        require(row["Expiry"] == expiry, "The accepted follower expiry differs from the leader")
        captured[label] = row["BrokerKey"]
    return {"time_in_force": tif, "working_expiry": expiry, "working_orders": captured, "coverage": result}


def verify_target_before_stop(directory, signal, first, last):
    """Report a matched physical target exit alongside an unmapped cancelled source stop."""
    case = read(directory / signal / "expected-native-lifecycle.json")
    declaration = read(directory / "manifest.json")
    selected = declaration["signals"][signal]
    require(hashlib.sha256((directory / "AQMirrorQualification.wsp").read_bytes()).hexdigest() == declaration["workspace_sha256"] and
            all(case[field] == selected[field] for field in ("instance", "primary", "followers", "study")) and
            case["profile"] == declaration["profile"] and case["contract"] == declaration["contract"],
            "The signal or workspace differs from its paper declaration")
    start, end = [read(directory / (stage + ".json")) for stage in (first, last)]
    state, digest = router_state(end)
    require(not state["Commands"] and not end["commands"], "Resolve all pending commands first")
    require(case["primary"] == "AQ QUAL LEADER" and case["followers"] == ["AQ QUAL FOLLOWER A"],
            "Expected a selected signal on the dedicated leader and follower A")
    changes, streams = {}, {}
    for label in ("SdkSource", "SdkA", "SdkB"):
        before, after = physical_rows(start, label), physical_rows(end, label)
        require(after[:len(before)] == before and before[-1]["Net"] == after[-1]["Net"] == 0,
                "Expected continuous, independently flat account boundaries")
        known = {row["BrokerKey"]: row for row in before if row.get("BrokerKey")}
        fresh = {}
        for row in after[len(before):]:
            require(row["Event"] not in ("start", "baseline-complete", "baseline_snapshot", "snapshot"), "Account observer restarted")
            key = row.get("BrokerKey")
            if key in known:
                require(physical_fingerprint(row) == physical_fingerprint(known[key]) and all(
                    row[field] == known[key][field] for field in ("State", "Filled", "Average", "Quantity", "Action", "Stop", "Limit")),
                    "An older physical order changed")
            elif key:
                fresh[key] = row
        changes[label], streams[label] = fresh, (before, after)
    source, follower = changes["SdkSource"], changes["SdkA"]
    require(len(source) == 3 and len(follower) == 2 and not changes["SdkB"], "Unexpected scope or extra physical order")
    owner = native_ownership(directory / signal, last, case, source)
    routes = reviewed_routes(directory, last, start, end, state, digest)
    route, = [r for r in routes if r["Instance"] == case["instance"] and
              r["Destination"] == case["profile"] + "|" + case["followers"][0] and not r["Disabled"]]
    require(not route["Paused"] and not route["Disconnected"], "The follower needs recovery")
    legs, episodes, used = {}, set(), set()
    for item in route["Tickets"]:
        ticket = item["Value"]
        key = ticket["LeaderKey"]
        if key not in source:
            continue
        leader = source[key]
        category = leader["Category"]
        require(category not in legs and not ticket["Correction"] and not leader["Manual"] and
                leader["RawName"] == "AQ" + wire_token(case["instance"])[:6] + "_" + wire_token(item["Key"]) and
                dict((r["Key"], r["Value"]) for r in ticket["LeaderFingerprints"]).get(key) == physical_fingerprint(leader),
                "Unproven source order identity")
        desired = ticket["Desired"]
        require(leader["Quantity"] == desired["Quantity"] == 1 and
                desired["Exit"] == (category != "eTM_OC_Market") and leader["Contract"] == desired["Contract"] and
                leader["BrokerSymbol"] == case["contract"], "Unexpected side of trade, size or contract")
        episodes.add(desired["Trade"])
        mapped = ticket["FollowerKey"]
        if category == "eTM_OC_Stop":
            require(leader["State"] == "eTM_OS_Cancelled" and leader["Filled"] == 0 and mapped is None and
                    not ticket["FollowerFills"] and not ticket["FollowerFingerprints"], "Expected an unfilled source-only stop")
        else:
            require(mapped in follower and mapped not in used, "Missing or reused follower order")
            used.add(mapped)
            row = follower[mapped]
            require(row["State"] == leader["State"] == "eTM_OS_Filled" and row["Filled"] == leader["Filled"] == 1 and
                    dict((v["Key"], v["Value"]) for v in ticket["FollowerFingerprints"]).get(mapped) == physical_fingerprint(row) and
                    accepted_order_history(*streams["SdkSource"], key) == accepted_order_history(*streams["SdkA"], mapped),
                    "The follower execution has different order terms or identity")
        legs[category] = (key, mapped)
    require(set(legs) == {"eTM_OC_Market", "eTM_OC_Stop", "eTM_OC_Limit"} and len(episodes) == 1 and used == set(follower),
            "Order inventory or episode attribution differs")
    entry, target, stop = [source[legs[k][0]] for k in ("eTM_OC_Market", "eTM_OC_Limit", "eTM_OC_Stop")]
    require(entry["Action"] != target["Action"] == stop["Action"] and target["Oco"] and target["Oco"] == stop["Oco"],
            "Expected linked opposing primary exits")
    trade, = [t["Value"] for t in route["Trades"] if t["Key"] == case["instance"] + "/" + next(iter(episodes))]
    require(trade["Terminal"] and trade["LeaderNet"] == trade["FollowerNet"] == 0 and not trade["External"] and not trade["Detached"],
            "Executed orders did not settle this strategy trade")
    def observed(label, key, states):
        before, after = streams[label]
        return min(int(re.fullmatch(r"/Date\((\d+)(?:[+-]\d+)?\)/", row["Utc"])[1])
                   for row in after[len(before):] if row.get("BrokerKey") == key and row["State"] in states)
    fill = ["eTM_OS_Filled"]
    source_fill = observed("SdkSource", target["BrokerKey"], fill)
    stop_working = observed("SdkSource", stop["BrokerKey"], ["eTM_OS_Submitted"])
    require(source_fill < stop_working <= observed("SdkSource", stop["BrokerKey"], ["eTM_OS_Cancelled"]),
            "The primary stop was observed working before the target executed")
    follower_target = follower[legs["eTM_OC_Limit"][1]]
    return {"scope": "Paper target matched; source stop acknowledged after primary target fill",
            "complete_bracket_mirrored": False, "follower_stop_submitted": False, "both_accounts_flat": True,
            "instance": case["instance"], "episode": trade["Key"], "execution_reference": "independent observer timestamps",
            "target_limit": target["Limit"], "leader_target_fill": target["Average"], "follower_target_fill": follower_target["Average"],
            "leader_target_to_stop_working_ms": stop_working - source_fill,
            "leader_to_follower_target_fill_ms": observed("SdkA", follower_target["BrokerKey"], fill) - source_fill,
            "legs": legs, "owner": owner, "journal_sha256": digest}


REVERSAL_NATIVE_EXITS = {
    "StopLoss": ("eTM_OC_Stop", "Stop", -1),
    "ProfitTarget": ("eTM_OC_Limit", "Limit", 1),
}


def verify_reversal_native_basis(directory, stage, capture, source, current, opening, distances):
    """Tie the retained opening basis to the physical reversal and resting native exits."""
    primary = source["primary"]
    leader_id, episode, side, quantity = current[opening][primary]
    physical_orders = physical(capture, "SdkSource")[1]
    combined = physical_orders[leader_id]
    state, digest = router_state(capture)
    baseline = read(directory / "armed-flat.json")
    routes = reviewed_routes(directory, stage, baseline, capture, state, digest)
    routes = {r["Destination"]: r for r in routes if r["Instance"] == source["instance"] and not r["Disabled"]}
    trade_key = source["instance"] + "/" + episode
    bases = {}
    primary_exits = {}
    for follower in source["followers"]:
        route = routes[combined["Profile"] + "|" + follower]
        trade, = [item["Value"] for item in route["Trades"] if item["Key"] == trade_key]
        tick = Decimal(str(route["SourceContext"]["Contract"]["Tick"]))
        allocations = [item["Value"] for item in route["Tickets"] if item["Value"]["LeaderKey"] == leader_id]
        by_role = {item["Desired"]["Exit"]: item for item in allocations}
        require(len(allocations) == 2 and set(by_role) == {False, True}, "Two retained price allocations are required")
        entry, close = by_role[False], by_role[True]
        observed = re.fullmatch(r"/Date\((\d+)\)/", entry.get("StrategyBrokerBasisUtc") or "")
        fill = re.fullmatch(r"/Date\((\d+)\)/", entry.get("LeaderEventUtc") or "")
        require(observed and fill and 0 <= int(observed[1]) - int(fill[1]) <= trade["Policy"]["CommandTimeoutMs"] and
                entry["StrategyBrokerBasisUtc"] == close.get("StrategyBrokerBasisUtc") and
                not entry.get("UnpricedLeaderFilled") and not close.get("UnpricedLeaderFilled"),
                "Missing or stale strategy broker price basis for the combined fill")
        require(entry["Desired"]["Trade"] == episode and entry["LeaderFilled"] == quantity and
                entry["LeaderFilled"] + close["LeaderFilled"] == combined["Filled"] and tick.is_finite() and tick > 0,
                "The priced reversal allocations disagree with the declared trade")
        values = [{value["Key"]: Decimal(str(value["Value"])) for value in leg["LeaderValues"]} for leg in (entry, close)]
        require(all(set(value) == {leader_id} and value[leader_id].is_finite() and value[leader_id] > 0 for value in values),
                "Missing or invalid price allocation for the combined physical order")
        opening_value, closing_value = (value[leader_id] for value in values)
        total = Decimal(str(combined["Average"])) * combined["Filled"] / tick
        require(total.is_finite() and abs(total - opening_value - closing_value) <= Decimal("0.000001"),
                "The two leg prices do not add up to the physical fill value")
        opening_ticks = opening_value / quantity
        for kind, distance in distances.items():
            _, field, offset = REVERSAL_NATIVE_EXITS[kind]
            key = current["native:" + kind][primary][0]
            row = physical_orders[key]
            require(Decimal(str(row[field])) == (opening_ticks + side * distance * offset) * tick,
                    "The physical native exit price differs from the proved opening basis")
            primary_exits[kind] = key
        bases[follower] = (opening_ticks, int(observed[1]))
    require(len(set(bases.values())) == 1, "Follower ledgers disagree about the leader opening price")
    opening_ticks, observed_ms = next(iter(bases.values()))
    owner = native_ownership(directory, stage, {
        "profile": combined["Profile"], "primary": primary, "study": source["study"],
    }, {key: physical_orders[key] for key in (leader_id, *primary_exits.values())})
    return {"opening_average_ticks": str(opening_ticks), "basis_observed_utc_ms": observed_ms,
            "leader_native_orders": primary_exits, "owner": owner}


def verify_market_reversal(directory, entered, reversed_stage=None, flattened=None, *, before_native=False):
    """Verify each observed leg of a reversal in order, through the last supplied stage."""
    require(entered and (not flattened or reversed_stage), "Reversal stages must start with the entry and proceed in order")
    declaration = read(directory / "manifest.json")
    spec = declaration["reversal"]
    name, side = spec["source"], spec["initial_side"]
    initial, opposite = spec["initial_quantity"], spec["opposite_quantity"]
    initial_type = spec.get("initial_order_type", "Market")
    distances = spec.get("native_exit_ticks", {})
    require(side in (-1, 1) and initial in (1, 2) and opposite in (1, 2), "Unexpected paper reversal size or side")
    require(initial_type in ("Market", "Limit"), "Expected a market or limit opening order")
    source = declaration["sources"][name]
    instance = source["instance"]
    require(isinstance(distances, dict) and all(kind in REVERSAL_NATIVE_EXITS and type(ticks) is int and ticks > 0
                                               for kind, ticks in distances.items()) and
            (not distances or spec.get("allow_combined_primary") is True and source.get("study")),
            "A native exit declaration needs positive whole-tick offsets and a combined paper reversal source")
    if before_native:
        require(distances and reversed_stage and not flattened, "A pre-native check needs an unclosed declared reversal")
        distances = {}
    require(source["primary"] == "AQ QUAL LEADER" and set(source["followers"]) == {"AQ QUAL FOLLOWER A", "AQ QUAL FOLLOWER B"},
            "The reversal requires the declared dedicated primary and both followers")
    entry, other_entry = ("Q.Long", "Q.Short") if side == 1 else ("Q.Short", "Q.Long")
    if initial_type == "Limit":
        entry = "Q.LimitLong" if side == 1 else "Q.LimitShort"
    close, other_close = ("Q.CloseLong", "Q.CloseShort") if side == 1 else ("Q.CloseShort", "Q.CloseLong")
    steps = [(entered, side * initial, [(entry, side, initial)])]
    if reversed_stage:
        native_legs = [("native:" + kind, side, opposite) for kind in distances]
        steps.append((reversed_stage, -side * opposite, [(close, -side, initial), (other_entry, -side, opposite), *native_legs]))
    if flattened:
        steps.append((flattened, 0, [(other_close, side, opposite)]))
    labels = {"AQ QUAL LEADER": "SdkSource", "AQ QUAL FOLLOWER A": "SdkA", "AQ QUAL FOLLOWER B": "SdkB"}
    episodes, seen, rows = {}, {}, []
    shared_reversal = None
    native_basis = None
    native_terms = {}
    for stage, net, additions in steps:
        options = {"combined_reversal": True} if spec.get("allow_combined_primary") else {}
        proof = verify_shared_order_coverage(directory, "armed-flat", stage, **options)
        routes = proof["strategies"][name]["followers"]
        require(set(routes) == set(source["followers"]) and all(value == net for value in proof["account_net"].values()),
                "Physical account position differs from the expected reversal stage")
        capture = read(directory / (stage + ".json"))
        orders = {account: physical(capture, label)[1] for account, label in labels.items()}
        current = {}
        for follower, route in routes.items():
            for key, (leader_ids, follower_ids) in route["physical_order_ids"].items():
                owner, episode, leg = key.split("/")
                require(owner == instance and episode.isdigit() and len(leader_ids) == len(follower_ids) == 1,
                        "A reversal leg must have one mapped physical order on each account")
                leg = leg.split("#")[0]
                destinations = current.setdefault(leg, {})
                category = "eTM_OC_" + (initial_type if leg == entry else "Market")
                native_kind = leg.removeprefix("native:") if leg.startswith("native:") else None
                for account, ids in ((source["primary"], leader_ids), (follower, follower_ids)):
                    row = orders[account][ids[0]]
                    require(row["Action"] in ("eTM_OA_Buy", "eTM_OA_Sell"), "Unexpected reversal order side")
                    if native_kind:
                        require(native_kind in distances and row["Category"] == REVERSAL_NATIVE_EXITS[native_kind][0] and
                                row["State"] == ("eTM_OS_Cancelled" if stage == flattened else "eTM_OS_Submitted") and
                                row["Filled"] == 0 and row["Quantity"] == opposite, "Unexpected native reversal exit status or terms")
                    else:
                        require(row["Category"] == category and row["State"] == "eTM_OS_Filled" and row["Filled"] == row["Quantity"],
                                "Expected a fully executed " + category.removeprefix("eTM_OC_").lower() + " leg")
                    action = 1 if row["Action"] == "eTM_OA_Buy" else -1
                    combined = route.get("combined_leader_legs", {}).get(key) if account == source["primary"] else None
                    if combined is not None:
                        require(options and leg in (close, other_entry) and combined["primary_order"] == ids[0],
                                "A combined physical order can cover only the declared reversal legs")
                        require(shared_reversal in (None, ids[0]), "The reversal has more than one combined primary order")
                        shared_reversal = ids[0]
                    allocated = row["Quantity"] if native_kind else row["Filled"]
                    if combined:
                        allocated = combined["filled"]
                    value = (ids[0], episode, action, allocated)
                    require(destinations.setdefault(account, value) == value, "A reversal leg was remapped or duplicated")
        require(set(current) == set(seen) | {leg for leg, _, _ in additions} and
                all(current[leg] == old for leg, old in seen.items()), "Unexpected, missing or modified reversal leg")
        for leg, direction, quantity in additions:
            values = current[leg]
            require(set(values) == set(labels) and all(value[2:] == (direction, quantity) for value in values.values()),
                    "Wrong quantity, side or account on a reversal leg")
            leg_episodes = {value[1] for value in values.values()}
            require(len(leg_episodes) == 1, "Followers assigned the leg to different episodes")
            episodes[leg] = leg_episodes.pop()
        if close in episodes:
            require(episodes[close] == episodes[entry] and int(episodes[other_entry]) == int(episodes[entry]) + 1,
                    "The close and opposite entry must belong to consecutive, separate strategy trades")
        if other_close in episodes:
            require(episodes[other_close] == episodes[other_entry], "Final exit closed the wrong strategy trade")
        if before_native and stage == reversed_stage:
            require(shared_reversal is not None, "The pre-native checkpoint requires the combined physical reversal")
            native_basis = verify_reversal_native_basis(directory, stage, capture, source, current, other_entry, {})
        if distances and stage in (reversed_stage, flattened):
            baseline = read(directory / "armed-flat.json")
            for account, label in labels.items():
                account_rows = physical_rows(capture, label)
                initial_rows = physical_rows(baseline, label)
                exits = [current["native:" + kind][account][0] for kind in distances]
                for key in exits:
                    terms = accepted_order_history(initial_rows, account_rows, key)
                    require(len(terms) == 1 and native_terms.setdefault((account, key), terms) == terms,
                            "Unexpected amendment to the resting reversal exit")
                if stage == flattened:
                    continue
                opening_id = current[other_entry][account][0]
                filled_at = next((i for i, row in enumerate(account_rows)
                                  if row.get("BrokerKey") == opening_id and row["State"] == "eTM_OS_Filled"), None)
                for key in exits:
                    working_at = next((i for i, row in enumerate(account_rows)
                                       if row.get("BrokerKey") == key and row["State"] == "eTM_OS_Submitted"), None)
                    require(filled_at is not None and working_at is not None and filled_at < working_at,
                            "A native exit was working before the new position filled")
                if len(exits) == 2:
                    first, second = (orders[account][key]["Oco"] for key in exits)
                    require(first and first == second, "The native reversal bracket must share one OCO group per account")
            if stage == reversed_stage:
                require(shared_reversal and all(episodes["native:" + kind] == episodes[other_entry] for kind in distances),
                        "Native exits must belong to the new combined reversal episode")
                native_basis = verify_reversal_native_basis(directory, stage, capture, source, current, other_entry, distances)
        seen = current
        rows.append({"stage": stage, "net": net, "physical_orders": proof["physical_orders"], "journal_sha256": proof["journal_sha256"]})
    result = {"source": instance, "stages": rows, "legs": seen}
    if initial_type == "Limit":
        result["initial_order_type"] = initial_type
    if shared_reversal is not None:
        result["combined_primary_order"] = shared_reversal
    if before_native:
        result["native_exits_pending"] = True
        result["pre_native_basis"] = native_basis
    elif native_basis is not None:
        result["native_after_reversal"] = native_basis
    return result


def verified_partial_fills(initial, final, orders):
    """Find intermediate fills on the same physical orders reconciled at the final capture."""
    require(final[:len(initial)] == initial, "Partial fill has no continuous physical baseline")
    observed = {}
    for row in final[len(initial):]:
        key = row.get("BrokerKey")
        if key not in orders or row["State"] not in WORKING_ORDER_STATES:
            continue
        if row["State"] == "eTM_OS_Submitted" and not 0 < row["Filled"] < row["Quantity"]:
            continue
        settled = orders[key]
        fingerprint = physical_fingerprint(row)
        require(fingerprint == physical_fingerprint(settled), "Partial fill belongs to a different physical order")
        require(0 < row["Filled"] < row["Quantity"] and row["Filled"] <= settled["Filled"] and (row["Average"] or 0) > 0,
                "Invalid intermediate cumulative fill")
        # Several callbacks can describe the same cumulative fill. Keep its first
        # occurrence and retain later cumulative quantities on that order.
        observed.setdefault((key, row["Filled"]), {
            "broker_key": key, "fingerprint": fingerprint, "utc": row["Utc"], "quantity": row["Quantity"],
            "filled": row["Filled"], "average": row["Average"], "final_state": settled["State"], "final_filled": settled["Filled"],
        })
    return list(observed.values())


def verify_signal_orders(directory, signal, first, last, *, require_partial_fill=False, independent_fills=False):
    """Identify each primary order in a shared-account batch with the independent chart observer."""
    independent_fills = independent_fills or require_partial_fill
    coverage = verify_shared_order_coverage(directory, first, last, independent_fills=independent_fills)
    declaration = read(directory / "manifest.json")
    source = declaration["signals"][signal]
    case = read(directory / signal / "expected-native-lifecycle.json")
    require(all(case[k] == source[k] for k in ("study", "instance", "primary", "followers")) and
            all(case[k] == declaration[k] for k in ("profile", "contract")), "Signal declaration differs from workspace")
    selected = coverage["strategies"][signal]
    require(selected["instance"] == case["instance"], "The selected signal instance differs")
    last_stage = read(directory / (last + ".json"))
    labels = {"AQ QUAL LEADER": "SdkSource", "AQ QUAL FOLLOWER A": "SdkA", "AQ QUAL FOLLOWER B": "SdkB"}
    _, all_orders = physical(last_stage, labels[case["primary"]])
    routes = selected.get("followers") or {case["followers"][0]: selected}
    primary_route = next(iter(routes.values()))
    pairs = primary_route["physical_order_ids"]
    require(pairs, "The selected signal has no matched physical orders in this observation")
    orders = {key: all_orders[key] for leader, _ in pairs.values() for key in leader}
    owner = native_ownership(directory / signal, last, case, orders)
    fields = ("Category", "Action", "Quantity", "Filled", "Stop", "Limit", "Tif", "State", "Average", "Generated", "Oco")
    followers = {}
    physical_orders = {case["primary"]: orders}
    for account, route in routes.items():
        _, inventory = physical(last_stage, labels[account])
        physical_orders[account] = {key: inventory[key] for _, ids in route["physical_order_ids"].values() for key in ids}
        followers[account] = {key: {field: row[field] for field in fields} for key, row in physical_orders[account].items()}
    result = {"study": case["study"], "instance": selected["instance"], "stage": last, "chart_owner": owner,
              "route_journal_sha256": coverage["journal_sha256"], "trades": primary_route["trades"],
              "pairs": pairs if len(routes) == 1 else {k: r["physical_order_ids"] for k, r in routes.items()},
              "leader_orders": {key: {field: row[field] for field in fields} for key, row in orders.items()},
              "follower_orders": followers}
    if independent_fills:
        initial = read(directory / (coverage.get("continuous_start", first) + ".json"))
        partials = {
            account: verified_partial_fills(physical_rows(initial, labels[account]),
                                           physical_rows(last_stage, labels[account]), account_orders)
            for account, account_orders in physical_orders.items()
        }
        if require_partial_fill:
            require(any(partials.values()), "No independently observed partial fill on a reconciled strategy order")
        result["partial_fills"] = partials
        result["trades_by_follower"] = {account: route["trades"] for account, route in routes.items()}
    return result


def shared_strategy_coverage(directory, phase, shared_stage, case):
    batch = shared_stage.parent
    require((directory / "AQMirrorQualification.wsp").read_bytes() == (batch / "AQMirrorQualification.wsp").read_bytes()
            and read(Path(case["workspace_manifest"])) == read(batch / "manifest.json"), "Different shared workspace declaration")
    for local, source in (("baseline", batch / "baseline.json"), (phase, shared_stage)):
        captured, original = read(directory / (local + ".json")), read(source)
        require(captured["sdk"] == original["sdk"] and captured["router"] == original["router"] and
                captured["tail"] == original["tail"], "Strategy and shared captures refer to different observations")
    coverage = verify_shared_order_coverage(batch, "baseline", shared_stage.stem)
    selected, = [s for s in coverage["strategies"].values() if s["instance"] == case["instance"]]
    return coverage, selected


def verify_native_bracket(directory, phase, shared_stage=None, *, baseline_stage="baseline"):
    case = read(directory / "expected-native-lifecycle.json")
    labels = {"AQ QUAL LEADER": "SdkSource", "AQ QUAL FOLLOWER A": "SdkA", "AQ QUAL FOLLOWER B": "SdkB"}
    require(len(case["followers"]) == 1, "This scenario requires one follower")
    primary, follower = case["primary"], case["followers"][0]
    require(primary != follower, "The two paper accounts must be distinct")
    require(baseline_stage == "baseline" or baseline_stage == "ready" and shared_stage is None,
            "The bracket observation requires a verified baseline stage")
    baseline = read(directory / (baseline_stage + ".json"))
    stage = read(directory / (phase + ".json"))
    registration = verify_registration(directory / "ready.json", case["instance"], primary, [follower], case["contract"])
    state, digest = router_state(stage)
    require(not state["Commands"], "The route has unsettled commands")
    selected_ids = None
    review_directory, review_phase = directory, phase
    if shared_stage is not None:
        review_directory, review_phase = shared_stage.parent, shared_stage.stem
        coverage, selected = shared_strategy_coverage(directory, phase, shared_stage, case)
        if "continuous_start" in coverage:
            baseline = read(shared_stage.parent / (coverage["continuous_start"] + ".json"))
        selected_ids = {key for pair in selected["physical_order_ids"].values() for side in pair for key in side}
    routes = reviewed_routes(review_directory, review_phase, baseline, stage, state, digest)
    route, = [r for r in routes if r["Instance"] == case["instance"] and not r["Disabled"]
              and r["Destination"] == case["profile"] + "|" + follower]
    rows, nets = {}, {}
    for account, label in labels.items():
        initial_net, initial = physical(baseline, label)
        require(initial_net == 0, f"Initial physical position on {account} was {initial_net}")
        nets[account], orders = physical(stage, label)
        rows[account] = {key: row for key, row in orders.items() if key not in initial}
        if selected_ids is not None:
            rows[account] = {k: row for k, row in rows[account].items() if k in selected_ids}
            nets[account] = sum((1 if row["Action"] == "eTM_OA_Buy" else -1) * row["Filled"] for row in rows[account].values())
        if account not in (primary, follower):
            require(not rows[account] and nets[account] == 0, f"Unrelated qualification account changed: {account}")
    entry_only = phase == "entered" and all(len(rows[account]) == 1 for account in (primary, follower))
    expected = ["Market"] if entry_only else ["Market", "Stop", "Limit"]
    filled_leg = None
    require_target = case.get("target_requires_working_brackets", False)
    if phase == "exited":
        exits = [row for row in rows[primary].values() if row["Role"] == "eTM_OT_Exit" and row["State"] == "eTM_OS_Filled"]
        require(len(exits) == 1, "Expected one filled primary exit")
        if require_target:
            require(exits[0]["Category"] == "eTM_OC_Limit", "The declared paper case requires a filled target")
        if exits[0]["Category"] == "eTM_OC_Market":
            expected.append("Market")
        else:
            require(exits[0]["Category"] in ("eTM_OC_Stop", "eTM_OC_Limit"), "Unexpected filled primary exit type")
            filled_leg = exits[0]["BrokerKey"]
    for account in (primary, follower):
        actual = sorted(row["Category"] for row in rows[account].values())
        require(actual == sorted("eTM_OC_" + kind for kind in expected),
                f"{phase}: {account} expected {expected}, observed {actual}")
    owner = native_ownership(directory, phase, case, rows[primary]) if "attribution_probe" in case else None
    pairs = []
    generation_delays_ms = {}
    episodes = set()
    for ticket in route["Tickets"]:
        value = ticket["Value"]
        leader_ids = {item["Key"] for item in value["LeaderPhysicalTerms"]} & rows[primary].keys()
        if not leader_ids:
            continue
        follower_ids = {item["Key"] for item in value["FollowerPhysicalTerms"]} & rows[follower].keys()
        require(len(leader_ids) == len(follower_ids) == 1, f"Expected one physical pair for {ticket['Key']}")
        leader_id, = leader_ids
        follower_id, = follower_ids
        lead, follow = rows[primary][leader_id], rows[follower][follower_id]
        for side, row in (("Leader", lead), ("Follower", follow)):
            identities = [item["Value"] for item in value[side + "Fingerprints"] if item["Key"] == row["BrokerKey"]]
            require(identities == [physical_fingerprint(row)], f"{side} physical identity differs for {ticket['Key']}")
        term = value["Desired"]
        if term["NativeKind"] is None:
            require(lead["RawName"] == "AQ" + wire_token(case["instance"])[:6] + "_" + wire_token(ticket["Key"])
                    and not lead["Manual"], f"Primary has no matching authored wire identity for {ticket['Key']}")
        else:
            names = {0: ("StopLoss", "Stop Loss"), 1: ("ProfitTarget", "Profit Target"), 2: ("SessionExit", "End of Day Exit")}
            kind, raw_name = names[term["NativeKind"]]
            require(owner and term["Exit"] and term["BaseName"] == "native:" + kind and
                    lead["RawName"] == raw_name and not lead["Manual"], "Missing authored native exit ownership")
        for field in ("Action", "BrokerSymbol", "Contract", "Category", "Quantity", "Stop", "Limit", "Tif", "Expiry", "Filled", "State"):
            require(lead[field] == follow[field], f"{ticket['Key']} differs on {field}: {lead[field]} vs {follow[field]}")
        require(lead["Quantity"] == 1 and lead["BrokerSymbol"] == case["contract"] and lead["Contract"] == term["Contract"],
                "Order quantity or dated contract differs from the declared trade")
        resting = lead["Category"] != "eTM_OC_Market"
        if not resting or leader_id == filled_leg:
            expected_state, expected_fill = "eTM_OS_Filled", 1
        else:
            expected_state = "eTM_OS_Cancelled" if phase == "exited" else "eTM_OS_Submitted"
            expected_fill = 0
        require(lead["State"] == expected_state and lead["Filled"] == expected_fill, "Unexpected order outcome")
        require(lead["Role"] == ("eTM_OT_Exit" if term["Exit"] else "eTM_OT_Entry"), "Primary role differs from its intent")
        require(lead["Action"] == ("eTM_OA_Buy" if term["Side"] == 1 else "eTM_OA_Sell"), "Order side differs from its intent")
        tick = route["SourceContext"]["Contract"]["Tick"]
        for field in ("Stop", "Limit"):
            if lead[field] is not None:
                require(lead[field] == term[field + "Ticks"] * tick, f"Accepted {field} differs from the authored ticks")
        episodes.add(term["Instance"] + "/" + term["Trade"])
        pairs.append((leader_id, follower_id))
        lead_stamp = datetime.fromisoformat(lead["Detail"].rsplit("|", 1)[1])
        follow_stamp = datetime.fromisoformat(follow["Detail"].rsplit("|", 1)[1])
        generation_delays_ms[ticket["Key"]] = round((follow_stamp - lead_stamp).total_seconds() * 1000, 3)
    require(len(episodes) == 1 and len({p for p, _ in pairs}) == len(expected)
            and len({f for _, f in pairs}) == len(expected), "Physical-to-logical order mapping is incomplete or ambiguous")
    if not entry_only:
        for account in (primary, follower):
            legs = [r for r in rows[account].values() if r["Category"] != "eTM_OC_Market"]
            require(bool(legs[0]["Oco"]) and legs[0]["Oco"] == legs[1]["Oco"], f"Missing bracket OCO on {account}")
    ledger, = [item["Value"] for item in route["Trades"] if item["Key"] in episodes]
    entry, = [row for row in rows[primary].values() if row["Role"] == "eTM_OT_Entry"]
    require(entry["Action"] in ("eTM_OA_Buy", "eTM_OA_Sell"), "Entry direction unresolved")
    expected_net = 0 if phase == "exited" else (1 if entry["Action"] == "eTM_OA_Buy" else -1)
    require(nets[primary] == nets[follower] == ledger["LeaderNet"] == ledger["FollowerNet"] == expected_net,
            "Physical positions or strategy ledgers disagree")
    require(not route["Paused"] and not route["Disconnected"] and not ledger["External"] and not ledger["Detached"]
            and not ledger["AwaitingJoin"] and ledger["Terminal"] == (phase == "exited"), "Selected trade requires recovery")
    observations = {}
    target_ready = {}
    if phase == "exited":
        streams = {name: (physical_rows(baseline, labels[name]), physical_rows(stage, labels[name]))
                   for name in (primary, follower)}
        for primary_id, follower_id in pairs:
            primary_history = accepted_order_history(*streams[primary], primary_id)
            follower_history = accepted_order_history(*streams[follower], follower_id)
            require(primary_history == follower_history,
                    f"Accepted revisions differ for {primary_id} and {follower_id}: {primary_history} versus {follower_history}")
        entry_pair, = [pair for pair in pairs if pair[0] == entry["BrokerKey"]]
        target_pair = next(pair for pair in pairs if pair[0] == filled_leg) if require_target else (None, None)
        for account, key, target_key in zip((primary, follower), entry_pair, target_pair):
            observations[account] = verify_observed_bracket(baseline, stage, labels[account], rows[account], key, target_key)
        if require_target:
            target_ready["first_target_after_both_brackets_working_ms"] = verify_targets_after_both_brackets(observations)
    return {"phase": phase, "registration": registration, "trade": ledger["Key"], "pairs": pairs, "net": expected_net,
            "sdk_lifecycle_records": observations, **({"native_owner": owner} if owner else {}),
            "filled_bracket_order": filled_leg, "sdk_generation_difference_ms": generation_delays_ms, **target_ready}


def verify_mapped_intervention(directory, source_name, order_id, action, before, after):
    """Check a single operator action between two captures of the dedicated paper accounts."""
    case = read(directory / "manifest.json")
    require(case["profile"] == "AQ Mirror Qualification" and case["plugin"] == "Paper Trader" and
            hashlib.sha256((directory / "AQMirrorQualification.wsp").read_bytes()).hexdigest() == case["workspace_sha256"],
            "Wrong profile, plugin or saved paper workspace")
    source = (case.get("sources") or case["signals"])[source_name]
    primary = source["primary"]
    require(action in ("cancel", "limit-up-one-tick") and re.fullmatch("[1-9][0-9]*", order_id),
            "Expected an exact numeric primary order ID and a declared intervention")
    start_path = directory / (before + ".json")
    registration = verify_registration(start_path, source["instance"], primary, source["followers"], case["contract"])
    stages = [read(start_path), read(directory / (after + ".json"))]
    states = [router_state(stage) for stage in stages]
    require(states[0][0]["TailSequence"] < states[1][0]["TailSequence"] and
            all(not state["Commands"] for state, _ in states), "Expected ordered, settled router snapshots")
    key = case["profile"] + "|" + primary + "|" + order_id
    terms = ("RawName", "Action", "BrokerSymbol", "Contract", "Role", "Category", "Quantity", "Stop", "Limit",
             "Tif", "Expiry", "Oco", "State", "Filled")
    initial_orders = {}
    primary_changes = []
    streams = {}
    for label in ("SdkSource", "SdkA", "SdkB"):
        initial, final = (physical_rows(stage, label) for stage in stages)
        account = initial[-1]["Account"]
        require(final[:len(initial)] == initial, "Physical account history changed before the intervention")
        working = {row["BrokerKey"]: row for row in initial if row["BrokerKey"]}
        initial_orders[account] = working
        streams[account] = {"before": len(initial), "after": len(final), "net": initial[-1]["Net"]}
        for row in final[len(initial):]:
            prior = working.get(row["BrokerKey"])
            require(prior is not None and row["Event"] == "changed" and row["Net"] == initial[-1]["Net"] and
                    physical_fingerprint(row) == physical_fingerprint(prior), "New order, exposure or observer identity during intervention")
            if row["BrokerKey"] == key:
                primary_changes.append(row)
            else:
                require(all(row[f] == prior[f] for f in terms), "Another paper order changed during intervention")
    original = initial_orders[primary][key]
    require(original["BrokerSymbol"] == case["contract"] and original["State"] == "eTM_OS_Submitted" and
            original["Filled"] == 0 and not original["Manual"] and primary_changes,
            "Expected a working, unfilled, strategy-created primary order and a physical change")
    last = primary_changes[-1]
    followers = {}
    for account in source["followers"]:
        tickets = []
        trades = []
        for state, _ in states:
            route, = [r for r in state["Routes"] if r["Instance"] == source["instance"] and not r["Disabled"]
                      and r["Destination"] == case["profile"] + "|" + account]
            ticket, = [t["Value"] for t in route["Tickets"] if t["Value"]["LeaderKey"] == key]
            trade_key = source["instance"] + "/" + ticket["Desired"]["Trade"]
            trade, = [t["Value"] for t in route["Trades"] if t["Key"] == trade_key]
            tickets.append(ticket)
            trades.append(trade)
        first, current = tickets
        require(not trades[0]["External"] and trades[1]["External"] and
                all(trades[0][f] == trades[1][f] for f in ("Key", "LeaderNet", "FollowerNet")) and
                first["Accepted"] is not None and all(first[f] == current[f] for f in
                    ("Accepted", "FollowerKey", "LeaderFingerprints", "FollowerFingerprints")),
                "Trade intervention, retained follower order or exposure differs")
        follower_key = current["FollowerKey"]
        follower = initial_orders[account][follower_key]
        for side, row in (("Leader", original), ("Follower", follower)):
            ids = {item["Key"]: item["Value"] for item in current[side + "Fingerprints"]}
            require(ids.get(row["BrokerKey"]) == physical_fingerprint(row), "Physical identity differs from its mapped order")
        require(all(original[f] == follower[f] for f in terms if f not in ("Oco", "Role", "RawName")) and
                bool(original["Oco"]) == bool(follower["Oco"]), "Follower had different working terms before intervention")
        tick = route["SourceContext"]["Contract"]["Tick"]
        price_edit = action == "limit-up-one-tick"
        require(not price_edit or original["Category"] == "eTM_OC_Limit" and original["Limit"] is not None and tick > 0,
                "Expected a working limit for the one-tick price edit")
        allowed = ("eTM_OS_PreChanged", "eTM_OS_Submitted") if price_edit else ("eTM_OS_PreCancelled", "eTM_OS_Cancelled")
        for row in primary_changes:
            require(row["State"] in allowed and all(row[f] == original[f] for f in terms
                    if f != "State" and not (f == "Limit" and price_edit)), "Unexpected primary order transition")
            if price_edit:
                require(row["Limit"] in (original["Limit"], original["Limit"] + tick), "Unexpected primary limit during amendment")
        require(last["State"] == allowed[-1] and (not price_edit or last["Limit"] == original["Limit"] + tick),
                "Declared primary action did not reach its accepted state")
        followers[account] = {"order": follower_key, "fingerprint": physical_fingerprint(follower), "trade": trade_key}
    return {"scope": "Physical and ledger outcomes of one mapped primary intervention", "action": action,
            "registration": registration, "leader": key, "fingerprint": physical_fingerprint(original), "limit_before": original["Limit"],
            "limit_after": last["Limit"], "state_after": last["State"], "followers": followers, "account_streams": streams,
            "before": before, "after": after, "router_sha256": [checksum for _, checksum in states]}


def verify_manual_limit(directory, phase):
    declaration = read(directory / "manual-limit-declaration.json")
    case = read(directory / "manifest.json")
    source = case["sources"][declaration["strategy"]]
    ready_path = directory / "primary-settled.json"
    registration = verify_registration(ready_path, source["instance"], source["primary"], source["followers"], case["contract"])
    require(source["primary"] == declaration["primary"] and source["followers"] == [declaration["follower"]] and
            declaration["quantity"] == 1 and declaration["action"] == "buy limit", "Unexpected paper limit declaration")
    ready = read(ready_path)
    working = read(directory / "limit-working.json")
    observed = read(directory / (phase + ".json"))
    state, digest = router_state(observed)
    require(not state["Commands"], "An unresolved command remains")
    route, = [r for r in state["Routes"] if r["Instance"] == source["instance"] and r["Destination"] ==
              case["profile"] + "|" + declaration["follower"]]
    ticket, = [t["Value"] for t in route["Tickets"] if t["Value"]["Desired"]["BaseName"] == "Q.LimitLong"]
    original = declaration["limit"]
    edit = declaration["primary_manual_change"]
    require(edit == original + route["SourceContext"]["Contract"]["Tick"], "Expected one tick up")
    evidence = {}
    for label in ("SdkSource", "SdkA", "SdkB"):
        baseline, submitted, current = (physical_rows(stage, label) for stage in (ready, working, observed))
        require(current[:len(submitted)] == submitted and submitted[:len(baseline)] == baseline,
                "The independent account stream restarted or lost observations")
        require(all(row["Net"] == 0 for row in current[len(baseline):]), "Unexpected account exposure")
        if label == "SdkB":
            require(current == baseline and current[-1]["Account"] == declaration["untouched"],
                    "The unrelated qualification account changed")
            continue
        initial_events = submitted[len(baseline):]
        keys = {row["BrokerKey"] for row in initial_events}
        require(len(keys) == 1 and None not in keys, "Expected one new resting order")
        key, = keys
        fingerprint = physical_fingerprint(initial_events[-1])
        require(all(row["BrokerSymbol"] == case["contract"] and physical_fingerprint(row) == fingerprint and
                    row["Limit"] == original and row["Category"] == "eTM_OC_Limit" and row["Action"] == "eTM_OA_Buy" and
                    row["Quantity"] == 1 and row["Filled"] == 0 for row in initial_events) and
                initial_events[-1]["State"] == "eTM_OS_Submitted", "The original paper order failed its declaration")
        side = "Follower" if label == "SdkA" else "Leader"
        identities = {item["Key"]: item["Value"] for item in ticket[side + "Fingerprints"]}
        require(identities.get(key) == fingerprint, "The router mapping differs from the independent account stream")
        later = current[len(submitted):]
        if label == "SdkA":
            require(all(row["BrokerKey"] == key and physical_fingerprint(row) == fingerprint and
                        all(row[field] == initial_events[-1][field] for field in
                            ("State", "Quantity", "Filled", "Action", "Category", "Limit", "Stop", "Tif", "Oco", "Expiry"))
                        for row in later), "A manual primary action changed the follower")
        else:
            edited = [row for row in later if row["BrokerKey"] == key and row["Limit"] == edit and
                      physical_fingerprint(row) == fingerprint and row["State"] == "eTM_OS_Submitted"]
            require(edited, "No confirmed one-tick manual change on the original primary order")
            if phase == "cancel-observation":
                require(any(row["BrokerKey"] == key and row["State"] == "eTM_OS_Cancelled" and
                            physical_fingerprint(row) == fingerprint for row in later), "Original leader cancellation absent")
        evidence[label] = {"order": key, "fingerprint": fingerprint,
                           "subsequent_observations": [[row["BrokerKey"], row["State"], row["Limit"]] for row in later]}
    trade, = [item["Value"] for item in route["Trades"] if item["Key"] == ticket["Desired"]["Instance"] + "/" + ticket["Desired"]["Trade"]]
    require(trade["External"] and trade["LeaderNet"] == trade["FollowerNet"] == 0, "Manual intervention was not isolated")
    return {"phase": phase, "registration": registration, "original_limit": original, "edited_limit": edit,
            "external_trade": trade["Key"], "account_evidence": evidence, "router_sha256": digest}


def verify_overlapping_brackets(directory, stage_path, number):
    case = read(directory / "manifest.json")
    plan = read(directory / "overlapping-bracket-declaration.json")
    expected = plan["sequence"][number]
    initial = read(directory / "both-ready.json")
    now = read(stage_path)
    state, digest = router_state(now)
    require(not state["Commands"], "Follower acknowledgements pending")
    accounts = plan["accounts_in_order"]
    new = {}
    for idx, label in enumerate(accounts):
        base = physical_rows(initial, label)
        current = physical_rows(now, label)
        require(current[:len(base)] == base, f"{label} SDK observation stream changed")
        net, orders = physical(now, label)
        require(net == expected["nets"][idx], f"{label} net {net} has not reached {expected['nets'][idx]}")
        new[label] = {key: value for key, value in orders.items() if key not in physical(initial, label)[1]}
        working = [v for v in new[label].values() if v["State"] == "eTM_OS_Submitted"]
        require(len(working) == expected["resting"][idx], f"{label} has {len(working)} working orders")
    used = {label: set() for label in accounts}
    legs = {}
    for idx, label in enumerate(("SdkSource", "SdkB")):
        if number < idx:
            continue
        entry = plan["sequence"][idx]
        source = case["sources"][entry["source"]]
        route, = [r for r in state["Routes"] if r["Instance"] == source["instance"] and
                  r["Destination"] == case["profile"] + "|" + source["followers"][0] and not r["Disabled"]]
        require(not route["Paused"] and not route["Disconnected"], "Strategy route is isolated")
        closed = number >= idx + 2
        owned = []
        for item in route["Tickets"]:
            t = item["Value"]
            if t["LeaderKey"] in new[label]:
                owned.append(t)
        require(len(owned) == (4 if closed else 3), "Awaiting all mapped entry, exit and bracket orders")
        keys = {t["Desired"]["Instance"] + "/" + t["Desired"]["Trade"] for t in owned}
        trade, = [t["Value"] for t in route["Trades"] if t["Key"] in keys]
        target = 0 if closed else entry["side"]
        require(len(keys) == 1 and trade["LeaderNet"] == trade["FollowerNet"] == target and
                not trade["External"] and not trade["AwaitingJoin"] and not trade["Detached"], "Strategy ledger diverged")
        detail = {}
        for t in owned:
            primary = new[label][t["LeaderKey"]]
            fk, = [record["Key"] for record in t["FollowerFingerprints"] if record["Key"] in new["SdkA"]]
            follower = new["SdkA"][fk]
            for owner, side, row in ((label, "Leader", primary), ("SdkA", "Follower", follower)):
                order = row["BrokerKey"]
                require(order not in used[owner], "Two tickets claim the same physical order")
                used[owner].add(order)
                require(any(item["Key"] == order and item["Value"] == physical_fingerprint(row)
                            for item in t[side + "Fingerprints"]), "Router and broker order identities differ")
            require(all(primary[k] == follower[k] for k in
                        ("Contract", "Action", "Category", "Quantity", "Filled", "State", "Stop", "Limit", "Tif", "Expiry"))
                    and primary["Quantity"] == 1 and primary["BrokerSymbol"] == case["contract"] == follower["BrokerSymbol"],
                    "Primary and follower order economics or lifecycle differ")
            if t["Desired"]["NativeKind"] is None:
                require(primary["RawName"] == "AQ" + wire_token(source["instance"])[:6] + "_" + wire_token(t["Desired"]["Instance"] + "/" +
                        t["Desired"]["Trade"] + "/" + t["Desired"]["Name"]) and not primary["Manual"], "Primary strategy ownership differs")
            kind = primary["Category"].removeprefix("eTM_OC_")
            if kind == "Market":
                require(primary["State"] == "eTM_OS_Filled", "Market execution incomplete")
                name = "close" if t["Desired"]["Exit"] else "entry"
            else:
                require(kind in ("Stop", "Limit") and t["Desired"]["Exit"] and t["Desired"]["NativeKind"] is not None and
                        primary["State"] == ("eTM_OS_Cancelled" if closed else "eTM_OS_Submitted") and
                        primary["Oco"] and follower["Oco"], "Native leg is missing or in an unexpected state")
                name = kind
            require(name not in detail, "Duplicate order role")
            detail[name] = [primary, follower]
        require(set(detail) == ({"entry", "close", "Stop", "Limit"} if closed else {"entry", "Stop", "Limit"}),
                "Expected entry and two physical native children")
        side = entry["side"]
        fill = detail["entry"][0]["Average"]
        point = route["SourceContext"]["Contract"]["PointValue"]
        require(detail["entry"][0]["Action"] == ("eTM_OA_Buy" if side == 1 else "eTM_OA_Sell") and
                detail["Stop"][0]["Stop"] == fill - side * entry["native_stop_usd"] / point and
                detail["Limit"][0]["Limit"] == fill + side * entry["native_target_usd"] / point,
                "Native levels differ from the primary fill and authored amounts")
        for account_index, owner in enumerate((label, "SdkA")):
            pair = {name: detail[name][account_index] for name in ("Stop", "Limit")}
            require(pair["Stop"]["Oco"] == pair["Limit"]["Oco"], "Exit children belong to different physical OCO groups")
            verify_observed_bracket(initial, now, owner, {row[account_index]["BrokerKey"]: row[account_index]
                                    for row in detail.values()}, detail["entry"][account_index]["BrokerKey"])
        legs[label] = {name: [[row[k] for k in ("BrokerKey", "Oco", "Stop", "Limit")] for row in pair]
                       for name, pair in detail.items()}
        if number > idx:
            previous = read(directory / (plan["sequence"][idx]["stage"] + "-result.json"))["mappings"][label]
            require(all(legs[label][k] == previous[k] for k in ("Stop", "Limit")), "A previously mapped bracket was replaced")
            if not closed:
                prior_stage = read(directory / (plan["sequence"][idx]["stage"] + ".json"))
                for col, owner in enumerate((label, "SdkA")):
                    earlier = physical_rows(prior_stage, owner)
                    history = physical_rows(now, owner)
                    require(history[:len(earlier)] == earlier, "Continuous sibling order history is missing")
                    for name in ("Stop", "Limit"):
                        original = detail[name][col]
                        require(all(all(event[k] == original[k] for k in
                                        ("State", "Category", "Stop", "Limit", "Oco", "Quantity", "Filled", "Tif", "Expiry"))
                                    for event in history[len(earlier):] if event["BrokerKey"] == original["BrokerKey"]),
                                "Activity on the other strategy temporarily changed this working bracket")
    require(all(used[label] == set(new[label]) for label in accounts), "A physical order is outside the strategy mappings")
    if len(legs) == 2:
        require(legs["SdkSource"]["Stop"][1][1] != legs["SdkB"]["Stop"][1][1], "Overlapping follower OCO identifiers collide")
    return {"stage": expected["stage"], "net": expected["nets"], "resting": expected["resting"],
            "mappings": legs, "router_sha256": digest}


def verify_native_session_close(directory, stage_path, closed):
    case = read(directory / "declaration.json")
    ready = read(directory / "ready.json")
    observed = read(stage_path)
    baseline, base_digest = router_state(ready)
    state, digest = router_state(observed)
    require(base_digest == case["initial_sha256"] and case["action"] == "MarketEod" and
            case["quantity"] == case["side"] == 1 and case["stop"] == case["target"] == 0, "Unexpected session-close instruction")
    require(not state["Commands"], "A session-close command still awaits confirmation")
    key = case["instance"] + "@" + case["profile"] + "|" + case["followers"][0]
    route, = [r for r in state["Routes"] if r["Key"] == key]
    old, = [r for r in baseline["Routes"] if r["Key"] == key]
    require(route["SourceContext"]["Account"] == case["primary"] and not route["Paused"] and not route["Disconnected"],
            "The session-close route is unavailable")
    old_trades = {t["Key"] for t in old["Trades"]}
    trade, = [t["Value"] for t in route["Trades"] if t["Key"] not in old_trades]
    net = 0 if closed else 1
    require(trade["LeaderNet"] == trade["FollowerNet"] == net and trade["Terminal"] == closed and
            not trade["External"] and not trade["AwaitingJoin"], "Paper session-close ledger did not reach the expected state")
    wanted = [v["Value"] for v in route["NativeInstructions"] if v["Value"]["Instance"] + "/" + v["Value"]["Trade"] ==
              trade["Key"] and v["Value"]["Wanted"]]
    if not closed:
        require(len(wanted) == 1 and wanted[0]["Kind"] == 2, "Expected only the native session-close instruction")
    accounts = {}
    order_events = {}
    for label in ("SdkSource", "SdkA", "SdkB"):
        prior_rows, current = physical_rows(ready, label), physical_rows(observed, label)
        require(current[:len(prior_rows)] == prior_rows, f"{label} observer restarted")
        account_net, orders = physical(observed, label)
        changed = {k: v for k, v in orders.items() if k not in physical(ready, label)[1]}
        require(account_net == (net if label != "SdkB" else 0), "Physical net differs from the strategy")
        if label == "SdkB":
            require(current == prior_rows and current[-1]["Account"] == case["untouched"], "The unrelated account changed")
        else:
            require(len(changed) == 1 + int(closed) and all(row["Category"] == "eTM_OC_Market" and
                    row["BrokerSymbol"] == case["contract"] and row["Quantity"] == row["Filled"] == 1 and
                    row["State"] == "eTM_OS_Filled" for row in changed.values()), "Expected only the filled market entry and declared exit")
            accounts[label] = changed
            for key in changed:
                order_events[key] = [row for row in current[len(prior_rows):] if row.get("BrokerKey") == key]
    pairs = {}
    for item in route["Tickets"]:
        t = item["Value"]
        term = t["Desired"]
        if term["Instance"] + "/" + term["Trade"] != trade["Key"]:
            continue
        primary_id, = [v["Key"] for v in t["LeaderFingerprints"] if v["Key"] in accounts["SdkSource"]]
        follower_id, = [v["Key"] for v in t["FollowerFingerprints"] if v["Key"] in accounts["SdkA"]]
        source, follower = accounts["SdkSource"][primary_id], accounts["SdkA"][follower_id]
        for side, row in (("Leader", source), ("Follower", follower)):
            require(any(v["Key"] == row["BrokerKey"] and v["Value"] == physical_fingerprint(row)
                        for v in t[side + "Fingerprints"]), "Session-close physical identity mismatch")
        exit_order = term["Exit"]
        role = "session_exit" if exit_order else "entry"
        require(role not in pairs and term["NativeKind"] == (2 if exit_order else None) and
                source["RawName"] == ("End of Day Exit" if exit_order else "AQ" + wire_token(case["instance"])[:6] + "_" + wire_token(item["Key"]))
                and not source["Manual"] and source["Role"] == ("eTM_OT_Exit" if exit_order else "eTM_OT_Entry")
                and source["Action"] == follower["Action"] == ("eTM_OA_Sell" if exit_order else "eTM_OA_Buy") and
                source["Tif"] == follower["Tif"] and source["Expiry"] == follower["Expiry"], "Unexpected primary origin or order terms")
        pairs[role] = {"primary": primary_id, "follower": follower_id, "primary_filled": source["Average"],
                       "follower_filled": follower["Average"], "primary_generated": source["Generated"], "follower_generated": follower["Generated"]}
        def milliseconds(stamp):
            matched = re.fullmatch(r"/Date\((\d+)(?:[+-]\d{4})?\)/", stamp)
            require(matched, "Missing Paper Trader or independent observer timestamp")
            return int(matched[1])

        def first_fill(key):
            return next(milliseconds(row["Utc"]) for row in order_events[key] if row["State"] == "eTM_OS_Filled")

        # Broker generation and observer receipt use the VPS wall clock. The
        # capture does not expose the duration of the blocking SDK method.
        leader_generated, copy_generated = milliseconds(source["Generated"]), milliseconds(follower["Generated"])
        leader_fill, copy_fill = first_fill(primary_id), first_fill(follower_id)
        require(copy_generated >= leader_generated and copy_fill >= copy_generated and leader_fill >= leader_generated,
                "Order generation and fill receipt timestamps are inconsistent")
        pairs[role]["timing_ms"] = {"primary_to_follower_generation": copy_generated - leader_generated,
                                    "primary_generation_to_observed_fill": leader_fill - leader_generated,
                                    "follower_generation_to_observed_fill": copy_fill - copy_generated,
                                    "primary_to_follower_observed_fill": copy_fill - leader_fill}
    require(set(pairs) == ({"entry", "session_exit"} if closed else {"entry"}), "Missing session-close ticket")
    return {"stage": "closed" if closed else "entered", "trade": trade["Key"], "net": net, "pairs": pairs,
            "price_based_orders": 0, "unrelated_events": 0, "pending": 0, "router_sha256": digest}


def native_profile_cycle_events(receipt_bytes):
    record = json.loads(receipt_bytes)
    require(record["exit"] == 0 and not record["error"], "Native profile cycle failed")
    events = [(datetime.fromisoformat(t.replace("Z", "+00:00")), message)
              for t, message in (line.split("\t", 1) for line in record["output"].splitlines())]
    require(all(a[0] <= b[0] for a, b in zip(events, events[1:])), "Native timestamps moved backwards")
    def stamp(message):
        found = [t for t, text in events if text == message]
        require(len(found) == 1, "Missing or repeated native profile event " + message)
        return found[0]
    return events, stamp


def profile_cycle_changes(transitions, source, profile, tails):
    sequences = tuple(state["TailSequence"] for state, _ in tails)
    require((transitions["StartSequence"], transitions["EndSequence"]) == sequences and
            (transitions["StartSha256"], transitions["EndSha256"]) == tuple(digest for _, digest in tails),
            "Connection transitions came from a different durable interval")
    selected = {}
    for follower in source["followers"]:
        route = source["instance"] + "@" + profile + "|" + follower
        changes = [change for change in transitions["Changes"] if change["Route"] == route]
        require(changes and len(changes) % 2 == 0 and all(c["Disconnected"] == (index % 2 == 0)
                for index, c in enumerate(changes)) and all(a["Sequence"] < b["Sequence"] for a, b in zip(changes, changes[1:]))
                and sequences[0] < changes[0]["Sequence"] <= changes[-1]["Sequence"] <= sequences[1],
                "The running route lacks a durable disconnect and reconnection: " + route)
        selected[route] = changes
    return selected


def verify_flat_profile_cycle(directory, first, receipt, last, inspector_build=None, dotnet="dotnet"):
    case = read(directory / "manifest.json")
    profile = "AQ Mirror Qualification"
    require(case["profile"] == profile and case["plugin"] == "Paper Trader" and case["contract"] == "MNQZ6",
            "The native cycle must use the dedicated paper profile")
    source, = case["sources"].values()
    bounds = [read(directory / (name + ".json")) for name in (first, last)]
    tails = [router_state(bound) for bound in bounds]
    for name in (first, last):
        verify_registration(directory / (name + ".json"), source["instance"], source["primary"], source["followers"], case["contract"])
    require(all(not state["Commands"] for state, _ in tails), "Unsettled command at a connection boundary")
    receipt_bytes = (directory / receipt).read_bytes()
    _, stamp = native_profile_cycle_events(receipt_bytes)
    before = stamp("Inspect " + profile + " | Paper Trader | eTM_CC_Connected | orders=0 positions=0 emulated=0")
    down = stamp("Observed eTM_CC_Disconnected")
    up = stamp("Observed eTM_CC_Connected")
    done = stamp("Complete cycle-flat-qualification-profile")
    require(before <= down < up <= done and (up - down).total_seconds() >= 15,
            "The native observer did not cover the declared disconnect interval")
    for label in ("SdkSource", "SdkA", "SdkB"):
        raw = [physical_rows(bound, label) for bound in bounds]
        captured = [datetime.fromisoformat(read(Path(bound["sdk"][label]) / "manifest.json")["CapturedUtc"].replace("Z", "+00:00"))
                    for bound in bounds]
        require(raw[1][:len(raw[0])] == raw[0] and captured[0] <= before < done <= captured[1],
                "Independent physical history does not cover the native cycle")
        seen = {row["BrokerKey"]: row for row in raw[0] if row.get("BrokerKey")}
        require(raw[0][-1]["Net"] == 0 and all(row["State"] in ("eTM_OS_Filled", "eTM_OS_Cancelled", "eTM_OS_Rejected")
                                               for row in seen.values()), "An account started with a working order or exposure")
        for row in raw[1][len(raw[0]):]:
            key = row.get("BrokerKey")
            require(row["Net"] == 0 and (not key or key in seen and all(
                row[field] == seen[key][field] for field in ("State", "Filled", "Quantity", "Generated", "Action", "Category"))),
                "The profile cycle changed physical orders or exposure")
    transitions = read(directory / (last + ".connections.json"))
    if inspector_build is not None:
        from verify_multicharts_journal_recovery import connection_changes
        actual = connection_changes(inspector_build, Path(bounds[0]["router"]), Path(bounds[1]["router"]), dotnet)
        require(actual == transitions, "Recorded connection transitions differ from the two original journals")
    selected = profile_cycle_changes(transitions, source, profile, tails)
    return {"scope": "Flat dedicated Paper Trader profile with three physical accounts",
            "native_receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
            "disconnected_utc": down.isoformat(), "reconnected_utc": up.isoformat(), "routes": selected,
            "start_sha256": tails[0][1], "end_sha256": tails[1][1]}


def verify_working_profile_cycle(directory, first, receipt, last, inspector_build, dotnet="dotnet"):
    """Reconcile the pre-existing paper orders and the two routes across a native reconnect."""
    from verify_multicharts_journal_recovery import connection_changes

    case = read(directory / "manifest.json")
    profile, contract = "AQ Mirror Qualification", "MNQZ6"
    source, = case["sources"].values()
    roles = {"SdkSource": "AQ QUAL LEADER", "SdkA": "AQ QUAL FOLLOWER A", "SdkB": "AQ QUAL FOLLOWER B"}
    require((case["profile"], case["plugin"], case["contract"]) == (profile, "Paper Trader", contract) and
            [source["primary"], *source["followers"]] == list(roles.values()) and
            hashlib.sha256((directory / "AQMirrorQualification.wsp").read_bytes()).hexdigest() == case["workspace_sha256"],
            "The working-order cycle has a different dedicated paper workspace")
    terms = read(directory / "working-profile-test.json")
    price = Decimal(terms["limit"])
    require(terms["profile"] == profile and terms["strategy"] == source["instance"] and terms["contract"] == contract and
            price < Decimal(terms["observed_bid"]) - 100 and price % Decimal(".25") == 0,
            "The declared paper limit does not match the selected source and quote")
    bounds = [read(directory / (name + ".json")) for name in (first, last)]
    tails = [router_state(bound) for bound in bounds]
    require(all(set(b["sdk"]) == set(roles) and not b["commands"] and not t[0]["Commands"] for b, t in zip(bounds, tails)),
            "Missing order observer or unsettled router command at a connection boundary")
    verify_registration(directory / (first + ".json"), source["instance"], source["primary"], source["followers"], contract)
    receipt_bytes = (directory / receipt).read_bytes()
    events, stamp = native_profile_cycle_events(receipt_bytes)
    down, up = [stamp("Observed eTM_CC_" + state) for state in ("Disconnected", "Connected")]
    observed_pending_disconnect = receipt.startswith("working-profile-observe-working-qualification-profile-result-")
    mode = "observe" if observed_pending_disconnect else "cycle"
    finished = stamp("Complete " + mode + "-working-qualification-profile")
    require(up <= finished and (up - down).total_seconds() >= 15, "The declared offline interval was not observed")
    if observed_pending_disconnect:
        keep = read(directory / receipt.replace("observe-working-qualification-profile-result-", "keep-orders-"))
        ui = keep["ui"]
        require(keep["action"] == "Do Not Cancel Order(s)" and keep["before"] == first and
                ui["CompletedSteps"] == 2 and not ui["Error"] and [step["Action"] for step in ui["Steps"]] ==
                ["assert-order-pixels", "click"], "The pending disconnect lacks its scoped keep-orders choice")
        clicked = datetime.fromisoformat(ui["Steps"][1]["StartedUtc"].replace("Z", "+00:00"))
        require(datetime.fromisoformat(keep["observer_ready"]) <= clicked <= down,
                "The independent observer was unavailable when the disconnect was confirmed")
    probe = {}
    for when, event in events:
        for phase in ("Before", "After"):
            prefix = phase + " row "
            if not event.startswith(prefix):
                continue
            row = event[len(prefix):].split("|")
            key = (phase, row[0])
            require(len(row) == 12 and row[0] in roles.values() and key not in probe, "Invalid native paper order row")
            probe[key] = when, row

    results = {}
    for label, account in roles.items():
        raw = [physical_rows(bound, label) for bound in bounds]
        captured = [datetime.fromisoformat(read(Path(bound["sdk"][label]) / "manifest.json")["CapturedUtc"].replace("Z", "+00:00"))
                    for bound in bounds]
        native_time, native = probe[("Before", account)]
        require(raw[1][:len(raw[0])] == raw[0] and captured[0] <= native_time <= down < up <= finished <= captured[1],
                "Physical account history does not cover the native cycle")
        (old_net, old), (net, current) = [physical(bound, label) for bound in bounds]
        key = profile + "|" + account + "|" + native[1]
        require(old_net == net == 0 and set(old) == set(current) and set(bounds[0]["physical"][label]["nonterminal"]) == {key},
                "The working-order cycle introduced a position, a new order or an unobserved order")
        lead, observed = old[key], current[key]
        require(native[2:8] == [contract, "eTM_OC_Limit", "eTM_OA_Buy", "eTM_OS_Submitted", "1", "0"] and
                Decimal(native[8]) == Decimal(str(lead["Limit"])) == price and native[10:] == [lead["McId"], lead["BrokerId"]],
                "Native order and independent paper identity differ before disconnect")
        original_fingerprint, current_fingerprint = physical_fingerprint(lead), physical_fingerprint(observed)
        identity_changed = original_fingerprint != current_fingerprint
        history = []
        for row in raw[1][len(raw[0]):]:
            require(row["Net"] == 0, "A paper account gained exposure during the connection cycle")
            if row["BrokerKey"] == key:
                require(row["Filled"] == 0, "The working order filled during the connection cycle")
                history.append({field: row[field] for field in ("Event", "State", "Utc")})
            elif row["BrokerKey"]:
                previous = old[row["BrokerKey"]]
                require(physical_fingerprint(row) == physical_fingerprint(previous) and all(row[field] == previous[field]
                        for field in ("State", "Filled", "Quantity", "Action", "Category")), "An unrelated paper order changed")
        require(not set(bounds[1]["physical"][label]["nonterminal"]) - {key} and observed["Filled"] == 0,
                "Unexpected working order or execution after reconnect")
        after_native = probe.get(("After", account))
        if after_native is not None:
            after_time, row = after_native
            require(up <= after_time <= finished and row[:5] == native[:5] and row[6:9] == native[6:9] and
                    row[10:] == native[10:] == [observed["McId"], observed["BrokerId"]] and
                    (row[9] != native[9]) == identity_changed and observed["Detail"].endswith("|" + row[9]),
                    "The native and independent observers disagree on the recovered row")
        if identity_changed:
            # Stable local and broker IDs alone do not prove physical continuity.
            status = "unresolved"
        elif observed["State"] in ("eTM_OS_Cancelled", "eTM_OS_Rejected"):
            status = "terminal"
        elif (observed["State"] == "eTM_OS_Submitted" and after_native is not None and
              after_native[1][5] == observed["State"] and all(event["Event"] != "deleted" for event in history)):
            status = "working"
        else:
            status = "unresolved"
        results[label] = {"paper_order": key, "status": status, "events": history,
                          "original_fingerprint": original_fingerprint, "observed_fingerprint": current_fingerprint,
                          "original_order_name": lead["RawName"], "observed_order_name": observed["RawName"]}

    if observed_pending_disconnect:
        require(keep["working_orders"] == [results[label]["paper_order"].rsplit("|", 1)[1] for label in ("SdkA", "SdkB", "SdkSource")],
                "The keep-orders choice differs from the original paper orders")
    transitions = connection_changes(inspector_build, *(Path(bound["router"]) for bound in bounds), dotnet=dotnet)
    selected = profile_cycle_changes(transitions, source, profile, tails)
    routes = {r["Key"]: r for r in tails[1][0]["Routes"] if not r["Disabled"]}
    for label in ("SdkA", "SdkB"):
        route = routes[source["instance"] + "@" + profile + "|" + roles[label]]
        require(not route["Disconnected"], "The follower route still reports a disconnect")
        if any(results[scope]["status"] == "unresolved" for scope in ("SdkSource", label)):
            require(route["Paused"], "The follower was admitted with unresolved physical orders")
        results[label]["paused"] = route["Paused"]
        results[label]["route_reason"] = route["Reason"]
    return {"scope": "Working dedicated Paper Trader limits on three physical accounts",
            "native_receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(), "disconnected_utc": down.isoformat(),
            "reconnected_utc": up.isoformat(), "routes": selected, "orders": results,
            "reconciled": all(result["status"] != "unresolved" for result in results.values()),
            "start_sha256": tails[0][1], "end_sha256": tails[1][1]}


def verify_correction_check(check, policy, order, *, explicit_join, window_start_ms, reference_ticks, fill_ticks):
    """Check the exact execution-side quote, timing and resulting slippage."""
    # .NET UTC ticks use the Gregorian epoch and 100 ns units. Use integer
    # differences for every deadline, including the sub-millisecond boundary.
    side = order["Side"]
    is_exit = order["Exit"]
    direction = "Exit" if is_exit else "Entry"
    delay = policy[direction + "DelayMs"]
    require(side in (-1, 1) and (not explicit_join or not is_exit) and
            (explicit_join or policy["Exits" if is_exit else "Entries"]), "Correction has no applicable policy or Join")
    elapsed = check["CheckedUtcTicks"] - check["WindowStartUtcTicks"]
    quote_age = check["CheckedUtcTicks"] - check["QuoteUtcTicks"]
    require(check["ExplicitJoin"] == explicit_join and (check["WindowStartUtcTicks"] - 621355968000000000) // 10000 == window_start_ms and
            (check["GraceMs"], check["MaximumAgeMs"], check["MaximumQuoteAgeMs"], check["MaximumDeviationTicks"]) ==
            (delay, policy["MaximumAgeMs"], policy["QuoteAgeMs"], policy["MaximumDeviationTicks"]) and
            10000 * delay <= elapsed <= 10000 * policy["MaximumAgeMs"] and
            0 <= quote_age <= 10000 * policy["QuoteAgeMs"], "Correction used a different decision, time window or quote age")
    bid, ask = check["BidTicks"], check["AskTicks"]
    executable = ask if side > 0 else bid
    require(0 < bid <= ask and check["ReferenceTicks"] == reference_ticks and
            (executable - reference_ticks) * side <= policy["MaximumDeviationTicks"] and
            check["AverageFillTicks"] == fill_ticks and check["SlippageTicks"] == (fill_ticks - executable) * side,
            "Quote, reference or realized correction fill differs")


def verify_join_outcome(directory, first, choice_file, last):
    """Review one explicit paper Join, from the operator's choice through expiry or execution."""
    plan = read(directory / "manifest.json")
    source, = plan["sources"].values()
    require(plan["profile"] == "AQ Mirror Qualification" and plan["plugin"] == "Paper Trader" and
            source["primary"] == "AQ QUAL LEADER" and source["followers"] == ["AQ QUAL FOLLOWER A", "AQ QUAL FOLLOWER B"] and
            hashlib.sha256((directory / "AQMirrorQualification.wsp").read_bytes()).hexdigest() == plan["workspace_sha256"],
            "Different two-follower paper workspace")
    start, end = [read(directory / (name + ".json")) for name in (first, last)]
    choice = read(directory / choice_file)
    trade_key = choice["trade"]
    pin = source["instance"]
    a, b = [plan["profile"] + "|" + account for account in source["followers"]]
    ui = choice["ui"]
    require(trade_key.startswith(pin + "/") and choice["operation"] == "Join" and choice["snapshot_sha256"] == router_state(start)[1]
            and ui["CompletedSteps"] == 1 and not ui["Error"] and ui["Form"]["route"] == a and
            len(ui["Steps"]) == 1 and ui["Steps"][0]["Action"] == "two-follower-choice" and
            ui["Form"]["selected"].startswith(trade_key + " ") and "awaiting choice" in ui["Form"]["selected"],
            "The installed operator decision differs from the missed trade")
    captures = [Path(s["router"]) / "capture.snapshot.journal" for s in (start, end)]
    require(end["tail"] > start["tail"] and captures[1].read_bytes().startswith(captures[0].read_bytes()),
            "Discontinuous router history across Join")
    trades, routes = [], []
    for name, stage in ((first, start), (last, end)):
        verify_registration(directory / (name + ".json"), pin, source["primary"], source["followers"], plan["contract"])
        state, _ = router_state(stage)
        current = {r["Destination"]: r for r in state["Routes"] if r["Instance"] == pin and not r["Disabled"]}
        local, peer = [next(t["Value"] for t in current[k]["Trades"] if t["Key"] == trade_key) for k in (a, b)]
        require(not state["Commands"] and not any(t[k] for t in (local, peer) for k in ("External", "Detached", "Skipped", "Terminal"))
                and local["LeaderNet"] == peer["LeaderNet"] == peer["FollowerNet"] == 1, "Unsettled or unrelated strategy trade")
        trades.append(local)
        routes.append(current[a])
    before, after = trades
    require(before["AwaitingJoin"] and before["FollowerNet"] == 0 and not before["JoinApproved"]
            and not after["JoinApproved"] and not after["Correcting"] and after["JoinAtUtc"] != before["JoinAtUtc"]
            and after["JoinPolicy"] == routes[0]["Policy"], "No distinct completed Join decision under the displayed policy")
    expiry = after["AwaitingJoin"]
    expected = 0 if expiry else 1
    require(after["FollowerNet"] == expected, "Join result disagrees with the strategy ledger")
    physical_fill = None
    for label, net in (("SdkSource", 1), ("SdkA", 0), ("SdkB", 1)):
        initial, final = physical_rows(start, label), physical_rows(end, label)
        require(final[:len(initial)] == initial and initial[-1]["Net"] == net, "Missing continuous paper account history")
        if label != "SdkA" or expiry:
            require(final == initial, "Unexpected order or position event during Join on " + label)
            continue
        old = {r["BrokerKey"] for r in initial if r.get("BrokerKey")}
        changes = final[len(initial):]
        net_after, orders = physical(end, label)
        new = orders.keys() - old
        require(net_after == expected and len(new) == 1 and all(r["Event"] not in
                ("start", "baseline-complete", "baseline_snapshot", "snapshot") and
                (not r.get("BrokerKey") or r["BrokerKey"] in new) for r in changes), "Unexpected extra activity on joining account")
        physical_fill = orders[new.pop()]
    stamp = re.fullmatch(r"/Date\((\d+)\)/", after["JoinAtUtc"])
    require(stamp is not None, "Missing recorded Join time")
    approved_ms = int(stamp[1])
    began_ms = int(datetime.fromisoformat(ui["Steps"][0]["StartedUtc"]).timestamp() * 1000)
    receipt_ms = int(datetime.fromisoformat(ui["CapturedUtc"]).timestamp() * 1000)
    ended_ms = int(datetime.fromisoformat(read(Path(end["sdk"]["SdkA"]) / "manifest.json")["CapturedUtc"]).timestamp() * 1000)
    policy = after["JoinPolicy"]
    require(began_ms <= approved_ms <= receipt_ms and approved_ms <= ended_ms,
            "Join time is outside the observed decision interval")
    corrections = [t["Value"] for t in routes[1]["Tickets"] if t["Value"]["Desired"]["Trade"] == trade_key[len(pin)+1:]
                   and t["Value"].get("CorrectionCheck")]
    report = dict(trade=trade_key, destination=a, choice=choice_file, approved_utc_ms=approved_ms,
                  start_sha256=router_state(start)[1], end_sha256=router_state(end)[1])
    if expiry:
        require(not corrections and ended_ms >= approved_ms + policy["MaximumAgeMs"], "Approval still eligible or already dispatched")
        return dict(report, outcome="expired", follower_orders=[])
    require(len(corrections) == 1, "Missing unique correction audit")
    ticket, = corrections
    check = ticket["CorrectionCheck"]
    order = physical_fill
    fingerprint = {r["Key"]: r["Value"] for r in ticket["FollowerFingerprints"]}
    require(ticket["Correction"] and ticket["FollowerKey"] == order["BrokerKey"] and fingerprint.get(order["BrokerKey"]) == physical_fingerprint(order)
            and order["Contract"] == before["Contract"] and order["BrokerSymbol"] == plan["contract"]
            and order["Action"] == "eTM_OA_Buy" and order["Category"] == "eTM_OC_Market"
            and order["Filled"] == order["Quantity"] == ticket["FollowerFilled"] == 1 and order["State"] == "eTM_OS_Filled",
            "Physical fill differs from the correction")
    entry, = [t["Value"] for t in routes[0]["Tickets"] if t["Value"]["Desired"]["Trade"] == trade_key[len(pin)+1:]
              and not t["Value"]["Desired"]["Exit"] and t["Value"]["LeaderFilled"] == 1]
    leader = physical(start, "SdkSource")[1][entry["LeaderKey"]]
    tick = routes[0]["SourceContext"]["Contract"]["Tick"]
    require(leader["Average"] / tick == before["ReferenceTicks"] and ticket["Desired"]["Side"] == 1,
            "The correction disagrees with the physical leader entry")
    verify_correction_check(check, policy, ticket["Desired"], explicit_join=True, window_start_ms=approved_ms,
                            reference_ticks=leader["Average"] / tick, fill_ticks=order["Average"] / tick)
    return dict(report, outcome="filled", follower_orders=[order["BrokerKey"]], check=check)


def verify_withheld_native_target(directory, case, origin, target, correction_check):
    """Tie the paper-only missed-target control to the actual corrected episode."""
    named = "withheld_named_target" in case
    hold = case["withheld_named_target" if named else "withheld_native_target"]
    pin = case["source_pin"]
    folder = PureWindowsPath(r"C:\ProgramData\AlphaQuest\MirrorQualification\withheld-targets")
    expected_hold = {"instance": pin, "account": "AQ QUAL FOLLOWER A", "contract": "MNQZ6", "receipt_directory": folder.as_posix()}
    if named:
        expected_hold["name"] = "Long TP"
    require(hold == expected_hold, "The withheld target declaration differs")
    data = (directory / "withheld-target.tsv").read_bytes()
    receipt = read(directory / "withheld-target.manifest.json")
    digest = hashlib.sha256(data).hexdigest()
    require(receipt["sha256"] == digest and PureWindowsPath(receipt["source"]) == folder / (pin + ".tsv") and
            receipt["runtime_sha256"] == case["runtime_sha256"], "The withheld-target capture belongs to another run")
    rows = data.decode("utf-8").splitlines()
    require(len(rows) == 1 and len(rows[0].split("\t")) == 6, "Expected one exact withheld-target record")
    stamp, route, order_key, primary, filled, limit = rows[0].split("\t")
    desired = origin["Desired"]
    destination = case["profile"] + "|" + hold["account"]
    require(route == pin + "@" + destination and order_key == "/".join((pin, desired["Trade"], desired["Name"])) and
            primary == target["BrokerKey"] and filled in ("0", "1") and re.fullmatch(r"[1-9]\d*", limit) and
            Decimal(limit) == Decimal(str(target["Limit"])) / Decimal("0.25") and origin["FollowerKey"] is None,
            "The held target differs from the exact unplaced leader target")
    require(stamp.endswith("Z"), "Expected the UTC hold receipt")
    held = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    opened = datetime.fromisoformat(read(directory / "opened-paper-workspace.json")["opened_after"].replace("Z", "+00:00"))
    captured = datetime.fromisoformat(receipt["captured_utc"].replace("Z", "+00:00"))
    offset = held - datetime(1, 1, 1, tzinfo=ZoneInfo("UTC"))
    held_ticks = (offset.days * 86400 + offset.seconds) * 10_000_000 + offset.microseconds * 10
    require(opened <= held <= captured and held_ticks <= correction_check["CheckedUtcTicks"],
            "The hold receipt lies outside the installed correction interval")
    return {"sha256": digest, "route": route, "leader_order": primary, "held_at_utc": stamp,
            "observed_leader_filled_quantity": int(filled)}


def verify_automatic_exit_correction(directory, first, last):
    """Verify a paper market correction on A and the authored target fill on B."""
    case = read(directory / "manifest.json")
    profile = "AQ Mirror Qualification"
    accounts = {"SdkSource": "AQ QUAL LEADER", "SdkA": "AQ QUAL FOLLOWER A", "SdkB": "AQ QUAL FOLLOWER B"}
    source, = case["sources"].values()
    pin = source["instance"]
    require((case["profile"], case["plugin"], case["contract"]) == (profile, "Paper Trader", "MNQZ6") and
            [source["primary"], *source["followers"]] == list(accounts.values()) and
            hashlib.sha256((directory / "AQMirrorQualification.wsp").read_bytes()).hexdigest() == case["workspace_sha256"],
            "The captured correction is outside the declared paper workspace")
    start, end = [read(directory / (name + ".json")) for name in (first, last)]
    (old, start_hash), (new, digest) = router_state(start), router_state(end)
    require(old["TailSequence"] < new["TailSequence"] and not old["Commands"] and not new["Commands"],
            "The correction interval is reversed or has unresolved commands")
    verify_registration(directory / (first + ".json"), pin, source["primary"], source["followers"], case["contract"])
    verify_registration(directory / (last + ".json"), pin, source["primary"], source["followers"], case["contract"])
    added, changes = {}, {}
    for label, account in accounts.items():
        initial, final = [physical_rows(stage, label) for stage in (start, end)]
        require(final[:len(initial)] == initial and initial[-1]["Net"] == 1 and final[-1]["Net"] == 0 and
                not start["physical"][label]["nonterminal"] and not end["physical"][label]["nonterminal"],
                "The independent paper account did not move from one matched long to flat: " + label)
        known = {row["BrokerKey"] for row in initial if row.get("BrokerKey")}
        changes[label] = final[len(initial):]
        require(all(row["Event"] not in ("start", "baseline-complete", "baseline_snapshot", "snapshot") and
                    row.get("BrokerKey") not in known for row in changes[label]), "Order history restarted or an older order changed")
        added[label] = {row["BrokerKey"]: row for row in changes[label] if row.get("BrokerKey")}
        require(all(row["Account"] == account and row["BrokerSymbol"] == case["contract"] and row["Action"] == "eTM_OA_Sell" and
                    row["Quantity"] == 1 for row in added[label].values()), "Unexpected exit terms or account")
    target, = added["SdkSource"].values()
    peer, = added["SdkB"].values()
    named_target = "withheld_named_target" in case
    expected_name = "AQ" + wire_token(pin)[:6] + "_" + wire_token(pin + "/1/Long TP") if named_target else "Profit Target"
    require(target["RawName"] == expected_name and not target["Manual"] and target["Role"] == "eTM_OT_Exit" and
            target["Category"] == "eTM_OC_Limit" and target["State"] == "eTM_OS_Filled" and target["Filled"] == 1 and
            all(peer[key] == target[key] for key in ("Contract", "State", "Filled", "Category", "Limit", "Tif", "Expiry")),
            "The primary and the correction-disabled follower need the same authored target")
    owner = ({"scope": "Exact strategy-authored named target wire", "instance": pin, "trade": "1", "name": "Long TP", "wire": expected_name}
             if named_target else native_ownership(directory, last, {**case, "primary": source["primary"]}, added["SdkSource"]))
    market, = [row for row in added["SdkA"].values() if row["Category"] == "eTM_OC_Market"]
    require(market["Filled"] == 1 and market["State"] == "eTM_OS_Filled", "The automatic correction did not fill")
    market_start = next(i for i, row in enumerate(changes["SdkA"]) if row.get("BrokerKey") == market["BrokerKey"])
    recycled = [row for key, row in added["SdkA"].items() if key != market["BrokerKey"]]
    require(len(recycled) <= 1 and all(row["State"] == "eTM_OS_Cancelled" and not row["Filled"] and
                all(row[key] == target[key] for key in ("Contract", "Category", "Limit", "Tif", "Expiry")) and
                row in changes["SdkA"][:market_start] for row in recycled), "Conflicting exit was not settled before correction")

    archived = reviewed_routes(directory, last, start, end, new, digest)
    held_target = None
    for label, exit_order in (("SdkA", market), ("SdkB", peer)):
        account = accounts[label]
        destination = profile + "|" + account
        before, after = (next(route for route in state if route["Instance"] == pin and route["Destination"] == destination)
                         for state in (old["Routes"], archived))
        initial, = [row["Value"] for row in before["Trades"] if not row["Value"]["Terminal"]]
        terminal, = [row["Value"] for row in after["Trades"] if row["Key"] == initial["Key"]]
        require(initial["LeaderNet"] == initial["FollowerNet"] == 1 and terminal["LeaderNet"] == terminal["FollowerNet"] == 0 and
                terminal["Terminal"] and initial["Policy"] == terminal["Policy"] == case["policies"][account] and
                all(not trade[key] for trade in (initial, terminal) for key in
                    ("External", "Detached", "Skipped", "JoinApproved", "AwaitingJoin", "Correcting")),
                "The episode or its configured policy does not match the independent fills")
        episode = initial["Key"].rsplit("/", 1)[1]
        tickets = [row["Value"] for row in after["Tickets"] if row["Value"]["Desired"]["Trade"] == episode]
        origin, = [ticket for ticket in tickets if ticket["LeaderKey"] == target["BrokerKey"]]
        require(not named_target or origin["Desired"]["NativeKind"] is None and origin["Desired"]["Name"] == "Long TP" and
                origin["Desired"]["Trade"] == "1", "Named target differs from the pinned authored order")
        require(origin["LeaderFilled"] == 1 and origin["Desired"]["Exit"] and
                dict((row["Key"], row["Value"]) for row in origin["LeaderFingerprints"])[origin["LeaderKey"]] == physical_fingerprint(target),
                "Unbound target execution")
        ticket, = [ticket for ticket in tickets if ticket["FollowerKey"] == exit_order["BrokerKey"]]
        corrections = [entry for entry in tickets if entry["Correction"]]
        require(ticket["FollowerFilled"] == 1 and ticket["Desired"]["Exit"] and ticket["Desired"]["Side"] == -1 and
                dict((row["Key"], row["Value"]) for row in ticket["FollowerFingerprints"])[ticket["FollowerKey"]] == physical_fingerprint(exit_order),
                "Unbound follower execution")
        if label == "SdkA":
            require(corrections == [ticket] and ticket["Desired"]["Kind"] == 0 and
                    [row["BrokerKey"] for row in recycled] == ([origin["FollowerKey"]] if origin["FollowerKey"] is not None else []),
                    "Follower A did not place exactly one automatic market correction")
            check = ticket["CorrectionCheck"]
            stamp = re.fullmatch(r"/Date\((\d+)\)/", origin["LeaderEventUtc"])
            tick = before["SourceContext"]["Contract"]["Tick"]
            require(stamp is not None and tick == .25, "Missing source execution time or dated contract tick")
            verify_correction_check(check, terminal["Policy"], ticket["Desired"], explicit_join=False,
                                    window_start_ms=int(stamp[1]), reference_ticks=target["Average"] / tick,
                                    fill_ticks=market["Average"] / tick)
            if "withheld_native_target" in case or named_target:
                held_target = verify_withheld_native_target(directory, case, origin, target, check)
        else:
            require(not corrections and ticket is origin, "The correction-disabled follower did not retain the target")
    result = dict(start_sha256=start_hash, end_sha256=digest, native_owner=owner, leader_target=target["BrokerKey"],
                  follower_correction=market["BrokerKey"], follower_target=peer["BrokerKey"], check=check)
    if named_target:
        result["named_owner"] = result.pop("native_owner")
    if held_target is not None:
        result["withheld_named_target" if named_target else "withheld_native_target"] = held_target
    return result


def verify_two_follower_recovery(directory, join=False):
    plan = read(directory / "manifest.json")
    source = plan["sources"]["TwoFollowerRecovery"]
    pin = source["instance"]
    require(plan["plugin"] == "Paper Trader" and plan["profile"] == "AQ Mirror Qualification" and
            plan["contract"] == "MNQZ6" and hashlib.sha256((directory / "AQMirrorQualification.wsp").read_bytes()).hexdigest()
            == plan["workspace_sha256"], "Unexpected two-follower paper configuration")
    registration = verify_registration(directory / "armed.json", pin, source["primary"], source["followers"], plan["contract"])
    labels = ("SdkSource", "SdkA", "SdkB")
    baseline = read(directory / "armed.json")
    prior = read(directory / "first-flat-check.json") if join else baseline
    initial = {label: physical(prior, label)[1] for label in labels}
    previous = {label: physical_rows(prior, label) for label in labels}
    require(all(physical(baseline, label)[0] == 0 and all(row["State"] in ("eTM_OS_Filled", "eTM_OS_Cancelled", "eTM_OS_Rejected")
                for row in initial[label].values()) for label in labels), "Unsettled paper accounts before isolation")
    working_id = None
    report = []
    episode = "2" if join else "1"
    stages = (("second-a-working", "working"), ("second-a-cancelled", "cancelled"), ("second-market", "missed"),
              ("second-resumed", "resumed"), ("explicit-join", "joined"), ("after-join-window", "expired"),
              ("second-flat", "flat")) if join else (
              ("external-a-working", "working"), ("blocked-resume", "working"), ("external-a-cancelled", "cancelled"),
              ("first-market", "missed"), ("first-resumed", "resumed"), ("first-skipped", "skipped"), ("first-flat-check", "flat"))
    choice_at = None
    for name, phase in stages:
        stage = read(directory / (name + ".json"))
        state, digest = router_state(stage)
        require(not state["Commands"], "An unsettled command remains at " + name)
        routes = {r["Destination"]: r for r in state["Routes"] if r["Instance"] == pin and not r["Disabled"]}
        a, b = [routes[plan["profile"] + "|" + account] for account in ("AQ QUAL FOLLOWER A", "AQ QUAL FOLLOWER B")]
        require(not a["Disconnected"] and not b["Disconnected"] and not b["Paused"] and
                a["Paused"] == (phase in ("working", "cancelled", "missed")), "Unexpected isolation state at " + name)
        filled = phase not in ("working", "cancelled")
        live = filled and phase != "flat"
        additions = {}
        for label in labels:
            rows = physical_rows(stage, label)
            require(rows[:len(previous[label])] == previous[label], "Account history was interrupted at " + name)
            for change in rows[len(previous[label]):]:
                require(change["Event"] not in ("start", "baseline-complete", "baseline_snapshot", "snapshot"),
                        "Account observer restarted at " + name)
                old = initial[label].get(change.get("BrokerKey"))
                if old:
                    require(physical_fingerprint(change) == physical_fingerprint(old) and all(old[k] == change[k] for k in
                            ("State", "Filled", "Average", "Action", "Quantity", "Stop", "Limit", "Tif", "Expiry", "Oco")),
                            "Previously settled paper order changed at " + name)
            previous[label] = rows
            net, orders = physical(stage, label)
            require(net == int(live and label != "SdkA"), "Unexpected physical exposure at " + name)
            additions[label] = {key: row for key, row in orders.items() if key not in initial[label]}
            expected = 1 if label == "SdkA" else int(filled) + int(phase == "flat")
            require(len(additions[label]) == expected, "Unexpected physical order count on " + label + " at " + name)
        key, = additions["SdkA"]
        order = additions["SdkA"][key]
        working_id = working_id or key
        require(working_id == key and order["Category"] == "eTM_OC_Limit" and order["Action"] == "eTM_OA_Buy" and
                order["Quantity"] == 1 and order["Filled"] == 0 and order["BrokerSymbol"] == plan["contract"] and
                order["State"] == ("eTM_OS_Submitted" if phase == "working" else "eTM_OS_Cancelled"),
                "Follower A gained an order or execution outside its one unfilled limit")
        if filled:
            for route in (a, b):
                trade, = [item["Value"] for item in route["Trades"] if item["Key"] == pin + "/" + episode]
                require(trade["LeaderNet"] == int(live) and trade["FollowerNet"] == int(live and route is b) and
                        trade["AwaitingJoin"] == (route is a and phase in ("missed", "resumed")) and
                        trade["Skipped"] == (route is a and not join and phase in ("skipped", "flat")) and
                        not trade["External"] and not trade["Detached"] and trade["Terminal"] == (phase == "flat"),
                        "Strategy trade ledger disagrees with the paper executions at " + name)
                if join and route is a and phase in ("joined", "expired"):
                    match = re.fullmatch(r"/Date\((\d+)\)/", trade["JoinAtUtc"])
                    require(match and trade["JoinApproved"] and trade["JoinPolicy"]["MaximumAgeMs"] == 30000,
                            "Missing recorded explicit Join under the declared window")
                    if phase == "joined":
                        choice_at = int(match[1])
                    else:
                        capture = read(Path(stage["sdk"]["SdkA"]) / "manifest.json")["CapturedUtc"]
                        require(int(match[1]) == choice_at and datetime.fromisoformat(capture.replace("Z", "+00:00")).timestamp()
                                * 1000 > choice_at + trade["JoinPolicy"]["MaximumAgeMs"], "Join observation predates expiry")
                tickets = [item for item in route["Tickets"] if item["Value"]["Desired"]["Trade"] == episode]
                require(len(tickets) == len(additions["SdkSource"]), "Unmapped strategy order at " + name)
                for item in tickets:
                    ticket = item["Value"]
                    leader = additions["SdkSource"][ticket["LeaderKey"]]
                    exit_order = ticket["Desired"]["Exit"]
                    require(leader["RawName"] == "AQ" + wire_token(pin)[:6] + "_" + wire_token(item["Key"]) and
                            not leader["Manual"] and leader["Role"] == ("eTM_OT_Exit" if exit_order else "eTM_OT_Entry") and
                            leader["Action"] == ("eTM_OA_Sell" if exit_order else "eTM_OA_Buy") and
                            leader["Category"] == "eTM_OC_Market" and leader["Quantity"] == leader["Filled"] == 1 and
                            leader["State"] == "eTM_OS_Filled", "Unconfirmed authored paper order at " + name)
                    if route is a:
                        require(ticket["FollowerKey"] is None, "Skipped follower received a mapped order")
                    else:
                        peer = additions["SdkB"][ticket["FollowerKey"]]
                        require(all(peer[k] == leader[k] for k in ("Contract", "BrokerSymbol", "Category", "Action", "Quantity",
                            "Filled", "State", "Tif", "Expiry")), "Healthy follower terms or fills differ")
        report.append({"stage": name, "journal_sha256": digest,
                       "new_physical_ids": {k: sorted(orders) for k, orders in additions.items()}})
    if join:
        choice, = [read(p) for p in directory.glob("join-ui-*.json")]
        form = choice["ui"]["Form"]
        require(choice["trade"] == pin + "/2" and form["route"] == a["Destination"] and
                form["selected"].startswith(pin + "/2 ") and not choice["ui"]["Error"] and choice["ui"]["CompletedSteps"] == 1,
                "Missing installed operator Join for the exact missed trade")
        require(any(s["ui"]["Form"]["route"] == a["Destination"] and not s["ui"]["Error"] and
                    any(row.startswith(pin + "/2 ") and "Maximum correction age exceeded" in row for row in s["ui"]["Form"]["trades"])
                    for s in (read(p) for p in directory.glob("inspect-ui-*.json"))), "Missing installed expiry diagnostic")
        return {"scope": "Installed reproduction of expired Join retaining approval while follower A stayed flat",
                "unallocated_order": working_id, "choice_utc_ms": choice_at, "registration": registration, "stages": report}
    dialogs = [read(p) for p in directory.glob("blocked-resume-dialog-*.json")]
    require(any(not dialog["Error"] and any("unallocated working follower order" in row["Name"] and
                working_id in row["Name"] for row in dialog["Form"]) for dialog in dialogs), "Missing blocked Resume response")
    skips = [read(p) for p in directory.glob("skip-ui-*.json")]
    require(any(s["trade"] == pin + "/1" and not s["ui"]["Error"] and s["ui"]["CompletedSteps"] == 1 and
                s["ui"]["Form"]["route"] == a["Destination"] and s["ui"]["Form"]["selected"].startswith(pin + "/1 ")
                for s in skips), "Missing explicit operator Skip for the affected trade")
    return {"scope": "Installed isolation and explicit Skip with a healthy paper follower",
            "registration": registration, "unallocated_order": working_id, "stages": report}


def verify(directory):
    scenario = read(directory / "scenario.json")
    labels = {"primary_a": "SdkSource", "primary_b": "SdkB", "shared_follower": "SdkA"}
    baseline = read(directory / "baseline.json")
    initial = {name: physical(baseline, label)[1] for name, label in labels.items()}
    observations = []
    for expected in scenario["expected"]:
        stage = read(directory / (expected["stage"] + ".json"))
        require(stage["commands"] == 0, "Unresolved router commands")
        state = read(Path(stage["router"]) / "audit.json")["Audit"]["State"]
        require(not state["Commands"], "Journal has unresolved commands")
        for route in state["Routes"]:
            if route["Disabled"] or scenario.get("active_instances") is not None and route["Instance"] not in scenario["active_instances"]:
                continue
            require(not route["Paused"] and not route["Disconnected"], "Selected route is isolated")
            for trade in route["Trades"]:
                value = trade["Value"]
                if value["Detached"]:
                    continue
                require(value["LeaderNet"] == value["FollowerNet"], "Strategy exposure differs")
                require(not value["External"] and not value["AwaitingJoin"], "Trade requires recovery")
        nets = {}
        for name, label in labels.items():
            net, orders = physical(stage, label)
            require(net == expected["nets"][name], "Unexpected physical exposure in " + expected["stage"])
            require(not stage["physical"][label]["nonterminal"], "Unexpected resting order")
            nets[name] = net
        observations.append({"stage": expected["stage"], "nets": nets, "router": stage["router"]})
    final = read(directory / (scenario["expected"][-1]["stage"] + ".json"))
    counts = {}
    for name, label in labels.items():
        _, orders = physical(final, label)
        added = [row for key, row in orders.items() if key not in initial[name]]
        require(len(added) == scenario["new_physical_orders_expected"][name], "Extra or missing physical orders")
        for row in added:
            require(row["Profile"] == scenario["profile"] and row["BrokerSymbol"] == scenario["contract"], "Unexpected paper profile or capture schema")
            require(row["Category"] == "eTM_OC_Market" and row["Quantity"] == row["Filled"] == 1, "Unexpected paper profile or capture schema")
            require(row["State"] == "eTM_OS_Filled", "Scenario order has not filled")
        counts[name] = len(added)
    return {"status": "passed", "scope": scenario["scope"], "stages": observations, "new_orders": counts}


def verify_native_review(directory):
    """Replay independent paper order histories and explicit decisions on a two-follower native bracket."""
    case = read(directory / "native-review-checkpoints.json")
    manifest = read(directory / "manifest.json")
    manual = verify_mapped_intervention(directory, case["source"], case["leader_order"], "limit-up-one-tick",
                                        case["before"], case["manual"])
    instance = manifest["sources"][case["source"]]["instance"]
    trade_key = instance + "/1"
    labels = ("SdkSource", "SdkA", "SdkB")
    # Expected price changes in ticks relative to each account's own original bracket.
    # A tuple contains the change to the stop followed by the change to the target.
    original, manual_edit, first, second = (0, 0), (0, 1), (2, 2), (4, 4)
    a, b = case["choices"]["A"], case["choices"]["B"]
    checks = [
        (case["before"], (original, original, original), (), ()),
        (case["manual"], (manual_edit, original, original), ("A", "B"), ()),
        (case["first_revision"], (first, original, original), ("A", "B"), ()),
        (a["paused"], (first, original, original), ("B",), ("A",)),
        (case["only_a"], (first, first, original), ("B",), ()),
        (case["superseded"], (second, second, original), ("B",), ()),
        (case["after_stale"], (second, second, original), ("B",), ()),
        (b["paused"], (second, second, original), (), ("B",)),
        (case["both"], (second, second, second), (), ()),
        (case["closed"], None, (), ()),
    ]
    previous_rows, previous_offsets, brackets, fingerprints, closes = {}, {}, {}, {}, {}
    ui_files = []
    prior_tail = -1
    for stage_name, offsets, intervened, paused in checks:
        stage = read(directory / (stage_name + ".json"))
        state, journal_hash = router_state(stage)
        require(state["TailSequence"] >= prior_tail and not state["Commands"], "Unsettled or out-of-order capture")
        prior_tail = state["TailSequence"]
        for side in ("A", "B"):
            destination = manifest["profile"] + "|AQ QUAL FOLLOWER " + side
            route, = [r for r in state["Routes"] if r["Instance"] == instance and r["Destination"] == destination]
            require(not route["Disabled"] and not route["Disconnected"] and route["Paused"] == (side in paused),
                    "Unexpected follower isolation state")
            tick = route["SourceContext"]["Contract"]["Tick"]
            require(tick == 0.25, "Expected the declared MNQ tick")
            trades = [v["Value"] for v in route["Trades"] if v["Key"] == trade_key]
            if offsets is None:
                require(not trades, "Settled trade still present in the active ledger")
            else:
                trade, = trades
                require(trade["External"] == (side in intervened) and not trade["Terminal"] and
                        trade["LeaderNet"] == trade["FollowerNet"] == 1, "Unexpected strategy exposure or intervention state")
        for index, label in enumerate(labels):
            rows = physical_rows(stage, label)
            net = rows[-1]["Net"]
            orders = {r["BrokerKey"]: r for r in rows if r["BrokerKey"]}
            working = {k: r for k, r in orders.items() if r["State"] not in ("eTM_OS_Filled", "eTM_OS_Cancelled", "eTM_OS_Rejected")}
            if label not in brackets:
                require(len(working) == 2, "Expected a single working bracket on each account")
                brackets[label] = {r["Category"]: r for r in working.values()}
                fingerprints[label] = {k: physical_fingerprint(r) for k, r in working.items()}
            else:
                prior = previous_rows[label]
                require(rows[:len(prior)] == prior, "Account observer discontinuity")
                if offsets and previous_offsets[label] == offsets[index]:
                    require(rows == prior, "Unexpected order event on an untouched paper account")
            if offsets is None:
                new_ids = set(orders) - {r["BrokerKey"] for r in previous_rows[label]}
                key, = new_ids
                order = orders[key]
                require(net == 0 and not working and order["Action"] == "eTM_OA_Sell" and
                        order["Category"] == "eTM_OC_Market" and order["State"] == "eTM_OS_Filled" and
                        order["Quantity"] == order["Filled"] == 1 and
                        all(orders[k]["State"] == "eTM_OS_Cancelled" and not orders[k]["Filled"] for k in fingerprints[label]),
                        "Missing strategy close or bracket cancellation")
                closes[label] = key
            else:
                require(net == 1 and set(working) == set(fingerprints[label]), "Unexpected working IDs or account position")
                stop, target = offsets[index]
                for category, field, delta in (("eTM_OC_Stop", "Stop", stop), ("eTM_OC_Limit", "Limit", target)):
                    initial = brackets[label][category]
                    row = working[initial["BrokerKey"]]
                    require(row[field] == initial[field] + delta * tick and row["Quantity"] == 1 and not row["Filled"] and
                            row["Action"] == "eTM_OA_Sell" and row["State"] == "eTM_OS_Submitted" and
                            row["Oco"] == initial["Oco"] and row["Oco"] and row["BrokerSymbol"] == manifest["contract"] and
                            physical_fingerprint(row) == fingerprints[label][row["BrokerKey"]], "Working native exit differs")
                previous_offsets[label] = offsets[index]
            previous_rows[label] = rows

    for side, choice, version in (("A", a, 2), ("B", b, 3), ("B", None, 2)):
        review_name = choice["review"] if choice else case["old_review"]
        confirm_name = choice["confirmation"] if choice else case["stale_confirmation"]
        review = read(directory / review_name)
        confirmation = read(directory / confirm_name)
        ui = confirmation["ui"] if choice else confirmation
        legs = review["expected"]
        require(review["operation"] == "Review" and review["trade"] == trade_key and
                review["destination"] == manifest["profile"] + "|AQ QUAL FOLLOWER " + side and
                len(legs) == 2 and all(f"revision {version}," in line for line in legs) and
                ui["CompletedSteps"] == 1 and not ui["Error"] and ui["Form"]["confirmed"] and
                ui["Form"]["trade"] == trade_key and ui["Form"]["destination"] == review["destination"] and
                all(line in ui["Form"]["text"] for line in legs), "Displayed revision or explicit decision differs")
        ui_files.extend((review_name, confirm_name))
        if choice:
            resume = read(directory / choice["resume"])
            require(resume["operation"] == "Resume adopted" and resume["stage"] == choice["paused"] and
                    resume["destination"] == review["destination"] and resume["trade"] == trade_key and
                    resume["ui"]["CompletedSteps"] == 1 and not resume["ui"]["Error"], "Missing independent Resume")
            ui_files.append(choice["resume"])
    oco = [{r["Oco"] for r in pair.values()} for pair in brackets.values()]
    require(all(len(pair) == 1 for pair in oco) and len(set.union(*oco)) == 3, "Expected one independent OCO group per account")
    return {"trade": trade_key, "manual": manual, "stages": [row[0] for row in checks], "reviews": ui_files,
            "closing_orders": closes, "final_journal_sha256": journal_hash}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--registration", metavar="STAGE", help="Verify the selected strategy's saved paper registration")
    mode.add_argument("--two-follower-skip", action="store_true", help="Verify isolation, healthy copying and an explicit missed-trade Skip")
    mode.add_argument("--two-follower-recovery", action="store_true", help="Verify recorded Skip and reproduce the installed expired Join")
    mode.add_argument("--flat-profile-cycle", nargs=3, metavar=("BEFORE", "NATIVE_RECEIPT", "AFTER"),
                      help="Check the native cycle, both durable route transitions and all three physical accounts")
    mode.add_argument("--working-profile-cycle", nargs=3, metavar=("BEFORE", "NATIVE_RECEIPT", "AFTER"),
                      help="Check native reconnect with three working paper limits against their original physical identities")
    mode.add_argument("--join-outcome", nargs=3, metavar=("BEFORE", "CHOICE_FILE", "AFTER"),
                      help="Check an installed explicit Join against physical account histories, expiry and the saved price policy")
    mode.add_argument("--automatic-exit-correction", nargs=2, metavar=("ENTERED", "EXITED"),
                      help="Check an authorized paper market correction and the control follower's authored target")
    mode.add_argument("--copied-identity", choices=("collision", "repaired"), help="Verify an installed stopped-copy collision or the repaired chart pair")
    mode.add_argument("--workspace", type=Path, help="Verify the declared stopped MC 17 paper workspace before opening it")
    mode.add_argument("--probe-workspace", type=Path, help="Check the declared leader-only fractional price probe workspace")
    mode.add_argument("--probe-case", type=int, choices=range(1, 9), help="Verify raw primary submission, working price and withdrawal")
    mode.add_argument("--runtime", type=Path, metavar="TRACE", help="Match running chart module IDs to the frozen Windows build")
    mode.add_argument("--preflight", type=Path, metavar="TRACE", help="Verify stopped workspace, running build, flat accounts and ready route before a scheduled paper entry")
    mode.add_argument("--preview-recovery", type=Path, metavar="PROBE", help="Verify unsent paper commands from a prior calibration")
    mode.add_argument("--recovered-close", metavar="BROKER_KEY", help="Verify a scoped paper close allocation and subsequent detach")
    mode.add_argument("--native-bracket", choices=("entered", "working", "exited"),
                      help="Verify a one-contract market entry, resting stop/limit OCO and either a bracket fill or scheduled market exit")
    parser.add_argument("--shared-stage", type=Path, help="Also verify the complete shared batch before selecting this strategy's physical orders")
    parser.add_argument("--prior-cancelled-peers", type=Path, metavar="RECEIPT",
                        help="Require unchanged isolated peer ledgers and independently verified paper cancellations from a prior reconnect")
    parser.add_argument("--connection-inspector", type=Path, help="Recompute profile cycle transitions from both durable journals with a reviewed inspector build")
    mode.add_argument("--native-session-close", choices=("entered", "closed"), help="Verify actual paper native session-close lifecycle")
    mode.add_argument("--overlapping-brackets", choices=("first-working", "opposing-working", "first-closed", "both-closed"),
                      help="Verify independent paper OCO membership and exposure on a shared follower")
    mode.add_argument("--manual-limit", choices=("edit-observation", "cancel-observation"),
                      help="Check independent order histories after a manual primary limit edit or cancel")
    mode.add_argument("--mapped-intervention", nargs=5, metavar=("SOURCE", "PRIMARY_ID", "ACTION", "BEFORE", "AFTER"),
                      help="Verify a mapped primary cancel or one-tick limit increase and retained orders on every selected follower")
    mode.add_argument("--native-review", action="store_true", help="Verify independent native revision adoption and rejection of a stale confirmation")
    mode.add_argument("--no-entry", action="store_true", help="Classify an empty scheduled paper window using independent account captures")
    mode.add_argument("--signal-orders", nargs=3, metavar=("SIGNAL", "FLAT_BASELINE", "STAGE"),
                      help="Verify the installed signal and chart owner of every matched primary order")
    parser.add_argument("--require-partial-fill", action="store_true",
                        help="Require a physical partial fill on a reconciled order in the selected signal capture")
    mode.add_argument("--target-before-stop", nargs=3, metavar=("SIGNAL", "FLAT_BASELINE", "STAGE"),
                      help="Report matched executions and a source stop acknowledged after the target filled")
    mode.add_argument("--market-reversal", nargs=3, metavar=("ENTERED", "REVERSED", "FLAT"),
                      help="Verify the declared entry, three market legs, two episodes and three physical account histories")
    mode.add_argument("--shared-orders", nargs=2, metavar=("FLAT_BASELINE", "STAGE"),
                      help="Reconcile accepted orders and per-strategy exposure across the declared shared paper account")
    parser.add_argument("--working-tif", choices=("DAY", "GTC", "GTD"), help="Require one matching working priced order on all three paper accounts")
    parser.add_argument("--expiry-date", type=date.fromisoformat, help="Declared GTD expiry date in the Chicago calendar")
    parser.add_argument("--instance")
    parser.add_argument("--primary")
    parser.add_argument("--follower", action="append")
    parser.add_argument("--contract")
    parser.add_argument("--recovery-stages", nargs=3, metavar=("BEFORE", "ALLOCATED", "DETACHED"),
                        help="Capture names for a recorded close recovery")
    args = parser.parse_args()
    if args.recovery_stages and not args.recovered_close:
        parser.error("--recovery-stages requires --recovered-close")
    if args.connection_inspector and not (args.flat_profile_cycle or args.working_profile_cycle):
        parser.error("--connection-inspector requires a profile cycle")
    if args.working_profile_cycle and not args.connection_inspector:
        parser.error("--working-profile-cycle requires --connection-inspector")
    if args.shared_stage and not (args.native_bracket or args.preflight or args.no_entry):
        parser.error("--shared-stage requires --native-bracket, --preflight or --no-entry")
    if args.prior_cancelled_peers and not args.preflight:
        parser.error("--prior-cancelled-peers requires --preflight")
    if args.require_partial_fill and not args.signal_orders:
        parser.error("--require-partial-fill requires --signal-orders")
    if (args.working_tif and not args.shared_orders or
            (args.expiry_date is not None) != (args.working_tif == "GTD")):
        parser.error("--working-tif requires --shared-orders, and --expiry-date is required only for GTD")
    if args.flat_profile_cycle:
        report = verify_flat_profile_cycle(args.directory, *args.flat_profile_cycle, inspector_build=args.connection_inspector)
    elif args.working_profile_cycle:
        report = verify_working_profile_cycle(args.directory, *args.working_profile_cycle, inspector_build=args.connection_inspector)
    elif args.join_outcome:
        report = verify_join_outcome(args.directory, *args.join_outcome)
    elif args.automatic_exit_correction:
        report = verify_automatic_exit_correction(args.directory, *args.automatic_exit_correction)
    elif args.two_follower_skip or args.two_follower_recovery:
        report = verify_two_follower_recovery(args.directory)
        if args.two_follower_recovery:
            report = {"skip": report, "expired_join": verify_two_follower_recovery(args.directory, join=True)}
    elif args.native_review:
        report = verify_native_review(args.directory)
    elif args.mapped_intervention:
        report = verify_mapped_intervention(args.directory, *args.mapped_intervention)
    elif args.copied_identity:
        repaired = args.copied_identity == "repaired"
        report = verify_copied_identity(args.directory, "both-registered" if repaired else "after-copy-review", repaired)
    elif args.registration is not None:
        if not all((args.instance, args.primary, args.follower, args.contract)):
            parser.error("--registration requires --instance, --primary, --follower and --contract")
        report = verify_registration(args.directory / (args.registration + ".json"), args.instance, args.primary,
                                     args.follower, args.contract)
    elif args.workspace:
        report = verify_saved_workspace(args.directory, args.workspace)
    elif args.probe_workspace:
        report = verify_probe_workspace(args.directory, args.probe_workspace)
    elif args.probe_case:
        report = verify_probe_case(args.directory, args.probe_case)
    elif args.runtime:
        report = verify_running_runtime(args.directory, args.runtime)
    elif args.preflight:
        report = verify_preflight(args.directory, args.preflight, args.shared_stage, args.prior_cancelled_peers)
    elif args.preview_recovery:
        report = verify_preview_recovery(args.directory, args.preview_recovery)
    elif args.recovered_close:
        report = verify_recovered_close(args.directory, args.recovered_close, args.recovery_stages)
    elif args.native_bracket:
        report = verify_native_bracket(args.directory, args.native_bracket, args.shared_stage)
    elif args.native_session_close:
        report = verify_native_session_close(args.directory, args.directory / (args.native_session_close + "-audit.json"), args.native_session_close == "closed")
    elif args.overlapping_brackets:
        names = ("first-working", "opposing-working", "first-closed", "both-closed")
        report = verify_overlapping_brackets(args.directory, args.directory / (args.overlapping_brackets + ".json"), names.index(args.overlapping_brackets))
    elif args.manual_limit:
        report = verify_manual_limit(args.directory, args.manual_limit)
    elif args.no_entry:
        report = verify_no_entry(args.directory, args.shared_stage)
    elif args.signal_orders:
        report = verify_signal_orders(args.directory, *args.signal_orders, require_partial_fill=args.require_partial_fill)
    elif args.target_before_stop:
        report = verify_target_before_stop(args.directory, *args.target_before_stop)
    elif args.market_reversal:
        report = verify_market_reversal(args.directory, *args.market_reversal)
    elif args.shared_orders:
        if args.working_tif:
            report = verify_working_time_in_force(args.directory, *args.shared_orders, args.working_tif, args.expiry_date)
        else:
            report = verify_shared_order_coverage(args.directory, *args.shared_orders)
    else:
        report = verify(args.directory)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
