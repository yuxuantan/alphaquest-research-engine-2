# D36 · Training-only opening boundaries and loss monitoring

31 December 2026 · AAR-M21-011 · AT46 · [Design 8d78e4b](../../milestones/D36_training_boundaries.md) · [Launches](launches.json) · [Checksums](SHA256SUMS.txt) · [Independent confirmation](../D37/README.md)

**RESEARCH FURTHER.** Discovery missed the shifted long capture requirement at 47.9% against 50%. The matching fixed-range control captured 33.6%. Precision improved from 67.3% to 89.0%. Recovery met all 17 checks. No approach traded on noise. The banks use six consecutive opening half-widths from 1 to 6 ticks and recovery shocks of ±12 ticks.

## Discovery · 12 of 13 checks met

[Report](discovery-report.png) · [Sealed ZIP](discovery.zip) · [Frozen inputs](discovery-preview.json) · [Readiness](discovery-checks.json)

**RESEARCH FURTHER** · 1,089 markets · 4,356 paths · 177,937 booked fills across approaches.

Session `0422081aa0c24576b4c47a34d65659f6` finished in 1,040.42 seconds. The worker verified 1,981,192 logical evaluations and released 13,856 with zero uncertain.

Clean detections out of 99. The final column is the individual 95% lower bound for learned ranges.

| Condition | Longer only | Short fixed | Long fixed | Learned | Lower bound |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long moderate | 91 | 52 | 91 | 91 | 84.9% |
| Long strong | 99 | 99 | 99 | 99 | 96.3% |
| Long volatile | 86 | 46 | 86 | 86 | 78.8% |
| Long conditional | 0 | 92 | 99 | 99 | 96.3% |
| Short moderate | 92 | 52 | 92 | 94 | 88.7% |
| Short strong | 99 | 99 | 99 | 99 | 96.3% |
| Short volatile | 89 | 55 | 89 | 89 | 82.4% |
| Short conditional | 0 | 91 | 99 | 99 | 96.3% |

The shifted cases require at least 50% capture, 80% correct entries and positive stressed net. Net is per path, including cash.

| Shifted signal | Approach | Captures | Possible | Capture | Entries | Precision | Net |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long | Fixed | 865 | 2577 | 33.6% | 1286 | 67.3% | $358.64 |
| Long | Learned | 1235 | 2577 | 47.9% | 1388 | 89.0% | $631.36 |
| Short | Fixed | 843 | 2625 | 32.1% | 1270 | 66.4% | $303.59 |
| Short | Learned | 1424 | 2625 | 54.2% | 1541 | 92.4% | $678.23 |

## Recovery · 17 of 17 checks met

[Report](recovery-report.png) · [Sealed ZIP](recovery.zip) · [Frozen inputs](recovery-preview.json) · [Readiness](recovery-checks.json)

**QUALIFIED FOR REVIEW** · 1,485 markets · 5,940 paths · 303,124 booked fills across approaches.

Session `4c2fe7a65e2e457bacc7957d6638d197` finished in 713.96 seconds. The worker verified 3,963,352 logical evaluations and released 4,568 with zero uncertain.

Recovery uses the same learned selections in all four approaches. Counts sum 99 paths per condition. Dollar changes are mean stressed net per path including cash.

| March expiry | Later trades, unpaused → training monitor | Reduction | Saved after expiry | Monthly savings kept | Earlier captures kept | Full change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long all 01 | 3742 → 361 | 90.4% | $884.70 | 194.5% | 99.1% | $866.52 |
| Long band 01 | 1756 → 455 | 74.1% | $343.69 | 306.3% | 99.4% | $337.53 |
| Long all 15 | 3062 → 390 | 87.3% | $720.81 | 211.8% | 99.2% | $702.73 |
| Long band 15 | 1453 → 445 | 69.4% | $278.79 | 368.2% | 99.5% | $272.63 |
| Short all 01 | 3803 → 404 | 89.4% | $821.36 | 194.8% | 98.7% | $796.01 |
| Short band 01 | 1830 → 576 | 68.5% | $293.64 | 297.8% | 99.6% | $288.38 |
| Short all 15 | 3065 → 403 | 86.9% | $633.43 | 232.1% | 98.9% | $605.86 |
| Short band 15 | 1518 → 552 | 63.6% | $230.61 | 411.4% | 99.6% | $225.35 |

