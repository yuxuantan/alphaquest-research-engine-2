"""The actual OOS portal, frozen candidates, comparisons and durable downloads."""
import json
import os
import shutil
from pathlib import Path

import httpx
from test_backtests_browser import browser,page,portal,playwright
from test_campaign_oos import frozen_workflow
from test_portal_loading_browser import pause


def test_oos_portal_runs_all_four_frozen_configs_and_reopens_results(page,portal,tmp_path,pause):
    with httpx.Client(base_url=portal['url'],timeout=60) as client:
        dataset,workflow=frozen_workflow(client)
    prefix=portal['url']+'/api/campaign-workflows/'+workflow['id']+'/oos'
    page.goto(portal['url']+f'/#campaigns/workflows/{workflow["id"]}/oos')
    playwright.expect(page.locator('#oos-results tbody tr')).to_have_count(4)
    playwright.expect(page.locator('#oos-workers')).to_have_value('4')
    playwright.expect(page.locator('#workflow-stage-criteria [data-stage="oos"] li')).to_have_count(4)
    playwright.expect(page.locator('#oos-progress')).to_contain_text('Ready to assess')
    before=page.request.get(portal['url']+'/api/jobs').json()['total']
    assert page.request.get(prefix).json()['job'] is None
    page.locator('#oos-run').click()
    playwright.expect(page.locator('#oos-progress')).to_contain_text('COMPLETE · 4 / 4 configurations',timeout=90000)
    playwright.expect(page.locator('#oos-outcome')).to_contain_text('4 / 4 configurations passed OOS')
    playwright.expect(page.locator('#mechanic-phases [data-phase="oos"]')).to_contain_text('passed')
    assert page.request.get(portal['url']+'/api/jobs').json()['total']==before+1
    playwright.expect(page.locator('#oos-results thead th.optimization-frozen-column')).to_have_count(2)
    assert page.locator('#oos-results thead th.optimization-frozen-column').evaluate_all('items => items.map(x=>x.dataset.column)')==['candidate','degradation']
    header_style=page.locator('#oos-results th[data-column="depth"] button').evaluate('button => getComputedStyle(button).borderTopStyle')
    assert header_style=='none'
    row=page.locator('#oos-results tr[data-trial="1"]')
    playwright.expect(row.get_by_role('link', name='Open IS backtest report', exact=True)).to_be_visible()
    playwright.expect(row.get_by_role('link', name='Open OOS backtest report', exact=True)).to_be_visible()
    playwright.expect(row.locator('td[data-column="net"]')).to_have_text('4680.00')
    row.locator('.broad-row-criteria summary').click()
    playwright.expect(row.locator('[data-column=degradation]')).to_have_text('Good')
    playwright.expect(row).to_contain_text('Passed · 4 / 4 checks passed')
    playwright.expect(row).to_contain_text('Annualized net profit retention')
    playwright.expect(row).to_contain_text('Frozen IS warning depth')
    playwright.expect(row).to_contain_text('IS comparisons for review')
    assert row.locator('td[data-column="eligibility"]').evaluate('td => getComputedStyle(td).whiteSpace')=='normal'
    playwright.expect(page.locator('#oos-access')).to_contain_text('no untouched-data certificate')
    with page.expect_download() as download:
        page.get_by_role('link',name='OOS assessment JSON ↓').click()
    download.value.save_as(tmp_path/'oos-assessment.json')
    package=json.loads((tmp_path/'oos-assessment.json').read_text());job=package['job']
    assert job['total_trials']==4 and package['results']['passed']==4
    assert job['research']['oos_policy']['version']=='campaign-oos-v2'
    monitor=page.get_by_role('region',name='Strategy performance monitor')
    playwright.expect(monitor.get_by_role('heading',name='Drawdown since the last high')).to_be_visible()
    state=package['results']['items'][0]['measurements']['degradation']
    chart=page.request.get(prefix+'/configurations/1/monitor?job='+job['id']).json()
    assert chart['matrix'][0]['drawdown'][2] == -float(state['warning_depth'])
    assert chart['matrix'][-1]['drawdown'][2] == -float(state['critical_depth'])
    assert chart['cone']['points'][-1]['bands'] == state['recent_trades']['bands']
    assert chart['curve'][-1][3] == -float(state['current_depth'])
    playwright.expect(monitor.locator('.monitor-strip i')).to_have_count(state['recent_trades']['trades'])
    monitor.get_by_role('button',name=f"Last {state['recent_trades']['trades']} trades").click()
    monitor.get_by_role('button',name='Sum',exact=True).click()
    playwright.expect(monitor.locator('.monitor-matrix')).to_contain_text('Lower to higher P&L')
    monitor.get_by_role('combobox').select_option('3')
    playwright.expect(monitor.locator('.monitor-caption')).to_contain_text('OOS trades earned')
    playwright.expect(monitor.locator('.monitor-summary-grid')).to_contain_text('+9,360')
    monitor.get_by_role('button',name='All configurations').click()
    page.get_by_role('button',name='Inspect configuration 1',exact=True).click()
    playwright.expect(monitor.get_by_role('combobox')).to_have_value('1')
    with page.expect_download() as download:
        page.get_by_role('link',name='OOS results CSV ↓').click()
    download.value.save_as(tmp_path/'oos-results.csv')
    # Sort all four rows locally, retaining frozen parameter columns.
    page.locator('#oos-results th[data-column="net"] button').click()
    page.locator('#oos-results th[data-column="net"] button').click()
    playwright.expect(page.locator('#oos-results tbody td[data-column="net"]').first).to_have_text('9360.00')
    page.get_by_role('link',name='Job history / progress').click()
    playwright.expect(page.get_by_role('link',name='Open OOS',exact=True)).to_be_visible()
    assert page.locator('body').evaluate("el=>getComputedStyle(el).backgroundColor") != 'rgb(8, 9, 10)'
    workflow_ready=pause('/api/campaign-workflows/'+workflow['id']+'$')
    results_ready=pause(r'/oos/results\?')
    charts_ready=pause(r'/oos/configurations/1/monitor\?')
    page.get_by_role('link',name='Open OOS',exact=True).click()
    playwright.expect(page.locator('#mechanic-status')).to_have_text('Loading OOS performance monitor…')
    playwright.expect(page.locator('body')).to_have_css('background-color','rgb(8, 9, 10)')
    playwright.expect(page.locator('#workflow-stage-criteria')).to_be_hidden()
    workflow_ready()
    page.locator('#oos-panel').wait_for(state='attached')
    playwright.expect(page.locator('#oos-panel')).to_be_hidden()
    playwright.expect(page.get_by_text('Loading OOS assessment…',exact=True)).to_be_visible()
    results_ready()
    playwright.expect(monitor.get_by_text('Loading performance charts…')).to_be_visible()
    for selector in ('#oos-panel','#monte-carlo-panel','#workflow-stage-criteria'):
        playwright.expect(page.locator(selector)).to_be_hidden()
    charts_ready()
    playwright.expect(monitor.get_by_role('heading',name='Drawdown since the last high')).to_be_visible()
    playwright.expect(page.locator('#oos-panel')).to_be_visible()
    playwright.expect(page.locator('#oos-outcome')).to_contain_text('4 / 4 configurations passed OOS')
    # A hard reload owns its palette even before the deferred application boots.
    app_ready=pause(r'/static/app\.js\?')
    page.reload(wait_until='commit')
    playwright.expect(page.locator('body')).to_have_css('background-color','rgb(8, 9, 10)')
    playwright.expect(page.locator('#datasets-screen')).to_be_hidden()
    app_ready()
    playwright.expect(page.locator('#oos-results tbody tr')).to_have_count(4)
    playwright.expect(page.locator('#mechanic-phases [data-phase="oos"]')).to_contain_text('passed')
    again=page.request.get(prefix+'/download?job='+job['id']).json()
    assert again==package
    (tmp_path/'SYNTHETIC-source.csv').write_bytes(page.request.get(portal['url']+'/api/datasets/'+dataset['id']+'/csv').body())
    (tmp_path/'journey.json').write_text(json.dumps(dict(workflow_id=workflow['id'],dataset_id=dataset['id'],oos_job_id=job['id'],
        expected_configurations=4,expected_is_net=[9360,9360,18720,18720],expected_oos_net=[4680,4680,9360,9360],
        expected_oos_stress_net=[2880,2880,5760,5760],all_frozen_candidates_assessed=True,cartesian_combinations_not_executed=4,
        synthetic=True,mc_parity='Synthetic attestation only; no measured MultiCharts comparison',server='Stopped by fixture teardown.'),indent=2))
    details=page.locator('#oos-results tr[data-trial="1"] .broad-row-criteria');details.locator('summary').click()
    page.screenshot(path=str(tmp_path/'oos-portal.png'),full_page=True)
    if destination:=os.environ.get('ALPHAQUEST_OOS_EVIDENCE_DIR'):
        folder=Path(destination);folder.mkdir(parents=True,exist_ok=True)
        for name in ('SYNTHETIC-source.csv','oos-assessment.json','oos-results.csv','journey.json','oos-portal.png'):
            shutil.copyfile(tmp_path/name,folder/name)


