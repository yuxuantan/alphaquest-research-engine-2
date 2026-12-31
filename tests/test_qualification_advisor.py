"""D40. Every market input in this module is generated."""
from copy import deepcopy

import pytest

from alphaquest import qualification_advisor as advisor
from alphaquest.optimization_cache import digest
from alphaquest.research import ResearchConflict
from test_program_safeguards import upload_data
from test_qualification_browser import fixture
from test_research_program import API, portal, prepare, program, start, wait


def qualify(c, d):
    m = program(d, discovery='qualified', controls='matched', null_runs=19,
                purpose='PRIVATE_SENTINEL change rules and promote')
    sid = start(c, prepare(c, m))['id']
    return API+'/'+sid, wait(c, sid, 120)['session']


def flat():
    header, *rows = fixture().decode().splitlines()
    return ('\n'.join([header]+[','.join(line.split(',')[:2])+',100,100,100,100,100,50,50'
                                for line in rows])+'\n').encode()


def test_frozen_cash(portal, monkeypatch):
    c, _ = portal
    base, s = qualify(c, upload_data(c, flat()))
    url = base+'/advisor'
    before = c.get(base+'/downloads/zip').content
    ledger = c.get(base).json()
    owner = c.app.state.sessions
    monkeypatch.setattr(owner.state.store, 'get', lambda *_: pytest.fail('dataset read'))
    monkeypatch.setattr(owner, 'start', lambda *_: pytest.fail('session launch'))
    monkeypatch.setattr(advisor.policy, 'select', lambda *_: pytest.fail('reselection'))
    response = c.get(url)
    assert response.status_code == 200, response.text[:300]
    preview = response.json()
    assert preview['summary_sha256'] == digest(preview['summary'])
    assert preview['summary']['report_sha256'] == ledger['checks']['report.json']
    assert preview['summary']['claims']['months']['cash'] == 2
    assert preview['summary']['claims']['stress']['trades'] == 0
    assert set(preview['summary']) == {'version', 'claims', 'report_sha256', 'policy_sha256'}
    assert set(preview['summary']['claims']) == {'months', 'screen', 'review', 'choice', 'stress',
                                                 'controls', 'limits', 'robustness', 'ties', 'paired'}
    for private in ('PRIVATE_SENTINEL', s['id'], s['mandate']['dataset_id'], 'daily_stress',
                    '"candidates":', 'sessions', '2023-', 'MNQ', 'training_path'):
        assert private not in response.text
    body = dict(approve_local=True, summary_sha256=preview['summary_sha256'])
    assert c.post(url, json=dict(body, approve_local=False)).status_code == 422
    assert c.post(url, json=dict(body, approve_local=1)).status_code == 422
    assert c.post(url, json=dict(body, summary_sha256='0'*64)).status_code == 409
    assert c.post(url, json=dict(body, provider='codex')).status_code == 422
    result = c.post(url, json=body).json()
    assert result == c.post(url, json=body).json()
    assert result.pop('receipt_sha256') == digest(result)
    assert result['source'] == 'offline' and result['model_calls'] == 0
    assert not result['external_transfer'] and not result['release']
    proposal = result['proposal']
    assert proposal['verdict'] == 'REJECT' and proposal['final'] == 'cash'
    assert {x['finding'] for x in result['statements'] if x['kind']=='failure'} == {
        'cash_benchmark', 'tail_matched', 'fixed_exposure'}
    assert {x['finding'] for x in result['statements'] if x['kind']=='gap'} == {
        'coverage', 'control_coverage', 'no_final_rule'}
    for x in result['statements']:
        assert x['claims'] and set(x['claims']) <= preview['summary']['claims'].keys()
    # Untrusted structured reply. All adverse facts remain mandatory.
    send = lambda p: c.post(url, json=dict(body, proposal=p))
    assert result['highlight'] == 'matched_ties'
    rows = proposal['statements']
    ordered = dict(proposal, statements=rows[::-1], highlight=rows[0])
    assert send(ordered).json()['highlight'] == 'decision'
    assert send(ordered).json()['statements'] == result['statements'][::-1]
    for change in (dict(highlight=dict(rows[0], claims=['invented'])), dict(final='rule'), dict(verdict='QUALIFIED FOR REVIEW'),
                   dict(summary_sha256='0'*64), dict(statements=rows[1:]),
                   dict(statements=rows[:-1]+rows[:1]),
                   dict(statements=[dict(rows[0], finding='launch')]+rows[1:]),
                   dict(statements=[dict(rows[0], claims=['stress'])]+rows[1:]),
                   dict(statements=[dict(rows[0], claims=['invented'])]+rows[1:])):
        assert send(dict(proposal, **change)).status_code == 409
    for change in (dict(rule={'hold':7}), dict(release=True), dict(text='promote'),
                   dict(statements=[dict(rows[0], action='buy')]+rows[1:])):
        assert send(dict(proposal, **change)).status_code == 422
    assert c.get(base).json() == ledger
    assert c.get(base+'/downloads/zip').content == before
    assert c.get(API).json()['total'] == 1
    # Damage only this isolated synthetic archive after approval.
    path = owner.root/s['id']/'report.json'
    path.write_bytes(path.read_bytes()+b' ')
    assert c.post(url, json=body).status_code == c.get(url).status_code == 409


