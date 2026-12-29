"""Optional local acceptance on an explicitly supplied development extract. No outbound requests."""
import json
import os
from pathlib import Path
import sys

from fastapi.testclient import TestClient

from alphaquest.app import create_app
from test_economic_browser import sample
from test_market_research import API,mandate,prepare,start,wait


def main(csv,root):
    root=root.resolve()
    root.mkdir(parents=True,exist_ok=False)
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(root)
    samples={}
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        with sample(root,samples,'setup'):
            r=c.post('/api/datasets',params=dict(name='NQ development H1',filename='NQ-development.csv',
                symbol='NQ',source_timezone='America/New_York',tick_size='0.25',point_value='20',disclosure='metadata_only'),
                content=csv.read_bytes())
            assert r.status_code==201,r.text[:350]
            plan=prepare(c,mandate(r.json()))
        with sample(root,samples,'session'):
            session=start(c,plan)
            sid=session['id']
            print('Started',sid,flush=True)
            report=wait(c,sid,3700)
        saved=c.get(API+'/'+sid+'/downloads/zip')
        assert saved.status_code==200
        (root/'morning.zip').write_bytes(saved.content)
        (root/'capacity.json').write_text(json.dumps(samples,indent=2))
        print(session['budget'],flush=True)
        print(report['session']['usage'],flush=True)
        print([(k,row['result'],row.get('reason')) for k,row in report['session']['records'].items()],flush=True)
    os.environ.pop('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        assert saved.content==c.get(API+'/'+sid+'/downloads/zip').content
    assert report['session']['status']=='complete'


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
