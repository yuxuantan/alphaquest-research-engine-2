"""Public synthetic data for the ordinary MNQ import. All stamps are Chicago closes."""
from datetime import datetime, timedelta
from hashlib import sha256


def minutes():
    lines = ['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol']
    for day in (5, 6, 7):
        for minute in range(100):
            time = datetime(2026, 1, day, 7, 51) + timedelta(minutes=minute)
            prices = (100, 101, 99, 100)
            if day == 6:
                if minute == 39:  # 08:30, strict pivot low before the range
                    prices = (100, 101, 96, 100)
                elif minute == 70:  # 09:01, first break, eventual pivot high
                    prices = (104, 110, 104, 106)
                elif 71 <= minute <= 75:
                    prices = (104, 105, 103, 104)
                elif minute == 76:  # VWAP touch and reclaim
                    prices = (104, 104, 99, 102)
                elif minute == 77:  # entry at 102 and stop at 96
                    prices = (102, 103, 95, 100)
            lines.append(f'{time:%m/%d/%Y,%H:%M},' + ','.join(map(str, prices)) + ',100,60,40')
    return ('\n'.join(lines) + '\n').encode()


def upload(client):
    raw = minutes()
    response = client.post('/api/datasets', params=dict(filename='SYNTHETIC-OPEN.csv',
        name='SYNTHETIC MNQ opening range', symbol='MNQ', tick_size='0.25', point_value='2',
        source_timezone='America/Chicago', disclosure='metadata_only'), content=raw)
    assert response.status_code == 201, response.text
    assert response.json()['sha256'] == sha256(raw).hexdigest()
    return response.json()
