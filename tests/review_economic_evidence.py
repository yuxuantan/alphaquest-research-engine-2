"""Reconcile D20's exported bytes without importing AlphaQuest."""
import csv
from datetime import date, timedelta
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile


def phase_rows(z, phase, view):
    report=json.loads(z.read('report.json'))
    expected={r['candidate_id']:r for r in view['candidates']}
    rows=[]
    for r in report['calculations']['candidates']:
        item=expected.pop(r['candidate_id'])
        metrics=item['metrics']
        assert metrics==r['metrics']
        size=item['configuration']['micros']
        paths=r['paths']
        n=len(paths)
        assert n==16
        if phase=='evaluation':
            outcomes=r['component']['outcomes']
            passes=outcomes.count('passed')
            p=passes/len(outcomes)
            assert p==metrics['pass_probability']
            assert abs(49/p+129-metrics['cost_per_funded'])<1e-9
            days=0
            for path in paths:
                assert path['event']=='funded'
                assert 49*path['attempts']+129==D(path['cost_accrued'])
                days+=(date.fromisoformat(path['funded_date'])-date.fromisoformat(path['start_date'])).days
            assert days/n==metrics['expected_calendar_days_to_funded']
            rows.append(dict(mnq=size,passed=passes,total_days=days,cost=49/p+129,mean_days=days/n))
        else:
            received=pending=paid=0
            for path in paths:
                assert path['cutoff_exclusive']=='2026-02-04'
                inside=outside=0
                for event in path['payout_events']:
                    due=date.fromisoformat(event['request_date'])+timedelta(days=2)
                    assert event['receipt_date']==str(due)
                    dollars=event['gross_account_deduction']
                    assert dollars==event['trader_cash_entitlement']
                    if due<date(2026,2,4):
                        inside+=dollars
                    else:
                        outside+=dollars
                assert (inside,outside,inside+outside)==(path['cash_received'],path['pending_cash'],path['gross_account_deductions'])
                paid+=int(inside>0)
                received+=inside
                pending+=outside
            assert paid/n==metrics['probability_first_payout']
            assert received/n==metrics['expected_funded_cash_payouts_within_horizon']
            assert pending/n==metrics['expected_pending_cash']
            rows.append(dict(mnq=size,paid=paid,received=received,mean=received/n,pending=pending))
    assert not expected
    return sorted(rows,key=lambda r:r['mnq'])


def complementary(z, phase, view):
    pack,=json.loads(z.read('report.json'))['calculations']['qualification_complementary']
    q=view['candidates'][0]['prop_qualification']
    assert len(pack['account_starts']['candidates'][0]['paths'])==24
    result={}
    groups=[]
    for role,rows in pack['primary'].items():
        assert [r['summary'] for r in rows]==q['account_comparison'][role]
        groups.extend((role,r,5000) for r in rows)
    assert len(pack['stress'])==5
    groups.extend((f'stress-{i}',r,1000) for i,r in enumerate(pack['stress']))
    for role,group,n in groups:
        paths,summary=group['paths'],group['summary']
        assert len(paths)==n
        if phase=='evaluation':
            fees=sum(49*r['attempts']+129*int(r['activation_paid']) for r in paths)
            days=sum(r['observed_calendar_days'] for r in paths)
            funded=sum(r['funded_date'] is not None for r in paths)
            means=dict(funded_probability=funded/n,fees_spent=fees/n,capped_wait=days/n)
        else:
            received=pending=zeros=0
            for r in paths:
                paid=0
                for event in r['payout_events']:
                    if event['receipt_date']<r['cutoff_exclusive']:
                        paid+=event['trader_cash_entitlement']
                    else:
                        pending+=event['trader_cash_entitlement']
                received+=paid
                zeros+=int(paid==0)
            means=dict(received_cash=received/n,pending_cash=pending/n,zero_receipts=zeros/n)
        for k,v in means.items():
            assert abs(summary[k]['mean']-v)<1e-9,(role,k,v,summary[k])
        result[role+'-'+str(summary['horizon_calendar_days'])]=means
    assert sum(n for _,_,n in groups)==q['workload']['declared_account_paths']
    return result