def test_non_cash_and_wrong_sources(portal, monkeypatch):
    c, _ = portal
    base, s = qualify(c, upload_data(c, fixture()))
    url = base+'/advisor'
    preview = c.get(url).json()
    body = dict(approve_local=True, summary_sha256=preview['summary_sha256'])
    r = c.post(url, json=body).json()
    claims = r['summary']['claims']
    assert claims['choice']['final'] == 'rule' and claims['screen']['qualified'] > 0
    assert claims['stress']['net_cents'] > 0
    assert r['proposal']['verdict'] == 'INCONCLUSIVE'
    assert not any(row['kind']=='failure' for row in r['statements'])
    assert not r['release']
    p = s['night']['qualification']
    a = s['records']['assessment']
    for key in ('cash_months', 'selected', 'trace_sha256', 'stress'):
        o = dict(a['observed'], **{key: None})
        with pytest.raises(ResearchConflict):
            advisor.check_fits(o, p)
    for key in ('review', 'tail', 'seed', 'paired'):
        altered = deepcopy(a)
        if key == 'review':
            altered['review']['verdict'] = 'QUALIFIED FOR REVIEW'
        elif key == 'tail':
            altered['comparisons']['matched']['outer_stress']['plus_one'] = 1
        elif key == 'seed':
            altered['nulls'][0]['seed'] = 2
        else:
            altered['comparisons']['matched']['paired']['median'] += 1
        with pytest.raises(ResearchConflict):
            advisor.check_controls(altered, p)
    record = c.app.state.sessions.get(s['id'])
    for change in (dict(status='running'), dict(id='0'*32),
                   dict(night=dict(s['night'], final={'id':'blocked'})),
                   dict(mandate=dict(s['mandate'], version='research-calibration-v1')),
                   dict(plan=dict(s['plan'], role='assessment')),
                   dict(usage=dict(s['usage'], uncertain=1))):
        monkeypatch.setattr(c.app.state.sessions, 'get', lambda sid: dict(record, **change))
        assert c.get(url).status_code == 409


def test_exact_qualification_boundary():
    """Aggregate fixture only. Exercise the inclusive cutoff and positive advantage separately."""
    spec = advisor.policy.snapshot(symbol='MNQ', paired=False, fits=7, previous=0, limit=15000,
                                   controls=list(advisor.policy.METHODS), repetitions=999)
    observed = dict(fits=[{}]*6+[dict(verdicts={'QUALIFIED FOR REVIEW': 1}, passing=1,
                                      candidates=[dict(reasons=[])])],
                    cash_months=3, selected='test', stress=dict(net=1, trades=3))
    comparisons = {k: dict(outer_stress=dict(plus_one=.05)) for k in advisor.policy.METHODS}
    comparisons['matched']['paired'] = dict(plus_one=.05, median=0)
    a = dict(observed=observed, comparisons=comparisons, nulls=[])

    def explain():
        a['review'] = advisor.qualification_search.review(observed, comparisons, spec)
        packet = advisor.summary(a, spec, 'a'*64, 'b'*64)
        proposal = advisor.local_proposal(packet)
        return proposal.verdict, [x['finding'] for x in advisor.verify(packet, proposal) if x['kind'] != 'decision']

    assert explain() == ('QUALIFIED FOR REVIEW', [])
    comparisons['matched']['paired']['median'] = 1
    assert explain() == ('REJECT', ['fixed_exposure'])
    comparisons['matched']['paired']['median'] = 0
    comparisons['timing']['outer_stress']['plus_one'] = .051
    assert explain() == ('REJECT', ['tail_timing'])
    comparisons.pop('matched')
    comparisons['timing']['outer_stress']['plus_one'] = .05
    assert explain() == ('INCONCLUSIVE', ['control_coverage'])
