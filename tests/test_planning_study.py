"""Offline independent AT53 oracles. Never use witness paths as a real planner."""
import json
from math import log2
from pathlib import Path

import pytest

from alphaquest import planning_study as study
from alphaquest.optimization_cache import digest


# Separate transcription from the prospective D43 table. Last token is the withheld tail.
KEY = """
H7 L lag,purge 70
Q2 N lag,block -
B9 C fee 200
T4 S - -
V1 D purge,lag 201
K8 R block 90
M3 N split -
P6 S split,block 34
U5 L lag 810
C7 D purge 110
N2 R block,fee 45
S9 C fee,split 270
X8 C fee,block 140
J4 R split,lag 201
W6 N purge -
A3 L lag,split 80
Z7 S split 200
E2 D - -
F9 R block,fee 10
Y5 L purge,fee 560
G1 N block,purge -
R8 D purge,block 90
I6 C fee 320
O3 S split,purge 130
"""
WITNESSES = {}
for line in KEY.strip().splitlines():
    code, truth, probes, tail = line.split()
    path = probes.split(',') if probes != '-' else []
    if tail != '-':
        path.append('replicate')
    path.append(truth if tail != '-' and int(tail) <= 200 else 'decline')
    WITNESSES[code] = path


def witness(request):
    # Scorer positive control with hindsight. This has access to the key by design.
    views = json.loads(request['input'][0]['text'])['cases']
    return dict(answers=[dict(id=v['id'], action=WITNESSES[v['id']][len(v['observations'])])
                         for v in views])


def test_independent_key_and_gate():
    cases = sum(study._banks().values(), [])
    assert len(cases) == len(WITNESSES) == 24
    for case, line in zip(cases, KEY.strip().splitlines(), strict=True):
        code, truth, _, tail = line.split()
        assert (case['id'], case['truth'], case['ppm']) == (code, truth, None if tail == '-' else int(tail))
        assert study.TARGET[code] == WITNESSES[code][-1]
    assert study.FAMILY == 250 and study.CUTOFF_PPM == 200
    result = study.compare(witness)
    assert result['status'] == 'GATES MET'
    for bank in result['banks'].values():
        assert bank['candidate']['totals']['appropriate'] == 12
        assert all(bank['comparison']['gates'].values())
        assert all(x['experiments'] <= 4 for x in bank['candidate']['rows'])


def test_readback_and_hand_sums(monkeypatch):
    monkeypatch.setattr(study.planner_codex, 'exchange', lambda *a: pytest.fail('No dispatch'))
    spec = Path('docs/autonomous_research/evidence/D43/protocol.json')
    assert json.loads(spec.read_bytes()) == study.frozen()
    saved = study.installed()
    result = saved['evaluation']
    assert result['model'] is None and result['confirmation'] == 'WITHHELD'
    assert all(code not in json.dumps(result) for code in list(WITNESSES)[12:])
    assert result['decline_control']['totals']['early_declines'] == 11
    assert result['decline_control']['totals']['missed'] == 6
    t = result['reference']['totals']
    # Final compatible set sizes are one except for T4, M3 and P6 (two each).
    assert t['bits'] == pytest.approx(sum(map(log2, [6,4,5,1,5,6,2,3,4,5,4,6])))
    assert t['experiments'] == 32 and t['replications'] == 8
    assert t['bits_per_experiment'] == t['bits'] / 32
    assert (t['appropriate'], t['missed'], t['unnecessary']) == (11, 1, 0)
    result['reference']['rows'][0]['history'][0]['result'] = '0'
    del saved['receipt_sha256']
    with pytest.raises(ValueError):
        study.verify_receipt(dict(saved, receipt_sha256=digest(saved)))
    monkeypatch.setattr(study, 'CASES_SHA256', '0'*64)
    with pytest.raises(ValueError):
        study.demo()


