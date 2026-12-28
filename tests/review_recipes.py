"""D18 one-worker development measurements and cold-copy rollback rehearsal."""
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from alphaquest.app import create_app
from recipe_fixture import upload
from review_event_studies import observe
from review_session_rollback import old
from test_event_study import mandate
from test_recipe_sessions import recipe
from test_research_sessions import API


def main():
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    rows=[]
    for repeat in range(3):
        with TemporaryDirectory() as tmp:
            base=Path(tmp)
            root=base/'pilot'
            if not repeat:
                before=old(base/'previous','seed')
                shutil.copytree(base/'previous',root)
                for file in (base/'previous').rglob('*'):
                    if file.is_file():
                        assert file.read_bytes()==(root/file.relative_to(base/'previous')).read_bytes()
            os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(root)
            with TestClient(create_app(root/'datasets.sqlite3')) as c:
                data=upload(c)
                parent=observe(c,mandate(data),'study')
                rows.append(parent)
                study=c.app.state.sessions.get(parent['session'])
                for mode,changes in [('cold',{}),('warm',dict(target_ticks=4)),('stop',dict(stop_ticks=2))]:
                    result=observe(c,recipe(study,**changes),mode)
                    report=c.get(API+'/'+result['session']+'/report').json()
                    if mode!='stop':
                        result['worker_written_bytes']=report['summary']['worker_written_bytes']
                    else:
                        assert result['uncertain']==1 and not report['summary']
                    rows.append(result)
                    print(repeat,mode,result['seconds'],flush=True)
            del os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']
            if not repeat:
                copy=base/'rollback'
                shutil.copytree(root,copy)
                after=old(copy,'read')
                assert before==after and len(before)==1
                with TestClient(create_app(copy/'datasets.sqlite3')) as c:
                    assert not c.get(API+'/settings').json()['enabled']
                    for item in rows:
                        assert c.get(API+'/'+item['session']+'/report').is_success
                    assert c.post(API+'/preview',json=recipe(study)).status_code==409
                rollback=dict(previous_trade_hashes=before,backup_verified=True,
                              previous_reader_integrity='ok',after=after,disabled_reader_verified=True)
    with Path(sys.argv[2]).open('x',encoding='utf-8') as out:
        json.dump(dict(measurements=rows,rollback=rollback),out,indent=2)


if __name__=='__main__':
    main()
