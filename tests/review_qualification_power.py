"""Read the AT42 exports with the standard library. No portal or price data needed."""
from collections import Counter, defaultdict
import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from math import comb, isclose, sqrt
from pathlib import Path
from random import Random
from statistics import NormalDist, mean, stdev
import sys
from zipfile import ZipFile


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def read(root):
    if not __debug__:
        raise RuntimeError('Verification requires Python assertions.')
    preview=json.loads((root/'power-preview.json').read_bytes())
    checks=json.loads((root/'power-checks.json').read_bytes())
    with ZipFile(root/'power.zip') as z:
        raw=z.read('report.json')
        csv_bytes=z.read('trials.csv')
    report=json.loads(raw)
    assert sha256(raw).hexdigest()==checks['seal']
    assert report['files']['trials.csv']==dict(bytes=len(csv_bytes),sha256=sha256(csv_bytes).hexdigest())
    s=report['session']
    assert checks['operational'] and checks['reconciled'] and not checks['release']
    assert s['id']==checks['session'] and s['status']==checks['status']=='complete'
    assert all(s[k]==v for k,v in preview.items())
    assert preview.pop('preview_sha256')==digest(preview)
    assert preview.pop('experiment_sha256')==digest(preview)
    n,b=s['night'],s['budget']
    spec,scope=n['qualification'],n['scope']
    g=spec['generator']
    assert n['policy_sha256']==digest(dict(policy=spec,scope=scope,engine=s['engine'],budget=b,mandate=s['mandate']))
    assert s['mandate']['version']=='research-power-v1' and s['mandate']['repeats']==99
    assert s['plan']['role']=='synthetic_calibration' and not s['plan']['oos_start'] and not n['final']
    assert g['bank']=='study' and g['version']=='paired-power-v1' and g['seeds']==list(range(1,100))
    assert spec['history']['trials']==2160 and spec['history']['planned']==150
    assert spec['calibration'] and not spec['control_methods'] and spec['repetitions']==99
    days=scope['sessions']
    assert digest([g,days])==scope['sha256']==s['plan']['source_sha256']
    assert days==sorted(set(days)) and len(days)==341
    assert scope['walk_forward']=='rolling' and scope['training_months']==12
    assert g['targets']['maximum_noise']==.05 and g['targets']['minimum_strong']==.80
    assert g['targets']['minimum_repeats']==99 and spec['screen']['embargo']==1
    assert spec['version']=='offline-qualification-v1'
    reference=json.loads((root.parent/'D30/rates-preview.json').read_bytes())['night']['qualification']
    assert set(reference)==set(spec)
    assert {k for k in spec if spec[k]!=reference[k]}=={'history','generator','seed_schedule','limitations'}
    assert spec['costs']==dict(tick=500,commission=250,base=1,stress=2,severe=3)
    assert b['paths']==1287 and b['executions']==396396 and not b['calls']
    u=s['usage']
    assert not (u['calls'] or u['uncertain'] or u['turns_requested'] or u['overrun_seconds'])
    assert u['verified']+u['released']==b['executions']
    a=s['records']['assessment']
    rows=list(csv.DictReader(io.StringIO(csv_bytes.decode())))
    assert rows[0]['result']==a['result']=='complete'
    assert int(rows[0]['executions'])==a['executions']==u['verified']==checks['verified']
    assert sum(r['executions'] for r in a['calibration'])==u['verified']
    return days,g,a,rows[1:]


def anchor_check(anchor,train,validation):
    # The five-minute reference rule trades at 08:38 even on non-signal days.
    assert anchor['training']==sum(train) and anchor['validation']==sum(validation)
    assert anchor['severe']==sum(train)-1000*len(train)
    blocks=[sum(train[i:i+5]) for i in range(0,len(train)-4,5)]
    n=len(blocks)
    losses=sum(v<=0 for v in blocks)
    tail=min(1,2160*sum(comb(n,i) for i in range(losses+1))/2**n)
    lower=(mean(blocks)-NormalDist().inv_cdf(1-.05/2160)*stdev(blocks)/sqrt(n))/5
    assert isclose(anchor['tail'],tail) and isclose(anchor['lower'],lower,abs_tol=1e-10)
    return tail<=.05 and lower>0


def outcome(values):
    peak=balance=loss=0
    for value in values:
        balance+=value
        peak=max(peak,balance)
        loss=max(loss,peak-balance)
    return dict(trades=len(values),net=balance,drawdown=loss)


