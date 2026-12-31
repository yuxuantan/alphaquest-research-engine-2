# Event Stack

**Status on 31 December 2026** — Implemented in [AlphaQuest](../../alphaquest/strategies/event_stack.py)
and [MultiCharts .NET](../../multicharts/signals/event_stack/OFB_EventStack_Signal.cs).
Two overlapping MNQH7 runs matched in the actual MultiCharts .NET historical
engine and AlphaQuest. The original PowerLanguage run, continuous-contract
history with full warmup, production routing and a paper round trip remain
unverified.

## Instrument support

Event Stack uses the chart or dataset's tick size and point value. The strategy
accepts one-minute instruments with valid fixed price increments and positive
point values. It rounds the rebound buy stop up to the instrument's next tick.
Stop, target, breakeven and trailing settings remain in price points and must
be multiples of that tick. The default quantity remains six whole units.
There is no automatic sizing conversion. Review quantity, point distances,
costs and session times for each instrument. Protection starts after the entry bar.

In MultiCharts select `OFB_EventStack_Signal` for the updated build.
`AQHist_EventStack_1231` is the earlier MNQH7-only data capture study.
The updated signal accepts aliases such as `NQ TIP` for historical charts.
Live futures require an explicit unexpired dated contract and a verified
broker mapping. Non-futures require an exact match among chart, catalogue
and broker, including product category, price metadata and any option terms.
Ambiguous, synthetic or unsupported mappings cannot pass the entry guard.
The installation uses single-account routing. Mirroring remains disabled.

The event calendar and trading hours still follow the original Chicago schedule.
AlphaQuest uses reviewed session closes for recognized NQ and MNQ symbols.
For other symbols, including aliases, v3 uses timed exits and the last observed
bar of a completed Chicago session when a later session confirms the boundary.
It does not infer an exchange calendar from the symbol. Align the MultiCharts
session template before comparing results. Continuous markets and instruments
with different session breaks can have different exits. Automated independent
Trade audit retains its own dated NQ/MNQ data requirements.

Synthetic checks cover NQ TIP and a 0.01 tick. The historical results below
are specific to MNQH7. No broker execution on other products was verified.

## Installed v7 build on 31 December 2026

Study Editor saved and verified `OFB_EventStack_Signal` with the existing
`AQOrderMirrorRuntime_27c1c6c8e0dc` Function dependency. Only the signal was
installed. No chart, account, trading control or shared library was changed.
The compiled assembly includes the signal and its local v7 adapter. Assembly
inspection cannot establish which study a running chart has loaded.

The repository signal targets the newer shared API. To reproduce the exact
v7 source from the repository root, choose a new output directory and run

~~~powershell
.\.venv\Scripts\python.exe scripts/build_event_stack_v7.py build/event-stack-v7-rebuild
~~~

Use the generated `OFB_EventStack_Signal.cs` for this installation. Its
[adapter](../../multicharts/signals/event_stack/EventStackV7.cs.txt) delegates
order creation, submission, decision scopes and native exit recording to v7.
The [builder](../../scripts/build_event_stack_v7.py) includes the current
execution guard and audit recorder in the study. The adapter checks the
v7 feed's internal `CurrentForReview` property and rejects other runtime
versions. Rebuild and verify against the appropriate API if the router changes.
The guard tracks Event Stack instances in the same study assembly. It cannot
attribute other strategies' exposure on a shared account and contract.
Unreconciled positions can block entries.

The live rebound guard now observes the active setup level so it can distinguish
an existing level at activation from a fresh buy stop. No short level is used.
The earlier MC runs predate this change. An offline order check using the
updated canonical signal still supports the 161 and 154 stored executions.
Real-time execution, entry gating, order cancellations and stop resizing
after partial fills remain unverified with this build.

Use Chicago close labels and five leading bars. The instrument support
section above supersedes the original MNQ-only build.

## Historical comparison on 31 December 2026

MultiCharts .NET 17 ran an isolated copy of the saved Backtest workspace for
each period. The chart used cached Rithmic CME MNQH7 one-minute trade bars,
exchange time, five leading bars, the default six contracts and zero costs.
Auto-trading and mirroring were off. Both runs finished flat.

