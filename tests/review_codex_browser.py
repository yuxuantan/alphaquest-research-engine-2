"""Explicit operator-run synthetic review. Excluded from ordinary test discovery."""
import os
import pytest

from test_backtests_browser import browser, playwright
from test_session_planner_browser import review


@pytest.mark.skipif(os.getenv('M21_ALLOW_CODEX')!='synthetic-two-turns',
                    reason='Requires explicit approval of ChatGPT usage for synthetic review')
def test_signed_in_comparison(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    review(browser,tmp_path,monkeypatch,comparison='signed-in Codex')
