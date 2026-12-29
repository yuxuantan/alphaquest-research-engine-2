"""Reopen an existing D24 library, without making another model request."""
import json
from pathlib import Path
import os
from zipfile import ZipFile

from test_research_program_browser import browser,server,readback


def test_reopen(browser,monkeypatch):
    root=Path(os.environ['D24_REOPEN']).resolve(strict=True)
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(root))
    with ZipFile(root/'morning.zip') as z:
        session=json.loads(z.read('report.json'))['session']
    errors=[]
    with server(root) as (url,c):
        readback(browser,url,session['id'],root,errors,6*session['night']['rounds'])
        assert (root/'download.zip').read_bytes()==(root/'morning.zip').read_bytes()
        assert not errors,errors