| Observed range in Chicago time | Bars | Entries | Closed portions | Matched executions | Gross USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Jan 27 10:20 through Dec 29 16:00 | 72,297 | 64 | 97 | 161 of 161 | 7,824 |
| Jun 1 13:09 through Dec 30 16:00 | 73,639 | 61 | 93 | 154 of 154 | 5,391 |

The periods overlap. The results measure execution agreement and cannot
establish live performance. Early prints were sparse, including multi-day gaps.
The historical signal `AQHist_EventStack_1231` retained the C# calculations
and used the native order factories and send methods directly, with guards
against trading and real-time operation. It recorded chart OHLC and the
platform's closed trade pairs from `StrategyInfo.Signals`. A separate offline
check fed the actual fills to the checked-out signal using test doubles and
verified that its orders supported each fill. That check bypasses live guards.

The comparison joined the partial entry allocations to their common fill,
kept every exit and checked the ordered labels, sides, types, times, prices,
quantities and gross cash. The first AlphaQuest replay matched every entry
but carried six positions past the last available bar of the session, producing
$13,860 gross. Execution v2 reproduces historical `GenerateExitOnClose` at
the last observed price once a later session confirms the boundary. It uses
no next-session price and leaves a truncated final session unresolved.
This retrospective fill assumption is unavailable in real time.

The separate QuoteManager export omitted the 16:00 CT bar on Dec 29 and
Dec 30. All shared OHLC values matched. Replaying the archive without filling
those gaps yielded identical executions in each period. The local evidence
is in `build/event-mc-0431`, with the initial discrepancy in `baseline` and
the two final comparisons in `Jan-Dec` and `Jun-Dec`. The raw chart data
and reports stay outside version control.

## Run a historical comparison

1. Use the same authorized minute history on each side, with the same first
   and last bar, timezone, session template, contract rolls, adjustments and
   prices. Include at least one year before the evaluation period inside both
   calculation ranges. Save the bar export and record its SHA-256. Keep private
   data outside Git. A continuous series and a single dated contract have
   different histories. The automated Trade audit requires exact dated sources.
2. In AlphaQuest use **Strategy Validation → Event Stack → New validation study**.
   Set the instrument's tick size and point value (0.25 and 2 for MNQ). Supply full-session one-minute
   OHLC, with the timezone that labels the file. Use identical calculation dates
   within the declared historical sample. Keep Max Bars Back at 5. Start with
   zero slippage and commission for the gross comparison. Download the report
   JSON and trades CSV for the same run.
