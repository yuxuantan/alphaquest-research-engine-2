# D39 · Independent confirmation and priority 6 review

31 December 2026 · AAR-M21-014 · AT49 · [Locked protocol](../../milestones/D38_evidence_horizon.md) · [Initial results and verification](../D38/README.md) · [Checksums](SHA256SUMS.txt) · [Local readiness review](review.json)

The confirmation used fresh seeds, nonuniform spacing of the six opening widths and recovery shocks of ±13 ticks. Discovery passed 13 of 13 checks and monitoring passed 17 of 17. No approach traded on a noise path. The individual 95% upper bound is 3.7%. Only these generated conditions are covered.

The learned split captured 92.6% of shifted long opportunities and 94.9% of shifted short opportunities. Precision was 97.7% and 98.1%. The fixed split with the same history missed both precision targets. The 44-month policy also preserved the aligned signal on all 99 paths on each side.

Recovery cut trades after expiry by 51.7%–76.9% while retaining at least 98.2% of earlier captures. At +4 ticks, recovery reduced skipped trades from 392 to 126 long and from 457 to 137 short against a monthly pause. On persistent conditional signals the monthly pause skipped no trades, whereas the training monitor missed 27 long and 12 short. Mean stressed net was lower by $7.73 and $8.69 respectively. Recovery after a temporary interruption sometimes arrived late. The [example](recovery-restart.png) shows a paper confirmation on February 21 and a losing first trade back on February 22.

[Discovery preview](discovery-preview.png) · [Recovery preview](recovery-preview.png)

## Discovery · 13 of 13 checks met

[Report](discovery-report.png) · [Sealed ZIP](discovery.zip) · [Frozen inputs](discovery-preview.json) · [Readiness](discovery-checks.json)

**QUALIFIED FOR REVIEW** · 1,089 markets · 4,356 paths · 193,621 booked fills across approaches.

Session `e1313b080e74439081f1ebcc433db1e7` finished in 1,783.94 seconds. The worker verified 1,983,484 logical evaluations and released 11,564 with zero uncertain.

Clean detections out of 99. The final column is the individual 95% lower bound for learned ranges.

| Condition | Longer only | 11-month fixed | 44-month fixed | Learned | Lower bound |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long moderate | 99 | 36 | 99 | 99 | 96.3% |
| Long strong | 99 | 99 | 99 | 99 | 96.3% |
| Long volatile | 95 | 41 | 95 | 97 | 92.9% |
| Long conditional | 0 | 86 | 99 | 99 | 96.3% |
| Short moderate | 99 | 36 | 99 | 99 | 96.3% |
| Short strong | 99 | 99 | 99 | 99 | 96.3% |
| Short volatile | 93 | 42 | 93 | 95 | 90.1% |
| Short conditional | 0 | 83 | 99 | 99 | 96.3% |

The shifted cases require at least 50% capture, 80% correct entries and positive stressed net. Net is per path, including cash.

| Shifted signal | Approach | Captures | Possible | Capture | Entries | Precision | Net |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long | Fixed | 1917 | 2605 | 73.6% | 2893 | 66.3% | $735.66 |
| Long | Learned | 2412 | 2605 | 92.6% | 2469 | 97.7% | $1,240.66 |
| Short | Fixed | 2031 | 2569 | 79.1% | 3079 | 66.0% | $773.33 |
| Short | Learned | 2437 | 2569 | 94.9% | 2484 | 98.1% | $1,238.43 |

## Recovery · 17 of 17 checks met

[Report](recovery-report.png) · [Sealed ZIP](recovery.zip) · [Frozen inputs](recovery-preview.json) · [Readiness](recovery-checks.json)

**QUALIFIED FOR REVIEW** · 1,485 markets · 5,940 paths · 307,265 booked fills across approaches.

Session `df928afaadac4560b49c0d5df2203a62` finished in 1,264.62 seconds. The worker verified 3,964,208 logical evaluations and released 3,712 with zero uncertain.

Recovery uses the same learned selections in all four approaches. Counts sum 99 paths per condition. Dollar changes are mean stressed net per path including cash.

