# D37 · Independent confirmation and engineering readiness

31 December 2026 · AAR-M21-012 · AT47 · [Protocol](../../milestones/D36_training_boundaries.md) · [Methods and verification](../D36/README.md) · [Checksums](SHA256SUMS.txt) · [Readiness review](review.json)

**RESEARCH FURTHER.** The confirmation bank changed opening half-widths to 1, 2, 3, 5, 6, 7 ticks and recovery shocks to ±13 ticks. The shifted short case reached 47.2% capture, missing 50%, with 92.0% precision. Recovery passed all checks but its smallest reduction in post-expiry trades dropped from 63.6% to 44.3%. No approach traded on noise. The joint review returned false for priority 6 development.

[Discovery preview](discovery-preview.png) · [Recovery preview](recovery-preview.png)

## Why the shifted cases missed

The [independent diagnosis](../../../../tests/diagnose_training_boundaries.py) reconstructs the exact matching two-width proposal on each cash month. It checks the charged one-sided sign test on full five-session blocks, including blocks without a trade. The count of cash decisions is out of 396 test months per condition, with overlapping training windows.

| Evaluation | Cash decisions | Sign test missed | Adjusted evidence was the sole recorded blocker in the independent screen | Empty blocks / all blocks on cash decisions |
|---|---:|---:|---:|---:|
| D36 long | 208 | 205 | 199 | 3,037 / 19,652 |
| D36 short | 189 | 185 | 181 | 2,642 / 17,852 |
| D37 long | 191 | 189 | 184 | 2,615 / 18,041 |
| D37 short | 215 | 212 | 206 | 2,847 / 20,311 |

Run `.venv/bin/python tests/diagnose_training_boundaries.py docs/autonomous_research/evidence` to reproduce. This reconstructs the eligibility of the planted rule, without assuming it would have won a different ranking. The evidence points to sparse opportunities and finite history. The next comparison doubles the longer training period and charges prior work, keeping all zeros, existing risk limits and acceptance thresholds. These four original evaluations remain failures of the joint gate.

## Discovery · 12 of 13 checks met

[Report](discovery-report.png) · [Sealed ZIP](discovery.zip) · [Frozen inputs](discovery-preview.json) · [Readiness](discovery-checks.json)

**RESEARCH FURTHER** · 1,089 markets · 4,356 paths · 180,127 booked fills across approaches.

Session `b0f6ea4ecb544dea96afb4bd7873b6c3` finished in 1,038.81 seconds. The worker verified 1,981,412 logical evaluations and released 13,636 with zero uncertain.

Clean detections out of 99. The final column is the individual 95% lower bound for learned ranges.

| Condition | Longer only | Short fixed | Long fixed | Learned | Lower bound |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long moderate | 91 | 46 | 92 | 93 | 87.4% |
| Long strong | 99 | 99 | 99 | 99 | 96.3% |
| Long volatile | 92 | 47 | 92 | 92 | 86.1% |
| Long conditional | 0 | 92 | 99 | 99 | 96.3% |
| Short moderate | 92 | 49 | 93 | 94 | 88.7% |
| Short strong | 99 | 99 | 99 | 99 | 96.3% |
| Short volatile | 89 | 49 | 89 | 89 | 82.4% |
| Short conditional | 0 | 93 | 99 | 99 | 96.3% |

The shifted cases require at least 50% capture, 80% correct entries and positive stressed net. Net is per path, including cash.

| Shifted signal | Approach | Captures | Possible | Capture | Entries | Precision | Net |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long | Fixed | 767 | 2604 | 29.5% | 1167 | 65.7% | $308.79 |
| Long | Learned | 1343 | 2604 | 51.6% | 1458 | 92.1% | $674.70 |
| Short | Fixed | 732 | 2590 | 28.3% | 1076 | 68.0% | $295.35 |
| Short | Learned | 1223 | 2590 | 47.2% | 1330 | 92.0% | $610.35 |

## Recovery · 17 of 17 checks met

[Report](recovery-report.png) · [Sealed ZIP](recovery.zip) · [Frozen inputs](recovery-preview.json) · [Readiness](recovery-checks.json)

**QUALIFIED FOR REVIEW** · 1,485 markets · 5,940 paths · 300,313 booked fills across approaches.

Session `1ffdaf509e224b50b47b6955dd77b66b` finished in 715.12 seconds. The worker verified 3,962,152 logical evaluations and released 5,768 with zero uncertain.

Recovery uses the same learned selections in all four approaches. Counts sum 99 paths per condition. Dollar changes are mean stressed net per path including cash.

| March expiry | Later trades, unpaused → training monitor | Reduction | Saved after expiry | Monthly savings kept | Earlier captures kept | Full change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long all 01 | 3775 → 962 | 74.5% | $741.21 | 168.8% | 99.2% | $715.86 |
| Long band 01 | 1649 → 786 | 52.3% | $219.90 | 257.0% | 99.5% | $216.01 |
| Long all 15 | 3069 → 945 | 69.2% | $595.45 | 176.7% | 99.3% | $567.78 |
| Long band 15 | 1398 → 778 | 44.3% | $169.70 | 336.7% | 99.6% | $165.81 |
| Short all 01 | 3794 → 874 | 77.0% | $725.56 | 167.0% | 98.5% | $700.35 |
| Short band 01 | 1563 → 796 | 49.1% | $194.34 | 349.2% | 99.6% | $192.78 |
| Short all 15 | 3069 → 838 | 72.7% | $543.03 | 178.4% | 98.7% | $518.59 |
| Short band 15 | 1375 → 763 | 44.5% | $153.23 | 310.2% | 99.7% | $151.67 |

First-alert delay is in post-expiry opportunities, conditional on an alert. Extra trades and net isolate restarting from the effect of the alert itself. The comparison stops at the first identical alert for the rest of that month.

| March expiry | Alerted / exposed months | Mean delay | Later restarts | Extra later trades | Extra later net |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long all 01 | 189 / 192 | 4.89 | 0 | 0 | $0.00 |
| Long band 01 | 139 / 153 | 4.65 | 1 | 2 | −$1.82 |
| Long all 15 | 196 / 198 | 4.67 | 1 | 10 | $0.10 |
| Long band 15 | 146 / 172 | 4.07 | 0 | 0 | $0.00 |
| Short all 01 | 191 / 193 | 4.39 | 0 | 0 | $0.00 |
| Short band 01 | 138 / 157 | 4.43 | 2 | 7 | −$1.11 |
| Short all 15 | 190 / 198 | 4.01 | 1 | 2 | −$1.82 |
| Short band 15 | 143 / 177 | 3.71 | 1 | 1 | −$0.91 |

Persistent controls compare the monitor with unpaused exposure. Skips compare the monthly pause, D35 recovery and the new monitor.

| Signal | Skips by approach | Captures kept | Net kept | Clean lost | Net vs monthly |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long moderate | 402 → 176 → 91 | 98.8% | 98.1% | 1 | $67.42 |
| Long conditional | 20 → 14 → 12 | 99.7% | 99.7% | 0 | −$1.06 |
| Short moderate | 420 → 220 → 145 | 98.1% | 98.7% | 0 | $47.02 |
| Short conditional | 21 → 15 → 15 | 99.6% | 99.6% | 0 | $3.18 |

[Example restart after the February interruption](recovery-restart.png)

* Long saved $111.52 during the gap against no pause. Restored February captures were 592 versus 423 with the monthly pause. Full net improved by $157.73 against that pause.
* Short saved $130.30 during the gap against no pause. Restored February captures were 590 versus 421 with the monthly pause. Full net improved by $139.29 against that pause.
