"""Closed synthetic event studies. Only the server chooses roles and research policy."""
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from pydantic import Field

from . import discovery_memory, session_evidence
from .backtest_requests import ExecutionSettings
from .datasets import COLUMNS
from .discovery_thesis import FAMILY, FIXTURE, Reversal, comparison
from .optimization_cache import digest, engine_identity
from .planner_contract import Closed
from .research import ResearchConflict
from .research_folds import inventory_sessions
from .session_calendar import load_calendar
from .session_limits import MIB, check_space

# Pinned public sources. Each specification fixes first day, development
# session count and total rows (including the one excluded session).
SMALL = ('2026-04-06', 6, 385)
LARGE = ('2026-02-23', 24, 1375)
SOURCES = {
    'fe85d30b38d3b7e58ade6f7f87b0a87080c04c2e0e6edd9fb4640c906c451c4e': LARGE,  # M7 high-amplitude control
    '9e3ea21c39d4c32ccfa91e8c843fbc7c2a1c22edfcf6a1bc6eccb689b3a72bd7': LARGE,  # AT10
    FIXTURE: ('2026-01-05', 2, 300),
    '946e6373142c157e12d9feaa8f11bc234347d81a74f264a13b41152a9adfef45': SMALL,
    '965c7e5606a4e3fac17b4122ffe160657822dab4026c0120acb7e658928b8011': SMALL,
    'd32def8b2ce704f9ab9891832300daba5b85c20a4a6c2709950ce1c16ffcca66': SMALL,
    '30fc0c6f0bde0b6bc248e9fbf252c68713e19a53af8e24cca3c5c43b3f05b81e': LARGE,
    '9f2179f188f8e29d054e20e0a0ef3e8c75e07f12f6055d7a969d478326b1c681': LARGE,
    'd5271b068ba68bc4528fa7c0e4ffdf35cffe73cda69c736bd55adf8a92826667': LARGE,
    '9387b6382bc2fde247cddfb32dde95d272abddffd61da9334fd87211eb3150bd': LARGE,
    'cd11214f921b06dc941bb0d990812aac441e62d602532da1282468b4591a035e': (*LARGE[:2], 1374),
}
HORIZONS = [3, 5, 10]
ROLE = 'synthetic_development'
POLICY = dict(version='opening-paired-v1', blocks=4, minimum_pairs_per_block=3,
              full_pairing=True, stress_extra_ticks_per_side=1, width_band_ticks=8,
              time_band_ends=['09:05','09:10','09:15','09:20'],
              baseline='Flat cash and nearest unused earlier non-trigger in the same block',
              match=['Chicago minute','session type','width band','prior upside break','side','horizon'],
              availability='Completed closes only. One event per candidate date. Controls first, alternating.',
              range='All 30 closes 08:31 through 09:00 Chicago. Freeze high and low.',
              vwap='Cumulative positive volume times typical price from 08:31 through signal / total volume',
              outcome='Next consecutive open to horizon close. Missing minutes exclude. No shortened horizons.',
              exclusions=['missing feature or volume','later trigger','no earlier match',
                          'beyond window','missing next open','incomplete path'],
              search='One rule, one cutoff, three horizons, one stress. Time and width groups are diagnostic only.',
              overlap='First trigger only, even when its label fails. Never replace a missing control.',
              distribution='Linear quantiles of sorted values at (count minus one) times probability.',
              uncertainty='Leave one chronological block out. Dependent horizons. No confidence claim.',
              reject='Adequate and net or paired mean nonpositive throughout block omissions and overall.',
              advance='Adequate and all net, paired and stressed net means strictly positive throughout.',
              otherwise='Inconclusive if coverage or stability fails. Exploratory review only.')


class Study(Closed):
    version: Literal['event-study-is-v1']
    purpose: str = Field(min_length=1, max_length=240, pattern=r'\S')
    dataset_id: str
    parent: str | None = Field(default=None, pattern=r'^[a-f0-9]{32}/[2-4]$')
    trigger: Literal['continuation','below_vwap','inside_range']
    clock: Literal['America/Chicago']
    benchmark: Literal['paired']
    latest: Literal['09:10','09:15','09:20']
    primary: Literal[3,5,10]
    endpoint: str = Field(pattern=r'^09:(?:0[3-9]|1[0-9]|2[0-5])$')
    commission: str = Field(pattern=r'^[0-9]{1,4}(?:\.[0-9]{1,4})?$')
    slippage_ticks: int = Field(ge=0, le=10)
    duration_seconds: int = Field(ge=1, le=43200)
    reserve_seconds: int = Field(ge=5, le=3600)
    worker_memory_mib: int = Field(ge=512, le=4096)
    storage_mib: int = Field(ge=1, le=512)


def eligible(data):
    return bool(data and data['sha256'] in SOURCES and data['row_count'] == SOURCES[data['sha256']][2]
                and data['name'].upper().startswith('SYNTHETIC') and data['symbol'] == 'MNQ'
                and data['source_timezone'] == 'America/Chicago' and data['columns'] == COLUMNS
                and not data.get('tick_data') and data['bytes'] <= MIB
                and data['instrument_settings'] == dict(tick_size='0.25', point_value='2'))


