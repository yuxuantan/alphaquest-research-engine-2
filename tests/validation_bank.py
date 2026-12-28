"""AT14 fixed synthetic oracle bank. No application dependencies. Labels stay in tests."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from hashlib import sha256
from random import Random

LABELS = ['null-a','cost','positive','null-b','small','peak','null-c','null-d']
SEEDS = [37,71,101,127]
DAYS = 16


def source(changed=False):
    rows = ['Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol']
    day = date(2026,1,5)
    for label in LABELS:
        rng = Random(SEEDS[ord(label[-1])-97]) if label.startswith('null') else None
        for i in range(DAYS):
            while day.weekday()>=5 or day==date(2026,4,3):
                day += timedelta(days=1)
            move = Decimal(rng.choice([-2,2]) if rng else '0.75' if label=='cost' else '2')
            if changed and i>=12:
                move = Decimal('-3')
            signal = label!='small' or i in (0,6,12)
            for minute in range(-29,26):
                prices = '98,99,97,98'
                if signal and minute==1:
                    prices='98,101,98,100'
                if signal and minute==2:
                    prices='100,101,99.25,100'
                if signal and minute>2:
                    close=100+move
                    low=min(100,close)
                    if label=='peak' and minute==3:
                        low=min(low,99)
                    prices=f'100,{max(100,close)},{low},{close}'
                stamp=datetime.combine(day,time(9))+timedelta(minutes=minute)
                rows.append(f'{stamp:%m/%d/%Y,%H:%M},{prices},100,60,40')
            day+=timedelta(days=1)
    return ('\n'.join(rows)+'\n').encode()


def upload(client,changed=False):
    name='SYNTHETIC-bank-'+('B' if changed else 'A')
    response=client.post('/api/datasets',params=dict(filename=name+'.csv',name=name,symbol='MNQ',
        source_timezone='America/Chicago',tick_size='0.25',point_value='2',disclosure='metadata_only'),
        content=source(changed))
    assert response.status_code==201,response.text
    return response.json()


if __name__=='__main__':
    for changed in (False,True):
        print(sha256(source(changed)).hexdigest())
