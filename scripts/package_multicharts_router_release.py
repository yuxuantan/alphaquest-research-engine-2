"""Assemble an explicit-opt-in production bundle with separately scoped paper evidence."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def verified_archive(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        manifest = json.loads(archive.read("manifest.json"))
        hashes = manifest.get("sha256", manifest)
        if (not isinstance(hashes, dict) or not hashes or
                any(not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                    for digest in hashes.values())):
            raise ValueError("Review archive has no complete checksum map")
        if len(names) != len(set(names)) or set(names) != set(hashes) | {"manifest.json"}:
            raise ValueError("Review archive membership differs")
        for name, digest in hashes.items():
            if Path(name).is_absolute() or ".." in Path(name).parts or checksum(archive.read(name)) != digest:
                raise ValueError("Review archive checksum or member path differs")
        return manifest if "sha256" in manifest else dict(
            scope="Earlier standalone review; original flat checksum manifest retained", sha256=hashes)


def package(release, measured, review, activation_path, lineage_path, destination, prior_reviews=()):
    if destination.exists():
        raise FileExistsError(destination)
    current = json.loads((release / "results.json").read_bytes())
    original = json.loads((measured / "results.json").read_bytes())
    if current["sdk_references_sha256"] != original["sdk_references_sha256"]:
        raise ValueError("Production and measured paper builds use different SDK exports")
    source_policy = json.loads((ROOT / "scripts/multicharts_router_release_source_policy.json").read_bytes())
    source_patch = (ROOT / "scripts/multicharts_router_release_changes.patch").read_bytes()
    if (source_policy["measured_build_sha256"] != checksum((measured / "results.json").read_bytes()) or
            source_policy["patch_sha256"] != checksum(source_patch)):
        raise ValueError("Reviewed startup-persistence source policy differs")
    with zipfile.ZipFile(release / "reviewed-sources.zip") as new, zipfile.ZipFile(measured / "reviewed-sources.zip") as old:
        runtime_names = {n for n in original["source_sha256"] if n.startswith("multicharts/")}
        if runtime_names != {n for n in current["source_sha256"] if n.startswith("multicharts/")}:
            raise ValueError("Production runtime source membership changed")
        for name in runtime_names:
            old_bytes, new_bytes = old.read(name), new.read(name)
            if name in source_policy["changed"]:
                approved = source_policy["changed"][name]
                if checksum(old_bytes) != approved["before"] or checksum(new_bytes) != approved["after"]:
                    raise ValueError("Production startup-persistence change differs: " + name)
            elif new_bytes != old_bytes:
                raise ValueError("Production changed another runtime component: " + name)
        before_host = old.read("multicharts/AQOrderMirrorHost.cs").decode()
        after_host = new.read("multicharts/AQOrderMirrorHost.cs").decode()
        start, end = "        public bool ServiceMirror(", "        private void UseNewCopyIdentity("
        previous_callback = before_host[before_host.index(start):before_host.index(end)]
        current_callback = after_host[after_host.index(start):after_host.index(end)]
        if (previous_callback != current_callback or checksum(previous_callback.encode()) !=
                source_policy["steady_state_service_mirror_sha256"]):
            raise ValueError("The measured active callback source changed")
        entries = {name: new.read(name) for name in new.namelist()}
        if set(entries) != set(current["source_sha256"]) or any(checksum(data) != current["source_sha256"][name] for name, data in entries.items()):
            raise ValueError("Production source snapshot differs from its checked build")
    declaration = json.loads((release / "AQMultiAccountRouting.manifest.json").read_bytes())
    runtime = declaration["shared_runtime"]["dll"]
    activation = json.loads(activation_path.read_bytes())
    if (activation["runtime_sha256"] != current["artifact_sha256"][runtime] or
            activation["verifier_sha256"] != current["artifact_sha256"]["ActivationChecks.exe"] or
            activation["result"]["exit"] != 0 or activation["result"]["stderr"].strip() or
            activation["result"]["stdout"].strip() !=
            "Production activation checks passed 12. No SDK constructors, connections or orders invoked."):
        raise ValueError("Missing exact production authorization proof")
    lineage = json.loads(lineage_path.read_bytes())
    if (not lineage["qualification_source_reuse"]["only_startup_binding_and_operator_instructions"] or
            not lineage["qualification_source_reuse"]["steady_state_sources_unchanged"] or
            current["compiler"] != original["compiler"] or
            current["qualification_phase_timing"] != original["qualification_phase_timing"] or
            lineage["measured_build_sha256"] != checksum((measured / "results.json").read_bytes()) or
            lineage["release_build_sha256"] != checksum((release / "results.json").read_bytes())):
        raise ValueError("Missing measured-component qualification lineage")
    qualification_manifest = "routing-qualification/AQMirrorQualificationRouting.manifest.json"
    old_qualification = json.loads((measured / qualification_manifest).read_bytes())["shared_runtime"]["dll"]
    new_qualification = json.loads((release / qualification_manifest).read_bytes())["shared_runtime"]["dll"]
    comparison = lineage["qualification_runtime_comparison"]
    if (comparison["before_methods"] < 1 or comparison["after_methods"] < comparison["before_methods"] or
            comparison["before_sha256"] != original["artifact_sha256"]["routing-qualification/" + old_qualification] or
            comparison["after_sha256"] != current["artifact_sha256"]["routing-qualification/" + new_qualification] or
            current["artifact_sha256"]["CoreLoad.exe"] != original["artifact_sha256"]["CoreLoad.exe"]):
        raise ValueError("Method comparison or standalone fixture does not bind both exact checked builds")
    paper = verified_archive(review)
    if paper["build"] != measured.name:
        raise ValueError("Review evidence does not identify the measured candidate")
    with zipfile.ZipFile(review) as archive:
        verdicts = [json.loads(archive.read(n)) for n in archive.namelist()
                    if n.startswith("evidence/chart-timing/") and n.endswith("/verified.json")]
        if len(verdicts) != 1 or verdicts[0]["matched_primary_callbacks"] < 101 or not verdicts[0]["release_assessment"]["within_target"]:
            raise ValueError("The revised installed callback criterion has not passed")
        settlements = [json.loads(archive.read(n)) for n in archive.namelist()
                       if n.startswith("evidence/settlement/") and n.endswith("/verified.json")]
        if not settlements or any(v["elapsed_seconds"] < 7200 for v in settlements):
            raise ValueError("The two-hour settlement evidence is incomplete")
        resources = json.loads(archive.read("evidence/resources/verified.json"))
        if not all(resources["within_targets"].values()):
            raise ValueError("The declared sustained resource criteria have not passed")
    for name, digest in current["artifact_sha256"].items():
        if name.startswith("routing-qualification/") or name.endswith(".rsp"):
            continue
        data = (release / name).read_bytes()
        if checksum(data) != digest:
            raise ValueError("Production artifact changed: " + name)
        entries["production/" + name] = data
    entries["production/results.json"] = (release / "results.json").read_bytes()
    entries["production/AQMultiAccountRouting.manifest.json"] = (release / "AQMultiAccountRouting.manifest.json").read_bytes()
    entries["qualification/paper-review.zip"] = review.read_bytes()
    entries["qualification/production-activation.json"] = activation_path.read_bytes()
    entries["qualification/component-lineage.json"] = lineage_path.read_bytes()
    windows = json.loads((release / "verified-fast-windows-checks.json").read_bytes())
    if (windows["candidate_manifest_sha256"] != checksum((release / "results.json").read_bytes()) or
            windows["sdk_checks"] != 307 or windows["core_checks"] != 847 or
            any(current["artifact_sha256"][name] != digest for name, digest in windows["fixture_hashes"].items())):
        raise ValueError("Final Windows fixture identities differ")
    raw = [path for path in release.glob("*-raw.json") if checksum(path.read_bytes()) == windows["raw_sha256"]]
    if len(raw) != 1:
        raise ValueError("Missing exact final Windows output")
    entries["qualification/windows-verification.json"] = (release / "verified-fast-windows-checks.json").read_bytes()
    entries["qualification/windows-verification-raw.json"] = raw[0].read_bytes()
    custody = json.loads((release / "verified-final-host-custody.json").read_bytes())
    if (not custody["completed_cpu_task_absent"] or custody["paper_priority"] != "BelowNormal" or
            custody["trading_priority"] != "Normal" or
            any(task["state"] == "Running" or task["future"] for task in custody["tasks"])):
        raise ValueError("Qualification shutdown is incomplete")
    entries["qualification/final-host-custody.json"] = (release / "verified-final-host-custody.json").read_bytes()
    prior = []
    persistence = None
    for path in prior_reviews:
        item = verified_archive(path)
        name = "qualification/prior-reviewed/" + path.name
        if name in entries:
            raise ValueError("Duplicate earlier review archive")
        data = path.read_bytes()
        entries[name] = data
        prior.append(dict(file=name, sha256=checksum(data), scope=item.get("scope"), build=item.get("build"),
                          note="Historical immutable observations and original verdicts; component reuse is separately reviewed"))
        with zipfile.ZipFile(path) as archive:
            if "verified-result.json" in archive.namelist():
                proof = json.loads(archive.read("verified-result.json"))
                if all(proof.get(key) is True for key in
                       ("saved_identity_retained", "followers_restored_from_journal", "no_broker_commands")):
                    persistence = proof
    reuse_path = release / "verified-installed-runtime-reuse.json"
    reuse = json.loads(reuse_path.read_bytes())
    installed_comparison = reuse["compiled_method_comparisons"]["routing-qualification/"]
    if (persistence is None or persistence["live_routing_authorized"] or
            not reuse["all_runtime_sources_identical"] or not reuse["both_runtime_manifests_identical"] or
            not reuse["engine_workload_identical"] or
            reuse["release_build_sha256"] != checksum((release / "results.json").read_bytes()) or
            not installed_comparison["identical"] or installed_comparison["differences"] or
            installed_comparison["before_sha256"] != persistence["installed_persistence_runtime_sha256"] or
            installed_comparison["after_sha256"] != current["artifact_sha256"]["routing-qualification/" + new_qualification]):
        raise ValueError("Missing installed durable identity and picker qualification for this runtime source")
    entries["qualification/installed-runtime-reuse.json"] = reuse_path.read_bytes()
    entries["qualification/prior-reviewed/index.json"] = encoded(prior)
    for name in ("docs/multicharts_order_mirroring_release.md", "docs/multicharts_order_mirroring_plan.md",
                 "docs/multicharts_order_mirroring_status.md", "multicharts/README.md",
                 "scripts/copy_multicharts_router_state.ps1", "scripts/package_multicharts_router_release.py",
                 "scripts/multicharts_router_release_source_policy.json", "scripts/multicharts_router_release_changes.patch"):
        entries[name] = (ROOT / name).read_bytes()
    entries["RELEASE.md"] = ("# Strategy-scoped MultiCharts router\n\n"
        "Install the production shared DLL and matching thin Function from `production/`, "
        "then the five `multicharts/signals/*/OFB_*.cs` sources. "
        "Follow `docs/multicharts_order_mirroring_release.md` for stopped cutover, account selection and recovery. "
        "The new mode requires `MultiAccountOrderMirroring=true` and `MultiAccountMirrorPreview=false`. "
        "Save a distinct strategy ID in MultiAccountInstanceId before activation; picker choices persist in the existing journal. "
        "Old chart defaults do not opt in. No live installation or real-broker order is performed by this archive.\n\n"
        "The dedicated Paper Trader qualification and its recorded runtime identities are in "
        "`qualification/paper-review.zip`. Extract that archive into a separate directory and run the commands "
        "in its `PAPER-REVIEW.md` with .NET 9 and Python. "
        "The reviewed production changes activate explicit opt-in, require a durable identity input before registration, "
        "restore picker selections from the existing journal and correct the stopped-copy instructions. The measured steady-state source and standalone engine remain unchanged; "
        "exact source/component lineage and the isolated Windows authorization checks are adjacent. "
        "Paper Trader rejects GTD; live provider behavior and identical fill prices are not certified. "
        "The measured burst of 1,000 changes/s exceeded the sustained dispatch-delay envelope.\n").encode()
    manifest = dict(format=1, scope="Explicit-opt-in production implementation with installed-SDK and dedicated-paper qualification",
                    utc=datetime.now(timezone.utc).isoformat(), release_build=release.name, measured_build=measured.name,
                    production_runtime=runtime, production_runtime_sha256=current["artifact_sha256"][runtime],
                    callback=verdicts[0]["release_assessment"], settlement_seconds=settlements[0]["elapsed_seconds"],
                    sha256={name: checksum(data) for name, data in sorted(entries.items())})
    entries["manifest.json"] = encoded(manifest)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
        temporary = Path(folder) / "release.zip"
        with zipfile.ZipFile(temporary, "x", zipfile.ZIP_DEFLATED) as archive:
            for name, data in sorted(entries.items()):
                archive.writestr(name, data)
        verified_archive(temporary)
        temporary.rename(destination)
    return dict(path=str(destination), sha256=checksum(destination.read_bytes()), runtime=runtime, members=len(entries))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("release_build", "measured_build", "paper_review", "activation", "lineage", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--prior-review", type=Path, action="append", default=[])
    args = parser.parse_args()
    print(json.dumps(package(args.release_build, args.measured_build, args.paper_review,
                             args.activation, args.lineage, args.output, args.prior_review), indent=2))
