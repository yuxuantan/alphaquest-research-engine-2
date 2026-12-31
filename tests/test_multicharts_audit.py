from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest.multicharts_audit import Capture, PLAN_FIELDS, reconcile


def order(**updates):
    return dict(dict(
        id=17, broker_id="A-17", account="Primary", profile="Paper", strategy="RS", workspace="Test",
        name="long", manual=False, symbol="MNQZ6", chart_symbol="NQ", quantity=2, filled=2, price=120,
        limit=None, kind="Market", side="Buy", role="Entry", state="Filled",
        generated="2026-12-07T12:00:00Z", final="2026-12-07T12:00:04Z", bindings=[],
        declaration=dict(side="Buy", role="Entry", kind="Market", source_sha256="a"*64)), **updates)


def capture(*rows):
    return dict(format="alphaquest-multicharts-orders-v1", start="2026-12-07T00:00:00Z",
                end="2026-12-08T00:00:00Z", captured="2026-12-08T00:00:03Z",
                profiles=[dict(name="Paper", accounts=["Primary", "Follower", "Idle"], connection="Connected")],
                warnings=[], rows=list(rows))


def binding(**updates):
    return dict(dict(role="follower", signal="long", instance="chart", logical_order="chart/1/long",
                     symbol="MNQZ6", quantity=2, kind="Market", side="Buy", limit=None,
                     intervention=False, destination="Paper|Follower", episode="chart/1", expected_buys=2,
                     expected_sells=2, follower_buys=2, follower_sells=2, route_review=False), **updates)


def audit(*rows, csv=""):
    return reconcile(Capture.model_validate(capture(*rows)), csv)


def plan(*rows):
    return "\n".join([",".join(PLAN_FIELDS), *rows])


EXPECTED = "Paper,Primary,RS,long,MNQZ6,Buy,2,2026-12-07T11:00:00Z,2026-12-07T13:00:00Z"


def test_all_accounts_exact_dedup_boundary_and_unknowns():
    normal = order()
    result = audit(normal, deepcopy(normal),
                   order(account="Follower", manual=True, name="", strategy="Manual Trading", declaration=None),
                   order(id=18, generated="2026-12-06T23:59:59Z"),
                   order(id=19, final=None, filled=1, state="PartiallyFilled"),
                   order(id=20, generated="2026-12-08T00:00:00Z", final=None),
                   order(id=21, generated="2026-12-06T12:00:00Z", final="2026-12-06T13:00:00Z"))
    assert (result["filled_orders"], result["matched"], result["review"], result["duplicates"]) == (3, 2, 2, 1)
    assert len(result["accounts"]) == 3
    assert {r["order_id"] for r in result["rows"]} == {17, 18, 19}
    assert audit(normal, order(chart_symbol="MNQZ6"))["duplicates"] == 1
    conflicted = audit(normal, order(filled=1))
    assert conflicted["filled_orders"] == 0 and conflicted["conflicts"][0]["order_id"] == 17


def test_fill_completion_window_and_partial_execution_clocks():
    before = "2026-12-06T23:15:00Z"
    start, end = "2026-12-07T00:00:00Z", "2026-12-08T00:00:00Z"
    result = audit(order(id=1, generated=before, final=start),
                   order(id=2, generated=before, final="2026-12-07T23:59:59.999999Z"),
                   order(id=3, generated=start, final=end),
                   order(id=4, generated=before, state="Cancelled", filled=1),
                   order(id=5, generated=start, state="Cancelled", filled=1),
                   order(id=6, generated=before, state="PartiallyFilled", filled=1, final=None))
    assert {r["order_id"] for r in result["rows"] if r["in_window"]} == {1, 2, 5}
    assert {r["order_id"] for r in result["rows"] if r["filled_at"]} == {1, 2, 3}
    assert result["filled_orders"] == 3
    resting = order(generated=before, kind="Stop", declaration=None)
    assert audit(resting, csv=plan(EXPECTED))["matched"] == 1
    after = audit(order(final=end), csv=plan(EXPECTED))
    assert after["filled_orders"] == 0 and after["expected_findings"][0]["finding"].startswith("Missing")
    assert not after["discrepancies"]


def test_partial_fill_across_csv_boundary_has_no_known_execution_time():
    partial = order(state="Cancelled", filled=1)
    expected = EXPECTED.replace("Buy,2", "Buy,1")
    assert not audit(partial, csv=plan(expected))["expected_findings"]
    for edge in ("11:00:00", "13:00:00"):
        result = audit(partial, csv=plan(expected.replace(edge, "12:00:02")))
        assert result["filled_orders"] == 1
        assert result["expected_findings"][0]["finding"] == "Ambiguous expected execution"
        assert "Ambiguous expected execution" in result["rows"][0]["evidence_gaps"]


