"""D25 boundary tests. No elapsed-window credit or external provider."""
from datetime import datetime, timezone
import json
import multiprocessing
import sqlite3
import sys
import time

import pytest

from alphaquest import program_readiness as observe
from alphaquest.research import ResearchConflict
from test_research_program import API, portal, program, upload


def test_full_catalogue(portal):
    c,_=portal
    m=program(upload(c),rounds=10,observe_seconds=28800,duration_seconds=28800)
    for change in (dict(duration_seconds=3600),dict(observe_seconds=0),dict(planner='codex'),
                   dict(rounds=11),dict(rounds=True)):
        assert c.post(API+'/preview',json=dict(m,**change)).status_code==422
    r=c.post(API+'/preview',json=m)
    assert r.status_code==200,r.text
    plan=r.json()
    assert plan['night']['comparisons']==plan['night']['rounds']==10
    assert plan['budget']['executions']==120 and plan['budget']['prop_executions']==8880
    assert plan['budget']['calls']==0


def test_history():
    db=sqlite3.connect(':memory:')
    observe.migrate(db)
    now=datetime.now(timezone.utc)
    observe.begin(db,dict(action='overnight',owner='first',id='s',created_at_utc=now.isoformat(),
                          mandate=dict(duration_seconds=28800)))
    v=json.loads(db.execute('SELECT payload FROM research_observations').fetchone()[0])
    t=time.monotonic()
    observed=observe.sample(v,'replacement',now,t)
    assert observed['status']=='interrupted'
    observe.append(db,'s',observed,'replacement',now,t)
    assert len(observe.history(db,'s',observed))==2
    db.execute('DELETE FROM research_heartbeats WHERE sequence=1')
    with pytest.raises(ResearchConflict):
        observe.history(db,'s',observed)


def exceed():
    import resource
    from alphaquest.session_limits import isolate_worker
    isolate_worker(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss+12*1024**2)
    keep=bytearray(48*1024**2)
    time.sleep(1)
    assert keep


@pytest.mark.skipif(sys.platform!='darwin',reason='Darwin high-water RSS')
def test_worker_limit():
    p=multiprocessing.get_context('spawn').Process(target=exceed)
    p.start()
    p.join(30)
    assert p.exitcode==78


def test_isolated_process_faults(tmp_path,monkeypatch):
    """Check the restart protocol on a short offline fixture. No observation credit."""
    from run_endurance import Portal, chrome, development, launch
    from hashlib import sha256
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    folder=tmp_path/'3'
    root=folder/'opening'
    root.mkdir(parents=True)
    errors=[]
    with Portal(root,'fault') as portal:
        d=development(portal.client)
        with chrome(errors) as browser:
            sid=launch(browser,portal.url,root,'opening',d['id'],errors,signed=True)
        until=time.monotonic()+150
        while portal.generation<4:
            assert time.monotonic()<until
            portal.recover()
            time.sleep(.1)
        response=portal.client.get(API+'/'+sid+'/report')
        assert response.status_code==200,response.text[:200]
        s=response.json()['session']
        assert s['status']=='partial' and s['usage']['unknown_turns']==1
        assert s['usage']['calls']==2 and s['usage']['verified']==1
        assert s['records']['generated']['result']=='abstain'
        assert s['deadline_utc']==json.loads((folder/'study.json').read_text())['deadline']
        original=json.loads((folder/'publication.json').read_text())
        blob=portal.client.get(API+'/'+sid+'/downloads/zip').content
        assert sha256(blob).hexdigest()==original['archive']
    assert not errors


def test_projection_refusal(monkeypatch):
    from alphaquest.prop.sizing import DecisionRisk
    from alphaquest import market_run as run
    from pydantic import ValidationError
    from types import SimpleNamespace
    decision='2023-01-16T18:00:00Z'
    entry='2023-01-17T05:01:00Z'
    args=dict(sizing_decision_time_utc=decision,initial_stop_known_at_utc=decision,entry_time_utc=entry,
              execution_timing='next_open',side='short',decision_reference_price='99',initial_stop_price='102')
    def preflight(*a,**kw):
        DecisionRisk(**args)
        pytest.fail('Expected a real validation error')
    owner=SimpleNamespace(state=None)
    m=run.plan.Round.model_construct(minimum_receipts_usd=2000)
    s=dict(records={'pivot':dict(child='grid')},night=dict(terms={}),pending=None)
    monkeypatch.setattr(run,'evidence',lambda *a:{1:dict(trades=1)})
    monkeypatch.setattr(run.economic_api,'plan',preflight)
    monkeypatch.setattr(run.night_run,'record',lambda o,s,k,x:x)
    monkeypatch.setattr(run.economic_api,'launch',lambda *a,**kw:pytest.fail('Unexpected charge'))
    record=run.estimate(owner,s,m,'pivot_1','test')
    assert record['result']=='unsupported cross-session sizing' and record['entry_utc']==entry
    assert 'units' not in record and 'phases' not in record
    with pytest.raises(ValidationError):
        run.estimate(owner,s,SimpleNamespace(minimum_receipts_usd=2000),'pivot_1','test')
    args['initial_stop_known_at_utc']='2023-01-17T05:00:00Z'
    with pytest.raises(ValidationError):
        run.estimate(owner,s,m,'pivot_1','test')
