"""AT46 rehearsal through the ordinary portal without a dataset or model."""
import pytest
from test_market_research_browser import API, browser, server, wait


@pytest.mark.parametrize('kind,count,title',[('discovery',44,'Training-only opening ranges'),
                                             ('recovery',60,'Training-based pauses and restarts')])
@pytest.mark.parametrize('months',['22','44'])
def test_boundaries(browser,tmp_path,monkeypatch,kind,count,title,months):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    errors = []
    with server(tmp_path) as (url,c):
        page=browser.new_page(viewport=dict(width=1440,height=1350))
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(url+'/#research')
        box=page.locator('#market-search')
        box.locator('summary').first.click()
        search=kind=='discovery'
        panel=box.locator('.boundaries-study' if search else '.monitoring-study')
        preview_label='Preview learned ranges' if search else 'Preview loss monitoring'
        panel.locator('summary').first.click()
        option=panel.locator('[name=repeats]')
        option.select_option('99')
        horizon=panel.locator('[name=months]')
        assert horizon.input_value()=='44'
        horizon.select_option(months)
        stage=panel.locator('[name=stage]')
        stage.select_option('confirmation')
        with page.expect_response(lambda r:r.url.endswith(API+'/preview')) as response:
            panel.get_by_text(preview_label).click()
        preview=response.value.json()
        assert preview['budget']['paths']==count*99 and not preview['budget']['calls']
        assert preview['mandate']['stage']=='confirmation'
        assert preview['night']['qualification']['generator']['training']['combined']==int(months)
        full=panel.get_by_text('Start 99-seed confirmation · '+kind)
        full.wait_for()
        panel.screenshot(path=tmp_path/'study-preview.png')
        horizon.select_option('44' if months=='22' else '22')
        assert not full.count()
        horizon.select_option(months)
        stage.select_option('study')
        assert not full.count()
        option.select_option('1')
        assert not full.count()
        panel.get_by_text(preview_label).click()
        with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as res:
            panel.get_by_text('Start rehearsal · '+kind).click()
        assert res.value.ok,res.value.text()[:300]
        sid=res.value.json()['id']
        page.close()
        report=wait(c,sid,300)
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
        view.get_by_text(title+' · initial study'+(' · 44 months' if months=='44' else '')+' · results',exact=True).wait_for()
        assert 'Rehearsal' in view.inner_text() and 'INCONCLUSIVE' in view.inner_text()
        choice=view.get_by_label('Inspect '+kind+' decisions')
        if kind=='discovery':
            assert choice.input_value()=='long_shifted'
            assert 'Opening span' in view.inner_text()
            assert '08:41 captures' in view.inner_text()
            choice.select_option('short_conditional')
            assert 'Gain vs longer' in view.inner_text()
        else:
            assert choice.input_value()=='long_all_01'
            assert 'Restored captures' in view.inner_text()
            trace=view.locator('.suspension-trace').first
            trace.locator('summary').click()
            trace.get_by_text('Pause after fill',exact=True).first.wait_for()
            assert 'Training mean' in trace.inner_text()
            assert 'Mean delay' in view.inner_text()
            rows=trace.locator('tbody tr').evaluate_all(
                'rows=>rows.map(row=>[...row.cells].map(cell=>cell.textContent))')
            assert any(row[1]=='Pause after fill' and row[2]==row[3] for row in rows)
            assert any(row[1]=='Paper only' and row[3]=='—' for row in rows)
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
