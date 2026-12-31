# 09 · Decision log and operator review

## Authorized scope

**D00 · Operator request, 27 December 2026.** Begin M0, audit the existing system and create the complete specification. Preserve fully autonomous overnight quantitative research as the objective. Application implementation awaits operator review and explicit approval. No data sharing, provider usage, schedule, installation or live action authorized by this entry.

## Proposed baseline for review

The following recommendations form draft 0.1. They are **pending**, including where an earlier discussion expressed a preference. Record a later decision by appending a dated entry with the approved version, scope, deviations, decision maker and evidence. Never change a historical approval in place.

| ID | Proposed choice | Why and trade-off | Revisit when |
|---|---|---|---|
| D01 | Start with session-flat registered NQ/MNQ strategies, approved minute histories and isolated test roots. | Small, testable first scope. Paired and ordered sources add calendar and transfer checks. | M4–M5 capability review |
| D02 | M1 deterministic, M2 one constrained planner with a replaceable adapter. | Separates orchestration faults from model behavior. Several independent agents would multiply cost and permission checks. | Measured shortfall on the benchmark bank |
| D03 | Reuse portal, queues, Runtime, existing catalogues and report owners. | Avoids split authority. Requires transactional binding and explicit handling of different restart behavior. | Before schema migration or a new runtime dependency |
| D04 | AI gets development summaries only. The independent evaluator retains validation and final outcomes. No autonomous final authorization. | Protects later observations. Morning reports may require operator follow-up. | Any proposal to expose assessment results to planning |
| D05 | Compile bounded data-only strategies into existing execution. No generated Python. | Limits novelty to reviewed primitives. Reduces unattended execution and identity risks. | A justified new primitive or isolated extension proposal |
| D06 | Preserve user attestations. Report separate exploratory status and qualify only through existing owners. | Prevents false approvals. Newly generated ideas may stop before full prop evidence. | Before any change to mechanics or prop admission |
| D07 | Hard admission, cost and resource limits, cooperative draining and report after cutoff. | Retains completed work. The last worker may remain busy past the deadline. | If the operator requires a hard process-stop time |
| D08 | Use existing chronological portfolio economics. Defer new portfolio lifecycle Monte Carlo and personal-capital allocation. | Avoids a new numerical law before confirming autonomous discovery. No expected portfolio return or portfolio GO claim. | M7 review |
| D09 | Manual start first, opt-in recurrence in M8. No automatic deployment or unsolicited reporting. | Limits unintended work and exposure. The portal host must be available. | After AT17–18 and schedule authorization |
| D10 | Judge by reproducibility, prospective usefulness and correct abstention. Keep tentative statistical controls advisory until evaluated. | Avoids incentives to manufacture profitable results. Requires longer observation. | After blinded control and prospective evidence review |

## Approval procedure

Review the [project charter](01_project_charter.md), [roadmap](07_implementation_roadmap.md) and [M1 tasks](milestones/M1_research_sessions.md). Approval can be narrow. For example, “Approve AAR 0.1 with D01–D10 for M1 only. Keep all model calls disabled.” This is example wording with no effect until the operator actually approves. A request for revisions keeps M0 open.

Record approved milestones, exceptions and hold points in [progress](10_progress.md) before code. The implementation mandate does not grant real provider spend, deployment, scheduling or external transmission unless explicitly covered. Avoid repeat approvals for decisions already made within scope.

## Amendment format

Date • decision ID and predecessor • actor and authority • approved, rejected or deferred • change and rationale • alternatives and trade-offs • affected goals, tasks and tests • new version • rollout and rollback • link to evidence.

## 27 December 2026 · D11 · M1 implementation

The operator directed implementation and demonstration of M1 with retraceable commits before any M2 work. This authorizes the fixed offline scope in 0.1, AAR-M1-001 through 008 and AT01–04. D01–D10 apply to that scope only. M2, provider use, scheduling, production data and desktop operations remain outside this increment.

## 27 December 2026 · D12 · M2 implementation

The operator requested M2 following the M1 demonstration. This authorizes AAR-M2-001 through 006, AT05–06, the offline default and a separately gated adapter. D11 and the existing synthetic-only, development-only and operator-control boundaries remain in force. The request grants no external transmission, paid calls, production access, scheduling, deployment or M3 work. Online verification needs the explicit provider decisions in [AI permissions](06_ai_permissions.md).

## 27 December 2026 · D13 · Offline comparison only

