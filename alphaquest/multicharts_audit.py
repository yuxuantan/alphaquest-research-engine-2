"""Reconcile retained MultiCharts order fills with issued signal and route evidence."""
import csv
import io
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StrictInt


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


Text = Annotated[str, Field(min_length=1, max_length=2048)]


class Binding(Record):
    role: Literal["leader", "follower"]
    instance: Text
    signal: Text
    logical_order: Text
    quantity: StrictInt | None
    side: Literal["Buy", "Sell"] | None
    symbol: str | None
    kind: str | None
    limit: float | None
    stop: float | None = None
    order_role: str | None = None
    intervention: StrictBool
    destination: Text
    episode: Text
    expected_buys: StrictInt
    expected_sells: StrictInt
    follower_buys: StrictInt
    follower_sells: StrictInt
    route_review: StrictBool
    allocated_fill: StrictInt | None = Field(default=None, exclude_if=lambda v: v is None)
    ticket_filled: StrictInt | None = Field(default=None, exclude_if=lambda v: v is None)
    leader_account: str | None = Field(default=None, exclude_if=lambda v: v is None)
    leader_profile: str | None = Field(default=None, exclude_if=lambda v: v is None)
    allocation: str | None = Field(default=None, exclude_if=lambda v: v is None)
    leader_filled: StrictInt | None = Field(default=None, exclude_if=lambda v: v is None)
    follower_state: str | None = Field(default=None, exclude_if=lambda v: v is None)
    follower_pending: StrictBool | None = Field(default=None, exclude_if=lambda v: v is None)


class Declaration(Record):
    side: Literal["Buy", "Sell"]
    role: Literal["Entry", "Exit"]
    kind: str
    source_sha256: Annotated[str, Field(pattern="^[0-9a-f]{64}$")]


class BrokerEvent(Record):
    event: Literal["Rejected", "External liquidation"]
    detail: Text
    time: AwareDatetime
    order_number: Text
    file: Text
    line: Annotated[StrictInt, Field(gt=0)]
    line_sha256: Annotated[str, Field(pattern="^[0-9a-f]{64}$")]


class Order(Record):
    id: StrictInt
    profile: Text
    # MultiCharts can reject a strategy order before assigning an account.
    account: Annotated[str, Field(max_length=2048)] | None
    strategy: str | None
    workspace: str | None
    name: str | None
    manual: StrictBool
    broker_id: str | None
    symbol: str | None
    chart_symbol: str | None
    side: str
    kind: str
    state: str
    role: str
    quantity: StrictInt
    filled: Annotated[StrictInt, Field(ge=0)]
    price: float | None
    limit: float | None
    generated: AwareDatetime
    final: AwareDatetime | None
    bindings: list[Binding]
    declaration: Declaration | None = None
    stop: float | None = None
    broker_event: BrokerEvent | None = Field(default=None, exclude_if=lambda value: value is None)
    oco: str | None = Field(default=None, exclude_if=lambda v: v is None)

    @property
    def filled_at(self):
        """SDK completion marks the last fill only for a fully filled order."""
        return self.final if self.state == "Filled" and self.filled == self.quantity > 0 else None

    def crosses_window(self, start, end):
        # Partial/cancelled quantities have no execution clock. Require the
        # whole lifetime in the window before counting those orders.
        return (self.filled_at or self.generated) < start or (self.final is not None and self.final >= end)

    def in_window(self, start, end):
        return self.final is not None and not self.crosses_window(start, end)


class Profile(Record):
    name: Text
    accounts: list[Text]
    retained_accounts: list[Text] = Field(default_factory=list)
    connection: str
    history_from: dict[str, AwareDatetime] | None = Field(default=None, exclude_if=lambda v: v is None)


