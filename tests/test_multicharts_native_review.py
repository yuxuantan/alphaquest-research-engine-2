"""Synthetic, hand-priced native Noise orders and independent replay legs."""
from copy import deepcopy
from datetime import timedelta

import pytest

from alphaquest.multicharts_audit import reconcile, stamp
from alphaquest.multicharts_parameters import AUDITS, translate
from alphaquest.multicharts_workbook import PerformanceSource, Workbook
from test_multicharts_audit import order
from test_multicharts_parameters import example
from test_multicharts_reports import source


def noise(*, stop=False, long=False, entry_price=1000, **updates):
    strategy = "OFB_Noise_Signal"
    name, kind = ("Stop Loss", "Stop") if stop else ("Profit Target", "Limit")
    signal, side, reverse = ("NoiseLong", "Buy", "Sell") if long else ("NoiseShort", "Sell", "Buy")
    level = (950 if long else 1050) if stop else (1025 if long else 975)
    entry = order(strategy=strategy, name=signal, side=side, price=entry_price)
    entry["declaration"]["side"] = side
    exit_order = order(id=18, broker_id="A-18", strategy=strategy, name=name, side=reverse, role="Exit",
                       kind=kind, price=level, stop=level if stop else None, limit=None if stop else level,
                       declaration=None, generated="2026-12-07T12:00:05Z", final="2026-12-07T12:05:00Z")
    exit_order.update(updates)
    capture = source(entry, exit_order)
    chart, model = example(AUDITS[strategy])
    chart.account, chart.profile, chart.workspace = "Primary", "Paper", "Test"
    chart.effective = capture.start
    chart.inputs.update(StopLossPoints="50", RewardRisk="0.5", ContractsPerTrade="2")
    mapping = translate(chart, model, chart_bars=True)
    leg = dict(trade=1, at="2026-12-07T12:15:00Z", quantity=2, bar_minutes=15, qualification="provisional")
    result = dict(start=stamp(capture.start), end=stamp(capture.end), open_trades=[], events=[
        dict(leg, role="Entry", signal=signal, kind="Market", price=1002, side=side),
        dict(leg, role="Exit", signal=name, kind=kind, price=level+2, level=str(level+2), side=reverse)])
    replay = dict(mapping=mapping, interval=[result["start"], result["end"]], result=result,
                  qualification=dict(state="provisional", issues=["Synthetic replay"]))
    return capture, PerformanceSource(books=[Workbook(chart=chart, replay=replay)])


def review(capture, performance):
    result = reconcile(capture, performance=performance)
    return next(row for row in result["rows"] if row["order_id"] == 18)


@pytest.mark.parametrize("long", [False, True])
@pytest.mark.parametrize("stop", [False, True])
def test_actual_entry_sets_native_price_and_fill_slippage_is_separate(stop, long):
    c, p = noise(stop=stop, long=long)
    c.rows[1].price += (1 if long else -1) * (-0.25 if stop else 0.25)
    report = reconcile(c, performance=p)
    assert report["matched"] == 2 and not report["review"]
    terms = report["rows"][1]["native_protection"]
    assert terms["entry_price"] == 1000 and terms["quantity"] == 2
    assert terms["stop" if stop else "limit"] == ((950 if long else 1050) if stop else (1025 if long else 975))
    assert report["performance"]["totals"] == {"Needs review": 2}
    assert all(r["provisional"] == "Matched" for r in report["performance"]["rows"])


@pytest.mark.parametrize("updates,field", [
    (dict(limit=975.25, price=975.25), "limit"), (dict(quantity=1, filled=1), "quantity"),
    (dict(side="Sell"), "side"), (dict(kind="Market"), "kind"), (dict(role="Entry"), "role"),
    (dict(stop=1049.75), "stop"),
])
def test_contradictory_submitted_terms(updates, field):
    c, p = noise(stop=field == "stop")
    c.rows[1] = c.rows[1].model_copy(update=updates)
    row = review(c, p)
    assert row["status"] == "Discrepancy"
    assert any(f"Native {field} expected" in message for message in row["discrepancies"])


def test_half_tick_requires_a_consistent_cancelled_sibling():
    c, p = noise(entry_price=1000.125, limit=975.25, price=975.25)
    assert review(c, p)["status"] == "Needs review"
    sibling = c.rows[1].model_copy(update=dict(id=19, broker_id="A-19", name="Stop Loss", state="Cancelled",
        kind="Stop", filled=0, price=None, limit=None, stop=1050.25, final=c.rows[1].final+timedelta(milliseconds=5)))
    c.rows.append(sibling)
    row = review(c, p)
    assert row["status"] == "Matched" and row["native_protection"]["cancelled_sibling_id"] == 19
    assert row["native_protection"]["limit"] == 975.25
    assert reconcile(c, performance=p)["filled_orders"] == 2
    sibling.stop = 1050
    assert review(c, p)["status"] == "Discrepancy"
    sibling.stop = 1050.25
    sibling.state, sibling.filled, sibling.price = "Filled", 2, 1050.25
    assert review(c, p)["status"] == "Needs review"


def test_no_tolerance_for_an_extra_outward_tick_or_limit_violation():
    c, p = noise(entry_price=1000.125, limit=974.75, price=974.75)
    assert review(c, p)["status"] == "Discrepancy"
    c, p = noise(price=975.25)
    assert review(c, p)["discrepancies"] == ["Average execution price violates the submitted limit"]


@pytest.mark.parametrize("case", ["no entry", "manual", "partial", "wrong account", "wrong symbol",
                                  "prior configuration", "overlap", "duplicate", "missing level", "no tick",
                                  "no mapping", "manual intervention", "no history", "entry after submission"])
def test_no_automatic_match_without_unambiguous_evidence(case):
    c, p = noise()
    if case == "no entry":
        c.rows.pop(0)
    elif case == "manual":
        c.rows[0].manual = True
    elif case == "partial":
        c.rows[0].filled, c.rows[0].state = 1, "Cancelled"
    elif case == "wrong account":
        c.rows[1].account = "Follower"
    elif case == "wrong symbol":
        c.rows[1].symbol = "MNQH7"
    elif case == "prior configuration":
        p.books[0].chart.effective = c.rows[0].final
    elif case == "overlap":
        p.books.append(deepcopy(p.books[0]))
    elif case == "duplicate":
        c.rows.append(c.rows[0].model_copy(update=dict(id=19)))
    elif case == "missing level":
        c.rows[1].limit = None
    elif case == "no tick":
        p.books[0].chart.tick = None
    elif case == "no mapping":
        p.books[0].replay.pop("mapping")
    elif case == "manual intervention":
        c.rows.append(c.rows[0].model_copy(update=dict(id=19, strategy=None, manual=True,
            final=c.rows[0].final + timedelta(seconds=1))))
    elif case == "no history":
        c.profiles[0].history_from = None
    elif case == "entry after submission":
        c.rows[0].final = c.rows[1].generated + timedelta(seconds=1)
    assert review(c, p)["status"] == "Needs review"
