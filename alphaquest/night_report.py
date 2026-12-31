"""Operator-only morning snapshot. No model text, current ranking or new calculations on read."""
import csv
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, BadZipFile

from .optimization_cache import digest
from .prop.store import seal_report, sealed_checks
from .research import ResearchConflict


def describe(s):
    rows=s['records']
    if s['action']=='research_program':
        result=rows.get('assessment',{})
        if 'qualification' in s['night']:
            return dict(headline=result.get('review',{}).get('verdict','Incomplete qualification'),
                        shortlist=[],release=False)
        if 'audit' in s['night']:
            return dict(headline='Nested discovery review' if s['status']=='complete' else 'Incomplete discovery audit',
                        shortlist=[],release=False)
        leads=result.get('shortlist',[]) if s['status']=='complete' else []
        return dict(headline='Incomplete research program' if s['status']!='complete' else
                    'Exploratory leads for review' if leads else 'No candidate cleared every check',
                    shortlist=leads,release=False)
    if s['action']=='market_research':
        from .market_run import review
        return review(s)
    result=rows.get('generated',{}).get('result')
    concerns=[]
    if s['status']!='complete':
        concerns.append('Interrupted work is missing evidence. Inspect the ledger before another launch.')
    if result=='economic rejection':
        concerns.append('Mean Funded receipts missed the declared minimum.')
    for name,r in rows.items():
        if r.get('losses'):
            concerns.append(f'{name} includes losing trades. Check modeled fills and adverse movement.')
        if r['result'] in ('rejected','inconclusive','unavailable','interrupted'):
            concerns.append(f"{name.replace('_',' ')} · {r['result']}")
        if name=='qualified' and r.get('phases'):
            concerns.append('Historical campaign only. Paper execution review is outstanding.')
        if name=='contribution' and r.get('incremental_usd'):
            concerns.append('Check fresh starts and unpaid obligations before interpreting combined cash.')
    if rows.get('validation',{}).get('result')!='separate_assessment':
        concerns.append('No separate fixed-family validation was requested or completed.')
    if rows.get('qualified',{}).get('result')!='complete':
        concerns.append('No independently qualified campaign assessed.')
    if rows.get('control',{}).get('trades'):
        concerns.append('Reversal account sizing lacks a declaration. No phase estimates for this control.')
    return dict(headline=('Stopped by operator' if s['status']=='cancelled' else
            'Incomplete research window' if s['status']!='complete' else
            'Generated strategy rejected on receipts' if result=='economic rejection' else
            'Exploratory lead for human review' if result=='positive modeled outcome' else
            'No new economically supported lead'),
        contrary=concerns,shortlist=['recipe'] if result=='positive modeled outcome' and s['status']=='complete' else [],
        next_step=('Verify strategy mechanics, costs and paper execution independently. ' if 'trades' in rows.get('recipe',{})
                   else 'Inspect the paired study and missing evidence before repeating. ')+
                   'No generated rule has campaign or forward approval.',
        isolation='Operator comparisons never enter the development decision. Missing work is not a trading loss.')


