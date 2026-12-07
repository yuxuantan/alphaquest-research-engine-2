"""Execute the generated paper callback wrapper under synchronous re-entry."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest


@pytest.mark.parametrize("phases", [False, True])
def test_nested_callbacks_preserve_each_invocations_decision(tmp_path, phases):
    dotnet = shutil.which("dotnet") or "/opt/homebrew/opt/dotnet@9/bin/dotnet"
    if not Path(dotnet).exists():
        pytest.skip("The callback instrumentation check requires a local .NET SDK")
    env = dict(os.environ, DOTNET_CLI_HOME=str(tmp_path), DOTNET_NOLOGO="1",
               DOTNET_CLI_TELEMETRY_OPTOUT="1")
    listed = subprocess.check_output([dotnet, "--list-sdks"], text=True, env=env, timeout=10).splitlines()
    version, location = listed[-1].split(" [", 1)
    sdk = Path(location.rstrip("]")) / version
    packs = sdk.parent.parent / "packs/Microsoft.NETCore.App.Ref"
    pack = max((p for p in packs.iterdir() if p.name.split(".")[0] == version.split(".")[0]),
               key=lambda p: tuple(int(v) for v in p.name.split(".")))
    tfm = "net" + version.split(".")[0] + ".0"
    references = sorted((pack / "ref" / tfm).glob("*.dll"))
    generator = Path(__file__).parents[1] / "scripts/build_multicharts_router.py"
    spec = importlib.util.spec_from_file_location("paper_callback_generator", generator)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    study = r"""
class Study : Host {
    public Env Environment = new Env(); public BarData Bars = new BarData();
    public Multi multiAccount = new Multi(); public Log Output = new Log();
    public string MultiAccountInstanceId = "fixture", MultiAccountFollowers = "";
    public bool Nest, NestedMeasured = true, ThrowInner, Decide = true;
    public int Depth;
    public void Run() { CalcBar(); }
    protected override void CalcBar()
    {
        if (Depth == 1) { if (ThrowInner) throw new Exception("nested"); return; }
        if (multiAccount.ServiceMirror(this, MultiAccountFollowers)) return;
        if (!Decide) return;
        using (var mirrorDecision = multiAccount.BeginMirrorDecision())
        {
            if (Nest) {
                Depth++; Environment.IsAutoTradingMode = NestedMeasured;
                try { CalcBar(); }
                finally { Environment.IsAutoTradingMode = true; Depth--; }
            }
            mirrorDecision.Complete();
        }
    }
        protected override void StopCalc()
        {
            base.StopCalc();
        }
}
"""
    wrapped = module.timed_paper_signal(study, phases=phases)
    source = r"""
using System; using System.Collections.Generic;
class InputAttribute : Attribute {}
enum CalculationReason { Default, Timer }
class Env { public bool IsAutoTradingMode = true, IsRealTimeCalc = true;
    public CalculationReason CalcReason = CalculationReason.Default; }
class BarData { public DateTime[] Time = { DateTime.UtcNow }; public int CurrentBar = 1, Status = 2; }
class Log { public void WriteLine(string text) {} }
class Host { protected virtual void CalcBar() {} protected virtual void StopCalc() {} }
class Decision : IDisposable { public void Complete() {} public void Dispose() {} }
class Multi {
    public AlphaQuest.Qualification.QualificationPhaseTiming PhaseTiming;
    public bool ServiceMirror(Study s, string followers) { return false; }
    public Decision BeginMirrorDecision() { return new Decision(); }
}
namespace AlphaQuest.Qualification {
 public class QualificationCallbackTiming {
    public static List<bool> Rows = new List<bool>();
    public void Add(long t, int b, int s, bool timer, long d, bool decision) { Rows.Add(decision); }
    public void Save(string d, string s, string i) {}
 }
 public class QualificationPhaseTiming {
    public enum Phase { Service, Strategy }
    public void Begin(long start) {} public void Mark(Phase p) {}
    public void Finish(long t, int b, int s, bool timer, long duration, bool decision) {}
    public void Save(string d, string s, string i) {}
 }
}
class Program {
 static void Check(params bool[] expected) {
    var rows = AlphaQuest.Qualification.QualificationCallbackTiming.Rows;
    if (rows.Count != expected.Length) throw new Exception("callback count");
    for (int i=0; i<rows.Count; i++) if(rows[i] != expected[i]) throw new Exception("decision membership");
    rows.Clear();
 }
 static int Main() {
    try { RunChecks(); return 0; }
    catch (Exception error) { Console.Error.WriteLine(error.Message); return 1; }
 }
 static void RunChecks() {
    var s = new Study(); s.QualificationMeasureCallbacks = true;
    s.Nest = true; s.Run(); Check(false, true);
    s.NestedMeasured = false; s.Run(); Check(true);
    s.NestedMeasured = true; s.ThrowInner = true;
    try { s.Run(); throw new Exception("expected nested failure"); }
    catch (Exception error) { if(error.Message != "nested") throw; }
    Check(false, true);
    s.ThrowInner = false; s.Nest = false; s.Decide = false; s.Run(); Check(false);
    s.Decide = true; s.Run(); Check(true);
    s.QualificationMeasureCallbacks = false; s.Run(); Check();
    Console.WriteLine("nested, excluded, exceptional and subsequent callbacks verified");
 }
}
""" + wrapped
    cs = tmp_path / "Callback.cs"
    cs.write_text(source)
    output = tmp_path / "Callback.dll"
    compiled = subprocess.run([dotnet, str(sdk / "Roslyn/bincore/csc.dll"), "-nologo", "-langversion:5",
                               "-target:exe", "-nostdlib", "-out:" + str(output),
                               *("-r:" + str(p) for p in references), str(cs)],
                              capture_output=True, text=True, env=env, timeout=30)
    assert compiled.returncode == 0, compiled.stdout + compiled.stderr
    output.with_suffix(".runtimeconfig.json").write_text(json.dumps({"runtimeOptions": {
        "tfm": tfm, "framework": {"name": "Microsoft.NETCore.App", "version": tfm[3:] + ".0"}}}))
    result = subprocess.run([dotnet, str(output)], capture_output=True, text=True, env=env, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "subsequent callbacks verified" in result.stdout
