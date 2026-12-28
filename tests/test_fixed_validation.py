"""Development selector and blinded nested bank oracles."""
from decimal import Decimal as D
import json
import pytest
from alphaquest.validation_selection import select
from alphaquest.campaign_narrow import plateau_check
from alphaquest.strategies.opening_recipe import DEFINITION
from validation_bank import upload
from test_research_sessions import API,portal,prepare,start
from test_event_sessions import run


def mandate(d):
    return dict(version='fixed-validation-v1',purpose='Compare a fixed procedure',dataset_id=d['id'],
        duration_seconds=240,reserve_seconds=20,worker_memory_mib=1024,storage_mib=64)


def test_order():
    def row(n,p,s,dd,mode='a',status='complete'):
        return dict(attempt=n,role='development',mode=mode,parameters=dict(a=p),eligible=True,
                    status=status,stress=s,drawdown=dd)
    rows=[row(1,1,'8',2),row(2,1,'8',2,status='cached'),row(3,2,'8',1),
          row(4,3,'4',0),row(5,4,'7',4,'b'),row(6,5,'0',0,'c'),
          row(7,6,'10',0,status='failed'),row(8,7,'10',0,status='abandoned'),
          row(9,8,'1',6,'d'),row(10,9,'10',0,status='replaced')]
    for stage,expected in [('broad',[3,5]),('narrow',[3,4])]:
        r=select(rows,stage)
        assert r==select(reversed(rows),stage)
        assert r['attempted']==10 and r['distinct_eligible']==5
        assert [x['attempt'] for x in r['rows'] if x['reason']=='selected']==expected
        assert select([dict(x,portfolio='secret',oos='winner',error='secret',preview='hidden') for x in rows],stage)==r
    for role in ['validation','oos','final','unknown']:
        with pytest.raises(ValueError):
            select([dict(rows[0],role=role)],'narrow')


def test_exact_boundaries():
    def passes(net,stress):
        rows=[dict(parameters=dict(stop_ticks=i),trial=i,run_id=str(i),
                   metrics=dict(total_net_pnl=v),screening=dict(metrics=dict(is_stress_net_profit=stress)))
              for i,v in zip([1,2,4],[net,'100','70'])]
        result=plateau_check(rows[1],rows,{'stop_ticks':[1,2,4]},DEFINITION.description()['parameters'])
        assert result['grid_steps']=={'stop_ticks':['1','2']}
        return result['passed']
    assert passes('70','0.01')
    assert not passes('69.99999999999999999999999','1')
    assert not passes('70','0')


def test_bank(portal,monkeypatch):
    from alphaquest import validation_run
    c,_=portal
    reads=[]
    original=validation_run.read_window
    def checked(owner,session,window):
        outer=any(f['test']==window for f in session['validation']['folds'])
        sealed=any(e['event']=='selection_sealed' for e in owner.events(session['id']))
        assert outer==sealed
        reads.append(outer)
        return original(owner,session,window)
    monkeypatch.setattr(validation_run,'read_window',checked)
    m=mandate(upload(c))
    for invalid in [dict(lookup='future'),dict(test='outer'),dict(lead=1),dict(embargo=0)]:
        assert c.post(API+'/preview',json=dict(m,**invalid)).status_code==422
    body=prepare(c,m)
    assert body['confirmed_executions']==128
    assert c.post(API,json=dict(body,confirmed_executions=127)).status_code==409
    report=run(c,m)
    assert reads==[False]*16+[True]*8
    assert report['local_projection'] is None
    assert report['session']['usage']['verified']+report['session']['usage']['released']==128
    r=report['summary']['outcomes']
    assert r[2]['selected']=='2' and D(r[2]['net'])==12 and D(r[2]['stress'])==8
    assert r[1]['status']==r[5]['status']=='abstain' and r[4]['status']=='inconclusive'
    seal=next(e for e in report['ledger'] if e['event']=='selection_sealed')
    assert seal['sequence']<next(e for e in report['ledger'] if e['event']=='outer_dispatched')['sequence']
    assert 'plateau' in seal['decisions'][5]['screening'][0][1]['reasons']
    assert 'stress' in seal['decisions'][1]['screening'][0][1]['reasons']
    assert c.delete('/api/datasets/'+m['dataset_id']).status_code==409
    assert c.post(API+'/'+report['session']['id']+'/replay').status_code==409
    assert c.get(API+'/'+report['session']['id']+'/studies').status_code==404
    assert c.post(API+'/preview',json=dict(m,version='recipe-is-v1')).status_code==422


def test_new_reservation_blocks_bank(portal):
    from test_research_access import reservation_request
    c,_=portal
    m=mandate(upload(c))
    body=prepare(c,m)
    reservation=dict(reservation_request(),first_session='2026-07-02',last_session='2026-07-02')
    saved=c.post('/api/datasets/'+m['dataset_id']+'/research-reservations',json=reservation)
    assert saved.status_code==201,saved.text
    assert c.post(API+'/preview',json=m).status_code==409
    assert c.post(API,json=body).status_code==409
    from test_research_access import upload as unrelated
    independent=unrelated(c,'UTC')
    assert c.get('/api/datasets/'+independent['id']+'/csv').status_code==200
