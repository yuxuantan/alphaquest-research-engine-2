"""Check that the independent D33 reader rejects single-field evidence edits."""
from copy import deepcopy
from pathlib import Path
import pytest

from review_qualification_diagnosis import read, reconstruct

ROOT=Path(__file__).resolve().parents[1]/'docs/autonomous_research/evidence/D33'


def test_archive_edits():
    days,a,lines=read(ROOT)
    subset=dict(calibration=deepcopy(a['calibration'][:44]))
    subset_lines=deepcopy(lines[:44])
    def verify():
        return reconstruct(days,subset,subset_lines,'study',[1])
    assert len(verify())==44
    row=next(r for r in subset['calibration'] if r['arm']=='expanded' and r['case']=='long_conditional')
    decision=row['decisions'][0]
    matches=decision.pop('matches')
    decision['matches']={}
    with pytest.raises(AssertionError):
        verify()
    decision['matches']=matches
    fill=next(f for r in subset['calibration'] for d in r['decisions'] for f in d.get('fills',[]))
    fill[-1]+=1
    with pytest.raises(AssertionError):
        verify()
    fill[-1]-=1
    subset_lines[0]['arm']='within'
    with pytest.raises(AssertionError):
        verify()
