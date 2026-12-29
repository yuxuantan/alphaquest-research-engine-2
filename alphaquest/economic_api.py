"""Operator assessment of closed sessions. No discovery projection or result cache."""
from datetime import datetime, timezone
from decimal import Decimal
import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from . import prop_sim, prop_portfolio, prop_sim_selection
from .economic_sources import closed, generated
from .optimization_cache import digest
from .prop.adapter import canonical
from .prop.complementary_assessment import RULES
from .prop.phase_dispatch import module_for
from .prop.phase_search import validate_phase_work
from .prop.sizing import TradeHandling
from .research import ResearchConflict, dates_for
from .research_access import coverage
from .session_errors import checked

router = APIRouter(prefix='/{sid}/economics')
PILOTS = {'d01b715bdede5fe44ed8f894152870e23440e058e19a37451f7573d1872325c1'}


class Exploratory(prop_sim.Configuration):
    selections: list[prop_sim.Selection] = Field(default_factory=list, max_length=0)
    automatic: Literal[False] = False
    search_kind: Literal['fixed_contracts'] = 'fixed_contracts'
    evaluation_trade_handling: TradeHandling = Field(default_factory=TradeHandling)
    funded_trade_handling: TradeHandling = Field(default_factory=TradeHandling)


class Proposal(BaseModel):
    model_config = ConfigDict(extra='forbid')
    route: Literal['generated','qualified','contribution']
    configuration: dict
    minimum_receipts_usd: StrictInt | None = Field(default=None, ge=1, le=1000000000)
    maximum_acquisition_usd: StrictInt | None = Field(default=None, ge=1, le=1000000000)
    maximum_days: StrictInt | None = Field(default=None, ge=1, le=3650)


class Approval(BaseModel):
    model_config = ConfigDict(extra='forbid')
    proposal: Proposal
    preview_sha256: str = Field(pattern='^[0-9a-f]{64}$')
    confirmed_work: StrictInt = Field(gt=0)


def pilot(state, wid):
    declaration = state.campaign_workflows.raw(wid)['declaration']
    dataset = state.store.get(declaration['dataset']['id'])
    if not dataset or dataset['sha256'] not in PILOTS or dataset['sha256'] != declaration['dataset']['sha256']:
        raise ResearchConflict('Only reviewed synthetic campaign data are authorized.')
    for role in ('is','oos'):
        state.research_access.check_development(dataset, coverage(dataset,dates_for(declaration['plan'],role)))


def phase_work(manifest, qualified):
    phase = manifest['phase']
    search = module_for(phase).parse_request(manifest['request'])
    members = len(search.candidates)
    frozen = min(members,prop_sim_selection.POLICY[phase+'_maximum']) if qualified else 0
    candidate = search.candidates[0]
    paths = candidate.simulation.simulations
    evaluation = phase == 'evaluation'
    deadlines = RULES['evaluation_deadlines'] if evaluation else [search.horizon_calendar_days]
    units = dict(is_paths=members*paths, ordinary_frozen_oos=frozen*paths, chronological_replays=frozen,
                 comparisons=2*frozen*len(deadlines)*RULES['account_paths'],
                 stresses=5*frozen*RULES['stress_paths'], chronological_starts=frozen*RULES['account_starts'],
                 historical_refits=RULES['historical_replicates'])
    if evaluation and candidate.profile.profile_id=='apex-50k-eod':
        units['renewal_chains']=(members+frozen)*candidate.sampling.chain_simulations
    if not evaluation:
        units['precision_replicates']=(members+frozen)*search.bootstrap_replicates
    return dict(is_members=members, maximum_frozen=frozen, deadlines_days=deadlines if frozen else [],
                units=units, maximum_work=sum(units.values()), search_estimate=validate_phase_work(search),
                jobs=1+int(bool(frozen)), objective=manifest['selection_objective'],
                terms=manifest['request'], calculation_key=manifest['calculation_key'],
                implementation_sha256=digest(manifest['numerical_implementation']),
                access=manifest['source_checks'][0]['prior_access'])


def campaign_evidence(state, source):
    runs = state.runs
    mc = UUID(str(source['selection']['monte_carlo_id'])).hex
    return dict(is_summary=runs.get(source['source_backtest_id'])['summary'],
                oos_summary=runs.get(source['oos_report_id'])['summary'],
                monte_carlo='/api/prop-analyses/'+mc+'/downloads/analysis.zip',
                limitation='Operator-selected after strategy OOS access. Historical campaign evidence only.')


