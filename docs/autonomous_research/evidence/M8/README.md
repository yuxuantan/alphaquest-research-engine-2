# M8 · Overnight research in the portal

29 December 2026 · D21 · AAR-M8-001–006 · [Acceptance](../../08_acceptance_criteria.md) · [49 file checksums](SHA256SUMS.txt) · [Recomputed totals](reconciliation.json)

**Short rehearsals passed. Release remains on hold.** The operator chose short runs only. Zero of the three required eight-hour observation windows have occurred. The signed-in control cleared a synthetic receipt threshold. Its 12 artificial trades provide no evidence of market edge. No generated strategy passed independent qualification.

## Operator results

| Run | Plan and morning view | Session time | What the operator found |
|---|---|---|---|
| Signed in | [Plan](signed-plan.png) · [Screen](signed.png) · [ZIP](signed.zip) | 20.20 s | Two-tick stop, $3,588 net, $2,156.25 mean cash received. Exploratory review only. |
| Integrated offline | [Plan](integrated-plan.png) · [Screen](integrated.png) · [ZIP](integrated.zip) | 87.64 s | One-tick stop, $2,976 net, $1,781.25 mean cash received. Rejected. Separate validation, campaign and portfolio completed. |
| Repeat after restart | [Plan](repeat-plan.png) · [Screen](repeat.png) · [ZIP](repeat.zip) | 2.79 s | Three verified reuses. Zero new strategy or economic executions. |
| Negative | [Plan](negative-plan.png) · [Screen](negative.png) · [ZIP](negative.zip) | 5.26 s | Twelve pairs with no matched advantage. Rival had no eligible events. Complete empty shortlist. |
| Operator stop | [Plan](stopped-plan.png) · [Screen](stopped.png) · [ZIP](stopped.zip) | 0.14 s | Stop closed admission before dispatch. Two unused strategy executions. |
| Interrupted critique | [Test-only ZIP](simulated-interruption.zip) | 6.92 s | Simulated provider only. One artificial response and one uncertain request. Partial report, no retry, no account search. |

Each morning ZIP contains the frozen session and ledger in `report.json` and the branch inventory in `trials.csv`. Follow a child ID to its study or recipe. Source hashes and phase archive hashes are in the records. The five Chrome runs used a 600-second upper limit with a 15-second publication reserve. They ended when the work ran out or Stop was requested. No reported overruns. No mid-run operator decisions in the completed sessions. Browser tests closed the page after launch and reopened reports from Job history in another portal lifetime. The intentional stop used the same UI. All temporary servers were closed.

## Reproduce offline

