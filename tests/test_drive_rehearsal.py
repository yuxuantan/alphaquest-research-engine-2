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


def test_h1_digest_and_exact_grid_binding(tmp_path):
    from hashlib import sha256
    from scripts.aq_drive import reconcile
    header = b'Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol\r\n'
    bar = b',100,101,99,100,1,0,1\r\n'
    # Synthetic bytes for selection and digest tests only. No research runs.
    inside = (b'01/01/2023,18:00'+bar)*176549 + b'06/30/2023,17:59'+bar
    path = tmp_path/'data.csv'
    path.write_bytes(header+b'01/01/2023,17:59'+bar+inside+b'06/30/2023,18:00'+bar+b'01/02/2024,18:00'+bar)
    expected = dict(sha256=sha256(header+inside).hexdigest(),bars=176550)
    assert reconcile.h1_digest(path)==expected
    scope = dict(sha256='full',timezone='America/New_York')
    rows = [dict(source='full')]*712 + [
        dict(source=expected['sha256'],session=str(i//2),seal='seal'+str(i//2),
             first='2023-01-03',last='2023-06-30',symbol='NQ') for i in range(8)]
    earlier = reconcile.earlier_source(path,scope,rows)
    assert earlier['source']==expected and len(earlier['seals'])==4
    rows[-1]['source']='foreign'
    with pytest.raises(Blocked,match='extract'):
        reconcile.earlier_source(path,scope,rows)


def test_two_source_review_refuses_unrelated_history():
    from scripts.aq_drive import reconcile
    prior = dict(sha256='extract',bars=176550)
    ref = dict(dataset='original',source='full',session='D31',report='main',attempts={},
               earlier=dict(source=prior,seals={'M9':'previous'}))
    full = dict(sha256='full',bars=2281650)
    def session(seal):
        return dict(status='complete',usage={},checks={'report.json':seal})
    inv = dict(sources=dict(original=full,first=prior),sessions=dict(D31=session('main'),M9=session('previous')),
               reports={},access_events=1,attempts={})
    assert reconcile.compare(inv,ref)['sources']==2
    for sources,reason in [(dict(original=full,extra=prior,first=prior),'additional'),
                           (dict(original=full,first=dict(prior,sha256='other')),'additional'),
                           (dict(reassigned=full),'ID missing'),(dict(original=prior),'checksum')]:
        with pytest.raises(Blocked,match=reason):
            reconcile.compare(dict(inv,sources=sources),ref)
    inv['sessions']['M9']=session('changed')
    with pytest.raises(Blocked,match='report'):
        reconcile.compare(inv,ref)

def test_reviewed_backup_and_passive_pairing(tmp_path,monkeypatch):
    import json
    from scripts.aq_drive import activate_d31 as activation, reconcile
    from scripts.aq_drive.rehearsal import generate
    from scripts.aq_drive.workspace import save, profile

    monkeypatch.setattr('scripts.aq_drive.workspace.REPO',tmp_path/'unrelated')
    monkeypatch.setenv('ALPHAQUEST_PROP_BACKEND','python')
    work = tmp_path/'mac'/'D49'
    kit = tmp_path/'kit'
    kit.mkdir()
    generate(tmp_path)
    original = tmp_path/'synthetic'/'library'
    work.mkdir(parents=True)
    stage = work/'staged'
    reconcile.backup.capture(original,stage,reconcile.backup.scan_library(original),library_only=True)
    inv = reconcile.inventory(stage)
    decision = dict(candidate='Mac development copy',history=reconcile.digest(inv),
                    original=reconcile.digest(reconcile.backup.scan_library(original)),
                    staged=reconcile.digest(reconcile.backup.scan(stage)))
    receipt = dict(history=decision['history'])
    save(work/'d31-review.json',dict(library=str(original),receipt=receipt))
    save(kit/'decision.json',decision)
    a = FakeDrive()
    b = FakeDrive(a)
    ticket = activation.request(b,dict(receipt=receipt,decision=decision,account=activation.digest(a.account)))
    with pytest.raises(Blocked,match='account'):
        activation.publish(work,kit,a,dict(ticket,account='other'))
    (stage/'notes').mkdir()
    with pytest.raises(Blocked,match='History changed'):
        activation.publish(work,kit,a,ticket)
    (stage/'notes').rmdir()
    assert not a.files
    a.lose = 'archive'
    with pytest.raises(OSError,match='lost response'):
        activation.publish(work,kit,a,ticket)
    assert not (kit/'pairing.enc').exists()
    pin = activation.publish(work,kit,a,ticket)
    assert pin==activation.publish(work,kit,a,ticket)
    response = (kit/'pairing.enc').read_bytes()
    ws = profile(work.parent/'NQ-Drive',a)
    assert ws.pairing().encode() not in response and ws.chain.key.hex() not in json.dumps(ws.state)
    target = tmp_path/'win'
    with activation.dependencies():
        from nacl.exceptions import CryptoError
    with pytest.raises(CryptoError):
        activation.restore(target,b,ticket,response[:-1])
    assert not target.exists()
    restored = activation.restore(target,b,ticket,response)
    assert restored['history']==decision['history'] and restored['grids']==30 and restored['unclaimed']
    assert activation.restore(target,b,ticket,response)==restored
    assert len(a.files)==4 and profile(target,b).state['active'] is None
