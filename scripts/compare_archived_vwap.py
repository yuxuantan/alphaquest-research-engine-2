"""Reproduce the private 2021–24 NQ mechanics comparison from the original files."""
import argparse
import base64
import io
import json
import time
from pathlib import Path
from zoneinfo import ZoneInfo

from alphaquest.backtest_data import _iter_bars
from alphaquest.multicharts_market import audit_calendar, digest
from alphaquest.multicharts_parameters import MODEL, translate
from alphaquest.multicharts_parity import compare
from alphaquest.multicharts_replay import simulate
from alphaquest.multicharts_workbook import Chart, Workbook, parse_book, sheets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("csv", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    design = json.loads((args.archive / "study-design.json").read_text())
    prior = json.loads((args.archive / "mechanics-comparison.json").read_text())
    raw = args.csv.read_bytes()
    book = (args.archive / "MultiCharts-IS.xlsx").read_bytes()
    if digest(raw) != prior["source_sha256"] or digest(book) != prior["workbook_sha256"]:
        raise ValueError("Expected original NQ archive and MultiCharts workbook")
    rows = iter(raw.splitlines(True))
    head = next(rows)
    selected = (r for r in rows if b"2021" <= r[6:10] <= b"2024")
    bars = _iter_bars(io.TextIOWrapper(io.BytesIO(head + b"".join(selected))),
                      ZoneInfo("America/New_York"), design["plan"]["is_bars"])
    table = [list(r.values()) for r in sheets(book)["Settings"]]
    inputs = {}
    for key, *values in table[2:]:
        if key == "Strategy Currency":
            break
        inputs[key] = values[0] if values else ""
    chart = Chart(instance="archived", profile="", account="", strategy=table[1][0],
                  symbol="NQ TIP", contract="", minutes=1, series=[{}], inputs=inputs)
    reference = parse_book(Workbook(chart=chart, xlsx=base64.b64encode(book).decode()))
    # Historical study design identifies NQ TIP as the supplied NQ export.
    chart.symbol = design["dataset"]["symbol"]
    model = dict(MODEL, BarReference=str(design["base_parameters"]["max_bars_back"]),
                 LIBEnabled="0", InitCapital=reference["settings"]["Initial Capital"], Commission="0")
    mapping = translate(chart, model, historical_only=True)
    start = time.perf_counter()
    replay = simulate(chart, mapping, bars, audit_calendar(chart.symbol))
    comparison = compare(reference, replay)
    result = dict(comparison=comparison, source=design["dataset"], mapping=mapping,
                  reference=reference, replay=replay, seconds=time.perf_counter()-start,
                  qualification="Historical gross comparison only. No deployment or feed attestation.")
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2)
    print({k: v for k, v in comparison.items() if k != "rows"})


if __name__ == "__main__":
    main()
