# D35 · Priority 5.10 discovery and recovery

31 December 2026 · AAR-M21-010 · AT45 · [Design locked in 3b0e3a3](../../milestones/D35_discovery_recovery.md) · [Checksums](SHA256SUMS.txt)

**Both studies returned RESEARCH FURTHER.** The combined search detected signals across the two trigger times and higher volatility. It missed both shifted-range checks. Recovery helped after temporary interruptions and gave up too much protection in several expiry cases. Keep both changes experimental. Priority 6 remains deferred.

## Discovery · 11 of 13 checks met

[Preview](discovery-preview.png) · [Report](discovery-report.png) · [ZIP](discovery.zip) · [Frozen inputs](discovery-preview.json) · [Readiness](discovery-checks.json)

Clean detections out of 99 paths are shown long / short. The Current and Longer searches use ten proposals. Opening rules and Combined use fourteen. Longer and Combined train on 23 months, Current and Opening rules on 11.

| Signal after stress | Current | Longer | Opening rules | Combined | Combined 95% lower bound |
|---|---:|---:|---:|---:|---:|
| +4 ticks | 46 / 45 | 93 / 94 | 46 / 45 | 94 / 94 | 88.7% / 88.7% |
| +10 ticks | 99 / 99 | 99 / 99 | 99 / 99 | 99 / 99 | 96.3% / 96.3% |
| +4 with higher volatility | 47 / 53 | 89 / 91 | 47 / 53 | 89 / 91 | 82.4% / 84.9% |
| +10 on narrow long or wide short openings | 0 / 0 | 0 / 0 | 89 / 87 | 99 / 98 | 96.3% / 94.5% |

No approach traded on noise. The upper bound was 3.7%, within 5%. Combined beat each single improvement on the aligned conditional cases. All ordinary lower bounds exceeded 80% and the volatile and conditional bounds exceeded 50%. In the +10 persistent cases the combined search captured 3,883 early and 3,938 late entries per direction. These are paired paths within a single synthetic design.

The selector splits half-widths at four ticks. The shifted cases restrict drift to widths 1–2 long or 5–6 short. The target was ≥50% of active opportunities captured and ≥80% of entries on time, active and correct, with positive aggregate stressed net.

| Shifted condition | Captures / opportunities | Capture | Correct / entries | Precision | Mean stressed net |
|---|---:|---:|---:|---:|---:|
| Long | 899 / 2,630 | 34.2% | 899 / 1,323 | 68.0% | $336.77 |
| Short | 868 / 2,563 | 33.9% | 868 / 1,286 | 67.5% | $334.55 |

Both shifted cases earned positive mean net while missing the capture and precision requirements. The coarser rules can enter on an extra width where there is no drift. Neither direction produced a clean path.

Session `c6f9ac45f58e4a95930d6c0b4704c6dd` completed in 492.74 seconds. Its 1,089 markets produced 4,356 paths, 1,584,492 verified logical evaluations, 18,516 released and zero uncertain. The reader reconciled 146,183 booked fills across approaches.

## Recovery · 12 of 17 checks met

[Preview](recovery-preview.png) · [Report](recovery-report.png) · [Restart example](recovery-restart.png) · [ZIP](recovery.zip) · [Frozen inputs](recovery-preview.json) · [Readiness](recovery-checks.json)

Recovery passed the noise, persistent, restart and interruption checks. Five of eight expiry checks missed. The difference depended on both the opening band and the date.

| Expiry in March | Trades after expiry, unpaused → monthly pause → recovery | Reduction vs unpaused | Net saved vs unpaused | Monthly savings kept | Check |
|---|---:|---:|---:|---:|---|
| Long · all · 1 | 2,404 → 1,332 → 1,608 | 33.1% | $203.43 | 73.2% | Missed savings |
| Long · wide · 1 | 1,022 → 799 → 821 | 19.7% | $56.21 | 87.6% | Missed reduction |
| Long · all · 15 | 2,730 → 1,735 → 1,920 | 29.7% | $221.52 | 80.9% | Met |
| Long · wide · 15 | 1,019 → 870 → 880 | 13.6% | $28.43 | 95.6% | Missed reduction |
| Short · all · 1 | 2,339 → 1,148 → 1,510 | 35.4% | $206.31 | 70.4% | Missed savings |
| Short · narrow · 1 | 906 → 695 → 715 | 21.1% | $54.90 | 89.8% | Met |
| Short · all · 15 | 2,652 → 1,712 → 1,868 | 29.6% | $176.16 | 81.3% | Met |
| Short · narrow · 15 | 953 → 805 → 811 | 14.9% | $35.86 | 92.9% | Missed reduction |

Counts sum 99 paths. Dollars are mean stressed changes per path, including cash. Recovery retained every pre-expiry capture in these eight cases, so full net gains equal post-expiry savings. The minimum reduction was 20% and the minimum share of positive monthly pause savings was 75%. All three approaches held cash on every noise path.

The failures have different causes. On March 1 with all openings, recovery added 276 long and 362 short trades after expiry compared with a monthly pause. By contrast, on March 15 in the conditional cases even the monthly pause reduced post-expiry trades by only 14.6% long and 15.5% short. Recovery added just ten and six trades respectively. Improving restart timing alone cannot close that gap under the current pause rule.

