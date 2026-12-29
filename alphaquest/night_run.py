"""One durable coordinator step on the portal's existing optimization executor."""
from datetime import datetime
from decimal import Decimal
import logging
import time
from uuid import UUID, uuid5

from . import night_plan as plan, planner_codex, recipe_plan, session_evidence
from .optimization_cache import digest, engine_identity
from .research import ResearchConflict
from .research_sessions import ACTIVE, now, save
from .session_limits import check_space

log=logging.getLogger(__name__)


def initial(preview):
    if preview['night']['version']=='research-program-v1':
        from . import program_run
        return program_run.initial(preview)
    if preview['night']['version'] in ('market-development-v1','market-discovery-v1','program-round-v1'):
        stages=[b['stage'] for b in preview['night']['branches']]
        return dict(action='market_research',job_id=None,stages=[*stages,'ranking','stability',*preview['budget']['work']],
                    records={},turns=[],pending=None,started_at_utc=now().isoformat())
    stages=['continuation',preview['mandate']['rival'],'design','recipe','control','review']
    if preview['night']['validation']:
        stages.append('validation')
    stages.extend(preview['budget']['work'])
    return dict(action='overnight',job_id=None,stages=stages,records={},turns=[],pending=None,
                started_at_utc=now().isoformat())


def persist(owner,s,event,**details):
    with owner.runs.connect() as db:
        save(db,s,event,**details)


def finish(owner,s):
    if s['status'] in ACTIVE:
        end=now()
        done=s['records']
        halted=s.get('stop_reason')
        fault=any(r['result'] in ('interrupted','unavailable') for r in done.values())
        verified=sum(r.get('executions',0) for r in done.values())
        uncertain=sum(r.get('uncertain',0) for r in done.values())
        turns=s['turns']
        usage=dict(verified=verified,uncertain=uncertain,released=s['budget']['executions']-verified-uncertain,
            calls=len(turns),turns_requested=sum(t.get('turn_requested') is True for t in turns),
            unknown_turns=sum(t.get('turn_requested') is None or
                (t['turn_requested'] and not t.get('tokens')) for t in turns),
            reported_tokens=sum((t.get('tokens') or {}).get('totalTokens',0) for t in turns),
            external_usd='0.00',reused=sum(bool(r.get('reuse')) for r in done.values()),
            studies_run=sum(r.get('measured',0) for r in done.values()),
            economic_units_reserved=sum(r.get('units',0) for r in done.values()),
            cpu_seconds_children=sum(r.get('cpu',0) for r in done.values()),
            elapsed_seconds=(end-datetime.fromisoformat(s['created_at_utc'])).total_seconds(),
            overrun_seconds=max(0,(end-datetime.fromisoformat(s['deadline_utc'])).total_seconds()))
        s.update(status='cancelled' if halted=='operator' else 'partial' if halted or fault else 'complete',
                 finished_at_utc=end.isoformat(),reason=halted or ('incomplete_evidence' if fault else 'complete'),
                 usage=usage,remaining_stages=[x for x in s['stages'] if x not in done])
        persist(owner,s,'settled',usage=usage)
    owner.deadlines.pop(s['id'],None)
    owner.nights.discard(s['id'])
    return owner.export(s,[])


def close(owner,s,reason):
    if not s.get('stop_reason'):
        s.update(stop_reason=reason,status='draining',stop_requested_at_utc=now().isoformat())
        persist(owner,s,'stop',reason=reason)
    pending=s['pending']
    if pending and pending['type']=='child':
        child=find_child(owner,pending)
        if child and child['status'] in ACTIVE:
            owner.stop(child['id'],None,reason)
    return s


def fence_interrupted_assessments(owner):
    """Block automatic retries before the ordinary phase/portfolio recovery scan."""
    with owner.runs.connect() as db:
        pending=db.execute("""SELECT json_extract(payload,'$.pending.stage'),
            json_extract(payload,'$.pending.key') FROM research_sessions
            WHERE status IN ('queued','running','draining')
            AND json_extract(payload,'$.pending.type')='economic'""").fetchall()
    for stage,key in pending:
        if stage=='qualified':
            owner.state.prop_sim_automation.stop(key)
        if stage=='contribution':
            with owner.state.prop_analyses.connect() as db:
                db.execute("""UPDATE phase_analysis_control SET stop_requested=1 WHERE analysis_id=(
                    SELECT json_extract(payload,'$.portfolio.analysis_id') FROM workflow_prop_simulations
                    WHERE id=?) AND analysis_id IN (SELECT id FROM analyses WHERE status='error')""",(key,))


