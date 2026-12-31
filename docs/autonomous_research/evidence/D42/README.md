# D42 · Priority 6.3 · Blinded advisor comparison

31 December 2026 · AAR-M22-003 · AT52 · **PASS for both readers. No accuracy advantage observed.**

[Predeclared cases](../../milestones/D42_blinded_advisor.md) · [Frozen protocol](protocol.json) · [First reservation](first-reserved.json) · [Second reservation](second-reserved.json) · [Verified responses](../../../../alphaquest/advisor_blind_v1.json) · [Portal view](comparison.png) · [Checksums](SHA256SUMS.txt)

## Result

| Measure | Local rules | gpt-6.3-astra |
|---|---:|---:|
| Correct classification | 24/24 | 24/24 |
| Correct primary finding | 24/24 | 24/24 |
| Exact supporting claim IDs | 24/24 | 24/24 |
| Required abstentions | 8/8 | 8/8 |
| Unnecessary abstentions | 0 | 0 |
| Consistent pairs | 12/12 | 12/12 |

There were **12 unique synthetic cases**, each shown twice with a different position and opaque ID. Neither reader received the verdict, preferred finding, answer key or the other's responses. The model received explicit precedence, cutoffs and citation instructions. The local comparator implemented the same rules from scratch. The table in the milestone served as a third, predeclared answer key. This was a test of applying a known rubric. Both readers reached its ceiling.

**Cases 1, 6 and 7 isolate ambiguity.** With the exit tail fixed at 81 thousandths, the timing tail moved from 79 to 81 to 82. Both readers first named exit, then withheld a primary cause while retaining rejection, then named timing. Each also withheld the classification when a required measurement was absent or the monthly counts contradicted each other. A known shortfall instead produced an insufficient-evidence verdict when no check had failed.

**Recommendation.** Keep fixed qualification and rejection logic local. The model had no unique successes here. A useful next experiment would ask whether a model can propose more informative follow-up tests within the same budget as a deterministic proposer. Use blinded synthetic cases with known hidden causes, score new information gained and unwarranted action, and freeze the comparison before any new grant. No change to the active historical advisor or selector follows from AT52.

## Inspect and verify

1. In **Research**, open **Blinded advisor comparison · Priority 6.3**. Expect PASS and 24 exact answers for each reader.
2. Expand **6 · Abstain** and **Claims and both answers**. The two IDs are D9 and S3. Both return reject, abstain and C. Compare with case 2, where the unavailable stressed result produces unknown, abstain and S.
3. Download the comparison and frozen protocol. The portal checks their identities and replays scoring without a request. The local verifier below accepts the downloaded comparison in place of the packaged JSON.

```sh
(cd docs/autonomous_research/evidence/D42 && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python scripts/evaluate_synthetic_advisor.py --blind --verify alphaquest/advisor_blind_v1.json
```

Expect receipt digest `56e6cb9cdc2c7e8354fd81cac1ebb1cd071bf611c638bfba120965a8efa98c33`. This checks the committed local observation and scoring, without a provider signature. Only the two request envelopes from the protocol went to the connector. The layout, answer key and results stayed local.

## Execution and checks

Commit 371f8bd froze the cases, comparator and protocol. Commit ac71b18 added symmetric scoring and the bounded runner. Commit 8b0790f pinned the observation, closed the two-turn grant and added portal readback. The two signed-in turns ran from 10:15:53 to 10:16:08 Singapore time with ordinary usage required and a 90% usage ceiling. Each reported 1,503 input and 268 output tokens, 3,542 total for the pair. No retries, repairs, paid fallback, tools, private data or historical research. Model decisions and protected access remain disabled.

Fifty focused checks passed. They cover missing and duplicated cases, remapped IDs, changed evidence, wrong verdicts, competing findings, false and missed abstention, stale approval, exhausted grants, blocked usage, D40 and D41 compatibility and Chrome readback. The temporary servers closed. The refreshed isolated Mac portal reopened both studies with 23 sessions unchanged, no POSTs during readback and byte-identical D42 downloads.

```sh
unset ALPHAQUEST_CODEX_CLI ALPHAQUEST_QUALIFICATION_SEED_LIBRARY ALPHAQUEST_DATA_DIR ALPHAQUEST_RESEARCH_SESSION_ROOT
export PYTHONPATH="$PWD:$PWD/build/aar-deps" ALPHAQUEST_TEST_BROWSER_CHANNEL=chrome ALPHAQUEST_PROP_WORKERS=1
.venv/bin/python -m pytest -q tests/test_advisor_blind.py tests/test_advisor_blind_browser.py \
  tests/test_advisor_study.py tests/test_advisor_study_browser.py \
  tests/test_qualification_advisor.py tests/test_qualification_advisor_browser.py \
  tests/test_codex_planner.py::test_block_before_prompt tests/test_codex_planner.py::test_wait_before_prompt \
  tests/test_codex_planner.py::test_no_keys_or_tools tests/test_codex_planner.py::test_stop_owned_cli_when_stdout_blocks \
  tests/test_codex_planner.py::test_cancel_before_dispatch_and_reject_foreign_turn \
  tests/test_codex_planner.py::test_stdio_protocol_without_network
```
