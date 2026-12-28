"""Read-only synthetic campaign comparison. No caller-facing path into discovery."""
import json

from . import campaign_broad as broad, campaign_narrow as narrow
from .artifact_reads import verified_reads
from .optimization_cache import digest, engine_identity
from .research import ResearchConflict
from .research_access import coverage
from .research import dates_for
from .validation_selection import select
from .workflow_criteria import policy

# Existing normal and deteriorating campaign controls only.
PILOTS = {'5a5271637b9da6204a70d66a75ccce96ce884991d1c650b9457c407cd65c212a',
          'f54b2943833d38e0d3985394047dca7bc4555a03eec6560c916a911f1a27383a'}


def source(state,wid):
    if not state.sessions.enabled:
        raise ResearchConflict('Research sessions disabled.')
    store=state.campaign_workflows
    saved=store.raw(wid)
    declaration=saved['declaration']
    d=state.store.get(declaration['dataset']['id'])
    if (saved['status']!='passed' or not d or d['sha256'] not in PILOTS or
            d['sha256']!=declaration['dataset']['sha256'] or declaration['strategy_id']!='consecutive_green_hold'
            or d['symbol']!='SYNTHETIC' or d['source_timezone']!='UTC'):
        raise ResearchConflict('Only reviewed synthetic campaigns with confirmed mechanics are supported.')
    state.research_access.check_development(d,coverage(d,dates_for(declaration['plan'])))
    store.results(saved)
    return store,declaration,d


def branch(store,wid,db,state,stage,family,engine):
    row=db.execute('SELECT payload FROM optimizations WHERE id=?',(state['job_id'],)).fetchone()
    if not row:
        return dict(stage=stage,blocked='missing_branch')
    job=json.loads(row[0])
    records=[json.loads(r[0]) for r in db.execute(
        'SELECT payload FROM optimization_trials WHERE optimization_id=? ORDER BY trial',(job['id'],))]
    if (job['status']!='complete' or len(records)!=job['total_trials'] or job['completed_trials']!=len(records)
            or job['engine_identity']!=engine or job['research']['workflow_phase']!='is_'+stage
            or job['research']['workflow_id']!=wid):
        return dict(stage=stage,blocked='incomplete_or_incompatible')
    expected=policy() if stage=='broad' else narrow.POLICY
    key='screening_policy' if stage=='broad' else 'narrow_policy'
    if (job['research'].get(key)!=expected or state.get('selection_policy',expected)!=expected or
            state.get('screening_policy' if stage=='broad' else 'policy')!=expected):
        raise ResearchConflict('Current screening policy required.')
    groups={}
    for r in records:
        if r['screening']['policy']!=policy():
            raise ResearchConflict('Historical screening policy.')
        if stage=='broad':
            narrow.verify_neighbor(r,store.runs)
            eligible=broad.eligible(r)
            if eligible:
                broad.candidate(store,wid,job['id'],r['trial'],db,target_policy=expected)
        else:
            checks=narrow.assessment(store.runs,r,records,job['axes'],family,job['research']['plan'],
                fields=job['strategy']['parameters'],plateau_steps=job['research'].get('plateau_steps'))
            eligible=checks['qualifies']
            if eligible:
                narrow.chosen_candidate(store,wid,state,r['trial'],db,family)
        metrics=r['screening']['metrics']
        size=str(r['parameters']['contracts'])
        groups.setdefault(size,[]).append(dict(attempt=r['trial'],status='complete',role='development',
            parameters=r['parameters'],mode='consecutive_green_hold',eligible=eligible,
            stress=metrics['is_stress_net_profit'],drawdown=metrics['is_mtm_max_drawdown']))
    rankings={k:select(v,stage) for k,v in sorted(groups.items())}
    return dict(stage=stage,job_id=job['id'],broad_trial=state.get('broad_trial'),by_contracts=rankings,
                axes=job['axes'],blocked=None if any(g['members'] for g in rankings.values()) else 'no_eligible_row')


@verified_reads()
def development(request,wid):
    """Do not call public workflow projections. Those include OOS status."""
    state=request.app.state
    store,declaration,_=source(state,wid)
    engine=engine_identity()
    with store.runs.connect() as db:
        db.execute('BEGIN')
        anchor=store.broad_state(wid,db)
        jobs=[json.loads(r[0]) for r in db.execute("""SELECT payload FROM optimizations WHERE id IN
            (SELECT job_id FROM campaign_broad_jobs WHERE workflow_id=? UNION
             SELECT job_id FROM campaign_narrow_jobs WHERE workflow_id=?) ORDER BY created_at,id""",(wid,wid))]
        history=[dict(job_id=j['id'],stage=j['research']['workflow_phase'],status=j['status'],
                      attempts=j['total_trials'],completed=j['completed_trials']) for j in jobs]
        size=narrow.family_size(db,wid)
        branches=[branch(store,wid,db,anchor,'broad',size,engine)]
        if anchor['confirmed_at_utc']:
            broad.validate_frozen(store,wid,anchor)
            for item in narrow.branches(store,wid,db):
                branches.append(branch(store,wid,db,item,'narrow',item.get('family_size') or size,engine))
    report=dict(workflow=wid,attempted=size,history=history,branches=branches,role='development_review',
                broad_policy=policy(),narrow_policy=narrow.POLICY,engine=engine,
                complete=len(branches)>1 and not any(b['blocked'] for b in branches),
                note='Exploratory order within contract size. The existing manual family remains unchanged.')
    return dict(report,review_sha256=digest(report))


@verified_reads()
def assessment(request,wid):
    """Independent operator view. No selections from development() are supplied here."""
    from . import campaign_oos as oos, campaign_monte_carlo as mc
    store,declaration,dataset=source(request.app.state,wid)
    request.app.state.research_access.check_development(dataset,
        dict(first_session=declaration['plan']['oos_start'],last_session=declaration['plan']['oos_end']))
    store.phase(wid,'oos')
    _,family,identity,job,_=oos.context(request,wid)
    if not job or job['status']!='complete' or job['research']['oos_policy']!=oos.POLICY:
        raise ResearchConflict('Complete the current frozen OOS family in Campaigns.')
    rows=oos.batch_results(store.runs,identity,job,original=True)['items']
    if len(rows)!=len(family) or any('admission' not in r for r in rows):
        raise ResearchConflict('Incomplete frozen evidence.')
    sanity=None
    if any(r['qualifies'] for r in rows):
        snapshot=mc.source_snapshot(request,wid,job['id'])
        result=mc.reusable_report(request.app.state.prop_analyses,wid,job['id'],snapshot)
        if result and result['policy']==mc.POLICY:
            sanity=dict(id=result['id'],policy=result['policy'],members=[
                dict(candidate=r['candidate'],evidence=r['evidence_passed'],scenarios=r['scenarios'])
                for r in result['candidates']])
    return dict(role='operator_assessment_only',workflow=wid,identity=identity,oos_job=job['id'],
                policy=oos.POLICY,members=[{k:r[k] for k in ('trial','parameters','status','qualifies',
                'is_run_id','run_id')} for r in rows],monte_carlo=sanity,
                note='Original complete family. Monte Carlo is a separate retrospective check. No reselection.')
