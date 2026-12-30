# D33 · Priority 5.8 missed signals

31 December 2026 · AAR-M21-008 · AT43 · [Design locked in d475ad7](../../milestones/D33_missed_signals.md) · [Portal preview](study-preview.png) · [Results](diagnosis-report.png) · [Sealed export](diagnosis.zip) · [Checksums](SHA256SUMS.txt)

**RESEARCH FURTHER. Seven of eleven checks passed.** Longer training helped with moderate persistent signals. Opening rules filled a gap in the proposals, but both conditional detection bounds missed the target. Both expiry checks also failed. Keep the historical selector unchanged.

## What caused the misses?

The table counts clean detections per 99 generated paths, long / short. The opportunity sizes are expected ticks after stressed costs. The strict detection definition below excludes trading outside the signal before expiry.

| Signal | Current | Longer history | Opening rules | Within band |
|---|---:|---:|---:|---:|
| +1 tick | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| +4 ticks | 76 / 80 | 99 / 99 | 76 / 80 | 78 / 82 |
| +10 ticks | 99 / 99 | 99 / 99 | 99 / 99 | 99 / 99 |
| Wide long or narrow short | 0 / 0 | 0 / 0 | 32 / 0 | 43 / 52 |
| Temporary | 93 / 99 | 93 / 99 | 92 / 99 | 92 / 99 |

* **Weak signals failed multiple checks.** The current selector proposed matching trades in all 396 monthly decisions per direction. The adjusted evidence check blocked every match. Severe costs also blocked 362 long and 368 short decisions. A +1 tick expectation becomes −1 under severe costs. Longer training produced no clean detections. These results give little reason to relax the statistical screen alone.
* **Moderate signals benefited from more evidence.** At +4 ticks, the adjustment alone blocked 147 long and 130 short decisions under current training. With 23 months it alone blocked zero long and four short decisions. This recovered 23 long and 19 short paths with no paired losses. Even with longer training the selector sometimes held cash for an individual month.
* **Conditional signals exposed two problems.** Neither original search proposed the exact schedule in any of the 396 active monthly decisions per direction. They sometimes made profitable captures while also trading inactive days. For example, longer training captured 750 long opportunities but made 752 inactive trades. The new proposals matched all schedules. The original coverage screen then blocked 180 long and all 396 short decisions, including 31 long and 105 short decisions where it was the only blocker. A rule that trades only narrow days can have no entries above the overall training median. Measuring coverage within each declared band added 11 long and 52 short clean detections over the expanded search without paired losses.
* **Remaining evidence gaps.** Even with within-band coverage, the adjustment alone blocked 232 long and 235 short decisions. The conditional lower bounds were 34.1% and 42.8%, both below the 50% target. The control cases passed. None of the approaches traded in the 99 noise paths (upper bound 3.7%), and all detected every strongest persistent signal (lower bound 96.3%).
* **Trading after expiry worsened.** The within-band approach increased long post-expiry trades from 1,987 to 2,022 and short trades from 2,178 to 2,189. Mean post-expiry net per path fell from −$481.21 to −$490.61 long and from −$561.11 to −$562.22 short. All returned to cash within two refits. Longer history alone matched the current post-expiry results.

**Next proposal.** Test the combination of longer training and conditional rules on a fresh bank. Separately compare a predeclared way to suspend stale rules using only completed observations. Measure premature exits, noise trades and post-expiry losses together. Preserve the cash and cost screens. The current study tested each change separately and cannot establish their combined effect.

## How to read the comparison

The four approaches see the same 1,089 generated markets. Every seed pairs 11 cases, using a new series of daily opening ranges and ±11 tick shocks. The selector sees ordinary generated prices. The diagnostics use the planted dates and direction after selection to explain the results. Priority 6 remains deferred.

| Approach | Training months | Proposals per fit | What changes |
|---|---:|---:|---|
| Current | 11 | 10 | Frozen historical selector on synthetic inputs |
| Longer history | 23 | 10 | More training observations, same test months |
| Opening rules | 11 | 14 | Allow long continuation or short reversion only on wide or narrow openings, in all four combinations |
| Within band | 11 | 14 | Same proposals as opening rules. For each added rule, split its coverage and loss checks at the training median of the eligible opening widths |