def plan(request, sid, proposal, *, market_trial=None):
    state = request.app.state
    session, proof = closed(state,sid)
    route = proposal.route
    kind = {'generated':Exploratory,'qualified':prop_sim.Configuration,
            'contribution':prop_portfolio.PortfolioRequest}[route]
    body = kind.model_validate(proposal.configuration)
    account = prop_sim.account_defaults(body.profile_id)
    preview = dict(version='operator-economics-v1', session_id=sid, session_sha256=session['checks']['report.json'],
                   proposal=proposal.model_dump(), route=route, id=body.request_id.hex, role='operator_assessment_only',
                   provider_reference={k:account[k] for k in ('evaluation_rules','funded_rules','notes')},
                   disclosure='Descriptive synthetic estimates. Conditional simulation precision only. Human review required. No live authorization.')
    if route != 'generated':
        for selection in body.selections:
            pilot(state,selection.workflow_id.hex)
        preview['relationship']='Separate operator-selected campaign. Its results never validate the session strategy.'
    if route=='contribution':
        if not body.contribution:
            raise ValueError('Declare the baseline and addition before replay.')
        info=prop_portfolio.metadata(request,body)
        units=dict(allocation_search=info['allocation_count'],selected_replays=3,
                   abstention_alternative=1,portfolio_contrasts=9,execution_pair=2)
        preview.update(portfolio=info, units=units, maximum_work=sum(units.values()), jobs=1,
                       statistical_evidence=[campaign_evidence(state,s) for s in info['sources']],
                       implementation_sha256=digest(prop_portfolio.implementation()))
        return preview,body,{}
    if body.background_prepare:
        raise ValueError('Research binds both checked source identities at launch.')
    if route=='generated':
        if market_trial is None:
            source=generated(state,sid)
        else:
            from .market_run import economic_source
            source=economic_source(state,session,proof,market_trial)
            preview.update(disclosure='Retrospective development only. Saved opportunity schedule, '
                'fixed MNQ sizing and declared MNQ costs. No independent validation or campaign qualification.')
        record=state.runs.get(source['source_backtest_id'])
        if market_trial is None and Decimal(body.commission_per_mnq_side)!=Decimal(record['execution_settings']['commission_per_contract_per_side']):
            raise ValueError('Preserve the generated run commission.')
        definitions=prop_sim.declarations(body,dict(source,_native=record))
        manifests={p:state.campaigns.expand(d) for p,d in definitions.items()}
    else:
        if not body.automatic or not body.evaluation_trade_handling or not body.funded_trade_handling:
            raise ValueError('Qualified assessment requires automatic frozen comparisons and explicit v2 handling.')
        info,definitions=prop_sim.check(request,body)
        source,manifests=dict(info['source']),info['phases']
        source['statistical_evidence']=campaign_evidence(state,source)
        preview.update(frozen_policy=prop_sim_selection.POLICY,comparison_rules=RULES,disclosure=info['disclosure'])
    work={p:phase_work(m,route=='qualified') for p,m in manifests.items()}
    preview.update(source=source, phases=work, workers=body.workers, maximum_work=sum(w['maximum_work'] for w in work.values()),
        jobs=sum(w['jobs'] for w in work.values()),campaign_ids={p:d.campaign_id for p,d in definitions.items()})
    return preview,body,definitions


def launch(request,sid,approval,*,admitted=None,market_trial=None):
    state=request.app.state
    with state.prop_analyses.lock:
        preview,body,definitions=plan(request,sid,approval.proposal,market_trial=market_trial)
        if approval.preview_sha256!=digest(preview) or approval.confirmed_work!=preview['maximum_work']:
            raise ResearchConflict('Terms, work or source changed. Review a fresh preview.')
        if admitted is not None and not admitted():
            raise ResearchConflict('Overnight window closed.')
        key=preview['id']
        with state.runs.connect() as db:
            row=db.execute('SELECT session_id,preview_sha256 FROM session_economic_links WHERE id=?',(key,)).fetchone()
            if row and row!=(sid,digest(preview)):
                raise ResearchConflict('Assessment identity is already bound.')
            if not row:
                if preview['route']!='contribution':
                    with state.prop_analyses.connect() as jobs:
                        active=jobs.execute("SELECT COUNT(*) FROM analyses WHERE status IN ('queued','running')").fetchone()[0]
                    if active+len(definitions)>8:
                        raise ResearchConflict('Analysis queue lacks room for both independent searches.')
                db.execute('INSERT INTO session_economic_links VALUES (?,?,?,?,?)',
                    (key,sid,datetime.now(timezone.utc).isoformat(),canonical(preview),digest(preview)))
        if preview['route']=='generated':
            for declaration in definitions.values():
                state.campaigns.create(declaration)
            for declaration in definitions.values():
                state.campaigns.run(declaration.campaign_id)
        elif preview['route']=='qualified':
            prop_sim.launch(request,body)
        else:
            prop_portfolio.launch(request,body)
        return dict(id=key,session_id=sid)


