# M1 demonstration · unattended fixed research

Verified on Windows x64, 27 December 2026. Runtime revision [2a3f512](../../../../alphaquest/research_sessions.py) under [D11](../../09_decision_log.md). This evidence covers the offline synthetic pilot. It establishes reproducible execution and recovery. It makes no finding about economic merit, live fills, strategy selection or prop readiness.

## What happened with the browser closed

The normal portal imported [180 synthetic MNQ minute bars](SYNTHETIC-MNQ.csv). A manual exhaustive batch supplied a control. In Chrome, Research previewed six development trials and charged zero external dollars. The tab closed while the server reported **running, 0 of 6 complete**. A new browser context opened Job history, selected Research sessions and followed View results → Open research session. It downloaded all three exports. The control matched all parameters, returned metrics and trade CSV hashes. The temporary server stopped after the test.

[Preview screenshot](preview.png) · [Completed session](results.png) · [Manual control](control.json) · [Manifest](session.json) · [Trials](session.csv) · [Archive](session.zip) · [File checksums](SHA256SUMS.txt)

| Evidence | Value |
|---|---|
| Session | `675d85f66cec41d286acd08f68b451cf` |
| Child grid | `7c7a5b3a7f154fa993dd93c8bc779117` |
| Ordinary control | `7a26743f6de848d0b409f9bd26da7742` |
| Start to settlement | 14:26:35.105531 to 14:26:36.761995 UTC, 1.656 s |
| Settlement | Six verified, zero uncertain, zero unused, one slot released, USD 0 external spend |
| Worker measurements | 379,675 bytes written, 347,603 bytes in trial folders, 0.1875 CPU seconds during six computations |
| Source SHA-256 | `b8094911f76252e4914c93aad7b573a55af544729022f709cc95f01dc26fd07e` |

The ordinary pre-change run at f025cb0 took 0.781 seconds as recorded by the optimizer. Its values and exact trade hashes are pinned in [the reference assertions](../../../../tests/test_research_sessions.py). The session duration includes coordination and separate worker startup. The two times cover different operations.

| Green bars | Hold minutes | Trades | Net USD |
|---:|---:|---:|---:|
| 2 | 2 | 30 | −30.00 |
| 2 | 3 | 24 | 120.00 |
| 2 | 4 | 20 | 20.00 |
| 3 | 2 | 24 | 72.00 |
| 3 | 3 | 20 | −20.00 |
| 3 | 4 | 18 | 54.00 |

As an arithmetic cross-check, the first trial has zero gross P&L and 30 round trips at USD 0.50 per side. Net is −30 USD. Every figure in the export links to an ordinary run ID and evidence hash. These IDs belong to the isolated demonstration catalogue. The downloadable copies preserve the summaries. Generate fresh local IDs and inspect full backtests with the steps below.

## Reproduce in the portal

Use a fresh PowerShell window at the repository root with the portal environment installed. Keep the same terminal open during the run. The normal data directory is excluded. This command creates a separate, reusable pilot directory and binds only to loopback.

```powershell
$pilot = Join-Path $env:TEMP ("AlphaQuest-M1-" + [guid]::NewGuid().ToString("N"))
$env:ALPHAQUEST_DATA_DIR = $pilot
$env:ALPHAQUEST_RESEARCH_SESSION_ROOT = $pilot
Write-Output $pilot
.\.venv\Scripts\python.exe -m uvicorn alphaquest.app:app --host 127.0.0.1 --port 8765
```

