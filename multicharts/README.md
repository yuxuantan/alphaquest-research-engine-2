# MultiCharts .NET signals

Each C# signal lives in `multicharts/signals/<alphaquest_strategy_id>/`. The ID
also identifies its Python strategy, and each signal header points to that
source and its guide. [Shared routing function](AQMultiAccountRouting.cs)

| Strategy | AlphaQuest Python | MultiCharts .NET | Guide |
| --- | --- | --- | --- |
| Noise | [`noise.py`](../alphaquest/strategies/noise.py) | [`OFB_Noise_Signal.cs`](signals/noise/OFB_Noise_Signal.cs) | [Noise](../docs/strategies/noise.md) |
| Overnight Bias ORB | [`overnight_bias_orb.py`](../alphaquest/strategies/overnight_bias_orb.py) | [`OFB_OvernightBiasORB_Signal.cs`](signals/overnight_bias_orb/OFB_OvernightBiasORB_Signal.cs) | [Overnight Bias ORB](../docs/strategies/overnight_bias_orb.md) |
| Relative Strength | [`relative_strength.py`](../alphaquest/strategies/relative_strength.py) | [`OFB_RelStrength_Signal.cs`](signals/relative_strength/OFB_RelStrength_Signal.cs) | [Relative Strength](../docs/strategies/relative_strength.md) |
| Twin Continuation | [`twin_continuation.py`](../alphaquest/strategies/twin_continuation.py) | [`OFB_TwinContinuation_Signal.cs`](signals/twin_continuation/OFB_TwinContinuation_Signal.cs) | [Twin Continuation](../docs/strategies/twin_continuation.md) |
| VWAP Pullback ADX | [`vwap_pullback_adx.py`](../alphaquest/strategies/vwap_pullback_adx.py) | [`OFB_VwapPullbackADX_Signal.cs`](signals/vwap_pullback_adx/OFB_VwapPullbackADX_Signal.cs) | [VWAP Pullback ADX](../docs/strategies/vwap_pullback_adx.md) |

For charts that use `Twin_Continuation` or `ORB_VWAP_CONT__NQ_1M_PIVOT_V01`,
create and compile the corresponding newly named Signal in PowerLanguage .NET
Editor. With Auto Trading off, replace the old study on the chart, transfer its
Inputs (including follower accounts), and recalculate before comparing results.

## One chart with multiple broker accounts

All five signals open a **Follower Accounts** dialog when you hold **Ctrl**
and left-click the plot area of the chart. Select any number of accounts from
the connected broker profiles. The account in
**Strategy Properties → Auto Trading** drives the strategy decisions. Each
follower has its own order and fill tracking through MultiCharts .NET
`TradeManager`.

