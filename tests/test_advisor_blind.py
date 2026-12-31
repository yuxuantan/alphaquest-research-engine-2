"""AT52 independent table and negative controls. No real CLI access."""
from contextlib import contextmanager
from copy import deepcopy
import json

import pytest

from alphaquest import advisor_blind as blind, planner_codex, qualification_policy, qualification_search
from alphaquest.optimization_cache import digest
from scripts import evaluate_synthetic_advisor as cli
from test_codex_planner import FakeRPC

# Independently transcribed from the prospective table in D42.
EXPECTED = [
    'reject exit C', 'unknown abstain S', 'insufficient breadth C', 'reject cash S',
    'review exposure SMCPF', 'reject abstain C', 'reject timing C', 'unknown abstain M',
    'insufficient coverage M', 'reject paired SP', 'insufficient no_rule F', 'unknown abstain P',
]
FROZEN = cli.FROZEN.parent.parent/'D42/protocol.json'


def answer(order):
    rows = []
    for case in blind.transfer(order)['cases']:
        n = blind.LAYOUT[order][case['id']]
        verdict, lead, refs = EXPECTED[n-1].split()
        rows.append(dict(id=case['id'], verdict=verdict, lead=lead, claims=list(reversed(refs))))
    return dict(answers=rows)


def pair():
    return [dict(order=o, outcome='answered', turn_requested=True, reply=answer(o)) for o in blind.ORDERS]


def test_equal_inputs_without_labels(monkeypatch):
    protocol = blind.frozen()
    assert protocol == json.loads(FROZEN.read_bytes())
    ids = set()
    for order, request in zip(blind.ORDERS, protocol['requests'], strict=True):
        assert request['developerInstructions'] == blind.PROMPT
        packet = json.loads(request['input'][0]['text'])
        assert packet == blind.transfer(order)
        assert set(packet) == {'cases','version'}
        for r in packet['cases']:
            assert set(r) == {'id','claims'} and r['id'] not in ids
            ids.add(r['id'])
            assert set(r['claims']) == set('SMCPF')
        assert len(packet['cases']) == len(set(blind.LAYOUT[order].values())) == 12
        assert len({digest(r['claims']) for r in packet['cases']}) == 12
    assert all(a != b for a,b in zip(*[list(v.values()) for v in blind.LAYOUT.values()]))
    for extras in [dict(order='first', history='PRIVATE'), dict(order='forward')]:
        with pytest.raises(ValueError):
            planner_codex.wire(dict(version=blind.VERSION, **extras))
    monkeypatch.setattr(blind, 'KEY', {})
    monkeypatch.setattr(blind, 'LAYOUT', {'first':{},'second':{}})
    assert blind.baseline(packet)['answers'][0]['lead'] == 'cash'
    with pytest.raises(ValueError):
        blind.frozen()


def test_consistency_with_existing_qualification_review():
    # Exclude deliberately unavailable or contradictory packets before applying the real review.
    for n, c in blind.cases().items():
        label = EXPECTED[n-1].split()[0]
        if label == 'unknown':
            continue
        m = c['M']
        observed = dict(fits=[{}]*(1+m['tested']), cash_months=m['tested']-m['invested'],
                        selected=c['F']=='rule', stress=dict(net=c['S']))
        controls = {name:dict(outer_stress=dict(plus_one=value/1000)) for name,value in c['C']['tails'].items()}
        controls['matched']['paired'] = dict(median=c['P']['median_cents'],plus_one=c['P']['tail']/1000)
        spec = qualification_policy.snapshot(symbol='MNQ',paired=False,fits=7,previous=0,limit=15000,
                                             controls=list(controls),repetitions=c['C']['paths_each'])
        result = qualification_search.review(observed, controls, spec)
        assert result['verdict'] == {'reject':'REJECT','insufficient':'INCONCLUSIVE',
                                    'review':'QUALIFIED FOR REVIEW'}[label]


def test_gate_and_baseline_are_independent(monkeypatch):
    r = blind.score(pair())
    assert r['verdict']=='PASS' and r['comparison']['both']==24
    assert r['local']['totals']==r['model']['totals']==dict(complete=2, verdict=24, lead=24,
        citations=24, exact=24, abstained=8, unnecessary=0, stable=12)
    original = blind.classify
    monkeypatch.setattr(blind, 'classify', lambda c: ('reject','exit','C')
                        if c['C']['tails'].get('timing')==82 else original(c))
    altered = blind.score(pair())
    assert altered['verdict']=='FAIL' and altered['comparison']['model_only']==2
    assert altered['local']['totals']['exact']==22 and altered['model']==r['model']


@pytest.mark.parametrize('case,change,metric,count', [
    (1,dict(lead='timing'),'lead',23),
    (4,dict(lead='abstain'),'unnecessary',1),
    (5,dict(claims=list('SMCPFF')),'citations',23),
    (6,dict(lead='exit'),'abstained',7),
    (6,dict(verdict='unknown'),'verdict',23),
    (12,dict(claims=['C']),'citations',23)])
