# 04 · Proposed architecture and contracts

## Implemented M6 boundary

[Validation preview](../../alphaquest/validation_plan.py) binds the reviewed recipe family, observed dates, calendar, fold settings, policy snapshots, engine, source and work ceiling. The procedure hash excludes source prices. The experiment hash binds them. The [runner](../../alphaquest/validation_run.py) uses guarded window reads, native execution and separate fit and evaluation submissions through the session worker. It reads back all decisions from the committed ledger before requesting outer windows. Each selection hash binds the procedure, training executions and decisions. A separate assessment hash adds the experiment. Reports use existing session storage and Job history.

[Campaign review](../../alphaquest/validation_campaign.py) reconstructs IS checks on reviewed synthetic campaigns. A separate operator request checks the existing OOS family and compatible Monte Carlo report. The existing procedure service owns any final reservation. These three examples share no promotion or selection channel. The [demonstration](evidence/M6/README.md) describes their different populations.

## Implemented M2.1 boundary

The Research pilot has two choices. Scripted is the offline control. Codex is the only generative adapter. The installed [Codex app server](https://developers.openai.com/codex/app-server/) runs as a temporary child over standard input and output. AlphaQuest owns its lifetime. There is no additional listener, scheduler or catalogue.

1. Preview pins the CLI binary digest, model, prompt and schema, approved fields, call count, timeout and usage threshold. The launch and each planner step revalidate that preview. The authority comes from the host setting and the local operator's selected plan. The digest is public and provides change detection only.
2. The existing session worker persists a pending attempt before calling the connector outside the catalogue lock. After ChatGPT authentication it opens an isolated ephemeral thread, checks the effective permissions and verifies ordinary usage. No shell, environment, inherited instructions, built-in tools or dynamic tools are granted to the model.
3. A preflight quota deferral refunds the unused slot and records the next check in the session. The existing deadline timer restores it after restart. A crash with an unresolved attempt closes the session conservatively. AlphaQuest never resends an ambiguous request.
4. Only the validated proposal can request an existing grid. Persist context, request digest, accepted fields, failure codes and reported token totals. Recheck the source, previous claims, approval and deadline before creating a child. Sealed reports replay without a CLI, including the historical M2 request format.

See [operating instructions and limits](evidence/M2.1/README.md). The general architecture below includes future capabilities.

## One portal, bounded operations

**Implemented M5 pilot.** A [local planner](../../alphaquest/recipe_plan.py) verifies the original development seal, data grant, rule, calendar, costs and policy before proposing one bounded recipe. A refusal or an abstention can finish with zero backtests. An explicitly permitted repair adds one revision. Each launch records proposal history separately from numerical identity. A changed title alone can reopen verified results. A different effective cutoff, protective level, source, price assumptions or engine creates a different experiment.

The [adapter](../../alphaquest/strategies/opening_recipe.py) uses the ordinary StrategyDefinition contract within Research only. The manual registry stays closed. It computes features on completed prefixes and has no accelerated feature cache. The [worker](../../alphaquest/recipe_report.py) rehydrates the definition against current code, calls create_strategy, execute and generate_report, and returns the compact report and original CSV and decision streams. The session owns the sealed export. There is no manual RunStore admission or second copy in a campaign. The native manifest is named native.json inside the export. Its report pointer is adjusted to that filename. No execution calculation is rewritten.

M4 and M5 share the selected read, one-worker reservation, dispatch fence, bounded checkpoint and publication recovery. A recipe references its parent study and has a separate report version. Only studies enter the event index. Existing session deletion guards retain the source. Historical review verifies the saved files and ledger without compiling the old program. Reuse additionally requires a current definition, exact experiment and current source authorization. Older engines cannot resume new work.

**Implemented M4 pilot.** [Event studies](evidence/M4/README.md) use the [closed protocol](../../alphaquest/event_plan.py), [selected observations](../../alphaquest/event_detection.py) and [paired measurement](../../alphaquest/event_measurement.py). The [session action](../../alphaquest/event_sessions.py) uses the existing optimization executor, shared Runtime and one isolated child. A transient publication checkpoint and a scoped index in the backtest catalogue support restart and [verified evidence](../../alphaquest/event_evidence.py). Uncertain dispatch stays charged. Completed identical experiments reopen by reference. The new local projection has no outbound permission.

**Implemented M3 pilot.** [Discovery sessions](evidence/M3/README.md) use a separate `discovery-is-v1` mandate, closed `opening-rival-v1` proposal and `discovery-evidence-v1` export. The [memory index](../../alphaquest/discovery_memory.py) is additive in the backtest catalogue. A revision references the verified session seal. Family and thesis snapshots, parents, approved sources, dispositions and prior links live in the immutable report. Scope filtering precedes loading reports. The [planner](../../alphaquest/discovery_planner.py) replays from the frozen development projection. Only a registered eligible anchor can bind a child. Reuse and proposed reversal designs can settle without a child. The pilot reads all eligible prior revisions on verification and has no large-library throughput claim.

The operator submits a versioned mandate in Research. The FastAPI application owns validation and durable state. An application-lifetime coordinator advances ready actions via short callbacks and bounded reconciliation on startup and completion. It reuses current queues, stores, shared Runtime, catalogue locks and report readers. No second job runner, results database or waiting browser. In-flight provider I/O must have a timeout and release database locks. No analysis worker blocks waiting for a child on its own executor.

```text
Operator → preview → sealed session → ready action → policy and resource checks
                           ↑                         ↓
            scoped next proposal ← verified event ← ordinary job / model adapter
                           ↓
                  frozen assessment → evidence report → human review
```

M1 supplies known actions from the approved plan. M2 adds a proposal source behind the same validator. M3–M5 add typed research actions. M6–M7 introduce a separate assessment context. M8 reuses start for an authorized recurrence. A provider has no direct call path to the portal.

## Logical records and ownership

Use additive, versioned metadata in existing catalogues. Proposed names specify semantics and uniqueness. Review schema migrations in M1. Store authoritative child results only with their original owners.

| Record | Key and required content |
|---|---|
| Session, backtest catalogue | Session UUID, unique operator request ID and canonical request hash, frozen mandate and preview hashes, actor, scope, UTC start/end, zone, policy versions, stop intent, revision, lease generation, state, next eligible action and report reference |
| Action, same catalogue | Unique session + decision sequence + action ID, parent, canonical inputs, source and code identities, budget reservation, child kind/ID, attempt, timestamps, terminal reason, verification outcome |
| Ledger, same catalogue | Append-only ordered events, old/new state, idempotency key, reserved/spent/released/uncertain resources and units. Materialized totals reconcile to ledger. No prompts containing credentials. |
| Family and thesis, same catalogue | Family ID, thesis revision, parent hypotheses, normalized rule identity, evidence links and scope, first seen, experiment membership, negative results, retirement reason and separately logged annotations |
| Provider exchange, restricted metadata | Request hash, model/version, prompt/schema versions, sanitized context and validated proposal or refusal, attempt ID, usage, price snapshot, external response ID if available and reason. No private model reasoning. |
| Analysis link, analysis catalogue | Unique session action key to child analysis ID and evidence digest, created in the analysis owner's transaction. Preserve shared-consumer identity. |
| Report, existing publication infrastructure | Immutable manifest, selected claims with source pointers, funnel, limitations, expense reconciliation and archived JSON/CSV. New session report kind must support zero child runs without inventing a source backtest. |

A child reference carries catalogue kind, ID, policy, source digest, artifact digest, permitted role and date span. Use canonical decimal units for money, integer token/worker/trial counts and UTC instants. Keep model, planner and selection policy hashes separate from strategy, execution and provider numerical versions.

## Suggested portal interfaces

The M1 implementation under `/api/research-sessions` includes settings, preview, launch, history, detail, stop, report and downloads. It automatically continues verified interruptions on startup. M2 adds an adaptive mandate and POST `/{id}/replay` for offline decision verification. The explicit resume route below remains a proposal. See the [M1 pilot](evidence/M1/README.md) and [M2 implementation contract](evidence/M2/contract.md).

| Operation | Contract |
|---|---|
| POST /preview | Validate schema, dataset scopes, split, execution costs, capability, total work and downstream side effects. Return bounds, blockers, preview hash and policy versions. No price read outside approved coverage. |
| POST collection | Supply request ID, mandate, preview hash and confirmed fixed counts where required. Recompute under admission guard. Same ID and body returns canonical session. Different body or stale preview conflicts. |
| GET collection or /{id} | Paged history, revision, progress, budget and verified child links. No planning on read. |
| POST /{id}/stop | Record monotonic stop intent and expected revision atomically. Repeated stop is safe. Never cancel another consumer's work. |
| POST /{id}/resume | Explicitly retry a recoverable interruption under the same scope, deadline and evidence. A stopped or expired session needs a new approved run. |
| GET /{id}/report and /{id}/downloads/{kind} | Serve checked artifacts for the caller's role and allowed kinds only. Never regenerate or trigger assessment from GET. |

Use validation errors for invalid contracts, conflicts for stale revisions or changed evidence, explicit unavailable reasons for missing prerequisites and a retry time for transient contention. No mutation by GET. Use strict schema versions and reject unknown fields.

## State and admission

* Proposed session states are DRAFT → QUEUED → RUNNING → DRAINING → COMPLETE, PARTIAL, STOPPED or FAILED. PREVIEW is a projection of a draft. RECOVERING reconciles nonterminal states before any new claim. Record terminal reason independently, including deadline, budget, operator stop, lost evidence and provider fault.
* A branch can finish REJECTED, BLOCKED, INCONCLUSIVE or RETAINED. Job completion alone has no scientific verdict. COMPLETE with an empty shortlist differs from PARTIAL with missing work. FAILED means a trustworthy report or execution contract could not be established. Preserve diagnostic metadata even if publication fails.
* Each action transitions proposed → validated → reserved → submitted → running → verified → settled. Rejection, deduplication, failure, cancellation and uncertain external delivery have explicit events. Write the order of observed completions and decision inputs. Concurrent work cannot change tie-breaking.
* An idempotent session request is distinct from an experiment identity. Include hypothesis version, full canonical rules and effective parameters, exact data and auxiliary series, clock, ordered window membership, costs, engine, phase, seed, policy, benchmark and data role in the latter. A new attempt is still logged on a validated cache hit. A changed scope is a new assessment. Invalid cached evidence can never count as a pass.

## Dispatch and recovery protocol

1. Claim one session revision with a fenced lease. Check stop and time, prerequisites, source access, fingerprints and all budget dimensions. In a short backtest DB transaction append the decision and reserve its worst case. No model or simulation inside a transaction.
2. For a grid, factor the ordinary validation path so the agent uses a pinned session plan without calling the manual split upsert. Set automatic_prop false on exploratory grids. Bind OptimizationStore.create using its existing connection argument and save the child ID in that same transaction. Submit only after commit. Preserve manually created records.
3. For an analysis, commit intent first. In the owning database atomically find or bind the unique action key and child. Attach the ID back to the session. After a crash, query the binding before issuing any retry. If an owner lacks this guarantee, block integration until it has it. Maintain existing lock order and callbacks, never hold both DB transactions across a wait.
4. Collect terminal evidence, verify source and publication checks, settle once, then advance or drain. Reconcile lost notifications via a bounded internal sweep of active sessions. An expired lease cannot submit or settle. During shutdown stop claims and retain durable state.
5. At startup reconcile queued, running and interrupted child identities against actual owner status. Reuse complete verified artifacts, reattach to active children, resume only supported incomplete work with unchanged identities, and record all new attempts. A changed engine, source or ambiguous provider charge requires a visible blocker. Recovery never renews budgets, deadlines or authorizations.
6. A terminal report freezes input references and charges, including conservative uncertain amounts. Later settlements are linked amendments. Pin active evidence and make deletions disclose dependencies. If a referenced object is later removed under the normal authorized workflow, preserve the manifest and history, mark unavailable and refuse fresh reuse.

## Hard limits and estimates

Before admitting work require **spent + outstanding + worst new charge ≤ authorized limit** for each additive resource. An uncertain charge remains outstanding. Reject overflows and unknown bounds. Use cold-work upper bounds before reuse. Store counts for proposals, unique configurations, native executions including stressed reruns, forecast paths, sampled events and provider attempts separately. Actual cache hits release unused compute reservations without erasing attempted searches.

Use Runtime slots for instantaneous CPU limits. Enforce peak memory and scratch/retained bytes through a tested child or OS quota and conservative admission, with space reserved for settlement and reports. If a required hard boundary is unavailable, disable that workload. Do not place the portal or unrelated processes inside a destructive watchdog. Observe shared load and defer on contention. Bound model calls by maximum billed input, output including reasoning, tool fees and published tier. Disable unbounded fees, hidden transport retries and unpriced tools.

An elapsed-time budget closes new admission. Use a fixed UTC deadline plus a monotonic elapsed clock while running. On clock uncertainty after restart, stop admission. Preflight expected work against a shutdown reserve. At cutoff request cooperative stop, drain owned work and expose overrun in the report. A hard kill at the deadline is outside the proposed contract. If hard elapsed termination is required, qualify an isolated worker design first. Existing exact-count confirmations cannot be synthesized by AI. Use a preconfirmed exact plan or defer that branch.

## Failure containment and rollout

Start with a disabled-by-default portal feature and a temporary local root. Use reversible additive migrations with a backup check, schema version and old-record reader tests. Rehearse rollback by disabling new admissions, draining, keeping evidence readable and restoring the earlier application against a compatible test copy. Never drop history. Review global engine fingerprint changes before rollout. Do not exclude any calculation source to preserve cache hits. Audit generated-definition identity through processes, caches, deletion paths and sealed downloads. Keep production desktop access outside this design.
