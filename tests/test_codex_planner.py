"""M2.1 connector and durable session boundaries. No installed CLI or account needed."""
from contextlib import contextmanager
from io import BytesIO
import json
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from alphaquest import planner_codex as codex
from alphaquest.app import create_app
from alphaquest.planner_contract import Scripted
from session_fixtures import upload, wait_for
from test_research_sessions import API, portal, prepare, start
from test_session_planner import adaptive, run, simulated_grant

AVAILABLE = dict(ordinaryUsageAllowed=True, rateLimits=dict(primary=dict(usedPercent=10)))


class FakeRPC:
    started = False

    def __init__(self, auth='chatgpt', limits=AVAILABLE, settings=None, failure=None):
        self.auth, self.limits, self.settings, self.failure = auth, limits, settings or {}, failure
        self.events = []
        self.prompts = []

    def call(self, seq, method, params):
        if method in ('initialize','initialized'):
            return {}
        if method=='account/read':
            return dict(account=dict(type=self.auth,email='PRIVATE'))
        if method=='account/rateLimits/read':
            return self.limits
        if method=='thread/start':
            assert params['isolatedDynamicTools'] and params['dynamicTools']==[]
            assert params['environments']==[] and params['allowProviderModelFallback'] is False
            assert params['approvalPolicy']=='never' and params['sandbox']=='read-only'
            result = dict(thread=dict(id='t',ephemeral=True),sandbox=dict(type='readOnly',networkAccess=False),
                          isolatedDynamicTools=True,model=codex.MODEL,modelProvider='openai',approvalPolicy='never')
            result.update(self.settings)
            return result
        assert method=='turn/start' and params['outputSchema']['additionalProperties'] is False
        self.prompts.append(params)
        context = json.loads(params['input'][0]['text'])
        decision = Scripted().propose(context)
        if self.failure=='invalid':
            decision.update(cmd='PRIVATE')
        if self.failure=='lost':
            raise OSError('PRIVATE')
        self.events.extend([
            ('thread/tokenUsage/updated',dict(tokenUsage=dict(total=dict(inputTokens=20,
                cachedInputTokens=5,outputTokens=10,totalTokens=30,other='PRIVATE')))),
            ('item/completed',dict(item=dict(type='reasoning',text='PRIVATE'))),
            ('item/completed',dict(item=dict(type='agentMessage',text=json.dumps(decision)))),
            ('turn/completed',dict(turn=dict(id='a',status='completed')))])
        return dict(turn=dict(id='a'))

    def read(self):
        method,params=self.events.pop(0)
        return dict(method=method,params=dict(params,threadId='t',turnId='a'))


def install(monkeypatch,tmp_path,*connections):
    approval=simulated_grant(monkeypatch,tmp_path)
    pending=iter(connections)

    @contextmanager
    def connection(seconds,cancelled):
        assert seconds==codex.TIMEOUT
        yield next(pending)

    monkeypatch.setattr(codex,'connection',connection)
    return approval


@pytest.mark.parametrize('settings,reason',[
    (dict(auth='apiKey'),'chatgpt_login_required'),
    (dict(auth=None),'chatgpt_login_required'),
    (dict(settings=dict(model='other')),'isolation_or_model_mismatch'),
    (dict(settings=dict(modelProvider='other')),'isolation_or_model_mismatch'),
    (dict(settings=dict(isolatedDynamicTools=None)),'isolation_or_model_mismatch'),
    (dict(settings=dict(sandbox=dict(type='readOnly',networkAccess=True))),'isolation_or_model_mismatch'),
    (dict(settings=dict(thread=dict(ephemeral=False))),'isolation_or_model_mismatch'),
    (dict(settings=dict(approvalPolicy='on-request')),'isolation_or_model_mismatch'),
])
def test_block_before_prompt(settings, reason):
    rpc=FakeRPC(**settings)
    with pytest.raises(codex.Blocked,match=reason):
        codex.run(rpc,{},lambda:False)
    assert not rpc.started and not rpc.prompts


