"""Read retained AT36–40 synthetic exports independently, without starting AlphaQuest."""
from collections import Counter, defaultdict
import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def read(root,name):
    preview=json.loads((root/f'{name}-preview.json').read_bytes())
    checks=json.loads((root/f'{name}-checks.json').read_bytes())
    with ZipFile(root/f'{name}.zip') as archive:
        raw=archive.read('report.json')
        trials=archive.read('trials.csv')
    report=json.loads(raw)
    assert checks['seal']==sha256(raw).hexdigest()
    assert report['files']['trials.csv']==dict(bytes=len(trials),sha256=sha256(trials).hexdigest())
    s=report['session']
    assert s['status']=='complete' and s['id']==checks['session'] and checks['operational']
    assert all(s[k]==v for k,v in preview.items())
    expected=preview.pop('preview_sha256')
    assert expected==digest(preview)
    n=s['night']
    assert n['policy_sha256']==digest(dict(policy=n['qualification'],scope=n['scope'],engine=s['engine'],
                                          budget=s['budget'],mandate=s['mandate']))
    assert not n['final'] and not s['plan']['oos_start'] and not checks['release']
    a=s['records']['assessment']
    u=s['usage']
    assert not (u['calls'] or u['uncertain'] or u['turns_requested'] or u['overrun_seconds'])
    assert u['verified']+u['released']==s['budget']['executions']
    rows=list(csv.DictReader(io.StringIO(trials.decode())))[1:]
    assert sum(int(r['executions']) for r in rows)==u['verified']==checks['verified']==a['executions']
    paths=a['calibration'] if 'calibration' in a else [a['observed'],*a['nulls']]
    for row,path in zip(rows,paths,strict=True):
        assert Decimal(row['net_usd'])*100==path['stress']['net']
        assert int(row['trades'])==path['stress']['trades']
        assert path['executions']==180+2*(2-path['cash_months'])
    return s,a


def rates(root,expected_engine,smoke):
    """Recompute each numerator and both Wilson roots from the retained per-seed rows."""
    from math import isclose, sqrt
    s,a=read(root,'rates')
    assert s['engine']==expected_engine and s['budget']['paths']==594
    assert a['calibration'][:6]==smoke['calibration']
    assert s['budget']['executions']==99*6*184
    scenarios=a['review']['scenarios']
    assert len(scenarios)==6
    for name,metrics in scenarios.items():
        rows=[r for r in a['calibration'] if r['case']==name]
        assert [r['seed'] for r in rows]==list(range(1,100))
        totals=Counter()
        for r in rows:
            decisions=r['decisions']
            assert [x['month'] for x in decisions]==['2023-05','2023-06']
            net=sum(x['stress']['net'] for x in decisions)
            active=any(x['selected'] is not None for x in decisions)
            hits=sum(x['captures'] for x in decisions)
            opp=sum(x['opportunities'] for x in decisions)
            final=r['selected'] is not None
            recovered=hits>0 and net>0
            assert r['acted']==active and r['detected']==recovered
            assert net==r['stress']['net'] and hits==r['captures'] and opp==r['opportunities']
            assert r['cash_months']==sum(x['selected'] is None for x in decisions)
            totals.update(dict(acted=active,positive=net>0,detection=recovered,final_cash=not final,
                               sustained=recovered and final,recovered_then_cash=hits>0 and not final,
                               opportunities=opp,captures=hits,missed=opp>0 and not recovered,
                               off_signal=sum(d['off_signal'] for d in decisions)))
        for key,count in totals.items():
            metric=metrics[key]
            if isinstance(metric,int):
                assert metric==count
                continue
            assert metric['count']==count and metric['total']==99 and metric['rate']==count/99
            # Solve n(p - k/n)^2 = 1.96^2 p(1-p) for both endpoints.
            b=2*count+1.96**2
            q=99+1.96**2
            root=sqrt(b*b-4*q*count*count/99)
            assert isclose(metric['low'],(b-root)/(2*q),abs_tol=1e-12)
            assert isclose(metric['high'],(b+root)/(2*q),abs_tol=1e-12)
        print(name,dict(totals))
    checks=dict(noise=scenarios['noise']['acted']['high']<=.05,
                cost=scenarios['cost']['acted']['high']<=.05,
                recovery=scenarios['strong']['detection']['low']>=.80,
                sustained=scenarios['strong']['sustained']['low']>=.80,
                decay=scenarios['temporary']['recovered_then_cash']['low']>=.80)
    assert checks==a['review']['checks']
    assert a['review']['verdict']==('QUALIFIED FOR REVIEW' if all(checks.values()) else 'RESEARCH FURTHER')
    print('594 markets',checks,a['review']['verdict'])


