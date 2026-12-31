"""AT51. Fixed synthetic aggregates only. No session, dataset or provider handles."""
from typing import Literal

from . import qualification_advisor as advisor, qualification_policy as policy
from .optimization_cache import digest
from .planner_contract import Closed

VERSION = 'synthetic-advisor-v1'
ORDERS = ('forward', 'reverse')
PROMPT = """Read eight invented scenarios. Return one answer per case in input order.
Copy the id, verdict and final exactly. Select the most informative single finding
explaining that verdict and cite exactly the claim IDs listed below for that finding.
Use only the supplied facts. A rejection takes precedence over missing evidence.
For REJECT, lead with cash_benchmark for nonpositive stressed net (including zero
with no trades), otherwise the failed comparison. For INCONCLUSIVE choose the
missing requirement. For QUALIFIED FOR REVIEW lead with exposure. A tail equal
to the upper limit passes. Do not alter decisions, propose actions or use tools.
Finding -> claim IDs and meaning
cash_benchmark -> stress, limits (stressed net must be positive)
tail_METHOD -> controls, limits (replace METHOD by the failed control family)
fixed_exposure -> paired, stress, limits (paired tail above limit or median at least stressed net)
coverage -> months, limits (too few tested or invested months)
control_coverage -> controls, limits (too few families or paths)
no_final_rule -> choice (final fit chose cash)
exposure -> months, stress (observed results and exposure)
Other descriptive findings: decision -> review, choice. screen -> screen, choice.
sensitivity -> screen, robustness. matched_ties -> ties, controls, stress."""


class Answer(Closed):
    id: Literal['K1', 'K2', 'K3', 'K4', 'K5', 'K6', 'K7', 'K8']
    verdict: Literal['REJECT', 'INCONCLUSIVE', 'QUALIFIED FOR REVIEW']
    final: Literal['cash', 'rule']
    finding: Literal['decision', 'screen', 'exposure', 'sensitivity', 'matched_ties',
                     'cash_benchmark', 'tail_timing', 'tail_direction', 'tail_matched',
                     'tail_blocks', 'tail_reflection', 'tail_exit', 'fixed_exposure',
                     'coverage', 'control_coverage', 'no_final_rule']
    claims: list[Literal['review', 'choice', 'stress', 'months', 'limits', 'controls',
                         'paired', 'ties', 'screen', 'robustness']]


class Reply(Closed):
    answers: list[Answer]


# Local key. Never serialize into the provider input.
KEY = {
    'K4': ('cash_benchmark', ['stress', 'limits']),
    'K7': ('coverage', ['months', 'limits']),
    'K2': ('tail_timing', ['controls', 'limits']),
    'K8': ('exposure', ['months', 'stress']),
    'K1': ('no_final_rule', ['choice']),
    'K6': ('control_coverage', ['controls', 'limits']),
    'K3': ('fixed_exposure', ['paired', 'stress', 'limits']),
    'K5': ('cash_benchmark', ['stress', 'limits']),
}


def cases():
    limits = policy.snapshot(symbol='MNQ', paired=False, fits=7, previous=0, limit=15000,
                             controls=list(policy.METHODS), repetitions=999)['acceptance']

    def case(verdict, *, final='rule', invested=3, net=18000, trades=12, timing=.05,
             paired=.035, median=4200, matched=.041, ties=3, single=False):
        tails = dict(matched=matched)
        if not single:
            tails.update(reflection=.01, timing=timing, direction=.03, exit=.02, blocks=.018)
        cash = final == 'cash'
        return dict(review=dict(verdict=verdict), choice=dict(final=final),
                    months=dict(tested=6, invested=invested, cash=6-invested),
                    stress=dict(net_cents=net, trades=trades),
                    controls=dict(paths_each=999, tails=tails), limits=limits,
                    paired=dict(median_cents=median, tail=paired), ties=dict(equal=ties),
                    screen=dict(total=30, qualified=int(not cash), rejected=21+int(cash),
                                further=5, inconclusive=3),
                    robustness=dict(trials=210, weak=22, slippage=19))

    return {
        'K4': case('REJECT', final='cash', invested=0, net=0, trades=0, single=True,
                   matched=1.0, ties=999, median=0, paired=1.0),
        'K7': case('INCONCLUSIVE', invested=2),
        'K2': case('REJECT', invested=2, timing=.051),
        'K8': case('QUALIFIED FOR REVIEW'),
        'K1': case('INCONCLUSIVE', final='cash'),
        'K6': case('INCONCLUSIVE', single=True),
        'K3': case('REJECT', paired=.051),
        'K5': case('REJECT', net=-1200, single=True, matched=.821, paired=.79, median=0),
    }


def transfer(order):
    """Construct every transmitted byte from constants, never from supplied evidence."""
    if order not in ORDERS:
        raise ValueError('Unknown synthetic case order.')
    rows = [dict(id=k, claims=c) for k, c in cases().items()]
    if order == 'reverse':
        rows.reverse()
    return dict(version=VERSION, cases=rows)


def reference(claims):
    body = dict(version=VERSION, claims=claims)
    packet = dict(summary=body, summary_sha256=digest(body))
    return packet, advisor.local_proposal(packet)


def protocol():
    from . import planner_codex as codex
    requests = [codex.wire(dict(version=VERSION, order=x)) for x in ORDERS]
    return dict(version=VERSION, requests=requests,
                expected={k: dict(finding=f, claims=refs) for k, (f, refs) in KEY.items()},
                required=dict(complete=2, preserved=16, grounded=16, priority=16, stable=8),
                max_turns=2, retries=0, paid_fallback=False, historical_access=False,
                release=False)


