"""Isolated synthetic publications only. Never invoke a Windows scheduled task."""
import json
import os
import subprocess
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from alphaquest import multicharts_quotemanager as qm
from alphaquest.app import create_app
from alphaquest.multicharts_market import Archive, audit_calendar, digest
from alphaquest.multicharts_parameters import AUDITS, history_start, translate
from alphaquest.multicharts_replay import completed_candles, simulate
from alphaquest.session_calendar import load_calendar
from test_multicharts_parameters import example
from test_multicharts_replay_api import BASE, api, capture, desktop, fixture, linked
from test_noise import DAY, history, row


@pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell task wrapper")
@pytest.mark.parametrize("case,reason,stopped", [
    ("busy", "already queued or running", False),
    ("own", "Requested stop of this export only", True),
    ("other", "Check Task Scheduler", False),
    ("multiple", "Check Task Scheduler", False),
    ("shared", "Check Task Scheduler", False),
    ("finished", "Completed", False),
])
def test_export_timeout_is_instance_scoped(tmp_path, case, reason, stopped):
    # Replace the COM connection entirely. Even a broken test cannot dispatch a real task.
    fake = r"""
    $case = $env:AQ_TEST_CASE
    $action = @{Type=0;Path='C:\Program Files\TS Support\MultiCharts .NET64\qmExportASCII.exe';
                Arguments='ASCIIExportSchedule0'}
    $actions = [pscustomobject]@{Count=1}
    $actions | Add-Member ScriptMethod Item { $action }
    $definition = @{Actions=$actions;Principal=@{UserId=$env:USERNAME;LogonType=3};
                    Settings=@{AllowDemandStart=$true;MultipleInstances=1}}
    if ($case -eq 'shared') { $definition.Settings.MultipleInstances=2 }
    $instance = [pscustomobject]@{InstanceGuid='ours'}
    $instance | Add-Member ScriptMethod Stop { [Console]::WriteLine('STOP') }
    $runs = [pscustomobject]@{Count=1}
    if ($case -eq 'multiple') { $runs.Count=2 }
    $runs | Add-Member ScriptMethod Item {
        if ($case -eq 'other') { return @{InstanceGuid='later'} }
        return $instance
    }
    $job = [pscustomobject]@{State=3;Definition=$definition;LastRunTime=1;LastTaskResult=0}
    if ($case -eq 'busy') { $job.State=4 }
    $job | Add-Member ScriptMethod GetInstances { $runs }
    $job | Add-Member ScriptMethod Run {
        [Console]::WriteLine('RUN')
        $this.LastRunTime=2
        if ($case -ne 'finished') { $this.State=4 }
        return $instance
    }
    $service = [pscustomobject]@{}
    $service | Add-Member ScriptMethod Connect {}
    $service | Add-Member ScriptMethod GetFolder { $this }
    $service | Add-Member ScriptMethod GetTask { $job }
    function Get-FileHash { @{Hash=$ExporterHash} }
    """
    source = qm.SCRIPT.read_text().replace("$service = New-Object -ComObject Schedule.Service", fake)
    assert "Schedule.Service" not in source and fake in source
    script = tmp_path / "wrapper.ps1"
    script.write_text(source.replace("[Diagnostics.Stopwatch]::StartNew()", "@{Elapsed=@{TotalSeconds=91}}"))
    completed = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(script),
         "-ExporterHash", "a"*64, "-SettingsHash", "a"*64],
        env=dict(os.environ, AQ_TEST_CASE=case), capture_output=True, text=True, timeout=10)
    assert completed.returncode == (0 if case == "finished" else 1)
    assert reason in completed.stdout + completed.stderr
    assert ("RUN" in completed.stdout) == (case != "busy")
    assert ("STOP" in completed.stdout) == stopped


