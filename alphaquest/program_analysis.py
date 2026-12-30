"""Expanding and rolling development assessment over verified, continuous fixed-rule replays."""
from decimal import Decimal as D
from itertools import combinations
from math import isfinite

from . import market_metrics as metrics, market_run
from .optimization_cache import digest
from .research import ResearchConflict
from .session_calendar import session_date


def series(trades,days):
    daily=dict.fromkeys(days,D(0))
    counts=dict.fromkeys(days,0)
    for day,start,end,amount in trades:
        if str(session_date(start))!=day:
            raise ResearchConflict('Cannot split a position across session boundaries.')
        daily[day]+=amount
        counts[day]+=1
    return daily,counts


def measured(leg,days):
    return dict(net=str(sum(leg[0][d] for d in days)),trades=sum(leg[1][d] for d in days),
                drawdown=str(metrics.drawdown(leg[0][d] for d in days)))


def allocations(centers):
    yield {}
    for k in centers:
        yield {k:4}
    for a,b in combinations(centers,2):
        if centers[a]['family']!=centers[b]['family']:
            for n in range(1,4):
                yield {a:n,b:4-n}


def measure(legs,weights,days):
    values=[sum((legs[k][0][day]*n for k,n in weights.items()),D(0)) for day in days]
    return dict(net=str(sum(values)),drawdown=str(metrics.drawdown(values)),loss_days=sum(v<0 for v in values))


def fit(legs,centers,days,limit):
    table=[]
    for weights in allocations(centers):
        train=measure(legs,weights,days)
        accepted=D(train['drawdown'])<=limit and (not weights or D(train['net'])>0)
        table.append(dict(weights=weights,train=train,accepted=accepted))
    order=sorted((x for x in table if x['accepted']),
                 key=lambda x:(-D(x['train']['net']),D(x['train']['drawdown']),sorted(x['weights'].items())))
    return dict(candidates=table,selected=order[0]['weights'],
                single=next(x['weights'] for x in order if len(x['weights'])<=1),
                pair=next((x['weights'] for x in order if len(x['weights'])==2),None))


def walk(data,labels,days,months,limit,*,training_months=4,mode='expanding'):
    """Never pass assessment cash into the optimizer. Caller supplies eligible early centers."""
    folds=[]
    stress={k:v['stress'] for k,v in data.items()}
    base={k:v['base'] for k,v in data.items()}
    if mode not in ('expanding','rolling') or not 4<=training_months<=len(months)-2:
        raise ResearchConflict('Invalid walk-forward window.')
    for i,month in enumerate(months[training_months:],training_months):
        first=months[i-training_months] if mode=='rolling' else months[0]
        training=[day for day in days if first<=day[:7]<month]
        embargo,*test=[day for day in days if day[:7]==month]
        if not test:
            raise ResearchConflict('Empty walk-forward assessment.')
        eligible={}
        for key,meta in labels.items():
            if not meta['center'] or not meta['eligible_early']:
                continue
            if all(D(measured(leg,training)['net'])>0 for leg in data[key].values()):
                eligible[key]=meta
        plan=fit(stress,eligible,training,limit)
        leaders=sorted(eligible,key=lambda k:(-D(measured(stress[k],training)['net']),
                                              D(measured(stress[k],training)['drawdown']),k))
        plan.update(leader=leaders[0] if leaders else None,train_first=training[0],train_last=training[-1],
                    train_sessions=len(training))
        frozen=digest(plan)
        outcomes={}
        for name in ('selected','single','pair'):
            weights=plan[name]
            if weights is not None:
                outcomes[name]=dict(base=measure(base,weights,test),stress=measure(stress,weights,test))
        chosen=outcomes['selected']
        concerns=[]
        if not plan['selected']:
            concerns.append('No eligible allocation. Held cash.')
        elif min(D(chosen[r]['net']) for r in ('base','stress'))<=0:
            concerns.append('Lost money or broke even in a later window.')
        if D(chosen['stress']['drawdown'])>limit:
            concerns.append('Later realized drawdown exceeded the training cap.')
        folds.append(dict(month=month,embargo=embargo,test_first=test[0],test_last=test[-1],test_sessions=len(test),
            plan=plan,freeze=frozen,outcomes=outcomes,concerns=concerns,
            members={k:{r:measured(leg,test) for r,leg in pair.items()} for k,pair in data.items()}))
    return folds


