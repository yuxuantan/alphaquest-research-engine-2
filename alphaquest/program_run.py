"""D24 controller steps on the existing research coordinator. No external scheduler."""
from uuid import UUID, uuid5

from . import (market_discovery, market_plan, night_run, planner_codex, program_analysis,
               program_plan, program_synthesis, session_evidence)
from .optimization_cache import digest, engine_identity
from .research import ResearchConflict
from .research_sessions import ACTIVE
from .session_limits import check_space


def initial(preview):
    stages=[stage for i in range(1,preview['night']['rounds']+1)
            for stage in (f'design_{i}',f'round_{i}')]
    if 'audit' in preview['night']:
        stages=[]
    return dict(action='research_program',job_id=None,stages=stages+['assessment'],records={},
                turns=[],pending=None,started_at_utc=night_run.now().isoformat())


def children(owner,s):
    rounds=[]
    for stage,item in s['records'].items():
        if stage.startswith('round_'):
            child=owner.get(item['child'])
            if (child.get('parent_night')!=s['id'] or child['engine']!=s['engine']
                    or child['night']['scope']!=s['night']['scope'] or child['status']!='complete'
                    or child['checks']['report.json']!=item['seal']):
                raise ResearchConflict('A completed round changed.')
            session_evidence.read(owner,child)
            rounds.append(child)
    return rounds


def prior(owner,s):
    rows=market_discovery.history(owner,s['night']['scope'],s['engine'])
    expected=list(s['night']['prior'])
    for child in children(owner,s):
        for family in child['night']['families'].values():
            prior_row=next((p for p in rows if p['session']==child['id'] and p['rule']==family['rule']),None)
            if prior_row is None:
                raise ResearchConflict('Round missing from verified history.')
            expected.append(prior_row)
    if rows!=expected:
        raise ResearchConflict('Research history changed outside this mandate.')
    return rows


def source(owner,s):
    if engine_identity()!=s['engine']:
        raise ResearchConflict('Engine changed.')
    m=market_plan.Program(**s['mandate'])
    _,scope=market_plan.source(owner.state,m)
    if scope!=s['night']['scope']:
        raise ResearchConflict('Source changed.')
    return m


def settle(owner,s,stage,pending):
    child=night_run.find_child(owner,pending)
    if not child:
        raise ResearchConflict('Interrupted round reservation. No repeat dispatch.')
    if child['status'] in ACTIVE:
        return
    session_evidence.read(owner,child)
    u=child['usage']
    if (child['preview_sha256']!=pending['preview'] or u['verified']+u['uncertain']>12 or
            u['economic_units_reserved']>s['budget']['work'][stage]):
        raise ResearchConflict('Round binding or resource reconciliation failed.')
    complete=child['status']=='complete' and u['verified']==12 and not u['uncertain']
    night_run.record(owner,s,stage,dict(result='complete' if complete else 'interrupted',
        reason=child['reason'],child=child['id'],seal=child['checks']['report.json'],
        executions=u['verified'],uncertain=u['uncertain'],cpu=u['cpu_seconds_children'],
        units=u['economic_units_reserved']))


def exchange(owner,sid,stage,ctx):
    def cancelled():
        return owner.closing or owner.fenced(sid)
    def ready():
        with owner.lock:
            s=owner.get(sid)
            source(owner,s)
            return (not cancelled() and s['night']['transfer']==program_plan.grant() and
                    ctx==program_plan.context(s['night']['catalogue'],prior(owner,s)))
    try:
        answer=planner_codex.exchange(ctx,planner_codex.TIMEOUT,cancelled,before_turn=ready) if ready() else {}
    except Exception:
        answer={}
    with owner.lock:
        halted=cancelled()
        s=owner.get(sid)
        turn=s['turns'][-1]
        turn.update(outcome=answer.get('outcome','interrupted'),tokens=answer.get('tokens'),
                    turn_requested=answer.get('turn_requested'))
        try:
            if (halted or answer.get('outcome')!='proposal' or not turn['tokens']
                    or turn['turn_requested'] is not True):
                raise ValueError
            proposal=program_plan.parse(answer['candidate'],ctx)
            turn['accepted']=proposal
            value=dict(result='accepted',**proposal)
        except (KeyError,ValueError,TypeError,ResearchConflict):
            value=dict(result='interrupted',reason='Provider or composition unverified. No retry.')
        night_run.record(owner,s,stage,value)


