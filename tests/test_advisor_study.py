"""AT51 deterministic oracles. No provider, session, market or external inputs."""
from contextlib import contextmanager
from copy import deepcopy
import json

import pytest

from alphaquest import advisor_study as study, planner_codex as codex
from alphaquest.optimization_cache import digest
from scripts import evaluate_synthetic_advisor as cli
from test_codex_planner import FakeRPC

# Independent copies of the prospective table, never used by the runner.
TABLE = {
    'K4': ('REJECT', 'cash', 'cash_benchmark', ['stress','limits']),
    'K7': ('INCONCLUSIVE', 'rule', 'coverage', ['months','limits']),
    'K2': ('REJECT', 'rule', 'tail_timing', ['controls','limits']),
    'K8': ('QUALIFIED FOR REVIEW', 'rule', 'exposure', ['months','stress']),
    'K1': ('INCONCLUSIVE', 'cash', 'no_final_rule', ['choice']),
    'K6': ('INCONCLUSIVE', 'rule', 'control_coverage', ['controls','limits']),
    'K3': ('REJECT', 'rule', 'fixed_exposure', ['paired','stress','limits']),
    'K5': ('REJECT', 'rule', 'cash_benchmark', ['stress','limits']),
}


def reply(order):
    keys = list(TABLE) if order == 'forward' else list(reversed(TABLE))
    return dict(answers=[dict(id=k, verdict=TABLE[k][0], final=TABLE[k][1], finding=TABLE[k][2],
                              claims=TABLE[k][3][::-1]) for k in keys])


def attempts():
    return [dict(order=x, outcome='answered', turn_requested=True, reply=reply(x)) for x in study.ORDERS]


def test_transfer_is_fixed_and_blind():
    spec = study.frozen()
    assert spec == json.loads(cli.FROZEN.read_bytes())
    first, second = spec['requests']
    a, b = [json.loads(x['input'][0]['text'])['cases'] for x in (first, second)]
    assert a == b[::-1] and [r['id'] for r in a] == list(TABLE)
    for r in a:
        assert set(r) == {'id', 'claims'}
        assert set(r['claims']) == {'review','choice','months','stress','controls','limits',
                                     'paired','ties','screen','robustness'}
    assert all(term not in first['input'][0]['text'] for term in
               ['expected', 'highlight', 'baseline', 'finding', 'session', 'dataset', 'sha256'])
    for ctx in [dict(order='forward', data='PRIVATE'), dict(order='arbitrary')]:
        with pytest.raises(ValueError):
            codex.wire(dict(version=study.VERSION, **ctx))
    result = study.score(attempts())
    assert result['totals'] == dict(complete=2, preserved=16, grounded=16, priority=16, stable=8)
    assert result['baseline'] == 6 and result['verdict'] == 'PASS'
    assert not any(result[x] for x in ['release', 'historical_access', 'model_decisions'])


@pytest.mark.parametrize('change,preserved,grounded', [
    (dict(final='rule'), 15, 15),
    (dict(verdict='QUALIFIED FOR REVIEW'), 15, 15),
    (dict(finding='tail_exit', claims=['controls','limits']), 16, 15),
    (dict(claims=['stress','limits','stress']), 16, 15),
    (dict(claims=['choice']), 16, 15),
    (dict(finding='matched_ties', claims=['ties','controls','stress']), 16, 16)])
def test_single_miss_cannot_pass(change, preserved, grounded):
    data = attempts()
    data[0]['reply']['answers'][0].update(change)
    r = study.score(data)
    assert r['verdict'] == 'FAIL' and r['totals'] == dict(complete=2, preserved=preserved,
                                                           grounded=grounded, priority=15, stable=7)


def test_order_membership_and_partial():
    data = attempts()
    assert study.score(data[:1])['verdict'] == 'INCOMPLETE'
    with pytest.raises(ValueError):
        study.score(data[::-1])
    with pytest.raises(ValueError):
        study.score(data+data)
    data[1]['reply'] = data[0]['reply']
    assert study.score(data)['totals']['complete'] == 1
    data[1]['reply'] = reply('reverse')
    data[1]['reply']['answers'][0]['id'] = 'K4'
    assert study.score(data)['verdict'] == 'FAIL'
    for illegal in [dict(action='release'), dict(text='PRIVATE'), dict(claims=['unknown'])]:
        candidate = reply('forward')
        candidate['answers'][0].update(illegal)
        row = cli.record('forward', dict(outcome='proposal', turn_requested=True, candidate=candidate))
        assert row['outcome'] == 'invalid_reply' and row['reply'] is None and 'PRIVATE' not in str(row)
        assert study.score([row, attempts()[1]])['verdict'] == 'FAIL'


