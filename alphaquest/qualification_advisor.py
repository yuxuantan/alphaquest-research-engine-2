"""Read-only explanations for sealed offline development qualifications."""
from collections import Counter
from copy import deepcopy
from statistics import median
from typing import Literal

from pydantic import Field

from . import program_nested, program_readiness, qualification_policy as policy, qualification_search
from .optimization_cache import digest
from .planner_contract import Closed
from .research import ResearchConflict

VERSION = 'qualification-advisor-v1'


class Statement(Closed):
    finding: str = Field(max_length=48)
    claims: list[str] = Field(min_length=1, max_length=8)


class Proposal(Closed):
    summary_sha256: str = Field(pattern='^[a-f0-9]{64}$')
    verdict: Literal['REJECT', 'INCONCLUSIVE', 'QUALIFIED FOR REVIEW']
    final: Literal['cash', 'rule']
    highlight: Statement
    statements: list[Statement] = Field(min_length=1, max_length=24)


class Approval(Closed):
    approve_local: bool
    summary_sha256: str = Field(pattern='^[a-f0-9]{64}$')
    proposal: Proposal | None = None


def require(ok):
    if not ok:
        raise ResearchConflict('Cannot reconcile the sealed qualification evidence.')


def check_fits(observed, spec):
    """Recount the frozen decisions and their payoffs without selecting a rule."""
    fits = observed['fits']
    require(len(fits) == spec['history']['fits'] and len(fits) >= 2)
    path, trace = [], []
    cash = 0
    for i, fit in enumerate(fits):
        frozen = {k: v for k, v in fit.items() if k not in ('freeze', 'outer')}
        require(digest(frozen) == fit['freeze'])
        choice = fit['selected']
        rows = fit['candidates']
        eligible = [r for r in rows if r['eligible']]
        require(len(rows) == 30 and len(eligible) == fit['passing'])
        require(all(r['eligible'] == (r['verdict'] == policy.QUALIFIED) for r in rows))
        require(set(fit['verdicts']) <= {policy.REJECT, policy.INCONCLUSIVE, policy.FURTHER, policy.QUALIFIED})
        require(Counter(r['verdict'] for r in rows) == fit['verdicts'])
        require(fit['cash']['selected'] is (choice is None))
        require(choice in eligible if eligible else choice is None)
        trace.append([fit['freeze'], choice and choice['id']])
        if i == len(fits)-1:
            require('outer' not in fit and observed['selected'] == trace[-1][1])
            break
        outer = fit['outer']
        daily = outer['daily_stress']
        require(len(daily) == len(outer['days']) and program_nested.measure(daily) == outer['stress'])
        if choice is None:
            cash += 1
            require(outer['stress']['trades'] == 0)
        path.extend(daily)
    require(digest(trace) == observed['trace_sha256'] and observed['cash_months'] == cash)
    require(program_nested.measure(path) == observed['stress'])


def check_controls(a, spec):
    observed, comparisons = a['observed'], a['comparisons']
    methods, n = spec['control_order'], spec['repetitions']
    require(set(methods) == set(comparisons) == set(spec['control_methods']))
    require(len(a['nulls']) == n * len(methods) and n > 0)
    for i, method in enumerate(methods):
        group = a['nulls'][i*n:(i+1)*n]
        require(all(r['method'] == method and r['seed'] == j for j, r in enumerate(group, 1)))
        require(program_nested.compare(observed, group)['outer_stress'] == comparisons[method]['outer_stress'])
        if method == 'matched':
            paired = [r['paired_net'] for r in group]
            tail = (1 + sum(x >= observed['stress']['net'] for x in paired)) / (1 + n)
            require(comparisons[method]['paired'] == dict(median=median(paired), plus_one=tail))
    saved = a['review']
    expected = qualification_search.review(observed, comparisons, spec)
    # The JSON reader may have reordered the control families.
    require(saved['release'] is False and saved['verdict'] == expected['verdict'])
    require(Counter(saved['reasons']) == Counter(expected['reasons']))


def check_scope(s):
    m, night = s.get('mandate', {}), s.get('night', {})
    spec = night.get('qualification', {})
    if not (s['action'] == 'research_program' and s['status'] == 'complete'
            and m.get('version') == 'research-program-v1' and m.get('discovery') == 'qualified'
            and m.get('planner') == 'offline' and m.get('development_only') is True
            and s.get('plan', {}).get('role') == 'development_only' and m.get('reservation_id') is None
            and night.get('final') is None and spec.get('version') == 'offline-qualification-v1'
            and spec.get('calibration') is False):
        raise ResearchConflict('Choose a completed offline development qualification without a final reservation.')
    require('audit' in night and s['budget']['calls'] == 0)


