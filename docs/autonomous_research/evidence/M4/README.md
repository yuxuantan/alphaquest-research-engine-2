# M4 · Preliminary empirical research

**28 December 2026 · D17 · AT08–09 passed for the offline synthetic pilot at `b9f71c6`.** [Approved plan](../../milestones/M4_plan.md) · [Session IDs, seals and times](trace.json) · [Checksums](SHA256SUMS.txt) · [Capacity](capacity.json) · [Rollback](rollback.json)

The archived Codex reversal yielded **one event and zero matched pairs**. Its five-minute reference move was flat, leaving **−USD 1** after costs. The result is **inconclusive**. The original M3 rejection concerned a different long strategy. Neither observation establishes anything about actual MNQ returns.

## What actually ran

Chrome launched 12 study sessions from Research. All 12 were running when checked after closing the tab. Each reopened from Job history. Eleven computed a study and one reused a verified rejection. All had zero uncertain actions, deadline overruns, provider calls and API spend. The only optimizer grid in this demonstration belonged to the scripted M3 setup. The temporary servers stopped. After restart every ZIP downloaded byte-for-byte unchanged. No signed-in request, external lookup, real data, execution of a new strategy, validation, OOS, prop or final assessment occurred.

[Preview](preview.png) · [Three events](three.png) · [Boundary](cut.png) · [Rejection](equal.png) · [Exploratory lead](positive.png) · [Linked reversal](linked.png)

### M3 bridge

* [Scripted parent](parent.zip) → [linked study](linked.zip). New scripted session `9c663b1e566c44f7bbc5f685d1de524e` supplied the inside-range design by 09:10. Its original thesis still says awaiting study. Open **Measured later** for the independent measurement. The original archive stayed unchanged.
* [Archived Codex design](../M3/signed-in/hypotheses-2.csv) → [offline reconstruction](reconstruction.zip). Session `1c51310b75b8443f9efa30c28b421269` reproduced effective rule `3607f4c7e38e0ff1efe93fd6ac0d9b824b7cd5f5590e169a3babb8de1344ff34`. The archived catalogue was disposable. This new study used the same typed condition, deadline and horizon, with no fabricated parent or fresh model answer.
* [Signal and control pool](reconstruction-matches.csv) · [Reference moves](reconstruction-events.csv) · [Exclusions](reconstruction-exclusions.csv). On Jan 6 the first post-range close above 101 was at 09:01 Chicago. At 09:08 the close was 100. The 38 equal-volume typical prices sum to 3,827⅔, giving VWAP 100.728070… . From the open of the bar stamped 09:09 to the 09:13 close, (100 − 100) × USD 2 − USD 1 = −USD 1. Jan 5 lacked the preceding upside break. Later triggers could not replace the first. The three horizons describe one event.

### Independent controls and observed results

These synthetic prices were constructed to test mechanics. The measured quantity is one directional reference move on one MNQ. Both legs pay 0.5 points per round trip. The paired difference subtracts the control net from the event net on the same complete pairs. The extra-tick stress subtracts another 0.5 points per exposed leg.

| Input and saved result | Sessions with primary labels / pairs | Expected and observed outcome |
|---|---:|---|
| [Three](SYNTHETIC-three.csv) · [AT08 report](three.zip) | 3 / 3 | +USD 1 total versus +USD 3 control. Insufficient coverage. |
| Same input, through 09:16 · [AT09 report](cut.zip) | 2 / 2 | Three signals, third five-minute label excluded. Mean net 0, mean difference −0.5 points. |
| [Short](SYNTHETIC-short.csv) · [result](short.zip) | 3 / 3 | Short 105 to 103 gives +USD 3 per event after costs. Insufficient coverage. |
| [Equal](SYNTHETIC-equal.csv) · [result](equal.zip) | 12 / 12 | Both legs +1 gross, +0.5 net. Zero advantage throughout. Rejected. |
| Renamed equal · [reuse receipt](repeat.zip) | 0 new | Original seal and projected rejection referenced, no dispatch. |
| [Positive](SYNTHETIC-positive.csv) · [result](positive.zip) | 12 / 12 | +2 versus +1 gross. +1 advantage and +1 stressed net in each block. Exploratory review only. |
| [Fragile](SYNTHETIC-fragile.csv) · [result](fragile.zip) | 12 / 12 | +0.75 versus 0 gross. +0.25 net falls to −0.25 under stress. Inconclusive. |
| [Concentrated](SYNTHETIC-concentrated.csv) · [result](concentrated.zip) | 12 / 12 | All incremental gain disappears without block one. Inconclusive. |
| [Gap](SYNTHETIC-gap.csv) · [result](gap.zip) | 11 / 11 | Missing next open for the last event leaves two valid pairs in block four. Inconclusive. |
| [Empty](SYNTHETIC-empty.csv) · [result](empty.zip) | 0 / 0 | No break, no return estimate and no scientific rejection. |

