# D26 · Multi-year historical development

30 December 2026 · AAR-M16-001 · AT30 · [Protocol](../../milestones/D26_multi_year.md) · [Roadmap](../../07_implementation_roadmap.md)

## Use the portal

1. In your isolated research library, open **Datasets**. Use a development-only one-minute NQ or MNQ file. Check the source timezone, 0.25 tick, $20 NQ or $2 MNQ point value and the first and last Chicago session dates. The file must exclude all protected history even if you intend to select a shorter range. Check external reservations and copies before importing. A separate library cannot see every other library's history.
2. Open **Research → Market research → Autonomous program**. Choose the file under **History**. For example, select January 2022 through December 2023 and set **Train through** to December 2022. The preview should show discovery in 2022 and 12 monthly reviews in 2023. The suggested initial split uses the first two thirds of the available months, rounded down, with at least four training months and two later months.
3. Choose **Monthly allocation training**. Expanding uses January 2022 onward for every fit. Rolling keeps 12 months in this example. For December 2023 it uses December 2022 through November 2023. Neither mode retrains a strategy on the review month. The cutoff for strategy discovery stays fixed. The rolling setting changes the training observations used for allocation and preserves continuous strategy state.
4. Start with one offline round and observation off. **Preview market search** verifies coverage and shows actual sessions, bar count, time, storage, commissions and proposed designs. Review costs and the drawdown limit. One round authorizes 12 backtests. **Authorize 12 executions and start** starts the job. Keep the portal process and computer awake. More bars can require substantially more time. The clock is a limit and idle waiting is optional for ordinary rounds.
5. In **Job history → Research sessions** reopen the program. Inspect **Candidate review**, **Walk-forward allocation**, individual training ranges, excluded sessions, allocations and round reports. **Verify evidence and readiness** checks the linked evidence. Download **Program ZIP** for the recorded settings, evidence links and monthly results. Account receipts and monthly allocation P&L are different measurements.

## Window and interpretation

The server admits development-only files up to 4,000,000 bars and 384 MiB. Choose 6–120 consecutive Chicago session months and at least 60 sessions. Each selected month needs three observed dates in each half. A month at the edge of the file may be incomplete. Check actual dates in preview. The checks do not certify uninterrupted data. Older requests without both new dates retain the original six-month whole-file contract. Fixed comparison and discovery also accept the selected dates. Only the autonomous program fits monthly allocations.

The full file is validated and bound to the approval. Only selected bars enter strategy replay, with no preceding warm-up. Sessions start at 17:00 Chicago time on the previous civil day. The worker checks bar counts and first and last UTC observations against the saved inventory. Altering a window or training method requires a fresh preview. Prior attempts on the same source and selected sessions stay excluded. A different discovery cutoff cannot supply feedback. No cross-library or overlapping-window adjustment is claimed.

Each training month contributes four contiguous sign blocks for program rounds and two half-month blocks for fixed and discovery searches. The existing Holm correction and planned-pair multiplier remain. More blocks do not guarantee independent evidence. Account estimates use the selected development replay and cannot guide further designs. Monthly comparisons use prior training data, exclude the first observed session of the review month, and compare cash, single centers and eligible pairs. Each candidate must still have positive net at both costs in every review month. This is a stricter hurdle as the number of months rises. All results are exploratory. No independent OOS, shared-account feasibility, release or live approval follows.

## Larger inputs and compatibility

Above 300,000 rows or 64 MiB the grid uses the existing optimization preparation path. It validates the input, shares one prepared stream across the trials and can reuse verified replay data. The session still requests fresh backtests. This avoids charging a full private temporary bar stream to each trial's 128 MiB writer allowance. Preview includes estimated scratch space and the larger report budget. Available disk, deadline and worker guards still apply. The maximum file size controls admission. Completion time depends on the workload.

The old six-month reports keep their captured source, engine and verdict. The new Python source changes engine identity. Previously tried designs on matching data stay excluded. Changed engines cannot supply outcome feedback. A previously approved preview must be regenerated after upgrading.

## Reproduction on an isolated Mac