Use a disposable local checkout with the project's Python 3.12 environment, test dependencies, installed Chrome and native backends. The first command below that runs Python needs only the standard library. It checks the delivered hashes and recomputes the cash and trading arithmetic without importing AlphaQuest. From the repository root in PowerShell run

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py tests/review_overnight_evidence.py docs/autonomous_research/evidence/M8
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:PYTHONUTF8 = "1"
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = "chrome"
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
Remove-Item Env:ALPHAQUEST_QUALIFICATION_SEED_LIBRARY -ErrorAction SilentlyContinue
$trial = [guid]::NewGuid().ToString("N")
$env:M8_EVIDENCE = "$PWD\build\reports-$trial"
& $py -m pytest -q --basetemp="build/check-$trial" tests/test_overnight.py tests/test_research_sessions.py::test_restart_boundaries tests/test_economic_research.py tests/test_prop_sim_automatic.py::test_restart_recovers_after_freeze_and_interrupted_launch_reservation
& $py -m pytest -q --basetemp="build/chrome-$trial" tests/test_overnight_browser.py
& $py tests/review_overnight.py "build/rollback-$trial.json"
```

The [browser checks](../../../../tests/test_overnight_browser.py) prepare both isolated libraries using ordinary API calls. [Campaign preparation](../../../../tests/economic_campaign.py) simulates explicit mechanics review and screening confirmations on the synthetic fixture. It uses no eligibility override. Those confirmations are fixture setup, outside the unattended session. IDs, times, content hashes and costs of running the software can vary. The signed-in test is excluded from discovery. Its authorization is exhausted. Inspect [both transfers](signed-turns.json) and replay the saved arithmetic offline.

To inspect the integrated library after the tests exit, continue in the same shell. Stop the temporary server with Ctrl+C.

```powershell
$env:ALPHAQUEST_RESEARCH_SESSION_ROOT = (Resolve-Path "build/chrome-$trial/test_integrated0").Path
& $py -c "import os,uvicorn,pathlib; from alphaquest.app import create_app; uvicorn.run(create_app(pathlib.Path(os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT'])/'datasets.sqlite3'),host='127.0.0.1',port=8798)"
```

1. Open [Job history](http://127.0.0.1:8798/#jobs?kind=research_session). Select the overnight entry for **Synthetic opening study · integrated** and choose **Open research session**. Review the receipt rejection, expand the plan and downloads and compare the separate OOS results. Download the morning ZIP.
2. Open [Research](http://127.0.0.1:8798/#research) and expand **Overnight research**. Select the opening control, Inside range, Offline, 600 seconds and $2,000. Leave independent controls empty. Preview and start once. Close the browser. Expect the repeat result. The test already ran the first integrated assessment with bank A, candidate 2 and baseline 1. To reproduce a fresh first run, use a new trial ID and the Chrome command above.
3. For a fresh negative example import [equal](../M4/SYNTHETIC-equal.csv) unchanged as synthetic MNQ, America/Chicago, tick 0.25, point value 2, metadata only. Use the same controls and select this history. Expect rejection with no trade search. The productive fixture uses [amplified opening bars](../M7/SYNTHETIC-control.csv) with those same metadata. [Bank A](../M6/SYNTHETIC-bank-A.csv) uses the same metadata. The [campaign fixture](../M7/SYNTHETIC-pair.csv) uses UTC. See [campaign preparation details](../M7/README.md).
4. For a clock-only preview choose **Recurring · offline only**, an installed IANA zone, a future local date as both bounds, 22:15, one start and rolling limits of 2 executions, 148 account units and 96 MiB. Leave the confirmation untouched to avoid scheduling work. The test demonstrates [approval](calendar.png) and [revocation](revoked.json) before the first start.

## What was tested

**AAR-M8-001–003 · Development and critique.** The objective field describes the question. Structured settings constrain it to an opening continuation and either a return inside the range or a move below VWAP. The controller snapshots the two local synthetic originals, contrary explanations, data role, schedule, costs and M4 policy. It compares paired five-minute outcomes through the ordinary study owner before full backtests. No external source discovery. There is one study and at most one recipe per trigger. No budget transfer to rescue a losing family. Fixed validation and the separately selected campaign do not depend on a profitable development outcome.

The [signed study](signed-continuation.zip) measured 12 pairs, 149.5 mean net points versus 0.5 control, difference 149. The [rival](signed-inside_range.zip) lacked a sample. The design received four aggregate observations with counts. It selected two ticks for a sensitivity test. The ordinary [compiled recipe](signed-recipe.zip) enters at the next open, places its stop below the known signal low, holds up to five minutes and uses no target. The separate critique received only trades, net, losses and drawdown. It cited all four, flagged the sample and chose to estimate. The server rejects invented references and decisions inconsistent with the sign or absence of traded evidence. It cannot independently validate subjective rationale. Model failure during design permits the stated offline fallback. Unconfirmed critique blocks automatic estimation. Unknown turns stay charged against the call cap.

The supported live interaction is deliberately narrow. The model chooses a parameter inside a reviewed grammar. It cannot write strategy code, choose arbitrary markets or consume assessment results. The decision rule for further estimates is fixed. The CLI used ChatGPT sign-in and ephemeral tool-free threads. The design reported 320 input and 51 output tokens. The review reported 297 and 36, totaling 704 across two requests. No paid API, provider fallback, external research or outbound report. Subscription consumption has no verified dollar conversion.

**AAR-M8-004 · AT17 partial.** From `trades.csv`, subtract entry from exit, multiply by $2 per point and subtract $1 round trip. Two ticks retained twelve $299 winners. The [offline recipe](integrated-recipe.zip) had ten $299 winners and two $7 losses. Those two artificial intrabar touches account for the entire $612 gap. This controlled contrast cannot rank planners. [Offline study](integrated-continuation.zip) · [rival](integrated-inside_range.zip) · [equal control](negative-continuation.zip) · [empty reversal](negative-inside_range.zip).

Both generated searches used Apex 50K EOD, 3 MNQ, 16 seeded paths per phase, seed 42, five-weekday blocks, 5 January 2026 start, 30 Funded calendar days, skip at account limits and two days to receipt. All 16 Evaluation attempts passed in each, so acquisition cost is $49 + $129 = $178. Mean calendar time is 174/16 days for the signed run and 237/16 offline. Before 4 February, signed receipts total 23 × $1,500 = $34,500, leaving $9,000 pending. Offline receipts total 19 × $1,500 = $28,500, leaving $6,000 pending. Divide by **all 16 paths**. Only the first mean clears $2,000. No Evaluation dollar or time gate was declared. Both searches are exploratory IS only.

* Signed [terms and outcomes](signed-generated.json) · [Evaluation](signed-generated-0.zip) · [Funded](signed-generated-1.zip)
* Offline [terms and outcomes](integrated-generated.json) · [Evaluation](integrated-generated-0.zip) · [Funded](integrated-generated-1.zip)
* Independent [fixed-bank validation](integrated-validation.zip) used 96 training, 16 reference and two selected executions in a single selected fold. Net $12, stress $8, reference $5. These results do not validate the generated recipe. See [contrary bank B](../M6/README.md).
* Separate [qualified campaign](integrated-qualified.json) froze one size per phase. Evaluation passed 15/16 in [IS](integrated-qualified-0.zip) and 16/16 in [OOS](integrated-qualified-1.zip). Funded received $34,000 in [IS](integrated-qualified-2.zip) and $53,000 in [OOS](integrated-qualified-3.zip). Both historical checks returned GO with paper execution pending. The independent reader re-adds the 50,000 comparison and stress paths. No OOS retuning.
* [Shared portfolio](integrated-contribution.json) · [native ledgers](integrated-contribution-0.zip). The equal-share addition versus the incumbent lost $2,000 on a fresh OOS start. Both paid $100 and received $3,000 versus $5,000. Across the stitched interval both received $13,000. Fees fell from $200 to $180 with $20 reserved for activation. No evidence of incremental trading skill.

**AAR-M8-005 · AT18 controlled rehearsal.** Offline recurrence is off by default. One explicit revision, at most 31 dates, inclusive expiry, one local admission minute. The first repeated minute wins. Nonexistent, missed and busy starts leave a reason. An occurrence and session commit together. Full reservations remain in rolling seven-day totals across revisions and Stop. Revocation cancels future starts. Stop handles the active session separately. Rechecks use the existing application timer, catalogues and Runtime. No daemon, wakeup or delivery service. Tests drive Chicago 8 March 02:30 and 1 November 01:30, overlap, manual worker contention, duplicate ticks, stale approval, expiry, cap carryover, missed dates and revocation. Clock tests used controlled dates. A real following-night reopen remains unobserved.

**AAR-M8-006 · Capacity and recovery.** [Integrated sample](capacity.json) · [signed sample](signed-capacity.json) · [other controls](controls.json). The integrated session verified 115 of 130 execution slots and released 15. Its 50,515 reserved account units were 148 generated, 50,346 qualified and 21 portfolio. Units have unequal costs. The portal sampled 92.39 seconds including interaction, 79.23 observed process-tree CPU seconds, 890,531,840 peak sampled RSS bytes and 90,333,000 retained bytes. The campaign preparation took another 41.03 seconds. Signed measurements were 24.14 seconds, 11.75 CPU seconds, 796,139,520 RSS bytes and 1,575,228 retained bytes. The repeated run retained 135,269 bytes. Samples include the harness and can miss short-lived processes. Runs shared a VM with other checks. Disk headroom and declared worker memory do not establish a hard VM-wide quota. No extrapolation to eight-hour throughput.

The [focused checks](../../../../tests/test_overnight.py) cover queued restart, interruption between publication and catalogue update, checksum corruption, deadline and unsupported critique. Existing owners handle worker interruption. Uncertain provider turns are never resubmitted. Interrupted automatic assessments are fenced at startup to prevent silent retries. Earlier evidence stays readable. [Cold-copy probe](../../../../tests/review_overnight.py) · [results](compatibility.json). The archived 2c8cd10 reader recovered all six original trade hashes and passed SQLite integrity on a disposable upgraded copy. Reopening in M8 with the feature disabled preserved the morning ZIP and blocked launch. Both numerical identities matched 40 files each. Verified 201 prior checksums and 58 archives. For rollback revoke future starts, stop active work, close the portal and keep an untouched backup. Use a cold copy with the earlier reader for legacy work. Keep M8 for reading the new evidence.

**Comparison and release.** The [M7 manual journey](../M7/README.md) required separate approvals for studies, recipes and each economic route. M8 required one session approval after fixture preparation and zero interventions during normal work. Review still requires checking mechanisms, unusually favorable fills, adverse movement, fees, sample size and the missing forward test. No timed human baseline or human review duration was collected. A claim about time saved would be premature. The next acceptance work is to observe the three real windows, measure review effort and record an explicit release decision after separate authorization.

**Verification record.** 17 focused API and recovery cases, two offline Chrome cases and one signed-in Chrome case passed. The only test warning concerned the existing Starlette TestClient dependency. The original signed screenshot predates minor wording and progress changes. The two offline Chrome cases were rerun afterward. [Offline arithmetic reader](../../../../tests/review_overnight_evidence.py) verifies archive bindings, receipts, fees, waits, comparisons and ledgers. The captured artifacts are checksummed separately from this guide.
