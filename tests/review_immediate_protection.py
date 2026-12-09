"""Save synthetic normal-product backtests with independent entry-bar outcomes.

PYTHONPATH=.:tests .venv/bin/python tests/review_immediate_protection.py --output /tmp/aq-protection-NEW
Creates an isolated library, uses existing upload/backtest/export APIs, and starts no server.
"""
import argparse
from dataclasses import asdict
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path

from alphaquest.app import create_app
from alphaquest.reporting import json_value
from research_fixtures import ResearchClient, declaration
from test_inferred_session_close import csv_bytes
from test_vwap_pullback import bar, parameters, scenario
from test_relative_strength import Parameters as RSParameters, product_fixture


def review(output):
    output.mkdir(parents=True, exist_ok=False)
    rows = scenario(short=True)
    rows[122] = bar(123, 9, 2, '85', '111', '58', '84')
    rs_target, start, end, oos = product_fixture()
    rs_stop, _, _, _ = product_fixture(-1, 'stop')
    cases = [
        ('vwap-long-target', 'vwap_pullback_adx', csv_bytes(scenario()), 'UTC', parameters(), 1, '1', '293', 'long', 'take_profit', '115.25', '130'),
        ('vwap-short-stop', 'vwap_pullback_adx', csv_bytes(rows), 'UTC', parameters(trade_longs=False,trade_shorts=True), 1, '1', '-512', 'short', 'stop_loss', '84.75', '110.25'),
        ('relative-long-target', 'relative_strength', rs_target, 'America/Chicago', RSParameters(), 0, '0', '400', 'long', 'take_profit', '20100', '20120'),
        ('relative-short-stop-only', 'relative_strength', rs_stop, 'America/Chicago', RSParameters(tgt_frac=D(0)), 0, '0', '-240', 'short', 'stop_loss', '19900', '19912'),
    ]
    observations = []
    with ResearchClient(create_app(output/'library/datasets.sqlite3')) as client:
        for name, strategy, raw, zone, params, slip, fee, net, side, reason, entry, exit_ in cases:
            directory = output/name
            directory.mkdir()
            uploaded = client.post('/api/datasets', params=dict(filename=name+'.csv', name='SYNTHETIC '+name,
                symbol='NQ', source_timezone=zone, tick_size='.25', point_value='20'), content=raw)
            assert uploaded.status_code == 201, uploaded.text
            dataset = uploaded.json()
            split = (dict(mode='dates',is_start=start,is_end=end,oos_start=oos,oos_end=oos)
                     if strategy == 'relative_strength' else declaration(dataset['id']))
            request = dict(dataset_id=dataset['id'],strategy_id=strategy,
                strategy_parameters=asdict(params),sample_split=split,reuse_results=False,
                execution_settings=dict(initial_capital='10000',slippage_ticks=slip,commission_per_contract_per_side=fee))
            request = json.loads(json.dumps(request, default=json_value))
            response = client.post('/api/backtests', json=request)
            assert response.status_code == 201, response.text
            report = response.json()
            prefix = '/api/backtests/'+report['id']
            assert client.get(prefix).status_code == 200
            assert D(report['summary']['total_net_pnl']) == D(net)
            trades = client.get(prefix+'/trades').json()['items']
            trade, = trades
            assert (trade['side'],trade['exit_reason'],D(trade['entry_fill_price']),D(trade['exit_fill_price'])) == (side,reason,D(entry),D(exit_))
            assert trade['entry_time_utc'] == trade['exit_time_utc']
            for kind, filename in [('trades','trades.csv'), ('report','report.json'), ('execution_decisions','execution_decisions.jsonl')]:
                exported = client.get(prefix+'/exports/'+kind)
                assert exported.status_code == 200, exported.text
                (directory/filename).write_bytes(exported.content)
            source = client.get('/api/datasets/'+dataset['id']+'/csv')
            assert source.status_code == 200
            (directory/'SYNTHETIC-source.csv').write_bytes(source.content)
            (directory/'request.json').write_text(json.dumps(request,indent=2)+'\n')
            decisions = [json.loads(line) for line in (directory/'execution_decisions.jsonl').read_text().splitlines()]
            activation, = [v for v in decisions if v.get('reason') == 'entry_fill_protection']
            assert activation['timestamp_utc'] == trade['entry_time_utc'].replace('+00:00','Z')
            observations.append(dict(case=name, source='SYNTHETIC', expected_net=net, actual_net=trade['net_pnl'],
                expected_entry=entry, expected_exit=exit_, expected_reason=reason,
                entry_and_exit_time_utc=trade['entry_time_utc'], run_id=report['id'],
                execution_assumption=report['execution_assumption'],
                files={p.name:sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()}))
    (output/'observations.json').write_text(json.dumps(dict(
        scope='Synthetic normal-product upload, backtest, durable reopen and downloads; no strategy-edge or installed-MultiCharts qualification.',
        observations=observations),indent=2)+'\n')
    print(json.dumps(observations,indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    review(parser.parse_args().output.resolve())
