# 01 · Project charter

**Owner and decision authority** — The AlphaQuest operator. The engineering assistant maintains the specification, implements approved increments and supplies verification evidence. AlphaQuest enforces policy. The model proposes investigations and explains evidence.

## Outcome

Given a mandate and approved data, AlphaQuest can discover a previously unspecified strategy, implement it through supported rules, investigate it, measure robustness and account fit, and explain its contribution to the operator's portfolio during an unattended overnight session. The operator can reproduce the work and see which independent checks remain. A valid night may end with no viable candidate.

| Goal | Observable outcome | Primary acceptance |
|---|---|---|
| G1 · Autonomy | Closing the browser leaves work running. The server recovers eligible work after restart within the original limits. | AT01–AT04, AT17 |
| G2 · Discovery | A thesis leads to an event study and an executable, versioned new strategy without hand coding. | AT07–AT11, AT17 |
| G3 · Research integrity | Search history survives rejection, selection is frozen, restricted information cannot guide search, and numeric claims resolve to checked artifacts. | AT04–AT06, AT12–AT14 |
| G4 · Economic feasibility | Matched account and portfolio evidence separates opportunity, costs, execution sensitivity and actual modeled receipts. | AT15–AT16 |
| G5 · Operator control | No unintended external actions, resource use stays bounded and the operator can stop, inspect or reject the work. | AT02–AT06, AT18 |
| G6 · Learning | Each session can avoid redundant experiments, record contrary evidence and measure productivity against a fixed baseline. | AT07, AT17–AT18 |

## Proposed first scope

Use approved, locally stored intraday NQ or MNQ minute history and session-flat registered strategies. Require synchronized ES or MES only for a strategy with that specific dependency and approved coverage. Any additional field, calendar, contract composition or feed needs verified support. The sample strategy may serve as a test fixture. Extend to tick-dependent investigations after the ordered-source and resource checks pass.

Start from an explicit operator launch with an eight-hour target. Add opt-in recurrence after reliable manual sessions. The platform may research automatically across the permitted stages. It must return a precise blocker and continue independent work if an external attestation or unsupported capability prevents advancement. The model never represents itself as the reviewer.

## Success and failure

Release requires the [acceptance matrix](08_acceptance_criteria.md) including multiple unattended runs, zero unauthorized observations, no budget overcommitment, no production actions and no unsupported numerical claims. A negative result is useful if the declared search completed. Interrupted, invalid and evidence-limited runs must remain distinguishable from a completed negative search.

Longer term, compare cost per genuinely distinct hypothesis, review time, valid rejection rate on controls, prospective degradation, incremental cash and downside against matched human-led research. Keep failed and abstaining runs in denominators. Report missing observations separately. A count of profitable-looking discoveries is never a success target.

## Boundaries

No broker connectivity, production desktop control, live orders, account purchases, production study changes, automated paper attestation, provider certification or capital approval. No self-modifying engines, arbitrary generated programs, unrestricted local or web access, new trading simulator, second result database, portal rewrite, model training or guarantee of profitability. Personal-capital optimization and unrelated markets require a later scope decision.

## Change control

Before implementation, the operator reviews the draft and records the approved scope. Each task names an objective, owner, verification and exclusions. An implementation detail within the contract may proceed under the approved milestone. A change to scope, access, data role, numerical meaning, approval authority, budget class or graduation criteria requires a recorded decision before dependent work. Preserve earlier policy versions and outcomes. Add a proposed change to the decision log with motivation, affected tasks, alternatives, new evidence required and rollback implications. Recheck the affected goals at each milestone exit.
