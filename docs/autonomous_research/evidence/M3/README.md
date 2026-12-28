# M3 · Two-session research memory

**AT07 passed on 27 December 2026, Chicago.** [D16](../../09_decision_log.md) authorized the [local synthetic pilot](../../milestones/M3_plan.md). The signed-in run used `f59ed6c`. The [scripted control](scripted/trace.json) at `89af9b6` also verifies the final [prior investigation filter](scripted/search.png). Both used the same application Python and engine. These were two successive launches across a portal restart, without waiting overnight. All temporary servers stopped.

## Inspect the result

| Planner and session | Time to settle | Preview and result | Download |
|---|---:|---|---|
| Signed-in Codex 1 | 10.917 s | [Preview](signed-in/preview-1.png) · [Rejection](signed-in/report-1.png) | [Archive](signed-in/session-1.zip) · [Hypotheses](signed-in/hypotheses-1.csv) |
| Signed-in Codex 2 | 5.666 s | [Preview](signed-in/preview-2.png) · [Reuse and rival](signed-in/report-2.png) | [Archive](signed-in/session-2.zip) · [Hypotheses](signed-in/hypotheses-2.csv) |
| Scripted 1 | 1.589 s | [Preview](scripted/preview-1.png) · [Rejection](scripted/report-1.png) | [Archive](scripted/session-1.zip) · [Hypotheses](scripted/hypotheses-1.csv) |
| Scripted 2 | 0.136 s | [Preview](scripted/preview-2.png) · [Reuse and rival](scripted/report-2.png) | [Archive](scripted/session-2.zip) · [Hypotheses](scripted/hypotheses-2.csv) |

[Signed-in trace and IDs](signed-in/trace.json) · [First request](signed-in/request-1.json) · [Second request](signed-in/request-2.json) · [Offline audit](audit.json) · [28 checksums](SHA256SUMS.txt)

1. **Continuation rejected on this fixture.** In session `00b227e244024144b513a917c5196adc`, the operator selected V1. Both target strengths had one closed trade. Neither beat the prespecified flat-cash baseline after costs. The first Codex proposal was a later close inside the opening range by 09:15 with a five-minute hold. The one investigation allowance went to the executable comparison. Its competitor remained recorded as deferred.
2. **One reuse, zero duplicate trials.** Session `1dd5eaeb45634801931c6ce35d4582fe` changed the title, added contrary evidence and included a missing citation. AlphaQuest matched the effective rule and assessment, rechecked the original seal, trials and artifacts, retained the rejection and released both trial reservations. The original archive remained byte-identical. The second report links both original claims.
3. **One linked investigation.** Codex cited D1 and D2 and proposed a short after an upside break followed by a later close below VWAP by 09:15 Chicago, entering at the next observed open and holding five minutes. The script proposed a close inside the range by 09:10. Both are untested. The local notes describe possible mechanisms. Their verification establishes authorship metadata, date and content against the shipped originals only. The unavailable citation remains unverified.
4. **Protected history.** The [independent offline probe](../../../../tests/review_discovery.py) copied a stopped first-session catalogue twice, verified every file and added an inaccessible final-role record to one copy. With the fresh scope alias normalized, both previews, planner inputs, proposal, counts, quota, ranking and decisions agreed. The [two projection hashes](audit.json) match. The fixture-only record has no readable report. Fetching it would fail the check.

### Independent trade expectation

The [generator](../../../../tests/discovery_fixture.py) makes 100 close-stamped minutes per day, 07:51–09:30 Chicago. January 5 supplies warm-up. January 6 has a strict pivot low of 96 at 08:30, an opening-range high of 101, a break at 09:01 with high 110, and a VWAP touch with close 102 at 09:07. Both pivot strengths 4 and 5 have confirmed the high. The next bar opens at 102, reaches 103 and falls to 95, crossing the 96 stop. For one MNQ, (96 − 102) × USD 2 less USD 1 round-trip commission gives **−USD 13 per setting**. [D1 trades](signed-in/D1.csv) and [D2 trades](signed-in/D2.csv) match the scripted exports byte for byte. The two settings share the observation. Their results must not be added or treated as independent samples.

The V2 control in [the API checks](../../../../tests/test_discovery_sessions.py) lacks comparable closed-trade evidence and stays inconclusive. An execution or provider failure cannot establish a scientific rejection. This constructed loss demonstrates the evidence rule only. It provides no conclusion about markets, trading viability, account fit or model superiority.

## Reproduce without consuming ChatGPT usage

Use a fresh PowerShell window at the repository root with the portal environment installed. Save the printed temporary directory. Only loopback is needed.

```powershell
$pilot = Join-Path $env:TEMP ("AlphaQuest-M3-" + [guid]::NewGuid().ToString("N"))
$env:ALPHAQUEST_DATA_DIR = $pilot
$env:ALPHAQUEST_RESEARCH_SESSION_ROOT = $pilot
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
Write-Output $pilot
.\.venv\Scripts\python.exe -m uvicorn alphaquest.app:app --host 127.0.0.1 --port 8765
```

