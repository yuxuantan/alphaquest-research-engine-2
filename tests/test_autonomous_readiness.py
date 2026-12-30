"""The research engineering review is fail-closed and never grants access."""
import json
from copy import deepcopy
from pathlib import Path

import pytest

from scripts import review_autonomous_readiness as review


def fixture():
    launches=json.loads((review.EVIDENCE/'D36/launches.json').read_text())
    reports={key:dict(row,checks={str(i):True for i in range(13 if key.endswith('discovery') else 17)},
                      release=False,verdict='QUALIFIED FOR REVIEW') for key,row in launches.items()}
    history=dict(review=dict(release=False,verdict='REJECT'),cash_months=65,final_selection=None,
                 stress=dict(net=0,trades=0))
    return launches,reports,history


def test_engineering_only():
    launches,reports,history=fixture()
    out=review.disposition(launches,reports,history)
    assert out['ready_for_priority_6_development'] and out['historical_verdict']=='REJECT'
    for key in ['priority_6_enabled','model_calls_authorized','private_transfer_authorized','historical_policy_change','release']:
        assert out[key] is False
    failed=reports['confirmation/discovery']
    failed['checks']['1']=False
    failed['verdict']='RESEARCH FURTHER'
    assert review.disposition(launches,reports,history)['ready_for_priority_6_development'] is False


@pytest.mark.parametrize('field,value',[('engine','stale'),('policy','substitute'),('session','different'),
                                       ('preview','invalid'),('checks',{}),('release',True),('verdict','INCONCLUSIVE')])
def test_reject_inconsistent_evidence(field,value):
    launches,reports,history=fixture()
    reports['study/discovery'][field]=value
    with pytest.raises(ValueError):
        review.disposition(launches,reports,history)


def test_missing_duplicate_and_changed_history():
    launches,reports,history=fixture()
    incomplete=deepcopy(reports)
    del incomplete['confirmation/recovery']
    with pytest.raises(ValueError):
        review.disposition(launches,incomplete,history)
    with pytest.raises(ValueError):
        review.disposition(launches,reports,dict(history,final_selection='substitute'))
    launches['study/recovery']=launches['confirmation/recovery']
    with pytest.raises(ValueError):
        review.disposition(launches,reports,history)


def test_incomplete_checksums(tmp_path):
    (tmp_path/'SHA256SUMS.txt').write_text('')
    with pytest.raises(ValueError,match='Missing'):
        review.verify_files(tmp_path)
