"""Loopback supervisor for the ordinary AQ application, with a persistent storage dashboard."""
import asyncio
from contextlib import asynccontextmanager
import os
from pathlib import Path
import sqlite3
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from alphaquest.app import create_app
from alphaquest.research_sessions import root_lease
from . import Blocked, check


def progress(app):
    with app.state.runs.connect() as db:
        active = db.execute("""SELECT 1 FROM research_sessions WHERE status IN ('queued','running','draining')
            OR (json_extract(payload,'$.checks') IS NULL AND json_extract(payload,'$.report_error') IS NULL)
            LIMIT 1""").fetchone()
        busy = db.execute("""SELECT 1 FROM optimizations WHERE json_extract(payload,'$.status')
                             IN ('queued','running','draining','stopping') LIMIT 1""").fetchone()
        calendars = db.execute('SELECT 1 FROM night_calendars WHERE enabled LIMIT 1').fetchone()
        count = db.execute('SELECT count(*) FROM research_sessions').fetchone()[0]
    with app.state.prop_analyses.connect() as db:
        analyses = db.execute("SELECT 1 FROM analyses WHERE status IN ('queued','running','stopping') LIMIT 1").fetchone()
    return count, bool(active or busy or calendars or analyses or app.state.mechanic_tasks)


class Supervisor:
    def __init__(self, workspace, interval):
        self.ws = workspace
        self.interval = interval
        self.live = self.context = None
        self.phase = 'Checking Drive'
        self.error = self.recovered = ''
        self.barrier = asyncio.Lock()
        self.commands = asyncio.Queue(maxsize=1)
        self.working = True
        self.inflight = 0
        self.retry = 0
        self.next_retry = self.next_check = 0
        self.online = False

    def status(self):
        tip = self.ws.chain.tip
        published = [r['head'] for r in self.ws.chain.records if r['action']=='publish']
        ours = tip['owner']==self.ws.chain.device
        return dict(phase=self.phase,active=self.live is not None,working=self.working,
                    owner='This machine' if ours else 'Other machine' if tip['owner'] else 'Unclaimed',
                    pending=bool(self.ws.state.get('intent') or self.ws.state['pending'] or self.ws.state['release']),
                    history=[dict(generation=h['generation'],created=h['created'],size=h['size']) for h in published],
                    error=self.error,online=self.online,quota=self.ws.chain.quota,recovered=self.recovered,
                    last_verified=self.ws.state.get('verified'),retry=self.retry)

    def confirm(self):
        self.ws.refresh()
        tip = self.ws.chain.tip
        check(tip['owner']==self.ws.chain.device and tip['head']['sha256']==self.ws.state['base'],
              'Drive ownership or generation differs. No new research allowed.')

    async def start(self):
        self.phase = 'Verifying the latest generation'
        folder = await asyncio.to_thread(self.ws.activate)
        root = folder/'library'
        os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT'] = os.environ['ALPHAQUEST_DATA_DIR'] = str(root)
        app = create_app(root/'datasets.sqlite3')
        context = app.router.lifespan_context(app)
        await context.__aenter__()
        self.live, self.context = app, context
        # A settled session may predate this process if the owner was restarted.
        self.count = self.ws.state['opened_count']
        self.phase = 'Research open'
        self.next_check = time.monotonic()+60

    async def close(self):
        if self.live is None:
            return
        async with self.barrier:
            check(not self.inflight and not progress(self.live)[1],
                  'Wait for jobs and requests to settle and disable enabled calendars.')
            self.phase = 'Closing the library'
            self.live = None
            await self.context.__aexit__(None,None,None)
            self.context = None

    async def perform(self, action, generation=None):
        self.working = True
        self.error = ''
        try:
            async with self.operation:
                if action in ('start','retry'):
                    if self.ws.state.get('intent') or self.ws.state['pending'] or self.ws.state['release']:
                        await self.finish()
                    elif self.ws.state['seed']:
                        await asyncio.to_thread(self.ws.initialize)
                        self.phase = 'Ready for handoff'
                    elif self.live is None:
                        await self.start()
                    else:
                        await asyncio.to_thread(self.confirm)
                elif action in ('backup','release'):
                    check(self.live is not None,'Open the workspace first.')
                    await self.close()
                    self.ws.store(intent=action)
                    await self.finish()
                elif action=='recover':
                    self.recovered = await asyncio.to_thread(self.ws.recover,generation)
                else:
                    await asyncio.to_thread(self.confirm if self.live else self.ws.refresh)
                self.online = True
                self.retry = self.next_retry = 0
        except Exception as exc:
            self.online = False
            self.error = str(exc) if isinstance(exc,Blocked) else (
                'Verification failed. Check the runtime, saved evidence, disk and connection. '
                'No automatic takeover. ('+type(exc).__name__+')')
            if self.live is None:
                self.phase = 'Attention required'
            if self.ws.state.get('intent') and self.retry < 3:
                self.retry += 1
                self.next_retry = time.monotonic()+15*self.retry
            else:
                self.next_retry = 0
        finally:
            self.working = False

    async def finish(self):
        action = self.ws.state.get('intent')
        self.phase = 'Verifying and uploading backup'
        if self.ws.state['pending'] or self.ws.state['release']:
            await asyncio.to_thread(self.ws.resume)
        elif action and self.ws.state['active']:
            await asyncio.to_thread(self.ws.publish,action=='release')
        self.ws.store(intent=None)
        self.phase = 'Ready for handoff'
        if action=='backup':
            await self.start()

    async def run(self):
        self.operation = asyncio.Lock()
        await self.perform('start')
        while not self.stopping:
            try:
                action, gen = await asyncio.wait_for(self.commands.get(),self.interval)
            except asyncio.TimeoutError:
                if self.stopping:
                    break
                if self.live:
                    try:
                        count,busy = progress(self.live)
                    except sqlite3.Error:
                        self.error = 'Cannot check local progress. Keep this workspace open and check the disk.'
                        self.online = False
                        continue
                    if count!=self.count and not busy and not self.inflight:
                        await self.perform('release')
                    elif time.monotonic()>=self.next_check:
                        self.next_check = time.monotonic()+60
                        await self.perform('check')
                elif self.next_retry and time.monotonic()>=self.next_retry:
                    await self.perform('retry')
            else:
                await self.perform(action,gen)

    async def proxy(self, scope, receive, send):
        if scope['type']!='http':
            return
        async with self.barrier:
            app = self.live
            if app:
                self.inflight += 1
        if not app:
            await JSONResponse({'detail':'Open Research storage to synchronize.'},409)(scope,receive,send)
            return
        try:
            path = scope['path'].rstrip('/')
            if scope['method'] not in ('GET','HEAD','OPTIONS') and not path.endswith(('/stop','/cancel')):
                if (path=='/api/research-sessions/recurrence' or path.endswith('/final')
                        or not path.startswith('/api/research-sessions')):
                    await JSONResponse({'detail':'Managed backups support development research sessions only.'},
                                       409)(scope,receive,send)
                    return
                try:
                    async with self.operation:
                        await asyncio.to_thread(self.confirm)
                        self.online = True
                except Exception:
                    self.online = False
                    await JSONResponse({'detail':'Verify Drive ownership before new research.'},409)(scope,receive,send)
                    return
            await app(scope, receive, send)
        finally:
            self.inflight -= 1


