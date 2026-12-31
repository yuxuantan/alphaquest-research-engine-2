"""Authenticated streaming envelopes for immutable Drive IDs."""
from . import Blocked, check, dependencies

with dependencies():
    from nacl import bindings as sodium
    from nacl.exceptions import CryptoError

BLOCK = 1024**2
HEADER = sodium.crypto_secretstream_xchacha20poly1305_HEADERBYTES
EXTRA = sodium.crypto_secretstream_xchacha20poly1305_ABYTES
FINAL = sodium.crypto_secretstream_xchacha20poly1305_TAG_FINAL


def seal(key, context, source, target):
    state = sodium.crypto_secretstream_xchacha20poly1305_state()
    target.write(sodium.crypto_secretstream_xchacha20poly1305_init_push(state,key))
    while True:
        chunk = source.read(BLOCK)
        tag = FINAL if len(chunk)<BLOCK else 0
        target.write(sodium.crypto_secretstream_xchacha20poly1305_push(state,chunk,context,tag))
        if tag==FINAL:
            return


def unseal(key, context, source, target):
    state = sodium.crypto_secretstream_xchacha20poly1305_state()
    try:
        head = source.read(HEADER)
        check(len(head)==HEADER,'Incomplete encrypted header.')
        sodium.crypto_secretstream_xchacha20poly1305_init_pull(state,head,key)
        while True:
            block = source.read(BLOCK+EXTRA)
            check(len(block)>=EXTRA,'Incomplete encrypted file.')
            raw,tag = sodium.crypto_secretstream_xchacha20poly1305_pull(state,block,context)
            target.write(raw)
            if tag==FINAL:
                check(len(raw)<BLOCK and not source.read(1),'Trailing encrypted content.')
                return
            check(tag==0 and len(raw)==BLOCK,'Invalid encrypted stream.')
    except CryptoError:
        raise Blocked('Wrong recovery key or damaged encrypted file.') from None
