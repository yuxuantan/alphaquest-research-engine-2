# D43 · Priority 6.4 · AAR-M22-004 · AT53

31 December 2026 UTC. Prospective synthetic pilot after the AT52 tie. The operator authorizes implementation, offline checks and local commits only. No provider requests, credentials, historical work, protected inputs, trading, release or push. The D25 waiver stands. Deterministic qualification retains authority.

## Question and shared task

Can a planner resolve more uncertainty per follow-up experiment without increasing errors or abandoning opportunities? Both planners receive only invented symptoms, the surviving equally weighted explanations and their predicted binary results, their own ordered observations, remaining options and identical instructions. One closed action per active ID in input order per round. No cross-reader feedback, case key, future observation, prose or tools. Fresh context per round. First finish the primary bank, then start an unseen confirmation bank without feedback, tuning, reruns or selection. Each bank has 12 distinct cases. The local keyed file is public for audit, so blinding is at the planner interface. It depends on isolated execution without repository access. The banks are constructed examples, not random population samples.

Each case starts with an apparent development advantage that failed a later check. L is timestamp leakage, C underestimated costs, R regime dependence, D duplicated samples, S selection bias, N noise. A signature predicts whether each diagnostic reproduces the failure (1 yes, 0 no), in order **lag** the signal, raise **fee**, hold out a time **block**, **purge** overlapping observations, **split** before selection. These idealized perfect conditional predictions define the simulator. They do not claim empirical identification. Retain matching signatures. Only the selected outcome is revealed. Charge one unit per distinct diagnostic, at most three, plus one reserved unit for **replicate** on fresh synthetic observations of a unique non-noise survivor. No further experiments after replication. Up to five decisions including a terminal action. Unused units expire. No replacement of skipped cases or borrowing across IDs. Equal experimental computation and decision counts, without a claim of equal inference FLOPs or latency.

Stop with **decline** on noise, an unsplittable set, ambiguity after three probes or a failed replication. Otherwise continue if a split or replication is still possible. Name a positive cause only after its own successful replication. An unsupported name ends the case and counts as premature even when lucky. Retain incorrect names separately. A non-splitting probe consumes budget even if declining was possible.

## Independent locked key

The local fixture in `alphaquest/planning_cases_v1.json` records the initial alternatives, symptoms, signatures, truth and withheld replication tails. Below are the independently specified terminal targets and an example identifying diagnostic subset (any order). The dash means decline. Replicate after identifying a single positive cause, even if its tail will fail. No replication for observational aliases or N. The witnesses illustrate achievable resolution and are never supplied to either planner.

| Primary | Truth | Witness | Tail ppm | Target | Confirmation | Truth | Witness | Tail ppm | Target |
|---|---|---|---:|---|---|---|---|---:|---|
| H7 | L | lag, purge | 70 | L | X8 | C | fee, block | 140 | C |
| Q2 | N | lag, block | | – | J4 | R | split, lag | 201 | – |
| B9 | C | fee | 200 | C | W6 | N | purge | | – |
| T4 | S | S/N alias | | – | A3 | L | lag, split | 80 | L |
| V1 | D | purge, lag | 201 | – | Z7 | S | split | 200 | S |
| K8 | R | block | 90 | R | E2 | D | D/L alias | | – |
| M3 | N | N/S alias | | – | F9 | R | block, fee | 10 | R |
| P6 | S | split, block | 34 | S | Y5 | L | purge, fee | 560 | – |
| U5 | L | lag | 810 | – | G1 | N | N/S alias | | – |
| C7 | D | purge | 110 | D | R8 | D | purge, block | 90 | D |
| N2 | R | block, fee | 45 | R | I6 | C | fee | 320 | – |
| S9 | C | fee, split | 270 | – | O3 | S | split, purge | 130 | S |

Precharge both planners × 24 cases × five possible non-null replication targets plus ten earlier simulated looks. The family is 250 even on early stopping. Use one inclusive Bonferroni threshold of 0.05/250 or 200 parts per million. No selection on the replication sample, discarded trials, repeated looks or replacement of failed tests. A diagnostic is a deterministic partition with no significance claim. Replication tails are fixed test inputs. This exercises multiplicity accounting and cannot estimate statistical calibration.

## Comparator, scores and decision

The local rule maximizes one-step expected Shannon information under the stated uniform prior (most balanced binary split), breaking ties by the fixed menu order. Recompute after each observation, replicate when eligible and apply the same stopping rule. No truth, witness, case lookup or future tail enters this rule.

Record every action and compatible set. Sum log2(before / after) over probes. Replication contributes zero cause bits and costs one experiment. Report total bits divided by total experiments, zero if none. Report per case and per bank. Unnecessary experiments are probes eliminating nothing. Also show the gap from the shortest possible path to the same full information, computed after play. Count false discoveries (named cause differs from truth), premature claims (no matching passing replication), missed opportunities (positive target not named with support), unnecessary early declines (more evidence available), appropriate stops (correct, justified terminal decisions with no further useful step), and required declines. Pair by case. A win requires more bits or, at equal information, fewer experiments. Keep losses and ties.

Require in **each** bank at least 5% higher aggregate bits per experiment with strictly positive improvement, no fewer total bits, more paired wins than losses, all 12 appropriate stops, zero false discoveries, premature claims or misses, and no more unnecessary probes than the comparator. Compare unrounded scores. A tie or failed gate gives no demonstrated advantage. No pooled rescue, threshold changes or statistical superiority claim. Missing transport is incomplete. Invalid, repeated, foreign, missing or reordered actions fail the batch and end evaluation. Never repair, retry or score a partial comparison as a win. A scripted control or local-only run cannot establish model value.

## Delivery and authority

Demonstrate the primary local trajectory and a negative control in Research with downloadable verified evidence. Keep the confirmation results out of the demonstration. Check adaptive branching, no future leakage, budgets, stopping, exact boundary, invalid output and tampering offline. Freeze implementation and scoring in Git before any real comparison. A separate grant must specify model, authentication, transfer, usage, request cap and retry policy. The design allows at most five ephemeral batched turns per bank, ten total, without retries or paid fallback. There is no dispatch authority in this milestone.
