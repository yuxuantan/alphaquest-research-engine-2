"""Cold rollback and read-only scan of earlier milestones. No network or provider."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from fastapi.testclient import TestClient
from alphaquest.app import create_app
from alphaquest.prop.phase_dispatch import module_for
from review_session_rollback import old
from test_overnight import API,upload,mandate,prepare,start,wait


def main():
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    root=Path('docs/autonomous_research/evidence')
    count=archives=0
    for milestone in root.glob('M[1-7]*'):
        for f in milestone.rglob('SHA256SUMS.txt'):
            for line in f.read_text(encoding='utf-8-sig').splitlines():
                if line.strip():
                    key,name=line.split(None,1)
                    assert sha256((f.parent/name).read_bytes()).hexdigest()==key,name
                    count+=1
        for f in milestone.rglob('*.zip'):
            with ZipFile(f) as archive:
                assert archive.testzip() is None
                archives+=1
    dest=Path(sys.argv[1])
    with TemporaryDirectory(dir='build') as tmp:
        base=Path(tmp).resolve()
        src=base/'previous'
        subprocess.run(['git','archive','--format=zip','-o',str(base/'old.zip'),'2c8cd10','alphaquest','calendars'],check=True)
        with ZipFile(base/'old.zip') as z:
            z.extractall(src)
        sys.argv[1]=str(src)
        counts={}
        for phase in ('evaluation','funded'):
            files=module_for(phase).implementation_identity()['files']
            for name,expected in files.items():
                assert sha256((src/'alphaquest/prop'/name).read_bytes()).hexdigest()==expected,name
            counts[phase]=len(files)
        before=old(base/'original','seed')
        data=base/'upgraded'
        shutil.copytree(base/'original',data)
        os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(data)
        with TestClient(create_app(data/'datasets.sqlite3')) as c:
            m=mandate(upload(c,'equal'))
            sid=start(c,prepare(c,m))['id']
            r=wait(c,sid)
            assert r['session']['status']=='complete'
            blob=c.get(API+'/'+sid+'/downloads/zip').content
        rollback=base/'cold'
        shutil.copytree(data,rollback)
        after=old(rollback,'read')
        assert before==after and len(before)==1
        del os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']
        with TestClient(create_app(rollback/'datasets.sqlite3')) as c:
            assert not c.get(API+'/settings').json()['enabled']
            assert c.post(API+'/preview',json=m).status_code==409
            assert c.get(API+'/'+sid+'/downloads/zip').content==blob
            assert c.get(API+'/'+sid+'/report').json()==r
    dest.write_text(json.dumps(dict(earlier_checks=count,earlier_archives=archives,previous='2c8cd10',
        numerical_files=counts,before=before,after=after,disabled_launch_blocked=True,
        preserved_morning_zip=sha256(blob).hexdigest()),indent=2))


if __name__=='__main__':
    main()
