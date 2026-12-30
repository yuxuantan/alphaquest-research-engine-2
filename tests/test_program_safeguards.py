"""Isolated synthetic safeguards. No historic data, credentials or provider calls."""
from uuid import uuid4
import pytest
from alphaquest import program_nested as nested, program_statistics as stats
from alphaquest.optimization_cache import digest
from test_research_program import API,portal,prepare,start,program,wait
from test_sequence_discovery_browser import fixture


def upload_data(c,raw):
    r=c.post('/api/datasets',params=dict(name='SYNTHETIC audit',filename='synthetic.csv',
        symbol='MNQ',source_timezone='America/Chicago',tick_size='0.25',point_value='2',
        disclosure='metadata_only'),content=raw)
    assert r.status_code==201,r.text[:260]
    return r.json()


def reserve(c,d,first,last,access='declared_not_inspected'):
    body=dict(request_id=uuid4().hex,first_session=first,last_session=last,
              external_access=access,market_domain='CME:NASDAQ100')
    r=c.post('/api/datasets/'+d['id']+'/research-reservations',json=body)
    assert r.status_code==201,r.text[:350]
    return body['request_id']


def test_complete_and_final(portal):
    c,_=portal
    raw=fixture()
    dev=upload_data(c,raw)
    later=upload_data(c,raw.replace(b'/2023,',b'/2024,'))
    ident=reserve(c,later,'2024-01-03','2024-06-30')
    m=program(dev,discovery='nested',null_runs=19,reservation_id=ident)
    body=prepare(c,m)
    assert body['confirmed_executions']==1520
    assert c.post(API,json=dict(body,confirmed_executions=24)).status_code==409
    sid=start(c,body)['id']
    s=wait(c,sid,100)['session']
    a=s['records']['assessment']
    assert s['status']=='complete',str(a)[:380]
    assert s['usage']['calls']==0
    assert len(a['nulls'])==19
    assert a['comparison']['outer_stress']['plus_one']==.05
    o=a['observed']
    assert len(o['fits'])==3
    assert o['stress']['net']==o['stress']['trades']*900
    assert o['base']['net']==o['stress']['trades']*1000
    assert o['stress']['trades']>30 and o['equivalent_paths']
    assert sum(row['executions'] for row in [o,*a['nulls']])==s['usage']['verified']
    assert s['usage']['verified']+s['usage']['released']==1520
    path=API+'/'+sid+'/final'
    assert c.get(path).json() is None
    plan=o['fits'][-1]
    approval=dict(seal=start(c,body)['checks']['report.json'],freeze=plan['freeze'],authorize_once=True)
    assert c.post(path,json=dict(approval,freeze='bad')).status_code==409
    result=c.post(path,json=approval)
    assert result.status_code==200,result.text[:350]
    assert result.json()['stress']['net']==result.json()['stress']['trades']*900>0
    assert c.post(path,json=approval).status_code==409
    assert c.get(path).json()==result.json()
    assert c.post(API+'/preview',json=m).status_code==409
    assert c.post(API+'/preview',json=program(later,first_month='2024-01')).status_code==409
    inventory=c.get(API+'/inventory').json()
    assert len(inventory['rows'])==12
    assert all(row['source']==dev['sha256'] for row in inventory['rows'])
    assert c.post(API+'/inventory',json=inventory).json()['added']==0
    p=c.post(API+'/preview',json=program(dev,discovery='compose')).json()['night']
    assert p['registry']['attempts']==12 and p['comparisons']==8
    assert all(r['rule'] not in p['registry']['excluded'] for r in p['first']['rules'].values())


def test_admission_history_and_stop(portal):
    c,_=portal
    raw=fixture()
    d=upload_data(c,raw)
    later=upload_data(c,raw.replace(b'/2023,',b'/2024,'))
    m=program(d,discovery='nested',null_runs=19)
    for extra in (dict(null_runs=None),dict(null_runs=1),dict(rounds=10),dict(planner='codex'),
                  dict(discovery='compose'),dict(observe_seconds=30),dict(seed=3)):
        assert c.post(API+'/preview',json=dict(m,**extra)).status_code==422
    ident=reserve(c,later,'2024-01-03','2024-06-30','inspected')
    assert c.post(API+'/preview',json=dict(m,reservation_id=ident)).status_code==409
    assert c.post(API+'/preview',json=program(later,first_month='2024-01')).status_code==409
    body=prepare(c,m)
    assert c.post(API,json=dict(body,mandate=dict(m,null_runs=99))).status_code==409
    owner=c.app.state.sessions
    from alphaquest.session_plan import Start
    with owner.lock:
        sid=owner.start(Start(**body))['id']
        owner.stop(sid,None)
    s=wait(c,sid,10)['session']
    assert s['status']=='cancelled' and s['usage']['released']==1520


def test_statistics():
    matrix={'a':[1,2,3,4]*8,'b':[1,0,1,2]*8,'c':[-1,1,-1,1]*8}
    d=stats.deflated(matrix,3)
    assert d['ratios']['a']==pytest.approx(2.5/(40/31)**.5)
    assert d['skew']==pytest.approx(0) and d['kurtosis']==pytest.approx(1.64)
    assert 0<stats.deflated(matrix,1000)['value']<d['value']
    assert stats.deflated({'a':[0]*32,'b':[1]*32},20)['value'] is None
    assert stats.pbo(matrix)['value']==0
    # Eight blocks with distinct sums. The best half-sample always loses on its complement.
    a=[2**i for i in range(8) for _ in range(4)]
    p=stats.pbo(dict(a=a,b=[31.875]*32))
    assert p['value']==1 and len(p['splits'])==70
    assert stats.pbo(dict(a=a,b=a))['value'] is None


