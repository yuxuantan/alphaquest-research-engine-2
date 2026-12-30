"""Prove that the independent D35 reader rejects altered outcomes and timing."""
from copy import deepcopy
from pathlib import Path

import pytest

from review_qualification_resilience import read, reconstruct


ROOT=Path(__file__).resolve().parents[1]/'docs/autonomous_research/evidence/D35'


@pytest.mark.parametrize('kind,n',[('discovery',44),('recovery',45)])
def test_edited_archive(kind,n):
    days,a,lines=read(ROOT,kind)
    seed=next(r['seed'] for r in a['calibration'] if (r['restarts'] if kind=='recovery' else r['late']))
    start=(seed-1)*n
    records=deepcopy(a['calibration'][start:start+n])
    subset=deepcopy(lines[start:start+n])
    def verify():
        return reconstruct(days,dict(calibration=records),subset,kind,'study',[seed])
    assert len(verify())==n
    changes=[(subset[0],'arm','other'),(records[-1],'clean',not records[-1]['clean'])]
    if kind=='recovery':
        row=next(r for r in records if r['restarts'])
        d=next(d for d in row['decisions'] if any('restart' in e for e in d.get('events',[])))
        event=next(e for e in d['events'] if 'restart' in e)
        changes.extend([(event,'confirmation',event['day']),(event,'restart',event['confirmation']),
                        (event,'loss_cents',0),(d,'freeze','0'*64),(row,'skipped',-1)])
    else:
        row=next(r for r in records if r['late'])
        fill=next(f for d in row['decisions'] for f in d.get('fills',[]) if f[2]==521)
        changes.extend([(fill,2,518),(fill,5,fill[5]+1000),(row,'late',0)])
    for obj,key,value in changes:
        saved=obj[key]
        obj[key]=value
        with pytest.raises(AssertionError):
            verify()
        obj[key]=saved
