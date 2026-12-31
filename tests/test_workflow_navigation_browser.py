"""Main workflow navigation, campaign selection and source-admission boundaries."""
import json

from research_fixtures import ResearchHTTPClient
from test_backtests_browser import browser, page, portal, playwright
from test_campaign_mechanics import create_workflow, run_validation, checks
from test_campaign_narrow import narrow_workflow, narrow_start
from alphaquest.worker_limits import DEFAULT_WORKERS


def test_main_navigation_and_campaign_details(page, portal, tmp_path):
    mutations, requests = [], []
    page.on('request', lambda r: mutations.append(r.url) if r.method in {'POST', 'PUT', 'PATCH', 'DELETE'} else requests.append(r.url))
    page.emulate_media(color_scheme='light')
    page.goto(portal['url'])
    playwright.expect(page.locator('html')).to_have_css('color-scheme','dark')
    playwright.expect(page.locator('.library-panel')).to_have_css('background-color','rgb(17, 18, 20)')
    page.keyboard.press('Tab')
    playwright.expect(page.get_by_role('link',name='Skip to content')).to_be_focused()
    page.keyboard.press('Enter')
    playwright.expect(page.locator('main')).to_be_focused()
    assert page.url==portal['url']+'/'
    nav = page.get_by_role('navigation', name='Main navigation', exact=True)
    destinations = ['Dataset', 'Research', 'Strategy Validation', 'Prop Desk', 'Trade audit']
    playwright.expect(nav.locator('a')).to_have_count(len(destinations))
    assert nav.locator('a').evaluate_all('(items) => items.map(item => item.getAttribute("aria-label"))') == destinations
    playwright.expect(page.locator('#dataset-count')).to_have_text('2')
    playwright.expect(page.locator('#datasets-screen')).to_be_visible()
    assert page.locator('.library-panel').bounding_box()['y'] < page.locator('.upload-panel').bounding_box()['y']
    page.locator('#dataset-add').click()
    playwright.expect(page.locator('#upload-heading')).to_be_focused()
    before = page.request.get(portal['url']+'/api/datasets').json()
    nav.get_by_role('link', name='Research', exact=True).click()
    playwright.expect(page.locator('#research-screen')).to_contain_text('No research theses yet')
    playwright.expect(page.locator('#research-screen button')).to_have_count(0)
    assert not any('/api/research-workspace' in url for url in requests)
    page.screenshot(path=str(tmp_path/'research.png'), full_page=True)
    nav.get_by_role('link', name='Strategy Validation', exact=True).click()
    playwright.expect(page.get_by_role('heading', name='Choose a strategy')).to_be_visible()
    playwright.expect(page.locator('#workflow-campaign-detail')).to_contain_text('A breakout of the day’s opening range')
    page.get_by_role('link', name='Twin Continuation twin_continuation', exact=True).click()
    detail = page.locator('#workflow-campaign-detail')
    playwright.expect(detail).to_contain_text('Confirmed swing breakouts and morning momentum')
    overview = detail.locator('.campaign-overview')
    playwright.expect(overview.get_by_role('heading', name='How it trades')).to_be_visible()
    playwright.expect(overview).to_contain_text('Swing Breakout')
    playwright.expect(overview).to_contain_text('Morning Momentum')
    playwright.expect(overview).to_contain_text('the target is 20,076')
    playwright.expect(detail.locator('.workflow-dataset')).to_have_count(0)
    playwright.expect(detail).to_contain_text('No validation studies or saved backtests for this strategy')
    notes=detail.locator('.campaign-strategy-notes')
    assert overview.bounding_box()['y'] < notes.bounding_box()['y'] < detail.locator('.workflow-datasets').bounding_box()['y']
    assert not notes.evaluate('details => details.open')
    notes.locator(':scope > summary').click()
    target = notes.locator('section').filter(has=page.get_by_role('heading', name='Breakout profit target and frozen 15-minute ATR'))
    playwright.expect(target).to_be_visible()
    playwright.expect(target).to_contain_text('(13 × previous ATR + new true range) ÷ 14')
    playwright.expect(target).to_contain_text('the trade keeps its frozen ATR')
    playwright.expect(target).to_contain_text('6,743.00, or 18.75 points above the fill')
    playwright.expect(notes).to_contain_text('60 completed buckets')
    playwright.expect(notes).to_contain_text('Expert Commentary')
    detail.get_by_text('Source code', exact=True).click()
    playwright.expect(detail.locator('.workflow-source code')).to_have_text([
        'alphaquest/strategies/twin_continuation.py',
        'multicharts/signals/twin_continuation/OFB_TwinContinuation_Signal.cs',
    ])
    page.screenshot(path=str(tmp_path/'campaigns.png'), full_page=True)
    desktop_viewport = page.viewport_size
    page.set_viewport_size({'width': 390, 'height': 844})
    playwright.expect(overview).to_be_visible()
    playwright.expect(target).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=str(tmp_path/'twin-campaign-mobile.png'), full_page=True)
    page.set_viewport_size(desktop_viewport)
    page.reload()
    playwright.expect(detail.locator('h2')).to_have_text('Twin Continuation')
    page.go_back()
    playwright.expect(detail.locator('h2')).to_have_text('VWAP Pullback ADX')
    playwright.expect(overview.get_by_role('heading', name='How it trades')).to_be_visible()
    playwright.expect(overview).to_contain_text('Wait for the VWAP reclaim')
    playwright.expect(overview).to_contain_text('the stop is 20 points away and the target is 25 points away')
    assert overview.bounding_box()['y'] < notes.bounding_box()['y'] < detail.locator('.workflow-datasets').bounding_box()['y']
    detail.locator('.campaign-strategy-notes > summary').click()
    detail.get_by_text('Source code', exact=True).click()
    playwright.expect(detail.locator('.workflow-source code')).to_have_text([
        'alphaquest/strategies/vwap_pullback_adx.py',
        'multicharts/signals/vwap_pullback_adx/OFB_VwapPullbackADX_Signal.cs',
    ])
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(portal['url']+'/#campaigns/vwap_pullback_risk_sizing')
    playwright.expect(detail.locator('h2')).to_have_text('VWAP Pullback ADX')
    playwright.expect(overview.get_by_role('heading', name='How it trades')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.set_viewport_size(desktop_viewport)
    page.goto(portal['url']+'/#campaigns/missing')
    playwright.expect(detail).to_contain_text('Strategy not found')
    page.goto(portal['url']+'/#research')
    playwright.expect(page.locator('#research-screen')).to_be_visible()
    assert mutations == []
    assert page.request.get(portal['url']+'/api/datasets').json() == before
    (tmp_path/'navigation.json').write_text(json.dumps({'destinations':destinations, 'campaigns':3, 'datasets_unchanged':True, 'mutation_requests':mutations}, indent=2))


def test_event_stack_setup(page, portal):
    page.goto(portal['url'] + '/#campaigns/event_stack')
    detail = page.locator('#workflow-campaign-detail')
    playwright.expect(detail.locator('h2')).to_have_text('Event Stack')
    playwright.expect(detail).to_contain_text('The entry bar is unprotected')
    detail.locator('.campaign-strategy-notes > summary').click()
    detail.get_by_text('Source code', exact=True).click()
    playwright.expect(detail.locator('.workflow-source code')).to_have_text([
        'alphaquest/strategies/event_stack.py', 'multicharts/signals/event_stack/OFB_EventStack_Signal.cs'])
    page.locator('#campaign-new-backtest').click()
    playwright.expect(page.locator('#backtest-strategy')).to_have_value('event_stack')
    playwright.expect(page.locator('#backtest-fill-assumption')).to_contain_text('first target closes half')
    playwright.expect(page.locator('#backtest-session-calendar')).to_contain_text('one-minute instrument')


def test_overnight_bias_orb_explains_strategy_before_dataset_selection(page, portal):
    page.goto(portal['url'] + '/#campaigns/overnight_bias_orb')
    detail = page.locator('#workflow-campaign-detail')
    overview = detail.locator('.campaign-overview')
    datasets = detail.locator('.workflow-datasets')
    notes = detail.locator('.campaign-strategy-notes')
    playwright.expect(overview.get_by_role('heading', name='How it trades')).to_be_visible()
    playwright.expect(overview).to_contain_text('at least 67%')
    playwright.expect(overview).to_contain_text('midnight Central through 08:30 CT')
    playwright.expect(overview).to_contain_text('35 points to the stop and 85 to the target')
    playwright.expect(datasets).to_contain_text('No validation studies or saved backtests for this strategy')
    assert notes.bounding_box()['y'] < datasets.bounding_box()['y']

    page.set_viewport_size({'width': 390, 'height': 844})
    playwright.expect(overview).to_be_visible()
    notes.locator(':scope > summary').click()
    playwright.expect(notes.get_by_role('heading', name='Data and warm-up')).to_be_visible()
    playwright.expect(notes).to_contain_text('preceding 20 candles')
    playwright.expect(notes).to_contain_text('250 completed 15-minute candles')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    page.get_by_role('link', name='New validation study →', exact=True).click()
    playwright.expect(page.locator('#backtest-strategy')).to_have_value('overnight_bias_orb')


def test_prop_sim_empty_qualification_boundary_and_mobile(page, portal, tmp_path):
    mutations = []
    page.on('request', lambda r: mutations.append(r.url) if r.method != 'GET' else None)
    page.goto(portal['url']+'/#prop-sim')
    screen = page.locator('#prop-sim-screen')
    playwright.expect(screen).to_contain_text('No qualified, compatible configurations')
    playwright.expect(page.locator('#prop-sim-source option')).to_have_count(1)
    playwright.expect(page.locator('#prop-sim-run')).to_be_disabled()
    playwright.expect(page.locator('#prop-sim-check')).to_be_disabled()
    assert page.locator('#prop-preview-selected').count()==0
    page.screenshot(path=str(tmp_path/'prop-sim.png'), full_page=True)
    page.set_viewport_size({'width':390,'height':844})
    page.screenshot(path=str(tmp_path/'prop-sim-mobile.png'), full_page=True)
    nav = page.get_by_role('navigation', name='Mobile navigation', exact=True)
    playwright.expect(nav.locator('a')).to_have_count(5)
    for name, selector in [('Research','#research-screen'),('Strategy Validation','#campaigns-screen'),('Prop Desk','#prop-desk-screen'),('Trade audit','#trade-audit-screen'),('Dataset','#datasets-screen')]:
        nav.get_by_role('link',name=name,exact=True).click()
        playwright.expect(page.locator(selector)).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        playwright.expect(nav.locator('[aria-current="page"]')).to_have_text(name)
        if name == 'Strategy Validation':
            page.screenshot(path=str(tmp_path/'campaigns-mobile.png'), full_page=True)
    page.get_by_role('link',name='Job history',exact=True).click()
    playwright.expect(page.locator('.job-history-link')).to_have_attribute('aria-current','page')
    playwright.expect(nav.locator('[aria-current]')).to_have_count(0)
    assert mutations == []


def test_existing_run_routes_remain_reachable_under_campaigns(page, portal):
    page.goto(portal['url']+'/#campaigns')
    page.get_by_role('link',name='Saved runs',exact=True).click()
    playwright.expect(page.locator('#strategies-screen')).to_be_visible()
    playwright.expect(page.locator('.sidebar [aria-current="page"]')).to_have_attribute('data-screen','campaigns')
    page.get_by_role('link',name='New backtest →',exact=True).click()
    playwright.expect(page.locator('#backtests-screen')).to_be_visible()
    playwright.expect(page.locator('#optimization-ranges tr')).to_have_count(3)


def test_campaign_dataset_opens_latest_selectable_phase(page, portal):
    with ResearchHTTPClient(base_url=portal['url'], timeout=120) as client:
        _, _, workflow = create_workflow(client)
        campaign = portal['url'] + '/#campaigns/consecutive_green_hold'
        page.goto(campaign)
        dataset = page.locator('.workflow-dataset').filter(has_text='SYNTHETIC mechanics')
        link = dataset.get_by_role('link', name='Consecutive Green Hold · SYNTHETIC mechanics', exact=True)
        plan = workflow['declaration']['plan']
        playwright.expect(dataset).to_contain_text(f'IS {plan["is_start"]} → {plan["is_end"]}')
        playwright.expect(dataset).to_contain_text(f'OOS {plan["oos_start"]} → {plan["oos_end"]}')
        playwright.expect(link).to_have_attribute('href', f'#campaigns/workflows/{workflow["id"]}/mechanic_validation')
        link.click()
        playwright.expect(page).to_have_url(portal['url'] + f'/#campaigns/workflows/{workflow["id"]}/mechanic_validation')

        result = run_validation(client, workflow)
        prefix = '/api/campaign-workflows/' + workflow['id']
        reviewed = client.patch(prefix + '/review', json=checks(result)).json()
        confirmed = client.post(prefix + '/confirm', json={'revision': reviewed['review']['revision']})
        assert confirmed.status_code == 200, confirmed.text
        page.goto(campaign)
        playwright.expect(link).to_have_attribute('href', f'#campaigns/workflows/{workflow["id"]}/is_broad')
        link.click()
        playwright.expect(page).to_have_url(portal['url'] + f'/#campaigns/workflows/{workflow["id"]}/is_broad')
        playwright.expect(page.locator('#broad-workers')).to_have_value(str(DEFAULT_WORKERS))
        playwright.expect(page.locator('#broad-workers option:checked')).to_contain_text('default')
        assert client.get(prefix + '/broad').json()['default_workers'] == DEFAULT_WORKERS

        _, narrow, _ = narrow_workflow(client)
        page.goto(campaign)
        narrow_link = page.locator('.workflow-dataset').filter(
            has_text='SYNTHETIC 120-day narrow oracle').get_by_role(
                'link', name='Consecutive Green Hold · SYNTHETIC 120-day narrow oracle', exact=True)
        expected = f'#campaigns/workflows/{narrow["id"]}/is_narrow?broad_trial=1'
        playwright.expect(narrow_link).to_have_attribute('href', expected)
        narrow_link.click()
        playwright.expect(page).to_have_url(portal['url'] + '/' + expected)
        playwright.expect(page.locator('#narrow-broad-trial')).to_have_value('1')
        playwright.expect(page.locator('#narrow-workers')).to_have_value(str(DEFAULT_WORKERS))
        playwright.expect(page.locator('#narrow-workers option:checked')).to_contain_text('default')
        assert client.get('/api/campaign-workflows/' + narrow['id'] + '/narrow',
                          params={'broad_trial': 1}).json()['default_workers'] == DEFAULT_WORKERS

        narrow_prefix = '/api/campaign-workflows/' + narrow['id']
        jobs = {trial: narrow_start(client, narrow_prefix, trial) for trial in (1, 2)}
        for trial in (1, 2):
            row = next(row for row in client.get(narrow_prefix + '/narrow/results',
                params={'broad_trial': trial}).json()['items'] if row['qualifies'])
            state = client.get(narrow_prefix + '/narrow', params={'broad_trial': trial}).json()['state']
            selected = client.patch(narrow_prefix + '/narrow/selection', json={
                'broad_trial': trial, 'job_id': jobs[trial]['id'],
                'revision': state['revision'], 'trials': [row['trial']]})
            assert selected.status_code == 200, selected.text
            confirmed = client.post(narrow_prefix + '/narrow/confirm', json={
                'broad_trial': trial, 'job_id': jobs[trial]['id'],
                'revision': selected.json()['revision']})
            assert confirmed.status_code == 200, confirmed.text
            page.goto(campaign)
            page.reload()  # The API changed state while this tab remained on Campaigns.
            remaining = (f'#campaigns/workflows/{narrow["id"]}/is_narrow?broad_trial=2'
                         if trial == 1 else f'#campaigns/workflows/{narrow["id"]}/oos')
            playwright.expect(narrow_link).to_have_attribute('href', remaining)
        narrow_link.click()
        playwright.expect(page).to_have_url(portal['url'] + '/' + remaining)
        playwright.expect(page.locator('#mechanic-content')).to_contain_text('OOS')
        page.goto(portal['url'] + '/#backtests')
        playwright.expect(page.locator('#optimization-workers')).to_have_value(str(DEFAULT_WORKERS))