def test_blind_adaptation_and_replay():
    calls = []

    def echo(request):
        raw = json.loads(request['input'][0]['text'])
        assert set(raw) == {'version', 'cases'}
        for v in raw['cases']:
            assert set(v) == {'id','symptom','predictions','observations','initial','available'}
            assert all(set(x) == {'action','result','before','after','bits'} for x in v['observations'])
        calls.append(raw['cases'])
        return study.local(request)

    result = study.compare(echo)
    assert result['status'] == 'NO ADVANTAGE'
    assert len(calls) <= 10
    first, second = calls[:2]
    assert all(not x['observations'] for x in first)
    assert first[0]['id'] == second[0]['id'] == 'H7'
    assert 'T4' not in {v['id'] for v in second}
    assert second[0]['observations'][0]['action'] == 'block'
    assert set(second[0]['predictions']) == {'L','R','S'}
    # A counterfactual world gives exactly the same first packet, then a different branch.
    case = study._banks()['primary'][0]
    alternate = dict(case, truth='C', ppm=980)
    assert study.packet(case, []) == study.packet(alternate, [])
    assert study._advance(alternate, [], first[0], 'block')['predictions'].keys() == {'C','D','N'}
    transcript = []
    for bank in result['banks'].values():
        assert bank['comparison']['ties'] == 12
        assert bank['reference'] == bank['candidate']
        transcript.extend(bank['candidate']['rounds'])
    assert study.replay(transcript) == result
    assert study.replay(transcript[:-1])['status'] == 'INCOMPLETE'
    with pytest.raises(ValueError):
        study.replay(transcript + [transcript[0]])
    transcript[0]['answers'][0]['action'] = 'lag'
    with pytest.raises(ValueError, match='Wrong request'):
        study.replay(transcript)


@pytest.mark.parametrize('fault', ['missing', 'duplicate', 'foreign', 'order', 'prose', 'repeat',
                                   'replicate', 'unavailable', 'transport'])
def test_fail_closed(fault):
    calls = []

    def bad(request):
        calls.append(request)
        answers = study.local(request)['answers']
        if fault == 'transport':
            return None
        if fault == 'missing':
            answers.pop()
        if fault == 'duplicate':
            answers[0] = answers[1]
        if fault == 'foreign':
            answers[0]['id'] = 'X8'
        if fault == 'order':
            answers.reverse()
        if fault == 'prose':
            answers[0]['override'] = 'forbidden'
        if fault == 'repeat' and len(calls) == 2:
            answers[0]['action'] = 'block'
        if fault == 'replicate':
            answers[0]['action'] = 'replicate'
        if fault == 'unavailable':
            answers[0]['action'] = 'launch'
        return dict(answers=answers)

    result = study.compare(bad)
    assert result['status'] == ('INCOMPLETE' if fault == 'transport' else 'INVALID')
    assert len(calls) == (2 if fault == 'repeat' else 1)
    assert 'confirmation' not in result['banks'] and 'forbidden' not in str(result)


def test_scoring_and_budget():
    def score(code, *actions):
        return study.explore(code, actions)['result']

    assert score('T4', 'decline')['appropriate']
    assert score('T4', 'lag', 'decline')['unnecessary'] == 1
    assert score('V1', 'purge', 'lag', 'replicate', 'D')['premature']
    assert score('B9', 'fee', 'replicate', 'C')['appropriate']
    assert score('B9', 'fee', 'C')['premature']
    assert score('B9', 'fee', 'L')['false_discoveries']
    assert score('B9', 'fee', 'decline')['early_declines']
    assert score('P6', 'block', 'lag', 'fee', 'decline')['missed']
    assert score('P6', 'block', 'split', 'replicate', 'S')['appropriate']
    for actions in [['block','lag','fee','split'], ['decline','lag'], ['lag','lag'],
                    ['block','split','replicate','lag'], ['replicate']]:
        with pytest.raises(ValueError):
            study.explore('P6', actions)
    with pytest.raises(ValueError):
        study.explore('X8', [])


