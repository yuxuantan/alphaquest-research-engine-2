# D30 · Qualification against cash and synthetic calibration

30 December 2026 · AAR-M21-001–005 · [AT36–40](../../08_acceptance_criteria.md) · [Protocol and fixture correction](../../milestones/D30_qualification.md) · [Checksums](SHA256SUMS.txt)

**Scope.** The offline selector, controls and evidence workflow are available for review. Every new execution documented here used generated prices. D29 remains previous development evidence. No historical 5.6 evaluation, protected sample, AI decision, account forecast, trading or release was authorized.

## Full synthetic calibration

[Run report](rates-report.png) · [Frozen preview](rates-preview.json) · [Sealed evidence](rates.zip) · [Integrity checks](rates-checks.json)

The selector met all five provisional interval checks. Session e72f9704842b45e9a668b765ae612a28 ran 99 seeds under each of six conditions. The isolated API worker verified 108,108 evaluations, released 1,188 and left zero uncertain in 27 minutes 44 seconds. No external requests or costs. The saved ZIP reopened byte for byte in Chrome after restart with research disabled.

| Generated condition | Invested in at least one month | Planted opportunities captured | Final fit chose cash | Observation |
|---|---:|---:|---:|---|
| Noise | 0/99 | — | 99/99 | No false positives in this generator. |
| Cost erased | 0/99 | — | 99/99 | A two-tick move failed after costs. |
| Weak continuation | 0/99 | 0/4,257 | 99/99 | All 99 missed. The conservative screen sacrificed sensitivity. |
| Strong continuation | 99/99 | 4,257/4,257 | 0/99 | All 99 detected and retained. |
| Temporary continuation | 99/99 | 2,178/2,178 | 99/99 | 2,079 additional entries after the signal disappeared. |
| Wide ranges only | 99/99 | 2,178/2,178 | 0/99 | 2,079 additional entries on days without the continuation. |

The individual upper limits for noise and cost trades were 3.74%. The individual lower limits for detection, retention and capture followed by cash were 96.26%. Each rate describes this generator. A non-cash final fit indicates retention of a decision to invest. The aggregate diagnostic does not require the same rule ID. The conditional case demonstrates why finding a profitable rule need not identify when it works. The temporary case shows the cost of waiting for a monthly refit. Never infer a future market false-discovery rate from these numbers.

The first seed repeats the workflow example and is counted only once. The 99-seed bank is development evidence. Reusing it to tune the thresholds would require a new version and fresh validation. For a prospective historical evaluation, decide the allowed window, control budget, time bound and interpretation before launch. Preserve the existing criteria and disclose prior access. Record weak-signal misses, regime specificity and time to stop as explicit concerns. No historical follow-up has started.

## Reproduce in Research

1. Open **Market research → Calibrate safeguards · synthetic only** in an enabled isolated library. No dataset is needed. Select one repetition to reproduce the [preview](calibration-preview.png), [report](calibration-report.png) and [ZIP](calibration.zip). The one-seed workflow takes about 16 seconds on the test Mac. Its verdict must be inconclusive. Use 99 repetitions to evaluate all five interval checks on the [full protocol](rates-preview.json).
2. In a fresh isolated library import [SYNTHETIC.csv](SYNTHETIC.csv) as one-minute MNQ, America/Chicago, 0.25 tick, $2 per point. Use metadata-only disclosure. Name it SYNTHETIC audit. In **Market research → Autonomous program → Qualification against cash**, choose January through June 2023, train through April, expanding training, $15,000 cap and 19 matched exposure controls. Confirm development access to this generated file and inspect the [preview](matched-preview.png). The experiment has no final reservation. Authorize the displayed 3,680 maximum evaluations. Close the tab if desired. The server must remain available until publication. No idle observation follows.
3. Return through **Research sessions** and inspect the [monthly decisions and candidate findings](matched-report.png). **Program ZIP** contains the [sealed JSON and CSV](matched.zip). JSON money and CSV paired_net_cents are integer US cents. CSV net_usd and portal totals use dollars. The new controls use the existing session API, queue, cancellation, Job history and downloads. The policy and complete budget are visible before start.
4. For a sparse counterexample use [PAIRED-SYNTHETIC.csv](PAIRED-SYNTHETIC.csv) in another fresh library with the same settings and **All six controls**. Expect 114 controls and cash in both months. The strength comparison is available because the fixture includes an aligned ESClose. It is omitted on the unpaired file. Changing controls, search inputs or inventory invalidates the old preview. Repeating the run in the same library also increases the counted variation burden.

## How selection works

