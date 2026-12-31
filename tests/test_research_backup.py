"""AT56. Exercise the regular AQ catalogues, closed capture and cold restore."""
import json
import sqlite3
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest.session_plan import Start
from scripts import research_backup as backup
from scripts.research_inventory import checksum
from test_research_handoff import reference
from test_research_sessions import API, upload, prepare, start
from test_research_program import program, wait
from test_market_research import upload as market_source, mandate


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI', raising=False)
    # Keep the nested normal entry-protection worker below Windows MAX_PATH.
    source = tmp_path.parent/('w'+uuid4().hex[:6])
    root = source/'library'
    root.mkdir(parents=True)
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(root))
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        upload(c)
    return source


def test_portal_roundtrip(workspace, tmp_path, monkeypatch):
    root = workspace/'library'
    vault = tmp_path/'vault'
    notes = workspace/'notes'
    notes.mkdir()
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        with pytest.raises(RuntimeError, match='owned'):
            backup.backup(workspace, vault)
        data = market_source(c)
        fixed = start(c,prepare(c,mandate(data)))
        completed = wait(c,fixed['id'],180)['session']
        assert completed['status']=='complete' and completed['usage']['verified']==12
        result = reference(c,notes)
        s = json.loads(result['report'])['session']
        assert s['records']['assessment']['review']['verdict']=='REJECT'
        m = program(data, discovery='qualified', null_runs=999, controls='all')
        body = prepare(c,m)
        owner = c.app.state.sessions
        with owner.lock:
            cancelled = owner.start(Start(**body))['id']
            owner.stop(cancelled,None)
        assert wait(c,cancelled,20)['session']['status']=='cancelled'
        attempts = c.get(API+'/inventory').json()
        assert len(attempts['rows'])==32
        count = c.get(API).json()['total']
        downloads = {}
        for key in [fixed['id'], s['id'], cancelled]:
            r = c.get(f'{API}/{key}/downloads/zip')
            assert r.status_code == 200 and r.content.startswith(b'PK')
            downloads[key] = r.content
    before = backup.scan(workspace)
    saved = backup.backup(workspace,vault)
    assert backup.scan(workspace)==before
    assert saved['runs']==12 and saved['sessions']==7 and saved['grids']==32
    path = vault/'00000001/workspace.zip'
    assert backup.inspect_archive(path,saved['sha256'])==saved
    target = tmp_path/'other'
    assert backup.inspect_archive(path,saved['sha256'],target)==saved
    assert (target/'notes/report.json').read_bytes()==(notes/'report.json').read_bytes()
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with TestClient(create_app(target/'library/datasets.sqlite3')) as c:
        assert not c.get(API+'/settings').json()['enabled']
        assert c.get(API).json()['total']==count
        for key, original in downloads.items():
            assert c.get(f'{API}/{key}/downloads/zip').content==original
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(target/'library'))
    with TestClient(create_app(target/'library/datasets.sqlite3')) as c:
        assert c.get(API+'/inventory').json()==attempts
        assert c.get(API).json()['total']==count
    (tmp_path/'check.json').write_text(json.dumps(saved,indent=2),encoding='utf8')
    (root/'research_sessions'/s['id']/'analysis.zip').write_bytes(b'broken')
    with pytest.raises(ValueError):
        backup.backup(workspace, vault, saved['sha256'])
    assert checksum(path)==saved['sha256'] and not (vault/'00000002').exists()


def test_generation_and_failure(workspace, tmp_path, monkeypatch):
    vault = tmp_path/'vault'
    saved = backup.backup(workspace,vault)
    pin = saved['sha256']
    first = vault/'00000001/workspace.zip'
    target = tmp_path/'new'
    with pytest.raises(ValueError, match='pinned'):
        backup.inspect_archive(first,'0'*64,target)
    with pytest.raises(ValueError, match='exists'):
        backup.inspect_archive(first,pin,workspace)
    with pytest.raises(ValueError, match='parent'):
        backup.backup(workspace,vault,'0'*64)
    with monkeypatch.context() as patch:
        patch.setattr(backup,'runtime',lambda:dict(engine='changed',lock='changed',python='changed'))
        assert not backup.inspect_archive(first,pin)['runtime_matches']
        with pytest.raises(ValueError, match='Runtime'):
            backup.inspect_archive(first,pin,target)
    with monkeypatch.context() as patch:
        def fail(*args):
            raise OSError('Disk full')
        patch.setattr(backup,'write_archive',fail)
        with pytest.raises(OSError, match='Disk full'):
            backup.backup(workspace,vault,pin)
        assert list(vault.iterdir())==[first.parent]
    new = backup.backup(workspace,vault,pin)
    assert new['generation']==2 and new['parent']==pin
    with pytest.raises(ValueError,match='newer'):
        backup.inspect_archive(first,pin,target)
    assert not target.exists() and checksum(first)==pin
    latest = vault/'00000002/workspace.zip'
    with latest.open('ab') as f:
        f.write(b'x')
    with pytest.raises(ValueError,match='pinned'):
        backup.inspect_archive(latest,new['sha256'],target)
    assert not target.exists()


