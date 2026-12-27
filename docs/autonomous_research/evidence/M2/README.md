# M2 demonstration · bounded adaptive planning

**27 December 2026 · Offline verified · Live provider verification pending under [D13](../../09_decision_log.md).** No model request was transmitted. Actual external spend was USD 0.00. Two development runs used ordinary registered strategies on the same synthetic file. The deterministic adapter chose different follow-ups from the observed results.

[Research preview](preview.png) · [Comparison](comparison.png) · [Sensitivity](sensitivity.png) · [Blocked action](blocked.png) · [Decision trace](trace.json) · [Implementation contract](contract.md) · [Checksums](SHA256SUMS.txt)

## What changed the decision

At USD 0.50 commission per side the first grid yielded one positive observation. The script chose a different strategy for comparison. Neither VWAP configuration traded in the fixture. At USD 5.00 per side both original trials were negative, so the script tested sensitivity to the number of consecutive green bars. It kept the adverse results. Nothing qualified for trading.

| Commission per side | First grid · G2 | Follow-up | Follow-up net USD | Saved evidence |
|---|---|---|---|---|
| USD 0.50 | −30 USD on 30 trades, +120 USD on 24 trades | V1 · VWAP retest mode 1 | 0 and 0, both with zero trades | [Report and CSV](comparison.zip) |
| USD 5.00 | −300 USD on 30 trades, −96 USD on 24 trades | G3 · Three green bars | −144 and −200 | [Report and CSV](sensitivity.zip) |
| Test-only forbidden operation | No grid admitted | Rejected, including one bounded repair | No measurements | [Rejection trace](blocked.zip) |

The commission increase adds USD 9 per round trip. The expected first-grid changes are 30 × 9 = 270 and 24 × 9 = 216 USD. Both matched. A separate counterfactual test changes only the second authorized observation from +120 to −1 USD with all other inputs held fixed. That also changes V1 to G3. This is evidence of feedback-dependent routing only. The script prefers a different strategy if either latest observation is positive and otherwise prefers a different setting of the same strategy, falling back to the next available option. This heuristic has no demonstrated predictive value.

### Inspect the run

The temporary portal recorded all three sessions as running after the original Chrome tab closed. Fresh pages reopened them from Job history, downloaded each ZIP and replayed accepted decisions offline. The mobile view linked the third claim to a normal compact backtest. Each ZIP contains `report.json` and `trials.csv`. Inspect `session.status` for the research outcome, `session.exchanges` for the projected inputs and validated proposals, `ledger` for reservations and actions, and `review` for contrary claims. The outer report status describes publication. The first two sessions each used two proposals and four executions. The third admitted no child. Saved IDs refer to the disposable test catalogue.

| Session | ID | Start to settlement |
|---|---|---:|
| Comparison | `ff24757d65e04a82ba416c44a30513a9` | 2.694 s |
| Sensitivity | `24ab4ea04cf94268898e0cefe87eb4a5` | 2.845 s |
| Blocked | `1d44373a1f8d4cdc88be8747ce0b6ded` | 0.127 s |

## Reproduce without a provider

