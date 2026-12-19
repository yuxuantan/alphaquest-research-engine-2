import hashlib
import os
from pathlib import Path
import subprocess

import pytest

from alphaquest.multicharts_workspace import discover
from alphaquest.multicharts_workbook import STRATEGIES
from test_multicharts_workspace import workspace


def audit_item(signal="OFB_RelStrength_Signal"):
    return discover(workspace(signal, "Primary"), "Live")[0][0]


@pytest.mark.parametrize("signal", sorted(STRATEGIES))
def test_isolated_rolling_copy(signal):
    item = audit_item(signal)
    raw = item.audit_copy()
    assert raw.count(b"IdName = '") == 2 and b"SignalObjectCount = '2'" in raw
    assert b"s_AQExpectedTrades" in raw and raw.count(item.chart.fingerprint.encode()) == 2
    assert b"RangeName = 'BACK'" in raw and b"ATOn = 'False'" in raw and b"NeedActivateAT = 'False'" in raw
    assert b"MCBroker" not in raw and b"Paper|B" not in raw and b"Primary" not in raw
    before = item.template
    item.template = before.replace("ATOn = 'False'", "ATOn = 'True'")
    with pytest.raises(ValueError):
        item.audit_copy()
    item.template = before.replace("Input_MultiAccountOrderMirroring]\n\tValue = 'False'",
                                   "Input_MultiAccountOrderMirroring]\n\tValue = 'True'")
    with pytest.raises(ValueError):
        item.audit_copy()
    changed = workspace(signal, "Primary").replace(b"CapacityId = '100'", b"CapacityId = '99'")
    assert discover(changed, "Live")[0][0].chart.fingerprint != item.chart.fingerprint


@pytest.mark.skipif(os.name != "nt", reason="Windows .NET Framework compiler")
def test_signal_rebuild_and_isolation(tmp_path):
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    program = tmp_path / "Check.exe"
    study = Path("multicharts/AQExpectedTrades.cs").read_text()
    start = study.index("System.Environment.GetFolderPath")
    stop = study.index(', "AlphaQuest"', start)
    (tmp_path / "Study.cs").write_text(study[:start] + "System.Environment.CurrentDirectory" + study[stop:])
    subprocess.run([str(compiler), "/nologo", f"/out:{program}", str(tmp_path / "Study.cs"),
                    str(Path("tests/multicharts_positions/Check.cs").resolve())], check=True)
    key = audit_item().chart.fingerprint
    subprocess.run([str(program), key], cwd=tmp_path, check=True)
    output = tmp_path / "AlphaQuest" / "ExpectedTrades" / (key + ".aqtrades")
    assert output.read_text().endswith("End\t1\n")
    initial = hashlib.sha256(output.read_bytes()).digest()
    subprocess.run([str(program), key], cwd=tmp_path, check=True)
    assert hashlib.sha256(output.read_bytes()).digest() == initial
    subprocess.run([str(program), key, "AT"], cwd=tmp_path, check=True)
    assert output.read_text().startswith("Error\t")

