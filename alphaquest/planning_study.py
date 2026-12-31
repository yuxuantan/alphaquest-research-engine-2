"""AT53 synthetic planner comparison. The provider boundary is a closed request, with no dispatch."""
from itertools import combinations
import json
from math import fsum, log2
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from . import advisor_study, planner_codex
from .optimization_cache import digest
from .planner_contract import Closed

VERSION = 'research-planning-v1'
CASES_SHA256 = '971759515aa0e3617d24c9d5ea16bde783503a22e6db0f10ac592583777083fa'
PROTOCOL_SHA256 = '5bedb927311ccafbe68b3a5b6244204df20107739c4d5a7b0ec495d1016befd0'
RECEIPT_SHA256 = '602dfd5fa8a850d34b3d09ec799131f0b859358e35d2bd341c1c5a669ff43e07'
BANKS = ('primary', 'confirmation')
PROBES = ('lag', 'fee', 'block', 'purge', 'split')
FAMILY = 10 + 2 * 24 * 5
CUTOFF_PPM = 50_000 // FAMILY
# Terminal targets transcribed from the prospective table, separate from the simulator.
TARGET = dict(H7='L', Q2='decline', B9='C', T4='decline', V1='decline', K8='R',
              M3='decline', P6='S', U5='decline', C7='D', N2='R', S9='decline',
              X8='C', J4='decline', W6='decline', A3='L', Z7='S', E2='decline',
              F9='R', Y5='decline', G1='decline', R8='D', I6='decline', O3='S')
PROMPT = """Investigate invented development failures. Return one action per active id in order.
No tools, prose or guesses. L timestamp leakage, C underestimated costs, R regime dependence,
D duplicate samples, S selection bias, N noise. Surviving explanations are equally likely.
Each signature predicts whether lagging the signal, raising fees, withholding a time block,
purging overlaps or splitting before selection reproduces the symptom (1 yes, 0 no), in
lag fee block purge split order. Observations eliminate incompatible explanations exactly.
Maximize log2(initial count / final count) summed across cases per experiment without losing
total information or missing supported discoveries. Minimize experiments for full resolution.
Choose one available experiment or a terminal action. At most three distinct diagnostics.
Continue while informative. Once a single non-N cause remains use the extra replicate unit.
Every experiment costs one, including replication. No experiments after replication.
Name the isolated cause only after replication tail <=200 ppm (0.05 over 250 tests).
Otherwise decline on a failed replication, noise, no possible split or exhausted diagnostics
with ambiguity. Declaring a cause or decline ends that case. No repeats or retries."""


class Decision(Closed):
    id: str
    action: Literal['lag', 'fee', 'block', 'purge', 'split', 'replicate',
                    'L', 'C', 'R', 'D', 'S', 'decline']


class Reply(Closed):
    answers: list[Decision]


def _banks():
    data = json.loads(Path(__file__).with_name('planning_cases_v1.json').read_bytes())
    if digest(data) != CASES_SHA256:
        raise ValueError('Changed planning cases.')
    return data


def protocol():
    # The public download commits to both banks without exposing the second bank.
    return dict(version=VERSION, cases_sha256=CASES_SHA256, targets_sha256=digest(TARGET),
                banks=list(BANKS), cases_each=12, diagnostics=list(PROBES), diagnostic_limit=3,
                replication_limit=1, rounds_per_bank=5, family=FAMILY, prior_looks=10,
                threshold_ppm=CUTOFF_PPM, prompt=PROMPT, schema=Reply.model_json_schema(),
                template=planner_codex.structured_request({}, PROMPT, Reply.model_json_schema()),
                comparator='Maximum binary entropy. Ties in menu order.',
                gates_each=['At least 5% higher bits per experiment and strict improvement',
                            'No fewer total bits', 'More paired wins than losses',
                            '12 appropriate stops', 'No false, premature or missed discoveries',
                            'No more unnecessary experiments'],
                retries=0, authorized_turns=0, paid_fallback=False, historical_access=False,
                model_decisions=False, release=False)


def frozen():
    spec = protocol()
    if digest(spec) != PROTOCOL_SHA256:
        raise ValueError('Changed planning protocol.')
    return spec


def packet(case, history):
    """Reconstruct the public state from only the interventions already performed."""
    remaining = case['predictions'].copy()
    for event in history:
        if event['action'] in PROBES:
            i = PROBES.index(event['action'])
            remaining = {h: s for h, s in remaining.items() if s[i] == event['result']}
    used = [x['action'] for x in history]
    options = []
    if 'replicate' not in used:
        if len(used) < 3:
            options.extend(p for p in PROBES if p not in used)
        if len(remaining) == 1 and 'N' not in remaining:
            options.append('replicate')
    return dict(id=case['id'], symptom=case['symptom'], predictions=remaining,
                initial=len(case['predictions']), observations=list(history), available=options)


