"""Versioned, read-only views over sealed independent studies and native contrasts."""
from collections import Counter
from decimal import Decimal as D
from hashlib import sha256
import json

from . import prop_sim
from .optimization_cache import digest
from .prop.assessment_review import distribution
from .research import ResearchConflict


def artifact(store, aid):
    checks = store.fingerprint(aid)
    if not checks or checks['record']['status']!='complete':
        raise ResearchConflict('Missing or changed analysis evidence.')
    raw = (store.root/aid/'report.json').read_bytes()
    if sha256(raw).hexdigest()!=checks['files']['report.json']:
        raise ResearchConflict('Report changed during review.')
    data = json.loads(raw)
    if data['id']!=aid:
        raise ResearchConflict('Analysis identity changed.')
    return data, dict(id=aid,model=data['model_version'],sha256=checks['files']['report.json'],
        archive_sha256=checks['files']['analysis.zip'],download='/api/prop-analyses/'+aid+'/downloads/analysis.zip',
        report='/api/prop-analyses/'+aid+'/downloads/report.json')


def decision(row,phase,limits):
    metrics = row.get('metrics') or {}
    if row['status']!='estimated':
        return 'inconclusive',row.get('reason') or 'Unresolved or censored estimate.'
    if row.get('feasible') is False:
        return 'economic rejection','Constraint failed. See saved violations.'
    if phase=='evaluation':
        cost=metrics.get('cost_per_funded')
        days=metrics.get('expected_calendar_days_to_funded')
        if cost is None or days is None:
            return 'inconclusive','Incomplete acquisition evidence.'
        if limits['maximum_acquisition_usd'] is not None and cost>limits['maximum_acquisition_usd']:
            return 'economic rejection','Mean acquisition cost exceeds the mandate.'
        if limits['maximum_days'] is not None and days>limits['maximum_days']:
            return 'economic rejection','Mean calendar time exceeds the mandate.'
        if None in (limits['maximum_days'],limits['maximum_acquisition_usd']):
            return 'descriptive','Both time and cost limits are needed for a mandate decision.'
    else:
        cash=metrics.get('expected_funded_cash_payouts_within_horizon')
        if cash is None:
            return 'inconclusive','Missing horizon cash.'
        if limits['minimum_receipts_usd'] is None:
            return 'descriptive','No receipt minimum declared.'
        if cash<limits['minimum_receipts_usd']:
            return 'economic rejection','Mean receipts fall below the mandate. Trading profit may miss payout thresholds or settle after cutoff.'
    return 'positive modeled outcome','Meets declared point limits only. Evidence and execution review remain separate.'


def projected(report,phase,limits):
    if report['phase']!=phase:
        raise ResearchConflict('Unexpected phase evidence.')
    calc=report['calculations']
    result=[]
    for row in calc['candidates']:
        config=row.get('configuration') or row['manifest']['configuration']
        verdict,why=decision(row,phase,limits)
        paths=row.get('paths') or []
        item={k:row[k] for k in ('candidate_id','frozen_candidate_id','metrics','status','reason','censoring',
            'feasible','constraint_violations','pareto_member','rank','uncertainty','assumptions','prop_qualification',
            'economic_assessment','quantity_summary','simulation_model','schedule_sha256','chronological_replay',
            'is_comparison','outcome_summary','dominance_status') if k in row}
        item.update(assessment=verdict,explanation=why,configuration=config,
                    outcomes=dict(Counter(p.get('outcome',p.get('event','unknown')) for p in paths)))
        if (row.get('component') or {}).get('outcomes'):
            item['attempts']=dict(Counter(row['component']['outcomes']))
            item['expiry']=row['component'].get('evaluation')
        if paths and 'manifest' in row:
            item['distribution']=distribution(row,phase)
        if phase=='funded' and paths:
            requests=[e for p in paths for e in p.get('payout_events',[])]
            item['settlement']=dict(paths=len(paths),requests=len(requests),
                gross_deducted=str(sum(D(str(e['gross_account_deduction'])) for e in requests)),
                received=str(sum(D(str(p['cash_received'])) for p in paths)),
                pending=str(sum(D(str(p['pending_cash'])) for p in paths)),
                example=next(iter(requests),None),scope='Totals across modeled paths. Pending amounts are excluded.')
        result.append(item)
    data=dict(candidates=result,provider=report.get('provider_rules'),frontier=calc.get('frontier'),
              ranking=calc.get('ranking'),selection_status=calc.get('selection_status'))
    if phase=='funded' and not report.get('assessment'):
        eligible=[r for r in result if r['status']=='estimated' and r.get('feasible') is not False]
        data['probability_order']=[r['candidate_id'] for r in sorted(eligible,key=lambda r:(
            -r['metrics']['probability_first_payout'],r['candidate_id']))]
    return data


