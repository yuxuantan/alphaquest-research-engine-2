"""Desktop Google OAuth and bounded file operations. Never pass a bearer token to another host."""
from base64 import urlsafe_b64encode
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from pathlib import Path
import re
import secrets
import sys
import time
from urllib.parse import parse_qs, urlencode, urlsplit
import webbrowser

import httpx

from . import Blocked, check, dependencies

SCOPE = 'https://www.googleapis.com/auth/drive.file'
TOKEN = 'https://oauth2.googleapis.com/token'
DRIVE = 'https://www.googleapis.com/drive/v3'
UPLOAD = 'https://www.googleapis.com/upload/drive/v3/files'
CHUNK = 8 * 1024**2
CEILING = 12_000_000_000
SERVICE = 'AlphaQuest private Drive v1'


class Credentials:
    def __init__(self):
        with dependencies():
            if sys.platform == 'win32':
                from keyring.backends.Windows import WinVaultKeyring
                self.store = WinVaultKeyring()
            elif sys.platform == 'darwin':
                from keyring.backends.macOS import Keyring
                self.store = Keyring()
            else:
                raise Blocked('Use Windows Credential Manager or the macOS Keychain.')

    def read(self, name):
        value = self.store.get_password(SERVICE if name=='oauth' else SERVICE+' '+name, name)
        check(value, 'Missing OS credential. Connect the dedicated account or pair this workspace.')
        return value

    def save(self, name, value):
        self.store.set_password(SERVICE if name=='oauth' else SERVICE+' '+name, name, value)
        check(self.read(name) == value, 'Credential storage failed.')


def installed(path):
    config = json.loads(Path(path).read_bytes())['installed']
    check(config['token_uri'] == TOKEN and config['client_id'].endswith('.apps.googleusercontent.com')
          and 'http://localhost' in config['redirect_uris'], 'Select a desktop Google OAuth client.')
    return {name: config[name] for name in ('client_id','client_secret')}


