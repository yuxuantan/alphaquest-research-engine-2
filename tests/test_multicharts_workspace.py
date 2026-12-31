from datetime import datetime, timezone

import pytest

from alphaquest.multicharts_workspace import discover
from alphaquest.multicharts_workbook import STRATEGIES
from alphaquest.multicharts_audit_contract import AUDITS


def workspace(signal="OFB_RelStrength_Signal", account="FULL-TEST001"):
    def section(path, **fields):
        return f"[Wsp\\Window_0\\ChartManager\\{path}]\n" + "".join(f"\t{k} = '{v}'\n" for k, v in fields.items()) + "\n"
    text = """
[Wsp]
	(C2526AC1-535C-4a67-92B5-101E53EA9E4B) = '{0}'
	ProductVersion = '17.0'
	WindowCount = '1'
	ActiveIndex = '0'

[Wsp\\DetachedWindows]
	WindowCount = '0'

[Wsp\\Window_0]
"""
    for i, symbol in enumerate(["MNQZ6", "MESZ6"] if signal == "OFB_RelStrength_Signal" else ["MNQZ6"]):
        text += section(rf"Chart_{i}\Series_0\DataSeries\Request", Symbol=symbol, RealTimeSymbol=symbol,
                        ChartTypeName="Regular", ResolutionName="Minute", ResolutionSizeId=1, Exchange="CME",
                        TimeZoneName="Exchange", RangeName="BACK", BackTypeName="Days Back", CapacityId=100,
                        RangeId=0, AnchorFinishDate=0, StartDateId=0, FinishDateId=0, FinishDate2Id=0,
                        RequestOffline=0, DataFeed="feed", SessionsId=0, SessionsName="Default", FieldName="Trade")
    text += section("Strategy", SignalObjectCount=1)
    proxy = r"Strategy\MCBroker\MCBrokerObject\PluginsProxies\MCPluginProxiesCollection\Item_2"
    text += section(proxy, Name="Paper")
    text += section(proxy + r"\Proxy\MCPluginProxy\AdditionalInfo", Binary=f"Account = '{account}'".encode().hex(" ").upper())
    text += section(r"Strategy\SignalObject_0", IdName="\x07s_" + signal)
    mirror = signal not in AUDITS or AUDITS[signal].mirroring
    for helper in ["InputHelper", "CustomInputHelperDT"]:
        for k, v in dict(MultiAccountMirrorPreview="False", MultiAccountOrderMirroring=str(mirror), MultiAccountFollowers="Paper|B" if mirror else "",
                         MultiAccountInstanceId="unique", NumContracts=2).items():
            text += section(rf"Strategy\SignalObject_0\SignalHelper\{helper}\Input_{k}", Value=v)
    text += section(r"Strategy\StrategyATPersistHelper", ATOn="True", NeedActivateAT="True", Profile="Paper",
                    Confirm="False", StrategyName=signal)
    text += section("TradePanel", IsConnected="True", CurProfile="Another", CurAccount="WRONG")
    return text.encode()


@pytest.mark.parametrize("signal", sorted(STRATEGIES))
def test_historical_clone(signal):
    charts, gaps = discover(workspace(signal), "Live")
    assert not gaps and len(charts) == 1
    item = charts[0]
    assert item.chart.account == "FULL-TEST001" and item.chart.mirroring == AUDITS[signal].mirroring
    assert item.chart.inputs["NumContracts"] == "2"
    raw = item.render(datetime(2026, 12, 18, 22, tzinfo=timezone.utc))
    assert b"FinishDateId = '46374'" in raw
    assert b"MCBroker" not in raw and b"WRONG" not in raw and b"Paper|B" not in raw
    assert b"ATOn = 'False'" in raw and b"NeedActivateAT = 'False'" in raw and b"IsConnected = 'False'" in raw
    assert raw.count(b"Input_MultiAccountOrderMirroring]\n\tValue = 'False'") == 2


