"""Read-only D35 archive reconciliation. Standard library only, no AlphaQuest imports."""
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
from review_qualification_suspension import schedule, verify_selection


def design(kind):
    cases={'noise':dict(side=None,drift=0)}
    for side in ['long','short']:
        prefix=side+'_'
        base=dict(side=side,drift=15)
        narrow,wide=[1,2,3],[4,5,6]
        cases[prefix+'moderate']=dict(side=side,drift=9)
        if kind=='discovery':
            arms=['baseline','longer','within','combined']
            cases[prefix+'strong']=base
            cases[prefix+'volatile']=dict(side=side,drift=9,volatile=True)
            cases[prefix+'conditional']=dict(base,widths=narrow if side=='long' else wide)
            cases[prefix+'shifted']=dict(base,widths=[1,2] if side=='long' else [5,6])
        else:
            arms=['combined','suspended','recovery']
            band=dict(base,widths=wide if side=='long' else narrow)
            cases[prefix+'conditional']=band
            for day in ['01','15']:
                cases[prefix+'all_'+day]=dict(base,expires='2023-03-'+day)
                cases[prefix+'band_'+day]=dict(band,expires='2023-03-'+day)
            cases[prefix+'interrupted']=dict(base,gap=['2023-02-01','2023-02-15'])
    return arms,cases


def sealed(root,kind):
    if not __debug__:
        raise RuntimeError('Verification requires Python assertions.')
    preview=json.loads((root/f'{kind}-preview.json').read_bytes())
    checks=json.loads((root/f'{kind}-checks.json').read_bytes())
    with ZipFile(root/f'{kind}.zip') as z:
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
    return s,checks,table


def read(root,kind):
    s,checks,table=sealed(root,kind)
    n,b=s['night'],s['budget']
    spec,scope=n['qualification'],n['scope']
    g=spec['generator']
    assert s['mandate']['version']=='research-resilience-v1' and s['mandate']['repeats']==99
    assert s['mandate']['experiment']==kind==g['experiment']
    assert s['plan']['role']=='synthetic_calibration' and not s['plan']['oos_start'] and not n['final']
    assert g['bank']=='study' and g['version']=='discovery-recovery-v1' and g['seeds']==list(range(1,100))
    arms,cases=design(kind)
    assert g['arms']==arms and g['case_order']==list(cases) and g['scenarios']==cases
    assert g['training']=={a:11 if a in ['baseline','within'] else 23 for a in arms}
    assert g['proposals']=={a:10 if a in ['baseline','longer'] else 14 for a in arms}
    assert spec['history']['planned_by_arm']=={a:15*g['proposals'][a] for a in arms}
    if kind=='recovery':
        m=g['monitor']
        assert [m[k] for k in ('trades','threshold_cents','threshold_ticks','shadows','positives')]==[6,-18000,-36,3,2]
    else:
        assert 'monitor' not in g
    assert spec['calibration'] and not spec['control_methods'] and spec['repetitions']==99
    days=scope['sessions']
    assert digest([g,days])==scope['sha256']==s['plan']['source_sha256']
    assert days==sorted(set(days)) and len(days)==599
    assert scope['walk_forward']=='rolling' and scope['training_months']==24
    reference=json.loads((Path(__file__).resolve().parents[1]/'docs/autonomous_research/evidence/D34/suspension-preview.json').read_bytes())['night']
    assert days==reference['scope']['sessions'] and spec['history']['trials']==2160
    ref=reference['qualification']
    assert set(ref)==set(spec) and {k for k in spec if spec[k]!=ref[k]}=={'history','generator','seed_schedule'}
    assert b['paired_markets']==len(cases)*99 and b['paths']==len(cases)*99*len(arms)
    assert b['executions']==(1603008 if kind=='discovery' else 1906740) and not b['calls']
    return rows_from(s,checks,table)


