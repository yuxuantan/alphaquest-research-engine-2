"""AT35. Read private portal exports and verify the fixed D29 protocol without launching work."""
import csv
from decimal import Decimal
from hashlib import sha256
from itertools import combinations
import json
from math import e, erf, isclose, sqrt
from pathlib import Path
from statistics import NormalDist, mean, median
import sys
from zipfile import ZipFile


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def measured(daily):
    net = peak = drawdown = trades = 0
    for value in daily:
        if value is not None:
            trades += 1
            net += value
        peak = max(peak, net)
        drawdown = max(drawdown, peak-net)
    return dict(net=net, trades=trades, drawdown=drawdown)


def verify_statistics(observed, trials=180):
    matrix = observed['matrix']
    dsr, pbo = observed['dsr'], observed['pbo']
    assert dsr['trials'] == trials
    n = len(observed['training_days'])
    assert n > 30 and all(len(xs) == n for xs in matrix.values())

    def sample_sd(xs):
        center = mean(xs)
        return sqrt(sum((x-center)**2 for x in xs)/(len(xs)-1))

    ratios = {k: mean(xs)/sample_sd(xs) for k, xs in matrix.items() if sample_sd(xs)}
    for k, value in ratios.items():
        assert isclose(value, dsr['ratios'][k], abs_tol=1e-10)
    if len(ratios) > 1 and sample_sd(list(ratios.values())):
        assert ratios[dsr['best']] == max(ratios.values())
        series = matrix[dsr['best']]
        sr = max(ratios.values())
        center = mean(series)
        spread = sample_sd(series)*sqrt((n-1)/n)
        z = [(v-center)/spread for v in series]
        upper = NormalDist().inv_cdf
        g = 0.5772156649015329
        hurdle = sample_sd(list(ratios.values()))*((1-g)*upper(1-1/trials)+g*upper(1-1/(trials*e)))
        variance = 1-mean(x**3 for x in z)*sr+(mean(x**4 for x in z)-1)*sr*sr/4
        expected = (1+erf((sr-hurdle)*sqrt((n-1)/(2*variance))))/2
        assert isclose(expected, dsr['value'], abs_tol=1e-10)
    else:
        assert dsr['value'] is None

    size = n//8
    assert size == pbo['block_size']
    if len(set(map(tuple, matrix.values()))) <= 1:
        assert pbo['value'] is None
        return
    losses = []
    for inside in combinations(range(8), 4):
        training, test = {}, {}
        for k, xs in matrix.items():
            training[k] = sum(x for i,x in enumerate(xs[:8*size]) if i//size in inside)
            test[k] = sum(xs[:8*size])-training[k]
        winners = [k for k in training if training[k] == max(training.values())]
        # Strictly below middle rank, with equal scores receiving the same rank.
        losses.append(mean(sum(v > test[k] for v in test.values()) >
                           sum(v < test[k] for v in test.values()) for k in winners))
    assert len(pbo['splits']) == len(losses) == 70
    assert isclose(mean(losses), pbo['value'])


def verify_fits(session, observed, events):
    scope = session['night']['scope']
    days = scope['sessions']
    months = sorted(set(d[:7] for d in days))
    assert len(days) == 518 and len(months) == 24 and days == sorted(set(days))
    assert days[0] == '2021-11-01' and days[-1] == '2023-10-31'
    assert len(observed['fits']) == 13
    history = dict(base=[], stress=[])
    reviews = []
    pairs = [event for event in events if event['event']=='discovery_pair']
    assert len(pairs) == 26
    for i, f in enumerate(observed['fits']):
        training = [d for d in days if d[:7] in months[i:i+11]]
        valid = [d for d in days if d[:7] == months[i+11]]
        assert f['first'] == training[0] and f['last'] == training[-1]
        assert f['validation_month'] == months[i+11] and f['embargo'] == valid[0]
        assert f['freeze'] == digest({k:v for k,v in f.items() if k not in ('outer','freeze')})
        assert observed['trace'][i]['freeze'] == f['freeze']
        first, second = pairs[2*i:2*i+2]
        for event in (first, second):
            assert event['fit'] == i and event['first'] == training[0] and event['last'] == training[-1]
        assert first['choices'] == dict(breakout=10, rejection=11)
        candidates = {r['id']:r for r in f['candidates']}
        assert len(candidates) == len(f['candidates']) == 12
        for family, design in first['choices'].items():
            center = candidates[f'1-{family}-5']['training']
            predicted = (design+10 if center['trades'] < 20 else
                         design+120 if center['net'] > 0 else 21-design)
            assert second['choices'][family] == predicted
            for number, event in enumerate((first, second), 1):
                for hold in (3,5,7):
                    c = candidates[f'{number}-{family}-{hold}']
                    assert (c['family'],c['design'],c['hold']) == (family,event['choices'][family],hold)
        eligible = []
        for c in candidates.values():
            early, later = c['training'], c['validation']
            approved = (early['trades'] >= 20 and early['net'] > 0 and early['drawdown'] <= 1500000
                        and later['trades'] >= 3 and later['net'] > 0)
            assert c['eligible'] == approved
            if approved:
                eligible.append(c)
        assert len(eligible) == f['passing']
        choice = min(eligible, key=lambda c:(-c['validation']['net'], -c['training']['net'], c['id']), default=None)
        assert f['selected'] == choice
        if i == 12:
            assert 'outer' not in f and observed['training_days'] == training
            assert observed['passing'] == f['passing']
            assert observed['best'] == max(c['validation']['net'] for c in candidates.values())
            for k, xs in observed['matrix'].items():
                row = candidates[k]
                assert row['training_path'] == (digest(dict(zip(training,xs))) if any(xs) else None)
                assert row['training']['net'] == sum(xs)
                assert row['training']['drawdown'] == measured(xs)['drawdown']
            break
        outer = f['outer']
        dates = [d for d in days if d[:7] == months[i+12]]
        assert outer['days'] == dates[1:] and outer['embargo'] == dates[0] > valid[-1]
        for cost in history:
            values = outer['daily_'+cost]
            assert len(values) == len(dates)-1 and measured(values) == outer[cost]
            if not choice:
                assert all(x is None for x in values)
            history[cost].extend(values)
        reviews.append(dict(month=outer['month'],passes=f['passing'],design=choice and choice['design'],
                            selection=choice and choice['id'],trades=outer['stress']['trades'],
                            base=outer['base']['net'],stress=outer['stress']['net']))
    for cost in history:
        assert measured(history[cost]) == observed[cost]
    for base, stress in zip(history['base'], history['stress']):
        assert (base is None and stress is None) or base-stress == 1000
    return reviews


def check(root):
    def load(name):
        return json.loads((root/name).read_text())

    with ZipFile(root/'program.zip') as archive:
        assert sorted(archive.namelist()) == ['report.json','trials.csv']
        for name in archive.namelist():
            assert archive.read(name) == (root/name).read_bytes()
    report = load('report.json')
    assert sha256((root/'trials.csv').read_bytes()).hexdigest() == report['files']['trials.csv']['sha256']
    s, ready, preview = report['session'], load('readiness.json'), load('preview.json')
    assert ready['seal'] == sha256((root/'report.json').read_bytes()).hexdigest()
    assert s['id'] == ready['session'] == load('accepted.json')['id']
    assert s['status']=='complete' and ready['integrity']=='verified' and ready['reconciled']
    assert ready['operational'] and not ready['release'] and not report['review']['release']
    assert s['preview_sha256'] == digest({k:v for k,v in preview.items() if k!='preview_sha256'})
    assert all(s[k]==v for k,v in preview.items())
    assert s['plan']['is_bars']==710230 and s['plan']['role']=='development_only'
    assert s['plan']['oos_start'] is s['plan']['oos_end'] is s['night']['final'] is None
    m, usage = s['mandate'], s['usage']
    assert (m['rounds'],m['null_runs'],m['planner'],m['walk_forward'],m['drawdown_limit_usd']) == (2,19,'offline','rolling',15000)
    assert not s['turns'] and not usage['calls'] and not usage['uncertain'] and not usage['overrun_seconds']
    a = s['records']['assessment']
    obs, controls = a['observed'], a['nulls']
    reviews = verify_fits(s,obs,report['ledger'])
    verify_statistics(obs)
    paths = [obs,*controls]
    assert [r['seed'] for r in controls] == list(range(1,20))
    logged = [ev for ev in report['ledger'] if ev['event']=='randomized_path']
    assert len(logged)==len(controls)
    for ev,row in zip(logged,controls):
        assert ev['seed']==row['seed'] and ev['sha256']==digest({k:v for k,v in row.items() if k!='seed'})
    with (root/'trials.csv').open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows)==21 and rows[0]['stage']=='assessment'
    for i,(r,export) in enumerate(zip(paths,rows[1:])):
        assert int(export['id'])==i and int(export['executions'])==r['executions']
        assert Decimal(export['net_usd'])*100 == r['stress']['net']
        assert len(r['trace'])==13 and all(len(t['designs'])==4 for t in r['trace'])
        assert all(t['designs'][:2]==[10,11] for t in r['trace'])
        assert r['cash_months']==sum(t['selected'] is None for t in r['trace'][:-1])
        assert r['executions']==312+2*(12-r['cash_months'])
        assert r['base']['trades']==r['stress']['trades']==int(export['trades'])
        assert r['base']['net']-r['stress']['net']==1000*r['base']['trades']
    assert sum(r['executions'] for r in paths) == usage['verified'] == ready['verified']
    assert usage['verified']+usage['released']==s['budget']['executions']==6720
    for label,metric in [('outer_stress',lambda x:x['stress']['net']),
                         ('best_validation',lambda x:x['best']),('passing',lambda x:x['passing'])]:
        count = sum(metric(row)>=metric(obs) for row in controls)
        assert a['comparison'][label] == dict(observed=metric(obs),at_least=count,plus_one=(count+1)/20)
    before, after = load('before.json'), load('after.json')
    assert digest(before['rows'])==before['sha256']==s['night']['registry']['sha256']
    assert len(before['rows'])==8 and len(after['rows'])==60 and digest(after['rows'])==after['sha256']
    assert all(row in after['rows'] for row in before['rows'])
    current = [r for r in after['rows'] if r['session']==s['id']]
    assert len(current)==52
    for row in current:
        fit = obs['fits'][row['fit']]
        assert row['outcome']==fit['outcomes'][row['rule']]
        assert row['paths']==[c['training_path'] for c in fit['candidates'] if c['rule']==row['rule']]
        assert row['seal']==ready['seal'] and row['source']==s['plan']['source_sha256']
    control_net = [r['stress']['net'] for r in controls]
    return dict(session=s['id'],unit='USD cents',verified=usage['verified'],unused=usage['released'],
                elapsed_seconds=usage['elapsed_seconds'],monthly=reviews,base=obs['base'],stress=obs['stress'],
                cash_months=obs['cash_months'],positive_months=sum(r['stress']>0 for r in reviews),
                observed_grids=len(current),unique_grids=len({r['rule'] for r in current}),
                controls_with_eligible_final=sum(r['passing']>0 for r in controls),
                controls_positive_net=sum(x>0 for x in control_net),
                control_range=[min(control_net),median(control_net),max(control_net)],
                comparisons=a['comparison'],dsr=obs['dsr']['value'],pbo=obs['pbo']['value'],
                final_fit=obs['fits'][-1]['selected'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Verification requires Python assertions.')
    print(json.dumps(check(Path(sys.argv[1])),indent=2))
