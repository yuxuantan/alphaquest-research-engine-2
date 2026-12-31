"""AT54. Use actual sealed synthetic qualification artifacts from a different library."""
from copy import deepcopy
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest.optimization_cache import digest
from test_multi_year_research import API, source, window, prepare, program
from test_research_program import start, wait

PATH = API + '/inventory/handoff'


def reference(client, folder):
    d = source(client)
    mandate = program(d, discovery='qualified', first_month='2023-07', training_end_month='2023-10',
                      last_month='2023-12', controls='matched', null_runs=19)
    body = prepare(client, mandate)
    assert body['confirmed_executions'] == 3680
    sid = start(client, body)['id']
    report = wait(client, sid, 120)
    assert report['session']['status'] == 'complete', str(report['session'].get('reason'))
    path = API+'/'+sid
    files = dict(report=client.get(path+'/downloads/json').content,
                 readiness=client.get(path+'/readiness').content, inventory=client.get(API+'/inventory').content)
    for name, data in files.items():
        (folder/(name+'.json')).write_bytes(data)
    return dict(report=files['report'].decode(), readiness=json.loads(files['readiness']),
                inventory=json.loads(files['inventory']), development_only=True)


@pytest.fixture(scope='module')
def previous(tmp_path_factory):
    root = tmp_path_factory.mktemp('original')
    with pytest.MonkeyPatch.context() as m:
        m.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(root))
        with TestClient(create_app(root/'datasets.sqlite3')) as c:
            return reference(c, root)


@pytest.fixture
def target(previous, tmp_path, monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(tmp_path))
    with TestClient(create_app(tmp_path/'datasets.sqlite3')) as c:
        d = source(c)
        yield c, d, dict(deepcopy(previous), dataset_id=d['id'])


def test_review_merge_and_idempotency(target):
    c,d,data = target
    pilot = dict(window(d), discovery='qualified', rounds=2, controls='all', null_runs=999)
    stale = prepare(c, pilot)
    res = c.post(PATH, json=data)
    assert res.status_code == 200, res.text[:300]
    receipt = res.json()
    facts = receipt['review']
    assert digest(facts) == receipt['review_sha256']
    assert facts['source']['local_inventory_sha256'] != facts['source']['original_inventory_sha256']
    assert facts['source']['bars'] == d['row_count']
    assert facts['proposal']['first_month'] == '2022-01'
    assert facts['added'] == facts['reference_grids'] == facts['total'] == 30
    assert not facts['execution_authorized'] and not facts['model_calls']
    assert c.get(API+'/inventory').json()['rows'] == []
    assert c.post(PATH,json=dict(data, merge_review_sha256='0'*64)).status_code == 409
    merge = dict(data,merge_review_sha256=receipt['review_sha256'])
    assert c.post(PATH,json=merge).json()['merged'] == dict(added=30,total=30)
    assert c.post(PATH,json=merge).status_code == 409
    assert c.post(PATH,json=data).json()['review']['added'] == 0
    assert c.post(API,json=stale).status_code == 409
    plan = c.post(API+'/preview',json=pilot).json()
    assert plan['night']['qualification']['history'] == dict(previous=90, fits=13, trials=480)
    assert plan['budget']['executions'] == 4819980
    assert c.get(API).json()['total'] == 0


@pytest.mark.parametrize('issue',['checksum','outcome','path','seal','duplicate','missing','report',
                                  'unverified','foreign','history','wrong_file','consent'])
def test_refuse(target, issue):
    c,d,data = target
    inv = data['inventory']
    row = inv['rows'][0]
    if issue=='checksum':
        inv['sha256']='0'*64
    elif issue=='report':
        data['report'] += ' '
    elif issue=='unverified':
        data['readiness']['operational']=False
    elif issue=='foreign':
        data['readiness']['session']=uuid4().hex
    elif issue=='wrong_file':
        data['dataset_id']=source(c,omit='2022-04')['id']
    elif issue=='consent':
        data['development_only']=False
    else:
        if issue=='history':
            inv['rows'].append(dict(row, session=uuid4().hex))
        if issue=='outcome':
            row['outcome']='incomplete'
        if issue=='seal':
            row['seal']='0'*64
        if issue=='path':
            row['paths'][1]='0'*64
        if issue=='duplicate':
            inv['rows'][1]=row
        if issue=='missing':
            inv['rows'].pop()
        inv['sha256']=digest(inv['rows'])
    assert c.post(PATH,json=data).status_code==409
    assert c.get(API+'/inventory').json()['rows']==[]
    assert not c.get(API).json()['total']