The operator explicitly chose “Keep it offline and mark live verification pending” for M2. Use public synthetic fixtures, the scripted planner, recorded proposal replay and simulated provider responses only. AAR-M2-006 remains pending for the online half. No live comparison, key access, real spend, provider readiness, recurrence or M3 authorization follows from offline tests. The [M2 review](evidence/M2/README.md) records the implementation choices and scope.

## 27 December 2026 · D14 · M2.1 Codex integration

The operator requested M2.1 following the proposal to use existing ChatGPT-authenticated Codex for AI features. This covers the connector, controls and offline verification. The earlier offline instruction in D13 still governs sending a synthetic prompt until the operator authorizes the comparison. No separately billed API, key fallback, credit purchase, billing changes, production data, scheduling, trading or M3 work. Preserve offline scripted controls and historical evidence. Stop or defer when included usage cannot be established. A CLI connection uses the account's Codex allowance. Account billing settings remain under the operator's control.

## 27 December 2026 · D15 · Signed-in M2.1 demonstration

The operator authorized one real Codex demonstration through existing ChatGPT sign-in with a two-request limit, using the proposed synthetic settings and no M3 work. This superseded D13 only for that comparison. [M2.1-005 and AAR-M2-006 evidence](evidence/M2.1/signed-in/README.md) records two accepted proposals, four verified trials, the offline control, replay and downloads. Both requests were used. No subsequent model run, recurring schedule, production access, trading or M3 work is authorized by this decision.

## 27 December 2026 · M3 planning request following D15

The operator requested the [M3 audit and plan](milestones/M3_plan.md) for approval before application code. Existing ChatGPT-authenticated Codex remains the only generative path. The proposed local reference scope, additional synthetic fixture and optional bounded Codex comparison are pending decisions. No new requests, external retrieval or implementation authorized here. Record actual approval separately. M4 requires explicit operator approval.

## 27 December 2026 · D16 · M3 implementation and demonstration

The operator approved the [M3 plan at bc79c2e](milestones/M3_plan.md), AAR-M3-001–006 and AT07, including one additional pinned public synthetic MNQ fixture, local notes, four candidate proposals and one new investigation per family per session. Keep external discovery disabled. Up to two signed-in Codex requests **total** for the synthetic demonstration with zero repairs, under D14's ChatGPT-only controls and the plan's public field limits. No API, production data, scheduling, trading or M4 authority. Stop after demonstration and review.

**D16 settlement, 27 December 2026.** [AT07 evidence](evidence/M3/README.md) records one accepted request in each of two sessions. Both used, zero remaining. External discovery stays disabled. M4 has no authorization.

## 28 December 2026 · M4 planning request following D16

The operator requested the [M4 audit and implementation proposal](milestones/M4_plan.md) only. The synthetic source extension, study action, benchmark, diagnostic horizons and exploratory routing policy await approval. No application implementation, signed-in demonstration request, external discovery, private data access or M5 work is authorized. Record the operator's actual decision separately before AAR-M4-001.

## 28 December 2026 · D17 · M4 implementation and demonstration

The operator approved the [M4 plan at 22c20c7](milestones/M4_plan.md) for AAR-M4-001–005 and AT08–09. Use isolated public synthetic MNQ minute fixtures, both M3 reversal designs, the long control, paired development studies and the synthetic routing policy. Zero signed-in requests, no paid API, external discovery, private data, scheduling, trading or M5 work. Preserve earlier evidence and stop at M4 for review.

**D17 settlement, 28 December 2026.** [Offline evidence](evidence/M4/README.md) records 11 measured studies and one verified reuse. No new signed-in request or outbound field grant. The original M3 records retain their original verdicts. The synthetic policy carries no authority for real markets. Hold at M4.

## 28 December 2026 · D18 · M5 implementation

The operator approved proceeding to [M5](milestones/M5_strategy_generation.md) after 5fa2dc6. Implement AAR-M5-001–006 and AT10–11 locally. Keep the isolated synthetic development scope, including an independent synthetic AT10 control. Use a deterministic offline planner and only the reviewed data grammar. Require an advancing sealed M4 study for a native run. No signed-in demonstration, external discovery, paid API, private data, new campaign authority, scheduling, trading or M6.