For AT08, filter [events](three-events.csv) to horizon 5 and join [matches](three-matches.csv) by event. Next opens 100, 104, 108 and closes 103, 102, 109 yield +3, −2, +1 gross. Net +2.5, −2.5, +0.5 gives two positive events, mean +1/6 point and break-even cost 2/3 point. Each control gains one point gross. Mean advantage is −1/3 point, or −USD 2/3. [Exclusion file](three-exclusions.csv) has only a header. For AT09 compare [events](cut-events.csv), [matches](cut-matches.csv) and [exclusions](cut-exclusions.csv). The third signal is at 09:12 and its five-minute endpoint at 09:17 exceeds 09:16. All three three-minute labels survive. Only the first pair survives all horizons. Both excluded legs of one pair count once in the paired denominator.

## Reproduce in AlphaQuest

1. Follow [M3's isolated loopback launch](../M3/README.md#reproduce-without-consuming-chatgpt-usage) in a fresh PowerShell window. Keep the CLI setting absent. Retain the printed pilot path. The normal production data directory is outside this workflow.
2. In **Datasets** import an unchanged CSV from the table, name starting with **SYNTHETIC**, MNQ, America/Chicago, tick 0.25, point value 2, metadata-only disclosure. For the small files development is Apr 6–13, 2026 and Apr 14 is excluded. For large files development is Feb 23–Mar 26 and Mar 27 is excluded. The fixture hashes include line endings.
3. Open **Research → Event study**. Select the imported source. Choose **Long · next close still above range** for the table except **Short · later close below VWAP** for Short. Use latest 09:15, primary 5, measurement through 09:25, zero slippage, USD 0.50 commission per side, one worker, 180 s including 15 s publication reserve, 1,024 MiB memory and 64 MiB artifacts. Check the fixed dates. Preview the terms and start. Close the tab and keep the server running.
4. Open **Job history → Research sessions → View results → Open research session**. Inspect the primary conclusion, gross and net distributions, horizon table, common cohort and block omissions. Download the ZIP. Read `session.status` for operational status and `summary.result` for the scientific decision in `report.json`. The outer status concerns publication. The source dates, filters, costs, policy, claims and ledger are inspectable. CSV stamps use UTC. Fills and account outcomes are unavailable.
5. Repeat Three with measurement through **09:16**. Repeat Equal with a changed title only. Expect the boundary case and reuse receipt above. The receipt links the original study containing its numerical rows. Read-only views never run a study.
6. To reconstruct Codex's rule, import [SYNTHETIC-OPEN.csv](../M3/scripted/SYNTHETIC-OPEN.csv) with the same settings. Choose **Short · later close below VWAP** with the defaults above. For the parent workflow separately follow M3's two scripted sessions on that source. Click **Preview event study** on the second session's untested short. Confirm inside range by 09:10, then preview and launch. Reopen the parent after restart on the same root and follow **Measured later**. Jan 7 remains excluded.
7. Stop the temporary server with Ctrl+C. Preserve the complete root. Omit the session-root opt-in on restart for historical review only. Do not run the earlier application against active work.

## Engineering verification and limits

The [fixture generator](../../../../tests/event_study_fixtures.py) has no random inputs. [Mechanics](../../../../tests/test_event_study.py) cover prefix changes, missing paths, clock and cutoff equality, overlaps, absent controls, net equality, stress and concentration. [Session tests](../../../../tests/test_event_sessions.py) cover protected roles before lookup, changed reservations and bytes, delayed capacity, stop, stale launch, post-rename recovery, uncertain dispatch, deletion, tampering, disabled access to new work and immutable M3 links. [Browser verification](../../../../tests/test_event_browser.py) independently computes net and matched means from downloaded rows. The early cost-fragility fixture used a +1 control accidentally. The failed comparison exposed that error. The final fixture uses the prescribed zero control.

The focused set below passed 66 checks in 139.76 seconds and the separate Chrome journey passed in 44.87 seconds. No skips. One existing Starlette TestClient deprecation warning per invocation. Use the project environment with the original test overlay, Chrome and psutil, and a fresh scratch path.

```powershell
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:PYTHONUTF8 = "1"
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = "chrome"
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
$run = [guid]::NewGuid().ToString("N")
.\.venv\Scripts\python.exe -m pytest -q --tb=short --basetemp="build/m4-$run" tests/test_event_study.py tests/test_event_sessions.py tests/test_discovery.py tests/test_discovery_sessions.py tests/test_research_sessions.py tests/test_research_access.py tests/test_job_history.py tests/test_discovery_browser.py tests/test_research_sessions_browser.py tests/test_session_planner_browser.py tests/test_job_history_browser.py::test_running_job_survives_navigation_and_history_links_to_results tests/test_workflow_navigation_browser.py::test_main_navigation_and_campaign_details
$env:M4_EVIDENCE = "$PWD\build\m4-downloads-$run"
.\.venv\Scripts\python.exe -m pytest -q --tb=short --basetemp="build/m4-browser-$run" tests/test_event_browser.py
.\.venv\Scripts\python.exe tests/review_event_studies.py "build/m4-capacity-$run.json"
git archive --format=zip -o "build/m4-base-$run.zip" 22c20c7 alphaquest calendars
Expand-Archive -LiteralPath "build/m4-base-$run.zip" -DestinationPath "build/m4-base-$run"
.\.venv\Scripts\python.exe tests/review_session_rollback.py "build/m4-base-$run"
```

The [capacity probe](../../../../tests/review_event_studies.py) ran three isolated repetitions. On 1,320 development bars, maximum elapsed time was 2.265 s cold and 2.282 s warm (changed commission to force work). These include start and polling after preview. Peak sampled study process-tree RSS was 273,014,784 bytes and largest child RSS 128,638,976 bytes. Maximum completed study CPU was 0.0625 s in the child, queue delay 0.016896 s, retained report 76,618 bytes and root growth 185,803 bytes. Each dispatched stop kept one uncertain charge and drained within 2.338 s. The same opening fixture took 1.828–2.828 s for the study and 3.563–4.610 s for the scripted two-trial grid. These tasks differ. Small synthetic samples, other test activity and process startup preclude throughput forecasts. Sampling at 50 ms can miss peaks. The worker returns bounded in-memory results. The owner reserves 12 MiB for source scratch, checkpoint and publication. Shared SQLite journals and unrelated processes remain outside the artifact budget.

Test overlay engine changed from `1d6d0deb07bc7a4300ca583ddcfd443539e60dbb9fe47cd1e361b7472ac532ba` to `1ab424fbe2349f6fcdf8605a3a493a4743a81501c47ce6bc18ffc6de9756ff4e`. Preserve old environments for incompatible resume or cache keys. Offline replay verified all four M3 archives and both signed-in M2.1 comparison archives. The [rollback check](rollback.json) verified cold copies, earlier-reader SQLite integrity, the manual and fixed trial hashes and disabled-mode reopening. Use older readers only on copies. They cannot interpret M4 evidence.

The one-rule pilot uses alternating earlier controls and four blocks of three pairs for its routing exercises. Weekday imbalance, shared market conditions and dependence remain possible. The fixture contains no evidence of real effect size, power, cost realism, planner superiority or overnight reliability. The local projection is offline only. No new Codex field transfer was approved. M5 awaits a separate decision.
