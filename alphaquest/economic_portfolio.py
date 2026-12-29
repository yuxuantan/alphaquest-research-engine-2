"""Prespecified paired historical contrasts, never used by the IS optimizer."""
from collections import Counter
import csv
from dataclasses import asdict, replace
from datetime import date, datetime, timedelta
from decimal import Decimal as D

from .execution import execute, Trade
from .prop.adapter import canonical
from .prop.funded_profiles import NativeFundedController, _dated_funded_paths
from .prop.native_control import json_native
from .prop.native_market_hours import ObservedExposureCoverage
from .prop.phase_profiles import (SavedTradeSource, SourceCosts, ResearchPeriod, SimulationConfig,
    SamplingConfig, SizingTrace, prepare_phase_source, verify_phase_source)
from .prop.portfolio_lifecycle import run_lineup
from .prop.portfolio_reports import write_evidence
from .prop.saved_trade_simulation import ACCOUNT_MODEL
from .strategies.registry import get_strategy


PLANS = dict(zero=dict(placement='separate',counts=[0,0]),
             baseline=dict(placement='shared',weights=[4,0],accounts=1),
             addition=dict(placement='shared',weights=[2,2],accounts=1))


def drawdown(deltas):
    high = balance = worst = D(0)
    for value in deltas:
        balance += D(value)
        high = max(high,balance)
        worst = max(worst,high-balance)
    return str(worst)


def measures(detail):
    ledger = detail['cash_ledger']
    cash = detail['cash']
    if (sum(D(r['cash_delta']) for r in ledger)!=D(cash['net_cash']) or
            D(cash['received_trader_cash'])-D(cash['paid_evaluation_fees'])-D(cash['paid_activation_fees'])!=D(cash['net_cash'])):
        raise ValueError('Ledger and modeled cash disagree.')
    single = detail['counts']['evaluation_attempts']==1 and detail['counts']['funded_accounts']==1
    return dict(cash=cash, counts=detail['counts'], allocation=detail['allocation'],
                funded_closed_trade_drawdown_before_withdrawals=drawdown(
                    t['net_pnl'] for t in detail['trades'] if t['phase']=='funded') if single else None,
                cash_drawdown=drawdown(r['cash_delta'] for r in ledger),
                exhausted_events=sum(D(r['available_allowance'])==0 for r in ledger),
                trades_by_member=dict(Counter(str(r['strategy']) for r in detail['trades'])),
                contracts_by_member={str(i):sum(t['contracts'] for t in detail['trades'] if t['strategy']==i) for i in (0,1)},
                open_accounts=detail['open_accounts'])


def contrast(rows):
    net = {k:D(v['cash']['net_cash']) for k,v in rows.items()}
    if net['zero']!=0:
        raise ValueError('Zero purchases must preserve cash.')
    return dict(plans=rows, incremental_usd=str(net['addition']-net['baseline']))


def scenarios(staged, role, context, checkpoint, split):
    results, entries = {}, {}
    for key, allocation in PLANS.items():
        checkpoint()
        detail = run_lineup(context,allocation,capture=True,checkpoint=checkpoint)
        name = role+'_'+key
        write_evidence(staged,name,detail)
        (staged/(name+'_pending.json')).write_text(canonical(detail['pending_settlements']))
        results[key] = dict(measures(detail),files_prefix=name)
        if role=='combined':
            rows=[r for r in detail['cash_ledger'] if r['date']>=split]
            results[key]['continuation_oos']=dict(first=split,
                receipts=str(sum(D(r['trader_receipt']) for r in rows)),
                fees=str(sum(D(r['paid_fee']) for r in rows)),
                net_cash=str(sum(D(r['cash_delta']) for r in rows)))
        entries[key] = Counter((t['phase'],t['entry'],t['side']) for t in detail['trades'] if t['strategy']==0)
    output=contrast(results)
    if role=='combined':
        output['incremental_oos_usd']=str(D(results['addition']['continuation_oos']['net_cash'])-
                                           D(results['baseline']['continuation_oos']['net_cash']))
    return dict(output,first=context['first'],last=context['last'],
                displaced_baseline_fills=sum((entries['baseline']-entries['addition']).values()),
                interpretation='Same dates and hard fee budget. Displacement counts missing baseline fills, including changes in phase timing.')


