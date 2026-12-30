"""Independent D33 export checks. Uses only the standard library and D32's offline arithmetic."""
import csv
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import io
import json
from math import comb, isclose, sqrt
from pathlib import Path
from random import Random
from statistics import NormalDist, median, stdev
import sys
from zipfile import ZipFile

from review_qualification_power import anchor_check, bounds, digest, outcome


ARMS = ['baseline','longer','expanded','within']
DESIGN = {'noise':(None,0,None,None)}
for side,band,expiry in [('long','wide','2023-02'),('short','narrow','2023-03')]:
    for kind,size in [('weak',6),('moderate',9),('strong',15)]:
        DESIGN[side+'_'+kind]=(side,size,None,None)
    DESIGN[side+'_conditional']=(side,15,band,None)
    DESIGN[side+'_temporary']=(side,15,None,expiry)


def read(root):
    if not __debug__:
        raise RuntimeError('Verification requires Python assertions.')
    preview=json.loads((root/'diagnosis-preview.json').read_bytes())
    checks=json.loads((root/'diagnosis-checks.json').read_bytes())
    with ZipFile(root/'diagnosis.zip') as z:
        raw=z.read('report.json')
        table=z.read('trials.csv')
    report=json.loads(raw)
    assert sha256(raw).hexdigest()==checks['seal']
    assert report['files']['trials.csv']==dict(bytes=len(table),sha256=sha256(table).hexdigest())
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
    assert s['mandate']['version']=='research-diagnosis-v1' and s['mandate']['repeats']==99
    assert s['plan']['role']=='synthetic_calibration' and not s['plan']['oos_start'] and not n['final']
    assert g['bank']=='study' and g['version']=='missed-signals-v1' and g['seeds']==list(range(1,100))
    assert spec['history']['trials']==2160 and spec['history']['planned_by_arm']==dict(
        baseline=150,longer=150,expanded=210,within=210)
    assert g['arms']==ARMS and g['case_order']==list(DESIGN)
    assert g['training']==dict(baseline=11,longer=23,expanded=11,within=11)
    for name,(side,drift,regime,expires) in DESIGN.items():
        assert g['scenarios'][name]==dict(side=side,drift=drift,regime=regime,expires=expires)
    assert spec['calibration'] and not spec['control_methods'] and spec['repetitions']==99
    days=scope['sessions']
    assert digest([g,days])==scope['sha256']==s['plan']['source_sha256']
    assert days==sorted(set(days)) and len(days)==599
    assert scope['walk_forward']=='rolling' and scope['training_months']==24
    reference=json.loads((root.parent/'D32/power-preview.json').read_bytes())['night']['qualification']
    assert set(reference)==set(spec)
    assert {k for k in spec if spec[k]!=reference[k]}=={'history','generator','seed_schedule','limitations'}
    assert b['paired_markets']==1089 and b['paths']==4356 and b['executions']==1603008 and not b['calls']
    u=s['usage']
    assert not (u['calls'] or u['uncertain'] or u['turns_requested'] or u['overrun_seconds'])
    assert u['verified']+u['released']==b['executions']
    a=s['records']['assessment']
    rows=list(csv.DictReader(io.StringIO(table.decode())))
    assert rows[0]['result']==a['result']=='complete'
    assert int(rows[0]['executions'])==a['executions']==u['verified']==checks['verified']
    assert sum(r['executions'] for r in a['calibration'])==u['verified']
    return days,a,rows[1:]


