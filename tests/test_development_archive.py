"""AT55. Private ZIP transport uses the published synthetic D44 portal fixture."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from fastapi.testclient import TestClient
import pytest

from alphaquest.app import create_app
from scripts import export_development_handoff as mac
from scripts.receive_development_handoff import receive

FIXTURE = Path(__file__).resolve().parents[1]/'docs/autonomous_research/evidence/D44'
API = '/api/research-sessions'


@pytest.fixture
def package(tmp_path):
    folder = tmp_path/'source'
    mac.export(None, FIXTURE, folder, csv_path=FIXTURE/'SYNTHETIC.csv')
    archive = tmp_path/'transfer.zip'
    checksum = mac.pack(folder, archive)
    assert checksum == sha256(archive.read_bytes()).hexdigest()
    return archive, checksum, tmp_path/'recipient'


def test_reopen(package, monkeypatch):
    archive, checksum, dest = package
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', raising=False)
    result = receive(*package, synthetic=True)
    assert json.loads((dest/'review.json').read_bytes()) == result
    assert result['merged'] is None
    review = result['review']
    assert review['added'] == 30 and review['variations'] == 90
    assert review['source']['bars'] == 11760 and review['source']['sessions'] == 560
    assert not review['execution_authorized'] and not review['model_calls']
    assert (dest/'handoff.zip').read_bytes() == archive.read_bytes()
    for name in mac.RECORDS:
        assert (dest/name).read_bytes() == (FIXTURE/name).read_bytes()
    with pytest.raises(ValueError, match='never reused'):
        receive(*package, synthetic=True)
    with pytest.raises(FileExistsError):
        mac.pack(FIXTURE, archive)
    with TestClient(create_app(dest/'library/datasets.sqlite3')) as client:
        assert not client.get(API+'/settings').json()['enabled']
        assert client.get(API).json()['total'] == 0
        [dataset] = client.get('/api/datasets').json()
        assert dataset['id'] == review['dataset_id'] and dataset['preview'] == []
        assert dataset['disclosure'] == 'metadata_only'
        assert dataset['sha256'] == sha256((FIXTURE/'SYNTHETIC.csv').read_bytes()).hexdigest()
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(dest/'library'))
    with TestClient(create_app(dest/'library/datasets.sqlite3')) as client:
        assert client.get(API+'/inventory').json()['rows'] == []
        payload = dict(dataset_id=dataset['id'], development_only=True,
                       report=(dest/'report.json').read_bytes().decode(),
                       readiness=json.loads((dest/'readiness.json').read_bytes()),
                       inventory=json.loads((dest/'after.json').read_bytes()))
        assert client.post(API+'/inventory/handoff', json=payload).json() == result


def test_reject_before_download(tmp_path, monkeypatch):
    monkeypatch.setattr(mac, 'HTTPConnection', lambda *a, **kw: pytest.fail('Unexpected portal contact'))
    with pytest.raises(ValueError, match='original D31'):
        mac.export(1234, FIXTURE, tmp_path/'wrong', historical=True)
    with pytest.raises(ValueError, match='CSV'):
        mac.export(None, FIXTURE, tmp_path/'wrong', csv_path=FIXTURE/'after.json')
    assert not (tmp_path/'wrong').exists()


def test_checksum(package):
    archive, checksum, dest = package
    with pytest.raises(ValueError, match='SHA-256'):
        receive(archive, '0'*64, dest, synthetic=True)
    assert not dest.exists()


@pytest.mark.parametrize('change', ['../outside', 'duplicate', 'report.json', 'development.csv', 'after.json'])
def test_reject_changed_archive(package, change):
    archive, _, dest = package
    with ZipFile(archive) as original:
        members = {name: original.read(name) for name in original.namelist()}
    with ZipFile(archive, 'w') as changed:
        if change == 'duplicate':
            with pytest.warns(UserWarning, match='Duplicate'):
                changed.writestr('report.json', members['report.json'])
                changed.writestr('report.json', members.pop('report.json'))
        elif change == 'after.json':
            rows = json.loads(members[change])
            rows['rows'].pop()
            members[change] = json.dumps(rows).encode()
        else:
            members[change] = members.get(change, b'') + b' '
        for name, data in members.items():
            changed.writestr(name, data)
    with pytest.raises(ValueError):
        receive(archive, sha256(archive.read_bytes()).hexdigest(), dest, synthetic=True)
    assert not dest.exists() and not (dest.parent/'outside').exists()

def test_d31_assignment_boundaries():
    from datetime import date, timedelta
    # Shape only. The actual 1,659-day membership requires the private inventory digest.
    days = [(date(2017, 6, 1)+timedelta(days=i)).isoformat() for i in range(1658)] + ['2023-10-31']
    scope = dict(label='operator development extract', symbol='NQ', selected_bars=2253136,
                 instrument=dict(point_value='20', tick_size='0.25'), sessions=days, walk_forward='rolling')
    mandate = dict(purpose='D31 · Historical NQ qualification against cash · 65 monthly decisions',
                   controls='matched', null_runs=999)
    session = dict(night=dict(scope=scope, registry=dict(attempts=60)), mandate=mandate, budget=dict(fits=66))
    mac.check_d31(session)
    days[-1] = '2023-11-30'
    with pytest.raises(ValueError, match='original D31'):
        mac.check_d31(session)