First-alert delay is in post-expiry opportunities, conditional on an alert. Extra trades and net isolate restarting from the effect of the alert itself. The comparison stops at the first identical alert for the rest of that month.

| March expiry | Alerted / exposed months | Mean delay | Later restarts | Extra later trades | Extra later net |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long all 01 | 191 / 191 | 1.89 | 0 | 0 | $0.00 |
| Long band 01 | 163 / 167 | 2.42 | 1 | 3 | −$1.36 |
| Long all 15 | 197 / 198 | 1.98 | 0 | 0 | $0.00 |
| Long band 15 | 175 / 182 | 2.20 | 1 | 3 | −$1.36 |
| Short all 01 | 193 / 193 | 2.09 | 0 | 0 | $0.00 |
| Short band 01 | 163 / 171 | 2.75 | 7 | 28 | −$9.49 |
| Short all 15 | 197 / 198 | 2.05 | 1 | 3 | −$0.15 |
| Short band 15 | 171 / 188 | 2.26 | 1 | 2 | −$1.72 |

Persistent controls compare the monitor with unpaused exposure. Skips compare the monthly pause, D35 recovery and the new monitor.

| Signal | Skips by approach | Captures kept | Net kept | Clean lost | Net vs monthly |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long moderate | 388 → 182 → 103 | 98.6% | 98.8% | 0 | $60.61 |
| Long conditional | 0 → 0 → 14 | 99.6% | 99.5% | 0 | −$9.49 |
| Short moderate | 403 → 208 → 126 | 98.3% | 98.2% | 0 | $49.29 |
| Short conditional | 18 → 15 → 11 | 99.7% | 99.7% | 0 | −$1.77 |

[Example restart after the February interruption](recovery-restart.png)

* Long saved $160.40 during the gap against no pause. Restored February captures were 539 versus 433 with the monthly pause. Full net improved by $159.55 against that pause.
* Short saved $189.39 during the gap against no pause. Restored February captures were 581 versus 423 with the monthly pause. Full net improved by $204.60 against that pause.

## Portal walkthrough

1. Open **Research → Market research**. Choose **Training-only opening ranges** or **Training-based pauses and restarts**. Each panel offers the initial study and independent confirmation. Use **Rehearsal** to check the workflow without repeating the full bank.
2. Preview the range search. Expect 44 rehearsal paths or 4,356 full paths. The monitor preview shows 60 or 5,940. All four previews show zero model calls and no historical dataset. Switching the evaluation or repetition count invalidates the confirmation.
3. Start a rehearsal and reopen the session from history after completion. It always returns INCONCLUSIVE. A full run repeats the fixed seed bank and adds no independent observations. The saved studies were run in separate empty local libraries. Their sealed downloads are linked here.
4. In the discovery report, select a shifted condition under **Inspect discovery decisions**. Check the number of monthly decisions for each rule, including cash. The selector measures the whole opening span in ticks across six completed minutes. Synthetic widths are half-spans. For example, a rule labeled low4 admits spans at most four ticks, or half-widths 1 and 2 in these banks.
5. In the recovery report, compare months alerted with months exposed. Mean delay counts opportunities through the first post-expiry alert in each month that had one. Unalerted months remain visible in the denominator. Extra entries and net measure what happened after the first pause against remaining paused for the month at that same threshold.
6. Choose an interruption, find a row with an actual restart and expand **View trades**. The table shows the loss limit, training mean and full monthly schedule. The alerting trade stays booked. Paper gains never enter net. A confirmation on the last opportunity does not restart trading that month. The next monthly fit resets every monitor.
7. The program ZIP contains the full path decisions and CSV. No rehearsal or single study can confer readiness for priority 6.

