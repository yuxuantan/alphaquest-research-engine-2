"""Private D24 demonstration in a new cold copy of the D23 isolated library."""
import json
import os
from pathlib import Path
from shutil import copytree
import sys
from uuid import uuid4
from zipfile import ZipFile

from fastapi.testclient import TestClient
from alphaquest.app import create_app
from test_economic_browser import sample
from test_market_research import API,prepare,start,wait


def main(original,root):
    with ZipFile(original/'morning.zip') as z:
        s=json.loads(z.read('report.json'))['session']
    assert s['mandate']['version']=='market-discovery-v1' and s['status']=='complete'
    assert s['night']['scope']['months']==[f'2023-{i:02d}' for i in range(1,7)]
    assert not root.is_relative_to(original)
    copytree(original,root,ignore=lambda p,n:['morning.zip','morning.png','capacity.json','reconciliation.json','next.json']
             if Path(p)==original else [])
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(root)
    stats={}
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        m=dict(s['mandate'],version='research-program-v1',rounds=2,drawdown_limit_usd=15000,
               purpose='D24 historical development',observe_seconds=30)
        with sample(root,stats,'preview'):
            body=prepare(c,m)
            assert body['confirmed_executions']==24
        with sample(root,stats,'program'):
            sid=start(c,body)['id']
            print('Program',sid,flush=True)
            r=wait(c,sid,3700)
        saved=c.get(API+'/'+sid+'/downloads/zip')
        assert saved.status_code==200
        (root/'morning.zip').write_bytes(saved.content)
        (root/'capacity.json').write_text(json.dumps(stats,indent=2))
        print(r['session']['usage'],flush=True)
        print([(k,x.get('result'),x.get('reason')) for k,x in r['session']['records'].items()],flush=True)
        assert r['session']['status']=='complete'
        assert c.post(API,json=dict(body,request_id=uuid4().hex)).status_code==409
    os.environ.pop('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        assert c.get(API+'/'+sid+'/downloads/zip').content==saved.content
        checks=c.get(API+'/'+sid+'/readiness')
        assert checks.status_code==200,checks.text[:250]
        print(checks.json())
        assert checks.json()['operational'] and not checks.json()['release']
        (root/'readiness.json').write_bytes(checks.content)


if __name__=='__main__':
    main(*(Path(p).resolve() for p in sys.argv[1:]))
