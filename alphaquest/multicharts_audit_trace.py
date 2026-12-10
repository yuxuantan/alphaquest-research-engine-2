"""Capture narrowly linked Rithmic terminal evidence while native traces are retained."""
import hashlib
import os
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from .multicharts_audit import BrokerEvent


def attach_broker_events(capture, paths=None):
    by_id = defaultdict(list)
    for order in capture.rows:
        if order.profile.casefold() == "rithmic" and order.final and order.symbol:
            by_id[str(order.id)].append(order)
    if not by_id:
        return
    if paths is None:
        base = Path(os.environ.get("LOCALAPPDATA", "")) / "TS Support/MultiCharts .NET64"
        paths = sorted(base.glob("*/Logs/RTPServerProxy/*_Trace.txt"))
    facts = defaultdict(dict)
    for path in paths:
        try:
            with path.open("rb") as raw:
                bom = raw.read(2)
            encoding = "utf-16" if bom in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
            with path.open(encoding=encoding, errors="replace") as stream:
                for number, line in enumerate(stream, 1):
                    match = re.search(r"\b(OrderRejectStatus|OrderStatus):\s*(.*)", line)
                    if not match:
                        continue
                    fields = dict(re.findall(r"(\w+)=\s*(.*?)(?=,\s*\w+=|,?\s*$)", match[2]))
                    reject = match[1] == "OrderRejectStatus"
                    if reject:
                        detail = fields.get("Text", "").strip()
                        native = fields.get("UserMsg")
                    elif (fields.get("status") == "complete" and fields.get("CompletionReason") == "F"
                            and fields.get("User") == "LucidTradingLiq"):
                        detail = "Broker liquidation recorded by LucidTradingLiq"
                        native = fields.get("OrderNum")
                    else:
                        continue
                    if not detail or not fields.get("OrderNum") or native not in by_id:
                        continue
                    try:
                        time = datetime.strptime(fields["Time"], "%d.%m.%y %H:%M:%S").replace(tzinfo=timezone.utc)
                    except (ValueError, KeyError):
                        continue
                    candidates = [o for o in by_id[native]
                                  if fields.get("Contr", "").split(".")[0] == o.symbol
                                  and abs((time - o.final).total_seconds()) <= 2
                                  and (o.state == "Rejected" if reject else o.manual and o.filled and
                                       o.state == "Filled" and fields.get("BS") == {"Buy": "B", "Sell": "S"}.get(o.side))]
                    identities = {(o.profile, o.account, o.id, o.generated) for o in candidates}
                    if len(identities) == 1 and len(detail) <= 2048:
                        event = BrokerEvent(event="Rejected" if reject else "External liquidation",
                            detail=detail, time=time, order_number=fields["OrderNum"], file=path.name, line=number,
                            line_sha256=hashlib.sha256(line.rstrip("\r\n").encode("utf-8")).hexdigest())
                        facts[next(iter(identities))][(event.event, detail, time, event.order_number)] = event
        except OSError:
            capture.warnings.append(f"Broker trace unavailable during capture: {path.name}")
    for orders in by_id.values():
        for order in orders:
            events = facts.get((order.profile, order.account, order.id, order.generated), {})
            if len(events) == 1:
                order.broker_event = next(iter(events.values()))