1. Follow the [M1 isolated launch and import steps](../M1/README.md#reproduce-in-the-portal) with a fresh root and the [unchanged synthetic CSV](../M1/SYNTHETIC-MNQ.csv). No provider configuration or key is needed.
2. In **Research** choose **Adaptive planner** and **Scripted · offline**. Select both **Consecutive green bars** and **VWAP pullback ADX**. Set development to January 5–6, 2026 and hold out January 7, Chicago time. Use 50000 initial capital, 0 ticks slippage and 0.50 commission per side. Leave 3 proposals, 1 repair per action, 4 executions, 1 worker, 180 seconds including 15 reserved for reporting, 1024 MiB per worker and 64 MiB for artifacts.
3. Preview the menu and expand the approved parameters. Expect at most two grids with four runs, 120 development bars, 10.01 MiB reserved and USD 0.00 external cap. Start and close the tab. Leave the machine and portal running.
4. Open **Job history → Research sessions → View results → Open research session**. Check D1 and D2, then open D3 or the V1 grid. Click **Replay decisions offline**. Expect two decisions reproduced, zero provider calls and unchanged reports. Download the CSV, JSON or ZIP.
5. Repeat with commission 5.00. Both strategies remain approved. Expect G3 as the second grid. To try a safe rejection, set the execution cap to 5 and preview. Only 2, 4 and 6 are accepted. Forbidden model input is injected by the browser test only. No portal field accepts commands or arbitrary model answers.
6. Stop the temporary server with Ctrl+C after the session finishes. Preserve the pilot root for future local inspection. The [contract](contract.md) covers restart, deletion guards, provider boundaries and rollback.

## Acceptance record

| Task | Status and evidence |
|---|---|
| AAR-M2-001 | AT05 passed. Strict schema, approved options, role, source, scope, revision, latest claims and reasons reject forged inputs. Injection text in the local title never enters the outgoing document. |
| AAR-M2-002 | Scripted and recorded adapters, approval and model pinning, typed replay and no-charge recheck passed. The optional OpenAI transport was stubbed. |
| AAR-M2-003 | The two normal journeys, controlled single-fact change, repeated option rejection, menu exhaustion, stop, abstention, restart and earlier-child cancellation checks passed. |
| AAR-M2-004 | AT06 simulated checks passed. [USD 0.60 reservation under USD 1.00](simulated-budget.json) blocks a concurrent second reservation. A known USD 0.30 cost leaves USD 0.70. An ambiguous charge leaves USD 0.40 available. Also tested unapproved transfers, wrong snapshot, timeout, rate limit, missing usage, truncation, refusal and bounded repair. |
| AAR-M2-005 | Verified links, contrary evidence, downloadable zero-result, partial and complete archives, evidence tampering rejection, offline replay and recovery passed. |
| AAR-M2-006 | Scripted demonstration complete. **Live comparison pending by operator choice.** No assertions about real model quality, live access, pricing accuracy, retention, reliability or provider latency. |

The following archives are **simulated** and contain no actual provider billing. A [refusal](simulated-refused.zip) charged measured fixture usage, a [timeout](simulated-timeout.zip) left the maximum uncertain with no retry, a [repair](simulated-repair.zip) incurred two bounded stub charges, and an [outage](simulated-outage.zip) retained the first verified grid and released the two unused executions. Restart during a simulated unresolved call retained its maximum reservation as uncertain. No live credentials were read.

## Verification environment

Runtime `e59e317`, Windows x64, Chrome headless, TestClient and the existing isolated M1 test dependencies. Engine identity `7192af5dbfa3640d11de6a50ccc0a53cdab3955452aef3b007efc8843751fc84`. The fixture and cost reference are linked above. The focused run passed **58 checks in 93.78 s**, with no skips. One existing Starlette TestClient deprecation warning. Temporary browser servers asserted shutdown. The early browser assertion targeted a control hidden in the mobile layout. The final check follows the claim link and verifies the normal visible compact report instead.

```powershell
$env:PYTHONPATH = "$PWD\build\m1-deps"
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = "chrome"
$env:PYTHONUTF8 = "1"
$env:M2_EVIDENCE = Join-Path $PWD ("build\m2-evidence-" + [guid]::NewGuid().ToString("N"))
.\.venv\Scripts\python.exe -m pytest -q --tb=short tests/test_session_planner.py tests/test_session_planner_browser.py tests/test_research_sessions.py tests/test_research_sessions_browser.py tests/test_job_history.py tests/test_job_history_browser.py::test_running_job_survives_navigation_and_history_links_to_results tests/test_workflow_navigation_browser.py::test_main_navigation_and_campaign_details tests/test_cancel_queued_activities.py tests/test_optimization_parallel.py::test_parallel_stop_signals_workers_and_resumes_missing_trials tests/test_research_access.py::test_timezone_alias_must_not_disclose_reserved_identical_rows
```

Run from the repository root with the M1 test overlay available. The recorded run also used a unique pytest scratch directory under build. Keep reruns separate from this evidence. This milestone covers synthetic development only. It adds no real-market access, generated strategies, OOS selection, prop assessments, deployment, notifications, automatic schedules or broker actions.
