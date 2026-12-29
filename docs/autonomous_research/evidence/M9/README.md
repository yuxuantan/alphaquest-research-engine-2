# M9 · Market research

29 December 2026 · D22 · AAR-M9-001–005 · [Protocol](../../milestones/M9_market_research.md) · [AT19–21](../../08_acceptance_criteria.md)

**No configuration cleared every check.** The strongest result depended on the VWAP swing length. None of the six configurations produced a Funded receipt in the modeled month. These are retrospective development observations. No candidate advanced to OOS, paper review or deployment.

## Open the historical run on this VM

The private rehearsal lives in `build/m9local`. Open `morning.png` for the overview or `morning.zip` for the decision CSV, frozen assumptions, report and ledger. Keep that directory together for the detailed reports. It is excluded from Git. To open it interactively in a fresh PowerShell window from the repository root, use

```powershell
$py = ".\.venv\Scripts\python.exe"
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:PYTHONUTF8 = "1"
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
$env:ALPHAQUEST_RESEARCH_SESSION_ROOT = (Resolve-Path "build/m9local").Path
& $py -c "import os,uvicorn,pathlib; from alphaquest.app import create_app; uvicorn.run(create_app(pathlib.Path(os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT'])/'datasets.sqlite3'),host='127.0.0.1',port=8799)"
```

