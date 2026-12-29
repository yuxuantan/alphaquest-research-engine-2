# M11–M15 · Autonomous program

29 December 2026 · D24 · [Protocol](../../milestones/M11_M15_research_program.md) · [Acceptance checks](../../08_acceptance_criteria.md) · [42 synthetic files](SHA256SUMS.txt)

**No historical candidate cleared every check.** Four contracts in the only eligible training strategy lost $35,000 from peak to trough. The original limit was $15,000. Both monthly decisions held cash. The two synthetic limits below exercise the same decision with a different outcome.

## Inspect the historical run on this VM

The private library is a cold copy of the earlier M10 development library. Open it in one process at a time. In a fresh PowerShell window from the repository root, keep new session starts and the model disabled for readback.

```powershell
$py = ".\.venv\Scripts\python.exe"
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:PYTHONUTF8 = "1"
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
Remove-Item Env:ALPHAQUEST_RESEARCH_SESSION_ROOT -ErrorAction SilentlyContinue
& $py -c "import uvicorn,pathlib; from alphaquest.app import create_app; uvicorn.run(create_app(pathlib.Path('build/d24/datasets.sqlite3').resolve()),host='127.0.0.1',port=8799)"
```

1. Open [the D24 session](http://127.0.0.1:8799/#research/2356012c8c6e431b9cdded79cdf4fea3) or go through **Job history → Research sessions → D24 historical development → Open research session**.
2. Expand the findings for R2-pivot_2. Follow its backtest link for the one-contract source. Inspect the two monthly plans, including every rejected allocation. Open a round for its early order, stress grids and separate phase evidence. Use **Open parent program** to return.
3. Choose **Verify evidence and readiness**. Expect eight grids, 24 executions, 24 phase reports and reconciled usage. Download the program ZIP, decision CSV or JSON. The parent references separate sealed child reports. The observation continues separately from immutable downloads.
4. Stop the temporary server with Ctrl+C. The local copies of `morning.zip`, `program.png`, `capacity.json`, `readiness.json` and `reconciliation.json` stay under `build/d24`. No private archive is in this packet.

## AT25 · AAR-M11-001

To launch on an isolated, enabled portal use **Research → Market research → Autonomous program**. Import only an authorized development file through Datasets. Follow the [M9 file and account assumptions](../M9/README.md). Specify six consecutive Chicago session months with the first month field. Check the entire file, including any gaps. A development declaration cannot establish a clean holdout. Select Offline, two rounds, $2,000 minimum receipts, $15,000 training drawdown, 3,600 seconds and a 30-second observation. Confirm development use, preview the budget, inspect the recipes and authorize 24 executions. Keep the server running. Closing the browser leaves the existing worker in control.

Each round chooses two previously untried designs among five families with four variants each. The two existing strategy implementations own all fills. Three parameter values per design run at one and two ticks of slippage. One to four offline rounds are available subject to remaining distinct family pairs. History covers verified local work on this source. Results outside this library are unknown. Changed engine identities exclude previous outcome feedback while retaining exclusions. The deterministic planner prioritizes less explored families and uses early outcomes for the next contrast.

[Offline preview](preview.png) · [Reopened report](offline.png) · [Program](offline.zip) · [Round 1](offline-round1.zip) · [Round 2](offline-round2.zip) · [Independent totals](offline-reconciliation.json) · [Observation](offline-readiness.json)

The Chrome control used sparse flat MNQ data and changed the cap to $12,000. Editing invalidated the first approval. After closure and server restart all 24 executions remained verified. No trades, account jobs or shortlisted members. A separate interrupted run resumed after round one without replacing its seal. Tests exhausted 20 choices in ten simulated pairs, reduced a final four-round preview to one pair, refused another preview and released all 48 slots on stop. A deadline before dispatch released 24.

## AT26 · AAR-M12-001

[Signed-in screen](signed.png) · [Both transfers and usage](signed-turns.json) · [Program](signed.zip) · [Round 1](signed-round1.zip) · [Round 2](signed-round2.zip) · [Reconciliation](signed-reconciliation.json)

The two newly authorized ChatGPT requests are spent. Review the saved exports offline. The isolated CLI used gpt-6.3-astra and reported 1,039 and 1,050 tokens. The server accepted long early momentum with short unfiltered reclaim, then opening range and pivot breakout. Both rounds completed with no trades on the pinned synthetic MNQ file. This demonstrates composition from registered rules. New executable code, arbitrary strategy text, real market history, external discovery and paid fallback are excluded.

The transfer exposes available components and eligible early categories. The approval binds the prompt, response schema, source digest and provider settings. Tests rejected extra fields, changed grants, duplicate families, unapproved sources and a third round. A simulated timeout consumed one uncertain request and closed admission without repeating delivery. The previous screen capture predates the compact findings display.

## AT27 · AAR-M13-001

The private NQ extract contains 176,550 previously accessed bars across 129 sessions from January through June 2023. The two rounds compared long morning momentum and VWAP reclaim, then a pivot break and short morning momentum. Sparse momentum evidence prompted the direction change. Four prior grids and four new grids count as four pairs.

The first four months contribute four contiguous session blocks each. Count strictly positive stressed blocks. Compute the one-sided binomial tail under equal signs, apply Holm over six members and multiply by the number of prior and authorized pairs, capped at one. The all-positive four-pair control gives 24 / 65,536. Dependence and adaptive reuse limit the statistical interpretation. No claim of calibrated protection against all research selection follows.

R2-pivot_2 earned $16,700 early stressed net and $12,885 across later test days. Its adjusted value was 0.255249. Neighbor stability and economics also failed. All 192 modeled Funded paths returned zero received and pending cash. Three of twelve Evaluation estimates had one pass each and $913 estimated cost. Nine remained unresolved. The 16 paths per phase provide little precision.

The first allocation trained through April 28 and excluded May 1 before measuring 22 sessions. The second included May in training through May 31 and excluded June 1 before measuring 21 sessions. Continuous indicators carry over. Positions must close within their session. A changed-future test preserves the first decision and changes the later decision. The report's final review order can use later results after all proposals are finished. This is retrospective development evidence. There was no protected OOS access.

## AT28 · AAR-M14-001

The allocation comparison requires positive early and current training net in both cost settings and at least 20 early trades per cost on a center parameter. It ranks positive stressed training net under the realized daily drawdown limit, with lower drawdown then stable weights breaking ties. Cash is always available. The historical four-contract pivot yielded $66,800 and $77,900 on the two training periods with $35,000 drawdown in each. Single-contract gains cannot override that limit.

[Artificial rejection](rejection.png) · [Rejection ZIP](rejection.zip) · [Rejection totals](rejection-reconciliation.json) · [Mixed allocation](allocation.png) · [Program](allocation.zip) · [Round](allocation-round1.zip) · [Source trades and phase exports](allocation-exports.zip) · [Independent totals](allocation-reconciliation.json) · [Readiness](allocation-readiness.json)

The synthetic NQ control uses 87,714 constructed bars with alternating adverse jumps. The initial fixture ended too early for liquidation and correctly stopped. A full-session revision entered reclaim too late to realize the intended moves. Moving the synthetic pullback below VWAP produced the opposing losses. We retained the resulting $1,000 rejection and ran a second $1,500 comparison on identical source bytes. These are deliberate boundary checks. Neither changes the historical mandate.

| Momentum and reclaim contracts | First training stressed net | Drawdown | $1,000 | $1,500 |
|---|---:|---:|---|---|
| Cash | $0 | $0 | Selected | Eligible |
| 4 and 0 | $184,600 | $1,700 | Reject | Reject |
| 0 and 4 | $90,700 | $5,060 | Reject | Reject |
| 1 and 3 | $114,175 | $3,375 | Reject | Reject |
| 2 and 2 | $137,650 | $2,250 | Reject | Reject |
| 3 and 1 | $161,125 | $1,415 | Reject | Selected |

The first reclaim lost $1,125 before momentum traded. The next day three momentum losses of $425 and a reclaim gain of $985 added a $290 loss. The total drawdown was $1,415. The mix stayed frozen within each month. Stressed May and June net were $41,850 and $42,140. Both test drawdowns were $290. Total base net was $85,565. The independent arithmetic test also selects two of each on a separate hand example with $48 later net.

The four contracts represent independent research legs summed at exit dates. Intraday exposure, shared account limits, execution interactions and future performance are outside this comparison. Account estimates use the separate three-MNQ fixed terms. Each synthetic momentum member recorded $10,500 received across 16 Funded paths and $3,000 still pending. The mean receipt of $656.25 failed the $2,000 threshold. All synthetic shortlists stayed empty.

## AT29 · AAR-M15-001

| Program | Elapsed seconds | Child CPU seconds | Verified | Phase work reserved |
|---|---:|---:|---:|---:|
| Offline flat | 45.19 | 17.02 | 24 | 0 |
| Signed flat | 69.47 | 15.66 | 24 | 0 |
| Historical | 485.45 | 450.25 | 24 | 1,776 |
| Synthetic $1,000 | 127.04 | 105.09 | 12 | 888 |
| Synthetic $1,500 | 122.99 | 104.59 | 12 | 888 |

All five completed with zero uncertain executions, overrun and external dollar spend. Historical process sampling observed 486.09 seconds, 601.64 CPU seconds, peak tree RSS 576,196,608 bytes and 30,079,675 additional retained bytes. Sampling may miss peaks. Child CPU and process-tree CPU have different scopes.

The historical heartbeat recorded 34.48 seconds across eight samples. Offline Chrome recorded 34.13 seconds. An owner change, a gap over 90 seconds, a backward monotonic reading or clock divergence over five seconds interrupts observation. A changed child archive failed readback. With starts disabled the original historical ZIP remained byte-identical. All temporary servers stopped. No recurring schedule was installed.

**Release remains blocked.** Short runs provide no elapsed-night credit. The operator deferred the three actual eight-hour AT17 cases. Next come those separately authorized cases, next-night operation, measured human review time and a release decision.

## Reproduce offline

Use the PowerShell setup above after shutting down the temporary server. Choose fresh short paths. The export check needs no portal. The remaining commands use disposable libraries. The signed demonstration is excluded.

```powershell
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = "chrome"
$trial = [guid]::NewGuid().ToString("N").Substring(0,6)
$files = "docs/autonomous_research/evidence/M11-M15"
& $py -m zipfile -e "$files/allocation-exports.zip" "build/e$trial"
& $py tests/review_program_results.py "build/e$trial"
& $py -m pytest -q --basetemp="build/t$trial" tests/test_research_program.py tests/test_market_research.py tests/test_overnight.py::test_restart tests/test_overnight.py::test_model_boundary tests/test_market_discovery.py::test_designs tests/test_market_discovery.py::test_adjustment
& $py -m pytest -q --basetemp="build/b$trial" tests/test_research_program_browser.py tests/test_market_research_browser.py::test_search
& $py tests/review_program_allocation.py "build/a$trial" 1500
& $py tests/review_program_results.py "build/a$trial"
$env:D24_REOPEN = (Resolve-Path "build/a$trial").Path
& $py -m pytest -q tests/review_program_browser.py
& $py tests/review_program_allocation.py "build/c$trial" 1000
```

On this VM, run `& $py tests/review_program_results.py build/d24` for the private export check. The original offline reproduction used `& $py tests/review_program.py build/m10local build/d24` with the M10 library shut down and a new destination. Preserve both existing roots. [The independent reader](../../../../tests/review_program_results.py) checks sealed membership, both commissions, sign counts, pass costs, receipt dates, daily sums, weights and drawdowns. It verifies saved results without simulating new paths.

Twenty-one focused checks and three distinct Chrome cases passed across selected runs. Chrome readback covered the historical, flat, signed and both artificial allocation roots. Access to the signed-in cache initially failed under the sandbox. Offline readback under its original account succeeded without another provider turn. The test client emitted a Starlette deprecation warning. All 314 registered checksums and 130 ZIPs across the evidence tree verified.

Protocol 9c8b0d2 · controller 66af72b · portal and readers d6dcbdb · engine `af4edb35a6bfad367ef1b6563feba378640da9d5cca860ae2a7ed176005d5165`. Historical hashes and numerical owners remain unchanged. New program records depend on the current readers.
