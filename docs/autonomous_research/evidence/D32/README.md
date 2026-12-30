# D32 · Priority 5.7 detection power

31 December 2026 · AAR-M21-007 · AT42 · [Prospective design](../../milestones/D32_detection_power.md) · [Preview](study-preview.png) · [Results](power-report.png) · [Sealed export](power.zip) · [Checksums](SHA256SUMS.txt)

**RESEARCH FURTHER.** The offline selector avoided all noise trades and detected every strongest persistent signal. Both weakest-signal checks failed. It also missed every conditional signal and kept trading for at least one month after each expiry. Priority 6 stays deferred. The selector, rejection rules and [D31 historical verdict](../D31/README.md) remain unchanged.

## What the selector detected

Each cell counts paths with a correct-side 08:38 trade on a planted day and positive total stressed net on those trades. Parentheses give individual 95% Wilson intervals across 99 seeds. The rows show expected net ticks for an on-time entry after five ticks of round-trip costs. The same shock and opening width apply across the 13 conditions within each seed.

| Persistent signal | Long continuation | Short reversion |
|---|---|---|
| +1 tick | 0/99 (0–3.7%) | 0/99 (0–3.7%) |
| +3 ticks | 72/99 (63.2–80.5%) | 65/99 (55.9–74.3%) |
| +5 ticks | 84/99 (76.5–90.6%) | 76/99 (67.5–84.0%) |
| +9 ticks | 99/99 (96.3–100%) | 99/99 (96.3–100%) |

* **Noise.** Zero trades in 99 markets. The upper bound of 3.7% met the 5% limit. Always holding cash also produces zero noise trades, but misses every signal.
* **Strong.** Both lower bounds exceeded 80%. The selector captured all 7,821 opportunities per direction.
* **Weak.** Neither lower bound exceeded the noise upper bound. In both directions the five-minute reference rule cleared both adjusted training tests in zero of 396 rolling fits. Only 35 long and 22 short fits were positive at the severe cost setting. A +1 tick expectation after stress becomes −1 at that setting. These overlapping checks do not identify a single cause.
* **Conditional.** No entries across 3,954 wide-opening long or 3,867 narrow-opening short opportunities. The always-available reference strategies also trade outside their profitable regime. Only one long and two short training fits cleared both adjusted tests. The selector did not receive the planted regime labels.
* **Expiry.** Every path captured the signal before expiry. Across long paths there were 1,965 trades after expiry, averaging −$513.89 per path. Cash returned after one monthly refit in 96 cases and two in three cases. Short paths made 2,178 post-expiry trades, averaging −$538.89 per path. All 99 returned to cash after one refit. Across the entire test, including those losses, 93 long and 99 short paths finished positive. A detection need not imply profitable full-window trading.

The noise and four extreme-strength checks alone determined the verdict. Intermediate signals, conditional results and expiry costs are descriptive. The estimates apply to these paired synthetic conditions. Neither 1,287 markets nor the overlapping monthly fits are independent observations of a real market. The D31 cash result remains compatible with several explanations, including a lack of signals or insufficient sensitivity.

## Inspect and reproduce

1. Read the [frozen preview](power-preview.json) and [readiness](power-checks.json). Open the [report screenshot](power-report.png) or extract [power.zip](power.zip). The CSV has an assessment row and 1,287 path rows. In the JSON follow `session.records.assessment.calibration` for the five decisions per path. Each includes a freeze hash and the selected ID or cash. The first four include indexed fills. The terminal fit has no forward test. Monetary outcomes use cents except CSV `net_usd`.
2. To try the workflow, open **Research → Market research → Detection power · synthetic only**. No dataset is required. Select **Rehearsal**, preview 13 markets and at most 4,004 evaluations, then start the rehearsal. It uses its own seed namespace and always reports INCONCLUSIVE. Close the browser and reopen the saved session to inspect the result and downloads.
3. **Full study** previews 99 seeds, 1,287 markets and at most 396,396 evaluations. The retained study used the default 3,600-second limit in an isolated test library through the normal session API. It is separate from the Mac historical library. Repeating this bank reproduces the experiment and cannot add independent evidence. Session IDs, timestamps and seals can differ.

Run these read-only checks from the repository root. They require Python 3.12 and the adjacent D30 preview.

```sh
(cd docs/autonomous_research/evidence/D32 && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python tests/review_qualification_power.py docs/autonomous_research/evidence/D32
```

The [independent reader](../../../../tests/review_qualification_power.py) verifies the preview, source and report hashes, D30 selection settings, seed order, work totals, CSV and all 42,672 fills. It reconstructs the daily shocks and active dates from the saved calendar, tests the observed winning schedules, calculates costs, drawdowns, five-minute reference training and validation outcomes, adjusted tests, expiry delays, intervals and verdict. The archive retains decision digests and aggregate verdicts. It cannot independently reconstruct the entire candidate ranking from these digests.

## Execution and limitations

The protocol was committed in `13a9f2b` before evaluation. The full study ran once in 108.70 seconds. Of 396,396 reserved evaluations, 390,410 were verified and 5,986 released for cash decisions. Zero uncertain, zero requests to providers, no historical input or final access. Each generated path considered 150 variations over five fits. The 2,160-test adjustment fixes the prior D31 reference burden, independent of local research inventory.

The synthetic clock spans 341 sessions and 9,548 minute bars per path. An 11-month training period and one validation month roll forward to each test month in January–April 2023. Validation and test each omit the first session. A single timed move, constant volume, limited shock sizes and flat prices afterward simplify the task. Correct entries and the reference rule observe the same outcome for all three holding periods. The study cannot establish performance on less predictable paths, historical edge or readiness for automation.

The worker reuses native outcomes for identical intraday patterns within one study only. Two rehearsal cases reproduced every decision and result of uncached native execution. Focused checks cover cancellation, incomplete banks, malformed and altered starts, no-release behavior, legacy calibration, sealed downloads and Chrome readback after restart. The full report also reopened with starts disabled and the original ZIP unchanged.

**Next proposal.** Before changing any threshold, specify which minimum signal should survive severe costs. On a new, locked bank, measure how many signals the rule set can represent, how often each screen eliminates them and how quickly the procedure stops trading once they disappear. Keep a noise control and cash comparator. Preserve this bank for regression checks only.