def evidence(train,valid,values,width,active,within,*,trials=2160,distinct=False):
    """Exact scheduled rule. All three holds see the same single price movement."""
    path=[values[d] if d in active else 0 for d in train]
    observed=[d for d in train if d in active]
    test=[values[d] for d in valid if d in active]
    net=sum(path)
    blocks=[sum(path[i:i+5]) for i in range(0,len(path)-4,5)]
    n=len(blocks)
    failures=sum(x<=0 for x in blocks)
    tail=trials*sum(comb(n,k) for k in range(failures+1))/2**n
    lower=(sum(blocks)/n-NormalDist().inv_cdf(1-.05/trials)*stdev(blocks)/sqrt(n))/5
    reasons=set()
    if len(observed)<30 or len(test)<8 or n<10:
        reasons.add('sample')
    if net<=0 and len(observed)>=30:
        reasons.add('training')
    if sum(test)<=0 and len(test)>=8:
        reasons.add('validation')
    if tail>.05 or lower<=0:
        reasons.add('adjusted')
    if net<=1000*len(observed):
        reasons.add('cost')
    if max(path)>=net/2:
        reasons.add('concentration')
    if net<0:
        reasons.add('neighbors')
    cuts=[len(path)*i//3 for i in range(4)]
    parts=[sum(path[i:j]) for i,j in zip(cuts,cuts[1:])]
    if parts[-1]<=0 or sum(x>0 for x in parts)<2:
        reasons.add('stability')
    if max(outcome(path)['drawdown'],outcome(test)['drawdown'])>1500000:
        reasons.add('risk')
    spans=[width[d] for d in (observed if within else train)]
    split=median(set(spans) if distinct else spans)
    buckets=[[values[d] for d in observed if (width[d]>split)==high] for high in (False,True)]
    if min(map(len,buckets))<5:
        reasons.add('coverage')
    elif min(map(sum,buckets))<-.5*net:
        reasons.add('regime_loss')
    return sorted(reasons)


def examine(row,line,months,width,move,active,design):
    side,_,band,expiry=design
    arm=row['arm']
    expanded=arm in ('expanded','within')
    count=42 if expanded else 30
    first=0 if arm=='longer' else 12
    sign=1 if side=='long' else -1
    values={day:(sign*v-5)*500 for day,v in move.items()}
    family='impulse' if sign>0 else 'reversion'
    decisions=row['decisions']
    assert [d['month'] for d in decisions]==['2023-01','2023-02','2023-03','2023-04','final']
    base,stress=[],[]
    counts,status,overlap,alone=Counter(),Counter(),Counter(),Counter()
    delay=None
    for i,d in enumerate(decisions):
        assert sum(d['verdicts'].values())==count and len(bytes.fromhex(d['freeze']))==32
        train=[x for group in months[first+i:23+i] for x in group]
        valid=months[23+i][1:]
        if side:
            anchor_check(d['anchor'],[values[x] for x in train],[values[x] for x in valid])
        expired=expiry and (i==4 or d['month']>=expiry)
        selected=d['selected']
        if expired and delay is None and counts['captures'] and selected is None:
            delay=i-(int(expiry[-2:])-1)
        if i==4:
            assert selected==row['selected'] and 'fills' not in d and 'matches' not in d
            break
        test=months[24+i][1:]
        opportunities=len(active.intersection(test))
        counts['opportunities']+=opportunities
        if opportunities:
            matches={}
            if expanded or not band:
                prefix=f'band-{band}' if band else 'explore'
                errors=evidence(train,valid,values,width,active,arm=='within' and band)
                matches={f'{prefix}-{family}-{hold}':errors for hold in (3,5,7)}
            assert matches==d['matches'],(row['seed'],row['case'],arm,i,matches,d['matches'])
            if not matches:
                state='absent'
            elif errors:
                state='blocked'
                overlap.update(errors)
                if len(errors)==1:
                    alone.update(errors)
            elif selected in matches:
                state='selected'
            else:
                state='outranked'
            assert d['status']==state and (selected not in matches or not matches[selected])
            status[state]+=1
        else:
            assert 'matches' not in d and 'status' not in d
        if not selected:
            assert d['fills']==[]
            continue
        *tag,mechanism,hold=selected.split('-')
        assert hold=='3' and (tag==['explore'] or expanded and tag in (['band','wide'],['band','narrow']))
        direction={'impulse':'long','reversion':'short'}[mechanism]
        fills=[]
        for j,day in enumerate(test):
            if tag[0]=='band' and (width[day]>=4)!=(tag[1]=='wide'):
                continue
            gross=(500 if direction=='long' else -500)*move[day]
            base.append(gross-1500)
            stress.append(gross-2500)
            fills.append([j,direction,518,520,base[-1],stress[-1]])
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
        assert d['fills']==fills
    assert row['base']==outcome(base) and row['stress']==outcome(stress)
    assert row['months_to_cash']==delay
    cash=sum(d['selected'] is None for d in decisions[:4])
    assert row['cash_months']==cash and row['executions']==10*count+8-2*cash
    detected=counts['captured_net']>0
    clean=detected and sum(stress)>0 and len(stress)==counts['captures']+counts['post_trades']
    assert row['detected']==detected and row['acted']==bool(stress) and row['clean']==clean
    for k in ('captures','opportunities','captured_net','inactive','mistimed','post_trades','post_net'):
        assert row[k]==counts[k]
    for key in ('absent','blocked','selected','outranked'):
        assert row[key+'_months']==int(line[key+'_months'])==status[key]
    for k in ('case','seed','arm','executions','cash_months','detected','acted','clean','captures','opportunities',
              'captured_net','inactive','mistimed','post_trades','post_net','months_to_cash','selected'):
        assert line[k]==('' if row[k] is None else str(row[k]))
    assert Decimal(line['net_usd'])*100==sum(stress) and int(line['trades'])==len(stress)
    counts.update(dict(acted=bool(stress),detected=detected,clean=clean,net=sum(stress)))
    return counts,status,overlap,alone,delay


def reconstruct(days,assessment,lines,bank,seeds):
    groups=defaultdict(list)
    for day in days:
        groups[day[:7]].append(day)
    months=list(groups.values())
    assert list(groups)==[f'{2021+i//12}-{i%12+1:02}' for i in range(28)]
    assert len(lines)==len(assessment['calibration'])==44*len(seeds)
    records=iter(zip(assessment['calibration'],lines,strict=True))
    by_group=defaultdict(list)
    for seed in seeds:
        rng=Random(f'missed-signals-v1/{bank}/{seed}')
        width,shock={},{}
        for day in days:
            width[day],shock[day]=rng.randint(1,6),rng.choice([-11,11])
        for name,case in DESIGN.items():
            side,drift,regime,expiry=case
            active={d for d in days if side and (not expiry or d[:7]<expiry)
                    and (not regime or (width[d]>=4)==(regime=='wide'))}
            move={d:shock[d]+((drift if side=='long' else -drift) if d in active else 0) for d in days}
            for arm in ARMS:
                row,line=next(records)
                assert (row['seed'],row['case'],row['arm'])==(seed,name,arm)
                by_group[name,arm].append(examine(row,line,months,width,move,active,case))
    return by_group


def check(root):
    days,a,lines=read(root)
    grouped=reconstruct(days,a,lines,'study',range(1,100))
    review=a['review']
    assert review['cash']==dict(trades=0,net=0,detected=0)
    assert set(review['scenarios'])==set(DESIGN)
    pairs={}
    for name in DESIGN:
        outcomes={}
        for arm in ARMS:
            metrics=review['scenarios'][name][arm]
            group=grouped[name,arm]
            for key in ('net','opportunities','captures','inactive','mistimed','post_net','post_trades'):
                assert metrics[key]==sum(entry[0][key] for entry in group)
            for i,key in enumerate(['status','overlap','alone'],1):
                assert metrics[key]==dict(sum((entry[i] for entry in group),Counter()))
            delays=Counter('censored' if d is None else str(d) for c,_,_,_,d in group
                           if DESIGN[name][-1] and c['captures'])
            assert dict(delays)==metrics['delays']
            for k in ('clean','acted','detected'):
                stat=metrics[k]
                n=sum(entry[0][k] for entry in group)
                assert stat['count']==n and stat['total']==99 and stat['rate']==n/99
                for endpoint,value in zip(('low','high'),bounds(n)):
                    assert isclose(value,stat[endpoint],abs_tol=1e-12)
            outcomes[arm]={i for i,entry in enumerate(group) if entry[0]['clean']}
        pairs[name]={}
        for first,second in [('longer','baseline'),('expanded','baseline'),('within','baseline'),('within','expanded')]:
            x,y=outcomes[first],outcomes[second]
            pairs[name][first+'_'+second]=dict(gains=len(x-y),losses=len(y-x))
        print(name, {k:len(v) for k,v in outcomes.items()})
    assert review['pairs']==pairs
    def total(name,arm,k):
        return sum(x[0][k] for x in grouped[name,arm])
    checks=dict(noise=all(bounds(total('noise',arm,'acted'))[1]<=.05 for arm in ARMS))
    for s in ('long_','short_'):
        checks[s+'strong']=all(bounds(total(s+'strong',arm,'clean'))[0]>=.80 for arm in ARMS)
        checks[s+'longer']=total(s+'moderate','longer','clean')>total(s+'moderate','baseline','clean')
        conditional=total(s+'conditional','within','clean')
        checks[s+'gains']=conditional>max(total(s+'conditional',a,'clean') for a in ['baseline','expanded'])
        checks[s+'conditional']=bounds(conditional)[0]>=.50
        checks[s+'expiry']=all(sign*total(s+'temporary','within',k)>=sign*total(s+'temporary','baseline',k)
                               for k,sign in [('post_trades',-1),('post_net',1)])
    assert checks==review['checks'] and not review['release']
    assert review['verdict']==('QUALIFIED FOR REVIEW' if all(checks.values()) else 'RESEARCH FURTHER')
    fills=sum(row['stress']['trades'] for row in a['calibration'])
    print(a['executions'],'evaluations,',fills,'fills,',review['verdict'],checks)


if __name__=='__main__':
    check(Path(sys.argv[1]))
