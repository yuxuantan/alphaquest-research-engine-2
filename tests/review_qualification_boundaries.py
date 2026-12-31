"""AT46–47 standard-library reconciliation of training, decisions, timing and loss limits."""
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_CEILING
import json
from pathlib import Path
from random import Random
import re
import sys

import review_qualification_resilience as d35
from review_qualification_diagnosis import evidence
from review_qualification_power import digest

EXTRA = ('alerts_after','delay_sum','months_exposed','months_alerted','restarts_after',
         'extra_post_trades','extra_post_net','extra_net')


def design(kind,stage):
    assert kind in ('discovery','recovery') and stage in ('study','confirmation')
    _,cases=d35.design(kind)
    proposals=(dict(longer=10,within=14,fixed=14,combined=22) if kind=='discovery'
               else dict(combined=22,suspended=22,legacy=22,recovery=22))
    widths=[1,2,3,4,5,6] if stage=='study' else [1,2,3,5,6,7]
    for case in cases.values():
        if 'widths' in case:
            case['widths']=[widths[i-1] for i in case['widths']]
    return proposals,cases,widths


def read(root,kind,stage,extended=False):
    prefix='evidence-horizon-v1' if extended else 'training-boundaries-v1'
    s,checks,table=d35.sealed(root,kind)
    n,b=s['night'],s['budget']
    p,scope=n['qualification'],n['scope']
    g=p['generator']
    m=s['mandate']
    assert m['version']==('research-horizon-v1' if extended else 'research-boundaries-v1') and m['planner']=='offline'
    assert m['experiment']==g['experiment']==kind and m['stage']==g['stage']==stage
    assert s['plan']['role']=='synthetic_calibration' and not s['plan']['oos_start'] and not n['final']
    assert g['bank']=='full' and g['version']==prefix and g['seeds']==list(range(1,100))
    assert g['seed_schedule']==p['seed_schedule']==f'{prefix}/{stage}/{kind}/{{bank}}/{{seed}}'
    proposals,cases,widths=design(kind,stage)
    assert g['arms']==list(proposals) and g['proposals']==proposals and g['widths']==widths
    assert g['case_order']==list(cases) and g['scenarios']==cases
    length=44 if extended else 22
    assert g['training']=={a:11 if a=='within' else length for a in proposals} and g['validation_months']==2
    h=p['history']
    assert h['planned_by_arm']=={a:15*v for a,v in proposals.items()}
    assert h['previous']==(2*sum(h['planned_by_arm'].values()) if extended else 0)
    assert h['trials']==2160+h['previous']+sum(h['planned_by_arm'].values()) and h['fits']==5 and h['reference_trials']==2160
    assert p['calibration'] and not p['control_methods'] and p['repetitions']==m['repeats']==99
    assert scope['walk_forward']=='rolling' and scope['training_months']==length+2
    assert digest([g,scope['sessions']])==scope['sha256']==s['plan']['source_sha256']
    old=Path(__file__).resolve().parents[1]/'docs/autonomous_research/evidence/D35'
    prior=json.loads((old/f'{kind}-preview.json').read_bytes())['night']
    days=scope['sessions']
    assert days==sorted(set(days)) and scope['months']==sorted({d[:7] for d in days})
    assert len(days)==(1074 if extended else 599) and len(scope['months'])==length+6
    assert days[-599:]==prior['scope']['sessions'] and scope['months'][-28:]==prior['scope']['months']
    if extended:
        assert scope['months'][0]=='2019-03' and days[474]<'2021-01'
    ref=prior['qualification']
    assert set(p)==set(ref) and {k for k in ref if p[k]!=ref[k]}=={'history','generator','seed_schedule'}
    assert g['targets']==ref['generator']['targets']
    if kind=='recovery':
        assert g['monitor']==ref['generator']['monitor']
        assert g['shock']==(12 if stage=='study' else 13)
        assert [g['adaptive'][k] for k in ('loss_multiple','floor_round_trips','paper','wins')]==[7,2,3,2]
    assert b['paired_markets']==len(cases)*99 and b['paths']==len(cases)*99*4
    assert b['executions']==(1995048 if kind=='discovery' else 3967920)
    assert not b['calls'] and not s['turns'] and Decimal(s['usage']['external_usd'])==0
    return s,d35.rows_from(s,checks,table)


