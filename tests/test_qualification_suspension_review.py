"""Reject changes to original D34 decisions, costs and alert timing."""
from copy import deepcopy
from pathlib import Path

import pytest

from review_qualification_suspension import read, reconstruct


ROOT=Path(__file__).resolve().parents[1]/'docs/autonomous_research/evidence/D34'


def test_saved_alert_and_schedule_changes():
    days,a,lines=read(ROOT)
    # Inspect the first seed with an alert. Check the entire group of 65 paths.
    seed=next(r['seed'] for r in a['calibration'] if r['alerts'])
    start=(seed-1)*65
    records=deepcopy(a['calibration'][start:start+65])
    subset=deepcopy(lines[start:start+65])
    def verify():
        return reconstruct(days,dict(calibration=records),subset,'study',[seed])
    assert len(verify())==65
    row=next(r for r in records if r['alerts'])
    decision=next(d for d in row['decisions'] if 'trigger' in d)
    for obj,key,value in [(decision['trigger'],'index',-1),(decision['trigger'],'loss_cents',0),
                          (decision,'freeze','0'*64),(decision['fills'][-1],5,1),
                          (row,'skipped',-1),(subset[0],'arm','suspended')]:
        original=obj[key]
        obj[key]=value
        with pytest.raises(AssertionError):
            verify()
        obj[key]=original
