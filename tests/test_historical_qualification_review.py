"""AT41 reader checks against D30's public synthetic evidence only."""
from copy import deepcopy
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from review_historical_qualification import classify, proposals

ARTIFACT = Path(__file__).resolve().parents[1]/'docs/autonomous_research/evidence/D30/matched.zip'


def test_proposals_from_public_ledger():
    with ZipFile(ARTIFACT) as archive:
        report=json.loads(archive.read('report.json'))
    events=[x for x in report['ledger'] if x['event']=='discovery_pair']
    fits=report['session']['records']['assessment']['observed']['fits']
    for i,fit in enumerate(fits):
        rules=proposals(i,{r['id']:r for r in fit['candidates']})
        assert list(rules.values())==[e['choices'] for e in events if e['fit']==i]


def test_independent_decision_checks():
    # 45 complete winning blocks are sufficient even after 2,160 counted trials.
    row=dict(training=dict(trades=225,net=900000,drawdown=0),validation=dict(trades=15,net=50000,drawdown=0),
             evidence=dict(blocks=45,positive_blocks=45,adjusted_tail=2160/2**45,lower_per_session=4000,
                           thirds=[300000]*3,best=4000,severe_net=675000,
                           regimes=dict(active=dict(trades=125,net=500000),quiet=dict(trades=100,net=400000))))
    assert classify(row,[450000],225)=='QUALIFIED FOR REVIEW'
    assert classify(row,[449999],225)=='RESEARCH FURTHER'
    assert classify(dict(row,duplicate_of='center'),[450000],225)=='RESEARCH FURTHER'
    for trades, net, expected in [(7,0,'INCONCLUSIVE'),(8,0,'REJECT'),(8,1,'QUALIFIED FOR REVIEW')]:
        candidate=deepcopy(row)
        candidate['validation'].update(trades=trades,net=net)
        assert classify(candidate,[450000],225)==expected
    for key in ('blocks','adjusted_tail','severe_net'):
        bad=deepcopy(row)
        bad['evidence'][key]+=1
        with pytest.raises(AssertionError):
            classify(bad,[450000],225)
