"""D34 archive verification using the standard library and independent D32/D33 arithmetic."""
import csv
from collections import Counter, defaultdict
from decimal import Decimal
from hashlib import sha256
import io
import json
from math import isclose
from pathlib import Path
from random import Random
import sys
from zipfile import ZipFile

from review_qualification_power import bounds, digest, outcome
from review_qualification_diagnosis import evidence


ARMS = ['baseline','longer','within','combined','suspended']
DESIGN = {'noise':(None,0,None,None)}
for side,band,expiry in [('long','wide','2023-02'),('short','narrow','2023-03')]:
    for kind,size in [('weak',6),('moderate',9),('strong',15)]:
        DESIGN[side+'_'+kind]=(side,size,None,None)
    DESIGN[side+'_conditional']=(side,15,band,None)
    DESIGN[side+'_temporary']=(side,15,None,expiry+'-01')
DESIGN['long_band_expiry']=('long',15,'wide','2023-02-15')
DESIGN['short_band_expiry']=('short',15,'narrow','2023-03-15')


def read(root):
    if not __debug__:
        raise RuntimeError('Verification requires Python assertions.')
    preview=json.loads((root/'suspension-preview.json').read_bytes())
    checks=json.loads((root/'suspension-checks.json').read_bytes())
    with ZipFile(root/'suspension.zip') as z:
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
    assert s['mandate']['version']=='research-suspension-v1' and s['mandate']['repeats']==99
    assert s['plan']['role']=='synthetic_calibration' and not s['plan']['oos_start'] and not n['final']
    assert g['bank']=='study' and g['version']=='early-suspension-v1' and g['seeds']==list(range(1,100))
    assert spec['history']['trials']==2160 and spec['history']['planned_by_arm']==dict(
        baseline=150,longer=150,within=210,combined=210,suspended=210)
    assert g['arms']==ARMS and g['case_order']==list(DESIGN)
    assert g['training']==dict(baseline=11,longer=23,within=11,combined=23,suspended=23)
    assert g['monitor']['trades']==6 and g['monitor']['threshold_cents']==-18000 and g['monitor']['threshold_ticks']==-36
    assert g['proposals']==dict(baseline=10,longer=10,within=14,combined=14,suspended=14)
    for name,(side,drift,regime,expires) in DESIGN.items():
        assert g['scenarios'][name]==dict(side=side,drift=drift,regime=regime,expires=expires)
    assert spec['calibration'] and not spec['control_methods'] and spec['repetitions']==99
    days=scope['sessions']
    assert digest([g,days])==scope['sha256']==s['plan']['source_sha256']
    assert days==sorted(set(days)) and len(days)==599
    assert scope['walk_forward']=='rolling' and scope['training_months']==24
    reference=json.loads((root.parent/'D33/diagnosis-preview.json').read_bytes())['night']['qualification']
    assert set(reference)==set(spec)
    assert {k for k in spec if spec[k]!=reference[k]}=={'history','generator','seed_schedule'}
    assert b['paired_markets']==1287 and b['paths']==6435 and b['executions']==2445300 and not b['calls']
    u=s['usage']
    assert not (u['calls'] or u['uncertain'] or u['turns_requested'] or u['overrun_seconds'])
    assert u['verified']+u['released']==b['executions']
    a=s['records']['assessment']
    rows=list(csv.DictReader(io.StringIO(table.decode())))
    assert rows[0]['result']==a['result']=='complete'
    assert int(rows[0]['executions'])==a['executions']==u['verified']==checks['verified']
    assert sum(r['executions'] for r in a['calibration'])==u['verified']
    return days,a,rows[1:]


def schedule(selected,days,width,move):
    """Resolve the observed impulse/reversion schedules at the fixed native entry."""
    if not selected:
        return []
    *tag,family,hold=selected.split('-')
    assert hold=='3' and tag in (['explore'],['band','narrow'],['band','wide'])
    direction={'impulse':'long','reversion':'short'}[family]
    fills=[]
    for index,day in enumerate(days):
        if tag[0]=='band' and (width[day]>=4)!=(tag[1]=='wide'):
            continue
        ticks=move[day] if direction=='long' else -move[day]
        # Submitted signal extremes put the stop 18 ticks from the reference.
        gross=500*max(-18,ticks)
        fills.append([index,direction,518,519 if ticks<=-17 else 520,gross-1500,gross-2500])
    return fills