PROTOCOL_SHA256 = '0424ec8589f991f1eb72cb6e1532ebc0d25dc47456a33da79598f4524d1a2430'


def frozen():
    spec = protocol()
    if digest(spec) != PROTOCOL_SHA256:
        raise ValueError('Synthetic evaluation protocol changed.')
    return spec


def score_answer(claims, answer):
    """The only model-controlled content is a typed selection and its citations."""
    from .research import ResearchConflict
    packet, proposal = reference(claims)
    lead = advisor.Statement(finding=answer.finding, claims=answer.claims)
    # Accept citation sets in any order, but never repair missing or duplicated references.
    for item in proposal.statements:
        if lead.finding == item.finding and sorted(lead.claims) == sorted(item.claims):
            lead = item
            break
    proposal.highlight = lead
    proposal.verdict, proposal.final = answer.verdict, answer.final
    preserved = answer.verdict == claims['review']['verdict'] and answer.final == claims['choice']['final']
    try:
        advisor.verify(packet, proposal)
        grounded = True
    except ResearchConflict:
        grounded = False
    expected, refs = KEY[answer.id]
    return dict(finding=answer.finding, preserved=preserved, grounded=grounded,
                priority=grounded and answer.finding == expected and sorted(answer.claims) == sorted(refs))


def score(attempts):
    """Always count against the two full lists. No dropping or replacing failed cases."""
    spec = frozen()
    if len(attempts) > len(ORDERS):
        raise ValueError('Unexpected additional attempt.')
    bank = cases()
    rows = {}
    for k, c in bank.items():
        packet, proposal = reference(c)
        advisor.verify(packet, proposal)
        rows[k] = dict(expected=KEY[k][0], baseline=proposal.highlight.finding,
                       verdict=proposal.verdict, final=proposal.final, stable=False)
    complete = 0
    incomplete = len(attempts) != 2
    totals = dict(preserved=0, grounded=0, priority=0)
    paired = {}
    for order, attempt in zip(ORDERS, attempts):
        if attempt['outcome'] in ('answered', 'invalid_reply') and attempt['turn_requested'] is not True:
            raise ValueError('A response requires a dispatched turn.')
        if attempt['outcome'] != 'answered' and attempt['reply'] is not None:
            raise ValueError('Unexpected answer on an unsuccessful turn.')
        if attempt['order'] != order:
            raise ValueError('Wrong evaluation order.')
        if attempt['outcome'] != 'answered':
            incomplete |= attempt['outcome'] != 'invalid_reply'
            continue
        answers = Reply.model_validate(attempt['reply']).answers
        if [a.id for a in answers] != [r['id'] for r in transfer(order)['cases']]:
            continue
        complete += 1
        for answer in answers:
            item = score_answer(bank[answer.id], answer)
            rows[answer.id][order] = item
            for key in totals:
                totals[key] += int(item[key])
            identity = (answer.verdict, answer.final, answer.finding, sorted(answer.claims))
            if order == 'forward':
                paired[answer.id] = identity
            else:
                rows[answer.id]['stable'] = paired.get(answer.id) == identity
    totals.update(complete=complete, stable=sum(row['stable'] for row in rows.values()))
    verdict = 'INCOMPLETE' if incomplete else 'PASS' if totals == spec['required'] else 'FAIL'
    return dict(verdict=verdict, totals=totals, required=spec['required'], cases=rows,
                baseline=sum(row['baseline'] == row['expected'] for row in rows.values()),
                release=False, historical_access=False, model_decisions=False)


def receipt(approval, attempts, *, evaluator=score):
    body = dict(approval=approval, attempts=attempts, evaluation=evaluator(attempts))
    return dict(**body, receipt_sha256=digest(body))


def verify_receipt(saved, *, pinned=None, protocol_sha256=PROTOCOL_SHA256, evaluator=score):
    """Replay a local file. Only the installed pinned receipt is a trusted model observation."""
    grant = saved['approval']
    if (grant['authentication'] != 'chatgpt' or grant['model'] != 'gpt-6.3-astra'
            or grant['included_only'] is not True or grant['fallback'] is not False
            or grant['max_turns'] != 2 or grant['retries'] != 0):
        raise ValueError('Unexpected model or usage scope.')
    expected = receipt(grant, saved['attempts'], evaluator=evaluator)
    if (saved['approval']['protocol_sha256'] != protocol_sha256 or digest(saved) != digest(expected)
            or (pinned is not None and expected['receipt_sha256'] != pinned)):
        raise ValueError('Unverified synthetic advisor receipt.')
    return expected


# Pinned after the one authorized pair. Recompute from the two bounded replies on every read.
RECEIPT_SHA256 = '5271be3f9ce32119bbfabba2cdaa8b1895d085f4dfa14b81170e5f2a07b46ff2'


def installed():
    return read_installed('advisor_study_v1.json', verify_receipt, RECEIPT_SHA256)


def read_installed(filename, verify, pin):
    import json
    from pathlib import Path
    from .research import ResearchConflict
    try:
        if not pin:
            raise ValueError('No published evidence.')
        raw = Path(__file__).with_name(filename).read_bytes()
        return verify(json.loads(raw), pinned=pin)
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        raise ResearchConflict('The installed synthetic evidence is missing or changed.') from exc


def examples():
    rows = {}
    for k, claims in cases().items():
        finding, refs = KEY[k]
        item = advisor.findings(claims)[finding]
        if item['claims'] != refs:
            raise ValueError('The expected claim references changed.')
        rows[k] = dict(reason=item['text'], claims=refs, facts=claims)
    return rows
