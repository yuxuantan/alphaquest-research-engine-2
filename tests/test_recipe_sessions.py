"""Native generated studies, admission, reuse and publication safeguards."""
import csv
from decimal import Decimal as D
import json

from recipe_fixture import upload
from event_study_fixtures import upload as control
from test_event_study import mandate
from test_event_sessions import run
from test_research_sessions import API, portal, prepare


def recipe(parent,**changes):
    return {**dict(version='recipe-is-v1',purpose='Explore a protected opening',dataset_id=parent['mandate']['dataset_id'],
                   study_id=parent['id'],submission='inherited',stop_ticks=1,target_ticks=0,sizing='one_mnq',
                   repair=False,duration_seconds=180,reserve_seconds=15,storage_mib=64,worker_memory_mib=1024),
            **changes}


def test_native(portal):
    c,_ = portal
    dataset=upload(c)
    parent=run(c,mandate(dataset))
    assert parent['summary']['result']=='advance'
    m=recipe(parent['session'])
    stale=prepare(c,m)
    report=run(c,m)
    s=report['session']
    assert s['usage']['verified']==1 and s['usage']['calls']==0 and len(s['dispatches'])==1
    assert s['recipe']['parent']['seal']==c.get(API+'/'+m['study_id']).json()['checks']['report.json']
    assert report['summary']['trades_taken']==12 and D(report['summary']['total_net_pnl'])==16
    assert c.post(API,json=stale).status_code==409
    path=API+'/'+s['id']
    trades=list(csv.DictReader(c.get(path+'/downloads/trades').text.splitlines()))
    assert len(trades)==12 and D(trades[0]['net_pnl'])==-7
    # Rehydrate the actual exported definition, then compare direct and worker trade bytes.
    from alphaquest.recipe_report import compute
    from alphaquest.event_detection import selected
    saved=json.loads((c.app.state.sessions.root/s['id']/'definition.json').read_bytes())
    bars=selected(c.app.state,s)
    direct=compute(dict(definition=saved,costs=s['study']['costs'],initial_capital='50000',
                        days=list(bars),count=1320),bars,lambda:None)
    for name in ('trades.csv','equity.csv','execution_decisions.jsonl','trace.csv'):
        assert direct['artifacts'][name].encode()==(c.app.state.sessions.root/s['id']/name).read_bytes()
    assert c.get(path+'/downloads/trace').is_success
    assert c.get(path+'/downloads/matches').status_code==404
    assert c.delete('/api/datasets/'+dataset['id']).status_code==409
    same=run(c,dict(m,purpose='renamed'))
    assert same['original']['id']==s['id'] and not same['session']['dispatches']
    assert same['session']['usage']['reused']==1
    changed=run(c,dict(m,submission='by_0910'))
    assert changed['session']['experiment_sha256']!=s['experiment_sha256']
    assert changed['summary']['trades_taken']==6 and D(changed['summary']['total_net_pnl'])==-2
    assert c.get('/api/optimizations').json()['total']==0
    definition=c.app.state.sessions.root/s['id']/'definition.json'
    definition.write_bytes(definition.read_bytes()+b' ')
    assert c.post(API+'/preview',json=m).status_code==409
    assert c.get(path+'/report').status_code==409
    definition.unlink()
    assert c.post(API+'/preview',json=m).status_code==409


def test_admission(portal):
    c,_=portal
    data=upload(c)
    m=recipe(run(c,mandate(data))['session'])
    for bad in [dict(sizing='unknown'),dict(target_ticks=False),dict(target_ticks=3),dict(hold_minutes=0),
                dict(stop_ticks=0),dict(stop_ticks=True),dict(source='future'),dict(code='import sys')]:
        assert c.post(API+'/preview',json=dict(m,**bad)).status_code==422
    refused=run(c,dict(m,sizing='percentage_risk'))
    assert refused['session']['reason']=='rejected' and not refused['session']['dispatches']
    repair=run(c,dict(m,sizing='percentage_risk',repair=True))
    assert repair['session']['usage']['proposals']==2 and repair['session']['usage']['verified']==1
    assert [e['proposal']['outcome'] for e in repair['ledger'] if e['event']=='recipe_proposal']==['rejected','accepted']
    negative=run(c,mandate(control(c,'equal')))['session']
    abstain=run(c,recipe(negative))
    assert abstain['session']['reason']=='abstain' and not abstain['session']['dispatches']
    assert c.post(API+'/preview',json=dict(m,study_id=negative['id'])).status_code==409
    from test_research_access import reservation_request
    path='/api/datasets/'+data['id']+'/research-reservations'
    day='2026-02-23'
    assert c.post(path,json=dict(reservation_request(),first_session=day,last_session=day)).status_code==201
    assert c.post(API+'/preview',json=m).status_code==409
