"""Closed nested exercise. Fit and evaluation are separate worker submissions."""
from datetime import date
from decimal import Decimal as D
import json
import time

from .backtest_data import read_selected_bars
from .campaign_narrow import plateau_check
from .drawdown import Drawdown
from .execution import EquityPoint, Trade, execute
from .optimization_cache import digest
from .research import ResearchConflict
from .research_folds import SessionDateRange
from .session_calendar import session_date
from .session_limits import MIB
from .strategies.opening_recipe import DEFINITION, restore
from .strategy import ExecutionConfig
from .strategy_features import create_strategy
from .validation_selection import select


def replay(bars, definition, ticks, check):
    params=restore(definition)
    cfg=ExecutionConfig(D(50000),D('.25'),D(2),ticks,D('.5'))
    dd=Drawdown(cfg.initial_capital,bars[0].timestamp_utc)
    trades=[]
    with create_strategy(DEFINITION,params,cfg,{},instrument_symbol='MNQ') as strategy:
        for event in execute(bars,strategy,cfg,completion='require_flat'):
            if isinstance(event,Trade):
                trades.append(dict(entry=event.entry_time_utc.isoformat(),exit=event.exit_time_utc.isoformat(),
                                   net=str(event.net_pnl),reason=event.exit_reason))
            elif isinstance(event,EquityPoint) and event.timestamp_utc:
                dd.observe(event.timestamp_utc,event.equity)
                if event.bar_number%55==0:
                    check()
        if strategy.previous!=strategy.end:
            raise ValueError('Incomplete session.')
    net=sum((D(t['net']) for t in trades),D(0))
    if event.equity!=cfg.initial_capital+net:
        raise ValueError('Unreconciled native result.')
    return dict(net=str(net),trades=len(trades),drawdown=str(dd.amount),fills=trades)


def measure(family,bars,indices,fold,role,check):
    rows=[]
    widths=[]
    for i in range(0,len(bars),55):
        opening=bars[i:i+30]
        widths.append(str((max(b.high for b in opening)-min(b.low for b in opening))/D('.25')))
    for i in indices:
        rule=family[i]
        for ticks in (0,1):
            check()
            metrics=replay(bars,rule,ticks,check)
            rows.append(dict(fold=fold,role=role,configuration=rule['definition_sha256'],
                             stop_ticks=i+1,slippage_ticks=ticks,width_ticks=','.join(widths),
                             narrow_days=sum(D(w)<=8 for w in widths),**metrics))
    return rows


def screen(rows,family):
    """Use actual adjacent numeric trials, with the same exact plateau law as Narrow."""
    fields=DEFINITION.description()['parameters']
    locked=[{k:v for k,v in d['strategy']['parameters'].items() if k!='stop_ticks'} for d in family]
    if any(v!=locked[0] for v in locked):
        raise ValueError('Plateau members must share every locked field.')
    grid=[]
    for i,definition in enumerate(family):
        base,stress=rows[2*i:2*i+2]
        # The Narrow grid owner accepts numeric coordinates. Keep the complete rule in ranking.
        grid.append(dict(parameters=dict(stop_ticks=definition['strategy']['parameters']['stop_ticks']),trial=i+1,
                         run_id=definition['definition_sha256'],metrics=dict(total_net_pnl=base['net']),
                         screening=dict(metrics=dict(is_stress_net_profit=stress['net']))))
    result=[]
    for i,row in enumerate(grid):
        base,stress=rows[2*i:2*i+2]
        plateau=plateau_check(row,grid,{'stop_ticks':[1,2,3]},fields)
        reasons=[]
        if min(base['trades'],stress['trades'])<4:
            reasons.append('sample')
        if D(base['net'])<=0:
            reasons.append('net')
        if D(stress['net'])<=0:
            reasons.append('stress')
        if not plateau['passed']:
            reasons.append('plateau')
        result.append(dict(stop_ticks=i+1,reasons=reasons,plateau=plateau))
    return result


def fit(family,windows,check):
    executions=[]
    decisions=[]
    for index,(train,inner) in enumerate(windows,1):
        a=measure(family,train,range(3),index,'fit',check)
        b=measure(family,inner,range(3),index,'inner_check',check)
        executions.extend(a+b)
        gates=[screen(batch,family) for batch in (a,b)]
        attempts=[]
        for i,rule in enumerate(family):
            attempts.append(dict(attempt=i+1,mode='continuation',parameters=rule['strategy']['parameters'],
                role='development',status='complete',eligible=all(not gate[i]['reasons'] for gate in gates),
                stress=str(D(a[i*2+1]['net'])+D(b[i*2+1]['net'])),
                drawdown=str(max(D(a[i*2]['drawdown']),D(b[i*2]['drawdown'])))))
        choice=select(attempts,'narrow',1)
        members=[r['attempt'] for r in choice['rows'] if r['reason']=='selected']
        small=any('sample' in gate[1]['reasons'] for gate in gates)
        decisions.append(dict(fold=index,members=members,screening=gates,ranking=choice,
                              outcome='selected' if members else 'inconclusive' if small else 'abstain'))
    return dict(decisions=decisions,executions=executions)