def check_path(row,line,months,draws,case):
    side,drift,regime,expiry=case
    sign=1 if side=='long' else -1
    active={d for d,(width,_) in draws.items() if side and (not expiry or d[:7]<expiry)
            and (not regime or (width>=4)==(regime=='wide'))}
    moves={d:shock+(sign*drift if d in active else 0) for d,(_,shock) in draws.items()}
    ref={day:500*(sign*move-5) for day,move in moves.items()}
    decisions=row['decisions']
    assert [d['month'] for d in decisions]==['2023-01','2023-02','2023-03','2023-04','final']
    counts=Counter()
    base,stress=[],[]
    delay=None
    for i,d in enumerate(decisions):
        assert sum(d['verdicts'].values())==30 and len(bytes.fromhex(d['freeze']))==32
        if side:
            train=[ref[x] for month in months[i:i+11] for x in month]
            valid=[ref[x] for x in months[i+11][1:]]
            passed=anchor_check(d['anchor'],train,valid)
            if i<4:
                counts['anchor_fits']+=1
                counts['severe_positive']+=sum(train)>1000*len(train)
                counts['adjusted_positive']+=passed
        expired=expiry and (i==4 or d['month']>=expiry)
        selected=d['selected']
        if expired and delay is None and counts['captures'] and selected is None:
            delay=i-(int(expiry[-2:])-1)
        if i==4:
            assert selected==row['selected'] and 'fills' not in d
            break
        test=months[i+12][1:]
        counts['opportunities']+=len(active.intersection(test))
        if selected is None:
            assert d['fills']==[]
            continue
        # These are the only two winning schedules observed in this saved study.
        direction={'explore-impulse-3':'long','explore-reversion-3':'short'}[selected]
        for j,(day,fill) in enumerate(zip(test,d['fills'],strict=True)):
            gross=(500 if direction=='long' else -500)*moves[day]
            assert fill==[j,direction,518,520,gross-1500,gross-2500]
            base.append(gross-1500)
            stress.append(gross-2500)
            if day not in active:
                counts['inactive']+=1
            elif direction==side:
                counts['captures']+=1
                counts['captured_net']+=stress[-1]
            else:
                counts['mistimed']+=1
            if expired:
                counts['post_trades']+=1
                counts['post_net']+=stress[-1]
    assert row['base']==outcome(base) and row['stress']==outcome(stress)
    assert row['months_to_cash']==delay
    cash=sum(d['selected'] is None for d in decisions[:4])
    assert row['cash_months']==cash and row['executions']==308-2*cash
    detected=counts['captured_net']>0
    assert row['detected']==detected and row['acted']==bool(stress)
    for k in ('captures','opportunities','captured_net','inactive','mistimed','post_trades','post_net'):
        assert row[k]==counts[k]
    for k in ('case','seed','executions','cash_months','detected','acted','captures','opportunities',
              'captured_net','inactive','mistimed','post_trades','post_net','months_to_cash','selected'):
        assert line[k]==('' if row[k] is None else str(row[k]))
    assert Decimal(line['net_usd'])*100==sum(stress) and int(line['trades'])==len(stress)
    counts.update(dict(traded=bool(stress),detection=detected,positive=sum(stress)>0,net=sum(stress),
                       missed=bool(counts['opportunities']) and not detected))
    return counts,delay


def bounds(k):
    # Roots of the binomial score inequality, with one observation per seed.
    z2=1.96**2
    delta=sqrt(z2**2+4*z2*k*(1-k/99))
    return [(2*k+z2+x)/(2*(99+z2)) for x in (-delta,delta)]


def check(root):
    days,g,a,lines=read(root)
    groups=defaultdict(list)
    for day in days:
        groups[day[:7]].append(day)
    assert list(groups)==[f'2022-{i:02}' for i in range(1,13)]+[f'2023-0{i}' for i in range(1,5)]
    months=list(groups.values())
    design={'noise':(None,0,None,None)}
    for side,regime,expiry in [('long','wide','2023-02'),('short','narrow','2023-03')]:
        for size in (6,8,10,14):
            design[f'{side}_{size}']=(side,size,None,None)
        design[side+'_conditional']=(side,14,regime,None)
        design[side+'_temporary']=(side,14,None,expiry)
    assert g['case_order']==list(design)
    for name,(side,size,regime,expiry) in design.items():
        assert g['scenarios'][name]==dict(side=side,drift=size,regime=regime,expires=expiry)
    totals,delays=defaultdict(Counter),defaultdict(Counter)
    assert len(lines)==len(a['calibration'])==1287
    records=iter(zip(a['calibration'],lines,strict=True))
    for seed in range(1,100):
        rng=Random(f'paired-power-v1/study/{seed}')
        draws={day:(rng.randint(1,6),rng.choice([-10,10])) for day in days}
        for name,case in design.items():
            row,line=next(records)
            assert (row['seed'],row['case'])==(seed,name)
            counts,delay=check_path(row,line,months,draws,case)
            totals[name].update(counts)
            if case[-1] and counts['captures']:
                delays[name]['censored' if delay is None else str(delay)]+=1
    review=a['review']
    assert review['baseline']==dict(trades=0,net=0,detections=0,false_positives=0)
    assert set(review['scenarios'])==set(design)
    for name,metrics in review['scenarios'].items():
        counts=totals[name]
        assert set(metrics)=={'traded','positive','detection','opportunities','captures','captured_net',
                              'inactive','mistimed','post_trades','post_net','net','missed','delays',
                              'anchor_fits','severe_positive','adjusted_positive'}
        for key,value in metrics.items():
            if key=='delays':
                assert value==dict(delays[name])
            elif key in ('traded','positive','detection'):
                k=counts[key]
                assert value['count']==k and value['total']==99 and value['rate']==k/99
                for endpoint,expected in zip(('low','high'),bounds(k)):
                    assert isclose(value[endpoint],expected,abs_tol=1e-12)
            else:
                assert value==counts[key]
        print(name,counts['traded'],'traded,',counts['detection'],'detected,',counts['post_trades'],'after expiry')
    noise=bounds(totals['noise']['traded'])[1]
    checks=dict(noise=noise<=.05)
    for side in ('long','short'):
        checks[side+'_weak']=bounds(totals[side+'_6']['detection'])[0]>noise
        checks[side+'_strong']=bounds(totals[side+'_14']['detection'])[0]>=.8
    assert checks==review['checks'] and not review['release']
    assert review['verdict']==('QUALIFIED FOR REVIEW' if all(checks.values()) else 'RESEARCH FURTHER')
    print(a['executions'],'evaluations,',review['verdict'],checks)


if __name__=='__main__':
    check(Path(sys.argv[1]))