class SignalEvent(Record):
    run: Text
    at: AwareDatetime
    sequence: Annotated[StrictInt, Field(gt=0)]
    action: Literal["begin", "order", "native", "complete", "fault"]
    instance: str | None
    profile: str | None
    account: str | None
    symbol: str
    contract: str | None = None
    strategy: Text
    bar: Text
    number: StrictInt
    minutes: Annotated[StrictInt, Field(ge=0, le=1440)]
    legacy: StrictBool = False
    reversal: StrictBool = False
    preview: StrictBool = False
    mirroring: StrictBool = False
    position: StrictInt = 0
    name: str | None = None
    wire: str | None = None
    logical: str | None = None
    timing: Literal["next", "close"] | None = None
    side: Literal["Buy", "Sell"] | None = None
    role: Literal["Entry", "Exit"] | None = None
    kind: str | None = None
    quantity: StrictInt = 0
    stop: float | None = None
    limit: float | None = None
    amount: float | None = None
    mode: str | None = None
    trigger: str | None = Field(default=None, exclude_if=lambda v: v is None)
    diagnostics: str | None = Field(default=None, exclude_if=lambda v: v is None)


class SignalLog(Record):
    events: list[SignalEvent]
    issues: list[str]


class Capture(Record):
    format: Literal["alphaquest-multicharts-orders-v1"]
    start: AwareDatetime
    end: AwareDatetime
    captured: AwareDatetime
    profiles: Annotated[list[Profile], Field(min_length=1)]
    warnings: list[str]
    rows: list[Order]
    signal_log: SignalLog | None = Field(default=None, exclude_if=lambda v: v is None)


def stamp(t):
    return t.astimezone(timezone.utc).isoformat().replace("+00:00", "Z") if t else None


def physical(profile, account, number, generated):
    return (profile, account if (account or "").strip() else "", number, generated)


def row_identity(row):
    return physical(row["profile"], row["account"], row["order_id"], row["generated"])


def review_order(o, start, end):
    problems, gaps = [], []
    if not (o.account or "").strip():
        gaps.append("MultiCharts did not identify an account for this order")
    signal = strategy = None
    basis = "Unattributed"
    if o.bindings:
        identities = {(b.logical_order, b.signal, b.instance, b.role) for b in o.bindings}
        if len(identities) != 1:
            gaps.append("Multiple logical owners for this physical order")
        else:
            _, signal, strategy, role = next(iter(identities))
            basis = "Router " + role
            for b in o.bindings:
                if b.intervention:
                    gaps.append("Router recorded a correction or external intervention")
                for label, expected, actual in [
                    ("Side", b.side, o.side), ("Quantity", b.quantity, o.quantity),
                    ("Contract", b.symbol, o.symbol), ("Order type", b.kind, o.kind)
                ]:
                    if expected is None:
                        gaps.append(f"Missing accepted {label.lower()}")
                    elif expected != actual:
                        problems.append(f"{label} differs from accepted terms ({expected} expected, {actual} recorded)")
                # Unmanaged follower exits appear as manual entries in the SDK.
                if role == "leader" and b.order_role and b.order_role != o.role:
                    problems.append(f"Expected {b.order_role} order, recorded {o.role}")
                for name in ("limit", "stop"):
                    price, observed = getattr(b, name), getattr(o, name)
                    if price is not None and (observed is None or not math.isclose(price, observed, rel_tol=1e-14)):
                        problems.append(f"{name.title()} differs from accepted price {price}")
    elif not o.manual and o.strategy and o.strategy != "Manual Trading" and o.name:
        signal, strategy, basis = o.name, o.strategy, "MultiCharts strategy order"
        if o.declaration:
            for field in ("side", "role", "kind"):
                wanted, observed = getattr(o.declaration, field), getattr(o, field)
                if wanted != observed:
                    problems.append(f"Signal declares {field} {wanted}, recorded {observed}")
        else:
            gaps.append("Named order has no reference declaration")
    else:
        gaps.append("No exact issued-signal link")
    if o.quantity < 1 or o.filled > o.quantity or o.state == "Filled" and o.filled != o.quantity:
        problems.append("Inconsistent order and fill quantities")
    elif 0 < o.filled < o.quantity:
        (problems if o.final else gaps).append(f"Partial fill ({o.filled} of {o.quantity})")
    if not o.filled:
        problems.append(f"Issued order ended {o.state.lower()} without a fill")
    if not o.broker_id or not o.symbol or o.side not in {"Buy", "Sell"}:
        gaps.append("Incomplete broker identity, instrument or side")
    if o.filled and o.price is None:
        gaps.append("No execution price")
    if o.kind in {"Limit", "StopLimit"} and o.filled:
        if o.limit is None:
            gaps.append("Missing submitted limit")
        elif o.price is not None and (o.side == "Buy" and o.price > o.limit or o.side == "Sell" and o.price < o.limit):
            problems.append("Average execution price violates the submitted limit")
    inside = o.in_window(start, end)
    if not inside:
        gaps.append("Fill completed outside the window" if o.filled_at else
                    "Order lifetime crosses the window or is open; cumulative quantity has no per-fill clock")
    return dict(order_id=o.id, broker_id=o.broker_id, profile=o.profile, account=o.account,
                strategy=strategy, signal=signal, workspace=o.workspace, basis=basis, symbol=o.symbol,
                side=o.side, quantity=o.quantity, filled=o.filled, price=o.price, state=o.state,
                role=o.bindings[0].order_role if basis == "Router follower" and o.bindings[0].order_role else o.role,
                generated=stamp(o.generated), final=stamp(o.final), filled_at=stamp(o.filled_at), in_window=inside,
                discrepancies=problems, evidence_gaps=gaps)


