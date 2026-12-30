# D34 · Priority 5.9 combined training and early suspension

31 December 2026 · AAR-M21-009 · AT44 · [Design locked in ac6aa71](../../milestones/D34_suspension.md) · [Preview](study-preview.png) · [Results](suspension-report.png) · [Trade detail](suspension-alert.png) · [Sealed report](suspension.zip) · [Checksums](SHA256SUMS.txt)

**RESEARCH FURTHER. Fifteen of nineteen checks passed.** Longer training and conditional opening rules together improved detection on these generated markets. The suspension rule reduced losses in all four expiry cases. It also interrupted moderate persistent signals too often and missed both mid-month trade reduction targets. Keep these experiments separate from the historical selector and continue to defer priority 6.

## Combined search results

Numbers are clean detections in 99 paths per direction, long / short. The labels give expected ticks after stressed costs.

| Signal | Current | Longer | Opening rules | Combined | With suspension |
|---|---:|---:|---:|---:|---:|
| +1 tick | 0 / 0 | 0 / 0 | 0 / 1 | 0 / 0 | 0 / 0 |
| +4 ticks | 69 / 75 | 97 / 98 | 69 / 75 | 97 / 98 | 96 / 98 |
| +10 ticks | 99 / 99 | 99 / 99 | 99 / 99 | 99 / 99 | 99 / 99 |
| Wide long or narrow short | 0 / 0 | 0 / 0 | 46 / 55 | 94 / 95 | 94 / 95 |

All five approaches held cash on every noise path. The individual 95% upper bound for trading on noise was 3.7%, within the 5% limit. For both combined approaches, the lower bounds on conditional detection were 88.7% long and 90.1% short, above the 50% target. The lower bounds for +4 and +10 were at least 91.5% against an 80% target. Weak results are descriptive.

## Suspension results

Each row compares suspension against the same combined choices without pausing. Trade counts cover all 99 paths. Dollar changes are per path.

| Signal expiry | Post-expiry trades | Reduction | Post-expiry net saved | Full net change |
|---|---:|---:|---:|---:|
| Long · Feb 1 | 2,209 → 1,292 | 41.5% | $243.08 | +$243.08 |
| Short · Mar 1 | 2,340 → 1,194 | 49.0% | $288.18 | +$288.18 |
| Wide long · Feb 15 | 1,006 → 876 | 12.9% | $30.40 | +$30.40 |
| Narrow short · Mar 15 | 955 → 845 | 11.5% | $37.47 | +$36.82 |

* **Two expiry checks missed.** Both conditional cases fell short of the required 20% reduction. All four retained at least 99.7% of earlier captures and improved post-expiry and full-period net in aggregate. Some paths still worsened, including 15 of the 99 wide long paths. The comparison mixes expiry timing and trade frequency. It cannot isolate which caused the smaller reduction.
* **Two retention checks missed.** With +4 ticks still present, 41 long and 45 short paths lost at least one scheduled entry to a premature pause. Long retained 6,900 of 7,276 captures (94.83%) and 95.20% of net. Short retained 6,873 of 7,315 captures (93.96%) and 93.70% of net. Both measures required 95%. Each direction lost one clean detection. Short also gained one. The unchanged short detection total hides these differences.
* **No broad suspension approval.** The strongest persistent cases never triggered a pause. Each persistent conditional case saw one premature pause and kept more than 99% of captures and net. These outcomes depend on the specified two-point shocks.

One study ran in 393.30 seconds. Of 2,445,300 reserved logical evaluations the coordinator verified 2,418,464 and released 26,836 for unused monthly tests. Zero uncertain. The offline reader reconciled all 214,583 fills, alert windows, skipped outcomes and nineteen checks. A browser reopened the complete report with research disabled and verified the original ZIP. The alert screenshot shows the six completed trades and the first two skipped entries. Scroll the expanded table in the portal or inspect the paired schedules in the ZIP for the remaining entries.

**Next proposal.** Keep combined discovery and suspension as separate decisions. Challenge the combined search on a new bank with varied triggers, opening bands and volatility. For suspension, cross both expiry dates with both trade frequencies so the factors can be distinguished. Compare a recovery rule against the fixed monthly pause under predeclared limits for premature stops. Preserve this study as regression evidence.

## Experiment

Each of 99 new seeds produces 13 synthetic markets. Five approaches see the identical daily opening and shock schedule within each market. The original ten proposals are compared with fourteen including the four directional opening rules from [D33](../D33/README.md). The new rules check coverage and losses on both sides of the median width inside each declared band.

| Approach | Training months | Proposals per fit | Early suspension |
|---|---:|---:|---|
| Current | 11 | 10 | Off |
| Longer | 23 | 10 | Off |
| Opening rules | 11 | 14 | Off |
| Combined | 23 | 14 | Off |
| With suspension | 23 | 14 | On |

Each proposal has three holding periods. All approaches retain the 2,160-test reference adjustment, one validation month, first-session embargo in validation and test, and four monthly decisions from January to April 2023 plus a final refit. The prices are generated on a 599-session Chicago calendar. The impulse is visible at 08:37, the next open is at 08:38 and the fair ±12 tick shock and any drift arrive at 08:39. The opening band uses only the six completed bars before the impulse. Stressed round-trip costs consume five ticks.

