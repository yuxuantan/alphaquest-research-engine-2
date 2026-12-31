"""AT50 through the normal development report with starts disabled on readback."""
import json

import pytest

from scripts.verify_qualification_advisor import check

from alphaquest.optimization_cache import digest
from test_market_research_browser import API, browser, server
from test_program_safeguards import upload_data
from test_qualification_advisor import flat, qualify


def test_advisor_download(browser, tmp_path, monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT', str(tmp_path))
    with server(tmp_path) as (_, client):
        path, s = qualify(client, upload_data(client, flat()))
        assert s['status'] == 'complete'
        archive = client.get(path+'/downloads/zip').content
    monkeypatch.delenv('ALPHAQUEST_RESEARCH_SESSION_ROOT')
    with server(tmp_path) as (url, client):
        assert not client.get(API+'/settings').json()['enabled']
        errors, posts = [], []
        page = browser.new_page(viewport=dict(width=1440, height=1120))
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('request', lambda r: posts.append(r.url) if r.method == 'POST' else None)
        page.goto(url+'/#research/'+s['id'])
        box = page.locator('#program-report .qualification-advisor')
        box.get_by_text('Preview local evidence').click()
        box.get_by_text('Cancel', exact=True).click()
        assert not posts
        box.get_by_text('Preview local evidence').click()
        box.get_by_text('19 search ties', exact=False).wait_for()
        assert 'report_sha256' in box.locator('pre').text_content()
        box.screenshot(path=tmp_path/'preview.png')
        box.get_by_text('Approve and explain locally').click()
        box.get_by_text('Verified locally · REJECT · Final fit in cash').wait_for()
        assert box.locator('.advisor-groups').evaluate("node => getComputedStyle(node).display") == 'grid'
        assert posts == [url+path+'/advisor']
        assert '19 of 19 randomized matched searches tied' in box.inner_text()
        assert 'Missing evidence' in box.inner_text() and 'Failed checks' in box.inner_text()
        box.screenshot(path=tmp_path/'advisor.png')
        box.get_by_text('Evidence · stress + limits', exact=True).click()
        assert '"net_cents": 0' in box.locator('details[open] pre').inner_text()
        with page.expect_download() as download:
            box.get_by_text('Download verified explanation').click()
        download.value.save_as(tmp_path/'receipt.json')
        result = json.loads((tmp_path/'receipt.json').read_text())
        source = tmp_path/'program.zip'
        source.write_bytes(archive)
        assert check(source, tmp_path/'receipt.json') == result['receipt_sha256']
        altered = {**result, 'statements': result['statements'][:-1]}
        del altered['receipt_sha256']
        altered['receipt_sha256'] = digest(altered)
        invalid = tmp_path/'changed.json'
        invalid.write_text(json.dumps(altered))
        with pytest.raises(ValueError):
            check(source, invalid)
        assert result['summary_sha256'] == digest(result['summary'])
        assert result.pop('receipt_sha256') == digest(result)
        assert result['summary']['claims']['choice']['final'] == 'cash'
        assert result['summary']['claims']['stress']['trades'] == 0
        assert client.get(path+'/downloads/zip').content == archive
        assert client.get(API).json()['total'] == 1 and not errors
        page.close()
