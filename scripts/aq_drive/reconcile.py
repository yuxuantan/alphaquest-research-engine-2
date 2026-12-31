"""Read a closed D31 library and the VPS review offline. No Google or portal access."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from alphaquest import research_handoff
from alphaquest.optimization_cache import digest
from scripts import research_backup as backup
from scripts.research_inventory import admission, checksum, inventory, readonly
from scripts.receive_development_handoff import unpack
from scripts.aq_drive import Blocked, check


def h1_digest(csv):
    """Reproduce the M9 New York interval from the verified D26 bytes, including line endings."""
    with csv.open('rb') as stream:
        h = sha256(stream.readline())
        count = 0
        for line in stream:
            if line[6:10]!=b'2023':
                continue
            stamp = (line[:5],line[11:16])
            if (b'01/01',b'18:00') <= stamp < (b'06/30',b'18:00'):
                h.update(line)
                count += 1
    return dict(sha256=h.hexdigest(),bars=count)


def earlier_source(csv, scope, rows):
    other = [r for r in rows if r['source']!=scope['sha256']]
    seals = {r['session']:r['seal'] for r in other}
    check(scope['timezone']=='America/New_York' and len(rows)==720 and len(other)==8 and len(seals)==4,
          'Unexpected D31 source history. Check the original inventory.')
    prior = h1_digest(csv)
    check(prior['bars']==176550 and all(
        r['source']==prior['sha256'] and r['seal']==seals[r['session']] and
        (r['symbol'],r['first'],r['last'])==('NQ','2023-01-03','2023-06-30') for r in other),
        'The earlier inventory does not match the January–June 2023 development extract.')
    return dict(source=prior, seals=seals)


def reference(package, *, synthetic=False):
    with TemporaryDirectory() as tmp, ZipFile(package) as archive:
        folder = Path(tmp)
        body, scope = unpack(archive,folder,synthetic)
        check(checksum(folder/'development.csv')==scope['sha256'],'D31 CSV differs from its report.')
        s, _, incoming, _ = research_handoff.verified_reference(body)
        ref = dict(package=checksum(package),source=scope['sha256'],dataset=s['mandate']['dataset_id'],
                   session=s['id'],report=s['checks']['report.json'],
                   attempts={key:digest(row) for key,row in incoming.items()})
        if not synthetic and any(row['source']!=scope['sha256'] for row in incoming.values()):
            ref['earlier'] = earlier_source(folder/'development.csv',scope,incoming.values())
        return ref


def windows(workspace, *, synthetic=False):
    root = workspace/'library'
    backup.scan(workspace,hashes=False)
    with backup.root_lease(root), backup.closed_databases(root):
        before = backup.scan(workspace)
        inv = inventory(workspace)
        ref = reference(workspace/'handoff.zip',synthetic=synthetic)
        check(inv['handoff']['reviewed']==len(ref['attempts']) and len(inv['sources'])==1,
              'Unexpected Windows data or review.')
        check(not (inv['sessions'] or inv['reports'] or inv['events'] or inv['analyses'] or
                   inv['attempts'] or inv['imported'] or (workspace/'notes').exists()),
              'Independent Windows history requires reconciliation. Preserve both libraries.')
        check(before==backup.scan(workspace),'Windows workspace changed during inspection.')
    return dict(version=2 if 'earlier' in ref else 1, reference=digest(ref), workspace=digest(before), reviewed=len(ref['attempts']),
                access_events=0, sessions=0, merged=0)


def source_check(sources,ref):
    source = sources.get(ref['dataset'])
    check(source is not None,'D31 dataset ID missing from the original library.')
    check(source['sha256']==ref['source'],'The original D31 dataset checksum changed.')
    extra = [value for key,value in sources.items() if key!=ref['dataset']]
    if extra:
        check(len(extra)==1 and 'earlier' in ref and extra[0]==ref['earlier']['source'],
              f'Found {len(extra)} additional dataset(s). Only the verified M9 extract may accompany D31.')
    return source


def catalogue_check(root,ref):
    # Reject unrelated sources before staging their files or reading CSV payloads.
    sources = {}
    with readonly(root/'datasets.sqlite3') as db:
        for key,sha,zone,raw in db.execute('SELECT id,sha256,source_timezone,metadata FROM datasets'):
            d = json.loads(raw)
            sources[key] = dict(sha256=sha,bars=d['row_count'])
            if 'earlier' in ref:
                check(d['symbol']=='NQ' and d['source_timezone']==zone=='America/New_York'
                      and d['instrument_settings']==dict(point_value='20',tick_size='0.25'),
                      'An unexpected instrument or timezone was found. Keep this library local.')
    source_check(sources,ref)


def compare(inv, ref):
    source = source_check(inv['sources'],ref)
    if len(inv['sources'])==2:
        for sid, seal in ref['earlier']['seals'].items():
            prior = inv['sessions'].get(sid)
            check(prior and prior['checks']['report.json']==seal,
                  'An earlier M9 development report is missing or changed.')
    saved = inv['sessions'].get(ref['session'])
    check(saved and saved['status']=='complete' and saved['checks']['report.json']==ref['report'],
          'D31 session or report seal differs.')
    check(ref['attempts'].items() <= inv['attempts'].items(),
          'An earlier grid is absent or changed. Preserve both copies.')
    check(not any(s['usage'].get('uncertain') for s in inv['sessions'].values()),
          'Uncertain work needs independent review.')
    return dict(version=2 if 'earlier' in ref else 1, reference=digest(ref), history=digest(inv),
                sources=len(inv['sources']), reviewed=len(ref['attempts']),
                additional_grids=len(inv['attempts'])-len(ref['attempts']), sessions=len(inv['sessions']),
                reports=len(inv['reports']), access_events=inv['access_events'], bars=source['bars'])


def stage(root, package, destination, *, synthetic=False):
    """Copy only the operator-selected closed library. Never scan its siblings."""
    check(not destination.exists() and not destination.resolve().is_relative_to(root.resolve()),
          'Use a separate, new local destination.')
    ref = reference(package, synthetic=synthetic)
    backup.scan_library(root,hashes=False)
    with backup.root_lease(root), TemporaryDirectory(dir=destination.parent) as tmp:
        copy = Path(tmp)/'workspace'
        with backup.closed_databases(root):
            admission(root)
            catalogue_check(root,ref)
            before = backup.scan_library(root)
            backup.capture(root,copy,before,library_only=True)
        result = compare(inventory(copy),ref)
        check(backup.scan_library(root)==before,'Original library changed during inspection.')
        result['original'] = digest(before)
        result['staged'] = digest(backup.scan(copy))
        check(not destination.exists(),'Staging directory already exists.')
        copy.rename(destination)
    return result


def review(vps, mac):
    check(vps['version']==mac['version'] and vps['version'] in (1,2) and vps['reference']==mac['reference'] and
          vps['reviewed']==mac['reviewed'] and vps['merged']==vps['sessions']==vps['access_events']==0,
          'The two history receipts do not reconcile.')
    if vps['version']==2:
        check(mac.get('sources') in (1,2) and mac['bars']==2281650 and mac['reviewed']==720,
              'Unexpected D31 source counts.')
    check(mac['additional_grids']==0,'Additional grids require review before choosing an authority.')
    return dict(candidate='Mac development copy', reviewed=mac['reviewed'], history=mac['history'],
                windows=vps['workspace'], access_events=mac['access_events'], sessions=mac['sessions'],
                original=mac['original'],staged=mac['staged'])


def recheck(original, staged, decision):
    check(decision['candidate']=='Mac development copy','No matching review decision.')
    backup.scan_library(original,hashes=False)
    backup.scan(staged,hashes=False)
    with backup.root_lease(original), backup.root_lease(staged/'library'):
        check(digest(backup.scan_library(original))==decision['original'] and
              digest(backup.scan(staged))==decision['staged'], 'History changed. Repeat the comparison.')
        with backup.closed_databases(staged/'library'):
            check(digest(inventory(staged))==decision['history'],'Staged inventory changed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    commands = parser.add_subparsers(dest='action',required=True)
    commands.add_parser('windows').add_argument('workspace',type=Path)
    mac = commands.add_parser('mac')
    mac.add_argument('library',type=Path)
    mac.add_argument('package',type=Path)
    mac.add_argument('destination',type=Path)
    compare_cmd = commands.add_parser('compare')
    compare_cmd.add_argument('workspace',type=Path)
    compare_cmd.add_argument('mac_receipt',type=Path)
    verify = commands.add_parser('recheck')
    verify.add_argument('library',type=Path)
    verify.add_argument('staged',type=Path)
    args = parser.parse_args()
    if args.action=='recheck':
        recheck(args.library,args.staged,json.loads(args.receipt.read_bytes()))
        print('Original and staged copy match the review. Nothing uploaded.')
        return
    check(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(backup.REPO),
          'Choose a new private receipt outside Git.')
    original = args.library if args.action=='mac' else args.workspace
    check(not args.receipt.resolve().is_relative_to(original.resolve()),
          'Save the receipt outside the original.')
    if args.action=='mac':
        check(not args.destination.resolve().is_relative_to(backup.REPO),'Keep private staging outside Git.')
        result = stage(args.library,args.package,args.destination)
    else:
        result = windows(args.workspace)
        if args.action=='compare':
            result = review(result,json.loads(args.mac_receipt.read_bytes()))
    with args.receipt.open('x',encoding='utf8') as stream:
        json.dump(result,stream,indent=2)
    print('Review saved. No research was run and no data uploaded.')


if __name__=='__main__':
    try:
        main()
    except Blocked as exc:
        sys.exit(str(exc))
    except Exception as exc:
        sys.exit('Inspection stopped. '+type(exc).__name__+'. Check the selected closed library and handoff.')