def authorization(config, *, launch=webbrowser.open, timeout=300):
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    result = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_GET(self):
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            if (url.path != '/' or self.headers.get('Host') != host
                    or query.get('state') != [state] or result):
                self.send_error(400)
                return
            result['code'] = query.get('code', [''])[0]
            self.send_response(200)
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Type','text/plain')
            self.end_headers()
            self.wfile.write(b'Return to AlphaQuest to check connection status. You can close this tab.')

    with ThreadingHTTPServer(('127.0.0.1',0), Callback) as listener:
        host = f'127.0.0.1:{listener.server_port}'
        uri = 'http://'+host+'/'
        params = dict(client_id=config['client_id'],redirect_uri=uri,response_type='code',
                      scope=SCOPE,access_type='offline',prompt='select_account consent',state=state,
                      code_challenge=challenge,code_challenge_method='S256')
        check(launch('https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(params)),
              'Open the connection command in an interactive desktop session.')
        listener.timeout = 1
        deadline = time.monotonic()+timeout
        while not result and time.monotonic()<deadline:
            listener.handle_request()
    check(result.get('code'), 'Google authorization cancelled or timed out.')
    return dict(config, code=result['code'], redirect_uri=uri, code_verifier=verifier,
                grant_type='authorization_code')


def identifier(value):
    check(re.fullmatch('[a-zA-Z0-9_-]{5,180}',value), 'Invalid Drive ID.')
    return value


class Drive:
    def __init__(self, vault, *, client=None):
        self.vault = vault
        for name in ('httpx','httpcore'):
            logging.getLogger(name).setLevel(logging.WARNING)
        self.client = client or httpx.Client(trust_env=False,timeout=60,follow_redirects=False)
        self.bearer, self.expiry = '', 0
        self.account = None

    def token(self, data):
        response = self.client.post(TOKEN,data=data)
        check(response.status_code==200, 'Authorization expired. Reconnect the dedicated Google account.')
        value = response.json()
        check(value.get('scope', SCOPE).split()==[SCOPE], 'Unexpected OAuth scope. Use only drive.file.')
        self.bearer = value['access_token']
        self.expiry = time.monotonic()+int(value['expires_in'])-120
        return value

    def connect(self, config, *, launch=webbrowser.open):
        value = self.token(authorization(config, launch=launch))
        check(value.get('refresh_token'), 'No refresh token. Reconnect Google Drive.')
        about = self.about(verify=False)
        return dict(config, refresh_token=value['refresh_token'], account=about['account']), about['email']

    def remember(self, config):
        self.vault.save('oauth', json.dumps(config))
        self.account = config['account']

    def headers(self):
        if time.monotonic() >= self.expiry:
            config = json.loads(self.vault.read('oauth'))
            self.account = config.pop('account')
            value = self.token(dict(config,grant_type='refresh_token'))
            if value.get('refresh_token'):
                self.remember(dict(config,refresh_token=value['refresh_token'],account=self.account))
        return {'Authorization':'Bearer '+self.bearer}

    def request(self, method, url, **kw):
        headers = dict(self.headers(), **kw.pop('headers',{}))
        response = self.client.request(method,url,headers=headers,**kw)
        if response.status_code == 401:
            self.expiry = 0
        return response

    def about(self, *, verify=True):
        r = self.request('GET',DRIVE+'/about',params={'fields':'user(permissionId,emailAddress),storageQuota(limit,usage)'})
        check(r.status_code==200,'Cannot read Drive quota. Check authorization and the Drive API.')
        body = r.json()
        account = body['user']['permissionId']
        check(not verify or account==self.account,'Wrong Google account.')
        q = body['storageQuota']
        return dict(account=account,email=body['user']['emailAddress'],used=int(q['usage']),
                    limit=int(q.get('limit',15_000_000_000)))

    def generate(self):
        r = self.request('GET',DRIVE+'/files/generateIds',params={'count':1,'space':'drive'})
        check(r.status_code==200,'Drive could not reserve an upload ID.')
        return identifier(r.json()['ids'][0])

    def metadata(self, key):
        r = self.request('GET', DRIVE+'/files/'+identifier(key),
                         params={'fields':'id,trashed,sha256Checksum,size,parents'})
        if r.status_code==404:
            return None
        check(r.status_code==200 and not r.json()['trashed'], 'Drive file unavailable or trashed.')
        return r.json()

    def folder(self):
        key = self.generate()
        r = self.request('POST',DRIVE+'/files',json=dict(id=key,name='AlphaQuest encrypted workspace',
                         mimeType='application/vnd.google-apps.folder'))
        check(r.status_code==200 and r.json()['id']==key,'Drive folder creation failed.')
        return key

    def download(self, key, dst, size):
        url = DRIVE+'/files/'+identifier(key)
        with self.client.stream('GET',url,params={'alt':'media'},headers=self.headers()) as response:
            check(response.status_code==200,'Drive download unavailable.')
            received = 0
            for block in response.iter_bytes(1024**2):
                received += len(block)
                check(received <= size,'Drive download exceeds recorded size.')
                dst.write(block)
            check(received==size,'Incomplete Drive download.')

    def upload(self, key, folder, stream, size):
        # Create only. A conflict is reconciled by reading the occupied ID.
        meta = dict(id=identifier(key),parents=[identifier(folder)],name='AQ-'+key+'.enc')
        r = self.request('POST',UPLOAD,params={'uploadType':'resumable'},json=meta,
                         headers={'X-Upload-Content-Length':str(size),
                                  'X-Upload-Content-Type':'application/octet-stream'})
        if r.status_code==409:
            return
        check(r.status_code==200,'Cannot start Drive upload.')
        url = r.headers['Location']
        parts = urlsplit(url)
        check(parts.scheme=='https' and parts.netloc=='www.googleapis.com'
              and parts.path=='/upload/drive/v3/files', 'Unexpected upload destination.')
        offset = failures = 0
        probe = False
        while offset<size:
            stream.seek(offset)
            data = b'' if probe else stream.read(min(CHUNK,size-offset))
            check(probe or data,'Missing local upload bytes.')
            span = '*' if probe else f'{offset}-{offset+len(data)-1}'
            headers = {'Content-Range':f'bytes {span}/{size}','Content-Type':'application/octet-stream'}
            try:
                r = self.request('PUT',url,headers=headers,content=data)
            except httpx.TransportError:
                r = None
            if r is not None and r.status_code in (200,201,409):
                return
            if r is not None and r.status_code==308:
                match = re.fullmatch('bytes=0-([0-9]+)',r.headers.get('Range',''))
                new = int(match[1])+1 if match else 0
                check(0<=new<size, 'Invalid resumable upload offset.')
                failures = 0 if new>offset else failures+1
                offset,probe = new,False
            else:
                check(r is None or r.status_code>=500,'Drive rejected the upload. Check quota and access.')
                failures += 1
                probe = True
                time.sleep(min(2**failures,8))
            check(failures<=3,'Drive upload interrupted. The local snapshot is safe.')
