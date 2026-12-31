"""Manage one private development workspace per local profile."""
import argparse
from getpass import getpass
from pathlib import Path
import sys

import uvicorn

from alphaquest.research_sessions import root_lease
from . import Blocked, check
from .google import Credentials, Drive
from .portal import managed
from .workspace import enroll, profile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile',type=Path,required=True,help='Local private profile outside Git')
    commands = parser.add_subparsers(dest='command',required=True)
    seed = commands.add_parser('initialize',help='Publish one reconciled, closed development workspace')
    seed.add_argument('--source',required=True,type=Path)
    seed.add_argument('--publish-development-only',action='store_true',required=True)
    commands.add_parser('pair',help='Join existing history. Never initialize a second master.')
    commands.add_parser('recovery-code',help='Show sensitive pairing code in an interactive local terminal')
    serve = commands.add_parser('serve')
    serve.add_argument('--port',default=8765,type=int)
    serve.add_argument('--allow-platform-handoff',action='store_true',
                       help='Allow only matching pure-Python Mac/Windows development inputs')
    args = parser.parse_args()
    home = args.profile.resolve()
    drive = Drive(Credentials())
    try:
        if args.command=='initialize':
            ws = enroll(home,drive,source=args.source)
            with root_lease(home):
                ws.initialize()
            print('Published and released. Save the recovery code securely before switching machines.')
        elif args.command=='pair':
            check(sys.stdin.isatty(),'Pair from a private interactive terminal.')
            enroll(home,drive,pairing=getpass('Enter private recovery code: ').strip())
            print('Pairing verified. Start the managed portal.')
        else:
            ws = profile(home,drive)
            if args.command=='recovery-code':
                check(sys.stdout.isatty(),'Use a private interactive terminal.')
                with root_lease(home):
                    print('Secret key material. Keep offline, never share in chat or store with the archive.')
                    print(ws.pairing())
            else:
                ws.allow_platform = args.allow_platform_handoff
                uvicorn.run(managed(ws),host='127.0.0.1',port=args.port,access_log=False,
                            proxy_headers=False,workers=1)
    finally:
        drive.client.close()


if __name__=='__main__':
    try:
        main()
    except Blocked as exc:
        sys.exit(str(exc))
    except Exception as exc:
        sys.exit('Drive operation stopped. '+type(exc).__name__+'. Check account, runtime and local workspace.')
