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

## Qualification results

As of 22 December 2026 these are historical reference periods in UTC. A leg
is one entry or exit. A dash means no comparison was possible. No installed
strategy is qualified from this investigation.

| Strategy | Reference period | Closed trades / legs | Matched legs | Mismatched legs | Data equivalence and verdict |
|---|---|---:|---:|---:|---|
| Relative Strength | 2026-08-05 to 2026-12-22 | 15 / 30 | — | — | Legacy SDK. Dated synchronized pair missing. Unqualified |
| Noise | 2026-11-10 to 2026-12-22 | 35 / 70 | — | — | Legacy SDK. Dated minutes missing and 15m path differs. Unqualified |
| Overnight Bias ORB | 2026-09-21 to 2026-12-22 | 19 / 38 | — | — | Legacy SDK. Same path and data gaps. Unqualified |
| Twin Continuation | 2026-02-18 to 2026-12-22 | 56 / 112 | — | — | Legacy SDK. Dated minutes missing. Unqualified |
| VWAP Pullback ADX | 2021-01-05 to 2024-12-31 | 472 / 944 | 944 | 0 | Exact archived gross comparison. No current deployment or feed qualification |

The four histories parsed under earlier keys. They end flat. Their first
bars, resolved sessions, study builds and chart initialization still need
independent verification. The separate September–December Relative Strength
workbook is not added to the SDK count. Timestamps on SDK files cannot prove
whether an older copy is active. Have the operator independently check exposure
and any legacy copies. AlphaQuest never inspects or changes trading controls.

Local ignored evidence from this investigation is in
`build/independent-reference-inventory.json` (parsed legacy legs, source digests,
settings and blockers) and `build/independent-vwap-final.json` (workbook and
replay legs, exact mapping, source identity, comparison and gross totals).
Back up these private files outside the checkout before cleaning build outputs.
The original NQ design ties NQ TIP to the supplied NQ export. Its 1,415,817
Eastern-labelled minutes cover the 2021–24 study. The archived commission
is excluded from both gross totals. Reproduce with the original private
archive and a **new** output filename from the repository root.

```powershell
.\.venv\Scripts\python.exe -X utf8 -m scripts.compare_archived_vwap artifacts/vwap-validation-20261210 "$HOME\Downloads\ofb_bars_NQ.csv" build/vwap-recheck.json
```

The script checks original workbook and dataset hashes before running. It
uses the historical study model, including the recorded leading bar count.
The study does not admit a continuous contract into daily replay. Neither
the archived comparison nor the Chrome fixtures prove equivalence for Live.

## Installation and activation

1. Use the existing private Windows checkout, Python 3.12 environment, portal
   account, data directory and date-range-capable retained order reader.
   No additional packages, data subscription, service, study build or broker
   connection is required. Keep the existing `ALPHAQUEST_DATA_DIR`. If the
   reader is elsewhere, set `ALPHAQUEST_MC_AUDIT_READER` to its absolute path.
   Default configuration is `$HOME\Desktop\Live.wsp`. Only set
   `ALPHAQUEST_MC_AUDIT_WORKSPACE` for a different trusted saved file.
2. Arrange an authorized portal maintenance window. Check `.\portal.cmd status`.
   Back up the existing catalogue and evidence while idle. Do not switch
   branches under an active portal or interrupt research jobs. On this VPS
   the feature branch is already checked out. For another clean checkout use
   `git fetch origin feature/independent-trade-audit-replay` followed by
   `git switch feature/independent-trade-audit-replay`. Verify
   `git rev-parse HEAD` against the reviewed commit.
3. Configure the archive below in the portal user's environment. Keep account
   data, files, absolute paths, credentials and signed-off review notes private.
   The trusted directory must be writable only by authorized local operators
   and the approved publisher for its own data files. The manifest is an
   administrative trust boundary. No browser upload can authorize replay.
