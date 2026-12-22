#!/bin/sh
# Stable local serving: no reload, no per-request terminal output, one owner.
set -eu
PORTAL_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$PORTAL_ROOT"
exec "${ALPHAQUEST_PORTAL_PYTHON:-$PORTAL_ROOT/.venv/bin/python}" - "$@" <<'PY'
import argparse
import errno
import fcntl
import json
import os
from pathlib import Path
import socket
import sys
from scripts.portal_checks import active_jobs, existing_portal, recovery_message

parser = argparse.ArgumentParser(description='Serve the local portal without terminal access logs or development reload.')
parser.add_argument('--port', type=int, default=8000)
parser.add_argument('--recover-interrupted', action='store_true', help='Explicitly allow startup recovery of queued/running jobs after their previous server has stopped.')
args = parser.parse_args()
if not 1 <= args.port <= 65535:
    parser.error('--port must be between 1 and 65535')

data = Path(os.environ.get('ALPHAQUEST_DATA_DIR', 'data')).expanduser().resolve()

# Bind before application startup: duplicate launches must not run recovery.
listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    listener.bind(('127.0.0.1', args.port))
except OSError as exc:
    if exc.errno == errno.EADDRINUSE and existing_portal(data, args.port):
        parser.exit(0, f'AlphaQuest is already running at http://127.0.0.1:{args.port}/. Existing jobs were not changed.\n')
    parser.exit(1, f'Cannot own 127.0.0.1:{args.port}: {exc}. Existing servers and jobs were not changed.\n')
listener.listen(2048)
listener.set_inheritable(True)

data.mkdir(parents=True, exist_ok=True)
owner = (data/'.portal-server.lock').open('a+')
try:
    fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    parser.exit(1, 'Another stable portal owns this data directory. Use its existing address.\n')
os.set_inheritable(owner.fileno(), True)

active = active_jobs(data)
if active and not args.recover_interrupted:
    parser.exit(1, recovery_message(active, f'sh scripts/serve_portal.sh --port {args.port}')+'\n')

logs = data/'portal_logs'
logs.mkdir(exist_ok=True)
config = dict(version=1, disable_existing_loggers=False,
    formatters=dict(plain=dict(format='%(asctime)s %(levelname)s %(name)s %(message)s')),
    handlers=dict(file=dict(**{'class':'logging.handlers.RotatingFileHandler'},
        filename=str(logs/'server.log'), maxBytes=5*1024*1024, backupCount=3,
        encoding='utf-8', formatter='plain')),
    root=dict(level='INFO', handlers=['file']),
    loggers={'uvicorn':dict(level='INFO', handlers=['file'], propagate=False),
             'uvicorn.error':dict(level='INFO', handlers=[], propagate=True),
             'uvicorn.access':dict(level='WARNING', handlers=[], propagate=False)})
config_path = logs/'logging.json'
config_path.write_text(json.dumps(config, indent=2)+'\n')
owner.seek(0); owner.truncate(); owner.write(json.dumps(dict(pid=os.getpid(), port=args.port))+'\n'); owner.flush()

# Redirect even interpreter errors and prints away from the launching terminal.
# Structured logs rotate; process-output.log is a separate append-only fallback.
with (logs/'process-output.log').open('ab', buffering=0) as stream:
    os.dup2(stream.fileno(), 1)
    os.dup2(stream.fileno(), 2)
os.environ['ALPHAQUEST_DATA_DIR'] = str(data)
os.environ['PYTHONUNBUFFERED'] = '1'
os.environ.pop('UVICORN_RELOAD', None)
os.execv(sys.executable, [sys.executable, '-m', 'uvicorn', 'alphaquest.app:app',
    '--fd', str(listener.fileno()), '--workers', '1', '--no-access-log',
    '--log-config', str(config_path)])
PY
