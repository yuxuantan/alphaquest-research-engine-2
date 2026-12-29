"""One explicitly authorized, two-turn, synthetic-only D24 rehearsal."""
import json
import os
from pathlib import Path
import sys

from fastapi.testclient import TestClient
from alphaquest.app import create_app
from alphaquest.program_plan import SYNTHETIC
from test_market_research import API,mandate,upload,prepare,start,wait


def main(root):
    root.mkdir(exist_ok=False)
    os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(root)
    with TestClient(create_app(root/'datasets.sqlite3')) as c:
        d=upload(c)
        assert d['sha256']==SYNTHETIC
        approval=c.get(API+'/settings').json()['program_approval']
        assert approval
        m=dict(mandate(d),version='research-program-v1',rounds=2,planner='codex',approval=approval,
               purpose='Synthetic rule composition',drawdown_limit_usd=15000,observe_seconds=30,duration_seconds=600)
        body=prepare(c,m)
        sid=start(c,body)['id']
        print('Started',sid,flush=True)
        report=wait(c,sid,680)
        s=report['session']
        print(s['status'],s['usage'],flush=True)
        print([(t.get('outcome'),t.get('turn_requested'),t.get('accepted')) for t in s['turns']],flush=True)
        assert len(s['turns'])<=2
        (root/'turns.json').write_text(json.dumps(s['turns'],indent=2))
        result=c.get(API+'/'+sid+'/downloads/zip')
        assert result.status_code==200
        (root/'morning.zip').write_bytes(result.content)
        assert s['status']=='complete' and s['usage']['turns_requested']==2


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
