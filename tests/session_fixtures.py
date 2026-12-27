"""Public synthetic one-minute source and fixed development grid. No live data."""
from datetime import datetime, timedelta
from hashlib import sha256
import time


def minutes(count=60):
    rows = ['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol']
    for day in (5, 6, 7):
        for i in range(count):
            close = datetime(2026, 1, day, 8, 31) + timedelta(minutes=i)
            price = 100 + i % 15
            rows.append(f'{close:%m/%d/%Y,%H:%M},{price},{price+1},{price},{price+1},100,60,40')
    return ('\n'.join(rows) + '\n').encode()


def upload(client, count=60):
    raw = minutes(count)
    response = client.post('/api/datasets', params=dict(filename='SYNTHETIC-MNQ.csv',
        name='SYNTHETIC MNQ minute research', symbol='MNQ', tick_size='0.25', point_value='2',
        source_timezone='America/Chicago', disclosure='metadata_only'), content=raw)
    assert response.status_code == 201, response.text
    assert response.json()['sha256'] == sha256(raw).hexdigest()
    return response.json()


def grid_request(dataset, workers=1):
    return dict(dataset_id=dataset['id'], strategy_id='consecutive_green_hold',
        method='exhaustive', workers=workers, automatic_prop=False, reuse_results=False, prepare_data=False,
        sample_split=dict(mode='dates', is_start='2026-01-05', is_end='2026-01-06',
                          oos_start='2026-01-07', oos_end='2026-01-07'),
        execution_settings=dict(initial_capital='50000', slippage_ticks=0, commission_per_contract_per_side='0.50'),
        parameter_ranges=dict(green_bar_count=dict(start=2, end=3, step=1),
                              hold_minutes=dict(start=2, end=4, step=1), contracts=dict(start=1, end=1, step=0)))


def wait_for(client, path, states=('queued', 'running', 'draining'), timeout=120):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        response = client.get(path)
        assert response.is_success, response.text
        item = response.json()
        if item['status'] not in states:
            return item
        time.sleep(.05)
    raise AssertionError(item)


def reference(client, grid):
    response = client.post('/api/optimizations', json=grid)
    assert response.status_code == 202, response.text
    job = wait_for(client, '/api/optimizations/' + response.json()['id'])
    assert job['status'] == 'complete', job
    return job
