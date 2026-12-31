"""Package a clean local Git branch with the exact checked-out AQ runtime bytes."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ('alphaquest', 'scripts', 'requirements.lock', 'pyproject.toml', 'calendars/cme_nq_closures.csv')


def git(root, *args):
    return subprocess.check_output(['git', *args], cwd=root).decode('utf8').strip()


def sha(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def files(root):
    return git(root,'ls-files','-z','--',*INPUTS).rstrip('\0').split('\0')


def save(target):
    from alphaquest.optimization_cache import engine_provenance, digest
    if git(ROOT,'status','--porcelain'):
        raise ValueError('Commit or reconcile pending work before capturing the branch.')
    branch = git(ROOT,'symbolic-ref','--short','HEAD')
    head = git(ROOT,'rev-parse','HEAD')
    with TemporaryDirectory(dir=target.parent) as temp:
        folder = Path(temp)/'code'
        folder.mkdir(mode=0o700)
        bundle, runtime = folder/'source.bundle', folder/'runtime.zip'
        git(ROOT,'bundle','create',str(bundle),'refs/heads/'+branch)
        with ZipFile(runtime,'x',ZIP_DEFLATED) as z:
            for name in files(ROOT):
                if (ROOT/name).is_symlink():
                    raise ValueError('Symlink in tracked runtime files.')
                z.write(ROOT/name,name)
        if git(ROOT,'status','--porcelain') or git(ROOT,'rev-parse','HEAD') != head:
            raise ValueError('Checkout changed during capture.')
        helper = folder/'research_code_backup.py'
        helper.write_bytes(Path(__file__).read_bytes())
        environment = folder/'environment.json'
        provenance = engine_provenance()
        environment.write_text(json.dumps(dict(engine=digest(provenance),python=provenance[0],
            packages=dict(provenance[1]), sources=dict(provenance[2]), backends=provenance[3:]),
            indent=2),encoding='utf8')
        manifest = folder/'code.json'
        manifest.write_text(json.dumps(dict(branch=branch,revision=head,bundle=sha(bundle),
                                            runtime=sha(runtime),helper=sha(helper),
                                            environment=sha(environment)),indent=2),encoding='utf8')
        if target.exists():
            raise FileExistsError(target)
        folder.rename(target)
    return sha(target/'code.json')


def restore(folder, pin, target):
    if sha(folder/'code.json') != pin.lower():
        raise ValueError('Code receipt differs from the trusted digest.')
    m = json.loads((folder/'code.json').read_bytes())
    bundle, runtime = folder/'source.bundle', folder/'runtime.zip'
    if (sha(bundle) != m['bundle'] or sha(runtime) != m['runtime']
            or ('environment' in m and sha(folder/'environment.json') != m['environment'])):
        raise ValueError('Source archive changed.')
    with TemporaryDirectory(dir=target.parent) as temp:
        root = Path(temp)/'checkout'
        git(Path(temp),'clone','--quiet','--branch',m['branch'],'--',str(bundle),str(root))
        git(root,'remote','remove','origin')
        if git(root,'rev-parse','HEAD') != m['revision']:
            raise ValueError('Unexpected commit.')
        git(root,'fsck','--full','--no-dangling')
        with ZipFile(runtime) as z:
            if z.namelist() != files(root):
                raise ValueError('Unexpected runtime membership.')
            for name in z.namelist():
                path = root/name
                if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
                    raise ValueError('External runtime file.')
                original = z.read(name)
                current = path.read_bytes()
                if original.replace(b'\r\n',b'\n') != current.replace(b'\r\n',b'\n'):
                    raise ValueError('Runtime bytes disagree with Git beyond line endings.')
                if original != current:
                    path.write_bytes(original)
                if path.read_bytes() != original:
                    raise ValueError('Runtime file verification failed.')
        # Refresh the index only in our disposable clone. Preserve the exact Git tree.
        git(root,'-c','core.safecrlf=false','-c','core.autocrlf=true','add','-u','--',
            *(name for name in INPUTS if (root/name).exists()))
        if git(root,'write-tree') != git(root,'rev-parse','HEAD^{tree}'):
            raise ValueError('Runtime files changed the tracked Git tree.')
        if target.exists():
            raise FileExistsError(target)
        root.rename(target)
    return m['revision']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command',required=True)
    create = commands.add_parser('save')
    create.add_argument('folder',type=Path)
    recover = commands.add_parser('restore')
    recover.add_argument('folder',type=Path)
    recover.add_argument('destination',type=Path)
    recover.add_argument('--sha256',required=True)
    args = parser.parse_args()
    if args.command == 'save':
        print(save(args.folder.absolute()))
    else:
        print(restore(args.folder.absolute(),args.sha256,args.destination.absolute()))
