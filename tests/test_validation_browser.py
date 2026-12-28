"""AT14. Post-run independent arithmetic and unblinding on exported evidence."""
import csv
from decimal import Decimal as D
from hashlib import sha256
import json
from math import sqrt
import os
from pathlib import Path
from zipfile import ZipFile

from test_discovery_browser import server, browser, playwright
from test_research_sessions import API
from session_fixtures import wait_for
from validation_bank import LABELS,source,upload


def interval(count,n):
    z=1.95996398454
    p=count/n
    center=(p+z*z/(2*n))/(1+z*z/n)
    half=z*sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n)
    return dict(events=count,denominator=n,wilson95=[max(0,center-half),min(1,center+half)])


def inspect(file,data,changed):
    with ZipFile(file) as z:
        report=json.loads(z.read('report.json'))
        for k,v in report['files'].items():
            assert sha256(z.read(k)).hexdigest()==v['sha256']
        runs=list(csv.DictReader(z.read('executions.csv').decode().splitlines()))
    summary=report['summary']
    assert len(runs)==summary['counts']['native']==114
    rows=list(csv.DictReader(data.decode().splitlines()))
    # Hand path law for this generator only. Missing break means no trade.
    for r in runs:
        first=(int(r['fold'])-1)*16+{'fit':0,'inner_check':6,'reference':12,'outer':12}[r['role']]
        actual=json.loads(r['fills'])
        expected=[]
        for day in range(first,first+4):
            session=rows[day*55:(day+1)*55]
            if D(session[30]['Close'])<=99:
                continue
            stop=D('99.25')-D(r['stop_ticks'])/4
            exit_price=stop if D(session[32]['Low'])<=stop else D(session[36]['Close'])
            expected.append((exit_price-100)*2-1-int(r['slippage_ticks']))
        assert [D(t['net']) for t in actual]==expected
        assert sum(expected)==D(r['net'])
    outcomes=summary['outcomes']
    assert [r['status'] for r in outcomes]==['abstain','abstain','selected','abstain',
                                            'inconclusive','abstain','abstain','abstain']
    assert D(outcomes[2]['net'])==(-14 if changed else 12)
    assert D(outcomes[2]['stress'])==(-18 if changed else 8)
    decision=next(x for x in report['ledger'] if x['event']=='selection_sealed')
    return summary,decision


def test_validation(browser,tmp_path,monkeypatch):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    out=Path(os.getenv('M6_EVIDENCE',tmp_path/'downloads'))
    out.mkdir(parents=True,exist_ok=False)
    traces={}
    errors=[]
    with server(tmp_path) as (url,c):
        for name,changed in [('A',False),('B',True)]:
            dataset=upload(c,changed)
            raw=source(changed)
            (out/f'SYNTHETIC-bank-{name}.csv').write_bytes(raw)
            page=browser.new_page(viewport=dict(width=1350,height=1080))
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url+'/#research')
            controls=page.locator('#fixed-validation')
            controls.locator('select').select_option(dataset['id'])
            controls.get_by_role('button',name='Preview validation').click()
            start=controls.get_by_role('button',name='Confirm up to 128 replays')
            playwright.expect(start).to_be_visible(timeout=20000)
            if not changed:
                controls.screenshot(path=out/'preview.png')
            with page.expect_response(lambda r:r.url==url+API and r.request.method=='POST') as response:
                start.click()
            sid=response.value.json()['id']
            path=API+'/'+sid
            page.close()
            at_close=c.get(path).json()['status']
            s=wait_for(c,path)
            assert s['status']=='complete' and s['usage']['verified']==114 and s['usage']['released']==14
            page=browser.new_page(viewport=dict(width=1350,height=1080))
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url+'/#jobs?kind=research_session')
            page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
            page.get_by_role('link',name='Open research session').click()
            panel=page.locator('#fixed-sessions')
            playwright.expect(panel).to_contain_text('1 of 8 folds')
            panel.screenshot(path=out/f'{name}.png')
            for label,suffix in [('Download ZIP','.zip'),('Outcomes CSV','-outcomes.csv'),('Executions CSV','-executions.csv')]:
                with page.expect_download() as download:
                    panel.get_by_role('link',name=label).click()
                download.value.save_as(out/(name+suffix))
            page.set_viewport_size(dict(width=390,height=844))
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.close()
            archive=out/(name+'.zip')
            assert sha256(archive.read_bytes()).hexdigest()==s['checks']['analysis.zip']
            summary,seal=inspect(archive,raw,changed)
            if not changed:
                first=seal
            else:
                for key in ('decisions','training','selection_sha256'):
                    assert first[key]==seal[key]
                assert first['assessment_binding']!=seal['assessment_binding']
            traces[name]=dict(id=sid,at_close=at_close,engine=s['engine'],procedure=s['procedure_sha256'],
                checks=s['checks'],usage=s['usage'],summary=summary,start=s['created_at_utc'],end=s['finished_at_utc'])
    with server(tmp_path) as (url,c):
        for name,t in traces.items():
            path=API+'/'+t['id']
            assert c.get(path+'/downloads/zip').content==(out/(name+'.zip')).read_bytes()
    assert not errors
    chosen={label:bool(r['members']) for label,r in zip(LABELS,first['decisions'],strict=True)}
    rates=dict(false_alerts=interval(sum(v for k,v in chosen.items() if k.startswith('null')),4),
               missed_positives=interval(int(not chosen['positive']),1))
    (out/'sessions.json').write_text(json.dumps(dict(sessions=traces,unblinded=chosen,rates=rates),indent=2))


def test_campaign_review(browser,tmp_path,monkeypatch):
    from test_validation_bindings import campaign_review
    out=Path(os.getenv('M6_REVIEW',tmp_path/'downloads'))
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    monkeypatch.delenv('ALPHAQUEST_CODEX_CLI',raising=False)
    with monkeypatch.context() as patch:
        patch.setenv('M6_CAMPAIGN',str(out))
        campaign_review(tmp_path,patch)
    with server(tmp_path) as (url,c):
        page=browser.new_page(viewport=dict(width=1350,height=1080))
        page.goto(url+'/#research')
        panel=page.locator('#fixed-validation')
        panel.get_by_text('Review a synthetic campaign').click()
        panel.locator('input').fill(json.loads((out/'development.json').read_bytes())['workflow'])
        for kind,label,expected in [('development','Review IS choices','all branches available'),
                                    ('assessment','Review frozen assessment','4 frozen members')]:
            panel.get_by_role('button',name=label).click()
            playwright.expect(panel.locator('.campaign-review strong')).to_contain_text(expected)
            panel.screenshot(path=out/(kind+'.png'))
            with page.expect_download() as download:
                panel.get_by_role('link',name='Download review JSON').click()
            assert download.value.path().read_bytes()==(out/(kind+'.json')).read_bytes()
        page.close()
