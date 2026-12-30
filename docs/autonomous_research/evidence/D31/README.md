# D31 · Priority 5.6 historical evaluation

30 December 2026 · AAR-M21-006 · AT41 · [Frozen plan](../../milestones/D31_historical_qualification.md) · [Independent checks](../../../../tests/review_historical_qualification.py)

**Research verdict — REJECT.** The procedure chose cash throughout. All randomized searches also chose cash throughout. Neither the observed procedure nor the randomized controls demonstrated an advantage over cash. The final fit contained no eligible rule. Historical AI decisions remain deferred.

**Operational result — complete.** The existing Mac portal processed one authorized program under the same engine and selector as [D30](../D30/README.md). The saved protocol and preview preceded the start. The worker finished in 1,276.92 seconds with 3,960,000 logical evaluations verified, 130,000 released for unused monthly tests and zero uncertain. No observation period, recurrence, provider request, final reservation, phase simulation or release. The private artifacts remain outside version control.

## Interpretation

The 65 monthly decisions and final refit cover 660 proposed grids and 1,980 candidate evaluations. These reuse overlapping data and only 30 distinct rule designs across eight families. The inventory moved from 60 to 720 grids. Controls stay outside it. The prior 180 variations plus the 1,980 planned variations determined the testing adjustment.

The observed search and all 999 matched searches tied at zero, so the inclusive upper tail was 1.000. The fixed-exposure comparison also tied because there were no invested dates. The 999 search trace digests were distinct. Their final best validation scores took 540 different values. This rules out identical saved searches as an explanation for the tied decisions. Randomized searches are conditional on the same price history and the assumptions of the sign control.

The rejection follows the predeclared rule requiring positive stressed net. The procedure also lacked invested months, qualifying controls and an eligible final rule. The single control method could never support a positive qualification. The two historical procedures used the same last 12 test months, but their families, budgets and selection rules differ. Comparing them cannot identify a causal effect of any one change. There is no known count of true signals in historical data. Misses, response to decay and regime specificity require independent known-signal tests.

**Next proposed work.** Measure detection power using a new, locked bank of generated signals with different sizes, directions, active regimes and expiration dates. Include an always-cash baseline. Check how often the procedure captures a signal and how long it continues trading after expiry. Keep this history out of threshold tuning. New policy revisions would require fresh evaluation. No further launch is scheduled.

## Inspect without running research

In the isolated Mac portal, open **Research → D31 · Historical NQ qualification against cash · 65 monthly decisions**. Review the candidate table separately from the procedure verdict. The last row is a refit without an outer test. The matched results include the repeat-search and fixed-decision comparisons.

The ignored local directory `build/nq-h1-2023/d31` contains the protocol snapshot, prior and subsequent inventories, preview, authorization, accepted session, portal screenshot, readiness, sealed downloads and verification outputs. Open `evaluation.html` for the year and cost controls, common D29 months and screening counts. Use `months.csv` for the 65 decisions, `candidates.csv` for individual reasons and `trials.csv` for the path comparison. `program.zip` is the original portal export. The adjacent D29 exports are needed for the overlap check.

Run from the checkout. The checks below read saved evidence only. They never submit a session.

```sh
.venv/bin/python -m pytest -q tests/test_historical_qualification_review.py
.venv/bin/python tests/review_historical_qualification.py build/nq-h1-2023/d31
(cd build/nq-h1-2023/d31 && shasum -a 256 -c SHA256SUMS.txt)
(cd build/nq-h1-2023/d29 && shasum -a 256 -c SHA256SUMS.txt)
```

The standard-library reader checks the D30 policy reference, preview and report seals, source identity, inventory, window ordering, embargo dates, proposal rotation and training-based changes, decisions, reported eligibility, cash, cost arithmetic, final training matrix, DSR, PBO, seed coverage, saved progress hashes, fixed-schedule sign comparisons, tail fractions and work totals. The reader checks saved aggregates and available hashes. It does not recreate every fill, recover unrecorded external research or independently regenerate the adaptive control searches. Source gaps remain subject to ordinary execution guards. The original historical archives remained byte-identical.
