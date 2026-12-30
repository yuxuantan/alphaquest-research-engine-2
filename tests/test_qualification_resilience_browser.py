"""AT45 rehearsal through the ordinary portal without a dataset or model."""
import pytest
from test_market_research_browser import API, browser, server, wait


@pytest.mark.parametrize('kind,count,title',[('discovery',44,'Discovery under changing conditions'),
                                             ('recovery',45,'Recovery after a pause')])
def test_resilience(browser,tmp_path,monkeypatch,kind,count,title):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    errors = []
    with server(tmp_path) as (url,c):
        page=browser.new_page(viewport=dict(width=1440,height=1350))
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url+'/#research')
        box=page.locator('#market-search')
        box.locator('summary').first.click()
        panel=box.locator('.'+kind+'-study')
        panel.locator('summary').first.click()
        option=panel.locator('[name=repeats]')
        option.select_option('99')
        with page.expect_response(lambda r:r.url.endswith(API+'/preview')) as response:
            panel.get_by_text('Preview '+kind).click()
        preview=response.value.json()
        assert preview['budget']['paths']==count*99 and not preview['budget']['calls']
        full=panel.get_by_text('Start 99-seed '+kind+' study')
        full.wait_for()
        panel.screenshot(path=tmp_path/'study-preview.png')
        option.select_option('1')
        assert not full.count()
        panel.get_by_text('Preview '+kind).click()
        with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as res:
            panel.get_by_text('Start '+kind+' rehearsal').click()
        assert res.value.ok,res.value.text()[:300]
        sid=res.value.json()['id']
        page.close()
        report=wait(c,sid,120)
        assert report['session']['status']=='complete'
        assert report['session']['budget']['paths']==count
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
        view.get_by_text(title+' · results',exact=True).wait_for()
        assert 'Rehearsal' in view.inner_text() and 'INCONCLUSIVE' in view.inner_text()
        choice=view.get_by_label('Inspect '+kind+' decisions')
        if kind=='discovery':
            assert choice.input_value()=='long_shifted'
            assert '08:41 captures' in view.inner_text()
            choice.select_option('short_conditional')
            assert 'Gain vs longer' in view.inner_text()
        else:
            assert choice.input_value()=='long_all_01'
            assert 'Restored captures' in view.inner_text()
            trace=view.locator('.suspension-trace').first
            trace.locator('summary').click()
            trace.get_by_text('Restart',exact=True).wait_for()
            rows=trace.locator('tbody tr').evaluate_all(
                'rows=>rows.map(row=>[...row.cells].map(cell=>cell.textContent))')
            assert rows[5][1]=='Pause after fill' and rows[-2][1]=='Confirmed on paper'
            assert all(row[2]==row[3] for row in rows[:6]+rows[-1:])
            assert len(rows)>=10 and all(row[3]=='—' for row in rows[6:-1])
            choice.select_option('short_band_15')
            assert 'Savings kept' in view.inner_text()
            choice.select_option('noise')
            assert 'No recovery alerts' in view.inner_text()
        assert not view.get_by_text('Authorize one final assessment').count()
        view.screenshot(path=tmp_path/'rehearsal-report.png')
        page.set_viewport_size(dict(width=390,height=850))
        assert view.evaluate('v=>v.scrollWidth<=v.clientWidth+1')
        page.close()
    assert not errors
