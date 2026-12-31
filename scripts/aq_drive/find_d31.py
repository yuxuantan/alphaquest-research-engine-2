"""Locate an exact D31 session on the Mac and stage a closed copy for offline review."""
import argparse
import json
import os
from pathlib import Path
import sys

# This helper also runs from the redirected kit, outside the pinned D49 checkout.
WORK = Path.home()/'Library/Application Support/AlphaQuest/D49'
KIT = Path(sys.argv[0]).resolve().parent
if __name__ == '__main__':
    if sys.platform != 'darwin' or not sys.flags.isolated:
        sys.exit('Run on macOS with the D49 interpreter and -I.')
    os.umask(0o077)
    os.environ['ALPHAQUEST_PROP_BACKEND'] = 'python'
    os.chdir(WORK/'checkout')
    sys.path.insert(0, str(WORK/'checkout'))

from scripts.aq_drive import Blocked, check
from scripts.research_inventory import CATALOGUES, checksum

if __name__=='__main__' and Path(sys.argv[0]).suffix=='.pyz':
    # Bundle the corrected comparator with the finder for an existing pinned D49 install.
    import aq_d31_reconcile as reconcile
else:
    from scripts.aq_drive import reconcile

SKIP = {'Library', 'Pictures', 'Movies', 'Music', 'Applications', 'node_modules',
        '__pycache__', 'site-packages', 'venv', 'Pods', 'Trash'}


def locate(roots, ref, *, exclude=()):
    """Match by the known report path and digest before opening any database."""
    matches = set()
    excluded = {p.resolve() for p in exclude}
    for start in roots:
        if start.is_symlink() or not start.is_dir():
            continue
        for name, dirs, files in os.walk(start, followlinks=False):
            path = Path(name)
            if path in excluded:
                dirs.clear()
                continue
            if '.research-session-owner' in files and 'backtests.sqlite3' in files:
                dirs.clear()
                report = path/'research_sessions'/ref['session']/'report.json'
                required = [path/f for f in CATALOGUES] + [report]
                if (all(f.is_file() and f.resolve()==f for f in required)
                        and checksum(report)==ref['report']):
                    matches.add(path)
                continue
            dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith('.')
                       and not d.endswith(('.app','.photoslibrary','.bundle','.backupbundle'))
                       and (path/d) not in excluded]
    return sorted(matches)


def discover(home, work, kit, ref, extra=None):
    roots = [extra] if extra else [home, home/'Library/Application Support/AlphaQuest',
                                   home/'.local/share/AlphaQuest', home/'.alphaquest']
    matches = locate(roots, ref, exclude=(work,kit))
    if len(matches)>1:
        for path in matches:
            print('Matching library:',path)
        raise Blocked('Multiple copies. Keep all of them. Rerun with --search and the original folder.')
    check(matches,'No exact D31 match in accessible folders. Try --search with the original project directory.')
    return matches[0]


def run(home, work, kit, package, *, extra=None, synthetic=False):
    ref = reconcile.reference(package,synthetic=synthetic)
    staged = work/'staged'
    local = work/'d31-review.json'
    output = kit/'history.json'
    if local.exists():
        previous = json.loads(local.read_bytes())
        root, result = Path(previous['library']), previous['receipt']
        check(result['reference']==reconcile.digest(ref),'The original D31 package changed.')
        reconcile.recheck(root,staged,dict(result,candidate='Mac development copy'))
    else:
        check(not output.exists() and not staged.exists(),'Preserve the existing review and staged folder.')
        root = discover(home,work,kit,ref,extra)
        print('Matched the original D31 report in:',root,flush=True)
        print('Checking the closed development library and staging a private copy...',flush=True)
        result = reconcile.stage(root,package,staged,synthetic=synthetic)
        check(result['reference']==reconcile.digest(ref),'D31 package changed while checking.')
        with local.open('x',encoding='utf8') as f:
            json.dump(dict(library=str(root),receipt=result),f)
    if output.exists():
        check(json.loads(output.read_bytes())==result,'The existing history receipt differs.')
    else:
        with output.open('x',encoding='utf8') as f:
            json.dump(result,f,indent=2)
    print('Receipt ready.',result.get('sources',1),'verified dataset(s),',result['reviewed'],'reviewed grids,',result['additional_grids'],
          'additional grids.',result['sessions'],'saved sessions. No upload or new research.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--search',type=Path,help='Optional original project directory')
    args = parser.parse_args()
    home = Path.home()
    kit = KIT
    package = home/'Downloads/AQ-development-transfer.zip'
    if not package.is_file():
        package = home/'AQ-development-transfer.zip'
    check(package.is_file(),'Keep the original AQ-development-transfer.zip in Downloads.')
    run(home, WORK, kit, package, extra=args.search.expanduser().resolve() if args.search else None)


if __name__ == '__main__':
    try:
        main()
    except Blocked as exc:
        sys.exit(str(exc))
    except (ValueError,RuntimeError) as exc:
        sys.exit('Inspection stopped. '+str(exc))
    except Exception as exc:
        sys.exit('Inspection stopped. '+type(exc).__name__+'. Check folder access and close the D31 portal.')