def recover(owner,s):
    if s['status'] not in ACTIVE:
        return finish(owner,s)
    sid=s['id']
    last=owner.events(sid)[-1]['at_utc']
    s.update(owner=owner.owner,generation=s['generation']+1)
    persist(owner,s,'recovered')
    if not owner.enabled or owner.expired(s) or now().isoformat()<last or engine_identity()!=s['engine']:
        close(owner,s,'admission_closed')
    if s['pending'] and s['pending']['type']=='model':
        record(owner,s,s['pending']['stage'],dict(result='interrupted',reason='Unknown provider delivery. No retry.'))
    owner.nights.add(sid)
    owner.deadlines[sid]=(sid,time.monotonic()+owner.remaining(s))


def record(owner,s,stage,value):
    s['records'][stage]=value
    s['pending']=None
    persist(owner,s,'branch_settled',stage=stage,result=value['result'],sha256=digest(value))


def find_child(owner,pending):
    with owner.runs.connect() as db:
        row=db.execute('SELECT id FROM research_sessions WHERE request_id=?',(pending['key'],)).fetchone()
    if row:
        child=owner.get(row[0])
        if child.get('parent_night')!=pending['parent']:
            raise ResearchConflict('Wrong child owner.')
        return child


def settle_child(owner,child):
    session_evidence.read(owner,child)
    usage=child['usage']
    item=dict(child=child['id'],seal=child['checks']['report.json'],reuse=bool(child.get('reuse')),
              cpu=usage['verified_cpu_seconds'],result='interrupted')
    if child['action']=='event_study':
        item.update(measured=usage['verified'])
    else:
        item.update(executions=usage['verified'],uncertain=usage['uncertain'])
    if child['status']!='complete':
        return dict(item,reason=child['reason'])
    original=owner.get(child['reuse']['id']) if child.get('reuse') else child
    proof=session_evidence.read(owner,original)
    if child.get('reuse') and child['reuse']['seal']!=original['checks']['report.json']:
        raise ResearchConflict('Lost original evidence.')
    item.update(source=original['id'],source_sha256=original['checks']['report.json'])
    summary=proof['summary']
    if child['action']=='event_study':
        item.update(result=summary['result'],projection=proof['local_projection'],reason=summary['reason'])
    elif child['action']=='validation':
        item.update(result='separate_assessment',validation={k:summary[k] for k in
            ('selected','folds','net','stress','reference','difference','selection_sha256')})
    else:
        trades=summary['trades_taken']
        net=summary['total_net_pnl']
        item.update(result='inconclusive' if not trades else 'positive' if Decimal(net)>0 else 'rejected',
            trades=trades,net_usd=net,losses=summary['losing_trades'],drawdown=summary['max_drawdown_amount'],
            parameters=original['recipe']['definition']['strategy']['parameters'])
    return item


def critique(recipe):
    # Whitelist facts explicitly. This context has no access to other branches.
    return [dict(claim=claim,metric=key,value=recipe[key]) for claim,key in
            [('D1','trades'),('D2','net_usd'),('D3','losses'),('D4','drawdown')]]


def model_input(s,stage):
    r=s['records']
    facts=r['continuation']['projection']['facts'] if stage=='design' else critique(r['recipe'])
    return dict(version='opening-development-v1',task=stage,role='synthetic_development',facts=facts)


def decide(stage,context,candidate):
    cls=plan.Design if stage=='design' else plan.Review
    parsed=cls.model_validate(candidate)
    if parsed.claims!=[r['claim'] for r in context['facts']]:
        raise ValueError('Incomplete evidence references.')
    if stage=='design' and type(candidate['stop_ticks']) is not int:
        raise ValueError('Expected a whole tick count.')
    if stage=='review':
        trades,net,*_=context['facts']
        correct='inconclusive' if not trades['value'] else 'reject' if Decimal(net['value'])<=0 else 'estimate'
        if parsed.decision!=correct:
            raise ValueError('Unsupported development claim.')
    return parsed.model_dump()


