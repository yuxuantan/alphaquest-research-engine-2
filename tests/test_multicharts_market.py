import base64
import json
import zlib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from alphaquest.datasets import COLUMNS, parse_timestamp
from alphaquest.multicharts_market import Archive, audit_calendar, digest, labels
from alphaquest.multicharts_workspace import discover
from test_multicharts_workspace import workspace

START = datetime.fromisoformat("2026-03-06T21:59Z")
END = datetime.fromisoformat("2026-03-08T22:02Z")


def publish(root, series, rows, zone="UTC"):
    specs = []
    for s in series:
        spec = dict(symbol=s["Symbol"], provider=s["DataFeed"], identity="synthetic",
                    file=s["Symbol"] + ".csv", convention="CME-Default-trade-1m-close", timezone=zone)
        specs.append(spec)
        (root / spec["file"]).write_text(",".join(COLUMNS) + "\n" + rows)
    (root / "sources.json").write_text(json.dumps(dict(series=specs)))


def market(tmp_path):
    chart = discover(workspace(), "Live")[0][0].chart
    rows = "".join(f"{t:%m/%d/%Y,%H:%M},100,110,90,105,10,4,6\n"
                   for t in labels(audit_calendar(chart.symbol), START, END + timedelta(minutes=1)))
    publish(tmp_path, chart.series, rows)
    return chart, rows


def test_exact_dst_and_cutoff(tmp_path):
    chart, rows = market(tmp_path)
    data, bars, _ = Archive(None, tmp_path).acquire(chart, START, END)
    assert data["minutes"] == 4 and [b.es_close for b in bars] == [105]*4
    snap = data["snapshots"][0]
    raw = zlib.decompress(base64.b64decode(snap["csv_zlib_base64"]))
    assert digest(raw) == snap["sha256"] and b"22:03" not in raw
    publish(tmp_path, chart.series, rows.replace(",105,", ",104,"))
    assert data["sha256"] != Archive(None, tmp_path).acquire(chart, START, END)[0]["sha256"]
    assert parse_timestamp("03/08/2026", "17:02", ZoneInfo("America/Chicago")) == END
    with pytest.raises(ValueError, match="ambiguous"):
        parse_timestamp("11/01/2026", "01:30", ZoneInfo("America/Chicago"))


@pytest.mark.parametrize("edit,error", [
    (lambda x: x[1:], "Missing"), (lambda x: x[:-2], "Stale"),
    (lambda x: [x[0]] + x, "unique"), (lambda x: [x[0].replace("21:59", "21:58")] + x[1:], "Missing")])
def test_incomplete(tmp_path, edit, error):
    chart, rows = market(tmp_path)
    publish(tmp_path, chart.series, "".join(edit(rows.splitlines(True))))
    with pytest.raises(ValueError, match=error):
        Archive(None, tmp_path).acquire(chart, START, END)


def test_partial_replay_counts_only_scheduled_minutes_and_checks_both_series(tmp_path):
    chart, rows = market(tmp_path)
    parts = rows.splitlines(True)
    # Two Friday closes followed by two Sunday closes in this interval.
    publish(tmp_path, chart.series, "".join(parts[:2]))
    secondary = tmp_path / "MESZ6.csv"
    secondary.write_text(secondary.read_text() + parts[2])

    def read(begin=START):
        return Archive(None, tmp_path).acquire(chart, START, END, audit_start=begin, allow_partial=True)

    with pytest.raises(ValueError, match="synchronized"):
        Archive(None, tmp_path).acquire(chart, START, END)
    market_info, bars, _ = read()
    assert [b.timestamp_utc for b in bars] == [START, START + timedelta(minutes=1)]
    assert market_info["cutoff"] == "2026-03-06T22:00:00Z"
    tail = market_info["missing_tail"]
    assert tail["first_missing"] == "2026-03-08T22:01:00Z"
    assert tail["last_required"] == tail["requested_cutoff"] == "2026-03-08T22:02:00Z"
    assert tail["missing_minutes"] == 2
    assert tail["sources"]["MESZ6"]["missing_minutes"] == 1
    with pytest.raises(ValueError):
        read(START+timedelta(minutes=1))
    # Do not hide a gap in the longer series by shortening to the shorter one.
    secondary.write_text(secondary.read_text().replace(parts[2], parts[3]))
    with pytest.raises(ValueError, match="Interior gap"):
        read()
    publish(tmp_path, chart.series, parts[0]+parts[2])
    with pytest.raises(ValueError, match="Missing minute"):
        read()


def test_partial_replay_early_close(tmp_path):
    chart, _ = market(tmp_path)
    start = datetime.fromisoformat("2026-12-24T18:10Z")
    end = datetime.fromisoformat("2026-12-24T22:21Z")
    parts = [f"{at:%m/%d/%Y,%H:%M},100,110,90,105,10,4,6\n"
             for at in labels(audit_calendar(chart.symbol), start, end)]
    assert len(parts) == 6
    for count in (5, 6):
        publish(tmp_path, chart.series, "".join(parts[:count]))
        info, _, _ = Archive(None, tmp_path).acquire(chart, start, end, audit_start=start, allow_partial=True)
        if count == 5:
            assert info["missing_tail"]["missing_minutes"] == 1
            assert info["missing_tail"]["first_missing"] == "2026-12-24T18:15:00Z"
        else:
            assert "missing_tail" not in info


def test_no_substitution(tmp_path):
    chart, rows = market(tmp_path)
    archive = Archive(None, tmp_path)
    specs = archive.sources()["series"]
    specs[1]["file"] = specs[0]["file"]
    with pytest.raises(ValueError, match="distinct"):
        archive.acquire(chart, START, END)
    (tmp_path / "MESZ6.csv").write_text(",".join(COLUMNS) + "\n" + rows.split("\n", 1)[1])
    with pytest.raises(ValueError, match="synchronized"):
        Archive(None, tmp_path).acquire(chart, START, END)
    for wrong in ("MNQH7", "@MNQ", "NQZ6"):
        chart.series[0].update(Symbol=wrong, RealTimeSymbol=wrong)
        with pytest.raises(ValueError, match="source|dated"):
            Archive(None, tmp_path).acquire(chart, START, END)
