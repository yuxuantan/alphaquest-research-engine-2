"""Compare complete independently simulated histories. No broker evidence is accepted."""
from decimal import Decimal
from itertools import zip_longest

FIELDS = ("trade", "role", "signal", "side", "quantity", "at", "price")


def gross(legs, multiplier):
    total = Decimal(0)
    positions = {}
    for leg in legs:
        key = leg["trade"]
        if leg["role"] == "Entry":
            positions[key] = leg
        else:
            # The same entry can fund multiple exit legs. Compare each quantity separately.
            entry = positions[key]
            movement = Decimal(str(leg["price"])) - Decimal(str(entry["price"]))
            total += movement * leg["quantity"] * multiplier * (1 if entry["side"] == "Buy" else -1)
    return str(total)


def compare(reference, replay):
    """Compare all legs in source order. A workbook can label its start by the first trade."""
    point = Decimal(replay["settings"]["point_value"])
    tick = Decimal(replay["settings"]["tick_size"])
    rows, failures = [], []
    left, right = reference["events"], replay["events"]
    if not left or not any(e["role"] == "Exit" for e in left):
        failures.append("Need a nonempty independent history with a closed trade")
    if reference["end"] != replay["end"] or reference["start"] < replay["start"]:
        failures.append("Reference period is not covered through the identical final bar")
    if reference["open_trades"] != replay["open_trades"]:
        failures.append("Open positions differ")
    for a, b in zip_longest(left, right):
        differences = []
        if a is None or b is None:
            differences.append("Extra replay leg" if b else "Missing replay leg")
        else:
            differences.extend(k for k in FIELDS if a[k] != b[k])
            if any(Decimal(str(leg["price"])) % tick for leg in (a, b)):
                differences.append("Off tick grid")
        rows.append(dict(reference=a, replay=b, differences=differences))
    cash = [gross(legs, point) for legs in (left, right)]
    if Decimal(cash[0]) != Decimal(cash[1]):
        failures.append("Gross cash differs")
    matched = sum(not r["differences"] for r in rows)
    return dict(reference_sha256=reference["sha256"], start=reference["start"], end=reference["end"],
                reference_legs=len(left), replay_legs=len(right), matched=matched, mismatched=len(rows)-matched,
                reference_gross=cash[0], replay_gross=cash[1], issues=failures,
                exact=not failures and matched == len(rows), rows=rows)
