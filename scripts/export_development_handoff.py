"""Copy one verified development handoff from an operator-selected local AlphaQuest portal.

Standalone standard library helper for the source machine. The portal enforces
ordinary dataset access and logs the CSV download. Never read a database directly.
"""
import argparse
from hashlib import sha256
from http.client import HTTPConnection
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory


def export(port, folder, output):
    if output.exists() or not 1 <= port <= 65535:
        raise ValueError('Choose a new output folder and a valid local portal port.')
    raw = {name: (folder/name).read_bytes() for name in ('report.json','readiness.json','after.json')}
    report, ready, inventory = (json.loads(x) for x in raw.values())
    s = report['session']
    m, plan, n = s['mandate'], s['plan'], s['night']
    sid, dataset = s['id'], m['dataset_id']
    if not (re.fullmatch('[0-9a-f]{32}',sid) and re.fullmatch('[0-9a-f]{32}',dataset)
            and sid == report['id'] == ready['session']
            and ready['seal'] == sha256(raw['report.json']).hexdigest()
            and ready['status'] == s['status'] == 'complete' and ready['integrity']=='verified'
            and ready['operational'] is True and ready['reconciled'] is True
            and m['development_only'] is True and m['discovery']=='qualified' and m['planner']=='offline'
            and n['qualification']['version']=='offline-qualification-v1'
            and plan['role']=='development_only' and plan['oos_start'] is plan['oos_end'] is None
            and n['final'] is m['reservation_id'] is None and plan['source_sha256']==n['scope']['sha256']):
        raise ValueError('Expected a completed development-only qualification and its readiness file.')
    rows = inventory['rows']
    hashed = sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    if (inventory['version']!='market-inventory-v1' or inventory['sha256'] != hashed
            or len(rows)!=n['registry']['attempts']+10*s['budget']['fits']):
        raise ValueError('Use the complete inventory saved immediately after this run.')

    def fetch(path, destination):
        # No proxies, redirection, authentication tokens, remote hosts or retries.
        client = HTTPConnection('127.0.0.1',port,timeout=180)
        try:
            client.request('GET',path)
            with client.getresponse() as response:
                if response.status != 200:
                    raise ValueError(f'Local portal returned HTTP {response.status}. Export stopped.')
                checksum = sha256()
                while block := response.read(1024**2):
                    checksum.update(block)
                    if destination is not None:
                        destination.write(block)
                return checksum.hexdigest()
        finally:
            client.close()

    if fetch('/api/research-sessions/'+sid+'/downloads/json',None) != ready['seal']:
        raise ValueError('This portal does not have the matching sealed research report.')
    with TemporaryDirectory(dir=output.parent) as temp:
        csv = Path(temp)/'development.csv'
        with csv.open('xb') as stream:
            if fetch('/api/datasets/'+dataset+'/csv',stream) != plan['source_sha256']:
                raise ValueError('The CSV does not match the original source.')
        output.mkdir(mode=0o700)
        csv.rename(output/csv.name)
        for name, data in raw.items():
            with (output/name).open('xb') as f:
                f.write(data)
    print('Four private files exported. Keep this folder outside Git.')
    print('Import development.csv with', n['scope']['symbol'], n['scope']['timezone'], n['scope']['instrument'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', required=True, type=int, help='Running isolated Mac AQ portal port')
    parser.add_argument('--folder', type=Path, default=Path('build/nq-h1-2023/d31'))
    parser.add_argument('--output', type=Path, required=True, help='New directory outside the repository')
    args = parser.parse_args()
    try:
        export(args.port,args.folder,args.output)
    except (ValueError, TypeError, KeyError, OSError) as error:
        sys.exit('Handoff failed. '+str(error))