1. In PowerLanguage .NET Editor, create a C# **Function** named
   `AQMultiAccountRouting`, replace its source with
   [AQMultiAccountRouting.cs](AQMultiAccountRouting.cs), and compile. Then
   compile the updated signal you want to run. Re-add it to the chart so it
   loads the updated function. If MultiCharts disabled the study after a
   toolbar error, set its **Status** to **On** in **Format Signals** with
   Auto Trading off. [MultiCharts .NET function references and reloads](https://www.multicharts.com/discussion/viewtopic.php?f=19&t=45848)
2. For a paper check, connect a Paper Trader profile with three flat accounts,
   for example a profile named `Paper Trader Test` with accounts `SIM-A`,
   `SIM-B` and `SIM-C`. Use the chart's data source in the paper profile and a
   tradable dated futures contract. Select `SIM-A` in the chart's Auto Trading
   properties. Clear **Require Order Confirmation** for the paper run.
   [Paper Trader setup](https://www.multicharts.com/trading-software/index.php?title=Paper_Trader)
3. With Auto Trading off, **Ctrl+left-click** inside the chart to open
   **Follower Accounts**. The primary appears above the scrollable checklist
   when MultiCharts exposes it. If the picker says it will check the primary
   at startup, select only the followers. The router checks the chart's actual
   primary when Auto Trading starts and rejects a selection that includes it.
   Check `SIM-B` and `SIM-C` and
   verify that the count shows **2 selected · 3 accounts including the
   primary**. Select **Save 2 followers**. Reopen the dialog and confirm both
   accounts are checked. Save the MultiCharts workspace to keep this
   selection on this signal after reopening it.
4. For an availability check, disconnect the paper profile or remove a paper
   follower from the profile, then click **Refresh**. A selected account that
   is missing appears as **Unavailable**. Reconnect it or uncheck it before
   saving. **Cancel** discards the edits. **Save without followers** selects
   single-account mode.
5. Reconnect the paper profile, restore the two followers, and enable Auto
   Trading. Use **Output** and **Order and Position Tracker**.
   Start both the primary and followers flat with no working orders. Expect an
   armed message per follower and one order of the signal's quantity per
   account on a qualifying entry. For Twin breakout, expect the eligible stop
   entries grouped as OCO on each account. Compare order submission with
   confirmed fills and protective quantities on each account. Run through a
   bracket exit, a timed flatten and, for Noise, a reversal. On reversal,
   each follower clears its working orders, closes its own position and waits
   for confirmed flat before entering in the opposite direction.

Before the first picker save on a signal, `MultiAccountFollowers` still accepts
the prior `profile|account` format separated by semicolons, for example
`Paper Trader Test|SIM-B;Paper Trader Test|SIM-C`. A saved picker selection
takes precedence over the text on that signal, including an explicitly
empty selection. The picker carries forward an existing optional broker
symbol suffix such as `Other Profile|SIM-C|MNQZ6`. Configure order mapping in
MultiCharts' **Symbol Mapping** for that broker.

### Share a follower across strategies

On each chart in the same MultiCharts .NET instance, select the same follower
under the same connected broker profile. Use the same compiled
`AQMultiAccountRouting` function for every participating signal. Reserve the
shared follower for routed orders. [MultiCharts .NET programming guide, compilation and assembly handling](https://download.multicharts.com/downloads/MultiCharts.NET-ProgrammingGuide-v1.0.pdf)

The first strategy to submit an entry owns the follower while it has working
orders or an open position. This applies across symbols. Only that strategy
can manage the follower's working orders and exits. Output logs any competing
entry as **Multi-account entry skipped**, with the follower and the strategy
currently using it. Skipped entries are discarded. The next fresh signal can use
the account after the broker confirms it is flat and all orders have cleared.
Each chart continues to run its primary and any other available followers.
Use separate primaries for charts trading the same symbol in synchronous mode
to keep their positions in sync. [MultiCharts Auto Trading modes](https://www.multicharts.com/trading-software/index.php?title=Auto_Trading_Modes)

For a paper check, set `SIM-A` as the first chart's primary and `SIM-B` as the
second chart's primary. Use **Ctrl+left-click** on each chart and save `SIM-C`
as the follower on both. Enable Auto Trading and look for **Multi-account
armed** for each strategy. When both send entries while the first order is
working or `SIM-C` has a position, expect one strategy's orders in **Order and
Position Tracker** and a busy skip in **Output**. After that position closes and
all orders clear, check that a fresh entry from the second strategy reaches
`SIM-C` and uses that strategy's protection.

Flatten and confirm that all working orders have cleared before disabling
automation, removing a signal or changing followers. Unmanaged orders can
remain working after a chart stops. The router halts an active follower on
unexpected outside orders, uncertain status or connection loss. Other accounts
can continue. If the owner is removed while a submission is uncertain or its
fills cannot be reconciled to flat, the router keeps the follower reserved.
Verify with the broker that the follower is flat and has no working orders
before restarting MultiCharts to clear such a reservation.

Follower market orders are submitted at the signal's live decision callback.
Actual fill times and prices can differ from both the managed account and the
backtest. Noise, Overnight Bias ORB and Twin's immediate mode submit
protection after each confirmed follower fill. Relative Strength, VWAP and
Twin's delayed mode wait until an eligible completed bar. Fill-relative
levels use the follower's fill; absolute VWAP and Overnight Bias ORB prices
are taken from the signal. The follower requests OCO handling through its
broker profile. The fill-to-protection interval and whether the profile
handles OCO at the broker depend on the installed connection. Rejections,
partial fills, order cancellation and callback timing need a paper check on
each intended broker profile.

The follower router is active only in real-time Auto Trading. Keep broker
trade copiers off for the same followers to avoid duplicate orders. The
primary signal retains its own account-dependent decisions even when a
follower is filled differently. The chart's performance report covers the
managed strategy, while the follower orders and fills appear in Order and
Position Tracker. [MultiCharts TradeManager](https://www.multicharts.com/trading-software/index.php?title=4.7.5.3_Trading_Functionality._TradingProfiles)

The isolated router checks run with the .NET 9 SDK using
`dotnet run --project tests/multicharts_account_routing/RoutingCheck.csproj`.
They exercise multiple profiles and accounts, shared-account handoffs and
competing entries, partial fills, OCO order requests, cancel acknowledgements,
rejection isolation and callbacks using test doubles. Picker cases cover a
dynamic inventory, unavailable accounts, workspace reload and attempts to
change a route with Auto Trading on or with outstanding orders. Confirm the
dialog, workspace reopen and paper fills in the MultiCharts host using the
steps above.

## Signal setup

Current minute-bar fill assumptions and matching chart settings are documented in
[MultiCharts execution](../docs/multicharts_execution.md). New AQ backtests use the
same nearest-extreme-first path (Low first on ties), with post-entry protection.
Older stop-first notes and dated numerical examples below remain historical.

[Relative Strength](../docs/strategies/relative_strength.md) uses
[OFB_RelStrength_Signal.cs](signals/relative_strength/OFB_RelStrength_Signal.cs) on a synchronized
one-minute NQ Data1 and ES Data2 Globex chart in Exchange time. Turn on
`showValidation` for the decision inputs, gate results, stop and target levels,
and exit submissions in Output and on the chart.

[Noise](../docs/strategies/noise.md) uses
[OFB_Noise_Signal.cs](signals/noise/OFB_Noise_Signal.cs) on a close-stamped 15-minute NQ
chart with one-minute Bar Magnifier and the Exchange clock. Turn on
`showValidation` for the bands, EMA and protective levels on the chart. Use
Output for the timestamped gates, daily limits and next-open submissions.

[Overnight Bias ORB](../docs/strategies/overnight_bias_orb.md) uses the
[OFB_OvernightBiasORB_Signal.cs](signals/overnight_bias_orb/OFB_OvernightBiasORB_Signal.cs) signal on a
15-minute NQ Globex chart with one-minute Bar Magnifier. Set
`showValidation=true` for the decision gates, submitted brackets and observed
position changes in the Output window and on the chart.

[Twin Continuation](../docs/strategies/twin_continuation.md) is implemented in
[`OFB_TwinContinuation_Signal.cs`](signals/twin_continuation/OFB_TwinContinuation_Signal.cs): the supplied Swing Breakout and
Morning Momentum signal, with setup-owned exits and all original Inputs.
`ImmediateProtection=true` now prepares native fill-relative TP/SL and
conditional BO swing stops before entry; entries/indicators stay at bar close.
Set it false only to reproduce the original delayed mode. Python exposes the
matching `immediate_protection` flag, also true by default.
Its guide covers installation, matching Python configuration, compiled-core
checks, saved product examples and the remaining MultiCharts qualification.

To inspect entries directly on the price chart, set the signal's single
`ShowTradeValidation=true` Input. It draws confirmed open swing levels and
one compact three-line summary.
For full BO/MO eligibility, frozen risk values and order context, use the
**Twin Continuation Find Bar** window that opens with validation. Search by
Chicago timestamp or chart bar number. The window reads the validation journal
without requesting a chart recalculation.
The signal adds no historical text labels; native MC trade markers remain.
Set `ValidationHistoryLimit=0` for current swing lines only, a positive count
for bounded history, or `-1` for every segment across loaded history. See the
[validation instructions](../docs/strategies/twin_continuation.md#chart-trade-validation).
Set `ShowTradeValidation=false` for live use. No separate indicator is required; its former
source has been removed. Previously saved qualification artifacts are retained.

## VWAP Pullback ADX in AQ and MultiCharts .NET

The repository contains the two maintained implementations of this strategy:

| Platform | Active source |
| --- | --- |
| AlphaQuest | [`alphaquest/strategies/vwap_pullback_adx.py`](../alphaquest/strategies/vwap_pullback_adx.py) |
| MultiCharts .NET | [`OFB_VwapPullbackADX_Signal.cs`](signals/vwap_pullback_adx/OFB_VwapPullbackADX_Signal.cs) |
| Shared scheduled NQ closures | [`calendars/cme_nq_closures.csv`](../calendars/cme_nq_closures.csv) |

The attached original C# is preserved byte-for-byte in
[`reference/ORB_VWAP_CONT__NQ_1M_PIVOT_V01.supplied.cs.txt`](reference/ORB_VWAP_CONT__NQ_1M_PIVOT_V01.supplied.cs.txt),
SHA-256 `13c2d1d20699fe89d8cc9be8d7207dc4abd4417b862d8777970fa7da34a01562`.
The original PowerLanguage source remains in `docs/strategies/` as well.
The active C# retains its original signal, ADX, sizing, order names and brackets.
EOD exits now default to chart-session handling without a CSV; the earlier
calendar and fixed-weekday modes remain explicit alternatives.

## ORB / VWAP chart validation

The ORB signal has a `ShowTradeValidation` Input, default **false**. Enable it
to inspect its own calculations directly on the price chart; no separate
indicator is needed. `PlotTradeLevels` retains its existing meaning: Output
window logging only. It does not control these drawings.

For minimum live overhead, leave `ShowTradeValidation=false`: no drawing API
calls, per-bar validation text, snapshots or event strings are generated.
`PlotTradeLevels=false` separately disables the existing trade-level Output
logging. With `ShowTradeValidation=true`, **all calculated VWAP history** is
retained as gold line segments across the loaded chart. `ValidationHistoryBars`
controls only the other overlays and commentary: the default 1 keeps up to four
ORB/SL/TP segments, one event label and one summary. You do not need to increase
that Input to see older VWAP lines. VWAP segments accumulate with the calculated
chart history; load fewer chart days to reduce the drawing count. Updates happen
once per completed bar, never per tick, and repeat callbacks do not redraw.
Recalculation clears the old drawings before rebuilding them; turning validation
off and recalculating removes them. No live-host performance guarantee is implied
by local checks.

| Visual | Meaning |
| --- | --- |
| Blue lines | Developing opening-range high/low during ORB, then the completed range until the strategy resets it. |
| Gold line | All calculated history of the signal's HLC3, `Bars.Ticks` weighted VWAP, only within its configured VWAP window. Consecutive closes connect; gaps and separate windows do not. Retained independently of `ValidationHistoryBars`. |
| Red / green lines | Frozen intended SL / TP at entry submission, and the exact bracket prices submitted on observed-position bars. They do not follow subsequent pivots. |
| Text above a bar | LONG/SHORT entry submission, EOD flatten submission, or an observed position change. Submissions are not fills. |
| Summary below latest bar | Color key, observed position and instructions for inspecting individual bars. |

Horizontal segments start at the completed bar where the level is known and
extend one minute. The entry bar's SL/TP show the intended levels; this signal
still sends brackets only when it observes an open position. No pivot is drawn
back on its earlier candidate candle. Flatten-submission bars do not display
a newly submitted bracket. Chart labels deliberately omit routine bracket
refreshes, which remain visible in the per-bar readout.

To use and validate:

1. Replace the **entire** signal source with
   [`OFB_VwapPullbackADX_Signal.cs`](signals/vwap_pullback_adx/OFB_VwapPullbackADX_Signal.cs)
   in PowerLanguage .NET Editor and compile. Follow the installation steps below
   for the calendar, Chicago chart time and full-session one-minute bars.
2. In the chart's **Format Signals**, select the signal, open its Inputs and
   set `ShowTradeValidation=true`. Leave `ValidationHistoryBars=1` to show the
   full calculated VWAP history with only the latest other overlays/readout.
   Recalculate. To inspect older entry diagnostics too, set
   `ValidationHistoryBars=1000` (or another positive limit) and recalculate.
   Other overlays/commentary outside that limit are deleted; VWAP remains.
   Inspecting an expired bar explicitly reports that its snapshot is unavailable.
3. Enable **View → Expert Commentary**, then click an entry's **decision bar**,
   usually one bar before the native entry marker. The readout shows ORB
   readiness/break, retest latch/reclaim, time/calendar eligibility, enabled
   directions, ADX elevation/decay, known stop/target, candidate distance/RR,
   quantity and the daily allowance **before** submission consumes it. This
   captures the actual local gates before the strategy clears its latches.
4. Inspect a blocked setup: a failed ADX gate, invalid pivot/risk, zero size,
   exhausted daily allowance or closed entry/calendar window must show no entry
   submission. `reclaim signal=True` alone is insufficient. Compare the listed
   distance/reward with the close and candidate SL/TP. Inspect a successful
   setup and verify the red/green prices match the submitted bracket readout
   on the next bar where a position is observed.
5. Inspect a cutoff bar with an open position: expect `EOD.L` or `EOD.S`
   flatten submission, `flatten submitted=True`, `bracket submitted=False`.
   A later observed transition to zero is labeled separately. Use native MC
   trade markers and the Strategy Performance Report for actual fill time,
   price and exit order/reason. The overlay does not infer which bracket filled
   from OHLC touches, including a bar touching both levels or an entry/exit
   completed between two position observations.
6. Save/export the MC trades, turn `ShowTradeValidation=false`, recalculate with
   identical data/settings and compare trades. Expected: identical submissions
   and trades; owned drawings and saved commentary are cleared. Historical
   commentary inspection reads snapshots without resending orders or advancing
   the signal. Leave visuals off during optimization.

The drawing and inspection APIs follow the vendor's
[signal drawing example](https://www.multicharts.com/discussion/viewtopic.php?t=58967)
and [Expert Commentary instructions](https://www.multicharts.com/trading-software/index.php?title=Output,_Alerts_and_Expert_Commentary).
Compile/render and fill behavior must still be checked in the installed Windows
MultiCharts host. The local check uses explicit **test doubles**, not its SDK:

```sh
dotnet run --project tests/multicharts_orb_validation/ValidationCheck.csproj -- calendars
```

It compiles the actual full signal with C# 5 syntax and checks long/short,
both retest/stop modes, independent HLC3 VWAP, risk sizing and frozen bracket prices, rejected
entry gates, calendar cutoff/flatten, visual on/off order equality, bounded
history, cleanup and inspection without state/order changes. These synthetic
checks do not establish native SDK compatibility, rendering or fill parity.

## Shared session policy

The MultiCharts default is now `UseEODFlat=true`, `UseChartSessionExit=true`,
`UseExternalCalendar=false`. It calls `GenerateExitOnClose()` using the chart
session and retains `EODFlatTime=1555` as a fixed Chicago next-bar exit cutoff.
It reads **no CSV**. Chart mode ignores `UseExternalCalendar`,
`SessionCalendarDirectory` and `CloseBufferMinutes`. Configure the chart session's
holiday closes explicitly. New entries are blocked on `Bars.LastBarInSession`;
followers receive a flatten request through the existing router on that bar.
No additional next-bar EOD order is submitted on the chart closing bar.

A noon chart close uses the host session exit, rather than the CSV mode's 11:55
next-bar submission. AlphaQuest still defaults to the buffered CSV law, so this
choice does not preserve holiday trade-for-trade parity. See the
[chart-session timing and verification steps](../docs/strategies/vwap_pullback_adx.md#multicharts-chart-session-exits-2026-11-30).
The [official .NET guide](https://download.multicharts.com/downloads/MultiCharts.NET-ProgrammingGuide-v1.0.pdf)
warns that a live session-close order may reach an already closed market and
recommends configuring an earlier session end. Chart settings, bar arrival and
broker acceptance determine live behavior; the CSV-free mode is not a guaranteed
holiday liquidation service.

The remaining policy below applies to AlphaQuest and to MultiCharts with
`UseChartSessionExit=false`. With `UseEODFlat=true` and `UseExternalCalendar=true`, load
the CSV when calculation starts. To run without a CSV, set
`UseExternalCalendar=false` and keep `UseEODFlat=true`. In AlphaQuest the
equivalent is `use_external_calendar=false` with `use_eod_flat=true`. Both
assume a 16:00 Chicago weekday close and apply the buffer and EOD time cap.
Fixed mode has no holiday exceptions or coverage requirement. **Output Window**
shows the selected mode and cutoff inputs.

Both modes use the current bar's Chicago local session-ending date:
17:00 and later belongs to the next date; a close-labelled 17:00 bar itself is
in maintenance. Weekends and `full_close` sessions prohibit entries. Within
reviewed coverage an absent exception means a regular 16:00 close. Beyond the
explicit coverage, reject the calculation rather than assume regular hours.

Calendar selection now follows the explicit instrument symbol: AQ uses the
saved dataset symbol and MC uses `Bars.Info.Name`, the symbol-name API documented
in the [official .NET FAQ](https://www.multicharts.com/discussion/viewtopic.php?p=115164&view=show).
The MultiCharts CSV mode accepts the reviewed NQ mapping, including
`NQ`, `@NQ`, `NQ1!`, `NQZ26`, `NQ.CME`, and the exact chart alias `NQ TIP`. AlphaQuest also maps MNQ in
CSV mode. Fixed hours have no symbol mapping on either platform.

AQ displays the resolved calendar before Run and exposes **Close buffer
minutes** (`close_buffer_minutes`, default 5). MC exposes `CloseBufferMinutes`,
also default 5. Both accept positive whole minutes from 1 through 1440; the
buffer reserves time for next-bar execution. A large buffer can block all
entries in a session. Record the same buffer and EOD time on both platforms.

```text
cutoff = min(EODFlatTime, scheduled_close - CloseBufferMinutes)
flatten = first observed bar Close at/after cutoff -> MarketNextBar
entry signal = current label and next one-minute label strictly before cutoff
```

With buffer 5, the default regular cutoff is 15:55; a configured 15:45 remains
15:45 on regular days. A noon scheduled close gives 11:55; 12:15 gives 12:10.
With buffer 10, noon gives 11:50 and regular 16:00 still caps at a configured
15:45. A missing cutoff
bar does not backdate submission to the previous observed bar. Both versions
block later submissions until an eligible next session, subject to the original
23:00 crossing reset and entry window. Those original rules are not replaced
by a new midnight reset. Setting EOD flattening off disables the calendar rules.

No future price bars, `SessionLastBar`, negative historical indices or inferred
last daytime bars establish the cutoff. A strict point-in-time historical
calendar claim still needs dated advance announcements; `verified_on` is the
review date, not announcement time. Read the [calendar maintenance guide](../calendars/README.md).

## Install and reproduce in MultiCharts .NET

1. For the default CSV-free mode, no calendar copy is needed. Only for optional
   CSV reproduction (`UseChartSessionExit=false`, `UseExternalCalendar=true`),
   copy the CSV into Windows, for example
   `C:\AlphaQuest\calendars\cme_nq_closures.csv`. Preserve its bytes and compare
   `Get-FileHash -Algorithm SHA256` with `shasum -a 256` on the repository file.
   Current delivered SHA-256:
   `a71258719fdd433586250e242f5d10c78b49ea700a5312a24dc870307a05f81a`.
2. In the PowerLanguage .NET Editor create a Signal named
   `OFB_VwapPullbackADX_Signal` and replace its source with the **entire**
   active `.cs` file, including the calendar helper namespace at the end.
   Preserve your old signal separately first. Compile with the installed MC
   SDK. No additional CSV package is required. Do **not** define
   `AQ_CALENDAR_ONLY` in MC; it exists only for the standalone helper check.
3. Use full-session NQ one-minute close-labelled bars. Set the **chart timezone
   to Chicago exchange time**, including DST. `Bars.Time` is interpreted as
   that local wall time; the strategy does not infer/convert an NY/PC-local
   chart. AQ instead converts its saved source timezone through UTC to Chicago.
4. Use the supplied signal's bar-close calculation with IOG disabled. Match
   history/Maximum Bars Back to AQ's `max_bars_back` (42 for the current
   comparison), plus session template, data/roll mapping, volume, costs,
   initial capital and all signal Inputs. Keep trade volume consistent with
   the supplied C# `Bars.Ticks` series and AQ `Volume`. Do not change stop/target
   activation or fill priority while measuring the calendar change.
5. For CSV-free chart-session exits, explicitly set `UseEODFlat=true`,
   `UseChartSessionExit=true`. Keep `EODFlatTime=1555` or your intended earlier
   cutoff. Configure regular and shortened holiday session ends on the chart.
   Output must report **Chart-session EOD exits** and **No CSV is read**.
   The calendar directory and close-buffer Inputs are ignored in this mode.
   To reproduce the earlier reviewed CSV schedule, set
   `UseChartSessionExit=false`, `UseExternalCalendar=true` and
   `SessionCalendarDirectory` to `C:\AlphaQuest\calendars`. For fixed hours,
   set both `UseChartSessionExit=false` and `UseExternalCalendar=false`.
   Keep `UseEODFlat=true` in both legacy modes
   and match AQ's `CloseBufferMinutes` and `EODFlatTime`.
   The NQ chart symbol automatically selects `cme_nq_closures.csv` inside that
   directory. This directory Input replaces the earlier `SessionCalendarFile`;
   enter the containing directory, not the full filename. Recalculate from a
   flat start. The Output log prints symbol, selected file, buffer,
   coverage and SHA-256 even if trade-level logging is off. A missing, malformed
   or uncovered CSV stops the calculation. Preserve that log with your export.
6. For the earlier CSV comparison, select CSV mode explicitly and re-run the
   existing **2021–2024 IS** with the actual comparison Inputs
   (including stop pivot 10, target pivot 5, ADX elevation threshold 0,
   ADX decay enabled and EOD 15:45). The other trading Inputs retain the supplied
   C# defaults; entering these comparison values is required. Inspect
   the four rows below, then export trades and reconcile the entire report.

| Session-ending date | Independently reviewed schedule | Expected MC change |
| --- | --- | --- |
| 2021-01-18 | Close 12:00, cutoff 11:55 CT | Former late MC-only entry blocked |
| 2021-09-06 | Close 12:00, cutoff 11:55 CT | Held exposure submits flatten at 11:55, fills next Open |
| 2024-01-15 | Close 12:00, cutoff 11:55 CT | Held exposure submits flatten at 11:55, fills next Open |
| 2024-09-02 | Close 12:00, cutoff 11:55 CT | Former late MC-only entry blocked |

With complete one-minute bars, the next Open is recorded against the 11:56
close-labelled bar and ordinarily occurs around 11:55 CT. Do not compare that
label to a tick execution timestamp as though they were identical. The new AQ
IS report `030f3b33449b43b2b31d1b140be29267` has 486 trades, 28,155.00 gross,
1,934.28 commissions and 26,220.72 net. These are **AQ measured/reference
values**, not a measured result of the new MC signal. Matching them in a fresh
MC export remains the platform qualification step. Do not run new OOS to
resolve an IS calendar discrepancy.

## Data gaps and live automation boundary

The strict scheduled-cutoff guards below describe CSV and fixed-weekday mode
(`UseChartSessionExit=false`). Default chart-session mode delegates the close
to MultiCharts and cannot apply those independent CSV deadlines or coverage
checks. It retains the fixed `EODFlatTime` entry cutoff, but has no independent
scheduled-holiday or missing-liquidation guarantee.

AQ checks pending entries **before** filling them and cancels entries crossing
the cutoff or session boundary. In bar-close MC calculation, a next-bar order
can fill before `CalcBar` observes the next completed bar. The C# signal detects
an observed entry at/after cutoff or in a later session and throws; it also
rejects held exposure crossing the scheduled close, including a late bracket
that has already made the strategy flat. These are **backtest rejection
guards**, not broker-side cancellation or protection against a live fill.
MC's documented [per-bar calculation order](https://www.multicharts.com/trading-software/index.php?title=4.6.6_Calculation_per_Bar)
and [programming guide, section 4.6.9](https://download.multicharts.com/downloads/MultiCharts.NET-ProgrammingGuide-v1.1.pdf)
explain why current-bar signal code cannot undo orders already processed.

The calendar supplies known shortened-session deadlines automatically when
usable bars arrive. It does not discover new closures or supply a wall-clock
watchdog, broker acknowledgement, position reconciliation or outage handling.
An exception stops calculation; it does not guarantee cancellation/liquidation
of broker orders. A separate live execution design would be needed to cover
those cases. This change preserves bar-close timing for backtest comparison;
it has not been qualified for unattended live trading.

For CSV mode, the delivered coverage ends **2026-11-02**. Extend and verify the calendar
before any later session, copy the same version to Windows, and deliberately
reload/recalculate. A running calculation keeps its initial snapshot.

At dataset EOF AQ explicitly closes remaining exposure at the last actual
Close with reason `end_of_data`. MC's end-of-history/report policy must be
matched or excluded from a platform comparison. It is not an early-close fill.
Decimal arithmetic versus MC doubles/ADX, volume provenance and the configured
modeled OHLC path remain platform qualification boundaries; see the current
[execution contract](../docs/multicharts_execution.md).

## Reproduce the compiled calendar comparison

With the .NET 8 SDK available, from the repository root:

```sh
.venv/bin/python tests/review_multicharts_calendar.py \
  --output artifacts/calendar-csharp-review-NEW
```

Use `--dotnet /path/to/dotnet` if it is not on PATH. The check compiles the
**same helper source in the active `.cs` file** with C# 5 syntax, excluding the
MC signal through `AQ_CALENDAR_ONLY`. It needs no MC substitutes or SDK.
It compares every covered date, including ordinary weekdays/weekends, for
15:45 and 15:55 cutoffs, each with buffers 1, 5, 10 and 1440:
**31,672 matching plans** and **126,688 boundary checks**.
Twelve malformed/uncovered/invalid-buffer cases reject in both languages, and
16 symbol-selection probes agree. UTF-8 BOM, quoted
commas, escaped quotes and embedded newlines are accepted. Actual outputs are
`artifacts/calendar-options-csharp-20261102/{build.txt,csharp-plans.csv,verification.json}`.

The compiled helper check does **not** compile the full PowerLanguage signal,
execute an MC backtest or submit a live order. Those require the installed
Windows MC SDK/host and fresh exports. No user's VM was accessed for this work.