## Implementation choices

The [locked protocol](../../milestones/D36_training_boundaries.md) preserves all 30 D35 checks. Fixed bands and the new challenger use the same two validation months, omitting the first session of each. A single validation month supplies only about seven opportunities on a one-third band. Two prior months preserve the existing minimum of eight trades. The comparable long training period is 22 months and the short control uses 11. A fourth monthly test ends in April 2023, followed by one terminal fit.

The challenger sorts distinct observed training spans and requires two or more on either side of each split. Three cutoffs × two sides × two anchors add twelve proposals to the original ten. Inside each proposed band the median of distinct spans keeps frequent ties from collapsing the two coverage groups. Existing checks on stressed profit, severe costs, concentration, calendar stability, drawdown, neighboring horizons, evidence and similarity still apply. Validation can veto, and cash remains eligible. There is no access to the planted direction, expiry, interruption or test outcomes during a fit.

The discovery adjustment uses 2,160 reference variations plus (10 + 14 + 14 + 22) × 3 holds × 5 fits = 3,060. Monitoring charges all four copies of the 22-proposal search, 3,480 in total. Logical work includes shared computations. All monitors use the very same monthly choices within a case. No new hypotheses are proposed after a loss.

The new loss threshold is the greater of two stressed round-trip costs and seven times the root mean square of negative stressed training trades, rounded up to cents. Positive training trades contribute to the restart mean. Drawdown is measured from the most recent booked peak. To resume, the last three paper trades must average at least the training mean, with at least two winners. A new window starts on the next opportunity. The multiplier, range family, validation length and simulated conditions are research design choices.

## Interpretation limits

Only the synthetic study uses these new rules. D31 remains rejected. A procedure that chooses cash has supplied no affirmative historical evidence of an edge. The prior historical test used one control family. The six-family historical qualification requirement, separate final assessment and external permissions all remain intact.

This is a finite comparison of known signals and bounded price shocks on an artificial calendar tape. The same seed pairs cases and approaches. Individual Wilson intervals provide no joint confidence guarantee. A change in volatility or fill behavior could change the measured alert effectiveness substantially. Mean net figures include cash and use a single simulated contract. Nothing in this study establishes live performance.

## Read-only verification

Run these from the repository root with Python 3.12. The first group uses only the saved synthetic evidence. The gate additionally checks the original private D31 and D29 reports on the operator's Mac. It never opens historical price files. Keep those exports outside Git.

```sh
(cd docs/autonomous_research/evidence/D36 && shasum -a 256 -c SHA256SUMS.txt)
(cd docs/autonomous_research/evidence/D37 && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python tests/review_qualification_boundaries.py docs/autonomous_research/evidence
.venv/bin/python -m pytest -q tests/test_qualification_boundaries_review.py tests/test_autonomous_readiness.py
.venv/bin/python scripts/review_autonomous_readiness.py build/nq-h1-2023/d31
```

The [independent reader](../../../../tests/review_qualification_boundaries.py) reconstructs the generated widths, dates, shocks, signal timing and active days from the seeds. It checks the eligibility of each observed winner, recomputes its schedule, stress, drawdown, loss limit and paper confirmation, then checks alerts, delays, extra trades, paired differences, confidence bounds, CSV and verdict. Frozen digests bind earlier decisions but do not contain the losing proposals. The reader cannot independently rerank all rejected candidates.

The [readiness review](../../../../scripts/review_autonomous_readiness.py) checks D35–D37 integrity, the four [original launches](launches.json), one common implementation and D31's original all-cash rejection. The manifest was recorded in be92fbb before any bank completed. Trust the committed files from a verified checkout. Checksums detect changes relative to that record and are not a signature from an external auditor. The command exits 0 when the evidence supports development review, 1 for unmet research criteria, and 2 when verification fails. Missing evidence cannot pass. None of these outcomes enables a model, modifies a historical decision, or authorizes access to protected data.