3. Build the signal package from the repository root. This compiles offline.

   ~~~powershell
   .\scripts\build_multicharts_signal_audit.ps1 -Python .\.venv\Scripts\python.exe
   ~~~

   Use only an isolated historical installation with automated trading off.
   Follow the [shared runtime and wrapper instructions](../multicharts_trade_audit.md#install-on-an-isolated-paper-workspace).
   Use the package's matching runtime, Function and `OFB_EventStack_Signal.cs`.
   The compile-check DLLs are build artifacts. Leave followers empty, preview
   and mirroring off. Keep any existing production installation untouched.
4. For the original MNQ comparison use one Data1 one-minute chart with Chicago close labels, 17:00–16:00 CT
   Globex sessions, manual Max Bars Back 5, intrabar order generation and Bar
   Magnifier off, no pyramiding, and the supplied defaults including six contracts.
   Check limit touch and opening improvement settings. Save the MultiCharts .NET
   historical Strategy Performance Report as XLSX with Settings, List of Trades
   and Trade Analysis. Export the original PowerLanguage run independently.
5. For the C# workbook and the AlphaQuest downloads, run this from the checkout
   with actual local filenames and a new output path.

   ~~~powershell
   .\.venv\Scripts\python.exe -m scripts.compare_event_stack report.json trades.csv EventStack.xlsx comparison.json
   ~~~

   The [diagnostic](../../scripts/compare_event_stack.py) reads JSON or gzip,
   reconciles completed quantities and gross cash, joins AlphaQuest partial
   exits to their common entry, and compares ordered legs using Chicago bar
   labels converted to UTC. Inspect `rows`, `differences`, `issues`, counts,
   gross totals and file hashes. Expect a nonempty comparison with identical
   ranges, no open trades or differences and equal gross cash. A changed price
   must show a difference. Differently grouped workbook rows or time conventions
   need investigation. The SDK snapshot reader rejects split exits, so use Excel.
6. Compare the original PowerLanguage history independently, including all named
   entry and exit legs, directions, quantities, fill prices, bar labels and gross
   cash. The diagnostic accepts the maintained C# workbook format only. It cannot
   prove chart settings, loaded study identity, source equivalence or paper fills.
   Review the complete histories, especially the first divergence, before
   interpreting the period after warmup. Never offset timestamps or discard
   unmatched rows to obtain a match.

The source specifies $0.80 commission plus $0.50 slippage per contract per
side. To model that as a **flat cash charge**, enter $1.30 per side and zero
slippage ticks in a separate run. Six contracts cost $15.60 round trip. This
preserves gross price levels. AlphaQuest one-tick slippage changes the entry
price and fill-relative levels and exempts limit fills. Check how the original
report accounts for slippage before comparing net figures.

## Execution details to inspect

- At 17:05 CT check FOMC then Monday. The Monday trend test permits entries
  before the requested number of closes exists. At 08:30 check the third Friday
  short or a long after the previous observed third-Friday session. Each window
  is consumed even if occupied. The source's holiday exclusions are literal.
- Cash bars close strictly after 08:30 through 15:00. An unfinished range
  finalizes at the next session. Wilder ATR starts with the first true range.
  A default rebound needs more than 14 ranges, a close in the bottom 40%,
  and a dip to the prior cash close minus 0.4 ATR rounded up to a tick.
  A fixed entry has priority. A reclaim orders next open, otherwise the buy
  stop lasts one bar. The last default decision is at 12:59 CT.
- **There is no stop or target on the entry bar.** The initial stop is 60
  points from entry. The first target takes three of six off at 60 points.
  Subsequent bars can lock in 25 points at 100 or trail 150 behind the best
  price from 200 onward. The entry bar's extremes do not tighten the stop.
  The model assumes the remaining position keeps its stop after TP1, including
  within that minute. It visits the extreme nearer the open first, low on ties.
  Verify competing exits and actual stop resizing independently in MultiCharts.
- FOMC exits on the first observed daytime close at or after 12:55. The other
  cutoff is 15:10. The scheduled close backs up timed liquidation. The historical
  engine also settles sparse completed sessions as described above. The study
  retains its new-session safety exit. Missing prices can hide fills. AlphaQuest
  rejects a history ending with an open position. Its reviewed MNQ calendar
  with the local extension covers 2019-05-06 through 2026-12-31. The supplied
  tentative 2027 FOMC list ends in November and does not extend that coverage.
- A partial exit is one closed trade row in AlphaQuest. The equity CSV adds
  closed-leg net. Per-bar equity marks the remaining quantity. Native and
  saved-path prop sizing are disabled. Changes to shared execution files can
  require fresh checks of previously frozen packages. Prior reports stay intact.

## Reproduce the offline checks

~~~powershell
.\build\audit-312\Scripts\python.exe -X utf8 -m pytest -q -s tests/test_event_stack.py
~~~

The [fixture](../../tests/test_event_stack.py) and [C# host doubles](../../tests/multicharts_event_stack/Program.cs)
use synthetic, deliberately sparse bars. The host double feeds the actual
signal, independently fills unambiguous orders and rejects competing levels.
Expected signals include `OPEX-`, `MON+`, `POST+`, both rebound variants and `FOMC+`.
The separate API example exits a long at 1,060 and 1,020 from 1,000, three
contracts each. Gross is $480, net $464.40 after the flat cash charge. These
examples test implementation behavior only.

Before considering deployment, verify a paper entry and complete exit on
an independently isolated account. Inspect the actual contract, quantity,
working stop after the entry close, three-contract TP1, remaining stop,
cancellations, final flat position, absence of working orders and fill alerts.
Keep the chart, paper records and both histories for review. No production
chart, account or trading control is needed for the offline checks.