**D18 settlement, 28 December 2026.** [AT10–11](evidence/M5/README.md) verified two protected native replays, a sizing refusal, explicit revision and reuse. The pilot uses a Research-only StrategyDefinition and the ordinary execution and reporting owners. The M3 reversal remains inconclusive. Zero new signed-in requests, zero remaining. Hold at M5.

## 28 December 2026 · D19 · M6 statistical validation

The operator authorized continuing with [M6](milestones/M6_statistical_validation.md) after 404729b. AAR-M6-001–006 and AT12–14 cover offline fixed-family validation, selection and assessor isolation on isolated synthetic sources, including the synthetic reservation exercise via the existing procedure owner. Keep earlier operator approvals and thresholds intact. No new model requests, paid API, external discovery, production data, release of existing reserves, trading, recurring automation or M7.

**D19 implementation record.** Freeze a retrospective three-member family, score disjoint training blocks and keep the one-tick reference in all outer blocks. A calendar rejection required the dated amendment at 64e7b6c. Preserve the original cost estimate alongside the [independent correction](evidence/M6/README.md). No gate changed. Exercise real campaign rules and the protected procedure separately on compatible synthetic data. Never substitute the short development gates for campaign evidence. Preserve explicit token scope and recover missing training bytes only through verified storage. The [results](evidence/M6/sessions.json) establish mechanical isolation within this pilot. Further authorization is needed for M7.

## 29 December 2026 · D20 · Economic feasibility

Operator explicitly authorized AAR-M7-001–007 and AT15–16 following D19. [Audit and protocol](milestones/M7_plan.md). Offline isolated synthetic studies and normal campaign, phase and portfolio owners only. Keep generated IS exploratory and all assessment outputs operator-only. No external discovery, signed-in demonstration requests, privately billed API, production access, account action, new portfolio probability model or M8.

**D20 implementation record.** Use an original sealed M5 continuation with no target and a separate read-only saved sizing declaration. The original runnable recipe keeps its old contract. Recheck source and role at publication, preview and acceptance. The isolated campaign uses a different reviewed synthetic history, complete screening, both frozen members and current Monte Carlo. Never assign its qualifications to the generated rule. Show ordinary estimates alongside the complementary v2 evidence. Authorize a fixed shared-account baseline and equal-weight addition before common-history replay. Distinguish the named contrast from the optimizer's own allocation. A receipt minimum can reject a profitable strategy, and a positive stitched difference can come entirely from activation timing. [Evidence and scope](evidence/M7/README.md). No economic input to future discovery was authorized. The next decision belongs to the operator.

## 29 December 2026 · D21 · Integrated overnight research

The operator authorized M8 implementation after 2c8cd10, up to two signed-in ChatGPT Codex requests in one isolated synthetic M8 run and short rehearsals only. No paid API, external discovery, persistent schedule or production access. Three actual eight-hour windows remain pending by operator choice. AT17 and release cannot close on accelerated evidence.

Plan AAR-M8-001–006. Reuse the existing session catalogue, queue, timer, study and economic owners. Compare an opening thesis and a reversal before sizing, use a bounded recipe and a subsequent evidence-based decision, retain negative evidence and isolate every assessment from proposal context. Test disabled scheduling, DST, cumulative reservations, revocation, restart, uncertainty and checked morning exports.

**D21 implementation record.** The approved run used two signed-in turns and 704 reported tokens. No further calls are authorized. A bounded two-tick proposal advanced to exploratory IS economics. The offline one-tick control failed the receipt minimum. The separate campaign passed historical checks with paper execution pending. [Review the exports](evidence/M8/README.md). Recurrence is offline, opt-in and revocable. The disposable test calendar was revoked without a start. No permanent schedule was created.

**Release status.** No release approval. AT17 needs three real eight-hour windows. AT18 clock cases and disabled cold reopen were rehearsed under controlled dates. A real next-night observation and timed human comparison remain outstanding.

## 29 December 2026 · D22 · Market development research

The operator asked to proceed with M9 after 1d222df. [Scope and prospective checks](milestones/M9_market_research.md). Local NQ/MNQ development only. Preserve M8's observation hold and exhausted provider authorization. Separate retrospective development comparisons from campaign qualification. Do not publish the private library or its reports.

**D22 result.** [AT19–21](evidence/M9/README.md) retained all six configurations. No candidate met every condition. Fixed families, costs, neighbor retention, sign diagnostic, dates and account terms were implementation choices for this bounded comparison. No changes to screening, campaign qualification or provider rules. The next decision is whether to specify a new hypothesis and development period. Repeating the search on these same months would add prior use.