Use the repository's Python 3.12 environment and Chrome. The first command uses public synthetic fixtures. The second runs the larger synthetic case with real workers and no provider. Choose unused output paths. Both commands use independent temporary libraries.

```sh
unset ALPHAQUEST_CODEX_CLI ALPHAQUEST_QUALIFICATION_SEED_LIBRARY
export PYTHONPATH="$PWD:$PWD/build/aar-deps"
export ALPHAQUEST_TEST_BROWSER_CHANNEL=chrome ALPHAQUEST_PROP_WORKERS=1
.venv/bin/python -m pytest -q tests/test_multi_year_research.py tests/test_multi_year_research_browser.py
D26_DENSE=1 D26_EVIDENCE="$PWD/build/d26-new-review" .venv/bin/python -m pytest -q tests/test_multi_year_research_browser.py
```

## Approved Mac copy · preview only

The operator approved the saved NQ in-sample history from the June 1, 2017 session through November 29, 2023. The isolated library holds a separate development copy. All 1,680 session content hashes, UTC bounds and counts matched the saved inventory before and after import. The copy contains 2,281,650 bars. The first observation is May 31 at 22:01 UTC. The last is November 29 at 22:00 UTC. The evening that opens the November 30 session is outside the copy.

To reproduce the checked preview, choose the June 2017–November 29, 2023 IS file and set **Train through** to December 2020. This example overrides the suggested cutoff. Choose rolling, one offline round, observation off, 28,800 seconds, $2,000 minimum receipts and a $15,000 training drawdown cap. Preview should show 43 initial months and 35 monthly reviews from January 2021 to November 2023, 12 executions, 888 maximum account work units, two workers and 5,321 MiB reserved. The clock is a ceiling. Start requires a separate action. The ten-round catalogue option retains its own observation requirement.

Chrome checked the preview with starts blocked. No new historical job or schedule was created. The earlier four-round six-month run retained its original ZIP digest and passed the 48-execution readiness check after restart. The historical copy, screenshot and job archives stay private. No full historical timing or success estimate follows from the preview.

## Session replay and negative controls

The first dense synthetic tests failed at the saved-stop check. Both replay paths had produced the same 12 trade files. The account adapter interpreted Chicago session labels as source calendar dates, losing the first evening. The replay now restores the recorded convention, checks the complete selected interval and still requires exact trade equality. A focused replay matched all 511 momentum trades on the first affected schedule. Unknown conventions reject. Ordinary saved calendar dates keep their original meaning. Cached causal plans include the adapter identity.

The original test client also exhausted its 15-second read timeout during reconstruction. The dense journey allows a five-minute read while the coordinator holds the session lock. Large uncaptured-stop replays can delay status and stop responses. This client setting does not extend the research deadline.

The sparse no-signal control retains cash for all 12 reviews. A changed training cutoff invalidates approval. Attempted rules stay excluded on the same selected sessions and earlier outcomes from a different cutoff cannot guide the next design. A missing July, protected dates beyond the chosen subset, unsupported lengths and insufficient training or review months reject. In the independent three-year arithmetic case, changing the first review month leaves its own frozen plan unchanged and affects the following fit. The second expanding window contains 104 observations and the rolling window 96. Their respective training totals are 704 and 384.

## Synthetic comparison protocol

The dense fixture extends the earlier opposing-loss rehearsal. It covers December 2021 through January 2024. Select January 2022 through December 2023, train through December 2022, roll monthly, and set the drawdown cap to $1,500. The intended selection contains 352,056 of 382,220 rows. Its first bar at 05:01 UTC on January 3 belongs to the preceding civil evening in Chicago. Earlier bars must remain excluded. The end is December 29, 2023 at 22:00 UTC.

Before completing the corrected account runs, an independent calculation on the first trade exports selected three momentum contracts and one reclaim contract for all 12 months. The stressed training drawdown was $1,415. Expected later totals were $506,265 at base costs and $497,315 at higher costs. The fixture deliberately uses repetitive price jumps. These values test arithmetic only.