def dates(dataset):
    first, count, _ = SOURCES[dataset['sha256']]
    return [str(date.fromisoformat(first) + timedelta(days=i//5*7 + i%5)) for i in range(count+1)]


def scope(state, dataset):
    if not eligible(dataset):
        raise ValueError('Select a reviewed synthetic MNQ minute source with its original settings.')
    days = dates(dataset)[:-1]
    state.research_access.check_development(dataset, dict(sessions=days))
    return days


def rule_for(m):
    if m.trigger == 'continuation':
        return dict(family=FAMILY, symbol='MNQ', clock=m.clock, contracts=1, direction='long',
                    range_closes='(08:30, 09:00]', observation='Completed close above range high',
                    condition='First following close still above range high', latest=m.latest,
                    entry='next observed open', horizon=f'{m.primary} minutes from entry')
    return comparison(None, Reversal(trigger=m.trigger, latest=m.latest, horizon=str(m.primary),
                                     mechanism='trapped_buyers'))


def parent_link(state, dataset, m, rule):
    if not m.parent:
        return None
    sid = m.parent.split('/')[0]
    seals = dict(discovery_memory.permitted(state.sessions, dataset))
    if sid not in seals:
        raise ResearchConflict('Unavailable development parent.')
    original = state.sessions.get(sid)
    report = session_evidence.read(state.sessions, original)
    item = next((r for r in report['session'].get('decisions', []) if r['revision']==m.parent), None)
    if (not item or item['rule'] != rule or item['action'] != 'investigate'
            or original['status'] != 'complete' or original['checks']['report.json'] != seals[sid]
            or original['discovery']['role'] != ROLE or original['discovery']['lineage'] != discovery_memory.LINEAGE):
        raise ResearchConflict('Study must match the original development proposal.')
    return dict(revision=m.parent, seal=seals[sid], mechanism=item['mechanism'],
                counterargument=item['counterargument'], sources=item['sources'], costs=item['costs'])


def validate(state, m):
    dataset = state.store.get(m.dataset_id)
    days = scope(state, dataset)
    rule = rule_for(m)
    parent = parent_link(state, dataset, m, rule)
    if m.duration_seconds - m.reserve_seconds < 10 or m.storage_mib < 12:
        raise ValueError('Reserve 10 worker seconds plus publication time and at least 12 MiB.')
    check_space(state.runs.root, 12*MIB)
    # Inventory rehashes the source even on a cache hit. No alternate CSV digest for bars.
    if dataset.get('csv_sha256',dataset['sha256'])!=dataset['sha256']:
        raise ResearchConflict('Study source changed.')
    inventory = inventory_sessions(state.store, m.dataset_id)
    if inventory['sessions'] != dates(dataset):
        raise ResearchConflict('Unexpected session calendar.')
    calendar = load_calendar(symbol='MNQ')
    schedule = []
    for i, day in enumerate(days):
        plan = calendar.plan(date.fromisoformat(day), 925)
        if not plan.cutoff or plan.cutoff.strftime('%H:%M') < '09:00':
            raise ValueError('No opening coverage for this session.')
        schedule.append(dict(day=day, block=1+i//6, kind=plan.kind, candidate=bool(i%2),
                             end=min(m.endpoint, plan.cutoff.strftime('%H:%M')),
                             sha256=inventory['session_content_sha256'][day]))
    bars = sum(inventory['counts'][d] for d in days)
    commission = format(Decimal(m.commission).normalize(), 'f')
    config = ExecutionSettings(initial_capital='50000',slippage_ticks=m.slippage_ticks,
                               commission_per_contract_per_side=commission).execution_config(dataset)
    round_trip = 2*(config.commission_per_contract_per_side/config.point_value +
                    config.tick_size*config.slippage_ticks)
    costs = dict(commission=commission, slippage_ticks=config.slippage_ticks, tick=str(config.tick_size),
                 point_value=str(config.point_value), points=format(round_trip.normalize(),'f'))
    engine = engine_identity()
    study = dict(role=ROLE, source=dataset['sha256'], schedule=schedule, calendar=calendar.metadata(),
                 trigger=m.trigger, rule=rule, rule_id=digest(rule), primary=m.primary, horizons=HORIZONS,
                 endpoint=m.endpoint, policy=POLICY, costs=costs)
    key = digest(dict(protocol=m.version, study=study, engine=engine))
    from .event_evidence import lookup, predecessor
    prior = lookup(state.sessions, dataset, experiment=key)
    budget = dict(executions=0, prop_executions=0, external_usd='0.00', workers=1, studies=1,
                  reserved_bytes=12*MIB, report_bytes=8*MIB, worker_memory_bytes=m.worker_memory_mib*MIB,
                  max_bars=bars, max_candidates=len(days)//2, max_trigger_checks=len(days)*20,
                  max_matches=len(days)//2*3, max_label_rows=len(days)*len(HORIZONS))
    preview = dict(mandate=m.model_dump(), engine=engine, experiment_sha256=key,
                   study=study, parent=parent, budget=budget, reuse=prior[0] if prior else None,
                   previous_design=predecessor(state.sessions,dataset,m.trigger),
                   plan=dict(is_start=days[0], is_end=days[-1], is_bars=bars, strategy_id='event_study'))
    preview['preview_sha256'] = digest(preview)
    return preview, dataset, None, None
