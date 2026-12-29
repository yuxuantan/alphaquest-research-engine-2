# M10 · Discover new hypotheses

29 December 2026 · D23 · AAR-M10-001–004 · [Protocol](../../milestones/M10_market_discovery.md) · [AT22–24](../../08_acceptance_criteria.md) · [14 synthetic files](SHA256SUMS.txt)

**The first historical search returned an empty shortlist.** VWAP touch earned $7,725 with swing length 5, but removing its best early half-month left a $655 loss under stress. No Funded path produced a receipt. The next preview proposed an ADX filter and a 30-minute opening range. Only the first historical pair ran.

## Review in the portal

In a fresh PowerShell window from the repository root, use the existing Python 3.12 environment and an unused loopback port. The historical library stays on this VM under `build/m10local`. It is a private copy of the closed M9 library. Avoid opening the same root in two processes.

```powershell
$py = ".\.venv\Scripts\python.exe"
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:PYTHONUTF8 = "1"
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
$env:ALPHAQUEST_RESEARCH_SESSION_ROOT = (Resolve-Path "build/m10local").Path
& $py -c "import os,uvicorn,pathlib; from alphaquest.app import create_app; uvicorn.run(create_app(pathlib.Path(os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT'])/'datasets.sqlite3'),host='127.0.0.1',port=8799)"
```