**5.1 · AT36.** Each fit uses only earlier training sessions to propose and rank. The final prior month is reserved for validation. The first session of validation and of each outer test month is excluded. Validation can eliminate a variation. Rank survivors by their stressed lower bound, breaking ties by ID. Freeze before scoring the next month. Repeat from scratch each month and once at the end. Cash scores zero and wins unless a variation clears every requirement with a strictly higher score.

| Verdict | Reason |
|---|---|
| Reject | Drawdown over the declared limit or nonpositive stressed net with enough training or validation trades. |
| Inconclusive | Fewer than 30 training trades, 8 validation trades, 10 complete blocks or 5 trades in each opening range regime. |
| Research further | A weak adjusted result, concentration, instability, cost sensitivity or economic duplication. |
| Qualified for review | All candidate checks passed. The full procedure receives a separate verdict. |

The first applicable verdict takes precedence. Every reason is retained. One contract costs $2.50 per side for NQ or $0.50 for MNQ. Base uses one tick per fill, stress uses two. Training profit must survive the incremental cost of a third tick per fill. Include zero-trade sessions as zero. On nonoverlapping five-session sums, require a one-sided normal-approximation lower bound above zero and a fair-sign upper tail at most 0.05 after counting every planned variation plus prior development inventory. Incomplete trailing blocks are excluded from these two calculations alone. The [Bonferroni adjustment](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm) cannot repair invalid underlying tests. Short samples, serial dependence, adaptive designs and unrecorded trials limit interpretation. These are engineering screens.

Require positive profit in two of three chronological thirds including the last, a best trade below half of total net, and adjacent tested holding horizons retaining at least half of net. The first six morning bars define a range. Above the training median is active, otherwise quiet. Neither regime may lose more than half of overall net. Regimes are diagnostics and screening inputs. They do not suppress individual entries.

**5.2 · AT37.** Ten hypotheses allow a whole-number 6/2/2 allocation. Keep long impulse and short reversion as reference strategies and rotate four choices among compression, liquidity sweep, pullback, time of day, volume participation, swing structure and paired relative strength. Exploration balances three long and three short. Rank the five-minute centers by training net, drawdown and ID. Double the lookback from six to twelve for the two leaders. Challenge both the best and worst centers with the opposite side. Test 3, 5 and 7 minute holds. This is a bounded set of templates. A signal requires completed contiguous bars. The ordinary execution engine handles the next open, protective stop and deadline.

Compare each center with higher-ranked representatives before validation. Require eight common trades, similar direction, holding duration and active-regime share. A duplicate needs at least 80% overlap of side and near-identical entry and exit times, or 90% daily P&L correlation with at least 80% common traded sessions. A duplicate's three variations remain in the testing burden and cannot win. This comparison is within each fit. Across runs, inventory counts registered attempts and identifies exact rules, directional groups and identical nonzero daily training paths. Imported summaries cannot certify unknown research elsewhere.

**5.3 · AT38.** Each seeded control repeats proposal generation, training, comparison, validation and frozen monthly selection with the same budget. Reflect minute innovations, resample blocks of five minutes within sessions, replace the trigger minute, randomize the submitted direction, randomize the holding horizon or flip gross profit signs by session before deducting costs. The ES reference remains fixed. The matched case also measures a fixed-decision comparison on the observed invested days, including retained cash decisions. These controls stress different assumptions. For example, a sign flip preserves magnitude and exposure, while timing changes can alter whether a trade occurs. No exchangeability guarantee follows.

Each method retains seed, search trace digest, final selection, cash count, stress and base summaries. The observed path retains complete decisions, candidate findings, a final matrix and [DSR and PBO diagnostics](../D28/README.md). For the primary comparison count control totals at least as high as observed stressed outer net, add one and divide by paths plus one. The 19, 99 and 999 choices resolve 0.05, 0.01 and 0.001 respectively. A control tying cash counts against observed cash.

**5.4 · AT39.** The separate generated-data mandate accepts 1, 5, 19 or 99 seeds per condition. Each runs the same rolling monthly selector on 128 generated sessions with 32 bars per day. The generator keeps truth labels outside the selector. This tests the selector alone. The six control families are evaluated separately. Detection requires a planted long entry at 08:38 Chicago and positive stressed outer net. False positives count any invested month under noise or cost erasure. The five provisional interval checks use separate [95% Wilson intervals](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm) across seeds. Each false positive upper bound must be at most 5%. Lower bounds must reach 80% for strong detection, detection with a non-cash final fit and capture before decay followed by final cash. Only 99 repetitions can receive a rate verdict. Weak and regime-specific outcomes are reported separately. The deterministic generator and reused smoke seed limit external validity.

