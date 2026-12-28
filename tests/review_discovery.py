"""Offline AT07 audit. No CLI, model requests or web services. Run with fresh output path."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from threading import Thread, Event
from zipfile import ZipFile

from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest.discovery_memory import FAMILY, LINEAGE
from alphaquest.discovery_planner import replay
from alphaquest.optimization_cache import digest
from alphaquest.planner_contract import replay as legacy_replay
from discovery_fixture import upload
from review_research_sessions import sample
from test_discovery_sessions import plan, run
from test_research_sessions import API

EVIDENCE = Path(__file__).resolve().parents[1]/'docs/autonomous_research/evidence'


def archives():
    outcomes = {}
    for mode in ['signed-in','scripted']:
        base = EVIDENCE/'M3'/mode
        for n, row in enumerate(json.loads((base/'trace.json').read_bytes()),1):
            path = base/f'session-{n}.zip'
            assert sha256(path.read_bytes()).hexdigest()==row['checks']['analysis.zip']
            with ZipFile(path) as archive:
                raw = archive.read('report.json')
                assert sha256(raw).hexdigest()==row['checks']['report.json']
                report = json.loads(raw)
                for file, seal in report['files'].items():
                    assert sha256(archive.read(file)).hexdigest()==seal['sha256']
                assert archive.read('hypotheses.csv')==(base/f'hypotheses-{n}.csv').read_bytes()
            result = replay(report)
            assert result==row['replay'] and result['provider_calls']==0
            if mode=='signed-in':
                call, = report['session']['exchanges']
                assert digest(json.loads((base/f'request-{n}.json').read_bytes()))==call['request_sha256']
            outcomes[mode+str(n)] = report['funnel']
    for file in (EVIDENCE/'M2.1/signed-in').glob('*.zip'):
        with ZipFile(file) as archive:
            result = legacy_replay(json.loads(archive.read('report.json')))
            assert result['provider_calls']==0 and len(result['decisions'])==2
            outcomes[file.name] = [r['decision']['option'] for r in result['decisions']]
    return outcomes


def portal(root):
    os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT'] = str(root)
    return TestClient(create_app(root/'datasets.sqlite3'))


def projection(root, dataset, protected):
    with portal(root) as client:
        if protected:
            # Fixture-only inaccessible prior. The missing archive must never be opened.
            with client.app.state.runs.connect() as db:
                db.execute('INSERT INTO research_sessions VALUES (?,?,NULL,?,?,?)',
                           ('private','withheld','0','complete',json.dumps(dict(
                               checks={},finding='PROTECTED_SENTINEL',result='rejected'))))
                db.execute('INSERT INTO discovery_revisions VALUES (?,?,?,?,?)',
                           ('private','final',LINEAGE,FAMILY,'inaccessible'))
        m = plan(client,dataset,second=True)
        before = client.post(API+'/preview',json=m).json()
        final = run(client,m)
        exchange, = final['exchanges']
        # Only fresh opaque launch aliases differ across clones.
        context = dict(exchange['context'],scope='fixed')
        decision = dict(exchange['proposal'],scope='fixed')
        ranking = [{k:r[k] for k in ('rank','assessment_id','action','priority','result')}
                   for r in final['decisions']]
        projection = dict(preview=before['preview_sha256'],context=context,proposal=decision,
                          ranking=ranking,prior=final['discovery']['history']['revisions'],
                          quota=final['discovery']['quota'],verified=final['usage']['verified'])
        assert 'PROTECTED_SENTINEL' not in json.dumps(final)
        return projection


def check():
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    checks = archives()
    with TemporaryDirectory() as temp:
        base = Path(temp)/'base'
        with portal(base) as client:
            dataset = upload(client)
            peaks = dict(tree_rss=0,largest_child_rss=0)
            stop = Event()
            thread = Thread(target=sample, args=(stop,peaks))
            thread.start()
            try:
                first = run(client,plan(client,dataset))
            finally:
                stop.set()
                thread.join()
            peaks.update(engine=first['engine'],usage=first['usage'])
        copies = [Path(temp)/s for s in ('clean','restricted')]
        for copy in copies:
            shutil.copytree(base,copy)
            assert all(p.read_bytes()==(copy/p.relative_to(base)).read_bytes()
                       for p in base.rglob('*') if p.is_file())
        a,b = [projection(root,dataset,flag) for root,flag in zip(copies,[False,True])]
        assert a==b and a['prior']==1 and a['verified']==0
        os.environ.pop('ALPHAQUEST_RESEARCH_SESSION_ROOT')
        with TestClient(create_app(base/'datasets.sqlite3')) as client:
            assert not client.get(API+'/settings').json()['enabled']
            assert client.get(API+'/'+first['id']+'/report').is_success
            assert client.post(API+'/'+first['id']+'/replay').json()['provider_calls']==0
            with client.app.state.runs.connect() as db:
                assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
        return dict(archives=checks, offline_capacity=peaks, copies_verified=True,
                    disabled_reader=True, projection=a, clean_digest=digest(a), restricted_digest=digest(b))


if __name__=='__main__':
    with Path(sys.argv[1]).open('x',encoding='utf-8') as output:
        json.dump(check(),output,indent=2)