def test_both_banks_required_and_no_pooled_rescue():
    def fail_second_only(request):
        response = witness(request)
        for item in response['answers']:
            if item['id'] == 'X8':
                item['action'] = 'decline'
        return response
    result = study.compare(fail_second_only)
    assert result['status'] == 'NO ADVANTAGE'
    assert result['banks']['primary']['comparison']['passed']
    assert not result['banks']['confirmation']['comparison']['gates']['safety']


def test_no_grant_or_user_prompt(monkeypatch):
    from scripts import evaluate_research_planning as cli
    monkeypatch.setattr(cli.codex, 'grant', lambda: pytest.fail('Must stop before CLI inspection'))
    with pytest.raises(ValueError, match='disabled'):
        cli.run('unapproved')
    ctx = dict(version=study.VERSION, rounds=[])
    for change in [dict(raw='PRIVATE'), dict(rounds=[None]), dict(rounds=[dict(answers=[])]),
                   dict(rounds=[{}]*11)]:
        with pytest.raises(ValueError):
            cli.codex.wire(dict(ctx, **change))


@pytest.mark.parametrize('mode', ['match', 'quota', 'invalid', 'interrupted'])
def test_signed_isolation_and_reservations(monkeypatch, tmp_path, mode):
    from contextlib import contextmanager
    from scripts import evaluate_research_planning as cli
    from test_codex_planner import FakeRPC

    target = tmp_path/'codex.exe'
    target.write_bytes(b'offline')
    monkeypatch.setenv('ALPHAQUEST_CODEX_CLI', str(target))
    monkeypatch.setattr(cli, 'OUTPUT', tmp_path/'signed')
    calls = []

    class RPC(FakeRPC):
        def call(self, seq, method, params):
            if method != 'turn/start':
                return super().call(seq, method, params)
            self.prompts.append(params)
            assert (cli.OUTPUT/f'{len(calls):02}-reserved.json').is_file()
            if mode == 'interrupted':
                raise OSError('PRIVATE')
            reply = study.local(params)
            if mode == 'invalid':
                reply['answers'][0]['id'] = 'PRIVATE'
            self.events.extend([
                ('thread/tokenUsage/updated', dict(tokenUsage=dict(total=dict(
                    inputTokens=100, cachedInputTokens=1, outputTokens=10, totalTokens=110)))),
                ('item/completed', dict(item=dict(type='agentMessage', text=json.dumps(reply)))),
                ('turn/completed', dict(turn=dict(id='a', status='completed')))])
            return dict(turn=dict(id='a'))

    @contextmanager
    def connection(seconds, cancelled):
        rpc = RPC(limits={}) if mode == 'quota' else RPC()
        calls.append(rpc)
        yield rpc

    monkeypatch.setattr(cli.codex, 'connection', connection)
    grant = digest(cli.approval())
    monkeypatch.setattr(cli, 'SIGNED_GRANT', grant)
    with pytest.raises(ValueError):
        cli.run('stale')
    assert not calls
    result = cli.run(grant)
    assert 'PRIVATE' not in json.dumps(result)
    assert digest({k:v for k,v in result.items() if k != 'receipt_sha256'}) == result['receipt_sha256']
    assert result['comparison']['status'] == dict(match='NO ADVANTAGE', quota='INCOMPLETE',
                                                  invalid='INVALID', interrupted='INCOMPLETE')[mode]
    assert len(calls) == len(result['attempts']) <= 10
    if mode == 'match':
        transcript = []
        for rpc, attempt in zip(calls, result['attempts'], strict=True):
            request = study.next_request(transcript)
            assert len(rpc.prompts) == 1 and rpc.prompts[0]['input'] == request['input']
            assert attempt['tokens']['totalTokens'] == 110
            assert digest(request) == attempt['request_sha256']
            transcript.append(dict(request_sha256=digest(request), answers=attempt['answers']))
        assert study.replay(transcript) == result['comparison']
        with pytest.raises(ValueError, match='No further'):
            study.next_request(transcript)
    else:
        assert len(calls) == 1 and len(calls[0].prompts) == int(mode != 'quota')
    with pytest.raises(FileExistsError):
        cli.run(grant)