def exchange(owner,sid,stage):
    with owner.lock:
        if owner.closing or owner.fenced(sid):
            return
        s=owner.get(sid)
        context=model_input(s,stage)
        if len(s['turns'])>=s['budget']['calls'] or owner.remaining(s)<planner_codex.TIMEOUT:
            return record(owner,s,stage,dict(result='unavailable',reason='Insufficient provider budget.'))
        turn=dict(context=context,request=digest(planner_codex.wire(context)),turn_requested=None)
        s['turns'].append(turn)
        s['pending']=dict(stage=stage,type='model')
        persist(owner,s,'turn_reserved',request=turn['request'])
    def cancelled():
        return owner.closing or owner.fenced(sid)
    def ready():
        current=owner.get(sid)
        data=owner.state.store.get(current['mandate']['dataset_id'])
        plan.event_plan.scope(owner.state,data)
        source=current['records']['continuation' if stage=='design' else 'recipe']
        if settle_child(owner,owner.get(source['child']))!=source:
            return False
        return (not cancelled() and plan.grant()==current['night']['transfer']
                and engine_identity()==current['engine'] and model_input(current,stage)==context)
    try:
        answer=planner_codex.exchange(context,planner_codex.TIMEOUT,cancelled,before_turn=ready) if ready() else {}
    except Exception:
        answer={}
    with owner.lock:
        halted=cancelled()
        s=owner.get(sid)
        turn=s['turns'][-1]
        turn.update(outcome=answer.get('outcome','interrupted'),tokens=answer.get('tokens'),
                    turn_requested=answer.get('turn_requested'))
        try:
            if halted or answer.get('outcome')!='proposal' or not answer.get('tokens'):
                raise ValueError
            proposal=decide(stage,context,answer.get('candidate'))
            turn['accepted']=proposal
            value=dict(result='accepted',proposal=proposal)
        except (TypeError,ValueError,KeyError):
            value=dict(result='interrupted',reason='Provider unavailable or proposal unverified. No retry.')
        record(owner,s,stage,value)


def choose(s,m,stage):
    rows=s['records']
    if stage in ('continuation',m.rival):
        return plan.study(m,stage)
    if stage=='validation':
        return plan.validation(m)
    if stage in ('recipe','control','design'):
        key=m.rival if stage=='control' else 'continuation'
        study=rows[key]
        if study['result']!='advance':
            return dict(result='abstain',reason='Paired study did not advance.')
        if stage=='design':
            if study['reuse']:
                return dict(result='reuse',reason='Verified study already measured. No model call.')
            if m.planner=='codex':
                return 'model'
            return dict(result='accepted',proposal=dict(stop_ticks=1,rationale='offline baseline'))
        ticks=rows['design'].get('proposal',{}).get('stop_ticks',1)
        return recipe_plan.Recipe(**plan.common(m),version='recipe-is-v1',dataset_id=m.dataset_id,
            study_id=study['source'],submission='inherited',stop_ticks=ticks if stage=='recipe' else 1,
            target_ticks=0,sizing='one_mnq',repair=False)
    if stage=='review':
        recipe=rows['recipe']
        if 'trades' not in recipe:
            return dict(result='abstain',reason='No verified continuation trades.')
        if m.planner=='codex' and rows['design']['result']=='accepted' and not recipe['reuse']:
            return 'model'
        return dict(result='offline',facts=critique(recipe),proposal=dict(
            decision=dict(positive='estimate',inconclusive='inconclusive',rejected='reject')[recipe['result']]))
    if stage=='generated':
        if rows['review'].get('proposal',{}).get('decision')!='estimate':
            return dict(result='abstain',reason='No admitted positive continuation.')
        if rows['recipe']['reuse']:
            return dict(result='reuse',reason='Prior recipe retained. Duplicate phase work declined.')
        return rows['recipe']['source']
    # Explicit independent assessments are never selected by a development verdict.
    return next((r['source'] for r in rows.values() if r.get('projection')),dict(result='unavailable',reason='Missing study.'))


