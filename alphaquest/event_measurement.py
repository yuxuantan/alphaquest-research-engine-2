"""Costed development observations and paired sensitivity. No positions or fills."""
from collections import Counter
from decimal import Decimal as D

from .event_detection import label, match


def distribution(values):
    if not values:
        return dict(count=0)
    values = sorted(values)
    n = len(values)

    def percentile(p):
        # Linear interpolation between adjacent order statistics.
        i, fraction = divmod((n-1)*p, 100)
        return str(values[i] + (values[min(i+1,n-1)]-values[i])*fraction/100)

    return dict(count=n, total=str(sum(values)), mean=str(sum(values)/n),
                minimum=str(values[0]), p05=percentile(5), median=percentile(50),
                p95=percentile(95), maximum=str(values[-1]),
                positive=sum(x>0 for x in values), positive_fraction=str(D(sum(x>0 for x in values))/n))


def summarize(rows):
    complete = [r for r in rows if 'net' in r]
    pairs = [r for r in rows if 'difference' in r]
    out = dict(events=len(rows), labels=len(complete), pairs=len(pairs),
               event_exclusions=dict(Counter(r['reason'] for r in rows if 'reason' in r)),
               pair_exclusions=dict(Counter(r['pair_reason'] for r in rows if 'pair_reason' in r)))
    for field in ('gross','net','net_usd','stressed','ohlc_adverse','ohlc_favorable'):
        out[field] = distribution([D(r[field]) for r in complete])
    for field in ('net','control_net','difference','difference_usd'):
        out['paired_net' if field=='net' else field] = distribution([D(r[field]) for r in pairs])
    out.update(break_even_points=out['gross'].get('mean'), headroom_points=out['net'].get('mean'))
    return out


def route(policy, overall, blocks, omissions, incomplete):
    required = policy['minimum_pairs_per_block']
    if not overall['events']:
        return 'inconclusive','no_eligible_event'
    if (incomplete or len(blocks)!=policy['blocks'] or any(b['pairs']<required for b in blocks)
            or overall['pairs']!=overall['events']):
        return 'inconclusive','insufficient_complete_pairs'
    # The sign of a total gives the exact mean comparison without any rounding.
    sets = [overall,*omissions]
    for key,reason in [('net','nonpositive_after_costs'),('difference','no_matched_advantage')]:
        if all(D(group[key]['total'])<=0 for group in sets):
            return 'rejected',reason
    if any(D(group[key]['total'])<=0 for group in sets for key in ('net','difference')):
        return 'inconclusive','block_sensitive'
    if any(D(group['stressed']['total'])<=0 for group in sets):
        return 'inconclusive','cost_sensitive'
    return 'advance','exploratory_review_only'


def measure(spec, data, check=lambda:None):
    events, excluded, sessions = match(spec,data,check)
    ends = {s['day']:s['end'] for s in spec['schedule']}
    side = 1 if spec['rule']['direction']=='long' else -1
    costs, policy = spec['costs'], spec['policy']
    stress = 2*D(costs['tick'])*policy['stress_extra_ticks_per_side']

    def outcome(item, h):
        day = item['day']
        row = label(item, data[day], ends[day], h, side)
        if 'gross' in row:
            net = D(row['gross'])-D(costs['points'])
            row.update(net=str(net), net_usd=str(net*D(costs['point_value'])), stressed=str(net-stress))
        return row

    rows, matches = [], []
    for event in events:
        check()
        signal, control = event['signal'], event['control']
        matches.append(dict(event=event['id'], eligible_pool=event['pool'], **signal,
                            **{'control_'+k:v for k,v in (control or {}).items()}))
        for h in spec['horizons']:
            row = dict(event=event['id'],block=signal['block'],regime=signal['regime'],
                       time_band=signal['time_band'],**outcome(signal,h))
            other = outcome(control,h) if control else dict(reason='no_matched_control')
            row.update({'control_'+k:v for k,v in other.items()})
            for leg, observation in [('candidate',row),('control',other)]:
                if 'reason' in observation and observation['reason']!='no_matched_control':
                    excluded.append(dict(day=observation['day'], event=event['id'], horizon=h, leg=leg,
                                         reason=observation['reason']))
            if 'reason' in row or 'reason' in other:
                row['pair_reason'] = row.get('reason') or (
                    'control_'+other['reason'] if control else 'no_matched_control')
            else:
                row.update(difference=str(D(row['net'])-D(other['net'])),
                           difference_usd=str(D(row['net_usd'])-D(other['net_usd'])))
            rows.append(row)

    common = {e['id'] for e in events} - {r['event'] for r in rows if 'pair_reason' in r}
    by_horizon = {}
    for h in spec['horizons']:
        cohort = [r for r in rows if r['horizon']==h]
        by_horizon[str(h)] = dict(all_events=summarize(cohort),
                                   common_pairs=summarize([r for r in cohort if r['event'] in common]))
    primary = [r for r in rows if r['horizon']==spec['primary']]
    overall = by_horizon[str(spec['primary'])]['all_events']
    blocks = sorted({s['block'] for s in sessions})
    groups = {}
    for key, values in [('block',blocks),('regime',['narrow','wide']),('time_band',policy['time_band_ends'])]:
        groups[key] = {str(value):summarize([r for r in primary if r[key]==value]) for value in values}
    omitted = {str(b):summarize([r for r in primary if r['block']!=b]) for b in blocks if len(blocks)>1}
    ranges = {}
    for field in ('net','difference','stressed'):
        estimates = [D(g[field]['mean']) for g in omitted.values() if g[field]['count']]
        if estimates:
            ranges[field] = [str(min(estimates)),str(max(estimates))]
    incomplete = any(e['reason'] in ('missing_feature_minute','invalid_volume') for e in excluded)
    result, reason = route(policy,overall,list(groups['block'].values()),list(omitted.values()),incomplete)
    checks = sum(r['checks'] for r in sessions)
    diagnostics = dict(candidate_sessions=sum(r['role']=='candidate' for r in sessions),
                       reference_sessions=sum(r['role']=='reference' for r in sessions),
                       raw_candidate_triggers=sum(r['triggers'] for r in sessions if r['role']=='candidate'),
                       trigger_checks=checks, label_rows=len(rows),
                       weekday_counts={k:dict(Counter(str(r[k]) for r in matches if k in r))
                                       for k in ('weekday','control_weekday')})
    summary = dict(result=result, reason=reason, primary=overall, horizons=by_horizon,
                   groups=groups, omitted_blocks=omitted, omission_ranges=ranges, coverage=diagnostics,
                   units='One MNQ. Points unless marked USD. OHLC bounds on complete intervals only.',
                   limits='Dependent observations. No confidence claim. Drift, time since break or momentum may explain differences.')
    return summary, dict(events=rows, matches=matches, exclusions=excluded, sessions=sessions)
