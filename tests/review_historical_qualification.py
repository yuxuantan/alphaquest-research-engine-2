"""AT41. Audit local D31 exports without opening prices, calling the portal or running a search."""
from collections import Counter
import csv
from decimal import Decimal
from hashlib import sha256
import json
from math import comb, isclose
from pathlib import Path
from random import Random
from statistics import NormalDist, mean, median, stdev
import sys
from zipfile import ZipFile

from review_historical_safeguards import check as review_d29, digest, measured, verify_statistics

DOCS = Path(__file__).resolve().parents[1] / 'docs/autonomous_research'
HOLDS = [3, 5, 7]
TRIALS = 180 + 66*30


def verify_snapshot(root, preview, before):
    source = preview['plan']
    night, mandate, budget = (preview[k] for k in ('night', 'mandate', 'budget'))
    scope, policy = night['scope'], night['qualification']
    assert (root/'protocol.md').read_bytes() == (DOCS/'milestones/D31_historical_qualification.md').read_bytes()
    frozen = json.loads((DOCS/'evidence/D30/matched-preview.json').read_bytes())
    assert preview['engine'] == frozen['engine']
    expected = dict(frozen['night']['qualification'], symbol='NQ', repetitions=999,
                    history=dict(previous=180, fits=66, trials=TRIALS),
                    costs=dict(tick=500, commission=250, base=1, stress=2, severe=3))
    assert policy == expected
    assert night['policy_sha256'] == digest(dict(policy=policy, engine=preview['engine'], scope=scope,
                                                  budget=budget, mandate=mandate))
    assert digest({k:v for k,v in preview.items() if k!='preview_sha256'}) == preview['preview_sha256']
    assert digest({k:v for k,v in preview.items() if k not in ('preview_sha256','experiment_sha256')}) == preview['experiment_sha256']
    assert digest(before['rows']) == before['sha256'] == night['registry']['sha256']
    assert len(before['rows']) == 60 and night['registry']['variations'] == 180
    previous = json.loads((root.parent/'d29/preview.json').read_bytes())
    assert mandate == dict(previous['mandate'], purpose='D31 · Historical NQ qualification against cash · 65 monthly decisions',
                            discovery='qualified', first_month='2017-06', training_end_month='2018-05',
                            controls='matched', null_runs=999, duration_seconds=7200)
    assert source['source_sha256'] == scope['sha256'] == previous['plan']['source_sha256']
    assert source['role'] == 'development_only' and source['is_bars'] == scope['selected_bars'] == 2253136
    assert source['oos_start'] is source['oos_end'] is night['final'] is None
    assert scope['symbol']=='NQ' and scope['walk_forward']=='rolling' and scope['training_months']==12
    assert len(scope['sessions'])==1659 and scope['sessions']==sorted(set(scope['sessions']))
    assert (scope['sessions'][0],scope['sessions'][-1])==('2017-06-01','2023-10-31')
    assert budget['workers']==1 and budget['paths']==999 and budget['executions']==4090000
    assert not budget['calls'] and not budget['prop_executions']


