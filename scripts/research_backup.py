"""Create, inspect or restore a closed development workspace. Never start a portal."""
import argparse
from contextlib import ExitStack, closing, contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import platform
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from unicodedata import normalize
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED

from alphaquest.optimization_cache import engine_identity
from alphaquest.research_sessions import root_lease
from scripts.research_inventory import HANDOFF, admission, checksum, inventory, readonly, require

FORMAT = 'aq-development-backup-v1'
REPO = Path(__file__).resolve().parents[1]
MARKER = 'library/.research-session-owner'


def runtime():
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=REPO, text=True).strip()
    return dict(engine=engine_identity(), lock=checksum(REPO/'requirements.lock'),
                python=platform.python_version(), platform=sys.platform, revision=git('rev-parse','HEAD'),
                dirty=bool(git('status','--porcelain','--untracked-files=normal')))


def safe(name):
    path = PurePosixPath(name)
    require(name and path.as_posix() == name and not path.is_absolute() and '\\' not in name
            and not re.search(r'[<>:"|?*\x00-\x1f]',name)
            and all(p not in ('.','..') and p.rstrip(' .') == p and not PureWindowsPath(p).is_reserved()
                    for p in path.parts), 'Unsafe or nonportable path.')
    require(path.parts[0] in ('library','notes') or name in HANDOFF, 'Unexpected workspace entry.')
    require(not name.lower().endswith(('-wal','-shm','-journal','.pem','.key','.pfx'))
            and not any(p.lower() in ('.git','.ssh','.aws','.venv','.env','credentials','auth.json')
                        for p in path.parts), 'Private credential or SQLite sidecar in workspace.')
    return normalize('NFC', name).casefold()


def plain(path):
    entry = path.lstat()
    require(not stat.S_ISLNK(entry.st_mode) and not getattr(entry, 'st_file_attributes',0) & 1024
            and (stat.S_ISDIR(entry.st_mode) or stat.S_ISREG(entry.st_mode) and entry.st_nlink == 1),
            'Links, reparse points and special files are unsupported.')


def scan(workspace, *, hashes=True):
    return _scan(workspace, hashes, library_only=False)


def scan_library(root, *, hashes=True):
    """List only the selected library, irrespective of its original parent folder."""
    return _scan(root, hashes, library_only=True)


def _scan(workspace, hashes, *, library_only):
    names, directories, files = set(), [], {}
    prefix = 'library/' if library_only else ''
    if library_only:
        directories.append('library')
    def visit(folder):
        for item in sorted(folder.iterdir(), key=lambda p:p.name):
            plain(item)
            name = prefix + item.relative_to(workspace).as_posix()
            key = safe(name)
            require(key not in names, 'Duplicate or ambiguous filename.')
            names.add(key)
            if item.is_dir():
                directories.append(name)
                visit(item)
            elif name != MARKER:
                files[name] = dict(size=item.stat().st_size, sha256=checksum(item) if hashes else None)
    plain(workspace)
    visit(workspace)
    require((workspace/(MARKER.removeprefix(prefix))).is_file(), 'Expected an isolated research root with its lease marker.')
    return dict(directories=directories, files=files)


@contextmanager
def closed_databases(root):
    # Check for independent SQLite writers as well as the portal lease. No DML,
    # migrations or journal-mode changes. Immutable readers operate under this fence.
    with ExitStack() as stack:
        for path in sorted(root.rglob('*.sqlite3')):
            with path.open('rb') as stream:
                header = stream.read(20)
            require(header[18:20] == b'\x01\x01', 'Require a closed rollback-journal SQLite database.')
            conn = stack.enter_context(closing(sqlite3.connect(path.resolve().as_uri()+'?mode=rw',
                                                                uri=True, timeout=0)))
            conn.execute('BEGIN EXCLUSIVE')
        yield


