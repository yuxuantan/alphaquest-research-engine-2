"""Artificial opposing daily losses for an M14 allocation rehearsal. No external inputs."""
from datetime import date,datetime,timedelta
import json
import os
from pathlib import Path
import sys

from fastapi.testclient import TestClient
from alphaquest.app import create_app
from alphaquest.session_calendar import load_calendar
from test_research_program import program,API,prepare,start,wait


def fixture(first=date(2023,1,1),last=date(2023,6,30)):
    calendar=load_calendar(symbol='NQ')
    rows=['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol']
    day=first
    count=0
    while day<=last:
        close=calendar.plan(day).close
        if close:
            count+=1
            base=datetime.combine(day,datetime.min.time())
            # The evening observation resets the registered VWAP day counter.
            for minute in [-59,*range(271,close.hour*60+close.minute+1)]:
                price=10000 if minute<520 else 10100
                if minute==541:
                    price=10144
                elif 542<=minute<550:
                    price=10060
                elif 550<=minute<552:
                    price=10105
                elif minute>=552:
                    # One loss on the reclaim, then one on momentum, then both win.
                    price=(10050 if count%3==1 else 10155) if minute<560 else (10080 if count%3==2 else 10155)
                stamp=base+timedelta(minutes=minute)
                rows.append(f'{stamp:%m/%d/%Y,%H:%M},{price},{price+1},{price-1},{price},100,50,50')
        day+=timedelta(days=1)
    return ('\n'.join(rows)+'\n').encode()


def main(root,cap=1500):
    assert cap in (1000,1500)
    root.mkdir(exist_ok=False)
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(root)
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        raw=fixture()
        r=c.post('/api/datasets',params=dict(name='SYNTHETIC opposing losses',filename='control.csv',
            symbol='NQ',source_timezone='America/Chicago',tick_size='0.25',point_value='20',disclosure='metadata_only'),
            content=raw)
        assert r.status_code==201,r.text[:300]
        # The first session has only a reclaim. Its loss and the next day's
        # 3:1 loss fit $1,500. Four momentum contracts lose $1,700 in a day.
        m=program(r.json(),rounds=1,drawdown_limit_usd=cap,purpose='SYNTHETIC allocation control')
        sid=start(c,prepare(c,m))['id']
        s=wait(c,sid,1200)['session']
        print(s['status'],s['usage'])
        archive=c.get(API+'/'+sid+'/downloads/zip')
        assert archive.status_code==200
        (root/'morning.zip').write_bytes(archive.content)
        assert s['status']=='complete',s['records']
        result=s['records']['assessment']
        print([(x['id'],x['early']) for x in result['ranking']])
        print([(f['plan']['selected'],len(f['plan']['candidates']),f['outcomes']['selected']) for f in result['folds']])
        for f in result['folds']:
            assert len(f['plan']['candidates'])==6
            assert f['plan']['single']=={}
            expected={'R1-momentum_2':3,'R1-reclaim_2':1} if cap==1500 else {}
            assert f['plan']['selected']==expected
        health=c.get(API+'/'+sid+'/readiness').json()
        assert health['operational']
        (root/'readiness.json').write_text(json.dumps(health,indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),int(sys.argv[2]) if len(sys.argv)>2 else 1500)
