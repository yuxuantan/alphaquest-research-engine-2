"""AT13. Genuine synthetic Campaign and reserved owner journeys, no planner grants."""
import json
import os
from pathlib import Path
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest.research import ResearchConflict
from alphaquest.research_access import final_authorization, source_identity
from test_research_access import upload,reservation_request
from test_research_sessions import API
from test_campaign_oos import frozen_workflow,run_oos
from test_campaign_monte_carlo import wait_analysis


def test_token(tmp_path):
    with TestClient(create_app(tmp_path/'datasets.sqlite3')) as c:
        data=upload(c,'UTC')
        url='/api/datasets/'+data['id']+'/research-reservations'
        body=reservation_request()
        saved=c.post(url,json=body).json()
        guard=c.app.state.research_access
        guard.bind(saved['id'],'p')
        args=dict(procedure_sha256='p',application_id=uuid4().hex,selection_seal_sha256='s',
                  source=source_identity(data),allowed_package_sha256=['a','b'])
        access=guard.authorize_final(saved['id'],**args)
        assert guard.authorize_final(saved['id'],**args)==access
        for change in [dict(application_id=uuid4().hex),dict(procedure_sha256='q'),dict(allowed_package_sha256=['a'])]:
            with pytest.raises(ResearchConflict):
                guard.authorize_final(saved['id'],**{**args,**change})
        window=dict(sessions=saved['sessions'])
        with final_authorization('wrong'),pytest.raises(ResearchConflict):
            guard.observe(data,window)
        with final_authorization(access['token_id']):
            guard.observe(data,window)
            for source,scope in [(dict(data,id='another'),window),(data,dict(sessions=['2026-01-06']))]:
                with pytest.raises(ResearchConflict):
                    guard.observe(source,scope)
        with pytest.raises(ResearchConflict):
            guard.check_development(data,window)
        assert c.post(url,json=dict(body,request_id=uuid4().hex)).status_code==409


def test_campaign(tmp_path,monkeypatch):
    campaign_review(tmp_path,monkeypatch)


def campaign_review(tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    with TestClient(create_app(tmp_path/'datasets.sqlite3')) as c:
        data,workflow=frozen_workflow(c)
        wid=workflow['id']
        url=API+'/campaign-review/'+wid+'/'
        r=c.get(url+'development')
        assert r.status_code==200,r.text
        initial=r.json()
        assert initial['complete'] and len(initial['branches'])==3
        assert c.get(url+'assessment').status_code==409
        job,_=run_oos(c,workflow)
        path='/api/campaign-workflows/'+wid+'/oos/monte-carlo/run'
        analysis=c.post(path,json={'job_id':job['id']})
        assert analysis.status_code==202,analysis.text
        wait_analysis(c,analysis.json()['id'])
        result=c.get(url+'assessment')
        assert result.status_code==200,result.text
        report=result.json()
        assert len(report['members'])==len(report['monte_carlo']['members'])==4
        assert [x['parameters'] for x in report['members']]==job['candidate_parameters']
        assert c.get(url+'development').json()==initial
        assert c.app.state.campaign_workflows.get(wid)['narrow']==workflow['narrow']
        if os.getenv('M6_CAMPAIGN'):
            directory=Path(os.environ['M6_CAMPAIGN'])
            directory.mkdir(exist_ok=False)
            for kind in ('development','assessment'):
                (directory/(kind+'.json')).write_bytes(c.get(url+kind).content)
        from alphaquest import campaign_narrow
        monkeypatch.setattr(campaign_narrow,'POLICY',dict(campaign_narrow.POLICY,version='changed'))
        assert c.get(url+'development').status_code in (409,422)
