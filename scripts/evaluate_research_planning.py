"""AT53 local demonstration and replay. Signed dispatch is locked pending separate approval."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alphaquest import planning_study as study
from alphaquest import planner_codex as codex
from alphaquest.optimization_cache import digest
from scripts.evaluate_synthetic_advisor import save


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT/'build'/'d43-signed'
# Only a separate operator decision can pin a specific approval here.
SIGNED_GRANT = None


def approval():
    spec = study.frozen()
    committed = ROOT/'docs/autonomous_research/evidence/D43/protocol.json'
    if digest(json.loads(committed.read_bytes())) != digest(spec):
        raise ValueError('Changed committed protocol.')
    grant = codex.grant()
    if not grant or grant['authentication'] != 'chatgpt' or grant['model'] != 'gpt-6.3-astra':
        raise ValueError('No selected ChatGPT Codex executable.')
    return dict(protocol_sha256=digest(spec), cli_sha256=grant['cli_sha256'],
                model=grant['model'], authentication='chatgpt', included_only=True,
                max_turns=10, retries=0, fallback=False, timeout_seconds=grant['timeout_seconds'],
                usage_ceiling_pct=grant['usage_ceiling_pct'])


def run(confirmation):
    if not SIGNED_GRANT or confirmation != SIGNED_GRANT:
        raise ValueError('No matching operator grant. Dispatch disabled.')
    grant = approval()
    if digest(grant) != SIGNED_GRANT:
        raise ValueError('Grant or executable changed.')
    OUTPUT.mkdir(parents=True, exist_ok=False)
    save(OUTPUT/'approval.json', grant)
    attempts, rounds = [], []

    def respond(request):
        index = len(attempts) + 1
        ctx = dict(version=study.VERSION, rounds=rounds)
        if index > grant['max_turns'] or grant != approval() or request != codex.wire(ctx):
            raise ValueError('Request outside approved scope.')
        reservation = dict(index=index, approval_sha256=confirmation, request_sha256=digest(request),
                           started_utc=datetime.now(timezone.utc).isoformat())
        save(OUTPUT/f'{index:02}-reserved.json', reservation)
        result = codex.exchange(ctx, grant['timeout_seconds'], lambda: False,
                                before_turn=lambda: approval() == grant and codex.wire(ctx) == request)
        attempt = dict(**reservation, ended_utc=datetime.now(timezone.utc).isoformat(),
                       outcome=result['outcome'], turn_requested=result['turn_requested'],
                       tokens=result.get('tokens'))
        reply = None
        if result['outcome'] == 'proposal' and result['turn_requested']:
            try:
                reply = study.Reply.model_validate(result['candidate']).model_dump()
                row = dict(request_sha256=reservation['request_sha256'], **reply)
                if study.replay(rounds+[row])['status'] == 'INVALID':
                    raise ValueError('Invalid action.')
                rounds.append(row)
                attempt.update(outcome='answered', answers=row['answers'])
            except ValueError:
                reply = {}
                attempt['outcome'] = 'invalid_reply'
        attempts.append(attempt)
        save(OUTPUT/f'{index:02}-attempt.json', attempt)
        return reply

    comparison = study.compare(respond)
    report = dict(approval=grant, attempts=attempts, comparison=comparison,
                  historical_access=False, release=False, model_decisions=False)
    receipt = dict(report, receipt_sha256=digest(report))
    save(OUTPUT/'receipt.json', receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--verify', type=Path, help='Verify a downloaded primary demonstration')
    mode.add_argument('--verify-result', type=Path, help='Recompute the pinned D45 comparison offline')
    mode.add_argument('--demo', action='store_true', help='Recompute the full offline primary receipt')
    mode.add_argument('--protocol', action='store_true')
    mode.add_argument('--signed', metavar='PINNED_GRANT', help='Unavailable without separate authorization')
    mode.add_argument('--replay', type=Path, help='Score offline rounds, without authenticating origin')
    args = parser.parse_args()
    if args.signed is not None:
        output = run(args.signed)
    elif args.verify_result:
        from alphaquest.planning_result import verify_receipt
        saved = verify_receipt(json.loads(args.verify_result.read_bytes()))
        comparison = saved['comparison']
        output = dict(status=comparison['status'], receipt_sha256=saved['receipt_sha256'],
                      banks={k:v['comparison'] for k,v in comparison['banks'].items()})
    elif args.verify:
        if not study.RECEIPT_SHA256:
            raise ValueError('Missing demonstration pin.')
        saved = study.verify_receipt(json.loads(args.verify.read_bytes()), pinned=study.RECEIPT_SHA256)
        report = saved['evaluation']
        output = dict(status=report['status'], reference=report['reference']['totals'],
                      receipt_sha256=saved['receipt_sha256'])
    elif args.replay:
        output = dict(source='unverified offline transcript', model_calls=0,
                      comparison=study.replay(json.loads(args.replay.read_bytes())))
    elif args.protocol:
        output = study.frozen()
    else:
        output = study.demo()
    print(json.dumps(output, sort_keys=True, indent=2, allow_nan=False))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as error:
        sys.exit('Planning study verification failed. ' + str(error))