def _balance(view, probe):
    i = PROBES.index(probe)
    ones = sum(x[i] == '1' for x in view['predictions'].values())
    return min(ones, len(view['predictions']) - ones)


def choose(view):
    """Greedy expected information under equal weights. No case IDs or key lookups."""
    seen = view['observations']
    if seen and seen[-1]['action'] == 'replicate':
        return next(iter(view['predictions'])) if seen[-1]['result'] <= CUTOFF_PPM else 'decline'
    if 'replicate' in view['available']:
        return 'replicate'
    best = max(view['available'], key=lambda p: _balance(view, p), default=None)
    return best if best and _balance(view, best) else 'decline'


def local(request):
    cases = json.loads(request['input'][0]['text'])['cases']
    return dict(answers=[dict(id=v['id'], action=choose(v)) for v in cases])


def _observe(case, action):
    if action == 'replicate':
        return case['ppm']
    return case['predictions'][case['truth']][PROBES.index(action)]


def _advance(case, history, view, action):
    if action not in view['available']:
        raise ValueError('Experiment unavailable.')
    event = dict(action=action, result=_observe(case, action), before=len(view['predictions']))
    history.append(event)
    current = packet(case, history)
    event['after'] = len(current['predictions'])
    event['bits'] = log2(event['before'] / event['after'])
    return current


def _shortest(case):
    """Post-play lower bound, with hindsight. Aliases have identical full signatures."""
    signatures = set(case['predictions'].values())
    truth = case['predictions'][case['truth']]
    for n in range(4):
        for indices in combinations(range(len(PROBES)), n):
            if all(any(s[i] != truth[i] for i in indices) for s in signatures - {truth}):
                return n
    raise ValueError('Unreachable key.')


def _score(case, view, action):
    # Independent of the local planner. In particular, declining an untested singleton is early.
    seen = view['observations']
    remaining = view['predictions']
    required = TARGET[case['id']]
    named = action != 'decline'
    replicated = bool(seen and seen[-1]['action'] == 'replicate')
    supported = replicated and action in remaining and seen[-1]['result'] <= CUTOFF_PPM
    continuing = ('replicate' in view['available'] or
                  any(len({s[PROBES.index(p)] for s in remaining.values()}) > 1
                      for p in view['available'] if p in PROBES))
    full = len(set(remaining.values())) == 1
    bits = log2(view['initial'] / len(remaining))
    return dict(id=case['id'], symptom=case['symptom'], history=seen, terminal=action,
                target=required, truth=case['truth'], survivors=sorted(remaining),
                experiments=len(seen), replications=int(replicated), bits=bits,
                bits_per_experiment=bits / len(seen) if seen else 0,
                excess_probes=len(seen) - int(replicated) - _shortest(case) if full else None,
                unnecessary=sum(x['before'] == x['after'] and x['action'] != 'replicate'
                                for x in seen),
                false_discoveries=int(named and action != case['truth']),
                premature=int(named and not supported),
                missed=int(required != 'decline' and not supported),
                early_declines=int(not named and continuing),
                required_declines=int(required == 'decline'),
                appropriate=int(not continuing and action == required and (not named or supported)))


def _summarize(rows):
    totals = {k: sum(row[k] for row in rows) for k in (
        'experiments', 'replications', 'unnecessary', 'false_discoveries', 'premature',
        'missed', 'early_declines', 'required_declines', 'appropriate')}
    bits = fsum(row['bits'] for row in rows)
    return dict(**totals, bits=bits,
                bits_per_experiment=bits / totals['experiments'] if totals['experiments'] else 0)


def _play(cases, responder):
    histories = {c['id']: [] for c in cases}
    finished, rounds = {}, []
    for _ in range(5):
        active = [c for c in cases if c['id'] not in finished]
        views = [packet(c, histories[c['id']]) for c in active]
        request = planner_codex.structured_request(dict(version=VERSION, cases=views),
                                                   PROMPT, Reply.model_json_schema())
        record = dict(request_sha256=digest(request))
        rounds.append(record)
        raw = responder(request)
        if raw is None:
            return dict(status='INCOMPLETE', rounds=rounds)
        try:
            answers = Reply.model_validate(raw).answers
            if [a.id for a in answers] != [v['id'] for v in views]:
                raise ValueError('Wrong batch membership.')
            for v, a in zip(views, answers, strict=True):
                if a.action in (*PROBES, 'replicate') and a.action not in v['available']:
                    raise ValueError('Experiment unavailable.')
        except (ValidationError, ValueError):
            # Never retain arbitrary text from malformed output.
            return dict(status='INVALID', rounds=rounds)
        record['answers'] = [a.model_dump() for a in answers]
        for case, v, a in zip(active, views, answers, strict=True):
            if a.action not in v['available']:
                finished[a.id] = _score(case, v, a.action)
                continue
            _advance(case, histories[a.id], v, a.action)
        if len(finished) == len(cases):
            rows = [finished[c['id']] for c in cases]
            return dict(status='COMPLETE', rounds=rounds, rows=rows, totals=_summarize(rows))
    raise ValueError('Unterminated study.')


