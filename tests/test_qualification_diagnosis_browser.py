"""AT43 rehearsal through the ordinary portal without a dataset or model."""
from test_market_research_browser import API, browser, server, wait


def test_missed_signals(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    errors = []
    with server(tmp_path) as (url,c):
        page=browser.new_page(viewport=dict(width=1440,height=1350))
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url+'/#research')
        box=page.locator('#market-search')
        box.locator('summary').first.click()
        panel=box.locator('.diagnosis-study')
        panel.locator('summary').first.click()
        option=panel.locator('[name=repeats]')
        option.select_option('99')
        with page.expect_response(lambda r:r.url.endswith(API+'/preview')) as response:
            panel.get_by_text('Preview missed signals').click()
        preview=response.value.json()
        assert preview['budget']['paths']==4356 and not preview['budget']['calls']
        full=panel.get_by_text('Start 99-seed diagnosis')
        full.wait_for()
        panel.screenshot(path=tmp_path/'study-preview.png')
        option.select_option('1')
        assert not full.count()
        panel.get_by_text('Preview missed signals').click()
        with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as res:
            panel.get_by_text('Start diagnosis rehearsal').click()
        assert res.value.ok,res.value.text()[:300]
        sid=res.value.json()['id']
        page.close()
        report=wait(c,sid,120)
        assert report['session']['status']=='complete'
        assert report['session']['budget']['paths']==44
        path=API+'/'+sid
        archive=c.get(path+'/downloads/zip').content
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with server(tmp_path) as (url,c):
        assert not c.get(API+'/settings').json()['enabled']
        assert c.get(path+'/downloads/zip').content==archive
        page=browser.new_page(viewport=dict(width=1440,height=1350))
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url+'/#research/'+sid)
        view=page.locator('#program-report')
        view.get_by_text('Missed signal results',exact=True).wait_for()
        assert 'Rehearsal' in view.inner_text() and 'INCONCLUSIVE' in view.inner_text()
        assert view.locator('.detection-rate meter').count()==40
        choice=view.get_by_label('Inspect a signal')
        assert choice.input_value()=='long_conditional'
        assert 'Adjusted evidence' in view.inner_text()
        choice.select_option('short_conditional')
        assert 'Regime coverage' in view.inner_text()
        choice.select_option('long_weak')
        assert 'Severe costs' in view.inner_text()
        assert not view.get_by_text('Authorize one final assessment').count()
        view.screenshot(path=tmp_path/'rehearsal-report.png')
        page.set_viewport_size(dict(width=390,height=850))
        assert view.evaluate('v=>v.scrollWidth<=v.clientWidth+1')
        page.close()
    assert not errors
