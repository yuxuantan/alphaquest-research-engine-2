# 10 · Program progress

**0.1 · 27 December 2026 · M2 offline review under D12–D13**

M2 implemented and demonstrated offline. Review the [results](evidence/M2/README.md) and [operating limits](evidence/M2/contract.md). The operator explicitly deferred live verification under [D13](09_decision_log.md).

| Milestone | State | Evidence and exit dependency |
|---|---|---|
| M0 | Approved for M1 | [Review record](evidence/M0_review.md) and D11 |
| M1 | Verified | [AT01–04 and pilot limits](evidence/M1/README.md) · offline fixed sessions |
| M2 | Ready for review | [AT05 and simulated AT06](evidence/M2/README.md#acceptance-record) passed. AAR-M2-006 live comparison pending. |
| M2.1 | In progress | D14 · Codex-only model access, included usage check, pause and recovery, synthetic comparison |
| M3 | Not started | M2, AT07 |
| M4 | Not started | M3, AT08–09 |
| M5 | Not started | M4, AT10–11 |
| M6 | Not started | M5, AT12–14 |
| M7 | Not started | M6, AT15–16 |
| M8 | Not started | M7, AT17–18 |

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
