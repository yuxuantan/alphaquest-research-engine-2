"""Publish a checksummed paper review build after replaying the included installed-host cases."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
from shlex import quote
from zoneinfo import ZoneInfo
import re
import subprocess
import tempfile
import zipfile

from prepare_multicharts_mirror_replay import (
    prepare, prepare_fast_target, prepare_bracket, prepare_choice, prepare_manual_limit, prepare_signal,
    prepare_stopped_native, prepare_cancelled_exit_pair, prepare_retained_exit_pair,
)
from compare_multicharts_callback_timing import assess_release_latency, compare_paper_pair, host_load
from verify_multicharts_mirror_scenario import (
    verify, verify_copied_identity, verify_manual_limit, verify_native_bracket, verify_native_session_close,
    verify_shared_order_coverage, verify_signal_orders, verify_registration, verify_running_runtime, verify_two_follower_recovery,
    verify_mapped_intervention, verify_native_review, verify_join_outcome, verify_target_before_stop, verify_market_reversal,
    verify_flat_profile_cycle, verify_working_profile_cycle, verify_no_entry, verify_saved_workspace, router_state, physical,
    verify_automatic_exit_correction,
)
import verify_multicharts_scripted_release as scripted
from verify_multicharts_resource_measurements import verify as verify_resources
from verify_multicharts_journal_recovery import verify as verify_recovery
from verify_multicharts_order_receipts import measure_amendment_window, measure_join_window, measure_overlapping_closes, verify_no_commands
from verify_multicharts_settlement_soak import verify as verify_soak

ROOT = Path(__file__).resolve().parents[1]
PAPER_MANIFEST = "routing-qualification/AQMirrorQualificationRouting.manifest.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def validate_paper_manifest(data, build):
    manifest = json.loads(data)
    source_hashes, artifacts = build["source_sha256"], build["artifact_sha256"]
    scope = manifest["qualification_constraints"]
    if (manifest["format"], manifest["kind"], scope["profile"], scope["plugin"]) != (
            1, "qualification-router", "AQ Mirror Qualification", "Paper Trader"):
        raise ValueError("Expected the dedicated Paper Trader deployment manifest")
    if PAPER_MANIFEST in artifacts and artifacts[PAPER_MANIFEST] != digest(data):
        raise ValueError("Deployment manifest differs from the frozen build")

    generated = "routing-qualification/"
    runtime = manifest["shared_runtime"]
    runtime_source = "AQMirrorQualificationRuntime.cs"
    if (runtime["source"] != runtime_source or runtime["source_sha256"] != artifacts[generated + runtime_source] or
            runtime["dll"] != f"AQMirrorQualificationRuntime_{runtime['source_sha256'][:12]}.dll" or
            generated + runtime["dll"] not in artifacts or
            manifest["bundle_sha256"] != artifacts[generated + "AQMirrorQualificationRouting.cs"]):
        raise ValueError("Deployment manifest references a different runtime or Function")

    signals = {"AQQual_" + Path(name).name.removeprefix("OFB_"): name for name in source_hashes
               if name.startswith("multicharts/signals/")}
    if len(signals) != 5 or set(manifest["signal_copies"]) != signals.keys():
        raise ValueError("Deployment manifest must describe the five reviewed paper signals")
    for copy, original in signals.items():
        if manifest["signal_copies"][copy] != {"source": original, "source_sha256": source_hashes[original],
                                                   "copy_sha256": artifacts[generated + copy]}:
            raise ValueError(f"Deployment manifest differs from the reviewed paper signal {copy}")

    runtime_inputs = dict(manifest["sources"])
    for item in (manifest["qualification_source"], manifest["qualification_monitor"]):
        runtime_inputs[item["source"]] = item["sha256"]
    if any(source_hashes.get(name) != checksum for name, checksum in runtime_inputs.items()):
        raise ValueError("Deployment manifest references different reviewed source inputs")


def package(build, cases, destination, dotnet, installed_build=None, windows_crashes=None, resources=None, soaks=(), callback_pairs=(),
            shared_batches=(), stopped_native=(), recovery_cases=(), restart_stages=(), interventions=(), state_copy=None,
            archive_lookup=None, native_review=None, join_outcomes=(), fast_targets=(), market_reversals=(), profile_cycles=(),
            cancelled_exit_pairs=(), retained_exit_pairs=(), november_incident=None, amendment_windows=(),
            soak_minutes=480, release_assessment=False, scripted_cases=(), automatic_corrections=(), resource_build=None):
    if destination.exists():
        raise FileExistsError(destination)
    if archive_lookup and not state_copy:
        raise ValueError("An archived lookup requires its verified stopped-state backup")
    report = json.loads((build / "results.json").read_bytes())
    artifacts = report["artifact_sha256"]
    entries = {}
    results = {}

    def add(name, path, expected=None):
        data = path.read_bytes()
        if Path(name).is_absolute() or ".." in Path(name).parts or name in entries:
            raise ValueError(f"Invalid or duplicate package member {name}")
        if expected is not None and digest(data) != expected:
            raise ValueError(f"Reviewed input changed: {path}")
        entries[name] = data

    def shared_observations(directory, stage_names, base):
        for stage_name in stage_names:
            original = (directory / (stage_name + ".json")).read_bytes()
            stage = json.loads(original)
            for label, location in [("router", stage["router"]), *stage["sdk"].items()]:
                path = Path(location)
                meta = "audit.json" if label == "router" else "manifest.json"
                meta_bytes = (path / meta).read_bytes()
                capture = (path / "capture.snapshot.journal").read_bytes()
                checksum = digest(capture)
                expected = json.loads(meta_bytes)
                if checksum != (expected["Audit"]["SourceSha256"] if label == "router" else expected["SHA256"]):
                    raise ValueError("Physical or router capture changed while packaging")
                stored = "evidence/captures/" + digest(meta_bytes)
                entries[stored + "/" + meta] = meta_bytes
                entries[stored + "/capture.snapshot.journal"] = capture
                if label == "router":
                    stage["router"] = stored
                else:
                    stage["sdk"][label] = stored
            entries[base + "/" + stage_name + ".json"] = encoded(stage)
            entries[base + "/original/" + stage_name + ".json"] = original
            retired = directory / (stage_name + ".retirements.json")
            if retired.exists():
                entries[base + "/" + retired.name] = retired.read_bytes()

    def running_binding(directory, base):
        trace = max(directory.glob("source-runtime-*.json"), key=lambda path: json.loads(path.read_bytes())["Utc"])
        result = verify_running_runtime(directory, trace)
        identity_path = directory / "runtime-identity.json"
        identity = json.loads(identity_path.read_bytes())
        bindings = Path(identity["compiled_evidence"])
        manifest = bindings.parent / "routing-qualification/AQMirrorQualificationRouting.manifest.json"
        observed = base + "/observed-build/"
        add(observed + "routing-qualification/" + manifest.name, manifest, json.loads(bindings.read_bytes())["ManifestSha256"])
        for field, checksum in (("compiled_evidence", "binding_evidence_sha256"), ("staged_evidence", "staged_evidence_sha256")):
            source_path = Path(identity[field])
            identity[field] = observed + source_path.name
            add(identity[field], source_path, identity[checksum])
        add(base + "/original/runtime-identity.json", identity_path)
        entries[base + "/runtime-identity.json"] = encoded(identity)
        entries[base + "/running-module.json"] = encoded(result)
        add(base + "/source-runtime.json", trace)
        opened = directory / "opened-paper-workspace.json"
        if opened.is_file():
            add(base + "/" + opened.name, opened)

    sources = report["source_sha256"]
    frozen_sources = build / "reviewed-sources.zip"
    if frozen_sources.exists():
        with zipfile.ZipFile(frozen_sources) as snapshot:
            if sorted(snapshot.namelist()) != sorted(sources):
                raise ValueError("Frozen sources differ from the verification manifest")
            for name, checksum in sources.items():
                add(name, zipfile.Path(snapshot, name), checksum)
    else:
        for name, checksum in sources.items():
            add(name, ROOT / name, checksum)
    deployment = installed_build or build
    deployed = json.loads((deployment / "results.json").read_bytes())
    fixture_dir = "verification" if installed_build else "paper-build"
    if installed_build:
        def runtime_sources(manifest):
            return {name: checksum for name, checksum in manifest["source_sha256"].items() if not name.startswith("tests/")}

        if runtime_sources(report) != runtime_sources(deployed) or report["sdk_references_sha256"] != deployed["sdk_references_sha256"]:
            raise ValueError("Current verifier and installed code or SDK differ")
        for name, checksum in deployed["artifact_sha256"].items():
            if name.startswith("routing-qualification/") and name.endswith(".cs") and artifacts.get(name) != checksum:
                raise ValueError(f"Generated qualification source differs from the installed build: {name}")
        bindings = json.loads((deployment / "verified-compiled-bindings.json").read_bytes())
        staged = json.loads((deployment / "staged-paper-runtime.json").read_bytes())
        reference = json.loads((deployment / "installed-reference-evidence.json").read_bytes())
        dll = "routing-qualification/" + PureWindowsPath(staged["Runtime"]["Path"]).name
        if not (bindings["Compiled"]["RuntimeSha256"] == staged["Runtime"]["Sha256"] == deployed["artifact_sha256"][dll] ==
                reference["CandidateSha"].lower() and bindings["Compiled"]["RuntimeModule"] == reference["CandidateMvid"] and
                staged["Inspector"]["Sha256"] == deployed["artifact_sha256"]["InspectRouter.exe"]):
            raise ValueError("Installed module, inspector or deployed artifact identity differs")
        for name in ("verified-compiled-bindings.json", "staged-paper-runtime.json", "installed-reference-evidence.json"):
            add("installed-evidence/" + name, deployment / name)
        for name in ("CoreLoad.exe", "SdkChecks.exe", "MirroringCheck/Check.dll"):
            add(fixture_dir + "/" + name, build / name, artifacts[name])
        for name in ("results.json", "MirroringCheck/Check.runtimeconfig.json"):
            add(fixture_dir + "/" + name, build / name)
    paper_manifest = (deployment / PAPER_MANIFEST).read_bytes()
    validate_paper_manifest(paper_manifest, deployed)
    entries["paper-build/" + PAPER_MANIFEST] = paper_manifest
    for name, checksum in deployed["artifact_sha256"].items():
        if (name.startswith("routing-qualification/") and not name.endswith(".rsp") and name != PAPER_MANIFEST or
                name in {"InspectRouter.exe", "CoreLoad.exe", "SdkChecks.exe", "QualificationGuards.exe", "MirroringCheck/Check.dll"}):
            add("paper-build/" + name, deployment / name, checksum)
    for name in ("results.json", "MirroringCheck/Check.runtimeconfig.json"):
        add("paper-build/" + name, deployment / name)
    for name in ["multicharts/README.md", "docs/multicharts_order_mirroring_plan.md",
                 "scripts/update_multicharts_paper_sources.ps1", "scripts/stage_multicharts_paper_runtime.ps1", "scripts/verify_multicharts_paper_signals.ps1",
                 "scripts/select_multicharts_paper_chart.ps1", "scripts/copy_multicharts_router_state.ps1",
                 "scripts/collect_multicharts_sdk.ps1", "scripts/measure_multicharts_settlement_soak.ps1",
                 "scripts/verify_multicharts_settlement_soak.py", "scripts/measure_multicharts_gc.ps1",
                 "scripts/verify_multicharts_resource_measurements.py",
                 "scripts/measure_multicharts_callback_host.ps1",
                 "scripts/compare_multicharts_callback_timing.py", "scripts/verify_multicharts_mirror_scenario.py",
                 "scripts/verify_multicharts_scripted_release.py",
                 "scripts/verify_multicharts_release_activation.cs",
                 "scripts/verify_multicharts_order_receipts.py",
                 "scripts/prepare_multicharts_mirror_replay.py", "scripts/read_multicharts_capture.py"]:
        add(name, ROOT / name)

    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        check = Path(tmp) / "MirroringCheck"
        check.mkdir()
        for filename in ("Check.dll", "Check.runtimeconfig.json"):
            (check / filename).write_bytes(entries[fixture_dir + "/MirroringCheck/" + filename])
        reducer = check / "Check.dll"

        def run(*args):
            execution = subprocess.run([dotnet, str(reducer), *map(str, args)], text=True, capture_output=True, check=True)
            if execution.stderr.strip():
                raise ValueError(execution.stderr)
            return execution.stdout.strip()

        results["reducer"] = run()
        runner = "dotnet " + fixture_dir + "/MirroringCheck/Check.dll"
        commands = [runner]
        windows_commands = []
        scripted_stages = {
            "bracket": ("scripted-enabled", "named-brackets-working", "named-target-filled"),
            "overlap": ("a-long-four", "a-four-b-short-two", "a-flat-b-short-two", "both-strategies-flat"),
            "reversal": ("native-long-one", "native-reversed-short-two", "native-reversal-flat"),
            "transfer": ("archive-fixed-working-limit-pair", "new-owner-long-one", "new-owner-roundtrip-flat",
                         "new-owner-follower-cancelled", "new-owner-all-flat-no-orders"),
        }
        for kind, directory in scripted_cases:
            if kind not in scripted_stages:
                raise ValueError("Unknown scripted release case")
            measured = getattr(scripted, kind)(directory)
            base = "evidence/scripted/" + directory.name + "/" + kind
            declaration = json.loads((directory / "manifest.json").read_bytes())
            add(base + "/manifest.json", directory / "manifest.json")
            add(base + "/AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp", declaration["workspace_sha256"])
            shared_observations(directory, scripted_stages[kind], base)
            if kind == "transfer":
                for name in ("source-A-disabled-before-new-owner.json", "source-A-disabled-after-cancellation.json"):
                    add(base + "/" + name, directory / name)
            entries[base + "/verified.json"] = encoded(measured)
            results[base] = measured
            commands.append(f"python3 scripts/verify_multicharts_scripted_release.py {base} {kind}")
        for directory, first, last in automatic_corrections:
            measured = verify_automatic_exit_correction(directory, first, last)
            base = "evidence/automatic-correction/" + directory.name
            declaration = json.loads((directory / "manifest.json").read_bytes())
            add(base + "/manifest.json", directory / "manifest.json")
            add(base + "/AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp", declaration["workspace_sha256"])
            shared_observations(directory, (first, last), base)
            for name in ("withheld-target.tsv", "withheld-target.manifest.json", "opened-paper-workspace.json"):
                add(base + "/" + name, directory / name)
            entries[base + "/verified.json"] = encoded(measured)
            results[base] = measured
            commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {base} --automatic-exit-correction {first} {last}")
        if restart_stages or profile_cycles:
            for filename in ("verify_multicharts_journal_recovery.py", "verify_multicharts_route_audit.py"):
                add("scripts/" + filename, ROOT / "scripts" / filename)
        for stage_path in restart_stages:
            stage = json.loads(stage_path.read_bytes())
            capture = Path(stage["router"])
            proof = verify_recovery(deployment, capture, dotnet)
            if proof["tail"] != stage["tail"] or ("router_sha256" in stage and proof["journal_sha256"] != stage["router_sha256"]):
                raise ValueError("Recovery result differs from the recorded paper stage")
            base = "evidence/restart/" + proof["journal_sha256"]
            add(base + "/capture.snapshot.journal", capture / "capture.snapshot.journal", proof["journal_sha256"])
            add(base + "/audit.json", capture / "audit.json")
            entries[base + "/verified.json"] = encoded(dict(proof, case=stage_path.parent.name, stage=stage_path.stem))
            commands.append(f"python3 scripts/verify_multicharts_journal_recovery.py paper-build {base}")
        for directory, observed_build in recovery_cases:
            proofs = {"skip": verify_two_follower_recovery(directory),
                      "expired_join": verify_two_follower_recovery(directory, join=True)}
            base = "evidence/two-follower-recovery/" + directory.name
            staged = json.loads((observed_build / "staged-paper-runtime.json").read_bytes())
            binding = json.loads((observed_build / "verified-compiled-bindings.json").read_bytes())["Compiled"]
            captured = json.loads((directory / "armed-TwoFollowerRecovery-runtime.json").read_bytes())
            if not (captured["registration"] == proofs["skip"]["registration"] and
                    captured["matched"] in [line.split("\t") for line in captured["trace"]["Lines"]] and
                    captured["matched"][12:15] == ["sourceAssembly=" + binding["Module"].replace("-", ""),
                        "routerAssembly=" + binding["RuntimeModule"].replace("-", ""), "routerLocation=" + staged["Runtime"]["Path"]]
                    and binding["RuntimeSha256"] == staged["Runtime"]["Sha256"]):
                raise ValueError("Running paper recovery study differs from the observed build")
            entries[base + "/verified.json"] = encoded(proofs)
            for filename in ("manifest.json", "AQMirrorQualification.wsp", "armed-TwoFollowerRecovery-runtime.json"):
                add(base + "/" + filename, directory / filename)
            for filename in ("staged-paper-runtime.json", "verified-compiled-bindings.json"):
                add(base + "/observed-build/" + filename, observed_build / filename)
            stages = ["armed"] + [s["stage"] for p in proofs.values() for s in p["stages"]]
            shared_observations(directory, stages, base)
            for pattern in ("blocked-resume-dialog-*.json", "skip-ui-*.json", "join-ui-*.json", "inspect-ui-*.json"):
                for path in sorted(directory.glob(pattern)):
                    add(base + "/" + path.name, path)
            commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {base} --two-follower-recovery")
            for label, first, last in (("skip", "first-resumed", "first-skipped"),
                                       ("expired-join", "second-resumed", "after-join-window")):
                window = verify_no_commands(*(json.loads((directory / (name + ".json")).read_bytes()) for name in (first, last)),
                                            reducer, dotnet)
                entries[f"{base}/{label}-command-window.json"] = encoded(window)
                commands.append(f"python3 scripts/verify_multicharts_order_receipts.py --no-command-window "
                                f"{base}/{first}.json {base}/{last}.json --reducer {fixture_dir}/MirroringCheck/Check.dll")
            for choice in ("Skip", "Join"):
                replay_path = base + "/replay-" + choice.lower() + ".json"
                entries[replay_path] = encoded(prepare_choice(directory, choice))
                local = Path(tmp) / replay_path
                local.parent.mkdir(parents=True, exist_ok=True)
                local.write_bytes(entries[replay_path])
                results[choice] = run("--replay-capture", local)
                commands.append(runner + " --replay-capture " + replay_path)
        for directory, receipt_path in stopped_native:
            replay = prepare_stopped_native(directory, reducer, dotnet)
            raw = encoded(replay)
            receipt = json.loads(receipt_path.read_bytes())
            expected = (f"Recorded stopped-source replay passed. Journal {replay['PrefixTail']}, parent {replay['ParentKey']}, "
                        "both native orders attributed once. Follower stayed isolated. No SDK connections or orders.")
            if (receipt["case_sha256"] != digest(raw) or receipt["fixture_sha256"] != artifacts["SdkChecks.exe"] or
                    receipt["installed_sdk_hashes"] != report["sdk_references_sha256"] or
                    receipt["output"].strip().splitlines() != [expected, "FIXTURE_EXIT=0"]):
                raise ValueError("SDK handoff receipt differs from the recorded orders, reviewed harness or installed references")
            base = "evidence/stopped-source/" + directory.name
            entries[base + "/input.json"] = raw
            add(base + "/windows-result.json", receipt_path)
            windows_commands.append(f".\\{fixture_dir}\\SdkChecks.exe --replay-stopped-native {base}/input.json")
        for directory, first, native_receipt, last, inspector_build in profile_cycles:
            kind = re.fullmatch(r"(profile-cycle-flat|working-profile-(?:cycle|observe)-working)-qualification-profile-result-[0-9a-f]{32}\.json",
                                native_receipt)
            if not kind or not all(re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", s) for s in (directory.name, first, last)):
                raise ValueError("Unexpected profile cycle capture or native receipt name")
            working = kind[1].startswith("working-profile-")
            verify_cycle = verify_working_profile_cycle if working else verify_flat_profile_cycle
            proof = verify_cycle(directory, first, native_receipt, last, inspector_build, dotnet)
            declaration = json.loads((directory / "manifest.json").read_bytes())
            if declaration["candidate_manifest_sha256"] != digest((deployment / "results.json").read_bytes()):
                raise ValueError("Native cycle belongs to a different installed build")
            base = f"evidence/profile-cycles/{directory.name}/{last}"
            inspector = base + "/inspector"
            manifest = json.loads((inspector_build / "results.json").read_bytes())
            add(inspector + "/results.json", inspector_build / "results.json")
            add(inspector + "/InspectRouter.exe", inspector_build / "InspectRouter.exe", manifest["artifact_sha256"]["InspectRouter.exe"])
            add(inspector + "/MirroringCheck/Check.runtimeconfig.json", inspector_build / "MirroringCheck/Check.runtimeconfig.json")
            source_name = "scripts/inspect_multicharts_router.cs"
            with zipfile.ZipFile(inspector_build / "reviewed-sources.zip") as frozen:
                add(inspector + "/inspect_multicharts_router.cs", zipfile.Path(frozen, source_name), manifest["source_sha256"][source_name])
            add(base + "/manifest.json", directory / "manifest.json")
            add(base + "/AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp", declaration["workspace_sha256"])
            add(base + "/" + native_receipt, directory / native_receipt, proof["native_receipt_sha256"])
            if working:
                terms_path = directory / "working-profile-test.json"
                terms = json.loads(terms_path.read_bytes())
                add(base + "/working-profile-test.json", terms_path)
                add(base + "/paper-quote.json", Path(terms["quote_file"]), terms["quote_sha256"])
                request_name = native_receipt.replace("-result-", "-request-")
                request = json.loads((directory / request_name).read_bytes())
                add(base + "/" + request_name, directory / request_name)
                probe = directory
                if kind[1] == "working-profile-observe-working":
                    keep_name = native_receipt.replace("observe-working-qualification-profile-result-", "keep-orders-")
                    add(base + "/" + keep_name, directory / keep_name)
                    if request.get("probe") != "pending-disconnect-probe":
                        raise ValueError("Unknown pending-disconnect observer build")
                    probe = directory / "pending-disconnect-probe"
                for name, key in (("PaperWorkingProfileCycle.cs", "source"), ("PaperWorkingProfileCycle.exe", "binary")):
                    add(base + "/native-probe/" + name, probe / name, request[key])
            else:
                add(base + "/" + last + ".connections.json", directory / (last + ".connections.json"))
            shared_observations(directory, (first, last), base)
            entries[base + "/verified.json"] = encoded(proof)
            mode = "working" if working else "flat"
            commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {base} --{mode}-profile-cycle {first} {native_receipt} {last} --connection-inspector {inspector}")
        for directory, first, choice_file, last in join_outcomes:
            if not all(re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", s) for s in (directory.name, first, last)) or not re.fullmatch(
                    r"join-ui-[0-9a-f]{32}\.json", choice_file):
                raise ValueError("Unexpected paper Join capture or operator receipt name")
            proof = verify_join_outcome(directory, first, choice_file, last)
            declaration = json.loads((directory / "manifest.json").read_bytes())
            if declaration["candidate_manifest_sha256"] != digest((deployment / "results.json").read_bytes()):
                raise ValueError("Paper Join belongs to a different deployment")
            base = f"evidence/joins/{directory.name}/{last}"
            add(base + "/manifest.json", directory / "manifest.json")
            add(base + "/AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp", declaration["workspace_sha256"])
            add(base + "/" + choice_file, directory / choice_file)
            shared_observations(directory, (first, last), base)
            entries[base + "/verified.json"] = encoded(proof)
            commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {base} --join-outcome {first} {choice_file} {last}")
            if proof["outcome"] == "filled":
                window = measure_join_window(directory, first, choice_file, last, reducer, dotnet)
                entries[base + "/command-window.json"] = encoded(window)
                commands.append(f"python3 scripts/verify_multicharts_order_receipts.py --join-window "
                                f"{base} {first} {choice_file} {last} --reducer {fixture_dir}/MirroringCheck/Check.dll")
        if native_review:
            proof = verify_native_review(native_review)
            base = "evidence/native-review"
            declaration = json.loads((native_review / "manifest.json").read_bytes())
            if declaration["candidate_manifest_sha256"] != digest((deployment / "results.json").read_bytes()):
                raise ValueError("Installed recovery evidence belongs to a different build")
            add(base + "/AQMirrorQualification.wsp", native_review / "AQMirrorQualification.wsp", declaration["workspace_sha256"])
            for name in ["manifest.json", "native-review-checkpoints.json", *proof["reviews"]]:
                if Path(name).name != name:
                    raise ValueError("Unexpected native review receipt name")
                add(base + "/" + name, native_review / name)
            shared_observations(native_review, proof["stages"], base)
            entries[base + "/verified.json"] = encoded(proof)
            commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {base} --native-review")
            if archive_lookup:
                archived = json.loads((native_review / "installed-native-archive-ownership.json").read_bytes())
                if archived["stage"] != proof["stages"][-1] or len(archived["owners"]) != 2:
                    raise ValueError("Expected lookups on both settled follower brackets")
                capture = Path(json.loads((native_review / (archived["stage"] + ".json")).read_bytes())["router"])
                add("recovery/native/j", capture / "capture.snapshot.journal", proof["final_journal_sha256"])
                add("recovery/native/lookups.json", native_review / "installed-native-archive-ownership.json")
                for result in archived["owners"]:
                    lookup = result["owners"]
                    owner, = lookup["Owners"]
                    if lookup["JournalSha256"] != proof["final_journal_sha256"] or owner["Trades"][0]["Key"] != proof["trade"]:
                        raise ValueError("Archived target differs from the recorded trade or journal")
                    for entry in result["files"]:
                        relative = PureWindowsPath(entry["relative"])
                        if relative.anchor or ".." in relative.parts or relative.parts[0] not in ("trades", "p"):
                            raise ValueError("Invalid physical archive evidence path")
                        add("recovery/native/j.history/" + relative.as_posix(),
                            (capture / "capture.snapshot.journal.history").joinpath(*relative.parts), entry["hash"])
        for directory, source, order_id, action, start, end in interventions:
            if not all(re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value) for value in (directory.name, source, start, end)):
                raise ValueError("Invalid paper capture or strategy label")
            proof = verify_mapped_intervention(directory, source, order_id, action, start, end)
            base = f"evidence/interventions/{directory.name}/{source}-{order_id}-{end}"
            add(base + "/manifest.json", directory / "manifest.json")
            add(base + "/AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp",
                json.loads(entries[base + "/manifest.json"])["workspace_sha256"])
            shared_observations(directory, (start, end), base)
            entries[base + "/verified.json"] = encoded(proof)
            commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {base} --mapped-intervention {source} {order_id} {action} {start} {end}")
        for directory, signal, start, end in fast_targets:
            if not all(re.fullmatch(r"[a-z0-9-]{1,64}", value) for value in (signal, start, end)):
                raise ValueError("Invalid target-fill capture name")
            proof = verify_target_before_stop(directory, signal, start, end)
            base = "evidence/target-before-stop/" + directory.name
            declaration = json.loads((directory / "manifest.json").read_bytes())
            add(base + "/manifest.json", directory / "manifest.json")
            add(base + "/AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp", declaration["workspace_sha256"])
            for member in ("expected-native-lifecycle.json", end + ".attribution.journal", end + ".attribution.manifest.json"):
                add(base + "/" + signal + "/" + member, directory / signal / member)
            shared_observations(directory, (start, end), base)
            entries[base + "/verified.json"] = encoded(proof)
            replay = prepare_fast_target(directory, signal, start, end, reducer, dotnet)
            path = Path(tmp) / "fast-target-replay.json"
            path.write_bytes(encoded(replay))
            add(base + "/replay.json", path)
            results[base] = run("--replay-capture", path)
            commands += [f"python3 scripts/verify_multicharts_mirror_scenario.py {base} --target-before-stop {signal} {start} {end}",
                         f"{runner} --replay-capture {base}/replay.json"]
        for directory, signal, start, end, allocation in cancelled_exit_pairs:
            if not all(re.fullmatch(r"[a-z0-9-]{1,64}", value) for value in (signal, start, end, allocation)):
                raise ValueError("Unexpected cancelled OCO evidence name")
            replay = prepare_cancelled_exit_pair(directory, signal, start, end, reducer, dotnet)
            base = f"evidence/cancelled-exit-pair/{directory.name}"
            case_path = directory / signal
            declaration = json.loads((directory / "manifest.json").read_bytes())
            attribution_sha = replay["ObservedNativeOwner"]["journal_sha256"]
            add(base + "/manifest.json", directory / "manifest.json")
            add(base + "/AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp", declaration["workspace_sha256"])
            control = f"{base}/{signal}"
            add(control + "/expected-native-lifecycle.json", case_path / "expected-native-lifecycle.json")
            add(control + f"/{end}.attribution.manifest.json", case_path / f"{end}.attribution.manifest.json")
            add(control + f"/{end}.attribution.journal", case_path / f"{end}.attribution.journal", attribution_sha)
            closing = json.loads((case_path / "manual-residual-close-fill.json").read_bytes())
            end_stage = json.loads((directory / (allocation + ".json")).read_bytes())
            end_state, _ = router_state(end_stage)
            routes = [r for r in end_state["Routes"] if r["Key"] == replay["Route"]]
            order = physical(end_stage, "SdkA")[1].get(closing["physical_key"])
            allocated = any(
                row["Value"]["FollowerKey"] == closing["physical_key"] and row["Value"]["Correction"] and row["Value"]["External"]
                for route in routes for row in route["Tickets"]
            )
            if (closing["trade"] != replay["Trade"] or order != closing["order"] or order["Filled"] != 1 or
                    not allocated or end_state["Commands"] or any(physical(end_stage, k)[0] for k in end_stage["sdk"])):
                raise ValueError("Manual close does not match the reallocated physical fill and flat account boundaries")
            add(control + "/manual-residual-close-fill.json", case_path / "manual-residual-close-fill.json")
            shared_observations(directory, (start, end, closing["stage"], allocation), base)
            entries[base + "/replay.json"] = encoded(replay)
            replay_path = Path(tmp) / ("oco." + digest(entries[base + "/replay.json"])[:16] + ".json")
            replay_path.write_bytes(entries[base + "/replay.json"])
            results[base] = run("--replay-capture", replay_path)
            commands += [
                f"python3 scripts/prepare_multicharts_mirror_replay.py {base} --cancelled-exit-pair {signal} {start} {end} "
                f"{fixture_dir}/MirroringCheck/Check.dll --output rebuilt-oco-replay.json",
                f"{runner} --replay-capture {base}/replay.json",
            ]
        for directory, signal, start, end in retained_exit_pairs:
            if not all(re.fullmatch(r"[a-z0-9-]{1,80}", value) for value in (directory.name, signal, start, end)):
                raise ValueError("Unexpected retained OCO evidence name")
            replay = prepare_retained_exit_pair(directory, signal, start, end, reducer, dotnet)
            base = f"evidence/retained-exit-pair/{directory.name}/{signal}-{end}"
            declaration = json.loads((directory / "manifest.json").read_bytes())
            add(base + "/manifest.json", directory / "manifest.json")
            add(base + "/AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp", declaration["workspace_sha256"])
            for name in ("expected-native-lifecycle.json", end + ".attribution.journal", end + ".attribution.manifest.json"):
                add(f"{base}/{signal}/{name}", directory / signal / name)
            running_binding(directory / signal, f"{base}/{signal}")
            shared_observations(directory, (start, end), base)
            entries[base + "/replay.json"] = encoded(replay)
            replay_path = Path(tmp) / "retained-exit-replay.json"
            replay_path.write_bytes(entries[base + "/replay.json"])
            results[base] = run("--replay-capture", replay_path)
            commands += [
                f"python3 scripts/verify_multicharts_mirror_scenario.py {base}/{signal} --runtime {base}/{signal}/source-runtime.json",
                f"python3 scripts/prepare_multicharts_mirror_replay.py {base} --retained-exit-pair {signal} {start} {end} "
                f"{fixture_dir}/MirroringCheck/Check.dll --output {base}/rebuilt-replay.json",
                f"{runner} --replay-capture {base}/replay.json",
            ]
        for directory, entered, reversed_stage, closed in market_reversals:
            stages = ("armed-flat", entered, reversed_stage, closed)
            if not all(re.fullmatch(r"[a-z0-9-]{1,64}", value) for value in stages):
                raise ValueError("Invalid reversal capture name")
            proof = verify_market_reversal(directory, entered, reversed_stage, closed)
            base = "evidence/market-reversal/" + directory.name
            declaration = json.loads((directory / "manifest.json").read_bytes())
            add(base + "/manifest.json", directory / "manifest.json")
            add(base + "/AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp", declaration["workspace_sha256"])
            shared_observations(directory, stages, base)
            if "native_after_reversal" in proof:
                attribution = reversed_stage + ".attribution.journal"
                add(base + "/" + attribution, directory / attribution, proof["native_after_reversal"]["owner"]["journal_sha256"])
                attribution = reversed_stage + ".attribution.manifest.json"
                add(base + "/" + attribution, directory / attribution)
            entries[base + "/verified.json"] = encoded(proof)
            commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {base} --market-reversal {entered} {reversed_stage} {closed}")
        for directory, start, end in shared_batches:
            if not all(re.fullmatch(r"[a-z0-9-]{1,64}", stage) for stage in (start, end)) or start == end:
                raise ValueError("Invalid shared paper stage names")
            proof = verify_shared_order_coverage(directory, start, end)
            base = "evidence/shared-orders/" + directory.name + "/" + end
            declaration = json.loads((directory / "manifest.json").read_bytes())
            add(base + "/manifest.json", directory / "manifest.json")
            add(base + "/AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp", declaration["workspace_sha256"])
            stages = list(dict.fromkeys([start, proof.get("continuous_start", start), end]))
            shared_observations(directory, stages, base)
            entries[base + "/verified.json"] = encoded(proof)
            commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {base} --shared-orders {start} {end}")
            for signal in declaration.get("signals", {}):
                attribution = directory / signal / (end + ".attribution.journal")
                if not attribution.exists():
                    continue
                observation = verify_signal_orders(directory, signal, start, end)
                add(f"{base}/{signal}/{attribution.name}", attribution, observation["chart_owner"]["journal_sha256"])
                for filename in ("expected-native-lifecycle.json", end + ".attribution.manifest.json"):
                    add(f"{base}/{signal}/{filename}", directory / signal / filename)
                entries[f"{base}/{signal}/verified.json"] = encoded(observation)
                commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {base} --signal-orders {signal} {start} {end}")
                if (len(declaration["signals"][signal]["followers"]) == 1 and len(observation["trades"]) == 1 and
                        list(observation["trades"].values()) == [[0, 0]] and
                        any(row["Filled"] for row in observation["leader_orders"].values()) and
                        all(row["State"] in ("eTM_OS_Cancelled", "eTM_OS_Filled") for row in observation["leader_orders"].values())):
                    study = directory / signal
                    location = f"{base}/{signal}"
                    if not (study / "opened-paper-workspace.json").is_file():
                        raise ValueError("Missing host workspace opening receipt for the shared-account study")
                    running_binding(study, location)
                    shared_observations(study, ["ready"], location)
                    replay = prepare_signal(study, reducer, dotnet, directory / (end + ".json"))
                    replay_name = location + "/episode-replay.json"
                    entries[replay_name] = encoded(replay)
                    local = Path(tmp) / replay_name
                    local.parent.mkdir(parents=True, exist_ok=True)
                    local.write_bytes(entries[replay_name])
                    results[directory.name + "/" + signal + "/" + end] = run("--replay-capture", local)
                    commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {location} --runtime {location}/source-runtime.json")
                    commands.append(runner + " --replay-capture " + replay_name)
        for directory, bindings, *pre_window in callback_pairs:
            base = "evidence/chart-timing/" + directory.name
            saved = json.loads((directory / "matched-callback-result.json").read_bytes())
            names = [saved[key + "_file"] for key in ("baseline", "candidate")]
            if not all(re.fullmatch(r"[a-f0-9]{32}\.tsv", name) for name in names) or names[0] == names[1]:
                raise ValueError("Invalid paired chart capture identities")
            before, after = [directory / "timing" / name for name in names]
            measured = compare_paper_pair(before, after, directory, bindings)
            counters = directory / "timing/host-cpu.jsonl"
            measured["host_load"] = host_load(counters, directory)
            if release_assessment:
                measured["release_assessment"] = assess_release_latency(measured)
            if dict(measured, baseline_file=names[0], candidate_file=names[1]) != saved:
                raise ValueError("Saved callback results differ from the chart samples or host counters")
            declaration = directory / "manifest.json"
            case = json.loads(declaration.read_bytes())
            workspace_hash = case["workspace_sha256"]
            start_time = datetime.fromisoformat(case["first_bar_central"]).replace(tzinfo=ZoneInfo("America/Chicago"))
            enabled_path = pre_window[0] if pre_window else directory / "enabled.json"
            if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}\.json", enabled_path.name):
                raise ValueError("Unexpected pre-window callback capture name")
            enabled = json.loads(enabled_path.read_bytes())
            state, _ = router_state(enabled)
            if state["Commands"] or any(r["Instance"] == case["baseline"]["instance"] and not r["Disabled"] for r in state["Routes"]):
                raise ValueError("Callback baseline has an active follower route or an unresolved command")
            verify_registration(enabled_path, case["candidate"]["instance"], case["candidate"]["primary"],
                                [case["candidate"]["follower"]], "MNQZ6")
            for label in ("SdkSource", "SdkA", "SdkB"):
                net, orders = physical(enabled, label)
                stamp = json.loads((Path(enabled["sdk"][label]) / "manifest.json").read_bytes())["CapturedUtc"]
                if (datetime.fromisoformat(stamp.replace("Z", "+00:00")) >= start_time or net or
                        any(v["State"] not in ("eTM_OS_Cancelled", "eTM_OS_Rejected", "eTM_OS_Filled") for v in orders.values())):
                    raise ValueError("Timing run started with open paper orders or exposure")
            shared_observations(enabled_path.parent, (enabled_path.stem,), base)
            for role in ("baseline", "candidate"):
                chart = case[role]["chart"]
                receipt = directory / f"confirmed-picker-{chart}.json"
                picker = json.loads(receipt.read_bytes())
                expected = [] if role == "baseline" else ["AQ Mirror Qualification|" + case[role]["follower"]]
                if picker["selected"] != expected or datetime.fromisoformat(picker["captured_utc"].replace("Z", "+00:00")) >= start_time:
                    raise ValueError("Actual picker membership differs from the paired timing declaration")
                add(f"{base}/{role}-selection.json", receipt)
                add(f"{base}/{role}-selection.png", Path(picker["image"]))
            for name, path, checksum in (
                ("manifest.json", declaration, measured["paper_declaration_sha256"]),
                ("AQMirrorQualification.wsp", directory / "AQMirrorQualification.wsp", workspace_hash),
                ("bindings.json", bindings, measured["installed_binding_sha256"]),
                ("baseline.tsv", before, measured["baseline"]["sha256"]),
                ("candidate.tsv", after, measured["candidate"]["sha256"]),
                ("host-cpu.jsonl", counters, measured["host_load"]["sha256"]),
            ):
                add(f"{base}/{name}", path, checksum)
            priority = measured["host_load"].get("scheduling_priority")
            if priority:
                add(f"{base}/host-cpu.priority.json", counters.with_suffix(".priority.json"), priority["restoration_sha256"])
                for filename in ("scheduled-priority-measurement.json", "host-cpu-schedule.json"):
                    policy = directory / filename
                    if policy.is_file():
                        add(f"{base}/{filename}", policy)
            entries[base + "/verified.json"] = encoded(measured)
            commands.append(f"python3 scripts/compare_multicharts_callback_timing.py {base}/baseline.tsv {base}/candidate.tsv "
                            f"--paper-pair {base} --installed-bindings {base}/bindings.json --host-counters {base}/host-cpu.jsonl" +
                            (" --release-assessment" if release_assessment else ""))
        for source_build, directory in soaks:
            measured = verify_soak(source_build, directory, minutes=soak_minutes)
            base = "evidence/settlement/" + source_build.name
            add(base + "/CoreLoad.exe", source_build / "CoreLoad.exe", measured["fixture_sha256"])
            add(base + "/results.json", source_build / "results.json")
            for name in ("run.json", "result.json", "samples.jsonl", "errors.txt"):
                add(base + "/run/" + name, directory / name)
            entries[base + "/verified.json"] = encoded(measured)
            commands.append(f"python3 scripts/verify_multicharts_settlement_soak.py {base} {base}/run --minutes {soak_minutes}")
        for window in amendment_windows:
            measured = measure_amendment_window(json.loads(window.read_bytes()), reducer, dotnet)
            base = "evidence/amendments/" + window.stem
            if base + "/verified.json" in entries:
                raise ValueError(f"Duplicate amendment window {window.stem}")
            shared_observations(window.parent, (window.stem,), base)
            entries[base + "/verified.json"] = encoded(measured)
            commands.append(f"python3 scripts/verify_multicharts_order_receipts.py --amendment-window "
                            f"{quote(base + '/' + window.name)} --reducer {fixture_dir}/MirroringCheck/Check.dll")
        if resources:
            idle, sustained, burst, gc = resources
            measured_build = resource_build or build
            if digest((measured_build / "CoreLoad.exe").read_bytes()) != artifacts["CoreLoad.exe"]:
                raise ValueError("Resource reuse requires the exact reviewed standalone executable")
            measured = verify_resources(measured_build, idle, sustained, burst, gc)
            base = "evidence/resources"
            resource_fixture = fixture_dir
            if resource_build is not None:
                resource_fixture = base + "/measured-build"
                add(resource_fixture + "/CoreLoad.exe", measured_build / "CoreLoad.exe", artifacts["CoreLoad.exe"])
                add(resource_fixture + "/results.json", measured_build / "results.json")
                entries[base + "/reuse.json"] = encoded({
                    "measured_build": measured_build.name, "selected_build": build.name,
                    "fixture_sha256": artifacts["CoreLoad.exe"],
                    "scope": "Byte-identical standalone resource executable; installed chart timing is assessed separately",
                })
            for name, path in (("idle", idle), ("sustained", sustained), ("burst", burst)):
                add(f"{base}/{name}.json", path)
            for name in ("fixture.etl", "summary.json", "workload.json", "worker-pid.txt"):
                add(f"{base}/gc/{name}", gc / name)
            if "active_private_commit" in measured:
                memory = measured["active_private_commit"]
                add(f"{base}/gc/private-commit.tsv", gc / "private-commit.tsv", memory["counters_sha256"])
                if "windows_receipt_sha256" in memory:
                    add(f"{base}/gc/windows-gc-and-crash-receipt.json", gc / "windows-gc-and-crash-receipt.json",
                        memory["windows_receipt_sha256"])
            entries[base + "/verified.json"] = encoded(measured)
            commands.append(f"python3 scripts/verify_multicharts_resource_measurements.py {resource_fixture} "
                            f"{base}/idle.json {base}/sustained.json {base}/burst.json {base}/gc")
        if windows_crashes:
            expected = [f"{action} {point} passed"
                        for action in ("Place", "Modify", "Cancel")
                        for point in ("prepared", "taken", "broker-accepted", "returned", "acknowledged")]
            measured = json.loads(windows_crashes.read_bytes())
            if (measured["fixture_sha256"] != artifacts["CoreLoad.exe"] or measured["ExitCode"] != 0 or
                    measured["Errors"].strip() or measured["Output"].splitlines() != expected or
                    measured["LiveStartBefore"] != measured["LiveStartAfter"]):
                raise ValueError("Windows subprocess recovery proof differs from the reviewed harness or expected outcomes")
            output = run("--process-crash-matrix")
            if output.splitlines() != expected:
                raise ValueError("Packaged reducer did not reproduce all fifteen crash outcomes")
            add("evidence/process-crashes/windows-result.json", windows_crashes)
            results["process-crashes"] = output
            commands.append(runner + " --process-crash-matrix")
        if november_incident:
            receipt = json.loads(november_incident.read_bytes())
            output = run("--november-incident")
            if (receipt["build_sha256"] != digest((build / "results.json").read_bytes()) or
                    receipt["fixture_sha256"] != artifacts["CoreLoad.exe"] or
                    receipt["mirroring_check_sha256"] != artifacts["MirroringCheck/Check.dll"] or
                    receipt["exit"] != 0 or not re.fullmatch(r"November 30 VWAP incident checks passed \d+\.", output) or
                    receipt["output"] != output or receipt["paper_before"] != receipt["paper_after"] or
                    receipt["trading_before"] != receipt["trading_after"]):
                raise ValueError("The November 30 incident receipt differs from the reviewed fixture or its outcome")
            add("evidence/november-incident/windows-result.json", november_incident)
            results["november-incident"] = output
            commands.append(runner + " --november-incident")
        for mode, directory in cases:
            name = directory.resolve().name
            if mode in ("manual-limit", "overlapping-brackets", "no-entry-window"):
                name += "-" + mode
            if name in results:
                raise ValueError(f"Duplicate case name {name}")
            evidence = "evidence/" + name
            identity = directory / "runtime-identity.json"
            if identity.is_file():
                add(evidence + "/installed-runtime.json", identity)
            if mode == "no-entry-window":
                proof = verify_no_entry(directory)
                declaration = directory / "expected-native-lifecycle.json"
                scenario = json.loads(declaration.read_bytes())
                workspace = directory / "AQMirrorQualification.wsp"
                layout = verify_saved_workspace(directory, workspace)
                add(evidence + "/expected-native-lifecycle.json", declaration)
                add(evidence + "/workspace-manifest.json", Path(scenario["workspace_manifest"]))
                add(evidence + "/AQMirrorQualification.wsp", workspace, layout["sha256"])
                entries[evidence + "/verified-workspace.json"] = encoded(layout)
                running_binding(directory, evidence)
                shared_observations(directory, ("ready", "final-audit"), evidence)
                entries[evidence + "/installed-result.json"] = encoded(proof)
                commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {quote(evidence)} --no-entry")
                results[name] = "Inconclusive paper window with no new orders."
                continue
            elif mode == "bracket":
                proof = verify_native_bracket(directory, "exited")
                replay = prepare_bracket(directory, reducer, dotnet)
                add(evidence + "/expected-native-lifecycle.json", directory / "expected-native-lifecycle.json")
                shared_observations(directory, ("baseline", "ready", "exited"), evidence)
                if "native_owner" in proof:
                    add(evidence + "/exited.attribution.journal", directory / "exited.attribution.journal",
                        proof["native_owner"]["journal_sha256"])
                    add(evidence + "/exited.attribution.manifest.json", directory / "exited.attribution.manifest.json")
                if identity.is_file() and any(directory.glob("source-runtime-*.json")):
                    running_binding(directory, evidence)
                    commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {evidence} --runtime {evidence}/source-runtime.json")
                commands.append(f"python3 scripts/verify_multicharts_mirror_scenario.py {evidence} --native-bracket exited")
            elif mode in ("copy-collision", "copy-repaired"):
                repaired = mode == "copy-repaired"
                proof = verify_copied_identity(directory, "both-registered" if repaired else "after-copy-review", repaired)
                entries[evidence + "/installed-result.json"] = encoded(proof)
                if not repaired:
                    add(evidence + "/copy-rejected.json", directory / "copy-rejected.json")
                results[name] = "Verified the paper chart identities and unchanged paper orders."
                continue
            elif mode == "native-session-close":
                observations = [verify_native_session_close(directory, directory / (stage + "-audit.json"), stage == "closed")
                                for stage in ("entered", "closed")]
                entries[evidence + "/installed-result.json"] = encoded(observations)
                results[name] = "Verified the installed native session exit and physical entry and exit pairs."
                continue
            elif mode == "overlapping-brackets":
                phases = ("first-working", "opposing-working", "first-closed", "both-closed")
                windows = measure_overlapping_closes(directory, reducer, dotnet)
                for filename in ("manifest.json", "AQMirrorQualification.wsp", "overlapping-bracket-declaration.json"):
                    add(evidence + "/" + filename, directory / filename)
                for path in sorted(directory.glob("both-ready-*-runtime.json")):
                    add(evidence + "/" + path.name, path)
                for phase in phases:
                    filename = phase + "-result.json"
                    add(evidence + "/" + filename, directory / filename)
                shared_observations(directory, ("both-ready", *phases), evidence)
                entries[evidence + "/installed-result.json"] = encoded(windows["physical_stages"])
                entries[evidence + "/close-windows.json"] = encoded(windows["close_windows"])
                commands.append(f"python3 scripts/verify_multicharts_order_receipts.py --overlapping-close-windows "
                                f"{quote(evidence)} --reducer {fixture_dir}/MirroringCheck/Check.dll")
                results[name] = "Verified four installed stages and both exact follower command windows."
                continue
            elif mode == "manual-limit":
                proof = verify_manual_limit(directory, "cancel-observation")
                replay = prepare_manual_limit(directory)
            else:
                proof = verify(directory)
                replay = prepare(directory)
            replay_name = evidence + "/replay.json"
            entries[replay_name] = encoded(replay)
            entries[evidence + "/installed-result.json"] = encoded(proof)
            local = Path(tmp) / replay_name
            local.parent.mkdir(parents=True)
            local.write_bytes(entries[replay_name])
            results[name] = run("--replay-capture", local)
            commands.append(runner + " --replay-capture " + replay_name)
        entries["evidence/replay-results.json"] = encoded(results)
        entries["PAPER-REVIEW.md"] = ("""# MultiCharts paper review build

