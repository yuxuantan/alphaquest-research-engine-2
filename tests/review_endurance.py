"""Independent D25 arithmetic and continuity checks. Standard library only."""
from collections import Counter
import csv
from datetime import datetime
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from review_economic_evidence import complementary, ledger, phase_rows
from review_market_results import read
from review_program_results import check as program_check


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def lines(path):
    return [json.loads(s) for s in path.read_text().splitlines()]


def ts(point):
    return datetime.fromisoformat(point['utc']).timestamp()


def continuity(root,sid,broken):
    capture=load(root/'heartbeat.json')
    points=capture['history']
    summary=capture['summary']
    assert digest(summary)==capture['seal'] and summary['duration']==28800
    prior=None
    gaps=[]
    first=points[0]
    for i,p in enumerate(points,1):
        assert p['session']==sid and p['sequence']==i and p['previous']==prior
        prior=digest(p)
        if broken and i==len(points):
            assert p['owner']!=first['owner'] and p['status']=='interrupted'
            break
        assert p['owner']==first['owner']
        gap=p['monotonic']-points[max(0,i-2)]['monotonic']
        gaps.append(gap)
        elapsed=p['monotonic']-first['monotonic']
        wall=ts(p)-ts(first)
        assert 0<=gap<=90 and abs(wall-elapsed)<=5
    assert prior==summary['head'] and len(points)==summary['sequence']
    assert summary['status']==('interrupted' if broken else 'observed')
    assert broken or min(elapsed,wall)>=28800
    return dict(status=summary['status'],samples=len(points),max_gap=max(gaps),wall=wall,elapsed=elapsed)


def balances(root):
    sealed=read(root/'morning.zip')
    top=sealed['session']
    reports={}
    requests=set()
    trials=set()
    phases=set()
    for path in (root/'research_sessions').glob('*/analysis.zip'):
        r=read(path)
        s=r['session']
        sid=s['id']
        assert path.parent.name==sid and sid not in reports and s['request_id'] not in requests
        requests.add(s['request_id'])
        reports[sid]=r
        assert s['deadline_utc']==top['deadline_utc'] and s['engine']==top['engine']
        assert s['cutoff_utc']==top['cutoff_utc']
        assert [e['sequence'] for e in r['ledger']]==list(range(1,s['revision']+1))
        assert all(e['at_utc']<s['cutoff_utc'] for e in r['ledger']
                   if e['event'].endswith(('_reserved','dispatched')))
        u,b=s['usage'],s['budget']
        assert not u['uncertain'] and not u['overrun_seconds'] and D(u['external_usd'])==0
        if s['action']!='event_study':
            assert u['released']>=0 and u['verified']+u['released']==b['executions']
        if 'night' in s:
            values=s['records'].values()
            assert sum(x.get('executions',0) for x in values)==u['verified']
            assert sum(x.get('units',0) for x in values)==u['economic_units_reserved']<=b['prop_executions']
            assert len(s['turns'])==u['calls']<=b['calls']
            assert len([x for x in r['ledger'] if x['event']=='turn_reserved'])==u['calls']
            for x in values:
                for proof in x.get('proofs',[]):
                    assert proof['id'] not in phases
                    phases.add(proof['id'])
        if 'trials' in r:
            assert len(r['trials'])==u['verified']==3
            for item in r['trials']:
                rid=item['run_id']
                assert rid not in trials and rid==s['dispatches'][str(item['trial'])]
                trials.add(rid)
    assert reports[top['id']]==sealed
    linked={top['id']}
    for sid,r in reports.items():
        for item in r['session'].get('records',{}).values():
            if 'child' in item:
                cid=item['child']
                assert cid not in linked and reports[cid]['session']['parent_night']==sid
                linked.add(cid)
                read(root/'research_sessions'/cid/'analysis.zip',item['seal'])
    assert linked==set(reports)
    reservations=load(root/'reservations.json')
    assert len(reservations)==len(reports) and {x[0] for x in reservations}==linked
    for sid,kind,count in reservations:
        assert count==reports[sid]['session']['budget']['executions']
    return dict(children=len(linked)-1,trials=len(trials),proofs=len(phases),usage=top['usage'],
                max_executions=top['budget']['executions'],max_work=top['budget']['prop_executions'])


def rows(z,name):
    return list(csv.DictReader(z.read(name+'.csv').decode('utf-8-sig').splitlines()))


