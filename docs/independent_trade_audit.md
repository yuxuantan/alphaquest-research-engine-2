# Independent Trade audit

## Feasibility, 22 December 2026

Fetched main at 3cd940b. Read-only discovery found four unpinned Live charts.
All use Rithmic CME Default exchange-time trade bars. The existing catalogue
already captures chart inputs, broker mappings, series, rolling ranges, model
blocks, installed and repository file digests, observations and corrections.
A workspace cannot establish the actual deployment time, restart state, resolved
default session, historical data revisions, loaded assembly or live connectivity.

| Strategy | Chart and initialization observed | Available reference | Readiness before implementation |
|---|---|---|---|
| Relative Strength | 1m MNQ + MES, 100 days | December workbook, 15 round trips and separate SDK snapshot | Need both synchronized dated series. C# can use older Data2, Python requires exact alignment |
| Noise | 15m MNQ, 30 days | SDK, 35 closed | Need minute data. Magnifier off differs from minute path |
| Overnight Bias ORB | 15m MNQ, 70 days, 250 bars back | SDK, 19 closed | Same path issue. Convert Central inputs to Eastern |
| Twin Continuation | 1m MNQ, 210 days, 5 bars back | SDK, 56 closed | Need dated bars and OCO/entry protection verification |
| VWAP Pullback ADX | absent from Live | archived 2021–24 NQ workbook, 472 closed | Retest the historical scope only |

All five installed Strategy.CS files differ. Checkout adds AuditBrokerSymbol,
ExecutionMaxGapTicks, picker changes, entry guards and decision context.
Twin also guards breakout parents and cutoff exits. Historical behavior needs
independent checks even where guards target realtime. Existing synthetic
strategy and C# fixtures and the earlier VWAP comparison cannot certify these
installations. A written SDK file does not establish current trading status.

The local dataset library and Downloads contain the same historical NQ export
ending July 2026. No suitable dated MNQ/MES pair, local Sierra archive or
independently authorized feed was identified. The installed PLTypes/PLStudiesProxy
XML describes DataLoader and subscription requests without establishing safe
out-of-process, cache-only operation. Do not invoke them or read vendor databases.
The [vendor ASCII Export Scheduler](https://www.multicharts.com/trading-software/index.php?title=ASCII_Export_Scheduler)
can publish stored quotes to files. A pre-authorized export or equivalent
read-only archive is the preferred interface. The [download scheduler](https://www.multicharts.com/trading-software/index.php?title=Historical_Data_Download_Scheduler)
can replace data and is excluded. No schedule or production settings were changed.

## Plan and acceptance criteria established before comparison

1. Read exact, authorized minute archives or existing dataset bytes. Reject
   substitutions, incomplete coverage, invalid clocks and unmatched secondary bars.
2. Bind strategy contracts to typed Parameters and saved model settings.
   Invoke StrategyDefinition.create and execution.execute without changing
   research owners. Capture open and pending state before EOF liquidation.
3. Compare ordered independent SDK or Excel historical legs, including open
   positions. Require nonempty evidence, equal counts, trade IDs, roles, order
   names (including exit reason), sides, whole quantities, exact UTC bar labels,
   tick-aligned equal prices and exact gross cash from the same multiplier.
   Next-open display time is separate from the reference close label.
   Reject different ranges or unverified source, session and execution assumptions.
   Preserve discrepancies. No broker fills enter qualification or simulation.
4. Version evidence by calculation scope. Apply confirmed catalogue intervals,
   reuse retained-order reconciliation, separate automation and follower evidence.
5. Surface gaps and detailed evidence in Trade audit, preserve downloads,
   benchmark saved windows, verify isolated Chrome journeys and document onboarding.
