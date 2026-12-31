# 07 · Delivery sequence, effort and cost

## Next development priorities · 31 December 2026

The operator requested priorities 1–5 and deferred model decisions until safeguards are established. D28 implements priorities 3–5 for local market research and offline nested sequence discovery. See the [verification scope and limitations](evidence/D28/README.md).

| Order | Work | Intended outcome |
|---|---|---|
| 1 | [Multi-year autonomous research](milestones/D26_multi_year.md) · AAR-M16-001 | Select an in-sample window and training cutoff. Compare rolling or expanding monthly walk-forward results without using protected OOS. |
| 2 | [Open-ended strategy discovery](evidence/D27/README.md) · AAR-M17-001 | Compose and validate new ordered setups locally beyond the 20 designs. The current language covers range breaks and failed breaks with up to five setup conditions. |
| 3 | [Persistent research memory](evidence/D28/README.md) · AAR-M18-001 | Sealed market inventory, authorized inventory exchange, rule and daily result matches, cumulative testing and previous failures. |
| 4 | [Selection bias safeguards](evidence/D28/README.md) · AAR-M19-001 | Predeclare the budget, calculate DSR and PBO, repeat the adaptive procedure under a randomized null and protect an optional separate final file. |
| 5 | [Nested walk-forward discovery](evidence/D28/README.md) · AAR-M20-001 | Generate, validate and freeze inside each outer period. Measure successive decisions including cash. |
| 5.1–5.5 | [Offline qualification and synthetic calibration](evidence/D30/README.md) · AAR-M21-001–005 | Stronger rejection and cash selection, distinct mechanisms, six control families, known synthetic conditions and a versioned policy. |
| 5.6 | [Historical evaluation](evidence/D31/README.md) · AAR-M21-006 complete | D31 rejected the procedure. All monthly decisions and matched controls held cash. Review detection power on fresh synthetic cases before considering policy changes. |
| 5.7 | [Synthetic detection power](evidence/D32/README.md) · AAR-M21-007 complete | D32 found both strongest signals and missed both weakest signals. Measure rule coverage, rejection reasons and expiry response on fresh cases before changing policy. |
| 5.8 | [Missed signals](evidence/D33/README.md) · AAR-M21-008 complete | D33 separated proposal gaps, evidence limits and coverage checks. The next proposal is to test combined improvements and stale-rule suspension on new cases. |
| 5.9 | [Combined training and early suspension](evidence/D34/README.md) · AAR-M21-009 complete | D34 improved conditional detection. Four suspension checks missed. Test generalization separately from suspension and vary expiry timing independently of trade frequency. |
| 5.10 | [Discovery and recovery](evidence/D35/README.md) · AAR-M21-010 complete | Both studies require further research. Next proposal is to test training-only opening boundaries and distinguish slow alerts on infrequent trades from costly restarts after expiry. |
| 5.11 | [Training boundaries and loss monitoring](evidence/D36/README.md) · AAR-M21-011 complete | Learn thresholds inside training only. Preserve eligibility, validation veto and cash. |
| 5.12 | [Independent replication and readiness review](evidence/D37/README.md) · AAR-M21-012 complete | Withhold readiness on the two shifted capture failures. Reconstruct the matching proposal on cash months. |
| 5.13 | [Longer evidence horizon](evidence/D38/README.md) · AAR-M21-013 complete | Add earlier generated history, preserve tests and gates, and count the previous searches. |
| 5.14 | [Extended replication and local decision](evidence/D39/README.md) · AAR-M21-014 complete | All four extended evaluations qualified for engineering review. Preserve the original historical rejection. |
| 6 | AI-driven decisions from historical results · development started | Read-only evidence review only. Historical reselection, execution and promotion remain disabled. |
| 6.1 | [Offline advisor and citation checks](evidence/D40/README.md) · AAR-M22-001 complete | Explain a sealed decision after local approval. Preserve negative results and check downloaded evidence. |
| 6.2 | [Synthetic model evaluation](evidence/D41/README.md) · AAR-M22-002 complete | Two signed-in turns passed the frozen eight-case prioritization and citation checks. Authorization spent. |
| 6.3 | [Blinded synthetic comparison](evidence/D42/README.md) · AAR-M22-003 complete | Both readers matched the same rubric on all twelve pairs. Leave fixed decision rules local. Both requests spent. |
| 6.4 | [Research planning](evidence/D45/README.md) · AAR-M22-004 complete | Efficiency improved below the threshold in both sets. No planner change. Ten requests spent. |
| Practical preparation | [Windows library transfer](evidence/D44/README.md) · AAR-M23-001 | Synthetic workflow verified. Reconcile real development inputs and obtain separate approval before an operator-assigned historical pilot. |
| Practical preparation | [Mac to Windows VPS](evidence/D46/README.md) · AAR-M23-002 | D26 import and D31 reconciliation verified on Windows. Review subsequent attempts before merging inventory. Next proposed work is [closed-library backup and recovery](research_continuity.md). |
| Continuity | [Closed backup and restore](evidence/D47/README.md) · AAR-M23-003/004 | Local Windows drill passed. Next verify another machine and plan independent storage under AAR-M23-005. |
| Continuity | [Managed Google Drive handoff](evidence/D48/README.md) · AAR-M23-005 | Encrypted synthetic provider transfer and simulated two-client ownership passed. Next qualify both machines on disposable data and measure recovery. |
| Continuity | [Mac and VPS rehearsal](evidence/D49/README.md) · AAR-M23-005 | Live three-generation synthetic drill and closed D31 comparison passed. The private generation 1 restore passed on the VPS. Next proposed work is a bounded advisory pilot with recovery checks. |

