# D27 · Compose new rules in autonomous research

30 December 2026 · AAR-M17-001 · AT31 · [Protocol](../../milestones/D27_composition.md) · [Priorities](../../07_implementation_roadmap.md)

## Run it in the portal

1. In the enabled isolated library, open **Research → Market research → Autonomous program**. Choose a development-only NQ or MNQ minute file. The entire file must exclude protected history. The [multi-year guide](../D26/README.md) explains eligible dates and the two training modes.
2. Set **Strategy discovery** to **Compose new rules · offline**. Choose one to four rounds. Two rounds let you see the response to the first results. Each round tests two rules at three holding periods, with two cost assumptions, for 12 executions. Observe portal can stay off. The time limit is a maximum.
3. Confirm that the entire file is appropriate for development. Select **Preview market search**. Read the two triggers, counterexamples, training cutoff, remaining work, costs, drawdown limit and generation policy. Only the first pair is known in advance. Changing the settings requires another preview.
4. For an approved two-round job, choose **Authorize 24 executions and start**. Closing the browser leaves the job running while the Mac and portal stay awake. From **Job history → Research sessions**, open the program, check the candidate findings and monthly allocations, then inspect **Round evidence**. Follow **Earlier round** to the prior training evidence or open an individual grid and its backtests. Verify the evidence and download **Program ZIP**.
5. Preview again to see the next untried pair. A preview does not start work. The existing twenty-design catalogue remains selectable and retains its original limits. There is no new signed-in or external search permission.

## What changes between rounds

The local planner constructs one breakout rule and one failed-breakout rule per round. A setup spans one to five consecutive completed minutes before the trigger. Each minute has one condition. A green or red candle requires a strict close above or below its open. Volume or high-minus-low range must strictly increase or decrease versus the preceding minute. Equality fails. Conditions are ordered. Reversing them can change entries.

For a breakout, the trigger close must exceed the prior high for a long or fall below the prior low for a short. For a reversal, price must first breach the opposite extreme within the trigger bar and close strictly inside the prior range. The range covers 6, 12 or 24 prior completed minutes, including the setup and excluding the trigger. The planner generates combinations on demand. The bounded language permits 9,330 setup sequences and 111,960 combinations of setup, direction, range and trigger. These are possible definitions. They can produce identical trades and carry no claim of independent evidence.

Only verified early results for the five-minute center guide generation. With fewer than 20 trades at either cost, simplify. Otherwise positive stressed net suggests appending a confirmation, prioritizing less-used conditions. A loss or break-even suggests switching sides. If proposed changes have already been attempted, consider unseen combinations in order of setup length. The engine and discovery cutoff must match for feedback. Prior normalized grids stay excluded on the same source and selected sessions. Later reviews, allocations and phase outcomes never select a successor. The existing cumulative multiple-testing adjustment counts prior attempts. Cross-window and cross-library equivalence remain [future work](../../07_implementation_roadmap.md).

The server checks typed parameters, the calendar range, source identity, costs and the normalized three-member grid. It rebuilds proposals from sealed history before dispatch. The worker runs the development strategy through the ordinary execution engine. Parameters and rule identities are data. Arbitrary expressions, script text, user-supplied internal round choices and generated launches via the manual strategy registry are unavailable.

## Timing and boundaries

The strategy uses Chicago close labels from 08:31 through 11:00. It requires a contiguous prior range within the same morning. A missing minute resets a flat setup. Submit once per scheduled day for the following minute's open, with an immediate protective stop one tick beyond the trigger low for a long or high for a short. A missing next minute or an open at or through the stop cancels the entry and consumes the opportunity. No higher or lower price from the fill bar determines admission.

Close at 3, 5 or 7 minutes from the signal unless stopped earlier. The order must allow the whole horizon before or at the calendar cutoff. Missing held minutes or an open position at end of data reject the replay. The price path is modeled from OHLC. Independent fixed-size estimates use the saved schedule. This strategy has no native account controller, percentage-risk admission, campaign qualification, separate holdout assessment or trading approval.

The new strategy implementation and registry change source identities. Retain old reports and require new previews. Incompatible frozen calculations continue to fail closed. The saved-strategy reader exposes fixed-path evidence only. Data coverage checks cannot certify complete market history. A different setup can still be economically redundant.

## Synthetic results and independent checks

[Preview](preview.png) · [Settings and initial rules](preview.json) · [Reopened program](report.png) · [Program ZIP](morning.zip) · [Readiness](readiness.json) · [Arithmetic](reconciliation.json) · [Next proposal](next.json)

Session `7a95aa9fb33d4862a7ced5083ce98ab1` used the [synthetic MNQ tape](SYNTHETIC.csv) in an isolated library. Select America/Chicago, 0.25 tick, $2 point value, January through June 2023, train through April, rolling, two offline rounds, $15,000 training drawdown cap, $2,000 minimum receipts, 3,600-second limit and observation off. Keep the name prefixed with SYNTHETIC. No provider or data download is required.

