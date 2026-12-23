"""All files, orders, histories and installed identities here are synthetic."""
from datetime import datetime
import json
from pathlib import Path

from fastapi.testclient import TestClient

from alphaquest import multicharts_audit_api as api, multicharts_export as desktop
from alphaquest.app import create_app
from alphaquest.datasets import COLUMNS
from alphaquest.multicharts_market import audit_calendar, digest, labels
from alphaquest.multicharts_context import DesktopHistory, ControllerSession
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


def linked(*args):
    def obs(t):
        return dict(at="2026-12-07T"+t+"Z", file="synthetic", line=1, sha256="a"*64)
    return DesktopHistory(sessions=[ControllerSession(controller="fixture", contract="MNQZ6",
        minutes=1, start=obs("12:00"), last=obs("18:00"), order_id=17, book=0)])


def bind(root, info):
    """Independent, hand-written analytical legs. Never authorize real charts."""
    chart = info["chart"]
    from test_multicharts_positions import history
    qty = chart["inputs"]["NumContracts"]
    text = history(chart["fingerprint"]).replace("2026-11-20", "2026-11-25").replace(
        "2026-12-08T16:00", "2026-12-07T18:00")
    text = text[:text.index("Entry\t")].replace("Input\tNumContracts\t2\n", "")
    text += "".join(f"Input\t{k}\t{v}\n" for k,v in chart["inputs"].items() if not k.startswith("Multi"))
    text += (f"Entry\t2026-12-07T09:01:00\tBuy\tRS.L\t{qty}\t20100\t301\tMarket\n"
             f"Exit\t2026-12-07T09:01:00\tSell\tProfit Target\t{qty}\t20120\t301\tLimit\nEnd\t1\n")
    name = "synthetic.aqtrades"
    (root/name).write_bytes(text.encode())
    manifest = json.loads((root/"sources.json").read_text())
    manifest["references"] = [dict(file=name, signal=SIGNAL, reference_key=chart["fingerprint"],
        scope_sha256=info["replay"]["identity"]["sha256"], market_sha256=info["replay"]["market"]["sha256"],
        reference_sha256=digest(text.encode()), data_review="SYNTHETIC", session_review="SYNTHETIC",
        execution_review="SYNTHETIC", source_review="SYNTHETIC")]
    (root/"sources.json").write_text(json.dumps(manifest))


def test_reconcile_and_disqualify(tmp_path, monkeypatch):
    key = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(api, "desktop_history", linked)
    with TestClient(create_app(tmp_path/"test.db")) as client:
        def compare(data):
            monkeypatch.setattr(api, "read_local", lambda: data)
            return client.post(BASE+"/capture", json=dict(generate=True, confirmed_hash=key,
                effective="2026-11-01T12:00Z")).json()["performance"]
        first = compare(capture())
        assert {r["finding"] for r in first["rows"]} == {"Replay unqualified"}
        bind(tmp_path, first["coverage"][0])
        success = compare(capture())
        assert success["complete"] and success["totals"] == {"Matched":2}, success["coverage"][0]["issues"]
        assert compare(capture(1))["rows"][0]["finding"] == "Wrong quantity"
        assert compare(source())["rows"][0]["finding"] == "Missing execution"
        wrong = capture()
        wrong.rows[0].symbol = "MNQH7"
        assert compare(wrong)["rows"][0]["finding"] == "Wrong contract"
        (tmp_path/"MNQZ6.csv").write_bytes((tmp_path/"MNQZ6.csv").read_bytes().replace(
            b",20010,", b",20011,", 1))
        assert compare(capture())["coverage"][0]["replay"]["state"] == "provisional"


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
        cache = client.app.state.store._audit_replays
        assert len(cache) == 1
        cache[next(iter(cache))] = ("wrong", b"{}")
        retry = client.post(BASE+"/capture", json=dict(generate=True,recalculate=report["id"])).json()
        assert retry["comparison"]["previous"] == report["id"]
        assert retry["comparison"]["before"] == retry["comparison"]["after"]
        assert retry["id"] != report["id"] and retry["performance"]["expected"] == 2
        assert client.post(BASE+"/import", json=saved["evidence"]).status_code == 422
        (tmp_path/"MNQZ6.csv").write_text("bad")
        updated = client.post(BASE+"/capture", json=dict(generate=True,recalculate=report["id"])).json()
        assert updated["performance"]["coverage"][0]["replay"]["state"] == "insufficient market data"
        assert updated["comparison"]["before"] != updated["comparison"]["after"]
        assert client.get(download).json() == saved
        assert client.get(BASE+"/"+updated["id"]+"?download=true").json()["evidence"]["capture"] == saved["evidence"]["capture"]
        monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", "")
        missing = client.post(BASE+"/capture", json=dict(generate=True,recalculate=report["id"])).json()
        assert missing["comparison"]["previous"] == report["id"]
        assert not missing["comparison"]["after"]["versions"]
        assert missing["id"] != report["id"]