def summarize(owner,s,rounds):
    days=s['night']['scope']['sessions']
    months=s['night']['scope']['months']
    data,labels,decisions={},{},[]
    for i,child in enumerate(rounds,1):
        records=child['records']
        rules=child['night']['families']
        ranking=records['ranking']
        if (digest(ranking['order'])!=ranking['order_sha256'] or
                records['stability']['order_sha256']!=ranking['order_sha256']):
            raise ResearchConflict('Changed early selection.')
        grids={b['stage']:market_run.evidence(owner,child,b['stage']) for b in child['night']['branches']}
        review=market_run.review(child)
        for x in ranking['order']:
            member=x['member']
            family,number=member.split('_')
            ident=f'R{i}-{member}'
            f=rules[family]
            data[ident]={}
            for role,suffix in [('base',''),('stress','_stress')]:
                trial=grids[family+suffix][int(number)]
                if trial['run_id']!=x['early'][role]['run_id']:
                    raise ResearchConflict('Walk-forward source changed.')
                data[ident][role]=series(metrics.trades(owner.runs.root,trial,days),days)
            early=x['early']
            labels[ident]=dict(center=number=='2',family=family,eligible_early=all(
                z['trades']>=20 and D(z['net'])>0 for z in early.values()))
            blockers=list(next(r['blockers'] for r in review['decisions'] if r['member']==member))
            account=records[member].get('phases',{})
            cash=account.get('funded_is',{}).get('expected_funded_cash_payouts_within_horizon')
            acquisition=account.get('evaluation_is',{}).get('cost_per_funded')
            if cash is None or acquisition is None or not all(isfinite(v) for v in (cash,acquisition)):
                blockers.append('unresolved account estimate')
            decisions.append(dict(id=ident,session=child['id'],rule=f['rule'],label=f['label'],
                axis=f['axis'],value=f['values'][int(number)-1],run=early['base']['run_id'],
                early=early['stress']['net'],adjusted=x.get('adjusted',x['holm']),
                receipts=cash,acquisition=acquisition,blockers=blockers))
    scope=s['night']['scope']
    folds=walk(data,labels,days,months,s['mandate']['drawdown_limit_usd'],
               training_months=scope['training_months'],mode=scope['walk_forward'])
    for row in decisions:
        key=row['id']
        row['allocations']=sum(key in f['plan']['selected'] for f in folds)
        row['later']=str(sum(D(f['members'][key]['stress']['net']) for f in folds))
        if any(min(D(leg['net']) for leg in f['members'][key].values())<=0 for f in folds):
            row['blockers'].append('nonpositive walk-forward window')
    # This presentation order is computed only after generation and all frozen assessments.
    decisions.sort(key=lambda x:(bool(x['blockers']),len(x['blockers']),x['adjusted'],
        -(x['receipts'] or 0),-x['allocations'],-D(x['early']),x['id']))
    return dict(result='measured',ranking=decisions,folds=folds,
        shortlist=[x['id'] for x in decisions if not x['blockers']],
        allocation_net={r:str(sum(D(f['outcomes']['selected'][r]['net']) for f in folds))
                        for r in ('base','stress')},
        method='Review order uses blockers, adjusted signs, receipts, allocation count and early stress. '
               'Diagnostic allocations use positive early centers with at least 20 trades per cost. '
               'Four whole contracts in independent legs or cash. No account constraints or live sizing. '
               'The first session of each test month is excluded. Strategy indicators carry forward.')
