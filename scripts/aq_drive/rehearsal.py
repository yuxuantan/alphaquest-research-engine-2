"""AT58 disposable research handoff. Never accept a user dataset or a workspace to seed."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile

from fastapi.testclient import TestClient

from alphaquest.app import create_app
from alphaquest.research_sessions import root_lease
from scripts import research_backup as snapshots
from scripts.research_inventory import inventory
from . import Blocked, check
from .chain import Chain, digest, encoded
from .google import Credentials, Drive
from .workspace import enroll, profile, save

API = '/api/research-sessions'
NAME = 'SYNTHETIC multi-year development'


def proof(folder):
    inv = inventory(folder)
    check(len(inv['sessions'])==len(inv['sources'])==1 and inv['grids']==30
          and not inv['imported'] and not inv['handoff'], 'Unexpected rehearsal history.')
    sid, session = next(iter(inv['sessions'].items()))
    source = next(iter(inv['sources'].values()))
    report = json.loads((folder/'library'/'research_sessions'/sid/'report.json').read_bytes())
    verdict = report['session']['records']['assessment']['review']['verdict']
    check(session['status']=='complete' and source['bars']==11760 and verdict=='REJECT',
          'Unexpected synthetic result.')
    return dict(source=source, session=sid, verdict=verdict, report=session['checks']['report.json'],
                archive=session['checks']['analysis.zip'], grids=inv['grids'],
                inventory=inv['inventory_sha256'], access=inv['access_sha256'])


def generate(base):
    # Only the Windows producer needs the tracked test fixtures. The Mac receives saved results.
    sys.path.insert(0,str(snapshots.REPO/'tests'))
    try:
        from test_multi_year_research import source
        from test_research_program import prepare, program, start
    finally:
        sys.path.pop(0)
    seed = base/'synthetic'
    root = seed/'library'
    root.mkdir(parents=True,exist_ok=False)
    names = ('ALPHAQUEST_RESEARCH_SESSION_ROOT','ALPHAQUEST_DATA_DIR')
    previous = {name:os.environ.get(name) for name in names}
    try:
        for name in names:
            os.environ[name] = str(root.resolve())
        with TestClient(create_app(root/'datasets.sqlite3')) as client:
            data = source(client)
            check(data['name']==NAME and data['row_count']==11760,'Expected the generated flat control.')
            plan = program(data,discovery='qualified',first_month='2023-07',training_end_month='2023-10',
                           last_month='2023-12',controls='matched',null_runs=19)
            sid = start(client,prepare(client,plan))['id']
            for _ in range(600):
                if client.get(API+'/'+sid+'/report').status_code==200:
                    break
                time.sleep(.1)
            else:
                raise Blocked('Synthetic report did not settle.')
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name,None)
            else:
                os.environ[name] = value
    evidence = proof(seed)
    check(evidence['session']==sid,'Unexpected synthetic session.')
    return evidence


def prepare_drive(base, drive):
    base.mkdir(mode=0o700,parents=True,exist_ok=False)
    receipt = generate(base)
    save(base/'proof.json',receipt)
    ws = enroll(base/'sender',drive,source=base/'synthetic')
    with root_lease(ws.home):
        ws.initialize()
        check(ws.chain.tip['head']['portable'], 'Use the reference Python runtime.')
        check(ws.chain.tip['owner'] is None,'Initial release incomplete.')
    return receipt


def invitation(base,drive):
    ws = profile(base/'sender',drive)
    evidence = json.loads((base/'proof.json').read_bytes())
    with root_lease(ws.home):
        ws.refresh()
        head = ws.chain.tip['head']
        check(head['generation']==1 and ws.chain.tip['owner'] is None and
              proof(base/'synthetic')==evidence, 'Use the original rehearsal profile before handoff.')
        return dict(version='aq-rehearsal-1', pairing=ws.pairing(), first=head['sha256'], proof=evidence)


def inspect_portal(folder, expected):
    check(proof(folder)==expected,'Research history differs before reopen.')
    with TestClient(create_app(folder/'library'/'datasets.sqlite3')) as c:
        datasets = c.get('/api/datasets').json()
        check(len(datasets)==1 and datasets[0]['name']==NAME,'This is not the generated rehearsal.')
        url = API+'/'+expected['session']
        for kind, name in [('zip','archive'),('json','report')]:
            response = c.get(url+'/downloads/'+kind)
            check(response.status_code==200 and sha256(response.content).hexdigest()==expected[name],
                  'Reopened report or ZIP differs.')
    check(proof(folder)==expected,'Reopening the result changed its history.')


def refusal(chain):
    peer = Chain(chain.drive,chain.root,chain.folder,chain.account,chain.key,'independent-reader')
    peer.refresh()
    check(peer.tip['owner']==chain.device and peer.tip==chain.tip,'Owner not visible to a clean reader.')
    # Never create a competing record if the original claim was not observed.
    try:
        peer.append('claim')
    except Blocked as exc:
        check(str(exc)=='Another machine owns the workspace.','Unexpected ownership error.')
    else:
        raise Blocked('Competing owner was accepted.')


def return_trip(home, drive, ticket, source_platform='win32'):
    started = time.monotonic()
    check(ticket['version']=='aq-rehearsal-1','Unknown rehearsal.')
    ws = profile(home,drive) if home.exists() else enroll(home,drive,pairing=ticket['pairing'])
    ws.allow_platform = True
    with root_lease(home):
        ws.refresh()
        head = ws.chain.tip['head']
        check(ws.chain.records[1]['head']['sha256']==ticket['first'],'Wrong rehearsal profile.')
        if ws.state['pending'] or ws.state['release']:
            ws.resume()
        elif head['generation']==1:
            with ZipFile(ws.fetch(head)) as z:
                check(json.loads(z.read('manifest.json'))['runtime']['platform']==source_platform,
                      'Expected a Windows producer.')
            folder = ws.activate()
            inspect_portal(folder,ticket['proof'])
            refusal(ws.chain)
            note = folder/'notes'/'return.json'
            note.parent.mkdir(exist_ok=True)
            receipt = dict(platform=sys.platform, first=ticket['first'], proof=digest(ticket['proof']),
                           owner_refused=True)
            if note.exists():
                check(json.loads(note.read_bytes())==receipt,'Rehearsal receipt changed.')
            else:
                save(note,receipt)
            ws.publish(True)
        check(ws.chain.tip['head']['generation']==2 and ws.chain.tip['owner'] is None,
              'Return generation unavailable.')
        recovered = ws.home/ws.recover(2)
        check(proof(recovered)==ticket['proof'],'Downloaded recovery differs.')
        return dict(generation=2, platform=sys.platform, recovered=True,
                    sha256=ws.chain.tip['head']['sha256'],proof=digest(ticket['proof']),
                    seconds=round(time.monotonic()-started,2))


def finish(base,drive,receipt,expected_platform='darwin'):
    started = time.monotonic()
    ws = profile(base/'sender',drive)
    ws.allow_platform = True
    expected = json.loads((base/'proof.json').read_bytes())
    with root_lease(ws.home):
        ws.refresh()
        head = ws.chain.tip['head']
        check(head['generation'] in (2,3),'Waiting for the Mac return generation.')
        published = [r for r in ws.chain.records if r['action']=='publish']
        first, second = published[:2]
        check(receipt.get('recovered') is True and receipt.get('platform')==expected_platform
              and receipt.get('sha256')==second['head']['sha256'] and receipt.get('generation')==2
              and receipt.get('proof')==digest(expected),'Missing or different receiver restore receipt.')
        check(first['device']==ws.chain.device and second['device']!=ws.chain.device,
              'Expected a separate receiving device.')
        pin = first['head']['sha256']
        path = ws.fetch(second['head'])
        with ZipFile(path) as z:
            runtime = json.loads(z.read('manifest.json'))['runtime']
            note = json.loads(z.read('notes/return.json'))
        check(runtime['platform']==expected_platform and note==dict(platform=expected_platform,
              first=pin, proof=digest(expected),owner_refused=True), 'Unverified platform or return receipt.')
        if ws.state['pending'] or ws.state['release']:
            ws.resume()
        elif head['generation']==2:
            folder = ws.activate()
            inspect_portal(folder,expected)
            ws.publish(True)
        check(ws.chain.tip['head']['generation']==3 and ws.chain.tip['owner'] is None,
              'Windows return publication incomplete.')
        with TemporaryDirectory(dir=base) as temp:
            # Only the pairing code, OS sign-in and remote objects are available to this reader.
            fresh = enroll(Path(temp)/'reader', drive, pairing=ws.pairing())
            copy = fresh.home/fresh.recover(3)
            check(proof(copy)==expected,'Independent recovery failed.')
        result = dict(proof=expected, sender=sys.platform, receiver=expected_platform, generations=3,
                      owner_refused=True, independent_restore=True, seconds=round(time.monotonic()-started,2))
        save(base/'result.json',result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','invite','receive','finish'])
    parser.add_argument('directory',type=Path)
    parser.add_argument('--ticket',type=Path)
    parser.add_argument('--receipt',type=Path)
    args = parser.parse_args()
    base = args.directory.resolve()
    check(os.getenv('ALPHAQUEST_PROP_BACKEND')=='python','Set ALPHAQUEST_PROP_BACKEND to python.')
    check(not base.is_relative_to(snapshots.REPO),'Use private storage outside the repository.')
    check(sys.platform==('darwin' if args.action=='receive' else 'win32'),'Wrong machine for this step.')
    if args.action in ('receive','finish'):
        check(args.receipt is not None,'Specify the Mac restore receipt path.')
    if args.action in ('invite','receive'):
        check(args.ticket is not None,'Specify a private synthetic ticket path.')
    drive = Drive(Credentials())
    try:
        if args.action=='prepare':
            print(json.dumps(prepare_drive(base,drive)))
        elif args.action=='invite':
            data = invitation(base,drive)
            with args.ticket.open('xb') as stream:
                stream.write(encoded(data))
            print('Synthetic invitation created. Keep it private.')
        elif args.action=='receive':
            result = return_trip(base,drive,json.loads(args.ticket.read_bytes()))
            if args.receipt.exists():
                old = json.loads(args.receipt.read_bytes())
                check(old.get('sha256')==result['sha256'],'An unrelated receipt exists.')
            else:
                with args.receipt.open('xb') as stream:
                    stream.write(encoded(result))
            print('Synthetic Mac return published, released and independently downloaded.')
        else:
            print(json.dumps(finish(base,drive,json.loads(args.receipt.read_bytes()))))
    finally:
        drive.client.close()


if __name__=='__main__':
    try:
        main()
    except Blocked as exc:
        sys.exit(str(exc))
    except Exception as exc:
        sys.exit('Rehearsal stopped. '+type(exc).__name__+'. Preserve the profile for review.')
