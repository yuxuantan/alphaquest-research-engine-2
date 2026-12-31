"""The Drive launcher keeps optional packages off the AQ engine's distribution path."""
from contextlib import contextmanager
import os
from pathlib import Path
import site
import sys


@contextmanager
def dependencies():
    path = Path(os.getenv('AQ_DRIVE_DEPS', Path(__file__).resolve().parents[2]/'build/aar43/drive-deps'))
    if not path.is_dir():
        raise RuntimeError('Install scripts/aq_drive/requirements.txt into AQ_DRIVE_DEPS first.')
    previous = sys.path[:]
    try:
        site.addsitedir(str(path.resolve()))
        yield
    finally:
        sys.path[:] = previous


class Blocked(RuntimeError):
    """Only fixed, operator-safe messages go to the status API."""


def check(ok, message):
    if not ok:
        raise Blocked(message)