## 29 December 2026 · D23 · Discovery across market research sessions

The operator requested M10 after the recommendation to expand local generation and remember prior experiments. [Implementation choices and checks](milestones/M10_market_discovery.md) reuse the existing development history. Preserve D21 and D22 limits. No model or external search authorization is implied.

**D23 result.** The [local session](evidence/M10/README.md) retained two earlier M9 grids as historical context. The first new comparison rejected every candidate. A second preview proposed an ADX filter and a longer opening range based on early outcomes. No subsequent historical run was launched. The synthetic control exhausted both families. The generator is deterministic and uses registered execution rules. It cannot infer prior use outside the isolated library.

## 29 December 2026 · D24 · M11 through M15

The operator requested the full proposed sequence. [Prospective protocol](milestones/M11_M15_research_program.md) covers multi-round discovery, optional closed Codex proposals, historical walk-forward checks, portfolio allocation and overnight readiness. The earlier three elapsed windows remain deferred. No release or standing schedule.

The operator authorized up to two additional synthetic signed-in requests specifically for M12. Both were used in one isolated session. No further requests are authorized. [D24 findings](evidence/M11-M15/README.md) preserve the empty historical shortlist and both cash decisions at the original $15,000 limit. The synthetic exercise separately varied the drawdown limit to verify both outcomes. These design choices and limits apply only to development research.

## 29 December 2026 · D25 · Endurance qualification after D24

The operator authorized [three temporary synthetic observations](milestones/D25_endurance.md), local implementation, focused tests, failure injection in owned processes, evidence and local commits. The operator specified the local Mac and left Windows unused. Separately approved at most two new included-usage gpt-6.3-astra requests for window 1 M8 design and critique only, fixed synthetic prompts, schemas and aggregate claims. No repairs, paid fallback, private data, external discovery, new protected history, permanent schedule, trading or release. D21 and D24 grants remain spent. Roll back by stopping the temporary processes and keeping the isolated reports readable with launches disabled.

**D25 request settlement.** Both newly approved signed-in requests were used by session 941d9f4edc9c40bd86467bc27618c5ae. The accepted design and critique reported 358 and 333 tokens. No requests remain. Only offline or explicitly simulated work remains authorized.

**D25 closure · 30 December 2026 at 17:24 Singapore.** The operator removed the remaining eight-hour endurance tests from scope because useful work had already ended. Stop the idle observation and cancel subsequent starts. The original elapsed clock passed once. The corrected program completed twice. Neither shorter interval counts as an elapsed night. [Evidence](evidence/D25/README.md) retains the original failure and the limits of AT17, AT18 and AT29. No further endurance tests are required. Future live workload observation requires a separately assigned research mandate. No release, new data access, model calls or recurrence authorized.

## 30 December 2026 · D26 · Development windows

AAR-M16-001 addresses the six-month restriction first. [Protocol](milestones/D26_multi_year.md) and [ordered priorities](07_implementation_roadmap.md) distinguish this work from future discovery, cross-library memory and model permissions. Preserve the active Mac run and old reports. Use isolated synthetic checks. No release decision.

**D26 local data authorization.** The operator approved a development-only copy of June 2017 through November 29, 2023 from the Mac's saved NQ IS history. Three saved plans and one campaign declaration placed the interval inside IS. The source catalogue had no active or consumed holdout reservation. Use Chicago session labels, preserving the evening before June 1 and excluding the November 29 evening belonging to November 30. Keep prices, files and private results outside Git. Verify the import and a preview only. No new historical launch.

**D26 local data result.** The 1,680 Chicago sessions matched the original inventory individually by content hash, bar count and UTC bounds. The local preview accepted 2,281,650 bars. There was no new historical launch. The prior six-month report and ZIP remained intact. [AT30 evidence](evidence/D26/README.md) separates the operator-approved data window from the example training cutoff, method and budget.

## 30 December 2026 · D27 · Compositional strategy discovery

The operator requested implementation of priority 2. AAR-M17-001 adds locally generated, data-only hypotheses beyond the existing 20 designs, with causal execution, counterexamples and preflight checks. [AT31 protocol](milestones/D27_composition.md). Retain the catalogue, existing development limits, saved results and protected dates. No new historical run, external requests, persistent cross-source memory, release or trading.