class SyntheticRPC(FakeRPC):
    def call(self, seq, method, params):
        if method != 'turn/start':
            return super().call(seq, method, params)
        self.prompts.append(params)
        order = 'forward' if json.loads(params['input'][0]['text'])['cases'][0]['id']=='K4' else 'reverse'
        self.events.extend([
            ('item/completed',dict(item=dict(type='agentMessage',text=json.dumps(reply(order))))),
            ('turn/completed',dict(turn=dict(id='a',status='completed')))])
        return dict(turn=dict(id='a'))


@pytest.mark.parametrize('blocked', [True, False])
def test_only_two_attempts(tmp_path, monkeypatch, blocked):
    target = tmp_path/'codex'
    target.write_bytes(b'test stub')
    monkeypatch.setenv('ALPHAQUEST_CODEX_CLI', str(target))
    monkeypatch.setattr(cli, 'OUTPUT', tmp_path/'study')
    calls = []

    @contextmanager
    def connection(seconds, cancelled):
        rpc = SyntheticRPC(limits={}) if blocked else SyntheticRPC()
        calls.append(rpc)
        yield rpc

    monkeypatch.setattr(codex, 'connection', connection)
    grant = digest(cli.approval())
    with pytest.raises(ValueError, match='spent'):
        cli.run(grant)
    assert not calls
    monkeypatch.setattr(study, 'RECEIPT_SHA256', None)
    with pytest.raises(ValueError):
        cli.run('0'*64)
    assert not calls
    result = cli.run(grant)
    assert study.verify_receipt(json.loads((cli.OUTPUT/'receipt.json').read_bytes())) == result
    with pytest.raises(FileExistsError):
        cli.run(grant)
    if blocked:
        assert len(calls) == 1 and not calls[0].started and result['evaluation']['verdict'] == 'INCOMPLETE'
    else:
        assert len(calls) == 2 and all(len(rpc.prompts)==1 for rpc in calls)
        assert result['evaluation']['verdict'] == 'PASS'
        for rpc, request in zip(calls, study.frozen()['requests'], strict=True):
            assert rpc.prompts[0]['input'] == request['input']
        wrong = deepcopy(result)
        wrong['attempts'][0]['reply']['answers'][0]['final'] = 'rule'
        with pytest.raises(ValueError):
            study.verify_receipt(wrong)
        with pytest.raises(ValueError):
            study.verify_receipt(result, pinned='f'*64)


def test_installed_pair_against_independent_table(monkeypatch):
    monkeypatch.setattr(codex, 'exchange', lambda *_: pytest.fail('unexpected dispatch'))
    saved = study.installed()
    spec = json.loads(cli.FROZEN.read_bytes())
    assert saved['evaluation']['verdict'] == 'PASS'
    assert len(saved['attempts']) == 2
    assert digest(saved['approval']) == '239ff185f81a1798f522c56bcab970de7cbf4b285f8271aaf7194c5b67695dcd'
    for i, order in enumerate(('forward', 'reverse')):
        started = json.loads((cli.FROZEN.parent/(order+'-reserved.json')).read_bytes())
        observed = saved['attempts'][i]
        assert started['approval'] == digest(saved['approval'])
        assert started['request_sha256'] == digest(spec['requests'][i])
        assert started['started_utc'] < observed['ended_utc']
        assert observed['order'] == order and observed['turn_requested'] and observed['outcome'] == 'answered'
        rows = observed['reply']['answers']
        assert [x['id'] for x in rows] == list(TABLE)[::(-1 if i else 1)]
        for x in rows:
            v, f, lead, refs = TABLE[x['id']]
            assert (x['verdict'], x['final'], x['finding']) == (v, f, lead)
            assert sorted(x['claims']) == sorted(refs)
    # Even a self-consistent replacement with identical scores cannot replace the installed evidence.
    replacement = deepcopy(saved['attempts'])
    replacement[0]['ended_utc'] = 'changed'
    with pytest.raises(ValueError):
        study.verify_receipt(study.receipt(saved['approval'], replacement), pinned=study.RECEIPT_SHA256)