## Delivery sequence

Estimates are planning ranges in engineering person-days including focused tests, user journey and documentation. They assume one engineer working incrementally with AI assistance and supported local data. Calendar duration depends on staffing, evidence availability and review. Re-estimate after M1 and M5. The sequential order below is the proposed default.

| Milestone | Depends on | First usable outcome | Effort | Evidence |
|---|---|---|---:|---|
| [M0 · Specification](milestones/M0_specification.md) | Operator brief | Reviewable project contract | Current review | [Audit record](evidence/M0_review.md) |
| [M1 · Research sessions](milestones/M1_research_sessions.md) | Approved baseline | Unattended fixed development plan and report | 10–18 | AT01–04 |
| [M2 · AI agent](milestones/M2_ai_agent.md) | M1 | AI adapts experiments for existing strategies | 8–15 | AT05–06 |
| [M3 · Hypotheses](milestones/M3_hypotheses.md) | M2 | Sourced hypotheses and memory across sessions | 7–13 | AT07 |
| [M4 · Empirical research](milestones/M4_empirical_research.md) | M3 | Costed event studies and explicit rejection | 10–18 | AT08–09 |
| [M5 · Strategy generation](milestones/M5_strategy_generation.md) | M4 | Verified new rule combinations and ordinary backtests | 18–35 | AT10–11 |
| [M6 · Statistical validation](milestones/M6_statistical_validation.md) | M5 | Bounded selection and independent evaluation | 15–28 | AT12–14 |
| [M7 · Economic qualification](milestones/M7_economic_qualification.md) | M6 | Checked account and portfolio comparisons | 12–25 | AT15–16 |
| [M8 · Overnight system](milestones/M8_overnight_research.md) | M7 | Integrated eight-hour sessions and repeatability | 10–20 | AT17–18 |
| **M1–M8** | | **Core program** | **90–172** | All applicable gates |
| [M9 · Local market development](milestones/M9_market_research.md) | D22 and M8 coordinator | Compare two registered families on a declared extract and check account receipts and diversification | Separate extension | [AT19–21](evidence/M9/README.md) |
| [M10 · Market discovery](milestones/M10_market_discovery.md) | D23 and M9 comparison | Generate untried contrasts, explain decisions and stop at exhaustion | Separate extension | [AT22–24](evidence/M10/README.md) |
| [M11 · Multi-round research](milestones/M11_M15_research_program.md) | D24 and M10 | One bounded program with sequential comparisons | Extension | [AT25](evidence/M11-M15/README.md) |
| M12 · Codex composition | M11 | Choose registered components on pinned synthetic history | Extension | [AT26](evidence/M11-M15/README.md) |
| M13 · Walk-forward assessment | M11 | Count prior work and freeze expanding monthly decisions | Extension | [AT27](evidence/M11-M15/README.md) |
| M14 · Allocation | M13 | Compare cash, singles and different-family pairs under a training drawdown cap | Extension | [AT28](evidence/M11-M15/README.md) |
| M15 · Overnight readiness | M11–14 and M8 | Reconcile evidence and observe the portal | Release pending | [AT29](evidence/M11-M15/README.md) and [D25 operator waiver](evidence/D25/README.md) |

