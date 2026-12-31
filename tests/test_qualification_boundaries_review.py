"""D36–37 counterexamples to apparently valid evidence in local readback."""
from copy import deepcopy
from pathlib import Path

import pytest

from review_qualification_boundaries import read, reconstruct


EVIDENCE=Path(__file__).resolve().parents[1]/'docs/autonomous_research/evidence'


@pytest.mark.parametrize('stage,folder',[('study','D36'),('confirmation','D37'),('study','D38'),('confirmation','D39')])
@pytest.mark.parametrize('kind,size',[('discovery',44),('recovery',60)])
def test_reject_changed_records(stage,folder,kind,size):
    extended=folder in ('D38','D39')
    _,(days,a,lines)=read(EVIDENCE/folder,kind,stage,extended)
    seed=next(r['seed'] for r in a['calibration'] if (r['arm']=='recovery' and r['restarts'] if kind=='recovery'
              else r['arm']=='combined' and any((d['selected'] or '').startswith('low') for d in r['decisions'])))
    offset=(seed-1)*size
    records=deepcopy(a['calibration'][offset:offset+size])
    subset=deepcopy(lines[offset:offset+size])
    def verify():
        return reconstruct(days,dict(calibration=records),subset,kind,stage,'full',[seed],extended)
    assert len(verify())==size
    changes=[(subset[0],'net_usd','100000'),(records[-1],'executions',0)]
    if kind=='discovery':
        d=next(d for r in records if r['arm']=='combined' for d in r['decisions']
               if (d['selected'] or '').startswith('low'))
        changes.append((d,'selected','low2-impulse-3'))
    else:
        row=next(r for r in records if r['arm']=='recovery' and r['restarts'])
        d=next(d for d in row['decisions'] if any('restart' in e for e in d.get('events',[])))
        event=next(e for e in d['events'] if 'restart' in e)
        changes.extend([(event,'restart',event['confirmation']),(d['params'],'limit',1),
                        (d,'freeze','0'*64),(row,'extra_post_net',row['extra_post_net']+1),
                        (row,'delay_sum',row['delay_sum']+1)])
    for obj,key,value in changes:
        original=obj[key]
        obj[key]=value
        with pytest.raises(AssertionError):
            verify()
        obj[key]=original
