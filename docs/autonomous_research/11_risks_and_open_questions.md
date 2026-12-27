# 11 · Risks, unresolved decisions and hold points

The proposed defaults below let the operator decide scope without having to supply every future operational detail now. A hold applies only to dependent work.

| Risk or unresolved question | Impact and detection | Default containment | Owner and resolution point |
|---|---|---|---|
| Can research be isolated from the trading desktop? | Critical. Same portal includes audit routes. Directory separation alone is insufficient. | Offline synthetic development, no desktop, production connection or outbound access. Prove restricted OS identity or separate research host. | Operator and engineering before unattended real sources or online model |
| Can memory, disk and CPU limits be enforced on this host? | Critical. Oversubscription can disrupt unrelated work. | Measure isolated workloads and stop latency. Deny unsupported hard quotas and defer heavy jobs on contention. | Engineering, M1-001 and AT02 |
| Does the end time mean no new work or no remaining CPU use? | Cooperative drain can finish late. | D07 specifies admission cutoff and visible drain. Hard termination requires a separate isolated-worker design. | Operator at M0 approval |
| Does a new build invalidate a historical engine identity? | High. Cache and frozen launches may reject. | Inventory expected deltas, preserve old reads, block incompatible work, no hash exclusions. | Engineering before each release |
| Can an interrupted submission be charged twice? | High. Cross-store work and external charges have different guarantees. | Idempotent bindings, reconciled intent, no retries of uncertain calls. | Engineering, AT03 and AT06 |
| Is a dataset, benchmark or saved note permitted in the planner? | Critical. Derived summaries may identify protected periods. | Unknown role or mixed lineage is withheld. Test response equivalence when forbidden values change. | Research owner before each mandate |
| Which provider and spending envelope are approved? | High. Prices and retention may change. | Scripted adapter and zero outbound spend until field groups, credentials, current rates, endpoint and maximums are authorized. | Operator before live M2 trial |
| Can literature be retrieved automatically? | High. Rights, injected text and disclosure of proprietary research. | Approved local sources first. Restrict retrieval and retain attributable citations with as-of dates. | Operator before enabling controlled M3 retrieval |
| How broad should the rule language be? | High. Combination count grows quickly. | Start with one causal opening-range template, bounded time windows, one direction at a time and reviewed protective orders. | Research owner before M5 grammar freeze |
| What error rates and reference policies are acceptable? | High. Adaptive search and data reuse can inflate apparent success. | Blinded controls, no universal performance threshold or claims of new statistical certification. | Research owner before M6 evaluation bank is opened |
| What constitutes business feasibility? | High. A high pass probability can coexist with negative cash. | Require named profile, fee and receipt clocks, budget, minimum cash and downside limits for a mandate-specific conclusion. Missing limits yield descriptive results. | Operator before M7 feasibility decisions |
| Can newly generated strategies enter prop workflows overnight? | Critical. Current campaign mechanics require human attestations. | Preserve D06. New recipes can end at exploratory evidence. Demonstrate economics on a separately eligible existing family. | Operator and research owner before any separate policy proposal |
| Is automatic recurrence permitted, and how long can it continue? | High. Overlapping schedules can multiply cost. | Disabled. Require time zone, expiry, occurrence limit, rolling cumulative caps, revocation and missed-run policy. | Operator at M8 |
| How long should evidence persist? | Disk pressure and sensitive context retention. | No automatic authoritative deletion. Retain compact sanitized evidence, quota-bound scratch, no credentials, decline new work on low disk. | Operator before unattended recurring use |

## Proposals outside this baseline

Arbitrary generated Python, independent multi-agent competitions, autonomous desktop qualification, an unrestricted literature crawler, a new portfolio Monte Carlo law and personal-capital optimization are outside M1–M8. Each would need a separate scope, resource and evidence decision. Live account control remains outside the charter.