def capture(source, target, listing, *, library_only=False):
    target.mkdir()
    for name in listing['directories']:
        (target/name).mkdir()
    (target/MARKER).touch()
    for name in listing['files']:
        src = source/name.removeprefix('library/') if library_only else source/name
        dst = target/name
        if name.startswith('library/') and name.endswith('.sqlite3'):
            with readonly(src) as db, closing(sqlite3.connect(dst)) as copy:
                db.backup(copy)
        else:
            shutil.copyfile(src, dst)
            require(checksum(dst) == listing['files'][name]['sha256'], 'Artifact changed while copying.')


def write_archive(path, workspace, manifest):
    with ZipFile(path, 'x', ZIP_DEFLATED, compresslevel=3, allowZip64=True) as z:
        z.writestr('manifest.json', json.dumps(manifest, sort_keys=True, allow_nan=False))
        for name in manifest['contents']['files']:
            z.write(workspace/name, name)
    with path.open('r+b') as output:
        os.fsync(output.fileno())


def unpack(archive, pin, target):
    plain(archive)
    require(re.fullmatch('[0-9a-fA-F]{64}', pin) and checksum(archive) == pin.lower(),
            'Archive differs from the pinned SHA-256.')
    target.mkdir()
    with ZipFile(archive) as z:
        items = z.infolist()
        names = [item.orig_filename for item in items]
        require(len(set(names)) == len(names) and 'manifest.json' in names
                and all(i.filename == i.orig_filename and not i.is_dir()
                        and not stat.S_ISLNK(i.external_attr >> 16) for i in items), 'Unsafe archive members.')
        manifest = json.loads(z.read('manifest.json'))
        require(manifest['format'] == FORMAT, 'Unsupported backup format.')
        listing = manifest['contents']
        files = listing['files']
        require(set(names) == {'manifest.json', *files}, 'Unexpected or missing archive members.')
        entries = [*listing['directories'], *files]
        normalized = {safe(name) for name in entries}
        require(len(normalized) == len(entries) and safe(MARKER) not in normalized, 'Duplicate or reserved path.')
        for name in listing['directories']:
            (target/name).mkdir()
        (target/MARKER).touch()
        for name, evidence in files.items():
            require(z.getinfo(name).file_size == evidence['size'], 'Size mismatch.')
            with z.open(name) as src, (target/name).open('xb') as dst:
                shutil.copyfileobj(src, dst, 1024**2)
    require(checksum(archive) == pin.lower() and scan(target) == listing, 'Restored bytes differ.')
    require(inventory(target) == manifest['inventory'], 'Saved catalogue differs from manifest.')
    return manifest


def inspect_archive(archive, pin, destination=None):
    """Only publish a verified workspace. Never open the restored app automatically."""
    archive = archive.absolute()
    if destination is not None:
        destination = destination.absolute()
        require(not os.path.lexists(destination), 'Destination already exists.')
        require(not destination.resolve().is_relative_to(archive.parent.resolve()), 'Restore outside the generation.')
    with TemporaryDirectory(dir=destination.parent if destination else None) as temp:
        workspace = Path(temp)/'workspace'
        m = unpack(archive, pin, workspace)
        current = runtime()
        compatible = all(m['runtime'][k] == current[k] for k in ('engine','lock','python'))
        if destination is not None:
            require(compatible, 'Runtime mismatch. Inspect only until the recorded environment is available.')
            require(datetime.fromisoformat(m['created']) <= datetime.now(timezone.utc), 'Clock precedes snapshot.')
            if archive.parent.name == f"{m['generation']:08d}":
                require(not any(p.name.isdecimal() and int(p.name)>m['generation']
                                for p in archive.parent.parent.iterdir()), 'A newer local generation exists.')
            require(not os.path.lexists(destination), 'Destination already exists.')
            workspace.rename(destination)
    return summary(m, pin, compatible)


def summary(m, pin, compatible):
    inv = m['inventory']
    return dict(generation=m['generation'], created=m['created'], sha256=pin, parent=m['parent'],
                runtime_matches=compatible, revision=m['runtime']['revision'], dirty=m['runtime']['dirty'],
                files=len(m['contents']['files']), datasets=len(inv['sources']),
                bars=sum(v['bars'] for v in inv['sources'].values()), sessions=len(inv['sessions']),
                grids=inv['grids'], imported=inv['imported'], reviewed=(inv['handoff'] or {}).get('reviewed',0),
                access_events=inv['access_events'], analyses=len(inv['analyses']), runs=len(inv['reports']))


