"""Check recorded native protection after replay, without changing replay evidence."""
from collections import defaultdict
from decimal import Decimal
from types import SimpleNamespace

from .execution import protection_bracket
from .multicharts_audit import row_identity, stamp
from .multicharts_audit_contract import AUDITS, PROTECTION
from .multicharts_signals import history_covers
from .strategy import EntryProtection


def _plan(chart, mapping, opening, closing, tick):
    """Only Noise has both distances fixed before any market data is observed."""
    spec = AUDITS[chart.strategy]
    if not mapping or mapping.get("strategy") != spec.strategy_id:
        return
    if spec.strategy_id == "noise":
        values = mapping.get("values", {})
        if (not {"stop_loss_points", "reward_risk", "contracts_per_trade"} <= values.keys()
                or not {"StopLossPoints", "RewardRisk", "ContractsPerTrade"} <= chart.inputs.keys()):
            return
        stop = Decimal(values["stop_loss_points"])
        reward = Decimal(values["reward_risk"])
        if (stop != Decimal(chart.inputs["StopLossPoints"]) or reward != Decimal(chart.inputs["RewardRisk"])
                or values["contracts_per_trade"] != opening["quantity"]
                or int(chart.inputs["ContractsPerTrade"]) != opening["quantity"]):
            return
        return EntryProtection(stop_distance=stop, target_distance=stop * reward)
    # Relative Strength and Twin use market-dependent distances. Only use a
    # qualified native level, never the simulated exit fill (which can gap).
    if (spec.strategy_id not in ("relative_strength", "twin_continuation")
            or opening["qualification"] != "qualified" or closing["qualification"] != "qualified"
            or not closing.get("level") or Decimal(str(opening["actual_price"])) % tick):
        return
    direction = 1 if opening["side"] == "Buy" else -1
    delta = direction * (Decimal(closing["level"]) - Decimal(str(opening["price"])))
    if delta % tick:
        return
    if closing["signal"] == "Stop Loss" and delta < 0:
        return EntryProtection(stop_distance=-delta)
    if closing["signal"] == "Profit Target" and delta > 0:
        return EntryProtection(target_distance=delta)


def _midpoint_anchor(entry, exit_order, related, plan, tick, side):
    """Accept an alternate half-tick tie only with a corroborating cancelled leg."""
    stop = exit_order.name == "Stop Loss"
    siblings = [o for o in related if o.name == ("Profit Target" if stop else "Stop Loss")
                and entry.final <= o.generated <= exit_order.final]
    if len(siblings) != 1:
        return
    sibling = siblings[0]
    price = sibling.limit if stop else sibling.stop
    if (sibling.manual or sibling.bindings or sibling.broker_event or not sibling.broker_id
            or sibling.workspace != entry.workspace or sibling.oco != exit_order.oco
            or sibling.kind != ("Limit" if stop else "Stop") or sibling.role != "Exit"
            or sibling.side != side or sibling.quantity != entry.filled or price is None
            or sibling.state != "Cancelled" or sibling.filled or not sibling.final
            or sibling.final < exit_order.final):
        return
    direction = 1 if entry.side == "Buy" else -1
    anchor = Decimal(str(price)) + direction * (-plan.target_distance if stop else plan.stop_distance)
    if anchor % tick == 0 and abs(anchor - Decimal(str(entry.price))) == tick / 2:
        return anchor, sibling.id


def _check(row, entry, order, chart, plan, tick, related, trade):
    stop = order.name == "Stop Loss"
    field, kind = ("stop", "Stop") if stop else ("limit", "Limit")
    side = "Sell" if entry.side == "Buy" else "Buy"
    price = Decimal(str(entry.price))
    position = SimpleNamespace(side="long" if entry.side == "Buy" else "short", entry_fill_price=price)
    level_field = "stop_price" if stop else "target_price"
    level = getattr(protection_bracket(plan, position, tick), level_field)
    submitted = getattr(order, field)
    terms = dict(entry_id=entry.id, entry_generated=stamp(entry.generated), entry_price=entry.price,
                 configuration=chart.observation_id, trade=trade, tick=chart.tick,
                 distance=str(plan.stop_distance if stop else plan.target_distance),
                 quantity=entry.filled, filled=entry.filled, role="Exit", kind=kind, side=side,
                 symbol=chart.contract, source="Noise chart inputs" if chart.strategy == "OFB_Noise_Signal"
                 else "Qualified replay distance")
    # Only the equally distant adjacent tick can be a tie. Never use a
    # blanket one-tick tolerance or derive a price from the filled exit.
    uncertain = False
    inward = level + (tick if level < price else -tick)
    if (price % tick == tick / 2 and plan.stop_distance and plan.target_distance
            and plan.stop_distance % tick == plan.target_distance % tick == 0
            and submitted is not None and Decimal(str(submitted)) == inward):
        alternative = _midpoint_anchor(entry, order, related, plan, tick, side)
        if alternative:
            position.entry_fill_price, terms["cancelled_sibling_id"] = alternative
            terms["rounded_entry"] = str(position.entry_fill_price)
            level = getattr(protection_bracket(plan, position, tick), level_field)
        else:
            uncertain = True
            row["evidence_gaps"].append("Half-tick entry needs a corroborating cancelled bracket leg")
    terms[field] = float(level)
    row.update(native_protection=terms, basis="Native protection")
    gap = "Named order has no reference declaration"
    if gap in row["evidence_gaps"]:
        row["evidence_gaps"].remove(gap)
    for key in ("role", "side", "kind", "quantity", "filled"):
        if getattr(order, key) != terms[key]:
            row["discrepancies"].append(f"Native {key} expected {terms[key]}, recorded {getattr(order, key)}")
    if submitted is None:
        row["evidence_gaps"].append(f"Missing submitted {field}")
    elif not uncertain and Decimal(str(submitted)) != level:
        row["discrepancies"].append(f"Native {field} expected {level}, recorded {submitted}")


