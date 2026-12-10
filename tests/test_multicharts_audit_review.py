from alphaquest.multicharts_audit import Capture, reconcile
from alphaquest.multicharts_audit_review import investigation
from alphaquest.multicharts_audit_trace import attach_broker_events
from test_multicharts_audit import capture, order


def test_failures_group_by_full_account_and_exact_trace(tmp_path):
    failed = order(profile="Rithmic", id=20, filled=0, state="Rejected", price=None)
    data = Capture.model_validate(capture(order(), failed, {**failed, "chart_symbol": "alias"},
                                          {**failed, "account": "", "id": 21}))
    path = tmp_path / "proxy.txt"
    line = ("OrderRejectStatus: Contr= MNQZ6.CME, Time= 07.12.26 12:00:04, OrderNum= 123, "
            "Text= Account is done for day, UserMsg= 20, OrderType= STP, User= private,")
    path.write_text(line + "\n" + line.replace("MNQZ6", "ESZ6").replace("20,", "21,"), encoding="utf-16")
    attach_broker_events(data, [path])
    evidence = data.model_dump(mode="json")
    assert "broker_event" not in evidence["rows"][0]
    assert "private" not in str(evidence)
    view = investigation(reconcile(data), {"capture": evidence, "expected_csv": ""})
    assert view["filled"] == {"Matched": 1}
    assert [(g["account"], g["periods"][0]["reason"]) for g in view["failures"]] == [
        ("", "Reason unavailable"), ("Primary", "Account is done for day")]
    path.write_text(line + "\n" + line.replace("Account is done for day", "Conflicting reason"), encoding="utf-8")
    clean = Capture.model_validate(capture(failed))
    attach_broker_events(clean, [path])
    assert clean.rows[0].broker_event is None