def test_settings_pin_excludes_only_instrument_clocks():
    def settings(second):
        records = bytearray(b"\x06Fields\x0eLastTimeExport")
        for i, symbol in enumerate((b"MNQZ6", b"MESZ6")):
            records += b"\x06....\x05" + symbol + b"\x06....\x07Rithmic\x06....\x03CME"
            records += (b"\x01........" if i else
                        b"\x05....\x28ASCIIExportSchedulerLib.tagTSCATEGORIES_\x01\0\0\0\x07value__\0\x08....")
            records += bytes(4) + (512).to_bytes(8, "little")
            ticks = (1 << 62) + 621355968000000000 + (second + i) * 10**7
            records += ticks.to_bytes(8, "little")
        return bytes(records)

    before, previous = qm.settings_snapshot(settings(100))
    after, current = qm.settings_snapshot(settings(200))
    assert before == after and previous != current
    assert current == {"MNQZ6": 200 * 10**9, "MESZ6": 201 * 10**9}
    assert qm.settings_snapshot(settings(200).replace(b"MNQZ6", b"MNQH7"))[0] != after
    assert qm.settings_snapshot(b"changed" + settings(200))[0] != after
    with pytest.raises(ValueError):
        qm.settings_snapshot(settings(200).replace(b"Rithmic", b"Unknown"))


