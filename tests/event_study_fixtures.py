"""Independent, public synthetic MNQ controls. No AlphaQuest calculations."""
from datetime import date, timedelta, datetime
from decimal import Decimal
from hashlib import sha256


def sessions(n):
    first = date(2026, 4, 6) if n == 7 else date(2026, 2, 23)
    return [(first + timedelta(days=i // 5 * 7 + i % 5)) for i in range(n)]


CASES = ('three', 'short', 'equal', 'positive', 'fragile', 'concentrated', 'gap', 'empty')


def source(case):
    assert case in CASES
    count = 7 if case in ('three', 'short', 'empty') else 25
    rows = ['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol']
    for i, day in enumerate(sessions(count)):
        candidate = i % 2
        pair = i // 2
        signal = (2, 7, 12, 15)[pair % 4]
        entry, change = 105, 0 if case == 'fragile' else 1
        if case == 'short':
            change = -2 if candidate else -1
        elif case == 'three' and candidate:
            entry = (100, 104, 108)[pair]
            change = (3, -2, 1)[pair]
        elif candidate:
            change = {'positive': 2, 'equal': 1, 'fragile': Decimal('.75'),
                      'concentrated': 3 if pair < 3 else 1, 'gap': 2, 'empty': 1}[case]
        for m in range(-29, 26):
            if case == 'gap' and i == 23 and m == signal + 1:
                continue
            stamp = datetime.combine(day, datetime.min.time()) + timedelta(minutes=540 + m)
            o, h, low, c = 100, 101, 99, 100
            if i < count - 1 and case != 'empty':
                if m == signal - 1:
                    o, h, low, c = 100, 104, 100, 103
                elif m == signal:
                    c = (99 if candidate else 103) if case == 'short' else (103 if candidate else 100)
                    o, h, low = 103, 104, min(c, 103)
                elif m > signal:
                    o = entry if m == signal+1 else entry + change
                    c = entry + change
                    h, low = max(o, c)+1, min(o, c)-1
            rows.append(f'{stamp:%m/%d/%Y,%H:%M},{o},{h},{low},{c},100,60,40')
    return ('\n'.join(rows)+'\n').encode()


def upload(client, case):
    raw = source(case)
    response = client.post('/api/datasets', params=dict(filename=f'SYNTHETIC-{case}.csv',
        name=f'SYNTHETIC MNQ {case}', symbol='MNQ', tick_size='0.25', point_value='2',
        source_timezone='America/Chicago', disclosure='metadata_only'), content=raw)
    assert response.status_code == 201, response.text
    return response.json()


if __name__ == '__main__':
    for case in CASES:
        raw = source(case)
        print(case, sha256(raw).hexdigest(), len(raw.splitlines())-1)