def checked_summary(s, seal):
    m, night = s['mandate'], s['night']
    spec = night['qualification']
    a = s['records']['assessment']
    require(a['result'] == 'complete' and not s['usage']['uncertain'] and not s['usage']['calls']
            and s['usage']['verified'] == a['executions'])
    methods = list(policy.METHODS) if m['controls'] == 'all' else [m['controls']]
    require(spec == policy.snapshot(symbol=spec['symbol'], paired=spec['paired'],
            fits=s['budget']['fits'], previous=night['registry']['variations'],
            limit=m['drawdown_limit_usd'], controls=methods, repetitions=m['null_runs']))
    check_fits(a['observed'], spec)
    check_controls(a, spec)
    return summary(a, spec, seal, night['policy_sha256'])


def evidence(owner, sid):
    s = owner.get(sid)
    try:
        check_scope(s)
        ready = program_readiness.inspect_session(owner, sid, s)
        require(ready['operational'] and ready['reconciled'])
        return checked_summary(s, ready['seal'])
    except (KeyError, TypeError, ValueError, IndexError, ArithmeticError) as exc:
        raise ResearchConflict('Incomplete or unsupported qualification evidence.') from exc


def summary(a, spec, report_sha256, policy_sha256):
    """Allowlist aggregates. No private IDs, individual choices, prompts or market data."""
    o, cfg = a['observed'], spec['acceptance']
    fits = o['fits']
    last = fits[-1]
    counts = last['verdicts']
    months = len(fits)-1
    cash = o['cash_months']
    final = 'rule' if o['selected'] else 'cash'
    controls = {k: v['outer_stress']['plus_one'] for k, v in a['comparisons'].items()}
    claims = {
        'review': dict(source='review.verdict', verdict=a['review']['verdict']),
        'months': dict(source='observed.fits / observed.cash_months', tested=months, cash=cash,
                       invested=months-cash),
        'screen': dict(source='observed.fits[-1].verdicts', total=len(last['candidates']),
                       rejected=counts.get(policy.REJECT, 0), inconclusive=counts.get(policy.INCONCLUSIVE, 0),
                       further=counts.get(policy.FURTHER, 0), qualified=last['passing']),
        'choice': dict(source='observed.fits[-1].cash.selected', final=final),
        'stress': dict(source='observed.stress', trades=o['stress']['trades'], net_cents=o['stress']['net']),
        'controls': dict(source='comparisons.*.outer_stress.plus_one / night.qualification.repetitions', paths_each=spec['repetitions'],
                         tails=controls),
        'limits': dict(source='night.qualification.acceptance', **cfg),
    }
    candidates = last['candidates']
    claims['robustness'] = dict(
        source='observed.fits[-1].candidates[*].reasons / night.qualification.history.trials',
        trials=spec['history']['trials'],
        weak=sum('Weak evidence over cash after multiplicity adjustment' in r['reasons'] for r in candidates),
        slippage=sum('Additional slippage consumes the edge' in r['reasons'] for r in candidates))
    if 'matched' in controls:
        matched = [x for x in a['nulls'] if x['method'] == 'matched']
        claims['ties'] = dict(source='nulls[method=matched].stress.net / observed.stress.net',
                              equal=sum(x['stress']['net'] == o['stress']['net'] for x in matched))
        paired = a['comparisons']['matched']['paired']
        claims['paired'] = dict(source='comparisons.matched.paired', median_cents=paired['median'],
                                tail=paired['plus_one'])
    body = dict(version=VERSION, report_sha256=report_sha256, policy_sha256=policy_sha256, claims=claims)
    return dict(summary_sha256=digest(body), summary=body)


