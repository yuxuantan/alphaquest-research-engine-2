"""Pinned provider policy, reservation arithmetic and one-call connector boundary."""
from decimal import Decimal
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Literal

from pydantic import Field, StrictInt

from .optimization_cache import digest
from .planner_contract import Closed, Proposal, Scripted, TEMPLATE

MODEL = 'gpt-5.4-mini-2026-03-17'
ENDPOINT = 'https://api.openai.com/v1/responses'
INPUT, OUTPUT = 16384, 768
RATES = dict(input=750, cached=75, output=4500)  # integer billionths of USD per token
MAXIMUM = INPUT*RATES['input'] + OUTPUT*RATES['output']
FIELDS = 'synthetic-options-scope-revision-bars-trial-net-usd-counts-claims-limits-v1'


class Approval(Closed):
    version: Literal['operator-openai-v1']
    revision: StrictInt = Field(ge=1)
    endpoint: Literal['https://api.openai.com/v1/responses']
    snapshot: Literal['gpt-5.4-mini-2026-03-17']
    transfer: Literal['synthetic-options-scope-revision-bars-trial-net-usd-counts-claims-limits-v1']
    synthetic_rights: Literal['approved']
    retention: Literal['provider-terms-reviewed-store-false-local-sealed-history']
    credential: Literal['dedicated-connector-file']
    price: Literal['standard-0.75-0.075-4.50-per-million']
    max_call_nusd: StrictInt = Field(ge=MAXIMUM, le=1_000_000_000)
    session_nusd: StrictInt = Field(ge=MAXIMUM, le=1_000_000_000)
    min_interval_seconds: StrictInt = Field(ge=1, le=60)
    timeout_seconds: StrictInt = Field(ge=2, le=30)
    max_calls: StrictInt = Field(ge=1, le=4)


def approved():
    """The browser cannot supply or change this host-side grant."""
    location = os.getenv('ALPHAQUEST_PLANNER_APPROVAL')
    if not location:
        return None
    try:
        path = Path(location)
        if not path.is_absolute() or not path.with_suffix('.key').is_file():
            return None
        return Approval.model_validate_json(path.read_bytes())
    except (ValueError, OSError):
        return None


def policy(config):
    online = config.adapter == 'openai'
    grant = approved() if online else None
    if online and (not grant or config.approval != digest(grant.model_dump()) or config.max_calls > grant.max_calls):
        raise ValueError('A matching, scoped operator approval is required for online use.')
    if not online and config.approval is not None:
        raise ValueError('Scripted mode cannot use a provider grant.')
    return dict(adapter=config.adapter, model=MODEL if online else 'scripted-v1',
                endpoint=ENDPOINT if online else None, transfer=FIELDS if online else 'none',
                template_sha256=digest(TEMPLATE), schema_sha256=digest(Proposal.model_json_schema()),
                capability='structured-text-no-tools-v1', price_nusd=RATES if online else {},
                max_input_tokens=INPUT, max_output_tokens=OUTPUT, max_calls=config.max_calls,
                reserve_nusd=MAXIMUM if online else 0, cap_nusd=grant.session_nusd if grant else 0,
                grant=grant.model_dump() if grant else None)


def usd(amount):
    return format(Decimal(amount)/1_000_000_000, '.9f') if amount else '0.00'


def wallet(policy):
    return dict(cap=policy['cap_nusd'], reserved=0, spent=0, uncertain=0, calls=0)


def available(account):
    return account['cap'] - account['reserved'] - account['spent'] - account['uncertain']


def reserve(account, policy):
    if account['calls'] >= policy['max_calls']:
        raise ValueError('call_limit')
    if available(account) < policy['reserve_nusd']:
        raise ValueError('cost_limit')
    account['reserved'] += policy['reserve_nusd']
    account['calls'] += 1


def settle(account, maximum, cost):
    if maximum > account['reserved'] or (cost is not None and not 0 <= cost <= maximum):
        raise ValueError('Invalid settlement.')
    account['reserved'] -= maximum
    if cost is None:
        account['uncertain'] += maximum
    else:
        account['spent'] += cost


def wire(context):
    return dict(model=MODEL, store=False, service_tier='default', max_output_tokens=OUTPUT,
                instructions=TEMPLATE, input=json.dumps(context, separators=(',',':'),sort_keys=True),
                text=dict(format=dict(type='json_schema',name='proposal',strict=True,
                                      schema=Proposal.model_json_schema())))


def encoded(context):
    return json.dumps(wire(context),sort_keys=True,separators=(',',':')).encode()


def parse_response(data):
    """Discard everything except the typed candidate, usage and a bounded failure code."""
    if data.get('model') != MODEL or data.get('service_tier','default') != 'default':
        return dict(outcome='wrong_model',cost=None)
    usage = data.get('usage') or {}
    inputs = usage.get('input_tokens')
    cached = (usage.get('input_tokens_details') or {}).get('cached_tokens',0)
    outputs = usage.get('output_tokens')
    if (any(type(n) is not int for n in (inputs,cached,outputs)) or
            not (0 <= cached <= inputs <= INPUT and 0 <= outputs <= OUTPUT)):
        return dict(outcome='unknown_charge',cost=None)
    result = dict(cost=(inputs-cached)*RATES['input'] + cached*RATES['cached'] + outputs*RATES['output'],
                  tokens=dict(input=inputs,cached=cached,output=outputs))
    if data.get('status') != 'completed':
        return dict(result,outcome='truncated')
    content = [part for item in data.get('output',[]) if item.get('type')=='message'
               for part in item.get('content',[])]
    if any(item.get('type')=='refusal' for item in content):
        return dict(result,outcome='refused')
    if len(content)!=1 or content[0].get('type')!='output_text':
        return dict(result,outcome='invalid_schema')
    try:
        candidate = json.loads(content[0]['text'])
    except (KeyError,TypeError,ValueError):
        return dict(result,outcome='invalid_schema')
    return dict(result,outcome='proposal',candidate=candidate)


def exchange(context, config, pinned, seconds):
    if config.adapter == 'scripted':
        return dict(outcome='proposal',candidate=Scripted().propose(context),cost=0)
    if policy(config) != pinned:
        return dict(outcome='approval_changed',cost=0)
    payload = encoded(context)
    if len(payload) > INPUT//2:
        return dict(outcome='context_limit',cost=0)
    # Only the fixed connector reads the credential. No key in the portal,
    # optimization workers, argv, environment, exchange ledger or stderr.
    try:
        proc = subprocess.run([sys.executable,'-I',str(Path(__file__).with_name('planner_connector.py'))],
            input=payload,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=seconds,check=True)
        answer = json.loads(proc.stdout)
        if answer.get('status') == 'rate_limited':
            return dict(outcome='rate_limited',cost=None, retry_after=answer.get('retry_after'))
        return parse_response(answer)
    except subprocess.TimeoutExpired:
        return dict(outcome='timeout',cost=None)
    except Exception:
        return dict(outcome='unknown_charge',cost=None)
