"""Session-flat native execution. One cache per independently randomized tape."""
from dataclasses import replace
from decimal import Decimal
from itertools import chain
from random import Random

from .backtest_data import read_selected_bars
from .execution import execute, Trade
from .session_calendar import CT
from .strategies import research_sequence as seq
from .strategy import ExecutionConfig


def load(store,dataset_id,days,check,*,paired=False):
    # No strategy state survives outside this interval. Include every potential
    # exit and reject missing held minutes via the ordinary strategy callbacks.
    if len(days)>3700:
        raise ValueError('Limit discovery and assessment to 3,700 sessions each.')
    tape={day:[] for day in days}
    with read_selected_bars(store,dataset_id) as source:
        for i,bar in enumerate(source.bars):
            if i%2048==0:
                check()
            t=bar.timestamp_utc.astimezone(CT)
            if t.second or t.microsecond or bar.flow is not None:
                raise ValueError('Requires minute closes.')
            if 831<=100*t.hour+t.minute<=1107:
                day=t.date().isoformat()
                if day in tape:
                    if len(tape[day])>=157 or (tape[day] and tape[day][-1].timestamp_utc>=bar.timestamp_utc):
                        raise ValueError('Duplicate or disordered minute.')
                    tape[day].append(replace(bar,source_fields=(),es_close=bar.es_close if paired else None))
    return tape


def randomized(bars,seed,day):
    """Reflect each innovation relative to the preceding close, including the gap."""
    rng=Random(f'nested-sequence-v1/{seed}/{day}')
    if not bars:
        return
    old=new=bars[0].open
    for b in bars:
        sign=rng.choice((1,-1))
        def price(x):
            return new+sign*(x-old)
        up,down=(b.up_vol,b.down_vol) if sign==1 else (b.down_vol,b.up_vol)
        bar=replace(b,open=price(b.open),close=price(b.close),high=price(b.high if sign==1 else b.low),
                    low=price(b.low if sign==1 else b.high),up_vol=up,down_vol=down,source_fields=())
        if bar.low<=0:
            raise ValueError('Randomized tape crossed zero. Reject the entire comparison.')
        yield bar
        old,new=b.close,bar.close


class Replay:
    def __init__(self,tape,symbol,seed,check):
        self.tape,self.symbol,self.seed,self.check=tape,symbol,seed,check
        self.cache={}
        self.transformed={}

    def day_bars(self,day):
        if not self.seed:
            return self.tape[day]
        if day not in self.transformed:
            self.transformed[day]=list(randomized(self.tape[day],self.seed,day))
        return self.transformed[day]

    def strategy(self,rule,hold,cfg):
        params=seq.Parameters(**rule['overrides'],hold_minutes=hold)
        return seq.DEFINITION.create(params,cfg,instrument_symbol=self.symbol)

    def record_trade(self,key,day,trade):
        return int(trade.net_pnl*100)

    def path(self,rule,hold,slip,days):
        """Only ask for the currently admitted dates. Cache trade results, never future bars."""
        self.check()
        key=(rule['rule'],hold,slip)
        saved=self.cache.setdefault(key,{})
        missing=[d for d in days if d not in saved]
        if missing:
            nq=self.symbol=='NQ'
            cfg=ExecutionConfig(Decimal(50000),Decimal('.25'),Decimal(20 if nq else 2),slip,
                                Decimal('2.50' if nq else '0.50'))
            strategy=self.strategy(rule,hold,cfg)
            def bars():
                for i,b in enumerate(chain.from_iterable(map(self.day_bars,missing)),1):
                    if i%2048==0:
                        self.check()
                    yield replace(b,bar_number=i)
            saved.update(dict.fromkeys(missing))
            for trade in execute(bars(),strategy,cfg):
                if isinstance(trade,Trade):
                    day=trade.entry_time_utc.astimezone(CT).date().isoformat()
                    if day!=trade.exit_time_utc.astimezone(CT).date().isoformat() or saved[day] is not None:
                        raise ValueError('Unexpected cross-session or repeated entry.')
                    saved[day]=self.record_trade(key,day,trade)
        return [saved[d] for d in days]
