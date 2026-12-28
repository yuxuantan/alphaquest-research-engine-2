"""Explicit D16 run only. One request per session, never automatically retry."""
import os
from pathlib import Path
import pytest

from test_discovery_browser import browser, review


@pytest.mark.skipif(os.getenv('M3_ALLOW_CODEX')!='two-synthetic-turns', reason='Requires operator authorization')
def test_signed_in_discovery(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    review(browser,tmp_path,Path(os.environ['M3_SIGNED_IN']),'codex')
