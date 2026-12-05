"""Integrity checks for exported installed-host diagnostic evidence."""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

MODULE = Path(__file__).parents[1] / "scripts/read_multicharts_capture.py"
spec = importlib.util.spec_from_file_location("multicharts_capture", MODULE)
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


def row(event, **kwargs):
    return {"Schema": 1, "Profile": "Paper", "Account": "Qualification", "Event": event,
            "OrderId": "physical-1", "ObservedUtc": "2026-12-01T00:00:00Z", **kwargs}


def test_existing_paper_copy_activation_must_match_the_one_recorded_paste(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_copy_recovery import COPY_ACTIVATION_ERROR, PAPER_WINDOW, verified_native_copy

    path = tmp_path / "native-copy-ui.json"
    common = dict(ForegroundId=3468, ForegroundTitle=PAPER_WINDOW)
    binding = dict(original=100, original_identity="1" * 32, baseline_journal="2" * 64)
    pasted = dict(binding, before=[100, 101], after=[100, 101, 102], copy_shortcut_sent=True, paste_shortcut_sent=True)
    failed = dict(common, Error=COPY_ACTIVATION_ERROR, Nonce="paste", Form=pasted,
                  CompletedSteps=0, Steps=[], CapturedUtc="2026-12-04T01:57:16.1514643Z")
    path.write_text(json.dumps(failed))
    active = dict(binding, original_copy_receipt=hashlib.sha256(path.read_bytes()).hexdigest(),
                  before=pasted["after"], after=[102, 100, 101], copy=102, active=True)
    activation_path = tmp_path / "native-copy-activated-ui.json"
    activation = dict(common, Error=None, Nonce="activate", CompletedSteps=1, Form=active,
                      Steps=[dict(Action="activate-existing-native-copy", StartedUtc="2026-12-04T02:00:30Z")])
    activation_path.write_text(json.dumps(activation))
    assert verified_native_copy(tmp_path) == dict(pasted, copy=102)

    activation_path.write_text(json.dumps(dict(activation, Form=dict(active, after=[100, 101, 103]))))
    with pytest.raises(ValueError, match="unchanged native chart inventory"):
        verified_native_copy(tmp_path)
    activation_path.write_text(json.dumps(dict(activation, Form=dict(active, copy=101))))
    with pytest.raises(ValueError, match="exactly one new native chart"):
        verified_native_copy(tmp_path)
    activation_path.write_text(json.dumps(activation))
    path.write_text(json.dumps(dict(failed, CapturedUtc="2026-12-04T01:57:17Z")))
    with pytest.raises(ValueError, match="original paste receipt"):
        verified_native_copy(tmp_path)


def test_soak_cannot_replace_a_missing_minute_with_an_early_sample(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_settlement_soak import verify

    fixture = b"fixture"
    fingerprint = hashlib.sha256(fixture).hexdigest()
    (tmp_path / "CoreLoad.exe").write_bytes(fixture)
    (tmp_path / "results.json").write_text(json.dumps({"artifact_sha256": {"CoreLoad.exe": fingerprint}}))
    (tmp_path / "errors.txt").write_bytes(b"")
    start = datetime(2026, 12, 3, tzinfo=timezone.utc)
    (tmp_path / "run.json").write_text(json.dumps({"fixture_sha256": fingerprint, "minutes": 2,
                                                  "interval_ms": 60_000, "started_utc": start.isoformat()}))

    def capture(middle_elapsed, *, utc_scale=1, terminal_elapsed=120.25):
        rows = []
        for index, elapsed in enumerate((0.25, middle_elapsed, 120.25)):
            rows.append({"utc": (start + timedelta(seconds=elapsed * utc_scale + 2)).isoformat(),
                         "elapsed_seconds": terminal_elapsed if index == 2 else elapsed,
                         "complete": index == 2, "settled_ledgers": min(index + 1, 2) * 10, "hot_tickets": 990,
                         "private_bytes": 1_000, "managed_bytes": 500, "private_delta_after_warmup": 0,
                         "private_delta_from_start": 100, "one_core_cpu_pct": 0.1, "durable_sequence": index})
        samples = "\n".join(map(json.dumps, rows)).encode()
        (tmp_path / "samples.jsonl").write_bytes(samples)
        (tmp_path / "result.json").write_text(json.dumps({"sample": rows[-1], "completed": True, "exit_code": 0,
            "samples_sha256": hashlib.sha256(samples).hexdigest(), "ended_utc": (start + timedelta(seconds=123)).isoformat()}))

    capture(60.25)
    assert verify(tmp_path, tmp_path, 2)["samples"] == 3
    run_path = tmp_path / "run.json"
    opening_receipt = json.loads(run_path.read_text())
    run_path.write_text(json.dumps(dict(opening_receipt, started_utc=(start + timedelta(seconds=10)).isoformat())))
    with pytest.raises(ValueError, match="outside the Windows process receipt"):
        verify(tmp_path, tmp_path, 2)
    run_path.write_text(json.dumps(opening_receipt))
    result_path = tmp_path / "result.json"
    terminal_receipt = json.loads(result_path.read_text())
    result_path.write_text(json.dumps(dict(terminal_receipt, ended_utc=(start + timedelta(seconds=6)).isoformat())))
    with pytest.raises(ValueError, match="outside the Windows process receipt"):
        verify(tmp_path, tmp_path, 2)
    capture(60.25)
    samples = tmp_path / "samples.jsonl"
    rows = [json.loads(line) for line in samples.read_bytes().splitlines()]
    rows[1]["one_core_cpu_pct"] = float("nan")
    samples.write_text("\n".join(map(json.dumps, rows)) + "\n")
    result_path.write_text(json.dumps(dict(terminal_receipt, samples_sha256=hashlib.sha256(samples.read_bytes()).hexdigest())))
    with pytest.raises(ValueError, match="Invalid soak CPU sample"):
        verify(tmp_path, tmp_path, 2)
    capture(59.25)
    with pytest.raises(ValueError, match="Missing scheduled soak sample at minute 1"):
        verify(tmp_path, tmp_path, 2)
    capture(60.25, utc_scale=0.5)
    with pytest.raises(ValueError, match="terminal UTC sample predates the required soak duration"):
        verify(tmp_path, tmp_path, 2)
    capture(60.25, terminal_elapsed=float("inf"))
    with pytest.raises(ValueError, match="Invalid soak elapsed time"):
        verify(tmp_path, tmp_path, 2)


def test_revised_latency_boundary_preserves_historical_measurement(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from compare_multicharts_callback_timing import assess_release_latency

    result = {"baseline_p99_ms": 2, "candidate_p99_ms": 1002, "within_5pct": False}
    assert assess_release_latency(result)["within_target"]
    assert result["within_5pct"] is False
    assert not assess_release_latency(dict(result, candidate_p99_ms=1002.001))["within_target"]
    for invalid in (float("nan"), float("inf"), -1):
        with pytest.raises(ValueError, match="finite nonnegative"):
            assess_release_latency(dict(result, candidate_p99_ms=invalid))


def test_interrupted_soak_interval_requires_authenticated_continuous_evidence(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_settlement_soak import verify_captured_interval

    fixture = b"captured-fixture"
    digest = hashlib.sha256(fixture).hexdigest()
    (tmp_path / "CoreLoad.exe").write_bytes(fixture)
    (tmp_path / "results.json").write_text(json.dumps({"artifact_sha256": {"CoreLoad.exe": digest}}))
    start = datetime(2026, 12, 4, tzinfo=timezone.utc)
    samples = tmp_path / "samples.jsonl"
    receipt = tmp_path / "capture.json"
    rows = [dict(utc=(start + timedelta(seconds=i * 60 + 2)).isoformat(), elapsed_seconds=i * 60 + .25,
                 complete=False, settled_ledgers=(i + 1) * 10, hot_tickets=990, private_bytes=1000,
                 managed_bytes=500, private_delta_after_warmup=0, private_delta_from_start=100,
                 one_core_cpu_pct=.2, durable_sequence=i + 1) for i in range(3)]

    def save():
        samples.write_text("\n".join(map(json.dumps, rows)) + "\n")
        receipt.write_text(json.dumps({"receipt": dict(
            run=dict(fixture_sha256=digest, interval_ms=60000, started_utc=start.isoformat()),
            sha256=hashlib.sha256(samples.read_bytes()).hexdigest(), bytes=samples.stat().st_size,
            utc=(start + timedelta(seconds=125)).isoformat())}))

    save()
    assert verify_captured_interval(tmp_path, samples, receipt, 2)["samples"] == 3
    assert all(row["complete"] is False for row in rows)
    with pytest.raises(ValueError, match="shorter"):
        verify_captured_interval(tmp_path, samples, receipt, 3)
    samples.write_bytes(samples.read_bytes() + b" ")
    with pytest.raises(ValueError, match="identity"):
        verify_captured_interval(tmp_path, samples, receipt, 2)
    rows[1]["elapsed_seconds"] = 59
    save()
    with pytest.raises(ValueError, match="missing or invalid minute"):
        verify_captured_interval(tmp_path, samples, receipt, 2)
    rows[1]["elapsed_seconds"] = 60.25
    rows[-1]["utc"] = (start + timedelta(seconds=119)).isoformat()
    save()
    with pytest.raises(ValueError, match="UTC duration"):
        verify_captured_interval(tmp_path, samples, receipt, 2)


def test_paper_receipt_report_keeps_first_observed_fill_distinct_from_working(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_order_receipts as receipts

    account = "AQ Mirror Qualification|AQ QUAL FOLLOWER A"
    route, order, physical = f"source@{account}", "source/1/entry", f"{account}|9"
    prepared_at, claimed_at = "/Date(100)/", "/Date(120)/"
    pending = {"Id": "entry", "Route": route, "OrderKey": order, "Action": 0, "AtUtc": prepared_at}
    command = dict(pending, AtUtc=claimed_at, DurableSequence=2, Taken=True, Failure=None)
    replay = {"Format": 2, "InitialJournalSHA256": "before", "FinalJournalSHA256": "after", "Route": route, "Timeline": [
        {"Type": "Command", "Expected": pending, "Envelope": 2, "AtUtc": prepared_at, "Key": order},
        {"Type": "Sent", "Expected": command, "Envelope": 3, "AtUtc": claimed_at, "Key": order, "Physical": physical},
        {"Type": "Follower", "Observation": {"BrokerKey": physical, "PhysicalFingerprint": "original", "State": 1, "AtUtc": "/Date(200)/"}},
    ]}
    baseline = {"Event": "baseline-complete"}
    sent = {"BrokerKey": physical, "Generated": "/Date(125)/", "Utc": "/Date(130)/", "State": "eTM_OS_Sent", "fingerprint": "original"}
    filled = dict(sent, Utc="/Date(200)/", State="eTM_OS_Filled")
    before, after = {"hash": "before", "rows": [baseline]}, {"hash": "after", "rows": [baseline, sent, filled], "sdk": {"SdkA": str(tmp_path)}}
    monkeypatch.setattr(receipts, "router_state", lambda capture: ({}, capture["hash"]))
    monkeypatch.setattr(receipts, "physical_rows", lambda capture, _: capture["rows"])
    monkeypatch.setattr(receipts, "physical_fingerprint", lambda event: event["fingerprint"])
    (tmp_path / "manifest.json").write_text(json.dumps({"SHA256": "observer"}))

    sample, = receipts.measure(replay, before, after)["commands"]
    assert (sample["prepare_to_claim_ms"], sample["claim_to_generation_ms"], sample["generation_to_first_observation_ms"]) == (20, 5, 75)
    assert sample["first_observed_state"] == "eTM_OS_Filled"
    with pytest.raises(ValueError, match="observation used in replay is missing"):
        receipts.measure(replay, before, dict(after, rows=[baseline, sent]))
    with pytest.raises(ValueError, match="physical ID changed"):
        receipts.measure(replay, before, dict(after, rows=[baseline, sent, dict(filled, fingerprint="reused")]))


def test_shared_follower_close_checks_strategy_size_and_transient_peer_edits(monkeypatch, tmp_path):
    from copy import deepcopy

    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_order_receipts as receipts

    route, order_key, follower_id = "A@Paper|Shared", "A/1/Flat", "Paper|Shared|40"
    terms = dict(Kind=0, Exit=True, Quantity=4)
    order = dict(Id="cmd", Route=route, OrderKey=order_key, Order=terms, Correction=False, Failure=None,
                 Action=0, BrokerKey=None, Taken=False, AtUtc="/Date(100)/")
    completed = dict(Key=route, Tickets=[dict(Key=order_key, Value=dict(Pending=None, FollowerKey=follower_id,
        FollowerFilled=4, FollowerFingerprints=[dict(Key=follower_id, Value="close-generation")]))])
    window = [(10, dict(Command=order)),
              (11, dict(Command=dict(order, Taken=True, AtUtc="/Date(110)/", DurableSequence=10))),
              (12, dict(CompletedCommand="cmd", Route=completed))]
    peer = dict(BrokerKey="Paper|Shared|39", State="eTM_OS_Submitted", Stop=27000,
                Oco="B-oco", fingerprint="peer-generation", Event="changed")
    filled = dict(BrokerKey=follower_id, State="eTM_OS_Filled", Quantity=4, Filled=4,
                  fingerprint="close-generation", Utc="/Date(120)/", Event="changed")
    before, after = {"rows": [peer]}, {"rows": [peer, filled]}
    monkeypatch.setattr(receipts, "physical_rows", lambda stage, account: stage["rows"])
    monkeypatch.setattr(receipts, "physical_fingerprint", lambda row: row["fingerprint"])
    monkeypatch.setattr(receipts, "verified_command_window", lambda *args: (window, {"verified_records": 3}))
    _, commands = receipts.measure_scoped_close(before, after, route, {follower_id: "close"}, 4, tmp_path, "dotnet")
    assert [row["order"] for row in commands] == [follower_id]
    compressed = deepcopy(window)
    for _, row in compressed[:2]:
        row["Command"]["Order"]["Quantity"] = 2
    compressed[-1][1]["Route"]["Tickets"][0]["Value"]["FollowerFilled"] = 2
    monkeypatch.setattr(receipts, "verified_command_window", lambda *args: (compressed, {"verified_records": 3}))
    with pytest.raises(ValueError, match="expected physical action"):
        receipts.measure_scoped_close(before, {"rows": [peer, dict(filled, Quantity=2, Filled=2)]}, route,
                                      {follower_id: "close"}, 4, tmp_path, "dotnet")

    protected = {"SdkA": {peer["BrokerKey"]: {"State": peer["State"], "Stop": peer["Stop"],
                                               "Oco": peer["Oco"], "physical_fingerprint": peer["fingerprint"]}}}
    assert receipts.verify_unchanged_physical_orders(before, {"rows": [peer, filled, peer]}, protected) == {"SdkA": 1}
    with pytest.raises(ValueError, match="surviving strategy order changed"):
        receipts.verify_unchanged_physical_orders(before, {"rows": [peer, filled, dict(peer, Stop=27001), peer]}, protected)


def test_sdk_driver_timing_requires_the_same_host_operation(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_order_receipts as receipts

    context = {"HostProcess": 1, "Thread": 2, "Account": "follower A", "Profile": "paper", "Contract": "MNQZ6"}
    claim = dict(context, Command="one", Event="claimed-before-sdk", Detail="Modify", Utc="/Date(120)/")
    returned = dict(claim, Event="modify-returned", Utc="/Date(129)/")
    denied = dict(claim, Command="two", Utc="/Date(130)/")
    records = [claim, returned, denied, dict(denied, Event="uncertain-no-retry", Utc="/Date(133)/")]
    monkeypatch.setattr(receipts, "physical_rows", lambda *_: records)
    (tmp_path / "manifest.json").write_text(json.dumps({"SHA256": "observer"}))
    accepted, failed = receipts.measure_sdk_calls(tmp_path)["commands"]
    assert accepted["claim_to_sdk_driver_return_ms"] == 9
    assert failed["outcome"] == "uncertain-no-retry" and failed["claim_to_sdk_driver_return_ms"] is None
    returned["Thread"] += 1
    with pytest.raises(ValueError, match="different host, account or contract"):
        receipts.measure_sdk_calls(tmp_path)


def test_amendment_timing_requires_revised_working_terms_on_the_original_order(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_order_receipts as receipts

    key = "paper|follower|9"
    original = {"Kind": 3, "Side": 1, "Exit": False, "Tif": "GTC", "Expiry": None, "Group": None,
                "Quantity": 1, "StopTicks": 104_000, "LimitTicks": 104_004}
    revised = dict(original, Quantity=2, StopTicks=104_004, LimitTicks=104_008)
    working = {"BrokerKey": key, "BrokerSymbol": "MNQZ6", "Role": "eTM_OT_Entry", "Action": "eTM_OA_Buy",
               "Filled": 0, "Tif": "eTM_TIF_GTC", "Expiry": None, "Manual": False, "Oco": "",
               "Category": "eTM_OC_StopLimit", "Quantity": 1, "Stop": 26_000, "Limit": 26_001,
               "State": "eTM_OS_Submitted", "Utc": "/Date(100)/", "fingerprint": "original"}
    preparing = dict(working, State="eTM_OS_PreSubmitted", Tif="eTM_TIF_UNSPECIFIED", Utc="/Date(90)/")
    pending = dict(working, State="eTM_OS_PreChanged", Quantity=2, Stop=26_001, Limit=26_002, Utc="/Date(200)/")
    amended = dict(pending, State="eTM_OS_Submitted", Utc="/Date(500)/")
    cancelled = dict(amended, State="eTM_OS_Cancelled", Utc="/Date(800)/")
    monkeypatch.setattr(receipts, "physical_fingerprint", lambda row: row["fingerprint"])

    def measure(last_working):
        return receipts.amendment_observation([preparing, working, pending, last_working, cancelled],
                                              key, "original", original, revised, leader=True)

    assert measure(amended) == (100, 500)
    with pytest.raises(ValueError, match="revised working acknowledgements"):
        measure(dict(amended, State="eTM_OS_PreChanged"))
    with pytest.raises(ValueError, match="revised working acknowledgements"):
        measure(dict(amended, Limit=26_001))
    with pytest.raises(ValueError, match="physical order identity"):
        measure(dict(amended, fingerprint="rebuilt"))
    with pytest.raises(ValueError, match="physical order identity"):
        measure(dict(amended, Manual=True))


def test_no_command_window_checks_the_entire_journal_interval(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_order_receipts as receipts

    def endpoint(name, tail, raw, commands=None):
        folder = tmp_path / name
        folder.mkdir(exist_ok=True)
        (folder / "capture.snapshot.journal").write_bytes(raw)
        (folder / "audit.json").write_text(json.dumps({"Audit": {"SourceSha256": hashlib.sha256(raw).hexdigest(),
            "State": {"TailSequence": tail, "Commands": commands or []}}}))
        return {"router": str(folder), "tail": tail}

    before = endpoint("before", 5, b"first\n")
    after = endpoint("after", 7, b"first\nnext\nlast\n")

    def verify(rows):
        monkeypatch.setattr(receipts.subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], 0, "".join(f"{sequence}\t{json.dumps(row)}\n" for sequence, row in rows), ""))
        return receipts.verify_no_commands(before, after, "reducer.dll", "dotnet")

    assert verify([(6, {}), (7, {})])["verified_records"] == 2
    with pytest.raises(ValueError, match="lacks consecutive durable records"):
        verify([(7, {})])
    for command, completed in [({"Command": {"Id": "amend"}}, {"CompletedCommand": "amend"}),
                               ({"SentAmendment": "amend"}, {})]:
        with pytest.raises(ValueError, match="contains a follower command or receipt"):
            verify([(6, command), (7, completed)])
    endpoint("after", 7, b"other\nnext\nlast\n")
    with pytest.raises(ValueError, match="exact prefix"):
        verify([(6, {}), (7, {})])


def test_paper_package_manifest_cannot_describe_different_signal_or_runtime_bytes(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from package_multicharts_paper_review import PAPER_MANIFEST, validate_paper_manifest

    names = ("Noise", "OvernightBiasORB", "RelStrength", "TwinContinuation", "VwapPullbackADX")
    originals = {f"AQQual_{name}_Signal.cs": f"multicharts/signals/{name}/OFB_{name}_Signal.cs" for name in names}
    sources = {name: "original" for name in originals.values()}
    sources.update({"multicharts/source.cs": "driver", "multicharts/monitor.cs": "monitor", "multicharts/router.cs": "router"})
    compiled = {f"routing-qualification/{name}": "generated" for name in originals}
    runtime = "AQMirrorQualificationRuntime_" + "a" * 12 + ".dll"
    compiled.update({"routing-qualification/AQMirrorQualificationRouting.cs": "function",
                     "routing-qualification/AQMirrorQualificationRuntime.cs": "a" * 64,
                     "routing-qualification/" + runtime: "runtime"})
    build = {"source_sha256": sources, "artifact_sha256": compiled}
    manifest = {"format": 1, "kind": "qualification-router", "bundle_sha256": "function",
                "qualification_constraints": {"profile": "AQ Mirror Qualification", "plugin": "Paper Trader"},
                "shared_runtime": {"source": "AQMirrorQualificationRuntime.cs", "source_sha256": "a" * 64, "dll": runtime},
                "signal_copies": {copy: {"source": name, "source_sha256": "original", "copy_sha256": "generated"}
                                  for copy, name in originals.items()},
                "sources": {"multicharts/router.cs": "router"},
                "qualification_source": {"source": "multicharts/source.cs", "sha256": "driver"},
                "qualification_monitor": {"source": "multicharts/monitor.cs", "sha256": "monitor"}}

    def payload():
        return json.dumps(manifest).encode()

    validate_paper_manifest(payload(), build)
    manifest["shared_runtime"]["dll"] = "wrong.dll"
    with pytest.raises(ValueError, match="different runtime or Function"):
        validate_paper_manifest(payload(), build)
    manifest["shared_runtime"]["dll"] = runtime
    manifest["signal_copies"]["AQQual_Noise_Signal.cs"]["copy_sha256"] = "wrong-source"
    with pytest.raises(ValueError, match="reviewed paper signal"):
        validate_paper_manifest(payload(), build)
    manifest["signal_copies"]["AQQual_Noise_Signal.cs"]["copy_sha256"] = "generated"
    compiled[PAPER_MANIFEST] = hashlib.sha256(payload()).hexdigest()
    validate_paper_manifest(payload(), build)
    with pytest.raises(ValueError, match="differs from the frozen build"):
        validate_paper_manifest(payload() + b"\n", build)


def test_observer_transfer_requires_retained_orders_and_only_the_scoped_cancellation(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_observer_transfer as transfer

    def order(account, key):
        return dict.fromkeys(transfer.TERMS, None) | {
            "BrokerKey": key, "Profile": "AQ Mirror Qualification", "Account": account, "McId": key, "BrokerId": key,
            "BrokerSymbol": "MNQZ6", "Detail": f"{key}|{key}|2026-12-03T16:00:00.0000000Z", "Quantity": 1, "Filled": 0,
            "State": transfer.WORKING, "Event": "changed", "Net": 0, "Utc": "/Date(1796313600000)/",
        }

    leader = order("AQ QUAL LEADER", "leader")
    follower = order("AQ QUAL FOLLOWER A", "follower")
    working = {"SdkSource": [leader], "SdkA": [follower], "SdkB": [{"Net": 0}]}
    stopped = {**working, "SdkSource": [leader, dict(leader, Utc="/Date(1796313605000)/")]}
    expected = {"SdkSource": {"leader"}, "SdkA": {"follower"}, "SdkB": set()}
    cancelled = {**stopped, "SdkA": [follower, dict(follower, State="eTM_OS_PreCancelled"),
                                    dict(follower, State="eTM_OS_Cancelled", Utc="/Date(1796313610000)/")]}
    monkeypatch.setattr(transfer, "physical_rows", lambda capture, label: capture[label])
    histories, inventories, fingerprints = transfer.working_orders(working, stopped, expected)
    transitions = transfer.verify_follower_cancellation(histories, inventories, cancelled, "follower")
    assert set(fingerprints) == {"leader", "follower"} and transitions[-1] == {"state": "eTM_OS_Cancelled", "utc_ms": 1796313610000}

    leader_withdrawn = {**stopped, "SdkSource": [dict(leader, State="eTM_OS_Cancelled")]}
    with pytest.raises(ValueError, match="Stopping the source did not retain"):
        transfer.working_orders(working, leader_withdrawn, expected)
    restarted_handoff = {**stopped, "SdkSource": [dict(leader, Utc="/Date(1796313605000)/")]}
    with pytest.raises(ValueError, match="observer restarted.*during handoff"):
        transfer.working_orders(working, restarted_handoff, expected)
    replaced_then_restored = {**stopped, "SdkSource": [leader, dict(leader, Limit=1), leader]}
    with pytest.raises(ValueError, match="changed on SdkSource while the source stopped"):
        transfer.working_orders(working, replaced_then_restored, expected)
    filled = {**stopped, "SdkA": [follower, dict(follower, State="eTM_OS_Filled", Filled=1)]}
    with pytest.raises(ValueError, match="Unexpected order, execution or account event"):
        transfer.verify_follower_cancellation(histories, inventories, filled, "follower")
    restarted = {**cancelled, "SdkA": cancelled["SdkA"][1:]}
    with pytest.raises(ValueError, match="observer restarted"):
        transfer.verify_follower_cancellation(histories, inventories, restarted, "follower")


def test_observer_transfer_source_callback_window_is_continuous(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_observer_transfer import verify_callback_absence

    label, instance = "PumpTransferDec04", "1" * 32
    module = "11111111-1111-1111-1111-111111111111"
    source_name = f"{label}-20261203-160000-{'0' * 32}.tsv"
    source = rf"C:\ProgramData\AlphaQuest\MirrorQualification\routing-source\{source_name}"
    log = f"2026-12-03T16:00:00Z\treport\t{label}\t\tAQ Mirror Qualification\tAQ QUAL LEADER\tV2|{instance}\t5\tTimer\tFalse\tFalse\trouterAssembly={instance}\n".encode()
    before, after = (tmp_path / name for name in ("before", "after"))

    def capture(path, utc, content=log, inventory=None):
        path.mkdir(exist_ok=True)
        (path / "callbacks.tsv").write_bytes(content)
        receipt = {"Source": source, "Utc": utc, "Bytes": len(content), "SHA256": hashlib.sha256(content).hexdigest()}
        if inventory is not None:
            receipt["SourceInventory"] = inventory
        (path / "manifest.json").write_text(json.dumps(receipt))

    capture(before, "2026-12-03T16:00:01Z")
    capture(after, "2026-12-03T16:01:05Z")
    start, end, prefix = verify_callback_absence(before, after, label, instance, module)
    assert (end - start).total_seconds() == 64 and prefix == hashlib.sha256(log).hexdigest()
    with pytest.raises(ValueError, match="inventory changed or was not recorded"):
        verify_callback_absence(before, after, label, instance, module, require_inventory=True)
    capture(after, "2026-12-03T16:01:05Z", log * 2)
    with pytest.raises(ValueError, match="callback prefix changed"):
        verify_callback_absence(before, after, label, instance, module)

    initial = {source_name: {"Bytes": len(log), "LastWriteUtc": "2026-12-03T16:00:00Z"}}
    capture(before, "2026-12-03T16:00:01Z", inventory=initial)
    capture(after, "2026-12-03T16:01:05Z", inventory=initial)
    assert verify_callback_absence(before, after, label, instance, module, require_inventory=True) == (start, end, prefix)
    restarted = {**initial, f"{label}-20261203-160045-{'1' * 32}.tsv": {"Bytes": 120, "LastWriteUtc": "2026-12-03T16:00:45Z"}}
    capture(after, "2026-12-03T16:01:05Z", inventory=restarted)
    with pytest.raises(ValueError, match="inventory changed"):
        verify_callback_absence(before, after, label, instance, module, require_inventory=True)


def test_observer_transfer_resting_limit_uses_fresh_dated_quote(monkeypatch):
    from datetime import datetime

    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_observer_transfer import verify_entry_quote, verify_resting_entry_quote

    captured = {"rows": [{"mode": "symbol", "exit": 0, "timeout": False, "error": "",
                          "output": "QUOTE|2026-12-04T05:00:00Z|2026-12-04T04:59:59.900Z|108112|108115|100.0"}]}
    now = datetime.fromisoformat("2026-12-04T05:00:10Z")
    proof = verify_resting_entry_quote(captured, now)
    assert proof["observed_bid"] == "27028" and proof["limit"] == "26878" and proof["valid_until_utc"] == "2026-12-04T05:00:30+00:00"
    assert verify_entry_quote(captured, now)["observed_ask"] == "27028.75"
    with pytest.raises(ValueError, match="quote is stale"):
        verify_resting_entry_quote(captured, datetime.fromisoformat("2026-12-04T05:00:30Z"))
    invalid = {"rows": [dict(captured["rows"][0], output=captured["rows"][0]["output"].replace("|100.0", "|5.0"))]}
    with pytest.raises(ValueError, match="age differs"):
        verify_resting_entry_quote(invalid, now)


@pytest.mark.parametrize("quantity", [1, 4])
def test_target_fill_requires_both_local_and_cross_account_resting_brackets(monkeypatch, quantity):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_mirror_scenario as scenario

    def order(key, category, state, filled, instant):
        return {"BrokerKey": key, "Category": "eTM_OC_" + category, "State": "eTM_OS_" + state,
                "Filled": filled, "Utc": f"/Date({instant})/", "Oco": "pair", "Event": "changed"}

    entry = order("entry", "Market", "Filled", quantity, 10)
    stop = order("stop", "Stop", "Submitted", 0, 30)
    target = order("target", "Limit", "Submitted", 0, 20)
    fill = order("target", "Limit", "Filled", quantity, 40)
    orders = {item["BrokerKey"]: item for item in (entry, stop, fill)}
    monkeypatch.setattr(scenario, "physical_rows", lambda capture, _: capture)
    monkeypatch.setattr(scenario, "physical_fingerprint", lambda item: item["BrokerKey"])

    leader = scenario.verify_observed_bracket([], [entry, target, stop, fill], "SdkSource", orders, "entry", "target", quantity=quantity)
    later_stop = order("stop", "Stop", "Submitted", 0, 35)
    later_fill = order("target", "Limit", "Filled", quantity, 50)
    follower = scenario.verify_observed_bracket([], [entry, target, later_stop, later_fill], "SdkA", orders, "entry", "target", quantity=quantity)
    assert scenario.verify_targets_after_both_brackets({"leader": leader, "follower": follower}) == 5
    assert scenario.verify_targets_after_both_brackets({"leader": leader, "a": follower, "b": follower}) == 5
    with pytest.raises(ValueError, match="at the same time"):
        scenario.verify_targets_after_both_brackets({"leader": leader, "a": follower,
            "b": dict(follower, working_intervals_utc_ms=[(40, 50)])})
    with pytest.raises(ValueError, match="first observed target fill"):
        scenario.verify_targets_after_both_brackets({"leader": leader, "follower": dict(follower, working_intervals_utc_ms=[(40, 50)])})
    early_cancel = order("stop", "Stop", "Cancelled", 0, 33)
    interrupted = scenario.verify_observed_bracket([], [entry, target, stop, early_cancel, fill], "SdkSource", orders, "entry", "target", quantity=quantity)
    with pytest.raises(ValueError, match="at the same time"):
        scenario.verify_targets_after_both_brackets({"leader": interrupted, "follower": follower})
    late_stop = order("stop", "Stop", "Submitted", 0, 45)
    stale_target = order("target", "Limit", "Submitted", 0, 46)
    with pytest.raises(ValueError, match="two simultaneously working"):
        scenario.verify_observed_bracket([], [entry, target, fill, late_stop, stale_target], "SdkA", orders, "entry", "target", quantity=quantity)


def test_retained_exit_requires_leader_first_with_a_working_follower_oco(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from prepare_multicharts_mirror_replay import verify_retained_exit_pair

    def observed(side, key, sequence, state, group=""):
        return {"Type": side, "Key": key, "Envelope": sequence, "AtUtc": f"/Date({1000 + sequence})/",
                "Observation": {"State": state, "Filled": int(state == 1), "GroupKey": group}}

    working = [observed("Leader", "entry", 1, 1), observed("Follower", "entry", 2, 1),
               observed("Leader", "stop", 3, 0, "l"), observed("Leader", "target", 4, 0, "l"),
               observed("Follower", "stop", 5, 0, "f"), observed("Follower", "target", 6, 0, "f")]
    lead = observed("Leader", "stop", 7, 1, "l")
    follow = observed("Follower", "stop", 9, 1, "f")
    sibling_cancelled = observed("Follower", "target", 8, 2, "f")
    args = ("entry", "stop", "target")
    assert verify_retained_exit_pair(working + [lead, sibling_cancelled, follow], *args) == {
        "leader_fill_envelope": 7, "follower_fill_envelope": 9, "gap_ms": 2}

    router_cancel = {"Type": "Sent", "Key": "target", "Envelope": 8, "Expected": {"Action": 2}}
    with pytest.raises(ValueError, match="before the follower exit settled"):
        verify_retained_exit_pair(working + [lead, router_cancel, follow], *args)
    with pytest.raises(ValueError, match="before the follower exit"):
        verify_retained_exit_pair(working + [follow, lead], *args)
    with pytest.raises(ValueError, match="before the follower exit"):
        verify_retained_exit_pair(working + [lead, dict(follow, Envelope=7)], *args)
    with pytest.raises(ValueError, match="Missing working OCO"):
        verify_retained_exit_pair(working[:-1] + [lead, follow], *args)
    with pytest.raises(ValueError, match="stopped working before it filled"):
        verify_retained_exit_pair(working + [lead, observed("Follower", "stop", 8, 2, "f"), follow], *args)


def test_retained_exit_verifies_the_filled_physical_pair_after_replacement(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from prepare_multicharts_mirror_replay import select_retained_bracket, verify_retained_exit_pair

    def order(category, group="", filled=0):
        return {"Category": "eTM_OC_" + category, "Oco": group, "Filled": filled, "Quantity": 1,
                "State": "eTM_OS_Filled" if filled else "eTM_OS_Cancelled"}

    lead = {"e": order("Market", filled=1), "s1": order("Stop", "first"), "t1": order("Limit", "first"),
            "s2": order("Stop", "second", 1), "t2": order("Limit", "second")}
    follower = {key + "f": dict(row, Oco="f" + row["Oco"] if row["Oco"] else "") for key, row in lead.items()}
    observed = {"pairs": {"entry": (["e"], ["ef"]), "stop": (["s1", "s2"], ["s1f", "s2f"]),
                          "target": (["t1", "t2"], ["t1f", "t2f"])}, "leader_orders": lead,
                "follower_orders": {"account": follower}}
    mappings, selected = select_retained_bracket(observed, "account")
    assert len(mappings) == 5 and selected == [("entry", "e", "ef"), ("stop", "s2", "s2f"), ("target", "t2", "t2f")]
    identities = {"Leader": {key: primary for key, primary, _ in selected},
                  "Follower": {key: copy for key, _, copy in selected}}

    def observation(side, key, sequence, state):
        broker_key = identities[side][key]
        rows = lead if side == "Leader" else follower
        return {"Type": side, "Key": key, "Envelope": sequence, "AtUtc": f"/Date({1000 + sequence})/",
                "Observation": {"BrokerKey": broker_key, "State": state, "Filled": int(state == 1),
                                "GroupKey": rows[broker_key]["Oco"]}}

    earlier_cancel = {"Type": "Sent", "Key": "target", "Envelope": 3, "Physical": "t1f",
                      "Expected": {"Action": 2, "BrokerKey": "t1f"}}
    timeline = [observation("Leader", "entry", 1, 1), observation("Follower", "entry", 2, 1), earlier_cancel,
                observation("Leader", "stop", 4, 0), observation("Leader", "target", 5, 0),
                observation("Follower", "stop", 6, 0), observation("Follower", "target", 7, 0),
                observation("Leader", "stop", 8, 1), observation("Follower", "stop", 10, 1)]
    assert verify_retained_exit_pair(timeline, "entry", "stop", "target", physical=identities)["gap_ms"] == 2
    later_cancel = dict(earlier_cancel, Envelope=9, Expected={"Action": 2, "BrokerKey": "t2f"})
    with pytest.raises(ValueError, match="before the follower exit settled"):
        verify_retained_exit_pair(timeline[:-1] + [later_cancel, timeline[-1]], "entry", "stop", "target", physical=identities)


def test_runtime_observer_requires_the_declared_disarmed_paper_chart(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_mirror_scenario import verify_disarmed_runtime_observer

    label = "VwapRestingDec04"
    profile = "AQ Mirror Qualification"
    trace = {"File": rf"C:\ProgramData\AlphaQuest\MirrorQualification\routing-source\{label}-20261204-140000-{'1' * 32}.tsv"}
    row = ["2026-12-04T14:00:00Z", "default-after-service", label, "", profile, "", "", "91", "Default", "False", "False"]
    verify_disarmed_runtime_observer(trace, [row], label, profile)
    with pytest.raises(ValueError, match="another paper observer"):
        verify_disarmed_runtime_observer(trace, [row], "OtherObserver", profile)
    for index, value in ((2, "OtherObserver"), (3, "order"), (4, "OtherProfile"), (9, "True"), (10, "True")):
        tampered = row.copy()
        tampered[index] = value
        with pytest.raises(ValueError, match="lacked a paper callback"):
            verify_disarmed_runtime_observer(trace, [tampered], label, profile)


def test_runtime_source_changes_require_a_historical_predecision_correction(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_mirror_scenario import verify_declared_runtime_source

    case = {"runtime_source_sha256": "old", "declared_utc": "2026-12-04T14:00:00Z", "decision_central": "09:00"}
    correction = {"source_sha256": "new", "previous_source_sha256": "old", "reason": "Correct inherited hash",
                  "declared_utc": "2026-12-04T14:05:00Z"}
    callback = "2026-12-04T14:10:00Z"
    verify_declared_runtime_source(case, correction, callback)
    for plan, identity in ((case, {"source_sha256": "new"}), (case, dict(correction, declared_utc="2026-12-04T14:11:00Z")),
                           (dict(case, runtime_observer="VWAP"), correction)):
        with pytest.raises(ValueError, match="declared scenario"):
            verify_declared_runtime_source(plan, identity, callback)


def test_automatic_exit_correction_checks_the_executable_side_and_deadline(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_mirror_scenario import verify_correction_check

    policy = {"Exits": True, "ExitDelayMs": 250, "MaximumAgeMs": 500, "QuoteAgeMs": 100, "MaximumDeviationTicks": 2}
    window = 621355968010000000
    check = {
        "WindowStartUtcTicks": window, "CheckedUtcTicks": window + 5_000_000, "QuoteUtcTicks": window + 4_000_000,
        "GraceMs": 250, "MaximumAgeMs": 500, "MaximumQuoteAgeMs": 100, "MaximumDeviationTicks": 2,
        "BidTicks": 98, "AskTicks": 100, "ReferenceTicks": 100, "AverageFillTicks": 97, "SlippageTicks": 1,
        "ExplicitJoin": False,
    }
    order = {"Exit": True, "Side": -1}
    expected = dict(explicit_join=False, window_start_ms=1000, reference_ticks=100, fill_ticks=97)
    verify_correction_check(check, policy, order, **expected)
    with pytest.raises(ValueError, match="different decision"):
        verify_correction_check(dict(check, ExplicitJoin=True), policy, order, **expected)
    with pytest.raises(ValueError, match="time window"):
        verify_correction_check(dict(check, CheckedUtcTicks=window + 5_000_001), policy, order, **expected)
    with pytest.raises(ValueError, match="Quote, reference"):
        verify_correction_check(dict(check, BidTicks=97), policy, order, **expected)


def test_paper_window_can_be_declared_the_previous_evening(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_mirror_scenario import scheduled_paper_time

    case = {"declared_utc": "2026-12-03T04:41:13+00:00", "decision_central": "03:02"}
    assert scheduled_paper_time(case, "decision_central").isoformat() == "2026-12-02T03:02:00-06:00"
    case["decision_date_central"] = "2026-12-03"
    assert scheduled_paper_time(case, "decision_central").isoformat() == "2026-12-03T03:02:00-06:00"


def test_working_history_keeps_intermediate_revisions(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_mirror_scenario import accepted_order_history

    def working(price):
        return dict(Event="changed", BrokerKey="order-1", State="eTM_OS_Submitted", Action="eTM_OA_Sell",
                    BrokerSymbol="MNQZ6", Contract="MNQZ6", Category="eTM_OC_Limit", Quantity=1,
                    Stop=None, Limit=price, Tif="GTC", Expiry=None)

    partial = dict(working(101), State="eTM_OS_PartiallyFilled", Quantity=2, Filled=1)
    source = [working(100), partial, partial, working(100)]
    complete = accepted_order_history([], source, "order-1")
    assert [terms[6] for terms in complete] == [100, 101, 100]
    assert [terms[4] for terms in complete] == [1, 2, 1]
    assert accepted_order_history([], [working(100), working(100)], "order-1") != complete
    with pytest.raises(ValueError, match="restarted"):
        accepted_order_history([], source + [{"Event": "baseline-complete"}], "order-1")


def test_replay_keeps_the_intermediate_physical_fill(monkeypatch, tmp_path):
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(MODULE.parent))
    import prepare_multicharts_mirror_replay as replay

    route_key = "source@AQ Mirror Qualification|AQ QUAL FOLLOWER A"
    terms = {"Instance": "source", "Trade": "1", "NativeKind": None, "Withdrawn": False,
             "Quantity": 2, "StopTicks": 0, "LimitTicks": 400, "Tif": "GTC"}
    ticket = {"Desired": terms, "Correction": False, "Closed": False, "ChangedUtc": "/Date(1000)/"}
    rows = {}
    for side, label in (("Leader", "SdkSource"), ("Follower", "SdkA")):
        key = side.lower()
        ticket.update({side + "Key": key, side + "Sequence": 1, side + "State": 0, side + "Filled": 1,
                       side + "Fingerprints": [{"Key": key, "Value": key}], side + "OcoIds": []})
        rows[label] = {"BrokerKey": key, "State": "eTM_OS_PartiallyFilled", "Quantity": 2, "Filled": 1,
                       "Stop": None, "Limit": 100, "Oco": None, "Tif": "eTM_TIF_GTC", "Average": 100, "Utc": "/Date(1100)/"}
    ticket.update(LeaderAccepted=terms, Accepted=terms)
    record = {"Version": 2, "Route": {"Key": route_key, "Tickets": [{"Key": "entry", "Value": ticket}]}}
    finish = {"Routes": [{"Key": route_key, "SourceContext": {"Contract": {"Tick": 0.25}}}]}
    monkeypatch.setattr(replay, "router_state", lambda stage: (stage["state"], "journal"))
    monkeypatch.setattr(replay, "physical_rows", lambda stage, label: [rows[label]])
    monkeypatch.setattr(replay, "physical_fingerprint", lambda row: row["BrokerKey"])
    monkeypatch.setattr(replay.subprocess, "run", lambda *args, **kwargs:
                        SimpleNamespace(stdout="2\t" + json.dumps(record), stderr=""))
    case = {"instance": "source", "profile": "AQ Mirror Qualification", "primary": "AQ QUAL LEADER",
            "followers": ["AQ QUAL FOLLOWER A"]}
    initial = {"state": {"Routes": []}, "tail": 1}
    final = {"state": finish, "tail": 2, "router": str(tmp_path)}
    proof = {"trade": "source/1", "pairs": [("leader", "follower")], "net": 1}

    result = replay.prepare_order_transitions(case, initial, final, proof, tmp_path / "check.dll", "dotnet")
    leader, follower = [step["Observation"] for step in result["Timeline"] if step["Type"] in ("Leader", "Follower")]
    assert [(row["State"], row["Filled"], row["Terms"]["Quantity"]) for row in (leader, follower)] == [(0, 1, 2), (0, 1, 2)]
    rows["SdkA"]["Filled"] = 0
    with pytest.raises(ValueError, match="No independent SDK observation.*Follower"):
        replay.prepare_order_transitions(case, initial, final, proof, tmp_path / "check.dll", "dotnet")


def test_replay_keeps_the_final_observation_that_retires_a_replaced_order(monkeypatch, tmp_path):
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(MODULE.parent))
    import prepare_multicharts_mirror_replay as replay

    route = "source@AQ Mirror Qualification|AQ QUAL FOLLOWER A"
    terms = {"Instance": "source", "Trade": "1", "NativeKind": None, "Withdrawn": False, "SourceTifPending": False,
             "Quantity": 1, "StopTicks": 0, "LimitTicks": 400, "Tif": "GTC"}
    working = {"Desired": terms, "Correction": False, "Closed": False, "ChangedUtc": "/Date(1000)/",
               "FollowerKey": "old-order", "FollowerSequence": 1, "FollowerState": 0, "FollowerFilled": 0,
               "FollowerFingerprints": [{"Key": "old-order", "Value": "old-order"}], "FollowerOcoIds": [],
               "Accepted": terms, "Replacements": 0, "LeaderSequence": 0}
    retired = dict(working, FollowerKey=None, FollowerSequence=2, FollowerState=2, Accepted=None, Replacements=1,
                   FollowerPhysicalTerms=[{"Key": "old-order", "Value": terms}],
                   FollowerFills=[{"Key": "old-order", "Value": 0}])
    order = {"BrokerKey": "old-order", "Quantity": 1, "Filled": 0, "Stop": None, "Limit": 100,
             "Oco": None, "Tif": "eTM_TIF_GTC", "Average": None}
    sdk = [dict(order, State="eTM_OS_Submitted", Utc="/Date(1100)/"),
           dict(order, State="eTM_OS_Cancelled", Utc="/Date(1150)/")]

    def decode(*args, **kwargs):
        lines = [f"{sequence}\t" + json.dumps({"Version": 2, "Route": {"Key": route, "Tickets": [{"Key": "target", "Value": ticket}]}})
                 for sequence, ticket in ((2, working), (3, retired))]
        return SimpleNamespace(stdout="\n".join(lines), stderr="")

    monkeypatch.setattr(replay, "router_state", lambda stage: (stage["state"], "journal"))
    monkeypatch.setattr(replay, "physical_rows", lambda stage, label: sdk if label == "SdkA" else [])
    monkeypatch.setattr(replay, "physical_fingerprint", lambda row: row["BrokerKey"])
    monkeypatch.setattr(replay.subprocess, "run", decode)
    initial = {"state": {"Routes": []}, "tail": 1}
    final = {"state": {"Routes": [{"Key": route, "SourceContext": {"Contract": {"Tick": 0.25}}}]},
             "tail": 3, "router": str(tmp_path)}
    case = {"instance": "source", "profile": "AQ Mirror Qualification", "primary": "AQ QUAL LEADER", "followers": ["AQ QUAL FOLLOWER A"]}
    proof = {"trade": "source/1", "pairs": [("leader", "old-order")], "net": 1}

    result = replay.prepare_order_transitions(case, initial, final, proof, tmp_path / "check.dll", "dotnet")
    events = [step["Observation"] for step in result["Timeline"] if step["Type"] == "Follower"]
    assert [(event["BrokerKey"], event["State"], event["Terms"]) for event in events] == [
        ("old-order", 0, terms), ("old-order", 2, terms)]

    retired["FollowerPhysicalTerms"] = []
    with pytest.raises(ValueError, match="Missing accepted terms or fills for retired follower order"):
        replay.prepare_order_transitions(case, initial, final, proof, tmp_path / "check.dll", "dotnet")


@pytest.mark.parametrize("initial_episodes, later_episodes, archived, missing_decision_time", [
    ([], ["2"], None, False),
    ([], ["1"], None, True),
    (["1"], ["2"], None, True),
    (["1"], ["1", "2"], None, False),
    (["1"], ["2"], "closed", False),
    (["1"], ["2"], "filled", False),
    (["1"], ["2"], "working", True),
    ([], ["1"], "closed", True),
    (["1"], ["2"], "reopened", True),
])
def test_native_only_replay_changes_need_a_time_when_the_selected_episode_changes(
        monkeypatch, tmp_path, initial_episodes, later_episodes, archived, missing_decision_time):
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(MODULE.parent))
    import prepare_multicharts_mirror_replay as replay

    route = "source@AQ Mirror Qualification|AQ QUAL FOLLOWER A"

    def instructions(episodes):
        return [{"Key": "SessionExit" if episode == "2" else "StopLoss",
                 "Value": {"Instance": "source", "Trade": episode, "Wanted": True}}
                for episode in episodes]

    entry = {"Instance": "source", "Trade": "1", "NativeKind": None, "Withdrawn": False, "SourceTifPending": False}
    ticket = {"Desired": entry, "Correction": False, "ChangedUtc": "/Date(1100)/", "Closed": False,
              "LeaderSequence": 0, "FollowerSequence": 0}
    records = [{"Version": 2, "Route": {"Key": route, "Tickets": [{"Key": "entry", "Value": ticket}]}}]
    if archived:
        closed = dict(ticket, Closed=archived in ("closed", "reopened"), FollowerKey="order",
                      FollowerState=0 if archived == "working" else 1)
        records.append({"Version": 2, "Route": {"Key": route, "Tickets": [{"Key": "entry", "Value": closed}]}})
        records.append({"Version": 2, "Route": {"Key": route, "Tickets": []},
                        "RemovedTrades": ["source/1"], "RemovedTickets": ["entry"]})
        if archived == "reopened":
            records.append({"Version": 2, "Route": {"Key": route, "Tickets": [], "Trades": [{"Key": "source/1"}]}})
    records.append({"Version": 2, "Route": {"Key": route, "Tickets": [],
                                           "NativeInstructions": instructions(later_episodes)}})
    decoded = "\n".join(f"{seq}\t{json.dumps(row)}" for seq, row in enumerate(records, 2))
    monkeypatch.setattr(replay, "router_state", lambda stage: (stage["state"], stage["stage"]))
    monkeypatch.setattr(replay, "physical_rows", lambda stage, label: [])
    monkeypatch.setattr(replay.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(stdout=decoded, stderr=""))
    initial = {"stage": "initial", "tail": 1,
               "state": {"Routes": [{"Key": route, "NativeInstructions": instructions(initial_episodes)}]}}
    final = {"stage": "final", "tail": len(records) + 1, "router": str(tmp_path),
             "state": {"Routes": [{"Key": route, "SourceContext": {"Contract": {"Tick": 0.25}}}]}}
    case = {"instance": "source", "profile": "AQ Mirror Qualification", "primary": "AQ QUAL LEADER",
            "followers": ["AQ QUAL FOLLOWER A"]}
    proof = {"trade": "source/1", "pairs": [], "net": 0}

    if missing_decision_time:
        with pytest.raises(ValueError, match="Native-only instruction change lacks a recorded decision time"):
            replay.prepare_order_transitions(case, initial, final, proof, tmp_path / "check.dll", "dotnet")
    else:
        result = replay.prepare_order_transitions(case, initial, final, proof, tmp_path / "check.dll", "dotnet")
        assert result["Timeline"] == [{"Type": "Frame", "Orders": [entry], "NativeInstructions": None,
                                       "AtUtc": "/Date(1100)/", "Envelope": 2}]
        assert result["FinalJournalSHA256"] == "final"


def test_partial_fill_report_requires_the_reconciled_physical_order(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_mirror_scenario import verified_partial_fills

    old = {"Event": "baseline-complete", "Net": 0}
    working = {"BrokerKey": "leader", "Profile": "AQ Mirror Qualification", "Account": "AQ QUAL LEADER",
               "McId": "mc", "BrokerId": "broker", "BrokerSymbol": "MNQZ6",
               "Detail": "mc|broker|2026-12-03T16:00:00.0000000Z", "Quantity": 2,
               "State": "eTM_OS_Submitted", "Filled": 0, "Average": None}
    partial = dict(working, State="eTM_OS_PartiallyFilled", Filled=1, Average=27000.25, Utc="/Date(1796313601000)/")
    settled = dict(working, State="eTM_OS_Cancelled", Filled=1, Average=27000.25)
    orders = {"leader": settled}
    unrelated = dict(partial, BrokerKey="manual")
    duplicate = dict(partial, Utc="/Date(1796313602000)/")
    matches = verified_partial_fills([old], [old, working, unrelated, partial, duplicate, settled], orders)
    assert [(row["broker_key"], row["utc"], row["quantity"], row["filled"], row["final_state"]) for row in matches] == [
        ("leader", partial["Utc"], 2, 1, "eTM_OS_Cancelled")]
    assert not verified_partial_fills([old], [old, working, unrelated, settled], orders)
    assert verified_partial_fills([old], [old, working, dict(partial, State="eTM_OS_Submitted"), settled], orders) == matches

    recycled = dict(partial, Detail="mc|broker|2026-12-03T16:00:01.0000000Z")
    with pytest.raises(ValueError, match="different physical order"):
        verified_partial_fills([old], [old, working, recycled, settled], orders)
    with pytest.raises(ValueError, match="Invalid intermediate cumulative fill"):
        verified_partial_fills([old], [old, working, dict(partial, Filled=2), settled], orders)


def test_partial_fill_review_reconciles_each_follower_separately(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_mirror_scenario as review

    profile, contract, instance = "AQ Mirror Qualification", "Rithmic|MNQZ6", "a" * 32
    leader, follower_a, follower_b = "AQ QUAL LEADER", "AQ QUAL FOLLOWER A", "AQ QUAL FOLLOWER B"
    accounts = dict(SdkSource=leader, SdkA=follower_a, SdkB=follower_b)
    study, label = "AQMirrorQualificationPartialSource", "PartialAcknowledgementDec04"
    trade = instance + "/1"
    logical_key = trade + "/Q.LimitLong"
    target = {"Instance": instance, "Trade": "1", "Contract": contract, "Side": 1, "Exit": False, "NativeKind": None}
    primary_name = "AQ" + review.wire_token(instance)[:6] + "_" + review.wire_token(logical_key)
    scope = dict(study=study, instance=instance, primary=leader, followers=[follower_a, follower_b])
    workspace = tmp_path / "AQMirrorQualification.wsp"
    workspace.write_bytes(b"reserved paper workspace fixture")
    manifest = dict(profile=profile, contract="MNQZ6", signals={label: scope},
                    workspace_sha256=hashlib.sha256(workspace.read_bytes()).hexdigest())
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    study_dir = tmp_path / label
    study_dir.mkdir()
    (study_dir / "expected-native-lifecycle.json").write_text(json.dumps(dict(scope, profile=profile, contract="MNQZ6")))
    (tmp_path / "armed-flat.json").write_text(json.dumps({"capture": "before"}))
    (tmp_path / "fills-observed.json").write_text(json.dumps({"capture": "after"}))
    flat = {"Event": "baseline-complete", "Net": 0}
    states = ("eTM_OS_PartiallyFilled", "eTM_OS_Filled", "eTM_OS_Submitted")

    def order(role, fill, state):
        account = accounts[role]
        stamp = "2026-12-03T16:00:00.0000000Z"
        return {"Event": "changed", "BrokerKey": profile + "|" + account + "|1", "Profile": profile, "Account": account,
                "McId": "mc-" + role, "BrokerId": "native-" + role, "Detail": "mc-" + role + "|native-" + role + "|" + stamp,
                "Generated": stamp, "Contract": contract, "BrokerSymbol": "MNQZ6", "Category": "eTM_OC_Limit",
                "RawName": primary_name if role == "SdkSource" else "", "Oco": "", "Manual": False, "Role": "eTM_OT_Entry",
                "Quantity": 2, "Filled": fill, "Net": fill, "State": state, "Average": 27000.25 if fill else None,
                "Action": "eTM_OA_Buy", "Tif": "eTM_TIF_GTC", "Expiry": None, "Stop": None, "Limit": 27000.25,
                "Utc": "/Date(1796313601000)/"}

    final = {role: order(role, fill, state) for role, fill, state in zip(accounts, (1, 2, 0), states)}
    observed = {role: [flat, order(role, 0, "eTM_OS_Submitted"), final[role]] for role in accounts}

    def route(role):
        source, follower = final["SdkSource"], final[role]
        terms = {"Desired": target, "Correction": False}
        for side, row in (("Leader", source), ("Follower", follower)):
            terms[side + "Fingerprints"] = [{"Key": row["BrokerKey"], "Value": review.physical_fingerprint(row)}]
            terms[side + "Fills"] = [{"Key": row["BrokerKey"], "Value": row["Filled"]}]
        execution = dict(LeaderNet=source["Filled"], FollowerNet=follower["Filled"], External=False, AwaitingJoin=False, Detached=False)
        return dict(Instance=instance, Destination=profile + "|" + accounts[role], Disabled=False, Paused=False, Disconnected=False,
                    SourceContext={"Account": leader, "Profile": profile, "Contract": {"Symbol": "MNQZ6"}},
                    Tickets=[{"Key": logical_key, "Value": terms}], Trades=[{"Key": trade, "Value": execution}])

    routes = [route("SdkA"), route("SdkB")]
    monkeypatch.setattr(review, "router_state", lambda snapshot: ({"Commands": [], "Routes": routes}, "journal"))
    monkeypatch.setattr(review, "physical_rows", lambda snapshot, role: observed[role] if snapshot["capture"] == "after" else [flat])
    monkeypatch.setattr(review, "native_ownership", lambda *args: {"chart": "fixture"})
    with pytest.raises(ValueError, match="Accepted order lifecycle differs"):
        review.verify_signal_orders(tmp_path, label, "armed-flat", "fills-observed")
    report = review.verify_signal_orders(tmp_path, label, "armed-flat", "fills-observed", require_partial_fill=True)
    assert report["trades_by_follower"] == {follower_a: {trade: [1, 2]}, follower_b: {trade: [1, 0]}}
    assert report["partial_fills"][leader][0]["filled"] == 1
    assert not report["partial_fills"][follower_a] and not report["partial_fills"][follower_b]

    final["SdkA"]["Limit"] += 0.25
    with pytest.raises(ValueError, match="Accepted order lifecycle differs"):
        review.verify_signal_orders(tmp_path, label, "armed-flat", "fills-observed", require_partial_fill=True)
    final["SdkA"]["Limit"] -= 0.25
    routes[1]["Trades"][0]["Value"]["FollowerNet"] = 1
    with pytest.raises(ValueError, match="Independent trade executions disagree"):
        review.verify_signal_orders(tmp_path, label, "armed-flat", "fills-observed", require_partial_fill=True)


def journal(path, rows):
    lines = []
    for sequence, value in enumerate(rows, 1):
        payload = base64.b64encode(json.dumps(value).encode())
        body = str(sequence).encode() + b"\t" + payload
        lines.append(body + b"\t" + base64.b64encode(hashlib.sha256(body).digest()) + b"\n")
    path.write_bytes(b"".join(lines))


def test_native_order_owner_survives_first_acknowledgement_as_partial(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_mirror_scenario import native_ownership

    source = tmp_path / "final.attribution.journal"
    manifest = tmp_path / "final.attribution.manifest.json"
    case = {"profile": "AQ Mirror Qualification", "primary": "AQ QUAL LEADER", "study": "AQQual_Noise_Signal"}
    baseline = {"Profile": case["profile"], "Account": case["primary"], "Baseline": "complete"}
    order = {"McId": "mc", "BrokerId": "broker", "Generated": "/Date(1796313600000)/",
             "RawName": "authored", "BrokerSymbol": "MNQZ6"}
    acknowledgement = row("changed", **baseline, CoverageIncomplete=False, State="eTM_OS_PartiallyFilled",
                          LocalOrderId=42, BrokerId="broker", Generated=order["Generated"], Name=order["RawName"],
                          BrokerSymbol="MNQZ6", Manual=False, Strategy=case["study"], Workspace="AQMirrorQualification",
                          NativeChartId=2, NativeStrategyId=3)
    acknowledgement["OrderId"] = order["McId"]
    rows = [row("baseline_begin", **baseline, CoverageIncomplete=True), row("baseline_end", **baseline, CoverageIncomplete=False)]
    orders = {case["profile"] + "|" + case["primary"] + "|42": order}

    journal(source, [*rows, acknowledgement])
    manifest.write_text(json.dumps({"sha256": hashlib.sha256(source.read_bytes()).hexdigest()}))
    assert native_ownership(tmp_path, "final", case, orders)["chart"] == 2

    journal(source, [*rows, dict(acknowledgement, Strategy="unrelated")])
    manifest.write_text(json.dumps({"sha256": hashlib.sha256(source.read_bytes()).hexdigest()}))
    with pytest.raises(ValueError, match="different installed signal"):
        native_ownership(tmp_path, "final", case, orders)


def test_paired_primary_callback_timing(tmp_path):
    module = MODULE.with_name("compare_multicharts_callback_timing.py")
    spec = importlib.util.spec_from_file_location("callback_timing", module)
    timing = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(timing)
    first, second = tmp_path / "before.tsv", tmp_path / "after.tsv"

    def write(path, change, extra=False):
        rows = [f"{bar}\t{bar}\t2\tdefault\t{100 + change}" for bar in range(102)]
        rows.insert(3, "2\t2\t2\ttimer\t900")
        if extra:
            rows.insert(4, rows[4])
        path.write_text(f"AQCallbackV1\tSignal\t{path.stem}\t1000\t{len(rows)}\t{len(rows)}\tmodule\n"
                        + "bar_ticks\tbar\tstatus\tcallback\tduration_ticks\n" + "\n".join(rows) + "\n")

    write(first, 0)
    write(second, 5)
    result = timing.compare(first, second, 1, 100)
    assert result["within_5pct"] and result["matched_primary_callbacks"] == 100
    assert result["baseline_p99_ms"] == 100 and result["candidate_p99_ms"] == 105
    assert result["timer_diagnostics"]["candidate"] == {"count": 1, "p99_ms": 900}
    write(second, 6)
    assert not timing.compare(first, second, 1, 100)["within_5pct"]
    write(second, 1, extra=True)
    with pytest.raises(ValueError, match="membership differs"):
        timing.compare(first, second, 1, 100)


def test_completed_bar_timing_uses_actual_strategy_decision(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from compare_multicharts_callback_timing import compare

    baseline, candidate = tmp_path / "baseline.tsv", tmp_path / "candidate.tsv"

    def write(path, reason, duration, omit=()):
        auxiliary = ["2\t2\t2\tdefault\t900", "2\t2\t2\ttimer\t700"]
        decisions = [f"{bar}\t{bar}\t2\tdecision-{reason}\t{duration}"
                     for bar in range(5) if bar not in omit]
        path.write_text(f"AQCallbackV2\tSignal\t{path.stem}\t1000\t2\t2\tmodule\t{len(decisions)}\t{len(decisions)}\n"
                        + "bar_ticks\tbar\tstatus\tcallback\tduration_ticks\n"
                        + "\n".join(auxiliary + decisions) + "\n")

    write(baseline, "default", 100)
    write(candidate, "timer", 105)
    result = compare(baseline, candidate, 1, 3)
    assert result["within_5pct"] and result["matched_primary_callbacks"] == 3
    assert result["baseline_p99_ms"] == 100 and result["candidate_p99_ms"] == 105
    assert result["candidate"]["timer_decisions"] == 3
    write(candidate, "timer", 100, omit=(2,))
    with pytest.raises(ValueError, match="membership differs"):
        compare(baseline, candidate, 1, 3)
    candidate.write_text("AQCallbackV1\tSignal\tcandidate\t1000\t5\t5\tmodule\n"
                         + "bar_ticks\tbar\tstatus\tcallback\tduration_ticks\n"
                         + "".join(f"{bar}\t{bar}\t2\tdefault\t100\n" for bar in range(5)))
    with pytest.raises(ValueError, match="separate captures"):
        compare(baseline, candidate, 1, 3)


def test_complete_timing_window_rejects_a_duplicate_minute_replacing_a_missing_bar(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from compare_multicharts_callback_timing import compare_paper_pair

    workspace = tmp_path / "AQMirrorQualification.wsp"
    workspace.write_bytes(b"fixture")
    case = {"workspace_sha256": hashlib.sha256(workspace.read_bytes()).hexdigest(),
            "study": "Signal", "baseline": {"instance": "b"}, "candidate": {"instance": "c"},
            "interval": "MNQZ6 1 minute Chicago", "first_bar_central": "0001-01-01T00:01:00",
            "last_bar_central": "0001-01-01T00:03:00", "minimum_pairs": 3}
    (tmp_path / "manifest.json").write_text(json.dumps(case))
    before, after = tmp_path / "b.tsv", tmp_path / "c.tsv"

    def write(stamps):
        for path in (before, after):
            rows = [f"{60 * 10_000_000 * minute}\t{bar}\t2\tdecision-default\t100"
                    for bar, minute in enumerate(stamps)]
            path.write_text(f"AQCallbackV2\tSignal\t{path.stem}\t1000\t0\t0\tmodule\t5\t5\n"
                            + "bar_ticks\tbar\tstatus\tcallback\tduration_ticks\n" + "\n".join(rows) + "\n")

    write([0, 1, 2, 3, 4])
    assert compare_paper_pair(before, after, tmp_path)["matched_primary_callbacks"] == 3
    write([0, 1, 1, 3, 4])
    with pytest.raises(ValueError, match="exactly one decision for every bar"):
        compare_paper_pair(before, after, tmp_path)


def test_predeclared_paper_pair_rejects_swapped_chart_inputs(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from compare_multicharts_callback_timing import compare_paper_pair

    workspace = tmp_path / "AQMirrorQualification.wsp"
    workspace.write_bytes(b"fixture")
    case = {"workspace_sha256": hashlib.sha256(workspace.read_bytes()).hexdigest(),
            "study": "Signal", "baseline": {"instance": "b"}, "candidate": {"instance": "c"},
            "first_bar_central": "0001-01-01T00:00:00.000001",
            "last_bar_central": "0001-01-01T00:00:00.000003", "minimum_pairs": 3}
    (tmp_path / "manifest.json").write_text(json.dumps(case))
    before, after = tmp_path / "b.tsv", tmp_path / "c.tsv"
    for path in (before, after):
        path.write_text(f"AQCallbackV2\tSignal\t{path.stem}\t1000\t0\t0\tmodule\t5\t5\n"
                        + "bar_ticks\tbar\tstatus\tcallback\tduration_ticks\n"
                        + "".join(f"{10*i}\t{i}\t2\tdecision-default\t100\n" for i in range(5)))
    assert compare_paper_pair(before, after, tmp_path)["matched_primary_callbacks"] == 3
    bindings = tmp_path / "installed.json"
    compiled = {"RuntimeModule": "module", "RuntimeSha256": "a" * 64, "Bindings": [{"Signal": "PowerLanguage.Strategy.Signal"}]}
    bindings.write_text(json.dumps({"Compiled": compiled}))
    assert compare_paper_pair(before, after, tmp_path, bindings)["installed_runtime_sha256"] == "a" * 64
    compiled["RuntimeModule"] = "previous-build"
    bindings.write_text(json.dumps({"Compiled": compiled}))
    with pytest.raises(ValueError, match="reviewed installed"):
        compare_paper_pair(before, after, tmp_path, bindings)
    with pytest.raises(ValueError, match="different paper study"):
        compare_paper_pair(after, before, tmp_path)
    case["runtime_sha256"] = "b" * 64
    (tmp_path / "manifest.json").write_text(json.dumps(case))
    with pytest.raises(ValueError, match="requires installed binding evidence"):
        compare_paper_pair(before, after, tmp_path)
    compiled["RuntimeModule"] = "module"
    bindings.write_text(json.dumps({"Compiled": compiled}))
    with pytest.raises(ValueError, match="differs from the pinned binary"):
        compare_paper_pair(before, after, tmp_path, bindings)
    compiled["RuntimeSha256"] = case["runtime_sha256"]
    bindings.write_text(json.dumps({"Compiled": compiled}))
    assert compare_paper_pair(before, after, tmp_path, bindings)["installed_runtime_sha256"] == case["runtime_sha256"]
    workspace.write_bytes(b"modified")
    with pytest.raises(ValueError, match="workspace differs"):
        compare_paper_pair(before, after, tmp_path)


def test_callback_crossover_distinguishes_selection_from_a_fixed_chart(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    monkeypatch.syspath_prepend(str(MODULE.parent))
    from compare_multicharts_callback_crossover import compare_crossover
    from compare_multicharts_callback_timing import compare_paper_pair, host_load

    def write(path, value):
        path.write_text(json.dumps(value))
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def fixture(name, start, base, selected, original=None):
        directory = tmp_path / name
        timing = directory / "timing"
        timing.mkdir(parents=True, exist_ok=True)
        workspace = directory / "AQMirrorQualification.wsp"
        workspace.write_text(name)
        a, b = (2, 1) if original is None else (1, 2)
        plan = dict(study="Signal", interval="MNQZ6 1 minute Chicago", contract="MNQZ6", profile="Paper",
                    plugin="Paper Trader", entry_policy="closed", runtime_sha256="a" * 64,
                    candidate_manifest_sha256="b" * 64, data_request_sha256="c" * 64, chart_history_days=2,
                    scope_proof={"auto_trading_off": 6}, minimum_pairs=101, ordinary_callbacks=True,
                    normal_priority="Normal", workspace_sha256=hashlib.sha256(workspace.read_bytes()).hexdigest(),
                    first_bar_central=start.isoformat(), last_bar_central=(start + timedelta(minutes=100)).isoformat(),
                    baseline=dict(chart=a, primary=f"primary-{a}", instance=name + "-base", followers=[]),
                    candidate=dict(chart=b, primary=f"primary-{b}", instance=name + "-selection", follower="A"))
        if original:
            raw = (original / "manifest.json").read_bytes()
            plan.update(ordinary_manifest_sha256=hashlib.sha256(raw).hexdigest(),
                        source_sha256=json.loads(raw)["workspace_sha256"], original_stage_manifest_sha256="d" * 64)
        declaration_sha = write(directory / "manifest.json", plan)
        elapsed = start - datetime.min
        zero = (elapsed.days * 86400 + elapsed.seconds) * 10_000_000
        first_utc = start.replace(tzinfo=timezone.utc) + timedelta(hours=5)
        observed = (first_utc - timedelta(minutes=1)).isoformat()
        for role, duration in (("baseline", base), ("candidate", selected)):
            chart = plan[role]["chart"]
            selection = ["Paper|A"] if role == "candidate" else []
            confirmed = dict(selected=selection, captured_utc=observed)
            if original:
                confirmed["native_receipt_sha256"] = write(timing / f"readonly-picker-{chart}.json", dict(
                    Role=role, Chart=chart, PaperProcessId=46, Selected=selection, CapturedUtc=observed,
                    ManifestSha256=plan["original_stage_manifest_sha256"]))
            write(timing / f"confirmed-picker-{chart}.json", confirmed)
            rows = [f"{zero + bar * 600_000_000}\t{101 + bar}\t2\tdecision-default\t{duration}"
                    for bar in range(-1, 102)]
            header = f"AQCallbackV2\tSignal\t{plan[role]['instance']}\t1000\t0\t0\tmodule\t103\t103\n"
            (timing / f"{role}.tsv").write_text(header + "bar_ticks\tbar\tstatus\tcallback\tduration_ticks\n"
                                                + "\n".join(rows) + "\n")

        counters = timing / "host-cpu.jsonl"
        counters.write_text("\n".join(json.dumps(dict(
            utc=(first_utc + timedelta(minutes=slot)).isoformat(), elapsed_ticks=(slot + 1) * 60_000, frequency=1000,
            logical_processors=4, guest_idle_100ns=i * 300, guest_total_100ns=i * 1200,
            paper_pid=46, paper_start="paper", paper_cpu_100ns=i * 60, paper_private_bytes=10100,
            paper_priority="Normal", reference_priority="Normal", reference_pid=87, reference_start="trading"))
            for i, slot in enumerate((-1, 0, 100, 101))) + "\n")
        write(timing / "host-cpu.priority.json", dict(utc=(first_utc + timedelta(minutes=102)).isoformat(),
              paper_pid=46, paper_start="paper", reference_pid=87, reference_start="trading",
              original_priority="BelowNormal", measured_priority="Normal", restored=True))
        write(directory / "scheduled-priority-measurement.json", dict(timing_manifest_sha256=declaration_sha,
              paper_pid=46, paper_start="paper", trading_pid=87, trading_start="trading"))
        result = compare_paper_pair(timing / "baseline.tsv", timing / "candidate.tsv", directory, bindings)
        result.update(baseline_file="baseline.tsv", candidate_file="candidate.tsv", host_load=host_load(counters, directory))
        write(directory / "matched-callback-result.json", result)
        return directory

    bindings = tmp_path / "bindings.json"
    write(bindings, {"Compiled": {"RuntimeModule": "module", "RuntimeSha256": "a" * 64,
                                  "Bindings": [{"Signal": "PowerLanguage.Strategy.Signal"}]}})
    start = datetime(2026, 8, 3, 3)
    ordinary = fixture("ordinary", start, 100, 180)
    swapped = fixture("swapped", start + timedelta(hours=5), 170, 90, ordinary)
    result = compare_crossover(ordinary, swapped, bindings)
    assert result["p99_direction"] == result["paired_median_direction"] == "ordinary candidate chart slower in both windows"
    assert result["ordinary"]["selected_slower_on_bars"] == result["swapped"]["selected_faster_on_bars"] == 101
    assert result["ordinary_5pct_gate_passed"] is False
    fixture("swapped", start + timedelta(hours=5), 90, 170, ordinary)
    assert compare_crossover(ordinary, swapped, bindings)["p99_direction"] == "selected chart slower in both windows"

    picker = swapped / "timing/readonly-picker-2.json"
    native = json.loads(picker.read_bytes())
    write(picker, dict(native, Selected=[]))
    with pytest.raises(ValueError, match="native crossover picker"):
        compare_crossover(ordinary, swapped, bindings)
    write(picker, native)
    report = swapped / "matched-callback-result.json"
    write(report, dict(json.loads(report.read_bytes()), candidate_p99_ms=1))
    with pytest.raises(ValueError, match="measurements do not reproduce"):
        compare_crossover(ordinary, swapped, bindings)


def test_paired_host_counters_cover_interval_and_handle_process_restart(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from compare_multicharts_callback_timing import host_load

    manifest = tmp_path / "manifest.json"
    declaration = dict(first_bar_central="2026-12-02T17:30:00", last_bar_central="2026-12-02T17:31:00")
    manifest.write_text(json.dumps(declaration))
    samples = tmp_path / "host.jsonl"
    rows = [dict(utc="2026-12-02T" + stamp + "Z", elapsed_ticks=150 + 30000 * i, frequency=1000,
                 logical_processors=4, guest_idle_100ns=300_000_000 * i, guest_total_100ns=1_200_000_000 * i,
                 paper_pid=133, paper_start="same", paper_cpu_100ns=60_000_000 * i, paper_private_bytes=10100)
            for i, stamp in enumerate(("23:29:50", "23:30:20", "23:30:50", "23:31:20"))]
    def write():
        samples.write_text("\n".join(map(json.dumps, rows)) + "\n")

    write()
    result = host_load(samples, tmp_path)
    assert result["intervals"] == 3 and result["longest_sample_seconds"] == 30
    assert result["guest_busy_pct_all_cores"] == 75 and result["paper_process_cpu_pct_one_core"] == 20
    declaration["normal_priority"] = "Match the installed trading process and restore paper priority."
    manifest.write_text(json.dumps(declaration))
    with pytest.raises(ValueError, match="requires complete host priority counters"):
        host_load(samples, tmp_path)
    for row in rows:
        row.update(paper_priority="Normal", reference_priority="Normal", reference_pid=47, reference_start="reference")
    write()
    with pytest.raises(ValueError, match="Missing the dedicated scheduling priority restoration receipt"):
        host_load(samples, tmp_path)
    receipt = samples.with_suffix(".priority.json")
    restore = dict(utc="2026-12-02T23:31:21Z", paper_pid=133, paper_start="same", reference_pid=47,
                   reference_start="reference", original_priority="BelowNormal", measured_priority="Normal", restored=True)
    receipt.write_text(json.dumps(restore))
    assert host_load(samples, tmp_path)["scheduling_priority"]["paper"] == "Normal"
    priority_schedule = tmp_path / "scheduled-priority-measurement.json"
    pinned = dict(timing_manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                  paper_pid=133, paper_start="same", trading_pid=47, trading_start="reference")
    priority_schedule.write_text(json.dumps(pinned))
    assert host_load(samples, tmp_path)["scheduling_priority"]["reference_pid"] == 47
    for key, wrong in (("timing_manifest_sha256", "unrelated"), ("paper_pid", 134), ("trading_start", "new")):
        priority_schedule.write_text(json.dumps(dict(pinned, **{key: wrong})))
        with pytest.raises(ValueError, match="sampling scope differs"):
            host_load(samples, tmp_path)
    priority_schedule.write_text(json.dumps(pinned))
    rows[-1]["paper_priority"] = "BelowNormal"
    write()
    with pytest.raises(ValueError, match="priority or reference identity changed"):
        host_load(samples, tmp_path)
    rows[-1]["paper_priority"] = "Normal"
    restore["restored"] = False
    receipt.write_text(json.dumps(restore))
    write()
    with pytest.raises(ValueError, match="restoration is unverified"):
        host_load(samples, tmp_path)
    rows[-1]["paper_start"] = "restarted"
    write()
    with pytest.raises(ValueError, match="identity"):
        host_load(samples, tmp_path)
    rows.pop()
    write()
    with pytest.raises(ValueError, match="cover"):
        host_load(samples, tmp_path)


def test_complete_collection_baseline_does_not_claim_attribution(tmp_path):
    source, output = tmp_path / "capture", tmp_path / "export"
    journal(source, [row("baseline_begin", Baseline="a", CoverageIncomplete=True),
                     row("baseline_snapshot", Baseline="a", CoverageIncomplete=True),
                     row("baseline_end", Baseline="a", CoverageIncomplete=False),
                     row("changed", Baseline="a", CoverageIncomplete=False)])
    result = capture.export(source, output)
    assert result["complete_collection_baselines"] == ["a"]
    assert result["host_attribution_qualified"] is False
    assert len(output.read_text().splitlines()) == 4
    original = output.read_bytes()
    with pytest.raises(FileExistsError):
        capture.export(source, output)
    assert output.read_bytes() == original


@pytest.mark.parametrize("rows", [
    [row("baseline_begin", Baseline="a", CoverageIncomplete=True)],
    [row("baseline_end", Baseline="a", CoverageIncomplete=False)],
    [row("baseline_snapshot", Baseline="a", CoverageIncomplete=True)],
    [row("baseline_begin", Baseline="a", CoverageIncomplete=True),
     row("baseline_end", Baseline="b", CoverageIncomplete=False)],
    [row("baseline_begin", Baseline="a", CoverageIncomplete=True),
     row("baseline_end", Baseline="a", CoverageIncomplete=True)],
])
def test_invalid_baseline_never_publishes(tmp_path, rows):
    source, output = tmp_path / "capture", tmp_path / "export"
    journal(source, rows)
    with pytest.raises(ValueError):
        capture.export(source, output)
    assert not output.exists()
    assert not list(tmp_path.glob(".attribution-*"))


@pytest.mark.parametrize("corruption", ["truncation", "checksum", "gap"])
def test_corrupt_envelope_never_publishes(tmp_path, corruption):
    source, output = tmp_path / "capture", tmp_path / "export"
    journal(source, [row("snapshot"), row("changed")])
    data = source.read_bytes()
    if corruption == "truncation":
        data = data[:-1]
    elif corruption == "checksum":
        data = data.replace(b"1\t", b"9\t", 1)
    else:
        data = data.splitlines(keepends=True)[1]
    source.write_bytes(data)
    with pytest.raises(ValueError):
        capture.export(source, output)
    assert not output.exists()


def test_settled_trade_review_uses_matching_interval_and_keeps_current_route_health(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_mirror_scenario as scenario

    monkeypatch.setattr(scenario, "router_state", lambda stage: ({}, "initial"))
    start, end = {"tail": 10}, {"tail": 13}
    route = {"Key": "id@A", "Instance": "id", "Destination": "A", "Paused": True,
             "SourceContext": {"Contract": {"Expiry": "/Date(1000)/"}}, "Trades": [], "Tickets": []}
    trade = {"Key": "id/1", "Value": {"Key": "id/1", "Terminal": True, "AwaitingJoin": False, "FollowerNet": 0}}
    owner = {**route, "Paused": False, "SourceContext": {"Contract": {"Expiry": "/Date(1000-0600)/"}},
             "Trades": [trade], "Tickets": [{"Key": "id/1/order", "Value": {"Desired": {"Instance": "id", "Trade": "1"}}}]}
    doc = {"StartSha256": "initial", "EndSha256": "final", "StartSequence": 10, "EndSequence": 13,
           "Retirements": [{"Sequence": 12, "Owner": owner}]}
    path = tmp_path / "final.retirements.json"

    def review():
        path.write_text(json.dumps(doc))
        return scenario.reviewed_routes(tmp_path, "final", start, end, {"Routes": [route]}, "final")[0]

    result = review()
    assert result["Trades"] == [trade] and result["Paused"] and not route["Trades"]
    doc["EndSequence"] = 14
    with pytest.raises(ValueError, match="different capture interval"):
        review()
    doc["EndSequence"] = 13
    owner["SourceContext"]["Contract"]["Expiry"] = "/Date(999)/"
    with pytest.raises(ValueError, match="registered route identity"):
        review()
    owner["SourceContext"] = route["SourceContext"]
    doc["Retirements"].append(doc["Retirements"][0])
    with pytest.raises(ValueError, match="repeated retired trade"):
        review()


def test_phase_timings_match_the_exact_original_decision(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from compare_multicharts_callback_timing import decision_phases

    decisions = [f"{bar}\t{bar}\t2\tdecision-default\t200" for bar in range(5)]
    callback = tmp_path / "chart.tsv"
    callback.write_text("AQCallbackV2\tVWAP\tinstance\t1000\t0\t0\tmodule\t5\t5\n"
                        + "bar_ticks\tbar\tstatus\tcallback\tduration_ticks\n" + "\n".join(decisions))
    phase = tmp_path / "phase.tsv"
    prefix = ("AQPhaseV1\tVWAP\tinstance\tmodule\t1000\t5\t0\t5\n"
              "bar_ticks\tbar\tstatus\tcallback\tduration_ticks\tScope\tSelection\tRegistration\tSchedule\tService"
              "\tBeginDecision\tStrategy\tCommit\tRestoreNative\n")
    text = prefix + "\n".join(row + "\t3\t10\t0\t0\t15\t20\t105\t180\t194" for row in decisions)
    phase.write_text(text)
    result = decision_phases(phase, callback, 1, 3)
    assert [entry["bar"] for entry in result["decisions"]] == [1, 2, 3]
    assert result["decisions"][0]["elapsed_to_boundary_ms"] == {
        "Scope": 3, "Selection": 7, "Service": 5, "BeginDecision": 5, "Strategy": 85,
        "Commit": 75, "RestoreNative": 14, "Finish": 6,
    }
    for bad, message in ((text.replace("decision-default", "decision-timer", 1), "original decisions"),
                         (text.replace("\t180\t194", "\t180\t179", 1), "out of order"),
                         (text.replace("\tmodule\t", "\tother\t"), "unrelated")):
        phase.write_text(bad)
        with pytest.raises(ValueError, match=message):
            decision_phases(phase, callback, 1, 3)

    version_two = prefix.replace("AQPhaseV1", "AQPhaseV2").replace("RestoreNative\n", "RestoreNative\tthread_cycles\n")
    traces = [row + f"\t3\t10\t0\t0\t15\t20\t105\t180\t194\t{1000 + bar}" for bar, row in enumerate(decisions)]
    phase.write_text(version_two + "\n".join(traces))
    assert decision_phases(phase, callback, 1, 3)["decisions"] == [
        dict(entry, thread_cycles=1000 + entry["bar"]) for entry in result["decisions"]
    ]
    version_three = version_two.replace("AQPhaseV2", "AQPhaseV3").replace("thread_cycles\n", "thread_cycles\tscope_thread_cycles\n")
    scoped = version_three + "\n".join(row + f"\t{300 + bar}" for bar, row in enumerate(traces))
    phase.write_text(scoped)
    assert decision_phases(phase, callback, 1, 3)["decisions"] == [
        dict(entry, thread_cycles=1000 + entry["bar"], scope_thread_cycles=300 + entry["bar"])
        for entry in result["decisions"]
    ]
    for invalid in (scoped.replace("\t1000\t300", "\t1000\t1001", 1),
                    scoped.replace("\t1000\t300", "\t1000\t0", 1),
                    scoped.replace("\t200\t3\t10", "\t200\t0\t10", 1)):
        phase.write_text(invalid)
        with pytest.raises(ValueError, match="through the paper scope check"):
            decision_phases(phase, callback, 1, 3)

    traces[0] = traces[0].rsplit("\t", 1)[0] + "\t0"
    phase.write_text(version_two + "\n".join(traces))
    with pytest.raises(ValueError, match="Invalid thread-cycle sample"):
        decision_phases(phase, callback, 1, 3)


@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("initial_type", (None, "Limit"))
def test_reversal_review_requires_both_distinct_episodes_and_exact_sizes(tmp_path, monkeypatch, side, initial_type):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_mirror_scenario as scenario

    source = "controlled"
    leader, first, second = "AQ QUAL LEADER", "AQ QUAL FOLLOWER A", "AQ QUAL FOLLOWER B"
    declaration = {"sources": {source: {"instance": "instance", "primary": leader, "followers": [first, second]}},
                   "reversal": {"source": source, "initial_side": side, "initial_quantity": 2, "opposite_quantity": 1}}
    if initial_type:
        declaration["reversal"]["initial_order_type"] = initial_type
    (tmp_path / "manifest.json").write_text(json.dumps(declaration))
    entry, close = ("Q.Long", "Q.CloseLong") if side == 1 else ("Q.Short", "Q.CloseShort")
    if initial_type == "Limit":
        entry = "Q.LimitLong" if side == 1 else "Q.LimitShort"
    other, other_close = ("Q.Short", "Q.CloseShort") if side == 1 else ("Q.Long", "Q.CloseLong")
    legs = [(entry, "4", side, 2), (close, "4", -side, 2), (other, "5", -side, 1), (other_close, "5", side, 1)]
    stages = {"entered": (1, 2 * side), "reversed": (3, -side), "flat": (4, 0)}
    labels = {first: "SdkA", second: "SdkB"}
    snapshots = {}
    for stage, (count, net) in stages.items():
        rows = {label: {} for label in ["SdkSource", *labels.values()]}
        for label, orders in rows.items():
            for leg, episode, direction, size in legs[:count]:
                category = "eTM_OC_Limit" if initial_type == "Limit" and leg == entry else "eTM_OC_Market"
                orders[label + leg] = {"Category": category, "State": "eTM_OS_Filled",
                                       "Action": "eTM_OA_Buy" if direction == 1 else "eTM_OA_Sell",
                                       "Filled": size, "Quantity": size}
        (tmp_path / (stage + ".json")).write_text(json.dumps(rows))
        snapshots[stage] = {"physical_orders": 3 * count, "journal_sha256": stage,
                            "account_net": dict.fromkeys([leader, first, second], net),
                            "strategies": {source: {"followers": {account: {"physical_order_ids": {
                                "instance/" + episode + "/" + leg: [["SdkSource" + leg], [label + leg]]
                                for leg, episode, _, _ in legs[:count]}} for account, label in labels.items()}}}}
    monkeypatch.setattr(scenario, "physical", lambda snapshot, label: (None, snapshot[label]))
    monkeypatch.setattr(scenario, "verify_shared_order_coverage", lambda _, start, stage: snapshots[stage])
    for names, count in ((("entered",), 1), (("entered", "reversed"), 3)):
        assert len(scenario.verify_market_reversal(tmp_path, *names)["legs"]) == count
    with pytest.raises(ValueError, match="proceed in order"):
        scenario.verify_market_reversal(tmp_path, "entered", flattened="flat")
    verified = scenario.verify_market_reversal(tmp_path, *stages)
    assert len(verified["legs"]) == 4 and verified.get("initial_order_type") == initial_type
    reversed_path = tmp_path / "reversed.json"
    reversed_rows = json.loads(reversed_path.read_text())
    wrong = reversed_rows["SdkSource"]["SdkSource" + other]
    wrong["Category"] = "eTM_OC_Limit"
    reversed_path.write_text(json.dumps(reversed_rows))
    with pytest.raises(ValueError, match="fully executed market leg"):
        scenario.verify_market_reversal(tmp_path, "entered", "reversed")
    wrong["Category"] = "eTM_OC_Market"
    reversed_path.write_text(json.dumps(reversed_rows))
    for route in snapshots["reversed"]["strategies"][source]["followers"].values():
        pairs = route["physical_order_ids"]
        pairs["instance/4/" + other] = pairs.pop("instance/5/" + other)
    with pytest.raises(ValueError, match="separate strategy trades"):
        scenario.verify_market_reversal(tmp_path, *stages)


def test_combined_reversal_proof_requires_both_allocations(monkeypatch):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_mirror_scenario import combined_leader_leg, physical_fingerprint

    physical = {"BrokerKey": "Paper|Leader|342", "Profile": "Paper", "Account": "Leader", "McId": "mc342", "BrokerId": "br342",
                "BrokerSymbol": "MNQZ6", "Detail": "mc342|br342|2026-12-03T20:51:00.0000000", "Role": "eTM_OT_Entry",
                "Category": "eTM_OC_Market", "Tif": "eTM_TIF_GTC",
                "Contract": "CME|MNQZ6", "Filled": 3, "Quantity": 3, "Manual": False, "Oco": "", "State": "eTM_OS_Filled"}
    raw = physical["BrokerKey"]
    closing, opening = "instance/1/Close", "instance/2/Short"
    fingerprint = physical_fingerprint(physical)

    def ticket(trade, exit_order, quantity, peer):
        terms = {"Trade": trade, "Exit": exit_order, "Quantity": quantity, "ReversalPeer": peer,
                 "CombinedReversalQuantity": 3, "Kind": 0, "Side": -1, "Contract": physical["Contract"], "Tif": "GTC"}
        return {"Desired": {"ReversalPeer": peer}, "LeaderKey": raw, "LeaderFilled": quantity,
                "LeaderPhysicalTerms": [{"Key": raw, "Value": terms}], "LeaderFills": [{"Key": raw, "Value": quantity}],
                "LeaderFingerprints": [{"Key": raw, "Value": fingerprint}]}

    tickets = {closing: ticket("1", True, 2, opening), opening: ticket("2", False, 1, closing)}
    assert combined_leader_leg(closing, tickets[closing], tickets, physical) == (opening, 2)
    assert combined_leader_leg(opening, tickets[opening], tickets, physical) == (opening, 1)
    with pytest.raises(ValueError, match="reciprocal authored legs"):
        combined_leader_leg(closing, tickets[closing], {closing: tickets[closing]}, physical)
    with pytest.raises(ValueError, match="two accepted legs"):
        combined_leader_leg(closing, tickets[closing], tickets, {**physical, "Manual": True})
    tickets[opening]["LeaderFills"][0]["Value"] = 2
    with pytest.raises(ValueError, match="generation or fill quantity"):
        combined_leader_leg(closing, tickets[closing], tickets, physical)


@pytest.mark.parametrize("with_stop", (False, True))
def test_reversal_native_review_checks_working_orders_against_independent_opening_basis(tmp_path, monkeypatch, with_stop):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    import verify_multicharts_mirror_scenario as scenario

    leader, first, second = "AQ QUAL LEADER", "AQ QUAL FOLLOWER A", "AQ QUAL FOLLOWER B"
    labels = {leader: "SdkSource", first: "SdkA", second: "SdkB"}
    profile = "AQ Mirror Qualification"
    source = {"instance": "source", "primary": leader, "followers": [first, second], "study": "PaperReversalStudy"}
    offsets = {"ProfitTarget": 4, **({"StopLoss": 7} if with_stop else {})}
    spec = {"source": "reversal", "initial_side": 1, "initial_quantity": 2, "opposite_quantity": 1,
            "allow_combined_primary": True, "native_exit_ticks": offsets}
    (tmp_path / "manifest.json").write_text(json.dumps({"sources": {"reversal": source}, "reversal": spec}))
    (tmp_path / "armed-flat.json").write_text(json.dumps({label: [] for label in labels.values()}))
    authored = [("1", "Q.Long", 1, 2), ("1", "Q.CloseLong", -1, 2), ("2", "Q.Short", -1, 1),
                *(("2", "native:" + kind, 1, 1) for kind in offsets), ("2", "Q.CloseShort", 1, 1)]
    source_order = "SdkSource|combined"

    def key_for(label, leg):
        return source_order if label == "SdkSource" and leg in ("Q.CloseLong", "Q.Short") else label + "|" + leg

    def synthesize(net, limit, flat=False):
        rows = {label: [] for label in labels.values()}
        by_follower = {name: {"physical_order_ids": {}, "combined_leader_legs": {}} for name in (first, second)}
        for episode, leg, side, quantity in authored[:limit]:
            path = f"source/{episode}/{leg}"
            lead_id = key_for("SdkSource", leg)
            for follower, proof in by_follower.items():
                proof["physical_order_ids"][path] = [[lead_id], [key_for(labels[follower], leg)]]
                if lead_id == source_order:
                    proof["combined_leader_legs"][path] = {"primary_order": source_order, "filled": quantity}
            for label, orders in rows.items():
                if label == "SdkSource" and leg == "Q.Short":
                    continue
                physical_id = key_for(label, leg)
                native = leg.startswith("native:")
                category = {"native:StopLoss": "Stop", "native:ProfitTarget": "Limit"}.get(leg, "Market")
                size = 3 if physical_id == source_order else quantity
                row = {"BrokerKey": physical_id, "Profile": profile, "BrokerSymbol": "MNQZ6", "Contract": "contract",
                       "Action": "eTM_OA_Buy" if side == 1 else "eTM_OA_Sell",
                       "Category": "eTM_OC_" + category, "Quantity": size, "Filled": 0 if native else size,
                       "State": "eTM_OS_Submitted" if native else "eTM_OS_Filled", "Event": "change", "Net": net,
                       "Average": 25.5 if physical_id == source_order else None,
                       "Stop": 26.75 if category == "Stop" else None, "Limit": 24 if category == "Limit" else None,
                       "Tif": "eTM_TIF_GTC", "Expiry": None, "Oco": "oco-" + label if native and with_stop else ""}
                orders.append(row)
        if flat:
            for orders in rows.values():
                orders.extend({**row, "State": "eTM_OS_Cancelled"} for row in tuple(orders) if row["State"] == "eTM_OS_Submitted")
        proof = {"physical_orders": sum(len({row["BrokerKey"] for row in orders}) for orders in rows.values()),
                 "journal_sha256": "fixture", "account_net": dict.fromkeys(labels, net),
                 "strategies": {"reversal": {"followers": by_follower}}}
        return rows, proof

    closes = len(authored)
    stages = {"entered": synthesize(2, 1), "before-native": synthesize(-1, 3),
              "reversed": synthesize(-1, closes - 1), "flat": synthesize(0, closes, flat=True)}
    for stage, (rows, _) in stages.items():
        (tmp_path / f"{stage}.json").write_text(json.dumps(rows))
    routes = []
    for follower in (first, second):
        actions = [{"Value": {"LeaderKey": source_order, "Desired": {"Trade": episode, "Exit": is_exit},
                              "LeaderFilled": quantity, "LeaderEventUtc": "/Date(1200)/", "StrategyBrokerBasisUtc": "/Date(1250)/",
                              "LeaderValues": [{"Key": source_order, "Value": value}]}}
                   for episode, is_exit, quantity, value in (("1", True, 2, 206), ("2", False, 1, 100))]
        routes.append({"Instance": "source", "Destination": profile + "|" + follower, "Disabled": False,
                       "SourceContext": {"Contract": {"Tick": 0.25}}, "Tickets": actions,
                       "Trades": [{"Key": "source/2", "Value": {"Policy": {"CommandTimeoutMs": 300}}}]})

    monkeypatch.setattr(scenario, "verify_shared_order_coverage", lambda _, start, stage, **options: stages[stage][1])
    monkeypatch.setattr(scenario, "physical_rows", lambda capture, label: capture[label])
    monkeypatch.setattr(scenario, "router_state", lambda _: ({"Routes": routes}, "fixture"))

    def owner(directory, stage, case, rows):
        assert case == {"profile": profile, "primary": leader, "study": source["study"]}
        expected = {source_order, *("SdkSource|native:" + kind for kind in offsets)} if stage == "reversed" else {source_order}
        assert stage in ("before-native", "reversed") and set(rows) == expected
        return {"chart": 1, "strategy": "paper"}

    monkeypatch.setattr(scenario, "native_ownership", owner)
    prefix = scenario.verify_market_reversal(tmp_path, "entered", "before-native", before_native=True)
    assert prefix["native_exits_pending"] and prefix["stages"][-1]["physical_orders"] == 8
    assert prefix["pre_native_basis"]["opening_average_ticks"] == "100"
    with pytest.raises(ValueError, match="missing or modified reversal leg"):
        scenario.verify_market_reversal(tmp_path, "entered", "before-native")
    report = scenario.verify_market_reversal(tmp_path, "entered", "reversed", "flat")
    assert report["combined_primary_order"] == source_order
    assert report["native_after_reversal"]["opening_average_ticks"] == "100"
    assert set(report["native_after_reversal"]["leader_native_orders"]) == set(offsets)
    assert report["stages"][-1]["net"] == 0

    opening_ticket = routes[0]["Tickets"][1]["Value"]
    opening_ticket["LeaderValues"][0]["Value"] = 102
    with pytest.raises(ValueError, match="add up to the physical fill value"):
        scenario.verify_market_reversal(tmp_path, "entered", "reversed")
    opening_ticket["LeaderValues"][0]["Value"] = 100
    opening_ticket["StrategyBrokerBasisUtc"] = "/Date(2000)/"
    with pytest.raises(ValueError, match="stale strategy broker price basis"):
        scenario.verify_market_reversal(tmp_path, "entered", "reversed")
    opening_ticket["StrategyBrokerBasisUtc"] = "/Date(1250)/"

    path = tmp_path / "reversed.json"
    reversed_rows = json.loads(path.read_text())
    target = next(row for row in reversed_rows["SdkA"] if row["Category"] == "eTM_OC_Limit")
    reversed_rows["SdkA"].remove(target)
    reversed_rows["SdkA"].insert(0, target)
    path.write_text(json.dumps(reversed_rows))
    with pytest.raises(ValueError, match="working before the new position filled"):
        scenario.verify_market_reversal(tmp_path, "entered", "reversed")


@pytest.mark.parametrize("named", [False, True])
def test_withheld_target_receipt_must_match_the_correction_episode(tmp_path, monkeypatch, named):
    monkeypatch.syspath_prepend(str(MODULE.parent))
    from verify_multicharts_mirror_scenario import verify_withheld_native_target

    pin = "a" * 32
    profile = "AQ Mirror Qualification"
    folder = "C:/ProgramData/AlphaQuest/MirrorQualification/withheld-targets"
    case = {"source_pin": pin, "profile": profile, "runtime_sha256": "reviewed-runtime",
            "withheld_native_target": {"instance": pin, "account": "AQ QUAL FOLLOWER A", "contract": "MNQZ6",
                                       "receipt_directory": folder}}
    if named:
        case["withheld_named_target"] = dict(case.pop("withheld_native_target"), name="Long TP")
    route = f"{pin}@{profile}|AQ QUAL FOLLOWER A"
    order = {"BrokerKey": f"{profile}|AQ QUAL LEADER|42", "Limit": 27625.25}
    target_name = "Long TP" if named else "native:ProfitTarget#1"
    origin = {"Desired": {"Trade": "1", "Name": target_name}, "FollowerKey": None}
    stamp = "1970-01-01T00:00:02.0000000Z"
    checked = {"CheckedUtcTicks": 621355968030000000}
    fields = (stamp, route, f"{pin}/1/{target_name}", order["BrokerKey"], "0", "110501")
    (tmp_path / "opened-paper-workspace.json").write_text(json.dumps({"opened_after": "1970-01-01T00:00:01Z"}))

    def capture(row, **overrides):
        data = ("\t".join(row) + "\r\n").encode()
        (tmp_path / "withheld-target.tsv").write_bytes(data)
        receipt = {"source": f"{folder}/{pin}.tsv", "runtime_sha256": case["runtime_sha256"],
                   "captured_utc": "1970-01-01T00:00:04Z", "sha256": hashlib.sha256(data).hexdigest()}
        receipt.update(overrides)
        (tmp_path / "withheld-target.manifest.json").write_text(json.dumps(receipt))

    capture(fields)
    assert verify_withheld_native_target(tmp_path, case, origin, order, checked)["leader_order"] == order["BrokerKey"]
    with pytest.raises(ValueError, match="unplaced leader target"):
        verify_withheld_native_target(tmp_path, case, dict(origin, FollowerKey="already-copied"), order, checked)
    capture((*fields[:-1], "110502"))
    with pytest.raises(ValueError, match="unplaced leader target"):
        verify_withheld_native_target(tmp_path, case, origin, order, checked)
    capture(("1970-01-01T00:00:03.5000000Z", *fields[1:]))
    with pytest.raises(ValueError, match="outside the installed correction interval"):
        verify_withheld_native_target(tmp_path, case, origin, order, checked)
    capture(fields, runtime_sha256="another-runtime")
    with pytest.raises(ValueError, match="another run"):
        verify_withheld_native_target(tmp_path, case, origin, order, checked)


def test_missed_target_control_only_bundles_into_the_isolated_paper_runtime(tmp_path):
    generator = MODULE.with_name("build_multicharts_router.py")
    pin = "a" * 32
    flag = ("--qualification-withhold-target-instance", pin)
    production = tmp_path / "production" / "AQMultiAccountRouting.cs"
    result = subprocess.run([sys.executable, str(generator), "--shared-runtime", *flag,
                             "--output", str(production)], capture_output=True, text=True, check=False)
    assert result.returncode == 2 and not production.exists()
    paper = tmp_path / "paper" / "AQMirrorQualificationRouting.cs"
    subprocess.run([sys.executable, str(generator), "--shared-runtime", "--qualification-router", *flag,
                    "--output", str(paper)], check=True, capture_output=True, text=True)
    manifest = json.loads(paper.with_suffix(".manifest.json").read_text())
    assert manifest["qualification_constraints"]["withheld_native_target"]["instance"] == pin
    assert manifest["qualification_constraints"]["withheld_named_target"]["name"] == "Long TP"
    runtime = (paper.parent / manifest["shared_runtime"]["source"]).read_text()
    assert ("if (WithholdQualificationTarget(route, ticket, trade, effective, atUtc)) continue;\n"
            "                        Prepare(route, ticket, MirrorAction.Place, effective, false, atUtc);") in runtime