On persistent +4 signals, skipped trades fell from 321 to 175 long and 298 to 169 short. Recovery retained 97.6% and 97.7% of unpaused captures and 97.7% and 97.6% of unpaused stressed net respectively. It lost zero long clean detections and one short. Against the monthly pause, mean net rose by $34.34 long and $19.39 short. The persistent conditional controls retained at least 99.9% of captures and 100% of net.

During the February interruption, recovery saved $39.75 long and $42.22 short against unpaused trading. After the signal returned, February captures rose from 436 to 820 long and 400 to 758 short compared with a monthly pause. Unpaused trading captured 990 in each direction. Full mean net improved by $196.36 long and $186.87 short against the pause.

Across all conditions, recovery issued 950 alerts, confirmed 424 restarts on paper and actually restarted 389 times. For example, in long interruption seed 6 the six trades ending February 9 totaled −$270. The last three skipped trades on February 15–17 totaled +$210 with two winners. None of that entered net. February 20 was the next opportunity and the first booked trade after confirmation.

Session `dd4db4d29f0144b786c1c64d7f787b2c` completed in 337.36 seconds. Its 1,485 markets produced 4,455 paths, 1,898,880 verified logical evaluations, 7,860 released and zero uncertain. The reader reconciled 211,252 booked fills across approaches.

## Proposed next work

Separate the two problems in the next prospective synthetic evaluation. Test opening-range boundaries learned from training alone against the fixed split, charging every extra proposal to the search adjustment. For monitoring, measure the delay to first alert on infrequent opportunities separately from the cost of restarting when drift has ended. Hold these results fixed as regression evidence. Use fresh seeds and predeclare the checks before testing a change.

## Use the portal

1. Open **Research → Market research** on the isolated Mac portal. Both studies have separate synthetic-only controls. No dataset or model is needed.
2. Choose **Discovery under changing conditions** or **Recovery after a pause**. Leave one seed selected and preview. Expect 44 or 45 comparisons respectively, zero model requests and no final assessment. Changing the repetition count clears the old confirmation.
3. Start the rehearsal. You can close the page and return through session history. The rehearsal always reports INCONCLUSIVE. The full study option uses a separate bank of 99 seeds. Repeating it would reproduce the same markets.
4. In Discovery, select a shifted condition in **Inspect discovery decisions**. Compare opportunities captured with the share of entries that were correct. Inspect the two trigger times separately in the paired outcomes.
5. In Recovery, select **Long · all · Mar 1** under **Inspect recovery decisions**. Expand **View trades**. The first six entries are booked, including the alert. Paper entries show a scheduled outcome and a blank booked amount. A confirmation requires three completed paper outcomes totaling above zero with at least two winners. The next scheduled entry can restart trading. A fit at month end clears the monitor.
6. Download the program ZIP for all decisions, fills and CSV rows. The two full studies ran in separate empty libraries. Their saved downloads are here. They add no sessions to the historical library.

## Design and interpretation

Each seed pairs daily shocks across the approaches within its own study. The price tape has 28 minutes on each of 599 synthetic sessions on the NQ calendar. A six-minute opening range defines the band. Prices move up at the trigger. The next open is the first possible capture, then a signed shock and any active drift arrive one minute later. A +4 or +10 label is drift after five ticks of stressed round-trip costs. Scheduled profits are hypothetical.

All searches retain the D34 order engine, evidence criteria, three holding periods and 2,160-test adjustment. The rolling fits use 11 or 23 training months, then a validation month. The four tests span January through April 2023, with the first session excluded in each validation and test month. A fifth fit records the terminal choice. A path can stay in cash and earn zero. The historical selector is unchanged.

A clean detection requires correct timing and direction on an active day, positive aggregate stressed net on captures and overall, and zero inactive or mistimed entries before expiry. Interruption trades are inactive. The shifted-band checks measure capture and entry precision directly. The noise check counts any trade. Wilson intervals are individual 95% bounds over seeds. The conditions share shocks and rolling windows. These checks give no joint guarantee.

Recovery fixes the 23-month, fourteen-proposal selection for all three approaches. An alert follows six executed trades with total stressed net at or below −$180. The monthly pause skips all subsequent opportunities until refit. Recovery observes skipped opportunities on the same session-flat schedule. It books none of their returns and starts a fresh six-trade window upon restart. Both monitors reset at each monthly fit. A trade can therefore occur after expiry even without an intramonth restart.

## Verify without rerunning research

Use Python 3.12 from the repository root. Retain the D34 preview and the offline review modules in tests.

```sh
(cd docs/autonomous_research/evidence/D35 && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python tests/review_qualification_resilience.py docs/autonomous_research/evidence/D35
.venv/bin/python -m pytest -q tests/test_qualification_resilience_review.py
```

The [offline reader](../../../../tests/review_qualification_resilience.py) checks seals, preview and policy identity, prior settings and session dates. It regenerates the daily shocks, tests evidence for selected rules, reconstructs observed entry and exit schedules, recomputes costs, drawdowns, pauses, confirmation dates and booked restarts, then checks CSV rows, paired changes, intervals and verdicts. Losing proposals have no full ranking in these archives, so the reader cannot independently rerank all candidates.

These synthetic markets have bounded shocks, fixed volume, no overlapping positions and a short list of impulse times. There is no historical confirmation or evidence of future trading results. No protected data, model request, trading, promotion or release was part of these runs.
