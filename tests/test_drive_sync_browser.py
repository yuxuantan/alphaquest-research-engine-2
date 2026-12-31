"""AT57. Local Drive double with real Chrome, AQ Research navigation and two profiles."""
import json
from playwright.sync_api import expect
import test_discovery_browser as portal
from test_backtests_browser import browser, playwright
from test_drive_sync import pair
from scripts.aq_drive.portal import managed


def test_dashboard(pair,browser,tmp_path,monkeypatch):
    x,y=pair
    pages=[]
    for workspace in (x,y):
        app=managed(workspace,.12)
        monkeypatch.setattr(portal,'create_app',lambda _:app)
        with portal.server(tmp_path) as (url,c):
            page=browser.new_page(viewport=dict(width=1200,height=960))
            page.on('pageerror',lambda exc:pages.append(str(exc)))
            page.set_default_timeout(15000)
            page.goto(url+'/storage')
            expect(page.locator('#phase')).to_have_text('Research open',timeout=20000)
            if workspace is x:
                page.locator('#open').click()
                page.locator('#research-screen').get_by_text('Research storage',exact=True).click()
                expect(page.locator('#owner')).to_have_text('This machine')
                page.get_by_text('Back up now',exact=True).click()
                expect(page.locator('#gen')).to_have_text('#2',timeout=20000)
                page.locator('#release').click()
                expect(page.locator('#phase')).to_have_text('Ready for handoff',timeout=20000)
                expect(page.locator('#owner')).to_have_text('Unclaimed')
            else:
                expect(page.locator('#gen')).to_have_text('#3')
                page.locator('#list button').last.click()
                expect(page.locator('#receipt')).to_contain_text('recovery-1-',timeout=15000)
                assert c.get('/api/research-sessions').json()['total']==0
                assert c.get('/api/datasets').json()[0]['row_count']==11760
                workspace.chain.drive.used=11_600_000_000
                page.locator('#check').click()
                expect(page.locator('#warning')).to_contain_text('High storage usage')
                page.screenshot(path=tmp_path/'storage.png',full_page=True)
                status=c.get('/storage/status').json()
                assert 'key' not in status and 'account' not in status and 'device' not in status
                (tmp_path/'status.json').write_text(json.dumps(status,indent=2),encoding='utf8')
            page.close()
    assert not pages
