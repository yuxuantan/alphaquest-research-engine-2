"""Disposable loopback process for D25. Faults exist only in this test harness."""
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time

import uvicorn

from alphaquest import night_report, night_run, planner_codex
from alphaquest.app import create_app


def faults(root):
    assert root.name == 'opening' and root.parent.name == '3'
    assert not os.environ.get('ALPHAQUEST_CODEX_CLI')

    def checkpoint(name, **details):
        with (root.parent/(name+'.json')).open('x') as stream:
            json.dump(dict(wall=time.time(),mono=time.monotonic(),pid=os.getpid(),**details),stream)
            stream.flush()
            os.fsync(stream.fileno())

    record=night_run.record
    def measured(owner,s,stage,value):
        record(owner,s,stage,value)
        if stage=='continuation':
            checkpoint('study',sid=s['id'],deadline=s['deadline_utc'],proof=value)
            os._exit(71)

    def exchange(ctx,seconds,cancelled,*,before_turn):
        assert before_turn() and not cancelled()
        checkpoint(ctx['task'],facts=ctx['facts'])
        if ctx['task']=='review':
            os._exit(72)
        return dict(outcome='proposal',turn_requested=True,tokens=dict(totalTokens=0),
                    candidate=dict(stop_ticks=2,rationale='limit_loss',claims=['E1','E2','E3','E4']))

    publish=night_report.publish
    def published(folder,s,events):
        checks=publish(folder,s,events)
        if not (root.parent/'publication.json').exists():
            checkpoint('publication',sid=s['id'],
                       archive=sha256((folder/s['id']/'analysis.zip').read_bytes()).hexdigest())
            os._exit(73)
        return checks

    planner_codex.grant=lambda:dict(model='simulated-only')
    planner_codex.exchange=exchange
    night_run.record=measured
    night_report.publish=published


def main(root,mode,token):
    assert root.is_dir() and root.name in ('opening','program')
    assert root.parent.name in ('1','2','3')
    os.environ.pop('ALPHAQUEST_CODEX_CLI',None)
    if mode=='signed':
        assert root.name=='opening' and root.parent.name=='1'
        os.environ['ALPHAQUEST_CODEX_CLI']=os.environ.pop('D25_CLI')
        assert planner_codex.grant()
        # One shot even if the supervisor or terminal is restarted.
        (root.parent.parent/'signed.lock').touch(exist_ok=False)
        original=planner_codex.exchange
        def bounded(ctx,*args,**kwargs):
            task=ctx['task']
            assert ctx['version']=='opening-development-v1' and task in ('design','review')
            (root.parent/('reserved-'+task)).touch(exist_ok=False)
            return original(ctx,*args,**kwargs)
        planner_codex.exchange=bounded
    elif mode=='fault':
        faults(root)
    else:
        assert mode in ('read','offline')
    if mode=='read':
        os.environ.pop('ALPHAQUEST_RESEARCH_SESSION_ROOT',None)
    else:
        os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT']=str(root)
    app=create_app(root/'datasets.sqlite3')
    server=uvicorn.Server(uvicorn.Config(app,log_level='warning',access_log=False,loop='asyncio'))
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        def watch():
            while not server.started:
                time.sleep(.05)
            (root/(token+'.port')).write_text(str(sock.getsockname()[1]))
            # No orphan service if its one-shot owner disappears.
            deadline=time.monotonic()+30600
            while os.getppid()==parent and time.monotonic()<deadline:
                if (root/(token+'.stop')).exists():
                    break
                time.sleep(1)
            server.should_exit=True
        parent=os.getppid()
        threading.Thread(target=watch,daemon=True).start()
        server.run(sockets=[sock])


if __name__=='__main__':
    main(Path(sys.argv[1]),*sys.argv[2:])
