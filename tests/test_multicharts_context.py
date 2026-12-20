from zoneinfo import ZoneInfo

from alphaquest.multicharts_audit import reconcile
from alphaquest.multicharts_context import desktop_history
from alphaquest.multicharts_workbook import PerformanceSource
from test_multicharts_reports import actual, source, workbook


CENTRAL = ZoneInfo("America/Chicago")


def test_account_change_is_a_hint_not_a_chart_mapping(tmp_path):
    folder = tmp_path / "17/Logs/MultiCharts64"
    folder.mkdir(parents=True)
    path = folder / "ATCenterProxy_A_99_Trace.txt"
    line = ("00-2CCC-07.12.2026/06:03:22.031 CProfile::_flush_new_state "
            "old=Sym=MESH7PaperMES0CME46465; Acc=Primary; "
            "new=Sym=MNQZ6PaperMNQ0CME46465; Acc=Primary; this=0xAA\n")
    path.write_text(line.replace("Primary", "Other") + line + line.replace("07.", "06.") +
                    line.replace("Primary", "Other", 1), encoding="utf-16")
    capture = source(actual(symbol="MESH7"))
    perf = PerformanceSource(books=[workbook(effective=None)])
    perf.desktop = desktop_history(capture, perf.books, tmp_path, CENTRAL)
    assert len(perf.desktop.changes) == 1
    change = perf.desktop.changes[0]
    assert (change.previous, change.contract, change.line) == ("MESH7", "MNQZ6", 2)
    assert change.at.isoformat() == "2026-12-07T12:03:22.031000+00:00"
    path.unlink()
    saved = PerformanceSource.model_validate_json(perf.model_dump_json())
    result = reconcile(capture, performance=saved)["performance"]
    row = result["rows"][0]
    assert row["contract_change"] == 0 and row["provisional"] == "Wrong terms"
    assert row["status"] == "Needs review" and result["desktop"]["changes"][0]["file"] == path.name
