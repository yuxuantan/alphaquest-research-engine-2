"""Optional evidence for fill messages. Never infer ownership from a nearby fill."""
from datetime import timedelta
from decimal import Decimal
import re
from typing import Literal

from .multicharts_audit import Capture, Order, Record
from .multicharts_signals import frames, same_signal


class Terms(Record):
    chart: int
    strategy_id: str | None
    resolution: str | None
    currency: str | None
    instrument_currency: int
    point_value: float | None


class Fill(Order):
    terms: Terms | None = None


class FillCapture(Capture):
    format: Literal["alphaquest-multicharts-fills-v2"]
    rows: list[Fill]

    @classmethod
    def from_reader(cls, payload):
        for row, terms in zip(payload["rows"], payload.pop("terms"), strict=True):
            row["terms"] = terms
        return cls.model_validate(payload)


def physical(o):
    return o.profile, o.account or "", o.id, o.generated


def route(o):
    if not o.bindings:
        return None
    keys = {(b.role, b.instance, b.episode, b.logical_order, b.signal, b.order_role) for b in o.bindings}
    if len(keys) != 1 or any(b.intervention or b.route_review or b.side != o.side
                             or b.symbol != o.symbol for b in o.bindings):
        return None
    return o.bindings[0]


def origin(o, rows):
    """Follower context comes only from the same physical ticket's verified leader."""
    link = route(o)
    if not link or link.role != "follower":
        return o if not o.manual and (link or not o.bindings) else None
    matches = [r for r in rows if not r.manual and r.symbol == o.symbol and r.side == o.side
               and (b := route(r)) and b.role == "leader" and b.instance == link.instance
               and b.logical_order == link.logical_order and b.episode == link.episode
               and b.signal == link.signal and b.order_role == link.order_role
               and (not link.leader_account or link.leader_account == r.account)
               and (not link.leader_profile or link.leader_profile == r.profile)]
    return matches[0] if len(matches) == 1 else None


def scope(o):
    if not o.account or not o.symbol:
        return None
    account = o.profile, o.account, o.symbol
    link = route(o)
    if link:
        return (*account, "router", link.instance, link.episode, link.role)
    t = getattr(o, "terms", None)
    if (o.bindings or o.manual or not o.strategy or o.strategy == "Manual Trading" or not o.workspace or not t
            or t.chart <= 0 or not t.strategy_id or t.strategy_id in {"-1", "0"}):
        return None
    return (*account, "native", o.workspace, t.chart, t.strategy_id, o.strategy)


def role_of(o):
    link = route(o)
    return link.order_role if link else o.role


def entry_for(exit_order, rows):
    """Only single-entry trades. Multiple exit orders can reduce the same entry."""
    key = scope(exit_order)
    if not key or role_of(exit_order) != "Exit":
        return None
    group = [o for o in rows if o.filled and scope(o) == key]
    # A correction or a combined reversal may share the episode but have no single role.
    if exit_order.bindings:
        link = route(exit_order)
        if any((o.profile, o.account, o.symbol) == key[:3] and not route(o)
               and any(b.instance == link.instance and b.episode == link.episode for b in o.bindings)
               for o in rows):
            return None
    active, remaining, last = None, 0, None
    for o in sorted(group, key=lambda r: (r.final is None, r.final, r.id)):
        if (o.price is None or o.side not in ("Buy", "Sell") or not 0 < o.filled <= o.quantity
                or (o.final and o.final < o.generated)
                or (last and last == o.final)):
            return None
        if role_of(o) == "Entry":
            if active or not o.final or o.state not in {"Filled", "Cancelled"}:
                return None
            if o.state == "Filled" and o.filled != o.quantity:
                return None
            active, remaining = o, o.filled
        elif role_of(o) == "Exit":
            if not active:
                # A previous day's unmatched close cannot explain a subsequent exit.
                if physical(o) == physical(exit_order) or o.bindings:
                    return None
                last = o.final
                continue
            if o.side == active.side or o.filled > remaining or o.generated < active.generated:
                return None
            if physical(o) == physical(exit_order):
                if not o.final and sum(x.final is None for x in group) != 1:
                    return None
                if o.final and sum(x.final == o.final for x in group) != 1:
                    return None
                return active
            remaining -= o.filled
            if not remaining:
                active = None
        else:
            return None
        last = o.final
    return None


def decision(order, rows, log):
    if not order or not log or log.issues or not order.account or not order.symbol:
        return None
    # SDK and recorder timestamp submission separately. This is a bounded
    # eligibility window, never a nearest-time or nearest-price winner.
    def compatible(e, o):
        return (not o.manual and (e.profile, e.account, e.contract or e.symbol, e.strategy)
                == (o.profile, o.account, o.symbol, o.strategy)
                and e.at - timedelta(seconds=1) <= o.generated <= e.at + timedelta(seconds=15)
                and same_signal(e, o) and (e.side, e.role, e.kind, e.quantity) == (o.side, o.role, o.kind, o.quantity)
                and (e.stop is None or e.stop == o.stop) and (e.limit is None or e.limit == o.limit))

    matches = [(e, group, valid) for group, valid in frames(log) for e in group
               if e.action == "order" and compatible(e, order)]
    if len(matches) != 1:
        return None
    e, group, valid = matches[0]
    if not valid or e.reversal or sum(compatible(e, o) for o in rows) != 1:
        return None
    return e, group