PLAN_FIELDS = ("profile", "account", "strategy", "signal", "symbol", "side", "quantity", "from_utc", "until_utc")


def compare_plan(rows, source, start, end, associations=None):
    """One expected execution per account and order. Never assign nearest-time fills."""
    reader = csv.DictReader(io.StringIO(source.lstrip("\ufeff"), newline=""), strict=True)
    if tuple(reader.fieldnames or ()) != PLAN_FIELDS:
        raise ValueError("Expected CSV header: " + ",".join(PLAN_FIELDS))
    expected = []
    grouped = defaultdict(list)
    for i, row in enumerate(rows):
        grouped[(row["profile"], row["account"], row["strategy"], row["signal"])].append(i)
    uses = Counter()
    for n, line in enumerate(reader, 2):
        if set(line) != set(PLAN_FIELDS) or any(not v or not v.strip() for v in line.values()):
            raise ValueError(f"Incomplete expected execution on CSV line {n}")
        line = {k: v.strip() for k, v in line.items()}
        try:
            lo, hi = (datetime.fromisoformat(line[k].replace("Z", "+00:00")) for k in ("from_utc", "until_utc"))
            qty = int(line["quantity"])
            if lo.tzinfo is None or hi.tzinfo is None or not start <= lo < hi <= end or qty < 1 or line["side"] not in ("Buy", "Sell"):
                raise ValueError
        except ValueError:
            raise ValueError(f"Invalid expected window, side or quantity on CSV line {n}") from None
        key = tuple(line[k] for k in ("profile", "account", "strategy", "signal"))
        candidates = []
        uncertain = False
        for i in grouped[key]:
            row = rows[i]
            # Historical reports and zero-fill failures keep their submission associations.
            if "filled_at" not in row or not row["filled"] or row["filled_at"]:
                if lo <= datetime.fromisoformat(row.get("filled_at") or row["generated"]) < hi:
                    candidates.append(i)
                continue
            # A partial fill may belong to any overlapping plan interval.
            opened = datetime.fromisoformat(row["generated"])
            closed = datetime.fromisoformat(row["final"]) if row["final"] else None
            if opened < hi and (closed is None or closed >= lo):
                candidates.append(i)
                uncertain |= opened < lo or closed is None or closed >= hi
        uses.update(candidates)
        expected.append((line, candidates, qty, uncertain))
    findings = []
    for line, candidates, qty, uncertain in expected:
        ambiguous = uncertain or len(candidates) > 1 or any(uses[i] > 1 for i in candidates)
        if associations is not None:
            associations.append((line, None if ambiguous else candidates[0] if candidates else None, ambiguous))
        if not candidates:
            findings.append({**line, "finding": "Missing expected order for this account and signal"})
        elif ambiguous:
            findings.append({**line, "finding": "Ambiguous expected execution"})
            for i in candidates:
                rows[i]["evidence_gaps"].append("Ambiguous expected execution")
        else:
            row = rows[candidates[0]]
            if "Named order has no reference declaration" in row["evidence_gaps"]:
                row["evidence_gaps"].remove("Named order has no reference declaration")
            for field, wanted in (("side", line["side"]), ("symbol", line["symbol"]), ("filled", qty)):
                if row[field] != wanted:
                    row["discrepancies"].append(f"Expected {field} {wanted}, recorded {row[field]}")
    for i, row in enumerate(rows):
        if i not in uses and row["filled"] and ("filled_at" not in row or row["in_window"]):
            row["discrepancies"].append("Execution absent from supplied account/signal plan")
    return findings