1. In [Datasets](http://127.0.0.1:8765/#datasets) import [SYNTHETIC-OPEN.csv](scripted/SYNTHETIC-OPEN.csv) unchanged. Name it **SYNTHETIC MNQ opening range**, symbol MNQ, America/Chicago, tick 0.25, point value 2, metadata-only disclosure. Expect 300 bars. Only this exact file is eligible for M3.
2. In [Research](http://127.0.0.1:8765/#research) choose **Sourced hypotheses**, **VWAP touch**, **Scripted · offline**. Select the first local reference only. Leave both optional timing comparisons off. Development is January 5–6, 2026 and January 7 stays held out. Use capital 50000, zero slippage, 0.50 commission per side, one proposal without repairs, two executions, one worker, 180 seconds including 15 for publication, 1024 MiB worker memory and 64 MiB artifact budget.
3. Preview the two target strengths, source scope, contrary mechanism, costs and rejection rule. Start, close the tab and leave the host running. Reopen **Job history → Research sessions → View results → Open research session**. Follow D1 and D2 to the backtests. Check the expected loss above and download the ZIP. Stop the server with Ctrl+C and rerun the last command in the same window, keeping the same root.
4. Repeat with a different question label, the same V1 parameters and **all three references**. Preview should already identify the prior evidence. Start, close and reopen. Expect one reused rejection, zero new trials, an unverified lead and one linked untested reversal. Expand **Search prior investigations**, enter `opening vwap_pullback_adx touch rejected` and follow the original session link. No results should match `unseen`.
5. Use **Replay decisions offline**. Expect one reproduced decision per report and zero provider calls. The ZIP contains report.json, hypotheses.csv and trials.csv. In session two the trials CSV has only a header. Look under `session.discovery.match.claims` for original run links, `session.decisions` for lineage and `ledger` for resource and transition evidence. IDs in this directory refer to disposable catalogues.
6. For a boundary case, clear the verified notes and leave only the unavailable citation. Preview must reject. Optionally preview V2 for a distinct rule. Stop the server with Ctrl+C. Clear the session-root variable and restart on the saved data directory for read-only session access.

## Controls, verification and limitations

* [AAR-M3-001–003](../../milestones/M3_hypotheses.md) use an approved question template with a local label, two registered VWAP variants and immutable family revisions. Exact source, role, window, effective parameters, clock, costs, benchmark, engine and policy govern reuse. A changed title or reference cannot reset the search. Changing only timing changes the rule ID. Search is scoped to M3 development records and the same assessment inputs. Historical manual work and general literature are outside the pilot.
* AAR-M3-004 ranks distinct work before repeats, then executable feasibility, coverage, investigation effort, directional note support and deterministic identity. One anchor, one proposed reversal and up to two optional timing comparisons share one new investigation slot. An unexecutable proposal receives no trial. A direct note concerns direction only. The rank conveys no return estimate.
* AAR-M3-005 accepts the two shipped local synthetic originals by locator and checksum, plus an explicitly unavailable lead. No URL, query, redirect or arbitrary document interface is enabled. External discovery is disabled and unverified. No broker, production source, final assessment or scheduling action occurred.
* AAR-M3-006 used the actual [browser workflow](../../../../tests/test_discovery_browser.py), full session restarts, mobile navigation and downloads. The [signed-in check](../../../../tests/review_discovery_codex.py) passed once in 28.23 seconds. Both tabs closed while running. Two requests were used, 533 and 561 reported tokens, with zero repairs, unknown turns or separate API spend. No D16 requests remain. Account charges cannot be inferred from token counts. The signed-in screenshots precede the final client-side search filter. The final scripted browser check passed in 8.32 seconds.
* Each first session reserved 18,887,025 bytes including a 2 MiB report reserve. The signed-in grid wrote 99,104 worker bytes, retained 82,017 trial bytes and used 0.109375 measured compute CPU seconds. Both sessions reported zero uncertain executions and zero deadline overrun. A separate offline sample every 50 ms observed up to 381,677,568 bytes tree RSS and 124,669,952 bytes largest child RSS. Sampling can miss peaks. [M1 isolation limits](../M1/capacity.md) still apply. This pilot does not establish throughput on private archives.
* The engine changed from `70c0efea117e81f836da872973ab3f1dc73fd187201e7d918d371e38095f166f` to `1d6d0deb07bc7a4300ca583ddcfd443539e60dbb9fe47cd1e361b7472ac532ba` in the test overlay. Cross-build cache hits and resume may reject. Both archived M2.1 comparisons replayed offline. The rollback probe at `bc79c2e` verified a cold copy, old-reader SQLite integrity, both sets of six trial hashes and current disabled-mode reads. For rollback, stop admissions, drain, preserve the whole root and use older readers on copies only. Use the current reader for M3 history.

### Focused checks

The focused run passed **87 checks in 148.27 seconds**, no skips, with an existing Starlette TestClient deprecation warning. The browser rerun above overlaps this set. The signed-in review is excluded. Use the project's test environment with Chrome, the test overlay and psutil. Run the following from the repository root with fresh output paths.

```powershell
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:PYTHONUTF8 = "1"
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = "chrome"
$run = [guid]::NewGuid().ToString("N")
.\.venv\Scripts\python.exe -m pytest -q --tb=short --basetemp "build/m3-$run" tests/test_discovery.py tests/test_discovery_sessions.py tests/test_discovery_browser.py tests/test_codex_planner.py tests/test_session_planner.py tests/test_session_planner_browser.py tests/test_research_sessions.py tests/test_research_sessions_browser.py tests/test_research_access.py tests/test_job_history.py tests/test_job_history_browser.py::test_running_job_survives_navigation_and_history_links_to_results tests/test_workflow_navigation_browser.py::test_main_navigation_and_campaign_details
.\.venv\Scripts\python.exe tests/review_discovery.py "build/m3-audit-$run.json"
git archive --format=zip -o "build/baseline-$run.zip" bc79c2e alphaquest calendars
Expand-Archive -LiteralPath "build/baseline-$run.zip" -DestinationPath "build/baseline-$run"
.\.venv\Scripts\python.exe tests/review_session_rollback.py "build/baseline-$run"
```

The next decision is whether to authorize M4. Event-study execution has not started.
