"""Windows menu and background Uvicorn process for portal.cmd."""
import argparse
from contextlib import ExitStack, redirect_stderr, redirect_stdout
import logging
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time
import traceback
import webbrowser

from portal_checks import active_jobs, existing_portal, recovery_message


ROOT = Path(__file__).resolve().parents[1]


def marker(path):
    # Exclusive creation and Windows delete-on-close. Even a crashed process
    # releases its markers. No PID lookup, process killing or HTTP control API.
    return open(path, 'x', opener=lambda name, flags: os.open(name, flags | os.O_TEMPORARY))


class Portal:
    def __init__(self, port):
        self.data = Path(os.environ.get('ALPHAQUEST_DATA_DIR', 'data')).expanduser().resolve()
        self.port = port
        self.url = f'http://127.0.0.1:{port}/'
        logs = self.data / 'portal_logs'
        self.log = logs / 'windows.log'
        self.owner = logs / 'windows.lock'
        self.ready = logs / f'{port}.ready'
        self.stop_request = logs / f'{port}.stop'

    def serve(self, recover):
        # Keep the log inside the server's lifetime. Redirecting Popen itself
        # lets the Windows venv launcher hold the log open after shutdown.
        with marker(self.owner), self.log.open('a', encoding='utf-8', buffering=1) as log:
            with redirect_stdout(log), redirect_stderr(log):
                try:
                    self._run_server(recover)
                except Exception:
                    traceback.print_exc()
                    sys.exit(1)

    def _run_server(self, recover):
        # Both reservations must succeed before the application can run recovery.
        with socket.socket() as listener, ExitStack() as lifetime:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind(('127.0.0.1', self.port))
            if self.stop_request.exists() or (not recover and active_jobs(self.data)):
                raise RuntimeError('Stop pending or unfinished jobs detected. Check portal status.')
            os.environ['ALPHAQUEST_DATA_DIR'] = str(self.data)
            sys.path.insert(0, str(ROOT))
            import uvicorn

            async def check_stop():
                # Uvicorn calls this on its event loop after application startup.
                if not self.ready.exists():
                    lifetime.enter_context(marker(self.ready))
                if self.stop_request.exists():
                    try:
                        if not active_jobs(self.data):
                            server.should_exit = True
                    except (sqlite3.Error, OSError):
                        logging.exception('Cannot confirm idle jobs. Keeping the portal running.')

            server = uvicorn.Server(uvicorn.Config(
                'alphaquest.app:app', host='127.0.0.1', port=self.port, workers=1,
                access_log=False, callback_notify=check_stop, timeout_notify=1,
            ))
            server.run(sockets=[listener])

    def state(self):
        if self.owner.exists():
            if self.ready.exists():
                return 'managed'
            raise RuntimeError('Portal is starting, stopping or using another port. Check windows.log.')
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                probe.bind(('127.0.0.1', self.port))
            except OSError as exc:
                if existing_portal(self.data, self.port):
                    return 'external'
                raise RuntimeError(f'Cannot own {self.url} for this library. {exc}') from exc
        return 'stopped'

    def start(self, recover):
        if self.port != 8000 and existing_portal(self.data, 8000):
            raise RuntimeError('This library is already open on port 8000.')
        if not recover and (jobs := active_jobs(self.data)):
            raise RuntimeError(recovery_message(jobs, f'.\\portal.cmd start --port {self.port}'))
        self.log.parent.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, '-X', 'utf8', '-u', __file__, '_serve', '--port', str(self.port)]
        if recover:
            command.append('--recover-interrupted')
        child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise RuntimeError(f'Portal startup failed. See {self.log}')
            if self.ready.exists() and existing_portal(self.data, self.port):
                print(f'Started {self.url}  Refresh any open portal tabs.')
                return
            time.sleep(0.2)
        raise RuntimeError(f'Startup unconfirmed. Check status and {self.log}')

    def stop(self):
        if jobs := active_jobs(self.data):
            raise RuntimeError('Wait for queued or running jobs before stopping: ' + ', '.join(jobs))
        with marker(self.stop_request):
            deadline = time.monotonic() + 60
            while self.owner.exists():
                if time.monotonic() >= deadline:
                    raise RuntimeError(f'Shutdown unconfirmed. No forced stop. Check {self.log}')
                time.sleep(0.2)
        print('Portal stopped.')

    def run(self, action, recover=False):
        state = self.state()
        if state == 'external':
            print(f'AlphaQuest is already running at {self.url} (outside portal.cmd).', file=sys.stderr)
            if action in ('stop', 'restart'):
                raise RuntimeError('Stop that server once from its original terminal (Ctrl+C), then choose Start.')
            return
        if action == 'status' or (state == 'managed' and action == 'start'):
            print(f'Running at {self.url}' if state == 'managed' else 'Portal stopped.')
            return
        if state == 'managed':
            self.stop()
        elif action == 'stop':
            print('Portal already stopped.')
        if action in ('start', 'restart'):
            self.start(recover)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', choices=['start', 'stop', 'restart', 'status', '_serve'])
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--recover-interrupted', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('Invalid port')
    if args.recover_interrupted and args.action not in ('start', '_serve'):
        parser.error('Recovery requires start')
    portal = Portal(args.port)
    if args.action == '_serve':
        portal.serve(args.recover_interrupted)
        return
    actions = {'1': 'start', '2': 'restart', '3': 'stop', '4': 'status'}
    if not args.action:
        print(f'AlphaQuest    {portal.url}\nLibrary: {portal.data}')
    action = args.action or 'status'
    while True:
        try:
            portal.run(action, args.recover_interrupted)
            if not args.action and action == 'start':
                webbrowser.open(portal.url)
        except (RuntimeError, OSError, sqlite3.Error) as exc:
            print(exc, file=sys.stderr)
            if args.action:
                return 1
        if args.action:
            return
        choice = input('\n1 Start / Open    2 Restart    3 Stop    4 Status    Q Close menu\n> ').strip()
        if choice.lower() == 'q':
            return
        action = actions.get(choice, 'status')


if __name__ == '__main__':
    sys.exit(main())
