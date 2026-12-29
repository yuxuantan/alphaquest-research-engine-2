"""Independently read D21 exports. No application imports, accounts or model calls."""
import csv
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from review_economic_evidence import complementary,ledger,phase_rows


def read(root):
    checks=root/'SHA256SUMS.txt'
    if checks.exists():
        for line in checks.read_text().splitlines():
            key,name=line.split(None,1)
            assert sha256((root/name).read_bytes()).hexdigest()==key,name
    results={}
    for name in ('signed','integrated','negative','stopped','repeat'):
        with ZipFile(root/(name+'.zip')) as z:
            r=json.loads(z.read('report.json'))
            assert sha256(z.read('trials.csv')).hexdigest()==r['files']['trials.csv']['sha256']
            rows=list(csv.DictReader(z.read('trials.csv').decode().splitlines()))
        s=r['session']
        assert [x['stage'] for x in rows]==s['stages'][:len(rows)]
        assert [x['sequence'] for x in r['ledger']]==list(range(1,s['revision']+1))
        assert all(x['at_utc']<s['cutoff_utc'] for x in r['ledger'] if x['event'].endswith('_reserved'))
        usage=s['usage']
        assert usage['verified']+usage['uncertain']+usage['released']==s['budget']['executions']
        assert usage['economic_units_reserved']<=s['budget']['prop_executions']
        assert usage['turns_requested']==usage['calls']==(2 if name=='signed' else 0)
        assert not usage['unknown_turns'] and not usage['overrun_seconds']
        assert sum(t['tokens']['inputTokens']+t['tokens']['outputTokens'] for t in s['turns'])==usage['reported_tokens']
        assert s['status']==('cancelled' if name=='stopped' else 'complete')
        assert bool(r['review']['shortlist'])==(name=='signed')
        result=results[name]=dict(id=s['id'],engine=s['engine'],usage=usage)
        for stage,item in s['records'].items():
            if 'child' in item:
                with ZipFile(root/f'{name}-{stage}.zip') as z:
                    assert sha256(z.read('report.json')).hexdigest()==item['seal']
                    if stage=='recipe' and not item['reuse']:
                        trades=list(csv.DictReader(z.read('trades.csv').decode().splitlines()))
                        profit=sorted((D(t['exit_fill_price'])-D(t['entry_fill_price']))*2-1 for t in trades)
                        assert profit==([299]*12 if name=='signed' else [-7]*2+[299]*10)
                        assert sum(profit)==D(item['net_usd'])
                        result['profit']=sum(profit)
            if 'economic_id' not in item:
                continue
            view=json.loads((root/f'{name}-{stage}.json').read_bytes())
            assert view['mandate']['id']==item['economic_id']
            assert view['mandate']['preview_sha256']==item['preview']
            assert view['mandate']['maximum_work']==item['units']
            details=result[stage]={}
            for i,proof in enumerate(item['proofs']):
                path=root/f'{name}-{stage}-{i}.zip'
                assert sha256(path.read_bytes()).hexdigest()==proof['archive_sha256']
                with ZipFile(path) as z:
                    assert z.testzip() is None and sha256(z.read('report.json')).hexdigest()==proof['sha256']
                    if stage=='contribution':
                        result[stage]=ledger(z,view['contribution'])
                        continue
                    phase=json.loads(z.read('report.json'))['phase']
                    block=view['phases'][phase]
                    role='is' if block['is']['proof']==proof else 'oos'
                    part=block[role]
                    assert part['proof']==proof
                    details[phase+'_'+role]=phase_rows(z,phase,part)
                    if role=='oos':
                        assert stage=='qualified'
                        assert part['candidates'][0]['frozen_candidate_id']==block['is']['candidates'][0]['candidate_id']
                        q=part['candidates'][0]['prop_qualification']
                        assert q['status']=='GO' and q['forward_execution']['status']=='PENDING'
                        details[phase+'_checks']=complementary(z,phase,part)
            if stage=='generated':
                assert details['funded_is'][0]['mean']==(23 if name=='signed' else 19)*1500/16
                assert details['evaluation_is'][0]['cost']==49+129
        if name=='negative':
            assert s['records']['continuation']['result']=='rejected' and not usage['verified']
        if name=='repeat':
            assert usage['reused']==3 and not usage['verified'] and not usage['economic_units_reserved']
    return results


if __name__=='__main__':
    print(json.dumps(read(Path(sys.argv[1])),indent=2,default=str))
