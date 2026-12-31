"""Offline checks for the single-account v7 study. No editor, charts or accounts."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from alphaquest.multicharts_alert_contract import inspect_signal
from scripts.build_event_stack_v7 import BASE, SIGNAL, build


def test_v7_strategy_and_routing(tmp_path):
    text = build()
    strategy = text.split("// Supplement for the installed v7 Function.")[0]
    source = BASE / SIGNAL
    path = tmp_path / SIGNAL
    path.write_text(strategy)
    assert inspect_signal(path) == inspect_signal(source)
    assert strategy.split("private void Manage(", 1)[1].strip() == source.read_text().split("private void Manage(", 1)[1].strip()
    assert "ObserveBreakoutLevels(candidate ? level : double.NaN" in strategy
    assert "installed.ServiceMirror(owner" in text
    assert "installed.MirrorSend(order, price, qty)" in text
    assert "installed.MirrorSend(order, qty)" in text
    assert "installed.RecordNativeExitOnClose()" in text
    assert "review.GetValue(observer.Feed, null)" in text
    assert "guard.Reconcile(" in text and "guard.Entries(" in text
    assert "FollowerSelection.TryRead(signal.PersistData, out saved)" in text
    assert "owner.AuditEnd(complete)" in text
    assert "installed.OpenPicker(" not in text
    assert ".Send(" not in text and "OrderCreator." not in text


@pytest.mark.skipif(os.name != "nt", reason="Windows Framework and installed v7 router")
def test_v7_assembly_and_rebound_guard(tmp_path):
    root = Path(os.environ["ProgramData"])
    router = root / "AlphaQuest/MirroringDeployment/v7-27c1c6c8e0dc/runtime/AQOrderMirrorRuntime_27c1c6c8e0dc.dll"
    wrapper = root / "TS Support/MultiCharts .NET64/StudyServer/Techniques/CS/AQMultiAccountRouting.Function.CS"
    sdk = Path(os.environ["ProgramFiles"]) / "TS Support/MultiCharts .NET64"
    if not router.is_file() or not wrapper.is_file() or not sdk.is_dir():
        pytest.skip("Local MultiCharts v7 installation absent")
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    source = tmp_path / SIGNAL
    source.write_text(build())
    program = tmp_path / "CheckV7.cs"
    program.write_text("""
using System;
using AlphaQuest.Mirroring;
using PowerLanguage.Function.EventStackV7;
using ATCenterProxy.interop;

class CheckV7 {
    static void Main() {
        var now = new DateTime(2026,12,15,23,15,0,DateTimeKind.Utc);
        var bar = now.AddHours(-6);
        var asset = new MTPA_MCSymbolInfo2 { SymbolName="ABC", SymbolRoot="ABC", SymbolExchange="TEST",
            SymbolCategory=MTPA_MCSymbolCategories.eMTPA_MCSC_STOCK, BigPointValue=1, MinMove=1, PriceScale=.01 };
        var id = ExactMapping.PrimaryIdentity(asset, bar);
        if(id.Tick!=.01 || id.PointValue!=1 || !ExactMapping.ExactInstrument(asset,asset))
            throw new Exception("Instrument metadata");
        var mismatch=asset;
        mismatch.BigPointValue=100;
        if(ExactMapping.ExactInstrument(mismatch,asset)) throw new Exception("Point value mismatch");
        mismatch=asset;
        mismatch.SymbolCategory=MTPA_MCSymbolCategories.eMTPA_MCSC_FUTURE;
        try { ExactMapping.PrimaryIdentity(mismatch,bar); throw new Exception("Futures bypass"); }
        catch(InvalidOperationException) {}
        mismatch.SymbolCategory=MTPA_MCSymbolCategories.eMTPA_MCSC_STOCKOPTION;
        mismatch.SymbolExpiry=bar.AddDays(-1);
        try { ExactMapping.PrimaryIdentity(mismatch,bar); throw new Exception("Expired option"); }
        catch(InvalidOperationException) {}
        var quote = new MirrorQuote { AtUtc=now, BidTicks=4000, AskTicks=4001 };
        foreach (double prior in new[] { double.NaN, 1001.0 }) {
            var g = new ExecutionGuard(new ExecutionBook(), "one");
            g.Reconcile(now,0,0,0,0);
            if(g.Entries(now,bar,bar,1,false,quote,.25,1000,16)) throw new Exception("Activation");
            g.ObserveSwings(prior,double.NaN,false);
            g.Reconcile(now,0,0,0,0);
            if(!g.Entries(now,bar,bar,2,false,quote,.25,1000,16)) throw new Exception("Entry");
            g.ObserveSwings(1001,double.NaN,false);
            if(g.Breakout(now,true,1001)!=double.IsNaN(prior)) throw new Exception("Rebound gate");
            if(g.Breakout(now,true,1000.25)) throw new Exception("Crossed stop");
            if(g.Breakout(now.AddSeconds(3),true,1002)) throw new Exception("Stale quote");
        }
    }
}""")
    refs = ["/r:" + str(p) for p in sdk.glob("*.dll")
            if p.name.startswith("PL") or "interop" in p.name.lower()]
    app = tmp_path / "CheckV7.exe"
    shutil.copyfile(router, tmp_path / router.name)
    shutil.copyfile(sdk / "ATCenterProxy.interop.dll", tmp_path / "ATCenterProxy.interop.dll")
    subprocess.run([compiler, "/nologo", "/platform:x64", "/r:System.Runtime.Serialization.dll",
                    *refs, "/r:" + str(router), "/out:" + str(app), source, wrapper, program],
                   check=True, cwd=tmp_path, timeout=30)
    subprocess.run([app], cwd=tmp_path, check=True, timeout=10)