def _eligible(order, event, chart, capture):
    return (not order.manual and not order.bindings and not order.broker_event and order.broker_id
            and order.filled_at and order.in_window(capture.start, capture.end)
            and order.profile == chart.profile and order.account == chart.account
            and order.workspace == chart.workspace and order.symbol == chart.contract
            and order.strategy == chart.strategy and order.name == event["signal"]
            and order.generated >= chart.effective and (not chart.until or order.final < chart.until))


def review_native_exits(capture, orders, conflicts, rows, source, report):
    """Require one observed entry and exit for the same independent replay trade."""
    if capture.warnings or not any(b.replay for b in source.books):
        return
    blocked = {key[:2] for key in conflicts}
    physical = {}
    grouped = defaultdict(list)
    for o in orders.values():
        physical[o.profile, o.account, o.id, stamp(o.generated)] = o
        grouped[o.profile, o.account, o.symbol].append(o)
    findings = {row_identity(r): r for r in rows}
    trades = defaultdict(list)
    for event in report["rows"]:
        if event.get("qualification") and event.get("trade") is not None:
            trades[event["book"], event["trade"]].append(event)
    for (index, trade), legs in trades.items():
        if len(legs) != 2 or any(len(e["orders"]) != 1 for e in legs):
            continue
        opening, closing = legs
        book = source.books[index]
        chart = book.chart
        if (not book.replay or chart.legacy_history or not chart.tick or not chart.effective
                or book.replay["qualification"]["state"] not in ("qualified", "provisional", "unqualified strategy")
                or not chart.workspace or not chart.account or not chart.contract
                or (chart.profile, "") in blocked or (chart.profile, chart.account) in blocked
                or opening["role"] != "Entry" or closing["role"] != "Exit"
                or opening["signal"] not in AUDITS[chart.strategy].entries
                or closing["signal"] not in PROTECTION or closing["signal"] not in AUDITS[chart.strategy].native
                or closing["quantity"] != opening["quantity"]
                or opening.get("provisional", opening["finding"]) != "Matched"
                or closing.get("provisional", closing["finding"]) not in {
                    "Matched", "Wrong direction", "Wrong quantity", "Wrong terms", "Execution model difference"}):
            continue
        keys = [(chart.profile, e["orders"][0]["account"], e["orders"][0]["id"],
                 e["orders"][0]["generated"]) for e in legs]
        if any(k not in findings for k in keys):
            continue
        entry, order = (physical[k] for k in keys)
        if (not _eligible(entry, opening, chart, capture) or not _eligible(order, closing, chart, capture)
                or entry.price is None or entry.final > order.generated or entry.final >= order.final
                or not history_covers(capture, chart.profile, chart.account, entry.final)
                or findings[keys[0]]["discrepancies"]):
            continue
        account = grouped[chart.profile, chart.account, chart.contract]
        related = [o for o in account if o.strategy == chart.strategy]
        if any(o is not entry and o is not order and o.filled and o.generated <= order.final
               and (o.strategy == chart.strategy or o.manual or not o.strategy or o.broker_event)
               and (not o.final or o.final >= entry.final) for o in account):
            continue
        tick = Decimal(str(chart.tick))
        if Decimal(str(entry.price)) * entry.filled % tick:
            continue
        plan = _plan(chart, book.replay.get("mapping"), opening, closing, tick)
        if plan:
            _check(findings[keys[1]], entry, order, chart, plan, tick, related, trade)