**D27 result.** The [AT31 record](evidence/D27/README.md) shows the chosen implementation boundaries. The user selected priority 2. The ordered candle, range and volume language, two triggers, three range lengths, three holding periods and one-to-four-round offline budget are engineering choices. Two synthetic rounds passed, and a third pair was previewed. The private multi-year preview required no historical start. No further development priority or release decision is implied.

## 30 December 2026 · D28 · Research safeguards

The operator requested priorities 3, 4 and 5 and deferred priority 6. AAR-M18-001 through AAR-M20-001 cover persistent experiment memory, multiplicity and randomized controls, protected final assessment and nested offline discovery. [AT32–34 protocol](milestones/D28_safeguards.md). Use only synthetic executions, no historical launch, real holdout read, provider request, schedule, trading or release. Preserve earlier evidence and the operator's existing IS limits.

**D28 result.** [AT32–34 evidence](evidence/D28/README.md) verifies the local inventory and nested sequence workflow on synthetic data. Explicit cross-library imports preserve isolation. The new mode uses the existing sequence generator and execution engine, with a separate monthly selection policy, no phase search and no model calls. Engineering defaults include 19 or 99 fixed-seed minute-reflection controls, one validation month, a one-session embargo, a single variation or cash and an optional pre-reserved whole-file final assessment. Read the diagnostic assumptions before interpreting any tail fraction. The operator has not adopted statistical promotion limits. Priority 6 remains deferred. No production or data authorization follows.

## 30 December 2026 · D29 · One historical safeguards pilot

The operator requested a bounded historical pilot before enabling priority 6. [AAR-M20-002 / AT35 prospective plan](milestones/D29_historical_pilot.md) freezes the settings chosen for this evaluation. Use one local offline NQ development session. No authority for a holdout, historical model decisions, additional model requests, schedules or trading. Protect private data and prior results.

**D29 disposition.** One historical session completed. Its frozen decisions and randomized outcomes reconciled against the predeclared plan. The pilot does not support advancing priority 6. Keep the original rules, costs and results intact. The operator has not authorized any further search. The protected final pathway remained unused.

## 30 December 2026 · D30 · Offline qualification and calibration

The operator authorized implementation of priorities 5.1–5.5 and local commits. [Prospective protocol](milestones/D30_qualification.md). Preserve the D28/D29 policy and existing seals. Use generated inputs for verification. Priority 5.6 requires a separate historical mandate. No historical launch, real holdout, model decision, trading, push or release.

**D30 disposition.** The [synthetic evidence](evidence/D30/README.md) met the five provisional calibration checks. The selector missed every planted weak continuation and traded through the first month after decay. A 6/2/2 proposal budget, block tests, control counts, synthetic generator and provisional thresholds are engineering choices. They carry no historical authorization. Keep the previous pilot and the new evidence separate. Priority 5.6 awaits an explicit prospective historical mandate. Priority 6 remains deferred.

## 30 December 2026 · D31 · Priority 5.6 historical evaluation

The operator requested implementation of 5.6. [AT41 prospective mandate](milestones/D31_historical_qualification.md) fixes one local offline evaluation of the approved multi-year NQ development history under the D30 selector. The matched control compares search and fixed exposure under 999 seeds. This scope can reject or be inconclusive. No change to eligibility, no historical tuning, no final access, no priority 6 or release.

**D31 disposition.** [AT41 results](evidence/D31/README.md) verify the authorized evaluation and its negative decision. The observed procedure and every matched control held cash throughout the outer months. Retain the D30 policy and all earlier results. Historical data alone cannot distinguish an absence of useful signals from insufficient sensitivity. The next recommendation is independent synthetic power and decay testing. No new historical search, policy relaxation, priority 6 or release.

## 31 December 2026 · D32 · Priority 5.7 detection power

The operator requested the fresh synthetic evaluation recommended after D31. [Prospective design](milestones/D32_detection_power.md) locks the generator, denominators, metrics, diagnostic limits and comparison against always holding cash. Preserve historical and previous synthetic reports, selection policy and priority 6 deferral.

**D32 disposition.** [AT42 results](evidence/D32/README.md) give RESEARCH FURTHER. Three of five checks met the prospective criteria. Neither weakest-signal detection bound cleared the noise bound. Both conditional signals went undetected and both temporary cases traded beyond expiry. Keep the existing thresholds, historical decisions and priority 6 deferral. The generator, fixed D31 adjustment and diagnostic limits are engineering choices. Future policy experiments need a fresh prospective design and new cases.