def opening(root,n):
    report=read(root/'morning.zip')
    s=report['session']
    records=s['records']
    u=s['usage']
    assert s['status']==('partial' if n==3 else 'complete')
    assert u['studies_run']==2 and u['verified']=={1:115,2:0,3:1}[n]
    assert u['economic_units_reserved']==(50515 if n==1 else 0)
    assert u['calls']==(0 if n==2 else 2) and u['unknown_turns']==int(n==3)
    result={}
    with ZipFile(root/'opening-continuation.zip') as z:
        events=[e for e in rows(z,'events') if e['horizon']=='5']
        assert len(events)==12
        for e in events:
            for prefix in ('','control_'):
                net=D(e[prefix+'endpoint'])-D(e[prefix+'entry'])-D('.5')
                assert net==D(e[prefix+'net'])
            assert D(e['net'])-D(e['control_net'])==D(e['difference'])==(0 if n==2 else 149)
    if n==2:
        assert not report['review']['shortlist']
        assert records['continuation']['result']=='rejected' and records['generated']['result']=='abstain'
        return dict(pairs=12,difference=0)
    with ZipFile(root/'opening-recipe.zip') as z:
        trades=rows(z,'trades')
        cash=[(D(t['exit_fill_price'])-D(t['entry_fill_price']))*2-1 for t in trades]
        assert cash==[299]*12 and sum(cash)==D(records['recipe']['net_usd'])
        result.update(pairs=12,difference=149,net=sum(cash))
    turns=s['turns']
    assert [t['context']['task'] for t in turns]==['design','review']
    assert records['recipe']['parameters']['stop_ticks']==turns[0]['accepted']['stop_ticks'] in (2,3,4)
    if n==3:
        first=load(root.parent/'study.json')
        assert first['deadline']==s['deadline_utc'] and first['proof']==records['continuation']
        assert s['generation']==3 and records['review']['result']=='interrupted'
        assert records['generated']['result']=='abstain' and not report['review']['shortlist']
        assert sha256((root/'morning.zip').read_bytes()).hexdigest()==load(root.parent/'publication.json')['archive']
        return result
    assert u['turns_requested']==2 and turns[1]['accepted']['decision']=='estimate'
    assert sum(t['tokens']['inputTokens']+t['tokens']['outputTokens'] for t in turns)==u['reported_tokens']
    assert report['review']['shortlist']==['recipe']
    with ZipFile(root/'opening-validation.zip') as z:
        executions=rows(z,'executions')
        assert len(executions)==114
        for row in executions:
            assert sum(D(t['net']) for t in json.loads(row['fills']))==D(row['net'])
        for key,total in [('net',12),('stress',8),('reference',5)]:
            assert sum(D(x[key]) for x in rows(z,'outcomes'))==total==D(records['validation']['validation'][key])
    for stage in ('generated','qualified','contribution'):
        item=records[stage]
        view=load(root/f'opening-{stage}.json')
        assert view['mandate']['id']==item['economic_id'] and view['mandate']['maximum_work']==item['units']
        assert view['mandate']['preview_sha256']==item['preview']
        details=result[stage]={}
        for i,proof in enumerate(item['proofs']):
            path=root/f'opening-{stage}-{i}.zip'
            assert sha256(path.read_bytes()).hexdigest()==proof['archive_sha256']
            with ZipFile(path) as z:
                assert z.testzip() is None and sha256(z.read('report.json')).hexdigest()==proof['sha256']
                if stage=='contribution':
                    result[stage]=ledger(z,view['contribution'])
                    continue
                phase=json.loads(z.read('report.json'))['phase']
                block=view['phases'][phase]
                role='is' if block['is']['proof']==proof else 'oos'
                part=block[role]
                assert part['proof']==proof
                details[phase+'_'+role]=phase_rows(z,phase,part)
                if role=='oos':
                    assert part['candidates'][0]['frozen_candidate_id']==block['is']['candidates'][0]['candidate_id']
                    q=part['candidates'][0]['prop_qualification']
                    assert q['status']=='GO' and q['forward_execution']['status']=='PENDING'
                    details[phase+'_checks']=complementary(z,phase,part)
    assert result['generated']['evaluation_is'][0]['cost']==178
    assert result['generated']['funded_is'][0]['received']==34500
    assert result['generated']['funded_is'][0]['pending']==9000
    for role,wins,total in [('is',15,34000),('oos',16,53000)]:
        assert result['qualified']['evaluation_'+role][0]['passed']==wins
        assert result['qualified']['funded_'+role][0]['received']==total
    return result


