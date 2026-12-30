"""Independent D24 arithmetic on saved CSVs. No app imports or provider connection."""
import csv
from datetime import datetime,timedelta
from decimal import Decimal as D
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from review_market_results import read,drawdown,accounts


def check(root, *, partial_rounds=None):
    report=read(root/'morning.zip')
    s=report['session']
    if partial_rounds is None:
        assert s['status']=='complete' and s['usage']['verified']==s['budget']['executions']
    else:
        assert s['status']=='partial' and 'assessment' not in s['records']
        assert s['usage']['verified']==12*partial_rounds
    n=s['night']
    rows=s['records']
    scope=n['scope']
    days=scope['sessions']
    months=scope['months']
    train_count=scope.get('training_months',4)
    early=[d for d in days if d[:7]<months[train_count]]
    assert scope.get('training_end_month',months[3])==months[train_count-1]
    assert scope.get('walk_forward','expanding')==s['mandate'].get('walk_forward','expanding')
    multiplier=D(scope['instrument']['point_value'])
    seen={p['rule'] for p in n['prior']}
    all_cash={}
    results={}
    for i in range(1,(partial_rounds or n['rounds'])+1):
        ref=rows[f'round_{i}']
        child=read(root/'research_sessions'/ref['child']/'analysis.zip',ref['seal'])['session']
        assert child['parent_night']==s['id']
        saved=child['records']
        signs=[]
        for family,rule in child['night']['families'].items():
            assert rule['rule'] not in seen
            seen.add(rule['rule'])
            for suffix in ('','_stress'):
                grid=saved[family+suffix]
                trials=read(root/'research_sessions'/grid['child']/'analysis.zip',grid['seal'])['trials']
                assert len(trials)==3
                for t in trials:
                    assert t['parameters'][rule['axis']]==rule['values'][t['trial']-1]
                    key=family+'_'+str(t['trial'])
                    ident=f'R{i}-{key}'
                    role='stress' if suffix else 'base'
                    cash=dict.fromkeys(days,D(0))
                    dates=[]
                    with (root/'backtest_runs'/t['run_id']/'trades.csv').open(encoding='utf-8-sig',newline='') as f:
                        for tr in csv.DictReader(f):
                            assert int(tr['contracts'])==1
                            sign={'long':1,'short':-1}[tr['side']]
                            net=sign*multiplier*(D(tr['exit_fill_price'])-D(tr['entry_fill_price']))
                            net-=D(tr['entry_commission'])+D(tr['exit_commission'])
                            assert net==D(tr['net_pnl'])
                            end=datetime.fromisoformat(tr['exit_time_utc'].replace('Z','+00:00'))
                            day=(end.astimezone(ZoneInfo('America/Chicago'))+timedelta(hours=7)).date().isoformat()
                            dates.append(day)
                            cash[day]+=net
                    total=sum(cash.values())
                    assert total==D(str(t['net_usd'])) and len(dates)==t['trades']
                    all_cash.setdefault(ident,{})[role]=(cash,dates)
                    result=results.setdefault(ident,{})
                    result[role]=str(total)
                    rank,=[x for x in saved['ranking']['order'] if x['member']==key]
                    assert sum(cash[d] for d in early)==D(rank['early'][role]['net'])
                    if not suffix and dates:
                        source=saved[key]
                        if partial_rounds and source.get('result')=='unavailable':
                            assert 'Cross-session sizing decisions' in source['reason'] and 'proofs' not in source
                            result.update(unavailable=source['reason'])
                        elif source.get('result')=='unsupported cross-session sizing':
                            assert not any(k in source for k in ('units','proofs','economic_id','phases'))
                            assert source['source']==grid['child'] and source['trial']==t['trial']
                            def session(utc):
                                stamp=datetime.fromisoformat(utc.replace('Z','+00:00'))
                                return (stamp.astimezone(ZoneInfo('America/Chicago'))+timedelta(hours=7)).date()
                            assert session(source['decision_utc'])<session(source['entry_utc'])
                            with (root/'backtest_runs'/t['run_id']/'trades.csv').open(encoding='utf-8-sig') as f:
                                assert datetime.fromisoformat(source['entry_utc']) in {datetime.fromisoformat(tr['entry_time_utc']) for tr in csv.DictReader(f)}
                            assert ident not in rows['assessment']['shortlist']
                            result.update(unsupported=source['result'])
                        else:
                            result.update(accounts(root,source))
                    if suffix:
                        positive=0
                        for m in months[:train_count]:
                            ds=[d for d in days if d[:7]==m]
                            bounds=[(len(ds)*j+3)//4 for j in range(5)]
                            positive+=sum(sum(cash[d] for d in ds[a:b])>0 for a,b in zip(bounds,bounds[1:]))
                        nblocks=4*train_count
                        p=sum(comb(nblocks,k) for k in range(positive,nblocks+1))/(2**nblocks)
                        assert p==rank['p']
                        signs.append((p,rank.get('adjusted',rank['holm'])))
        running=0
        for j,(p,reported) in enumerate(sorted(signs)):
            running=max(running,p*(6-j))
            assert reported==min(1,running*n['comparisons'])
    if partial_rounds:
        return dict(members=results,assessment='missing')
    audit=rows['assessment']
    assert set(all_cash)=={x['id'] for x in audit['ranking']}
    totals=dict(base=D(0),stress=D(0))
    assert [fold['month'] for fold in audit['folds']]==months[train_count:]
    for fold in audit['folds']:
        month=fold['month']
        prior=months[:months.index(month)]
        if scope.get('walk_forward')=='rolling':
            prior=prior[-train_count:]
        train=[d for d in days if d[:7] in prior]
        assert (train[0],train[-1],len(train))==(fold['plan']['train_first'],fold['plan']['train_last'],fold['plan']['train_sessions'])
        later=[d for d in days if d[:7]==month][1:]
        assert fold['embargo']==next(d for d in days if d[:7]==month)
        assert (later[0],later[-1],len(later))==(fold['test_first'],fold['test_last'],fold['test_sessions'])
        def amounts(weights,role,period):
            values=[sum(all_cash[k][role][0][d]*q for k,q in weights.items()) for d in period]
            return sum(values),drawdown(values)
        eligible=[k for k,legs in all_cash.items() if k.endswith('_2') and
                  all(sum(d in early for d in dates)>=20 and sum(c[d] for d in early)>0
                      and sum(c[d] for d in train)>0 for c,dates in legs.values())]
        expected=[{}]+[{k:4} for k in eligible]
        for a,b in combinations(eligible,2):
            if a.split('-')[1]!=b.split('-')[1]:
                expected.extend({a:q,b:4-q} for q in (1,2,3))
        candidates=fold['plan']['candidates']
        assert len(expected)==len(candidates)
        choices=[]
        for weights in expected:
            saved,=[x for x in candidates if x['weights']==weights]
            net,dd=amounts(weights,'stress',train)
            assert (net,dd)==(D(saved['train']['net']),D(saved['train']['drawdown']))
            if dd<=s['mandate']['drawdown_limit_usd'] and (net>0 or not weights):
                choices.append((-net,dd,sorted(weights.items())))
        best=dict(min(choices)[2])
        assert best==fold['plan']['selected']
        for role in ('base','stress'):
            val=fold['outcomes']['selected'][role]
            net,dd=amounts(best,role,later)
            assert (net,dd)==(D(val['net']),D(val['drawdown']))
            totals[role]+=net
    assert totals=={k:D(v) for k,v in audit['allocation_net'].items()}
    return dict(members=results,allocation_net=audit['allocation_net'],shortlist=audit['shortlist'])


if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1])),indent=2))