def number(value):
    return f"{value:.8f}".rstrip("0").rstrip(".")


def usd_value(source):
    t = getattr(source, "terms", None)
    if (not t or t.currency != "USD" or not t.point_value or t.point_value <= 0
            or not source.symbol or source.chart_symbol != source.symbol):
        return None
    # ITC_StrategyInfo can return MCSC_NONE (0) for dated Rithmic contracts.
    # Require both the exact contract and its published multiplier in this case.
    future = re.fullmatch(r"(MNQ|NQ)[HMUZ]\d{1,4}", source.symbol)
    if future and t.point_value != {"MNQ": 2, "NQ": 20}[future[1]]:
        return None
    if t.instrument_currency == 1 or (t.instrument_currency == 0 and future):
        return Decimal(str(t.point_value))
    return None


def plan(entry, evidence, value):
    if not evidence or not entry.price:
        return None, None
    e, group = evidence
    if e.role != "Entry" or e.position or sum(x.role == "Entry" for x in group) != 1:
        return None, None
    sign = 1 if entry.side == "Buy" else -1
    base = Decimal(str(entry.price))
    levels = {"Stop": [], "Limit": []}
    for leg in group:
        if leg.action == "order" and leg.role == "Exit" and leg.side != e.side and leg.quantity == e.quantity:
            if leg.kind in levels:
                levels[leg.kind].append(leg.stop if leg.kind == "Stop" else leg.limit)
        elif (leg.action == "native" and leg.mode == "PerContract" and value and leg.amount
              and leg.amount > 0 and leg.name in {"StopLoss", "ProfitTarget"}):
            stop = leg.name == "StopLoss"
            levels["Stop" if stop else "Limit"].append(
                base + (-sign if stop else sign) * Decimal(str(leg.amount)) / value)
    def distance(kind, direction):
        prices = levels[kind]
        if len(prices) == 1 and prices[0] is not None:
            points = direction * (Decimal(str(prices[0])) - base)
            if points > 0:
                return points
        return None
    return distance("Stop", -sign), distance("Limit", sign)


def details(order, rows, log):
    """Return additional verified context, keeping measured and planned amounts separate."""
    source = origin(order, rows)
    terms = getattr(source, "terms", None)
    evidence = decision(source, rows, log)
    label = terms.resolution if terms else None
    lines = []
    if evidence:
        e, _ = evidence
        label = label or (f"{e.minutes}m" if e.minutes else None)
        context = " | ".join(" ".join(x.split())[:128] for x in (e.trigger, e.diagnostics) if x)
        if context:
            lines.append(("Leader: " if source is not order else "") + context)
    if label:
        lines.insert(0, "Timeframe " + " ".join(label.split())[:32])
    if not order.price or order.side not in ("Buy", "Sell") or not 0 < order.filled <= order.quantity:
        return lines
    entry = order if role_of(order) == "Entry" else entry_for(order, rows)
    if not entry:
        return lines
    original = source if entry is order else origin(entry, rows)
    value = usd_value(original)
    sign = 1 if entry.side == "Buy" else -1
    base = Decimal(str(entry.price))
    # Never project a leader's bracket onto a follower's different fill or allocation.
    match = evidence if order is entry else decision(original, rows, log)
    risk, reward = plan(entry, match, value) if original is entry else (None, None)
    if order is entry:
        parts = []
        if risk:
            parts.append(f"Stop {number(base - sign * risk)}")
            if value:
                parts.append(f"Risk USD {risk * value * entry.filled:.2f}")
        if reward:
            parts.append(f"Target {number(base + sign * reward)}")
            if value:
                parts.append(f"Reward USD {reward * value * entry.filled:.2f}")
        if risk and reward:
            parts.append(f"{reward / risk:.2f}R")
        if parts:
            lines.append("Plan | " + " | ".join(parts))
    else:
        points = sign * (Decimal(str(order.price)) - base)
        parts = [f"Entry {number(base)}", f"{points:+.4f} pts"]
        if value and value == usd_value(source):
            parts.append(f"Gross USD {points * value * order.filled:+.2f}")
        if risk:
            parts.append(f"{points / risk:+.2f}R")
        if order.final and order.state == entry.state == "Filled" and order.final > entry.final:
            parts.append("Held " + str(timedelta(seconds=int((order.final - entry.final).total_seconds()))))
        lines.append("Exit order | " + " | ".join(parts))
    return lines
