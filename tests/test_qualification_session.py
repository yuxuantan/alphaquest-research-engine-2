"""Offline calibration and independent synthetic file qualification through the portal."""
from copy import deepcopy
import csv
import io
from uuid import uuid4

import pytest

from alphaquest import qualification_plan
from alphaquest.research import ResearchConflict
from test_research_program import API, portal, prepare, start, wait, program
from test_program_safeguards import upload_data, fixture


def synthetic(repeats=1):
    return dict(version='research-calibration-v1',purpose='SYNTHETIC only',repeats=repeats)


def test_known_conditions(portal):
    c,_=portal
    m=synthetic()
    body=prepare(c,m)
    assert body['confirmed_executions']==1104
    for change in [dict(repeats=4),dict(planner='codex'),dict(dataset_id='rogue'),dict(reservation_id='x')]:
        assert c.post(API+'/preview',json=dict(m,**change)).status_code==422
    assert c.post(API,json=dict(body,mandate=synthetic(5))).status_code==409
    accepted=start(c,body)
    sid=accepted['id']
    assert start(c,body)['id']==sid
    report=wait(c,sid,180)
    s=report['session']
    a=s['records']['assessment']
    assert s['status']=='complete',str(a)[:400]
    assert s['plan']['role']=='synthetic_calibration' and not s['usage']['calls']
    assert a['review']['verdict']=='INCONCLUSIVE' and len(a['calibration'])==6
    bank={r['case']:r for r in a['calibration']}
    assert bank['strong']['detected'] and bank['strong']['captures']==43
    assert bank['strong']['selected'] and not bank['temporary']['selected']
    assert not bank['noise']['acted'] and not bank['cost']['acted']
    assert bank['temporary']['opportunities']==22 and bank['temporary']['captures']==22
    assert bank['conditional']['opportunities']<bank['strong']['opportunities']
    assert c.get(API+'/inventory').json()['rows']==[]
    assert c.get(API+'/'+sid+'/readiness').json()['operational']
    export=c.get(API+'/'+sid+'/downloads/csv')
    assert len(list(csv.DictReader(io.StringIO(export.text))))==7
    modified=deepcopy(s)
    modified['night']['qualification']['screen']['minimum_training']=1
    with pytest.raises(ResearchConflict):
        qualification_plan.verify(modified)


def test_qualified_limits_and_stop(portal):
    from alphaquest.session_plan import Start
    c,_=portal
    d=upload_data(c,fixture())
    m=program(d,discovery='qualified',null_runs=999,controls='all')
    body=prepare(c,m)
    assert body['confirmed_executions']==5995*184
    for change in [dict(rounds=1),dict(controls='unknown'),dict(null_runs=5),dict(planner='codex'),
                   dict(discovery='nested'),dict(policy={'screen':{}}),dict(controls='matched',reservation_id=uuid4().hex)]:
        assert c.post(API+'/preview',json=dict(m,**change)).status_code==422
    assert c.post(API,json=dict(body,mandate=dict(m,controls='direction'))).status_code==409
    owner=c.app.state.sessions
    with owner.lock:
        sid=owner.start(Start(**body))['id']
        owner.stop(sid,None)
    s=wait(c,sid,20)['session']
    assert s['status']=='cancelled' and s['usage']['released']==body['confirmed_executions']


def test_matched_search(portal):
    c,_=portal
    d=upload_data(c,fixture())
    m=program(d,discovery='qualified',null_runs=999,controls='matched')
    sid=start(c,prepare(c,m))['id']
    s=wait(c,sid,180)['session']
    a=s['records']['assessment']
    assert s['status']=='complete',str(a)[:300]
    assert a['review']['verdict']!='QUALIFIED FOR REVIEW'
    assert len(a['nulls'])==999 and len(a['observed']['fits'])==3
    assert all(x['method']=='matched' and 'paired_net' in x for x in a['nulls'])
    assert sum(x['executions'] for x in [a['observed'],*a['nulls']])==s['usage']['verified']
    assert c.get(API+'/'+sid+'/readiness').json()['reconciled']
    inventory=c.get(API+'/inventory').json()
    assert len(inventory['rows'])==30
    assert c.post(API,json=dict(prepare(c,m),preview_sha256=s['preview_sha256'])).status_code==409
    assert c.get(API+'/'+sid+'/final').json() is None


def test_paired_development_all_controls(portal,tmp_path):
    """Sparse generated file with a single full signal session per month and no reliable edge."""
    from datetime import datetime, timedelta
    from alphaquest.qualification_policy import METHODS
    from alphaquest.qualification_calibration import scope

    c,_=portal
    rows=['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol,ESClose']
    seen=set()
    for day in scope()['sessions']:
        start_at=datetime.fromisoformat(day+'T08:31:00')
        full=day[:7] not in seen
        seen.add(day[:7])
        for i in range(157 if full else 1):
            t=start_at+timedelta(minutes=i)
            before=100 if i<=6 else 101
            after=100 if i<6 else 101
            rows.append(f'{t:%m/%d/%Y,%H:%M},{before},{after},{before},{after},100,50,50,200')
    raw=('\n'.join(rows)+'\n').encode()
    d=upload_data(c,raw)
    m=program(d,discovery='qualified',null_runs=19,controls='all',duration_seconds=600)
    frozen=c.post(API+'/preview',json=m).json()
    assert frozen['night']['qualification']['paired']
    assert frozen['budget']['paths']==114
    sid=start(c,prepare(c,m))['id']
    s=wait(c,sid,600)['session']
    a=s['records']['assessment']
    assert s['status']=='complete',str(a)[:240]
    assert s['usage']['verified']==115*180 and s['usage']['released']==115*4
    assert set(a['comparisons'])==set(METHODS)
    for method in METHODS:
        assert [r['seed'] for r in a['nulls'] if r['method']==method]==list(range(1,20))
        assert a['comparisons'][method]['outer_stress']['plus_one']==1
    assert any(r['family']=='relative' for f in a['observed']['fits'] for r in f['candidates'])
    assert a['observed']['cash_months']==2 and a['review']['verdict']=='REJECT'
    path=API+'/'+sid
    ready=c.get(path+'/readiness').json()
    assert ready['operational'] and not ready['release']
    assert c.post(path+'/final',json=dict(seal=ready['seal'],freeze=a['observed']['fits'][-1]['freeze'],
                                           authorize_once=True)).status_code==409
    import json
    (tmp_path/'PAIRED-SYNTHETIC.csv').write_bytes(raw)
    (tmp_path/'paired-preview.json').write_text(json.dumps(frozen,indent=2))
    (tmp_path/'paired-checks.json').write_text(json.dumps(ready,indent=2))
    (tmp_path/'paired.zip').write_bytes(c.get(path+'/downloads/zip').content)