@pytest.mark.parametrize('limits,reason',[
    ({},'allowance_unknown'),
    (dict(rateLimits=AVAILABLE['rateLimits']),'allowance_unknown'),
    (dict(ordinaryUsageAllowed=False),'quota_exhausted'),
    (dict(ordinaryUsageAllowed=True,rateLimits=dict(spendControlReached=True)),'quota_exhausted'),
    (dict(ordinaryUsageAllowed=True,rateLimits=dict(primary=dict(usedPercent=-1))),'allowance_unknown'),
    (dict(ordinaryUsageAllowed=True,rateLimits=dict(primary=dict(usedPercent=90))),'quota_reserve'),
    (dict(ordinaryUsageAllowed=True,rateLimits=dict(primary=dict(usedPercent=2),
                                                    secondary=dict(usedPercent=99))),'quota_reserve'),
])
def test_wait_before_prompt(limits,reason):
    rpc=FakeRPC(limits=limits)
    assert codex.run(rpc,{},lambda:False)==dict(outcome=reason,deferred=True)
    assert not rpc.started and not rpc.prompts


def test_no_keys_or_tools(monkeypatch):
    for key in ('CODEX_HOME','OPENAI_API_KEY','CODEX_API_KEY','OPENAI_BASE_URL','CODEX_THREAD_ID'):
        monkeypatch.setenv(key,'PRIVATE')
    assert 'PRIVATE' not in json.dumps(codex.environment())
    for event in (dict(id=2,method='item/tool/call'),dict(method='model/rerouted')):
        rpc=codex.Transport(SimpleNamespace(stdout=BytesIO(json.dumps(event).encode())))
        with pytest.raises(codex.Blocked):
            rpc.read()


def test_changed_grant_and_no_secrets(portal,monkeypatch,tmp_path):
    client,dataset=portal
    approval=simulated_grant(monkeypatch,tmp_path)
    assert client.get(API+'/settings').json()['codex_approval']==approval
    plan=adaptive(dataset,adapter='codex',approval=approval)
    assert client.post(API+'/preview',json=dict(plan,duration_seconds=75)).status_code==422
    body=prepare(client,plan)
    (tmp_path/'codex.exe').write_bytes(b'changed')
    assert client.post(API,json=body).status_code in (409,422)
    assert client.get(API).json()['total']==0


@pytest.mark.parametrize('failure',['lost','invalid'])
def test_codex_repair_and_fail_closed(portal,tmp_path,monkeypatch,failure):
    client,dataset=portal
    rpcs=[FakeRPC(failure=failure),FakeRPC(),FakeRPC()]
    grant=install(monkeypatch,tmp_path,*rpcs)
    path,s,report=run(client,adaptive(dataset,adapter='codex',approval=grant))
    assert 'PRIVATE' not in json.dumps(report)
    if failure=='lost':
        assert s['reason']=='codex_unavailable' and not s['children']
        assert s['usage']['codex_turns_unknown']==1
        assert s['usage']['codex_turns_requested']==1 and not rpcs[1].prompts
    else:
        assert s['usage']['codex_turns_requested']==3 and len(report['trials'])==4
        assert s['exchanges'][0]['outcome']=='invalid_schema'
        assert s['exchanges'][1]['context']['correction']=='invalid_schema'
        assert s['exchanges'][2]['tokens']['totalTokens']==30
    assert client.post(path+'/replay').json()['provider_calls']==0


def paused(client,path):
    end=time.monotonic()+25
    while time.monotonic()<end:
        state=client.get(path).json()
        if state.get('quota_pause'):
            return state
        time.sleep(.05)
    pytest.fail(state.get('reason'))


