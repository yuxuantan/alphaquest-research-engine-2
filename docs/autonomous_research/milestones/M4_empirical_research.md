# M4 · Preliminary empirical research

**Verified 28 December 2026 under D17 for the offline synthetic MNQ pilot.** [Approved design](M4_plan.md) · [AT08–09 results, downloads and reproduction](../evidence/M4/README.md). Unapproved sources and tick-dependent work remain unsupported. M5 requires explicit approval.

**G2, G3, G6 · R06, R08, R11 · AT08–09.** Requires M3 local discovery. Deliver an inexpensive development-only test of a market behavior. An event study cannot supply native backtest, fill or prop evidence.

| Task | Depends on | Required work | Done when |
|---|---|---|---|
| AAR-M4-001 | M3 | Specify typed feature and event definitions, availability times, lookbacks, side, horizons, exclusions, overlap and matching rules. Predeclare gross and net units, search size and testable rejection. | Invalid clock, unsupported volume or absent matching leg fails before read. Every filter and horizon has a ledger entry. |
| AAR-M4-002 | 001 | Use guarded selected reads, session inventory and known-at features. Mark observation, executable reference and label times separately. Preserve ordered trade flow when supported. | Changing later outcomes never changes earlier event decisions. No silently padded periods, look-ahead or cross-split outcomes. |
| AAR-M4-003 | 002 | Compute conditional and matched returns, distribution summaries, time-of-day and regime coverage, horizon decay, excursion evidence and cost break-even. Disclose dependence and missing data. | AT08 hand oracle matches in points and currency. If path detail is absent, excursions are unavailable or explicitly bounded. |
| AAR-M4-004 | 003 | Store checked experiment inputs, event rows, control matches, exclusions, effective sample rule, uncertainty method and conclusion. Add rejection, inconclusive and advance states. | AT09 distinguishes no effect, inadequate evidence and bad data. No confidence claim from overlapping labels treated as independent. |
| AAR-M4-005 | 004 | Show event study in the original thesis with linked source, matched baseline, costs, alternative explanations and next proposed test. | Reopening downloads reproduces the comparison. No full backtest launches on read. |

**Demonstration.** Import labeled synthetic bars through Datasets. Define three nonoverlapping signals with a matched benchmark as in AT08. Observe that net performance is positive yet weaker than the benchmark. Move one label beyond the permitted window and verify the changed denominator and reason. No market or provider performance is inferred from this fixture.
