"""Copy one verified development handoff from an operator-selected local AlphaQuest portal.

Standalone standard library helper for the source machine. Use a loopback portal
or the previously exported development CSV. No direct database access.
"""
import argparse
from hashlib import sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
from shutil import copyfileobj
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED


RECORDS = ('report.json', 'readiness.json', 'after.json')
CSV = 'development.csv'


def file_hash(stream):
    checksum = sha256()
    while block := stream.read(1024**2):
        checksum.update(block)
    return checksum.hexdigest()


def check_d31(session):
    """Check the authorized historical assignment before requesting any prices."""
    scope, mandate = session['night']['scope'], session['mandate']
    days = scope['sessions']
    if not (scope['label'] == 'operator development extract' and scope['symbol'] == 'NQ'
            and scope['instrument'] == {'point_value': '20', 'tick_size': '0.25'}
            and mandate['purpose'] == 'D31 · Historical NQ qualification against cash · 65 monthly decisions'
            and mandate['controls'] == 'matched' and mandate['null_runs'] == 999
            and scope['walk_forward'] == 'rolling' and scope['selected_bars'] == 2253136
            and len(days) == 1659 and days == sorted(set(days))
            and (days[0], days[-1]) == ('2017-06-01', '2023-10-31')
            and session['night']['registry']['attempts'] == 60 and session['budget']['fits'] == 66):
        raise ValueError('Expected the original D31 NQ qualification. Check the isolated library.')


def export(port, folder, output, *, csv_path=None, historical=False):
    if (output.exists() or (port is None) == (csv_path is None)
            or (port is not None and not 1 <= port <= 65535)):
        raise ValueError('Choose a new folder and either a valid portal port or the exact CSV.')
    raw = {name: (folder/name).read_bytes() for name in RECORDS}
    report, ready, inventory = (json.loads(x) for x in raw.values())
    s = report['session']
    m, plan, n = s['mandate'], s['plan'], s['night']
    sid, dataset = s['id'], m['dataset_id']
    if not (re.fullmatch('[0-9a-f]{32}',sid) and re.fullmatch('[0-9a-f]{32}',dataset)
            and sid == report['id'] == ready['session']
            and ready['seal'] == sha256(raw['report.json']).hexdigest()
            and ready['status'] == s['status'] == 'complete' and ready['integrity']=='verified'
            and ready['operational'] is True and ready['reconciled'] is True and ready['release'] is False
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

    if historical:
        check_d31(s)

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

    if port and fetch('/api/research-sessions/'+sid+'/downloads/json',None) != ready['seal']:
        raise ValueError('This portal does not have the matching sealed research report.')
    with TemporaryDirectory(dir=output.parent) as temp:
        csv = Path(temp)/CSV
        with csv.open('xb') as stream:
            if csv_path is None:
                actual = fetch('/api/datasets/'+dataset+'/csv',stream)
            else:
                with csv_path.open('rb') as source:
                    copyfileobj(source, stream)
                stream.flush()
                with csv.open('rb') as saved:
                    actual = file_hash(saved)
            if actual != plan['source_sha256']:
                raise ValueError('The CSV does not match the original source.')
        output.mkdir(mode=0o700)
        csv.rename(output/csv.name)
        for name, data in raw.items():
            with (output/name).open('xb') as f:
                f.write(data)
    return n['scope']


def pack(folder, output):
    with output.open('xb') as stream:
        if os.name == 'posix':
            os.fchmod(stream.fileno(), 0o600)
        with ZipFile(stream, 'w', compression=ZIP_DEFLATED) as archive:
            for name in (*RECORDS, CSV):
                archive.write(folder/name, name)
    with output.open('rb') as stream:
        return file_hash(stream)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--port', type=int, help='Running isolated Mac AQ portal port')
    source.add_argument('--csv', type=Path, help='Exact previously exported D26 development CSV only')
    parser.add_argument('--folder', type=Path, default=Path('build/nq-h1-2023/d31'))
    parser.add_argument('--output', type=Path, help='Legacy four-file export to a new directory')
    parser.add_argument('--archive', type=Path, help='New private D31 ZIP, defaults to ~/AQ-development-transfer.zip')
    args = parser.parse_args()
    try:
        if args.output:
            if args.archive or args.csv:
                parser.error('--output is only for the original four-file portal export.')
            scope = export(args.port, args.folder, args.output)
            print('Import development.csv with', scope['symbol'], scope['timezone'], scope['instrument'])
        else:
            target = args.archive or Path.home()/'AQ-development-transfer.zip'
            if target.exists():
                raise ValueError('Choose a new archive path. The existing ZIP has been preserved.')
            # A redirected folder should receive only the final verified package.
            with TemporaryDirectory() as temporary:
                folder = Path(temporary)/'handoff'
                export(args.port, args.folder, folder, csv_path=args.csv, historical=True)
                checksum = pack(folder, target)
            print('Private ZIP for Windows', target)
            print('Keep this SHA-256 separately', checksum)
    except (ValueError, TypeError, KeyError, OSError) as error:
        sys.exit('Handoff failed. '+str(error))