def managed(workspace, interval=2):
    supervisor = Supervisor(workspace,interval)

    @asynccontextmanager
    async def lifespan(app):
        names = ('ALPHAQUEST_DATA_DIR','ALPHAQUEST_RESEARCH_SESSION_ROOT')
        previous = {k:os.environ.get(k) for k in names}
        with root_lease(workspace.home):
            supervisor.stopping = False
            task = asyncio.create_task(supervisor.run())
            try:
                yield
            finally:
                supervisor.stopping = True
                try:
                    await task
                    if supervisor.live:
                        # Shutdown alone retains ownership. Handoff requires a verified publication.
                        await supervisor.context.__aexit__(None,None,None)
                finally:
                    for k,v in previous.items():
                        if v is None:
                            os.environ.pop(k,None)
                        else:
                            os.environ[k]=v

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.supervisor = supervisor

    @app.middleware('http')
    async def local(request, call_next):
        origin = request.headers.get('origin')
        if (request.url.hostname not in ('127.0.0.1','localhost') or
                request.headers.get('sec-fetch-site')=='cross-site' or
                (origin and origin != str(request.base_url).rstrip('/'))):
            return JSONResponse({'detail':'Local access only.'},403)
        if request.method=='POST' and request.url.path.rstrip('/')=='/api/research-sessions':
            try:
                mandate = (await request.json())['mandate']
                development = mandate.get('development_only') is True or mandate.get('version','').startswith('research-')
            except (AttributeError,KeyError,TypeError,ValueError):
                development = False
            if not development:
                return JSONResponse({'detail':'Use a development-only market study or research calibration.'},409)
        result = await call_next(request)
        result.headers['Cache-Control']='no-store'
        result.headers['X-Frame-Options']='DENY'
        return result

    @app.get('/')
    async def portal():
        if not supervisor.live:
            return RedirectResponse('/storage')
        route = next(r for r in supervisor.live.routes if getattr(r,'path',None)=='/')
        html = route.endpoint().body.decode()
        link = '<a class="button secondary" href="/storage">Research storage</a>'
        return HTMLResponse(html.replace('<div id="fixed-sessions"',link+'<div id="fixed-sessions"',1)
            .replace('</body>',"""<script>
            setInterval(async()=>{try{const r=await fetch('/storage/status');
            if(r.ok && !(await r.json()).active) location.replace('/storage')}catch{}},4000)
            </script></body>""",1))

    @app.get('/storage')
    async def storage():
        return HTMLResponse(Path(__file__).with_name('dashboard.html').read_text(encoding='utf8'))

    @app.get('/storage/status')
    async def status():
        return supervisor.status()

    @app.post('/storage/{action}',status_code=202)
    async def command(action: str, request: Request, generation: int=0):
        if request.headers.get('X-AQ-Storage')!='1' or action not in (
                'check','start','backup','release','recover','retry'):
            raise HTTPException(403,'Unsupported command.')
        if supervisor.working or supervisor.commands.full():
            raise HTTPException(409,'An operation is already in progress.')
        supervisor.commands.put_nowait((action,generation))
        return {'accepted':True}

    app.mount('/',supervisor.proxy)
    return app
