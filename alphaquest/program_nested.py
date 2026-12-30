"""Predeclared nested search. The null and the observed tape use exactly the same procedure."""
from . import program_statistics, program_synthesis
from .optimization_cache import digest
from .strategies.research_sequence import HOLDS

POLICY=dict(version='nested-sequence-v1',
    inner='Reset each fit. Generate from training alone. Require at least 20 training trades, '
          'positive stressed net and drawdown within the cap. Require three validation trades and '
          'positive stressed net on the last prior month. Rank by validation then training stressed '
          'net, then ID. Otherwise hold cash. Exclude the first validation and test sessions.',
    primary='Total stressed net cents on successive outer decisions, including cash.',
    randomization='Independent fair reflection of each minute relative to the preceding close, '
                  'including gaps, preserving timestamps, volume and absolute ranges. Fixed seeds 1 through N.',
    sensitivity='Conditional diagnostic only. Minute directions need not be exchangeable. '
                'DSR uses daily stressed P&L, full variation count as independent, final fit dispersion. '
                'PBO uses eight equal blocks of the final training matrix, trimming trailing excess, '
                'with ties shared and strict below-median ranks. Neither validates adaptive discovery.')


def measure(path):
    total=peak=dd=0
    for x in path:
        total+=x or 0
        peak=max(total,peak)
        dd=max(dd,peak-total)
    return dict(net=total,drawdown=dd,trades=sum(x is not None for x in path))


def windows(scope):
    months=scope['months']
    n=scope['training_months']
    dates={m:[d for d in scope['sessions'] if d[:7]==m] for m in months}
    for i in range(n,len(months)+1):
        start=i-n if scope['walk_forward']=='rolling' else 0
        train=[d for m in months[start:i-1] for d in dates[m]]
        yield train,dates[months[i-1]],dates[months[i]] if i<len(months) else []


def fit(replay,train,validation,rounds,limit,announce):
    prior=[]
    matrix={}
    rows=[]
    for i in range(rounds):
        proposal=program_synthesis.choose(prior)
        announce(proposal['choices'])
        for family,rule in proposal['rules'].items():
            for hold in HOLDS:
                ident=f'{i+1}-{family}-{hold}'
                path=replay.path(rule,hold,2,train)
                matrix[ident]=[x or 0 for x in path]
                early=measure(path)
                rows.append(dict(id=ident,family=family,design=rule['design'],hold=hold,
                                 rule=rule['rule'],training=early,training_path=(
                                     digest(dict(zip(train,matrix[ident]))) if any(matrix[ident]) else None)))
                if hold==HOLDS[1]:
                    outcome=('sparse' if early['trades']<20 else
                             'positive' if early['net']>0 else 'nonpositive')
                    prior.append(dict(family=family,rule=rule['rule'],sequence=rule['design'],
                                      same_engine=True,early=dict(outcome=outcome)))
    # All proposals are locked before even one validation observation is used.
    for row in rows:
        rule=program_synthesis.compile_rule(row['family'],row['design'])
        valid=measure(replay.path(rule,row['hold'],2,validation[1:]))
        early=row['training']
        row.update(validation=valid,eligible=(early['trades']>=20 and early['net']>0
                   and early['drawdown']<=limit*100 and valid['trades']>=3 and valid['net']>0))
    passing=[r for r in rows if r['eligible']]
    winner=min(passing,key=lambda r:(-r['validation']['net'],-r['training']['net'],r['id']),default=None)
    plan=dict(first=train[0],last=train[-1],validation_month=validation[0][:7],embargo=validation[0],
              candidates=rows,selected=winner,passing=len(passing),
              outcomes={p['rule']:p['early']['outcome'] for p in prior})
    plan['freeze']=digest(plan)
    return plan,matrix


def apply(replay,selected,days):
    if not selected:
        return [None]*len(days),[None]*len(days)
    rule=program_synthesis.compile_rule(selected['family'],selected['design'])
    if rule['rule']!=selected['rule'] or selected['hold'] not in HOLDS:
        raise ValueError('Invalid frozen configuration.')
    return tuple(replay.path(rule,selected['hold'],slip,days) for slip in (1,2))


def run(replay,scope,rounds,limit,announce,previous):
    fits=[]
    stress=[]
    base=[]
    trace=[]
    total=0
    for i,(train,valid,outer) in enumerate(windows(scope)):
        plan,matrix=fit(replay,train,valid,rounds,limit,lambda choices:announce(i,train,choices))
        trace.append(dict(designs=[row['design'] for row in plan['candidates'][::3]],
                          selected=plan['selected'] and plan['selected']['id'],freeze=plan['freeze']))
        total+=12*rounds
        if outer:
            b,t=apply(replay,plan['selected'],outer[1:])
            total+=2 if plan['selected'] else 0
            base.extend(b)
            stress.extend(t)
            plan['outer']=dict(month=outer[0][:7],embargo=outer[0],days=outer[1:],
                               base=measure(b),stress=measure(t),daily_base=b,daily_stress=t)
        fits.append(plan)
    last=fits[-1]
    result=dict(executions=total,trace=trace,base=measure(base),stress=measure(stress),
                passing=last['passing'],best=max(c['validation']['net'] for c in last['candidates']),
                cash_months=sum(not f['selected'] for f in fits[:-1]))
    if not replay.seed:
        groups={}
        for k,path in matrix.items():
            if any(path):
                groups.setdefault(digest(path),[]).append(k)
        result.update(fits=fits,matrix=matrix,training_days=train,
                      equivalent_paths=[v for v in groups.values() if len(v)>1],
                      dsr=program_statistics.deflated(matrix,previous+len(fits)*6*rounds),
                      pbo=program_statistics.pbo(matrix))
    return result


def compare(observed,nulls):
    def tail(metric):
        actual=metric(observed)
        exceeded=sum(metric(x)>=actual for x in nulls)
        return dict(observed=actual,at_least=exceeded,plus_one=(exceeded+1)/(len(nulls)+1))
    return dict(outer_stress=tail(lambda x:x['stress']['net']),best_validation=tail(lambda x:x['best']),
                passing=tail(lambda x:x['passing']))
