# D40 · Priority 6.1 · Read-only research advisor

31 December 2026 · AAR-M22-001 · AT50 · [Scope](../../milestones/D40_read_only_advisor.md) · [Readiness](../D39/review.json) · Source commits 82ab5d0 and 01fff2b

**The historical decision remains REJECT.** The advisor reproduced all 65 cash months and the final choice of cash. None of the final 30 variations qualified. The procedure made zero trades and tied cash at zero stressed net. All 999 matched randomized searches also tied. The failed cash and comparison checks are separate from the lack of invested months, five absent control families and missing final rule. These facts cannot establish how many genuine signals the search missed.

## Open a decision on the Mac

1. Under **Research**, open **D31 · Historical NQ qualification against cash · 65 monthly decisions**. In **Qualification against cash**, choose **Preview local evidence**. Review the counts, control coverage and the expandable exact summary. Cancel leaves the report alone.
2. Choose **Approve and explain locally**. Inspect **Why this decision**, **Failed checks** and **Missing evidence**. Expand any evidence label for the claim IDs and source fields. Assessment paths start at `session.records.assessment` in the report. Policy paths start at `session.night`.
3. Download the verified explanation and keep the original **Program ZIP**. Reopening the report requires another explicit local approval to produce an explanation. Downloads are separate files and the sealed archive stays unchanged.

Chrome on the isolated Mac checked 11 findings against 10 aggregate claims. The original D31 ZIP remained byte-identical before and after the explanation. Session count stayed at 23. The original report and explanation remain private. No new historical evaluation, final access, external request, trading or release occurred.

## Synthetic reproduction

[Preview](preview.png) · [Explanation](advisor.png) · [Generated Program ZIP](program.zip) · [Downloaded receipt](receipt.json) · [Checksums](SHA256SUMS.txt)

The demo uses generated flat MNQ minutes, January through June 2023. Only the two outer test months count. The expected outcome is zero trades, two cash months, zero stressed net and 19 matched ties. The 30 final variations lack evidence. The procedure itself fails the cash hurdle. The isolated session `d4864483c36e4ea397a522216ceb0658` produced those outcomes in 3.22 seconds with 3,600 verified evaluations, 80 unused, zero uncertain and zero external spend. A deliberate free-text instruction in the synthetic purpose tests that arbitrary input stays out of the advisor summary. This archive contains only the generated example.

From the repository root, use the original ZIP and the downloaded JSON in that order.

```sh
d=docs/autonomous_research/evidence/D40
(cd "$d" && shasum -a 256 -c SHA256SUMS.txt)
.venv/bin/python scripts/verify_qualification_advisor.py "$d/program.zip" "$d/receipt.json"
```

Expect a match with receipt digest `de9c9a1498ecf78b7dc4be8754e83fdeda568159f128f7671d048dbe2b26051b`. The verifier reconstructs the summary and exact wording from the supplied report. It assumes you trust that original ZIP. The portal additionally checks the catalogue, event history, sealed files and execution accounting. Recomputing a checksum over a shortened answer cannot make it pass.

## Verification and limits

```sh
unset ALPHAQUEST_CODEX_CLI ALPHAQUEST_QUALIFICATION_SEED_LIBRARY ALPHAQUEST_DATA_DIR ALPHAQUEST_RESEARCH_SESSION_ROOT
export PYTHONPATH="$PWD:$PWD/build/aar-deps" ALPHAQUEST_TEST_BROWSER_CHANNEL=chrome ALPHAQUEST_PROP_WORKERS=1
.venv/bin/python -m pytest -q tests/test_qualification_advisor.py tests/test_qualification_advisor_browser.py \
  tests/test_qualification_policy.py tests/test_research_program.py::test_program_stop \
  tests/test_qualification_session.py::test_qualified_limits_and_stop
```

Nine passed. The isolated browser reopened a saved qualification with starts disabled, cancelled once, approved once, expanded a citation and verified the download. A positive generated case remained INCONCLUSIVE. Tests also covered the inclusive tail boundary, missing or incorrect citations, duplicate findings, forbidden overrides, stale approval, altered archives and edited receipts. Temporary servers closed.

The portal uses deterministic local explanations. GET on `/api/research-sessions/{sid}/advisor` previews aggregate claims. POST requires strict boolean `approve_local` set to true and the matching `summary_sha256`. An optional structured `proposal` can reorder and highlight supported findings. The server verifies the complete set, original verdict, final choice and exact references before it renders any text. An invalid proposal fails without fallback. No model connector is active here. Only completed offline v1 development qualifications without a final reservation are supported.

**Next proposed increment** is a separate synthetic-only test of whether a model can prioritize the most informative evidence without changing the facts. Freeze cases and acceptance criteria before testing. Real requests and transfer require their own authorization. The historical selector, protected data and release remain outside this scope.
