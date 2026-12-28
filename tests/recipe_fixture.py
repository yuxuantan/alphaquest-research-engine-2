"""Synthetic path oracle. Fixed prices, no production code or random draws."""
from datetime import datetime, time, timedelta
from event_study_fixtures import sessions


def source():
    rows = ['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol']
    for i, day in enumerate(sessions(25)):
        candidate = i % 2
        signal = (2, 7, 12, 15)[i // 2 % 4]
        for m in range(-29, 26):
            stamp = datetime.combine(day, time(9)) + timedelta(minutes=m)
            prices = '98,99,97,98'
            if m == signal - 1:
                prices = '98,101,98,100'
            elif m == signal and candidate:
                prices = '100,101,99.25,100'
            elif m > signal:
                prices = '102,104,101,104' if candidate else '102,103,101,103'
                if (i == 1 and m == signal+2) or (i == 3 and m == signal+1):
                    prices = '102,104,99,104'
            rows.append(f'{stamp:%m/%d/%Y,%H:%M},{prices},100,60,40')
    return ('\n'.join(rows)+'\n').encode()


def upload(client):
    response = client.post('/api/datasets', params=dict(filename='SYNTHETIC-recipe.csv',
        name='SYNTHETIC MNQ recipe', symbol='MNQ', tick_size='0.25', point_value='2',
        source_timezone='America/Chicago', disclosure='metadata_only'), content=source())
    assert response.status_code == 201, response.text
    return response.json()
