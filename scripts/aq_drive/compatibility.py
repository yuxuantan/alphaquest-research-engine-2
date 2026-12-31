"""Portable identity for a new, idle development working copy. No numerical identity changes."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import platform

from alphaquest.optimization_cache import digest, engine_provenance
from scripts import research_backup as snapshots
from . import check


def fingerprint(provenance):
    version, packages, files, *backends = provenance
    if any(backend['name']!='python' or backend['binary_sha256'] is not None for backend in backends):
        return None
    # Preserve every file hash, calendar and distribution. Only the interpreter
    # build string and host path syntax/order may differ across operating systems.
    canonical = sorted((name.replace('\\','/'),value) for name,value in files)
    return digest([version.split()[0],platform.python_implementation(),packages,canonical,*backends])


def portable_source(path):
    with ZipFile(path) as z:
        source = json.loads(z.read('manifest.json'))['runtime']
    current = engine_provenance()
    check(source['engine']==digest(current),'Restore the source runtime before publishing.')
    return fingerprint(current)


def migration_allowed(runtime, signature, current, local):
    return (signature is not None and signature == fingerprint(local)
            and {runtime['platform'],current['platform']}=={'darwin','win32'}
            and runtime['python']==current['python'] and runtime['lock']==current['lock']
            and current['engine']==digest(local))


def working_copy(path, head, target, *, allow_platform=False):
    with ZipFile(path) as z:
        manifest = json.loads(z.read('manifest.json'))
    source = manifest['runtime']
    current = snapshots.runtime()
    check(manifest['generation']==head['generation'] and manifest['parent']==head['parent'],
          'Workspace history differs from the published generation.')
    if current['engine']==source['engine'] or not allow_platform:
        snapshots.inspect_archive(path,head['sha256'],target)
    else:
        # Explicit Windows/Mac handoff only. D47 restore and the engine's
        # per-trial compatibility rules stay strict even after this import.
        check(migration_allowed(source,head.get('portable'),current,engine_provenance()),
              'Different source, dependency, backend or runtime. Inspect this generation offline.')
        check(datetime.fromisoformat(manifest['created'])<=datetime.now(timezone.utc),'Check the device clock.')
        check(not target.exists(),'Choose a fresh working copy.')
        with TemporaryDirectory(dir=target.parent) as temp:
            copy = Path(temp)/'verified'
            check(snapshots.unpack(path,head['sha256'],copy)==manifest,'Archive changed during import.')
            copy.rename(target)
    return current['engine']