def compare(staged, runs, context, checkpoint):
    """One fresh Funded account, no retries. Both sides consume the same IS sessions."""
    sizing = context['funded_sizing']
    source = SavedTradeSource(context['sources'][1]['is_id'])
    record = runs.get(source.source_backtest_id)
    config = context['execution']
    item = context['strategies'][1]
    profile = context['funded_profile']
    spec = record['run_metadata']['strategy']
    if (item['symbol']!='MNQ' or item['strategy_id']!=spec['id'] or item['parameters']!=spec['parameters']
            or sizing.policy['kind']!='fixed_contracts' or
            D(record['execution_settings']['commission_per_contract_per_side'])!=config.commission_per_contract_per_side):
        return dict(status='incomparable',reason='Requires identical MNQ source, strategy, fixed policy and source execution costs.')
    first,last = context['first'],context['last']
    start = date.fromisoformat(first)
    cutoff = date.fromisoformat(last)+timedelta(days=1)
    sessions = list(map(str,sorted(context['sessions'])))
    lag = context['receipt_delay']
    cap = sizing.policy['maximum_contracts']
    size = sizing.policy['contracts']
    simulation = SimulationConfig(simulations=1,max_micros=cap)
    saved = replace(sizing,execution_model=ACCOUNT_MODEL,trade_handling=dict(account_limit_action='skip'))
    costs = SourceCosts(mode='override',per_side=str(config.commission_per_contract_per_side),instrument='MNQ')
    snapshot, days, _ = prepare_phase_source(runs,source,profile,size,simulation,ResearchPeriod(first,last),
                                            costs,saved,observed_sessions=sessions)
    trace = SizingTrace(saved,limit=sum(map(len,days)))
    paths,_,_ = _dated_funded_paths(days,profile,size,(cutoff-start).days,context['calendar'],lag,simulation,
                                     SamplingConfig(),saved,trace,chronological=True,checkpoint=checkpoint)
    owner = NativeFundedController(profile,sizing,size,max_micros=cap,session_contexts=context['sessions'],
        start_date=first,cutoff_date_exclusive=str(cutoff),receipt_delay_calendar_days=lag)
    owner.observed_coverage=ObservedExposureCoverage([
        (datetime.fromisoformat(a),datetime.fromisoformat(b)) for row in context['coverage']
        for a,b in row['holding_gap_ranges_utc']])
    definition = get_strategy(item['strategy_id'])
    strategy = definition.create(definition.parameters(item['parameters']),config,instrument_symbol=item['symbol'])

    def bars():
        index=0
        for day in sorted(context['sessions']):
            checkpoint()
            for bar in context['bars'][day]:
                index+=1
                yield replace(bar,bar_number=index)

    fills=[]
    for event in execute(bars(),strategy,config,account_control=owner,completion='require_flat'):
        if type(event) is Trade:
            fills.append(dict(at=event.entry_time_utc.isoformat(),exit=event.exit_time_utc.isoformat(),
                              reason=event.exit_reason,quantity=event.contracts,net=str(event.net_pnl)))
    native=owner.finish_replay()
    verify_phase_source(runs,source,snapshot)
    plans=snapshot['saved_trade_simulation']['causal_plans']
    instant=datetime.fromisoformat
    saved_dates=Counter(instant(plans[d['source_trade_id']]['sizing_decision']['timestamp_utc']) for d in trace.decisions)
    native_dates=Counter(instant(d['sizing_decision_time_utc']) for d in native['sizing_decisions'])
    with (runs.root/source.source_backtest_id/'trades.csv').open(newline='') as stream:
        origins={r['trade_number']:r for r in csv.DictReader(stream)}
    schedule=[dict(origin=d['source_trade_id'],quantity=d['quantity'],
                   at=origins[d['source_trade_id']]['entry_time_utc'],exit=origins[d['source_trade_id']]['exit_time_utc'])
              for d in trace.decisions if d['quantity']]
    def signature(rows):
        return Counter((instant(t['at']),instant(t['exit']),t['quantity']) for t in rows)
    matched=sum((signature(fills)&signature(schedule)).values())
    details = dict(source=source.source_backtest_id,profile=asdict(profile),calendar=asdict(context['calendar']),
        observed_sessions=sessions,policy=sizing.policy,execution=asdict(config),lag=lag,
        saved=dict(result=paths[0],decisions=trace.decisions,plans={d['source_trade_id']:plans[d['source_trade_id']] for d in trace.decisions}),
        native=native,fills=fills,admitted_source_schedule=schedule)
    filename='funded_execution_pair.json'
    (staged/filename).write_text(canonical(json_native(details)))
    def stats(result,decisions):
        return dict(opportunities=len(decisions),admissions=sum(int(d['quantity'])>0 for d in decisions),
                    contracts=sum(int(d['quantity']) for d in decisions),
                    **{k:str(result[k]) for k in ('trading_profit','cash_received','pending_cash','gross_account_deductions')})
    a,b=stats(paths[0],trace.decisions),stats(native,native['sizing_decisions'])
    return dict(status='compared',file=filename,source=source.source_backtest_id,first=first,last=last,
        saved=a,native=b,delta_native_minus_saved={k:str(D(b[k])-D(a[k])) for k in a},
        saved_only=sum((saved_dates-native_dates).values()),native_only=sum((native_dates-saved_dates).values()),
        native_fills=len(fills),matched_entry_exit_quantity=matched,saved_skips=trace.summary['skipped_count'],
        observation='Ordered trades' if record['run_metadata']['dataset'].get('tick_data') else 'Modeled OHLC',
        interpretation='Fresh Funded IS, common whole-MNQ policy and unrounded entitlement. Saved v2 skip with ideal stop bounds versus causal native admission and fills. Signal counts cover visited opportunities. Native indicators start cold. Observed bars omit gaps. No liquidity or parity claim.')
