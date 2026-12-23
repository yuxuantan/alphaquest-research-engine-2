"""All files, orders, histories and installed identities here are synthetic."""
from datetime import datetime
import json
from pathlib import Path

from fastapi.testclient import TestClient

from alphaquest import multicharts_audit_api as api, multicharts_export as desktop
from alphaquest.app import create_app
from alphaquest.datasets import COLUMNS
from alphaquest.multicharts_market import audit_calendar, digest, labels
from alphaquest.multicharts_parameters import AUDITS, history_start, settings
from alphaquest.session_calendar import CT
from test_multicharts_market import publish
from test_multicharts_parameters import example
from test_multicharts_reports import actual, source
from test_multicharts_workspace import workspace

BASE = "/api/multicharts-audits"
SIGNAL = "OFB_RelStrength_Signal"


def fixture(root, monkeypatch, qty=2, publish_data=True):
    path = root/"Test.wsp"
    monkeypatch.setenv("LOCALAPPDATA", str(root))
    monkeypatch.setenv("PROGRAMDATA", str(root))
    monkeypatch.setenv("ALPHAQUEST_MC_REPLAY_DIR", str(root))
    monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", str(path))
    installed = root / "TS Support/MultiCharts .NET64/StudyServer/Techniques/CS"
    installed.mkdir(parents=True, exist_ok=True)
    for name in (SIGNAL+".Strategy.CS", "AQMultiAccountRouting.Function.CS"):
        (installed/name).write_text("synthetic")
    c, model = example(AUDITS[SIGNAL])
    c.inputs.update(BetaDays="5", AtrDays="5", NumContracts=str(qty))
    text = workspace(account="Primary").decode().replace("CapacityId = '100'", "CapacityId = '13'")
    text = text.replace("Input_MultiAccountOrderMirroring]\n\tValue = 'True'", "Input_MultiAccountOrderMirroring]\n\tValue = 'False'")
    prefix = r"Wsp\Window_0\ChartManager\Strategy"
    text = text.split("[" + prefix + r"\SignalObject_0\SignalHelper\InputHelper\Input_NumContracts]")[0] + (
        "[" + prefix + r"\SignalObject_0\SignalHelper" + "]\n\tIOGEnabled = '0'\n\n" +
        "[" + prefix + r"\StrategyHelper\StrategyProperties" + "]\n" +
        "".join(f"\t{k} = '{v}'\n" for k,v in dict(model,InitCapital="100000").items()) + "\n" +
        "".join(f"[{prefix}\\SignalObject_0\\SignalHelper\\InputHelper\\Input_{k}]\n\tValue = '{v}'\n\n"
                for k,v in c.inputs.items()) +
        "[" + prefix + r"\SignalObject_0\SignalHelper\CustomInputHelperDT" +
        text.split("[" + prefix + r"\SignalObject_0\SignalHelper\CustomInputHelperDT",1)[1])
    path.write_bytes(text.encode())
    key, _, items, issues = desktop.snapshot(path)
    assert not issues
    if publish_data:
        end = source().end
        start = history_start(settings(items[0].template)[1], 2, end)
        first, second = [], []
        for at in labels(audit_calendar(c.symbol), start, end):
            local = at.astimezone(CT)
            slot = local.hour*60 + local.minute - 510
            price = 20000 + (0,1,0,-1)[slot % 4]
            es = 5000 + (.25 if slot % 2 else 0)
            high, low = 20010, 19990
            if local.day == 7 and slot >= 30:
                price, high, low = 20100, 20101, 20099
                if slot == 31:
                    high, low = 20130, 20069
            first.append(f"{at:%m/%d/%Y,%H:%M},{price},{high},{low},{price},1,1,0\n")
            second.append(f"{at:%m/%d/%Y,%H:%M},{es},{es},{es},{es},1,1,0\n")
        publish(root, c.series, "".join(first))
        (root/"MESZ6.csv").write_text(",".join(COLUMNS) + "\n" + "".join(second))
    return key


def capture(qty=2):
    return source(actual(price=20100, quantity=qty, filled=qty, generated="2026-12-07T15:00Z",
                         final="2026-12-07T15:00:01Z"),
                  actual(id=18, name="Profit Target", side="Sell", role="Exit", price=20120,
                         quantity=qty, filled=qty, kind="Limit", limit=20120,
                         generated="2026-12-07T15:00:02Z", final="2026-12-07T15:00:30Z"))


def test_real_adapter_and_reopen(tmp_path, monkeypatch):
    key = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(api, "read_local", lambda: capture())
    with TestClient(create_app(tmp_path/"test.db")) as client:
        options = dict(generate=True, confirmed_hash=key, effective="2026-11-01T12:00Z")
        report = client.post(BASE+"/capture", json=options).json()
        result = report["performance"]
        info, = result["coverage"]
        assert info["replay"]["state"] == "unqualified strategy", info["issues"]
        assert result["expected"] == 2 and not result["complete"]
        download = BASE+"/"+report["id"]+"?download=true"
        saved = client.get(download).json()
        assert saved["evidence"]["performance"]["books"][0]["replay"]["market"]["snapshots"]
        assert client.post(BASE+"/import", json=saved["evidence"]).status_code == 422
        (tmp_path/"MNQZ6.csv").write_text("bad")
        updated = client.post(BASE+"/capture", json=dict(generate=True,recalculate=report["id"])).json()
        assert updated["performance"]["coverage"][0]["replay"]["state"] == "insufficient market data"
        assert client.get(download).json() == saved
        assert client.get(BASE+"/"+updated["id"]+"?download=true").json()["evidence"]["capture"] == saved["evidence"]["capture"]
