# 10 · Program progress

**D25 closed · 30 December 2026** · The operator waived all remaining eight-hour tests. [Mac results](evidence/D25/README.md) cover one elapsed window and two corrected research runs. The original AT17 duration target was only partially verified. No further endurance run is scheduled. Operational review and release remain separate decisions.

**0.1 · 29 December 2026 · [M11–M15 autonomous program](evidence/M11-M15/README.md) under D24**

Review the [program evidence and reproduction guide](evidence/M11-M15/README.md) and [M8 observation requirements](evidence/M8/README.md). Both M12 signed-in requests are spent. External discovery stays disabled. The operator deferred elapsed-time verification. No persistent recurrence or release is authorized.

| Milestone | State | Evidence and exit dependency |
|---|---|---|
| M0 | Approved for M1 | [Review record](evidence/M0_review.md) and D11 |
| M1 | Verified | [AT01–04 and pilot limits](evidence/M1/README.md) · offline fixed sessions |
| M2 | Verified | [AT05 and simulated AT06](evidence/M2/README.md#acceptance-record) passed. AAR-M2-006 completed under D15. |
| M2.1 | Verified | [001–004 offline checks](evidence/M2.1/README.md) and [005 signed-in comparison](evidence/M2.1/signed-in/README.md) passed for the synthetic pilot. |
| M3 | Verified | [AT07 two-session discovery](evidence/M3/README.md) passed for the approved local synthetic pilot. |
| M4 | Verified | [AT08–09](evidence/M4/README.md) · Offline synthetic development only |
| M5 | Verified | [AT10–11](evidence/M5/README.md) · Offline synthetic native replay only |
| M6 | Verified | [AT12–14](evidence/M6/README.md) · Offline fixed-family procedure and separate synthetic assessment checks |
| M7 | Verified | [AT15–16](evidence/M7/README.md) · Synthetic generated IS, independent qualified campaign and common-history portfolio |
| M8 | Ready for review | AAR-M8-004 closed by waiver. AAR-M8-005 cold reopen verified, actual next-night operation unverified. AAR-M8-006 human comparison remains unmeasured. |
| M9 | Ready for review | [AT19–21](evidence/M9/README.md) · Local development only. Neither family qualified. |
| M10 | Ready for review | [AT22–24](evidence/M10/README.md) · Eight designs, four-round synthetic exhaustion and one private historical comparison. |
| M11 | Ready for review | [AT25](evidence/M11-M15/README.md) · Two completed rounds, 24 verified executions, recovery and exhaustion controls. |
| M12 | Ready for review | [AT26](evidence/M11-M15/README.md) · Two approved signed-in compositions on pinned synthetic MNQ. |
| M13 | Ready for review | [AT27](evidence/M11-M15/README.md) · Cumulative adjustment, two expanding windows and a changed-future control. |
| M14 | Ready for review | [AT28](evidence/M11-M15/README.md) · Historical cash decisions and synthetic allocation checks. |
| M15 | Ready for review | AAR-M15-001 · [D25](evidence/D25/README.md) records a partial AT29 result. Remaining idle observation waived. No release. |

## Continuity between work sessions

1. Read [entry point](README.md), approved version and latest decisions, then this record and the next authorized task. Check current AGENTS instructions and checkout changes. Do not assume draft defaults are operator choices.
2. Reconcile changes since the [audit baseline](03_current_system_audit.md). Record impacts on calculations, artifacts, admission, releases and compatibility. Never treat a new engine identity as permission to relabel evidence.
3. Name the goal, task ID, dependencies, exclusions and expected demonstration before work. If a change exceeds scope, record it for decision. Continue independent authorized tasks.
4. At handoff append date, version, task, state, files, evidence, remaining work and next ID. Update the milestone row and link approval or exceptions. Keep historical evidence unchanged.
5. Use Planned, In progress, Blocked, Ready for review and Verified for task entries. A milestone becomes Verified only when its [exit requirements](08_acceptance_criteria.md#exit-rule-for-each-milestone) and relevant decisions are recorded.

## History

* 27 December 2026 · M0 · D00. Completed static planning and produced the review package. No runtime features, provider credentials, live jobs or data access grants introduced. Next item AAR-M0-005.
* 27 December 2026 · M1 · D11 · AAR-M1-001–008 verified for two public synthetic fixtures. f025cb0 records authority, dc4065a implements the session owner, 44e33be connects Research and Job history, 967ec35 adds interruption and capacity evidence, and 2a3f512 hardens contention, archive checks and rollback. See the [review and user steps](evidence/M1/README.md). The next decision is whether to authorize M2. Provider, spend and data permissions remain unset.

* 27 December 2026 · M2 · D12 and D13. AAR-M2-001–005 implemented, AT05 and simulated AT06 passed. 9a24048 records authority, cf97b79 implements bounded planning, 995617d adds the portal and browser journey, and e59e317 checks interruption, charges and cancellation. [AAR-M2-006 offline evidence](evidence/M2/README.md) is ready for review. The live half remains pending by operator choice. No provider or M3 work is scheduled.

* 27 December 2026 · M2.1 · D14. 81495a5 defines scope, f69647f implements the isolated ChatGPT connector, removes direct API access and preserves the offline instruction, and 6da3f6b adds Research controls and browser checks. The [review](evidence/M2.1/README.md) records the installed CLI preflight, 78 focused passes, simulated downloads and rollback. Next item M2.1-005 covers the authorized online half of AAR-M2-006. M3 remains outside scope.

* 27 December 2026 · D15 · AAR-M2-006 and M2.1-005 verified on 775a4f4. [The two-turn session](evidence/M2.1/signed-in/README.md) chose G3 after G2 while the script chose V1. Both completed their four trials and replayed offline. All four Codex trade files matched the M1 reference. Two requests used, zero remaining. Operator review is next. No M3 authorization.

* 27 December 2026 · 0.1 · AAR-M3-001–006 planned against `fee7f1c`. The operator requested an audit and plan before application changes. [M3 review](milestones/M3_plan.md) records the implementation gaps, 49 matching evidence checksums, offline replay, proposed synthetic fixture and AT07 expectations. Documentation only. No new provider request, application changes or M3 verification. Next item is operator approval, then record scope before AAR-M3-001. M4 requires separate explicit approval.

* 27 December 2026 · D16 · Begin AAR-M3-001. Local discovery only, two signed-in requests available for the demonstration. Pre-change test overlay engine `70c0efea117e81f836da872973ab3f1dc73fd187201e7d918d371e38095f166f`. See the approved plan for AT07 and limitations. Hold at M3.

* 27 December 2026 · D16 · AAR-M3-001–006 verified within the local pilot. f5294e7 defines the thesis and fixture, 2fb6d96 verifies references, 2771e46 indexes scoped revisions, 7c71bfb adds proposal and reuse decisions, c306197 checks permission at transfer, f59ed6c delivers Research, Job history and downloads, and 89af9b6 adds filtering and the protected-copy audit. [AT07](evidence/M3/README.md) recorded two signed-in requests, one reuse and zero duplicate executions. No external discovery or reversal measurement. Next decision is M4 authorization before AAR-M4-001.

* 28 December 2026 · 0.1 · AAR-M4-001–005 planned against `1cb9119`. [M4 review](milestones/M4_plan.md) records the code audit, 77 matching checksum entries, 23 intact archives, six offline report replays and independent AT08 expectations. The Codex reversal remains unmeasured. No new provider requests, implementation, AT08–09 runtime verification or M5 work. Next item is operator review, then record actual authority before AAR-M4-001.

* 28 December 2026 · D17 · Begin AAR-M4-001 against 22c20c7. Use the audited M3 overlay identity and the independent expectations in the approved plan. Hold at M4.

* 28 December 2026 · D17 · AAR-M4-001–005 verified for the offline pilot. 287341f records authority, 91ab703 fixes the source and protocol, 1cd6ce7 separates events from labels, 8d3f6c9 measures the paired effect, 3bc62dc binds the worker and publication, 5663bf0 adds Research controls and b9f71c6 links revisions. [AT08–09](evidence/M4/README.md) includes 12 launches, controls, checksummed evidence and recovery limits. The reconstructed M3 short had one event and no control. Inconclusive. Next item is operator review before any M5 work.

* 28 December 2026 · D18 · Begin AAR-M5-001. Baseline 5fa2dc6, overlay engine 1ab424fbe2349f6fcdf8605a3a493a4743a81501c47ce6bc18ffc6de9756ff4e. Check native next-open protection on a new pinned synthetic source. Stop at M5.

* 28 December 2026 · D18 · AAR-M5-001–006 verified within the offline pilot. 696cdfb records authority, be7ec7e compiles the data grammar, c68abc2 adds scoped proposals, worker and sealed reports, e75f16d delivers Research and Job history, 17d6b89 checks capacity and rollback, and 27bebfc makes sizing choices legible. [AT10–11](evidence/M5/README.md) covers five portal launches, two native backtests, one unsupported size refusal, explicit repair and verified reuse. The original Codex reversal remains on hold. No real-market validation. Next item is operator review before AAR-M6-001.

* 28 December 2026 · D19 · Start AAR-M6-001 at 404729b. Fixed candidates only. Predeclare the bank and compare later-price variants. Independent synthetic final verification remains with its existing owner. Hold at M6.

* 28 December 2026 · D19 · AAR-M6-001–006 verified within the synthetic pilot. 4c3129a and 64e7b6c record protocol and calendar amendment. 68b5a36 implements fixed validation, 99c5e2f checks token scope and verified restoration, 82a8025 exposes the two reviews and portal workflow, 1cd42ee tests ordering and rollback. [AT12–14](evidence/M6/README.md) includes paired cash outcomes, a corrected hand estimate, separate four-member OOS and reserved checks, and 33 hashed files. All 133 earlier checksum entries and 45 total archives passed integrity checks. Six procedure API cases and the reserved Chrome journey passed. The focused 92-case run had one Windows publication denial on the bound restart case. All eight restart cases passed on the 18-case follow-up including the price-read guard and offline planner simulations. No measured edge, real-data authority or generative validation. Next item is operator review before [M7](milestones/M7_economic_qualification.md).

* 29 December 2026 · D20 · Begin AAR-M7-001 at 8c6e8dc. Preserve subsequent audit changes and old evidence. Next verify separate generated and qualified source contracts under the [protocol](milestones/M7_plan.md).

* Verification package 96c0856 contains [35 checked artifacts](evidence/M7/SHA256SUMS.txt), including 13 ZIPs. [Capacity](evidence/M7/capacity.json) records a peak sampled process tree of 1,110,884,352 bytes. The legacy stopless source failed v2 admission. The ordinary Apex browser passed from a clean protected campaign. Historical controls, current results and known limitations are documented together.

* 29 December 2026 · D20 · AAR-M7-001–007 verified in the isolated synthetic scope. df9ed10 records the plan. cc00b37 binds generated IS only, 8f305c6 adds paired native comparisons, 6f144a7 and 7fb0888 bind economic approvals and phase evidence, cf88e54 adds the operator workflow. 0bd54f3 and 5248f3d reconcile exports, separate comparison measurements and correct the default worker count. 4b8032f preserves rare-event precision and exercises current portal navigation. [Reports and instructions](evidence/M7/README.md) · [Independent sums](evidence/M7/reconciliation.json) · [Compatibility](evidence/M7/compatibility.json). The generated candidate missed the $2,000 minimum. The separate campaign needs paper review. Its addition lost $2,000 on a fresh OOS start. The matched comparison used sparse OHLC and a deliberately artificial payoff series. No conclusion about market edge, provider parity or overnight reliability. No assessment feedback is authorized. Next item is operator review of D20. Hold before M8.

* 29 December 2026 · D21 · 525b023 records authority. 4dedb06 connects sessions, calendar and critique. 7de1044 exposes the portal workflow and rollback probe. f77f9a9 preserves [49 artifacts](evidence/M8/SHA256SUMS.txt) including 27 archives. AAR-M8-001–003 ready for review in the synthetic scope. AAR-M8-004 in progress with [short AT17 results](evidence/M8/README.md). AAR-M8-005 implemented with controlled AT18 clock and recovery checks. AAR-M8-006 in progress with [capacity](evidence/M8/capacity.json), [independent sums](evidence/M8/reconciliation.json) and [cold rollback](evidence/M8/compatibility.json). Seventeen focused and three Chrome cases passed. Both approved turns were used. No standing schedule or release. Next item AAR-M8-004 requires separate operator authorization for the three elapsed windows, followed by next-night review, human timing and release review.

* 29 December 2026 · D22 · AAR-M9-001–005 ready for review. 03b33a9 records the prospective protocol, ac2d742 implements both development families, ranking and independent cash checks, 61e1f2b adds the portal and export verification. [AT19–21](evidence/M9/README.md) includes a 129-session historical NQ comparison and [eight synthetic artifacts](evidence/M9/SHA256SUMS.txt). All 19 focused checks passed. Restart retained the first grid. Disabled reopen preserved the original ZIP. The historical run recorded zero cash across 96 Funded paths. Empty shortlist. No OOS, provider request, schedule or release. Next item is operator review of D22 before another hypothesis or history is authorized. AAR-M8-004 remains deferred.

* 29 December 2026 · D23 · AAR-M10-001–004 ready for review. c367c12 records the prospective protocol, 37dd674 implements deterministic generation and durable exclusion, 0a5674c adds Research controls and export verification. [Results and reproduction](evidence/M10/README.md) · [14 synthetic artifacts](evidence/M10/SHA256SUMS.txt). Twenty-two distinct focused checks passed across the selected runs, including an M9 browser rerun after a Windows publication denial. The historical search returned no leads. Restart proposed a filter contrast and a longer opening range. Next item is operator review of that preview before any further historical launch. No new data, OOS access, model request, schedule or release. AAR-M8-004 remains deferred.

* 29 December 2026 · D24 · AAR-M11-001 through AAR-M14-001 ready for review. AAR-M15-001 in progress. 9c8b0d2 records the [protocol](milestones/M11_M15_research_program.md), 66af72b implements the coordinator, analysis and readiness checks, and d6dcbdb adds portal controls and export readers. [Findings and verification](evidence/M11-M15/README.md) · [42 synthetic artifacts](evidence/M11-M15/SHA256SUMS.txt). Twenty-one focused checks and three distinct Chrome cases passed. Both model requests were used on the synthetic control. The private development review held cash twice and found no qualifying candidate. A $1,415 synthetic drawdown separated the two allocation controls. No new history, OOS, external search, persistent server, recurrence or release. Next item AAR-M8-004 remains deferred pending separate authorization for three elapsed eight-hour observation windows. Complete next-night and human review before closing AAR-M15-001.

* 29 December 2026 · D25 · AAR-M8-004–006 and AAR-M15-001 in progress. [Prospective protocol](milestones/D25_endurance.md) follows the audit of 51eb803. AT17, next-night AT18 and operational AT29 await actual observations. Next qualify the local Mac worker limits and durable heartbeat.

* 29 December 2026 · D25 at 7a037bc · [Mac preflight and inspection](evidence/D25/README.md). The local one-shot job local.alphaquest.d25mac1 started with isolated roots under build/d25mac1. Window 1 closed Chrome at 2026-12-29T14:15:31.850373Z. Keep this checkout and the dependency path stable through all windows. Next inspect the two turns, actual elapsed observations, follow-up disabled readback and reconciliation. No release.

* 30 December 2026 · D25 first observation. 28,814.603498 wall seconds and 28,814.643680 monotonic seconds after Chrome exit. Both portal clocks passed. The M8 opening report completed with 115 verified executions and seven economic proofs. The D24 program retained 48 executions but stopped in round four on three unsupported cross-session sizing decisions. Its full-report browser assertion timed out. Preserve the partial and repeat the affected offline arm under the [amendment](milestones/D25_endurance.md). No signed repeat.

* 30 December 2026 · D25 restart. The disabled readbacks matched both original downloads. The operator paused the corrected offline observation after 120 trials and 15,806.636 monitored seconds. Preserve c0f179b40c344265b4bffdd58af66d09 as interrupted. Resume authorized. Next start a fresh offline repeat, check the original signed report on the following night and run the untouched controls.

* 30 December 2026 · D25 closed by operator. AAR-M8-004 remaining waits waived after dc9abcf. Final offline program 5bf3b54e7e8242d0855867f2d6c4a367 completed all 120 trials with an empty shortlist. The temporary job was removed at 17:24 Singapore. [Results and downloads](evidence/D25/README.md). No automatic or manual D25 restart due. Recommended next task, when assigned, is a bounded pilot on an approved development dataset. Use it for AAR-M8-006 and AAR-M15-001 review of report usefulness, time spent by the operator and real workload reliability. AAR-M8-005 actual following-night readback remains unverified. No release.