1. Open [Research](http://127.0.0.1:8799/#research) and select **Local family comparison** with status **market research · complete**. Job history also links to the session.
2. Follow **VWAP swing 5** to the development backtest. Check the trades and commissions. The report says **Exploratory development only** and offers no OOS launch.
3. Return to the parent and expand **Backtest grids and independent account evidence**. Inspect the stress grid, Economics JSON and both phase archives for that configuration. Expect zero Evaluation passes and zero receipts. The full report records source hashes, per-session cash and phase proof hashes.
4. Stop this temporary portal with Ctrl+C and close the shell. Running the same app without the research-root variable disables launches. The archived session remains readable.

## AT19 and AT20 · Local NQ observations

The private source was checked against saved 2021–24 development declarations and the local reservation catalogue. A read-only extraction verified the original file digest and retained only the first six Chicago session months of 2023. The New York timestamps were filtered from January 1 at 18:00 inclusive to June 30 at 18:00 exclusive. Only that extract entered the isolated portal. Both declared splits placed 2025 in OOS. No OOS prices contributed to this comparison. External access is unknown. Copies outside this root require operator verification. No untouched interval is claimed.

There were 176,550 bars over 129 observed sessions. The normal API and workers ran four three-member grids. Each backtest used one NQ with a $20 multiplier, $2.50 commission per side, $50,000 initial capital and one tick of slippage per fill. Stress reran the strategies with two ticks. Net amounts below are USD. January–April sets rank. May–June can disqualify a center. No replacement is selected. Each replay spans all six months with continuous state. Only the ranking calculation excludes late results.

| Rank | Configuration | Early trades | Early base | Early stress | Late base | Late stress | Evaluation passes out of 16 |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | VWAP swing 5 | 42 | 5,490 | 5,210 | 3,955 | 3,835 | 0 |
| 2 | VWAP swing 7 | 42 | 3,475 | 3,190 | 3,250 | 3,125 | 0 |
| 3 | VWAP swing 3 | 42 | 1,310 | 1,030 | 4,105 | 3,985 | 0 |
| 4 | Momentum 100 | 11 | −1,725 | −1,805 | 7,490 | 7,415 | 1 |
| 5 | Momentum 120 | 5 | −4,755 | −4,785 | 4,990 | 4,955 | 0 |
| 6 | Momentum 80 | 26 | −11,665 | −11,855 | 7,365 | 7,235 | 1 |

VWAP 5 earned $9,445 at base cost and $9,045 under stress. Its neighbors needed $3,647 each in early stress, or 70% of $5,210. Both missed. Five of eight stressed early half-months were positive. Under the illustrative independent sign model the one-sided tail is 93/256. All six Holm-adjusted values equal 1. Serial dependence, previous use, a short sample and choices outside this six-test family limit this diagnostic. Momentum 100 had too few trades and lost money early. Its late improvement cannot promote it.

**Economics.** All six original schedules went through independent Apex 50K EOD Evaluation and Funded estimates with 3 MNQ, $0.50 commission per MNQ side and account-limit skips. The seed was 42, with five-weekday blocks and 16 paths per phase. The illustrative start was January 5, 2026 with a 30-calendar-day Funded horizon and a two-day settlement delay. The simulated calendar does not use 2026 prices. Four acquisition estimates remained unresolved. Each one-pass estimate is $49 × 16 + $129 = $913 under the repeated-attempt law. With one success that estimate is highly uncertain. All 96 Funded paths recorded zero paid and pending cash against a $2,000 minimum mean receipt. Sixteen paths per setting cannot establish that the true payout probability is zero. These results condition on saved opportunities and modeled rules.

**Diversification.** Comparing two VWAP 5 contracts with one VWAP 5 and one Momentum 100 on the same observed session dates gave

| Fixed allocation | Net USD | Realized daily drawdown USD | Worst day USD | Losing days |
|---|---:|---:|---:|---:|
| Two VWAP | 18,890 | 7,590 | −3,000 | 20 |
| One of each | 15,210 | 4,470 | −1,510 | 30 |

The pair gave up $3,680 net and reduced drawdown by $3,120. Daily realized correlation was −0.0164, including zero days. Positions overlapped for 156 minutes. P&L is booked to the exit session. These independent legs omit shared-account constraints, intraday drawdown and competition for entries. A shared provider portfolio requires the qualified workflow.

## AT21 · Repeat the workflow

For a new search use an enabled, isolated portal root with a short path. Import a whole development-only NQ or MNQ one-minute CSV through Datasets. Use its actual source time zone, 0.25 tick and $20 or $2 multiplier respectively. The file must fit 64 MiB and 300,000 rows and cover six consecutive Chicago session months, at least 60 sessions and at least three days per half month. Check timestamps and missing periods yourself. Irregular spacing preserves gaps and cannot certify one-minute continuity or complete exchange coverage.

Open **Research → Market research**, choose the file and first session month, set the minimum mean receipts and time limit, confirm development use and preview. Inspect the strategy parameters, costs, storage and work ceiling. Approve the 12 executions. Closing the browser leaves the service running. Stop closes further admission. Return through Job history. New request IDs authorize new work. Historical freezes, campaign decisions and existing strategy logic are unchanged.

The shareable control uses sparse synthetic MNQ bars with identical closes. Expect no trades, no phase jobs, undefined daily correlation and an empty shortlist. [Preview](preview.png) · [Morning screen](morning.png) · [Parent ZIP](morning.zip) · [VWAP](vwap.zip) · [VWAP stress](vwap_stress.zip) · [Momentum](momentum.zip) · [Momentum stress](momentum_stress.zip) · [Capacity](capacity.json) · [Checksums](SHA256SUMS.txt)

Use Python 3.12, the project environment, test dependencies and installed Chrome. From the repository root in a fresh PowerShell window run

```powershell
$py = ".\.venv\Scripts\python.exe"
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:PYTHONUTF8 = "1"
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = "chrome"
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
& $py tests/review_market_results.py docs/autonomous_research/evidence/M9
$trial = [guid]::NewGuid().ToString("N").Substring(0,8)
& $py -m pytest -q --basetemp="build/m$trial" tests/test_market_research.py tests/test_overnight.py tests/test_economic_research.py tests/test_market_research_browser.py tests/test_overnight_browser.py::test_short_controls
```

For the local private run only, stop the temporary portal before the browser readback. The final command is optional and creates a fresh isolated comparison with the same previously used NQ extract.

```powershell
& $py tests/review_market_results.py build/m9local
$env:M9_REOPEN = (Resolve-Path "build/m9local").Path
& $py -m pytest -q tests/review_market_browser.py
& $py tests/review_market.py build/m9-development.csv "build/run$trial"
```

[The independent reader](../../../../tests/review_market_results.py) verifies grid and phase seals, recomputes trade net from fills and both commissions, checks session blocks and ordering, enumerates the 256 sign patterns, compares all pairs of position intervals and sums receipt events by cutoff. It checks the saved paths without simulating new ones. The historical run had no nonzero payout events to test settlement timing. See [M7](../M7/README.md) for separate cash controls.

## Verification and limits

All 19 selected checks passed together in 125.23 seconds, including the local browser readback. The test client emitted a Starlette deprecation warning. The combined evidence review verified 258 checksum entries and 90 ZIP archives, including the eight new files and five new ZIPs.

Protocol 03b33a9 preceded the results. Implementation ac2d742 and portal 61e1f2b. The two runs share engine identity `e3062b128b338a5720cb3a0aecdfe9be2a3f9e0db93b42145e127758098992bd`. Environment and source changes can invalidate reuse. Preserve older reports and their original identities.

The historical session used 193.26 seconds, 187.625 recorded worker CPU seconds and 888 reserved account work units. The sampled session measured 193.52 seconds wall time, 246.72 process-tree CPU seconds, 577,708,032 bytes peak sampled RSS and a 19,496,757-byte retained increase. The synthetic control took 17.01 seconds and reserved zero account units. Both recorded zero uncertain trials, overruns, provider calls and external spend. Sampling can miss short peaks.

An initially long Windows test directory prevented a worker from writing its entry-protection report. The parent correctly returned partial evidence. A shorter path let the restart test preserve the first grid and complete exactly 12 executions. A separate Stop race exposed a stale revision. The UI now refreshes the same session and retries only revision conflicts within the same generation. Chrome verified a forced conflict, cancellation, parent and child navigation and real report downloads. The disabled portal returned identical archive bytes. No temporary server or recurring job was left running. M8 still needs separate authority for its three elapsed observation windows.
