"""Independent cash and risk oracles. No analytical payouts enter product code."""
from datetime import date
from decimal import Decimal as D
import json
import os
from pathlib import Path
import time
from threading import Event

from alphaquest.prop.portfolio_cash import PortfolioCash
from alphaquest.economic_portfolio import contrast
from test_prop_trade_handling import configured,decision
from test_economic_research import portal, development, config, API, post, authorize


def test_default_workers_respect_runtime():
    import pytest
    from alphaquest import prop_sim
    from alphaquest.economic_api import Exploratory
    from alphaquest.prop.parallel import CAPACITY
    settings=config()
    del settings['workers']
    assert Exploratory(**settings).workers==prop_sim.defaults()['defaults']['workers']==min(4,CAPACITY)
    with pytest.raises(ValueError):
        Exploratory(**settings,workers=CAPACITY+1)


def test_incomparable_and_incomplete(tmp_path):
    from types import SimpleNamespace
    from alphaquest.economic_portfolio import compare
    from alphaquest.economic_report import decision
    source=dict(run_metadata=dict(strategy=dict(id='a',parameters={})),
                execution_settings=dict(commission_per_contract_per_side='0.50'))
    common=dict(funded_sizing=SimpleNamespace(policy=dict(kind='fixed_contracts')),
                sources=[{},dict(is_id='a'*32)],funded_profile=None,
                strategies=[{},dict(symbol='MNQ',strategy_id='a',parameters={})],
                execution=SimpleNamespace(commission_per_contract_per_side=D('0.51')))
    assert compare(tmp_path,SimpleNamespace(get=lambda key:source),common,None)['status']=='incomparable'
    assert not list(tmp_path.iterdir())
    assert decision(dict(status='censored'), 'evaluation', {})[0]=='inconclusive'
    assert decision(dict(status='estimated',feasible=False), 'funded', {})[0]=='economic rejection'


def test_cash_and_touch():
    # Establish expected entitlement, dates and deductions outside the engine.
    rows={}
    for key,amount in [('zero',0),('baseline',270),('addition',300)]:
        cash=PortfolioCash('100','2026-03-01')
        cash.advance(date(2026,1,31))
        cash.advance(date(2026,2,2))
        assert cash.ledger[-1]['available_allowance']=='100.00'
        if amount:
            assert cash.buy(0,'80','20')
            assert not cash.buy(1,'0.01','0')
            cash.activate(0,'20')
            for dollars,day in [(amount,'2026-02-28'),(50,'2026-03-01')]:
                cash.payout(0,dict(raw_trader_entitlement=str(dollars),gross_account_deduction=str(dollars+10),receipt_date=day))
            cash.advance(date(2026,2,28))
            assert not cash.buy(1,'0.01','0')
            assert D(cash.result()['pending_receipts'])==50
        rows[key]=dict(cash=cash.result(),ledger=cash.ledger)
    result=contrast(rows)
    assert [D(r['cash']['net_cash']) for r in rows.values()]==[0,170,200]
    assert D(result['incremental_usd'])==30
    policy=configured(kind='fixed_contracts',contracts=1)
    cases={name:decision(policy,**kwargs) for name,kwargs in [
        ('account',dict(account='11')),('daily',dict(daily='11')),('room',dict(account='11.01',daily='11.01'))]}
    assert [v['quantity'] for v in cases.values()]==[0,0,1]
    assert D(cases['room']['planned_total_risk'])==(100-95)*2+2*D('.50')
    if os.getenv('M7_EVIDENCE'):
        path=Path(os.environ['M7_EVIDENCE'])
        path.mkdir(parents=True,exist_ok=True)
        (path/'analytical-controls.json').write_text(json.dumps(dict(ledger=result,skip=cases),indent=2))


def test_cancel_retry_and_isolation(portal):
    c,_=portal
    parent,sid=development(c,False)
    url=API+'/'+sid+'/economics'
    post(c,url+'/source',{})
    before=c.get(API+'/'+sid+'/report').content
    proposal=dict(route='generated',configuration=config(),minimum_receipts_usd=1)
    preview,approval=authorize(c,url,proposal)
    block=Event()
    barrier=c.app.state.prop_analyses.worker.submit(block.wait,30)
    try:
        key=post(c,url,approval)['id']
        assert c.get(API+'/'+parent['id']+'/economics/'+key).status_code==404
        assert post(c,url+'/'+key+'/stop',{})['status']=='stop requested'
    finally:
        block.set()
        barrier.result()
    end=time.monotonic()+60
    for cid in preview['campaign_ids'].values():
        while c.app.state.campaigns.get(cid)['status']!='cancelled':
            assert time.monotonic()<end
            time.sleep(.1)
    assert c.get(url+'/'+key).json()['status']=='cancelled'
    assert post(c,url,approval)['id']==key
    while (review:=c.get(url+'/'+key).json())['status']=='running':
        assert time.monotonic()<end
        time.sleep(.2)
    assert review['status']=='complete'
    assert all(v['assessment']=='economic rejection' for v in review['phases']['funded']['is']['candidates'])
    assert c.get(API+'/'+sid+'/report').content==before
    assert b'economic rejection' not in c.get(API+'/'+sid).content
    assert c.get(url).json()==[preview]
    proof=review['phases']['funded']['is']['proof']
    file=c.app.state.prop_analyses.root/proof['id']/'phase_metrics.csv'
    file.write_bytes(file.read_bytes()+b' ')
    assert c.get(url+'/'+key).status_code==409
