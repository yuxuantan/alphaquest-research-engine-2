"""Freeze offline protocol before work and run it on the existing coordinator."""
from datetime import date
import time

from . import market_plan, night_run, program_replay
from . import qualification_calibration as calibration, qualification_policy as policy, qualification_search
from .optimization_cache import digest, engine_identity
from .research import ResearchConflict
from .session_calendar import load_calendar
from .session_limits import MIB, check_space

MAX_WORK = 8_000_000


def _preview(state,m,d,scope,engine,registry,spec,final=None):
    synthetic = bool(spec['calibration'])
    fits = spec['history']['fits']
    repeats = spec['repetitions']
    paths = repeats*(len(spec['generator']['scenarios']) if synthetic else len(spec['control_methods']))
    executions = (paths+int(not synthetic))*(60*fits+2*(fits-1))
    diagnostic = isinstance(m,(market_plan.DiagnosisStudy,market_plan.SuspensionStudy,market_plan.ResilienceStudy))
    if diagnostic:
        proposals = spec['generator']['proposals']
        executions = paths*sum(6*fits*n+2*(fits-1) for n in proposals.values())
        paths *= len(proposals)
    if executions>MAX_WORK:
        raise ValueError('Reduce review months or use fewer controls to stay within the qualification budget.')
    report = (144 if isinstance(m,market_plan.BoundaryStudy) else 96)*MIB
    budget = dict(executions=executions, paths=paths, workers=1, prop_executions=0,
                  hypotheses_per_fit=10, variations_per_fit=30, fits=fits,
                  calls=0, external_usd='0.00', report_bytes=report, reserved_bytes=report+2*d.get('bytes',0))
    if diagnostic:
        budget.update(hypotheses_per_fit=max(proposals.values()),variations_per_fit=3*max(proposals.values()),
                      hypotheses_by_arm=proposals,paired_markets=paths//len(proposals))
    check_space(state.runs.root,budget['reserved_bytes'])
    days = scope['sessions']
    plan = dict(strategy_id='market_research',is_start=days[0],is_end=days[-1],is_bars=scope['selected_bars'],
                oos_start=None,oos_end=None,source_sha256=scope['sha256'],
                role='synthetic_calibration' if synthetic else 'development_only')
    mandate = m.model_dump(mode='json')
    night = dict(version='research-program-v1',scope=scope,registry=registry,rounds=2,catalogue={},branches=[],
                 audit=dict(version=policy.VERSION),qualification=spec,final=final,limitations=spec['limitations'],
                 policy_sha256=policy.seal(spec,engine,scope,budget,mandate))
    result = dict(engine=engine,plan=plan,budget=budget,mandate=mandate,night=night)
    result['experiment_sha256'] = digest(result)
    result['preview_sha256'] = digest(result)
    return result,d,None,None


def calibration_preview(state,m):
    if isinstance(m,market_plan.BoundaryStudy):
        from .qualification_boundaries import protocol
        scope,spec = protocol(m.repeats,m.experiment,m.stage,m.version)
        return _preview(state,m,dict(name=scope['label']),scope,engine_identity(),None,spec)
    if isinstance(m,market_plan.ResilienceStudy):
        from .qualification_resilience import protocol
        scope,spec = protocol(m.repeats,m.experiment)
        return _preview(state,m,dict(name='SYNTHETIC · '+m.experiment),scope,engine_identity(),None,spec)
    if isinstance(m,market_plan.SuspensionStudy):
        from .qualification_suspension import protocol
        scope,spec = protocol(m.repeats)
        return _preview(state,m,dict(name='SYNTHETIC · early suspension'),scope,engine_identity(),None,spec)
    if isinstance(m,market_plan.DiagnosisStudy):
        from .qualification_diagnosis import protocol
        scope,spec = protocol(m.repeats)
        return _preview(state,m,dict(name='SYNTHETIC · missed signals'),scope,engine_identity(),None,spec)
    if isinstance(m,market_plan.PowerStudy):
        from .qualification_power import protocol
        scope,spec = protocol(m.repeats)
        return _preview(state,m,dict(name='SYNTHETIC · detection power'),scope,engine_identity(),None,spec)
    scope = calibration.scope()
    spec = policy.snapshot(symbol='NQ',paired=False,fits=3,previous=0,limit=15000,
                           controls=[],repetitions=m.repeats,calibration=True)
    spec['generator'] = dict(version=calibration.VERSION,scenarios=calibration.SCENARIOS,
                             targets=calibration.TARGETS,bars_per_session=calibration.BARS)
    return _preview(state,m,dict(name='SYNTHETIC · six known conditions'),scope,engine_identity(),None,spec)


def development_preview(state,m,d,scope,engine,registry):
    from .program_final import reservation
    from .strategies.research_sequence import validate_dataset
    validate_dataset(d)
    calendar = load_calendar(symbol=d['symbol'])
    for boundary in (scope['sessions'][0],scope['sessions'][-1]):
        calendar.plan(date.fromisoformat(boundary))
    spec = policy.snapshot(symbol=d['symbol'],paired='ESClose' in d['columns'],
        fits=len(scope['months'])-scope['training_months']+1, previous=registry['variations'],
        limit=m.drawdown_limit_usd, controls=list(policy.METHODS) if m.controls=='all' else [m.controls],
        repetitions=m.null_runs)
    final = reservation(state,m.reservation_id,scope) if m.reservation_id else None
    if final and spec['history']['fits']-1<spec['acceptance']['minimum_outer_months']:
        raise ValueError('A final reservation requires at least six monthly tests.')
    if final:
        target = state.research_access.get(final['id'])['declaration']['dataset_id']
        if ('ESClose' in state.store.get(target)['columns'])!=spec['paired']:
            raise ResearchConflict('Final file must have the same aligned columns.')
    return _preview(state,m,d,scope,engine,registry,spec,final)


def verify(session):
    n = session['night']
    expected = policy.seal(n['qualification'],session['engine'],n['scope'],session['budget'],session['mandate'])
    preview = {k:session[k] for k in ('night','plan','mandate','budget','engine','experiment_sha256')}
    if expected!=n['policy_sha256'] or digest(preview)!=session['preview_sha256']:
        raise ResearchConflict('Policy, source, budget or mandate changed after preview.')


def evaluate(owner,s):
    verify(s)
    n, sid = s['night'], s['id']
    spec, scope = n['qualification'], n['scope']
    if s['engine']!=engine_identity() or spec['version']!=policy.VERSION:
        raise ResearchConflict('Qualification implementation changed.')
    checked = progress = 0

    def check():
        nonlocal checked
        if owner.closing or owner.expired(s):
            raise ResearchConflict('Qualification stopped or expired.')
        if time.monotonic()>=checked:
            if owner.fenced(sid):
                raise ResearchConflict('Qualification stopped.')
            checked = time.monotonic()+0.15

    def record(event,**data):
        with owner.lock:
            if owner.fenced(sid):
                raise ResearchConflict('Qualification stopped.')
            current = owner.get(sid)
            if 'completed' in data:
                current['pending']['completed'] = data['completed']
            night_run.persist(owner,current,event,**data)

    def announce(index,train,choices):
        record('discovery_pair',fit=index,first=train[0],last=train[-1],choices=choices)

    def notify(done,row):
        nonlocal progress
        if done==s['budget']['paths'] or time.monotonic()>=progress:
            record('qualification_progress',completed=done,sha256=digest(row))
            progress = time.monotonic()+1

    check()
    if spec['calibration']:
        version = s['mandate']['version']
        args = (s['mandate']['repeats'],)
        if version in ('research-boundaries-v1','research-horizon-v1'):
            from . import qualification_boundaries as study
            args += (s['mandate']['experiment'],s['mandate']['stage'],version)
        elif version=='research-resilience-v1':
            from . import qualification_resilience as study
            args += (s['mandate']['experiment'],)
        elif version=='research-suspension-v1':
            from . import qualification_suspension as study
        elif version=='research-diagnosis-v1':
            from . import qualification_diagnosis as study
        elif version=='research-power-v1':
            from . import qualification_power as study
        elif version=='research-calibration-v1':
            study = calibration
        else:
            raise ResearchConflict('Unknown synthetic study.')
        if study is not calibration and (scope,spec)!=study.protocol(*args):
            raise ResearchConflict('The synthetic protocol changed.')
        result = study.evaluate(spec,scope,check,notify)
    else:
        dataset_id = s['mandate']['dataset_id']
        d = owner.state.store.get(dataset_id)
        if (not market_plan.eligible(d) or d['sha256']!=scope['sha256'] or d['symbol']!=scope['symbol']
                or d['source_timezone']!=scope['timezone'] or ('ESClose' in d['columns'])!=spec['paired']):
            raise ResearchConflict('Development snapshot changed.')
        owner.state.research_access.check_development(d,market_plan.coverage(d))
        tape = program_replay.load(owner.state.store,dataset_id,scope['sessions'],check,paired=spec['paired'])
        result = qualification_search.assess(tape,scope,spec,check,announce,notify)
    check()
    verify(owner.get(sid))
    if (result['executions']>s['budget']['executions'] or s['engine']!=engine_identity()
            or len(result.get('calibration',result.get('nulls',[])))!=s['budget']['paths']):
        raise ResearchConflict('Qualification reconciliation failed.')
    return result
