"""One fixed HTTPS request. Launched only by the approved planner adapter."""
import http.client
import json
import os
from pathlib import Path
import sys


def main():
    path = Path(os.environ['ALPHAQUEST_PLANNER_APPROVAL'])
    key = path.with_suffix('.key').read_text(encoding='ascii').strip()
    if not key or not key.isprintable():
        raise ValueError('Credential unavailable.')
    payload = sys.stdin.buffer.read(8193)
    if len(payload)>8192:
        raise ValueError('Request too large.')
    conn = http.client.HTTPSConnection('api.openai.com', timeout=30)
    try:
        conn.request('POST','/v1/responses',payload,{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        response = conn.getresponse()
        if response.status == 429:
            delay = response.getheader('Retry-After','')
            print(json.dumps(dict(status='rate_limited',retry_after=int(delay) if delay.isdigit() else None)))
            return
        if response.status != 200:
            raise ValueError('Provider unavailable.')
        data = json.loads(response.read(131072))
        # Never forward reasoning, diagnostics or echoed instructions.
        output = [dict(type='message',content=[dict(type=p.get('type'),text=p.get('text'))
                  for p in item.get('content',[])]) for item in data.get('output',[]) if item.get('type')=='message']
        print(json.dumps(dict(output=output, **{k:data.get(k) for k in ('model','service_tier','status','usage')})))
    finally:
        conn.close()


if __name__ == '__main__':
    main()