@pytest.mark.parametrize('problem', ['journal','ambiguous','corrupt','active','missing'])
def test_bad_source(workspace,tmp_path,problem):
    root = workspace/'library'
    vault = tmp_path/'vault'
    if problem=='journal':
        (root/'backtests.sqlite3-wal').touch()
    elif problem=='ambiguous':
        (root/'K').touch()
        (root/'K').touch()
    elif problem=='corrupt':
        with sqlite3.connect(root/'datasets.sqlite3') as db:
            db.execute("UPDATE dataset_chunks SET data=x'00'")
    elif problem=='active':
        with sqlite3.connect(root/'backtests.sqlite3') as db:
            db.execute("INSERT INTO research_sessions(id,status) VALUES('unfinished','running')")
    else:
        (root/'datasets.sqlite3').unlink()
    with pytest.raises((ValueError,sqlite3.Error)):
        backup.backup(workspace,vault)
    assert not list(vault.iterdir())


@pytest.mark.parametrize('name', ['../x','C:/x','library/../x','library/con.txt','library/x:y','notes/.env','library/a\\b'])
def test_paths(name):
    with pytest.raises(ValueError):
        backup.safe(name)

def test_busy_and_changed_source(workspace, tmp_path, monkeypatch):
    from contextlib import closing
    vault = tmp_path/'vault'
    with closing(sqlite3.connect(workspace/'library/backtests.sqlite3')) as db:
        db.execute('BEGIN IMMEDIATE')
        with pytest.raises(sqlite3.OperationalError, match='locked'):
            backup.backup(workspace,vault)
    original = backup.write_archive
    def change(*args):
        original(*args)
        (workspace/'library/late-artifact.txt').write_text('late writer')
    monkeypatch.setattr(backup,'write_archive',change)
    with pytest.raises(ValueError, match='changed during backup'):
        backup.backup(workspace,vault)
    assert not list(vault.iterdir())


def test_clock_and_wrong_lineage(workspace, tmp_path, monkeypatch):
    from datetime import datetime, timezone
    vault = tmp_path/'vault'
    saved = backup.backup(workspace,vault)
    path = vault/'00000001/workspace.zip'
    class Earlier(datetime):
        @classmethod
        def now(cls, tz):
            return datetime(2001,1,1,tzinfo=timezone.utc)
    with monkeypatch.context() as patch:
        patch.setattr(backup,'datetime',Earlier)
        with pytest.raises(ValueError,match='Clock'):
            backup.inspect_archive(path,saved['sha256'],tmp_path/'recovered')
        with pytest.raises(ValueError,match='Clock'):
            backup.backup(workspace,vault,saved['sha256'])
    with sqlite3.connect(workspace/'library/prop_analyses/catalog.sqlite3') as db:
        db.execute("UPDATE research_access_meta SET payload='{}' WHERE key='scope'")
    with pytest.raises(ValueError,match='Different library'):
        backup.backup(workspace,vault,saved['sha256'])
    assert list(vault.iterdir())==[path.parent]


def test_transfer_memory(tmp_path):
    from test_development_archive import FIXTURE
    from scripts import export_development_handoff as mac
    from scripts.receive_development_handoff import receive
    folder = tmp_path/'export'
    mac.export(None, FIXTURE, folder, csv_path=FIXTURE/'SYNTHETIC.csv')
    package = tmp_path/'transfer.zip'
    source = tmp_path/'source'
    receive(package,mac.pack(folder,package),source,synthetic=True)
    vault = tmp_path/'vault'
    saved = backup.backup(source,vault)
    assert saved['reviewed']==30 and saved['imported']==saved['grids']==saved['sessions']==0
    backup.inspect_archive(vault/'00000001/workspace.zip',saved['sha256'],tmp_path/'recovered')
    assert (tmp_path/'recovered/handoff.zip').read_bytes()==package.read_bytes()
    (source/'after.json').write_bytes(b'{}')
    with pytest.raises(ValueError,match='Handoff record changed'):
        backup.backup(source,vault,saved['sha256'])