def test_declared_side_role_type_partial_rejection_and_price():
    result = audit(order(side="Sell", role="Exit", kind="Limit", limit=121),
                   order(id=18, filled=1, state="Cancelled"),
                   order(id=19, filled=0, price=None, state="Rejected"),
                   order(id=20, filled=0, price=None, kind="Stop", state="Cancelled"))
    assert len(result["rows"]) == result["discrepancies"] == 3
    assert len(result["rows"][0]["discrepancies"]) == 4


def test_missing_account_preserves_rejections_and_leaves_fills_unassigned():
    rejected = order(account="", filled=0, price=None, state="Rejected")
    result = audit(order(), rejected, {**rejected, "chart_symbol": "MNQZ6"}, order(id=18, account=None),
                   csv=plan(EXPECTED, EXPECTED.replace("Primary", "Follower")))
    assert result["matched"] == 1 and result["duplicates"] == 1
    assert len(result["accounts"]) == 3 and all(a["account"] for a in result["accounts"])
    unknown = [r for r in result["rows"] if not r["account"]]
    assert len(unknown) == 2 and all(r["status"] != "Matched" for r in unknown)
    assert all("MultiCharts did not identify an account for this order" in r["evidence_gaps"] for r in unknown)
    assert "Issued order ended rejected without a fill" in unknown[0]["discrepancies"]
    assert result["expected_findings"][0]["account"] == "Follower"
    assert audit(order(account=None))["review"] == 1


def test_mirror_identity_and_missed_flat_roundtrip():
    b = binding(expected_buys=4, expected_sells=4)
    result = audit(order(bindings=[b], manual=True, name="", declaration=None),
                   order(id=18, bindings=[binding(role="leader", quantity=4, expected_buys=4, expected_sells=4)]),
                   order(id=19, bindings=[binding(), binding(logical_order="chart/2/long")]))
    assert result["rows"][0]["basis"] == "Router follower"
    assert result["matched"] == result["discrepancies"] == result["review"] == 1
    assert result["route_findings"] == [dict(destination="Paper|Follower", episode="chart/1",
        expected_buys=4, expected_sells=4, actual_buys=2, actual_sells=2, status="Follower quantity discrepancy")]


def test_independent_expectations_require_unique_account_signal_and_time():
    result = audit(order(declaration=None), order(account="Other", side="Sell"), csv=plan(
        EXPECTED.replace(",2,", ",1,"), EXPECTED.replace("Primary", "Follower")))
    assert result["discrepancies"] == 2
    assert result["expected_findings"][0]["account"] == "Follower"
    assert any("Expected filled 1" in s for r in result["rows"] for s in r["discrepancies"])
    assert audit(order(declaration=None), csv=plan(EXPECTED))["matched"] == 1
    assert audit(order(), csv=plan(EXPECTED, EXPECTED))["review"] == 1
    with pytest.raises(ValueError, match="window"):
        audit(order(), csv=plan(EXPECTED.replace("T11:00:00Z", "T11:00:00")))


def test_mirrored_protective_exit_uses_bound_role_and_stop():
    b = binding(kind="Stop", side="Sell", stop=121, order_role="Exit")
    row = order(bindings=[b], manual=True, role="Entry", side="Sell", kind="Stop", stop=122)
    r = audit(row)["rows"][0]
    assert r["role"] == "Exit"
    assert r["discrepancies"] == ["Stop differs from accepted price 121.0"]


def test_api_save_reopen_reimport_and_capture_failure(tmp_path, monkeypatch):
    source = capture(order())
    path = tmp_path / "datasets.sqlite3"
    monkeypatch.setattr("alphaquest.multicharts_audit_api.read_local", lambda: Capture.model_validate(source))
    with TestClient(create_app(path)) as client:
        report = client.post("/api/multicharts-audits/capture", json={}).json()
        key = report["id"]
        download = client.get(f"/api/multicharts-audits/{key}?download=true").json()
        assert download["report"] == report
        assert client.post("/api/multicharts-audits/import", json=download["evidence"]).json()["id"] == key
        assert client.post("/api/multicharts-audits/import", json={"capture": source, "expected_csv": "bad"}).status_code == 422
        url = f"/api/multicharts-audits/{key}/notes"
        note = dict(request_id="cca58f28-5aef-40ec-9648-d8fabf912330", order_index=0,
                    state="Investigated", note="Verified broker receipt", reference="Statement 31")
        assert client.post(url, json=note).status_code == 200
        assert len(client.post(url, json=note).json()) == 1
        assert client.post(url, json={**note, "note":"Different"}).status_code == 409
        assert client.post(url, json={**note, "order_index":99}).status_code == 404
        assert client.post(url, json={**note, "note":"  "}).status_code == 422
    with TestClient(create_app(path)) as client:
        assert len(client.get("/api/multicharts-audits").json()) == 1
        assert client.get(f"/api/multicharts-audits/{key}").json()["matched"] == 1
        download = client.get(f"/api/multicharts-audits/{key}?download=true").json()
        assert download["review_notes"][0]["reference"] == "Statement 31" and download["report"] == report