| March expiry | Later trades, unpaused → training monitor | Reduction | Saved after expiry | Monthly savings kept | Earlier captures kept | Full change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long all 01 | 3802 → 884 | 76.7% | $718.48 | 171.9% | 99.0% | $702.22 |
| Long band 01 | 1812 → 802 | 55.7% | $256.36 | 275.6% | 99.4% | $252.78 |
| Long all 15 | 3062 → 791 | 74.2% | $533.43 | 189.3% | 99.0% | $516.92 |
| Long band 15 | 1548 → 738 | 52.3% | $208.48 | 316.1% | 99.5% | $204.90 |
| Short all 01 | 3807 → 880 | 76.9% | $756.87 | 162.6% | 98.2% | $726.46 |
| Short band 01 | 1745 → 778 | 55.4% | $257.98 | 384.6% | 99.6% | $252.63 |
| Short all 15 | 3069 → 788 | 74.3% | $587.17 | 176.0% | 98.5% | $555.76 |
| Short band 15 | 1471 → 710 | 51.7% | $194.14 | 430.0% | 99.7% | $188.79 |

First-alert delay is in post-expiry opportunities, conditional on an alert. Extra trades and net isolate restarting from the effect of the alert itself. The comparison stops at the first identical alert for the rest of that month.

| March expiry | Alerted / exposed months | Mean delay | Later restarts | Extra later trades | Extra later net |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long all 01 | 193 / 194 | 4.49 | 0 | 0 | $0.00 |
| Long band 01 | 159 / 174 | 4.22 | 0 | 0 | $0.00 |
| Long all 15 | 191 / 198 | 3.98 | 0 | 0 | $0.00 |
| Long band 15 | 166 / 196 | 3.27 | 0 | 0 | $0.00 |
| Short all 01 | 193 / 194 | 4.52 | 0 | 0 | $0.00 |
| Short band 01 | 163 / 177 | 4.04 | 0 | 0 | $0.00 |
| Short all 15 | 196 / 198 | 3.96 | 1 | 2 | −$1.82 |
| Short band 15 | 172 / 195 | 3.29 | 0 | 0 | $0.00 |

Persistent controls compare the monitor with unpaused exposure. Skips compare the monthly pause, D35 recovery and the new monitor.

| Signal | Skips by approach | Captures kept | Net kept | Clean lost | Net vs monthly |
| --- | ---: | ---: | ---: | ---: | ---: |
| Long moderate | 392 → 202 → 126 | 98.4% | 98.9% | 0 | $57.68 |
| Long conditional | 0 → 0 → 27 | 99.3% | 99.6% | 0 | −$7.73 |
| Short moderate | 457 → 207 → 137 | 98.2% | 97.9% | 0 | $60.71 |
| Short conditional | 0 → 0 → 12 | 99.7% | 99.5% | 0 | −$8.69 |

[Example restart after the February interruption](recovery-restart.png)

* Long saved $113.64 during the gap against no pause. Restored February captures were 591 versus 428 with the monthly pause. Full net improved by $135.00 against that pause.
* Short saved $128.08 during the gap against no pause. Restored February captures were 595 versus 290 with the monthly pause. Full net improved by $213.13 against that pause.

## Engineering decision

**Ready to begin priority 6 development within a read-only advisory scope.** The [review](review.json) independently verified the four pinned launches, preserved the negative 22-month review, and checked the historical D31 rejection and 65 monthly cash decisions. The successful checks qualify a bounded engineering experiment. They do not qualify an investment procedure or change which historical decisions are allowed.

The next implementation should let an advisor explain a sealed decision using an explicitly approved evidence summary. Require references to saved claims, distinguish missing evidence from a rejection, and check every statement locally. The first negative control should preserve D31's cash choice. An unsupported reference, a request to override the decision, or a proposed change to a frozen rule must leave the result unchanged. Give the advisor no access to raw history, the protected final file, a job launcher, a broker or a release action. Keep permissions for real requests and any external data transfer separate.

No advisor was enabled or called. Historical qualification still uses the existing rules and six-control requirement. No new historical program was launched. Retain [D36](../D36/README.md) and [D37](../D37/README.md) alongside the extended results.