def summary(request,item):
    state=request.app.state
    key=item['id']
    store=state.prop_analyses
    result=dict(version='economic-review-v1',mandate=item,phases={},operator_only=True,
        limitations=['Modeled cash is conditional on historical opportunities, local rules and assumed settlement.',
            'Simulation intervals measure sampling precision only. Payout frequency omits amounts and timing.',
            'Gross deductions reduce account equity. Pending entitlements and trading P&L are not receipts.',
            'Inspect source drawdown, intratrade coverage, skips, exposure and stress findings before review.',
            'Human mechanics, provider, capacity and paper execution review required. No live authorization.'])
    parent=None
    if item['route']!='generated':
        parent=prop_sim.public(request,key)
        result['open']='#prop-sim?analysis='+key
        if item['route']=='contribution':
            job=parent['portfolio']['job']
            result.update(status=job['status'],job=job)
            if job['status']=='complete':
                report,proof=artifact(store,job['id'])
                calc=report['calculations']
                if report['configuration']!=parent['configuration'] or calc['frozen']['windows']!=item['portfolio']['windows']:
                    raise ResearchConflict('Portfolio binding changed.')
                result.update(proof=proof,contribution=calc['contribution'],coverage=calc['source_coverage'],
                    plans_tested=len(calc['allocation_search']),assumptions=calc['assumptions'],
                    limits=calc['frozen']['limits'],selection=calc['frozen']['allocation'])
            return result
        if parent['campaign_ids']!=item['campaign_ids']:
            raise ResearchConflict('Phase assignment changed.')
    elif item['source'].get('market_trial'):
        result['execution']=dict(status='saved_schedule',reason=item['disclosure'])
    else:
        result['execution']=dict(status='incomparable',
            reason=item['source']['sizing_support']['native_fixed_contracts']['reason'])
    stages=[]
    for phase,cid in item['campaign_ids'].items():
        row=state.campaigns.get(cid)
        if row['manifest']['calculation_key']!=item['phases'][phase]['calculation_key']:
            raise ResearchConflict('Campaign calculation identity changed.')
        stage=parent['automation']['phases'][phase] if parent else dict(stage=row['status'])
        stages.append(stage['stage'])
        block=result['phases'][phase]=dict(stage=stage,job=row['analysis'])
        for role,aid in [('is',row['analysis_id']),('oos',stage.get('oos_analysis_id'))]:
            if not aid:continue
            job=store.get(aid)
            if not job:raise ResearchConflict('Missing phase evidence.')
            if role=='oos':block['assessment_job']=job
            if job['status']!='complete':continue
            report,proof=artifact(store,aid)
            if role=='is':
                if stage.get('selection',{}).get('is_report_sha256',proof['sha256'])!=proof['sha256']:
                    raise ResearchConflict('Frozen IS evidence changed.')
                ids={s['candidate_id'] for s in row['manifest']['source_checks']}
                if ids!={r['candidate_id'] for r in report['calculations']['candidates']}:
                    raise ResearchConflict('Independent study membership changed.')
            else:
                frozen=row['frozen']
                if (not frozen or stage['frozen_package_sha256']!=frozen['package_sha256'] or
                    set(frozen['candidate_ids'])!={r['frozen_candidate_id'] for r in report['calculations']['candidates']}):
                    raise ResearchConflict('Frozen family changed.')
            block[role]=dict(projected(report,phase,item['proposal']),proof=proof)
    result['status']=next((s for s in stages if s in ('cancelled','error')),None) or (
        'complete' if all(s in ('complete','no_eligible_candidates') for s in stages) else 'running')
    return result
