"""A portable branch must retain its working file bytes even with mixed line endings."""
import json
import pytest
from scripts import research_code_backup as code


def test_portable_code(tmp_path,monkeypatch):
    source, folder, target = (tmp_path/name for name in ('repo','code','recovered'))
    source.mkdir()
    monkeypatch.setattr(code,'ROOT',source)
    code.git(source,'init','--quiet','-b','test')
    code.git(source,'config','core.autocrlf','true')
    (source/'alphaquest').mkdir()
    (source/'alphaquest/example.py').write_bytes(b'pass\n')
    (source/'requirements.lock').write_bytes(b'# synthetic\r\n')
    code.git(source,'add','--','alphaquest','requirements.lock')
    code.git(source,'-c','user.name=AQ test','-c','user.email=test@example.invalid',
             'commit','--quiet','-m','Synthetic test')
    pin = code.save(folder)
    assert json.loads((folder/'environment.json').read_bytes())['packages']['fastapi']
    assert code.sha(folder/'research_code_backup.py')==json.loads((folder/'code.json').read_bytes())['helper']
    with pytest.raises(ValueError,match='receipt'):
        code.restore(folder,'0'*64,target)
    assert not target.exists()
    assert code.restore(folder,pin,target)==code.git(source,'rev-parse','HEAD')
    assert code.git(target,'remote')==''
    assert code.git(target,'status','--porcelain')==''
    assert (target/'alphaquest/example.py').read_bytes()==b'pass\n'
    assert (target/'requirements.lock').read_bytes()==b'# synthetic\r\n'
    with pytest.raises(FileExistsError):
        code.restore(folder,pin,target)
    (folder/'runtime.zip').write_bytes(b'bad')
    with pytest.raises(ValueError,match='archive'):
        code.restore(folder,pin,tmp_path/'bad')
    (source/'pending.txt').write_bytes(b'unsaved')
    with pytest.raises(ValueError,match='pending'):
        code.save(tmp_path/'second')