def rows_from(s,checks,table):
    days=s['night']['scope']['sessions']
    b=s['budget']
    u=s['usage']
    assert not (u['calls'] or u['uncertain'] or u['turns_requested'] or u['overrun_seconds'])
    assert u['verified']+u['released']==b['executions']
    a=s['records']['assessment']
    rows=list(csv.DictReader(io.StringIO(table.decode())))
    assert rows[0]['result']==a['result']=='complete'
    assert int(rows[0]['executions'])==a['executions']==u['verified']==checks['verified']
    assert sum(r['executions'] for r in a['calibration'])==u['verified']
    return days,a,rows[1:]


def guarded(fills,days,recover):
    """Locate disjoint intervals with fixed slices of the unpaused schedule."""
    live=[]
    events=[]
    start=0
    while start<len(fills):
        for end in range(start+6,len(fills)+1):
            loss=sum(f[-1] for f in fills[end-6:end])
            if loss<=-18000:
                break
        else:
            live.extend(fills[start:])
            break
        live.extend(fills[start:end])
        i=fills[end-1][0]
        event=dict(day=days[i],index=i,loss_cents=loss)
        events.append(event)
        if not recover:
            break
        for start in range(end+3,len(fills)+1):
            values=sorted(f[-1] for f in fills[start-3:start])
            if values[1]>0 and sum(values)>0:
                event['confirmation']=days[fills[start-1][0]]
                if start<len(fills):
                    event['restart']=days[fills[start][0]]
                break
        else:
            break
    return live,events


def examine(row,line,months,width,move,delay,active,case,reference):
    expiry=case.get('expires','9999')
    arm=row['arm']
    expanded=arm not in ('baseline','longer')
    start=12 if arm in ('baseline','within') else 0
    decisions=row['decisions']
    assert [d['month'] for d in decisions]==['2023-01','2023-02','2023-03','2023-04','final']
    base,stress=[],[]
    counts=Counter()
    for i,d in enumerate(decisions):
        selected=d['selected']
        assert len(bytes.fromhex(d['freeze']))==32
        if arm in ('suspended','recovery'):
            same=reference['decisions'][i]
            assert same['selected']==selected and same['freeze']==d['freeze']
        elif selected:
            train=[day for m in months[start+i:23+i] for day in m]
            verify_selection(selected,train,months[23+i][1:],width,move,expanded)
        if i==4:
            assert selected==row['selected'] and 'fills' not in d and 'events' not in d
            break
        days=months[24+i][1:]
        counts['opportunities']+=len(active.intersection(days))
        expected=schedule(selected,days,width,move)
        for fill in expected:
            offset=delay[days[fill[0]]]
            fill[2]+=offset
            fill[3]+=offset
        if arm in ('suspended','recovery'):
            assert same['fills']==expected
            kept,events=guarded(expected,days,arm=='recovery')
            assert d['events']==events
            counts['alerts']+=len(events)
            omitted=[f for f in expected if f not in kept]
            for event in events:
                counts['confirmations']+='confirmation' in event
                counts['restarts']+='restart' in event
                counts['premature']+=any(event['day']<days[f[0]]<event.get('restart','9999')
                                         and days[f[0]]<expiry for f in omitted)
            counts['skipped']+=len(omitted)
            counts['skipped_before']+=sum(days[f[0]]<expiry for f in omitted)
            counts['skipped_net']+=sum(f[5] for f in omitted)
            counts['skipped_post_net']+=sum(f[5] for f in omitted if days[f[0]]>=expiry)
            expected=kept
        else:
            assert 'events' not in d
        assert d['fills']==expected,(row['seed'],row['case'],arm,i,d['fills'][:2],expected[:2])
        score_fills(expected,days,base,stress,counts,delay,active,case)
    return check_row(row,line,decisions,base,stress,counts,428 if expanded else 308)


