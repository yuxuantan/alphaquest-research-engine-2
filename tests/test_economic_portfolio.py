from economic_campaign import qualified
from test_research_sessions import portal
from test_economic_research import development, authorize, post, config, API
import time
from uuid import uuid4


def portfolio(sources):
    policy=dict(kind='fixed_contracts',contracts=4,maximum_contracts=40)
    return dict(request_id=uuid4().hex,selections=[s['selection'] for s in sources],
        contribution=True,placements=['shared'],maximum_accounts=1,monthly_cap='100',
        profile_id='apex-50k-eod',evaluation_price='80',activation_fee='20',commission_per_mnq_side='0.50',
        evaluation_policy=policy,funded_policy=policy,is_start='2025-07-01',oos_end='2025-08-29')


def test_pair(portal):
    c,_=portal
    sources=qualified(c)
    assert sources[0]['strategy_id']=='vwap_pullback_adx'
    _,sid=development(c)
    url=API+'/'+sid+'/economics'
    preview,approval=authorize(c,url,dict(route='contribution',configuration=portfolio(sources)))
    result=post(c,url,approval)
    end=time.monotonic()+180
    while True:
        job=c.get('/api/prop-sim/'+result['id']).json()['portfolio']['job']
        if job['status'] not in ('queued','running'):break
        assert time.monotonic()<end
        time.sleep(.3)
    assert job['status']=='complete',job.get('error')
    report=c.get('/api/prop-sim/portfolio/'+result['id']+'/results').json()
    review=report['contribution']
    pair=review['execution']
    assert pair['status']=='compared'
    assert pair['saved_only']==pair['native_only']==0
    assert pair['matched_entry_exit_quantity']==23
    for side in ('saved','native'):
        assert float(pair[side]['trading_profit'])==23*4*(150*2-1)
        assert float(pair[side]['cash_received'])==1500+1500+2000+2500
    assert review['oos']['incremental_usd']=='-2000.00'
    assert review['combined']['incremental_usd']=='20.00'
    assert review['combined']['incremental_oos_usd']=='2020.00'
    assert review['combined']['plans']['baseline']['cash']['pending_receipts']=='1500.00'
    assert c.get(url+'/'+result['id']).json()['contribution']==review
    proposal=dict(route='qualified',configuration=config(selections=[sources[1]['selection']],
        evaluation_maximum_micros=3,funded_maximum_micros=3))
    preview,approval=authorize(c,url,proposal)
    assert sum(v['units']['comparisons']+v['units']['stresses'] for v in preview['phases'].values())==50000
    result=post(c,url,approval)
    end=time.monotonic()+480
    while True:
        phases=c.get('/api/prop-sim/'+result['id']).json()['automation']['phases']
        if all(p['stage'] in ('error','complete','no_eligible_candidates') for p in phases.values()):break
        assert time.monotonic()<end,phases
        time.sleep(1)
    assert all(p['stage']=='complete' for p in phases.values()),[p.get('error') for p in phases.values()]
    report=c.get(url+'/'+result['id'])
    assert report.status_code==200,report.text[:500]
    assert all(len(p['oos']['candidates'])==1 for p in report.json()['phases'].values())