def step(owner,sid):
    if 'audit' in owner.get(sid)['night']:
        from . import program_audit
        return program_audit.step(owner,sid)
    with owner.lock:
        s=owner.get(sid)
        if owner.closing or s['owner']!=owner.owner or s['status'] not in ACTIVE:
            return
        if owner.expired(s):
            night_run.close(owner,s,'deadline')
        stage=next((x for x in s['stages'] if x not in s['records']),None)
        pending=s['pending']
        if not stage or (s.get('stop_reason') and not pending):
            return night_run.finish(owner,s)
        if any(x['result'] in ('interrupted','unavailable') for x in s['records'].values()):
            return night_run.finish(owner,s)
        try:
            if pending:
                if pending['type']=='model':
                    raise ResearchConflict('Unknown provider delivery. No retry.')
                return settle(owner,s,stage,pending)
            m=source(owner,s)
            n=s['night']
            s['status']='running'
            history=prior(owner,s)
            history+=program_plan.exclusions(n.get('registry'),history)
            if stage=='assessment':
                result=program_analysis.summarize(owner,s,children(owner,s))
                return night_run.record(owner,s,stage,result)
            generated=None
            if m.discovery=='compose':
                if n['synthesis']!=program_synthesis.POLICY or n['transfer']:
                    raise ResearchConflict('Sequence generation policy changed.')
                generated=program_synthesis.choose(history)
                if stage in ('design_1','round_1') and generated!=n['first']:
                    raise ResearchConflict('First sequence proposal changed.')
            if stage.startswith('design_'):
                if not n['transfer']:
                    return night_run.record(owner,s,stage,dict(result='accepted',
                        **(generated or program_plan.choose(n['catalogue'],history))))
                if len(s['turns'])>=s['budget']['calls'] or owner.remaining(s)<planner_codex.TIMEOUT:
                    raise ResearchConflict('Insufficient remaining provider allowance or time.')
                ctx=program_plan.context(n['catalogue'],history)
                turn=dict(context=ctx,request=digest(planner_codex.wire(ctx)),turn_requested=None)
                s['turns'].append(turn)
                s['pending']=dict(stage=stage,type='model')
                night_run.persist(owner,s,'turn_reserved',request=turn['request'])
            else:
                from .session_plan import InternalRoundStart
                accepted=s['records'][stage.replace('round_','design_')]
                if generated and accepted!=dict(result='accepted',**generated):
                    raise ResearchConflict('Accepted sequence proposal changed.')
                choices=accepted['choices']
                used={p['rule'] for p in history}
                trial=program_plan.make_round(m,choices,n['comparisons'])
                plan=market_plan.validate(owner.state,trial)[0]
                for family,rule in plan['night']['families'].items():
                    approved=generated['rules'][family] if generated else n['catalogue'][family][choices[family]]
                    if approved['rule']!=rule['rule'] or rule['rule'] in used:
                        raise ResearchConflict('Unapproved or repeated composition.')
                count=sum(r.get('executions',0) for r in s['records'].values())
                if count+12>s['budget']['executions'] or owner.expired(s) or owner.closing:
                    return night_run.close(owner,s,'admission_closed')
                check_space(owner.runs.root,plan['budget']['reserved_bytes'])
                key=uuid5(UUID(sid),stage).hex
                s['pending']=dict(type='child',stage=stage,key=key,parent=sid,preview=plan['preview_sha256'])
                night_run.persist(owner,s,'round_reserved',executions=12,**s['pending'])
                owner.start(InternalRoundStart(request_id=key,mandate=trial,confirmed_executions=12,
                            preview_sha256=plan['preview_sha256']),parent=s)
                return
        except Exception as exc:
            failure=dict(result='unavailable',reason=str(exc)[:250] if isinstance(exc,(ResearchConflict,ValueError))
                         else 'Round verification failed. Inspect the local evidence.')
            pending=s.get('pending') or {}
            if pending.get('type')=='child':
                child=night_run.find_child(owner,pending)
                if child:
                    if child['status'] in ACTIVE:
                        return night_run.close(owner,s,'interrupted_dispatch')
                    failure.update(child=child['id'],uncertain=12,units=s['budget']['work'][stage])
            return night_run.record(owner,s,stage,failure)
    exchange(owner,sid,stage,ctx)
