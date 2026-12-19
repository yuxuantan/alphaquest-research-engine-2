import base64
from datetime import datetime, timezone
from io import BytesIO
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

import pytest

from alphaquest.multicharts_workbook import Chart, Workbook, parse_book, STRATEGIES

RS = "OFB_RelStrength_Signal"
ENTRY = [1, 1, "EntryLong", "RS.L", "2026-12-07T06:00", 120, 2]
EXIT = ["", 2, "ExitLong", "Stop Loss", "2026-12-07T07:00", 119, 2]


def serial(value):
    return (datetime.fromisoformat(value) - datetime(1899, 12, 30)).total_seconds() / 86400


def workbook(*legs, strategy=RS, enabled="Off", end="2026-12-08T16:00", opened=0, closed=1, **mapping):
    settings = [["Settings"], [strategy], ["Symbol Name", "MNQZ6"], ["Compression", "1 Minute"],
                ["Start Date", serial("2026-11-20")], ["End Date", serial(end)],
                ["Backtesting Mode", "Classic"], ["Automate Trading (H)", enabled], ["NumContracts", 2]]
    trades = [["Trade #", "Order #", "Type", "Signal", "Date", "Time", "Price", "Contracts"]]
    for number, order, kind, name, when, price, qty in legs or [ENTRY, EXIT]:
        trades.append([number, order, kind, name, serial(when), serial(when), price, qty])
    counts = [["Total # of Trades", closed], ["Total # of Open Trades", opened]]
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        book = ET.Element("workbook")
        sheets = ET.SubElement(book, "sheets")
        rel = ET.Element("Relationships")
        for i, (name, data) in enumerate([("Settings", settings), ("List of Trades", trades), ("Trade Analysis", counts)]):
            ET.SubElement(sheets, "sheet", name=name, attrib={"{urn:test}id": str(i)})
            target = f"worksheets/s{i}.xml"
            ET.SubElement(rel, "Relationship", Id=str(i), Target=target)
            root = ET.Element("worksheet")
            sheet = ET.SubElement(root, "sheetData")
            for n, values in enumerate(data, 1):
                row = ET.SubElement(sheet, "row")
                for j, v in enumerate(values):
                    if v != "":
                        ET.SubElement(ET.SubElement(row, "c", r=f"{chr(65+j)}{n}"), "v").text = str(v)
            z.writestr("xl/" + target, ET.tostring(root))
        z.writestr("xl/workbook.xml", ET.tostring(book))
        z.writestr("xl/_rels/workbook.xml.rels", ET.tostring(rel))
    chart = Chart(**dict(dict(instance="chart", strategy=strategy, profile="Paper", account="Primary",
                              symbol="MNQZ6", contract="MNQZ6", minutes=1, tick=.25, point_value=2,
                              effective=datetime(2026, 11, 20, tzinfo=timezone.utc)), **mapping))
    return Workbook(chart=chart, xlsx=base64.b64encode(buf.getvalue()).decode())


@pytest.mark.parametrize("strategy", sorted(STRATEGIES))
def test_exported_entry_and_unnumbered_exit(strategy):
    result = parse_book(workbook(strategy=strategy))
    assert [(r["side"], r["signal"], r["at"]) for r in result["events"]] == [
        ("Buy", "RS.L", "2026-12-07T12:00:00Z"), ("Sell", "Stop Loss", "2026-12-07T13:00:00Z")]
    assert result["events"][1]["trade"] == 1


def test_open_position_and_bad_sources():
    assert parse_book(workbook(ENTRY, opened=1, closed=0))["open_trades"] == [1]
    for source in [workbook(enabled="On"), workbook(ENTRY), workbook(ENTRY, ENTRY),
                   workbook(inputs={"NumContracts": "3"}), workbook(end="2026-11-21"),
                   workbook().model_copy(update={"xlsx": "abcd"})]:
        with pytest.raises(ValueError):
            parse_book(source)