def score_fills(expected,days,base,stress,counts,delay,active,case):
    expiry=case.get('expires','9999')
    for index,direction,entry,_,b,s in expected:
        day=days[index]
        bucket='late' if delay[day] else 'early'
        base.append(b)
        stress.append(s)
        if day not in active:
            counts['inactive']+=1
            counts[bucket+'_inactive']+=1
        elif direction==case['side'] and entry==518+delay[day]:
            counts['captures']+=1
            counts[bucket]+=1
            counts['captured_net']+=s
            counts['restored']+='gap' in case and '2023-02-15'<=day<'2023-03'
        else:
            counts['mistimed']+=1
        if day>=expiry:
            counts['post_trades']+=1
            counts['post_net']+=s
        if 'gap' in case and '2023-02-01'<=day<'2023-02-15':
            counts['gap_trades']+=1
            counts['gap_net']+=s


def check_row(row,line,decisions,base,stress,counts,maximum):
    assert row['base']==outcome(base) and row['stress']==outcome(stress)
    cash=sum(d['selected'] is None for d in decisions[:4])
    assert row['cash_months']==cash and row['executions']==maximum-2*cash
    hit=counts['captured_net']>0
    clean=hit and sum(stress)>0 and len(stress)==counts['captures']+counts['post_trades']
    assert row['detected']==hit and row['acted']==bool(stress) and row['clean']==clean
    fields=('captures','opportunities','captured_net','inactive','mistimed','post_trades','post_net',
            'alerts','premature','skipped','skipped_before','skipped_net','skipped_post_net',
            'early','late','early_inactive','late_inactive','gap_net','gap_trades','restored','confirmations','restarts')
    for k in fields:
        assert row[k]==counts[k],k
    for k in (*fields,'case','seed','arm','executions','cash_months','detected','acted','clean','selected'):
        assert line[k]==('' if row[k] is None else str(row[k]))
    assert Decimal(line['net_usd'])*100==sum(stress) and int(line['trades'])==len(stress)
    counts.update(dict(acted=bool(stress),detected=hit,clean=clean,net=sum(stress),trades=len(stress)))
    return counts


def reconstruct(days,a,lines,kind,bank,seeds):
    arms,cases=design(kind)
    calendar=defaultdict(list)
    for day in days:
        calendar[day[:7]].append(day)
    months=list(calendar.values())
    assert list(calendar)==[f'{2021+i//12}-{i%12+1:02}' for i in range(28)]
    assert len(lines)==len(a['calibration'])==len(arms)*len(cases)*len(seeds)
    records=iter(zip(a['calibration'],lines,strict=True))
    groups=defaultdict(list)
    for seed in seeds:
        rng=Random(f'discovery-recovery-v1/{kind}/{bank}/{seed}')
        width,delay,shock={},{},{}
        for day in days:
            width[day]=rng.randint(1,6)
            delay[day]=rng.choice([0,3]) if kind=='discovery' else 0
            shock[day]=rng.choice([-1,1])*(rng.choice([8,14]) if kind=='discovery' else 12)
        for name,case in cases.items():
            signed=case['drift'] if case['side']=='long' else -case['drift']
            active={d for d in days if signed and width[d] in case.get('widths',range(1,7))
                    and d<case.get('expires','9999') and not ('gap' in case and '2023-02-01'<=d<='2023-02-14')}
            move={d:((16 if shock[d]>0 else -16) if case.get('volatile') else shock[d])+
                  (signed if d in active else 0) for d in days}
            reference=None
            for arm in arms:
                row,line=next(records)
                assert (row['seed'],row['case'],row['arm'])==(seed,name,arm)
                if arm=='combined':
                    reference=row
                groups[name,arm].append(examine(row,line,months,width,move,delay,active,case,reference))
    return groups


def check(root,kind):
    days,a,lines=read(root,kind)
    arms,cases=design(kind)
    groups=reconstruct(days,a,lines,kind,'study',range(1,100))
    verify_totals(a,kind,arms,cases,groups)


