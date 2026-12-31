"""Local, independently reviewed reference bindings. Captured with immutable audit evidence."""
import base64
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .multicharts_audit_contract import AUDITS
from .multicharts_market import digest, local_file
from .multicharts_parity import compare
from .multicharts_replay import cached_simulation
from .multicharts_workbook import Workbook, parse_book
from .multicharts_workspace import material_inputs
from .strategies.registry import get_strategy

ROOT = Path(__file__).resolve().parent
MC = ROOT.parent / "multicharts"
FILES = ("execution.py", "strategy.py", "ohlc_path.py", "decimal_math.py", "session_calendar.py",
         "execution_scenarios.py", "datasets.py", "prop/native_market_hours.py",
         "strategies/registry.py", "multicharts_parameters.py", "multicharts_market.py",
         "multicharts_workspace.py", "multicharts_positions.py", "multicharts_workbook.py",
         "multicharts_replay.py", "multicharts_parity.py", "multicharts_qualification.py")
SHARED = ("AQMultiAccountRouting.cs", "AQExecutionHost.cs", "AQExecutionGuard.cs")


def identity(chart, mapping, ranges, market):
    spec = AUDITS[chart.strategy]
    strategy = get_strategy(spec.strategy_id)
    installed = Path(os.environ.get("PROGRAMDATA", "")) / (
        "TS Support/MultiCharts .NET64/StudyServer/Techniques/CS/AQMultiAccountRouting.Function.CS")
    try:
        wrapper = digest(installed.read_bytes()) if installed.is_absolute() else ""
    except OSError:
        wrapper = ""
    files = {f: digest((ROOT / f).read_bytes()) for f in FILES}
    if any(isinstance(s, dict) and s.get("quotemanager") for s in market["sources"]):
        from .multicharts_quotemanager import SCRIPT
        files[SCRIPT.name] = digest(SCRIPT.read_bytes())
        files["multicharts_quotemanager.py"] = digest((ROOT / "multicharts_quotemanager.py").read_bytes())
    if spec.replay.protection == "orb":
        shared = "strategies/vwap_pullback_adx.py"
        files[shared] = digest((ROOT / shared).read_bytes())
    files.update({f: digest((MC / f).read_bytes()) for f in SHARED})
    code = dict(repository=chart.source_sha256, installed=chart.installed_source_sha256,
                installed_wrapper=wrapper, python=strategy.description()["source_sha256"], dependencies=files)
    # Routing and display-only inputs cannot change the expected calculation.
    history = [{k: v for k, v in r.items() if r["RangeName"] != "BACK"
                or k not in ("StartDateId", "FinishDateId")} for r in ranges]
    scope = dict(strategy=spec.strategy_id, contract=asdict(spec), replay_contract=asdict(spec.replay),
                 platform=chart.version,
                 code=code, parameters=mapping["values"], mapping=mapping["version"],
                 model=mapping["model"], execution=mapping["execution"], history=history,
                 series=chart.series, execution_contract=chart.contract, calendar=market["calendar"],
                 sources=market["sources"], zone=chart.zone, tick=chart.tick, multiplier=chart.point_value)
    if market.get("publisher"):
        scope["publisher"] = market["publisher"]
    return dict(scope=scope, sha256=digest(scope))


def qualify(archive, chart, mapping, ranges, identity, market, result):
    """An entry in the trusted local archive authorizes comparison, never a verdict."""
    evidence = dict(state="unqualified strategy", issues=list(mapping["warnings"]),
                    limitation="Historical equivalence only. Installed files cannot attest to a loaded binary.")
    if market.get("omitted_closes"):
        evidence["state"] = "provisional"
        evidence["issues"].append("Missing 4:00 PM Central session closes were skipped. "
                                  "Indicators and later executions may differ. Historical parity is unverified.")
        return evidence
    code = identity["scope"]["code"]
    if not all((code["repository"], code["installed"], code["installed_wrapper"])):
        evidence["state"] = "source identity unavailable"
        return evidence
    refs = [r for r in archive.sources().get("references", []) if r["signal"] == chart.strategy]
    matches = [r for r in refs if r["scope_sha256"] == identity["sha256"]]
    if not matches:
        if refs:
            evidence["state"] = "version or scope changed"
        return evidence
    if len(matches) != 1:
        raise ValueError("Select one independently reviewed reference for the exact scope")
    review, = matches
    evidence.update(state="provisional", review=review)
    name = review["file"]
    sdk = name.endswith(".aqtrades")
    local_file(archive.root, name, ".aqtrades" if sdk else ".xlsx")
    raw = archive.read(name)
    if digest(raw) != review["reference_sha256"]:
        raise ValueError("Reference changed. Retain the original and review a new scope.")
    book = Workbook(chart=chart)
    if sdk:
        # Only the original confirmed key may introduce a reference. Another
        # chart may reuse it if the exact calculation scope and inputs agree.
        book.chart = chart.model_copy(update={"fingerprint": review["reference_key"]})
        book.positions = raw.decode("utf-8-sig")
    else:
        book.chart = chart.model_copy(update={"inputs": material_inputs(chart.inputs)})
        book.xlsx = base64.b64encode(raw).decode()
    reference = parse_book(book)
    cutoff = datetime.fromisoformat(reference["end"])
    if cutoff > datetime.fromisoformat(market["cutoff"]):
        evidence["issues"].append("Reference ends after this audit cutoff")
        return evidence
    if reference["end"] == market["cutoff"]:
        historical, replay = market, result
    else:
        start = archive.first_bar(chart, ranges, cutoff)
        historical, bars, calendar = archive.acquire(chart, start, cutoff)
        replay = cached_simulation(archive, identity, historical, chart, mapping, bars, calendar)
    comparison = compare(reference, replay)
    evidence.update(comparison=comparison, reference_base64=base64.b64encode(raw).decode(),
                    reference_market_sha256=historical["sha256"])
    if historical is not market:
        evidence["reference_market"] = historical
    if historical["sha256"] != review["market_sha256"]:
        evidence["issues"].append("Historical series revised or unverified. Review source equivalence.")
    for key in ("source_review", "data_review", "session_review", "execution_review"):
        if not isinstance(review.get(key), str) or not review[key].strip():
            evidence["issues"].append("Missing independent " + key.replace("_", " "))
    if not comparison["exact"]:
        evidence["issues"].append("Historical executions or coverage differ. Inspect comparison rows.")
    if not evidence["issues"]:
        evidence["state"] = "qualified"
    return evidence
