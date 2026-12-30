"""Independent AT32–34 arithmetic from public downloads, without importing AlphaQuest."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import sys


def checksum(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def check(folder):
    with ZipFile(folder/'program.zip') as z:
        report=json.loads(z.read('report.json'))
        assert report['files']['trials.csv']['sha256']==sha256(z.read('trials.csv')).hexdigest()
    s=report['session']
    preview=json.loads((folder/'preview.json').read_text())
    assert s['preview_sha256']==preview['preview_sha256']
    assert sha256((folder/'SYNTHETIC.csv').read_bytes()).hexdigest()==s['night']['scope']['sha256']
    a=s['records']['assessment']
    actual=a['observed']
    assert [r['seed'] for r in a['nulls']]==list(range(1,20))
    assert len(actual['fits'])==3
    # Fixture morning buys at 103 and exits at 109, MNQ $2/point, $1 round trip.
    base,stress=[int(100*(6*2-2*.25*2*slip-1)) for slip in (1,2)]
    for f,n in zip(actual['fits'],[22,21,None]):
        assert f['freeze']==checksum({k:v for k,v in f.items() if k not in ('freeze','outer')})
        assert f['last'][:7]<f['validation_month']
        assert len(f['candidates'])==12 and f['selected']['id']=='1-breakout-3'
        if n:
            out=f['outer']
            assert f['validation_month']<out['month'] and out['embargo']<min(out['days'])
            assert out['daily_base']==[base]*n and out['daily_stress']==[stress]*n
    assert actual['stress']['net']==43*stress and actual['base']['net']==43*base
    work=0
    for row in [actual,*a['nulls']]:
        assert len(row['trace'])==3
        assert all(len(t['designs'])==4 for t in row['trace'])
        assert row['executions']==3*12*2+2*(2-row['cash_months'])
        work+=row['executions']
    assert work==s['usage']['verified'] and work+s['usage']['released']==20*76
    assert len({tuple(x['trace'][0]['designs']) for x in a['nulls']})>1
    for label,metric in [('outer_stress',lambda r:r['stress']['net']),('best_validation',lambda r:r['best']),
                         ('passing',lambda r:r['passing'])]:
        count=sum(metric(x)>=metric(actual) for x in a['nulls'])
        assert a['comparison'][label]['plus_one']==(1+count)/20
    inv=json.loads((folder/'inventory.json').read_text())
    assert inv['sha256']==checksum(inv['rows']) and len(inv['rows'])==12
    assert {r['source'] for r in inv['rows']}=={s['night']['scope']['sha256']}
    final=json.loads((folder/'final.json').read_text())
    assert final['freeze']==actual['fits'][-1]['freeze'] and final['session']==s['id']
    assert final['days'][0]>s['night']['scope']['sessions'][-1]
    assert final['stress']['net']==84*stress and final['base']['net']==84*base
    return dict(session=s['id'],work=work,outer_stress_cents=43*stress,final_stress_cents=84*stress,
                controls_with_passing_variations=sum(r['passing']>0 for r in a['nulls']))


if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1])),indent=2))