def evaluate(family,windows,choices,check):
    results=[]
    rows=[]
    for i,(bars,choice) in enumerate(zip(windows,choices,strict=True),1):
        if (choice['fold']!=i or len(choice['members'])>1 or
                [family[j-1]['strategy']['parameters'] for j in choice['members']] !=
                [r['parameters'] for r in choice['ranking']['rows'] if r['reason']=='selected']):
            raise ValueError('Unrecognized frozen selection.')
        reference=measure(family,bars,[0],i,'reference',check)
        members=measure(family,bars,[x-1 for x in choice['members']],i,'outer',check)
        rows.extend(reference+members)
        net,stress=[D(r['net']) for r in members] if members else (D(0),D(0))
        results.append(dict(fold=i,status=choice['outcome'],selected=','.join(map(str,choice['members'])),
                            net=str(net),stress=str(stress),reference=reference[0]['net'],
                            reference_stress=reference[1]['net'],trades=members[0]['trades'] if members else 0,
                            difference=str(net-D(reference[0]['net']))))
    return dict(outcomes=results,executions=rows)


def batch(stage,family,windows,choices,engine,cutoff):
    from .event_sessions import check_worker
    started=time.process_time()
    check=check_worker(engine,cutoff)
    if stage=='fit':
        result=fit(family,windows,check)
    elif stage=='outer':
        result=evaluate(family,windows,choices,check)
    else:
        raise ValueError('Unknown evaluator stage.')
    if len(json.dumps(result).encode())>MIB:
        raise ValueError('Validation checkpoint exceeds its reservation.')
    check()
    return result,time.process_time()-started


def read_window(owner,session,window):
    days=window['sessions']
    if owner.fenced(session['id']) or owner.closing:
        raise InterruptedError
    state=owner.state
    dataset=state.store.get(session['mandate']['dataset_id'])
    if dataset['sha256']!=session['source']:
        raise ResearchConflict('Source identity changed.')
    dates=SessionDateRange(date.fromisoformat(days[0]),date.fromisoformat(days[-1]))
    with state.research_access.analyses.lock:
        state.research_access.check_development(dataset,window)
        with read_selected_bars(state.store,dataset['id'],dates) as selected:
            bars=list(selected.bars)
    if ([str(session_date(b.timestamp_utc)) for b in bars]!=[day for day in days for _ in range(55)]
            or any(b.tick_window is not None or b.flow is not None for b in bars)):
        raise ResearchConflict('Invalid session coverage.')
    return bars


def run(owner,session,worker,wait):
    from .research_sessions import save
    from .event_sessions import recheck
    sid=session['id']
    terms=session['validation']
    family=terms['recipe_family']
    folds=terms['folds']
    def dispatch(stage,windows,count,choices=None):
        recheck(owner,session)
        with owner.lock:
            if owner.fenced(sid) or owner.closing:
                raise InterruptedError
            session['dispatches'][stage]=count
            with owner.runs.connect() as db:
                save(db,session,stage+'_dispatched',executions=count)
        return wait(worker.submit(batch,stage,family,windows,choices,session['engine'],session['cutoff_utc']))

    windows=[tuple(read_window(owner,session,f['inner'][0][key]) for key in ('train','validation')) for f in folds]
    fitted,cpu=dispatch('fit',windows,96)
    choices=fitted['decisions']
    if len(fitted['executions'])!=96 or len(choices)!=8:
        raise ResearchConflict('Incomplete fit.')
    selection=digest(dict(procedure=session['procedure_sha256'],decisions=choices,inputs=fitted['executions']))
    with owner.lock:
        if owner.fenced(sid) or owner.closing:
            raise InterruptedError
        with owner.runs.connect() as db:
            save(db,session,'selection_sealed',selection_sha256=selection,
                 assessment_binding=digest([session['experiment_sha256'],selection]),
                 decisions=choices,training=fitted['executions'])
    frozen=owner.events(sid)[-1]
    if (frozen.get('selection_sha256')!=selection or frozen['decisions']!=choices
            or frozen['training']!=fitted['executions']):
        raise ResearchConflict('Selection seal unavailable.')
    # No outer prices have entered either worker request before this durable freeze.
    windows=[read_window(owner,session,f['test']) for f in folds]
    n=sum(len(c['members']) for c in choices)
    tested,seconds=dispatch('outer',windows,2*(len(folds)+n),frozen['decisions'])
    rows=fitted['executions']+tested['executions']
    if len(rows)!=sum(session['dispatches'].values()):
        raise ResearchConflict('Incomplete assessment.')
    outcomes=tested['outcomes']
    total=lambda key:str(sum(D(r[key]) for r in outcomes))
    active=[r for r in outcomes if r['selected']]
    summary=dict(outcomes=outcomes,selection_sha256=selection,selected=n,folds=len(folds),
                 net=total('net'),stress=total('stress'),reference=total('reference'),difference=total('difference'),
                 reference_stress=total('reference_stress'),
                 selection_frequency={str(i):sum(i in c['members'] for c in choices) for i in range(1,4)},
                 worst_active=str(min(D(r['net']) for r in active)) if active else None,
                 worst=str(min(D(r['net']) for r in outcomes)),counts=dict(native=len(rows),distinct=3),
                 uncertainty='Eight designed blocks. Different control laws. Totals are arithmetic checks only.')
    for r in rows:
        r['fills']=json.dumps(r['fills'],separators=(',',':'))
    return dict(summary=summary,tables=dict(outcomes=outcomes,executions=rows)),cpu+seconds
