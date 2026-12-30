"""Deterministic null experiments. Never expose future outcomes to a proposal or callback."""
from dataclasses import replace
from random import Random

from .program_replay import Replay, randomized
from .qualification_policy import HOLDS, METHODS, VERSION
from .qualification_rules import Mechanism
from .session_calendar import CT


def blocks(bars, rng):
    """Bootstrap consecutive five-minute innovations on the original session clock."""
    if not bars:
        return
    old = new = bars[0].open
    moves = []
    for bar in bars:
        moves.append((bar, old))
        old = bar.close
    for i,target in enumerate(bars):
        if i%5==0:
            first = rng.randrange(max(1,len(bars)-4))
        source, origin = moves[first+i%5]
        delta = new-origin
        shifted = replace(target,open=source.open+delta,high=source.high+delta,low=source.low+delta,
                          close=source.close+delta,volume=source.volume,up_vol=source.up_vol,
                          down_vol=source.down_vol,source_fields=())
        if shifted.low<=0:
            raise ValueError('Nonpositive block control price. Reject the comparison.')
        yield shifted
        new = shifted.close


class Experiment(Replay):
    def __init__(self,tape,policy,method,seed,check,reference=None):
        if method not in ('observed',*METHODS) or (method=='observed')!=(seed==0):
            raise ValueError('Invalid control path.')
        super().__init__(tape,policy['symbol'],seed,check)
        self.method = method
        self.costs = policy['costs']
        self.orders = {}
        self.reference = reference
        self.signs = {}
        if method=='matched':
            if not reference or reference.method!='observed' or tape is not reference.tape:
                raise ValueError('Matched controls require the same observed opportunity tape.')
            self.orders = reference.orders

    def rng(self,day):
        return Random(f'{VERSION}/{self.method}/{self.seed}/{day}')

    def day_bars(self,day):
        if self.method not in ('reflection','blocks'):
            return self.tape[day]
        if day not in self.transformed:
            self.check()
            bars = self.tape[day]
            if self.method=='reflection':
                result = randomized(bars,f'{VERSION}/{self.method}/{self.seed}',day)
            else:
                result = blocks(bars,self.rng(day))
            self.transformed[day] = list(result)
        return self.transformed[day]

    def clock(self,day):
        return self.rng(day).randint(523,660)

    def terms(self,day,long,hold):
        if self.method=='direction':
            long = self.rng(day).choice((False,True))
        if self.method=='exit':
            hold = self.rng(day).choice(HOLDS)
        return long,hold

    def strategy(self,rule,hold,cfg):
        return Mechanism(rule,hold,cfg,self.symbol,self)

    def record_trade(self,key,day,trade):
        entry = trade.entry_time_utc.astimezone(CT)
        exit_at = trade.exit_time_utc.astimezone(CT)
        self.orders.setdefault(key,{})[day] = (trade.side,entry.hour*60+entry.minute,exit_at.hour*60+exit_at.minute)
        return super().record_trade(key,day,trade)

    def timing(self,rule,hold,days):
        saved = self.orders.get((rule['rule'],hold,self.costs['stress']),{})
        return [saved.get(day) for day in days]

    def signed(self,day,value,slip):
        if value is None:
            return None
        if day not in self.signs:
            self.signs[day] = self.rng(day).choice((-1,1))
        cost = 2*(self.costs['commission']+slip*self.costs['tick'])
        return self.signs[day]*(value+cost)-cost

    def path(self,rule,hold,slip,days):
        if self.method!='matched':
            return super().path(rule,hold,slip,days)
        # Preserve entry/exit timing and restore then deduct each friction exactly once.
        actual = self.reference.path(rule,hold,slip,days)
        return [self.signed(d,x,slip) for d,x in zip(days,actual,strict=True)]
