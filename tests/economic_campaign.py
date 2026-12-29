"""Entirely synthetic MNQ sequence for the normal campaign gates."""
from datetime import date, datetime, timedelta, time, timezone

from alphaquest.session_calendar import load_calendar, CT
from native_replay_fixtures import parameter_values
from test_campaign_broad import start_grid,selection,wait_job
from test_campaign_mechanics import run_validation,checks
from test_campaign_oos import run_oos
from test_campaign_monte_carlo import wait_analysis


def history():
    calendar=load_calendar(symbol='MNQ')
    rows=['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol']
    day=date(2023,7,28)
    while day<=date(2026,10,30):
        close=calendar.plan(day).close
        if close and close.hour>9 and (day.day<=11 or day.day>=28 or date(2025,7,1)<=day<=date(2025,8,31)):
            # The signal at 09:01 has a confirmed stop of 113 and target 268.
            for m in [-59,*range(420,544),close.hour*60+close.minute]:
                stamp=(datetime.combine(day,time(),CT)+timedelta(minutes=m)).astimezone(timezone.utc)
                values={480:'116,268,115,116',490:'116,117,113,116',541:'116,119,112.5,118',
                        542:'118,121,117,120',543:'120,269,119,268'}.get(m,'116,117,115,116')
                rows.append(f'{stamp:%m/%d/%Y,%H:%M},{values},100,60,40')
        day+=timedelta(days=1)
    return ('\n'.join(rows)+'\n').encode()


def ok(response):
    assert response.is_success, response.text[:1200]
    return response.json()


def qualified(c):
    raw=history()
    data=ok(c.post('/api/datasets',params=dict(name='SYNTHETIC paired VWAP',filename='SYNTHETIC-pair.csv',
        symbol='MNQ',source_timezone='UTC',tick_size='0.25',point_value='2',disclosure='metadata_only'),content=raw))
    body=dict(dataset_id=data['id'],strategy_id='vwap_pullback_adx',
        sample_split=dict(mode='dates',is_start='2023-07-28',is_end='2025-07-31',oos_start='2025-08-01',oos_end='2026-10-30'),
        execution_settings=dict(initial_capital='50000',slippage_ticks=0,commission_per_contract_per_side='0.50'))
    workflow=ok(c.post('/api/campaign-workflows',json=body))
    prefix='/api/campaign-workflows/'+workflow['id']
    mechanics=run_validation(c,workflow)
    review=ok(c.patch(prefix+'/review',json=checks(mechanics)))
    ok(c.post(prefix+'/confirm',json={'revision':review['review']['revision']}))
    ranges={k:dict(start=v,end=v,step='0' if isinstance(v,str) else 0) for k,v in parameter_values().items()}
    broad,_=start_grid(c,prefix,dict(workers=2,parameter_ranges=dict(ranges,
        position_size=dict(start=1,end=2,step=1))))
    selected=ok(selection(c,prefix,[1]))
    ok(c.post(prefix+'/broad/confirm',json=dict(job_id=broad['id'],revision=selected['revision'])))
    ranges['buffer_amount']=dict(start='0',end='3',step='1')
    grid=dict(broad_trial=1,workers=2,parameter_ranges=ranges)
    preview=ok(c.post(prefix+'/narrow/preview',json=grid))
    launched=ok(c.post(prefix+'/narrow/run',json=dict(grid,revision=preview['revision'],preview_token=preview['preview_token'])))
    job=wait_job(c,launched['id'],timeout=120)
    state=c.get(prefix+'/narrow',params={'broad_trial':1}).json()['state']
    selected=ok(c.patch(prefix+'/narrow/selection',json=dict(broad_trial=1,job_id=job['id'],revision=state['revision'],trials=[2,3])))
    ok(c.post(prefix+'/narrow/confirm',json=dict(broad_trial=1,job_id=job['id'],revision=selected['revision'])))
    job,_=run_oos(c,c.get(prefix).json())
    analysis=ok(c.post(prefix+'/oos/monte-carlo/run',json={'job_id':job['id']}))
    wait_analysis(c,analysis['id'])
    items=ok(c.get('/api/prop-sim/candidates'))['items']
    assert len(items)==2
    return items
