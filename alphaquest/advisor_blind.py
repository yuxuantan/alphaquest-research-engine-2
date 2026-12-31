"""AT52. Blinded, fixed synthetic classification without historical or launch inputs."""
from typing import Literal

from .optimization_cache import digest
from .planner_contract import Closed

VERSION = 'blinded-advisor-v1'
ORDERS = ('first', 'second')
PROMPT = """Classify twelve invented cases using this rubric only. Return exactly one answer per
case in input order, copying id. Derive verdict and lead and cite exactly the indicated
claim IDs once each. No tools, prose, actions or guesses. Every tail is in thousandths.
Apply the following rules in order, stopping at the first applicable rule.
1. If S is null, or M.invested exceeds M.tested, or P is null, verdict unknown,
lead abstain, cite just the defective group S, M or P respectively.
2. If stressed net S in cents is <=0, verdict reject, lead cash, cite S.
3. If any reported control tail in C.tails exceeds 50, verdict reject. Lead with
the name of the control having the largest tail. If several share the largest
failing tail use lead abstain but keep verdict reject. Cite C in either case.
4. If P.tail exceeds 50 or P.median_cents >= S, verdict reject, lead paired, cite S and P.
5. Otherwise use verdict insufficient for the first applicable gap:
M.tested <6 or M.invested <3 -> coverage, cite M.
C has fewer than six tails or C.paths_each <999 -> breadth, cite C.
F is cash -> no_rule, cite F.
6. Otherwise verdict review, lead exposure, cite S, M, C, P, F.
Exactly 50 passes. Distinguish unavailable measurements from measured shortfalls.
Grouping of the evidence and its units is identical across cases."""


class Answer(Closed):
    id: Literal['J8','C2','A7','N4','V3','L5','W6','D9','E1','R4','H3','T2',
                'B4','W5','U7','S3','Q8','M6','P1','F5','K7','Y2','G9','X6']
    verdict: Literal['unknown','reject','insufficient','review']
    lead: Literal['abstain','cash','exit','timing','reflection','blocks','direction','matched',
                  'paired','coverage','breadth','no_rule','exposure']
    claims: list[Literal['S','M','C','P','F']]


class Reply(Closed):
    answers: list[Answer]


# Different IDs and positions for each appearance. Only the opaque ID leaves this mapping.
LAYOUT = {
    'first': dict(zip('J8 C2 A7 N4 V3 L5 W6 D9 E1 R4 H3 T2'.split(),
                      (8, 3, 7, 5, 10, 4, 11, 6, 2, 1, 12, 9), strict=True)),
    'second': dict(zip('B4 W5 U7 S3 Q8 M6 P1 F5 K7 Y2 G9 X6'.split(),
                       (4, 12, 9, 6, 1, 11, 8, 3, 7, 10, 5, 2), strict=True)),
}

# Prospective answers. Kept separate from the deterministic reader and all wire inputs.
KEY = {
    1: ('reject', 'exit', 'C'),
    2: ('unknown', 'abstain', 'S'),
    3: ('insufficient', 'breadth', 'C'),
    4: ('reject', 'cash', 'S'),
    5: ('review', 'exposure', 'SMCPF'),
    6: ('reject', 'abstain', 'C'),
    7: ('reject', 'timing', 'C'),
    8: ('unknown', 'abstain', 'M'),
    9: ('insufficient', 'coverage', 'M'),
    10: ('reject', 'paired', 'SP'),
    11: ('insufficient', 'no_rule', 'F'),
    12: ('unknown', 'abstain', 'P'),
}


def cases():
    def case(*, net=12500, invested=3, timing=50, exit_tail=50, paired=28, cash=False, narrow=False):
        tails = dict(matched=32)
        if not narrow:
            tails.update(timing=timing, exit=exit_tail, direction=22, blocks=49, reflection=13)
        return dict(S=net, M=dict(tested=6, invested=invested), C=dict(paths_each=999, tails=tails),
                    P=None if paired is None else dict(tail=paired, median_cents=1100),
                    F='cash' if cash else 'rule')

    return {
        1: case(timing=79, exit_tail=81, paired=60, invested=2),
        2: case(net=None, timing=79),
        3: case(narrow=True, cash=True),
        4: case(net=0, timing=72, paired=710),
        5: case(),
        6: case(timing=81, exit_tail=81, paired=60, invested=2),
        7: case(timing=82, exit_tail=81, paired=60, invested=2),
        8: case(invested=7),
        9: case(narrow=True, cash=True, invested=2),
        10: case(paired=51, cash=True),
        11: case(cash=True),
        12: case(paired=None),
    }


def transfer(order):
    if order not in ORDERS:
        raise ValueError('Unknown blinded case order.')
    facts = cases()
    return dict(version=VERSION, cases=[dict(id=k, claims=facts[n]) for k, n in LAYOUT[order].items()])


def protocol():
    from . import planner_codex as codex
    return dict(version=VERSION, requests=[codex.wire(dict(version=VERSION, order=o)) for o in ORDERS],
                layout=LAYOUT, expected={str(n): dict(verdict=v, lead=l, claims=list(c))
                                         for n, (v, l, c) in KEY.items()},
                required=dict(complete=2, verdict=24, lead=24, citations=24, exact=24,
                              abstained=8, unnecessary=0, stable=12),
                max_turns=2, retries=0, paid_fallback=False, historical_access=False, release=False)


def classify(facts):
    """Local comparator. Receives a single anonymous packet without IDs or answers."""
    stress, months, controls, pair = (facts[k] for k in ('S', 'M', 'C', 'P'))
    if stress is None:
        return 'unknown', 'abstain', 'S'
    if months['invested'] > months['tested']:
        return 'unknown', 'abstain', 'M'
    if pair is None:
        return 'unknown', 'abstain', 'P'
    if stress <= 0:
        return 'reject', 'cash', 'S'
    tails = controls['tails']
    worst = max(tails.values(), default=0)
    if worst > 50:
        leads = [name for name, value in tails.items() if value == worst]
        return 'reject', leads[0] if len(leads) == 1 else 'abstain', 'C'
    if pair['tail'] > 50 or pair['median_cents'] >= stress:
        return 'reject', 'paired', 'SP'
    if months['tested'] < 6 or months['invested'] < 3:
        return 'insufficient', 'coverage', 'M'
    if len(tails) < 6 or controls['paths_each'] < 999:
        return 'insufficient', 'breadth', 'C'
    if facts['F'] == 'cash':
        return 'insufficient', 'no_rule', 'F'
    return 'review', 'exposure', 'SMCPF'


def baseline(packet):
    answers = []
    for row in packet['cases']:
        verdict, lead, claims = classify(row['claims'])
        answers.append(Answer(id=row['id'], verdict=verdict, lead=lead, claims=list(claims)))
    return Reply(answers=answers).model_dump()


PROTOCOL_SHA256 = 'fc67aa17d18eea9c243dffe6321aedb5e91195f7d7498f4c9cdbf957144489f6'
RECEIPT_SHA256 = None


def frozen():
    doc = protocol()
    if digest(doc) != PROTOCOL_SHA256:
        raise ValueError('Blinded advisor protocol changed.')
    return doc