def selected_rule(selected,arm,train,valid,width,move,trials):
    """Check selected anchors against the full charged multiplicity and both validation months."""
    if not selected:
        return None,None
    tag,family,hold=selected.rsplit('-',2)
    assert hold=='3'
    sign={'impulse':1,'reversion':-1}[family]
    learned=re.fullmatch(r'(low|high)(\d+)',tag)
    if learned:
        assert arm=='combined'
        limit=int(learned[2])
        assert limit in sorted({2*width[d] for d in train})[1:-2]
        allowed={d for d,w in width.items() if (2*w<=limit)==(learned[1]=='low')}
    elif tag=='explore':
        allowed=set(width)
    else:
        assert tag in ('band-wide','band-narrow') and arm in ('fixed','within')
        allowed={d for d,w in width.items() if (w>=4)==(tag=='band-wide')}
    values={d:500*(max(-18,sign*move[d])-5) for d in train+valid if d in allowed}
    issues=evidence(train,valid,values,width,allowed,tag!='explore',trials=trials,distinct=bool(learned))
    assert not issues,(selected,issues)
    observed=[values[d] for d in train if d in allowed]
    losses=[v for v in observed if v<0]
    squares=sum(x*x for x in losses)
    limit=(7*(Decimal(squares)/max(1,len(losses))).sqrt()).to_integral_value(rounding=ROUND_CEILING)
    params=dict(net=sum(observed),count=len(observed),losses=len(losses),squares=squares,limit=max(5000,int(limit)))
    return (sign,allowed),params


def schedule(rule,days,delay,move):
    if not rule:
        return []
    sign,allowed=rule
    fills=[]
    for index,d in enumerate(days):
        if d not in allowed:
            continue
        entry=518+delay[d]
        ticks=sign*move[d]
        gross=500*max(-18,ticks)
        fills.append([index,'long' if sign==1 else 'short',entry,entry+(1 if ticks<=-17 else 2),gross-1500,gross-2500])
    return fills


def adaptive(original,days,params):
    live,events=[],[]
    start=0
    while start<len(original):
        # Independent prefix sums and peak comparison, followed by paper-only slices.
        net=peak=0
        for end in range(start,len(original)):
            fill=original[end]
            live.append(fill)
            net+=fill[-1]
            peak=max(peak,net)
            if peak-net>=params['limit']:
                break
        else:
            break
        event=dict(day=days[fill[0]],index=fill[0],loss_cents=net-peak)
        events.append(event)
        for start in range(end+4,len(original)+1):
            sample=sorted(f[-1] for f in original[start-3:start])
            if sample[1]>0 and sum(sample)*params['count']>=3*params['net']:
                event['confirmation']=days[original[start-1][0]]
                if start<len(original):
                    event['restart']=days[original[start][0]]
                break
        else:
            break
    return live,events


def examine(row,line,months,windows,case,active,delay,move,proposals,reference):
    counts=Counter()
    base,stress=[],[]
    arm=row['arm']
    expiry=case.get('expires','9999')
    decisions=row['decisions']
    assert [d['month'] for d in decisions]==['2023-01','2023-02','2023-03','2023-04','final']
    for i,(d,(rule,params)) in enumerate(zip(decisions,windows,strict=True)):
        assert len(bytes.fromhex(d['freeze']))==32
        if reference:
            ref=reference['decisions'][i]
            assert (ref['freeze'],ref['selected'])==(d['freeze'],d['selected'])
        if i==4:
            assert row['selected']==d['selected'] and set(d)=={'selected','month','freeze'}
            continue
        days=months[i-4][1:]
        counts['opportunities']+=len(active.intersection(days))
        original=schedule(rule,days,delay,move)
        if reference:
            assert ref['fills']==original
            if arm=='recovery':
                assert d.get('params')==params
                kept,events=adaptive(original,days,params)
                later=[f for f in original if days[f[0]]>=expiry]
                late_alerts=[e for e in events if e['day']>=expiry]
                counts['months_exposed']+=bool(later)
                counts['months_alerted']+=bool(late_alerts)
                counts['alerts_after']+=len(late_alerts)
                counts['restarts_after']+=sum(e.get('restart','')>=expiry for e in events)
                if late_alerts:
                    counts['delay_sum']+=sum(f[0]<=late_alerts[0]['index'] for f in later)
                before=[f for f in original if not events or f[0]<=events[0]['index']]
                extra=kept[len(before):]
                counts['extra_net']+=sum(f[-1] for f in extra)
                counts['extra_post_trades']+=sum(f in later for f in extra)
                counts['extra_post_net']+=sum(f[-1] for f in extra if f in later)
            else:
                kept,events=d35.guarded(original,days,arm=='legacy')
            assert events==d['events']
            omitted=[f for f in original if f not in kept]
            counts['alerts']+=len(events)
            for e in events:
                counts['confirmations']+='confirmation' in e
                counts['restarts']+='restart' in e
                counts['premature']+=any(e['day']<days[f[0]]<min(expiry,e.get('restart','9999')) for f in omitted)
            counts['skipped']+=len(omitted)
            counts['skipped_before']+=sum(days[f[0]]<expiry for f in omitted)
            counts['skipped_net']+=sum(f[5] for f in omitted)
            counts['skipped_post_net']+=sum(f[5] for f in omitted if days[f[0]]>=expiry)
        else:
            assert 'events' not in d and 'params' not in d
            kept=original
        assert d['fills']==kept,(row['seed'],row['case'],arm,i)
        d35.score_fills(kept,days,base,stress,counts,delay,active,case)
    for k in EXTRA:
        if arm=='recovery':
            assert row[k]==counts[k] and int(line[k])==counts[k]
        else:
            assert k not in row and not line[k]
    return d35.check_row(row,line,decisions,base,stress,counts,30*proposals[arm]+8)