def classify(row, neighbors, count):
    t, v, e = row['training'], row['validation'], row['evidence']
    assert e['blocks'] == count//5
    tail = sum(comb(count//5,i) for i in range(e['positive_blocks'], count//5+1)) / 2**(count//5)
    assert isclose(e['adjusted_tail'], min(1, tail*TRIALS))
    assert sum(e['thirds']) == t['net'] and e['severe_net'] == t['net'] - t['trades']*1000
    regimes = list(e['regimes'].values())
    reject = (max(t['drawdown'], v['drawdown']) > 1500000 or t['trades']>=30 and t['net']<=0
              or v['trades']>=8 and v['net']<=0)
    missing = (t['trades']<30 or v['trades']<8 or count<50 or min(r['trades'] for r in regimes)<5)
    fragile = (tail*TRIALS>.05 or e['lower_per_session']<=0 or sum(x>0 for x in e['thirds'])<2
               or e['thirds'][-1]<=0 or e['best']*2>=t['net'] or e['severe_net']<=0
               or min(neighbors)*2<t['net'] or min(r['net'] for r in regimes)*2 < -t['net']
               or row.get('duplicate_of'))
    return 'REJECT' if reject else 'INCONCLUSIVE' if missing else 'RESEARCH FURTHER' if fragile else 'QUALIFIED FOR REVIEW'


def verify_final_matrix(observed, dates, candidates):
    assert observed['training_days']==dates and set(observed['matrix'])==set(candidates)
    for key, values in observed['matrix'].items():
        c=candidates[key]
        assert len(values)==len(dates) and c['training']['net']==sum(values)
        assert measured(values)['drawdown']==c['training']['drawdown']
        assert c['training_path']==(digest(dict(zip(dates,values))) if any(values) else None)
        block=[sum(values[i:i+5]) for i in range(0,len(values)-4,5)]
        evidence=c['evidence']
        assert sum(v>0 for v in block)==evidence['positive_blocks']
        lower=mean(block)-NormalDist().inv_cdf(1-.05/TRIALS)*stdev(block)/len(block)**.5
        assert isclose(lower/5,evidence['lower_per_session'],abs_tol=1e-8)
    verify_statistics(observed, trials=TRIALS)


def proposals(index, candidates):
    rotating=['compression','sweep','pullback','clock','participation','structure']
    explore=dict(impulse=0,reversion=1)
    for j in range(4):
        explore[rotating[(3*index+j)%6]]=(index+index//2+j)%2
    rank=sorted(explore, key=lambda f:(-candidates[f'explore-{f}-5']['training']['net'],
                                       candidates[f'explore-{f}-5']['training']['drawdown'],f))
    return dict(explore=explore,refine={f:explore[f]+2 for f in rank[:2]},
                challenge={f:1-explore[f] for f in (rank[0],rank[-1])})


def decisions(observed, scope, ledger):
    months=sorted({day[:7] for day in scope['sessions']})
    assert len(months)==77 and months==scope['months']
    events=[e for e in ledger if e['event']=='discovery_pair']
    assert len(events)==198 and len(observed['fits'])==66
    history, trace, monthly, dates = dict(base=[],stress=[]), [], [], []
    totals, families, blockers = Counter(), Counter(), Counter()
    unique, promising, duplicates, weak = set(), 0, 0, 0
    direction, screens, further_reasons = Counter(), Counter(), Counter()
    bounds, tails = [], []
    for i,fit in enumerate(observed['fits']):
        train=[d for d in scope['sessions'] if months[i]<=d[:7]<months[i+11]]
        valid=[d for d in scope['sessions'] if d[:7]==months[i+11]]
        assert (fit['first'],fit['last'])==(train[0],train[-1])
        assert fit['validation_month']==months[i+11] and fit['embargo']==valid[0]
        assert fit['freeze']==digest({k:v for k,v in fit.items() if k not in ('freeze','outer')})
        rows={r['id']:r for r in fit['candidates']}
        assert len(rows)==len(fit['candidates'])==30
        groups=proposals(i,rows)
        for event,(role,choices) in zip(events[3*i:3*i+3],groups.items(),strict=True):
            assert event['fit']==i and (event['first'],event['last'])==(train[0],train[-1])
            assert event['choices']==choices
            for family,design in choices.items():
                key=digest(['intraday-mechanisms-v1',dict(family=family,long=design%2==0,
                                                         lookback=6 if design<2 else 12),HOLDS])
                families[family]+=1
                direction['short' if design%2 else 'long']+=1
                unique.add(key)
                for hold in HOLDS:
                    r=rows[f'{role}-{family}-{hold}']
                    assert (r['design'],r['hold'],r['family'],r['purpose'],r['rule'])==(design,hold,family,role,key)
        eligible=[]
        duplicate_pairs={r['left']:r['right'] for r in fit['similarity'] if r['duplicate']}
        for r in rows.values():
            center=f"{r['purpose']}-{r['family']}-5"
            assert r.get('duplicate_of')==duplicate_pairs.get(center)
            neighbors=[other['training']['net'] for other in rows.values()
                       if other['rule']==r['rule'] and abs(r['hold']-other['hold'])==2]
            expected=classify(r,neighbors,len(train))
            assert r['verdict']==expected and r['eligible']==(expected=='QUALIFIED FOR REVIEW')
            assert r['eligible']==(not r['reasons'])
            if r['eligible']:
                eligible.append(r)
            screens['positive_training']+=r['training']['net']>0
            screens['sign_tail']+=r['evidence']['adjusted_tail']<=.05
            screens['lower_bound']+=r['evidence']['lower_per_session']>0
            screens['positive_and_sufficient']+=int(r['training']['net']>0 and r['validation']['net']>0
                and r['training']['trades']>=30 and r['validation']['trades']>=8)
            if r['training']['net']>0 and r['validation']['net']>0:
                promising+=1
                weak+=int(r['evidence']['lower_per_session']<=0 or r['evidence']['adjusted_tail']>.05)
            bounds.append(r['evidence']['lower_per_session'])
            tails.append(r['evidence']['adjusted_tail'])
            findings=[reason.split(' with ')[0] for reason in r['reasons']]
            blockers.update(findings)
            if expected=='RESEARCH FURTHER':
                further_reasons.update(findings)
                screens['only_adjusted_evidence']+=findings==['Weak evidence over cash after multiplicity adjustment']
        duplicates+=len(duplicate_pairs)
        assert fit['verdicts']==Counter(r['verdict'] for r in rows.values())
        totals.update(fit['verdicts'])
        choice=min(eligible,key=lambda r:(-r['evidence']['lower_per_session'],r['id']),default=None)
        assert fit['selected']==choice and fit['cash']['selected']==(choice is None)
        assert fit['passing']==len(eligible) and fit['cash']['score']==0
        trace.append([fit['freeze'],choice and choice['id']])
        if i==65:
            assert 'outer' not in fit and observed['selected']==trace[-1][1]
            assert observed['best']==max(c['validation']['net'] for c in rows.values())
            assert observed['passing']==len(eligible)
            verify_final_matrix(observed,train,rows)
            break
        out=fit['outer']
        test=[d for d in scope['sessions'] if d[:7]==months[i+12]]
        assert out['month']==months[i+12] and out['days']==test[1:] and out['embargo']==test[0]>valid[-1]
        dates.extend(test[1:])
        for key in history:
            xs=out['daily_'+key]
            assert len(xs)==len(test)-1 and measured(xs)==out[key]
            assert choice or all(x is None for x in xs)
            history[key].extend(xs)
        monthly.append(dict(month=out['month'],selection=choice and choice['id'],passes=len(eligible),
                            trades=out['stress']['trades'],base=out['base']['net'],stress=out['stress']['net'],
                            verdicts=fit['verdicts']))
    assert observed['trace_sha256']==digest(trace)
    assert observed['cash_months']==sum(x['selection'] is None for x in monthly)
    for key,values in history.items():
        assert measured(values)==observed[key]
    for b,t in zip(history['base'],history['stress'],strict=True):
        assert (b is None and t is None) or b is not None and t is not None and b-t==1000
    traded=[(d,x) for d,x in zip(dates,history['stress'],strict=True) if x is not None]
    return traded,dict(monthly=monthly,verdicts=totals,blockers=blockers,families=families,
                       screens=screens,direction=direction,distinct_rules=len(unique),duplicate_grids=duplicates,
                       positive_both=promising,further_reasons=further_reasons,
                       highest_lower_cents=max(bounds),lowest_adjusted_tail=min(tails),
                       positive_both_weak=weak,review_sessions=len(dates))


def controls(root, assessment, ledger, trades):
    obs, paths = assessment['observed'], assessment['nulls']
    assert [r['seed'] for r in paths]==list(range(1,1000))
    assert all(r['method']=='matched' and len(r['trace_sha256'])==64 for r in paths)
    logged=[e for e in ledger if e['event']=='qualification_progress']
    indices=[e['completed'] for e in logged]
    assert indices==sorted(set(indices)) and indices[0]>0 and indices[-1]==999
    assert all(e['sha256']==digest(paths[e['completed']-1]) for e in logged)
    with (root/'trials.csv').open() as stream:
        rows=list(csv.DictReader(stream))
    assert len(rows)==1001 and rows[0]['stage']=='assessment'
    work=0
    for i,(r,export) in enumerate(zip([obs,*paths],rows[1:],strict=True)):
        assert r['executions']==3960+2*(65-r['cash_months'])==int(export['executions'])
        work+=r['executions']
        assert r['base']['trades']==r['stress']['trades']==int(export['trades'])
        assert r['base']['net']-r['stress']['net']==1000*r['base']['trades']
        assert Decimal(export['net_usd'])*100==r['stress']['net']
        assert (int(export['id']),int(export['cash_months']),int(export['passing']))==(i,r['cash_months'],r['passing'])
        if i:
            assert export['method']=='matched' and int(export['seed'])==i
            # Reverse the stressed friction, flip gross once per session, then pay the same costs.
            paired=sum(Random(f'offline-qualification-v1/matched/{i}/{day}').choice([-1,1])*(net+2500)-2500
                       for day,net in trades)
            assert paired==r['paired_net']==int(export['paired_net_cents'])
    assert work==assessment['executions']==int(rows[0]['executions'])
    assert set(assessment['comparisons'])=={'matched'}
    comparison=assessment['comparisons']['matched']
    for key,metric in [('outer_stress',lambda r:r['stress']['net']),('passing',lambda r:r['passing']),
                       ('best_validation',lambda r:r['best'])]:
        hits=sum(metric(r)>=metric(obs) for r in paths)
        assert comparison[key]==dict(observed=metric(obs),at_least=hits,plus_one=(hits+1)/1000)
    net=obs['stress']['net']
    other=[p['stress']['net'] for p in paths]
    fixed=[p['paired_net'] for p in paths]
    paired_tail=(1+sum(n>=net for n in fixed))/1000
    assert comparison['paired']==dict(median=median(fixed),plus_one=paired_tail)
    assert comparison['median_stress']==median(other) and comparison['positive']==sum(x>0 for x in other)
    assert comparison['median_cash']==median(r['cash_months'] for r in paths)
    assert comparison['with_passes']==sum(r['passing']>0 for r in paths)
    reject=net<=0 or comparison['outer_stress']['plus_one']>.05 or paired_tail>.05 or median(fixed)>=net
    assert assessment['review']['verdict']==('REJECT' if reject else 'INCONCLUSIVE')
    assert not assessment['review']['release']
    return dict(comparison=comparison,verified=work,control_min=min(other),control_max=max(other),
                distinct_control_traces=len({r['trace_sha256'] for r in paths}),
                distinct_best_validation=len({r['best'] for r in paths}),
                controls_cash_only=sum(p['cash_months']==65 for p in paths),
                controls_equal=sum(v==net for v in other),controls_invested_months=sum(65-r['cash_months'] for r in paths))


def check(root):
    def load(name):
        return json.loads((root/name).read_bytes())
    before,after,preview=load('before.json'),load('after.json'),load('preview.json')
    verify_snapshot(root,preview,before)
    with ZipFile(root/'program.zip') as archive:
        assert sorted(archive.namelist())==['report.json','trials.csv']
        for name in archive.namelist():
            assert archive.read(name)==(root/name).read_bytes()
    report,ready,accepted=load('report.json'),load('readiness.json'),load('accepted.json')
    auth=load('authorization.json')
    assert auth['mandate']==preview['mandate'] and auth['confirmed_executions']==preview['budget']['executions']
    assert auth['preview_sha256']==preview['preview_sha256'] and auth['request_id']==accepted['request_id']
    s=report['session']
    assert report['files']['trials.csv']['sha256']==sha256((root/'trials.csv').read_bytes()).hexdigest()
    assert ready['seal']==sha256((root/'report.json').read_bytes()).hexdigest()
    assert ready['session']==s['id']==accepted['id']==report['id']
    assert s['status']=='complete' and ready['integrity']=='verified' and ready['operational'] and ready['reconciled']
    assert not ready['release'] and not report['review']['release'] and ready['observation'] is None
    assert all(s[k]==accepted[k]==v for k,v in preview.items())
    usage=s['usage']
    assert not any(usage[k] for k in ('calls','turns_requested','overrun_seconds','uncertain','economic_units_reserved'))
    assert not s['turns'] and Decimal(usage['external_usd'])==0
    a=s['records']['assessment']
    obs=a['observed']
    traded,review=decisions(obs,s['night']['scope'],report['ledger'])
    comparison=controls(root,a,report['ledger'],traded)
    assert comparison['verified']==usage['verified']==ready['verified']
    assert usage['verified']+usage['released']==preview['budget']['executions']
    assert digest(after['rows'])==after['sha256'] and len(after['rows'])==720
    assert before==load('../d29/after.json') and all(x in after['rows'] for x in before['rows'])
    current=[x for x in after['rows'] if x['session']==s['id']]
    assert len({(x['fit'],x['rule']) for x in current})==len(current)==660
    for x in current:
        f=obs['fits'][x['fit']]
        assert x['source']==s['plan']['source_sha256'] and x['seal']==ready['seal']
        assert x['outcome']==f['outcomes'][x['rule']]
        assert x['paths']==[c['training_path'] for c in f['candidates'] if c['rule']==x['rule']]
    previous=review_d29(root.parent/'d29')
    overlap=review['monthly'][-12:]
    assert [r['month'] for r in previous['monthly']]==[r['month'] for r in overlap]
    return dict(session=s['id'],unit='USD cents',elapsed_seconds=usage['elapsed_seconds'],unused=usage['released'],
                review=a['review'],cash_months=obs['cash_months'],base=obs['base'],stress=obs['stress'],
                dsr=obs['dsr']['value'],pbo=obs['pbo']['value'],final_selection=obs['selected'],
                overlap=dict(prior_stress=previous['stress']['net'],prior_trades=previous['stress']['trades'],
                             current_stress=sum(r['stress'] for r in overlap),current_trades=sum(r['trades'] for r in overlap)),
                **comparison,**review)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Verification requires Python assertions.')
    print(json.dumps(check(Path(sys.argv[1])),indent=2))