def test_task_clock_validation(monkeypatch):
    """No scheduled task runs here. Verify the dispatch and post-run checks separately."""
    monkeypatch.setattr(qm, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(qm, "subprocess", SimpleNamespace(
        run=lambda args, **kw: SimpleNamespace(returncode=0, stdout=b"Ready" if "-CheckOnly" in args else b"Completed"),
        DEVNULL=-1, CREATE_NO_WINDOW=0))
    binding = dict(exporter_sha256="a"*64)
    symbols = ["MNQZ6", "MESZ6"]

    def attempt(updated, check_only=False):
        times = iter([100, 200])
        monkeypatch.setattr(qm, "time", SimpleNamespace(time_ns=lambda: next(times)))
        versions = iter([("old", dict.fromkeys(symbols, 20)), ("new", updated)])
        monkeypatch.setattr(qm, "_settings", lambda b: next(versions))
        return qm._run(binding, symbols, check_only=check_only)

    assert attempt({}, True) == dict.fromkeys(symbols, 20)
    valid = {"MNQZ6": 110, "MESZ6": 170}
    assert attempt(valid) == valid
    for invalid in (20, 95, 220):
        with pytest.raises(ValueError, match="did not update"):
            attempt(dict(valid, MESZ6=invalid))


def binding(root, monkeypatch):
    fixture(root, monkeypatch)
    path = root / "Test.wsp"
    path.write_bytes(path.read_bytes().replace(b"DataFeed = 'feed'", b"DataFeed = 'Rithmic'"))
    manifest = root / "sources.json"
    config = json.loads(manifest.read_text())
    folder = root / "inbox"
    folder.mkdir()
    config["quotemanager"] = dict(inbox=str(folder), exporter_sha256="a"*64, settings_sha256="b"*64)
    payloads = {}
    for spec in config["series"]:
        rows = (root / spec.pop("file")).read_text().splitlines()[1:]
        spec.update(provider="Rithmic", quotemanager=True)
        payloads[spec["symbol"]] = (",".join(qm.HEADER) + "\n" + "".join(
            f"{int(s[:2])}/{int(s[3:5])}/{s[6:16]}:00{s[16:]}\n" for s in rows)).encode()
    manifest.write_text(json.dumps(config))
    calls = []
    start = int(datetime(2026, 12, 7, 12).timestamp()) * 10**9
    monkeypatch.setattr(qm, "time", SimpleNamespace(time_ns=lambda: start + len(calls)*5*10**9))

    def publish(settings, symbols):
        assert symbols == ["MESZ6", "MNQZ6"]
        assert settings == config["quotemanager"]
        # Each file has its own local second, even within one successful task.
        clocks = {s: qm.time.time_ns() + i*10**9 for i, s in enumerate(("MNQZ6","MESZ6"), 1)}
        calls.append(len(calls)+1)
        for symbol, data in payloads.items():
            label = datetime.fromtimestamp(clocks[symbol] // 10**9)
            path = folder / f"{symbol}-Rithmic-CME-Futures-Minute-Trade-{label:%Y-%m-%d_%H%M%S}.txt"
            path.write_bytes(data)
            os.utime(path, ns=(clocks[symbol], clocks[symbol]))
        return clocks

    monkeypatch.setattr(qm, "_run", publish)
    monkeypatch.setattr(api, "read_local", lambda: capture())
    monkeypatch.setattr(api, "desktop_history", linked)
    return config, payloads, calls, desktop.snapshot(path)[0]


def test_one_export_per_request_and_no_stale_fallback(tmp_path, monkeypatch):
    config, payloads, calls, key = binding(tmp_path, monkeypatch)
    with TestClient(create_app(tmp_path / "test.db")) as client:
        ready = client.get(BASE + "/configuration").json()["readiness"]
        assert ready[0]["quotemanager"] and not calls
        first = client.post(BASE + "/capture", json=dict(generate=True, confirmed_hash=key,
                            effective="2026-11-01T12:00Z")).json()
        assert calls == [1] and first["performance"]["expected"] == 2
        download = BASE + "/" + first["id"] + "?download=true"
        original = client.get(download).json()
        replay = original["evidence"]["performance"]["books"][0]["replay"]
        assert replay["quotemanager"]["files"]["MESZ6"]["sha256"] == digest(payloads["MESZ6"])
        assert [e["signal"] for e in replay["result"]["events"]] == ["RS.L", "Profit Target"]
        assert len(replay["market"]["snapshots"]) == 2
        assert calls == [1]
        payloads.pop("MESZ6")
        retry = client.post(BASE+"/capture", json=dict(generate=True, recalculate=first["id"])).json()
        assert calls == [1, 2] and not retry["performance"]["complete"]
        blocked = retry["performance"]["coverage"][0]["replay"]
        assert blocked["quotemanager"]["status"] == "failed"
        assert "fresh" in blocked["issues"][0] and not blocked["market"]
        assert client.get(download).json() == original


def test_once_even_on_failure_and_only_on_import(tmp_path, monkeypatch):
    config, data, calls, _ = binding(tmp_path, monkeypatch)
    archive = Archive(None, tmp_path)
    with pytest.raises(ValueError, match="only available"):
        archive.raw(config["series"][0])
    assert not calls
    data["MESZ6"] = b"unexpected header"
    archive = Archive(None, tmp_path, enable_export=True)
    for spec in config["series"]:
        with pytest.raises(ValueError, match="columns"):
            archive.raw(spec)
    assert calls == [1]
    config["quotemanager"]["settings_sha256"] = "unchecked"
    with pytest.raises(ValueError, match="fingerprints"):
        qm.capture(config)
    assert calls == [1]


def test_mixed_export_rejected(tmp_path, monkeypatch):
    config, data, calls, _ = binding(tmp_path, monkeypatch)

    def mixed(_, symbols):
        at = qm.time.time_ns()
        calls.append(1)
        for i, symbol in enumerate(data):
            name = f"{symbol}-Rithmic-CME-Futures-Minute-Trade-2026-12-07_12000{i}.txt"
            path = tmp_path / "inbox" / name
            path.write_bytes(data[symbol])
            os.utime(path, ns=(at, at))
        return dict.fromkeys(data, at)

    monkeypatch.setattr(qm, "_run", mixed)
    with pytest.raises(ValueError, match="same export"):
        qm.capture(config)


def test_pinned_prefix_asof_and_audit_gaps(tmp_path, monkeypatch):
    config, data, calls, _ = binding(tmp_path, monkeypatch)
    chart = desktop.snapshot(tmp_path / "Test.wsp")[2][0].chart
    start = datetime.fromisoformat("2026-12-07T15:00Z")
    cutoff = start + timedelta(minutes=6)
    for spec in config["series"]:
        symbol = spec["symbol"]
        rows = []
        for minute in range(7):
            if symbol == "MESZ6" and minute in (0, 2):
                continue
            p = 100 + minute
            rows.append(f"12/7/2026,15:0{minute}:00,{p},{p},{p},{p},1,0,1\n")
        data[symbol] = (",".join(qm.HEADER) + "\n" + "".join(rows)).encode()
        normalized = qm.normalize(data[symbol], spec)
        spec["warmup"] = dict(through="2026-12-07T15:03:00Z",
                              sha256=digest(b"".join(normalized.splitlines(True)[1:-3])))
    (tmp_path/"sources.json").write_text(json.dumps(config))
    archive = Archive(None, tmp_path, enable_export=True)
    market, bars, _ = archive.acquire(chart, start, cutoff, audit_start=cutoff - timedelta(minutes=2))
    assert [b.es_close for b in bars] == [101, 101, 103, 104, 105, 106]
    assert market["observed_warmup"]["data2_asof"] == 1
    assert market["observed_warmup"]["leading_unpaired"] == 1
    with pytest.raises(ValueError, match="Missing MESZ6"):
        archive.acquire(chart, start, cutoff, audit_start=start)
    with pytest.raises(ValueError, match="Missing"):
        archive.acquire(chart, start, cutoff + timedelta(minutes=1), audit_start=cutoff)
    saved, _, _ = archive.acquire(chart, start, cutoff + timedelta(minutes=1),
                                  audit_start=cutoff - timedelta(minutes=2), allow_partial=True)
    assert saved["observed_warmup"] == market["observed_warmup"]
    assert saved["missing_tail"]["missing_minutes"] == 1
    with pytest.raises(ValueError, match="Missing MESZ6"):
        archive.acquire(chart, start, cutoff + timedelta(minutes=1), audit_start=start, allow_partial=True)
    assert calls == [1]
    data["MESZ6"] = data["MESZ6"].replace(b",101,", b",100,", 1)
    with pytest.raises(ValueError, match="warmup changed"):
        Archive(None, tmp_path, enable_export=True).acquire(chart, start, cutoff, audit_start=cutoff)


def test_partial_audit_keeps_orders_beyond_replay_unresolved(tmp_path, monkeypatch):
    _, files, _, key = binding(tmp_path, monkeypatch)
    original = files["MESZ6"]
    # The entry and target occur in the final available minute. Move the actual
    # exit just past its close, inside the ordinary matching tolerance.
    data = capture()
    data.rows[1].final = datetime.fromisoformat("2026-12-07T15:01:01Z")
    monkeypatch.setattr(api, "read_local", lambda: data)
    files["MESZ6"] = original.split(b"12/7/2026,15:02:00,")[0]
    with TestClient(create_app(tmp_path/"test.db")) as client:
        report = client.post(BASE+"/capture", json=dict(generate=True, confirmed_hash=key,
                             effective="2026-11-01T12:00Z")).json()
        result = report["performance"]
        info, = result["coverage"]
        assert not result["complete"] and result["expected"] == 2
        assert info["end"] == info["freshness"]["through"] == "2026-12-07T15:01:00Z"
        assert info["freshness"]["state"] == "partial"
        assert info["replay"]["market"]["missing_tail"]["sources"]["MNQZ6"]["missing_minutes"] == 0
        entry, target, late = result["rows"]
        assert entry["provisional"] == "Matched" and entry["filled"] == 2
        assert target["orders"] == [] and target["provisional"] == "Pending"
        assert late["expected"] is None and late["finding"] == "Coverage unknown"
        assert all(r["status"] == "Needs review" for r in result["rows"])
        path = BASE+"/"+report["id"]
        summary, = client.get(path+"/investigation").json()["strategies"]
        assert summary["partial"] and summary["expected_entries"] == 1
        assert summary["missing"] is None and summary["unexpected"] is None
        files["MESZ6"] = original
        retry = client.post(BASE+"/capture", json=dict(generate=True, recalculate=report["id"])).json()
        assert retry["end"] == report["end"] and retry["id"] != report["id"]
        assert retry["performance"]["coverage"][0]["freshness"]["state"] == "covered"
        assert client.get(path).json() == report


def test_chart_session_count_and_unmagnified_candle():
    ranges = [dict(RangeName="BACK", BackTypeName="Days Back", CapacityId="100", AnchorFinishDate="0")]
    now = datetime.fromisoformat("2026-12-24T08:22:00Z")
    first = history_start(ranges, 1, now, audit_calendar("MNQH7"), inclusive=True)
    assert first == datetime.fromisoformat("2026-08-06T22:00:00Z")
    candles = list(completed_candles([row(DAY, 901, 1010, close=1009), row(DAY, 913, close=1020),
                                      row(DAY, 916, close=5000)]))
    assert len(candles) == 1
    assert (candles[0].open, candles[0].close, candles[0].high, candles[0].volume) == (1010,1020,1020,2)
    chart, model = example(AUDITS["OFB_Noise_Signal"])
    model["InitCapital"] = "100000"
    chart.inputs.update(LookbackDays="1", MaxTradesPerDay="10")
    mapping = translate(chart, model, chart_bars=True)
    bars = history(900, 915) + [row(DAY, 845), row(DAY, 900, close=1005), row(DAY, 901, 1006)]
    result = simulate(chart, mapping, bars, load_calendar())
    assert not result["events"] and result["pending"]["kind"] == "EntryIntent"
    entry = simulate(chart, mapping, bars+[row(DAY, 915, 1006)], load_calendar())["events"][0]
    assert entry["at"].endswith("15:15:00Z") and entry["open_at"].endswith("15:00:00Z")
