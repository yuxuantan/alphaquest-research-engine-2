"""Durable local intent for a managed workspace, independent of any browser."""
import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from scripts import research_backup as snapshots
from scripts.research_backup import REPO
from scripts.research_inventory import checksum, inventory
from . import check
from .chain import Chain, digest, encoded
from .compatibility import portable_source, working_copy


def utc():
    return datetime.now(timezone.utc).isoformat()


def save(path, value):
    temp = path.with_suffix('.new')
    with temp.open('wb') as f:
        f.write(encoded(value))
        f.flush()
        os.fsync(f.fileno())
    temp.replace(path)


def profile(home, drive):
    data = json.loads((home/'state.json').read_bytes())
    secret = json.loads(drive.vault.read('drive-'+data['device']))
    check(secret['device']==data['device'],'Device enrollment differs. Use a fresh pairing directory.')
    chain = Chain(drive,data['root'],data['folder'],data['account'],
                  bytes.fromhex(secret['key']),data['device'])
    return Workspace(home,chain,data)


def enroll(home, drive, *, source=None, pairing=None):
    check(not home.exists(),'Choose a new private profile directory.')
    check((source is None)!=(pairing is None),'Choose a seed or pairing.')
    check(not home.resolve().is_relative_to(REPO),'Keep the profile outside Git.')
    account = drive.about()['account']
    if source is not None:
        check(not home.resolve().is_relative_to(source.resolve()),'Keep the profile separate from the seed.')
        snapshots.scan(source,hashes=False)
        with snapshots.root_lease(source/'library'), snapshots.closed_databases(source/'library'):
            inventory(source)
        root,folder,key = drive.generate(),drive.folder(),secrets.token_bytes(32)
        anchor = None
    else:
        pair = json.loads(base64.urlsafe_b64decode(pairing))
        check(pair['account']==account, 'Pair using the same dedicated account.')
        root,folder,key,anchor = pair['root'],pair['folder'],bytes.fromhex(pair['key']),pair['anchor']
        check(anchor and len(key)==32, 'Invalid pairing.')
    device = secrets.token_hex(16)
    chain = Chain(drive,root,folder,account,key,device)
    if pairing:
        chain.refresh()
        check(chain.tip['head'] and any(digest(r)==anchor for r in chain.records),'Pairing history unavailable.')
    home.mkdir(parents=True,mode=0o700)
    (home/'vault').mkdir()
    (home/'.research-session-owner').touch()
    drive.vault.save('drive-'+device,json.dumps(dict(device=device,key=key.hex())))
    data = dict(root=root,folder=folder,account=account,device=device,anchor=anchor,
                seed=str(source.resolve()) if source else None,active=None,pending=None,release=False)
    save(home/'state.json',data)
    return Workspace(home,chain,data)