4. When the portal is stopped and activation is authorized, run these checks
   and start a single portal from the repository root. If the reader is
   missing, follow [reader setup](multicharts_trade_audit.md#on-the-multicharts-vps)
   in a separate checkout. Never operate MultiCharts to activate this update.

```powershell
.\.venv\Scripts\python.exe -X utf8 -c "import uvicorn, alphaquest.multicharts_replay_history"
Test-Path .\build\multicharts-audit\ReadMultiChartsAudit.exe
.\portal.cmd start
```

Open <http://127.0.0.1:8000/#trade-audit>. Check for the saved strategy count,
configuration history and source declarations. Use `.\portal.cmd stop` only
for an authorized shutdown of that managed portal. Keep external portal
launchers under their current owner's control.

## One-time source binding

The importer automatically reads current published files on each requested
audit. It does not request a feed, drive QuoteManager or install a scheduler.
No suitable recurring publication was present during inspection. An authorized
operator must supply an existing automatically updated archive or approve a
noninterfering scheduled publication. The vendor ASCII scheduler is a possible
upstream source. Its actual header, bar labels, completeness, correction
behavior and latency on this installation remain unverified. Do not change
production settings or try a historical download to work around this gap.

Use `%LOCALAPPDATA%\AlphaQuest\TradeAuditReplay` or set `ALPHAQUEST_MC_REPLAY_DIR`
before portal start. The directory holds `sources.json` and referenced files.
Example with illustrative contracts and provider only, using a verified count
of prior trading sessions for Days Back.

```json
{
  "series": [
    {"symbol":"MNQZ6","provider":"Example","identity":"reviewed-primary-v1","file":"MNQZ6.csv","timezone":"America/Chicago","days_back":"sessions","convention":"CME-Default-trade-1m-close"},
    {"symbol":"MESZ6","provider":"Example","identity":"reviewed-secondary-v1","file":"MESZ6.csv","timezone":"America/Chicago","days_back":"sessions","convention":"CME-Default-trade-1m-close"}
  ],
  "references": []
}
```

- Use the exact saved case-sensitive Symbol and DataFeed, one source per
  pair, with distinct series files. Keep stable identities across routine
  updates. Change identity for a different feed, aggregation or roll policy.
  Add new dated contracts on rollover and retain old sources. No continuous,
  substituted or mixed real-time calculation symbols. A separate saved
  AuditBrokerSymbol can map NQ calculation to MNQ execution. Replay preserves
  calculation point value and uses the broker contract for order checks.
- Publish complete chronological UTF-8 CSVs atomically before import. Use
  `Date,Time,Open,High,Low,Close,Volume,UpVol,DownVol`, MM/DD/YYYY and
  HH:MM or HH:MM:00. Angle brackets and TotVol/DnVol aliases are accepted.
  Each row is a completed one-minute trade bar, labelled by its close in
  the specified IANA timezone. Never invent trades or fill missing minutes.
  An existing authorized AlphaQuest minute dataset can replace `"file"`
  with `"dataset":"existing-id"`. Symbol, columns, timezone and content
  hash must agree. Normal research access controls apply.
- Verify the saved history rule. `calendar` (default) subtracts calendar
  days from the cutoff's Chicago date and begins at midnight. `sessions`
  counts prior sessions and includes the preceding evening open. An explicit
  period uses its saved start. All series need the same range convention.
  The earlier of the version end and audit cutoff bounds calculation.
  Complete history must include initialization before the interval. A long
  custom range may exhaust warmup. A missing even potentially tradeless minute
  is a gap until independently resolved.
- Default CME equity index sessions use Chicago civil time with reviewed
  pauses, weekend and holiday exceptions. The audit-only extension through
  2026-12-31 uses [Thanksgiving](https://www.ampfutures.com/news/holiday-trading-schedule-thanksgiving)
  (Nov 26 noon and Nov 27 12:15 Central) and
  [Christmas](https://www.ampfutures.com/news/christmas-holiday-trading-schedule)
  (Dec 24 12:15 and Dec 25 closed). For later dates supply a reviewed full
  calendar via top-level `"calendar":"reviewed.csv"` with the exact
  `calendars/cme_nq_closures.csv` schema. Do not edit the research calendar.
  Verify the resolved chart session independently. A Default name is insufficient.

## Qualifying a configuration

1. Import a known historical period and confirm the actual deployment times.
   Inspect **Report coverage and source evidence** and expand **Replay inputs,
   market data and qualification**. Download the report. Under
   `evidence.performance.books[i].replay` check `configuration`, `ranges`,
   `mapping.rows`, `mapping.values`, `identity.scope` and `market`.
   A missing source digest, invalid model or uncovered warmup must be resolved
   before use. **Unqualified strategy** means the replay lacks a reviewed
   reference. **Version or scope changed** requires review of the differences.
2. Preserve an independent historical AT-off SDK file or historical Strategy
   Performance Report with mirroring off as a stable local file. Check exact
   inputs, bars, period and reference settings. The reference must include a
   closed trade and end by the audit cutoff. Never use live fills, an active
   writer, an earlier key alone or a synthetic history to certify a deployment.
   Match the original historical build to the saved source and wrapper,
   independently checking differences and dependencies. If missing, obtain
   one suitable historical reference and build evidence for that exact scope.
3. Add one object per distinct scope to `references` in the same manifest.
   Replace placeholders with the actual signal, file, lowercase SHA-256 of its
   bytes and `identity.sha256` from the report. Use `(Get-FileHash -Algorithm
   SHA256 -LiteralPath $file).Hash.ToLowerInvariant()` for a local file.
   For Excel omit `reference_key`. For SDK use the independently established
   original 64-hex historical key. Leave the market hash and review fields
   blank for the initial comparison.

```json
{
  "signal": "OFB_RelStrength_Signal",
  "file": "historical.aqtrades",
  "reference_key": "original SDK key",
  "reference_sha256": "file hash",
  "scope_sha256": "scope hash",
  "market_sha256": "",
  "source_review": "",
  "data_review": "",
  "session_review": "",
  "execution_review": ""
}
```

4. Recalculate and inspect `replay.qualification.comparison.rows` for each
   reference and replay leg and the list of differences. Compare the evidence
   to the original chart data including Data2, first and last labels, source
   corrections, session rules, lookback and OHLC path. Inspect `reference_market`
   when present, otherwise `market`. Verify its exact minutes by base64 decoding
   then zlib decompressing each `snapshots[].csv_zlib_base64` and comparing
   SHA-256 to the snapshot's hash. Record the independently checked
   `qualification.reference_market_sha256` in `market_sha256`. Document the
   implementation/build, data, session and execution reviews in the four
   respective fields with evidence locations and dates. These are trusted
   human attestations. Nonempty text by itself proves nothing.
5. Recalculate. Expect **qualified** only with complete deployment evidence,
   all four reviews, matching hashes, no model warnings and exact ordered
   historical parity. A changed reference or altered reference minutes prevent
   qualification. Preserve the old evidence. Investigate each mismatched row,
   gross or open-position difference before any new review. Never adjust
   parameters or loosen equality to pass. This scope can serve another
   instance with identical calculation assumptions. Account and routing
   changes still require historical attribution. Neither a source hash nor
   the review can attest to the binary currently executing.

## Daily use and changes

1. Save Live.wsp after normal authorized configuration. Open **Trade audit**
   and click **Import past 24 hours**. For custom history select **Custom
   dates** and set both inclusive Eastern dates first. Reloading the browser
   rejoins a running import. Check **Saved audits** after a failed connection.
2. When a new version needs confirmation, expand **Strategy mapping and
   configuration history** and **Review unconfirmed times**. Enter the actual
   **Effective time (Eastern)** for each deployment or removal and select
   **Confirm time**. Use **Correct time** for a known correction. Never infer
   historical deployment from a save timestamp. Select **Recalculate this
   window**. Unchanged confirmed versions need no routine interaction.
3. Import after each quantity, input, account, timeframe, source or series
   change. Preserve stable IDs across edits. A Monday size of one followed by
   three on Wednesday at 10:30 Eastern and Friday removal requires three
   independently established observations. Version starts are inclusive and
   ends exclusive. Keep both source histories and qualify material changes
   separately. Missing intermediate versions, restart uncertainty and
   positions or orders crossing a change need manual evidence. Never resize
   earlier positions. Overlapping identical instances need unique routing
   evidence for attribution.
4. Read **Inspect** and **Show all executions**. Distinguish missing retained
   submissions, unfilled or rejected orders, quantities, slippage, possible
   historical model divergence and automation evidence. Followers use only
   historical allocations and actual leader evidence. A simulated trigger
   cannot establish broker fillability or prove that an order was sent.
   A qualified zero can coexist with unverified automation.
5. **Saved audits** reopens the original. **Recalculate this window** retains
   the capture and cutoff, checks current sources and catalogue corrections,
   and links the previous report with a before/after summary. Download both
   independently. Recalculation can expose a new gap after archive removal.
   Original snapshots and verdicts remain in the existing audit catalogue.

## Architecture, limits and verification

`multicharts_export.collect` reads each immutable observed template selected by
`multicharts_mapping`. `multicharts_parameters` translates explicit typed fields
and records routing, diagnostic and live-only inputs separately. Missing or
unknown calculation inputs reject. `multicharts_market.Archive` checks sources
and snapshots. `multicharts_replay` calls the ordinary registered strategy
and execution engine through a cutoff observer. It retains open positions and
pending intents without generating a research end-of-file liquidation. The
saved result includes initialization history. Only applicable interval legs
enter reconciliation. The execution minute's close labels the bar. Its start
is the next-open comparison time even for 15-minute decisions.

`multicharts_qualification` binds the strategy, historical signal digests,
observed local wrapper, checkout dependencies, Python model, mapping, calendar,
contract, series, history settings and source declarations. Older observations
cannot reconstruct a missing historical assembly or wrapper. Independent
source review is essential. `multicharts_parity` compares ordered legs.
`multicharts_performance` compares separately retained orders, automation
traces and historical follower tickets. `multicharts_audit_api` saves both
evidence and findings under the existing catalogue. No replay function
receives broker executions, an order sender or a mirroring controller.

Supported automated models use regular CME exchange-time minute bars, no
IOG, declared sizing, zero chart slippage and commission, and the exact chart
settings checked in `multicharts_parameters.MODEL`. Nonmagnified 15-minute
charts can only be provisional. Tick series, synthetic continuous rolls,
custom sessions, unsupported chart liquidation, incomplete Data2 and ambiguous
native protection remain outside qualification. The 64-version import bound
still applies. Data gaps may require a separately reviewed no-trade convention.
No production data availability, scheduled export latency or broker behavior
was measured.

The bounded process caches reuse parsed days and digest-verified replay results
for identical chart, scope, data and interval. Files are read again per import
to detect revisions. Changed cutoffs can require full initialization. The
four-chart synthetic normal API benchmark with 100/30/70/210 prior sessions
took 19.70 seconds daily, 12.39 seconds repeating the same window and 19.34
seconds for seven custom Eastern dates. This includes local validation, replay,
reconciliation and saving with synthetic orders and no qualification reference.
Run `python -m pytest -q -s tests/review_multicharts_replay.py` to repeat.

The focused verification run passed 246 checks including 12 installed Chrome
journeys. Temporary servers and synthetic sources exercise full reconciliation,
missing executions, wrong quantities, zero trades, follower shortfall, a
resize then removal, unavailable minutes, unqualified versions, reload,
custom history and saved report recalculation. Tests explicitly fail on
desktop preparation, launch, refresh or Excel automation in the new journey.

## Onboarding and maintenance

1. Register the existing Python implementation and Parameters in the strategy
   registry. Preserve the strategy sizing and research provenance contracts.
2. Add `StrategyAudit` in `AUDITS` and `ReplayContract` in `REPLAY` in
   `alphaquest/multicharts_audit_contract.py`. Use the [signal template](../multicharts/templates/SignalDecision.cs.txt).
   Declare series, resolution, exact C# input names, explicit constants,
   units and clocks, lookbacks, sizing, order names, timing, native exits,
   EOD, OCO, reversals and mirroring support. Check each folded name against
   the Python field type. Classify cosmetic inputs narrowly. Review new execution
   modes and dependencies before admission. Never add a broker callback.
3. Add focused declaration, market, parameter and historical round-trip
   fixtures. Exercise gaps, open cutoffs, order priority, entry protection
   and revisions. Use the commands below in an isolated test shell. The
   browser fixtures use temporary stores and shut down their own servers.
4. Perform the independent reference procedure for the supported scope.
   Repeat after material code, mapping, model, calendar, source or input
   changes. Preserve earlier records and numerical evidence. Review any
   shared engine change separately for effects on research results.
5. Normal saved Live.wsp discovery handles additional chart instances.
   An identical qualified scope needs no new code, study or registration.
   Confirm the deployment time only where the catalogue needs it.

```powershell
$env:ALPHAQUEST_DATA_DIR = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = 'chrome'
python -m pytest -q tests/test_multicharts_audit_contract.py tests/test_multicharts_market.py tests/test_multicharts_parameters.py tests/test_multicharts_replay.py tests/test_multicharts_parity.py tests/test_multicharts_qualification.py
python -m pytest -q tests/test_multicharts_sync.py tests/test_multicharts_reports.py tests/test_multicharts_replay_api.py tests/test_multicharts_replay_browser.py
```