## 31 December 2026 · D33 · Priority 5.8 missed signals

The operator requested the next diagnostic and improvement study. [Prospective design](milestones/D33_missed_signals.md) compares additional training evidence, opening conditions and a within-band coverage test on fresh generated paths. All alternatives are synthetic only. Retain the historical policy, prior seals and priority 6 deferral.

**D33 disposition.** [AT43 evidence](evidence/D33/README.md) gives RESEARCH FURTHER. Longer history recovered moderate signals. The original proposals lacked exact opening conditions. After adding them, the coverage test could reject rules because they deliberately abstained in another regime. The within-band comparison improved detection, but both conditional lower bounds and both expiry checks missed. Seven of eleven checks passed. Keep the alternatives synthetic only, preserve earlier judgments and defer priority 6. No historical policy relaxation.

## 31 December 2026 · D34 · Priority 5.9 combined training and early suspension

The operator requested the proposed follow-up to D33. The [prospective comparison](milestones/D34_suspension.md) fixes the cases, separate controls, loss monitor, retention criteria and expiry checks. No changes to historical qualification or priority 6.

**D34 disposition.** [AT44 results](evidence/D34/README.md) give RESEARCH FURTHER. The combined search detected 94 of 99 wide long signals and 95 of 99 narrow short signals. The six-trade rule reduced losses after expiry but failed both moderate retention checks and both conditional expiry checks. Fifteen of nineteen checks passed. Keep both changes synthetic only. Preserve the historical policy and priority 6 deferral.

## 31 December 2026 · D35 · Priority 5.10 discovery and recovery

The operator requested the two experiments proposed after D34. [Prospective protocol](milestones/D35_discovery_recovery.md) separates discovery generalization from recovery on identical frozen selections. Both are generated-only diagnostics. Preserve D34, the historical selector and priority 6 deferral.

**D35 disposition.** Both [AT45 studies](evidence/D35/README.md) returned RESEARCH FURTHER. Discovery met 11 of 13 checks. Shifted openings missed both capture and precision requirements on both sides. Recovery met 12 of 17 checks. Restarts improved the interruption cases, but five expiry checks missed. The original monthly pause also missed the 20% reduction threshold on both mid-month conditional cases. Keep the historical policy unchanged and priority 6 deferred. No retuning on either bank.

## 31 December 2026 · D36–37 · Priority 5.11 and automatic follow-up

The operator requested automatic follow-up until ready for priority 6. Freeze the [training and readiness plan](milestones/D36_training_boundaries.md) before drawing any seeds. Require separate replication and a local readiness review. No historical tuning, priority 6 enablement, model requests or external transfer.

**D36–37 disposition.** Each discovery evaluation met 12 of 13 checks. Both recovery evaluations met 17 of 17. The [joint review](evidence/D37/README.md) withheld readiness. On the two missed shifted conditions, the independently reconstructed matching proposal failed the adjusted sign test on 205 of 208 and 212 of 215 cash decisions. Keep all four outcomes and investigate the evidence horizon.

## 31 December 2026 · D38–39 · Longer evidence horizon

[Prospective response](milestones/D38_evidence_horizon.md) to the D36–37 failure. Require a full independent replication of the longer procedure including recovery, account for past searches and carry forward all eligibility gates. Preserve the previous verdicts.

**D38–39 disposition.** [Readiness review](evidence/D39/README.md) supports beginning read-only priority 6 engineering. All four extended banks passed their fixed checks. Earlier 22-month failures and the D31 historical rejection remain intact. The 44-month selector is experimental and synthetic only. The initial priority 6 scope is an explanation of existing evidence subject to local verification. No real requests, private data transfer, historical selection changes, release or trading authority follow from this decision.

## D40 · 31 December 2026 · Begin priority 6

The operator requested integration of remote main followed by implementation when ready. A fresh local reconstruction matched the [D39 review](evidence/D39/review.json) exactly. Proceed with the [read-only advisor](milestones/D40_read_only_advisor.md). A local approval covers only the displayed summary for explanation. No request to a model, transfer or operational authority is included.

**D40 disposition.** [Evidence](evidence/D40/README.md) qualifies local explanations and verification of structured proposed findings. No model quality claim is possible from this offline exercise. A separate synthetic study is proposed before any historical model access.

## D41 · 31 December 2026 · Synthetic advisor evaluation

