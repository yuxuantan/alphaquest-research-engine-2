"""D21 focused portal checks. No signed-in provider or persistent calendars."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from time import monotonic, sleep
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest import night_schedule, night_plan, night_run, planner_codex
from alphaquest.optimization_cache import digest
from event_study_fixtures import upload
from test_research_sessions import API, portal, prepare, start
from test_economic_research import high_amplitude


def development(c):
    response=c.post('/api/datasets',params=dict(name='SYNTHETIC opening control',filename='SYNTHETIC-control.csv',
        symbol='MNQ',source_timezone='America/Chicago',tick_size='0.25',point_value='2',disclosure='metadata_only'),
        content=high_amplitude())
    assert response.status_code==201,response.text
    return response.json()


def mandate(data,**kwargs):
    return dict(version='overnight-v1',dataset_id=data['id'],purpose='Compare synthetic opening controls',
                duration_seconds=600,**kwargs)


def wait(c,sid,seconds=630):
    path=API+'/'+sid
    until=monotonic()+seconds
    while monotonic()<until:
        s=c.get(path).json()
        if s.get('checks'):
            r=c.get(path+'/report')
            assert r.status_code==200,r.text
            return r.json()
        assert not s.get('report_error'),s.get('report_error')
        sleep(.3)
    raise AssertionError((s['status'],s.get('pending'),s.get('records')))


def test_pilot(portal):
    c,_=portal
    plan=mandate(development(c))
    body=prepare(c,plan)
    assert c.post(API,json=dict(body,confirmed_executions=1)).status_code==409
    sid=start(c,body)['id']
    assert start(c,body)['id']==sid
    r=wait(c,sid)
    s=r['session']
    rows=s['records']
    assert s['status']=='complete',rows
    assert rows['recipe']['trades']==12 and Decimal(rows['recipe']['net_usd'])==10*299-14
    assert rows['generated']['result']=='economic rejection'
    phases=rows['generated']['phases']
    assert Decimal(str(phases['evaluation_is']['cost_per_funded']))==49+129
    assert Decimal(str(phases['funded_is']['expected_funded_cash_payouts_within_horizon']))==Decimal('1781.25')
    assert not r['review']['shortlist']
    second=wait(c,start(c,prepare(c,plan))['id'])['session']
    assert second['usage']['reused']>=3
    assert second['records']['recipe']['source']==rows['recipe']['child']
    assert second['usage']['verified']==second['usage']['economic_units_reserved']==0
    path=API+'/'+sid
    assert c.get(path+'/downloads/zip').status_code==200
    (c.app.state.sessions.root/sid/'trials.csv').write_bytes(b'changed')
    assert c.get(path+'/report').status_code==409


def test_negative(portal):
    c,_=portal
    body=prepare(c,mandate(upload(c,'equal')))
    report=wait(c,start(c,body)['id'])
    rows=report['session']['records']
    assert rows['continuation']['result']=='rejected'
    assert rows['generated']['result']=='abstain'
    assert not report['review']['shortlist']


def test_schedule(portal):
    c,_=portal
    zone=ZoneInfo('America/Chicago')
    assert night_schedule.instant(date(2026,3,8),'02:30',zone) is None
    assert night_schedule.instant(date(2026,11,1),'01:30',zone)==datetime(2026,11,1,6,30,tzinfo=timezone.utc)
    url=API+'/recurrence'
    assert not c.get(url).json()
    day=date.today()+timedelta(days=2)
    at=night_schedule.instant(day,'07:30',zone)
    calendar=dict(mandate=mandate(upload(c,'equal')),first_date=day.isoformat(),zone=zone.key,
                  local_time='07:30',expires=(day+timedelta(days=5)).isoformat(),starts=4,
                  weekly_executions=2,weekly_work=148,weekly_mib=96)
    assert c.post(url+'/preview',json=dict(calendar,weekly_work=147)).status_code!=200
    r=c.post(url+'/preview',json=calendar)
    assert r.status_code==200,r.text
    revision=uuid4().hex
    body=dict(calendar=calendar,preview_sha256=r.json()['preview_sha256'],confirmed_executions=2,
              confirmed_work=148,revision=revision)
    assert c.post(url,json=dict(body,confirmed_work=147)).status_code==409
    assert c.post(url,json=body).status_code==200
    assert c.post(url,json=body).status_code==409
    owner=c.app.state.sessions
    with owner.lock:
        night_schedule.check(owner,at)
        night_schedule.check(owner,at)
        night_schedule.check(owner,at+timedelta(days=1))
        row=c.get(url).json()[0]
        assert [x['reason'] for x in row['occurrences']]==['started','busy']
        sid=row['occurrences'][0]['session_id']
        owner.stop(sid,None,'operator')
    assert wait(c,sid)['session']['status']=='cancelled'
    with owner.lock:
        night_schedule.check(owner,at+timedelta(days=3))
    assert [x['reason'] for x in c.get(url).json()[0]['occurrences']]==['started','busy','missed','cap']
    assert c.post(url+'/'+revision+'/revoke').status_code==200
    with owner.lock:
        night_schedule.check(owner,at+timedelta(days=4))
    assert len(c.get(url).json()[0]['occurrences'])==4
    # A new revision keeps the rolling usage. Occupied manual workers win.
    assert c.post(url,json=dict(body,revision=uuid4().hex)).status_code==200
    with owner.lock:
        with owner.state.prop_analyses.runtime.reserve(1,exact=True):
            night_schedule.check(owner,at+timedelta(days=4))
        night_schedule.check(owner,at+timedelta(days=5))
        night_schedule.check(owner,at+timedelta(days=6))
    expired=c.get(url).json()[0]
    assert not expired['enabled']
    assert [x['reason'] for x in expired['occurrences']]==['missed']*4+['busy','cap']


def test_deadline(portal):
    c,_=portal
    owner=c.app.state.sessions
    from alphaquest.session_plan import Start
    body=prepare(c,mandate(upload(c,'equal')))
    with owner.lock:
        sid=owner.start(Start(**body))['id']
        owner.deadlines[sid]=(sid,monotonic()-1)
        owner.tick()
    s=wait(c,sid,15)['session']
    assert s['status']=='partial' and s['reason']=='deadline'
    assert not s['records'] and not s['turns'] and s['usage']['released']==2


def test_model_boundary(portal,monkeypatch):
    c,_=portal
    monkeypatch.setattr(planner_codex,'grant',lambda:dict(model='test'))
    calls=[]
    def provider(context,seconds,cancelled,*,before_turn):
        assert before_turn()
        calls.append(context)
        if context['task']=='review':
            raise TimeoutError
        return dict(outcome='proposal',turn_requested=True,tokens=dict(totalTokens=10),
                    candidate=dict(stop_ticks=2,rationale='limit_loss',claims=['E1','E2','E3','E4']))
    monkeypatch.setattr(planner_codex,'exchange',provider)
    m=mandate(development(c),planner='codex')
    assert c.post(API+'/preview',json=m).status_code!=200
    m.update(approval=digest(night_plan.grant()))
    s=wait(c,start(c,prepare(c,m))['id'])['session']
    assert s['usage']['unknown_turns']==1 and s['status']=='partial'
    assert [x['task'] for x in calls]==['design','review']
    assert s['records']['recipe']['parameters']['stop_ticks']==2
    assert s['records']['generated']['result']=='abstain'
    assert all(set(x)=={'version','task','role','facts'} for x in calls)
    assert [f['metric'] for f in calls[1]['facts']]==['trades','net_usd','losses','drawdown']
    import pytest
    with pytest.raises(ValueError,match='Unsupported'):
        night_run.decide('review',calls[1],dict(decision='reject',concern='small_sample',claims=['D1','D2','D3','D4']))


def test_restart(tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    db=tmp_path/'datasets.sqlite3'
    with TestClient(create_app(db)) as c:
        owner=c.app.state.sessions
        body=prepare(c,mandate(upload(c,'equal')))
        from alphaquest.session_plan import Start
        with owner.lock:
            sid=owner.start(Start(**body))['id']
            owner.closing=True
    with TestClient(create_app(db)) as c:
        owner=c.app.state.sessions
        # Simulate a lost catalogue update after the archive was atomically published.
        publish=owner.export
        def lost(s,rows):
            if s['id']==sid:
                from alphaquest.night_report import publish as stage
                stage(owner.root,s,owner.events(sid))
                return s
            return publish(s,rows)
        monkeypatch.setattr(owner,'export',lost)
        until=monotonic()+35
        while sid in owner.nights:
            assert monotonic()<until
            sleep(.1)
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with TestClient(create_app(db)) as c:
        s=wait(c,sid,15)['session']
        assert s['status']=='complete' and s['generation']==2
        assert not c.get(API+'/settings').json()['enabled']
        assert c.post(API+'/preview',json=s['mandate']).status_code==409
        assert c.get(API+'/'+sid+'/downloads/zip').status_code==200
