from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest import multicharts_audit_api as api
from alphaquest.multicharts_audit import Capture, reconcile, stamp
from test_multicharts_audit import capture, order


NOW = datetime(2026, 12, 19, 2, 15, 30, 123456, tzinfo=timezone.utc)
URL = "/api/multicharts-audits"


@pytest.mark.parametrize("period,first,last,start,end", [
    ("custom", "2026-03-08", "2026-03-08", "2026-03-08T05:00:00Z", "2026-03-09T04:00:00Z"),
    ("custom", "2026-11-01", "2026-11-01", "2026-11-01T04:00:00Z", "2026-11-02T05:00:00Z"),
    ("custom", "2026-12-14", "2026-12-18", "2026-12-14T05:00:00Z", stamp(NOW)),
    ("today", None, None, "2026-12-18T05:00:00Z", stamp(NOW)),
    ("yesterday", None, None, "2026-12-17T05:00:00Z", "2026-12-18T05:00:00Z"),
])
def test_eastern_dates(period, first, last, start, end):
    options = api.Local(period=period, from_date=first, through_date=last)
    assert list(map(stamp, api.capture_bounds(options, NOW))) == [start, end]


def test_rolling_and_invalid_dates():
    assert api.capture_bounds(api.Local(), NOW) == ()
    for days in (7, 30):
        assert api.capture_bounds(api.Local(period=f"{days}d"), NOW) == (NOW - timedelta(days=days), NOW)
    for first, last in [(None, None), ("2026-12-14", None), ("2026-12-14", "2026-12-13"),
                        ("2026-12-19", "2026-12-19"), ("1999-01-01", "2026-12-18")]:
        with pytest.raises(ValueError):
            api.capture_bounds(api.Local(period="custom", from_date=first, through_date=last), NOW)


def test_range_saved_downloaded_recalculated_and_reimported(tmp_path, monkeypatch):
    calls = []

    def reader(start, end):
        calls.append((stamp(start), stamp(end)))
        raw = capture(order(), order(id=18, generated=stamp(end), final=stamp(end)),
                      order(id=19, generated=stamp(start - timedelta(minutes=2)), final=stamp(start)),
                      order(id=20, generated=stamp(start), final=stamp(start)))
        return Capture.model_validate(dict(raw, start=start, end=end, captured=end))

    monkeypatch.setattr(api, "read_local", reader)
    options = dict(period="custom", from_date="2026-12-06", through_date="2026-12-08")
    with TestClient(create_app(tmp_path / "ranges.sqlite3")) as client:
        for bad in [dict(options, through_date="2026-12-01"), dict(options, period="today"),
                    dict(options, from_date="bad"), dict(options, through_date="2999-12-01")]:
            assert client.post(URL + "/capture", json=bad).status_code == 422
        assert not calls
        result = client.post(URL + "/capture", json=options).json()
        assert calls == [("2026-12-06T05:00:00Z", "2026-12-09T05:00:00Z")]
        assert result["filled_orders"] == 2
        assert {r["order_id"] for r in result["rows"]} == {17, 19, 20}
        assert client.get(URL).json() == [{k: result[k] for k in ("id", "start", "end")}]
        previous = dict(recalculate=result["id"])
        assert client.post(URL + "/capture", json={**options, **previous}).status_code == 422
        assert client.post(URL + "/capture", json=previous).json() == result
        saved = client.get(URL + "/" + result["id"] + "?download=true").json()
        assert client.post(URL + "/import", json=saved["evidence"]).json() == result
        assert len(calls) == 1
        for invalid in [dict(start=result["end"]), dict(end="2026-12-12T00:00:00Z")]:
            evidence = dict(saved["evidence"]["capture"], **invalid)
            with pytest.raises(ValueError, match="window"):
                reconcile(Capture.model_validate(evidence))


def test_reader_receives_exact_bounds_and_rejects_wrong_response(tmp_path, monkeypatch):
    import json

    reader = tmp_path / "reader.exe"
    reader.touch()
    monkeypatch.setattr(api, "os", SimpleNamespace(name="nt", environ={"ALPHAQUEST_MC_AUDIT_READER": str(reader)}))
    start, end = api.capture_bounds(api.Local(period="7d"), NOW)
    commands = []
    def run(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout=json.dumps(capture()))
    monkeypatch.setattr(api.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(api.subprocess, "run", run)
    with pytest.raises(api.HTTPException, match="different interval"):
        api.read_local(start, end)
    assert commands == [[str(reader.resolve()), stamp(start), stamp(end)]]
