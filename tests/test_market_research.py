"""D22 local, synthetic and offline."""
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal as D
import pytest

from alphaquest import market_metrics as metrics,market_plan
from alphaquest.session_calendar import load_calendar
from test_research_sessions import portal,API,prepare,start
from test_overnight import wait


def synthetic():
    header='Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol'
    rows=[header]
    calendar=load_calendar(symbol='MNQ')
    day=date(2023,1,1)
    while day.month<=6:
        if calendar.plan(day).close:
            for minute in range(420,485):
                stamp=datetime.combine(day,datetime.min.time())+timedelta(minutes=minute)
                rows.append(f'{stamp:%m/%d/%Y,%H:%M},100,101,99,100,100,60,40')
        day+=timedelta(days=1)
    return ('\n'.join(rows)+'\n').encode()


def upload(c):
    r=c.post('/api/datasets',params=dict(name='SYNTHETIC flat development',filename='SYNTHETIC-flat.csv',
        symbol='MNQ',source_timezone='America/Chicago',tick_size='0.25',point_value='2',disclosure='metadata_only'),
        content=synthetic())
    assert r.status_code==201,r.text
    return r.json()


def mandate(d):
    return dict(version='market-development-v1',dataset_id=d['id'],purpose='Local family comparison',
                first_month='2023-01',minimum_receipts_usd=2000,development_only=True)


def test_ranking():
    days=[f'2023-{i:02d}-{day:02d}' for i in range(1,7) for day in (1,16)]
    def make(amount):
        return [(d,None,None,D(amount)) for d in days for _ in range(3)]
    rows={k:{role:metrics.measure(make(10 if k=='vwap_2' else 7),days[:8]) for role in ('base','stress')}
          for k in market_plan.MEMBERS}
    order=metrics.rank(rows)
    assert order[0]['member']=='vwap_2' and order[0]['selected']
    assert order[0]['holm']==6/256
    assert sum(r['selected'] for r in order)==2
    assert metrics.measure(make(10)+[(days[-1],None,None,D(-999))],days[:8])==rows['vwap_2']['base']
    rows['vwap_1']['stress']['net']='167.99'
    assert 'unstable neighbors' in metrics.rank(rows)[0]['blockers']
    del rows['vwap_1']
    with pytest.raises(ValueError):
        metrics.rank(rows)


def test_portfolio():
    days=['2023-01-03','2023-01-04']
    t=datetime(2023,1,3,tzinfo=timezone.utc)
    def leg(delay,values):
        return [(day,t+timedelta(days=i,minutes=delay),t+timedelta(days=i,minutes=delay+10),D(value))
                for i,(day,value) in enumerate(zip(days,values))]
    r=metrics.diversification([leg(0,[30,-20]),leg(6,[-20,30])],days)
    assert r['overlap_seconds']==8*60 and r['correlation']==pytest.approx(-1)
    assert D(r['baseline']['drawdown'])==40 and D(r['mixed']['drawdown'])==0
    assert D(r['mixed']['net'])==20


def test_mandate(portal):
    c,_=portal
    d=upload(c)
    m=mandate(d)
    for changed in (dict(development_only=False),dict(first_month='2023-02'),dict(planner='codex'),dict(duration_seconds=1)):
        assert c.post(API+'/preview',json=dict(m,**changed)).status_code==422
    body=prepare(c,m)
    assert body['confirmed_executions']==12
    assert c.post(API,json=dict(body,confirmed_executions=6)).status_code==409
    with c.app.state.store.connect() as db:
        db.execute("UPDATE datasets SET csv=? WHERE id=?",(b'changed',d['id']))
    assert c.post(API,json=body).status_code==409


def test_reservation_after_preview(portal):
    from uuid import uuid4
    c,_=portal
    d=upload(c)
    m=mandate(d)
    body=prepare(c,m)
    r=c.post('/api/datasets/'+d['id']+'/research-reservations',json=dict(
        request_id=uuid4().hex,first_session='2023-04-12',last_session='2023-04-12',
        market_domain='CME:NASDAQ100',external_access='declared_not_inspected'))
    assert r.status_code==201,r.text[:250]
    assert c.post(API+'/preview',json=m).status_code==409
    assert c.post(API,json=body).status_code==409
    assert not c.get(API).json()['total']


def test_queued_stop(portal):
    from alphaquest.session_plan import Start
    c,_=portal
    body=prepare(c,mandate(upload(c)))
    owner=c.app.state.sessions
    with owner.lock:
        sid=owner.start(Start(**body))['id']
        owner.stop(sid,None)
    r=wait(c,sid,10)
    assert r['session']['status']=='cancelled' and not r['review']['shortlist']
    assert not r['session']['records'] and r['session']['usage']['released']==12


def test_flat(portal):
    c,_=portal
    d=upload(c)
    body=prepare(c,mandate(d))
    sid=start(c,body)['id']
    assert start(c,body)['id']==sid
    r=wait(c,sid,180)
    s=r['session']
    assert s['status']=='complete',{k:x.get('reason') for k,x in s['records'].items()}
    assert s['usage']['verified']==12 and not s['usage']['economic_units_reserved']
    assert len(s['records']['ranking']['order'])==6
    assert not r['review']['shortlist']
    assert s['records']['stability']['portfolio']['correlation'] is None
    assert c.get(API+'/'+sid+'/downloads/zip').status_code==200
    for row in s['records']['ranking']['order']:
        assert row['holm']==1 and not row['selected']
        run=row['early']['base']['run_id']
        assert c.get('/api/backtests/'+run+'/oos').status_code==409


def test_resume(tmp_path,monkeypatch):
    """Keep the completed first grid when the portal restarts."""
    from threading import Event
    from fastapi.testclient import TestClient
    from alphaquest import night_run
    from alphaquest.app import create_app
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    db=tmp_path/'datasets.sqlite3'
    saved=Event()
    record=night_run.record
    def pause(owner,s,stage,value):
        record(owner,s,stage,value)
        if stage=='vwap':
            owner.closing=True
            saved.set()
    with TestClient(create_app(db)) as c:
        monkeypatch.setattr(night_run,'record',pause)
        sid=start(c,prepare(c,mandate(upload(c))))['id']
        assert saved.wait(60)
        first=c.app.state.sessions.get(sid)['records']['vwap']
        assert first['executions']==3
    monkeypatch.setattr(night_run,'record',record)
    with TestClient(create_app(db)) as c:
        s=wait(c,sid,180)['session']
        assert s['generation']==2 and s['status']=='complete' and s['usage']['verified']==12
        assert s['records']['vwap']==first
        assert c.get(API).json()['total']==5
        archive=c.get(API+'/'+sid+'/downloads/zip')
        assert archive.status_code==200
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with TestClient(create_app(db)) as c:
        assert c.post(API+'/preview',json=s['mandate']).status_code==409
        assert c.get(API+'/'+sid+'/downloads/zip').content==archive.content
