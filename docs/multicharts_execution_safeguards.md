# MultiCharts execution safeguards | December 16, 2026

**Staged for paper verification.** The source, Windows SDK compilation and
offline incident tests cover the five OFB chart signals. No installed workspace,
account, broker mapping or trading state was changed by this build. Prior
mirroring qualifications do not certify this version.

## If MultiCharts and the broker disagree

Check positions and working orders directly at the broker for every affected
account and exact contract. Check every chart sharing the contract. Two active
strategies can hold offsetting positions even when the broker net is zero.
Treat every unresolved difference as requiring intervention.

The native **Cancel Orders** and **Close Position** dialogs are separate.
If the broker is confirmed flat, every strategy is accounted for and the
remaining orders are confirmed unwanted, cancel those orders and verify their
terminal states. **Decline Close Position on a confirmed flat account.** That
command can send another market order. The study cannot intercept the dialog,
change MultiCharts' internal position or prevent the platform's own
cancel/replace logic. Do not remove protection from a real open position.
If ownership or exposure is uncertain, keep entries paused and contact the
broker's trading desk.

## What the guard checks

- The primary chart must name an explicit, unexpired future. History and real-time
  symbol, exchange and feed must agree. The resolved broker contract must be
  the same contract or the same-expiry NQ to MNQ pair. The guard reads saved
  mapping and catalogue metadata through the existing SDK resolver. It never
  edits mappings. For the incident, an NQ alias or March NQ mapped to December
  MNQ blocks entries. Use dated symbols on both sides and review every rollover.
  See [MultiCharts symbol mapping](https://www.multicharts.com/trading-software/index.php?title=How_to_Set_Up_Symbol_Mapping).
- Each chart uses a private broker quote subscription. Both bid and ask must
  be within **ExecutionMaxGapTicks** of the primary bar close. The initial
  value is 16 ticks (4 NQ points), adjustable from 1 to 100. An invalid setting
  blocks entries. Quote age is limited to two seconds by local receipt time,
  with the existing 250 ms SDK drain limit. Slow callbacks can skip trades.
  Use Chicago time and close-labelled bars. A clock difference over one minute
  blocks entry. These checks cannot eliminate moves between decision and fill.
- Auto Trading suppresses entries during historical initialization and on the
  first verified real-time closing bar. Twin remembers the high and low already
  present at activation and while holding. A new breakout requires a different
  level on that side. Sell stops must be below bid and buy stops above ask.
  A crossed level is discarded. Filtering precedes entry brackets and follower
  requests. [Rithmic stop conversion](https://www.multicharts.com/trading-software/index.php?title=Rithmic_01_Broker_Profile)
  explains why an already triggered stop can otherwise execute immediately.
- New entries stop from 15:44 through 16:59 Chicago time and on the last
  chart-session bar. At 15:44 CT (16:44 Eastern) a held Twin breakout uses its
  existing close order one minute ahead of the default 15:45 exit. Earlier
  configured exits still apply. This fixed buffer targets the observed RMS
  cutoff. Review shortened sessions, provider limits and holidays separately.
  The exit requires a calculation and broker acceptance. Backtests outside
  Auto Trading keep the original rules, so automation and backtests can differ.
- A shared in-memory book adds together each chart's strategy-attributed
  position by primary profile, account and dated contract. Each must agree with
  its chart. Compare the sum with both broker views. A peer sample older than
  two seconds or inconsistent readings block entry. A confirmed net discrepancy
  lasting one second latches a halt. A manual execution, existing working order
  at startup or reload, manual working order, or rejection also latches a halt.
  A cancelled protective exit with no matching working replacement for two
  seconds while held blocks new entries. Matching uses native source identity,
  side, category and quantity. It does not certify price or guarantee fills.
- Quote faults leave held exits available. If only one registered strategy was
  open, the broker views now agree it is flat and a newly observed manual
  execution offsets its entire previously reconciled position within ten
  seconds, the guard stops that chart's further signal decisions. A partial
  close, missing manual flag, missed event or ambiguous ownership cannot prove
  the position was closed. Existing protection can still be active or renewed.
  Check the broker immediately. The guard sends no corrective trades or direct
  cancellations. It cannot withdraw an order already sent by the platform.
- Check **PowerLanguage Output** for `Execution guard` messages. A halt persists
  for the calculation run. Recalculation resets in-memory state. Reconcile first.
  Use the same shared DLL in one process, one strategy per chart. Do not mix
  runtime versions, untracked strategies or manual trading on the same account.
  Follower positions, orders and any pending corrections require their own review.

## Paper verification

1. Preserve the existing workspace, source files, references and routing state.
   Use a separate paper installation or disposable workspace with no live routing.
   Start with a flat simulator and no working orders. Keep follower transmission
   off. Never use Recompile All on a running trading installation.
2. For the isolated paper package, use the existing dedicated **AQ Mirror
   Qualification** Paper Trader profile and **AQ QUAL LEADER** on a dated MNQ
   chart. Reference the supplied `AQMirrorQualificationRuntime_<hash>.dll`
   from the `AQMirrorQualificationRouting` Function and use the matching
   `AQQual_*` sources. Keep mirroring preview enabled and QualificationTransmit
   false. The isolated build restricts the primary to MNQ. It cannot qualify
   cross-symbol NQ to MNQ routing. The paper primary can submit simulated orders.
3. Test the normal OFB package separately on an isolated simulator for the
   actual NQ to MNQ mapping. In PowerLanguage .NET Editor reference the single
   versioned `AQOrderMirrorRuntime_<hash>.dll` from the `AQMultiAccountRouting`
   Function, with System.Runtime.Serialization and System.IO.Compression.
   Compile the matching thin Function wrapper and then each supplied OFB
   signal against that same runtime. Leave follower destinations empty, including
   persisted selections. Use one chart first, then verify all peers together.
4. On a Chicago one-minute Twin chart, check a continuous alias and wrong expiry
   each produce an Output block and zero entries. Then use matching, liquid
   dated contracts. Check fresh bid/ask, a warm-up block and a later eligible
   decision. Verify no old breakout is placed on restart. Confirm a fresh
   trigger receives the correct bracket. Compare order IDs in Order and
   Position Tracker with the paper broker.
5. In the isolated simulator only, reproduce a manual close of the sole open
   position. Check for the external-close warning and no further authored
   orders. Verify any remaining broker orders separately. Exercise cancellation,
   a working replacement, a quote interruption, offset peer positions and the
   15:44 exit. Record actual events and timestamps. Any unexpected submission,
   unexplained missing protection or missing broker observations needs review
   before deployment.
6. Roll back with all affected automation off and reconciled by restoring the
   previous DLL, wrapper, signals and workspace together. Preserve journals.

## Rebuild and run the focused offline checks

From the repository root on Windows with the project development dependencies
and MultiCharts .NET SDK installed, run the following commands.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_multicharts_execution_guard.py -q -s
.\scripts\build_multicharts_signal_audit.ps1 -Python "$PWD\.venv\Scripts\python.exe"
```

The first command compiles the C# policy and Twin order routing with the
Windows framework compiler. It exercises numerical and order cases without
the broker. The second creates a fresh build directory, a content-named
runtime, wrapper, source manifest and five compiled signal checks. The
`compile-check` assemblies are only for build verification. Neither command
activates a chart.
