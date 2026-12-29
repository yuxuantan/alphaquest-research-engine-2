"""Opt-in, one fresh isolated run per approval. No ordinary test discovery."""
import json
import os
from pathlib import Path

import pytest
from test_overnight_browser import browser,playwright,server,sample,development,launch,wait,export,reopen
from alphaquest.planner_codex import wire
from alphaquest.optimization_cache import digest


def test_signed_session(browser,tmp_path,monkeypatch):
    if os.getenv('M8_CODEX_APPROVAL')!='two-synthetic-turns':
        pytest.skip('Requires fresh operator approval for this transfer')
    out=Path(os.environ['M8_EVIDENCE'])
    out.mkdir(parents=True,exist_ok=False)
    monkeypatch.delenv('M8_CODEX_APPROVAL')
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    errors=[]
    measures={}
    with server(tmp_path) as (url,c):
        source=development(c)
        with sample(tmp_path,measures,'signed'):
            sid=launch(browser,url,out,'signed',source['id'],errors,signed=True)
            report=wait(c,sid)
        s=report['session']
        (out/'signed-capacity.json').write_text(json.dumps(measures,indent=2))
        (out/'signed-turns.json').write_text(json.dumps(s['turns'],indent=2))
        export(c,out,'signed',s)
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI')
    with server(tmp_path) as (url,c):
        assert reopen(browser,url,out,'signed',sid,errors)==report
    assert not errors,errors
    assert s['usage']['turns_requested']==2 and s['usage']['unknown_turns']==0,s['turns']
    for t in s['turns']:
        assert digest(wire(t['context']))==t['request']
    assert s['records']['recipe']['parameters']['stop_ticks']==s['turns'][0]['accepted']['stop_ticks']
    assert s['records']['review']['proposal']['decision']=='estimate'
    assert s['records']['generated']['phases']['funded_is']
    assert s['status']=='complete'
