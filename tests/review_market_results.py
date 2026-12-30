"""Reconcile a local D22 or D23 session from its exports without application imports."""
import csv
from datetime import datetime, timedelta
from decimal import Decimal as D
from hashlib import sha256
from itertools import accumulate
import json
from math import comb, isclose
from pathlib import Path
import sys
from zipfile import ZipFile
from zoneinfo import ZoneInfo


def read(path,seal=None):
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        data=archive.read('report.json')
        if seal:
            assert sha256(data).hexdigest()==seal
        report=json.loads(data)
        if 'trials.csv' in archive.namelist():
            assert sha256(archive.read('trials.csv')).hexdigest()==report['files']['trials.csv']['sha256']
        return report


def drawdown(values):
    curve=list(accumulate(values,initial=D(0)))
    return max(max(curve[:i+1])-v for i,v in enumerate(curve))


def accounts(root,row):
    phases=row['phases']
    assert len(row['proofs'])==2
    result={}
    for proof in row['proofs']:
        path=root/'prop_analyses'/proof['id']/'analysis.zip'
        assert sha256(path.read_bytes()).hexdigest()==proof['archive_sha256']
        report=read(path,proof['sha256'])
        candidate,=report['calculations']['candidates']
        if report['phase']=='evaluation':
            outcomes=candidate['component']['outcomes']
            assert len(outcomes)==16
            wins=outcomes.count('passed')
            saved=phases['evaluation_is']
            assert wins/16==saved['pass_probability']
            if wins:
                assert isclose(49*16/wins+129,saved['cost_per_funded'])
            else:
                assert saved['cost_per_funded'] is None
            result['passes']=wins
        else:
            assert report['phase']=='funded' and len(candidate['paths'])==16
            paid=pending=D(0)
            for p in candidate['paths']:
                assert p['cutoff_exclusive']=='2026-02-04' and p['horizon_observations_complete']
                receipts=due=D(0)
                for event in p['payout_events']:
                    value=D(str(event['trader_cash_entitlement']))
                    if event['receipt_date']<p['cutoff_exclusive']:
                        receipts+=value
                    else:
                        due+=value
                assert receipts==D(str(p['cash_received'])) and due==D(str(p['pending_cash']))
                paid+=receipts
                pending+=due
            saved=phases['funded_is']
            assert isclose(paid/16,saved['expected_funded_cash_payouts_within_horizon'])
            assert isclose(pending/16,saved['expected_pending_cash'])
            result.update(paths=16,receipts=str(paid),pending=str(pending))
    assert 'passes' in result and 'paths' in result
    return result


def verify_synthetic(root):
    for line in (root/'SHA256SUMS.txt').read_text().splitlines():
        checksum,name=line.split(maxsplit=1)
        assert sha256((root/name).read_bytes()).hexdigest()==checksum
    if (root/'morning-1.zip').exists():
        first=verify_flat(root,'-1')
        second=verify_flat(root,'-2')
        assert not first['night']['memory']['prior']
        prior=second['night']['memory']['prior']
        assert len(prior)==2 and all(x['session']==first['id'] for x in prior)
        for family in ('vwap','orb'):
            previous=first['night']['families'][family]
            following=second['night']['families'][family]
            assert previous['rule']!=following['rule']
            assert not previous['contrast'] and following['contrast']
            assert not previous['selective'] and not following['selective']
            ref,=[p for p in prior if p['family']==family]
            assert ref['rule']==previous['rule'] and ref['early']['outcome']=='sparse'
            read(root/'morning-1.zip',ref['seal'])
        return dict(synthetic=True,verified=24,distinct_designs=4,shortlist=[])
    verify_flat(root,'')
    return dict(synthetic=True,verified=12,shortlist=[])


def verify_flat(root,suffix):
    report=read(root/('morning'+suffix+'.zip'))
    s=report['session']
    assert s['night']['scope']['label']=='synthetic' and not report['review']['shortlist']
    assert s['usage']['verified']==12 and s['usage']['economic_units_reserved']==0
    rows=s['records']
    ids=set()
    other='orb' if suffix else 'momentum'
    for name in ('vwap',other,'vwap_stress',other+'_stress'):
        child=read(root/(name+suffix+'.zip'),rows[name]['seal'])
        assert child['session']['id']==rows[name]['child']
        assert len(child['trials'])==3
        for t in child['trials']:
            ids.add(t['run_id'])
            assert t['trades']==0 and D(str(t['net_usd']))==0
    assert len(ids)==12 and len(rows['ranking']['order'])==6
    for x in rows['ranking']['order']:
        assert x['holm']==1 and not x['selected'] and rows[x['member']]['reason']=='No trades.'
    return s


