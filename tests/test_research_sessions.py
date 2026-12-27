"""M1 contract tests using the public portal and ordinary reports."""
from hashlib import sha256
import json
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from alphaquest.app import create_app
from session_fixtures import grid_request, reference, upload, wait_for

API = '/api/research-sessions'
REFERENCE = [
    (30, '-30.00', 'ff11fd78cd84c852259c4ed1062a5e878e11825bc050902324966569f0cbf1c9'),
    (24, '120.00', 'd1e476ebe43980528bc8e4ecca3ba8847a68f45f754a6b449bbdcb3df827d0a6'),
    (20, '20.00', '6397da2b10d6207657637c497fea5311fad5b08705ecf6a81501959d39008a4c'),
    (24, '72.00', '643a4de529c8ef41734155d42d48e437382b9b738b35547fe5799241efbd7afc'),
    (20, '-20.00', '468f0fd8109e33ef68b0cf05ec0fcd328da67ab659c4dafa20a29462881629ec'),
    (18, '54.00', 'd67af39b7ae453b1b1634c617a4b550c7ebad53c983c3d3ac4176dc11e8f2811')]


def mandate(dataset, workers=1):
    return dict(version='fixed-is-v1', purpose='Synthetic six-trial control', grid=grid_request(dataset, workers),
                executions=6, duration_seconds=180, reserve_seconds=15, worker_memory_mib=1024, storage_mib=64)


def prepare(client, plan):
    response = client.post(API+'/preview', json=plan)
    assert response.status_code == 200, response.text
    preview = response.json()
    return dict(request_id=str(uuid4()), preview_sha256=preview['preview_sha256'],
                mandate=plan, confirmed_executions=preview['budget']['executions'])


def start(client, body):
    response = client.post(API, json=body)
    assert response.status_code == 202, response.text
    return response.json()


@pytest.fixture
def portal(tmp_path, monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(tmp_path))
    with TestClient(create_app(tmp_path/'datasets.sqlite3')) as client:
        yield client, upload(client)


def results(client, job_id):
    items = client.get('/api/optimizations/'+job_id+'/results').json()['items']
    return [(x['parameters'], x['metrics'], sha256((client.app.state.runs.root/x['run_id']/'trades.csv').read_bytes()).hexdigest())
            for x in items]


def test_six_trials(portal):
    client, dataset = portal
    plan = mandate(dataset)
    assert client.get(API+'/settings').json()['datasets']
    manual = reference(client, plan['grid'])
    expected = results(client, manual['id'])
    assert [(m['trades_taken'], str(m['total_net_pnl']), h) for _,m,h in expected] == REFERENCE
    body = prepare(client, plan)
    session = start(client, body)
    assert start(client, body)['id'] == session['id']
    path = API+'/'+session['id']
    final = wait_for(client, path)
    assert final['status'] == 'complete', (final.get('reason'), final.get('report_error'))
    assert results(client, session['job_id']) == expected
    report = client.get(path+'/report')
    assert report.status_code == 200, report.text
    assert len(report.json()['trials']) == 6
