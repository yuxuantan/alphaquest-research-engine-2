"""Each preallocated Drive file ID has one winner. No blind update or lease expiry."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.research_inventory import checksum
from .cipher import seal, unseal
from .google import CEILING, identifier
from . import check


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(',',':')).encode()


def digest(value):
    return sha256(encoded(value)).hexdigest()


class Chain:
    def __init__(self, drive, root, folder, account, key, device):
        self.drive, self.account, self.key = drive, account, key
        self.root, self.folder, self.device = identifier(root),identifier(folder),device
        self.quota = {}
        self.records = []

    @property
    def tip(self):
        return self.records[-1] if self.records else dict(seq=0, next=self.root, head=None, owner=None)

    def space(self, size=0):
        about = self.drive.about()
        check(about['account']==self.account, 'Wrong Drive account. Reconnect the original dedicated account.')
        limit = min(about['limit'],CEILING)
        self.quota = dict(used=about['used'], limit=limit, total=about['limit'])
        if size:
            check(about['used']+size+65536<=limit, 'Storage limit reached. Backup retained locally.')

    def context(self, key, kind):
        return encoded(['aq-drive-v1', self.root, self.folder, self.account, key, kind])

    def read(self, slot):
        meta = self.drive.metadata(slot)
        if meta is None:
            return None
        size = int(meta['size'])
        check(0<size<=16384 and meta['parents']==[self.folder], 'Invalid ownership record.')
        data,clear = BytesIO(),BytesIO()
        self.drive.download(slot,data,size)
        check(sha256(data.getvalue()).hexdigest()==meta.get('sha256Checksum'), 'Ownership checksum failed.')
        data.seek(0)
        unseal(self.key,self.context(slot,'record'),data,clear)
        return json.loads(clear.getvalue())

    def apply(self, record):
        old = self.tip
        check(record['seq']==old['seq']+1 and record['prev']==digest(old)
              and record['next']!=old['next'], 'Ownership history conflict.')
        identifier(record['next'])
        head,owner = old['head'],old['owner']
        if record['action']=='claim':
            check(not owner,'A different machine owns this workspace.')
            owner = record['device']
        else:
            check(owner and record['device']==owner,'Stale device cannot publish.')
            if record['action']=='publish':
                new = record['head']
                check(new['generation']==(head['generation'] if head else 0)+1
                      and new['parent']==(head['sha256'] if head else None), 'Generation conflict.')
                identifier(new['file'])
                head = new
            else:
                check(record['action']=='release' and head, 'Invalid release.')
                owner = None
        check(record['head']==head and record['owner']==owner,'Invalid ownership transition.')
        self.records.append(record)

    def refresh(self):
        self.space()
        if self.records:
            last = self.records[-2]['next'] if len(self.records)>1 else self.root
            check(self.read(last)==self.tip, 'Drive history changed. Preserve both copies.')
        while True:
            slot = self.tip['next']
            record = self.read(slot)
            if record is None:
                return
            self.apply(record)

    def append(self, action, head=None):
        before = self.tip
        self.refresh()
        check(self.tip==before, 'Ownership changed. Refresh this workspace.')
        if action=='claim':
            check(before['owner'] is None,'Another machine owns the workspace.')
        else:
            check(before['owner']==self.device, 'This machine has no write authority.')
        record = dict(seq=before['seq']+1,prev=digest(before),action=action,device=self.device,
                      next=self.drive.generate(),owner=None if action=='release' else self.device,
                      head=head if action=='publish' else before['head'])
        key = before['next']
        data = BytesIO()
        seal(self.key,self.context(key,'record'),BytesIO(encoded(record)),data)
        size = data.tell()
        self.space(size)
        data.seek(0)
        self.drive.upload(key,self.folder,data,size)
        winner = self.read(key)
        check(winner==record,'Claim or publication lost. Reload before continuing.')
        self.apply(record)

    def publish(self, path, pending):
        key = pending['file']
        existing = self.drive.metadata(key)
        with TemporaryDirectory(dir=path.parent) as tmp:
            ciphertext = Path(tmp)/'upload.enc'
            if existing is None:
                with path.open('rb') as source, ciphertext.open('xb') as target:
                    seal(self.key,self.context(key,'archive'),source,target)
                size = ciphertext.stat().st_size
                self.space(size)
                with ciphertext.open('rb') as stream:
                    self.drive.upload(key,self.folder,stream,size)
                meta = self.drive.metadata(key)
                check(meta and meta.get('sha256Checksum')==checksum(ciphertext) and int(meta['size'])==size
                      and meta['parents']==[self.folder], 'Uploaded ciphertext did not verify.')
            else:
                # A previous PUT may have completed even if we lost the response.
                meta = existing
                expected = dict(pending,encrypted=meta['sha256Checksum'],size=int(meta['size']))
                self.download(expected,Path(tmp)/'check.zip')
            published = dict(pending,encrypted=meta['sha256Checksum'],size=int(meta['size']))
        self.append('publish',published)

    def verify(self, head):
        key = identifier(head['file'])
        meta = self.drive.metadata(key)
        check(meta and meta['parents']==[self.folder] and meta.get('sha256Checksum')==head['encrypted']
              and int(meta['size'])==head['size'] and 0<head['size']<=CEILING,
              'Missing or changed encrypted backup.')

    def download(self, head, destination):
        self.verify(head)
        with TemporaryDirectory(dir=destination.parent) as tmp:
            path = Path(tmp)/'download.enc'
            with path.open('xb') as target:
                self.drive.download(head['file'],target,head['size'])
            check(checksum(path)==head['encrypted'],'Downloaded ciphertext failed verification.')
            with path.open('rb') as stream, destination.open('xb') as target:
                unseal(self.key,self.context(head['file'],'archive'),stream,target)
            check(checksum(destination)==head['sha256'],'Downloaded backup failed verification.')
