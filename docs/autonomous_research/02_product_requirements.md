# 02 · Product requirements and user journey

All requirements below are proposed for the normal portal. The operator is the person responsible for research resources and any subsequent capital decisions.

## Tonight

Open **Research → Autonomous sessions → New session**. Select a saved mandate or draft one. An example objective is “Investigate intraday NQ reversals that diversify the approved continuation portfolio under LucidFlex 50K assumptions.” The objective is descriptive. The reviewed form controls permissions.

| Form section | Required behavior |
|---|---|
| Objective and feasibility | Specify market, strategy families, forbidden behavior, trading window, order types, frequency or risk constraints, benchmark and what qualifies for the requested shortlist. Missing economic limits yield descriptive economics only. |
| Data | Choose approved dataset versions, calendar and linked series, visible development sessions, sealed validation plan and excluded dates. Show access history, provenance gaps and coverage conflicts before Start. |
| Methods | Select permitted features, rule templates, maximum complexity, grid limits, stress and selection policies. Set an optional portfolio reference with its as-of date and contents. |
| Limits | Choose end time and zone, worker maximum, experiment and backtest counts, memory and disk limits, minimum remaining disk, AI call/token/USD caps and shortlist maximum. No provider calls unless configured and authorized. |
| Privacy and review | Show outbound field groups, provider, policy versions, external-source permissions and human-only steps. No automatic release of restricted sessions. |

**Preview** shows exact counts for fixed work, conservative bounds for adaptive branches, proposed costs, unavailable studies and any consequences for existing jobs. A missing critical bound prevents launch. The operator approves a maximum envelope. A later change requires a new revision and preview. Normal in-envelope tasks need no additional interaction. Existing exact-count confirmation requirements remain in force, see [architecture](04_target_architecture.md).

## During the session

The session detail shows status, time remaining, committed and spent resources, current task, child jobs, failures, rejections and the next intended action. The same session is reachable from Job history. Refreshing or reopening is read-only. **Stop** closes admission immediately and shows draining work. A blocked branch lists the prerequisite and leaves unrelated permitted work runnable. The machine and portal process must be available. No browser, open chat or desktop automation is required.

## In the morning

Open **Research → Sessions → Report**. Lead with the outcome, comparison to mandate and the most important unresolved concern. Provide links to the exact study, configuration, trials and evidence. Keep methods, policy snapshots and all failed experiments expandable. Export a local report, machine-readable manifest, experiment CSV and checksummed archive using the existing report infrastructure. No automatic message or upload.

### Example of a valid report layout

*Hypothetical illustration, no run has been performed.*

> **No candidate met the requested economic evidence standard.** Of six proposed ideas, two repeated old work, three failed the development screen and one needs independent mechanics review. The remaining idea describes a reversal after a failed breakout. No protected period was read. The account model could not be applied to an unconfirmed strategy.

| Report panel | Required evidence |
|---|---|
| Session | Mandate revision, timestamps, termination reason, incomplete branches, source coverage, model and code identities |
| Funnel | Proposed, duplicates, admitted, executed, reused, rejected, inconclusive and retained counts by stage, with denominators |
| Candidate | Thesis, contrary evidence, causal rules, parameter provenance, benchmark, net costs, sample, temporal stability, stresses and missing tests |
| Economics | Account profile and sizing, horizon, model assumptions, cash, downside, portfolio overlap, comparable baseline and prescribed limits |
| Audit | Decisions and reason codes, artifact hashes and links, access history, budget reservations, actual use and unresolved costs |
| Follow-up | Exact next human check, independent assessment or new development experiment. A prior report is immutable. |

Candidate actions open a saved source, compare with a baseline, propose a new mandate or request a human review. The operator may reject or annotate. A new revision retains the original evidence and prior access.

## Requirements register

| ID | Product contract | Delivery | Test |
|---|---|---|---|
| R01 | Create, preview and freeze a mandate with explicit data roles and limits | M1 | AT01 |
| R02 | Execute without an open browser, enforce limits, stop and recover | M1 | AT02–AT03 |
| R03 | Publish reproducible summaries and read-only evidence links | M1–M8 | AT04 |
| R04 | Plan experiments from approved summaries through bounded model calls | M2 | AT05–AT06 |
| R05 | Search earlier findings and record sourced, falsifiable hypotheses | M3 | AT07 |
| R06 | Evaluate causal events against matched baselines before full implementation | M4 | AT08–AT09 |
| R07 | Compile and verify supported strategy specifications | M5 | AT10–AT11 |
| R08 | Track the full search and assess a frozen procedure without selection leakage | M1–M6 | AT12–AT14 |
| R09 | Assess phase economics and portfolio contribution within existing admission rules | M7 | AT15–AT16 |
| R10 | Run the complete loop, recover, abstain and enable opt-in recurrence | M8 | AT17–AT18 |
| R11 | Preserve operator control, historical reports and production isolation | All | AT02–AT06, AT11, AT18 |

## Product distinctions

Show **Exploratory**, **Needs independent review**, **Inconclusive**, **Rejected**, **Historically qualified under policy …** and **Eligible for paper review under policy …** as evidence states with their original owners. Separate session status, candidate evidence and operator decisions. A research shortlist is a set of leads. A request for qualified results may produce an empty list plus exploratory leads. A failed provider call or unavailable evidence never counts as a negative market finding.