1. Visit [Datasets](http://127.0.0.1:8765/#datasets). Import the linked CSV unchanged as a bar dataset. Name it **SYNTHETIC MNQ minute research**, symbol **MNQ**, timezone **America/Chicago**, tick size **0.25**, point value **2**. Select metadata-only under the holdout section. The exact file bytes matter, including LF line endings. The pilot also admits the 1,080-bar fixture generated with `minutes(360)`.
2. Open [Research](http://127.0.0.1:8765/#research). Use the consecutive green bars strategy with one contract. Select Jan 5–6 2026 inclusive for development and Jan 7 as the later split. Leave both step sizes at 1, bars 2–3, hold minutes 2–4, capital 50000, slippage 0, commission 0.50. Choose six executions, one worker, 180 seconds including 15 seconds for reporting, 1024 MiB per worker and 64 MiB for artifacts.
3. Set the execution cap to **5**. Preview must reject the request and leave no new session. Set it back to **6**. Expect 120 development bars, 6 runs, 14.01 MiB reserved and USD 0 external spend. Start once. Close the tab immediately. Keep the server and computer awake.
4. Open [Job history](http://127.0.0.1:8765/#jobs). Filter to **Research sessions**, open the result and compare the six rows above. Follow a trial number to its report. Inspect the ledger and downloads. The ZIP contains the CSV and JSON. In the JSON, read `session.status` for the outcome. The outer status describes successful archive publication.
5. Run another session and press **Stop session** immediately. Expect a cancelled or partial summary depending on timing. The [recorded Stop screen](stop.png) and [browser archive](browser-stop.zip) show zero completed trials and all six released. The operator stop took 0.060 seconds to settle before dispatch. Later stops can take longer to drain.
6. Stop the temporary server with Ctrl+C. Keep the pilot path to reopen this catalogue. For read-only session review, remove the opt-in variable with `Remove-Item Env:ALPHAQUEST_RESEARCH_SESSION_ROOT` and restart the same command in that PowerShell window. Close the window after stopping the server to discard these process-local settings. Ordinary portal functionality remains available.

## Verification and limits

| Acceptance | Independent observations and saved evidence |
|---|---|
| AT01 · AAR-M1-002, 003, 005 | The control above matches. A second submission with the same ID and payload returns the original session. Changed counts, IDs reused with edits, stale previews, oversized grids, unknown fields, implicit prop, reuse, invalid reserves and protected dates reject. A different pre-existing split, study table and OOS history remained byte-equivalent. |
| AT02 · AAR-M1-001, 004, 006 | Two simultaneous four-unit offers on a six-unit ledger admitted one. The six-unit plan fits exactly. Six paired trials count as twelve and are outside M1. A four-byte writer rejected byte five. Low memory and disk admission failed. Shared capacity deferred the grid until released. A manual job survived a session cancellation. Inspect [queued Stop](cancelled.zip), [cutoff with injected UTC clock](deadline.zip) and the [capacity note](capacity.md). |
| AT03 · AAR-M1-006 | Injected coordinator interruptions rolled back uncommitted intent or preserved a single committed child. Restart twice retained the same ID, cutoff, charge and prior reports after binding, one published trial, child completion, settlement and Stop. [Checkpoint recovery](recovered.zip) shows the original first run and continuation. [Changed bytes](changed-source.zip) closed admission. An [uncertain dispatch](partial.zip) retained one verified trial, one uncertain charge and released four. |
| AT04 · AAR-M1-007, 008 | Complete, empty, cancelled, partial and [failed publication](failed.zip) reports follow the same schema. Child deletion, dataset deletion and direct batch resume were blocked. Isolated trade-file corruption blocked report and archive access. CSV corruption also blocked ZIP access. The manual control stayed intact. [Rollback](rollback.json) records the older reader and disabled-mode results. |

Each session has one action. Request IDs identify launches and experiment digests identify immutable inputs. Launch binds the reservation, child and first ledger event in one SQLite transaction. The application recovers eligible interruptions automatically. There is no separate manual retry operation for M1. A stopped, expired, incompatible or uncertain session requires a new preview. A nonempty grid always has a child record, even if no trial completes. The session parent stores resource counts and evidence references. Normal backtest records own the numbers. Opening a report verifies stored data without running another calculation.

The interruption probes deliberately raised exceptions at durable boundaries in disposable catalogues. They exercised restart using new application instances, without turning off the VM. No VM power-loss, host failure, disk hardware fault, full night of uptime or production workload is certified. No generative model, scheduler, network provider, account, desktop automation, OOS calculation or legacy prop calculation was involved.

## Reproduce the checks

Use the project test dependencies with Chromium available. On this host the pinned test dependencies and psutil 7.2.2 were placed in ignored `build/m1-deps` using the project Python. Set `PYTHONPATH` accordingly when using that overlay. Use a fresh scratch location for each run. The browser test writes screenshots and actual downloads under its test directory unless `M1_EVIDENCE` selects another output directory.

```powershell
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = "chrome"
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m pytest -q tests/test_research_sessions.py tests/test_research_sessions_browser.py tests/test_job_history.py tests/test_job_history_browser.py::test_running_job_survives_navigation_and_history_links_to_results tests/test_workflow_navigation_browser.py::test_main_navigation_and_campaign_details tests/test_optimization_parallel.py::test_parallel_stop_signals_workers_and_resumes_missing_trials tests/test_optimization.py::test_resume_only_missing_trials_preserves_reports_and_rejects_duplicate tests/test_optimization.py::test_every_combination_matches_independent_arithmetic_and_regular_reports tests/test_research_access.py::test_timezone_alias_must_not_disclose_reserved_identical_rows tests/test_cancel_queued_activities.py
.\.venv\Scripts\python.exe tests/review_research_sessions.py build/m1-recheck.json
git archive --format=zip -o build/m1-original.zip f025cb0 alphaquest calendars
Expand-Archive -LiteralPath build/m1-original.zip -DestinationPath build/m1-original
.\.venv\Scripts\python.exe tests/review_session_rollback.py build/m1-original
```

The 30-case focused run passed in 53.47 seconds. The expanded browser journey and six queued-cancellation checks passed in 11.59 seconds. These runs overlap by one browser case. No skips. Starlette emitted a TestClient deprecation warning for httpx. Temporary test servers asserted shutdown. Pytest used unique scratch directories under build after a permissions error on the host's shared pytest cleanup link. An early isolation check rejected a temporary worker file outside the trial root. Workers now place their scratch files under that root before metering begins.

The [rollback probe](../../../../tests/review_session_rollback.py) first created a six-trial grid using the archived application at f025cb0. It byte-checked a cold backup, upgraded only a copy, ran M1, opened a second copy with the archived reader, checked SQLite integrity and both sets of trade hashes, then reopened the sealed report under the disabled current reader. For rollback, drain first and preserve the full root. The archived reader has no awareness of session ownership or deletion guards. Use it on copies only. Older engine hashes can block resume or cache reuse after Python or dependency changes. Preserve those safeguards and the original environments.