def test_combined_audit_workspace_isolates_every_window():
    from io import BytesIO
    from zipfile import ZipFile
    from alphaquest.multicharts_export import setup_bundle
    from alphaquest.multicharts_workspace import WINDOW

    items = [discover(workspace(signal), "Live")[0][0] for signal in sorted(STRATEGIES)]
    with ZipFile(BytesIO(setup_bundle(items))) as archive:
        assert sorted(archive.namelist()) == ["AQExpectedTrades.cs", "AlphaQuest_Audit.wsp.disabled", "Setup.md"]
        text = archive.read("AlphaQuest_Audit.wsp.disabled").decode("latin1")
    assert "'" + "".join(f"{{{i}}}" for i in range(len(items))) + "'" in text
    assert f"WindowCount = '{len(items)}'" in text
    assert "MCBroker" not in text and "FULL-TEST001" not in text
    windows = list(WINDOW.finditer(text))
    assert len(windows) == len(items)
    for i, (window, item) in enumerate(zip(windows, items)):
        body = text[window.start():windows[i+1].start() if i+1 < len(items) else None]
        assert window[1] == str(i) and body.count(item.chart.fingerprint) == 2
        assert body.count("AQExpectedTrades") == 1 and "SignalObjectCount = '2'" in body
        assert "ATOn = 'False'" in body and "IsConnected = 'False'" in body
        assert body.count("Input_MultiAccountOrderMirroring]\n\tValue = 'False'") == 2
        assert body.count(r"\DataSeries\Request]") == len(item.chart.series)
    items[-1].template = items[-1].template.replace("ATOn = 'False'", "ATOn = 'True'")
    with pytest.raises(ValueError, match="Unsafe"):
        setup_bundle(items)


def test_unknown_or_malformed_workspace_does_not_launch():
    for raw in (workspace("Other"), workspace().replace(b"MultiAccountOrderMirroring", b"Other"),
                workspace().replace(b"Account", b"XX"), workspace().replace(b"SignalObjectCount = '1'", b"SignalObjectCount = '2'")):
        charts, gaps = discover(raw, "Live")
        if charts:
            with pytest.raises(ValueError):
                charts[0].render(datetime.now(timezone.utc))
        else:
            assert gaps


def test_automatic_configuration_download_and_recalculate(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from alphaquest.app import create_app
    from alphaquest import multicharts_export as desktop
    from test_multicharts_reports import actual, source, workbook
    import base64

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    path = tmp_path / "Test.wsp"
    path.write_bytes(workspace(account="Primary"))
    digest, _, charts, issues = desktop.snapshot(path)
    assert not issues and charts[0].chart.account == "Primary"
    monkeypatch.setattr("alphaquest.multicharts_export.desktop_enabled", lambda: True)  # mock exporter only
    monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", str(path))
    data = source(actual())
    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", lambda: data)
    requests = []
    payload_xlsx = workbook().xlsx

    def run(item, end, cached=False):
        requests.append(item.chart.account)
        assert end == data.end
        return payload_xlsx
    monkeypatch.setattr(desktop, "export", run)
    api = "/api/multicharts-audits/"
    with TestClient(create_app(tmp_path / "audit.sqlite3")) as client:
        assert client.get(api + "configuration").json()["hash"] == digest
        payload = dict(generate=True)
        audit = client.post(api + "capture", json=payload).json()
        assert audit["performance"]["rows"][0]["finding"] == "Coverage unknown"
        payload.update(confirmed_hash=digest, effective="2026-12-01T00:00:00Z")
        result = client.post(api + "capture", json=payload).json()
        assert result["performance"]["rows"][0]["finding"] == "Matched"
        assert client.get(api+result["id"]+"/workbooks/0").content == base64.b64decode(payload_xlsx)
        path.write_bytes(workspace(account="NewAccount"))
        conflict = client.post(api+"capture", json=payload).json()
        assert not conflict["performance"]["complete"] and len(requests) == 2
        new = client.get(api+"configuration").json()
        payload.update(confirmed_hash=new["hash"], effective="2026-12-10T00:00:00Z", recalculate=result["id"])
        monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", lambda: pytest.fail("read new orders"))
        revised = client.post(api+"capture", json=payload).json()
        assert requests[-1] == "Primary"
        assert revised["performance"]["rows"][0]["finding"] == "Matched"
        assert client.get(api+audit["id"]).json() == audit


def test_disconnected_desktop_and_missing_chart(tmp_path, monkeypatch):
    from alphaquest import multicharts_export as desktop
    from alphaquest.datasets import DatasetStore
    from test_multicharts_reports import source
    path = tmp_path / "Live.wsp"
    store = DatasetStore(tmp_path / "audit.sqlite3")
    assert desktop.collect(store, source(), path).issues
    path.write_bytes(workspace())
    monkeypatch.delenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", raising=False)
    assert "Desktop export is off" in desktop.collect(store, source(), path).books[0].error
    monkeypatch.setattr("alphaquest.multicharts_export.desktop_enabled", lambda: True)  # mock exporter only
    monkeypatch.setenv("ALPHAQUEST_MC_AUDIT_WORKSPACE", str(path))
    def offline(*a):
        raise ValueError("Interactive desktop unavailable")
    monkeypatch.setattr(desktop, "export", offline)
    report = desktop.collect(store, source(), path)
    assert "unavailable" in report.books[0].error
    assert not report.books[0].xlsx
