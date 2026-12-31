"""Explain cash and missed captures using the exact shifted rule on frozen D36–37 draws."""
from collections import Counter,defaultdict
from math import comb
from pathlib import Path
from random import Random
import sys

from review_qualification_boundaries import read, design
from review_qualification_diagnosis import evidence


def explain(folder,stage):
    _,(days,a,_)=read(folder,'discovery',stage)
    by_month=defaultdict(list)
    for d in days:
        by_month[d[:7]].append(d)
    months=list(by_month.values())
    _,cases,widths=design('discovery',stage)
    counts=defaultdict(Counter)
    for row in a['calibration']:
        key=row['case']
        if row['arm']!='combined' or not key.endswith('shifted'):
            continue
        rng=Random(f"training-boundaries-v1/{stage}/discovery/full/{row['seed']}")
        width,values={},{}
        case=cases[key]
        for day in days:
            width[day]=rng.choice(widths)
            rng.choice([0,3])
            shock=rng.choice([-1,1])*rng.choice([8,14])
            if width[day] in case['widths']:
                values[day]=500*(10+(shock if case['side']=='long' else -shock))
        for i,d in enumerate(row['decisions'][:-1]):
            if d['selected']:
                continue
            train=[day for m in months[i:i+22] for day in m]
            valid=months[i+22][1:]+months[i+23][1:]
            issues=evidence(train,valid,values,width,set(values),True,trials=3060,distinct=True)
            path=[values.get(day,0) for day in train]
            blocks=[sum(path[j:j+5]) for j in range(0,len(path)-4,5)]
            n=len(blocks)
            wins=sum(v>0 for v in blocks)
            tail=3060*sum(comb(n,j) for j in range(wins,n+1))/2**n
            counts[key].update({'cash':1,'tail':int(tail>.05),'sole_adjusted':int(issues==['adjusted']),
                                'empty_blocks':sum(not any(day in values for day in train[j:j+5])
                                                   for j in range(0,len(train)-4,5)), 'blocks':n})
            counts[key].update(issues)
    return {k:dict(c) for k,c in counts.items()}


if __name__=='__main__':
    for folder,stage in [('D36','study'),('D37','confirmation')]:
        print(folder,explain(Path(sys.argv[1])/folder,stage))