def annotate_manual_closes(capture, seen, conflicts, rows):
    """Identify plausible flattening of complete observed positions, without assigning a signal."""
    from .multicharts_signals import history_covers

    def is_close(o):
        return (o.manual and o.name == "Close Position" and not o.bindings and not o.broker_event
                and o.role == "Exit" and o.filled and o.account and o.symbol)

    scopes = {(o.profile, o.account, o.symbol) for o in seen.values() if is_close(o)}
    if not scopes:
        return
    blocked = {key[:2] for key in conflicts}
    grouped = defaultdict(list)
    for o in seen.values():
        if o.filled:
            if not o.symbol or not o.account:
                blocked.add((o.profile, o.account or ""))
            grouped[o.profile, o.account, o.symbol].append(o)
    by_order = {(r["profile"], r["account"], r["order_id"], r["generated"]): r for r in rows}
    for profile, account, symbol in scopes:
        entries = []
        trusted = (not capture.warnings and (profile, account) not in blocked and (profile, "") not in blocked
                   and history_covers(capture, profile, account, capture.start))
        fills = grouped[profile, account, symbol]
        completions = Counter(o.final for o in fills)
        for o in sorted(fills, key=lambda item: item.final or item.generated):
            row = by_order.get((profile, account, o.id, stamp(o.generated)))
            trusted = (trusted and row is not None and row["in_window"] and o.generated >= capture.start and o.state == "Filled"
                       and o.filled == o.quantity and o.side in {"Buy", "Sell"} and bool(o.broker_id)
                       and not o.broker_event and not any(b.role != "leader" or b.intervention for b in o.bindings))
            if is_close(o) and row:
                row["basis"] = "Manual position close"
                if (trusted and completions[o.final] == 1 and entries
                        and all(e.final < o.generated and e.side != o.side for e in entries)
                        and sum(e.filled for e in entries) == o.filled):
                    row["possible_entries"] = [dict(order_id=e.id, signal=e.name, strategy=e.strategy,
                        filled=e.filled, final=stamp(e.final)) for e in entries]
                    entries.clear()
                else:
                    trusted = False
            elif not trusted or o.manual or not o.strategy or not o.name:
                trusted = False
            elif o.role == "Entry" and (not entries or o.side == entries[0].side):
                entries.append(o)
            elif o.role == "Exit":
                closed = [e for e in entries if e.strategy == o.strategy and e.workspace == o.workspace
                          and e.side != o.side and e.final < o.final]
                if sum(e.filled for e in closed) != o.filled:
                    trusted = False
                else:
                    entries = [e for e in entries if e not in closed]
            else:
                trusted = False