def verify_selection(selected,train,valid,width,move,expanded):
    if not selected:
        return
    *tag,family,hold=selected.split('-')
    assert hold=='3' and (tag==['explore'] or expanded and tag in (['band','narrow'],['band','wide']))
    active={d for d in train+valid if tag==['explore'] or (width[d]>=4)==(tag[1]=='wide')}
    sign={'impulse':1,'reversion':-1}[family]
    values={d:500*(max(-18,sign*move[d])-5) for d in active}
    issues=evidence(train,valid,values,width,active,tag[0]=='band')
    assert not issues,(selected,issues)


def pause(fills,days):
    # Independent fixed slices over the unsuspended schedule. The triggering fill stays.
    for end in range(6,len(fills)+1):
        loss=sum(f[5] for f in fills[end-6:end])
        if loss<=-18000:
            index=fills[end-1][0]
            return fills[:end],fills[end:],dict(day=days[index],index=index,loss_cents=loss)
    return fills,[],None


def examine(row,line,months,width,move,active,design,reference):
    side,_,_,expiry=design
    arm=row['arm']
    guarded=arm=='suspended'
    expanded=arm not in ('baseline','longer')
    start=12 if arm in ('baseline','within') else 0
    decisions=row['decisions']
    assert [d['month'] for d in decisions]==['2023-01','2023-02','2023-03','2023-04','final']
    base,stress=[],[]
    counts=Counter()
    for i,d in enumerate(decisions):
        selected=d['selected']
        assert len(bytes.fromhex(d['freeze']))==32
        if guarded:
            same=reference['decisions'][i]
            assert same['selected']==selected and same['freeze']==d['freeze']
        elif selected:
            train=[day for m in months[start+i:23+i] for day in m]
            verify_selection(selected,train,months[23+i][1:],width,move,expanded)
        if i==4:
            assert selected==row['selected'] and 'fills' not in d and 'trigger' not in d
            break
        days=months[24+i][1:]
        counts['opportunities']+=len(active.intersection(days))
        expected=schedule(selected,days,width,move)
        if guarded:
            assert same['fills']==expected
            expected,omitted,event=pause(expected,days)
            assert d.get('trigger')==event
            counts['alerts']+=event is not None
            before=[f for f in omitted if not expiry or days[f[0]]<expiry]
            counts['premature']+=bool(before)
            counts['skipped']+=len(omitted)
            counts['skipped_before']+=len(before)
            counts['skipped_net']+=sum(f[5] for f in omitted)
            counts['skipped_post_net']+=sum(f[5] for f in omitted[len(before):])
        else:
            assert 'trigger' not in d
        assert d['fills']==expected,(row['seed'],row['case'],arm,i,d['fills'][:2],expected[:2])
        for index,direction,entry,_,b,s in expected:
            day=days[index]
            base.append(b)
            stress.append(s)
            if day not in active:
                counts['inactive']+=1
            elif direction==side and entry==518:
                counts['captures']+=1
                counts['captured_net']+=s
            else:
                counts['mistimed']+=1
            if expiry and day>=expiry:
                counts['post_trades']+=1
                counts['post_net']+=s
    assert row['base']==outcome(base) and row['stress']==outcome(stress)
    cash=sum(d['selected'] is None for d in decisions[:4])
    assert row['cash_months']==cash and row['executions']==(428 if expanded else 308)-2*cash
    hit=counts['captured_net']>0
    clean=hit and sum(stress)>0 and len(stress)==counts['captures']+counts['post_trades']
    assert row['detected']==hit and row['acted']==bool(stress) and row['clean']==clean
    fields=('captures','opportunities','captured_net','inactive','mistimed','post_trades','post_net',
            'alerts','premature','skipped','skipped_before','skipped_net','skipped_post_net')
    for k in fields:
        assert row[k]==counts[k]
    for k in (*fields,'case','seed','arm','executions','cash_months','detected','acted','clean','selected'):
        assert line[k]==('' if row[k] is None else str(row[k]))
    assert Decimal(line['net_usd'])*100==sum(stress) and int(line['trades'])==len(stress)
    counts.update(dict(acted=bool(stress),detected=hit,clean=clean,net=sum(stress),trades=len(stress)))
    return counts