def publish(root,s,events):
    root.mkdir(exist_ok=True)
    destination=root/s['id']
    records=s['records']
    report=dict(version='overnight-evidence-v1',session=s,ledger=events,review=describe(s),
                funnel=dict(proposed=len(s['night']['branches']),studies=sum('projection' in x for x in records.values()),
                    recipes=sum('trades' in x for x in records.values()),reused=s['usage']['reused'],
                    rejected=sum(x['result'] in ('rejected','economic rejection') for x in records.values()),
                    inconclusive=sum(x['result']=='inconclusive' for x in records.values())),
                conclusion=s['night']['limitations'])
    if s['action']=='research_program':
        report['version']='research-program-evidence-v1'
        report['funnel']=dict(rounds=sum(k.startswith('round_') and r['result']=='complete' for k,r in records.items()),
            configurations=len(records.get('assessment',{}).get('ranking',[])),verified=s['usage']['verified'],
            shortlisted=len(report['review']['shortlist']))
    if 'audit' in s['night']:
        report['funnel'].update(rounds=s['night']['rounds'] if s['status']=='complete' else 0,
            configurations=s['budget']['variations_per_fit'] if s['status']=='complete' else 0)
    if s['action']=='market_research':
        report['version']='market-evidence-v1'
        if 'memory' in s['night']:
            report['version']='market-discovery-evidence-v1'
        report['funnel']=dict(families=2,configurations=6,verified=s['usage']['verified'],
                              shortlisted=len(report['review']['shortlist']))
    with TemporaryDirectory(dir=root) as temp:
        stage=Path(temp)/'export'
        stage.mkdir()
        with (stage/'trials.csv').open('w',newline='',encoding='utf8') as stream:
            fields=['stage','result','child','source','source_sha256','economic_id','executions','reuse',
                    'net_usd','trades','units']
            if s['action']=='market_research':
                fields+=['rank','early_stress','holm','late_stress','mean_receipts','blockers']
                if 'memory' in s['night']:
                    fields+=['design','rule','adjusted']
            if s['action']=='research_program':
                fields+=['id','session','rule','label','axis','value','run','early','adjusted','receipts',
                         'acquisition','allocations','later','blockers']
            if 'qualification' in s['night']:
                fields+=['method','case','seed','cash_months','passing','paired_net_cents','detected','captures','opportunities']
            if s['mandate'].get('version') in ('research-power-v1','research-diagnosis-v1','research-suspension-v1','research-resilience-v1','research-boundaries-v1','research-horizon-v1'):
                fields+=['acted','captured_net','inactive','mistimed','post_trades','post_net','months_to_cash','selected']
            if s['mandate'].get('version')=='research-diagnosis-v1':
                fields+=['arm','clean','absent_months','blocked_months','outranked_months','selected_months']
            if s['mandate'].get('version') in ('research-suspension-v1','research-resilience-v1','research-boundaries-v1','research-horizon-v1'):
                fields+=['arm','clean','alerts','premature','skipped','skipped_before','skipped_net','skipped_post_net']
            if s['mandate'].get('version') in ('research-resilience-v1','research-boundaries-v1','research-horizon-v1'):
                fields+=['early','late','early_inactive','late_inactive','gap_net','gap_trades','restored','confirmations','restarts']
            if s['mandate'].get('version') in ('research-boundaries-v1','research-horizon-v1'):
                from .qualification_boundaries import DIAGNOSTICS
                fields+=list(DIAGNOSTICS)
            writer=csv.DictWriter(stream,fields,extrasaction='ignore')
            writer.writeheader()
            for key,r in records.items():
                if s['action']=='market_research':
                    from .market_run import csv_fields
                    r=dict(r,**csv_fields(s,key))
                writer.writerow(dict(r,stage=key))
            if s['action']=='research_program':
                if 'audit' in s['night'] and s['status']=='complete':
                    assessment=records['assessment']
                    paths=assessment.get('calibration')
                    if paths is None:
                        paths=[assessment['observed'],*assessment['nulls']]
                    for row in paths:
                        row_stage='calibration' if 'case' in row else 'randomized' if row.get('seed') else 'observed'
                        writer.writerow(dict(row,stage=row_stage,id=row.get('seed',0),executions=row['executions'],
                            paired_net_cents=row.get('paired_net'),
                            trades=row['stress']['trades'],net_usd=f"{row['stress']['net']/100:.2f}"))
                for item in records.get('assessment',{}).get('ranking',[]):
                    writer.writerow(dict(item,stage='candidate',blockers=' / '.join(item['blockers'])))
        seal_report(stage,report,s['id'],s['finished_at_utc'],size_limit_bytes=s['budget']['report_bytes']//3)
        if destination.exists():
            for name in ('report.json','trials.csv'):
                if (stage/name).read_bytes()!=(destination/name).read_bytes():
                    raise ResearchConflict('Conflicting overnight publication.')
            verify(destination,report)
        else:
            stage.rename(destination)
        return sealed_checks(destination)


def verify(path,report):
    with ZipFile(path/'analysis.zip') as archive:
        if sorted(archive.namelist())!=['report.json','trials.csv']:
            raise ResearchConflict('Unexpected morning archive.')
        for name in archive.namelist():
            data=(path/name).read_bytes()
            if data!=archive.read(name) or (name=='trials.csv' and
                    sha256(data).hexdigest()!=report['files'][name]['sha256']):
                raise ResearchConflict('Morning export changed.')


def read(owner,s):
    path=owner.root/s['id']
    try:
        if not s.get('checks') or sealed_checks(path)!=s['checks']:
            raise ResearchConflict('Missing or changed morning seal.')
        report=json.loads((path/'report.json').read_bytes())
        if report['ledger']!=owner.events(s['id']) or report['session']!={k:v for k,v in s.items() if k!='checks'}:
            raise ResearchConflict('Overnight ledger or catalogue changed.')
        verify(path,report)
        return report
    except (OSError,KeyError,ValueError,BadZipFile) as exc:
        raise ResearchConflict('Unreadable morning evidence.') from exc
