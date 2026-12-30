"""Multi-year development-only windows with absolute CME session labels."""
from datetime import date, datetime, timedelta
from decimal import Decimal as D
from uuid import uuid4

from alphaquest import market_plan as market, market_metrics as metrics, program_analysis
from alphaquest.session_calendar import load_calendar
from test_research_program import API, portal, prepare, program


def source(c, *, omit=None, dense=False):
    if dense:
        from review_program_allocation import fixture
        raw=fixture(date(2021,12,1),date(2024,1,31))
        return upload(c,raw)
    calendar=load_calendar(symbol='NQ')
    lines=['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol']
    day=date(2021,12,1)
    while day<date(2024,2,1):
        close=calendar.plan(day).close
        if close and day.strftime('%Y-%m')!=omit:
            base=datetime.combine(day,datetime.min.time())
            # Include the previous evening to detect a civil-midnight cut.
            for i in [-59,*range(505,525)]:
                stamp=base+timedelta(minutes=i)
                lines.append(f'{stamp:%m/%d/%Y,%H:%M},100,101,99,100,100,50,50')
        day+=timedelta(days=1)
    return upload(c,('\n'.join(lines)+'\n').encode())


def upload(c,raw):
    r=c.post('/api/datasets',params=dict(name='SYNTHETIC multi-year development',filename='control.csv',
          symbol='NQ',source_timezone='America/Chicago',tick_size='0.25',point_value='20',
          disclosure='metadata_only'),content=raw)
    assert r.status_code==201,r.text[:200]
    return r.json()


def window(d):
    return program(d,first_month='2022-01',last_month='2023-12',training_end_month='2022-12',
                   walk_forward='rolling',rounds=1)


def test_window_binding(portal):
    c,_=portal
    m=window(source(c))
    res=c.post(API+'/preview',json=m)
    assert res.status_code==200,res.text[:300]
    a=res.json()
    n=a['night']
    scope=n['scope']
    assert scope['months']==[f'{y}-{i:02d}' for y in (2022,2023) for i in range(1,13)]
    assert scope['training_months']==12 and scope['walk_forward']=='rolling'
    assert scope['subset'] and scope['selected_bars']==len(scope['sessions'])*21==a['plan']['is_bars']
    assert n['rounds']==1 and not a['plan']['oos_start'] and not a['plan']['oos_end']
    body=prepare(c,m)
    for change in [dict(training_end_month='2022-06'),dict(walk_forward='expanding'),
                   dict(last_month='2023-11'),dict(first_month='2022-02')]:
        assert c.post(API,json=dict(body,mandate=dict(m,**change))).status_code==409
    for change in [dict(last_month='2024-02'),dict(training_end_month='2022-03'),
                   dict(first_month='2021-11'),dict(training_end_month='2023-11'),
                   dict(last_month=None),dict(training_end_month=None),dict(walk_forward='unknown'),
                   dict(training_end_month='2022-13'),dict(last_month='2032-01')]:
        assert c.post(API+'/preview',json=dict(m,**change)).status_code==422
    assert not c.get(API).json()['total']
    # The whole underlying file must be development-only, even outside the chosen slice.
    r=c.post('/api/datasets/'+m['dataset_id']+'/research-reservations',json=dict(
        request_id=uuid4().hex,first_session='2024-01-10',last_session='2024-01-10',
        market_domain='CME:NASDAQ100',external_access='declared_not_inspected'))
    assert r.status_code==201,r.text[:200]
    assert c.post(API+'/preview',json=m).status_code==409
    assert c.post(API,json=body).status_code==409


def test_missing_month(portal):
    c,_=portal
    m=window(source(c,omit='2022-07'))
    assert c.post(API+'/preview',json=m).status_code==422


def test_expanding_rolling_and_future():
    months=market.months('2020-01','2022-12')
    days=[m+f'-{i:02d}' for m in months for i in (1,2,3,4,16,17,18,19)]
    early=days[:96]
    stats=metrics.measure([(d,None,None,D(2)) for d in early],early,quarters=True)
    assert len(stats['blocks'])==48 and stats['positive_blocks']==48
    row={k:dict(base=stats,stress=stats) for k in ('a_1','a_2','a_3','b_1','b_2','b_3')}
    assert metrics.rank(row,['a','b'],2,48)[0]['adjusted']==12/2**48
    def replay(future):
        cash={d:D(10 if d[:7]=='2020-01' else future if d[:7]=='2021-01' else 1) for d in days}
        return dict(a={role:(cash,dict.fromkeys(days,1)) for role in ('base','stress')})
    def walk(mode,future=1):
        return program_analysis.walk(replay(future),dict(a=dict(family='A',center=True,eligible_early=True)),
                                     days,months,5000,training_months=12,mode=mode)
    expanding=walk('expanding')
    rolling=walk('rolling')
    assert len(expanding)==len(rolling)==24
    assert rolling[0]['freeze']==expanding[0]['freeze']==walk('rolling',-999)[0]['freeze']
    assert rolling[0]['outcomes']['selected']['stress']['net']=='28'
    assert rolling[1]['plan']['train_first']=='2020-02-01'
    assert rolling[1]['plan']['train_sessions']==96
    assert expanding[1]['plan']['train_sessions']==104
    assert expanding[1]['plan']['candidates'][1]['train']['net']=='704'
    assert rolling[1]['plan']['candidates'][1]['train']['net']=='384'
    assert rolling[-1]['test_last']=='2022-12-19' and rolling[-1]['embargo']=='2022-12-01'
    assert walk('rolling',-999)[1]['plan']['selected']=={}


def test_full_decade_and_capacity():
    from alphaquest.program_plan import make_round,round_rules
    m=market.Program(**dict(window({'id':'example'}),first_month='2010-01',
                       training_end_month='2017-12',last_month='2019-12'))
    assert market.training_count(m)==96
    r=make_round(m,{'pivot':0,'vwap':0},1)
    assert r.walk_forward=='rolling' and r.training_end_month=='2017-12'
    assert len(market.months(r.first_month,r.last_month))==120
    _,memory=round_rules(r,lambda family,i:dict(strategy=family,axes={}))
    assert '384 early blocks' in memory['adjustment']
    d=dict(symbol='NQ',columns='Date Time Open High Low Close Volume UpVol DownVol'.split(),
           bytes=200_000_000,row_count=3_210_351,sha256='sample',
           instrument_settings=dict(tick_size='0.25',point_value='20'))
    assert market.eligible(d)
    assert not market.eligible(dict(d,bytes=market.MAX_BYTES+1))
    assert not market.eligible(dict(d,row_count=market.MAX_ROWS+1))


def test_market_modes_and_early_only(portal):
    c,_=portal
    m=window(source(c))
    for key in ('rounds','drawdown_limit_usd','walk_forward'):
        m.pop(key)
    for version in ('market-development-v1','market-discovery-v1'):
        r=c.post(API+'/preview',json=dict(m,version=version))
        assert r.status_code==200,r.text[:300]
        p=r.json()['night']['policy']
        assert p['early_blocks']==24 and p['late_blocks']==24
    # With eight months, a fixed search has 16 half-months, not 16 quarters.
    days=[f'2022-{i:02d}-{day:02d}' for i in range(1,9) for day in (2,3,18,19)]
    stats=metrics.measure([(d,None,None,D(1)) for d in days],days)
    assert len(stats['blocks'])==16 and list(stats['blocks'].values())==['2']*16
