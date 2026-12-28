# M2.1 review · Two real Codex requests

**27 December 2026, Chicago · M2.1-005 and AAR-M2-006 passed for the synthetic pilot**

[Preview](preview.png) · [Codex report](codex.png) · [Scripted control](scripted.png) · [Two requests and validated answers](exchanges.json) · [Side-by-side trace](trace.json) · [Checksums](SHA256SUMS.txt)

The signed-in Codex session completed four verified development backtests in **13.70 seconds**. The scripted control took 3.15 seconds. Both ran with their browser tabs closed. AlphaQuest accepted both Codex proposals on the first attempt and stopped at the four-execution limit. The second decision differed from the script.

## What Codex decided

1. **Run the prescribed baseline.** The fixed instructions specified G2 if available. AlphaQuest tested entries after two consecutive green bars with two holding periods. A two-minute hold lost USD 30 and a three-minute hold gained USD 120.
2. **Test sensitivity.** Codex received both observations, including the loss. Its remaining menu offered three consecutive green bars (G3) and two VWAP variants (V1 and V2), plus the option to stop. It cited D1 and D2 and requested G3. AlphaQuest kept the same holding periods and changed the entry requirement to three consecutive green bars.
3. **Stop at the cap.** Both G3 results reversed sign relative to their G2 counterparts. The three-minute hold fell from +120 to −20 USD. This small fixture illustrates sensitivity to one rule change. The script chose V1 and neither setting traded. Zero trades offer no comparison of profitability.

| Session | Claim | Entry rule | Setting | Trades | Net USD | Trade file |
|---|---|---|---|---:|---:|---|
| Both | D1 | Two green bars | Hold 2 min | 30 | −30 | [CSV](trades/D1.csv) |
| Both | D2 | Two green bars | Hold 3 min | 24 | +120 | [CSV](trades/D2.csv) |
| Codex | D3 | Three green bars | Hold 2 min | 24 | +72 | [CSV](trades/D3.csv) |
| Codex | D4 | Three green bars | Hold 3 min | 20 | −20 | [CSV](trades/D4.csv) |
| Scripted | D3 | VWAP retest 1 | Swing length 4 | 0 | 0 | [Report ZIP](scripted.zip) |
| Scripted | D4 | VWAP retest 1 | Swing length 5 | 0 | 0 | [Report ZIP](scripted.zip) |

The shared baseline files were byte-identical. Each row is a separate experiment on the same 120 synthetic bars. Do not add the results together. The trial cap was four **per session**. The offline control made zero model requests. The model had one discretionary follow-up and no third turn to interpret G3. This demonstration establishes that a real model can direct a bounded follow-up. It offers no estimate of planner quality, trading edge or unattended overnight reliability.

![Actual Codex research report after offline replay](codex.png)

## Reconstruct the run without another request

* [Codex download](codex.zip) · session `647809344d374796b2d685b85b510a7a` · 20:22:09.653–20:22:23.354 CST
* [Scripted download](scripted.zip) · session `65a36a9839a049e6ba49c8e92e786ca4` · 20:22:03.238–20:22:06.383 CST

Unzip either download. Look in `report.json` under `session.exchanges` for each context and proposal. Follow the two sequences of reservation, validation, grid binding, dispatch and observation in `ledger`. Use `trials.csv` to look up each individual backtest and its parameters. IDs refer to the temporary catalogue. The [exchange export](exchanges.json) reconstructs the exact application request content from the stored context and pinned templates, with each request digest checked against the original report. It includes validated proposals and usage. It excludes transport IDs, account information and raw CLI messages.

| Codex turn | Input tokens | Output tokens | Total |
|---|---:|---:|---:|
| G2 baseline | 568 | 76 | 644 |
| G3 follow-up | 614 | 83 | 697 |
| Total | 1,182 | 159 | 1,341 |

Codex CLI `0.180.0-alpha.5.1` used ChatGPT authentication and `gpt-6.3-astra` with a fresh isolated thread per turn. The host supports at most four proposals. This session restricted that to **two** with zero repairs. The controller checked ordinary usage before both turns. Both returned usage, with no quota pause, retries, fallback or uncertain turns. External API spend recorded by AlphaQuest was USD 0.00. ChatGPT allowance applies. The reports cannot establish account-level credit deductions.

## Workflow and independent verification

* Code `775a4f4`, [signed-in browser check](../../../../../tests/review_codex_browser.py), [workflow](../../../../../tests/test_session_planner_browser.py), [authorization D15](../../../09_decision_log.md). One explicit Chrome test passed in 25.10 seconds with one existing Starlette TestClient deprecation warning. The temporary server shut down.
* Imported the [180-bar public MNQ fixture](../../M1/SYNTHETIC-MNQ.csv) through the dataset API. In Research the browser approved both strategies, January 5–6 for development, January 7 held out, one worker, 180 seconds including a 15-second reporting reserve, 1,024 MiB worker memory and 64 MiB artifact storage. Initial capital was USD 50,000, with one contract, zero slippage and USD 0.50 commission per side.
* Closed each tab immediately after launch and confirmed both sessions were running. Reopened each through Job history. Replayed both decisions per session with zero provider calls, verified each claim link, opened D3's backtest at phone width and downloaded both ZIPs. Both sessions finished with four verified trials, no uncertain trials and no overrun.
* Verified ZIP, report and trial CSV hashes. Replayed both exported reports offline. All four Codex trade files matched [M1 reference hashes](../../../../../tests/test_research_sessions.py) for the corresponding configurations. Recomputed each of the 98 trade rows from fill prices using USD 2 per point less USD 1 round-trip commission and reconciled each experiment separately.
* No holdout evaluation, prop simulation, trading, scheduling or M3 work. D15 covered this single comparison. [Setup and operating limits](../README.md) remain available for review. A future model run could choose differently.
