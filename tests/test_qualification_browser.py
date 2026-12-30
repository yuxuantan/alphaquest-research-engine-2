"""AT36–40 through the ordinary browser and sealed readback. Generated inputs only."""
import json
from zipfile import ZipFile

from test_market_research_browser import API, browser, server, wait
from test_program_safeguards import upload_data
from alphaquest import qualification_calibration as calibration
from alphaquest.session_calendar import CT


def fixture():
    tape,_=calibration.generate(calibration.scope()['sessions'],'strong',1)
    rows=['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol']
    for bars in tape.values():
        for b in bars:
            local=b.timestamp_utc.astimezone(CT)
            rows.append(f'{local:%m/%d/%Y,%H:%M},{b.open},{b.high},{b.low},{b.close},100,50,50')
    return ('\n'.join(rows)+'\n').encode()


def test_calibration_and_qualification(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    errors, exports = [], {}
    with server(tmp_path) as (url,c):
        for mode in ('calibration','matched'):
            if mode=='matched':
                raw=fixture()
                (tmp_path/'SYNTHETIC.csv').write_bytes(raw)
                data=upload_data(c,raw)
            page=browser.new_page(viewport=dict(width=1440,height=1220))
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url+'/#research')
            box=page.locator('#market-search')
            box.locator('summary').first.click()
            if mode=='calibration':
                box=box.locator('.calibration')
                box.locator('summary').first.click()
                preview='Preview synthetic calibration'
                start='Start synthetic calibration'
            else:
                box.locator('[name=mode]').select_option('research-program-v1')
                box.locator('[name=source]').select_option(data['id'])
                box.locator('[name=discovery]').select_option('qualified')
                assert not box.locator('[name=reservation]').is_visible()
                box.locator('[name=nulls]').select_option('999')
                assert not box.locator('[name=reservation]').is_visible()
                box.locator('[name=methodSet]').select_option('matched')
                box.locator('[name=nulls]').select_option('19')
                box.locator('[name=development]').check()
                assert box.locator('[name=planner] option[value="codex"]').evaluate('o=>o.disabled')
                preview='Preview market search'
                start='Authorize up to 3680 qualification evaluations'
            with page.expect_response(lambda r:r.url.endswith(API+'/preview')) as response:
                box.get_by_text(preview).click()
            assert response.value.ok,response.value.text()[:300]
            frozen=response.value.json()
            (tmp_path/f'{mode}-preview.json').write_text(json.dumps(frozen,indent=2))
            button=box.get_by_text(start,exact=True)
            button.wait_for()
            box.screenshot(path=tmp_path/f'{mode}-preview.png')
            with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as res:
                button.click()
            assert res.value.ok,res.value.text()[:300]
            sid=res.value.json()['id']
            page.close()
            report=wait(c,sid,180)
            assert report['session']['status']=='complete',str(report['session']['records'])[:300]
            path=API+'/'+sid
            ready=c.get(path+'/readiness').json()
            assert ready['operational'] and not ready['release']
            (tmp_path/f'{mode}-checks.json').write_text(json.dumps(ready,indent=2))
            archive=tmp_path/f'{mode}.zip'
            archive.write_bytes(c.get(path+'/downloads/zip').content)
            with ZipFile(archive) as z:
                assert json.loads(z.read('report.json'))==report
            exports[path]=archive
            assert report['session']['preview_sha256']==frozen['preview_sha256']
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with server(tmp_path) as (url,c):
        assert not c.get(API+'/settings').json()['enabled']
        for path,archive in exports.items():
            assert c.get(path+'/downloads/zip').content==archive.read_bytes()
            page=browser.new_page(viewport=dict(width=1440,height=1220))
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url+'/#research/'+path.split('/')[-1])
            view=page.locator('#program-report')
            calibration=archive.stem=='calibration'
            view.get_by_text('Synthetic calibration results' if calibration else 'Qualification against cash',exact=True).wait_for()
            assert ('43 / 43' if calibration else '0 / 19') in view.inner_text()
            assert not view.get_by_text('Authorize one final assessment').count()
            view.screenshot(path=tmp_path/f'{archive.stem}-report.png')
            page.close()
    assert not errors
