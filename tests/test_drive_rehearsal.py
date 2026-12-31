"""AT58 uses only generated fixtures, an isolated credential store and simulated Drive."""
import sys
import pytest

from scripts.aq_drive import Blocked
from scripts.aq_drive.rehearsal import prepare_drive, invitation, return_trip, finish
from test_drive_sync import FakeDrive


def test_return_with_evidence(tmp_path,monkeypatch):
    monkeypatch.setattr('scripts.aq_drive.workspace.REPO',tmp_path/'unrelated')
    monkeypatch.setenv('ALPHAQUEST_PROP_BACKEND','python')
    a = FakeDrive()
    b = FakeDrive(a)
    base = tmp_path/'s'
    expected = prepare_drive(base,a)
    assert expected['verdict']=='REJECT' and expected['grids']==30
    ticket = invitation(base,a)
    with pytest.raises(Blocked,match='Waiting'):
        finish(base,a,{})
    result = return_trip(tmp_path/'r',b,ticket,sys.platform)
    assert result['generation']==2 and result['recovered']
    with pytest.raises(Blocked,match='receipt'):
        finish(base,a,dict(result,recovered=False),sys.platform)
    with pytest.raises(Blocked,match='platform'):
        finish(base,a,dict(result,platform='unverified'),'unverified')
    actual = finish(base,a,result,sys.platform)
    assert actual['proof']==expected and actual['independent_restore']
    count = len(a.files)
    assert finish(base,a,result,sys.platform)['generations']==3
    assert len(a.files)==count


def test_offline_comparison(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from alphaquest.app import create_app
    from scripts.aq_drive import reconcile
    from scripts import export_development_handoff as export
    from scripts.receive_development_handoff import receive
    from scripts.research_inventory import inventory
    from test_research_handoff import reference
    import json

    original = tmp_path/'mac'/'isolated'
    original.mkdir(parents=True)
    (original.parent/'outside.txt').write_text('unrelated')
    records = tmp_path/'records'
    records.mkdir()
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(original))
    with TestClient(create_app(original/'datasets.sqlite3')) as client:
        body = reference(client,records)
        dataset = client.get('/api/datasets').json()[0]['id']
        (records/'development.csv').write_bytes(client.get('/api/datasets/'+dataset+'/csv').content)
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    (records/'after.json').write_text(json.dumps(body['inventory']))
    archive = tmp_path/'transfer.zip'
    pin = export.pack(records,archive)
    dest = tmp_path/'recipient'
    receive(archive,pin,dest,synthetic=True)
    before = reconcile.backup.scan_library(original)
    vps = reconcile.windows(dest,synthetic=True)
    from scripts.aq_drive import find_d31
    from shutil import copytree
    kit = tmp_path/'kit'
    work = tmp_path/'work'
    kit.mkdir()
    work.mkdir()
    duplicate = copytree(original, tmp_path/'duplicate')
    ref = reconcile.reference(archive,synthetic=True)
    with pytest.raises(Blocked,match='Multiple'):
        find_d31.discover(tmp_path,work,kit,ref)
    (duplicate/'research_sessions'/ref['session']/'report.json').write_bytes(b'changed')
    with pytest.raises(Blocked,match='No exact'):
        find_d31.discover(tmp_path,work,kit,ref,duplicate)
    find_d31.run(tmp_path,work,kit,archive,synthetic=True)
    receipt = (kit/'history.json').read_bytes()
    assert str(original) == json.loads((work/'d31-review.json').read_bytes())['library']
    assert b'isolated' not in receipt and b'library' not in receipt
    assert reconcile.review(vps,json.loads(receipt))['reviewed']==30
    assert find_d31.discover(tmp_path,work,kit,ref)==original
    find_d31.run(tmp_path,work,kit,archive,synthetic=True)
    assert receipt==(kit/'history.json').read_bytes()
    stage = tmp_path/'staged'
    mac = reconcile.stage(original,archive,stage,synthetic=True)
    assert before==reconcile.backup.scan_library(original)
    assert not (stage/'outside.txt').exists()
    decision = reconcile.review(vps,mac)
    assert decision['reviewed']==30
    reconcile.recheck(original,stage,decision)
    (stage/'notes').mkdir()
    with pytest.raises(Blocked,match='History changed'):
        reconcile.recheck(original,stage,decision)
    assert mac['access_events']>0 and mac['sessions']==1
    with pytest.raises(Blocked,match='Additional'):
        reconcile.review(vps,dict(mac,additional_grids=1))
    with pytest.raises(Blocked,match='reconcile'):
        reconcile.review(vps,dict(mac,reference='changed'))
    with pytest.raises(Blocked,match='separate'):
        reconcile.stage(original,archive,original/'nested',synthetic=True)
    inv = inventory(stage)
    inv['attempts'].popitem()
    with pytest.raises(Blocked,match='grid'):
        reconcile.compare(inv,reconcile.reference(archive,synthetic=True))
    (dest/'notes').mkdir()
    with pytest.raises(Blocked,match='Independent'):
        reconcile.windows(dest,synthetic=True)