def verify_totals(a,kind,arms,cases,groups):
    review=a['review']
    assert review['cash']==dict(trades=0,net=0,detected=0)
    assert set(review['scenarios'])==set(review['pairs'])==set(cases)
    totals={}
    for name in cases:
        assert set(review['scenarios'][name])==set(arms)
        assert set(review['pairs'][name])==set(arms[:-1])
        for arm in arms:
            metric=review['scenarios'][name][arm]
            total=totals[name,arm]=Counter()
            for path in groups[name,arm]:
                total.update(path)
            for k in ('net','trades','opportunities','captures','inactive','mistimed','post_net','post_trades',
                      'early','late','early_inactive','late_inactive','gap_net','gap_trades','restored','confirmations',
                      'restarts','alerts','premature','skipped','skipped_before'):
                assert metric[k]==total[k]
            for k in ('clean','acted','detected'):
                stat=metric[k]
                count=total[k]
                assert stat['count']==count and stat['total']==99 and stat['rate']==count/99
                for endpoint,value in zip(('low','high'),bounds(count)):
                    assert isclose(value,stat[endpoint],abs_tol=1e-12)
            if arm==arms[-1]:
                continue
            pairs=list(zip(groups[name,arm],groups[name,arms[-1]],strict=True))
            delta=[y['net']-x['net'] for x,y in pairs]
            expected=dict(improved=sum(d>0 for d in delta),worse=sum(d<0 for d in delta),unchanged=delta.count(0),
                          gains=sum(y['clean'] and not x['clean'] for x,y in pairs),
                          losses=sum(x['clean'] and not y['clean'] for x,y in pairs),net_change=sum(delta))
            assert expected==review['pairs'][name][arm]
    checks=dict(noise=max(bounds(totals['noise',arm]['acted'])[1] for arm in arms)<=.05)
    for name,case in cases.items():
        c=totals[name,'combined']
        if name=='noise':
            continue
        if kind=='discovery':
            if name.endswith('_shifted'):
                checks[name]=(c['captures']>0 and c['net']>0 and 2*c['captures']>=c['opportunities']
                              and 5*c['captures']>=4*c['trades'])
            else:
                floor=.5 if 'widths' in case or 'volatile' in case else .8
                checks[name]=bounds(c['clean'])[0]>=floor
                if 'widths' in case:
                    checks[name+'_gain']=all(c['clean']>totals[name,arm]['clean'] for arm in ['within','longer'])
        else:
            s,r=totals[name,'suspended'],totals[name,'recovery']
            captures=c['captures']>0 and 20*r['captures']>=19*c['captures']
            if 'expires' in case:
                checks[name]=(captures and c['post_trades']>0 and 5*r['post_trades']<=4*c['post_trades']
                              and r['post_net']>c['post_net'] and r['net']>=c['net']
                              and 4*r['post_net']>=3*s['post_net']+c['post_net'])
            elif 'gap' in case:
                checks[name]=r['restored']>s['restored'] and r['net']>s['net'] and r['gap_net']>c['gap_net']
            else:
                checks[name]=(captures and c['net']>0 and 20*r['net']>=19*c['net']
                              and review['pairs'][name]['combined']['losses']<=5)
                if case['drift']==9:
                    checks[name+'_restart']=r['trades']>s['trades'] and r['net']>s['net']
    assert checks==review['checks'] and not review['release']
    assert review['verdict']==('QUALIFIED FOR REVIEW' if all(checks.values()) else 'RESEARCH FURTHER')
    print(kind,a['executions'],'evaluations,',sum(x['trades'] for x in totals.values()),'fills,',
          sum(checks.values()),'of',len(checks),review['verdict'],[k for k,v in checks.items() if not v])
    return totals


if __name__=='__main__':
    for experiment in ('discovery','recovery'):
        check(Path(sys.argv[1]),experiment)
