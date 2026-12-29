"""Cold-copy rehearsal, numerical file audit and evidence reconciliation."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile

from fastapi.testclient import TestClient
from alphaquest.app import create_app
from alphaquest.prop.phase_dispatch import module_for
from review_session_rollback import old
from test_economic_research import development, authorize, config, post, API


def integrity(root):
    checked=0
    for path in root.rglob('SHA256SUMS.txt'):
        if path.relative_to(root).parts[0]=='M7':
            continue
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            if not line.strip():
                continue
            key,name=line.split(None,1)
            assert sha256((path.parent/name).read_bytes()).hexdigest()==key,name
            checked+=1
    archives=[p for p in root.rglob('*.zip') if p.relative_to(root).parts[0]!='M7']
    for path in archives:
        with ZipFile(path) as z:
            assert z.testzip() is None,path
    return dict(checks=checked,archives=len(archives))


def main():
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    earlier=integrity(Path('docs/autonomous_research/evidence'))
    previous=Path(sys.argv[1]).resolve()
    counts={}
    for phase in ('evaluation','funded'):
        files=module_for(phase).implementation_identity()['files']
        for name,expected in files.items():
            assert sha256((previous/'alphaquest/prop'/name).read_bytes()).hexdigest()==expected,name
        counts[phase]=len(files)
    with TemporaryDirectory() as tmp:
        base=Path(tmp)
        before=old(base/'original','seed')
        root=base/'upgrade'
        shutil.copytree(base/'original',root)
        for f in (base/'original').rglob('*'):
            if f.is_file():assert (root/f.relative_to(base/'original')).read_bytes()==f.read_bytes()
        os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(root)
        with TestClient(create_app(root/'datasets.sqlite3')) as c:
            _,sid=development(c)
            url=API+'/'+sid+'/economics'
            post(c,url+'/source',{})
            _,approval=authorize(c,url,dict(route='generated',configuration=config()))
            key=post(c,url,approval)['id']
            end=time.monotonic()+60
            while (report:=c.get(url+'/'+key).json())['status']=='running':
                assert time.monotonic()<end
                time.sleep(.25)
            assert report['status']=='complete'
        copy=base/'rollback'
        shutil.copytree(root,copy)
        after=old(copy,'read')
        assert before==after and len(before)==1
        del os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']
        with TestClient(create_app(copy/'datasets.sqlite3')) as c:
            assert c.post(url+'/preview',json=approval['proposal']).status_code==409
            for phase in report['phases'].values():
                proof=phase['is']['proof']
                assert sha256(c.get(proof['download']).content).hexdigest()==proof['archive_sha256']
    with Path(sys.argv[2]).open('x') as stream:
        json.dump(dict(earlier=earlier,numerical_files_verified=counts,before=before,after=after,
                  original_reader_integrity='ok',disabled_launch_blocked=True,archives_reopened=True),stream,indent=2)


if __name__=='__main__':
    main()