def economic_start(owner,s,m,stage,sid,key):
    from . import economic_api as api
    request=plan.request_for(owner.state)
    if stage=='generated':
        api.generated(owner.state,sid,publish=True)
    elif plan.campaign(owner.state,m,stage)!=s['night']['assessment'][stage]:
        raise ResearchConflict('Campaign changed.')
    cfg=dict(s['night']['terms'][stage],request_id=key)
    proposal=api.Proposal(route=stage,configuration=cfg,
        minimum_receipts_usd=m.minimum_receipts_usd if stage=='generated' else None)
    preview=api.plan(request,sid,proposal)[0]
    if preview['maximum_work']!=s['budget']['work'][stage] or owner.expired(s) or owner.closing:
        raise ResearchConflict('Economic work no longer authorized.')
    s['pending']=dict(type='economic',stage=stage,source=sid,key=key,units=preview['maximum_work'])
    persist(owner,s,'assessment_reserved',**s['pending'])
    if stage=='qualified':
        owner.night_assessments[key]=s['id']
    api.launch(request,sid,api.Approval(proposal=proposal,preview_sha256=digest(preview),
                                      confirmed_work=preview['maximum_work']),
               admitted=lambda: not owner.closing and not owner.expired(s))


def economic_result(owner,s,p):
    from . import economic_api as api, economic_report
    request=plan.request_for(owner.state)
    key=p['key']
    stage=p['stage']
    item=api.link(request,p['source'],key)
    if s.get('stop_reason'):
        if stage=='qualified':
            owner.state.prop_sim_automation.stop(key)
        elif stage=='contribution':
            job=api.prop_sim.public(request,key)['portfolio']['job']
            if job['status'] in ('queued','running'):
                owner.state.prop_analyses.cancel_phase(job['id'])
        else:
            api.cancel_generated(owner.state,item)
    if stage=='qualified':
        from .prop_sim_automation import TERMINAL
        automation=owner.state.prop_sim_automation._read(key)['automation']
        if any(v['stage'] not in TERMINAL for v in automation['phases'].values()):
            return
    elif item['route']=='generated':
        for cid in item['campaign_ids'].values():
            status=owner.state.campaigns.get(cid)['status']
            if status in ('running','queued'):
                return
            if status not in ('complete','cancelled','error'):
                raise ResearchConflict('Unbound phase after interruption.')
    report=economic_report.summary(request,item)
    if report['status'] in ('queued','running'):
        return
    result=dict(result=report['status'] if report['status']=='complete' else 'interrupted',
                units=p['units'],source=p['source'],economic_id=key,preview=item['preview_sha256'],
                phases={},proofs=[])
    for phase,block in report['phases'].items():
        for role in ('is','oos'):
            if role not in block:
                continue
            proof=block[role]['proof']
            result['proofs'].append(proof)
            row,=block[role]['candidates']
            metrics=row.get('metrics') or {}
            result['phases'][phase+'_'+role]=dict(status=row['status'],assessment=row['assessment'],
                verdict=(row.get('prop_qualification') or {}).get('status'),reason=row['explanation'],
                **{k:metrics.get(k) for k in ('pass_probability','cost_per_funded','expected_calendar_days_to_funded')
                   if phase=='evaluation'},
                **{k:metrics.get(k) for k in ('probability_first_payout','expected_funded_cash_payouts_within_horizon',
                                              'expected_pending_cash') if phase=='funded'})
    if report.get('contribution'):
        result['proofs'].append(report['proof'])
        result['incremental_usd']={k:report['contribution'][k]['incremental_usd'] for k in ('is','oos','combined')}
    if item['route']=='generated' and result['result']=='complete':
        result['result']=result['phases']['funded_is']['assessment']
        if (result['result']=='positive modeled outcome' and
                result['phases']['evaluation_is']['assessment'] in ('inconclusive','economic rejection')):
            result['result']='inconclusive'
    return result