**Monitor.** At each monthly fit the monitor starts empty. It keeps the triggering trade and pauses later entries for the rest of the month if the latest six completed stressed trades sum to −36 ticks or less. This is −$180 for the one simulated contract. Idle days do not enter the window. The next fit may choose cash, the same rule or a different rule. There is no replacement inside a paused month. The rule never sees skipped outcomes or planted dates.

The six-trade window responds to clustered losses while leaving several possible entries in a typical test month. It needs six actual trades even if a conditional rule trades infrequently. The threshold corresponds to a mean loss of six ticks per trade over the window. It is an engineering choice, with no calibration to historical prices. In these generated markets a correct persistent +10 trade can lose at most two ticks. Six such trades can never trigger the stop. A correct +4 trade can lose eight ticks and a string of six losses can trigger it while the drift is still positive.

Both combined approaches have identical monthly choices and freeze hashes. Native execution is session-flat. The suspended path uses the prefix through the triggering trade. The ordinary unpaused path retains the full schedule, so the skipped entries remain available for comparison. This construction depends on independent daily executions and a new selection each month. A strategy carrying positions or trading state across sessions would require a different replay.

**Measurements.** A clean detection captures the planted side at 08:38, earns positive aggregate stressed net on captures and over the whole test, and avoids mistimed and inactive entries before expiry. The noise check counts any trade. Holding cash has no trades, detections or net. A premature pause suppresses an entry before the signal expires. An alert at the last opportunity has no effect on trades. Aggregate retention divides suspended totals by combined totals. Post-expiry savings and full-window changes are reported as mean differences across all 99 paired paths, including cash. Positive changes favor suspension.

## Inspect the results

1. Read the [saved preview](suspension-preview.json) and [readiness seal](suspension-checks.json). The ZIP contains `report.json` and `trials.csv`. Use case, seed and arm to match a CSV row to `session.records.assessment.calibration`. The full comparison is under `session.records.assessment.review`. CSV `net_usd` is in dollars. Other monetary outcomes use cents.
2. In the portal, open **Research → Market research → Early suspension**. The rehearsal uses a separate seed and needs no dataset. Expect 13 generated markets, 65 comparisons and a maximum of 24,700 evaluations. After starting, close the browser and reopen the session. A rehearsal is always INCONCLUSIVE.
3. Under **Inspect suspension decisions**, choose the long signal expiring on February 1. Expand an alert in **Trade details**. The triggering trade remains on both paths. Subsequent rows show skipped outcomes on the unpaused path only. In the rehearsal, the February 21 alert follows two $35 gains and four $85 losses, totaling −$270. The April 12 alert shows how the monthly reset allows trading to resume. The two pauses skip 17 entries in total. Switch to noise to inspect the absence of alerts.
4. **Full study** previews 1,287 generated markets, 6,435 comparisons and at most 2,445,300 logical evaluations. The saved run used the ordinary session API with the 3,600-second default in a separate isolated library. The historical Mac library contains the new workflow and retains its earlier sessions. Repeating the same bank adds no independent evidence.

<details>
<summary>Full study · first seed · long expiry · February 2023</summary>

The first six trades total −$270 under stressed costs. The February 9 trade triggers suspension. Later entries appear only in the unpaused comparison.

| Session | Combined | Action | With suspension |
|---|---:|---|---:|
| 2023-02-02 | $35 | Kept | $35 |
| 2023-02-03 | −$85 | Kept | −$85 |
| 2023-02-06 | $35 | Kept | $35 |
| 2023-02-07 | −$85 | Kept | −$85 |
| 2023-02-08 | −$85 | Kept | −$85 |
| 2023-02-09 | −$85 | Trigger · kept | −$85 |
| 2023-02-10 | $35 | Skipped | — |
| 2023-02-13 | $35 | Skipped | — |
| 2023-02-14 | −$85 | Skipped | — |
| 2023-02-15 | −$85 | Skipped | — |
| 2023-02-16 | −$85 | Skipped | — |
| 2023-02-17 | −$85 | Skipped | — |
| 2023-02-20 | $35 | Skipped | — |
| 2023-02-21 | $35 | Skipped | — |
| 2023-02-22 | $35 | Skipped | — |
| 2023-02-23 | −$85 | Skipped | — |
| 2023-02-24 | −$85 | Skipped | — |
| 2023-02-27 | $35 | Skipped | — |
| 2023-02-28 | $35 | Skipped | — |

</details>

## Independent verification

Run from the repository root with Python 3.12. Keep the adjacent D33 preview and offline review modules available.

```sh
(cd docs/autonomous_research/evidence/D34 && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python tests/review_qualification_suspension.py docs/autonomous_research/evidence/D34
.venv/bin/python -m pytest -q tests/test_qualification_suspension_review.py
```

The [standard-library reader](../../../../tests/review_qualification_suspension.py) checks the preview, policy and report hashes, earlier settings, dates, shocks, selected-rule evidence, native schedules observed in this study, triggering windows, omitted entries, costs, drawdowns, paired comparisons, intervals, CSV and verdict. It checks that the combined and suspended paths share their choices. The saved digests do not contain the full ranking of losing proposals. The reader cannot independently rerank every candidate.

## Limits

The trial uses a simple timed impulse, a bounded two-point shock distribution, constant volume and flat prices following the move. The conditioning variable is known by design. The different approaches and conditions within a seed are paired. Wilson intervals describe individual rates across seeds and provide no joint guarantee. A monthly reset can allow an expired signal to resume. The monitor is a predeclared engineering experiment. No historical policy change, model invocation, protected assessment, trading or release was authorized.
