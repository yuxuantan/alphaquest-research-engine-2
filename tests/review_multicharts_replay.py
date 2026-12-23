"""Opt-in synthetic end-to-end benchmark using four normal strategy registrations."""
import json
import time
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from test_multicharts_replay_api import BASE, AUDITS, SIGNAL, api, create_app, fixture, example, source, workspace
from test_multicharts_market import publish, labels, audit_calendar
from test_multicharts_sync import combine


def test_benchmark(tmp_path, monkeypatch):
    fixture(tmp_path, monkeypatch, publish_data=False)
    windows = []
    for spec, days in zip(list(AUDITS.values())[:4], (100,30,70,210), strict=True):
        chart, model = example(spec)
        head = workspace(spec.signal, account="Primary").decode().split("InputHelper\\Input_NumContracts]")[0]
        head = head.rsplit("[", 1)[0].replace("Value = 'unique'", f"Value = '{spec.strategy_id}'")
        head = head.replace("CapacityId = '100'", f"CapacityId = '{days}'").replace(
            "ResolutionSizeId = '1'", f"ResolutionSizeId = '{chart.minutes}'")
        text = (tmp_path/"Test.wsp").read_text()
        body = text[text.index("[Wsp\\Window_0\\ChartManager\\Strategy\\SignalObject_0\\SignalHelper]"):]
        body = body.replace(SIGNAL, spec.signal).replace("Value = 'unique'", f"Value = '{spec.strategy_id}'")
        prefix = r"[Wsp\Window_0\ChartManager\Strategy"
        body = (body.split(prefix + r"\StrategyHelper\StrategyProperties]")[0] +
                prefix + "\\StrategyHelper\\StrategyProperties]\n" +
                "".join(f"\t{k} = '{v}'\n" for k,v in dict(model,InitCapital="100000").items()) +
                "".join(f"{prefix}\\SignalObject_0\\SignalHelper\\InputHelper\\Input_{k}]\n\tValue = '{v}'\n"
                        for k,v in chart.inputs.items()) + prefix + r"\SignalObject_0\SignalHelper\CustomInputHelperDT" +
                body.split(prefix + r"\SignalObject_0\SignalHelper\CustomInputHelperDT",1)[1])
        windows.append((head + body).encode())
    (tmp_path/"Test.wsp").write_bytes(combine(*windows))
    first = datetime.fromisoformat("2026-01-01T05:00Z")
    rows = "".join(f"{t:%m/%d/%Y,%H:%M},20000,20010,19990,{20000+t.minute%2},10,4,6\n"
                   for t in labels(audit_calendar("MNQZ6"), first, source().end + timedelta(hours=5)))
    publish(tmp_path, example(AUDITS[SIGNAL])[0].series, rows)
    manifest = tmp_path / "sources.json"
    config = json.loads(manifest.read_text())
    for spec in config["series"]:
        spec["days_back"] = "sessions"
    manifest.write_text(json.dumps(config))
    data = source()
    monkeypatch.setattr(api, "read_local", lambda *args: data)
    with TestClient(create_app(tmp_path/"demo.db")) as client:
        def run(**options):
            return client.post(BASE+"/capture", json=dict(generate=True, **options)).raise_for_status().json()
        run()
        versions = client.get(BASE+"/configuration").json()["versions"]
        assert len(versions) == 4
        for v in versions:
            client.post(BASE+"/confirm", json=dict(version=v["id"], revision=0,
                        eastern="2026-06-01T12:00")).raise_for_status()
        for mode in ("daily", "repeat", "custom"):
            args = {}
            if mode == "custom":
                data.start -= timedelta(days=6, hours=-5)
                data.end += timedelta(hours=5)
                data.captured += timedelta(hours=5)
                args = dict(period="custom", from_date="2026-12-01", through_date="2026-12-07")
            started = time.perf_counter()
            result = run(**args)
            elapsed = time.perf_counter()-started
            counts = {i["chart"]["strategy"]:i["replay"]["market"].get("minutes", i["issues"])
                      for i in result["performance"]["coverage"]}
            print(json.dumps(dict(window=mode, seconds=elapsed, minutes=counts)), flush=True)
            assert len(counts) == 4 and all(isinstance(n,int) for n in counts.values())
            for r in result["performance"]["coverage"]:
                assert r.get("source") == "AlphaQuest independent replay v1", r["issues"]
