"""Exact, development-only ordering. No evaluator data or artifact resolver here."""
from decimal import Decimal, InvalidOperation

from .optimization_cache import digest

VERSION = 'exploratory-stress-drawdown-v1'


def select(attempts, stage, limit=2):
    """Keep the entire attempt log, including unsuccessful and equivalent configurations."""
    if stage not in ('broad','narrow') or type(limit) is not int or limit not in (1,2):
        raise ValueError('Unsupported selection policy.')
    rows, groups = [], {}
    for attempt in attempts:
        if attempt.get('role') != 'development':
            raise ValueError('Only scoped development records can be selected.')
        row = {k:attempt[k] for k in ('attempt','status','mode','parameters')}
        row['configuration'] = digest([row['mode'],row['parameters']])
        rows.append(row)
        row['reason'] = 'incomplete'
        if row['status'] not in ('complete','cached'):
            continue
        if attempt.get('eligible') is not True:
            row['reason'] = 'screen_failed'
            continue
        try:
            stress, dd = (Decimal(str(attempt[key])) for key in ('stress','drawdown'))
            if not stress.is_finite() or not dd.is_finite() or dd<0 or stress<=0:
                raise ValueError
        except (KeyError,InvalidOperation,ValueError):
            row['reason'] = 'invalid_or_nonpositive'
            continue
        row.update(stress=str(stress),drawdown=str(dd),reason='alternative')
        groups.setdefault(row['configuration'],[]).append(row)
    candidates = []
    for group in groups.values():
        if len({(Decimal(r['stress']),Decimal(r['drawdown'])) for r in group})!=1:
            raise ValueError('Conflicting measurements for one effective rule.')
        first,*repeats=sorted(group,key=lambda r:r['attempt'])
        candidates.append(first)
        for r in repeats:
            r['reason']='duplicate'
    selected=[]
    if candidates:
        first=min(candidates,key=lambda r:(Decimal(r['stress']).copy_negate(),Decimal(r['drawdown']),r['configuration']))
        selected.append(first)
        remaining=[r for r in candidates if r!=first and (stage=='narrow' or first['mode']!=r['mode'])]
        if limit==2 and remaining:
            selected.append(min(remaining,key=lambda r:(Decimal(r['drawdown']),Decimal(r['stress']).copy_negate(),r['configuration'])))
    for r in selected:
        r['reason']='selected'
    return dict(version=VERSION,stage=stage,attempted=len(rows),distinct_eligible=len(candidates),
                rows=sorted(rows,key=lambda r:r['attempt']),members=[r['configuration'] for r in selected])
