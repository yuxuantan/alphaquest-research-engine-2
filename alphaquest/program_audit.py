"""Nested program admission and settlement on the existing research coordinator."""
import logging
import time

from . import market_plan, night_run, program_nested, program_replay, program_synthesis
from .optimization_cache import digest, engine_identity
from .research import ResearchConflict
from .research_sessions import ACTIVE
from .session_limits import MIB, check_space

MAX_WORK=600000


def preview(state,m,d,scope,engine,registry):
    from .program_final import reservation
    from .strategies.research_sequence import validate_dataset
    validate_dataset(d)
    from datetime import date
    from .session_calendar import load_calendar
    days=scope['sessions']
    calendar=load_calendar(symbol=d['symbol'])
    for boundary in (days[0],days[-1]):
        calendar.plan(date.fromisoformat(boundary))
    folds=len(scope['months'])-scope['training_months']
    count=(m.null_runs+1)*((folds+1)*12*m.rounds+2*folds)
    if count>MAX_WORK:
        raise ValueError('Nested search exceeds the work ceiling.')
    report=48*MIB
    budget=dict(executions=count,hypotheses_per_fit=2*m.rounds,variations_per_fit=6*m.rounds,
        fits=folds+1,workers=1,prop_executions=0,calls=0,external_usd='0.00',report_bytes=report,
        reserved_bytes=report+2*d['bytes'])
    check_space(state.runs.root,budget['reserved_bytes'])
    plan=dict(strategy_id='market_research',is_start=days[0],is_end=days[-1],is_bars=scope['selected_bars'],
              oos_start=None,oos_end=None,source_sha256=d['sha256'],role='development_only')
    night=dict(version=m.version,scope=scope,registry=registry,rounds=m.rounds,catalogue={},branches=[],
        audit=program_nested.POLICY,synthesis=program_synthesis.POLICY,
        final=reservation(state,m.reservation_id,scope) if m.reservation_id else None,
        limitations='Previously accessed or unknown development history. No account, trading or release approval.')
    result=dict(engine=engine,plan=plan,budget=budget,mandate=m.model_dump(mode='json'),night=night)
    result['experiment_sha256']=digest(result)
    result['preview_sha256']=digest(result)
    return result,d,None,None


def evaluate(owner,s):
    sid=s['id']
    n=s['night']
    scope=n['scope']
    if 'qualification' in n:
        from .qualification_plan import evaluate as qualify
        return qualify(owner,s)
    m=market_plan.Program(**s['mandate'])
    if n['audit']!=program_nested.POLICY or n['synthesis']!=program_synthesis.POLICY or engine_identity()!=s['engine']:
        raise ResearchConflict('Discovery engine changed.')
    checked=0
    def check():
        nonlocal checked
        if owner.closing or owner.expired(s):
            raise ResearchConflict('Discovery stopped or expired.')
        if time.monotonic()>=checked:
            if owner.fenced(sid):
                raise ResearchConflict('Discovery stopped.')
            checked=time.monotonic()+0.15

    def event(name,**kwargs):
        with owner.lock:
            if owner.fenced(sid):
                raise ResearchConflict('Discovery stopped.')
            current=owner.get(sid)
            if name=='randomized_path':
                current['pending']['completed']=kwargs['seed']
            night_run.persist(owner,current,name,**kwargs)

    def announce(i,train,choices):
        event('discovery_pair',fit=i,first=train[0],last=train[-1],choices=choices)

    check()
    d=owner.state.store.get(m.dataset_id)
    if d['sha256']!=scope['sha256'] or d['symbol']!=scope['symbol'] or d['source_timezone']!=scope['timezone']:
        raise ResearchConflict('Development snapshot changed.')
    owner.state.research_access.check_development(d,market_plan.coverage(d))
    tape=program_replay.load(owner.state.store,m.dataset_id,scope['sessions'],check)
    def run(seed):
        replay=program_replay.Replay(tape,d['symbol'],seed,check)
        return program_nested.run(replay,scope,m.rounds,m.drawdown_limit_usd,
                                  announce if not seed else lambda *_:None,n['registry']['variations'])
    observed=run(0)
    nulls=[]
    for seed in range(1,m.null_runs+1):
        check()
        outcome=run(seed)
        nulls.append(dict(seed=seed,**outcome))
        event('randomized_path',seed=seed,sha256=digest(outcome))
    check()
    count=observed['executions']+sum(x['executions'] for x in nulls)
    if count>s['budget']['executions'] or engine_identity()!=s['engine']:
        raise ResearchConflict('Audit reconciliation failed.')
    return dict(result='complete',observed=observed,nulls=nulls,executions=count,
                comparison=program_nested.compare(observed,nulls))


def step(owner,sid):
    with owner.lock:
        s=owner.get(sid)
        if owner.closing or s['owner']!=owner.owner or s['status'] not in ACTIVE:
            return
        limit=s['budget']['executions']
        if s['pending']:
            night_run.record(owner,s,'assessment',dict(result='interrupted',uncertain=limit,
                             reason='Interrupted discovery. No automatic repeat.'))
        if owner.expired(s):
            night_run.close(owner,s,'deadline')
        if s.get('stop_reason') or s['records']:
            return night_run.finish(owner,s)
        s.update(status='running',pending=dict(type='audit',stage='assessment',completed=0))
        night_run.persist(owner,s,'discovery_reserved',executions=limit)
    try:
        result=evaluate(owner,s)
    except Exception as exc:
        if not isinstance(exc,(ValueError,ResearchConflict)):
            logging.getLogger(__name__).exception('Nested discovery failed')
        reason=str(exc)[:250] if isinstance(exc,(ValueError,ResearchConflict)) else 'Nested verification failed.'
        result=dict(result='unavailable',reason=reason,uncertain=limit)
    with owner.lock:
        s=owner.get(sid)
        if owner.expired(s):
            night_run.close(owner,s,'deadline')
        if s.get('stop_reason') or owner.closing:
            result=dict(result='interrupted',reason='Stopped before settlement.',uncertain=limit)
        night_run.record(owner,s,'assessment',result)
        night_run.finish(owner,s)
