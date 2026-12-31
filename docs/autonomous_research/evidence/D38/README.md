# D38 · Extended training and monitoring

31 December 2026 · AAR-M21-013 · AT48 · [Protocol c3bb8f8](../../milestones/D38_evidence_horizon.md) · [Launches](launches.json) · [Checksums](SHA256SUMS.txt) · [Independent confirmation](../D39/README.md)

**All 30 initial checks passed.** Learned opening ranges captured 92.0% of shifted long opportunities and 93.9% of shifted short opportunities. Both precision rates exceeded 98%. The fixed split with the same longer training history captured 79.2% and 80.7%, but its precision stayed below 68%. Every approach held cash on all 99 noise paths in both experiments.

The training monitor cut post-expiry trades by 74.6%–90.5% against unpaused decisions. Earlier captures retained exceeded 99% in every expiry case. On persistent conditional signals, extra pauses lowered mean net by $8.38 long and $7.98 short against the monthly pause. These changes are descriptive comparisons within this bank. Differences from earlier banks also reflect new draws and cumulative adjustment.

## Discovery · 13 of 13 checks met

[Report](discovery-report.png) · [Sealed ZIP](discovery.zip) · [Frozen inputs](discovery-preview.json) · [Readiness](discovery-checks.json)

**QUALIFIED FOR REVIEW** · 1,089 markets · 4,356 paths · 193,947 booked fills across approaches.

Session `c9da3cea139e41ed9f501f1821aba2c5` finished in 1,786.38 seconds. The worker verified 1,983,564 logical evaluations and released 11,484 with zero uncertain.

Clean detections out of 99. The final column is the individual 95% lower bound for learned ranges.

| Condition | Longer only | 11-month fixed | 44-month fixed | Learned | Lower bound |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long moderate | 99 | 38 | 99 | 99 | 96.3% |
| Long strong | 99 | 99 | 99 | 99 | 96.3% |
| Long volatile | 95 | 44 | 95 | 95 | 90.1% |
| Long conditional | 0 | 87 | 99 | 99 | 96.3% |
| Short moderate | 99 | 33 | 99 | 99 | 96.3% |
| Short strong | 99 | 99 | 99 | 99 | 96.3% |
| Short volatile | 95 | 38 | 96 | 96 | 91.5% |
| Short conditional | 0 | 79 | 99 | 99 | 96.3% |

The shifted cases require at least 50% capture, 80% correct entries and positive stressed net. Net is per path, including cash.

| Shifted signal | Approach | Captures | Possible | Capture | Entries | Precision | Net |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long | Fixed | 2106 | 2659 | 79.2% | 3125 | 67.4% | $757.93 |
| Long | Learned | 2447 | 2659 | 92.0% | 2494 | 98.1% | $1,179.65 |
| Short | Fixed | 2086 | 2585 | 80.7% | 3148 | 66.3% | $742.73 |
| Short | Learned | 2428 | 2585 | 93.9% | 2461 | 98.7% | $1,192.98 |

## Recovery · 17 of 17 checks met

[Report](recovery-report.png) · [Sealed ZIP](recovery.zip) · [Frozen inputs](recovery-preview.json) · [Readiness](recovery-checks.json)

**QUALIFIED FOR REVIEW** · 1,485 markets · 5,940 paths · 305,092 booked fills across approaches.

Session `bf517eb9d7924159a72916874770ff22` finished in 1,258.13 seconds. The worker verified 3,964,216 logical evaluations and released 3,704 with zero uncertain.

Recovery uses the same learned selections in all four approaches. Counts sum 99 paths per condition. Dollar changes are mean stressed net per path including cash.

| March expiry | Later trades, unpaused → training monitor | Reduction | Saved after expiry | Monthly savings kept | Earlier captures kept | Full change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long all 01 | 3866 → 397 | 89.7% | $881.46 | 192.0% | 99.2% | $867.53 |
| Long band 01 | 1799 → 344 | 80.9% | $371.67 | 370.5% | 99.9% | $371.77 |
| Long all 15 | 3069 → 413 | 86.5% | $698.59 | 219.6% | 99.4% | $684.65 |
| Long band 15 | 1582 → 386 | 75.6% | $303.23 | 449.4% | 100.0% | $303.33 |
| Short all 01 | 3794 → 361 | 90.5% | $859.04 | 192.4% | 99.1% | $840.76 |
| Short band 01 | 1715 → 333 | 80.6% | $345.35 | 318.0% | 99.7% | $342.22 |
| Short all 15 | 3069 → 358 | 88.3% | $646.41 | 220.8% | 99.2% | $626.01 |
| Short band 15 | 1467 → 373 | 74.6% | $262.93 | 439.3% | 99.8% | $259.80 |

First-alert delay is in post-expiry opportunities, conditional on an alert. Extra trades and net isolate restarting from the effect of the alert itself. The comparison stops at the first identical alert for the rest of that month.

