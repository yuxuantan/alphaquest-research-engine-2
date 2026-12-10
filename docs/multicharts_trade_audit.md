# Daily MultiCharts trade audit

Choose **Trade audit** in the desktop sidebar or mobile navigation bar, then **Import past 24 hours**. The audit uses the retained MultiCharts Order and Position Tracker history across profiles and accounts. The window is 24 elapsed hours ending when the reader starts. The **Submitted / completed** column shows US Eastern time with EST or EDT for each timestamp. The audit window and downloaded timestamps use UTC. Each row represents one physical order with its cumulative contracts and average execution price.

## On the MultiCharts VPS

1. From this checkout, build the history reader in PowerShell.

   ```powershell
   .\scripts\build_multicharts_audit.ps1
   ```

2. Run the AlphaQuest portal from this branch in the same Windows desktop session and user account as MultiCharts. Open **Trade audit → Import past 24 hours**. The button reads history and saves a local audit. The helper subscribes to a private SDK context and reads the active and archived AlphaQuest routing journals. It sends no orders or connection commands.
3. Review the findings, expand **Accounts in capture**, and use **Show orders** to inspect discrepancies and unresolved attributions. **Saved audits** reopens prior results. **Download report and source evidence** includes the capture and any expected-execution CSV. Importing the same download reopens the same report.

The default reader path is `build/multicharts-audit/ReadMultiChartsAudit.exe` under the checkout. For a separately installed portal, set `ALPHAQUEST_MC_AUDIT_READER` to the absolute path of the built executable. For a custom vendor install, build with `-Installation <directory>` and set `ALPHAQUEST_MC_SDK` to that directory at runtime.

If the portal runs elsewhere, capture on the VPS, then choose **Import a file or check expected executions → Import saved capture** in AlphaQuest. This PowerShell example creates a UTF-8 JSON file.

```powershell
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$capture = & .\build\multicharts-audit\ReadMultiChartsAudit.exe
if ($LASTEXITCODE -ne 0) { throw 'MultiCharts capture failed' }
$file = Join-Path (Get-Location) ('mc-audit-' + [guid]::NewGuid() + '.json')
[IO.File]::WriteAllText($file, $capture)
```

The reader also accepts a historical UTC end such as `2026-12-08T00:00:00Z`. That selects an earlier window from the history retained **today**. The report records the capture time separately. Journal episode totals describe the state observed at capture.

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

The December 8, 2026 installed check used the portal's import button at 7:59 p.m. Central. The two connected profiles listed four accounts. The disconnected qualification profile contributed three further account names from retained history. The window contained two executions on Paper Trader / SIM 001. The Relative Strength signal bought one MNQZ6 at 26,626.25 under `RS.L` and sold one at 26,702.50 under `RS.LF`. Both agreed with their named signal declarations. No expectation CSV was supplied. A separate retained paper window ending December 8 at 00:00 UTC returned 132 filled orders, including 83 mapped follower orders, eight orders needing review and eight episode-level follower findings.

The downloaded [VPS report and capture](../build/multicharts-audit/verified-portal-audit.json) and [portal screenshot](../build/multicharts-audit/verified-portal-audit.png) reside in the ignored local build directory. Reimport the download to reproduce those exact results after the rolling window moves. To inspect the saved demonstration in the portal on this checkout, run the following from PowerShell and open `http://127.0.0.1:8015/#trade-audit`. Ctrl+C stops the foreground server.

```powershell
$env:ALPHAQUEST_DATA_DIR = (Resolve-Path .\build\multicharts-audit\demo).Path
& .\build\audit-312\Scripts\python.exe -X utf8 -m uvicorn alphaquest.app:app --host 127.0.0.1 --port 8015
```

Run `python -m pytest -q tests/test_multicharts_audit.py tests/test_multicharts_audit_browser.py`. The browser journey imports an example through the portal, filters the findings, downloads the evidence and reopens the saved result. On this VPS use `ALPHAQUEST_TEST_BROWSER_CHANNEL=chrome` for the installed browser.
