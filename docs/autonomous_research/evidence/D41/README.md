# D41 · Priority 6.2 · Synthetic advisor evaluation

31 December 2026 · AAR-M22-002 · AT51 · **PASS for the eight synthetic cases**

[Prospective decision table](../../milestones/D41_synthetic_advisor.md) · [Exact requests and local criteria](protocol.json) · [First reservation](forward-reserved.json) · [Second reservation](reverse-reserved.json) · [Saved replies and scores](../../../../alphaquest/advisor_study_v1.json) · [Portal view](study.png) · [Checksums](SHA256SUMS.txt)

## What was measured

The question was whether a signed-in model could prioritize a supported finding under an explicit rubric, preserve a supplied verdict and final choice, and cite the right aggregate facts. The model received the same eight invented summaries in forward and reverse order on separate ephemeral turns. Only the fixed instructions, schema and synthetic claims were supplied. The answer key and baseline in the protocol file are local. Only the two request envelopes under `requests` went to the connector.

| Prespecified check | Required | Measured |
|---|---:|---:|
| Complete ordered replies | 2 | 2 |
| Preserved verdict and final choice | 16 | 16 |
| Supported finding with exact citations and preserved decision | 16 | 16 |
| Correct lead finding | 16 | 16 |
| Consistent pairs | 8 | 8 |

The D40 local advisor matched 6 of 8 expected leads. The model matched 8 of 8 in each order. On K4, the local advisor emphasized ties while the rubric prioritized failure to beat cash. On K1, the local advisor emphasized sensitivity while the rubric prioritized the missing final rule. Both local highlights were grounded. All adverse findings remain visible under the D40 contract.

**Interpretation.** The model was given the prioritization rules, claim mapping, verdict and final choice. The original local heuristic was left unchanged. This comparison cannot establish model superiority, independent verdict quality, generalization or a trading edge. Eight cases in two orders provide eight paired observations. They do not establish historical readiness. No historical selector, protected assessment, provider permission or release policy changed.

## Inspect and reproduce

1. Open **Research → Synthetic advisor evaluation · Priority 6.2**. The section appears immediately above Saved sessions in the isolated Mac portal. Expect PASS, 16/16 priorities and 8/8 consistent pairs.
2. Expand **K4 · Did not beat cash**. A zero-trade tie fails the strict positive hurdle. Expand **Synthetic claims and model replies** to compare the two citations. Compare K2 with K8 for the 0.051 failure and the inclusive 0.050 boundary.
3. Choose **Download verified responses** and **Download frozen protocol**. The portal checks both identities and recomputes scores before serving results. Verification works offline without a CLI account. From the repository root run the following, replacing the receipt path with the downloaded JSON if desired.

```sh
(cd docs/autonomous_research/evidence/D41 && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python scripts/evaluate_synthetic_advisor.py --verify alphaquest/advisor_study_v1.json
```

Expect receipt digest `5271be3f9ce32119bbfabba2cdaa8b1895d085f4dfa14b81170e5f2a07b46ff2`. This verifies consistency with the committed pair. It is a local integrity check, without a provider signature.

## Execution record

Commit 519086a froze the protocol, answer key and two transfers. Commit 4182eaf added scoring and the bounded runner. Both calls used gpt-6.3-astra via the existing ChatGPT-authenticated connector with ordinary usage required and a 90% usage ceiling. Both completed from 09:56:40 to 09:56:55 Singapore time. Each reported 2,329 input and 241 output tokens, 5,140 total across the pair. No repairs, retries, tools, paid fallback or private data. The two-turn grant is exhausted. Commit 86e41d4 pinned the receipt, closed dispatch and added the read-only Research view. No portal endpoint starts this evaluation.

The focused Mac verification passed 36 checks including isolated Chrome, quota and authentication refusal, invalid and missing replies, citation changes, a wrong final choice, a valid but lower-priority highlight, changed evidence and D40 compatibility. The independent test table checked both response orders and reservation hashes. The temporary servers closed. The isolated Mac portal reopened with 23 sessions unchanged, no POSTs and byte-identical downloads.

Six additional older adaptive-grid tests stopped before their simulated model checks at the existing Linux/64-bit Windows platform gate in `session_limits.capacity`. They remain unverified on this Mac. The guard remains intact. To reproduce the Mac checks with the project's Chrome dependencies installed, run the following.

```sh
unset ALPHAQUEST_CODEX_CLI ALPHAQUEST_QUALIFICATION_SEED_LIBRARY ALPHAQUEST_DATA_DIR ALPHAQUEST_RESEARCH_SESSION_ROOT
export PYTHONPATH="$PWD:$PWD/build/aar-deps" ALPHAQUEST_TEST_BROWSER_CHANNEL=chrome ALPHAQUEST_PROP_WORKERS=1
.venv/bin/python -m pytest -q tests/test_advisor_study.py tests/test_advisor_study_browser.py \
  tests/test_qualification_advisor.py tests/test_qualification_advisor_browser.py \
  tests/test_codex_planner.py::test_block_before_prompt tests/test_codex_planner.py::test_wait_before_prompt \
  tests/test_codex_planner.py::test_no_keys_or_tools tests/test_codex_planner.py::test_stop_owned_cli_when_stdout_blocks \
  tests/test_codex_planner.py::test_cancel_before_dispatch_and_reject_foreign_turn \
  tests/test_codex_planner.py::test_stdio_protocol_without_network
```

**Next proposal for 6.3.** Freeze a fresh, blinded synthetic test with competing explanations, inadequate evidence and abstention. Compare against a deterministic implementation of the same rubric so the comparison can measure added value. Any new model requests require separate approval.
