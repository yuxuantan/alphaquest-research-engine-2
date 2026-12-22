# MultiCharts trade audit

Choose **Trade audit** in the desktop sidebar or mobile navigation bar. Select **Audit range**, then use the import button. The audit reads retained MultiCharts Order and Position Tracker history across profiles and accounts. Each row represents one physical order with its cumulative contracts and average execution price.

- **Past 24 hours** remains the default. **Past 7 days** and **Past 30 days** cover 168 and 720 elapsed hours respectively, ending at import time.
- **Today** starts at midnight US Eastern and ends at import time. **Yesterday** covers the preceding Eastern calendar day.
- **Custom dates** includes both **From** and **Through**. Select the same date twice for one day. For example, December 14 through December 15, 2026 covers midnight December 14 up to, but excluding, midnight December 16 Eastern. If the last date is today, coverage stops at import time. Future dates are rejected. An Eastern date can span 23 or 25 hours when daylight saving changes.

The portal displays Eastern time. JSON downloads and CSV plan bounds use UTC. An order crossing either boundary remains visible for review. **Saved audits**, **Recalculate this window** and imported captures preserve their original bounds regardless of the current selector. Start a new import to change the range. The same selection applies when attaching an Excel report. A wider selection cannot restore expired orders or extend a strategy chart's available history. Review the coverage dates for each chart and account.

## Automatic expected trades

Read the [isolation guide](multicharts_positions.md) before setup. Automatic workspace opening,
targeted refresh and desktop Excel automation are blocked even with legacy environment variables.
The private portal reads Desktop Live.wsp (or ALPHAQUEST_MC_AUDIT_WORKSPACE), retained orders and
available snapshots. Use isolated evidence transfer or upload a workbook. Never enable audit studies
on a broker-connected installation. Recalculate keeps the original order evidence and cutoff.

### Activate the portal update on Windows

Use the existing private AlphaQuest environment and catalogue. During a portal maintenance
window, ensure no analysis or other portal owns the data directory. Back up the catalogue.
Use the existing date-range-capable reader, or build the read-only SDK reader with
`./scripts/build_multicharts_audit.ps1` in a separate checkout and set
`ALPHAQUEST_MC_AUDIT_READER` to its absolute executable path. No live study upgrade is required.
From this branch with the project's Python 3.12 environment active and the existing
`ALPHAQUEST_DATA_DIR` setting preserved, run the following single-process command.