def test_current_gate_replaces_legacy_batch_eligibility_and_preserves_original(page, portal, monkeypatch):
    from alphaquest import campaign_oos
    from alphaquest.oos_criteria import LEGACY_POLICY
    from test_campaign_oos import run_oos

    with httpx.Client(base_url=portal['url'], timeout=60) as client:
        _, workflow = frozen_workflow(client, degraded=True)
        # Create a v1 batch with the original seven-check contract in this disposable server.
        with monkeypatch.context() as fixture:
            fixture.setattr(campaign_oos, 'POLICY', LEGACY_POLICY)
            job, _ = run_oos(client, workflow)
        base = '/api/campaign-workflows/' + workflow['id'] + '/oos'
        original_url=base+'/download?original=true&job='+job['id']
        original = client.get(original_url).json()
        assert original['policy'] == LEGACY_POLICY and original['results']['passed'] == 0
        page.goto(portal['url'] + f'/#campaigns/workflows/{workflow["id"]}/oos?job={job["id"]}')
        playwright.expect(page.locator('#oos-outcome')).to_contain_text('Good 4 · Warning 0 · Critical 0 · 4 / 4 configurations passed OOS')
        playwright.expect(page.locator('#oos-results [data-state="Good"]')).to_have_count(4)
        playwright.expect(page.locator('#mechanic-phases [data-phase="oos"]')).to_contain_text('passed')
        playwright.expect(page.get_by_role('link',name='Original campaign-oos-v1 assessment ↓')).to_be_visible()
        playwright.expect(page.locator('#monte-carlo-run')).to_be_enabled()
        workflow_info=client.get(base.removesuffix('/oos')).json()
        assert workflow_info['phases'][-1]['status']=='passed'
        reviewed=client.get(base+'/download',params={'job':job['id']}).json()
        assert reviewed['results']['retrospective'] and reviewed['results']['passed']==4
        assert all(i['original_status']=='failed' and i['admission']['qualifies'] for i in reviewed['results']['items'])
        import csv
        csv_rows=list(csv.DictReader(client.get(base+'/download',params={'job':job['id'],'format':'csv'}).text.splitlines()))
        assert [row['Drawdown status'] for row in csv_rows]==['Good']*4
        from test_campaign_monte_carlo import wait_analysis
        launched=client.post(base+'/monte-carlo/run',json={'job_id':job['id'],'workers':1})
        assert launched.status_code==202,launched.text
        # Wait via the same portal rather than replacing its worker.
        from types import SimpleNamespace
        wait_analysis(SimpleNamespace(app=portal['app']),launched.json()['id'])
        mc=client.get(base+'/monte-carlo',params={'job':job['id']}).json()['report']
        assert len(mc['candidates'])==4 and all(c['oos_admission']['policy']==reviewed['policy'] for c in mc['candidates'])
        assert client.get(original_url).json() == original
        ledger = portal['app'].state.runs.root / original['results']['items'][0]['is_run_id'] / 'trades.csv'
        ledger.write_bytes(ledger.read_bytes() + b'\n')
        data=client.get(base+'/results',params={'job':job['id']}).json()
        assert data['items'][0]['status']=='unavailable' and not data['items'][0]['qualifies']
        assert client.get(base+'/configurations/1/monitor',params={'job':job['id']}).status_code==409
        assert client.post(base+'/monte-carlo/run',json={'job_id':job['id']}).status_code==409
