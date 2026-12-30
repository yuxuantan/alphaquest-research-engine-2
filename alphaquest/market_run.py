"""Market-specific stages on the existing overnight coordinator and stores."""
from uuid import UUID, uuid5

from pydantic import ValidationError

from . import economic_api, market_metrics as metrics, market_plan as plan, night_run, session_evidence
from .night_plan import request_for
from .optimization_cache import digest, engine_identity
from .research import ResearchConflict
from .research_sessions import ACTIVE
from .session_limits import check_space


def settled(owner,child):
    session_evidence.read(owner,child)
    u=child['usage']
    return dict(child=child['id'],job=child['job_id'],seal=child['checks']['report.json'],
                executions=u['verified'],uncertain=u['uncertain'],cpu=u['verified_cpu_seconds'],
                result='complete' if child['status']=='complete' else 'interrupted',reason=child['reason'])


def evidence(owner,s,stage):
    row=s['records'][stage]
    if row['result']!='complete':
        raise ResearchConflict('Incomplete family evidence. No selection.')
    child=owner.get(row['child'])
    if (child.get('parent_night')!=s['id'] or child['engine']!=s['engine'] or child['market_batch']!=stage
            or child['checks']['report.json']!=row['seal'] or child['scope']!=s['night']['scope']):
        raise ResearchConflict('Market evidence binding changed.')
    rows=session_evidence.read(owner,child)['trials']
    if len(rows)!=3 or {r['trial'] for r in rows}!={1,2,3}:
        raise ResearchConflict('Incomplete grid.')
    return {r['trial']:r for r in rows}


def evaluate(owner,s,late):
    scope=s['night']['scope']
    days=scope['sessions']
    split=scope['months'][scope['training_months']]
    period=[d for d in days if (d[:7]>=split)==late]
    summaries={}
    legs=[]
    families=s['night']['families']
    policy=s['night']['policy']
    for family in families:
        base=evidence(owner,s,family)
        stress=evidence(owner,s,family+'_stress')
        for i in (1,2,3):
            if base[i]['parameters']!=stress[i]['parameters']:
                raise ResearchConflict('Paired grid changed.')
            key=f'{family}_{i}'
            pair=summaries[key]={}
            for role,row in [('base',base[i]),('stress',stress[i])]:
                events=metrics.trades(owner.runs.root,row,days)
                pair[role]=metrics.measure(events,period,quarters=not late and s['night']['version']=='program-round-v1')
                pair[role]['run_id']=row['run_id']
                if late and role=='base' and i==2:
                    legs.append(events)
    if not late:
        order=metrics.rank(summaries,families,policy.get('rounds',1),policy['early_blocks'])
        return dict(result='frozen',order=order,order_sha256=digest(order))
    ranked=s['records']['ranking']
    if ranked.get('result')!='frozen' or ranked['order_sha256']!=digest(ranked['order']):
        raise ResearchConflict('Missing frozen order.')
    blockers={}
    for key,pair in summaries.items():
        why=blockers[key]=[]
        if min(v['trades'] for v in pair.values())<plan.POLICY['minimum_late']:
            why.append('small late sample')
        if min(metrics.D(v['net']) for v in pair.values())<=0:
            why.append('nonpositive late profit')
    return dict(result='measured',order_sha256=ranked['order_sha256'],late=summaries,
                blockers=blockers,portfolio=metrics.diversification(legs,days,tuple(families)))


def economic_source(state,child,proof,trial):
    if child.get('market_batch') not in (*plan.FAMILIES,'orb','pivot','reclaim','breakout','rejection'):
        raise ResearchConflict('Require an original development grid.')
    row,=[x for x in proof['trials'] if x['trial']==trial]
    run=state.runs.get(row['run_id'])
    meta=run['run_metadata']
    research=meta['research']
    if (research.get('exploratory_only') is not True or research['session_id']!=child['id']
            or research['plan']!=child['plan'] or meta['dataset']['sha256']!=child['scope']['sha256']
            or meta['strategy']['parameters']!=row['parameters']):
        raise ResearchConflict('Unexpected development source.')
    return dict(market_trial=trial,source_backtest_id=row['run_id'],plan=child['plan'],
                strategy_id=meta['strategy']['id'],parameters=row['parameters'],dataset=meta['dataset'],
                qualification='Exploratory IS only',evidence_sha256=row['evidence_sha256'])


def cross_session_refusal(error):
    from .prop.sizing import instant, session
    if error.title!='DecisionRisk' or error.error_count()!=1:
        return False
    issue=error.errors()[0]
    reason='Cross-session sizing decisions are not supported by this session-state projection.'
    if issue['loc'] or issue['type']!='value_error' or str(issue.get('ctx',{}).get('error'))!=reason:
        return False
    facts=issue['input']
    return session(instant(facts['sizing_decision_time_utc']))!=session(instant(facts['entry_time_utc']))