def ledger(z,view):
    answer={}
    for role in ('is','oos','combined'):
        block=view[role]
        amounts={}
        for name,item in block['plans'].items():
            prefix=role+'_'+name
            rows=csv.DictReader(z.read(prefix+'_cash_ledger.csv').decode().splitlines())
            fees=received=high=dd=late=0
            for row in rows:
                assert block['first']<=row['date']<=block['last']
                assert sum(D(row[k]) for k in ('paid_this_month','reserved_allowance','available_allowance'))==100
                assert D(row['available_allowance'])>=0
                fees+=D(row['paid_fee'])
                received+=D(row['trader_receipt'])
                if row['date']>='2025-08-01':
                    late+=D(row['trader_receipt'])-D(row['paid_fee'])
                high=max(high,received-fees)
                dd=max(dd,high-received+fees)
                assert received-fees==D(row['net_cash'])
            payouts=json.loads(z.read(prefix+'_pending.json'))
            assert received==sum(D(p['amount']) for p in payouts if p['receipt_date']<=block['last'])
            pending=sum(D(p['amount']) for p in payouts if p['receipt_date']>block['last'])
            assert pending==D(item['cash']['pending_receipts'])
            assert dd==D(item['cash_drawdown'])
            assert received-fees==D(item['cash']['net_cash'])
            if role=='combined':
                assert late==D(item['continuation_oos']['net_cash'])
            amounts[name]=dict(net=received-fees,fees=fees,received=received,pending=pending,august_net=late)
        assert amounts['zero']['net']==0
        delta=amounts['addition']['net']-amounts['baseline']['net']
        assert delta==D(block['incremental_usd'])==(20 if role=='combined' else -2000)
        answer[role]=amounts
    assert amounts['addition']['august_net']-amounts['baseline']['august_net']==D(view['combined']['incremental_oos_usd'])==2020
    pair=json.loads(z.read('funded_execution_pair.json'))
    for r in [pair['saved']['result'],pair['native']]:
        assert D(str(r['trading_profit']))==23*4*((268-118)*2-1)
        assert D(str(r['cash_received']))==1500+1500+2000+2500
        assert r['payout_events'][0]['receipt_date']=='2025-07-09'
    return answer


def main(root):
    if (root/'SHA256SUMS.txt').exists():
        for line in (root/'SHA256SUMS.txt').read_text().splitlines():
            key,name=line.split(None,1)
            assert sha256((root/name).read_bytes()).hexdigest()==key,name
    for file in root.glob('*.zip'):
        with ZipFile(file) as z:
            assert z.testzip() is None
    with ZipFile(root/'recipe.zip') as z:
        trades=list(csv.DictReader(z.read('trades.csv').decode().splitlines()))
    profits=[(D(t['exit_fill_price'])-D(t['entry_fill_price']))*2-1 for t in trades]
    assert sorted(profits)==[-7]*2+[299]*10
    controls=json.loads((root/'analytical-controls.json').read_bytes())
    assert [controls['skip'][k]['quantity'] for k in ('account','daily','room')]==[0,0,1]
    assert D(controls['skip']['account']['planned_risk_per_mnq'])==5*2+1
    oracle=controls['ledger']
    for name,net in [('zero',0),('baseline',270-80-20),('addition',300-80-20)]:
        r=oracle['plans'][name]
        assert sum(D(row['cash_delta']) for row in r['ledger'])==net==D(r['cash']['net_cash'])
        assert D(r['cash']['pending_receipts'])==(0 if name=='zero' else 50)
    assert D(oracle['incremental_usd'])==200-170
    with ZipFile(root/'campaign-mc.zip') as z:
        mc=json.loads(z.read('report.json'))
        assert len(mc['candidates'])==2 and all(c['qualifies'] for c in mc['candidates'])
        mc_hash=sha256(z.read('report.json')).hexdigest()
    result=dict(generated_net=sum(profits),boundary_risk=11,ledger_increment=30)
    for route in ('generated','qualified','contribution'):
        data=json.loads((root/(route+'.json')).read_bytes())
        assert data['status']=='complete'
        def verify(label,proof):
            path=root/(route+'-'+label+'.zip')
            assert sha256(path.read_bytes()).hexdigest()==proof['archive_sha256']
            with ZipFile(path) as archive:
                assert sha256(archive.read('report.json')).hexdigest()==proof['sha256']
            return ZipFile(path)
        if route=='contribution':
            with verify('native',data['proof']) as z:
                result[route]=ledger(z,data['contribution'])
            continue
        if route=='qualified':
            assert data['mandate']['source']['monte_carlo_report_sha256']==mc_hash
        for phase,block in data['phases'].items():
            for role in (['is'] if route=='generated' else ['is','oos']):
                view=block[role]
                with verify(phase+'-'+role,view['proof']) as z:
                    result[route+'-'+phase+'-'+role]=phase_rows(z,phase,view)
                    if role=='oos':
                        result[phase+'-comparisons']=complementary(z,phase,view)
            if route=='qualified':
                assert [r['candidate_id'] for r in block['is']['candidates']]==[r['frozen_candidate_id'] for r in block['oos']['candidates']]
                q=block['oos']['candidates'][0]['prop_qualification']
                assert q['workload']['declared_account_paths']==(35000 if phase=='evaluation' else 15000)
                assert q['workload']['nested_refits']==0 and q['workload']['chronological_starts']==24
                assert q['status']=='GO' and q['forward_execution']['status']=='PENDING'
            else:
                assert 'oos' not in block
                if phase=='funded':
                    assert all(r['assessment']=='economic rejection' for r in view['candidates'])
    assert [r['total_days'] for r in result['generated-evaluation-is']]==[237,179]
    assert all(r['mean']==19*1500/16<2000 for r in result['generated-funded-is'])
    print(json.dumps(result,indent=2,default=str))


if __name__=='__main__':
    main(Path(sys.argv[1]))