def test_temporal_isolation_and_cash():
    months=[f'2023-0{i}' for i in range(1,7)]
    scope=dict(training_months=4,walk_forward='rolling',months=months,
               sessions=[f'{m}-{d:02d}' for m in months for d in range(1,21)])
    class Replay:
        seed=0
        def __init__(self,change):
            self.change=change
        def path(self,rule,hold,slip,days):
            return [-100 if d[:7]>=self.change else 100+hold for d in days]
    def run(change):
        return nested.run(Replay(change),scope,2,10000,lambda *_:None,0)
    before,after=run('2023-07'),run('2023-05')
    assert before['fits'][0]['freeze']==after['fits'][0]['freeze']
    assert after['fits'][0]['selected']['hold']==7
    assert after['fits'][0]['outer']['stress']['net']==-1900
    assert after['fits'][1]['first']=='2023-02-01'
    assert after['fits'][1]['selected'] is None
    assert before['fits'][1]['selected']
    assert run('2023-01')['stress']==dict(net=0,drawdown=0,trades=0)
    changed=run('2023-04')
    assert changed['fits'][0]['outcomes']==before['fits'][0]['outcomes']
    assert not changed['fits'][0]['selected']


def test_import_conflict_and_overlapping_exclusion(portal):
    c,_=portal
    m=program(upload_data(c,fixture()),discovery='compose')
    prior=prepare(c,m)
    preview=c.post(API+'/preview',json=m).json()
    rule=preview['night']['first']['rules']['breakout']['rule']
    row=dict(session=uuid4().hex,source=digest('copy'),symbol='NQ',first='2021-01-01',
             last='2023-01-31',family='breakout',rule=rule,group=digest('economic'),
             paths=[],variants=[digest(i) for i in range(3)],fit=0,outcome='nonpositive',seal=digest('report'))
    payload=dict(version='market-inventory-v1',rows=[row],sha256=digest([row]))
    assert c.post(API+'/inventory',json=dict(payload,sha256=digest('bad'))).status_code==409
    assert c.post(API+'/inventory',json=payload).json()['added']==1
    assert c.post(API,json=prior).status_code==409
    assert c.post(API+'/inventory',json=payload).json()['added']==0
    row['outcome']='positive'
    assert c.post(API+'/inventory',json=dict(payload,sha256=digest([row]))).status_code==409
    n=c.post(API+'/preview',json=m).json()['night']
    assert n['registry']['overlapping']==n['registry']['failures']==1
    assert n['first']['rules']['breakout']['rule']!=rule and not n['first']['parents']


def test_minute_null_preserves_absolute_moves_and_is_reproducible():
    from alphaquest.program_replay import randomized
    from test_sequence_discovery import tape
    original=tape()
    altered=list(randomized(original,7,'2023-03-13'))
    assert altered==list(randomized(original,7,'2023-03-13'))
    assert altered!=list(randomized(original,8,'2023-03-13'))
    old=new=original[0].open
    for x,y in zip(original,altered):
        assert x.timestamp_utc==y.timestamp_utc and x.volume==y.volume
        assert x.high-x.low==y.high-y.low and abs(x.close-old)==abs(y.close-new)
        assert y.low<=min(y.open,y.close)<=max(y.open,y.close)<=y.high
        old,new=x.close,y.close


def test_stop_in_progress_keeps_attempts(portal,monkeypatch):
    c,_=portal
    owner=c.app.state.sessions
    from alphaquest import night_run
    original=night_run.persist
    def halt(owner,s,event,**kwargs):
        original(owner,s,event,**kwargs)
        if event=='discovery_pair' and not owner.get(s['id']).get('stop_reason'):
            owner.stop(s['id'],None)
    monkeypatch.setattr(night_run,'persist',halt)
    m=program(upload_data(c,fixture()),discovery='nested',null_runs=19)
    sid=start(c,prepare(c,m))['id']
    s=wait(c,sid,30)['session']
    assert s['status']=='cancelled' and s['usage']['uncertain']==1520
    rows=c.get(API+'/inventory').json()['rows']
    assert len(rows)==2 and all(x['outcome']=='incomplete' for x in rows)
    assert 'comparison' not in s['records']['assessment']


def test_external_access_blocks_final(portal):
    c,_=portal
    raw=fixture()
    dev=upload_data(c,raw)
    later=upload_data(c,raw.replace(b'/2023,',b'/2024,'))
    ident=reserve(c,later,'2024-01-03','2024-06-30')
    m=program(dev,discovery='nested',null_runs=19,reservation_id=ident)
    prepare(c,m)
    row=dict(session=uuid4().hex,source=digest('other file'),symbol='MNQ',first='2024-06-30',
             last='2024-08-30',family='breakout',rule=digest('external'),group=digest('economic'),
             paths=[],variants=[digest(i) for i in range(3)],fit=0,outcome='sparse',seal=digest('earlier'))
    payload=dict(version='market-inventory-v1',rows=[row],sha256=digest([row]))
    assert c.post(API+'/inventory',json=payload).json()['added']==1
    r=c.post(API+'/preview',json=m)
    assert r.status_code==409 and 'inventory' in r.text
