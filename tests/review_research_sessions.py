"""Opt-in M1 capacity review. No dependency on a running portal."""
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time

from fastapi.testclient import TestClient
import psutil

from alphaquest.app import create_app
from session_fixtures import upload, wait_for
from test_research_sessions import API, mandate, prepare, start


def sample(stop, peaks):
    parent = psutil.Process()
    while not stop.is_set():
        tree = 0
        for proc in [parent, *parent.children(recursive=True)]:
            try:
                memory = proc.memory_info()
                tree += memory.rss
                peaks['largest_child_rss'] = max(peaks['largest_child_rss'], memory.rss if proc != parent else 0)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        peaks['tree_rss'] = max(peaks['tree_rss'],tree)
        stop.wait(.05)


def measure(client, dataset, workers, root, mode, repetition):
    body = prepare(client, mandate(dataset,workers))
    peaks = dict(tree_rss=0,largest_child_rss=0)
    stop = Event()
    thread = Thread(target=sample, args=(stop,peaks))
    thread.start()
    try:
        available = shutil.disk_usage(root).free
        before = sum(f.stat().st_size for f in root.rglob('*') if f.is_file())
        began = time.monotonic()
        session = start(client, body)
        path = API+'/'+session['id']
        if mode == 'stop':
            while time.monotonic()-began < 30:
                current = client.get(path).json()
                if current['dispatches']:
                    response = client.post(path+'/stop', json=dict(revision=current['revision']))
                    if response.is_success:
                        break
            assert current['dispatches']
        final = wait_for(client, path)
        elapsed = time.monotonic()-began
    finally:
        stop.set()
        thread.join()
    assert final['status'] in (('partial','cancelled') if mode=='stop' else ('complete',)), final.get('reason')
    response = client.get(path+'/report')
    assert response.is_success, response.text
    report = response.json()
    delta = sum(f.stat().st_size for f in root.rglob('*') if f.is_file()) - before
    queue = datetime.fromisoformat(final['started_at_utc'])-datetime.fromisoformat(final['created_at_utc'])
    return dict(mode=mode, repetition=repetition, workers=workers, source_sha256=dataset['sha256'],
                development_bars=final['plan']['is_bars'], elapsed_seconds=round(elapsed,4),
                queue_seconds=queue.total_seconds(), engine=final['engine'], session=final['id'],
                available_bytes=available, retained_root_delta=delta, **peaks, **final['usage'],
                cpu_seconds=[r['cpu_seconds'] for r in report['trials']],
                writes=[r['worker_written_bytes'] for r in report['trials']])


def main(out):
    out.parent.mkdir(exist_ok=True, parents=True)
    rows = []
    for bars in (60,360):
        for workers in (1,2):
            for repetition in range(1,4):
                with TemporaryDirectory() as directory:
                    root = Path(directory)
                    os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT'] = directory
                    with TestClient(create_app(root/'datasets.sqlite3')) as client:
                        dataset = upload(client,bars)
                        for mode in ('cold','warm','stop'):
                            row = measure(client,dataset,workers,root,mode,repetition)
                            print(bars,workers,repetition,mode,row['elapsed_seconds'],flush=True)
                            rows.append(row)
                            out.write_text(json.dumps(rows,indent=2),encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
