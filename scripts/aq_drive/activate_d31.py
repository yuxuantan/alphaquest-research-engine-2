"""AT58. One pinned Mac publication and passive VPS restore of the reviewed workspace."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

WORK = Path.home()/'Library/Application Support/AlphaQuest/D49'
if __name__=='__main__' and sys.argv[0].endswith('.pyz'):
    if sys.platform!='darwin' or not sys.flags.isolated:
        sys.exit('Use the isolated D49 Mac interpreter.')
    os.umask(0o077)
    for name in ('AQ_DRIVE_DEPS','ALPHAQUEST_CODEX_CLI','ALPHAQUEST_RESEARCH_SESSION_ROOT',
                 'ALPHAQUEST_QUALIFICATION_SEED_LIBRARY','ALPHAQUEST_DATA_DIR'):
        os.environ.pop(name,None)
    os.environ['ALPHAQUEST_PROP_BACKEND'] = 'python'
    os.chdir(WORK/'checkout')
    sys.path.insert(0,str(WORK/'checkout'))

from scripts import research_backup as snapshots
from scripts.aq_drive import Blocked, check, dependencies, reconcile
from scripts.aq_drive.chain import digest, encoded
from scripts.aq_drive.compatibility import working_copy
from scripts.aq_drive.google import Credentials, Drive
from scripts.aq_drive.workspace import enroll, profile, save
from scripts.research_inventory import checksum, inventory


def read(path):
    return json.loads(path.read_bytes())


def verified_review(drill):
    result = read(drill/'result.json')
    check(result['sender']=='win32' and result['receiver']=='darwin' and result['generations']==3
          and result['independent_restore'] and result['owner_refused'] and result['proof']==read(drill/'proof.json'),
          'Complete the physical rehearsal first.')
    receipt = read(drill/'history.json')
    decision = read(drill/'decision.json')
    check(receipt['version']==2 and (receipt['sources'],receipt['sessions'],receipt['reports'],
          receipt['access_events'])==(2,23,48,67), 'Different development history. Repeat review.')
    check(reconcile.review(reconcile.windows(drill.parent/'NQ-D31'),receipt)==decision,
          'Windows history changed. Keep both copies.')
    return dict(receipt=receipt,decision=decision,account=digest(read(drill/'sender'/'state.json')['account']))


def request(drive, review):
    check(digest(drive.about()['account'])==review['account'],'Use the rehearsal Drive account.')
    with dependencies():
        from nacl.public import PrivateKey
        key = PrivateKey.generate()
    ticket = dict(review,recipient=bytes(key.public_key).hex())
    drive.vault.save('recipient-'+digest(ticket),bytes(key).hex())
    return ticket


def prepare(drill, drive):
    check(not (drill.parent/'NQ-Drive').exists(),'Preserve the existing private profile.')
    review = verified_review(drill)
    bundle = drill/'activate_d31.pyz'
    if not bundle.exists():
        ticket = request(drive,review)
        with ZipFile(bundle,'x') as z:
            z.write(Path(__file__),'__main__.py')
            z.writestr('request.json',encoded(ticket))
    ticket = read_bundle(bundle)
    check(ticket==dict(review,recipient=ticket['recipient']),'Private pairing request differs.')
    recipient(drive,ticket)
    return checksum(bundle)


def read_bundle(bundle):
    with ZipFile(bundle) as z:
        if sys.platform=='win32':
            check(z.read('__main__.py')==Path(__file__).read_bytes(),'Activation code changed.')
        return json.loads(z.read('request.json'))


def first(ws):
    ws.refresh()
    tip = ws.chain.tip
    check(tip['owner'] is None and tip['head'] and tip['head']['generation']==1
          and not any(ws.state[k] for k in ('active','seed','pending','release')),
          'Expected a released first generation. Preserve the existing profiles.')
    return tip['head']


def publish(work, kit, drive, ticket):
    review = read(work/'d31-review.json')
    decision = ticket['decision']
    check(review['receipt']==ticket['receipt'] and read(kit/'decision.json')==decision,
          'The private receipt or decision differs.')
    stage, original = work/'staged', Path(review['library'])
    reconcile.recheck(original,stage,decision)
    check(digest(drive.about()['account'])==ticket['account'],'Use the rehearsal Drive account.')
    with dependencies():
        from nacl.public import PublicKey, SealedBox
        box = SealedBox(PublicKey(bytes.fromhex(ticket['recipient'])))
    home = work.parent/'NQ-Drive'
    pin = digest(ticket)
    if not home.exists():
        check(not (kit/'pairing.enc').exists(),'Preserve the existing response.')
        ws = enroll(home,drive,source=stage)
        ws.store(activation=pin)
    with snapshots.root_lease(home):
        ws = profile(home,drive)
        check(ws.state.get('activation')==pin and ws.state['seed'] in (str(stage.resolve()),None)
              and not ws.state['active'] and ws.state.get('generation',0)<=1,
              'Different private profile or newer work. Preserve it.')
        path = ws.local(1)
        if not path.exists():
            check(ws.state['seed'] and not ws.state['pending'],'Missing pending archive.')
            snapshots.backup(stage,ws.vault)
        with ZipFile(path) as z:
            manifest = json.loads(z.read('manifest.json'))
        check(reconcile.digest(manifest['inventory'])==decision['history']
              and reconcile.digest(manifest['contents'])==decision['staged'],
              'Snapshot differs from the reviewed copy.')
        reconcile.recheck(original,stage,decision)
        print('Verified the reviewed archive. Checking encrypted publication on Drive...',flush=True)
        if ws.state['pending'] or ws.state['release']:
            ws.resume()
        elif ws.state['seed']:
            ws.initialize()
        head = first(ws)
        check(head['sha256']==checksum(path),'Different published backup.')
        output = kit/'pairing.enc'
        if not ws.state.get('response'):
            response = box.encrypt(encoded(dict(request=pin,head=head,pairing=ws.pairing())))
            check(first(ws)==head,'Drive advanced. Preserve the existing profile.')
            ws.store(response=response.hex())
        # Retry with exactly the same ciphertext after a lost acknowledgement.
        data = bytes.fromhex(ws.state['response'])
        if not output.exists():
            with output.open('xb') as f:
                f.write(data)
        check(output.read_bytes()==data,'Preserve the different pairing response.')
        return checksum(output)


def recipient(drive,ticket):
    with dependencies():
        from nacl.public import PrivateKey, SealedBox
        key = PrivateKey(bytes.fromhex(drive.vault.read('recipient-'+digest(ticket))))
        check(bytes(key.public_key).hex()==ticket['recipient'],'Different Windows recipient.')
        return SealedBox(key)


def restore(home, drive, ticket, data):
    check(digest(drive.about()['account'])==ticket['account'],'Use the rehearsal Drive account.')
    result = json.loads(recipient(drive,ticket).decrypt(data))
    check(result['request']==digest(ticket),'Different pairing request.')
    if not home.exists():
        enroll(home,drive,pairing=result['pairing'])
    with snapshots.root_lease(home):
        ws = profile(home,drive)
        head = first(ws)
        check(head==result['head'] and ws.pairing()==result['pairing'],'Different Drive profile.')
        path = ws.fetch(head)
        with TemporaryDirectory(dir=home) as tmp:
            target = Path(tmp)/'restored'
            working_copy(path,head,target,allow_platform=True)
            inv = inventory(target)
            decision = ticket['decision']
            check(reconcile.digest(inv)==decision['history']
                  and reconcile.digest(snapshots.scan(target))==decision['staged'],
                  'Restored history or files differ from the review.')
        check(first(ws)==head,'Drive advanced during verification.')
        return dict(generation=1,sha256=head['sha256'],unclaimed=True,history=decision['history'],
                    sources=len(inv['sources']),sessions=len(inv['sessions']),reports=len(inv['reports']),
                    grids=len(inv['attempts']),access_events=inv['access_events'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    if sys.platform=='darwin':
        parser.add_argument('--publish-development-only',action='store_true',required=True)
    elif sys.platform=='win32':
        parser.add_argument('drill',type=Path)
        parser.add_argument('--restore',metavar='PAIRING_SHA256')
    else:
        sys.exit('Use the paired Windows and Mac machines.')
    args = parser.parse_args()
    drive = Drive(Credentials())
    try:
        if sys.platform=='darwin':
            bundle = Path(sys.argv[0]).resolve()
            print('Checking original and staged development history...',flush=True)
            pin = publish(WORK,bundle.parent,drive,read_bundle(bundle))
            print('Generation 1 released. Public pairing receipt SHA-256',pin)
        elif args.restore:
            drill = args.drill.resolve()
            ticket = read_bundle(drill/'activate_d31.pyz')
            check(ticket==dict(verified_review(drill),recipient=ticket['recipient']),'Review changed.')
            response = drill/'pairing.enc'
            check(response.stat().st_size<=16384,'Unexpected pairing file size.')
            data = response.read_bytes()
            check(sha256(data).hexdigest()==args.restore,'Response differs.')
            result = restore(drill.parent/'NQ-Drive',drive,ticket,data)
            save(drill/'private-restore.json',result)
            print('Verified generation 1. Workspace unclaimed.',result['sessions'],'sessions.')
        else:
            print('Activation kit SHA-256',prepare(args.drill.resolve(),drive))
    finally:
        drive.client.close()


if __name__=='__main__':
    try:
        main()
    except Blocked as exc:
        sys.exit(str(exc))
    except Exception as exc:
        sys.exit('Activation stopped. '+type(exc).__name__+'. Preserve both copies and the private profiles.')