Priority 6.2 implementation and a separate two-turn included-usage grant for [AT51](milestones/D41_synthetic_advisor.md). Only the fixed synthetic cases in two orders, instructions and schema may leave the machine. No paid fallback, repair, retries, historical data, tools or model-driven decisions. Keep the portal read-only. A saved report cannot grant another request.

**D41 disposition.** [AT51 passed](evidence/D41/README.md) for prioritization under explicit rules. The two responses agree on every case. The authority to request those turns is exhausted. Leave the existing local advisor and historical selector unchanged. A stronger blinded synthetic comparison is proposed before considering any historical model access.

## D42 · 31 December 2026 · Blinded comparison

The operator requested [priority 6.3](milestones/D42_blinded_advisor.md) and separately approved up to two signed-in, included-usage gpt-6.3-astra turns. Only fixed instructions, schema and twelve invented aggregate cases with opaque identifiers in two orders may be sent. No tools, fallback, private data, retries or follow-ups. Preserve previous gates and historical decisions.

**D42 disposition.** [AT52 passed](evidence/D42/README.md) for both readers. Both were exact on all twelve blinded pairs. Leave decision authority local. The model showed no accuracy advantage on this task. A future synthetic comparison of research planning could measure added value beyond explicit rules. No remaining model grant.

## D43 · 31 December 2026 UTC · Priority 6.4

The operator requested a prospective blinded comparison of sequential follow-up research. [AT53 design and independent key](milestones/D43_research_planning.md). Offline synthetic implementation and local commits only. D41 and D42 remain spent. No paid fallback, private transfer, historical research, final access, trading, release or push. Obtain a separate explicit model and usage grant before any real request. Preserve D31 REJECT and all 65 cash decisions.

**D43 offline disposition.** [Primary results](evidence/D43/README.md) record one missed opportunity and no premature or false claim. The proposed signed comparison remains unapproved. No conclusion on model value. Keep the primary and confirmation gates frozen. No real calls, historical change or new data access.

## D44 · 31 December 2026 UTC · Practical research preparation

Implement the recommended Windows preparation alongside the D43 evaluation track. [AT54 scope](milestones/D44_library_transfer.md) covers source and memory reconciliation, an editable research mandate and synthetic portal verification. No extension of spent model grants or previous historical permissions. No protected data, historical launch, trading or push.

## D45 · 31 December 2026 UTC · One D43 comparison

The operator separately authorized up to ten gpt-6.3-astra turns on the frozen D43 protocol via ChatGPT sign-in, included Codex usage only. Limit outbound content to fixed instructions, response schema, invented case IDs, symptoms, predicted results, available tests and that reader's observed steps. The reference trajectory was about 52,500 request and 3,100 response characters. Actual tokens vary. Stop on uncertain allowance, 90% usage, failure or invalid output. No retries, tools, private material or paid fallback. No model-driven historical decisions. Pin approval `2388e2c2ba0c63eae0c09fc53d60ccd7ee9bd40d1fe3c78f44f9dbf528b8370e` only for this process. Keep the committed command closed.

**D45 disposition.** [The ten signed-in turns](evidence/D45/README.md) exhausted the grant. The model gained one bit on P6 and saved one experiment on W6. The frozen verdict is NO ADVANTAGE. Neither 4.29% nor 3.03% reached 5%. Preserve deterministic authority. No retries, new requests or historical decisions.

**D44 disposition.** [Synthetic reconciliation](evidence/D44/README.md) passed across three isolated Windows roots. The Mac library remains the simplest option if available. No private file transfer, new historical run, protected access, trading or release occurred.

## D46 · 31 December 2026 UTC · Windows transfer and continuity

The operator requests the historical development dataset on Windows and a durable multi-machine research plan. [AT55](milestones/D46_portable_development.md) covers the D26 copy and its D31 handoff only. Keep private material on operator-controlled storage. Preserve the Mac library and all later attempts. The architecture plan is prospective. Historical execution still requires separate permission.

**D46 disposition.** [AT55](evidence/D46/README.md) verified the synthetic Windows path only. The requested Mac data has not arrived. The [continuity plan](research_continuity.md) recommends one Windows writer, closed generations and offline verification before recovery. No authority to start a historical job or configure external replication follows from this plan.

