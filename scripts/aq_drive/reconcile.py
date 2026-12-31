"""Read a closed D31 library and the VPS review offline. No Google or portal access."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from alphaquest import research_handoff
from alphaquest.optimization_cache import digest
from scripts import research_backup as backup
from scripts.research_inventory import admission, checksum, inventory
from scripts.receive_development_handoff import unpack
from . import Blocked, check


def reference(package, *, synthetic=False):
    with TemporaryDirectory() as tmp, ZipFile(package) as archive:
        folder = Path(tmp)
        body, scope = unpack(archive,folder,synthetic)
        check(checksum(folder/'development.csv')==scope['sha256'],'D31 CSV differs from its report.')
    s, _, incoming, _ = research_handoff.verified_reference(body)
    return dict(package=checksum(package),source=scope['sha256'],dataset=s['mandate']['dataset_id'],
                session=s['id'],report=s['checks']['report.json'],
                attempts={key:digest(row) for key,row in incoming.items()})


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
    return dict(version=1, reference=digest(ref), workspace=digest(before), reviewed=len(ref['attempts']),
                access_events=0, sessions=0, merged=0)


def compare(inv, ref):
    source = inv['sources'].get(ref['dataset'])
    check(source and len(inv['sources'])==1 and source['sha256']==ref['source'],
          'Expected the single original development source.')
    saved = inv['sessions'].get(ref['session'])
    check(saved and saved['status']=='complete' and saved['checks']['report.json']==ref['report'],
          'D31 session or report seal differs.')
    check(ref['attempts'].items() <= inv['attempts'].items(),
          'An earlier grid is absent or changed. Preserve both copies.')
    check(not any(s['usage'].get('uncertain') for s in inv['sessions'].values()),
          'Uncertain work needs independent review.')
    return dict(version=1, reference=digest(ref), history=digest(inv), reviewed=len(ref['attempts']),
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
    check(vps['version']==mac['version']==1 and vps['reference']==mac['reference'] and
          vps['reviewed']==mac['reviewed'] and vps['merged']==vps['sessions']==vps['access_events']==0,
          'The two history receipts do not reconcile.')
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