@router.post('/source')
def save_source(request:Request,sid:UUID):
    return checked(lambda:generated(request.app.state,sid.hex,publish=True))


@router.post('/preview')
def preview(request:Request,sid:UUID,proposal:Proposal):
    result=checked(plan,request,sid.hex,proposal)[0]
    return dict(result,preview_sha256=digest(result))


@router.post('',status_code=202)
def submit(request:Request,sid:UUID,approval:Approval):
    return checked(launch,request,sid.hex,approval)


def links(state,sid):
    closed(state,sid)
    with state.runs.connect() as db:
        rows=db.execute('SELECT declaration,preview_sha256 FROM session_economic_links WHERE session_id=? ORDER BY created DESC',(sid,)).fetchall()
    result=[]
    for raw,seal in rows:
        item=json.loads(raw)
        if digest(item)!=seal or item['session_id']!=sid:
            raise ResearchConflict('Assessment link changed.')
        result.append(dict(item,preview_sha256=seal))
    return result


@router.get('')
def history(request:Request,sid:UUID):
    return checked(links,request.app.state,sid.hex)


@router.get('/options')
def options(request:Request,sid:UUID):
    state=request.app.state
    checked(closed,state,sid.hex)
    return campaign_options(request)


def campaign_options(request):
    state=request.app.state
    with state.runs.connect() as db:
        workflows=[wid for wid, in db.execute('SELECT workflow_id FROM campaign_oos_state')]
    allowed=set()
    for wid in workflows:
        try:
            pilot(state,wid)
        except (ResearchConflict,KeyError,ValueError):
            continue
        allowed.add(wid)
    result=prop_sim.candidates(request,allowed_workflows=allowed)
    return [dict(selection=s['selection'],label=f"{s['dataset']['name']} · {s['strategy_id']} · candidate {s['selection']['candidate']} · {s['source_backtest_id'][:8]}")
            for s in result['items']]


def link(request,sid,key):
    item=next((i for i in links(request.app.state,sid) if i['id']==key),None)
    if not item:
        raise KeyError('Unknown assessment for this session.')
    return item


@router.get('/{key}')
def report(request:Request,sid:UUID,key:UUID,download:bool=False):
    from .economic_report import summary
    item=checked(link,request,sid.hex,key.hex)
    result=checked(summary,request,item)
    if download:
        return Response(canonical(result),media_type='application/json',
            headers={'Content-Disposition':f'attachment; filename="economics-{key.hex}.json"'})
    return result


@router.post('/{key}/stop')
async def stop(request:Request,sid:UUID,key:UUID):
    from starlette.concurrency import run_in_threadpool
    item=await run_in_threadpool(checked,link,request,sid.hex,key.hex)
    if item['route']!='generated':
        return await prop_sim.stop(key,request)
    return await run_in_threadpool(checked,cancel_generated,request.app.state,item)


def cancel_generated(state,item):
    def cancel():
        with state.prop_analyses.lock:
            active=[]
            with state.prop_analyses.connect() as db:
                for cid in item['campaign_ids'].values():
                    row=state.campaigns.get(cid)
                    if row['status'] in ('queued','running'):
                        if db.execute('SELECT 1 FROM research_campaigns WHERE analysis_id=? AND id<>?',
                                      (row['analysis_id'],cid)).fetchone():
                            raise ResearchConflict('Shared study still in use by another campaign.')
                        active.append(row['analysis_id'])
            for aid in active:
                state.prop_analyses.cancel_phase(aid)
        return dict(status='stop requested')
    return cancel()
