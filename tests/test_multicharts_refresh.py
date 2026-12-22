from datetime import datetime
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest import multicharts_audit_api as api, multicharts_export as desktop, multicharts_refresh as refresh
from alphaquest.multicharts_positions import snapshot_path
from test_multicharts_positions import history
from test_multicharts_reports import actual, source
from test_multicharts_workspace import workspace

URL = "/api/multicharts-audits"


@pytest.fixture
def setup(tmp_path, monkeypatch):
    path = tmp_path / "Live.wsp"
    path.write_bytes(workspace(account="Primary"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(desktop, "workspace_path", lambda: path)
    monkeypatch.setattr(refresh, "enabled", lambda p: p == path)
    monkeypatch.setattr(refresh, "open_workspace", lambda *_: pytest.fail("unexpected launch"))
    monkeypatch.setattr(desktop, "export", lambda *_: pytest.fail("unexpected Excel automation"))
    digest, _, items, _ = desktop.snapshot(path)
    chart = items[0].chart
    output = snapshot_path(chart)
    output.parent.mkdir(parents=True)
    return path, digest, items, output, history(chart.fingerprint)


def test_covered_dates_and_unrelated_versions_do_not_touch_desktop(setup):
    path, digest, items, output, text = setup
    output.write_text(text)
    capture = source()
    refresh.ensure_history(items, items, capture, path, digest, pytest.fail)
    capture.end = datetime.fromisoformat("2026-12-08T22:45:00Z")
    refresh.ensure_history(items, items, capture, path, digest, pytest.fail)
    old = desktop.Historical(items[0].chart.model_copy(update={"fingerprint": "f"*64}), "")
    refresh.ensure_history(items, [old], capture, path, digest, pytest.fail)
    assert not (output.parent.parent / "AuditWorkspaces").exists()


@pytest.mark.parametrize("case", ["missing", "stale", "mismatch"])
def test_launch_or_refresh_rechecks_original_cutoff(setup, monkeypatch, case):
    path, digest, items, output, text = setup
    stale = text.replace("2026-12-08T16", "2026-12-07T08")
    if case != "missing":
        output.write_text(stale if case == "stale" else text.replace("NumContracts\t2", "NumContracts\t8"))
    capture = source()
    original = capture.model_dump_json()
    calls, messages = [], []
    def open_copy(key):
        calls.append(key)
        staged = output.parent.parent / "AuditWorkspaces" / key / "AlphaQuest_Audit.wsp.disabled"
        data = staged.read_bytes()
        assert b"MCBroker" not in data and b"Primary" not in data
        assert b"ATOn = 'False'" in data and b"s_AQExpectedTrades" in data
        return "opened 42" if case == "missing" else "existing"
    def complete(_):
        signal = output.with_suffix(".aqtrades.refresh")
        assert signal.exists() == (case != "missing")
        if signal.exists():
            assert signal.read_text() == items[0].chart.fingerprint
        output.write_text(text)
    monkeypatch.setattr(refresh, "open_workspace", open_copy)
    monkeypatch.setattr(refresh.time, "sleep", complete)
    for _ in range(2):
        refresh.ensure_history(items, items, capture, path, digest, messages.append)
    assert capture.model_dump_json() == original and len(calls) == 1
    assert "Waiting for OFB_RelStrength_Signal" in messages[-1]


def test_changed_mapping_tamper_and_timeout(setup, monkeypatch):
    path, digest, items, output, text = setup
    capture = source()
    original = path.read_bytes()
    path.write_bytes(workspace(account="Changed"))
    with pytest.raises(ValueError, match="Live workspace changed"):
        refresh.ensure_history(items, items, capture, path, digest, print)
    path.write_bytes(original)
    key = refresh.stage(items)
    newkey = refresh.stage(desktop.discover(workspace(account="Changed"), "Live")[0])
    assert key != newkey
    monkeypatch.setattr(refresh, "open_workspace", lambda *_: "opened 42")
    with pytest.raises(ValueError, match="Timed out"):
        refresh.ensure_history(items, items, capture, path, digest, print, timeout=0)
    staged = output.parent.parent / "AuditWorkspaces" / key / "AlphaQuest_Audit.wsp.disabled"
    staged.write_bytes(original)
    replacement = refresh.stage(items)
    assert replacement == key + "-1"
    clean = staged.parent.parent / replacement / staged.name
    assert clean.read_bytes() == desktop.audit_workspace(items)
    assert refresh.stage(items) == replacement
    assert staged.read_bytes() == original
    clean.write_bytes(original)
    assert refresh.stage(items) == key + "-2"
    assert clean.read_bytes() == original


def test_desktop_failure_saves_orders_and_allows_retry(setup, tmp_path, monkeypatch):
    path, digest, items, output, text = setup
    calls = []
    def read():
        calls.append(1)
        return source(actual())
    def busy(_):
        raise ValueError("MultiCharts is busy")
    monkeypatch.setattr(api, "read_local", read)
    monkeypatch.setattr(refresh, "open_workspace", busy)
    token = str(uuid4())
    options = dict(generate=True, workspace_request=token)
    with TestClient(create_app(tmp_path / "test.sqlite3")) as client:
        response = client.post(URL+"/capture", json=options)
        assert response.status_code == 200
        report = response.json()
        assert report["filled_orders"] == 1
        assert any("MultiCharts is busy" in i for i in report["performance"]["issues"])
        assert not report["performance"]["complete"]
        assert client.get(URL+"/workspace-progress/"+token).json()["message"] is None
        output.write_text(text.replace("2026-12-08", "2099-12-08"))
        invalid = client.post(URL+"/capture", json=dict(options, recalculate=report["id"])).json()
        download = client.get(f"{URL}/{invalid['id']}?download=true").json()
        assert "future" in download["evidence"]["performance"]["books"][0]["error"]
        output.write_text(text)
        again = client.post(URL+"/capture", json=dict(options, recalculate=report["id"])).json()
        assert again["performance"]["expected"] == 2 and calls == [1]
        with api.workspace_progress_scope(uuid4()):
            assert client.post(URL+"/capture", json=options).status_code == 409
        assert client.post(URL+"/capture", json=dict(options, performance={})).status_code == 422
        assert client.post(URL+"/capture", json=dict(options, workspace="Live.wsp")).status_code == 422
        assert calls == [1]

def test_broker_capable_desktop_never_activated(tmp_path, monkeypatch):
    from alphaquest.datasets import DatasetStore
    path = tmp_path / "Live.wsp"
    path.write_bytes(workspace(account="Primary"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", str(path))
    monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_AUTO_OPEN", "1")
    monkeypatch.setattr(refresh.subprocess, "run", lambda *a, **kw: pytest.fail("desktop command"))
    chart = desktop.snapshot(path)[2][0].chart
    output = snapshot_path(chart)
    output.parent.mkdir(parents=True)
    output.write_text(history(chart.fingerprint).replace("ATOff", "ATOn"))
    result = desktop.collect(DatasetStore(tmp_path/"audit.db"), source(), path, progress=print, keep_open=True)
    from test_multicharts_reports import check
    assert not check(books=result.books)["complete"]
    assert not output.with_suffix(".aqtrades.refresh").exists()
    output.unlink()
    assert "isolation" in desktop.collect(DatasetStore(tmp_path/"audit.db"), source(), path).books[0].error
    with pytest.raises(ValueError, match="isolation"):
        refresh.open_workspace(chart.fingerprint)
    with pytest.raises(ValueError, match="isolation"):
        desktop.export(None, None)


def test_terminal_error_and_modified_legacy_workspace(setup):
    path, digest, items, output, text = setup
    output.write_text("Error\tCannot read Data2\n")
    with pytest.raises(ValueError, match="Cannot read Data2"):
        refresh.ensure_history(items, items, source(), path, digest, print)
    key = refresh.stage(items)
    old = output.parent.parent/"AuditWorkspaces"/key/"AlphaQuest_Audit.wsp"
    old.write_bytes(b"changed by desktop")
    assert refresh.stage(items) == key+"-1"
    assert old.read_bytes() == b"changed by desktop"


def test_observe_active_capture_after_refresh_and_reject_tokenless_duplicates(tmp_path, monkeypatch):
    from threading import Event
    from concurrent.futures import ThreadPoolExecutor
    started, release = Event(), Event()
    def wait():
        started.set()
        assert release.wait(10)
        return source()
    monkeypatch.setattr(api, "read_local", wait)
    monkeypatch.setattr(desktop, "workspace_path", lambda: None)
    with TestClient(create_app(tmp_path/"app.db")) as client, ThreadPoolExecutor() as pool:
        job = pool.submit(client.post, URL+"/capture", json=dict(generate=True))
        assert started.wait(5)
        try:
            token = client.get(URL+"/workspace-progress").json()["token"]
            duplicate = client.post(URL+"/capture", json={})
            assert duplicate.status_code == 409 and duplicate.headers["X-Audit-Token"] == token
            state = client.get(URL+"/workspace-progress/"+token).json()
            assert state["elapsed"] >= 0 and "Reading retained" in state["message"]
        finally:
            release.set()
        assert job.result().json()["id"] == client.get(URL+"/workspace-progress/"+token).json()["report"]
        assert client.get(URL+"/workspace-progress").json()["token"] is None


@pytest.mark.skipif(__import__("os").name != "nt", reason="Windows inventory fixture")
def test_inventory_never_starts_or_controls_a_chart(tmp_path):
    import subprocess
    from pathlib import Path
    script = Path("scripts/open_multicharts_audit.ps1").resolve()
    fixture = tmp_path/"inventory.ps1"
    fixture.write_text(r"""
param($script)
$ErrorActionPreference = 'Stop'
$env:LOCALAPPDATA = $PSScriptRoot
function Get-CimInstance {
    param($ClassName, $Filter)
    $global:fixtureHosts
}
function Start-Process { throw 'unexpected process start' }
function Stop-Process { throw 'unexpected process stop' }
$key = (Get-FileHash -LiteralPath $PSCommandPath).Hash.ToLowerInvariant()
$folder = Join-Path $PSScriptRoot "AlphaQuest\AuditWorkspaces\$key"
New-Item -ItemType Directory -Path $folder | Out-Null
$file = Join-Path $folder "AlphaQuest_Audit.wsp"
Copy-Item -LiteralPath $PSCommandPath -Destination $file
$one = [pscustomobject]@{ ProcessId=$PID; CommandLine='"'+$file+'"'
    ExecutablePath=(Join-Path $env:ProgramFiles 'TS Support\MultiCharts .NET64\MultiCharts64.exe') }
$global:fixtureHosts = @($one)
& $script -Digest $key -InspectOnly
& $script -Digest ('0'*64) -InspectOnly
Add-Content -LiteralPath $file -Value "ATOn = 'True'"
& $script -Digest $key -InspectOnly
$global:fixtureHosts = @($one,$one)
& $script -Digest $key -InspectOnly
try { & $script -Digest $key } catch { $_.Exception.Message }
""")
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(fixture),
                             str(script)], capture_output=True, text=True, timeout=15)
    assert result.returncode == 0 and not result.stderr, result.stderr
    assert result.stdout.splitlines() == ["existing", "obsolete", "modified", "duplicate",
                                          "Audit launch blocked. Broker isolation cannot be verified."]