@pytest.mark.parametrize('action',['resume','stop','deadline'])
def test_quota_preserves_progress_across_restart(tmp_path,monkeypatch,action):
    monkeypatch.setenv('ALPHAQUEST_RESEARCH_SESSION_ROOT',str(tmp_path))
    rpcs=[FakeRPC(),FakeRPC(limits=dict(ordinaryUsageAllowed=False)),FakeRPC()]
    grant=install(monkeypatch,tmp_path,*rpcs)
    db=tmp_path/'datasets.sqlite3'
    with TestClient(create_app(db)) as client:
        plan=adaptive(upload(client),adapter='codex',approval=grant,max_calls=2)
        session=start(client,prepare(client,plan))
        sid=session['id']
        path=API+'/'+sid
        checkpoint=paused(client,path)
        assert checkpoint['quota_pause']['reason']=='quota_exhausted'
        assert checkpoint['wallet']['calls']==len(checkpoint['exchanges'])==1
        assert len(checkpoint['children'])==1 and not rpcs[1].prompts
    with TestClient(create_app(db)) as client:
        owner=client.app.state.sessions
        restored=paused(client,path)
        assert owner.delays[sid]==checkpoint['quota_pause']['retry_at_utc']
        assert restored['deadline_utc']==session['deadline_utc'] and not rpcs[2].started
        if action=='stop':
            client.post(path+'/stop',json=dict(revision=restored['revision'])).raise_for_status()
        else:
            with owner.lock:
                if action=='deadline':
                    owner.deadlines[sid]=(sid,time.monotonic()-1)
                from datetime import timedelta
                from alphaquest import research_sessions
                later=research_sessions.now()+timedelta(seconds=61)
                with monkeypatch.context() as clock:
                    clock.setattr(research_sessions,'now',lambda:later)
                    owner.tick()
        final=wait_for(client,path)
        assert final['children'][0]==checkpoint['children'][0]
        expected=2 if action=='resume' else 1
        assert len(final['children'])==expected and final['usage']['codex_turns_requested']==expected
        assert len(client.get(path+'/report').json()['trials'])==expected*2
        assert rpcs[2].started==(action=='resume')
        assert sid not in owner.delays
        assert client.post(path+'/replay').json()['provider_calls']==0

@pytest.mark.parametrize('reason',['timeout','cancelled'])
def test_stop_owned_cli_when_stdout_blocks(monkeypatch,tmp_path,reason):
    import subprocess
    import sys
    simulated_grant(monkeypatch,tmp_path)
    popen=subprocess.Popen
    owned=[]

    def launch(command,**kwargs):
        assert command[1:5]==['app-server','--stdio','--forced-login-method','chatgpt']
        assert kwargs['cwd']!=str(tmp_path) and 'OPENAI_API_KEY' not in kwargs['env']
        child=popen([sys.executable,'-I','-c','import time; time.sleep(15)'],**kwargs)
        owned.append(child)
        return child

    monkeypatch.setattr(codex.subprocess,'Popen',launch)
    before=time.monotonic()
    result=codex.exchange({},.3 if reason=='timeout' else 10,lambda:reason=='cancelled')
    assert time.monotonic()-before < 5
    assert result==dict(outcome=reason,cost=0,turn_requested=False)
    assert len(owned)==1 and owned[0].poll() is not None


def test_cancel_before_dispatch_and_reject_foreign_turn():
    rpc=FakeRPC()
    with pytest.raises(codex.Blocked,match='cancelled'):
        codex.run(rpc,{},lambda:True)
    assert not rpc.prompts
    rpc.events.append(('turn/completed',dict(turn=dict(id='other',status='completed'))))
    with pytest.raises(codex.Blocked,match='turn_interrupted'):
        codex.receive(rpc,'t','a')


def test_stdio_protocol_without_network(monkeypatch,tmp_path):
    import subprocess
    simulated_grant(monkeypatch,tmp_path)
    events=[dict(id=1,result={}),dict(id=2,result=dict(account=dict(type='chatgpt'))),
            dict(id=3,result=dict(thread=dict(id='t',ephemeral=True),sandbox=dict(type='readOnly',
                 networkAccess=False),isolatedDynamicTools=True,approvalPolicy='never',
                 model=codex.MODEL,modelProvider='openai')),dict(id=4,result=AVAILABLE),
            dict(id=5,result=dict(turn=dict(id='a'))),
            dict(method='item/completed',params=dict(threadId='t',turnId='a',item=dict(
                type='agentMessage',phase='final_answer',text='{"action":"reject"}'))),
            dict(method='turn/completed',params=dict(threadId='t',turn=dict(id='a',status='completed')))]
    stdin=BytesIO()
    proc=SimpleNamespace(stdin=stdin,stdout=BytesIO(b''.join(json.dumps(e).encode()+b'\n' for e in events)),
                         wait=lambda timeout:None)
    sent=[]
    stdin.close=lambda:sent.extend(json.loads(line) for line in stdin.getvalue().splitlines())
    monkeypatch.setattr(subprocess,'Popen',lambda *args,**kwargs:proc)
    result=codex.exchange({'scope':'test'},5,lambda:False)
    assert [r['method'] for r in sent]==['initialize','initialized','account/read','thread/start',
                                        'account/rateLimits/read','turn/start']
    assert result['turn_requested'] and result['candidate']=={'action':'reject'}
    assert json.loads(sent[-1]['params']['input'][0]['text'])=={'scope':'test'}