def review(folder):
    n=int(folder.name)
    ids=load(folder/'sessions.json')
    partial=n==1 and 'opening' in ids
    events=lines(folder/'events.jsonl')
    sampled=lines(folder/'samples.jsonl')
    start,=[x for x in events if x['event']=='browser_closed']
    end,=[x for x in events if x['event']=='observed']
    assert not start['errors'] and not any(x['event']=='pageerror' for x in events)
    assert [x['code'] for x in events if x['event']=='exit']==([71,72,73] if n==3 else [])
    assert all(x['code']==0 for x in events if x['event']=='shutdown')
    assert len([e for e in events if e['event']=='readback' and e['unchanged'] and e['disabled']])==len(ids)-partial
    if partial:
        assert any(e['event']=='partial_readback' and e['unchanged'] for e in events)
    previous=start
    max_gap=0
    for point in sampled:
        wall=ts(point)-ts(start)
        elapsed=point['mono']-start['mono']
        gap=point['mono']-previous['mono']
        assert 0<=gap<=90 and abs(wall-elapsed)<=5
        max_gap=max(max_gap,gap)
        previous=point
    assert min(wall,elapsed)>=28800
    result=dict(start=start,end=end,wall=wall,elapsed=elapsed,max_gap=max_gap,samples=len(sampled),
                cpu=sampled[-1]['tree_cpu']-sampled[0]['tree_cpu'],peak_rss=max(x['rss'] for x in sampled),
                peak_processes=max(len(x['processes']) for x in sampled),
                min_available=min(x['available'] for x in sampled),
                min_free=min(x['free'] for x in sampled),retained=[x['retained'] for x in sampled if 'retained' in x][-1])
    seconds=[]
    waits=[]
    for role in ids:
        report=read(folder/role/'morning.zip')
        finish=datetime.fromisoformat(report['session']['finished_at_utc']).timestamp()
        seconds.append(finish-ts(start))
        if role=='opening' and n==1:
            for i,e in enumerate(report['ledger']):
                if e['event']=='turn_reserved':
                    a,b=[datetime.fromisoformat(x['at_utc']).timestamp() for x in report['ledger'][i:i+2]]
                    waits.append(b-a)
    active=max(seconds)
    result.update(active=active,idle=wall-active,external=sum(waits),
                  hour_eight=active>=7*3600,mean_cores=result['cpu']/elapsed,
                  active_cpu_sample=max(x['tree_cpu'] for x in sampled if x['wall']<=active)-sampled[0]['tree_cpu'])
    for role,sid in ids.items():
        root=folder/role
        download='partial.zip' if partial and role=='program' else 'readback/download.zip'
        assert (root/'morning.zip').read_bytes()==(root/download).read_bytes()
        assert read(root/'morning.zip')['id']==sid
        result[role]=dict(heartbeat=continuity(root,sid,n==3 and role=='opening'),**balances(root))
    if 'opening' in ids:
        result['opening']['arithmetic']=opening(folder/'opening',n)
    root=folder/'program'
    ready=load(root/'readiness.json')
    if partial:
        assert not ready['operational'] and not ready['elapsed_window'] and ready['reconciled']
        assert ready['verified']==48 and ready['phases']==24
        result['program'].update(arithmetic=program_check(root,partial_rounds=4),designs=8,
                                 phases=24,assessment='missing')
        return result
    assert ready['elapsed_window'] and ready['operational'] and ready['reconciled'] and not ready['release']
    plan=read(root/'morning.zip')['session']
    rounds=2 if n==3 else 10
    assert rounds==plan['night']['comparisons']==plan['night']['rounds']
    assert ready['verified']==12*rounds and ready['grids']==4*rounds
    if rounds==10:
        exhausted=load(root/'exhaustion.json')
        assert exhausted['status']==409 and 'No pair' in str(exhausted)
    audit=program_check(root)
    assessment=plan['records']['assessment']
    if n!=1:
        assert not audit['shortlist'] and not ready['phases'] and not plan['usage']['economic_units_reserved']
        assert all(not f['plan']['selected'] for f in assessment['folds'])
    else:
        for fold in assessment['folds']:
            candidates=fold['plan']['candidates']
            for w,expected in [({'R1-momentum_2':4},1700),({'R1-momentum_2':3,'R1-reclaim_2':1},1415)]:
                row,=[r for r in candidates if r['weights']==w]
                assert D(row['train']['drawdown'])==expected
    result['program'].update(arithmetic=audit,designs=rounds*2,
        exclusions=[2*i for i in range(rounds)],phases=ready['phases'],
        reasons=Counter(b for r in assessment['ranking'] for b in r['blockers']),
        comparisons=[len(f['plan']['candidates']) for f in assessment['folds']])
    return result


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    for arg in sys.argv[1:]:
        print(json.dumps(review(Path(arg)),indent=2,default=str))