This archive contains the five signal sources, isolated Paper Trader build and portable reducer replays.
Each installed result identifies the captured case. The replay applies that evidence to the packaged reducer.
Shared-account batch evidence includes the independent paper account journals, router snapshots
and both the original and portable capture references.
Paper observations apply to the runtime used when each case was captured.
Offline replays exercise those observations against the packaged reducer.

Run the following commands from the extracted directory with .NET 9 to reproduce the offline results.

```sh
""" + "\n".join(commands) + """
```

The expected output is in `evidence/replay-results.json`. The stage and Study Editor instructions are in
`multicharts/README.md`. Run `./scripts/stage_multicharts_paper_runtime.ps1 -Package ./paper-build` from
the extracted directory in Windows PowerShell. Select the dedicated Paper Trader profile and verify the pinned primary and followers
for each chart. Verify the compiled and running module against the staged library before paper activation.

For recovery, preserve the stopped workspace, matching runtime, orders journal and history directory together.
Compare each strategy ledger with its mapped physical orders and fills before resuming. Keep uncertain
submissions isolated until the broker outcome is known. Joining a missed entry takes a separate explicit choice.
The deployment scope of this archive is dedicated paper review. Overall qualification remains open.
""").encode()
        if november_incident:
            entries["PAPER-REVIEW.md"] += (
                "\nThe November 30 VWAP case uses the supplied order export. Its reducer fixture assumes "
                "explicit ownership of the existing follower entry and models the missing exit with the captured "
                "four-contract exposure. The Windows receipt covers the synthetic reducer cases.\n"
            ).encode()
        if state_copy:
            directory, original_digest = state_copy
            folder = Path(directory)
            base = "evidence/stopped-state"
            add(base + "/router-backup.json", folder / "router-backup.json", original_digest)
            backup = json.loads(entries[base + "/router-backup.json"])
            expected = {row["path"]: row["sha256"] for row in backup["files"]}
            members = {path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()}
            if (backup["format"] != "aq-router-state-1" or "orders.journal" not in expected or
                    len(expected) != len(backup["files"]) or members != set(expected) | {"router-backup.json"}):
                raise ValueError("Stopped recovery copy differs from the saved file membership")
            if backup["history_present"] != (folder / "orders.journal.history").is_dir():
                raise ValueError("Stopped recovery copy has a different history directory")
            if backup["history_present"] and not any(name.startswith("orders.journal.history/") for name in expected):
                entries[base + "/orders.journal.history/"] = b""
            for name, checksum in expected.items():
                if not re.fullmatch(r"orders\.journal(?:\.previous|\.history/(?:trades/[a-f0-9]{2}|p/[a-f0-9]{2}/[a-f0-9]{62})/[a-f0-9]{16}-[a-f0-9]{32}\.aqm)?", name):
                    raise ValueError("Unexpected stopped recovery file")
                add(base + "/" + name, folder / name, checksum)
            entries["PAPER-REVIEW.md"] += (
                "\nThe stopped-state example includes its saved journal and physical ownership archive. "
                "Verify it after extraction using Windows PowerShell. "
                "The Restore command requires a new directory and leaves the saved example intact.\n\n"
                f"```powershell\n.\\scripts\\copy_multicharts_router_state.ps1 Verify {base} -ExpectedManifestSha256 {original_digest}\n"
                f".\\scripts\\copy_multicharts_router_state.ps1 Restore {base} .\\recovered-paper {original_digest}\n```\n"
            ).encode()
            if archive_lookup:
                tool = archive_lookup.parent
                identity = json.loads((tool / "audit-tool.json").read_bytes())
                lookup = json.loads(archive_lookup.read_bytes())
                owner = lookup["owner"]
                if not (identity["product_build"] == digest((build / "results.json").read_bytes())
                        and identity["original_inspector"] == artifacts["InspectRouter.exe"]
                        and owner["JournalSha256"] == expected["orders.journal"] and owner["Owners"]
                        and lookup["before"] == lookup["after"] and lookup["before"]["manifest_sha256"] == original_digest
                        and lookup["wrong_fingerprint"] == lookup["wrong_side"] == 1):
                    raise ValueError("Archived order lookup differs from the reviewed build or saved state")
                add("recovery/InspectRouter.exe", tool / "InspectRouter.exe", identity["inspector"])
                frozen_reader = tool / "inspect_multicharts_router.cs"
                add("recovery/inspect_multicharts_router.cs",
                    frozen_reader if frozen_reader.exists() else ROOT / "scripts/inspect_multicharts_router.cs", identity["source"])
                add("recovery/audit-tool.json", tool / "audit-tool.json")
                add("recovery/lookup.json", archive_lookup)
                entries["PAPER-REVIEW.md"] += (
                    "\nThe recovery inspector looks up a retired physical order in the verified example. "
                    "Its output identifies the owning strategy episode and order.\n\n"
                    "```powershell\n$owner = (Get-Content -Raw .\\recovery\\lookup.json | ConvertFrom-Json).owner\n"
                    f".\\recovery\\InspectRouter.exe {base}/orders.journal --archived $owner.Side $owner.PhysicalKey $owner.Fingerprint\n```\n"
                ).encode()
        if native_review and archive_lookup:
            entries["PAPER-REVIEW.md"] += (
                "\nTo resolve both native target IDs after automatic retirement, run the following in Windows PowerShell. "
                "This capture includes the trade records and physical index entries for these two lookups.\n\n"
                "```powershell\n$lookups = (Get-Content -Raw recovery/native/lookups.json | ConvertFrom-Json).owners\n"
                "foreach ($item in $lookups) {\n  $o = $item.owners\n"
                "  .\\recovery\\InspectRouter.exe recovery/native/j --archived $o.Side $o.PhysicalKey $o.Fingerprint\n}\n```\n"
            ).encode()
        if windows_commands:
            entries["PAPER-REVIEW.md"] += ("\nTo replay the recorded native exits after the parent fill, place the reviewed "
                "MultiCharts SDK dependencies beside SdkChecks.exe and run these commands in Windows PowerShell. "
                "The source stop is introduced by the fixture.\n\n```powershell\n" + "\n".join(windows_commands) + "\n```\n").encode()
        if installed_build:
            entries["PAPER-REVIEW.md"] += (f"\nThe deployable paper studies and runtime in `paper-build/` come from {deployment.name}. "
                f"The independent test harness in `verification/` comes from {build.name}. "
                "The installed DLL hash and module binding are in `installed-evidence/`. "
                "The verification and deployment manifests agree on the runtime, generated study sources and SDK references.\n").encode()
        manifest = {"utc": datetime.now(timezone.utc).isoformat(), "scope": "Dedicated Paper Trader review",
                    "build": deployment.name, "verification_build": build.name, "sha256": {key: digest(value) for key, value in sorted(entries.items())}}
        entries["manifest.json"] = encoded(manifest)
        archive = Path(tmp) / "review.zip"
        with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as output:
            for name, data in sorted(entries.items()):
                output.writestr(name, data)
        with zipfile.ZipFile(archive) as output:
            if set(output.namelist()) != set(entries) or any(digest(output.read(key)) != digest(value) for key, value in entries.items()):
                raise ValueError("Archive readback differs from reviewed members")
        os.link(archive, destination)
    return {"path": str(destination), "sha256": digest(destination.read_bytes()), "replays": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--bracket", type=Path, action="append", default=[])
    parser.add_argument("--no-entry-window", type=Path, action="append", default=[],
                        help="Include an inconclusive paper window with independent flat account histories")
    parser.add_argument("--overlap", type=Path, action="append", default=[])
    parser.add_argument("--manual-limit", type=Path, action="append", default=[])
    parser.add_argument("--mapped-intervention", nargs=6, action="append", default=[],
                        metavar=("CASE", "SOURCE", "PRIMARY_ID", "ACTION", "BEFORE", "AFTER"),
                        help="Include the account and router journals around a mapped paper order intervention")
    parser.add_argument("--overlapping-brackets", type=Path, action="append", default=[])
    parser.add_argument("--native-session-close", type=Path, action="append", default=[])
    parser.add_argument("--copy-collision", type=Path, action="append", default=[])
    parser.add_argument("--copy-repaired", type=Path, action="append", default=[])
    parser.add_argument("--windows-crashes", type=Path, help="Include the verified Windows process-crash matrix for this harness")
    parser.add_argument("--november-incident", type=Path, help="Include the verified Windows replay of the supplied November 30 VWAP incident")
    parser.add_argument("--resources", nargs=4, type=Path, metavar=("IDLE", "SUSTAINED", "BURST", "GC_DIR"),
                        help="Verify and include the Windows resource receipts and fixture-scoped GC trace")
    parser.add_argument("--resource-build", type=Path,
                        help="Identify the measured build when its standalone executable is byte-identical to the selected build")
    parser.add_argument("--soak", nargs=2, action="append", default=[], type=Path, metavar=("SOURCE_BUILD", "RUN_DIR"),
                        help="Include a complete sample stream with its measured build and explicit --soak-minutes")
    parser.add_argument("--scripted-case", nargs=2, action="append", default=[], metavar=("KIND", "CASE_DIR"),
                        help="Include bracket, overlap, reversal or transfer with authenticated account captures")
    parser.add_argument("--automatic-exit-correction", nargs=3, action="append", default=[],
                        metavar=("CASE_DIR", "ENTERED", "EXITED"))
    parser.add_argument("--callback-pair", nargs="+", action="append", default=[], type=Path, metavar="PATH",
                        help="Include chart timing from CASE_DIR INSTALLED_BINDINGS [PRE_WINDOW_CAPTURE]")
    parser.add_argument("--amendment-window", type=Path, action="append", default=[],
                        help="Include a verified same-ID amendment window with router and independent account receipts")
    parser.add_argument("--shared-orders", nargs=3, action="append", default=[], metavar=("CASE_DIR", "FLAT_BASELINE", "STAGE"),
                        help="Include raw paper journals and reproduce order coverage for multiple strategies on one follower")
    parser.add_argument("--stopped-native", nargs=2, action="append", default=[], type=Path, metavar=("CASE_DIR", "WINDOWS_RECEIPT"),
                        help="Include the recorded parent and native children used for the Windows adapter handoff replay")
    parser.add_argument("--installed-build", type=Path, help="Preserve these exact deployed DLLs when only the verifier changed")
    parser.add_argument("--two-follower-recovery", nargs=2, action="append", type=Path, default=[],
                        metavar=("CASE_DIR", "OBSERVED_BUILD"), help="Include installed isolation, Skip and expired Join with candidate replays")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--state-copy", nargs=2, metavar=("DIRECTORY", "MANIFEST_SHA256"),
                        help="Include a complete stopped paper router backup using the digest from its Save receipt")
    parser.add_argument("--native-review", type=Path, help="Include observed native revision adoption, stale confirmation and settlement")
    parser.add_argument("--target-before-stop", nargs=4, action="append", default=[], metavar=("CASE_DIR", "SIGNAL", "START", "END"))
    parser.add_argument("--market-reversal", nargs=4, action="append", default=[], metavar=("CASE_DIR", "ENTERED", "REVERSED", "FLAT"))
    parser.add_argument("--profile-cycle", "--flat-profile-cycle", nargs=5, action="append", default=[],
                        metavar=("CASE_DIR", "BEFORE", "NATIVE_RECEIPT", "AFTER", "INSPECTOR_BUILD"))
    parser.add_argument("--cancelled-exit-pair", nargs=5, action="append", default=[],
                        metavar=("CASE_DIR", "SIGNAL", "BEFORE", "AFTER", "ALLOCATION"),
                        help="Include the cancelled follower OCO, manual paper recovery and counterfactual reducer replay")
    parser.add_argument("--retained-exit-pair", nargs=4, action="append", default=[],
                        metavar=("CASE_DIR", "SIGNAL", "BEFORE", "AFTER"),
                        help="Include a verified leader-first OCO exit, both account histories and the installed runtime binding")
    parser.add_argument("--join-outcome", nargs=4, action="append", default=[], metavar=("CASE_DIR", "BEFORE", "CHOICE_FILE", "AFTER"),
                        help="Include a bounded explicit Join or its expiry, with the operator receipt and independent account histories")
    parser.add_argument("--archive-lookup", type=Path, help="Include the Windows read-only lookup receipt and its verified inspector")
    parser.add_argument("--restart-stage", type=Path, action="append", default=[],
                        help="Reopen a retained VPS paper journal with the packaged inspector and compare all state")
    parser.add_argument("--dotnet", default="dotnet")
    parser.add_argument("--soak-minutes", type=int, default=480,
                        help="Explicit settlement duration; use 120 for the revised two-hour policy")
    parser.add_argument("--release-assessment", action="store_true",
                        help="Include the revised 1,000 ms callback increase assessment")
    args = parser.parse_args()
    if args.soak_minutes < 1:
        parser.error("--soak-minutes must be positive")
    if args.resource_build and not args.resources:
        parser.error("--resource-build requires --resources")
    if any(len(pair) not in (2, 3) for pair in args.callback_pair):
        parser.error("--callback-pair takes a case directory, installed bindings, and an optional pre-window capture")
    if not any((args.bracket, args.no_entry_window, args.overlap, args.manual_limit, args.overlapping_brackets, args.native_session_close,
                args.copy_collision, args.copy_repaired, args.shared_orders, args.stopped_native, args.two_follower_recovery,
                args.restart_stage, args.mapped_intervention, args.native_review, args.join_outcome, args.target_before_stop,
                args.market_reversal, args.profile_cycle, args.cancelled_exit_pair, args.retained_exit_pair, args.amendment_window,
                args.scripted_case, args.automatic_exit_correction, args.callback_pair)):
        parser.error("Select an installed paper case for review")
    selected = [("bracket", path) for path in args.bracket] + [("overlap", path) for path in args.overlap]
    selected += [("no-entry-window", path) for path in args.no_entry_window]
    selected += [("manual-limit", path) for path in args.manual_limit] + [("overlapping-brackets", path) for path in args.overlapping_brackets]
    selected += [("native-session-close", path) for path in args.native_session_close]
    selected += [("copy-collision", path) for path in args.copy_collision] + [("copy-repaired", path) for path in args.copy_repaired]
    print(json.dumps(package(args.build, selected, args.output, args.dotnet, args.installed_build,
                             args.windows_crashes, args.resources, args.soak, args.callback_pair,
                             [(Path(d), start, end) for d, start, end in args.shared_orders], args.stopped_native,
                             args.two_follower_recovery, args.restart_stage,
                             [(Path(d), *selection) for d, *selection in args.mapped_intervention], args.state_copy,
                             args.archive_lookup, args.native_review,
                             [(Path(d), first, name, last) for d, first, name, last in args.join_outcome],
                             [(Path(d), *fields) for d, *fields in args.target_before_stop],
                             [(Path(d), *fields) for d, *fields in args.market_reversal],
                             [(Path(d), start, receipt, end, Path(inspector)) for d, start, receipt, end, inspector in args.profile_cycle],
                             [(Path(d), *fields) for d, *fields in args.cancelled_exit_pair],
                             [(Path(d), *fields) for d, *fields in args.retained_exit_pair], args.november_incident,
                             args.amendment_window, args.soak_minutes, args.release_assessment,
                             [(kind, Path(d)) for kind, d in args.scripted_case],
                             [(Path(d), first, last) for d, first, last in args.automatic_exit_correction], args.resource_build), indent=2))
