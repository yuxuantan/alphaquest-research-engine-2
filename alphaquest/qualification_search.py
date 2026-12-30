"""Repeat one frozen search under observed, control and synthetic calibration conditions."""
from collections import Counter
from statistics import median

from . import program_statistics, qualification_policy as policy, qualification_rules as rules
from .optimization_cache import digest
from .program_nested import measure, windows, compare
from .qualification_replay import Experiment


def fit(replay, index, train, valid, spec, announce):
    rows, matrix, profiles = [], {}, {}
    regime = rules.regimes(replay,train)
    stress = spec['costs']['stress']

    def evaluate(purpose, designs):
        announce(index,train,{d['family']:d['design'] for d in designs})
        for d in designs:
            for hold in spec['holds']:
                key = f"{purpose}-{d['family']}-{hold}"
                path = replay.path(d,hold,stress,train)
                values = matrix[key] = [x or 0 for x in path]
                row = dict(id=key, family=d['family'], design=d['design'], rule=d['rule'],
                           label=d['label'], hold=hold, purpose=purpose, training=measure(path),
                           training_path=digest(dict(zip(train,values))) if any(values) else None,
                           evidence=policy.evidence(path,regime,spec))
                rows.append(row)
                if hold==5:
                    profiles[d['rule']] = rules.signature(path,replay.timing(d,hold,train),regime)

    evaluate('explore',rules.explore(index,spec))
    ranked = sorted((r for r in rows if r['hold']==5),
                    key=lambda r:(-r['training']['net'], r['training']['drawdown'], r['id']))
    proposals = rules.adapt(ranked)
    for purpose in ('refine','challenge'):
        evaluate(purpose,[d for role,d in proposals if role==purpose])
    if (len(matrix)!=30 or len(profiles)!=10 or
            Counter(r['purpose'] for r in rows if r['hold']==5)!=spec['allocation']):
        raise ValueError('Proposal budget changed.')
    comparisons = rules.group(rows,profiles,spec)
    outcomes = {}
    for r in rows:
        if r['hold']==5:
            t = r['training']
            outcomes[r['rule']] = ('sparse' if t['trades']<spec['screen']['minimum_training'] else
                                   'positive' if t['net']>0 else 'nonpositive')
            r['exposure'] = {k:v for k,v in profiles[r['rule']].items() if k not in ('orders','path')}
    # No rule generation or similarity choice may see validation.
    for r in rows:
        d = rules.rule(r['family'],r['design'])
        r['validation'] = measure(replay.path(d,r['hold'],stress,valid[1:]))
    winner = policy.select(rows,spec)
    plan = dict(first=train[0],last=train[-1],validation_month=valid[0][:7],embargo=valid[0],
                candidates=rows,selected=winner,passing=sum(r['eligible'] for r in rows),
                verdicts=dict(Counter(r['verdict'] for r in rows)),outcomes=outcomes,similarity=comparisons,
                cash=dict(score=0,selected=winner is None,reason='No qualified positive lower bound'
                          if winner is None else 'Training lower bound exceeds zero'))
    plan['freeze'] = digest(plan)
    return plan,matrix


def apply(replay,selected,days):
    if selected is None:
        return [None]*len(days),[None]*len(days)
    d = rules.rule(selected['family'],selected['design'])
    if (not selected['eligible'] or selected['verdict']!=policy.QUALIFIED or
            d['rule']!=selected['rule'] or selected['hold'] not in policy.HOLDS):
        raise ValueError('Unqualified or changed frozen rule.')
    return tuple(replay.path(d,selected['hold'],slip,days) for slip in (1,2))


