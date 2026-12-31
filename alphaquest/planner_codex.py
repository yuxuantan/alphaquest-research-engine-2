"""One ephemeral, tool-free proposal through the local ChatGPT-authenticated Codex CLI."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time

from .planner_contract import Proposal, TEMPLATE
from . import discovery_planner

MODEL = 'gpt-6.3-astra'
BASE = ('You are an isolated synthetic development research planner. Only return a JSON decision. '
        'Do not access tools, files, other systems or any account.')
INSTRUCTIONS = (TEMPLATE + ' Start with G2 if available. After each observed grid, choose a useful '
                'untried comparison or sensitivity test based on all latest claims. Zero trades '
                'provide no performance evidence. Stop when no informative option remains.')
TIMEOUT = 60
USAGE_CEILING = 90
MAX_LINE = 1024 * 1024


def executable():
    """The operator selects an absolute executable on the server, never through HTTP."""
    path = Path(os.environ.get('ALPHAQUEST_CODEX_CLI', ''))
    if not path.is_absolute() or path.name.lower() not in ('codex', 'codex.exe') or not path.is_file():
        raise ValueError('Codex CLI is not enabled for this pilot.')
    return path.resolve(strict=True)


def grant():
    try:
        path = executable()
        with path.open('rb') as stream:
            checksum = sha256()
            while data := stream.read(1024*1024):
                checksum.update(data)
    except (ValueError, OSError):
        return None
    return dict(version='codex-chatgpt-v1', cli_sha256=checksum.hexdigest(), model=MODEL,
                timeout_seconds=TIMEOUT, max_calls=4, usage_ceiling_pct=USAGE_CEILING,
                isolated_dynamic_tools=True, authentication='chatgpt', provider_fallback=False,
                transfer='synthetic-development-claims-v1')


def wire(context):
    """The exact request content, excluding transport IDs."""
    if context.get('version') == 'research-planning-v1':
        from . import planning_study
        if set(context) != {'version', 'rounds'}:
            raise ValueError('Only fixed planning histories are supported.')
        return planning_study.next_request(context['rounds'])
    discovery = context.get('version') == discovery_planner.VERSION
    schema = (discovery_planner.Proposal if discovery else Proposal).model_json_schema()
    instructions = discovery_planner.TEMPLATE if discovery else INSTRUCTIONS
    if context.get('version') == 'program-synthetic-v1':
        from .program_plan import Composition, PROMPT
        instructions = PROMPT
        schema = Composition.model_json_schema()
    if context.get('version') == 'opening-development-v1':
        from .night_plan import Design, Review, PROMPTS
        instructions = PROMPTS[context['task']]
        schema = (Design if context['task']=='design' else Review).model_json_schema()
    if context.get('version') in ('synthetic-advisor-v1', 'blinded-advisor-v1'):
        if context['version'] == 'blinded-advisor-v1':
            from . import advisor_blind as advisor_study
        else:
            from . import advisor_study
        if set(context) != {'version', 'order'}:
            raise ValueError('Only the fixed synthetic advisor study is supported.')
        context = advisor_study.transfer(context['order'])
        instructions = advisor_study.PROMPT
        schema = advisor_study.Reply.model_json_schema()
    return structured_request(context, instructions, schema)


def structured_request(context, instructions, schema):
    """Format a closed request without opening a connection or reading account state."""
    # Use singleton enums for providers supporting the strict structured-output subset.
    for field in schema['properties'].values():
        if 'const' in field:
            field['enum'] = [field.pop('const')]
    return dict(model=MODEL, baseInstructions=BASE,
                developerInstructions=instructions,
                input=[dict(type='text', text=json.dumps(context,sort_keys=True,separators=(',',':')))],
                outputSchema=schema, effort='low')


def environment():
    # No API keys, base URL overrides, caller session IDs or alternate auth homes.
    allowed = {'USERPROFILE','HOME','LOCALAPPDATA','APPDATA','TEMP','TMP','SYSTEMROOT','WINDIR',
               'SYSTEMDRIVE','HOMEPATH','HOMEDRIVE','PATH','PROGRAMFILES','PROGRAMDATA','LANG'}
    return {k:v for k,v in os.environ.items() if k.upper() in allowed}


class Blocked(Exception):
    """Only fixed reason codes cross the connector boundary."""


class Transport:
    def __init__(self, proc):
        self.proc = proc
        self.started = False
        self.total = 0

    def read(self):
        raw = self.proc.stdout.readline(MAX_LINE+1)
        self.total += len(raw)
        if not raw or len(raw)>MAX_LINE or self.total > 8*MAX_LINE:
            raise Blocked('codex_transport')
        event = json.loads(raw)
        if 'method' in event and 'id' in event:
            raise Blocked('unexpected_tool_request')
        if event.get('method') in ('model/rerouted','model/reroute'):
            raise Blocked('model_changed')
        if event.get('method') == 'error':
            raise Blocked('turn_interrupted')
        return event

    def call(self, seq, method, params):
        request = dict(method=method,params=params)
        if seq:
            request['id'] = seq
        self.proc.stdin.write(json.dumps(request).encode()+b'\n')
        self.proc.stdin.flush()
        if seq:
            while True:
                event = self.read()
                if event.get('id') == seq:
                    if 'error' in event:
                        raise Blocked('codex_request_failed')
                    return event['result']


@contextmanager
def connection(seconds, cancelled):
    with tempfile.TemporaryDirectory(prefix='aq-codex-') as cwd:
        command = [str(executable()),'app-server','--stdio','--forced-login-method','chatgpt',
                   '-c','features.apps=false','-c','features.hooks=false','-c','mcp_servers={}',
                   '-c','web_search="disabled"']
        proc = subprocess.Popen(command,cwd=cwd,env=environment(),stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        done = threading.Event()
        reason = []

        until = time.monotonic()+seconds

        def watch():
            while not done.wait(.2):
                try:
                    stop = time.monotonic() >= until or cancelled()
                except Exception:
                    stop = True
                if stop and not done.is_set():
                    reason.append('timeout' if time.monotonic() >= until else 'cancelled')
                    proc.kill()
                    return

        monitor = threading.Thread(target=watch,daemon=True)
        monitor.start()
        try:
            yield Transport(proc)
        finally:
            done.set()
            monitor.join()
            try:
                proc.stdin.close()
                proc.wait(timeout=2)
            except (OSError,subprocess.TimeoutExpired):
                proc.kill()
                proc.wait()
            finally:
                proc.stdout.close()
            if reason:
                raise Blocked(reason[0])


def allowance(response):
    """A reset clock can schedule a check. Only the service can establish eligibility."""
    limits = response.get('rateLimits') or {}
    windows = [limits[k] for k in ('primary','secondary') if limits.get(k)]
    if response.get('ordinaryUsageAllowed') is False or limits.get('rateLimitReachedType') or limits.get('spendControlReached'):
        return 'quota_exhausted'
    if response.get('ordinaryUsageAllowed') is not True or not windows:
        return 'allowance_unknown'
    for window in windows:
        used = window.get('usedPercent')
        if type(used) not in (int,float) or not 0 <= used <= 100:
            return 'allowance_unknown'
        if used >= USAGE_CEILING:
            return 'quota_reserve'
    return None


def receive(rpc, thread_id, turn_id):
    answer = None
    tokens = None
    while True:
        event = rpc.read()
        method, params = event.get('method'), event.get('params') or {}
        if params.get('threadId') != thread_id:
            continue
        if method == 'turn/completed':
            turn = params['turn']
            if turn['id'] != turn_id or turn['status'] != 'completed':
                raise Blocked('turn_interrupted')
            break
        if params.get('turnId') != turn_id:
            continue
        if method == 'thread/tokenUsage/updated':
            usage = params['tokenUsage']['total']
            keys = ('inputTokens','cachedInputTokens','outputTokens','totalTokens')
            if all(type(usage.get(k)) is int and usage[k]>=0 for k in keys):
                tokens = {k:usage[k] for k in keys}
        if method == 'item/completed':
            item = params['item']
            if item['type'] not in ('userMessage','agentMessage','reasoning'):
                raise Blocked('unexpected_item')
            if item['type']=='agentMessage' and item.get('phase') in (None,'final_answer'):
                if answer is not None:
                    raise Blocked('multiple_answers')
                answer = item['text']
    if not answer:
        raise Blocked('missing_answer')
    try:
        candidate = json.loads(answer) if len(answer)<4096 else None
    except ValueError:
        candidate = None
    return dict(outcome='proposal',candidate=candidate,tokens=tokens)


def run(rpc, context, cancelled, *, before_turn=None):
    rpc.call(1,'initialize',dict(clientInfo=dict(name='alphaquest',version='2.1'),
                                capabilities=dict(experimentalApi=True)))
    rpc.call(None,'initialized',{})
    auth = rpc.call(2,'account/read',dict(refreshToken=False))
    if (auth.get('account') or {}).get('type') != 'chatgpt':
        raise Blocked('chatgpt_login_required')
    request = wire(context)
    options = dict(environments=[],modelProvider='openai',approvalPolicy='never',sandbox='read-only',
                   allowProviderModelFallback=False,ephemeral=True,isolatedDynamicTools=True,dynamicTools=[])
    for field in ('model','baseInstructions','developerInstructions'):
        options[field] = request.pop(field)
    thread = rpc.call(3,'thread/start',options)
    sandbox = thread.get('sandbox') or {}
    if (thread.get('isolatedDynamicTools') is not True or thread['thread'].get('ephemeral') is not True
            or thread.get('approvalPolicy')!='never' or sandbox.get('type')!='readOnly'
            or sandbox.get('networkAccess') is not False or thread.get('modelProvider')!='openai'
            or thread.get('model')!=MODEL):
        raise Blocked('isolation_or_model_mismatch')
    availability = rpc.call(4,'account/rateLimits/read',{})
    if reason := allowance(availability):
        return dict(outcome=reason,deferred=True)
    if before_turn is not None:
        try:
            current = before_turn()
        except Exception:
            current = False
        if not current:
            raise Blocked('stale_context')
    if cancelled():
        raise Blocked('cancelled')
    thread_id = thread['thread']['id']
    rpc.started = True
    response = rpc.call(5,'turn/start',dict(request,threadId=thread_id))
    return receive(rpc,thread_id,response['turn']['id'])


def exchange(context, seconds, cancelled, *, before_turn=None):
    rpc = None
    try:
        with connection(seconds,cancelled) as rpc:
            result = run(rpc,context,cancelled,before_turn=before_turn)
    except Blocked as error:
        result = dict(outcome=str(error))
    except Exception:
        result = dict(outcome='codex_unavailable')
    return dict(result, cost=0, turn_requested=bool(rpc and rpc.started))
