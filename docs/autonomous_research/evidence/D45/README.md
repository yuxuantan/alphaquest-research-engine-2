# D45 · Priority 6.4 · Signed-in research planning comparison

31 December 2026 UTC · AAR-M22-004 · AT53 completed. **NO ADVANTAGE under the frozen rule.** Keep deterministic planning and decision authority local.

[Prospective D43 design and targets](../../milestones/D43_research_planning.md) · [Frozen protocol](../D43/protocol.json) · [Separate approval](approval.json) · [Saved responses and comparison](../../../../alphaquest/planning_signed_v1.json) · [Research view](comparison.png) · [Checksums](SHA256SUMS.txt)

## Where the model helped

| Bank | Local correct stops | Model correct stops | Local experiments | Model experiments | Local bits per experiment | Model bits per experiment | Gain |
|---|---:|---:|---:|---:|---:|---:|---:|
| Primary | 11/12 | 12/12 | 32 | 32 | 0.728301 | 0.759551 | 4.29% |
| Confirmation | 12/12 | 12/12 | 34 | 33 | 0.724340 | 0.746290 | 3.03% |

Each bank had one model win, eleven ties and zero model losses. Neither planner made a premature or false claim or spent a diagnostic on a test eliminating nothing. The model made every required decline. The local planner missed one supported cause. Both banks met five of six requirements. Both missed the prespecified 5% efficiency gain. The primary and confirmation gates stand independently. There is no pooled override.

* P6 began with six candidates. The local sequence of block, delay and fees left two causes for log2(6/2) bits. The model split before selection, tested a time block and replicated selection bias at 34 ppm. It earned log2(6) bits, exactly one additional bit at the same total cost. Primary totals were 23.305634 and 24.305634 bits.
* W6 began with four. After the fee test the model purged overlaps, leaving noise. The local rule also tested a time block. Both earned two bits. Confirmation totals were 24.627562 each, so the gain is 34/33 minus one.

These results show small gains in particular constructed cases. The sample is small, symptoms may provide clues, the comparator optimizes the next split and the signatures are deterministic. The conditional replication tails are constructed inputs. The study does not estimate market performance, real research throughput or statistical generalization. Further work could compare a deeper deterministic search on fresh noisy cases. Do not tune or rerun these banks for another verdict.

## Execution and verification

The design and key were fixed at 27e95e8, the scorer and runner at a1dfbad, and the separate permission at ef9ab6d. The D43 protocol's zero authorized turns describe the original offline demonstration. D45 separately authorized the single comparison. Approval digest `2388e2c2ba0c63eae0c09fc53d60ccd7ee9bd40d1fe3c78f44f9dbf528b8370e` was bound for one process only. The command remains closed. Recorded gpt-6.3-astra ChatGPT sign-in, included usage required, 90% ceiling, no repairs, retries, external tools or paid fallback. Five primary turns and five confirmation turns from 03:21:14 to 03:22:07 UTC used all ten requests. Reported 12,263 input and 1,234 output tokens, 13,497 total. No grant remains.

Only the closed synthetic request for each round went to the isolated connector. It saw no key, repository, historical data, prior bank score or competing trajectory. The [first reservation](01-reserved.json) and [last attempt](10-attempt.json) bracket ten separate reservations and sanitized answers. Their content is preserved with LF line endings. Readback verifies a pinned local observation and reconstructs the exact requests and scores. It has no provider signature.

1. Open **Research → Research planning results · Priority 6.4** in the [isolated Windows environment](../D43/README.md). Expand each set to inspect P6 and W6. The original offline demonstration remains available separately.
2. Download the verified planning comparison. Expect digest `0a18aacca683de0779b655a623d0fee7dd452fc8faade853c6bdf36fd33d328a`. Substitute the downloaded path in the first command below.
3. From the root use the D43 Windows test environment, fresh pytest temporary directory and Chrome. Verification is entirely offline.

```powershell
& $p scripts/evaluate_research_planning.py --verify-result alphaquest/planning_signed_v1.json
& $p -m pytest -q tests/test_planning_result.py tests/test_planning_study.py tests/test_planning_study_browser.py
```

The D43 test command plus `tests/test_planning_result.py` passed 72 checks, including sealed D40–43 compatibility, independent sums, request replay, refusal of changed evidence and GET-only Chrome readback with a byte-identical download. The earlier D43 control and receipts are unchanged. No historical research, protected access, live deployment or release. No persistent server.
