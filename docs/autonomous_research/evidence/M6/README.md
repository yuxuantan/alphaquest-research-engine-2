# M6 · Can a frozen choice survive different future prices?

**28 December 2026 · D19 · AAR-M6-001–006 · AT12–14, isolated synthetic pilot.** [Protocol](../../milestones/M6_protocol.md) · [Session IDs, results and control labels](sessions.json) · [Checksums](SHA256SUMS.txt) · [Capacity and rollback](capacity.json)

The same two-tick stop was selected in just one of eight blocks. Changing only later prices took that block from **+$12 to −$14**. The earlier executions, reasons, alternatives and selection hash were identical. Both banks beat a one-tick reference in aggregate, yet B lost money. Relative improvement alone would have given a misleading recommendation.

## Reproduce in AlphaQuest

1. Use [the isolated loopback launch](../M3/README.md#reproduce-without-consuming-chatgpt-usage) with a fresh directory. Leave the Codex CLI setting absent. Keep this pilot separate from other datasets and reservations.
2. In **Datasets** import [bank A](SYNTHETIC-bank-A.csv) and [bank B](SYNTHETIC-bank-B.csv) unchanged. Use their filenames without the extension as names, MNQ, America/Chicago, tick size 0.25, point value 2 and metadata-only disclosure. Each LF file has 7,040 one-minute rows across 128 observed sessions. The pilot checks exact bytes. The [offline generator](../../../../tests/validation_bank.py) reproduces the files.
3. Open **Research → Statistical validation**. Select A, click **Preview validation** and inspect [the frozen terms](preview.png). Confirm up to 128 replays. Close the tab. In **Job history** choose the research session and **Open research session**. Inspect alternatives and neighbor checks, then download the ZIP, executions and outcomes. Repeat for B. Stop your isolated server with Ctrl+C.
4. Compare the `selection_sealed` events in each ZIP's `report.json`. The selection hash is `ea45c812112384439d0029292cd048e4c300ea438a661bc9bb51452caf272ae3` on the recorded engine. Assessment bindings differ. New sessions get new IDs and timestamps. A changed engine can change procedure and seal hashes.

| Bank | Report and exports | Selected net | With stress | Reference net | Reference with stress | Difference in base net |
|---|---|---:|---:|---:|---:|---:|
| A | [Screen](A.png) · [ZIP](A.zip) · [Runs](A-executions.csv) · [Folds](A-outcomes.csv) | $12 | $8 | $5 | −$24 | +$7 |
| B | [Screen](B.png) · [ZIP](B.zip) · [Runs](B-executions.csv) · [Folds](B-outcomes.csv) | −$14 | −$18 | −$87 | −$116 | +$73 |

Chrome closed both tabs while running. Both archives reopened byte-for-byte after restarting the local server. No signed-in request, external discovery, paid API or real account was used. Temporary servers stopped. The operator can inspect outcomes locally. This is a trusted single-user deployment, without isolation between local people who can read the same files.

## What the exercise tests

**001, 003, 004 and 006 · AT14.** The [plan](../../../../alphaquest/validation_plan.py) uses the existing fold generator and retains every fourth start. Within each disjoint block use days 1–4 to fit, skip 5–6, check on 7–10, skip 11–12 and evaluate on 13–16. Each gap has one purge and one embargo day. Each segment starts cold and ends flat. No auxiliary features, calibration, repair or replacement. The regime field measures the opening width through 09:00. All examples have eight ticks, so there is no evidence for a regime difference.

The [worker](../../../../alphaquest/validation_run.py) runs the M5 continuation with 1, 2 and 3 tick stop buffers. Both development segments separately require four trades, positive base and stressed cash, and the tested-grid plateau. With only three points only the center can have two neighbors. This is a test of abstention and gate behavior. A separate campaign exercises ranking among several eligible rows. The small samples never qualify for real Broad or Narrow screening.

The parent inventories dates and source hashes for binding. Only the inner windows reach the fitting worker. Each fold is fit independently. A durable ledger entry seals all eight decisions before the first outer replay window is requested. The reference always runs. Abstention and inconclusive outcomes hold cash. There are 96 training replays, 16 reference replays and two selected replays per bank. All 114 count, including repeated observations. Fourteen unneeded slots return to the budget.

| Blocks | Expected and observed |
|---|---|
| 1, 4, 7, 8 | No selection on the four seeded random-sign paths. Abstaining also gives up $6 on A's seventh reference block. |
| 2 | A 0.75 point move × $2 less $1 commission earns $0.50 per trade. One extra tick each way costs $1 per trade. Four trades give +$2 base and **−$2** stressed. Reject. |
| 3 | Buy at 100. A exits at 102, so four × ($4 − $1) = $12. B hits the 98.75 stop, so four × (−$2.50 − $1) = −$14. Stress subtracts another $4. |
| 5 | One trade per segment. Inconclusive. |
| 6 | A low of 99 stops the one-tick neighbor. The center loses plateau support even though its own profits are positive. Abstain. |

**Correction to the preregistration.** The protocol predicted −$1 for the stressed four-trade cost case. That was an arithmetic error. The independent per-fill calculation above and exported native runs agree on −$2. The predicted rejection, bank and gates are unchanged. The earlier calendar amendment at 64e7b6c removed April 3 after replay rejected a session closing before the opening window. The original protocol remains available at 4c3129a.

The [independent test](../../../../tests/test_validation_browser.py) computes each trade from the source rows and checks every native replay before scoring training labels. The selector receives no labels. The developer knew the generator. False alerts were 0/4 (Wilson 95% interval 0–49.0%), missed positive controls 0/1 (0–79.3%). B reuses A's training observations. These descriptive intervals cannot establish real error rates, statistical power, independent discovery or profitability. The fixed family came from a retrospective [M5 demonstration](../M5/README.md). The separate [M3 Codex reversal](../M3/README.md) remains inconclusive at M4. No discovery process was regenerated inside these folds.

## Independent campaign and reserved checks

**002 · AT12.** The [campaign journey](../../../../tests/test_validation_bindings.py) creates an isolated Consecutive Green Hold campaign via normal product APIs, with mechanics, Broad, Narrow and the original four-member freeze. In the same pilot root open **Research → Statistical validation → Review a synthetic campaign**, enter the workflow ID from Campaigns and click **Review IS choices**. The recorded ID is `92da69eadd7849bebd302a4f152af692`. Use the newly generated ID on reruns. [Development screen](campaign/development.png) · [Download](campaign/development.json).

Fourteen historical trial slots, one eligible Broad trial per size. Narrow branches had two and four eligible trials, with selected sets {2, 3} and {5, 7}. Compare within size only. [Exact tests](../../../../tests/test_fixed_validation.py) cover unequal spacing, 70% and just below, zero stress, reversed ordering, duplicates, cache, replacement, failure, abandonment and disallowed roles. The review does not change confirmations. Missing assessments and changed policy reject.

**005 · AT13.** Run OOS for the actual confirmed family and complete its normal Monte Carlo check. Click **Review frozen assessment**. [Assessment screen](campaign/assessment.png) · [Download](campaign/assessment.json). Four original OOS passes and four separate retrospective checks appear. Development JSON remains identical. The Chrome journey checks both downloads after reopening the server. The campaign and fixed opening family are distinct synthetic exercises.

In a **separate disposable root** the [reserved browser journey](../../../../tests/test_research_procedure_browser.py) imports [20 synthetic sessions](reserved/SYNTHETIC-procedure-history.csv) as MNQ in UTC with metadata only. It reserves January 23 and 26. [Unknown prior access](reserved/unknown-external-access-rejection.png) is insufficient. The [synthetic declaration](reserved/holdout-access-preview.png) permits only the stated local scope. CSV access is blocked. The journey opens Prop research from the ordinary backtest report, adds the second source, [previews](reserved/complete-procedure-preview.png) and freezes the complete procedure, then [checks access](reserved/frozen-final-access-check.png) before applying it once. Never use this test declaration to claim uninspected real data.

Terminal configuration means are 100 and 300. Two quantities per configuration give four funded policies. Each receives $0 versus a declared minimum of $1. The result is **NO_QUALIFIED_DEPLOYMENT_CANDIDATE**. Reopening posted no new work. [Independent expectations and hashes](reserved/evidence.json) · [Final screen](reserved/final-readiness.png) · [Final JSON](reserved/final-report.json) · [Final ZIP](reserved/final-analysis.zip) · [Separate current-development report](reserved/current-report.json) · [Current ZIP](reserved/current-analysis.zip). This existing procedure exercises the final owner independently. It grants no final access to the fixed opening validation.

## Repeat checks

From the repo root in PowerShell with the project test dependencies and Chrome installed, use fresh test directories. The browser fixtures own temporary servers. The optional review script requires a fresh extraction and output filename.

```powershell
$env:PYTHONPATH="$PWD;$PWD\build\m1-deps"
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL="chrome"
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest -q tests/test_fixed_validation.py tests/test_validation_bindings.py tests/test_validation_browser.py tests/test_research_access.py tests/test_research_procedure_api.py tests/test_research_procedure_browser.py
git archive --format=zip -o build/m6-before.zip 404729b alphaquest calendars
Expand-Archive build/m6-before.zip build/m6-before
.\.venv\Scripts\python.exe tests/review_validation.py build/m6-before build/m6-repeat.json
```

[Capacity samples](capacity.json) include three cold, three repeat and three cancelled runs. Completed wall time was 6.609–7.656 seconds. Peak sampled process-tree RSS was 279 MiB and largest child 129.1 MiB. Each cancellation charged 96 dispatched replays as uncertain and released 32. No result was asserted. These local timings include concurrent test activity and give no overnight throughput guarantee.

The [cold-copy rehearsal](../../../../tests/review_validation.py) seeded 404729b, verified a copy, ran M6, stopped it and reopened a copy with the older reader. SQLite integrity and all six original trade hashes matched. The disabled M6 reader could inspect sessions and refused launches. Retain backups and the original executable for historical reproduction. Never roll a live catalogue backward.

M6 engine `2d3f5db7f914352687717497e9ba85e17c8ba41beff270f57de5c71667061d8b`. Original phase numerical owners are unchanged. A missing unpacked training file exposed a replay failure. The procedure now checks the frozen report identity and restores missing original bytes from verified storage. Explicit final tokens must match the consumed source and window. Focused access and procedure tests cover timezone shifts, linked NQ data, prepared reads, stale bindings, consumption and interrupted retry. A Windows access denial during a separate legacy restart test produced a partial run. See [progress](../../10_progress.md) for the rerun.