def reconstruct(days,assessment,lines,bank,seeds):
    groups=defaultdict(list)
    for day in days:
        groups[day[:7]].append(day)
    months=list(groups.values())
    assert list(groups)==[f'{2021+i//12}-{i%12+1:02}' for i in range(28)]
    assert len(lines)==len(assessment['calibration'])==65*len(seeds)
    records=iter(zip(assessment['calibration'],lines,strict=True))
    by_group=defaultdict(list)
    for seed in seeds:
        rng=Random(f'early-suspension-v1/{bank}/{seed}')
        width,shock={},{}
        for day in days:
            width[day],shock[day]=rng.randint(1,6),rng.choice([-12,12])
        for name,case in DESIGN.items():
            side,drift,regime,expiry=case
            active={d for d in days if side and (not expiry or d<expiry)
                    and (not regime or (width[d]>=4)==(regime=='wide'))}
            move={d:shock[d]+((drift if side=='long' else -drift) if d in active else 0) for d in days}
            reference=None
            for arm in ARMS:
                row,line=next(records)
                assert (row['seed'],row['case'],row['arm'])==(seed,name,arm)
                if arm=='combined':
                    reference=row
                by_group[name,arm].append(examine(row,line,months,width,move,active,case,reference))
    return by_group


def compare(groups,review,n):
    assert review['cash']==dict(trades=0,net=0,detected=0)
    assert set(review['scenarios'])==set(review['pairs'])==set(DESIGN)
    totals={}
    for name in DESIGN:
        for arm in ARMS:
            metric=review['scenarios'][name][arm]
            total=totals[name,arm]=Counter()
            for path in groups[name,arm]:
                total.update(path)
            for k in ('net','trades','opportunities','captures','inactive','mistimed','post_net','post_trades'):
                assert metric[k]==total[k]
            for k in ('clean','acted','detected'):
                stat=metric[k]
                count=total[k]
                assert stat['count']==count and stat['total']==n and stat['rate']==count/n
                if n==99:
                    for endpoint,value in zip(('low','high'),bounds(count)):
                        assert isclose(value,stat[endpoint],abs_tol=1e-12)
        pairs=list(zip(groups[name,'combined'],groups[name,'suspended'],strict=True))
        c,s=totals[name,'combined'],totals[name,'suspended']
        delta=[y['net']-x['net'] for x,y in pairs]
        expected=dict(improved=sum(d>0 for d in delta),worse=sum(d<0 for d in delta),unchanged=delta.count(0),
                      gains=sum(y['clean'] and not x['clean'] for x,y in pairs),
                      losses=sum(x['clean'] and not y['clean'] for x,y in pairs),
                      alerts=s['alerts'],premature=s['premature'],premature_paths=sum(y['premature']>0 for _,y in pairs),
                      skipped=c['trades']-s['trades'],skipped_before=s['skipped_before'],net_change=sum(delta),
                      post_savings=s['post_net']-c['post_net'],lost_captures=c['captures']-s['captures'])
        assert expected==review['pairs'][name]
    return totals


def check(root):
    days,a,lines=read(root)
    grouped=reconstruct(days,a,lines,'study',range(1,100))
    review=a['review']
    totals=compare(grouped,review,99)
    checks=dict(noise=max(bounds(totals['noise',arm]['acted'])[1] for arm in ARMS)<=.05)
    for name in DESIGN:
        side,_,band,expiry=DESIGN[name]
        c,s=totals[name,'combined'],totals[name,'suspended']
        print(name,[totals[name,arm]['clean'] for arm in ARMS],s['alerts'],'alerts,',s['skipped'],'skips')
        if not side or name.endswith('_weak'):
            continue
        captures=c['captures']>0 and 100*s['captures']>=95*c['captures']
        if expiry:
            checks[name]=(captures and c['post_trades']>0 and 5*s['post_trades']<=4*c['post_trades']
                          and s['post_net']>c['post_net'] and s['net']>=c['net'])
        else:
            floor=.5 if band else .8
            checks[name+'_detection']=bounds(min(c['clean'],s['clean']))[0]>=floor
            checks[name+'_retention']=(captures and c['net']>0 and 100*s['net']>=95*c['net']
                                       and review['pairs'][name]['losses']<=5)
            if band:
                checks[side+'_gain']=all(c['clean']>totals[name,arm]['clean'] for arm in ['within','longer'])
    assert checks==review['checks'] and not review['release']
    assert review['verdict']==('QUALIFIED FOR REVIEW' if all(checks.values()) else 'RESEARCH FURTHER')
    print(a['executions'],'evaluations,',sum(x['trades'] for x in totals.values()),'fills,',
          sum(checks.values()),'of',len(checks),review['verdict'],[k for k,v in checks.items() if not v])


if __name__=='__main__':
    check(Path(sys.argv[1]))