An opening span of eight ticks or more is wide. The six opening bars are complete before the signal. Added rules admit whole sessions before using the ordinary native trade schedule. Each fit includes three holding periods per proposal. Both expanded approaches evaluate more variations, so the comparison between them isolates the effect of changing the regime reference. The longer training period can also change which training-based refinements get proposed.

All four keep the 2,160-test reference adjustment, severe costs, minimum counts, validation and other checks. The 599-day synthetic clock includes 2021 for the longer comparison. Every approach validates on one month and tests January–April 2023 month by month, with the first session excluded in validation and test. A terminal refit measures return to cash. Holding cash has zero entries, net and detections.

A **clean detection** requires a correct entry at 08:38 on a planted day, positive stressed net on captured trades and over the entire test, and no extraneous trades before expiry. Losses after expiry still affect total net. Each seed contributes at most one detection per condition and approach. Individual Wilson intervals describe variation across seeds. Paired gains and losses count seeds that change outcome. They do not establish statistical significance.

A **matching proposal** trades exactly the planted training dates on the correct side at 08:38. For each active monthly decision the report distinguishes no matching proposal, a blocked match, an eligible match outranked by another rule, and a selected match. These counts measure decisions, while detection rates measure whole paths. A blocked month may have several reasons. The second number in each blocking cell counts months where that reason alone blocked at least one match. Removing a check would still leave selection and future performance uncertain.

## Execution

One full run took 282.66 seconds. The coordinator verified 1,583,572 logical evaluations and released 19,436 unused evaluations with zero uncertain. No historical inputs, final access, model calls or release. The independent reader reconciled all 149,485 fills and the report reopened in Chrome with starts disabled and an identical ZIP. The outer shell used a read-only zsh variable after the study script finished, so its exit status was unusable. The completed session, sealed archive, readiness and independent checks established completion without a second run.

## Inspect and reproduce

1. Open **Research → Market research → Missed signals · synthetic only**. No market file is needed. Choose **Rehearsal** and preview 11 markets, 44 comparisons and at most 16,192 evaluations. Start the rehearsal, close the browser and reopen the saved session. Expect INCONCLUSIVE. Its seed is separate from the study.
2. In **Inspect a signal**, switch between long and short conditional cases and the persistent signals. Compare the monthly counts, overlapping rejection reasons and paired gains and losses. Check the entries and net after expiry separately. Download the ZIP, CSV or JSON.
3. **Full study** previews 99 paired seeds, 4,356 comparisons and at most 1,603,008 logical evaluations. The saved run used the ordinary session API in a separate local library with the default 3,600-second limit. It does not appear in the Mac historical library. A repeat of this same bank adds no independent evidence.

The [preview](diagnosis-preview.json) binds the source, generator, settings, implementation and budget. [Readiness](diagnosis-checks.json) identifies the original report seal. In the ZIP, follow `session.records.assessment.calibration` in `report.json` for per-seed decisions and fills, and `review` under the same assessment for comparisons. Match the CSV on case, seed and arm. The CSV uses dollars for `net_usd` and cents for other monetary outcomes.

Run from the repository root with Python 3.12 and the adjacent D32 preview.

```sh
(cd docs/autonomous_research/evidence/D33 && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python tests/review_qualification_diagnosis.py docs/autonomous_research/evidence/D33
.venv/bin/python -m pytest -q tests/test_qualification_diagnosis_review.py
```

The [independent reader](../../../../tests/review_qualification_diagnosis.py) uses the standard library and earlier offline arithmetic. It reconstructs the shocks and openings from the saved dates, checks matching schedules, monthly screen failures, cost and fill arithmetic, drawdowns, expiry delays, CSV counts, paired comparisons, intervals and verdict. It checks the seals and the earlier selector settings. The digests do not contain every losing candidate, so this check cannot independently regenerate the entire adaptive ranking.

## Limits

The repeated price pattern has one timed impulse, one outcome move, flat prices afterward and constant volume. The proposed opening split matches the synthetic feature by design. The within-band check has a different meaning from coverage across all openings. These conditions cannot establish performance on historical data, diagnose the cause of the D31 cash decisions or authorize a policy change. The overlapping monthly decisions and different comparisons on the same seed share information.