def findings(c):
    """Closed vocabulary. Each template has a fixed set of supporting claims."""
    items = {}

    def add(key, kind, text, *refs):
        items[key] = dict(finding=key, kind=kind, text=text, claims=list(refs))

    choice, screen, months = c['choice']['final'], c['screen'], c['months']
    limits, stress, controls = c['limits'], c['stress'], c['controls']
    verdict = c['review']['verdict']
    add('decision', 'decision', f"Saved verdict · {verdict}. The final fit chose "
        + ('cash.' if choice == 'cash' else 'a rule for development review.'), 'review', 'choice')
    add('screen', 'decision', f"Of {screen['total']} final variations, {screen['rejected']} were rejected, "
        f"{screen['inconclusive']} were inconclusive, {screen['further']} needed further research and "
        f"{screen['qualified']} qualified. " + ('No variation cleared the screen, so cash remained.'
        if choice == 'cash' else 'The final fit follows the last monthly test.'), 'screen', 'choice')
    add('exposure', 'decision', f"Cash was chosen in {months['cash']} of {months['tested']} test months. "
        f"The stressed result was ${stress['net_cents']/100:,.2f} across {stress['trades']} trades.",
        'months', 'stress')
    robustness = c['robustness']
    add('sensitivity', 'decision', f"The screen accounted for {robustness['trials']:,} trials. "
        f"Of the {screen['total']} final variations, {robustness['weak']} showed weak evidence over cash "
        f"after adjusting for repeated tests and {robustness['slippage']} had nonpositive net with extra "
        'slippage. These groups can overlap.', 'screen', 'robustness')
    if 'ties' in c:
        add('matched_ties', 'decision', f"{c['ties']['equal']} of {controls['paths_each']} randomized "
            'matched searches tied the observed stressed net. Ties count in the upper tail.',
            'ties', 'controls', 'stress')
    if stress['net_cents'] <= 0:
        add('cash_benchmark', 'failure', 'Stressed net did not exceed the zero return on cash.'
            + (' With no trades this was a tie.' if not stress['trades'] else ''), 'stress', 'limits')
    for method, tail in sorted(controls['tails'].items()):
        if tail > limits['upper_tail']:
            add('tail_' + method, 'failure',
                f"The {method} control had an inclusive tail fraction of {tail:.3f}, "
                f"above the {limits['upper_tail']:.3f} limit.", 'controls', 'limits')
    if 'paired' in c:
        p = c['paired']
        if p['tail'] > limits['upper_tail'] or p['median_cents'] >= stress['net_cents']:
            add('fixed_exposure', 'failure', 'The fixed-exposure comparison failed. '
                f"Its median was ${p['median_cents']/100:,.2f} and its tail fraction was {p['tail']:.3f}. "
                + ('There were no trades to distinguish from cash.' if not stress['trades'] else
                   'Observed net must beat the median and the tail must stay within the limit.'),
                'paired', 'stress', 'limits')
    if months['tested'] < limits['minimum_outer_months'] or months['invested'] < limits['minimum_invested']:
        add('coverage', 'gap', f"The procedure invested in {months['invested']} of {months['tested']} test months. "
            f"It requires at least {limits['minimum_invested']} invested and {limits['minimum_outer_months']} "
            'tested months.', 'months', 'limits')
    missing = [k for k in limits['required_controls'] if k not in controls['tails']]
    if missing or controls['paths_each'] < limits['minimum_controls']:
        add('control_coverage', 'gap', f"The report covers {len(controls['tails'])} of "
            f"{len(limits['required_controls'])} control families with {controls['paths_each']} paths each. "
            f"Each requires {limits['minimum_controls']} paths."
            + (' Missing families include ' + ', '.join(missing) + '.' if missing else ''), 'controls', 'limits')
    if choice == 'cash':
        add('no_final_rule', 'gap', 'The final fit supplied no rule for further review.', 'choice')
    kinds = {v['kind'] for v in items.values()}
    require(verdict == (policy.REJECT if 'failure' in kinds else
                        policy.INCONCLUSIVE if 'gap' in kinds else policy.QUALIFIED))
    return items


def local_proposal(preview):
    """Reference responder. Only the approved envelope crosses this boundary."""
    claims = preview['summary']['claims']
    items = findings(claims)
    if claims.get('ties', {}).get('equal') == claims['controls']['paths_each']:
        priority = 'matched_ties'
    elif claims['choice']['final'] == 'cash':
        priority = 'sensitivity'
    else:
        priority = next((k for k, v in items.items() if v['kind'] != 'decision'), 'exposure')
    statements = {k: Statement(finding=k, claims=v['claims']) for k, v in items.items()}
    return Proposal(summary_sha256=preview['summary_sha256'], verdict=claims['review']['verdict'],
                    final=claims['choice']['final'], highlight=statements[priority],
                    statements=list(statements.values()))


def verify(preview, proposal):
    """An untrusted response can order findings, never supply wording or omit adverse evidence."""
    claims = preview['summary']['claims']
    items = findings(claims)
    keys = [x.finding for x in proposal.statements]
    if (proposal.summary_sha256 != preview['summary_sha256'] or
            proposal.verdict != claims['review']['verdict'] or proposal.final != claims['choice']['final']
            or proposal.highlight not in proposal.statements
            or len(keys) != len(items) or set(keys) != set(items)
            or any(x.claims != items[x.finding]['claims'] for x in proposal.statements)):
        raise ResearchConflict('Unsupported explanation. Check the decision, findings and citations.')
    return [items[k] for k in keys]


def explain(owner, sid, body):
    if not body.approve_local:
        raise ValueError('Approve the exact local evidence summary first.')
    preview = evidence(owner, sid)
    if body.summary_sha256 != preview['summary_sha256']:
        raise ResearchConflict('Evidence changed. Preview the summary again.')
    return receipt_for(preview, body.proposal)


def receipt_for(preview, submitted):
    proposal = submitted or local_proposal(deepcopy(preview))
    statements = verify(preview, proposal)
    receipt = dict(**preview, source='submitted' if submitted else 'offline',
                   proposal=proposal.model_dump(), statements=statements,
                   highlight=proposal.highlight.finding,
                   model_calls=0, external_transfer=False, release=False)
    return dict(receipt, receipt_sha256=digest(receipt))
