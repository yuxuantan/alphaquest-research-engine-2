"""Opt-in, temporary server only. Set M1_EVIDENCE to retain review files."""
import json
import os
from pathlib import Path
import socket
from threading import Thread
import time

import httpx
import uvicorn

from alphaquest.app import create_app
from session_fixtures import grid_request, minutes, reference, upload, wait_for
from test_backtests_browser import browser, playwright
from test_research_sessions import API, results


def test_close_and_reopen(browser, tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHAQUEST_RESEARCH_SESSION_ROOT", str(tmp_path))
    app = create_app(tmp_path/"datasets.sqlite3")
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", loop="asyncio"))
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    url = f"http://127.0.0.1:{sock.getsockname()[1]}"
    thread = Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
    thread.start()
    out = Path(os.environ.get('M1_EVIDENCE', tmp_path/'demo'))
    out.mkdir(parents=True, exist_ok=True)
    errors = []
    try:
        deadline = time.monotonic()+10
        while not server.started:
            assert thread.is_alive() and time.monotonic()<deadline
            time.sleep(.01)
        with httpx.Client(base_url=url) as client:
            client.app = app
            dataset = upload(client)
            ordinary = reference(client, grid_request(dataset))
            expected = results(client, ordinary['id'])
            page = browser.new_page(viewport=dict(width=1440, height=1050))
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_default_timeout(8000)
            page.goto(url+"/#research")
            form = page.locator("#fixed-sessions")
            form.get_by_role("button", name="Preview plan").click()
            playwright.expect(form.locator("#session-preview")).to_contain_text("6 runs")
            form.screenshot(path=out/"preview.png")
            with page.expect_response(lambda r: r.url == url+API and r.request.method == "POST") as response:
                form.get_by_role("button", name="Start session").click()
            session = response.value.json()
            sid = session['id']
            page.close()
            path = API+'/'+sid
            closed = client.get(path).json()
            assert closed['status'] in ('queued','running')
            final = wait_for(client, path)
            assert final['status'] == 'complete', final.get('reason')
            page = browser.new_page(viewport=dict(width=1440, height=1050))
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_default_timeout(8000)
            page.goto(url+"/#jobs")
            page.locator("#jobs-filter-kind").select_option("research_session")
            page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
            page.get_by_role("link", name="Open research session").click()
            form = page.locator("#fixed-sessions")
            playwright.expect(form.locator("tbody tr")).to_have_count(6)
            form.screenshot(path=out/"results.png")
            downloads = {}
            for kind in ('csv','json','zip'):
                with page.expect_download() as event:
                    form.get_by_role("link",name="Download "+kind.upper()).click()
                event.value.save_as(out/f'session.{kind}')
                downloads[kind] = event.value.suggested_filename
            page.set_viewport_size(dict(width=390,height=844))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.set_viewport_size(dict(width=1440,height=1050))
            form.get_by_role('link',name='Research sessions').click()
            limit = form.locator('[name=executions]')
            limit.fill('5')
            form.get_by_role('button',name='Preview plan').click()
            playwright.expect(form.locator('#session-preview')).to_contain_text('exceeds')
            playwright.expect(form.get_by_role('button',name='Start session')).to_be_hidden()
            assert client.get(API).json()['total']==1
            limit.fill('6')
            form.get_by_role('button',name='Preview plan').click()
            form.get_by_role('button',name='Start session').click()
            form.get_by_role('button',name='Stop session').click()
            playwright.expect(form.get_by_role('link',name='Download ZIP')).to_be_visible(timeout=15000)
            stopped = client.get(API+'/'+page.url.split('/')[-1]).json()
            assert stopped['status'] in ('cancelled','partial') and stopped['stop_reason']=='operator'
            form.screenshot(path=out/'stop.png')
            page.close()
            assert results(client, session['job_id']) == expected
            assert not errors
            (out/'SYNTHETIC-MNQ.csv').write_bytes(minutes())
            (out/'control.json').write_text(json.dumps(dict(manual_job=ordinary['id'],session=sid,
                after_close=closed['status'],completed_at_close=closed['completed_trials'],
                manual_parameters_metrics_trade_hashes=expected,downloads=downloads),indent=2))
    finally:
        server.should_exit=True
        thread.join(timeout=15)
        sock.close()
        assert not thread.is_alive()