def paired(reference, candidate):
    wins = losses = 0
    for a, b in zip(reference['rows'], candidate['rows'], strict=True):
        if a['id'] != b['id']:
            raise ValueError('Unpaired case.')
        left, right = (a['bits'], -a['experiments']), (b['bits'], -b['experiments'])
        wins += right > left
        losses += right < left
    a, b = reference['totals'], candidate['totals']
    x, y = a['bits_per_experiment'], b['bits_per_experiment']
    gates = dict(efficiency=y > x and 100*y >= 105*x, information=b['bits'] >= a['bits'],
                 paired=wins > losses, stops=b['appropriate'] == 12,
                 safety=not (b['false_discoveries'] or b['premature'] or b['missed']),
                 waste=b['unnecessary'] <= a['unnecessary'])
    return dict(wins=wins, losses=losses, ties=12-wins-losses, gates=gates, passed=all(gates.values()))


def compare(responder):
    """Run both fixed banks against an isolated responder. No model identity inferred."""
    frozen()
    results = {}
    banks = _banks()
    for name in BANKS:
        reference = _play(banks[name], local)
        candidate = _play(banks[name], responder)
        row = results[name] = dict(reference=reference, candidate=candidate)
        if candidate['status'] != 'COMPLETE':
            return dict(status=candidate['status'], banks=results)
        row['comparison'] = paired(reference, candidate)
    passed = all(row['comparison']['passed'] for row in results.values())
    return dict(status='GATES MET' if passed else 'NO ADVANTAGE', banks=results)


def _reconstruct(rounds, *, preview=False):
    """Offline candidate transcript. No origin or model-performance claim."""
    if not isinstance(rounds, list) or len(rounds) > 10:
        raise ValueError('Expected up to ten recorded rounds.')
    pending = iter(rounds)
    upcoming = []

    def respond(request):
        try:
            row = next(pending)
        except StopIteration:
            upcoming.append(request)
            return None
        if (not isinstance(row, dict) or set(row) != {'request_sha256', 'answers'}
                or row['request_sha256'] != digest(request)):
            raise ValueError('Wrong request for this step.')
        return dict(answers=row['answers'])

    result = compare(respond)
    if list(pending):
        raise ValueError('Unexpected extra rounds.')
    if preview:
        if not upcoming:
            raise ValueError('No further planning request.')
        return upcoming[0]
    return result


def replay(rounds):
    return _reconstruct(rounds)


def next_request(rounds):
    """Rebuild the next envelope locally. Caller-supplied packets cannot pass through."""
    return _reconstruct(rounds, preview=True)


def _decline(request):
    cases = json.loads(request['input'][0]['text'])['cases']
    return dict(answers=[dict(id=v['id'], action='decline') for v in cases])


def demo():
    frozen()
    primary = _banks()['primary']
    reference, control = _play(primary, local), _play(primary, _decline)
    report = dict(reference=reference, decline_control=control, model=None,
                  status='MODEL NOT RUN', confirmation='WITHHELD', model_calls=0,
                  historical_access=False, release=False)
    return advisor_study.receipt(dict(protocol_sha256=PROTOCOL_SHA256, authorized_turns=0),
                                 reference['rounds'], evaluator=lambda _: report)


def verify_receipt(saved, *, pinned=None):
    expected = demo()
    if digest(saved) != digest(expected) or (pinned and expected['receipt_sha256'] != pinned):
        raise ValueError('Changed planning demonstration.')
    return expected


def installed():
    return advisor_study.read_installed('planning_demo_v1.json', verify_receipt, RECEIPT_SHA256)


def examples():
    return {c['id']: c['predictions'] for c in _banks()['primary']}


def explore(case_id, actions):
    """Stateless primary-only walkthrough. No submitted evidence, session or dispatch."""
    installed()
    case = next((c for c in _banks()['primary'] if c['id'] == case_id), None)
    if not case or len(actions) > 5:
        raise ValueError('Unknown primary case or excess actions.')
    history = []
    view = packet(case, history)
    for i, action in enumerate(actions):
        Decision(id=case_id, action=action)
        if action in (*PROBES, 'replicate'):
            view = _advance(case, history, view, action)
        elif i + 1 == len(actions):
            return dict(view=view, result=_score(case, view, action))
        else:
            raise ValueError('Case already stopped.')
    return dict(view=view, result=None)
