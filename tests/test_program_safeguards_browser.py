"""AT32–34. Normal local browser workflow on synthetic data only."""
import json
from zipfile import ZipFile
from test_market_research_browser import API, browser, server, wait
from test_program_safeguards import upload_data, reserve, fixture


def test_safeguards(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    errors=[]
    with server(tmp_path) as (url,c):
        raw=fixture()
        (tmp_path/'SYNTHETIC.csv').write_bytes(raw)
        data=upload_data(c,raw)
        final=upload_data(c,raw.replace(b'/2023,',b'/2024,'))
        ident=reserve(c,final,'2024-01-03','2024-06-30')
        page=browser.new_page(viewport=dict(width=1440,height=1280))
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url+'/#research')
        box=page.locator('#market-search')
        box.locator('summary').first.click()
        box.locator('[name=mode]').select_option('research-program-v1')
        box.locator('[name=source]').select_option(data['id'])
        box.locator('[name=discovery]').select_option('nested')
        box.locator('[name=reservation]').fill(ident)
        box.locator('[name=development]').check()
        assert not box.locator('[name=minimum]').is_visible()
        assert box.locator('[name=planner] option[value="codex"]').evaluate('o=>o.disabled')
        with page.expect_response(lambda r:r.url.endswith(API+'/preview')) as preview:
            box.get_by_text('Preview market search').click()
        assert preview.value.ok,preview.value.text()[:300]
        (tmp_path/'preview.json').write_text(json.dumps(preview.value.json(),indent=2))
        button=box.get_by_text('Authorize up to 1520 evaluations')
        button.wait_for()
        box.screenshot(path=tmp_path/'preview.png')
        with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as res:
            button.click()
        assert res.value.ok,res.value.text()[:300]
        sid=res.value.json()['id']
        path=API+'/'+sid
        page.close()
        report=wait(c,sid,180)
        assert report['session']['status']=='complete',str(report['session']['records'])[:300]
        page=browser.new_page(viewport=dict(width=1440,height=1250))
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url+'/#research/'+sid)
        view=page.locator('#program-report')
        view.get_by_text('Nested discovery review').wait_for()
        assert '0 of 19' in view.inner_text()
        assert c.get(path+'/final').json() is None
        with page.expect_response(lambda r:r.url.endswith(path+'/final') and r.request.method=='POST') as response:
            view.get_by_text('Authorize one final assessment').click()
        assert response.value.ok,response.value.text()[:300]
        view.get_by_text('Final evidence · cents').wait_for()
        view.screenshot(path=tmp_path/'result.png')
        measured=response.value.json()
        (tmp_path/'final.json').write_text(json.dumps(measured,indent=2))
        (tmp_path/'inventory.json').write_text(json.dumps(c.get(API+'/inventory').json(),indent=2))
        (tmp_path/'program.zip').write_bytes(c.get(path+'/downloads/zip').content)
        with ZipFile(tmp_path/'program.zip') as archive:
            assert json.loads(archive.read('report.json'))==report
            assert archive.read('trials.csv').count(b'randomized')==19
        page.goto(url+'/#research')
        box=page.locator('#market-search')
        box.locator('summary').first.click()
        box.get_by_text('Research memory across libraries').click()
        box.get_by_text('Review previous attempts').click()
        box.get_by_text('12 grids · Each grid',exact=False).wait_for()
        assert box.locator('.inventory-entries tbody tr').count()==12
        box.locator('.inventory-entries').screenshot(path=tmp_path/'memory.png')
        assert not errors
        page.close()
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with server(tmp_path) as (_,c):
        assert not c.get(API+'/settings').json()['enabled']
        assert c.get(path+'/downloads/zip').content==(tmp_path/'program.zip').read_bytes()
        assert c.get(path+'/final').json()==measured
