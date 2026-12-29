"""Temporary Chrome, portal and isolated catalogues. Never enable a real provider."""
from decimal import Decimal
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from zipfile import ZipFile

from fastapi.testclient import TestClient
from alphaquest.app import create_app
from test_discovery_browser import server,browser,playwright
from test_economic_browser import sample
from test_overnight import API,development,upload,wait
from overnight_campaign import prepare_all,verify


def launch(browser,url,out,name,data,errors,*,signed=False,full=False,stop=False,duration=600):
    page=browser.new_page(viewport=dict(width=1440,height=1150))
    page.set_default_timeout(45000)
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(url+'/#research')
    panel=page.locator('#overnight')
    panel.locator(':scope > summary').click()
    panel.locator('[name=dataset]').select_option(data)
    panel.locator('[name=duration]').fill(str(duration))
    panel.locator('[name=purpose]').fill('Synthetic opening study · '+name)
    if signed:
        panel.locator('[name=planner]').select_option('codex')
    if full:
        panel.locator('[name=bank]').select_option(index=1)
        panel.locator('[name=candidate]').select_option('1')
        panel.locator('[name=baseline]').select_option('0')
    panel.get_by_text('Preview overnight plan').click()
    confirm=panel.get_by_text('Authorize up to two Codex requests and start' if signed else 'Start overnight research')
    confirm.wait_for()
    panel.screenshot(path=out/(name+'-plan.png'))
    with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as response:
        confirm.click()
    assert response.value.ok,response.value.text()[:400]
    sid=response.value.json()['id']
    page.wait_for_url('**/#research/'+sid)
    if stop:
        with page.expect_response(lambda r:r.url.endswith('/stop')) as stopped:
            page.get_by_text('Stop session',exact=True).click()
        assert stopped.value.ok,stopped.value.text()
    page.close()
    return sid


def export(c,out,name,s):
    for k,row in s['records'].items():
        if row.get('child'):
            blob=c.get(API+'/'+row['child']+'/downloads/zip').content
            with ZipFile(io.BytesIO(blob)) as z:
                assert sha256(z.read('report.json')).hexdigest()==row['seal']
            (out/f'{name}-{k}.zip').write_bytes(blob)
        if row.get('economic_id'):
            response=c.get(API+'/'+row['source']+'/economics/'+row['economic_id']+'?download=true',timeout=60)
            assert response.status_code==200,response.text[:300]
            (out/f'{name}-{k}.json').write_bytes(response.content)
            for i,p in enumerate(row['proofs']):
                blob=c.get(p['download'],timeout=60).content
                assert sha256(blob).hexdigest()==p['archive_sha256']
                with ZipFile(io.BytesIO(blob)) as z:
                    assert sha256(z.read('report.json')).hexdigest()==p['sha256']
                    item=json.loads(z.read('report.json'))
                    if k=='generated' and item['phase']=='funded':
                        candidate,=item['calculations']['candidates']
                        paths=candidate['paths']
                        assert len(paths)==16
                        mean=sum(Decimal(str(x['cash_received'])) for x in paths)/len(paths)
                        actual=row['phases']['funded_is']['expected_funded_cash_payouts_within_horizon']
                        assert mean==Decimal(str(actual))
                (out/f'{name}-{k}-{i}.zip').write_bytes(blob)


def reopen(browser,url,out,name,sid,errors):
    page=browser.new_page(viewport=dict(width=1440,height=1200))
    page.set_default_timeout(30000)
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(url+'/#jobs?kind=research_session')
    page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
    page.get_by_role('link',name='Open research session').click()
    view=page.locator('#morning')
    view.wait_for()
    page.locator('#fixed-sessions .panel').screenshot(path=out/(name+'.png'))
    with page.expect_download() as download:
        view.get_by_text('Download morning ZIP').click()
    path=out/(name+'.zip')
    download.value.save_as(path)
    page.close()
    with ZipFile(path) as z:
        assert z.testzip() is None
        return json.loads(z.read('report.json'))


def test_short_controls(browser,tmp_path,monkeypatch):
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    out=Path(os.getenv('M8_EVIDENCE',tmp_path.parent/'review'))
    out.mkdir(parents=True,exist_ok=True)
    errors=[]
    measures={}
    reports={}
    with server(tmp_path) as (url,c):
        data=upload(c,'equal')
        from datetime import date,timedelta
        day=(date.today()+timedelta(days=2)).isoformat()
        page=browser.new_page(viewport=dict(width=1440,height=1400))
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(url+'/#research')
        box=page.locator('#overnight')
        box.locator(':scope > summary').click()
        box.locator('[name=dataset]').select_option(data['id'])
        box.locator('[name=duration]').fill('600')
        box.locator('[name=mode]').select_option('calendar')
        box.locator('[name=local_time]').fill('22:15')
        for field in ('first_date','expires'):
            box.locator(f'[name={field}]').fill(day)
        box.get_by_text('Preview overnight plan').click()
        button=box.get_by_text('Enable recurring starts')
        button.wait_for()
        box.screenshot(path=out/'calendar.png')
        button.click()
        box.get_by_text('Revoke future starts').click()
        box.get_by_text('Inactive ·',exact=False).wait_for()
        history=c.get(API+'/recurrence').json()
        assert len(history)==1 and not history[0]['enabled'] and not history[0]['occurrences']
        (out/'revoked.json').write_text(json.dumps(history,indent=2))
        page.close()
        for name in ['negative','stopped']:
            with sample(tmp_path,measures,name):
                sid=launch(browser,url,out,name,data['id'],errors,stop=name=='stopped')
                reports[name]=wait(c,sid)
                export(c,out,name,reports[name]['session'])
        assert reports['negative']['session']['status']=='complete'
        assert reports['negative']['session']['records']['continuation']['result']=='rejected'
        assert reports['stopped']['session']['status']=='cancelled'
    with server(tmp_path) as (url,c):
        for name,r in reports.items():
            assert reopen(browser,url,out,name,r['session']['id'],errors)==r
    (out/'controls.json').write_text(json.dumps(measures,indent=2))
    assert not errors,errors


def test_integrated(browser,tmp_path,monkeypatch):
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    out=Path(os.getenv('M8_EVIDENCE',tmp_path.parent/'review'))
    out.mkdir(parents=True,exist_ok=True)
    errors=[]
    measures={}
    with TestClient(create_app(tmp_path/'datasets.sqlite3')) as c:
        with sample(tmp_path,measures,'preparation'):
            m=prepare_all(c)
    reports={}
    for name in ['integrated','repeat']:
        with server(tmp_path) as (url,c):
            with sample(tmp_path,measures,name):
                sid=launch(browser,url,out,name,m['dataset_id'],errors,full=name=='integrated')
                reports[name]=wait(c,sid)
            s=reports[name]['session']
            export(c,out,name,s)
            if name=='integrated':
                verify(s)
            else:
                assert s['usage']['reused']>=3 and not s['usage']['economic_units_reserved']
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with server(tmp_path) as (url,c):
        assert not c.get(API+'/settings').json()['enabled']
        for name,r in reports.items():
            assert reopen(browser,url,out,name,r['session']['id'],errors)==r
    (out/'capacity.json').write_text(json.dumps(measures,indent=2))
    assert not errors,errors
