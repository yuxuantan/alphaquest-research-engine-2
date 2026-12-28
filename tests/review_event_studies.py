"""Offline D17 capacity and compatibility audit. Run with a fresh output path."""
from datetime import datetime
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread, Event
import time

from fastapi.testclient import TestClient

from alphaquest.app import create_app
from discovery_fixture import upload as opening
from event_study_fixtures import upload
from review_discovery import archives
from review_research_sessions import sample
from session_fixtures import wait_for
from test_discovery_sessions import plan
from test_event_study import mandate
from test_research_sessions import API, prepare, start


def observe(c, m, mode, *, expected_runs=1):
    owner = c.app.state.sessions
    root = owner.root.parent
    body = prepare(c,m)
    peaks = dict(tree_rss=0, largest_child_rss=0)
    stop = Event()
    meter = Thread(target=sample,args=(stop,peaks))
    before = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
    meter.start()
    try:
        began = time.monotonic()
        sid = start(c,body)['id']
        path = API+'/'+sid
        if mode=='stop':
            while time.monotonic()-began < 10:
                s = c.get(path).json()
                if s['dispatches']:
                    assert c.post(path+'/stop',json={'revision':s['revision']}).is_success
                    break
                time.sleep(.01)
        s = wait_for(c,path)
        elapsed = time.monotonic()-began
        assert s['status']==('cancelled' if mode=='stop' else 'complete'),s
        assert c.get(path+'/report').is_success
    finally:
        stop.set()
        meter.join()
    after = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
    queue = datetime.fromisoformat(s['started_at_utc'])-datetime.fromisoformat(s['created_at_utc'])
    assert s['usage']['verified']==(0 if mode=='stop' else 2 if mode=='grid' else expected_runs)
    return dict(mode=mode, seconds=round(elapsed,4),queue_seconds=queue.total_seconds(),
                engine=s['engine'],session=sid,root_growth=after-before,
                report_bytes=sum(p.stat().st_size for p in (owner.root/sid).iterdir()),
                **peaks,**s['usage'])


def main():
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    results=dict(archives=archives(),measurements=[])
    for n in range(3):
        with TemporaryDirectory() as tmp:
            os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=tmp
            with TestClient(create_app(Path(tmp)/'datasets.sqlite3')) as c:
                data=upload(c,'positive')
                base=opening(c)
                for mode,m in [('cold',mandate(data)),('warm',mandate(data,commission='0.75')),
                               ('stop',mandate(data,slippage_ticks=1)),('grid',plan(c,base)),
                               ('opening',mandate(base,trigger='below_vwap'))]:
                    row=observe(c,m,mode)
                    print(n,mode,row['seconds'],flush=True)
                    results['measurements'].append(row)
    with Path(sys.argv[1]).open('x',encoding='utf-8') as out:
        json.dump(results,out,indent=2)


if __name__=='__main__':
    main()
