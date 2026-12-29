"""Prepare the independent reviewed M6 and M7 controls via normal workflows."""
from economic_campaign import qualified
from test_overnight import API, development, mandate, prepare, start, wait
from validation_bank import upload


def prepare_all(client):
    data=development(client)
    bank=upload(client)
    qualified(client)
    options=client.get(API+'/night-options').json()['candidates']
    return mandate(data,validation_id=bank['id'],candidate=options[1]['selection'],baseline=options[0]['selection'])


def verify(s):
    rows=s['records']
    assert s['status']=='complete',{k:(r['result'],r.get('reason')) for k,r in rows.items()}
    assert s['usage']['verified']==96+16+2+1
    assert set(rows['qualified']['phases'])=={'evaluation_is','evaluation_oos','funded_is','funded_oos'}
    assert rows['contribution']['incremental_usd']
    assert rows['generated']['result']=='economic rejection'


if __name__=='__main__':
    from pathlib import Path
    from tempfile import TemporaryDirectory
    import os
    from fastapi.testclient import TestClient
    from alphaquest.app import create_app

    with TemporaryDirectory(dir='build') as tmp:
        root=Path(tmp).resolve()
        os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(root)
        with TestClient(create_app(root/'datasets.sqlite3')) as c:
            body=prepare(c,prepare_all(c))
            s=wait(c,start(c,body)['id'])['session']
            print(s['usage'])
            verify(s)