def previous(vault, parent, now):
    generations = sorted(p for p in vault.iterdir() if re.fullmatch('[0-9]{8}', p.name))
    if not generations:
        require(parent is None, 'No matching parent generation.')
        return 0, None
    latest = generations[-1]
    plain(latest)
    path = latest/'workspace.zip'
    plain(path)
    require(parent and checksum(path) == parent, 'Supply the last verified parent SHA-256.')
    with ZipFile(path) as z:
        saved = json.loads(z.read('manifest.json'))
    require(saved['format'] == FORMAT and saved['generation'] == int(latest.name), 'Wrong generation.')
    require(datetime.fromisoformat(saved['created']) <= now, 'Clock precedes previous generation.')
    return saved['generation'], saved['inventory']


def backup(source, vault, parent=None):
    source, vault = source.absolute(), vault.absolute()
    require(not vault.resolve().is_relative_to(source.resolve())
            and not source.resolve().is_relative_to(vault.resolve()), 'Separate the vault and workspace.')
    plain(source)
    plain(source/'library')
    require((source/MARKER).is_file(), 'An isolated library is required.')
    plain(source/MARKER)
    vault.mkdir(mode=0o700, parents=True, exist_ok=True)
    plain(vault)
    with root_lease(source/'library'), TemporaryDirectory(dir=vault) as temp:
        now = datetime.now(timezone.utc)
        generation, prior = previous(vault, parent, now)
        scan(source, hashes=False)
        with closed_databases(source/'library'):
            admission(source/'library')
            before = scan(source)
            copy = Path(temp)/'copy'
            capture(source, copy, before)
        inv = inventory(copy)
        if prior:
            require(inv['scope'] == prior['scope'] and inv['events'][:prior['access_events']] == prior['events']
                    and prior['attempts'].items() <= inv['attempts'].items()
                    and all(inv['sources'].get(k) == v for k,v in prior['sources'].items())
                    and all(inv['sessions'].get(k) == v for k,v in prior['sessions'].items()),
                    'Different library or regressed research history.')
        manifest = dict(format=FORMAT, created=now.isoformat(), generation=generation+1, parent=parent,
                        runtime=runtime(), inventory=inv, contents=scan(copy))
        stage = Path(temp)/'publish'
        stage.mkdir(mode=0o700)
        path = stage/'workspace.zip'
        write_archive(path, copy, manifest)
        pin = checksum(path)
        require(unpack(path, pin, Path(temp)/'check') == manifest, 'Snapshot verification failed.')
        require(scan(source) == before, 'Source changed during backup.')
        with (stage/'SHA256SUMS.txt').open('x', encoding='ascii', newline='\n') as receipt:
            receipt.write(pin+'  workspace.zip\n')
            receipt.flush()
            os.fsync(receipt.fileno())
        final = vault/f'{generation+1:08d}'
        require(not os.path.lexists(final), 'Generation already exists.')
        stage.rename(final)
    return summary(manifest, pin, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    save = commands.add_parser('backup')
    save.add_argument('workspace', type=Path)
    save.add_argument('vault', type=Path)
    save.add_argument('--development-only', action='store_true', required=True)
    save.add_argument('--parent', type=str.lower)
    for name in ('inspect', 'restore'):
        cmd = commands.add_parser(name)
        cmd.add_argument('archive', type=Path)
        cmd.add_argument('--sha256', type=str.lower, required=True)
        if name == 'restore':
            cmd.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'backup':
            result = backup(args.workspace, args.vault, args.parent)
        else:
            result = inspect_archive(args.archive, args.sha256, getattr(args, 'destination', None))
    except (ValueError, RuntimeError, OSError, KeyError, TypeError, BadZipFile, sqlite3.Error,
            subprocess.CalledProcessError) as error:
        sys.exit(f'Operation stopped. {error}')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
