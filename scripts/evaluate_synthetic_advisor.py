"""AT51 one-shot operator command. No portal dispatch or user-provided prompts."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from alphaquest import advisor_study as study, planner_codex as codex
from alphaquest.optimization_cache import digest

OUTPUT = ROOT/'build'/'d41-signed'
FROZEN = ROOT/'docs/autonomous_research/evidence/D41/protocol.json'


def approval():
    spec = study.frozen()
    if spec != json.loads(FROZEN.read_bytes()):
        raise ValueError('The committed protocol does not match.')
    grant = codex.grant()
    if not grant or grant['authentication'] != 'chatgpt' or grant['model'] != 'gpt-6.3-astra':
        raise ValueError('Expected a selected local ChatGPT Codex executable.')
    return dict(protocol_sha256=study.PROTOCOL_SHA256, cli_sha256=grant['cli_sha256'],
                model=grant['model'], authentication=grant['authentication'], included_only=True,
                max_turns=2, retries=0, fallback=False, timeout_seconds=grant['timeout_seconds'],
                usage_ceiling_pct=grant['usage_ceiling_pct'])


def save(path, data):
    with path.open('x', encoding='utf8') as f:
        json.dump(data, f, sort_keys=True, indent=2, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def record(order, result):
    # Retain only enumerated outputs and sanitized counts. Never persist model prose or RPC logs.
    outcome = result['outcome']
    reply = None
    if outcome == 'proposal' and result['turn_requested']:
        try:
            reply = study.Reply.model_validate(result['candidate']).model_dump()
            outcome = 'answered'
        except ValidationError:
            outcome = 'invalid_reply'
    return dict(order=order, outcome=outcome, turn_requested=result['turn_requested'],
                tokens=result.get('tokens'), reply=reply, ended_utc=datetime.now(timezone.utc).isoformat())


def run(confirmation):
    if study.RECEIPT_SHA256:
        raise ValueError('The two AT51 requests are spent. Only offline verification is available.')
    grant = approval()
    if digest(grant) != confirmation:
        raise ValueError('Approval must match this exact protocol and executable.')
    # Reserve both slots durably before any call. Never resume or automatically retry.
    OUTPUT.mkdir(parents=True, exist_ok=False)
    save(OUTPUT/'approval.json', grant)
    attempts = []
    for order in study.ORDERS:
        context = dict(version=study.VERSION, order=order)
        save(OUTPUT/(order+'-reserved.json'), dict(order=order, approval=confirmation,
             started_utc=datetime.now(timezone.utc).isoformat(), request_sha256=digest(codex.wire(context))))
        if approval() != grant:
            raise ValueError('Grant changed before connection.')
        result = codex.exchange(context, grant['timeout_seconds'], lambda: False,
                                before_turn=lambda: approval() == grant)
        attempt = record(order, result)
        save(OUTPUT/(order+'.json'), attempt)
        attempts.append(attempt)
        if attempt['outcome'] not in ('answered', 'invalid_reply'):
            break
    report = study.receipt(grant, attempts)
    save(OUTPUT/'receipt.json', report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--preview', action='store_true')
    group.add_argument('--approve-two-included-turns', metavar='APPROVAL_SHA256')
    group.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.preview:
        grant = approval()
        print(json.dumps(dict(approval=grant, approval_sha256=digest(grant)), indent=2))
        return
    if args.verify:
        report = study.verify_receipt(json.loads(args.verify.read_bytes()), pinned=study.RECEIPT_SHA256)
    else:
        report = run(args.approve_two_included_turns)
    print(json.dumps(dict(verdict=report['evaluation']['verdict'], totals=report['evaluation']['totals'],
                          outcomes=[a['outcome'] for a in report['attempts']],
                          receipt_sha256=report['receipt_sha256']), indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as e:
        sys.exit('Study unavailable or verification failed. '+str(e))
