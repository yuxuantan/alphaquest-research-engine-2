"""Run focused C# 5 checks and optionally compile against an exported Windows SDK."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

from build_multicharts_router import ROOT


PROJECTS = [
    "multicharts_account_routing/RoutingCheck",
    "multicharts_noise/NoiseCheck",
    "multicharts_orb_validation/ValidationCheck",
    "multicharts_relative_strength/RelativeStrengthCheck",
    "multicharts_twin/TwinCheck",
    "multicharts_twin_drawings/DrawingCheck",
    "multicharts_order_mirroring/MirroringCheck",
    "multicharts_qualification_driver/QualificationCheck",
]
VENDOR_REFERENCES = [
    "PLTypes.dll", "PLCommon.dll", "PLStudiesProxy.dll", "PLTradeManager.dll",
    "PLBuiltInFunctions.dll", "ATCenterProxy.interop.dll",
]


def version_key(value):
    return tuple(int(part) for part in value.name.split(".") if part.isdigit())


def run(command, environment):
    result = subprocess.run(command, cwd=ROOT, env=environment, capture_output=True, text=True, timeout=180)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout.strip()


def compile_sources(dotnet, compiler, references, sources, output, defines, environment, library=False, deterministic=False):
    response = output.with_suffix(".rsp")
    arguments = ["-nologo", "-langversion:5", "-optimize+", "-nostdlib", "-out:" + str(output)]
    arguments.append("-target:" + ("library" if library or output.name == "AQSignals.dll" else "exe"))
    if deterministic:
        arguments.append("-deterministic+")
    if defines:
        arguments.append("-define:" + defines)
    arguments += ["-r:" + str(path) for path in references] + [str(path) for path in sources]
    response.write_text("\n".join('"' + value + '"' for value in arguments))
    run([dotnet, str(compiler), "@" + str(response)], environment)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/mirror-verification")
    parser.add_argument("--sdk-root", type=Path)
    parser.add_argument("--benchmark", action="store_true")
    parser.add_argument("--qualification-phase-timing", action="store_true",
                        help="Instrument only the isolated Paper Trader build for callback diagnosis")
    parser.add_argument("--qualification-withhold-target-instance", metavar="STRATEGY_ID",
                        help="Build an isolated missed-target test for this pinned paper strategy")
    parser.add_argument("--dotnet", default=shutil.which("dotnet") or "/opt/homebrew/opt/dotnet@9/bin/dotnet")
    args = parser.parse_args()
    if args.qualification_phase_timing and not args.sdk_root:
        parser.error("phase timing requires the installed SDK export")
    if args.qualification_withhold_target_instance is not None and not args.sdk_root:
        parser.error("the isolated missed-target test requires the installed SDK export")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    source_paths = sorted((ROOT / "multicharts").rglob("*.cs"))
    source_paths += sorted(path for directory in (ROOT / "tests").glob("multicharts_*")
                           for path in directory.glob("*") if path.suffix in {".cs", ".csproj"})
    source_paths += [Path(__file__).resolve(), ROOT / "scripts/build_multicharts_router.py", ROOT / "scripts/inspect_multicharts_router.cs",
                     ROOT / "scripts/verify_multicharts_release_activation.cs", ROOT / "scripts/compare_multicharts_runtime_methods.cs"]
    source_hashes = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in source_paths}
    environment = os.environ.copy()
    environment.setdefault("DOTNET_CLI_HOME", str(output / "dotnet-home"))
    environment.setdefault("DOTNET_NOLOGO", "1")
    environment.setdefault("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
    installed = run([args.dotnet, "--list-sdks"], environment).splitlines()
    available = [Path(line.split("[", 1)[1].rstrip("]")) / line.split()[0] for line in installed if "[" in line]
    sdk = max(available, key=version_key)
    compiler = sdk / "Roslyn/bincore/csc.dll"
    reference_root = sdk.parent.parent / "packs/Microsoft.NETCore.App.Ref"
    reference_version = max(reference_root.iterdir(), key=version_key)
    framework = max((reference_version / "ref").iterdir(), key=lambda path: path.name)
    references = sorted(framework.glob("*.dll"))
    tfm = framework.name
    runtime_major = tfm.removeprefix("net").split(".")[0]
    report = {"scope": "C# fixture checks and optional installed SDK compilation",
              "qualification_phase_timing": args.qualification_phase_timing,
              "host_attribution_verified": False, "paper_execution_verified": False,
              "compiler": {"sdk": sdk.name, "language": "C# 5", "optimize": True},
              "source_sha256": source_hashes, "checks": []}
    for name in PROJECTS:
        project = ROOT / "tests" / (name + ".csproj")
        tree = ET.parse(project)
        sources = list(project.parent.glob("*.cs"))
        sources += [(project.parent / item.attrib["Include"]).resolve() for item in tree.findall(".//Compile")]
        directory = output / project.stem
        directory.mkdir(exist_ok=True)
        executable = directory / "Check.dll"
        compile_sources(args.dotnet, compiler, references, sources, executable,
                        tree.findtext(".//DefineConstants", ""), environment)
        executable.with_suffix(".runtimeconfig.json").write_text(json.dumps({"runtimeOptions": {
            "tfm": tfm, "framework": {"name": "Microsoft.NETCore.App", "version": runtime_major + ".0.0"}}}))
        arguments = [str(ROOT / "calendars")] if project.stem == "ValidationCheck" else []
        if project.stem == "TwinCheck":
            arguments = ["--validation-search"]
        text = run([args.dotnet, str(executable), *arguments], environment)
        print(name + " " + text[:250], flush=True)
        report["checks"].append({"project": name, "result": text})
        if args.benchmark and project.stem == "MirroringCheck":
            report["local_reducer_benchmark"] = json.loads(run([args.dotnet, str(executable), "--benchmark"], environment))

    directory = output / "OvernightCheck"
    directory.mkdir(exist_ok=True)
    entry = directory / "Main.cs"
    entry.write_text("class Entry { static void Main() { System.Console.WriteLine(OvernightBiasOrbHostChecks.Run()); } }")
    common = [ROOT / "multicharts" / name for name in ["AQMultiAccountRouting.cs", "AQOrderMirrorCore.cs", "AQOrderMirrorAttribution.cs", "AQOrderMirrorPump.cs", "AQOrderMirrorJournal.cs", "AQOrderMirrorHistory.cs", "AQOrderMirrorBinary.cs", "AQOrderMirrorHost.cs"]]
    sources = common + [ROOT / "tests/multicharts_orb_validation/HostDoubles.cs",
                        ROOT / "tests/multicharts_account_routing/TradingDoubles.cs",
                        ROOT / "tests/multicharts_overnight_bias_orb/Program.cs",
                        ROOT / "multicharts/signals/overnight_bias_orb/OFB_OvernightBiasORB_Signal.cs", entry]
    executable = directory / "Check.dll"
    compile_sources(args.dotnet, compiler, references, sources, executable, "AQ_ROUTING_TEST", environment)
    executable.with_suffix(".runtimeconfig.json").write_text(json.dumps({"runtimeOptions": {
        "tfm": tfm, "framework": {"name": "Microsoft.NETCore.App", "version": runtime_major + ".0.0"}}}))
    text = run([args.dotnet, str(executable)], environment)
    report["checks"].append({"project": "OvernightCheck", "result": text})
    print(text, flush=True)

    if args.sdk_root:
        exported = args.sdk_root.resolve()
        windows_references = sorted((exported / "framework").glob("*.dll"))
        windows_references += [exported / "sdk" / name for name in VENDOR_REFERENCES]
        bundle = output / "AQMultiAccountRouting.cs"
        run([sys.executable, str(ROOT / "scripts/build_multicharts_router.py"), "--shared-runtime", "--output", str(bundle)], environment)
        runtime_manifest = json.loads(bundle.with_suffix(".manifest.json").read_text())["shared_runtime"]
        runtime = output / runtime_manifest["dll"]
        compile_sources(args.dotnet, compiler, windows_references, [output / runtime_manifest["source"]], runtime, "", environment, library=True)
        function = output / "AQRoutingFunction.dll"
        compile_sources(args.dotnet, compiler, windows_references + [runtime], [bundle], function, "", environment, library=True)
        study_references = windows_references + [runtime, function]
        compile_sources(args.dotnet, compiler, study_references, [ROOT / "multicharts/AQOrderMirrorMonitor.cs"],
                        output / "AQOrderMirrorMonitor.dll", "", environment, library=True)
        for signal in sorted((ROOT / "multicharts/signals").glob("*/*.cs")):
            compile_sources(args.dotnet, compiler, study_references, [signal], output / (signal.stem + ".dll"), "", environment, library=True)
        compile_sources(args.dotnet, compiler, study_references, [ROOT / "multicharts/AQMirrorAttributionProbe.cs"],
                        output / "AQMirrorAttributionProbe.dll", "", environment, library=True)
        probe = output / "AQMirrorQualificationProbe.cs"
        run([sys.executable, str(ROOT / "scripts/build_multicharts_router.py"), "--qualification-probe",
             "--output", str(probe)], environment)
        compile_sources(args.dotnet, compiler, windows_references, [probe],
                        output / "AQMirrorQualificationProbe.dll", "", environment, library=True)
        compile_sources(args.dotnet, compiler, windows_references, [ROOT / "multicharts/AQMirrorQualificationDriver.cs"],
                        output / "AQMirrorQualificationDriver.dll", "", environment, library=True)
        sdk_driver = output / "AQMirrorQualificationSdkDriver.cs"
        run([sys.executable, str(ROOT / "scripts/build_multicharts_router.py"), "--qualification-sdk-driver",
             "--output", str(sdk_driver)], environment)
        compile_sources(args.dotnet, compiler, windows_references, [sdk_driver],
                        output / "AQMirrorQualificationSdkDriver.dll", "", environment, library=True)
        isolated = output / "routing-qualification"
        isolated_bundle = isolated / "AQMirrorQualificationRouting.cs"
        paper_args = ["--qualification-phase-timing"] if args.qualification_phase_timing else []
        if args.qualification_withhold_target_instance is not None:
            paper_args += ["--qualification-withhold-target-instance", args.qualification_withhold_target_instance]
        run([sys.executable, str(ROOT / "scripts/build_multicharts_router.py"), "--qualification-router", "--shared-runtime",
             *paper_args, "--output", str(isolated_bundle)], environment)
        runtime_manifest = json.loads(isolated_bundle.with_suffix(".manifest.json").read_text())["shared_runtime"]
        isolated_runtime = isolated / runtime_manifest["dll"]
        compile_sources(args.dotnet, compiler, windows_references, [isolated / runtime_manifest["source"]], isolated_runtime, "", environment, library=True)
        isolated_function = isolated / "AQMirrorQualificationRouting.dll"
        compile_sources(args.dotnet, compiler, windows_references + [isolated_runtime], [isolated_bundle], isolated_function, "", environment, library=True)
        for signal in sorted(isolated.glob("AQQual_*.cs")) + [isolated / "AQMirrorQualificationRoutingSource.cs", isolated / "AQMirrorQualificationMonitor.cs"]:
            compile_sources(args.dotnet, compiler, windows_references + [isolated_runtime, isolated_function], [signal], signal.with_suffix(".dll"), "", environment, library=True)
        compile_sources(args.dotnet, compiler, study_references + [isolated_runtime, isolated_function],
                        sorted((ROOT / "multicharts/signals").glob("*/*.cs")) + sorted(isolated.glob("AQQual_*.cs")),
                        output / "CombinedSignalQualification.dll", "", environment, library=True)
        sources = [ROOT / "multicharts" / name for name in ["AQMultiAccountRouting.cs", "AQOrderMirrorCore.cs", "AQOrderMirrorPump.cs", "AQOrderMirrorJournal.cs", "AQOrderMirrorHistory.cs", "AQOrderMirrorBinary.cs", "AQOrderMirrorDispatch.cs", "AQOrderMirrorAttribution.cs", "AQOrderMirrorContracts.cs", "AQOrderMirrorSdk.cs", "AQOrderMirrorFeed.cs", "AQOrderMirrorHost.cs", "AQOrderMirrorSettings.cs"]]
        sources.extend(ROOT / "multicharts" / name for name in ("AQExecutionGuard.cs", "AQExecutionHost.cs"))
        sources.append(ROOT / "tests/multicharts_order_mirroring/SdkProgram.cs")
        compile_sources(args.dotnet, compiler, windows_references, sources, output / "SdkChecks.exe", "AQ_INSTALLED_SDK_TEST", environment)
        compile_sources(args.dotnet, compiler, windows_references,
                        [ROOT / "scripts/verify_multicharts_release_activation.cs"],
                        output / "ActivationChecks.exe", "", environment)
        # Repeat reducer/journal measurements on the installed host's CLR with
        # the same acknowledged synthetic mappings. This executable references
        # only framework assemblies and cannot instantiate the native SDK.
        load_sources = [ROOT / "multicharts" / name for name in [
            "AQOrderMirrorCore.cs", "AQOrderMirrorPump.cs", "AQOrderMirrorJournal.cs", "AQOrderMirrorHistory.cs",
            "AQOrderMirrorBinary.cs", "AQOrderMirrorDispatch.cs", "AQOrderMirrorAttribution.cs"]]
        load_sources.append(ROOT / "tests/multicharts_order_mirroring/Program.cs")
        load_sources.append(ROOT / "tests/multicharts_order_mirroring/ProcessRecovery.cs")
        load_sources.append(ROOT / "tests/multicharts_order_mirroring/QuantitySizing.cs")
        load_sources.append(ROOT / "tests/multicharts_order_mirroring/AuthoredReplacement.cs")
        load_sources.append(ROOT / "tests/multicharts_order_mirroring/SourceOcoReduction.cs")
        load_sources.append(ROOT / "tests/multicharts_order_mirroring/CancelledEpisode.cs")
        # Preserve the exact executable identity used by load and soak receipts
        # when a new package changes only chart bindings or the paper guards.
        compile_sources(args.dotnet, compiler, sorted((exported / "framework").glob("*.dll")),
                        load_sources, output / "CoreLoad.exe", "", environment, deterministic=True)
        compile_sources(args.dotnet, compiler, windows_references,
                        [ROOT / "multicharts/AQMirrorQualificationDriver.cs", ROOT / "multicharts/AQMirrorQualificationSdkDriver.cs",
                         ROOT / "multicharts/AQMirrorQualificationScope.cs", ROOT / "multicharts/AQMirrorQualificationPhases.cs",
                         ROOT / "tests/multicharts_qualification_driver/Program.cs"], output / "QualificationGuards.exe", "AQ_QUALIFICATION_TEST", environment)
        compile_sources(args.dotnet, compiler, windows_references,
                        [ROOT / "multicharts/AQOrderMirrorCore.cs", ROOT / "multicharts/AQOrderMirrorJournal.cs",
                         ROOT / "multicharts/AQOrderMirrorHistory.cs",
                         ROOT / "multicharts/AQOrderMirrorAttribution.cs", ROOT / "multicharts/AQOrderMirrorBinary.cs",
                         ROOT / "scripts/inspect_multicharts_router.cs"],
                        output / "InspectRouter.exe", "", environment)
        report["sdk_references_sha256"] = {str(path.relative_to(exported)): hashlib.sha256(path.read_bytes()).hexdigest() for path in windows_references}
        report["sdk_compilation"] = "Shared runtime DLLs, thin Function wrappers, all five signals, attribution probes, guarded qualification Signal, dedicated paper SDK transmitter and isolated source/monitor/five signal copies compiled as separate C# 5 assemblies"
        print(report["sdk_compilation"], flush=True)
    with zipfile.ZipFile(output / "reviewed-sources.zip.tmp", "w", zipfile.ZIP_DEFLATED) as snapshot:
        for path, digest in source_hashes.items():
            data = (ROOT / path).read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise RuntimeError("Source changed during verification; do not treat these artifacts as one verified package.")
            snapshot.writestr(path, data)
    (output / "reviewed-sources.zip.tmp").replace(output / "reviewed-sources.zip")
    report["artifact_sha256"] = {str(path.relative_to(output)): hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in sorted(output.rglob("*")) if path.suffix in {".dll", ".exe", ".cs", ".rsp"}}
    (output / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    print(output / "results.json")


if __name__ == "__main__":
    main()