class Workspace:
    def __init__(self, home, chain, state):
        self.home, self.chain, self.state = home, chain, state
        self.vault = home/'vault'
        self.allow_platform = False

    def store(self, **changes):
        state = dict(self.state, **changes)
        save(self.home/'state.json',state)
        self.state = state

    def pairing(self):
        self.refresh()
        check(self.chain.tip['head'], 'Publish a verified backup before pairing.')
        return base64.urlsafe_b64encode(encoded(dict(root=self.chain.root,folder=self.chain.folder,
            account=self.chain.account,key=self.chain.key.hex(),anchor=digest(self.chain.tip)))).decode()

    def refresh(self):
        self.chain.refresh()
        anchor = self.state['anchor']
        check(not anchor or any(digest(r)==anchor for r in self.chain.records),
              'Drive is missing previously accepted history. Do not start a new branch.')
        if self.chain.records and anchor!=digest(self.chain.tip):
            self.store(anchor=digest(self.chain.tip))

    def local(self, number):
        return self.vault/f'{number:08d}'/'workspace.zip'

    def fetch(self, head):
        path = self.local(head['generation'])
        if path.exists():
            self.chain.verify(head)
        else:
            with TemporaryDirectory(dir=self.vault) as tmp:
                stage = Path(tmp)/'snapshot'
                stage.mkdir()
                self.chain.download(head,stage/'workspace.zip')
                (stage/'SHA256SUMS.txt').write_text(head['sha256']+'  workspace.zip\n',encoding='ascii')
                stage.rename(path.parent)
        check(checksum(path)==head['sha256'],'Local generation conflicts with Drive. Preserve both copies.')
        return path

    def begin(self, expected=None):
        self.refresh()
        tip = self.chain.tip
        check(expected is None or tip['head']==expected,'A newer generation arrived. Reload the workspace.')
        if tip['owner'] is None:
            self.chain.append('claim')
        check(self.chain.tip['owner']==self.chain.device,'Workspace is owned by the other machine.')
        self.store(anchor=digest(self.chain.tip))

    def initialize(self):
        check(self.state['seed'] and not self.chain.tip['head'],'Seed already published.')
        self.begin()
        self.publish(release=True)

    def activate(self):
        self.refresh()
        check(not self.state['pending'] and not self.state['release'] and not self.state['seed'],
              'Finish the pending publication before starting research.')
        tip = self.chain.tip
        head = tip['head']
        check(head,'No published workspace yet.')
        check(tip['owner'] in (None,self.chain.device),'The other machine still owns this workspace.')
        if self.state['active']:
            check(tip['owner']==self.chain.device and self.state['base']==head['sha256'],
                  'Unpublished local work conflicts with Drive. Preserve the local workspace.')
            target = self.home/self.state['active']
            snapshots.scan(target,hashes=False)
            with snapshots.root_lease(target/'library'), snapshots.closed_databases(target/'library'):
                inventory(target)
            with ZipFile(self.fetch(head)) as z:
                expected = json.loads(z.read('manifest.json'))['runtime']
            current = snapshots.runtime()
            check(current['engine']==self.state['local_engine'] and
                  all(current[k]==expected[k] for k in ('lock','python')),
                  'Runtime changed while this machine held ownership.')
            return target
        path = self.fetch(head)
        target = self.home/('w-'+secrets.token_hex(4))
        with TemporaryDirectory(dir=self.home) as temp:
            stage = Path(temp)/'verified'
            engine = working_copy(path,head,stage,allow_platform=self.allow_platform)
            with ZipFile(path) as z:
                count = len(json.loads(z.read('manifest.json'))['inventory']['sessions'])
            self.begin(expected=head)
            stage.rename(target)
        self.store(active=target.name,base=head['sha256'],generation=head['generation'],
                   local_engine=engine,opened_count=count,verified=utc())
        return target

    def publish(self, release):
        check(self.state['active'] or self.state['seed'],'No local ownership. Keep the local copy.')
        if not self.state['pending']:
            # Durable intent and a verified local generation precede network operations.
            self.store(pending=dict(generation=self.state.get('generation',0)+1,
                                    parent=self.state.get('base')),release=release)
        self.resume()

    def resume(self):
        pending = self.state['pending']
        if pending:
            source = Path(self.state['seed']) if self.state['seed'] else self.home/self.state['active']
            path = self.local(pending['generation'])
            if not path.exists():
                check('sha256' not in pending,'Pending local backup is missing.')
                snapshots.backup(source,self.vault,pending['parent'])
            pin = checksum(path)
            check(pending.get('sha256',pin)==pin,'Pending local backup changed.')
            result = snapshots.inspect_archive(path,pin)
            check(result['generation']==pending['generation'] and result['parent']==pending['parent'],
                  'Local backup has a different parent.')
            if 'sha256' not in pending:
                pending = dict(pending,sha256=pin,created=result['created'],portable=portable_source(path))
                self.store(pending=pending)
            self.refresh()
            check(self.chain.tip['owner']==self.chain.device,'Unpublished work belongs to a stale writer.')
            if 'file' not in pending:
                pending = dict(pending,file=self.chain.drive.generate())
                self.store(pending=pending)
            head = self.chain.tip['head']
            if not head or head['sha256']!=pin:
                check((head['sha256'] if head else None)==pending['parent'],'Cloud history advanced unexpectedly.')
                self.chain.publish(path,pending)
            else:
                check(head['file']==pending['file'],'Unexpected file ID for the pending generation.')
                self.chain.verify(head)
            self.store(anchor=digest(self.chain.tip),base=pin,generation=pending['generation'],
                       pending=None,seed=None,verified=utc(),opened_count=result['sessions'])
        if self.state['release']:
            self.refresh()
            # A lost response can outlive a complete handoff on another machine.
            released = any(r['action']=='release' and r['device']==self.chain.device
                           and r['head']['sha256']==self.state['base'] for r in self.chain.records)
            if not released:
                head = self.chain.tip['head']
                check(head and head['sha256']==self.state['base'] and self.chain.tip['owner']==self.chain.device,
                      'Cannot release an unverified generation.')
                self.chain.verify(head)
                self.chain.append('release')
            self.store(anchor=digest(self.chain.tip),active=None,release=False)

    def recover(self, generation):
        self.refresh()
        selected = next((r['head'] for r in self.chain.records if r['action']=='publish'
                         and r['head']['generation']==generation),None)
        check(selected,'No such published generation.')
        # A recovery copy is for inspection only. Never promote it or replace the current head.
        target = self.home/('recovery-'+str(generation)+'-'+secrets.token_hex(4))
        with TemporaryDirectory(dir=self.home) as tmp:
            path = Path(tmp)/'workspace.zip'
            self.chain.download(selected,path)
            snapshots.inspect_archive(path,selected['sha256'],target)
        return target.name
