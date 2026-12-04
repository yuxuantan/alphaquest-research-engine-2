"""Check shared coordinator ownership across separately compiled study assemblies."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from check_multicharts_mirroring import compile_sources, version_key
from build_multicharts_router import ROOT


SIGNAL = '''using PowerLanguage;
using PowerLanguage.Strategy;
using PowerLanguage.Function;
namespace CONSUMER
{
    public sealed class Signal : SignalObject
    {
        public AQMultiAccountRouting Router;
        private IOrderMarket entry;
        public bool MultiAccountMirrorPreview { get { return true; } }
        public string MultiAccountFollowers { get { return "Paper|Follower"; } }
        public Signal() : base(null)
        {
            Profile = "Paper"; Account = "ACCOUNT"; Bars.Info.Name = "MNQ";
            Environment.IsAutoTradingMode = Environment.IsRealTimeCalc = true;
            Environment.CalcReason = CalculationReason.Default;
        }
        protected override void Create()
        { Router = new AQMultiAccountRouting(this); entry = Router.MirrorMarketNextBar(Contracts.UserSpecified, "Entry", EOrderAction.Buy); }
        protected override void StartCalc() { }
        protected override void CalcBar()
        {
            Router.ServiceMirror(this, MultiAccountFollowers);
            using (var frame = Router.BeginMirrorDecision()) { Router.MirrorSend(entry, QUANTITY); frame.Complete(); }
        }
    }
}
'''

HARNESS = '''using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using AlphaQuest.Mirroring;
using PowerLanguage.Strategy;
using PowerLanguage.TradeManager;
using PowerLanguage.Function;
class Harness
{
    static object Router(SignalObject source) { return source.GetType().GetField("Router").GetValue(source); }
    static SignalObject Create(string path, string name, TestBroker broker, string identity = null)
    {
        var source = (SignalObject)Assembly.LoadFrom(path).CreateInstance(name + ".Signal");
        source.TradeManager = broker; source.PersistData = identity;
        source.Initialize(); source.Calculate(); return source;
    }
    static void Require(bool value, string text) { if (!value) throw new Exception(text); }
    static void Release(SignalObject source)
    { typeof(AQRoutingRuntime).GetMethod("ReleaseMirror", BindingFlags.Instance|BindingFlags.NonPublic).Invoke(Router(source), null); }
    static void Main(string[] args)
    {
        var registry = typeof(AQRoutingRuntime).Assembly.GetType("PowerLanguage.Function.MirrorHostRegistration");
        registry.GetField("TestStateDirectory", BindingFlags.Static|BindingFlags.NonPublic).SetValue(null, args[3]);
        var broker = new TestBroker(); broker.AddProfile("Paper", "LeadA", "LeadB", "Follower");
        SignalObject a = null, b = null, updated = null;
        try
        {
            a = Create(args[0], "ConsumerA", broker); b = Create(args[1], "ConsumerB", broker);
            var instances = (IDictionary)registry.GetField("Instances", BindingFlags.Static|BindingFlags.NonPublic).GetValue(null);
            var field = registry.GetField("engine", BindingFlags.Static|BindingFlags.NonPublic);
            var engine = (MirrorEngine)field.GetValue(null);
            Require(instances.Count == 2 && engine.Routes.Count() == 2, "Both study assemblies must publish to one coordinator and journal");
            Require(Router(a).GetType().Assembly != Router(b).GetType().Assembly &&
                Router(a).GetType().BaseType.Assembly == Router(b).GetType().BaseType.Assembly,
                "Separate compiled Function wrappers must inherit the same runtime assembly");
            string identity = a.PersistData; Release(a); a = null;
            updated = Create(args[2], "ConsumerA", broker, identity);
            Require(ReferenceEquals(engine, field.GetValue(null)) && instances.Count == 2,
                "Replacing one study assembly must preserve its peer and the coordinator instance");
            string aId = updated.PersistData.Split('\\n')[1], bId = b.PersistData.Split('\\n')[1];
            Require(engine.Routes.Single(route => route.Instance == aId).Tickets.Values.Single().Desired.Quantity == 2 &&
                engine.Routes.Single(route => route.Instance == bId).Tickets.Values.Single().Desired.Quantity == 1,
                "The updated study must change only its own authored order");
            Require(broker.EventPumps == 0 && broker.Placed.Count == 0, "This fixture must stay within authored-frame processing");
            Console.WriteLine("Shared runtime passed across two study assemblies and an independently recompiled replacement. Both source registrations share one journal; peer order preserved. Host doubles only.");
        }
        finally { if (a != null) Release(a); if (b != null) Release(b); if (updated != null) Release(updated); }
    }
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dotnet", default=shutil.which("dotnet") or "/opt/homebrew/opt/dotnet@9/bin/dotnet")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    environment = os.environ.copy()
    rows = subprocess.check_output([args.dotnet, "--list-sdks"], text=True).splitlines()
    sdks = [Path(row.split("[", 1)[1].rstrip("]")) / row.split()[0] for row in rows if "[" in row]
    sdk = max(sdks, key=version_key)
    reference_version = max((sdk.parent.parent / "packs/Microsoft.NETCore.App.Ref").iterdir(), key=version_key)
    framework = max((reference_version / "ref").iterdir(), key=lambda path: path.name)
    references = sorted(framework.glob("*.dll"))
    compiler = sdk / "Roslyn/bincore/csc.dll"
    wrapper = output / "AQMultiAccountRouting.cs"
    subprocess.run([sys.executable, str(ROOT / "scripts/build_multicharts_router.py"), "--shared-runtime", "--output", str(wrapper)], check=True)
    manifest = json.loads(wrapper.with_suffix(".manifest.json").read_text())["shared_runtime"]
    runtime = output / ("Fixture" + manifest["dll"])
    sources = [output / manifest["source"], ROOT / "tests/multicharts_orb_validation/HostDoubles.cs", ROOT / "tests/multicharts_account_routing/TradingDoubles.cs"]
    compile_sources(args.dotnet, compiler, references, sources, runtime, "AQ_ROUTING_TEST", environment, library=True)
    consumers = []
    for name, account, quantity, assembly in [("ConsumerA", "LeadA", 1, "CallerA"), ("ConsumerB", "LeadB", 1, "CallerB"), ("ConsumerA", "LeadA", 2, "CallerAUpdated")]:
        source = output / (assembly + ".cs")
        source.write_text(SIGNAL.replace("CONSUMER", name).replace("ACCOUNT", account).replace("QUANTITY", str(quantity)))
        library = output / (assembly + ".dll")
        compile_sources(args.dotnet, compiler, references + [runtime], [wrapper, source], library, "", environment, library=True)
        consumers.append(library)
    source = output / "Harness.cs"
    source.write_text(HARNESS)
    executable = output / "Harness.dll"
    compile_sources(args.dotnet, compiler, references + [runtime], [source], executable, "", environment)
    executable.with_suffix(".runtimeconfig.json").write_text(json.dumps({"runtimeOptions": {"tfm": framework.name, "framework": {"name": "Microsoft.NETCore.App", "version": sdk.name.split(".")[0] + ".0.0"}}}))
    result = subprocess.run([args.dotnet, str(executable)] + [str(path) for path in consumers] + [str(output / "state")], capture_output=True, text=True)
    (output / "result.txt").write_text(result.stdout + result.stderr)
    print(result.stdout + result.stderr)
    if result.returncode:
        raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