First useful AI research with existing strategies is M1–M2, approximately 18–33 person-days. The highest uncertainties are enforceable worker quotas, historical compatibility, as-of data separation, generated rule identity and support for nested research. Excludes procurement, new market feeds, collecting prospective observations, platform porting, large statistical calibration studies and a new portfolio Monte Carlo engine. Add elapsed time for overnight tests and operator review. Do not schedule subsequent milestones on the strength of a demo alone.

## Capacity and operating cost

**M2.1 update.** The [Codex extension](milestones/M2.1_codex.md) is part of M2. New sessions can use existing ChatGPT sign-in with a hard cap of four proposal attempts and an included-usage check. Earlier API pricing examples below are historical planning assumptions. The pilot offers no separately billed API. Do not use API dollar estimates to infer available ChatGPT allowance.

[Audit observations](03_current_system_audit.md#operational-findings-that-affect-the-design) suggest starting calibration with one CPU worker and then two on a separate test root. Leave headroom for other Windows activity. Do not assume four usable workers or a fixed number of nightly backtests. A 20,000-trial example would need multiple grids even before stress replays.

**M1 sizing protocol.** For a small and a representative workload record engine hash, source role, dates, bars, controls, cold and warm elapsed seconds, per-trial CPU, peak process-tree memory, written and retained bytes, available disk, queue delay and stop latency. Repeat each three times at one and two workers under permitted load. Use conservative observed maxima plus a declared margin, never a mean alone. Project admitted work as the minimum of operator limits, floor of available worker-seconds divided by conservative seconds per execution, and floor of available storage divided by conservative bytes per execution. Include retries, stress, warm-up, contention and finalization. Estimates do not enforce hard quotas. Use the measured host controls in AT02. Publish measurements before scaling.

**Reference model for estimation only.** The [OpenAI GPT-5.4 mini model page](https://developers.openai.com/api/docs/models/gpt-5.4-mini) lists standard text prices of USD 0.75 per million input and USD 4.50 per million output tokens at M0 review. The [API price schedule](https://developers.openai.com/api/docs/pricing/) varies by model, context, tier and tools. Verify again before M2. Neither availability nor an account-specific price is established.

| Example usage, uncached input | Input tokens | Billed output tokens | USD per session | USD for 30 such sessions |
|---|---:|---:|---:|---:|
| Offline fixed plan or scripted responses | 0 | 0 | 0 | 0 |
| 20 calls averaging 4,000 in and 1,000 out | 80,000 | 20,000 | 0.15 | 4.50 |
| 100 calls averaging 10,000 in and 2,000 out | 1,000,000 | 200,000 | 1.65 | 49.50 |
| 200 calls averaging 20,000 in and 4,000 out | 4,000,000 | 800,000 | 6.60 | 198.00 |

Calculate USD as (input × 0.75 + billed output × 4.50) / 1,000,000 for this example. Include hidden billed output in usage totals without collecting private reasoning. No subscription allowance, discounts, web retrieval, taxes, data licences, incremental hosting, power or hardware costs assumed. Actual aggregate expense adds provider fees, retries, incremental VM hours, storage and licensed source costs. Unpriced external work stays disabled. The operator's cap is independent of these illustrations.

## Rollout discipline

1. Establish explicit scope and acceptance before implementation. Start M1 with a single registered strategy, fixed split and no network.
2. Exercise synthetic sources in the normal portal, compare against ordinary reports and preserve old reports. Pilot only with explicitly permitted research sources.
3. Use disabled-by-default controls until relevant acceptance passes. A failure closes new admission and retains diagnostics. Roll back via the existing portal deployment process after preserving evidence.
4. Revisit architecture only through the [decision log](09_decision_log.md). Treat generated Python, autonomous production signals, wider asset classes and new portfolio Monte Carlo laws as separate proposals.
