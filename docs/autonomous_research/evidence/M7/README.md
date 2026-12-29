# M7 · Economic feasibility and portfolio contribution

29 December 2026 · D20 · AAR-M7-001–007 · AT15–16 · offline, synthetic only. [Protocol](../../milestones/M7_plan.md) · [Checksums](SHA256SUMS.txt) · [Independent reconciliation](reconciliation.json) · [Earlier evidence and rollback](compatibility.json)

**Reject the generated candidate under the declared receipt minimum.** It earned $2,976 in development and every simulated Funded path received some cash. The mean was still $218.75 short. In the separate campaign the historical gates passed and paper review remains pending. Adding its second member reduced fresh-start cash by $2,000. Its $20 stitched advantage came from activation timing alone. There is no case here for capital deployment.

## How to reproduce

Use the repository root in PowerShell on a test machine with the project environment, test dependencies, Chrome and native backends installed. The pilot used Python 3.12 and the existing local test dependencies in build/m1-deps. The commands generate unique temporary roots. Leave signed-in Codex and external discovery disabled. The tests own and close their loopback servers. Avoid pointing these commands at a production library.

```powershell
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:PYTHONUTF8 = '1'
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = 'chrome'
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
Remove-Item Env:ALPHAQUEST_QUALIFICATION_SEED_LIBRARY -ErrorAction SilentlyContinue
$trial = [guid]::NewGuid().ToString('N')
$env:M7_EVIDENCE = "$PWD\build\evidence-$trial"
$py = ".\.venv\Scripts\python.exe"
& $py tests/review_economic_evidence.py docs/autonomous_research/evidence/M7
& $py -m pytest -q -x --basetemp="build/tmp-$trial" tests/test_economic_boundaries.py::test_cash_and_touch tests/test_economic_browser.py
& $py tests/review_economic_evidence.py $env:M7_EVIDENCE
Remove-Item Env:M7_EVIDENCE
```

The [Chrome journey](../../../../tests/test_economic_browser.py) creates the study, two generated strategies and a campaign via the ordinary local API. It uses the actual portal to save the generated backtest, configure and launch all three assessments, leave the page, open Job history after restart and download reports. It compares reopened JSON with the pre-restart views and checks archive and report hashes. The [independent reader](../../../../tests/review_economic_evidence.py) imports only Python's standard library. Expect the arithmetic below. New IDs, times, byte hashes, timings and display order of exact ties can change. The byte manifest applies to this delivery only.

To inspect the same runs interactively after the automated servers stop, continue in that shell. Use only the disposable directory created above. Stop with Ctrl+C.

```powershell
$env:ALPHAQUEST_RESEARCH_SESSION_ROOT = (Resolve-Path "build/tmp-$trial/test_operator0").Path
& $py -c "import os,uvicorn,pathlib; from alphaquest.app import create_app; uvicorn.run(create_app(pathlib.Path(os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT'])/'datasets.sqlite3'),host='127.0.0.1',port=8797)"
```