def verify(root):
    report=read(root/'morning.zip')
    s=report['session']
    rows=s['records']
    assert s['status']=='complete' and s['usage']['verified']==12
    scope=s['night']['scope']
    days=scope['sessions']
    multiplier=D(scope['instrument']['point_value'])
    grids={k:read(root/'research_sessions'/r['child']/'analysis.zip',r['seal'])['trials']
           for k,r in rows.items() if 'child' in r}
    assert len(grids)==4 and all(len(g)==3 for g in grids.values())
    order=rows['ranking']['order']
    assert len(order)==6
    keys=[]
    centers=[]
    summary={}
    times=[]
    for row in order:
        key=row['member']
        family,num=key.split('_')
        totals=summary[key]={}
        for role in ('base','stress'):
            stage=family+('_stress' if role=='stress' else '')
            trial,=[t for t in grids[stage] if t['trial']==int(num)]
            early=row['early'][role]
            late=rows['stability']['late'][key][role]
            assert trial['run_id']==early['run_id']==late['run_id']
            daily=dict.fromkeys(days,D(0))
            spans=[]
            dates=[]
            path=root/'backtest_runs'/trial['run_id']/'trades.csv'
            with path.open(encoding='utf-8-sig',newline='') as f:
                for trade in csv.DictReader(f):
                    assert int(trade['contracts'])==1
                    entry,exit_=[datetime.fromisoformat(trade[k].replace('Z','+00:00'))
                                 for k in ('entry_time_utc','exit_time_utc')]
                    day=(exit_.astimezone(ZoneInfo('America/Chicago'))+timedelta(hours=7)).date().isoformat()
                    direction={'long':1,'short':-1}[trade['side']]
                    pnl=direction*multiplier*(D(trade['exit_fill_price'])-D(trade['entry_fill_price']))
                    pnl-=D(trade['entry_commission'])+D(trade['exit_commission'])
                    assert pnl==D(trade['net_pnl'])
                    daily[day]+=pnl
                    dates.append(day)
                    spans.append((entry,exit_))
            totals[role]=str(sum(daily.values()))
            assert D(totals[role])==D(str(trial['net_usd'])) and len(spans)==trial['trades']
            training=scope.get('training_months',4)
            for months,part in [(scope['months'][:training],early),(scope['months'][training:],late)]:
                values=[v for d,v in daily.items() if d[:7] in months]
                assert sum(values)==D(part['net']) and drawdown(values)==D(part['drawdown'])
                assert sum(d[:7] in months for d in dates)==part['trades']
                for m in months:
                    for suffix,second in [('a',False),('b',True)]:
                        total=sum(v for d,v in daily.items() if d[:7]==m and (int(d[-2:])>15)==second)
                        assert total==D(part['blocks'][m+suffix])
            if role=='stress':
                wins=sum(D(v)>0 for v in early['blocks'].values())
                size=2*training
                tail=sum(comb(size,k) for k in range(wins,size+1))/2**size
                assert row['p']==tail
                keys.append((-D(early['net']),D(early['drawdown']),key))
            elif num=='2':
                centers.append((family,list(daily.values())))
                times.append(spans)
        if rows[key].get('proofs'):
            totals.update(accounts(root,rows[key]))
        else:
            assert rows[key]['reason']=='No trades.'
    assert [k for _,_,k in sorted(keys)]==list(summary)
    adjusted=0
    for n,x in enumerate(sorted(order,key=lambda item:item['p'])):
        adjusted=min(1,max(adjusted,(6-n)*x['p']))
        assert x['holm']==adjusted
        if 'memory' in s['night']:
            assert x['adjusted']==min(1,4*adjusted)
    p=rows['stability']['portfolio']
    other='orb' if 'memory' in s['night'] else 'momentum'
    x,y=dict(centers)['vwap'],dict(centers)[other]
    assert [(D(d['vwap']),D(d[other])) for d in p['daily']]==list(zip(x,y))
    overlap=sum(max(0,(min(b,d)-max(a,c)).total_seconds()) for a,b in times[0] for c,d in times[1])
    assert overlap==p['overlap_seconds']
    if len(set(x))>1 and len(set(y))>1:
        def centered(series):
            mean=sum(series)/len(series)
            return [v-mean for v in series]
        a,b=centered(x),centered(y)
        scale=(sum(v*v for v in a)*sum(v*v for v in b)).sqrt()
        assert isclose(sum(u*v for u,v in zip(a,b))/scale,p['correlation'],abs_tol=1e-12)
    else:
        assert p['correlation'] is None
    for name,values in [('baseline',[2*a for a in x]),('mixed',[a+b for a,b in zip(x,y)])]:
        assert sum(values)==D(p[name]['net']) and drawdown(values)==D(p[name]['drawdown'])
        assert sum(v<0 for v in values)==p[name]['loss_days'] and min(values)==D(p[name]['worst_day'])
    return dict(sessions=len(days),members=summary,portfolio={k:v for k,v in p.items() if k!='daily'})


if __name__=='__main__':
    root=Path(sys.argv[1])
    summary=verify_synthetic(root) if (root/'SHA256SUMS.txt').exists() else verify(root)
    print(json.dumps(summary,indent=2))
