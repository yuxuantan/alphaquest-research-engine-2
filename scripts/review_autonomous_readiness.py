"""Local, read-only evidence check for starting priority 6 engineering.

Run from the source checkout with an explicit private D31 export directory.
Only the independently verified disposition leaves the historical reader.
There is no provider, portal, job, dataset, authorization or trading interface.
"""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT/'docs/autonomous_research/evidence'
sys.path.insert(0,str(ROOT/'tests'))
import review_historical_qualification as historical
import review_qualification_boundaries as evaluations
import review_qualification_resilience as prior


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def disposition(launches,results,history):
    """Never count a replacement, a rehearsal or one side of the replication."""
    expected = {stage+'/'+kind for stage in ('study','confirmation') for kind in ('discovery','recovery')}
    require(set(launches)==set(results)==expected,'Missing or unexpected evaluation.')
    for field,distinct in [('session',4),('engine',1),('policy',4),('preview',4)]:
        keys = [v[field] for v in launches.values()]
        require(all(keys) and len(set(keys))==distinct,'Unpaired launch or changed implementation.')
    require(history['review']['verdict']=='REJECT' and history['review']['release'] is False and
            history['cash_months']==65 and history['final_selection'] is None and
            history['stress']['trades']==0 and history['stress']['net']==0,
            'The frozen historical rejection could not be confirmed.')
    findings = {}
    for key in sorted(expected):
        result = results[key]
        require({k:result[k] for k in ('session','engine','policy','preview')}==launches[key],
                'Evidence does not match the original launch.')
        checks = result['checks']
        require(len(checks)==(13 if key.endswith('/discovery') else 17)
                and all(type(v) is bool for v in checks.values()) and result['release'] is False,
                'Incomplete or unauthorized evaluation.')
        failed = sorted(name for name,ok in checks.items() if not ok)
        require(result['verdict']==('RESEARCH FURTHER' if failed else 'QUALIFIED FOR REVIEW'),
                'Verdict disagrees with checks.')
        findings[key] = dict(passed=len(checks)-len(failed),total=len(checks),failed=failed)
    return dict(ready_for_priority_6_development=all(not f['failed'] for f in findings.values()),
                scope='Read-only evidence reasoning design and implementation review only.',
                evaluations=findings,historical_verdict='REJECT',cash_preserved=True,
                priority_6_enabled=False,model_calls_authorized=False,private_transfer_authorized=False,
                historical_policy_change=False,release=False)


def verify_files(folder):
    entries = {}
    for line in (folder/'SHA256SUMS.txt').read_text().splitlines():
        checksum,name = line.split('  ',1)
        require(Path(name).name==name and name not in entries,'Invalid evidence index.')
        entries[name] = checksum
    required = {kind+ext for kind in ('discovery','recovery') for ext in ('.zip','-checks.json','-preview.json','-report.png')}
    require(required.issubset(entries),'Missing evidence checksums.')
    for name,checksum in entries.items():
        require(sha256((folder/name).read_bytes()).hexdigest()==checksum,'Evidence checksum mismatch.')


def review(private,extended=False):
    require(__debug__,'The independent readers require Python assertions.')
    for folder in ('D35','D36','D37'):
        verify_files(EVIDENCE/folder)
    launches = json.loads((EVIDENCE/'D36/launches.json').read_bytes())
    results = {}
    with redirect_stdout(StringIO()):
        for kind in ('discovery','recovery'):
            prior.check(EVIDENCE/'D35',kind)
            for stage,folder in [('study','D36'),('confirmation','D37')]:
                results[stage+'/'+kind] = evaluations.check(EVIDENCE/folder,kind,stage)
        history = historical.check(private)
    original = disposition(launches,results,history)
    if not extended:
        return original
    require(original==json.loads((EVIDENCE/'D37/review.json').read_bytes()) and
            not original['ready_for_priority_6_development'],'Earlier negative review mismatch.')
    current = json.loads((EVIDENCE/'D38/launches.json').read_bytes())
    require({r['session'] for r in launches.values()}.isdisjoint(r['session'] for r in current.values()),
            'The extended comparison must use fresh sessions.')
    verified = {}
    with redirect_stdout(StringIO()):
        for stage,folder in [('study','D38'),('confirmation','D39')]:
            verify_files(EVIDENCE/folder)
            for kind in ('discovery','recovery'):
                verified[stage+'/'+kind] = evaluations.check(EVIDENCE/folder,kind,stage,extended=True)
    decision = disposition(current,verified,history)
    decision.update(previous_review_preserved=True,training_months=44)
    return decision


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('d31',type=Path,help='Local verified D31 evidence folder alongside D29.')
    parser.add_argument('--extended',action='store_true',help='Also verify D38 and D39 and assess the 44-month policy.')
    args = parser.parse_args()
    try:
        result = review(args.d31,args.extended)
    except Exception as error:
        # Never relay exception payloads, local paths or report contents from private evidence.
        print(json.dumps(dict(ready_for_priority_6_development=False,priority_6_enabled=False,
                              release=False,error='Verification failed',category=type(error).__name__)))
        sys.exit(2)
    print(json.dumps(result,indent=2))
    sys.exit(0 if result['ready_for_priority_6_development'] else 1)