| March expiry | Alerted / exposed months | Mean delay | Later restarts | Extra later trades | Extra later net |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long all 01 | 196 / 196 | 2.03 | 0 | 0 | $0.00 |
| Long band 01 | 177 / 177 | 1.94 | 0 | 0 | $0.00 |
| Long all 15 | 198 / 198 | 2.09 | 0 | 0 | $0.00 |
| Long band 15 | 197 / 198 | 1.93 | 0 | 0 | $0.00 |
| Short all 01 | 195 / 195 | 1.85 | 0 | 0 | $0.00 |
| Short band 01 | 165 / 168 | 1.88 | 0 | 0 | $0.00 |
| Short all 15 | 196 / 198 | 1.83 | 0 | 0 | $0.00 |
| Short band 15 | 192 / 195 | 1.88 | 0 | 0 | $0.00 |

Persistent controls compare the monitor with unpaused exposure. Skips compare the monthly pause, D35 recovery and the new monitor.

| Signal | Skips by approach | Captures kept | Net kept | Clean lost | Net vs monthly |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long moderate | 328 → 136 → 77 | 99.0% | 98.8% | 0 | $50.10 |
| Long conditional | 0 → 0 → 13 | 99.7% | 99.6% | 0 | −$8.38 |
| Short moderate | 283 → 144 → 98 | 98.7% | 98.4% | 0 | $18.59 |
| Short conditional | 0 → 0 → 17 | 99.6% | 99.6% | 0 | −$7.98 |

[Example restart after the February interruption](recovery-restart.png)

* Long saved $149.19 during the gap against no pause. Restored February captures were 590 versus 482 with the monthly pause. Full net improved by $172.47 against that pause.
* Short saved $196.92 during the gap against no pause. Restored February captures were 583 versus 326 with the monthly pause. Full net improved by $234.70 against that pause.

## Use the 44-month study

Open **Research → Market research** on the Mac. Choose **Training-only opening ranges** or **Training-based pauses and restarts**. Leave **44 months · extended** selected and choose the initial study or independent confirmation. Changing either option invalidates the preview. The earlier 22-month comparison has its own policy and preserved reports. This setting applies only to synthetic evaluation.

Use a one-seed rehearsal to inspect the workflow. Preview should show 44 discovery paths with up to 20,152 logical evaluations, or 60 monitoring paths with up to 40,080. There are no model calls or protected assessments. A rehearsal remains inconclusive. Launch, close the page and return through history. For discovery, inspect shifted long and short decisions and their opening spans. For monitoring, inspect interruptions, alert delays and actual restarts. Expand **View trades** to compare the paper schedule with booked results. The [earlier walkthrough](../D36/README.md#portal-walkthrough) explains all columns.

The archived full runs used separate empty libraries. The ordinary Mac library retains its prior sessions. Repeating a bank generates the same cases. Download the linked ZIPs to inspect the saved evidence without new work.

## What changed

The [prospective plan](../../milestones/D38_evidence_horizon.md) doubles the longer training window without removing any empty five-session blocks or reducing the evidence threshold. It adds 475 generated sessions to the front of the synthetic calendar, for 1,074 in all. The first training window begins in March 2019. The 11-month control, two prior validation months and January–April 2023 tests keep their dates. Each decision excludes the first session of each validation month and the first test session. A fifth fit records the terminal choice. Every control retains its original proposal count.

The initial and confirmation banks have new independent seed namespaces. Each charges both previous searches and its own work against the 2,160 reference. The resulting adjustment is 4,860 for discovery and 6,120 for monitoring. There is no optimization over training lengths. Study and confirmation are evaluated separately. All four must pass. The 22-month investigation remains a failed review.

[Methods and limitations](../D36/README.md#implementation-choices) apply apart from the longer history and its trial count. Counts are across paired paths. The bounds are individual Wilson bounds. The studies use generated prices, a small range of shocks, simple known impulses and session-flat positions. Real opportunities can be correlated, arrive late, disappear more gradually or have very different costs. A longer history can mix obsolete regimes into current training. These studies cannot determine a preferred historical training period, establish an edge, demonstrate live safety or qualify a model.

## Verify locally

From the repository root, run the following commands under Python 3.12. The first three use only public synthetic records. The final command requires the private saved D31 and D29 exports in their original local layout. It does not open raw market prices.

```sh
(cd docs/autonomous_research/evidence/D38 && shasum -a 256 -c SHA256SUMS.txt)
(cd docs/autonomous_research/evidence/D39 && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python tests/review_qualification_boundaries.py docs/autonomous_research/evidence --extended
.venv/bin/python scripts/review_autonomous_readiness.py build/nq-h1-2023/d31 --extended
```

The [independent verifier](../../../../tests/review_qualification_boundaries.py) checks the seals and accounting, reconstructs chosen rule evidence, daily trades, drawdowns, restarts, alerts and paired changes, and recomputes the verdicts. The decision hashes do not expose every losing candidate for independent reranking. The [readiness command](../../../../scripts/review_autonomous_readiness.py) compares against the [four launches](launches.json) pinned in d37adca, verifies one implementation, rejects replacement sessions and requires the prior negative review to remain reproducible. It returns 0 for development review, 1 for missed criteria and 2 for unverifiable evidence. Without the extended flag the command still assesses the earlier failed comparison.