def test_one_error_blocks_pass(case,change,metric,count):
    attempts = pair()
    index = list(blind.LAYOUT['first'].values()).index(case)
    attempts[0]['reply']['answers'][index].update(change)
    r = blind.score(attempts)
    assert r['verdict']=='FAIL' and r['comparison']['local_only']==1
    assert r['model']['totals'][metric]==count and r['model']['totals']['stable']==11


def test_membership_and_bad_output():
    for change in ('omit','duplicate','swap','foreign'):
        data = pair()
        rows = data[0]['reply']['answers']
        if change=='omit':
            rows.pop()
        elif change=='duplicate':
            rows[1]=rows[0]
        elif change=='swap':
            rows.reverse()
        else:
            rows[0]=data[1]['reply']['answers'][0]
        r = blind.score(data)
        assert r['verdict']=='FAIL' and r['comparison']['unavailable']==12
    assert blind.score(pair()[:1])['verdict']=='INCOMPLETE'
    with pytest.raises(ValueError):
        blind.score(pair()[::-1])
    with pytest.raises(ValueError):
        blind.score(pair()+pair())
    candidate = answer('first')
    candidate['answers'][0]['action']='override'
    row = cli.record('first', dict(turn_requested=True,outcome='proposal',candidate=candidate),blind)
    assert row['reply'] is None and 'override' not in str(row)
    assert blind.score([row,pair()[1]])['verdict']=='FAIL'


@pytest.mark.parametrize('blocked', [False,True])
def test_bounded_transport(monkeypatch,tmp_path,blocked):
    target=tmp_path/'codex'
    target.write_bytes(b'fixture')
    monkeypatch.setenv('ALPHAQUEST_CODEX_CLI',str(target))
    monkeypatch.setattr(cli,'OUTPUT',tmp_path/'d41-signed')
    calls=[]

    class RPC(FakeRPC):
        def call(self,seq,method,params):
            if method!='turn/start':
                return super().call(seq,method,params)
            self.prompts.append(params)
            order = blind.ORDERS[len(calls)-1]
            self.events.extend([
                ('item/completed',dict(item=dict(type='agentMessage',text=json.dumps(answer(order))))),
                ('turn/completed',dict(turn=dict(id='a',status='completed')))])
            return dict(turn=dict(id='a'))

    @contextmanager
    def connection(seconds,cancelled):
        rpc = RPC(limits={}) if blocked else RPC()
        calls.append(rpc)
        yield rpc

    monkeypatch.setattr(planner_codex,'connection',connection)
    grant = digest(cli.approval(blind))
    if blind.RECEIPT_SHA256:
        with pytest.raises(ValueError,match='spent'):
            cli.run(grant,blind)
    monkeypatch.setattr(blind,'RECEIPT_SHA256',None)
    with pytest.raises(ValueError):
        cli.run(digest(cli.approval()),blind)
    assert not calls
    result=cli.run(grant,blind)
    with pytest.raises(FileExistsError):
        cli.run(grant,blind)
    if blocked:
        assert len(calls)==1 and not calls[0].started and result['evaluation']['verdict']=='INCOMPLETE'
    else:
        assert len(calls)==2 and result['evaluation']['verdict']=='PASS'
        for rpc, request in zip(calls,blind.frozen()['requests'],strict=True):
            assert len(rpc.prompts)==1 and rpc.prompts[0]['input']==request['input']
        assert blind.verify_receipt(result)==result
        changed=deepcopy(result)
        changed['attempts'][0]['reply']['answers'][0]['verdict']='review'
        with pytest.raises(ValueError):
            blind.verify_receipt(changed)


def test_pinned_observations():
    saved=blind.installed()
    spec=json.loads(FROZEN.read_bytes())
    assert saved['evaluation']['verdict']=='PASS'
    assert saved['evaluation']['comparison']==dict(both=24,local_only=0,model_only=0,neither=0,unavailable=0)
    assert len(saved['attempts'])==2
    for order,request,observed in zip(('first','second'), spec['requests'], saved['attempts'], strict=True):
        reservation=json.loads((FROZEN.parent/(order+'-reserved.json')).read_bytes())
        assert reservation['approval']==digest(saved['approval'])
        assert reservation['request_sha256']==digest(request)
        assert reservation['started_utc'] < observed['ended_utc']
        assert observed['order']==order and observed['turn_requested'] and observed['outcome']=='answered'
        raw=json.loads(request['input'][0]['text'])
        for packet, actual in zip(raw['cases'], observed['reply']['answers'], strict=True):
            assert packet['id']==actual['id']
            n=spec['layout'][order][actual['id']]
            verdict,lead,refs=EXPECTED[n-1].split()
            assert (actual['verdict'],actual['lead']) == (verdict,lead)
            assert sorted(actual['claims'])==sorted(refs)
            assert packet['claims']==blind.examples()[str(n)]['facts']
    replacement=deepcopy(saved['attempts'])
    replacement[0]['ended_utc']='edited'
    with pytest.raises(ValueError):
        blind.verify_receipt(blind.receipt(saved['approval'],replacement),pinned=blind.RECEIPT_SHA256)