**D46 operator receipt · 31 December 2026 UTC.** The redirected Mac Downloads folder became accessible. [The private D26 import and D31 reconciliation](evidence/D46/README.md) passed using the digest computed directly from the original Mac ZIP and checked against the VPS copy. Preserve the existing REJECT verdict. Inventory merge, historical execution and full library recovery remain separate.

## D47 · 31 December 2026 UTC · Closed-library continuity

Implement the recommended [backup and restoration](milestones/D47_closed_backup.md) for isolated development workspaces. Use the local D46 workspace for a private recovery drill after synthetic checks. Keep the Mac originals, access history and prior limits intact. Historical work, inventory merge, provider use and remote replication remain outside this grant.

**D47 disposition.** [AT56](evidence/D47/README.md) verified a local closed snapshot and cold restore. The D46 dataset and unmerged prior history were preserved. Require direct runtime compatibility before publishing a restored workspace. The code archive preserves original working file bytes alongside Git. The original VPS remains the only working copy. No off-host replication or ongoing backup job was enabled.

## D48 · 31 December 2026 UTC · Google Drive workspace

Implement [AT57](milestones/D48_drive_sync.md) as a separate opt-in launcher on the existing application. The operator chose a dedicated account and a free-only design. Use provider-assigned unique creation IDs as the serialization point. Avoid a mutable latest-file pointer. Keep the offline environment, production windows, private D46 library and old research untouched.

**D48 provider boundary.** The operator approved interactive Google sign-in on the VPS and one encrypted synthetic transfer. The live round trip succeeded. This approval excludes private research, datasets and code. Keep initialization explicit. A managed dashboard is available only through the separate launcher. Scope write operations to development research compatible with D47. No force takeover on a missing machine. Preserve original verdicts, consumed grants and the independent local backup.

**Platform decision.** Default recovery still requires the recorded engine. For a new development working copy only, offer an explicit Windows/macOS handoff check. Require matching Python implementation and patch version, every installed distribution and version, every engine file and calendar digest, lock bytes and both reference Python backend identities. Ignore only file ordering and separator differences and the platform interpreter build suffix. Preserve historical engine identities. Confirm on physical Mac hardware before relying on this path.

## D49 · 31 December 2026 UTC · Mac and Windows rehearsal

The operator requested implementation of the [D48 follow-up](milestones/D49_machine_drill.md). Use the dedicated Drive account for a generated research handoff first. Keep the synthetic pairing key distinct from any historical key. Reconcile the original library before private activation. A redirected folder allows file exchange only. Do not infer execution on macOS from that connection.

**D49 transfer authorization.** The operator approved moving the rehearsal kit to Mac Downloads over Remote Desktop. It contains the D49 code package, Mac helper, desktop OAuth client configuration and a disposable synthetic invitation. Leave Windows sign-in tokens, credential stores, historical keys and private libraries on their respective hosts. The grant does not bypass the physical Mac rehearsal or original history checks.

**D49 physical rehearsal.** The operator completed the Mac run and skipped the path prompt because the original folder was unknown. Windows verified the encrypted second-device publication and a fresh generation 3 restore. Match the original session and sealed report on the Mac before staging. The offline finder keeps the source path on the Mac. A successful synthetic restore leaves historical scope and grants unchanged.

**D49 source correction.** The original Mac inspection passed the lock check and rejected the one-dataset assumption. The verified D31 inventory binds eight prior grids to an earlier January–June 2023 extract. Windows independently reconstructed the exact digest from the longer approved development CSV. Allow only that specific companion when the four report seals, instrument, timezone, bytes, row counts and prior grid history verify. Keep the Windows recipient single-source. No new historical exposure, merged results or revised verdicts.

**D49 private approval.** The operator explicitly approved generation 1 of the reconciled Mac development copy on the dedicated Drive, future managed backups and VPS pairing with decryption for a verified restore. The matched scope contains two sources, 23 sessions, 48 runs, 720 grids, no additional grids and 67 access events with their artifacts. Recheck the originals and pinned copy. Send a public recipient key to the Mac and return only a sealed pairing response. Verify its digest independently in the Mac terminal before VPS enrollment. Preserve the original libraries and D47 archive. No new historical execution, AI requests, final access, release to trading or Git push.

**D49 private handoff verified.** Use the paired managed profiles for the reconciled history. Mac generation 1 passed the independent Windows restore and a fresh profile check. Preserve the original libraries and D47 archive for recovery. Keep research execution and new model calls under their separate approvals. Passive recovery grants neither. The operator still needs to retain a private offline recovery code.