def reconcile(capture: Capture, expected_csv="", performance=None, *, progress=None):
    start, end = capture.start, capture.end
    if start >= end or capture.captured < end:
        raise ValueError("Capture must have a positive window ending by its capture time")
    seen, rows, duplicates = {}, [], 0
    conflicts = set()
    routes = {}
    accounts = {(p.name, a) for p in capture.profiles for a in (*p.accounts, *p.retained_accounts)}
    for order in capture.rows:
        if order.final and order.final < order.generated:
            raise ValueError("Order completion precedes generation")
        if order.generated >= end or order.final and order.final < start:
            continue
        account = order.account if (order.account or "").strip() else ""
        if account:
            accounts.add((order.profile, account))
        key = (order.profile, account, order.id, order.generated)
        if key in seen:
            # The SDK exposes the same mapped order in both chart-symbol views.
            # Preserve both source rows. Only the display alias may differ.
            if seen[key].model_dump(exclude={"chart_symbol"}) == order.model_dump(exclude={"chart_symbol"}):
                duplicates += 1
            else:
                conflicts.add(key)
            continue
        seen[key] = order
    for key, order in seen.items():
        if key in conflicts:
            continue
        if not order.filled and (order.manual and not order.bindings or order.state not in {"Rejected", "Ignored"} and
                not (order.kind == "Market" and order.state == "Cancelled")):
            continue
        rows.append(review_order(order, start, end))
        for b in order.bindings:
            if (b.expected_buys, b.expected_sells) != (b.follower_buys, b.follower_sells):
                key = (b.destination, b.episode)
                routes[key] = dict(destination=b.destination, episode=b.episode,
                    expected_buys=b.expected_buys, expected_sells=b.expected_sells,
                    actual_buys=b.follower_buys, actual_sells=b.follower_sells,
                    status="Review route intervention" if b.route_review else "Follower quantity discrepancy")
    rows.sort(key=lambda r: (r["final"] or r["generated"], r["profile"], r["account"] or "", r["order_id"]))
    findings = compare_plan(rows, expected_csv, start, end) if expected_csv else []
    annotate_manual_closes(capture, seen, conflicts, rows)
    performance_report = None
    if performance is not None:
        from .multicharts_native_review import review_native_exits
        from .multicharts_performance import compare_reports
        orders = {k: o for k, o in seen.items() if k not in conflicts}
        performance_report = compare_reports(performance, capture, orders, conflicts, progress)
        review_native_exits(capture, orders, conflicts, rows, performance, performance_report)
    for row in rows:
        for name in ("evidence_gaps", "discrepancies"):
            row[name] = list(dict.fromkeys(row[name]))
        row["status"] = "Discrepancy" if row["discrepancies"] else "Needs review" if row["evidence_gaps"] else "Matched"
    totals = Counter(r["status"] for r in rows)
    report = dict(start=stamp(start), end=stamp(end), captured=stamp(capture.captured),
                accounts=[dict(profile=p, account=a) for p, a in sorted(accounts)],
                profiles=[p.model_dump(mode="json") for p in capture.profiles],
                warnings=capture.warnings, duplicates=duplicates, rows=rows, expected_findings=findings,
                route_findings=list(routes.values()), conflicts=[
                    dict(profile=p, account=a, order_id=i, generated=stamp(t)) for p,a,i,t in sorted(conflicts)],
                matched=totals["Matched"], review=totals["Needs review"], discrepancies=totals["Discrepancy"],
                filled_orders=sum(bool(r["filled"] and r["in_window"]) for r in rows))
    if performance_report is not None:
        report["performance"] = performance_report
    if capture.signal_log is not None:
        from .multicharts_signals import compare_signals
        report["automatic"] = compare_signals(capture, {k:o for k,o in seen.items() if k not in conflicts}, conflicts)
    return report
