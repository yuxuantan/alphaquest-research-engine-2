"""AT31 through the isolated portal, with an independent synthetic cash oracle."""
from datetime import date, datetime, timedelta
import csv
import json
from zipfile import ZipFile

from alphaquest.session_calendar import load_calendar
from test_market_research_browser import API, browser, server, wait
from review_program_results import check


def fixture():
    lines = ['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol']
    calendar = load_calendar(symbol='MNQ')
    day = date(2023, 1, 1)
    while day < date(2023, 7, 1):
        if calendar.plan(day).close:
            for i in range(33):
                at = datetime(day.year, day.month, day.day, 8, 31) + timedelta(minutes=i)
                price = 100 if i < 6 else 103 if i < 8 else 109 if i < 24 else 103
                o = h = l = c = price
                if i in (4, 5, 20, 21):
                    o = l = price - 1
                if i == 6:
                    l = o = 100
                if i == 8:
                    o = l = 103
                if i in (20, 21):
                    h, l = 110, 108
                if i == 22:
                    h = 112
                if i == 24:
                    o = h = 109
                # On odd dates the second-round confirmation must remove both trades.
                v = 200 if i in (5, 21) and day.day%2==0 else 50
                lines.append(f'{at:%m/%d/%Y,%H:%M},{o},{h},{l},{c},{v},{v//2},{v//2}')
        day += timedelta(days=1)
    return ('\n'.join(lines)+'\n').encode()


def test_composed_program(browser, tmp_path, monkeypatch):
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI', raising=False)
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(tmp_path))
    errors = []
    with server(tmp_path) as (url, client):
        raw = fixture()
        (tmp_path/'SYNTHETIC.csv').write_bytes(raw)
        response = client.post('/api/datasets', params=dict(name='SYNTHETIC two intraday signals',
            filename='sequence.csv', symbol='MNQ', source_timezone='America/Chicago',
            tick_size='0.25', point_value='2', disclosure='metadata_only'), content=raw)
        assert response.status_code == 201, response.text[:300]
        page = browser.new_page(viewport=dict(width=1440,height=1350))
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(url+'/#research')
        box = page.locator('#market-search')
        box.locator('summary').first.click()
        box.locator('[name=mode]').select_option('research-program-v1')
        box.locator('[name=source]').select_option(response.json()['id'])
        box.locator('[name=discovery]').select_option('compose')
        assert box.locator('[name=rounds] option[value="10"]').evaluate("e=>e.disabled")
        assert box.locator('[name=planner] option[value="codex"]').evaluate("e=>e.disabled")
        box.locator('[name=walk]').select_option('rolling')
        box.locator('[name=development]').check()
        with page.expect_response(lambda r:r.url.endswith(API+'/preview')) as response:
            box.get_by_text('Preview market search').click()
        assert response.value.ok, response.value.text()[:300]
        plan = response.value.json()
        (tmp_path/'preview.json').write_text(json.dumps(plan, indent=2))
        box.get_by_text('Composed rules · offline').wait_for()
        assert box.locator('.sequence-rule').count()==2
        box.screenshot(path=tmp_path/'preview.png')
        with page.expect_response(lambda r:r.url.endswith(API) and r.request.method=='POST') as response:
            box.get_by_text('Authorize 24 executions and start').click()
        assert response.value.ok, response.value.text()[:300]
        sid = response.value.json()['id']
        page.close()
        report = wait(client, sid, 420)
        s = report['session']
        assert s['status']=='complete', str(s['records'])[-900:]
        assert s['usage']['verified']==24 and s['usage']['calls']==0
        first, second = (s['records'][f'design_{i}'] for i in (1,2))
        assert first['rules']==plan['night']['first']['rules']
        assert all(x['setup']==['green candle','volume rises'] for x in second['rules'].values())
        assert {x['session'] for x in second['parents'].values()}=={s['records']['round_1']['child']}
        assert all(x['outcome']=='positive' and x['trades']==83 for x in second['parents'].values())
        assert len({x['rule'] for pair in (first,second) for x in pair['rules'].values()})==4
        ready = client.get(API+'/'+sid+'/readiness').json()
        assert ready['operational'] and ready['phases']==24
        (tmp_path/'readiness.json').write_text(json.dumps(ready,indent=2))
        again = client.post(API+'/preview',json=s['mandate']).json()['night']
        assert len(again['prior'])==4 and again['comparisons']==4
        assert not {x['rule'] for x in again['first']['rules'].values()} & {x['rule'] for x in again['prior']}
        assert all(parent['trades']==41 and parent['stressed_net']=='369.00'
                   for parent in again['first']['parents'].values())
        assert all(r['setup']==['green candle','volume rises','range narrows']
                   for r in again['first']['rules'].values())
        (tmp_path/'next.json').write_text(json.dumps(again['first'],indent=2))
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with server(tmp_path) as (url, client):
        page = browser.new_page(viewport=dict(width=1440,height=1300))
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(url+'/#jobs?kind=research_session&q='+sid)
        page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
        page.get_by_role('link',name='Open research session').click()
        view = page.locator('#program-report')
        view.get_by_text('Walk-forward allocation',exact=True).wait_for()
        assert view.locator('.sequence-rule').count()==4 and 'volume rises' in view.inner_text()
        view.get_by_text('Verify evidence and readiness').click()
        view.get_by_text('Evidence verified · release pending').wait_for()
        view.screenshot(path=tmp_path/'report.png')
        with page.expect_download() as download:
            view.get_by_role('link',name='Program ZIP').click()
        download.value.save_as(tmp_path/'morning.zip')
        with ZipFile(tmp_path/'morning.zip') as z:
            assert json.loads(z.read('report.json'))==report
        view.get_by_role('link',name='Open round 2').click()
        page.locator('#morning').get_by_text('Frozen development order').wait_for()
        assert not errors
        page.close()
    totals = check(tmp_path)
    # The April 7 venue close at 08:15 precedes the entire synthetic tape.
    days = set(s['night']['scope']['sessions'])
    assert len(days)==129
    expected = days-{'2023-04-07'}
    assert len(expected)==128
    confirmed = {d for d in expected if int(d[-2:])%2==0}
    assert len(confirmed)==63
    ledgers = list((tmp_path/'backtest_runs').glob('*/trades.csv'))
    assert len(ledgers)==24
    for ledger in ledgers:
        with ledger.open() as f:
            rows = list(csv.DictReader(f))
        strategy = json.loads(ledger.with_name('report.json').read_text())['run_metadata']['strategy']
        dates = {1:expected,13:confirmed}[strategy['parameters']['pattern']]
        assert len(rows)==len(dates) and {r['entry_time_utc'][:10] for r in rows}==dates
        assert {r['exit_reason'] for r in rows}=={'sequence_time_exit'}
    assert totals['allocation_net']==dict(base='1720.00',stress='1548.00') and not totals['shortlist']
    for key,row in totals['members'].items():
        sessions = 128 if key.startswith('R1-') else 63
        assert float(row['base'])==10*sessions and float(row['stress'])==9*sessions
    (tmp_path/'reconciliation.json').write_text(json.dumps(totals,indent=2))
