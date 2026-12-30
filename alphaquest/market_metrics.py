"""Development diagnostics, with the order frozen before the late-period review."""
import csv
from datetime import datetime
from decimal import Decimal as D
from math import comb
from statistics import correlation

from .market_plan import FAMILIES, POLICY
from .session_calendar import session_date


def trades(root,trial,days):
    result=[]
    days=set(days)
    last=None
    with (root/trial['run_id']/'trades.csv').open(encoding='utf-8-sig',newline='') as f:
        for t in csv.DictReader(f):
            start,end=[datetime.fromisoformat(t[k].replace('Z','+00:00')) for k in ('entry_time_utc','exit_time_utc')]
            day=str(session_date(end))
            if (day not in days or str(session_date(start)) not in days or start>end or
                    last and start<last or int(t['contracts'])!=1):
                raise ValueError('Unexpected session, quantity or position overlap.')
            result.append((day,start,end,D(t['net_pnl'])))
            last=end
    if len(result)!=trial['trades'] or sum(t[-1] for t in result)!=D(str(trial['net_usd'])):
        raise ValueError('Trade export and sealed results disagree.')
    return result


def drawdown(values):
    equity=peak=worst=D(0)
    for v in values:
        equity+=v
        peak=max(peak,equity)
        worst=max(worst,peak-equity)
    return worst


def measure(values,days,*,quarters=False):
    daily=dict.fromkeys(days,D(0))
    n=0
    for day,_,_,amount in values:
        if day in daily:
            daily[day]+=amount
            n+=1
    blocks={}
    if quarters:
        from collections import Counter
        sizes=Counter(d[:7] for d in days)
        seen=Counter()
    for day,v in daily.items():
        if quarters:
            month=day[:7]
            block=month+'abcd'[4*seen[month]//sizes[month]]
            seen[month]+=1
        else:
            block=day[:7]+('a' if int(day[-2:])<=15 else 'b')
        blocks[block]=blocks.get(block,D(0))+v
    pnl=sum(daily.values())
    return dict(net=str(pnl),trades=n,drawdown=str(drawdown(daily.values())),
                positive_blocks=sum(v>0 for v in blocks.values()),blocks={k:str(v) for k,v in blocks.items()},
                without_best=str(pnl-max(blocks.values())))


def rank(early,families=FAMILIES,rounds=1,blocks=8):
    if len(families)!=2 or set(early)!={f'{family}_{i}' for family in families for i in (1,2,3)}:
        raise ValueError('All six paired candidates are required for ranking.')
    n=blocks
    raw={}
    for key,row in early.items():
        stress=row['stress']
        if any(len(row[role]['blocks'])!=n for role in ('base','stress')):
            raise ValueError('Unexpected training blocks.')
        raw[key]=sum(comb(n,j) for j in range(stress['positive_blocks'],n+1))/2**n
    adjusted={}
    bound=0
    for i,key in enumerate(sorted(raw,key=raw.get)):
        bound=max(bound,min(1,(POLICY['tests']-i)*raw[key]))
        adjusted[key]=bound
    order=sorted(early,key=lambda k:(-D(early[k]['stress']['net']),D(early[k]['stress']['drawdown']),k))
    result=[]
    for key in order:
        row=early[key]
        family,number=key.split('_')
        reasons=[]
        if min(item['trades'] for item in row.values())<POLICY['minimum_early']:
            reasons.append('small early sample')
        if min(D(item['net']) for item in row.values())<=0:
            reasons.append('nonpositive early profit')
        if D(row['stress']['without_best'])<=0:
            reasons.append('best block dependence')
        if number!='2':
            reasons.append('boundary control')
        else:
            minimum=D(row['stress']['net'])*D(POLICY['retention'])
            if any(D(early[family+'_'+i]['stress']['net'])<minimum or
                   D(early[family+'_'+i]['stress']['net'])<=0 for i in ('1','3')):
                reasons.append('unstable neighbors')
        corrected=min(1,rounds*adjusted[key])
        if corrected>float(POLICY['adjusted_limit']):
            reasons.append('adjusted sign test')
        item=dict(member=key,rank=len(result)+1,early=row,p=raw[key],holm=adjusted[key],
                  blockers=reasons,selected=not reasons)
        if rounds>1:
            item['adjusted']=corrected
        result.append(item)
    return result


def diversification(legs,days,families=('vwap','momentum')):
    a,b=legs
    def series(ts):
        values=dict.fromkeys(days,D(0))
        for day,_,_,v in ts:
            values[day]+=v
        return list(values.values())
    x,y=series(a),series(b)
    corr=correlation(list(map(float,x)),list(map(float,y))) if len(set(x))>1 and len(set(y))>1 else None
    overlap=0
    i=j=0
    while i<len(a) and j<len(b):
        _,start,end,_=a[i]
        _,other,finish,_=b[j]
        overlap+=max(0,(min(end,finish)-max(start,other)).total_seconds())
        if end<=finish:
            i+=1
        else:
            j+=1
    def summary(values):
        return dict(net=str(sum(values)),loss_days=sum(v<0 for v in values),
                    drawdown=str(drawdown(values)),worst_day=str(min(values)))
    return dict(sessions=len(days),correlation=corr,overlap_seconds=overlap,
        baseline=summary([2*v for v in x]),mixed=summary([p+q for p,q in zip(x,y)]),
        daily=[{'session':day,families[0]:str(p),families[1]:str(q)} for day,p,q in zip(days,x,y)])
