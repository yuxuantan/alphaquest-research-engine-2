"""Run a research-only definition through native execution and compact reporting."""
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .backtest_requests import ExecutionSettings
from .execution import execute
from .reporting import generate_report
from .session_limits import MIB, bounded_output
from .strategies.opening_recipe import DEFINITION, restore
from .strategy_features import create_strategy

VERSION = 'recipe-evidence-v1'
FILES = {'trades.csv','equity.csv','intratrade_risk.csv','execution_decisions.jsonl',
         'risk_metrics.json','native.json','trace.csv','definition.json'}


def compute(spec,bars,check):
    definition = spec['definition']
    parameters = restore(definition)
    costs = spec['costs']
    config = ExecutionSettings(initial_capital=spec['initial_capital'],slippage_ticks=costs['slippage_ticks'],
        commission_per_contract_per_side=costs['commission']).execution_config(
            dict(instrument_settings=dict(tick_size=costs['tick'],point_value=costs['point_value'])))
    def stream():
        for day in spec['days']:
            check()
            yield from bars[day].values()
    metadata = dict(strategy=DEFINITION.provenance(parameters),definition_sha256=definition['definition_sha256'],
                    instrument=dict(symbol='MNQ'), dataset=dict(source_timezone='America/Chicago'),
                    research=dict(role='synthetic_development',exploratory_only=True,days=spec['days']))
    with TemporaryDirectory() as scratch, create_strategy(DEFINITION,parameters,config,{},instrument_symbol='MNQ') as strategy:
        target = Path(scratch)/'native'
        with bounded_output(Path(scratch),2*MIB) as written:
            events = execute(stream(),strategy,config,capture_decisions=True,capture_risk=True,completion='require_flat')
            generate_report(events,target,config,metadata=metadata,expected_bar_count=spec['count'],
                            execution_assumption=DEFINITION.execution_assumption,detail='compact',
                            capture_decisions=True,capture_risk=True)
        if strategy.previous != strategy.end:
            raise ValueError('Truncated final session.')
        contents = {p.name:p.read_bytes().decode('utf-8') for p in target.iterdir()}
        native = json.loads(contents.pop('report.json'))
        native['artifacts']['report']='native.json'
        contents['native.json']=json.dumps(native,indent=2)
        contents['definition.json']=json.dumps(definition,indent=2)
        trace = io.StringIO(newline='')
        writer = csv.DictWriter(trace,fieldnames=['at','action','close','break_utc','range_known_utc',
                                                  'range_high','range_low','vwap','stop','deadline','open'])
        writer.writeheader()
        writer.writerows(strategy.trace)
        contents['trace.csv']=trace.getvalue()
        if set(contents)!=FILES:
            raise ValueError('Unexpected native outputs.')
        fills = [{k:t[k] for k in ('side','entry_time_utc','exit_time_utc','entry_fill_price','exit_fill_price',
                                  'exit_reason','net_pnl')} for t in csv.DictReader(io.StringIO(contents['trades.csv']))]
        if len(fills) != native['summary']['trades_taken'] or len(fills)>len(spec['days']):
            raise ValueError('Native trade count exceeds the daily limit or disagrees with the report.')
        summary = dict(native['summary'], **written, decision_count=len(strategy.trace),fills=fills,
                       submissions=[r for r in strategy.trace if r['action']!='no_signal'],
                       reconciliation=native['reconciliation'])
        return dict(summary=summary,artifacts=contents)


def stage(directory,checkpoint,session):
    contents = checkpoint.get('artifacts',{})
    if contents:
        if (set(contents)!=FILES or json.loads(contents['definition.json'])!=session['recipe']['definition']
                or json.loads(contents['native.json'])['run_metadata']['definition_sha256'] !=
                session['recipe']['definition']['definition_sha256']):
            raise ValueError('Native recipe binding changed.')
        for name,content in contents.items():
            (directory/name).write_bytes(content.encode('utf-8'))
