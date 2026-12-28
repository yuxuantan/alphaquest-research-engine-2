"""Session-local, prefix-only opening events and earlier, unused risk-set matches."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from .backtest_data import read_selected_bars
from .event_plan import scope
from .research import ResearchConflict
from .research_folds import SessionDateRange
from .session_calendar import CT, session_date


def selected(state, preview):
    """The trusted source owner journals access. No unselected snapshot reaches the worker."""
    dataset = state.store.get(preview['mandate']['dataset_id'])
    study = preview['study']
    with state.research_access.analyses.lock:
        days = scope(state, dataset)
        if days != [s['day'] for s in study['schedule']] or dataset['sha256'] != study['source']:
            raise ResearchConflict('Development membership changed.')
        window = SessionDateRange(date.fromisoformat(days[0]), date.fromisoformat(days[-1]))
        result = {day:{} for day in days}
        with read_selected_bars(state.store, dataset['id'], window) as source:
            for bar in source.bars:
                day = str(session_date(bar.timestamp_utc))
                local = bar.timestamp_utc.astimezone(CT)
                clock = local.strftime('%H:%M')
                if (day not in result or bar.tick_window or bar.flow or local.second or local.microsecond
                        or clock in result[day]):
                    raise ResearchConflict('Unexpected observation in study source.')
                if '08:31' <= clock <= study['endpoint']:
                    result[day][clock] = bar
        return result


def stamp(day, minute):
    local = datetime.fromisoformat(day+'T09:00').replace(tzinfo=CT) + timedelta(minutes=minute)
    return local.astimezone(timezone.utc).isoformat()


def clock(minute):
    return f'{(540+minute)//60:02}:{(540+minute)%60:02}'


def detect(spec, session, bars):
    """Snapshots used for control eligibility never include a later trigger or label."""
    day = session['day']
    rule, trigger = spec['rule'], spec['trigger']
    high = low = first = broken = None
    pv = volume = 0
    candidates, controls, excluded = [], {}, []
    checks = 0
    end = int(min(session['end'],rule['latest'])[-2:])
    for minute in range(-29, end+1):
        at = clock(minute)
        b = bars.get(at)
        if b is None or b.volume <= 0:
            reason = 'missing_feature_minute' if b is None else 'invalid_volume'
            excluded.append(dict(day=day, at=at, reason=reason))
            break
        pv += (b.high+b.low+b.close)*b.volume
        volume += b.volume
        if minute <= 0:
            high = max(high, b.high) if high is not None else b.high
            low = min(low, b.low) if low is not None else b.low
            if minute == 0:
                first = b.close
            continue
        checks += 1
        if broken is None:
            if b.close > high:
                broken = minute
            continue
        if trigger == 'continuation' and minute != broken+1:
            break
        fired = {'continuation': b.close > high, 'inside_range': low < b.close < high,
                 'below_vwap': b.close*3*volume < pv}[trigger]
        width = (high-low)/Decimal(spec['costs']['tick'])
        snapshot = dict(day=day, block=session['block'], kind=session['kind'], at=at,
                        signal_utc=stamp(day,minute), range_known_utc=stamp(day,0),
                        break_utc=stamp(day,broken), minutes_since_break=minute-broken,
                        range_high=str(high), range_low=str(low), width_ticks=str(width),
                        regime='narrow' if width<=spec['policy']['width_band_ticks'] else 'wide',
                        time_band=next(t for t in spec['policy']['time_band_ends'] if t>=at),
                        weekday=date.fromisoformat(day).isoweekday(), close=str(b.close),
                        movement=str(b.close-first), vwap=str(pv/(3*volume)),
                        volume=str(volume), vwap_known_utc=stamp(day,minute))
        if fired:
            candidates.append(snapshot)
            if len(candidates)>1 and session['candidate']:
                distance = minute-int(candidates[0]['at'][-2:])
                excluded.append(dict(day=day, at=at, reason='later_trigger',
                                     overlap_minutes=','.join(str(h) for h in spec['horizons'] if distance<h)))
        elif not candidates:
            controls[at] = snapshot
    return candidates, controls, excluded, checks


def match(spec, data, check):
    available = []
    events, exclusions, coverage = [], [], []
    for session in spec['schedule']:
        check()
        day = session['day']
        signals, controls, issues, checks = detect(spec, session, data[day])
        coverage.append(dict(day=day, block=session['block'], role='candidate' if session['candidate'] else 'reference',
                             checks=checks, triggers=len(signals), eligible_minutes=len(controls),
                             first_signal=signals[0]['at'] if signals else None))
        exclusions.extend(issues)
        if not session['candidate']:
            available.append((session, controls))
            continue
        if not signals:
            if not issues:
                exclusions.append(dict(day=day, reason='no_trigger'))
            continue
        signal = signals[0]
        pool = [(s, c) for s,c in available if s['block']==session['block']
                and s['kind']==session['kind'] and signal['at'] in c
                and c[signal['at']]['regime']==signal['regime']]
        control = None
        if pool:
            chosen = pool[-1]
            available.remove(chosen)
            control = chosen[1][signal['at']]
        else:
            exclusions.append(dict(day=day, at=signal['at'], reason='no_matched_control'))
        events.append(dict(id=f'E{len(events)+1}', signal=signal, control=control, pool=len(pool)))
    return events, exclusions, coverage


def label(signal, bars, end, horizon, side):
    """Only called after all matches have been fixed. No gap skipping or rematching."""
    minute = int(signal['at'][-2:])
    day = signal['day']
    row = dict(day=day, horizon=horizon, signal_utc=signal['signal_utc'],
               entry_phase='next_bar_open', entry_bar_utc=stamp(day,minute+1),
               label_utc=stamp(day,minute+horizon))
    if clock(minute+horizon)>end:
        return dict(row, reason='beyond_window')
    path = []
    for offset in range(1,horizon+1):
        bar = bars.get(clock(minute+offset))
        if bar is None:
            return dict(row, reason='missing_next_open' if offset==1 else 'missing_path_minute')
        if str(session_date(bar.timestamp_utc)) != day or bar.timestamp_utc.isoformat()!=stamp(day,minute+offset):
            return dict(row, reason='clock_mismatch')
        path.append(bar)
    start, finish = path[0].open, path[-1].close
    extremes = [(price-start)*side for b in path for price in (b.high,b.low)]
    return dict(row, entry=str(start), endpoint=str(finish), gross=str((finish-start)*side),
                ohlc_adverse=str(min(extremes)), ohlc_favorable=str(max(extremes)))
