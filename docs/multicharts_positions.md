# Historical MultiCharts .NET 17 position evidence

The current [independent Trade audit](independent_trade_audit.md) runs inside AlphaQuest.
It needs no SDK position writer, second VM or audit charts. This page describes the
older file format and how to use evidence that already exists. The read-only retained
order reader remains separate from expected-trade generation.

## Safety boundary (supersedes earlier launcher instructions)

Do not open audit charts on a broker-capable installation. Existing copies remain dangerous even with
a blank account. Have the operator review their trading state, orders and exposure independently.
The portal never closes them. The [vendor automation guide](https://www.multicharts.com/trading-software/index.php?title=Advanced._AutoTrading)
describes broker execution and historical position assignment. Paper profile selection is mutable.
An audit-only signal suppressing Send during automation would still depend on callback ordering,
pending historical orders, native protection, synchronization and the installed build. Removing Send
entirely would lose historical fills. The observer can reject output but cannot veto another study.
No supported immutable per-chart broker lock was established.

The portal therefore denies SDK workspace launch, targeted refresh and legacy Excel automation,
including with old environment switches. A disabled file extension reduces accidental opening only.
The isolated fixture checks prove launch denial and rejection of AT evidence. They do not qualify
a broker firewall, paper execution or already running studies.

## Reuse of existing evidence

Daily imports read the saved configuration and approved minute sources. They do
not stage an audit workspace, operate desktop windows or wait for studies. The
advanced disabled bundle is an explicit historical download only. Keep existing
files private and unchanged. Earlier workspace inspection findings below are dated.

If replay cannot produce a history, a validated local snapshot may supplement the
comparison. Its source label stays **MultiCharts SDK positions**. For one-time
numerical qualification use a preserved historical copy in the reviewed archive
and independently verify its original SDK key, settings, series, code and data
under the [reference procedure](independent_trade_audit.md#qualifying-a-configuration).
A file written by a running study cannot prove live order submission or isolation.

The installed source digest covers the individual `<signal>.Strategy.CS` file under
`%PROGRAMDATA%\TS Support\MultiCharts .NET64\StudyServer\Techniques\CS` when readable.
The repository digest covers the checked-out .cs file. Legacy SDK keys exclude dependencies,
unsaved edits, loaded assemblies and the isolated calculation host. Independent replay
also fingerprints dependencies. At first inventory an exact original SDK key can
supply provisional evidence only. A later change cannot borrow that earlier history.
The **Check charts** view reports the current key separately.

On December 22, 2026 a read-only inspection found four supported saved charts, all unpinned.
All four installed signal source files differed from the checkout and the earlier keys had
readable histories. The repository observer compiled to a temporary file against installed
SDK references. No study was deployed, and there was no paper round trip, runtime AT test or
broker-isolation qualification. The earlier runtime observations below predate the launch block.

## Recovery and interpretation

- The legacy signal wrote tab-separated AQPositions1 files under
  `%LOCALAPPDATA%\AlphaQuest\ExpectedTrades\<fingerprint>.aqtrades`.
  A missing or stale file is a coverage gap. Never open or refresh the study to
  repair the gap. The portal checks chart key, settings, series, times and totals.
- Reopen a saved audit and choose **Recalculate this window** to reuse its retained orders with fresh expected history. Only the available warmup and chart range can be rebuilt. Corrected historical data or a different warmup can change modeled fills. Original saved reports retain the exact input snapshot and hash. The JSON download contains the raw tab-separated text at `evidence.performance.books[].positions`.
- If a local SDK file is missing, Import and Recalculate can recover the exact snapshot from a
  previously saved local audit. The catalogue indexes only validated local SDK evidence gathered
  after this update. Recovery requires a confirmed matching deployment and chart key, a valid
  digest and coverage of the requested interval. It never substitutes for a present study error
  or a stale file. Uploaded reports and earlier provisional SDK keys cannot seed this index.
  Expand **Report coverage and source evidence** to see the source audit download. The new audit
  recalculates attribution under the confirmed times and preserves the original audit.
- A chart with no validated history has unknown expectations. An empty, validated interval means zero simulated executions. A stale chart covers only the time actually supplied. During market closures the last completed bar may precede the cutoff. Unsynchronized series, invalid or duplicate legs, partially closed simulated trades with uncertain pairing and inconsistent totals need review. Use the Excel fallback where appropriate. Actual partial fills are checked against the simulated quantity.
- A simulated execution is a model result. It cannot prove a live submission, an unfilled resting order or the precise broker timestamp. Cancelled unused brackets have no simulated fill. Actual executions come from retained MultiCharts orders. Mirrored followers use historical routing allocations and leader events. A chart's current settings alone cannot establish that automation was enabled at a particular time. The study cannot attest to the installed binary, unsaved edits, market data completeness or identical simulation assumptions. Verify these on paper.

## VPS observations on December 19, 2026

The installed v17 signal generated readable histories on four trading-disabled copies for Twin Continuation, Relative Strength, Overnight Bias ORB and Noise. The last calculated bar was December 18 at 5 p.m. Eastern. The Relative Strength entry and exit on December 14 agreed with the saved Excel export. Across the full overlapping history, 16 executions agreed, 6 appeared only in the SDK history and 14 only in Excel. The histories had different starting dates. The cause of the differences remains unverified. This check does not establish full parity or continued refresh after market reopening.

If the configuration catalogue predates SDK support, AlphaQuest can reuse the current snapshot for an old chart identifier only after checking the legacy fingerprint, chart metadata and exact saved template. A first observation inside the requested interval can leave earlier comparisons provisional. No missing or unexpected execution is inferred for that earlier period. An explicitly confirmed date still limits the comparison. A contract change during a week can require separate dated mappings.

## VPS check on December 21, 2026

The on-demand launcher opened a separate combined workspace. All four charts advanced to the requested cutoff within about 20 seconds. The MultiCharts log showed Auto Trading off for each chart. A second inspection recognized the existing process. The updated refresh study compiled against the installed SDK. Its targeted timer and recalculation behavior were tested with a simulated chart and still require observation in MultiCharts after upgrading. This check did not establish execution parity.

### Follow-up on the installed refresh study

With Auto Trading off, the single-study upgrade was compiled in MultiCharts .NET 17 Study Editor. The initial build consumed the request but caught the SDK exception that restarts calculation. The corrected build lets that exception reach MultiCharts. A deleted request file alone does not verify a refresh. Check that the snapshot was rewritten and its last completed bar is valid.

In the corrected build, a request for Noise alone rewrote just its snapshot in 5.08 seconds between bar closes. A separate qualification run required fresh writes for all four already-current charts through the normal workspace helper. It completed in 6.86 seconds. All four files had newer write times and identical content, with 112 simulated executions for Twin Continuation, 30 for Relative Strength, 38 for Overnight Bias ORB and 70 for Noise across their available histories. No requests remained. This verifies on-demand recalculation on the installed charts. It does not establish recovery from a disconnected feed or agreement with broker fills.
