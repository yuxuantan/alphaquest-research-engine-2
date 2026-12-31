"""AT54. Cross-library synthetic handoff, full preview and bounded diagnostic."""
import json
from urllib.parse import urlsplit
from zipfile import ZipFile

import pytest
from scripts.export_development_handoff import export
from test_market_research_browser import API, browser, server, wait
from test_research_handoff import reference, PATH
from test_multi_year_research import upload


def test_transfer(browser, tmp_path, monkeypatch):
    original = tmp_path/'original'
    original.mkdir()
    target = tmp_path/'destination'
    target.mkdir()
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI', raising=False)
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(original))
    package = tmp_path/'package'
    with server(original) as (url, client):
        reference(client, tmp_path)
        (tmp_path/'after.json').write_bytes((tmp_path/'inventory.json').read_bytes())
        port=urlsplit(url).port
        export(port,tmp_path,package)
        with pytest.raises(ValueError):
            export(port,tmp_path,package)
    errors = []
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(target))
    with server(target) as (url, c):
        data = upload(c,(package/'development.csv').read_bytes())
        page = browser.new_page(viewport=dict(width=1440, height=1180))
        page.on('pageerror',lambda exc: errors.append(str(exc)))
        page.set_default_timeout(12000)
        page.goto(url+'/#research')
        box = page.locator('#market-search')
        box.locator('summary').first.click()
        handoff = box.locator('.research-handoff')
        handoff.locator('summary').first.click()
        for field,name in [('reportFile','report'),('readyFile','readiness'),('previousFile','after')]:
            handoff.locator(f'[name={field}]').set_input_files(package/(name+'.json'))
        handoff.locator('[name=consent]').check()
        with page.expect_response(lambda r:r.url.endswith(PATH)) as response:
            handoff.get_by_text('Check transfer',exact=True).click()
        assert response.value.ok, response.value.text()[:250]
        handoff.get_by_text('30 new grids',exact=False).wait_for()
        assert c.get(API+'/inventory').json()['rows']==[]
        handoff.screenshot(path=tmp_path/'check.png')
        with page.expect_download() as download:
            handoff.get_by_text('Download transfer check').click()
        download.value.save_as(tmp_path/'transfer.json')
        assert json.loads((tmp_path/'transfer.json').read_bytes())==response.value.json()
        handoff.get_by_text('Merge checked inventory').click()
        handoff.get_by_text('30 grids merged',exact=False).wait_for()
        handoff.get_by_text('Fill rolling research settings').click()
        assert not box.locator('[name=development]').is_checked()
        assert box.locator('[name=source]').input_value()==data['id']
        box.locator('[name=development]').check()
        preview = box.get_by_text('Preview market search',exact=True)
        with page.expect_response(lambda r:r.url.endswith(API+'/preview')) as full:
            preview.click()
        assert full.value.ok, full.value.text()[:260]
        (tmp_path/'full-preview.json').write_bytes(full.value.body())
        p = full.value.json()
        assert p['budget']['executions']==4819980 and p['budget']['paths']==5994
        assert p['night']['qualification']['history']==dict(previous=90, fits=13, trials=480)
        assert p['night']['scope']['walk_forward']=='rolling'
        assert p['night']['final'] is None and p['budget']['calls']==0
        assert p['mandate']['first_month']=='2022-01' and p['mandate']['last_month']=='2023-12'
        assert c.get(API).json()['total']==0
        large = box.get_by_text('Authorize up to 4819980 qualification evaluations')
        large.wait_for()
        box.locator(':scope > div[aria-live]').screenshot(path=tmp_path/'preview.png')
        box.locator('[name=methodSet]').select_option('matched')
        box.locator('[name=nulls]').select_option('19')
        assert not large.count()
        with page.expect_response(lambda r:r.url.endswith(API+'/preview')) as small:
            preview.click()
        assert small.value.ok
        (tmp_path/'diagnostic-preview.json').write_bytes(small.value.body())
        with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as accepted:
            box.get_by_text('Authorize up to 16080 qualification evaluations').click()
        assert accepted.value.ok
        sid=accepted.value.json()['id']
        page.close()
        report=wait(c,sid,180)
        s=report['session']
        assert s['status']=='complete',s.get('reason')
        assert s['usage']['verified']+s['usage']['released']==16080
        assert s['usage']['uncertain']==s['usage']['calls']==0
        a=s['records']['assessment']
        assert a['observed']['cash_months']==12 and a['observed']['stress']['net']==0
        assert a['review']['verdict']=='REJECT'
        inv=c.get(API+'/inventory').json()
        assert len(inv['rows'])==160
        path=API+'/'+sid
        archive=c.get(path+'/downloads/zip').content
        assert c.get(path+'/readiness').json()['operational']
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with server(target) as (url,c):
        assert not c.get(API+'/settings').json()['enabled']
        page=browser.new_page(viewport=dict(width=1440,height=1250))
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.goto(url+'/#jobs?kind=research_session&q='+sid)
        page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
        page.get_by_role('link',name='Open research session').click()
        view=page.locator('#program-report')
        view.get_by_text('12 cash months',exact=False).wait_for()
        view.get_by_text('REJECT',exact=True).first.wait_for()
        for label,name in [('Program ZIP','program.zip'),('Download readiness JSON','checks.json')]:
            with page.expect_download() as download:
                view.get_by_role('link',name=label).click()
            download.value.save_as(tmp_path/name)
        assert (tmp_path/'program.zip').read_bytes()==archive
        with ZipFile(tmp_path/'program.zip') as z:
            assert json.loads(z.read('report.json'))==report
        assert json.loads((tmp_path/'checks.json').read_bytes())['reconciled']
        assert not errors
        page.close()
    # The next qualification has nonempty prior memory, as in the original D31 library.
    third=tmp_path/'third'
    third.mkdir()
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(third))
    with server(third) as (_,c):
        copied=upload(c,(package/'development.csv').read_bytes())
        with ZipFile(tmp_path/'program.zip') as z:
            payload=dict(dataset_id=copied['id'], development_only=True, inventory=inv,
                         report=z.read('report.json').decode(),
                         readiness=json.loads((tmp_path/'checks.json').read_bytes()))
        check=c.post(PATH,json=payload)
        assert check.status_code==200,check.text[:300]
        review=check.json()['review']
        assert (review['earlier'],review['reference_grids'],review['added'])==(30,130,160)
        assert c.post(PATH,json=dict(payload,merge_review_sha256=check.json()['review_sha256'])).json()['merged']['total']==160
        assert c.get(API).json()['total']==0
