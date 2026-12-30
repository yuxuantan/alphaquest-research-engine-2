"""D25 corrective run. No signed mode and no changes to prior roots."""
import os
import sys
import time

from run_endurance import (API, HERE, Portal, capacity, chrome, disabled, evidence, fixture,
                           log, observe, program_launch, save, window)
from review_endurance import continuity, load, lines, read, ts


def partial_readback(folder,ids):
    assert read(folder/'program/morning.zip')['session']['status']=='partial'
    errors=[]
    with Portal(folder/'program','read') as p, chrome(errors) as browser:
        sid=ids['program']
        path=API+'/'+sid
        assert not p.client.get(API+'/settings').json()['enabled']
        assert p.client.post(API+'/preview',json=p.client.get(path).json()['mandate']).status_code==409
        page=browser.new_page(viewport=dict(width=1450,height=1250))
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(p.url+'/#jobs?kind=research_session&q='+sid)
        page.locator(f'#jobs-rows tr[data-job-id="{sid}"] a').click()
        page.get_by_role('link',name='Open research session').click()
        view=page.locator('#program-report')
        view.get_by_text('Incomplete research program',exact=True).wait_for()
        view.get_by_text('Verify evidence and readiness').click()
        view.get_by_text('Evidence verified · release pending').wait_for()
        page.locator('#fixed-sessions .panel').screenshot(path=p.root/'partial.png')
        with page.expect_download() as download:
            view.get_by_role('link',name='Program ZIP').click()
        dest=p.root/'partial.zip'
        download.value.save_as(dest)
        assert dest.read_bytes()==(p.root/'morning.zip').read_bytes()
        page.close()
        assert not errors
        log(folder,'partial_readback',sid=sid,unchanged=True)


def repeat(folder):
    folder.mkdir(parents=True)
    capacity(folder,10)
    root=folder/'program'
    root.mkdir()
    errors=[]
    with Portal(root,'offline') as p:
        r=p.client.post('/api/datasets',params=dict(name='SYNTHETIC opposing losses',filename='control.csv',
            symbol='NQ',source_timezone='America/Chicago',tick_size='0.25',point_value='20',
            disclosure='metadata_only'),content=fixture())
        assert r.status_code==201 and r.json()['sha256']=='7c92fff65ff051de494d35db3cf73dc73a064d7d640f1d2493672789c33e5df5'
        with chrome(errors) as browser:
            sid=program_launch(browser,p,r.json()['id'],10)
            log(folder,'program',sid=sid)
        save(folder/'sessions.json',dict(program=sid))
        start=log(folder,'browser_closed',errors=errors)
        observe(folder,[p],start)
        evidence(p,sid)
    log(folder,'browser_reopen')
    disabled(folder,dict(program=sid),'readback')
    log(folder,'finished')


def main():
    if not __debug__ or sys.platform!='darwin':
        raise RuntimeError('Use ordinary Mac Python with assertions enabled.')
    for key in ('D25_CLI','ALPHAQUEST_CODEX_CLI','ALPHAQUEST_QUALIFICATION_SEED_LIBRARY'):
        os.environ.pop(key,None)
    root=HERE.parent/'build'/'d25mac1'
    original=root/'1'
    ids=load(original/'sessions.json')
    events=lines(original/'events.jsonl')
    start,=[e for e in events if e['event']=='browser_closed']
    end,=[e for e in events if e['event']=='observed']
    assert min(end['wall'],end['elapsed'])>=28800
    assert (root/'signed.lock').exists()
    for role,sid in ids.items():
        continuity(original/role,sid,False)
    paused=root/'repeat/1'
    fresh=root/'resumed/1'
    if sys.argv[1:]==['--after-pause']:
        assert (root/'PAUSED.md').is_file()
        assert all(not (root/k).exists() for k in ('resumed','2','3'))
        assert lines(paused/'events.jsonl')[-1]['event']=='browser_closed'
        sid=load(paused/'sessions.json')['program']
        assert read(paused/'program/research_sessions'/sid/'analysis.zip')['session']['status']=='complete'
        repeat(fresh)
    elif sys.argv[1:]==['--repeat-program']:
        assert all(not (root/k).exists() for k in ('repeat','2','3'))
        partial_readback(original,ids)
        if not (original/'opening/readback/download.zip').exists():
            disabled(original,dict(opening=ids['opening']),'readback')
        repeat(root/'repeat/1')
    else:
        assert sys.argv[1:]==['--remaining']
    finished=fresh if fresh.exists() else paused
    assert lines(finished/'events.jsonl')[-1]['event']=='finished'
    if time.time()-ts(start)>=86400 and not (original/'opening/next-night').exists():
        disabled(original,dict(opening=ids['opening']),'next-night')
    if not (root/'2').exists():
        window(root/'2',2)
    assert lines(root/'2/events.jsonl')[-1]['event']=='finished'
    assert time.time()-ts(start)>=86400
    if not (original/'opening/next-night').exists():
        disabled(original,dict(opening=ids['opening']),'next-night')
    if not (root/'3').exists():
        window(root/'3',3)
    assert lines(root/'3/events.jsonl')[-1]['event']=='finished'
    log(root,'complete')


if __name__=='__main__':
    main()
