"""Bounded intraday mechanisms on the existing sequence strategy and execution engine."""
from statistics import correlation, median, StatisticsError

from .optimization_cache import digest
from .qualification_policy import FAMILIES, HOLDS
from .strategies import research_sequence as seq


def rule(family, design):
    if family not in FAMILIES or type(design) is not int or design not in range(4):
        raise ValueError('Unknown qualified mechanism or variation.')
    long = design%2 == 0
    length = 6 if design<2 else 12
    payload = dict(family=family, long=long, lookback=length)
    return dict(payload, design=design, values=list(HOLDS),
                rule=digest(['intraday-mechanisms-v1', payload, HOLDS]),
                label=f"{family} · {'long' if long else 'short'} · {length} min")


def explore(index, policy):
    # Calendar-indexed coverage is independent of prior validation and outer results.
    # Keep comparable long and short anchors visible through regime transitions.
    names = [name for name in policy['family_order'] if name not in ('impulse','reversion')]
    return [rule('impulse',0),rule('reversion',1)]+[
        rule(names[(3*index+i)%len(names)], (index+index//2+i)%2) for i in range(4)]


def adapt(ranked):
    """Refine two mechanisms. Challenge two on the opposite side, including losing hypotheses."""
    leaders = ranked[:2]
    return [('refine', rule(r['family'],r['design']+2)) for r in leaders] + [
        ('challenge',rule(r['family'],r['design']^1)) for r in (leaders[0],ranked[-1])]


def trigger(family, long, history, bar, local):
    h = history
    side = 1 if long else -1
    move = side*(bar.close-h[0].close)
    candle = side*(bar.close-bar.open)
    if family=='impulse':
        return move>0 and candle>0 and side*(bar.close-h[-1].close)>0
    if family=='reversion':
        avg_range = sum(x.high-x.low for x in h)
        deviation = sum(side*(x.close-bar.close) for x in h)
        return deviation>avg_range
    if family=='compression':
        narrow = max(h[-1].high-h[-1].low,h[-2].high-h[-2].low)
        return (narrow*len(h)<sum(x.high-x.low for x in h) and
                (bar.close>max(x.high for x in h) if long else bar.close<min(x.low for x in h)))
    if family=='sweep':
        lo,hi = min(x.low for x in h),max(x.high for x in h)
        return lo<bar.close<hi and (bar.low<lo if long else bar.high>hi)
    if family=='pullback':
        return (side*(h[-2].close-h[0].close)>0 and side*(h[-1].close-h[-2].close)<0
                and side*(bar.close-h[-2].close)>0)
    if family=='clock':
        return local.hour*60+local.minute==511+len(h) and side*(h[-1].close-h[0].close)>0
    if family=='participation':
        return candle>0 and bar.volume*len(h)>2*sum(x.volume for x in h)
    if family=='structure':
        points = [x.high if long else -x.low for x in h]
        return any(points[i-1]<points[i]>points[i+1] and
                   side*h[-1].close<=points[i]<side*bar.close for i in range(1,len(h)-1))
    if family=='relative':
        if bar.es_close is None or h[0].es_close is None:
            raise ValueError('Missing aligned ESClose.')
        return move>0 and side*(bar.close*h[0].es_close-h[0].close*bar.es_close)>0
    raise ValueError('Unknown mechanism.')


class Mechanism(seq.SequenceStrategy):
    """Internal qualified-program adapter. Orders and protection stay with the sequence strategy."""
    def __init__(self, definition, hold, config, symbol, control):
        params = seq.Parameters(lookback=definition['lookback'],long=definition['long'],hold_minutes=hold,
                                breakout=definition['family'] not in ('sweep','reversion'))
        super().__init__(params,config,symbol)
        self.family = definition['family']
        self.control = control

    def signal(self,bar,local):
        if self.control.method=='timing':
            return local.hour*60+local.minute==self.control.clock(self.day)
        return trigger(self.family,self.p.long,self.history,bar,local)

    def order_terms(self):
        return self.control.terms(self.day,self.p.long,self.p.hold_minutes)


def regimes(replay, days):
    """Use the first six morning bars and a training-only median."""
    spans = []
    for day in days:
        opening = replay.day_bars(day)[:6]
        spans.append(max(x.high for x in opening)-min(x.low for x in opening) if len(opening)==6 else None)
    usable = [v for v in spans if v is not None]
    cutoff = median(usable) if usable else 0
    return ['missing' if v is None else 'active' if v>cutoff else 'quiet' for v in spans]


def signature(path,orders,regime):
    # Each order contains actual side, entry and exit minute from native fills.
    active = [o for o in orders if o]
    return dict(path=[x or 0 for x in path], orders=orders,
                longs=sum(o[0]=='long' for o in active)/max(1,len(active)),
                holding=sum(o[2]-o[1] for o in active)/max(1,len(active)),
                high_share=sum(bool(o) and r=='active' for o,r in zip(orders,regime,strict=True))/max(1,len(active)))


def similarity(left,right,policy):
    """Saved scalar evidence covers overlap, direction, realized horizon, regime and returns."""
    shared = [(x,y) for x,y in zip(left['orders'],right['orders'],strict=True) if x and y]
    union = sum(bool(x or y) for x,y in zip(left['orders'],right['orders'],strict=True))
    timing = sum(x[0]==y[0] and abs(x[1]-y[1])<=1 and abs(x[2]-y[2])<=1 for x,y in shared)/max(union,1)
    try:
        rho = correlation(left['path'],right['path'])
    except StatisticsError:
        rho = None
    cfg = policy['similarity']
    same_side = abs(left['longs']-right['longs'])<=cfg['direction_gap']
    horizon = abs(left['holding']-right['holding'])
    regime = abs(left['high_share']-right['high_share'])
    duplicate = (len(shared)>=cfg['minimum_common'] and same_side and horizon<=cfg['holding_gap']
                 and regime<=cfg['regime_gap'] and (timing>=cfg['overlap'] or
                 rho is not None and rho>=cfg['correlation'] and len(shared)/union>=cfg['overlap']))
    return dict(common=len(shared), timing=timing, correlation=rho, same_direction=same_side,
                holding_gap=horizon, regime_gap=regime, duplicate=duplicate)


def group(rows,profiles,policy):
    """Use only the five-minute center to compare mechanisms before validation."""
    ranked = sorted((r for r in rows if r['hold']==5),
                    key=lambda r:(-(r['evidence']['lower_per_session'] if
                                    r['evidence']['lower_per_session'] is not None else float('-inf')),r['id']))
    representatives, comparisons = [], []
    for r in ranked:
        for other in representatives:
            score = similarity(profiles[r['rule']],profiles[other['rule']],policy)
            comparisons.append(dict(left=r['id'],right=other['id'],**score))
            if score['duplicate']:
                for row in rows:
                    if row['rule']==r['rule']:
                        row['duplicate_of']=other['id']
                break
        else:
            representatives.append(r)
    return comparisons
