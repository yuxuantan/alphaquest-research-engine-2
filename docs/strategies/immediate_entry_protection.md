# Entry-fill protection revision — 2026-12-08

Completed verification: **554 regression tests, two browser journeys and nine
compiled C# harnesses passed**. Exact commands, source hashes and results are
saved in [validation.json](../evidence/immediate-entry-protection-20261208/validation.json).
The regression run has one existing Starlette/httpx deprecation warning.

VWAP Pullback ADX and Relative Strength now activate their existing enabled
SL/TP on entry fill, including the remaining entry-bar path. Both strategies
already know their exit rules before entry, so waiting for the entry bar to
close supplies no required information. This is an intentional numerical change;
it can change entry-bar exits, later position-dependent signals and results.

| Strategy | AlphaQuest | MultiCharts .NET |
| --- | --- | --- |
| VWAP Pullback ADX | Precommitted `EntryProtection` with absolute signal-price stop/target, on both ordinary and controlled entries | Submit SL/TP with the market entry, linked to that parent by `OrderExit.FromEntry`; renew the same objects with the held quantity |
| Relative Strength | Freeze prior-RTH distances before entry; resolve enabled legs from the actual fill, with outward tick rounding | Prepare per-contract native `GenerateStopLoss`/`GenerateProfitTarget` before the next-open entry; renew frozen amounts without duplicate named exits |

VWAP keeps its pivot/pullback anchors across entry gaps. It does not replace
them with distances measured from the fill. Relative Strength keeps its
independently disabled legs, including target-only and neither; enabled legs
require a positive prior RTH range before entry is admitted. Its controlled
native sizing/session capability remains unsupported. The other four registered
strategies are unchanged: no invented stop or target is added to their rules.

The C# signals keep IOG disabled and retain their completed-close signal logic.
VWAP followers receive the frozen bracket on their own confirmed fills.
Relative Strength followers receive their own fill-relative bracket.
For API semantics see MultiCharts' [Orders](https://www.multicharts.com/trading-software/index.php?title=Orders)
and [Special Orders](https://www.multicharts.com/trading-software/index.php?title=Special_Orders).
Local host doubles verify code submissions, parent identity, quantities and
native special-order amounts; they do not certify the proprietary installed
host, broker acceptance, partial-fill execution or live latency.

The shared protection contract now supports a target-only plan. Version 2
decision evidence records `bracket_submission` with `entry_fill_protection`
at the actual fill instant, before its exit. Ordinary holding-close submissions
retain `strategy_bracket_next_observed_bar`. The v1 reader and its original
header/validation remain available. Initial-stop metadata alone still does not
assert an active order. No old reports or original reference `.pl` files are
rewritten. Current execution/strategy identities change normally; frozen-source
guards are retained rather than bypassed. Existing saved-trade prop reports
retain their separate model assumptions and identities.

## Inspect the normal-product evidence

[Saved observations and checksums](../evidence/immediate-entry-protection-20261208/observations.json)
cover four **synthetic** sources passed through existing upload, backtest,
durable reopen and export APIs. Each case contains the exact uploaded CSV,
request, report, trades and execution decisions. No separate product screen or
result store was added.

| Case | Hand-calculated outcome, one NQ contract | Expected net | Entry and exit UTC |
| --- | --- | --- | --- |
| VWAP long target | `(130 - 115.25) × 20 - 2` | +293 | 2026-01-05 15:02 |
| VWAP short stop | `(84.75 - 110.25) × 20 - 2` | -512 | 2026-01-05 15:02 |
| Relative Strength long target | `(20,120 - 20,100) × 20`, zero costs | +400 | 2025-12-01 15:01 |
| Relative Strength short stop only | `(19,900 - 19,912) × 20`, zero costs | -240 | 2025-12-01 15:01 |

VWAP costs are one tick of adverse slippage for market/stop orders and $1 per
contract per side. Its long two-touch fixture visits the nearer High first;
its mirrored short-stop fixture visits the nearer High first and stops before
the Low. Relative Strength's prior eligible range is exactly 20, making its
SL/TP distances 12/20. These are modeled OHLC paths, not measured tick ordering
or evidence of strategy profitability.

To reproduce in the portal:

1. Open a case directory under the evidence link, then upload its
   `SYNTHETIC-source.csv` as a clearly named synthetic NQ dataset. Set tick
   size 0.25 and point value 20. Use UTC for VWAP and America/Chicago for
   Relative Strength, as recorded in the report's dataset settings.
2. Open Backtests, choose that strategy and dataset, and enter the parameters,
   IS/OOS dates and costs in that case's `request.json`. Dataset IDs are local;
   use the newly uploaded dataset. The reserved synthetic OOS is not assessed
   or claimed untouched research evidence.
3. Run the backtest, open the saved report, and download Trades CSV and Entry
   decision evidence. Confirm the table above, equal entry/exit timestamps and
   the fill-time bracket event preceding `trade_close`. The stop-only case
   must have no target. Reload and reopen the same saved report.
4. For MultiCharts, compile the changed C# signals using the existing
   [installation instructions](../../multicharts/README.md), in an isolated
   paper/replay chart with matching data, symbol settings and costs. Keep IOG
   off. Enable validation and inspect the prepared bracket before the entry;
   use the order tracker and exported trades to verify fill-time activation.
   Reconcile long/short, gaps, optional legs and quantities before claiming
   installed-host parity. No Windows chart or deployment was changed here.

To regenerate API evidence in a new isolated directory:

```sh
PYTHONPATH=.:tests .venv/bin/python tests/review_immediate_protection.py \
  --output /tmp/aq-immediate-product-NEW
```

No server is started by this script. Browser tests use temporary servers and
shut them down in teardown. Earlier evidence directories are preserved.

## Automated verification

`tests/test_immediate_strategy_protection.py` supplies independent arithmetic,
entry-bar exits, long/short symmetry, stop-only/target-only/disabled legs,
outward rounding, market/stop gaps, both-touched OHLC paths, actual tick fill
instants, evidence validation and historical v1 reading. The affected existing
tests cover calendars/session exits, default parameters, prepared/full native
parity, account floors, saved-trade policies, portfolio execution and source
identity guards. EOD fixtures explicitly leave the entry-bar bracket untouched
so they continue testing session liquidation rather than an earlier target.
The portfolio inactivity regression explicitly enables its existing optional
`lucid_inactivity_enforced` setting; its production default remains off.

```sh
.venv/bin/python -m pytest -q tests/test_immediate_strategy_protection.py \
  tests/test_immediate_multicharts.py tests/test_vwap_pullback.py \
  tests/test_relative_strength.py tests/test_native_decisions.py \
  tests/test_native_event_preparation.py tests/test_inferred_session_close.py
ALPHAQUEST_TEST_BROWSER_CHANNEL=chrome .venv/bin/python -m pytest -q \
  tests/test_campaign_mechanics_browser.py::test_relative_strength_explanation_paired_source_and_default_mechanics \
  tests/test_campaign_mechanics_browser.py::test_orb_vwap_external_calendar_is_optional_in_backtest_setup
.venv/bin/python scripts/check_multicharts_mirroring.py \
  --output /tmp/aq-immediate-mirroring-NEW --dotnet /path/to/dotnet
```

The C# checks compile the actual sources as C# 5, exercise validation on/off,
warm-up and holiday gates, causal ES alignment, independent optional legs,
NQ/MNQ point values, quantities, entry gaps and frozen-distance renewals. The
larger mirroring check also exercises routing, native-order capture, OCO,
recovery guards and unchanged sibling signals. Use the saved validation
record in this evidence directory for the exact completed commands/results.