```powershell
python -X utf8 -m uvicorn alphaquest.app:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/#trade-audit>. Ctrl+C stops that foreground portal.
Startup extends the existing chart-version table and adds the correction history to the same
SQLite catalogue. A reference index points to validated SDK history in local audits. Saved reports remain unchanged. New comparisons use v4 identities.
Use one portal process. Capture exclusion and progress live in that process. Reloading the
browser rejoins the current operation and shows elapsed seconds. A server restart clears
in-flight status. Check Saved audits for completion before retrying.

### Change a signal or review a removal

1. Make an authorized change in MultiCharts and save Desktop Live.wsp. Keep the same
   MultiAccountInstanceId if the chart has one. Save and import after each deployment.
   Unsaved changes and intermediate versions between imports cannot be reconstructed.
2. Choose **Trade audit** and **Import past 24 hours** or the desired date range.
   The change table compares the saved signal inputs, contract, sizing, series, account,
   profile, mirroring, installed source and calculation settings with the last recorded
   configuration. File uploads never update the catalogue. Recalculating a saved window
   observes the current mapping and keeps the original capture and cutoff.
3. Select **Review unconfirmed times** when deployment timing matters. The suggested
   Eastern time is the workspace modification time. Confirm it only with independent
   knowledge, or replace it with the actual activation or removal time. For an initial
   single chart, the optional valid-from field can establish the time on first import.
   **Correct time** appends a revision. Future, out-of-order and ambiguous or nonexistent
   Eastern times are rejected. Use **Download configuration history** under **Strategy
   mapping and configuration history** to inspect UTC observations, confirmations and hashes.
4. Select **Recalculate this window**. Each confirmed interval includes its start and excludes
   its end. A removed chart can still contribute earlier trades. With an unresolved change
   the previous configuration cannot safely cover the transition. An uncertain first observation
   may show provisional comparisons. Review positions and orders spanning changes manually.
   If a position crosses a change on the same instance, account, profile and contract,
   replacement trades that overlap it are withheld through the simulated exit and its
   matching tolerance. An open position without an exit leaves the rest of the interval
   uncertain. Check the original entry, exit and size in the downloaded evidence.
   Never scale a previous quantity to today's setting.
5. If a chart lacks usable history, follow the [isolated evidence procedure](multicharts_positions.md).
   An empty supported interval can show **No trades expected** alongside **Automation unverified**.
   A linked session proves activity only at its recorded observations. It cannot establish continuous
   connectivity or execution. Use the detailed evidence and the separate follower review.

Pinned identities take precedence. For unpinned copies of the same signal the catalogue first
matches unique full calculation keys, then unique saved settings, then one unmatched pair.
This last step assumes continuity. A simultaneous replacement can look like an edit. Use distinct
persistent IDs when possible. Duplicate or unresolved identities need review. Unsupported windows
prevent automatic removal inference. Display layout, chart order and rolling date endpoints
do not establish configuration changes. When two configurations share a strategy, profile and
account at the same time, a fill needs a unique leader ticket tied to the pinned instance.
Conflicting tickets, unlinked executions and interventions need review. Follower checks still
use the historical allocation attached to the ticket.

### Registering a strategy

1. Keep the existing order-routing and protection logic. Use the normal
   [signal template](../multicharts/templates/SignalDecision.cs.txt). Place the reviewed
   source at `multicharts/signals/<id>/OFB_<Name>_Signal.cs`.
2. Add a `StrategyAudit` to `AUDITS` in `alphaquest/multicharts_audit_contract.py`.
   Set the folder ID, exact signal name, series count and sizing inputs. Declare all entries
   and partition the named orders into next-bar market, this-bar market and resting orders.
   List native exits, reversal pairs and mirroring support. Only executed OCO legs count.
   The common adapter requires synchronized regular exchange-time minute bars without IOG.
   A strategy needing different semantics requires new reviewed support before admission.
3. Add representative workspace and paired history fixtures in
   `tests/test_multicharts_audit_contract.py`. Include stop/target, rollover, reversal
   or follower cases as applicable. Run that file with `tests/test_multicharts_workspace.py`,
   `tests/test_multicharts_positions.py`, `tests/test_multicharts_reports.py` and
   `tests/test_multicharts_sync.py` using `python -m pytest -q`.
4. Rebuild the read-only order reader in a separate checkout for updated declaration evidence.
   Check the isolated paper history against an identical Excel interval. Never deploy a study
   or change a trading chart solely to register audit metadata.

### Daily checks

1. Open **Trade audit**. The page checks the saved live mapping and the latest audit snapshots on arrival, after a local import, when the page becomes visible again and once a minute while visible. **Check charts** refreshes the checks immediately. These checks do not run an import, submit orders or refresh MultiCharts itself.
2. Check the time of the last completed bar. A readable snapshot can still be stale. During normal trading, one chart interval is allowed for the open bar. During supported regular breaks, history must reach the preceding close. A stale snapshot can still cover a historical date range. Each saved report checks coverage against its own cutoff.
3. Resolve any configuration warnings. The page compares the saved source workspace with the audit key, strategy, series and input values reported by the audit study. Routing and mirroring must remain off on the copy. If a previous key for that chart still has a file, the page can compare the new mapping with its saved predecessor. This does not extend the predecessor's historical coverage. The check cannot see unsaved live edits, independently verify the installed strategy binary or prove uninterrupted execution.
4. Import the chosen range. Check the strategy overview first. **Inspect** selects one chart and its account. Review discrepancies and evidence gaps before expanding **Show all executions**. **Report coverage and source evidence** includes the detailed mapping, differences and source downloads. The overview works on older saved reports using their original findings.

**Incomplete audit** can appear with all chart histories up to date and every execution matched. Chart freshness checks the simulated bars. Verifying historical Auto Trading separately requires an accepted order ID that links the controller session to one specific chart. Two strategies on the same contract and interval cannot be distinguished by those fields alone. A session with no link leaves automation unverified even if the strategy simulated zero trades. Reopening the workspace cannot rebuild missing order links.

**Expected entries** counts simulated entries, including entries into still-open trades. **Filled entries** counts unique physical entry orders with a fill on that account and contract, wholly inside the interval. A partial fill counts as one order. A split submission can have multiple order IDs. Entries on other contracts appear separately. Manual orders and follower routes have their own reviews. The missing and unexpected columns count explicit execution findings, including exits. Never subtract the entry counts to infer missing trades. A dash indicates uncertainty. Unknown or partial expected history cannot certify a clean audit. The execution totals below include both entry and exit legs. Provisional matches remain under review even when hidden from the exceptions list.

The installed COM server allowed status and title queries but rejected Workspaces with 0x80070005. This implementation uses the chart SDK's StrategyInfo.Signals and Positions collections. It never requires COM control of an active workspace. Old Excel downloads, workbook uploads and expected-execution CSVs remain supported. An invalid snapshot is reported for investigation.

## Historical Strategy Performance Reports

The Excel comparison uses the **List of Trades** in MultiCharts .NET 17 historical backtest workbooks. A backtest execution represents what the simulator filled under the supplied settings. Only separate live evidence can establish what the running chart actually instructed. The comparison works without a decision recorder or an AlphaQuest strategy replay.

### Manual recovery

On the isolated installation export a historical Excel workbook with **List of Trades**, **Trade Analysis** and **Settings** from a separate chart with Auto Trading and mirroring off. Under **Import a file or check expected executions**, select the workbook and its saved chart, or enter a manual mapping including the chart time zone and effective date. Click **Import past 24 hours**, **Recalculate this window**, or import it alongside a saved order capture. An uploaded workbook compares only that chart. Other strategies remain outside report coverage. An uploaded workbook never launches a workspace. The independent optional CSV still represents the complete all-account execution plan.

### Evidence rules and limits

- A saved workspace supplies the chart inventory. Only identified, single maintained signals on regular CME/CBOT exchange-time minute charts in the recognized workspace format are admitted. Non-strategy windows such as the Telegram monitor are skipped. Review saved broker symbol mappings at rollover. The checkout and installed-file hashes have separate meanings. Neither attests to the running binary.
- Report range, trade totals, settings, columns, named entries, exits and whole quantities are checked. The first and last report timestamps bound coverage. They cannot prove continuous tick history or exact intrabar order. An unsupported open-trade layout, inconsistent totals, ambiguous DST timestamps, invalid workbook, or mismatched strategy prevents a clean result. Supported files are at most 16 MiB each with 48 MiB total base64 evidence per import.
- Each entry and exit belongs to the half-open UTC audit window independently. A candidate needs the same profile, account, strategy and signal or linked leader ticket. Matching allows one bar plus one second before the simulated timestamp through 60 seconds after it. A resting fill uses completion time. Competing executions need review. Aggregation requires a single shared leader ticket with matching total size. A combined reversal without verifiable legs needs review. Quantities crossing the boundary cannot be assigned from a cumulative SDK fill alone.
- An expected market fill without execution requires covered account history, configuration, report and elapsed matching time. A simulated resting fill alone does not prove a broker trigger. An unused cancelled OCO leg does not create an expected execution. Partial fills, rejections, wrong direction and wrong terms have separate findings. Unexpected executions require unique chart attribution and report coverage. Manual and unattributed orders remain available for execution review. An account with no retained history can have unknown coverage.

### Execution context in new reports

Run **Import past 24 hours** or select a date range. To investigate an existing
capture with the updated rules, open it and choose **Recalculate this window**.
AlphaQuest reuses the retained orders and reads the available chart histories
and desktop traces again. The original report stays available. **Download report
and source evidence** includes the normalized trace records, filenames, line
numbers and SHA-256 digests. Reopening a saved report requires no local logs.

- **Expected time** uses the opening time for the maintained strategies' named
  next-bar market orders. Subtract one chart interval from the simulated bar
  timestamp. The opening time determines window membership. The finding shows
  both timestamps in Eastern time. An order generated from one second before
  until three seconds after the open takes priority over an overlapping adjacent
  bar. Duplicate candidates at the same open still need review. Execution
  quality measures completion relative to the displayed time. Downloads keep
  the original bar difference in `seconds` and add `seconds_from_due`.
- **Desktop history** reads the installed MultiCharts .NET64 version directories
  under `%LOCALAPPDATA%\TS Support\MultiCharts .NET64`. In
  `Logs\MultiCharts64\ATCenterProxy_*_Trace.txt`, profile changes must retain
  the same full account and identify the feed using the profile name. The
  object ID belongs to that desktop process. A change gives account context
  only. AlphaQuest never rewrites a simulated price, contract or effective date
  from a profile change.
- **Automation** uses `Logs\TradingServer\ATOrderController_*_Trace.txt` for
  controller starts, activity and stops. The reader uses the VPS local time
  zone. Changing that zone after recording can invalidate the timestamps.
  A controller must have an accepted order with the retained MultiCharts ID,
  contract and generation time within five seconds, and a unique matching
  profile, account, workspace, strategy and bar duration. Check the linked
  order ID in the timeline. Controller activity alone cannot prove that
  the broker was connected or a strategy callback ran.
- **Automation inactive** requires a recorded stop and a subsequent linked
  start for the same controller and chart in the same trace. **Live contract
  differs** identifies an observed controller on another contract. Both need
  review. For automatic desktop comparisons, **Automation unknown** replaces
  a missing execution when there is insufficient linked activity. Rotated
  logs, anonymous controllers and restarts can leave gaps. An uploaded
  standalone workbook keeps the existing historical comparison rules.
  The audit never treats the disabled simulation workspace as evidence
  that live trading was off.
- **Session coverage** recognizes the regular daily break and Friday close
  through Sunday reopening in Chicago time for default CME NQ, MNQ, ES and MES
  trade series. History must reach the regular close. Custom sessions, holidays
  and early closes receive no special allowance. See the
  [CME equity-index trading hours](https://www.cmegroup.com/markets/equities/sp-500-and-nasdaq-100-futures.html).
- **Manual position closes** lists unbound manual `Close Position` fills.
  Expand a close to inspect possible earlier strategy entries on the same
  account, profile and contract. A link requires complete retained history,
  opposite sides, earlier settled entries and an exact quantity balance.
  Partial, competing or boundary-crossing positions can prevent a link.
  The association remains provisional because opening inventory and lot
  assignments are unknown. It never supplies a strategy exit or changes the
  independent expected CSV.

### December 22, 2026 synchronization verification

The synthetic Chrome journey uses a temporary loopback portal and temporary files.
Run from an environment with the browser extra and Google Chrome installed.

```powershell
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = 'chrome'
python -X utf8 -m pytest -q tests/test_multicharts_audit_browser.py -k "sync_after_reload or zero_trades"
```

The first case imports a Relative Strength chart for Primary, reloads mid-capture,
and confirms one contract from December 6 at 18:00 Eastern, three from December 7
at 09:00, and removal at 14:00 the same day. The test deletes the temporary one-contract
SDK file and checks the saved source audit download. Reopening the first capture and recalculating
matches the one-contract entry at 06:59 and three-contract entry at 10:59 Eastern.
The test checks the downloaded evidence for both quantities and verifies no further
order read on recalculation. The second case verifies zero trades with unverified
automation, then replaces the history with a Data2 error. The overview must report
unavailable history. The fixture servers shut down after the journeys.

The focused run passed 166 checks, including ten Chrome journeys. The checks include
archived evidence recovery, simultaneous chart ownership, open and closed positions across
a size change and changes after the cutoff. Windows chart doubles
and a process-inventory fixture exercised accidental Auto Trading evidence, duplicate,
obsolete and modified copies and launch denial. Some legacy tests explicitly mock the
launcher or Excel exporter. These checks do not demonstrate broker isolation.
See [the safety boundary](multicharts_positions.md) for the remaining qualification.

### Qualification on December 19, 2026

The original Relative Strength backtest workbook ending December 17 yielded 15 entries and 15 exits. The archived VWAP workbook yielded 472 entries and 472 exits. For the December 14 retained capture, Relative Strength's one-contract entry and stop exit matched provisionally under the later saved configuration. The unused profit target generated no extra execution. These are checks against saved evidence. The actual configuration effective that day has not been verified.

The browser journey uses a temporary portal and controlled workbook and order inputs. Run `tests/test_multicharts_reports.py`, `tests/test_multicharts_workspace.py` and `tests/test_multicharts_audit_browser.py` with the audit checks below. The current portal blocks the former desktop export.

The interactive workbook export succeeded. The subsequent automated desktop trial reached the chart menu but did not complete the Excel export. During a retry, the existing Live window became unresponsive around the time of a desktop disconnect. Windows recorded the disconnect after the last UI trace. The cause is unresolved. The two fresh SDK checks then timed out. The disconnected-session guard was verified. The former helper has since been disabled. Do not use a new desktop trial to recover a hung trading session.

## Optional live decision evidence (separate legacy workflow)

Workspace synchronization needs no decision recorder. The older isolated-paper procedure below is independent of this update.

**Import past 24 hours** captures the strategy decisions, retained orders and available mirror journals in one report. The recorder runs inside the chart process while the portal is closed. Capture uses the portal's Windows user and reads daily files under `%LOCALAPPDATA%\AlphaQuest\SignalAudit`. An optional manual CSV runs its own complete-plan checks. A saved audit contains the evidence available when it was made. Earlier periods without the recorder have unknown decision coverage.

### Install on an isolated paper workspace

1. From the repository root on the VPS, build the reader and a fresh recorder package. The second command prints its new package directory and checks the shared DLL, wrapper and each maintained signal against the local SDK.

   ```powershell
   .\scripts\build_multicharts_audit.ps1
   .\scripts\build_multicharts_signal_audit.ps1 -Python .\.venv\Scripts\python.exe
   ```

2. In an isolated MultiCharts .NET installation or paper workspace with the study stopped, follow the [shared runtime installation](../multicharts/README.md#L519). The package root contains a versioned `AQOrderMirrorRuntime_*.dll`, the `AQMultiAccountRouting.cs` Function wrapper and the five signal sources. In PowerLanguage .NET Editor reference that DLL, System.Runtime.Serialization and System.IO.Compression on the Function, paste the wrapper and compile it. Reference the same runtime from each participating signal and compile its matching source. The `compile-check` subdirectory contains build checks only. Keep a single runtime version across cooperating studies. Installing a new version requires a coordinated study reload. Avoid replacing a loaded DLL or recompiling unrelated live studies.
3. On a one-minute Relative Strength chart with its synchronized ES series, select the intended Paper Trader account. For the first check leave followers empty, preview off and order mirroring off. Set **MultiAccountInstanceId** to a unique, persistent 32-digit hexadecimal GUID for each signal instance. Retain an existing saved ID. For a new unbound paper chart, PowerShell `[guid]::NewGuid().ToString('N')` generates one. If the chart uses symbol mapping, set **AuditBrokerSymbol** to the exact dated broker contract. A blank input uses the chart symbol. Update this input at rollover. Save the workspace.
4. Run the configured chart in real time with Auto Trading on the isolated paper account. Close the portal for at least two completed bars. Check the recorder directory for a new `.jsonl` file. Each calculation should have a begin and complete record with consecutive sequence numbers and the same run ID. Orders appear only on actionable decisions. Recalculated history, optimization and chart clicks do not provide live decision evidence.
5. Open the local AlphaQuest portal in the same desktop session and click **Trade audit → Import past 24 hours**. Expand **Chart coverage** and check the account, dated contract, chart ID and Eastern timestamps. On the next qualifying decision compare the displayed signal, order ID, quantities and disposition with the paper chart and Order and Position Tracker. Download the JSON and reimport it through **Import saved capture**. The generated comparison is in `report.automatic`, original events in `evidence.capture.signal_log`, and retained-account history bounds in `evidence.capture.profiles`.

### How to interpret the comparison

- The five signals share a recorder around their managed market, stop, limit, stop-limit and reversal sends. It queues the intent before the underlying SDK Send. A background writer appends immutable snapshots. An interrupted write, lost sequence, incomplete calculation, restart, unsupported resolution or stale chart can leave a gap. A process crash can lose queued events. Any period outside observed intervals has unknown coverage. A chart with no evidence even in the preceding day may be absent from the inventory.
- The ID combines the pinned chart, profile, account, strategy, contract, chart bar, instruction and logical identity. Repeated observations with the same run and sequence are deduplicated. Simultaneous charts with indistinguishable attribution and multiple physical candidates require review. Next-bar orders are checked through the next observed contiguous bar calculation. The due time shown is an upper bound. For this-close orders the displayed time is the decision time. Until the next calculation confirms the interval, an absent order can remain pending. A gap or an order spanning the cutoff prevents a confirmed in-window fill comparison.
- A missing submission requires a complete decision, adjacent covered minute bars, an identified chart and account, a connected profile with the account listed, unrestricted SDK capture, and retained account history beginning by the decision. The reader takes the earliest retained generation time as evidence of the history range. This cannot establish broker activity that MultiCharts never received. A first-ever missed order on an empty account can therefore be unknown. Unexpected fills require a covered interval and a named strategy declaration. Manual or unattributed fills still appear in execution review.
- The execution expectation for a market order is its requested quantity. A resting stop or limit has a submission expectation and a conditional fill. Reaffirming a working order across adjacent bars keeps its original decision. Unused cancelled protection can have zero fills. Native stop loss, profit target and session-close directives record the instruction, amount and position where available. Their activation and execution cannot be inferred from the directive alone. The audit associates observed native exits by strategy, name, contract, account and interval. A reversal reported as one combined order needs separate leg evidence.
- Follower fill expectations use the journal's frozen allocation and recorded leader fills for the logical ticket. Review the allocation and physical IDs in **Evidence**. The follower order quantity can be unknown when only its execution allocation is established. Corrections, external intervention, missing links, legacy derived brackets and conflicting or incomplete ticket evidence limit coverage. A scope with no linked routes has unknown follower coverage.

### Reproduce the controlled checks

Run these from the repository root with the test environment on the VPS.

```powershell
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = 'chrome'
.\build\audit-312\Scripts\python.exe -m pytest -q tests/test_multicharts_signals.py tests/test_multicharts_audit.py tests/test_multicharts_audit_review.py tests/test_multicharts_audit_browser.py
```

The Windows browser test runs the real Relative Strength CalcBar and shared Send wrapper with chart doubles. Historical warmup yields no live records. One simulated live decision on SIM 001 yields one RS.L intent for two contracts with mirroring disabled. The fixture withholds the retained order. Expect **Missing submission**, 2 expected, 0 submitted and 0 filled. A second portal fixture verifies rejection, a one-of-two partial fill, an unused OCO stop, a follower shortfall of one and an unobserved interval. These checks exercise the portal with controlled evidence. Installed study callbacks, real broker mappings, actual paper fills and live follower timing still require observation after deployment.

## On the MultiCharts VPS

1. From this checkout, build the history reader in PowerShell.

   ```powershell
   .\scripts\build_multicharts_audit.ps1
   ```

2. Run the AlphaQuest portal from this branch in the same Windows desktop session and user account as MultiCharts. Open **Trade audit → Import past 24 hours**. The button reads history and saves a local audit. The helper subscribes to a private SDK context and reads the active and archived AlphaQuest routing journals. It sends no orders or connection commands.
3. Review the findings, expand **Accounts in capture**, and use **Show orders** to inspect discrepancies and unresolved attributions. **Saved audits** reopens prior results. **Download report and source evidence** includes the capture and any expected-execution CSV. Reimport under the same comparison version preserves the report identity. A newer comparison version can produce a different report.

The default reader path is `build/multicharts-audit/ReadMultiChartsAudit.exe` under the checkout. For a separately installed portal, set `ALPHAQUEST_MC_AUDIT_READER` to the absolute path of the built executable. For a custom vendor install, build with `-Installation <directory>` and set `ALPHAQUEST_MC_SDK` to that directory at runtime.

For automatic auditing on another machine, download the full report from the VPS portal and use **Import a file or check expected executions → Import saved capture**. The standalone SDK reader in the following PowerShell example creates an orders-only UTF-8 JSON capture. The local portal adds the separate live recorder log.

```powershell
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$capture = & .\build\multicharts-audit\ReadMultiChartsAudit.exe
if ($LASTEXITCODE -ne 0) { throw 'MultiCharts capture failed' }
$file = Join-Path (Get-Location) ('mc-audit-' + [guid]::NewGuid() + '.json')
[IO.File]::WriteAllText($file, $capture)
```

Rebuild the reader with `scripts/build_multicharts_audit.ps1` when upgrading to date ranges. Two UTC arguments specify the inclusive start and exclusive end. For example, run `& .\build\multicharts-audit\ReadMultiChartsAudit.exe 2026-12-14T05:00:00Z 2026-12-16T05:00:00Z` for the two Eastern days above. A single UTC end still selects the preceding 24 hours. The report records the capture time separately. Journal episode totals describe the state observed at capture.

## Reading the result

- **Matched** means the execution agrees with the available issued-order checks. For the five maintained strategies, the reader embeds the named order's side, entry/exit role, type and source-file hash from the checkout used to build it. A different installed strategy revision can produce different terms. This review does not recalculate the indicator setup on historical market data.
- **Discrepancy** identifies a concrete difference such as the opposite side, a terminal partial fill, an execution through a limit, a rejected strategy order or a mismatch with a supplied expected execution. An unfilled cancelled resting stop or limit can be the unused leg of a bracket. Those records stay in the evidence.
- **Needs review** identifies missing or ambiguous evidence. The audit requires physical key and generation fingerprint to link a manual-labelled follower to its router ticket. A nearby leader fill or a matching price alone cannot establish ownership. Router corrections and operator interventions are identified. The SDK supplies cumulative fills, so an open order or an order spanning a window boundary may lack the timestamps needed to allocate its fills to this day. The report shows such orders separately from its confirmed in-window count.
- **Follower routes needing attention** compares the recorded buy and sell quantities for the whole routed episode with its frozen sizing. A missed round trip can show a discrepancy even if both accounts finished flat. An episode can span multiple audit windows. The follower finding belongs to the destination account.
- The inventory distinguishes currently listed accounts from historical accounts, including disconnected profiles. MultiCharts retention and the availability of local routing journals determine coverage. A broker execution never received by MultiCharts, or a setup that never produced an order, requires independent evidence.

## Checking for missing executions or wrong allocations

Supply an optional expectation CSV before importing from the VPS or a file. Use a complete list of expected **executed orders** across the audited accounts for the window. One row describes one account's expected order and its whole quantity. Use the displayed strategy and signal identifiers, including the durable chart instance for router-owned orders. The time range is start-inclusive and end-exclusive and must fall within the capture window. A header-only file explicitly expects zero executions.

Synthetic example for an audit spanning December 7 in UTC:

```csv
profile,account,strategy,signal,symbol,side,quantity,from_utc,until_utc
Paper Trader,SIM 001,OFB_RelStrength_Signal,RS.L,MNQZ6,Buy,2,2026-12-07T14:00:00Z,2026-12-07T14:05:00Z
```

A two-contract buy under the named signal on that account and inside the submission interval satisfies this expectation. A one-contract fill gives a quantity discrepancy. The same trade on another account produces an unplanned execution and a missing expected order on SIM 001. Multiple candidates remain ambiguous. With no CSV, the audit uses the issued orders and available journal evidence.

## Verification

### Investigating a report in the portal

Open **Trade audit**, select a saved audit, and read the filled-order counts first. They count physical orders with a fill whose entire lifetime falls inside the audit window. The next line counts zero-fill failed submissions, missing and ambiguous CSV expectations, and follower episode findings. A separate line counts open or boundary-crossing fills, conflicting physical identities and orders retained only as evidence. One failed submission can also explain a follower shortfall.

Expand a failed account to see consecutive runs of the same terminal state and broker reason, their first and last Eastern times, and the strategy/signal counts. The full profile and account distinguish a broker account from an unassigned submission. During a local portal capture AlphaQuest reads the current Rithmic proxy traces available to the portal's Windows user. A rejection requires a matching native order ID in UserMsg, contract and terminal time within two seconds. External liquidation requires a matching native order number, terminal fill, contract, time, side, manual marker and the explicit broker actor LucidTradingLiq. Conflicting or missing links leave the reason unavailable. The download retains the normalized finding, source line reference and line digest. A saved capture can carry its own broker evidence.

**Account coverage by signal** lists routable ticket evidence and independent CSV expectations. Follower expected quantity comes from the router's historical ticket allocation using the leader's filled quantity. Actual follower quantity comes from the ticket journal at capture. The average price uses captured physical fills weighted by filled quantity. A leader row shows submitted and filled quantities. A missing plan row has zero observed executions in the compared records. An ambiguous plan match has unknown filled quantity. Older captures can lack ticket-level quantities. A connected account or a similarly timed trade alone cannot establish an intended follower.

Use **Order evidence** to compare direction, role, contract, order type, quantity and prices against each available source. **Trade timeline** shows submitted orders, cumulative fills, terminal states and linked broker events in Eastern time. It first looks for a router episode on the account and contract, then a native OCO group. Otherwise the title identifies the broader account/contract activity. An unfilled cancelled resting bracket leg appears as lifecycle evidence. A submitted stop and a recorded market order can show a type difference even when the capture contains no trigger or conversion event.

Combine status, account, strategy, signal, order source, execution state, broker reason and investigation filters. Under **Investigation**, save a note and optional statement, ticket or log reference, and mark the order investigated or reopen it. Each save appends a dated entry to that order in that report. The original finding remains visible. The evidence download includes the local review history under `review_notes`. Import reads the capture and expected CSV; investigation notes belong to the catalogue where they were entered.

The December 8, 2026 installed check used the portal's import button at 7:59 p.m. Central. The two connected profiles listed four accounts. The disconnected qualification profile contributed three further account names from retained history. The window contained two executions on Paper Trader / SIM 001. The Relative Strength signal bought one MNQZ6 at 26,626.25 under `RS.L` and sold one at 26,702.50 under `RS.LF`. Both agreed with their named signal declarations. No expectation CSV was supplied. A separate retained paper window ending December 8 at 00:00 UTC returned 132 filled orders, including 83 mapped follower orders, eight orders needing review and eight episode-level follower findings.

The downloaded [VPS report and capture](../build/multicharts-audit/verified-portal-audit.json) and [portal screenshot](../build/multicharts-audit/verified-portal-audit.png) reside in the ignored local build directory. Reimport the download to reproduce those exact results after the rolling window moves. To inspect the saved demonstration in the portal on this checkout, run the following from PowerShell and open `http://127.0.0.1:8015/#trade-audit`. Ctrl+C stops the foreground server.

```powershell
$env:ALPHAQUEST_DATA_DIR = (Resolve-Path .\build\multicharts-audit\demo).Path
& .\build\audit-312\Scripts\python.exe -X utf8 -m uvicorn alphaquest.app:app --host 127.0.0.1 --port 8015
```

Run `python -m pytest -q tests/test_multicharts_audit.py tests/test_multicharts_audit_review.py tests/test_multicharts_audit_browser.py`. The browser journey imports a capture, opens a cancelled bracket leg in an OCO timeline, filters findings, saves an investigation note, downloads the evidence and reopens the saved result. On this VPS use `ALPHAQUEST_TEST_BROWSER_CHANNEL=chrome` for the installed browser.
