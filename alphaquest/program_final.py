"""One explicit assessment of a sealed rule on a separately reserved, later file."""
import json
from pydantic import StrictBool

from . import market_plan, program_nested, program_replay, research_access, session_evidence
from .optimization_cache import digest, engine_identity
from .planner_contract import Closed
from .research import ResearchConflict


class Approval(Closed):
    seal: str
    freeze: str
    authorize_once: StrictBool


def check_inventory(state,days):
    from .program_registry import collect
    if any(r['first']<=days[-1] and r['last']>=days[0] for r in collect(state.sessions).values()):
        raise ResearchConflict('The development inventory overlaps the proposed final period.')


def reservation(state,ident,scope):
    value=state.research_access.get(ident)
    d=state.store.get(value['declaration']['dataset_id'])
    days=value['sessions']
    if (len(days)>3700 or value['status']!='RESERVED' or
            value['access_at_reservation']['status']!='ELIGIBLE_UNDER_DECLARED_LOCAL_SCOPE'
            or not market_plan.eligible(d) or d['symbol']!=scope['symbol']
            or d['sha256']!=value['source']['raw_sha256'] or days[0]<=scope['sessions'][-1]
            or market_plan.coverage(d)!=dict(first_session=days[0],last_session=days[-1])):
        raise ResearchConflict('Require a clear, later, whole-file reservation on the same contract.')
    check_inventory(state,days)
    from .strategies.research_sequence import validate_dataset
    validate_dataset(d)
    return dict(id=ident,first=days[0],last=days[-1],days_sha256=digest(days),source=d['sha256'])


def binding(s):
    return digest([s['id'],s['experiment_sha256'],s['night']['final']])


def saved(owner,sid):
    with owner.state.research_access.analyses.connect() as db:
        row=db.execute('SELECT payload,sha256 FROM research_access_events WHERE request_id=?',
                       ('nested-result:'+sid,)).fetchone()
    if row:
        result=json.loads(row[0])
        if research_access.digest(result)!=row[1]:
            raise ResearchConflict('Final result changed.')
        return result


def assess(owner,sid,body):
    access=owner.state.research_access
    with owner.lock:
        s=owner.get(sid)
        if (not body.authorize_once or not owner.enabled or owner.closing or s['status']!='complete' or
                not s.get('night',{}).get('final') or s['engine']!=engine_identity()):
            raise ResearchConflict('A completed, reserved, current-engine audit is required.')
        session_evidence.read(owner,s)
        plan=s['records']['assessment']['observed']['fits'][-1]
        final=s['night']['final']
        qualified='qualification' in s['night']
        if qualified:
            from .qualification_plan import verify
            from .qualification_policy import QUALIFIED
            verify(s)
            if s['records']['assessment']['review']['verdict']!=QUALIFIED:
                raise ResearchConflict('The full discovery procedure did not qualify.')
        if (not plan['selected'] or plan['freeze']!=body.freeze or s['checks']['report.json']!=body.seal
                or digest({k:v for k,v in plan.items() if k!='freeze'})!=body.freeze):
            raise ResearchConflict('A matching frozen non-cash decision is required.')
        value=access.get(final['id'])
        if value['status']!='BOUND' or digest(value['sessions'])!=final['days_sha256']:
            raise ResearchConflict('Reservation unavailable or already consumed.')
        check_inventory(owner.state,value['sessions'])
        dataset_id=value['declaration']['dataset_id']
        d=owner.state.store.get(dataset_id)
        if (not market_plan.eligible(d) or d['sha256']!=final['source'] or
                d['symbol']!=s['night']['scope']['symbol']):
            raise ResearchConflict('Final source changed.')
        if qualified and ('ESClose' in d['columns'])!=s['night']['qualification']['paired']:
            raise ResearchConflict('Final input columns differ from the frozen policy.')
        claim=access.authorize_final(final['id'],procedure_sha256=binding(s),application_id=sid,
            selection_seal_sha256=body.seal,source=research_access.source_identity(d),
            allowed_package_sha256=[body.freeze])
    # A failure after consumption leaves a visible spent authorization. No retuning or retry.
    days=claim['sessions']
    with research_access.final_authorization(claim['token_id']):
        tape=program_replay.load(owner.state.store,dataset_id,days,lambda:None,
                                 paired=qualified and s['night']['qualification']['paired'])
        if qualified:
            from .qualification_replay import Experiment
            from .qualification_search import apply
            replay=Experiment(tape,s['night']['qualification'],'observed',0,lambda:None)
        else:
            apply=program_nested.apply
            replay=program_replay.Replay(tape,d['symbol'],0,lambda:None)
        base,stress=apply(replay,plan['selected'],days)
    result=dict(session=sid,freeze=body.freeze,seal=body.seal,reservation=final,
                base=program_nested.measure(base),stress=program_nested.measure(stress),
                days=days,daily_base=base,daily_stress=stress,unit='USD cents',release=False)
    with access.analyses.lock,access.analyses.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        return access._append(db,'nested-result:'+sid,'nested_assessment',result)