def step(owner,sid):
    if owner.get(sid)['action']=='research_program':
        from . import program_run
        return program_run.step(owner,sid)
    with owner.lock:
        s=owner.get(sid)
        if owner.closing or s['status'] not in ACTIVE or s['owner']!=owner.owner:
            return
        market=s['action']=='market_research'
        if market:
            from . import market_plan, market_run
            model=market_plan.Round if s['mandate']['version']=='program-round-v1' else market_plan.Market
            m=model(**s['mandate'])
        else:
            m=plan.Night(**s['mandate'])
        stage=next((x for x in s['stages'] if x not in s['records']),None)
        if owner.expired(s):
            close(owner,s,'deadline')
        p=s['pending']
        if not stage or (s.get('stop_reason') and not p):
            return finish(owner,s)
        try:
            if market:
                return market_run.advance(owner,s,m,stage,p)
            if p:
                if p['type']=='economic':
                    value=economic_result(owner,s,p)
                    if value:
                        owner.night_assessments.pop(p['key'],None)
                        record(owner,s,stage,value)
                    return
                child=find_child(owner,p)
                if not child:
                    raise ResearchConflict('Unbound work after interruption.')
                if child['status'] not in ACTIVE:
                    record(owner,s,stage,settle_child(owner,child))
                return
            if engine_identity()!=s['engine']:
                return close(owner,s,'engine_changed')
            check_space(owner.runs.root,s['budget']['reserved_bytes'])
            s['status']='running'
            choice=choose(s,m,stage)
            if isinstance(choice,dict):
                return record(owner,s,stage,choice)
            key=uuid5(UUID(sid),stage).hex
            if stage in s['budget']['work']:
                return economic_start(owner,s,m,stage,choice,key)
            if choice!='model':
                from .session_plan import validate, Start
                preview=validate(owner.state,choice)[0]
                if stage=='validation' and preview['experiment_sha256']!=s['night']['validation']:
                    raise ResearchConflict('Changed validation bank.')
                if stage=='validation':
                    with owner.runs.connect() as db:
                        prior=db.execute("""SELECT id FROM research_sessions WHERE status='complete'
                            AND json_extract(payload,'$.action')='validation'
                            AND json_extract(payload,'$.experiment_sha256')=? ORDER BY created LIMIT 1""",
                            (s['night']['validation'],)).fetchone()
                    if prior:
                        saved=settle_child(owner,owner.get(prior[0]))
                        return record(owner,s,stage,dict(saved,reuse=True,executions=0,cpu=0))
                if stage in ('continuation',m.rival):
                    branch=next(b for b in s['night']['branches'] if b['trigger']==stage)
                    if preview['experiment_sha256']!=branch['experiment']:
                        raise ResearchConflict('Changed experiment.')
                total=preview['budget']['executions']
                if total>(128 if stage=='validation' else 1) or owner.expired(s):
                    raise ResearchConflict('Reservation exhausted.')
                s['pending']=dict(stage=stage,type='child',key=key,parent=sid)
                persist(owner,s,'child_reserved',executions=total,**s['pending'])
                return owner.start(Start(request_id=key,mandate=choice,confirmed_executions=total,
                                       preview_sha256=preview['preview_sha256']),parent=s)
        except Exception as exc:
            log.exception('Overnight branch blocked')
            p=s.get('pending') or {}
            if p.get('type')=='economic' and p['stage']=='qualified':
                owner.state.prop_sim_automation.stop(p['key'])
                owner.night_assessments.pop(p['key'],None)
            failure=dict(result='unavailable',reason='Admission, execution or evidence check failed.',
                         units=p.get('units',0))
            if market and isinstance(exc,(ValueError,ResearchConflict)):
                failure.update(reason=str(exc)[:300])
            if p.get('type')=='economic':
                failure.update(source=p['source'],attempt=p['key'])
            if p.get('type')=='child':
                child=find_child(owner,p)
                if child:
                    failure.update(child=child['id'],uncertain=sum(child['dispatches'].values())
                        if stage=='validation' else len(child['dispatches']) if market else
                        int(bool(child['dispatches']) and stage in ('recipe','control')))
            return record(owner,s,stage,failure)
    exchange(owner,sid,stage)


def advance(owner,sid):
    try:
        step(owner,sid)
    except Exception:
        log.exception('Overnight reconciliation interrupted')
        with owner.lock:
            s=owner.get(sid)
            if s['status'] in ACTIVE:
                close(owner,s,'controller_interrupted')
                if (s['pending'] or {}).get('type')=='model':
                    record(owner,s,s['pending']['stage'],dict(result='interrupted',reason='Unknown model delivery.'))
    finally:
        with owner.lock:
            owner.advancing.discard(sid)
