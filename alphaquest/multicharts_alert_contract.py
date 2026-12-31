"""Build-time checks for the maintained signal template. No live SDK or alert delivery."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

from .multicharts_alerts import REASONS, STANDARD, STRATEGIES, message
from .multicharts_audit import Capture
from .multicharts_audit_contract import AUDITS

DECLARATION = re.compile(
    r'(?:multiAccount\s*\.\s*Mirror(MarketNextBar|MarketThisBar|Limit|StopLimit|Stop)\s*\(\s*Contracts\.UserSpecified\s*,'
    r'|\b(Market|Exit)\s*\()\s*"([^"\\]+)"\s*,\s*EOrderAction\.(BuyToCover|SellShort|Buy|Sell)\b'
)
FACTORY = re.compile(r'\b(?:multiAccount\s*\.\s*Mirror(?:MarketNextBar|MarketThisBar|Limit|StopLimit|Stop)'
                     r'|Market|Exit)\s*\(')


def inspect_signal(path):
    text = path.read_text(encoding="utf-8-sig")
    code = re.sub(r'//[^\n]*|/\*.*?\*/', '', text, flags=re.S)
    for part in ("class " + path.stem, "multiAccount.BeginMirrorDecision(", "multiAccount.MirrorSend(",
                 "multiAccount.DecisionContext(", "mirrorDecision.Complete(", "AuditBrokerSymbol"):
        if part not in code:
            raise ValueError(f"{path.name} missing {part}")
    if re.search(r'\.Send\s*\(|\bOrderCreator\.|\bAlerts\.Alert\s*\(', code):
        raise ValueError(f"{path.name} bypasses the shared notification path")
    for kind in ("StopLoss", "ProfitTarget", "ExitOnClose"):
        if len(re.findall(rf"\bGenerate{kind}\s*\(", code)) != len(re.findall(rf"\bRecordNative{kind}\s*\(", code)):
            raise ValueError(f"{path.name} missing matching native {kind} recording")
    # Noise's two legacy factory methods forward literals from the call sites.
    code = re.sub(r'\bIOrderMarket\s+(?:Market|Exit)\s*\(\s*string name,\s*EOrderAction action\)\s*'
                  r'\{\s*return multiAccount\.MirrorMarketNextBar\(Contracts\.UserSpecified, name, action'
                  r'(?:, OrderExit\.Total)?\);\s*\}', '', code)
    orders = {}
    for call in FACTORY.finditer(code):
        declaration = DECLARATION.match(code, call.start())
        if not declaration:
            raise ValueError(f"{path.name} declare each order with a literal name and EOrderAction")
        managed, _, name, action = declaration.groups()
        kind = managed if managed in ("Stop", "StopLimit", "Limit") else "Market"
        side = "Buy" if action in ("Buy", "BuyToCover") else "Sell"
        role = "Entry" if action in ("Buy", "SellShort") else "Exit"
        if name in orders:
            raise ValueError(f"{path.name} repeated order name {name}")
        if name in STANDARD:
            expected, purpose, _ = STANDARD[name]
            if (expected and expected != side) or purpose != role:
                raise ValueError(f"{path.name} wrong action for {name}")
        elif name not in REASONS.get(STRATEGIES.get(path.stem), {}):
            # A port may retain source order labels needed for exact historical replay.
            spec = AUDITS.get(path.stem)
            if not spec or name not in (spec.entries if role == "Entry" else spec.exits - set(spec.native)):
                raise ValueError(f"{path.name} use a standard order name instead of {name}")
        orders[name] = dict(side=side, role=role, kind=kind)
    if {o["role"] for o in orders.values()} != {"Entry", "Exit"}:
        raise ValueError(f"{path.name} needs named entry and exit declarations")
    return orders


def preview(strategy, name, terms):
    at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    source = Capture.model_validate(dict(
        format="alphaquest-multicharts-orders-v1", start=at, end=at + timedelta(days=1),
        captured=at + timedelta(days=1), profiles=[dict(name="Synthetic", accounts=["DEMO"], connection="Offline")],
        warnings=[], rows=[dict(id=1, account="DEMO", profile="Synthetic", strategy=strategy,
            workspace="Example", name=name, manual=False, broker_id="1", symbol="MNQH7", chart_symbol="MNQH7",
            quantity=1, filled=1, price=25000, limit=None, state="Filled", generated=at, final=at, bindings=[], **terms)]))
    body = message(source.rows[0], 1, source)
    if name not in body or terms["role"].upper() not in body and "REVERSAL" not in body:
        raise ValueError(f"Unrecognized alert for {strategy}/{name}")
    return body


def check(directory, target):
    reports = {}
    for path in sorted(directory.rglob("OFB_*_Signal.cs")):
        if path.stem in reports:
            raise ValueError(f"Duplicate strategy name {path.stem}")
        orders = inspect_signal(path)
        reports[path.stem] = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                  orders={name: preview(path.stem, name, terms) for name, terms in orders.items()})
    if not reports:
        raise ValueError("No signals to validate")
    target.write_text(json.dumps(dict(synthetic=True, signals=reports), indent=2), encoding="utf-8")
    print(f"Checked {len(reports)} signals and {sum(len(r['orders']) for r in reports.values())} notification previews.")


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]))