1. Open [Research](http://127.0.0.1:8799/#research) and choose **M10 market discovery** in Saved sessions. Under **Research memory**, open the prior evidence. The two M9 grids appear as earlier work. Neither was one of the eight M10 designs. This snapshot records what was known before approval.
2. Open **VWAP swing 5** and check the normal development backtest. Return to the session and expand **Backtest grids and independent account evidence**. Inspect the base and stress trials, Economics JSON, Evaluation ZIP and Funded ZIP. Download the decision CSV for rule IDs, early order, corrections, late results and rejection reasons.
3. Return to **Research → Market research**. Choose **Discover new hypotheses**, select the six-month development file and review the whole-file disclosure. Preview the next pair. Expect two of eight designs attempted, four prior grids including M9 and two new contrasts. The saved `next.json` contains the observed preview with this engine. Stop at preview to avoid new work.
4. For a separately intended launch, review the hypotheses, contrary mechanisms, full parameters and limits. Each approval permits one pair, six configurations and twelve executions. The service continues after the tab closes. Use **Stop session** to close admission. A dispatched design stays excluded even if the comparison is interrupted. Return via Job history.
5. Stop the temporary portal with Ctrl+C. Close this shell to remove its research-root setting. Existing sealed reports remain readable with new launches disabled.

The private `morning.png`, `morning.zip`, `capacity.json`, `reconciliation.json` and `next.json` are in the same local folder. Keep the full directory for access to child reports and trades. No private market file or account archive is in Git.

## What the generator did

The [generator](../../../../alphaquest/market_discovery.py) uses the registered VWAP and Overnight Bias ORB strategies. Four VWAP rules combine long or short touches with the ADX elevation gate off or at least 20. Four breakouts combine a 15- or 30-minute opening range with overnight location thresholds of 67/33 or 80/20 percent. Each has three neighboring target settings. The server freezes all 24 possible parameter vectors in code and binds the selected six to a preview. Neither arbitrary code nor client-supplied parameters are admitted.

The existing research catalogue supplies durable references. Discovery filters by development role, file digest, instrument, time zone and session coverage. It verifies matching parent and child seals, ledger and underlying trials before using them. The identity of a design uses its registered strategy and normalized axes. A new objective, different receipt floor or new request UUID cannot reset that history. New source bytes, an independent library or a change in the parameter schema can separate histories. External copies and economically equivalent rules cannot be inferred. The fixed M9 mode still allows explicit reruns.

Only a center's early base and stress trade counts and early stressed net guide the next choice. The portal also shows the early rejection reasons. Prior attempts remain excluded when the engine changes, but old numerical outcomes do not guide the choice. No account results, late ranks, validation or OOS outcomes enter the selection rule. A stale approval is refused. After four complete pairs the budget drops to zero and there is no launch button. An incomplete pair can exhaust one family first. The system does not fill that gap with a repeated rule.

## Historical results

The source is the [M9 development extract](../M9/README.md), 176,550 NQ bars over 129 observed sessions from January–June 2023. One NQ, $20 per point, $2.50 commission per side, one tick of slippage per fill and a second execution at two ticks. January–April determines order. May–June can only disqualify a choice. These are continuous historical replays on previously used data. No independent test or market edge is established.

| Early rank | Configuration | Early trades | Early stress USD | Late stress USD | Six-month base USD | Six-month stress USD |
|---:|---|---:|---:|---:|---:|---:|
| 1 | VWAP swing 5 | 45 | 3,605 | 3,670 | 7,725 | 7,275 |
| 2 | Breakout 2R | 24 | 2,750 | 2,535 | 5,680 | 5,285 |
| 3 | VWAP swing 7 | 45 | 2,565 | 2,445 | 5,470 | 5,010 |
| 4 | VWAP swing 3 | 45 | −930 | 3,755 | 3,275 | 2,825 |
| 5 | Breakout 3R | 24 | −1,685 | 3,070 | 1,795 | 1,385 |
| 6 | Breakout 4R | 24 | −1,685 | 3,335 | 2,055 | 1,650 |

R denotes the initial stop distance. For VWAP, the positive stressed center led to a filter contrast. Its lower neighbor lost $930 early and failed the $2,523.50 retention threshold. For the breakout, the center lost $1,685 early, so the next proposal changed the opening duration. The profitable 2R boundary could not replace the center. All six early adjusted sign diagnostics reached 1. The within-pair Holm value is multiplied by four and capped at one. Dependence, adaptive search and earlier research limit that diagnostic.

Each original saved schedule ran the M9 independent account checks at fixed 3 MNQ, 16 paths per phase, $0.50 per side, seed 42 and five-weekday blocks. Only Breakout 2R passed Evaluation once. The estimate of $49 × 16 + $129 = $913 is imprecise. The other five acquisition estimates were unresolved. All 96 Funded paths recorded zero paid or pending cash within the modeled 30 days, below a $2,000 minimum mean receipt. This small sample cannot establish a zero payout probability. The Apex 50K EOD model and two-day settlement delay are assumptions.

One of each center earned $9,520 with $10,270 daily realized drawdown and 40 losing days. Two VWAP contracts earned $15,450 with $15,690 drawdown and 25 losing days. Daily correlation was −0.0202 and exposure overlapped for 171 minutes. This is a fixed comparison of independent legs. It omits shared-account constraints and intraday drawdown.

## Synthetic control and verification

The sparse synthetic MNQ input has flat closes. Expect no trades, no phase work, an empty shortlist and a change to broader untried rules after restart. The first session used long touches without ADX and a 15-minute 67/33 breakout. The second used short touches without ADX and a 30-minute 67/33 breakout. The numeric trial outcomes stayed zero. The second parent references the first seal and both distinct rule identities.

| Session | Preview | Report | Verified child archives |
|---|---|---|---|
| First · 13.96 s | [Proposal](proposal-1.png) | [Screen](morning-1.png) · [ZIP](morning-1.zip) | [VWAP](vwap-1.zip) · [VWAP stress](vwap_stress-1.zip) · [Breakout](orb-1.zip) · [Breakout stress](orb_stress-1.zip) |
| Second · 13.77 s | [Memory and proposal](proposal-2.png) | [Screen](morning-2.png) · [ZIP](morning-2.zip) | [VWAP](vwap-2.zip) · [VWAP stress](vwap_stress-2.zip) · [Breakout](orb-2.zip) · [Breakout stress](orb_stress-2.zip) |

Run these commands in a fresh PowerShell window with the project test dependencies and Chrome. Use a short, unique test directory to avoid Windows path limits.

```powershell
$py = ".\.venv\Scripts\python.exe"
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:PYTHONUTF8 = "1"
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = "chrome"
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
$trial = [guid]::NewGuid().ToString("N").Substring(0,8)
& $py tests/review_market_results.py docs/autonomous_research/evidence/M10
& $py -m pytest -q --basetemp="build/d$trial" tests/test_market_discovery.py tests/test_market_research.py tests/test_market_discovery_browser.py tests/test_market_research_browser.py tests/test_overnight.py::test_restart tests/test_overnight.py::test_deadline
```

For the historical evidence on this VM, close the temporary portal first. The final command is optional and repeats the first historical comparison in a new copy. Use only a closed M9 root with the same authorized development history.

```powershell
& $py tests/review_market_results.py build/m10local
$env:M9_REOPEN = (Resolve-Path "build/m10local").Path
& $py -m pytest -q tests/review_market_browser.py
& $py tests/review_market_discovery.py build/m9local "build/ds$trial"
```

[The independent reader](../../../../tests/review_market_results.py) checked fills, both commissions, blocks, sign probabilities, order, exposure overlap, daily sums, phase seals, Evaluation passes and receipt events. It verifies exports without rerunning the simulations. The historical run had no nonzero settlements. Twenty-two distinct focused checks passed across the selected runs. One earlier M9 Chrome control encountered Windows access denied during a worker directory rename. Its report was partial. It passed on a separate rerun. The test client emitted a Starlette deprecation warning. All temporary servers stopped.

The historical session lasted 138.03 seconds with 116.17 worker CPU seconds, 888 reserved account units, zero uncertain executions, zero external spend and no deadline overrun. Sampling observed 138.39 seconds elapsed, 167.98 process-tree CPU seconds, peak RSS 552,140,800 bytes and 20,982,153 additional retained bytes. Sampling may miss peaks. All 272 evidence checksums and 100 ZIP archives verified.

Protocol c367c12 · implementation 37dd674 · portal 0a5674c · engine `ddf9f3cb201b3b01ec9f94298b4f00dc204cb22aa7fee1cae042026d45338a6d`. The engine includes local dependencies and source bytes. Keep older manifests unchanged. No signed-in calls, external discovery, recurring schedule, OOS or release. The separate M8 elapsed observation remains deferred.