For the separate control, use a disposable checkout with the same code, replacing the return of `market_plan.shared_replay` with `False` and expecting zero preparation bytes in the dense browser test. Keep the same fixture, parameters and costs. Run the dense test in a second temporary library. Compare trade CSV digests by batch and trial, all monthly plans and outcomes, and the independently checked account summaries. Engine identities differ by design. Never disable preparation on the private history.

## AT30 results · 30 December 2026

The [preview](preview.png) and [settings](preview.json) led to synthetic session `cba267da7d074c3f80ee8a4ea8068a55`. The [reopened report](report.png), [program ZIP](morning.zip) and [readiness check](readiness.json) show 516 selected sessions, four grids, 12 verified executions and 12 phase reports. The program reserved 888 account work units. It recorded 655.93 elapsed seconds, 638.42 child CPU seconds, zero overrun, zero uncertain executions, zero external calls and $0 external cost. Observation was off. The separate release notice retains the original endurance criteria. D25 waived further idle tests. Release remains pending.

The [independent calculation](reconciliation.json) matched the expected 3 to 1 allocation, $1,415 stressed training drawdown in every month and both expected later totals. Each momentum setting had 511 trades. Each reclaim setting had 515. The $1,500 synthetic cap applies only to training. These are separate strategy legs with fixed quantities, without a shared-account feasibility claim.

| Synthetic setting, each of three values | Evaluation passes | Modeled acquisition cost | Funded cash received across 16 paths | Pending across 16 paths | Mean receipt |
|---|---:|---:|---:|---:|---:|
| Momentum | 16/16 | $178.00 | $13,500 | $4,500 | $843.75 |
| Reclaim | 3/16 | $390.33 | $0 | $3,000 | $0 |

The independent reader counts passes and applies $49 × 16 divided by passes plus $129. It sums receipts before the horizon separately from later entitlements. Neither mean reached $2,000, leaving the shortlist empty despite positive allocation results. The numbers describe only this synthetic simulation.

### Verify the downloads

The [export bundle](exports.zip) contains the program ZIP, linked session and phase ZIPs, and 12 trade CSV files from the synthetic product run. Verify the [checksums](SHA256SUMS.txt) from the repository root. Extract to a fresh directory and recompute the [saved arithmetic](reconciliation.json) without application imports.

```sh
(cd docs/autonomous_research/evidence/D26 && shasum -a 256 -c SHA256SUMS.txt)
output=$(mktemp -d)
.venv/bin/python -m zipfile -e docs/autonomous_research/evidence/D26/exports.zip "$output"
.venv/bin/python tests/review_program_results.py "$output"
```

### Focused checks

The final focused set covered 53 cases. The 51 research and saved-trade checks passed. Both percentage-risk browser cases originally attempted an obsolete navigation label. They passed after using **Prop Desk → Advanced single-strategy analysis**. The real portal route, admission checks and account rules were unchanged. The environment issued a Starlette test client deprecation warning.

```sh
.venv/bin/python -m pytest -q tests/test_saved_trade_simulation.py \
  tests/test_percentage_prop_browser.py::test_saved_trade_percentage_product_journey \
  tests/test_market_research.py tests/test_market_discovery.py tests/test_research_program.py \
  tests/test_multi_year_research.py tests/test_multi_year_research_browser.py \
  tests/test_research_program_browser.py tests/test_market_research_browser.py \
  tests/test_endurance.py::test_full_catalogue
```

Both additional dense browser journeys passed. The [comparison](comparison.json) records the two engine identities, session IDs, trade hashes and worker byte counts. All 12 trade CSVs matched byte for byte. Both independent summaries and all 12 monthly plans, individual measurements and outcomes matched. Maximum output charged to one trial fell from 91,790,833 to 1,495,556 bytes. Total writes charged across workers fell from 668,779,821 to 13,469,613 bytes. These counters exclude shared preparation, cache storage and other portal activity. They do not measure total disk use. Synthetic tests cover the previous row limit, with admission checks at the new upper limits. A full four-million-bar replay remains untested.

All temporary browser servers exited. The isolated Mac portal remains available for manual research. To take it offline after work finishes, use the local stop command. Preserve its library and archives. Reopen saved results with launches disabled for read-only review. Earlier previews need a fresh preview on the new engine.
