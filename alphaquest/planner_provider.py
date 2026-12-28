"""Scripted control and ChatGPT Codex. The legacy wire format is for sealed replay only."""
from decimal import Decimal
import json

from . import planner_codex
from .optimization_cache import digest
from .planner_contract import Proposal, Scripted, TEMPLATE


def policy(config):
    online = config.adapter == 'codex'
    grant = planner_codex.grant() if online else None
    if online and (not grant or config.approval != digest(grant) or config.max_calls > grant['max_calls']):
        raise ValueError('Review the configured Codex CLI and confirm a fresh preview.')
    if not online and (config.adapter != 'scripted' or config.approval is not None):
        raise ValueError('Only scripted or ChatGPT Codex planning is available.')
    result = dict(adapter=config.adapter, model=planner_codex.MODEL if online else 'scripted-v1',
                  endpoint=None, transfer=grant['transfer'] if grant else 'none',
                  template_sha256=digest(TEMPLATE), schema_sha256=digest(Proposal.model_json_schema()),
                  capability='structured-text-no-tools-v1', price_nusd={}, max_calls=config.max_calls,
                  reserve_nusd=0, cap_nusd=0, grant=grant)
    if online:
        result.update(capability='codex-isolated-v1', protocol_sha256=digest(planner_codex.wire({})))
    else:
        result.update(max_input_tokens=16384, max_output_tokens=768)
    return result


def exchange(context, config, pinned, seconds, cancelled=lambda:False):
    if config.adapter == 'scripted':
        return dict(outcome='proposal',candidate=Scripted().propose(context),cost=0)
    if policy(config) != pinned:
        return dict(outcome='approval_changed',cost=0)
    return planner_codex.exchange(context,seconds,cancelled)


def request_hash(context, policy):
    if policy['adapter'] == 'codex':
        return digest(planner_codex.wire(context))
    if policy['adapter'] == 'openai':
        return digest(wire(context))
    return digest(context)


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
    """Historical M2 payload for replay. No transport or key support."""
    return dict(model='gpt-5.4-mini-2026-03-17', store=False, service_tier='default', max_output_tokens=768,
                instructions=TEMPLATE, input=json.dumps(context, separators=(',',':'),sort_keys=True),
                text=dict(format=dict(type='json_schema',name='proposal',strict=True,
                                      schema=Proposal.model_json_schema())))