The generator in `tests/test_sequence_discovery_browser.py` supplies two six-point moves per trading day. A green bar precedes both. Only even dates show increasing volume on the last setup minute. The artificial tape includes an April 7 morning after the calendar's 08:15 early close. The first verification expected a trade on every dated session. Inspecting the exports found the earlier close. The final check requires exclusion of that day and verifies the exact remaining dates in every trade file.

| Observed outcome per configuration | Round 1 | Round 2 |
|---|---:|---:|
| Setup | Green candle | Green candle then higher volume |
| Training trades | 83 | 41 |
| Training net under stress | $747 | $369 |
| Trades across all six months | 128 | 63 |
| Base net | $1,280 | $630 |
| Stressed net | $1,152 | $567 |

Both rounds compare a long breakout with a short rejection over the prior six minutes. Each rule tests all three time exits. One MNQ gains $12 before costs on the constructed moves. Two $0.50 commissions and a tick on each fill leave $10. Two ticks per fill leave $9. Both training centers were positive, so the second round appended rising volume. The next preview proposed a third condition, a narrowing range. That pair was never launched.

The rolling allocation selects one first-round breakout and three first-round rejection contracts in both reviews. Excluding each month's first observed session leaves 22 May and 21 June dates. Four contracts × 43 days gives $1,720 base and $1,548 stressed. The [export check](reconciliation.json) separately reproduces the account estimates. Each configuration recorded zero Evaluation passes in 16 paths and zero Funded receipts in 16 paths. The shortlist was empty. Synthetic cash flows demonstrate mechanics only.

The [readiness record](readiness.json) reconciles eight grids, 24 fresh executions, 24 phase reports, 1,776 reserved account work units, no uncertain executions, no overrun and zero model requests. The run took 40.97 seconds and recorded 11.38 child CPU seconds. The test closed the browser after launch and reopened the program with launches disabled. The separate release decision remains pending. D25 waived additional idle endurance tests.

## Reproduction

Use a disposable library with the project's Python 3.12 environment, Playwright and Chrome. The focused cases include order timing, a stop on the entry bar, strict boundaries, missing minutes, opposite directions, manual admission refusal, stale approval, untrusted fields and an exhausted legacy catalogue. The generator test exercises 60 unique normalized grids. Only the two-round browser case executes the synthetic program described above.

```sh
unset ALPHAQUEST_CODEX_CLI ALPHAQUEST_QUALIFICATION_SEED_LIBRARY ALPHAQUEST_DATA_DIR ALPHAQUEST_RESEARCH_SESSION_ROOT
export PYTHONPATH="$PWD:$PWD/build/aar-deps"
export ALPHAQUEST_TEST_BROWSER_CHANNEL=chrome ALPHAQUEST_PROP_WORKERS=1
.venv/bin/python -m pytest -q tests/test_sequence_discovery_browser.py tests/test_sequence_discovery.py tests/test_strategy_sizing_contract.py
.venv/bin/python -m pytest -q tests/test_research_program.py tests/test_market_discovery.py tests/test_multi_year_research.py tests/test_endurance.py::test_full_catalogue tests/test_research_program_browser.py tests/test_market_research.py::test_mandate tests/test_market_research.py::test_reservation_after_preview
```

To check the preserved evidence without starting servers, verify the [checksums](SHA256SUMS.txt), unpack the [synthetic exports](exports.zip) to an empty directory and compare the result with [reconciliation.json](reconciliation.json). The archive includes 24 trade CSVs, program and round evidence, grid ZIPs and the 24 phase ZIPs.

```sh
(cd docs/autonomous_research/evidence/D27 && shasum -a 256 -c SHA256SUMS.txt)
output=$(mktemp -d)
.venv/bin/python -m zipfile -e docs/autonomous_research/evidence/D27/exports.zip "$output"
.venv/bin/python tests/review_program_results.py "$output"
```

## Mac availability

The isolated Mac portal accepted a two-round preview with the approved June 2017–November 29, 2023 development file, December 2020 training cutoff, 35 rolling reviews and 28,800-second ceiling. The browser blocked start requests. The earlier 48-execution ZIP still matched its original digest. No historical launch or recurrence was added. This test establishes preview compatibility only. Private prices and results remain outside the repository. The isolated portal can be stopped with its existing stop command after work finishes.

The two focused commands passed 29 and 28 cases respectively. The environment emitted one Starlette test-client deprecation warning per invocation. A separate disabled Chrome readback followed the second-round parent link, opened the breakout grid and inspected saved backtest `b6ca8d7061324f2db5f3175e8fa93654`. All temporary test servers exited.