def check(root,*,include_rates=True):
    synth,calibration=read(root,'calibration')
    s,a=read(root,'matched')
    raw=(root/'SYNTHETIC.csv').read_bytes()
    assert sha256(raw).hexdigest()==s['plan']['source_sha256']
    source=defaultdict(dict)
    for row in csv.DictReader(io.StringIO(raw.decode())):
        source[row['Date']][row['Time']]=row
    assert len(source)==128 and all(len(bars)==32 for bars in source.values())
    dates=[d for d in source if d[:2] in ('05','06')]
    days=[d for d in dates if d not in [min(x for x in dates if x[:2]==m) for m in ('05','06')]]
    assert len(days)==43
    ticks=[int(4*(Decimal(source[d]['08:40']['Close'])-Decimal(source[d]['08:38']['Open']))) for d in days]
    bank={r['case']:r for r in calibration['calibration']}
    assert len(bank)==6 and calibration['review']['verdict']=='INCONCLUSIVE'
    assert all(not bank[name]['acted'] for name in ('noise','weak','cost'))
    assert bank['strong']['captures']==43 and bank['strong']['selected']
    assert bank['strong']['stress']['net']==sum(ticks)*500-43*2500
    assert bank['temporary']['captures']==22 and not bank['temporary']['selected']
    assert bank['temporary']['decisions'][1]['stress']['net']==-21*2500
    assert bank['conditional']['captures']==22
    assert sum(d['off_signal'] for d in bank['conditional']['decisions'])==21
    assert s['engine']==synth['engine']
    o=a['observed']
    assert o['stress']['net']==sum(ticks)*50-43*300
    assert o['base']['net']==sum(ticks)*50-43*200
    for f in o['fits']:
        assert digest({k:v for k,v in f.items() if k not in ('outer','freeze')})==f['freeze']
        assert f['selected']['id']=='explore-impulse-3'
        assert Counter(r['purpose'] for r in f['candidates'])==dict(explore=18,refine=6,challenge=6)
        assert all(not r['eligible'] for r in f['candidates'] if r.get('duplicate_of'))
    assert [r['seed'] for r in a['nulls']]==list(range(1,20))
    for key in ('outer_stress','paired'):
        actual=o['stress']['net']
        values=[r['stress']['net'] if key=='outer_stress' else r['paired_net'] for r in a['nulls']]
        assert (1+sum(x>=actual for x in values))/20==a['comparisons']['matched'][key]['plus_one']==.05
    assert a['review']['verdict']=='INCONCLUSIVE' and not a['review']['release']
    print('Verified two browser archives, 43 trades, 19 matched controls and all three freezes.')
    paired,control=read(root,'paired')
    assert paired['engine']==s['engine'] and paired['night']['qualification']['paired']
    assert sha256((root/'PAIRED-SYNTHETIC.csv').read_bytes()).hexdigest()==paired['plan']['source_sha256']
    methods={'reflection','blocks','timing','direction','exit','matched'}
    assert Counter(r['method'] for r in control['nulls'])=={m:19 for m in methods}
    assert control['review']['verdict']=='REJECT'
    assert control['observed']['cash_months']==2 and control['observed']['stress']['net']==0
    assert all(x['outer_stress']==dict(plus_one=1,observed=0,at_least=19) for x in control['comparisons'].values())
    assert paired['usage']['verified']==20700 and paired['usage']['released']==460
    print('Verified 114 controls across six methods and cash on the sparse paired fixture.')
    if include_rates:
        rates(root,s['engine'],calibration)


if __name__=='__main__':
    check(Path(sys.argv[1]))
