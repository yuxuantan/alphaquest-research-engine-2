"""Interactive desktop consent. Never print tokens or accept account passwords."""
import argparse
from hashlib import sha256
from io import BytesIO
import secrets
import sys

from . import Blocked, check
from .cipher import seal, unseal
from .google import Credentials, Drive, installed, CEILING


def smoke(drive):
    about = drive.about()
    check(about['used']+1024**2<min(CEILING,about['limit']), 'Storage ceiling reached.')
    folder, key = drive.folder(), drive.generate()
    secret = secrets.token_bytes(32)
    plain = b'AQ synthetic connectivity check. No research records.'
    data = BytesIO()
    seal(secret,key.encode(),BytesIO(plain),data)
    raw = data.getvalue()
    drive.upload(key,folder,data,len(raw))
    meta = drive.metadata(key)
    check(meta and meta.get('sha256Checksum')==sha256(raw).hexdigest(), 'Drive checksum failed.')
    received, clear = BytesIO(), BytesIO()
    drive.download(key,received,len(raw))
    received.seek(0)
    unseal(secret,key.encode(),received,clear)
    check(clear.getvalue()==plain,'Synthetic round trip failed.')
    print('Verified synthetic encrypted upload, checksum, download and decryption.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--client',required=True,help='Path to desktop OAuth JSON outside Git')
    parser.add_argument('--test-upload',action='store_true')
    args = parser.parse_args()
    drive = Drive(Credentials())
    try:
        config, account = drive.connect(installed(args.client))
        print('Google account', account)
        check(input('Type CONNECT to confirm this dedicated account. ').strip()=='CONNECT','Cancelled.')
        drive.remember(config)
        print('Connected using the OS credential store.')
        if args.test_upload:
            smoke(drive)
    finally:
        drive.client.close()


if __name__ == '__main__':
    try:
        main()
    except Blocked as exc:
        sys.exit(str(exc))
    except Exception as exc:
        sys.exit('Connection stopped. '+type(exc).__name__+'. Check the desktop client, network and OS credential store.')
