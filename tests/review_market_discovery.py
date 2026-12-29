"""Local D23 review using a closed copy of an already authorized M9 library."""
import json
import os
from pathlib import Path
from shutil import copytree
import sys
from uuid import uuid4
from zipfile import ZipFile

from fastapi.testclient import TestClient
from alphaquest.app import create_app
from alphaquest.market_discovery import VERSION
from test_economic_browser import sample
from test_market_research import API, start, wait


def main(original, root):
    with ZipFile(original/'morning.zip') as archive:
        previous=json.loads(archive.read('report.json'))['session']
    assert previous['mandate']['version']=='market-development-v1'
    assert previous['night']['scope']['months']==[f'2023-{m:02d}' for m in range(1,7)]
    assert previous['status']=='complete' and not root.is_relative_to(original)
    copytree(original, root, ignore=lambda path,names:
             ['morning.zip','morning.png','capacity.json','reconciliation.json'] if Path(path)==original else [])
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(root)
    mandate=dict(previous['mandate'],version=VERSION,purpose='M10 market discovery')
    stats={}
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        with sample(root,stats,'preview'):
            response=c.post(API+'/preview',json=mandate)
            assert response.status_code==200,response.text[:500]
            plan=response.json()
            assert len(plan['night']['memory']['prior'])==2
            assert plan['budget']['executions']==12
            print('Generated',[f['label'] for f in plan['night']['families'].values()],flush=True)
        body=dict(mandate=mandate,request_id=uuid4().hex,preview_sha256=plan['preview_sha256'],
                  confirmed_executions=12)
        with sample(root,stats,'session'):
            sid=start(c,body)['id']
            print('Started',sid,flush=True)
            report=wait(c,sid,3700)
        r=c.get(API+'/'+sid+'/downloads/zip')
        assert r.status_code==200
        (root/'morning.zip').write_bytes(r.content)
        (root/'capacity.json').write_text(json.dumps(stats,indent=2))
        s=report['session']
        print(s['usage'],[(k,v['result'],v.get('reason')) for k,v in s['records'].items()],flush=True)
        assert s['status']=='complete' and s['usage']['verified']==12
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        assert c.get(API+'/'+sid+'/downloads/zip').content==r.content
        response=c.post(API+'/preview',json=dict(mandate,purpose='Renamed objective'))
        assert response.status_code==200,response.text[:300]
        next_plan=response.json()
        assert len(next_plan['night']['memory']['prior'])==4
        for family,rule in s['night']['families'].items():
            assert next_plan['night']['families'][family]['rule']!=rule['rule']
        (root/'next.json').write_text(json.dumps(next_plan,indent=2))
        assert c.post(API,json=dict(body,request_id=uuid4().hex)).status_code==409
        assert c.get(API).json()['total']==10
        print('Next preview only',[f['label'] for f in next_plan['night']['families'].values()])


if __name__=='__main__':
    main(*(Path(p).resolve() for p in sys.argv[1:]))