Open [Job history](http://127.0.0.1:8797/#jobs?kind=research_session), choose the completed opening recipe with no target, then **Open research session → Economic feasibility**. Choose a saved review. The session and all analysis IDs are in the three JSON downloads. Links inside JSON refer to the original local root. Use the adjacent ZIPs below for portable inspection. For a new run use **Check economic sources**, expand the preview and choose **Authorize and run** once. The server binds the session seal, proposal, source and work digest and rechecks before dispatch.

## 001, 002, 003, 006 and 007 · AT15

The delivered recipe session is `82376aa976b84c1699a757df78b8c3ef`. Saved review buttons begin with `753af472` for generated IS, `c47ddae3` for qualified comparison and `b89519d3` for contribution. No session or provider IDs are hardcoded in the product.

1. [Synthetic opening bars](SYNTHETIC-control.csv) use MNQ, Chicago time, tick 0.25, point value 2, metadata only. [Study](study.zip) uses continuation through 09:15, paired five-minute endpoint measurement, cutoff 09:25, no slippage, $0.50 per side. The [M5 recipe](recipe.zip) inherits the study, takes one MNQ, holds up to five minutes and uses a one-tick protective offset with no target. Development covers 23 February–26 March 2026. This is deliberately amplified synthetic history for payout coverage. It is a new control. The original [M5](../M5/README.md) and [M6](../M6/README.md) evidence stands. No generative call, independent validation or calibration occurred.
2. Choose **Save generated IS source → Open generated backtest → Review development economics**. Inspect the [backtest](backtest.png), [preview](preview.png), [report](generated.png), [operator JSON](generated.json), [Evaluation](generated-evaluation-is.zip) and [Funded](generated-funded-is.zip). Use Apex 50K EOD, $49 Evaluation, $129 activation, $0.50 per MNQ side, two calendar days to settlement, 3–4 MNQ each phase, 16 paths per size, seed 42, start 5 January 2026, 30 Funded days, five-weekday blocks and saved v2 skip. Declare $200 maximum acquisition, 15 days maximum and $2,000 minimum expected receipts. These illustrative limits are local to the assessment and cannot change the optimizer or provider gate.
3. [Target variant](unsupported.zip) has four target ticks. **Save generated IS source** returns [missing scaling support](unsupported.png). The supported variant has no native account-control capability. It cannot be frozen, run through manual OOS, qualify as a campaign candidate or be promoted by Desk. Its restricted saved description has no runnable factory. The original M5 strategy declaration and source trade, decision and risk bytes remain intact.
4. The [campaign generator](../../../../tests/economic_campaign.py) imports [paired VWAP bars](SYNTHETIC-pair.csv) as UTC MNQ. It runs the normal mechanics review and confirmation calls, Broad position sizes 1 and 2, confirms the first, tests Narrow buffers 0–3 and freezes trials 2 and 3. Both pass OOS and [current Monte Carlo](campaign-mc.zip). The test simulates the operator confirmations using the product API. It supplies no human or independent platform attestation. This exercise uses the actual gates without an eligibility override. There are 257 IS and 164 OOS trades, one $299 win per observed session. Constant gains make the full-period fifth percentile $125,879 in both block settings. This deliberately degenerate history can test admission and cash accounting only.
5. Choose **Qualified · IS and OOS**, candidate 2. Retain the same phase terms except use 3–3 MNQ in each phase and leave mandate limits blank. [Preview](qualified-check.png) · [Report](qualified.png) · [JSON](qualified.json) · [Evaluation IS](qualified-evaluation-is.zip) · [Evaluation OOS](qualified-evaluation-oos.zip) · [Funded IS](qualified-funded-is.zip) · [Funded OOS](qualified-funded-oos.zip). The server verifies both campaign OOS attempts, latest MC, dataset, source hashes, costs and approved windows. Campaign IS runs 28 July 2023–31 July 2025 and OOS runs 1 August 2025–30 October 2026. Strategy OOS was already accessed. The campaign is a separate operator comparison attached to the closed session. Its results confer no status on the recipe.

### Independent arithmetic and interpretation

The generated backtest has ten gains of (252 − 102) × 2 − 1 = $299 and two losses of (99 − 102) × 2 − 1 = −$7. Net is $2,976, with a $14 historical drawdown. Actual entry differs from the causal submission reference. Saved v2 uses the declared stop and costs with idealized execution, no widening or gap overshoot and fixed subsequent opportunities. Neither an observed loss nor future MAE supplies the stop. A zero breach rate in this model offers little evidence of gap resilience.

| Ordinary estimates, 16 paths | Pass | Acquisition | Mean days | Any receipt | Mean received | Mean pending |
|---|---:|---:|---:|---:|---:|---:|
| Generated 3 MNQ | 16/16 | $178 | 237/16 | 16/16 | $1,781.25 | $375 |
| Generated 4 MNQ | 16/16 | $178 | 179/16 | 16/16 | $1,781.25 | $375 |
| Qualified 3 IS | 15/16 | $181.27 | 117/16 | 15/16 | $2,125 | $531.25 |
| Frozen 3 OOS | 16/16 | $178 | 210/16 | 14/16 | $3,312.50 | $218.75 |

For this Apex model, a failed attempt requires another purchase. Cost is $49 divided by first-attempt pass probability plus $129. The 21-session expiry accounts for one IS timeout. Calendar means come from actual funding dates less starts, including delays. Both generated sizes meet the point limits. Four MNQ is faster at equal cost. Each generated Funded size records 23 requests at $1,500 across 16 paths, with 19 settled before 4 February and four pending. $34,500 deducted less $6,000 pending gives $28,500 received. Divide by all 16, including any zero paths. Both fail the receipt mandate. The qualified IS and OOS totals are $34,000 and $53,000. Payout frequency falls even as mean cash rises. One IS path ends inactive. Every generated and qualified OOS Funded account survives to horizon, with lifetime censored. Each estimate has finite sample error. An exact tie in receipts gives no preference from observed value.

Evaluation and Funded have independent objectives and freezes. The preview counts 296 generated units including 32 renewal chains and 200 precision replicates. Qualified work is at most 50,346 units, including the ordinary 64 paths, 32 chains, 200 precision replicates, two chronological replays, 48 starts and 50,000 additional paths. Units count tasks of unequal cost. The active v2 policy uses 5,000 paths per history per deadline, five 1,000-path stresses per phase and zero outer refits. Each assessment retains its IS report identity. No size was fitted in OOS. Three Evaluation and two Funded choices are policy maxima. The small single-size campaign demonstrates frozen application, not the quality of size selection.

The larger Funded comparison gives $2,457.90 IS and $2,544 OOS. The OOS conditional simulation interval is about $2,503–$2,585. At 90 days 4,999 of 5,000 OOS acquisitions fund. The remaining path accrues four purchases ($196) and 90 days. All paths give $180.0224 spent and 13.7196 capped days on average. At 180 and 365 days the OOS values are $180.0482 and 13.7204 days. Compare these finite-deadline measurements separately from the ordinary search. The independent reader re-adds fees, waits and receipts across all primary and stress paths. Historical GO in both phases still requires paper execution review. Starts overlap. Neither the estimates nor their simulation intervals capture future market or provider risk.

[Risk and ledger controls](analytical-controls.json) use separate deterministic fixtures. (100 − 95) × 2 + 2 × $0.50 = $11. Exactly $11 of account or daily room leads to zero quantity. $11.01 on both allows one MNQ. No risk overrides are used. The linked phase reports include quantity diagnostics, examples, assumptions, uncertainty, performance and settlement records. Source drawdown, closed-trade drawdown and cash drawdown measure different series. These path summaries cannot reconstruct full tick-level account equity.

## 004 and 005 · Matched execution and AT16

Choose **Shared portfolio**. Set baseline to campaign candidate 1 and addition to candidate 2, one account, four MNQ total for each phase, $80 Evaluation, $20 activation, $100 hard monthly budget, two-day lag and $0.50 per side. Use 1 July–29 August 2025 with the campaign split at 1 August. [Source check](contribution-check.png) · [Report](contribution.png) · [Operator JSON](contribution.json) · [Trades, decisions, paired paths and ledgers](contribution-native.zip).

The observed IS search covers six allocations on a 25% share grid with at most one shared account. Its chosen allocation is saved independently. The prespecified contrast always uses zero purchases, the entire budgeted position for the incumbent alone, and equal shares with incumbent tie priority. The 21-unit preview allows six allocation evaluations, three selected replays, one possible abstention alternative, nine named replays and two matched execution paths. No global optimum, probability, portfolio Monte Carlo or replacement forecast follows.

| History | Zero net | Baseline net | Addition net | Difference |
|---|---:|---:|---:|---:|
| July fresh IS | $0 | $4,900 | $2,900 | −$2,000 |
| August fresh OOS | $0 | $4,900 | $2,900 | −$2,000 |
| August continuing from July | $0 | $7,900 | $9,920 | +$2,020 |
| July and August stitched | $0 | $12,800 | $12,820 | +$20 |

The two fresh comparisons receive $5,000 versus $3,000 with $100 paid by each. Equal shares halve the incumbent's size. The addition loses every tie, with zero fills and 44 and 40 shared signal conflicts respectively. Each fresh run displaces three incumbent fills when matched by phase, time and side. The stitched replay has 86 conflicts and 11 displacements. Both stitched plans receive $13,000. The baseline pays $200 and ends with $1,500 pending. The addition pays $180 with $20 reserved for activation and zero pending. A $20 difference at a calendar boundary gives no evidence of incremental strategy skill. Maximum modeled ledger drawdown is $100 for each invested plan. The ledger tracks paid fees and received cash. Closed Funded trade drawdown before withdrawals is reported only for an unambiguous single cycle.

Inspect `funded_execution_pair.json` in the portfolio archive. Candidate 2 uses the same source, parameters, dates, observed calendar, local Apex rules, four MNQ, commissions, horizon and receipt lag in both fresh July Funded replays. Source entry 118 to target 268 gives (150 × 2 − 1) × 4 = $1,196 daily. Five such sessions generate $5,980, satisfy daily profit and consistency and leave room for the first $1,500. A 7 July request settles 9 July. Four receipts of $1,500, $1,500, $2,000 and $2,500 total $7,500. Both sides record 23 visited opportunities and admissions, 92 contracts, 23 matching entry/exit times and quantities, $27,508 trading profit and zero pending. Saved v2 follows its recorded opportunity schedule. Native execution starts indicators cold and reruns causal controls. These are modeled OHLC bars with missing intervals. The combined coverage check reports 17,839 missing holding minutes and 36,872 missing pre-entry bars across 44 affected sessions, zero exposed encounters in the selected replay. No tick or liquidity equivalence was established. Misaligned cost returns incomparable.

**Independent AT16 control.** [Actual ledger and risk decisions](analytical-controls.json) · [Test](../../../../tests/test_economic_boundaries.py). Leave January unused. All three histories start February with $100. Pay $80 and reserve $20, then activate. The control receipts before 1 March are $0, $270 and $300. The invested plans also have $50 due exactly 1 March. The exclusive cutoff leaves it pending. Net is $0, $170 and $200. The increment is $30. Even $0.01 extra purchase fails after the reservation and after receipt. January contributes nothing. This tests the real cash owner directly. Injecting these arbitrary amounts into the provider-constrained strategy run would fabricate provider outcomes.

## Integrity, resources and recovery

The local research-root switch and existing single-operator trust boundary apply. Only an enabled isolated root and a completed session can open the operator endpoints. The economic link table in the existing catalogue stores the approved declaration, hashes and references. Reports read existing sealed analyses on demand. No new numerical engine, service or result store. The planner receives no assessment values, rankings, status or error text. This design provides application-level isolation within a trusted local process. It does not provide multi-user authentication or a sandbox for arbitrary code. No economic feedback has a development role.

The [admission checks](../../../../tests/test_economic_research.py) reject a changed commission, understated work, automatic promotion, OOS, missing scaling and modified source trades. [Boundary checks](../../../../tests/test_economic_boundaries.py) also reject the wrong session and altered phase artifacts, distinguish censored estimates, stop both queued phases and retry the original approval without changing the session report. An ordinary lower-amplitude recipe produces economic rejection at a $1 minimum. A preliminary browser attempt found a hidden backtest action. A later run left a connection open at teardown. The completed journey waits for report navigation before closing each page and asserts that temporary servers stop.

[Cold-copy audit](compatibility.json) checks all 166 prior checksum entries and opens all 45 earlier ZIPs, compares 40 numerical identity files per phase with 8c6e8dc, seeds a disposable pre-M7 catalogue, upgrades a copy, and uses the old reader on a further copy. The original six trade hashes and SQLite integrity survive. With research disabled, new previews fail and ordinary saved downloads reopen. Rollback practice is to stop work, retain the upgraded root and restore an untouched pre-upgrade copy with matching code. The old-reader rehearsal checks prior records only. Never downgrade a live catalogue in place. New calculations preserve their actual implementation identities. No past verdicts were relabeled.

### Focused checks

In the same shell with the test environment above, run each group in a new directory. The ordinary Prop Sim browser can use a cold copy of the first journey or create a clean protected campaign. Its older default source lacks a causal protective stop under saved v2 and is rejected. Background preparation must complete before automation state is available. The portal now uses the shared runtime's host limit for omitted worker counts. The regression run first exposed a four-worker default on this three-slot machine. Explicit out-of-range workers still reject.

The [ordinary browser case](../../../../tests/test_prop_complementary_browser.py) starts at candidate 1's saved IS backtest. Choose **Configure prop analysis**, Apex 50K EOD, 10–10 MNQ for both phases, eight paths, 16 November 2026, other profile defaults. [Configuration](ordinary-configuration.png) · [Journey](ordinary-journey.json). Click Run, leave the page and return to the saved simulation. Choose each phase and **Review evidence**. Inspect six findings, comparison, stresses and chronological starts, then **Tools & downloads**. [Evaluation](ordinary-evaluation-evidence.png) · [ZIP](ordinary-evaluation-evidence.zip) · [Funded](ordinary-funded-evidence.png) · [ZIP](ordinary-funded-evidence.zip) · [Mobile reopen](ordinary-mobile.png). These are separate portal compatibility checks and use different settings from the session mandate.

```powershell
& $py -m pytest -q --basetemp="build/m7-checks-$trial" tests/test_economic_boundaries.py tests/test_economic_research.py tests/test_economic_portfolio.py tests/test_prop_portfolio_core.py tests/test_prop_portfolio_api.py tests/test_strategy_sizing_contract.py tests/test_opening_recipe.py tests/test_recipe_sessions.py
& $py -m pytest -q --basetemp="build/m7-owner-$trial" tests/test_prop_trade_handling.py::test_actual_capped_position_not_requested_budget_controls_skip tests/test_saved_trade_simulation.py tests/test_prop_complementary.py tests/test_prop_sim.py tests/test_prop_sim_automatic.py::test_evaluation_three_objectives_and_exact_time_boundary tests/test_prop_sim_automatic.py::test_funded_peak_and_smallest_ninety_five_percent_boundary tests/test_prop_sim_automatic.py::test_phase_and_is_role_reject_and_rules_do_not_consult_other_phase
Remove-Item Env:ALPHAQUEST_QUALIFICATION_SEED_LIBRARY -ErrorAction SilentlyContinue
& $py -m pytest -q --basetemp="build/m7-portal-$trial" "tests/test_prop_complementary_browser.py::test_one_click_complementary_results_are_actionable_and_reopen[apex-50k-eod]"
git archive --format=zip -o "build/before-$trial.zip" 8c6e8dc alphaquest calendars
Expand-Archive "build/before-$trial.zip" "build/before-$trial"
& $py tests/review_economics.py "build/before-$trial" "build/rollback-$trial.json"
```

### Measured cost

The first combined run passed 53 checks across the M7, portfolio, sizing and recipe modules. A later group passed 36 checks including the new worker bound, both saved-percentage profiles, complementary evidence, the qualified phase API and selector checks. The groups overlap. The final Chrome journey and analytical controls passed together. The existing ordinary Apex Chrome case passed on a copied protected library and then from a fresh library in 100.87 seconds after the test followed the current preparation and tab navigation. The old unprotected source still rejects. The FastAPI test client emits an httpx deprecation warning. All temporary servers stopped. The delivered 35 checksums include 13 portable ZIPs.

[Raw samples](capacity.json) cover a local Chrome run with three phase workers allowed. Stage values include requests and test overhead. The full run took 107.44 seconds including three server lifetimes, the separate campaign builder, restart checks and downloads. Values are from one run, sampled every 300 ms across the process tree including the browser. Short-lived workers can be missed, shared memory double-counted and transient storage peaks excluded. Disk deltas exclude exported copies. The final sampled library was 125,661,058 bytes.

| Stage | Wall seconds | Observed CPU seconds | Peak tree RSS, bytes | Retained change, bytes |
|---|---:|---:|---:|---:|
| Study and recipes | 5.984 | 4.14 | 553,525,248 | 493,607 |
| Generated searches | 3.875 | 3.34 | 852,967,424 | 1,926,732 |
| Campaign and MC | 37.344 | 51.97 | 804,737,024 | 33,932,288 |
| Contribution | 6.391 | 5.89 | 1,001,598,976 | 682,050 |
| Qualified phases | 36.312 | 49.67 | 1,110,884,352 | 87,711,689 |

These results support feasibility for the measured small jobs. Large mixed queues, tick histories, overnight throughput, general hypothesis discovery and real provider behavior are unverified. Scheduling and a morning report require separate M8 approval.