def reconstruct(days,a,lines,kind,stage,bank,seeds,extended=False):
    prefix='evidence-horizon-v1' if extended else 'training-boundaries-v1'
    length=44 if extended else 22
    proposals,cases,widths=design(kind,stage)
    calendar=defaultdict(list)
    for day in days:
        calendar[day[:7]].append(day)
    months=list(calendar.values())
    assert len(lines)==len(a['calibration'])==len(proposals)*len(cases)*len(seeds)
    records=iter(zip(a['calibration'],lines,strict=True))
    groups=defaultdict(list)
    trials=2160+(45 if extended else 15)*sum(proposals.values())
    for seed in seeds:
        rng=Random(f'{prefix}/{stage}/{kind}/{bank}/{seed}')
        width,delay,shock={},{},{}
        for day in days:
            width[day]=rng.choice(widths)
            delay[day]=rng.choice([0,3]) if kind=='discovery' else 0
            shock[day]=rng.choice([-1,1])*(rng.choice([8,14]) if kind=='discovery' else 12 if stage=='study' else 13)
        for name,case in cases.items():
            signed=case['drift'] if case['side']=='long' else -case['drift']
            active={d for d in days if signed and width[d] in case.get('widths',widths)
                    and d<case.get('expires','9999') and not ('gap' in case and '2023-02-01'<=d<='2023-02-14')}
            move={d:((16 if shock[d]>0 else -16) if case.get('volatile') else shock[d])+
                  (signed if d in active else 0) for d in days}
            reference=None
            for arm in proposals:
                row,line=next(records)
                assert (row['seed'],row['case'],row['arm'])==(seed,name,arm)
                if not reference:
                    windows=[]
                    for i,d in enumerate(row['decisions']):
                        stop=i+length
                        train=[day for month in months[stop-(11 if arm=='within' else length):stop] for day in month]
                        valid=months[stop][1:]+months[stop+1][1:]
                        windows.append(selected_rule(d['selected'],arm,train,valid,width,move,trials))
                groups[name,arm].append(examine(row,line,months,windows,case,active,delay,move,proposals,reference))
                if arm=='combined':
                    reference=row
    return groups


def check(root,kind,stage,extended=False):
    s,(days,a,lines)=read(root,kind,stage,extended)
    proposals,cases,_=design(kind,stage)
    groups=reconstruct(days,a,lines,kind,stage,'full',range(1,100),extended)
    totals=d35.verify_totals(a,kind,list(proposals),cases,groups)
    if kind=='recovery':
        for name in cases:
            for k in EXTRA:
                assert a['review']['scenarios'][name]['recovery'][k]==totals[name,'recovery'][k]
    return dict(preview=s['preview_sha256'],engine=s['engine'],session=s['id'],policy=s['night']['policy_sha256'],
                verdict=a['review']['verdict'],checks=a['review']['checks'],release=a['review']['release'])


if __name__=='__main__':
    extended='--extended' in sys.argv[2:]
    for stage,folder in [('study','D38'),('confirmation','D39')] if extended else [('study','D36'),('confirmation','D37')]:
        for kind in ('discovery','recovery'):
            check(Path(sys.argv[1])/folder,kind,stage,extended)
