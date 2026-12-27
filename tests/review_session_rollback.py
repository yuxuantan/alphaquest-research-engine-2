"""Read-only compatibility probe for an archived checkout and disposable data."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from alphaquest.app import create_app
from session_fixtures import wait_for
from test_research_sessions import API, mandate, prepare, start


def old(root, mode):
    source = Path(sys.argv[1]).resolve()
    env = dict(os.environ)
    env.pop('ALPHAQUEST_RESEARCH_SESSION_ROOT',None)
    env['PYTHONPATH'] = os.pathsep.join([str(source),str(Path(__file__).resolve().parent),*sys.path])
    script = """
from pathlib import Path
from fastapi.testclient import TestClient
from alphaquest.app import create_app
from session_fixtures import *
import json,sys,alphaquest.app
assert Path(alphaquest.app.__file__).resolve().parent.parent==Path.cwd()
with TestClient(create_app(Path(sys.argv[1])/'datasets.sqlite3')) as c:
    if sys.argv[2]=='seed':
        dataset=upload(c)
        manual=reference(c,grid_request(dataset))
    runs=c.app.state.runs
    with runs.connect() as db:
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        ids=[r[0] for r in db.execute('SELECT id FROM optimizations')]
    hashes={}
    for job in ids:
        trials=c.get('/api/optimizations/'+job+'/results').json()['items']
        assert len(trials)==6
        hashes[job]=[sha256((runs.root/x['run_id']/'trades.csv').read_bytes()).hexdigest() for x in trials]
    print(json.dumps(hashes))
"""
    return json.loads(subprocess.check_output([sys.executable,'-c',script,str(root),mode],cwd=source,env=env))


def main():
    with TemporaryDirectory() as directory:
        base = Path(directory)
        original = base/'original'
        before = old(original,'seed')
        upgraded = base/'upgrade'
        shutil.copytree(original,upgraded)
        for file in original.rglob('*'):
            if file.is_file():
                assert file.read_bytes() == (upgraded/file.relative_to(original)).read_bytes()
        os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(upgraded)
        with TestClient(create_app(upgraded/'datasets.sqlite3')) as client:
            dataset=client.app.state.store.list()[0]
            session=start(client,prepare(client,mandate(dataset)))
            final=wait_for(client,API+'/'+session['id'])
            assert final['status']=='complete'
        rollback=base/'rollback'
        shutil.copytree(upgraded,rollback)
        after=old(rollback,'read')
        assert len(after)==2 and all(after[k]==v for k,v in before.items())
        assert after[session['job_id']]==next(iter(before.values()))
        del os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']
        with TestClient(create_app(rollback/'datasets.sqlite3')) as client:
            assert client.get(API+'/'+session['id']+'/report').is_success
        print(json.dumps(dict(backup_verified=True,old_reader_integrity='ok',original=before,after=after,
                              session=session['id'],checks=final['checks'],disabled_reader_verified=True),indent=2))


if __name__=='__main__':
    main()