**5.5 · AT40.** The server freezes offline-qualification-v1, the source, dates, eligibility, trial count, limits, seed schedule, engine and control methods. The session preview also binds the inventory and optional reservation. A changed body, seal or engine blocks launch or settlement. Cancelled or expired work cannot count as successful qualification. An interrupted assessment retains the attempted grids and reports uncertain work. Existing D28/D29 verdicts are preserved.

A procedure can qualify for human review only with six or more outer months, at least three invested months, a selected final rule, positive outer stressed net, all six methods at 999 paths, upper tail fractions at most 0.05 and a fixed-exposure median strictly below the observed result with a tail at most 0.05. These provisional limits are implementation choices. Neither qualification nor calibration enables AI or trading. Only an eligible separate whole-file reservation bound before launch can support a subsequent one-time manual assessment. No final data was used here.

One local worker can reserve at most eight million logical evaluations. Each path reserves 60 per fit plus two per outer month, releasing two for each cash month. Preview rejects excessive work. The time limit can still expire before a large run completes. The full historical runtime and six methods at 999 paths each in one run have not been qualified. Limitations include the timing and volume assumptions, fixed intraday language, and concentration of planted signals in one long mechanism.

## Reconciled examples

* The one-seed [calibration preview](calibration-preview.json) reserved 1,104 evaluations. The [checks](calibration-checks.json) and session d78500a0b55a49268d2f393fd8e5a8b1 show 1,092 used and 12 released. No noise, weak or cost-erased rule was chosen. The persistent rule caught all 43 planted events. The temporary and conditional cases each caught 22 but also entered 21 times without a continuation. After the temporary move disappeared the June trades lost $525 in modeled friction before the following fit chose cash. This demonstrates a delay in responding to change.
* The [MNQ matched preview](matched-preview.json) and [checks](matched-checks.json) cover session 1ae9467cbd914e7e9f13aef3bb367f36. The three-minute long impulse buys at the 08:38 open and exits at the 08:40 close. Sum the generated changes over 22 May and 21 June sessions after removing each first session. The 1,249 gross ticks at $0.50 give $624.50. Deduct $2 per base trade or $3 under stress for $538.50 and $495.50. The search used 3,604 evaluations in about four seconds and released 76. Three variations cleared the final candidate screen. None of 19 matched searches equaled the observed stressed net. Both the search and fixed-decision tail fractions were 0.05. The procedure remained **inconclusive** with two outer months and one control method.
* The [paired preview](paired-preview.json), [ZIP](paired.zip) and [checks](paired-checks.json) cover a deliberately sparse series. Each month has one full morning at the start and one bar on remaining days. There cannot be enough training evidence. All 115 paths including the observed path chose cash. All six upper tails were 1. The procedure received **reject**. The 20,700 verified evaluations and 460 released evaluations sum to 21,160. The final endpoint refused access. The aligned synthetic ES column verifies admission and replay only.

## Verification

Run the focused checks from the checkout with local dependencies. Keep temporary libraries separate from operator data.

```sh
unset ALPHAQUEST_CODEX_CLI ALPHAQUEST_QUALIFICATION_SEED_LIBRARY ALPHAQUEST_DATA_DIR ALPHAQUEST_RESEARCH_SESSION_ROOT
export PYTHONPATH="$PWD:$PWD/build/aar-deps"
export ALPHAQUEST_TEST_BROWSER_CHANNEL=chrome ALPHAQUEST_PROP_WORKERS=1
.venv/bin/python -m pytest -q tests/test_qualification_policy.py tests/test_qualification_rules.py tests/test_qualification_controls.py tests/test_qualification_session.py tests/test_program_safeguards.py tests/test_sequence_discovery.py tests/test_strategy_sizing_contract.py
.venv/bin/python -m pytest -q tests/test_qualification_browser.py tests/test_program_safeguards_browser.py tests/test_research_program_browser.py tests/test_sequence_discovery_browser.py tests/test_market_research_browser.py tests/test_market_discovery_browser.py
.venv/bin/python tests/review_qualification.py docs/autonomous_research/evidence/D30
(cd docs/autonomous_research/evidence/D30 && shasum -a 256 -c SHA256SUMS.txt)
```

The [independent reader](../../../../tests/review_qualification.py) uses only the standard library. It checks policy and preview digests, seals, CSV counts and dollars, decision hashes, planted outcomes, tails and calibration intervals. It assumes the files in this evidence directory. Run without Python optimization so assertions execute. The restored browser sessions compared the original ZIP bytes after restart with new research disabled.

Rollback leaves the earlier catalogue, composition and nested workflows available. Stop new starts and allow any active session to settle before changing the engine. Retain the current reader and original archives for version-specific reports. A historical report never acquires a later policy's verdict.