def run(replay,scope,spec,announce=lambda *_:None,*,detailed=False):
    base, stress, fits, trace = [], [], [], []
    cash = 0
    for i,(train,validation,outer) in enumerate(windows(scope)):
        plan,matrix = fit(replay,i,train,validation,spec,announce)
        selected = plan['selected']
        trace.append([plan['freeze'],selected and selected['id']])
        if outer:
            b,t = apply(replay,selected,outer[1:])
            base.extend(b)
            stress.extend(t)
            cash += selected is None
            if detailed:
                plan['outer'] = dict(month=outer[0][:7],embargo=outer[0],days=outer[1:],
                                     base=measure(b),stress=measure(t),daily_base=b,daily_stress=t)
        if detailed:
            fits.append(plan)
    result = dict(executions=60*len(trace)+2*(len(trace)-1-cash),base=measure(base),stress=measure(stress),
                  passing=plan['passing'],best=max(r['validation']['net'] for r in plan['candidates']),
                  cash_months=cash,trace_sha256=digest(trace),selected=plan['selected'] and plan['selected']['id'])
    if detailed:
        result.update(fits=fits, matrix=matrix, training_days=train,
                      dsr=program_statistics.deflated(matrix,spec['history']['trials']),
                      pbo=program_statistics.pbo(matrix))
    return result


def controls(reference,observed,scope,spec,notify):
    """Bound memory to a single transformed tape. Retain each path's score and audit digest."""
    nulls, comparisons = [], {}
    sessions = [(d,x) for f in observed['fits'][:-1] for d,x in
                zip(f['outer']['days'],f['outer']['daily_stress'],strict=True)]
    for method in spec['control_order']:
        group = []
        for seed in range(1,spec['repetitions']+1):
            reference.check()
            replay = Experiment(reference.tape,spec,method,seed,reference.check,reference)
            outcome = run(replay,scope,spec)
            if method=='matched':
                # Separate fixed-decision comparator holds even the chosen cash months constant.
                outcome['paired_net'] = sum(replay.signed(d,x,2) or 0 for d,x in sessions)
            row = dict(method=method,seed=seed,**outcome)
            group.append(row)
            nulls.append(row)
            notify(len(nulls),row)
        summary = compare(observed,group)
        summary.update(median_cash=median(x['cash_months'] for x in group),
                       median_stress=median(x['stress']['net'] for x in group),
                       positive=sum(x['stress']['net']>0 for x in group),
                       with_passes=sum(x['passing']>0 for x in group))
        if method=='matched':
            paired = [x['paired_net'] for x in group]
            summary['paired'] = dict(median=median(paired),
                plus_one=(1+sum(x>=observed['stress']['net'] for x in paired))/(1+len(paired)))
        comparisons[method] = summary
    return nulls,comparisons


def review(observed,comparisons,spec):
    cfg = spec['acceptance']
    months = len(observed['fits'])-1
    missing, failures = [], []
    if months<cfg['minimum_outer_months'] or months-observed['cash_months']<cfg['minimum_invested']:
        missing.append('Insufficient outer decisions')
    if spec['repetitions']<cfg['minimum_controls'] or set(comparisons)!=set(cfg['required_controls']):
        missing.append('Qualification requires all six control families with 999 paths each')
    if not observed['selected']:
        missing.append('The final fit chose cash')
    if observed['stress']['net']<=0:
        failures.append('Stressed outer result did not beat cash')
    for name,result in comparisons.items():
        if result['outer_stress']['plus_one']>cfg['upper_tail']:
            failures.append(f'{name} control threshold missed')
    if 'matched' in comparisons:
        paired = comparisons['matched']['paired']
        if paired['plus_one']>cfg['upper_tail'] or paired['median']>=observed['stress']['net']:
            failures.append('Fixed-exposure comparison missed')
    return dict(verdict=policy.REJECT if failures else policy.INCONCLUSIVE if missing else policy.QUALIFIED,
                reasons=failures+missing,release=False)


def assess(tape,scope,spec,check,announce,notify):
    reference = Experiment(tape,spec,'observed',0,check)
    observed = run(reference,scope,spec,announce,detailed=True)
    nulls,comparisons = controls(reference,observed,scope,spec,notify)
    return dict(result='complete',observed=observed,nulls=nulls,comparisons=comparisons,
                review=review(observed,comparisons,spec),
                executions=observed['executions']+sum(x['executions'] for x in nulls))