def estimate(owner,s,m,stage,key):
    family,n=stage.split('_')
    trial=int(n)
    row=evidence(owner,s,family)[trial]
    if not row['trades']:
        return night_run.record(owner,s,stage,dict(result='inconclusive',reason='No trades.'))
    sid=s['records'][family]['child']
    proposal=economic_api.Proposal(route='generated',configuration=dict(s['night']['terms'],request_id=key),
        minimum_receipts_usd=m.minimum_receipts_usd)
    request=request_for(owner.state)
    try:
        preview=economic_api.plan(request,sid,proposal,market_trial=trial)[0]
    except ValidationError as error:
        # A known limitation of the saved account projection is local to one
        # member. Never turn an unknown fault or a reserved job into a skip.
        if not isinstance(m,plan.Round) or s.get('pending') or not cross_session_refusal(error):
            raise
        facts=error.errors()[0]['input']
        return night_run.record(owner,s,stage,dict(
            result='unsupported cross-session sizing', source=sid, trial=trial,
            decision_utc=facts['sizing_decision_time_utc'], entry_utc=facts['entry_time_utc'],
            reason='Sizing decision and entry belong to different sessions. No account estimate.'))
    if (preview['maximum_work']!=s['budget']['work'][stage] or owner.expired(s) or owner.closing):
        raise ResearchConflict('Account work exceeds approval.')
    s['pending']=dict(type='economic',stage=stage,key=key,source=sid,units=preview['maximum_work'])
    night_run.persist(owner,s,'assessment_reserved',**s['pending'])
    economic_api.launch(request,sid,economic_api.Approval(proposal=proposal,preview_sha256=digest(preview),
        confirmed_work=preview['maximum_work']),market_trial=trial,admitted=lambda: not owner.closing and not owner.expired(s))


def advance(owner,s,m,stage,pending):
    if pending:
        if pending['type']=='economic':
            value=night_run.economic_result(owner,s,pending)
            if value:
                night_run.record(owner,s,stage,value)
            return
        child=night_run.find_child(owner,pending)
        if not child:
            raise ResearchConflict('Unbound development batch. No duplicate dispatch.')
        if child['status'] not in ACTIVE:
            night_run.record(owner,s,stage,settled(owner,child))
        return
    if engine_identity()!=s['engine']:
        return night_run.close(owner,s,'engine_changed')
    check_space(owner.runs.root,s['budget']['reserved_bytes'])
    d,scope=plan.source(owner.state,m)
    if scope!=s['night']['scope']:
        return night_run.close(owner,s,'source_changed')
    s['status']='running'
    key=uuid5(UUID(s['id']),stage).hex
    if stage in (b['stage'] for b in s['night']['branches']):
        from .session_plan import InternalGridStart
        f=s['night']['families'][stage.removesuffix('_stress')]
        b=plan.batch(m,stage,d,f.get('design'))
        preview=plan.validate(owner.state,b)[0]
        if owner.expired(s) or owner.closing:
            return night_run.close(owner,s,'admission_closed')
        s['pending']=dict(stage=stage,type='child',key=key,parent=s['id'])
        night_run.persist(owner,s,'child_reserved',executions=3,**s['pending'])
        return owner.start(InternalGridStart(request_id=key,mandate=b,confirmed_executions=3,
                           preview_sha256=preview['preview_sha256']),parent=s)
    if stage in ('ranking','stability'):
        return night_run.record(owner,s,stage,evaluate(owner,s,stage=='stability'))
    return estimate(owner,s,m,stage,key)


def review(s):
    rows=s['records']
    ranking=rows.get('ranking',{})
    evaluation=rows.get('stability',{})
    shortlist=[]
    decisions=[]
    for candidate in ranking.get('order',[]):
        key=candidate['member']
        why=list(candidate['blockers'])
        why.extend(evaluation.get('blockers',{}).get(key,['missing late review']))
        outcome=rows.get(key,{}).get('result','unassessed')
        if outcome!='positive modeled outcome':
            why.append(outcome)
        if s['status']!='complete':
            why.append('incomplete window')
        if not why:
            shortlist.append(key)
        decisions.append(dict(member=key,blockers=why))
    headline='Exploratory leads for review' if shortlist else 'No candidate cleared every check'
    if s['status']!='complete':
        headline='Incomplete market research'
    return dict(headline=headline,shortlist=shortlist,decisions=decisions,
        next_step='Inspect source continuity, modeled fills and parameter stability before independent review. '
                  'No campaign qualification, provider parity or live approval.')


def csv_fields(s,key):
    rows=s['records']
    early=next((x for x in rows.get('ranking',{}).get('order',[]) if x['member']==key),None)
    if not early:
        return {}
    late=rows.get('stability',{}).get('late',{}).get(key,{})
    cash=rows[key].get('phases',{}).get('funded_is',{})
    why=next(x['blockers'] for x in review(s)['decisions'] if x['member']==key)
    extra={}
    if 'memory' in s['night']:
        f=s['night']['families'][key.split('_')[0]]
        extra=dict(design=f['label'],rule=f['rule'],adjusted=early.get('adjusted',early['holm']))
    return dict(**extra,rank=early['rank'],early_stress=early['early']['stress']['net'],holm=early['holm'],
        late_stress=late.get('stress',{}).get('net'),mean_receipts=cash.get('expected_funded_cash_payouts_within_horizon'),
        blockers=' / '.join(why))
