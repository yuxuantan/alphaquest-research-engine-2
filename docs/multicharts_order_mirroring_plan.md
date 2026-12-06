# MultiCharts strategy order mirroring implementation plan

Original plan prepared on December 1, 2026 after the user's policy decisions.
The revised implementation and dedicated Paper Trader qualification are complete
for their declared scope. The current delivery and qualification boundaries
are recorded in [implementation status](multicharts_order_mirroring_status.md).
The plan below defines the acceptance requirements; it is not completion evidence.

## Architecture diagram

Current source architecture, recorded December 6, 2026. The boxes inside the
runtime are logical components of one shared MultiCharts routing assembly, not
separate services. Quantity projection is implemented in the same reducer as
the trade ledgers. The December 5 sizing update is locally tested and compiled
against the exported SDK; installed paper verification remains outstanding.

```mermaid
flowchart TD
    Strategies["Strategy signals on primary charts"]
    Leader["Leader account orders"]
    Capture["Strategy instruction capture"]
    Settings["Follower selection and quantity settings"]

    subgraph Runtime["One shared MultiCharts routing runtime"]
        Core["Attribution, order-state reducer<br/>and per-strategy trade ledgers"]
        Sizing["Frozen per-trade quantity mapping<br/>Copy / Fixed initial / Multiplier"]
        Journal["Durable journal<br/>Background disk writer"]
        Dispatch["Command dispatcher<br/>and SDK adapter"]
        Events["Broker event pump"]
    end

    Followers["Selected follower accounts<br/>Can be shared by multiple strategies"]

    Strategies --> Leader
    Strategies --> Capture
    Capture --> Core
    Settings --> Core
    Leader -->|"Accepted orders and fills"| Events
    Events -->|"Reconcile actual state"| Core
    Core --> Sizing
    Sizing -->|"Follower command intent"| Journal
    Journal -->|"Persisted before submission"| Dispatch
    Dispatch -->|"Place / modify / cancel"| Followers
    Followers -->|"Acknowledgements and fills"| Events
```

`AQMultiAccountRouting` captures authored instructions and exposes the picker;
`AQOrderMirrorHost` coordinates the elected event pump, attribution and SDK
integration. `AQOrderMirrorCore` maintains the ledgers and projects each
follower's quantities. `AQOrderMirrorJournal` persists state and command intents;
`AQOrderMirrorDispatch` and the SDK adapter submit eligible durable commands.
The journal-to-dispatch arrow denotes a durability gate, not SDK calls made by
the disk writer. Settings, mappings and ledger state are also journalled for
restart recovery.

The leader still determines which opportunities exist. Shared trade visibility
does not provide independent follower strategy execution or account-wide entry
policies. Manual leader actions are excluded from copying, and SL/TP remain
optional. See [design limits](multicharts_order_mirroring_release.md#limits-leader-dependence-and-account-policies),
[quantity semantics](multicharts_follower_quantities.md), and
[qualification status](multicharts_order_mirroring_status.md).

## 1. Agreed behavior

The selected strategy's authored orders drive the follower. Mirror market, stop,
limit and supported stop-limit orders, their quantities, prices, time-in-force,
expiry, explicit withdrawals and supported parent/OCO relationships. Incorporate
confirmed executions into synchronization.

- SL and TP are optional. Create, change and remove them only when the selected
  strategy does so. The absence of either order is a valid strategy state.
- Manual orders, manual modifications/cancellations of strategy orders and manual
  Close Position actions on the leader are excluded.
- Multiple selected strategies can have overlapping trades on one follower,
  including opposing trades on the same contract.
- Market correction is configurable, with a specified delay and price-deviation
  policy. Every correction has an attributable strategy trade and reason.
- Reconnection or restart requires an explicit operator choice before entering
  a missed trade.
- Isolate a failed follower while continuing to reconcile its existing orders
  and exposure. Other follower accounts and the leader continue.
- Use the same actual contract and 1:1 quantities initially. These are planning
  assumptions carried forward from clarification. Symbol display aliases must
  resolve to the actual broker contract, exchange and expiry.

Synchronization has two measurements. Order synchronization compares authored
working orders and follower acknowledgements. Execution synchronization compares
attributed strategy exposure with follower exposure, accounting for outstanding
commands. Display both. A pending acknowledgement or unresolved discrepancy cannot
be displayed as synchronized.

Independent accounts can have different fill prices, timing and partial fills.
Market correction offers convergence under the configured policy. Unsupported
broker features or ambiguous attribution produce a visible unresolved state.

## 2. Current implementation and required changes

`multicharts/AQMultiAccountRouting.cs` provides `Enter`, `Reverse`, `StopEntries`
and `Flatten`, with follower brackets derived from strategy calls. It polls
snapshots, tracks its own tickets and grants one strategy ownership of an account.
It has no general leader-order revision stream or durable recovery mapping.

Replace account-wide exclusive ownership with a per-strategy/trade execution
ledger and account-wide reconciliation. Replace derived follower brackets with
mirroring of the strategy's actual authored order lifecycle. Retain the existing
account picker and workspace selections as the normal entry point.

All five integration points are included.

| Signal | Lifecycle that its adapter must publish |
| --- | --- |
| Noise | Entry, native SL/TP generation, explicit trail/time exits and reversal |
| Overnight Bias ORB | Entry, initial and subsequent bracket orders, time and session exits |
| Relative Strength | Entry, optional range-based SL/TP, timed exits |
| Twin Continuation | BO stop entries and OCO, MO market entries, optional exits, native-to-named exit transitions, session exits |
| VWAP Pullback ADX | Sized entry, delayed optional bracket, repeated bracket maintenance, cutoff and session exits |

Each adapter publishes an explicit complete desired order set at its normal
decision boundary. An omitted order means withdrawal only after that boundary
has completed. A timer/inspection callback never withdraws orders or generates
a second strategy decision. The installed host can label the first actual
completed-bar callback as Timer and deliver no Default/Close for that bar.
Classify that one callback by its previously unprocessed completed-bar boundary;
it must deliver the strategy decision without SDK draining. Subsequent timers
remain inspection-only. Keep each signal's once-per-bar guard. Repeated
submission of an identical managed order must remain one logical order.

## 3. Source attribution and manual intervention

Use two inputs together.

1. Instrument the five strategy adapters to publish stable strategy instance,
   trade and logical order identities, revisions and desired order definitions.
2. Observe actual leader order acknowledgements, fills and replacements through
   TradeManager, and correlate them to those identities.

Persist a unique instance ID with the existing follower workspace payload.
Duplicating a chart must create a new instance identity. Restarting an existing
chart must recover its identity. Strategy names, price/time proximity and account
net position alone are insufficient attribution.

The initial source contract mirrors a strategy revision once its corresponding
leader order is accepted/working or already filled. A leader rejection prevents
admission of that revision. Native attached exits require parent/activation
semantics from the adapter and host observations, so they cannot activate as
unrelated follower entries.

The published SDK describes `IsManual` as order creation provenance. It does not
establish edit provenance for a later change to that order. Correlate strategy
revision requests and observed broker outcomes. Do not infer that every change
to a strategy-created order came from the strategy. Validate this distinction
on the installed host before admitting the capability. [Collections elements](https://www.multicharts.com/trading-software/index.php?title=4.7.5.2.1_Collections_elements)

An unmatched edit, cancellation or execution following an unmatched edit becomes
external intervention. Record it without issuing corresponding follower changes.
Retain the last valid follower intent, continue tracking its orders and fills,
and suspend new copying/corrections for that leader trade until attribution is
resolved. This prevents a market correction from indirectly copying the excluded
manual action. Existing follower orders can still execute during this interval.

A manual leader Close Position must not set follower targets to zero. Detect and
exclude the resulting platform cancellation cascade for the affected trade as
well. If the host cannot distinguish that cascade from a strategy withdrawal,
mark the trade externally changed and request explicit reconciliation.

After intervention, the operator can explicitly adopt an identified strategy
revision or detach the affected trade. Neither choice silently places a missed
entry. Further unrelated strategy trades can run when account attribution remains
sound. Platform-generated exits, including native SL/TP and GenerateExitOnClose,
must be attributable to a strategy-authored instruction to be mirrored.

## 4. Shared coordinator and host integration

Retain `AQMultiAccountRouting` as the public function and picker integration.
Behind it, introduce a shared coordinator, SDK adapter, order state reducer,
per-trade ledger and durable journal. Keep the numerical/order state code free
of UI and SDK calls so execution races can be exercised deterministically.

One elected host-supported calculation callback owns coordinator pumping within
the MultiCharts process. Define ownership transfer when its study stops. Broker
SDK access stays on a verified supported host thread. Event callbacks enqueue
small immutable records and return. Pure state reduction and background journal
IO may use separate workers, with immutable messages crossing those boundaries.

TradeManager updates are delivered during `ProcessEvents()` on its calling
thread. Events alone do not eliminate pumping. Subscribe once per actual manager
instance, deduplicate observations across study managers, and verify whether a
shared manager is supported. Avoid modifying filters shared by unrelated studies.
Handle collection reload boundaries explicitly. [TradingData event behavior](https://www.multicharts.com/trading-software/index.php?title=4.7.5.2_Receiving_Data._TradingData)

Use a bounded pump interval while active, plus an idle heartbeat. Establish the
supported scheduling resolution in M0. Pin each profile's selected account and
symbol during an atomic command. Serialize that profile's commands, without
holding a global state lock across network or SDK calls. Prove host threading
support before parallelizing SDK work across profiles. If the SDK blocks all
profiles on one thread, measure and expose that limitation.

## 5. Identity, commands and order state

Store these relationships explicitly.

- Strategy instance -> trade -> logical order -> revision.
- Logical order -> leader internal IDs, broker IDs and replacement chain.
- Logical order and follower -> follower IDs, replacement chain and command IDs.
- Trade -> entry/exit role, parent linkage and OCO groups scoped to that trade.
- Follower account and contract -> all attributed trade positions and broker net.

Broker order IDs are scoped to their profile/account/session as required by the
adapter. Track identifiers that remain meaningful across reconnect. Preserve
the original submitted quantity, cumulative fills, remaining quantity, confirmed
working quantity and revision independently. Use integer ticks for price equality
and exact whole-contract quantities.

Each command moves through recorded, sent, awaiting outcome, acknowledged,
rejected or uncertain states. Price/quantity revisions have monotonically
increasing identities. Ignore duplicate outcomes and prevent older updates from
reverting a confirmed newer state. Use source timestamps and durable local
sequence numbers without assuming a global chronological order across SDK
collections.

Use `ModifyOrder` only for qualified fields. If a field requires replacement,
await cancellation/fill resolution, recompute remaining quantity and submit the
latest valid revision. A replacement may lose queue priority. Preserve OCO and
parent relationships across replacements, including group-wide effects of
cancellation. Capability admission covers order type, TIF, expiry, quantity
rules, price rounding, OCO hosting and modification behavior. [TradingProfiles operations](https://www.multicharts.com/trading-software/index.php?title=4.7.5.3_Trading_Functionality._TradingProfiles)

A returned local ID is submission evidence. Broker state must establish working
or final status. Disconnect-related Saved status and tracker deletion are not
proof that an exchange order was canceled. Ambiguous OCO results retain every
known leg and freeze further submissions until reconciled.

## 6. Overlapping strategies and execution reconciliation

Maintain separate signed fill ledgers for each strategy trade. At account and
contract level, broker net must reconcile to the sum of all attributed fills,
plus any explicitly identified external exposure.

For example, A long 4 and B short 2 yield broker net long 2. A's strategy exit
selling 4 legitimately leaves B short 2. A close must therefore use A's remaining
trade quantity. Clipping A's close to broker net 2 would leave incorrect exposure.
Similarly, broker net zero can contain offsetting live strategy trades.

Keep exits and OCO groups scoped to their originating trades. An exit for A
cannot cancel B's orders. Attribute every actual follower fill by mapped order.
Use a deterministic, journaled allocation if a trade contains multiple entry
lots. Native broker fills remain actual transactions even when strategies net.

Validate broker support for these order actions. Some broker reduce-only or
account-wide OCO rules can conflict with virtual per-strategy positions. Those
combinations remain visibly unsupported until an implementation demonstrates
their semantics. Independent gross positions and per-strategy P/L are ledger
views when the broker reports one net position.

For each trade, track the target from eligible leader fills and the follower's
actual attributed fills. Correct the difference only under the captured policy.
Reserve the expected effect of pending commands so duplicate callbacks cannot
submit the correction twice. Resolve conflicting order quantities before
correcting. Entry and exit fills racing cancellation are applied before the next
command is calculated.

When a follower exits before the leader, record the divergence and its cause.
An automated re-entry is a new exposure-increasing correction governed by the
entry policy. A late leader bracket cannot reopen an already closed follower
trade as an unbound sell/buy order. Keep that revision pending until there is
corresponding attributed exposure, or until the leader closes the trade.

Terminal leader trade revisions supersede earlier pending actions. A delayed
entry or stale bracket cannot execute after the trade is closed.

## 7. Configurable correction policy

Add settings to the existing Follower Accounts workflow, scoped per strategy and
follower and captured with each trade. The following controls are proposed.

| Setting | Defined behavior |
| --- | --- |
| Entry correction | Disabled or market correction, including follower underfill and early-exit re-entry |
| Exit correction | Disabled or market correction for excess remaining trade exposure |
| Grace delay | Earliest correction time after confirmed divergence, separately for entry and exit |
| Maximum age | Last eligible time for a correction, distinct from the grace delay |
| Maximum deviation | Maximum adverse movement in whole ticks from the triggering leader execution price |
| Quote freshness | Maximum age of the executable ask for buys or bid for sells |
| Command timeout | Deadline after which a missing acknowledgement becomes uncertain |

For a newly observed cumulative partial fill, derive the incremental leader fill
price from cumulative quantity and average-price changes when the SDK provides
sufficient evidence. Otherwise expose an unresolved reference instead of using
an invented price. Map that reference to the matching quantity allocation.

Evaluate age and deviation immediately before sending. A market order can slip
beyond the observed threshold after submission. The deviation setting is a
pre-submission guard, with actual slippage reported. A guaranteed fill-price cap
would require a distinct marketable-limit policy.

If disabled, expired, outside the deviation limit or without a fresh quote,
display Awaiting decision and the outstanding exposure difference. Avoid endless
automatic retry loops. New cumulative fills or explicit operator action can
change that decision. Configuration must contain explicit numeric settings
before automated corrections are enabled. No delay or deviation values have
been approved in this planning exchange.

SL/TP presence is not an admission rule. Missing SL/TP does not initiate a
flatten. A requested order that fails to mirror is an order-sync error handled
through command reconciliation and follower isolation.

## 8. Persistence, restart and failure handling

Append order mappings, intent revisions, executions, policy snapshots, commands
and operator recovery choices to one versioned journal. Write command intent
durably before transmission and record the returned IDs/outcome afterward.
Perform IO on a bounded background writer. A command awaits a durable-write
acknowledgement through scheduling, without blocking a chart callback on disk IO.

Checkpoints bound replay time. Compact settled trades only after final-state
reconciliation and durable checkpoint acknowledgement. Keep lightweight duplicate
detection records for the supported reconnect/replay window. Set retention and
rotation limits for both journal and audit exports, preserving unresolved trades.
Disk failure or unresolved journal backpressure blocks new submissions and
raises a visible persistence error.

A crash between send and acknowledgement creates an uncertain command. Search
broker state using recorded identity and a broker-supported client command key
where available. Never reissue solely because a local acknowledgement is missing.
If the API offers no unambiguous recovery key, require an explicit operator
resolution. Local journaling alone cannot guarantee exactly-once broker effects.

On restart/reconnect, reconcile working orders, execution history and positions
against the checkpoint. Then show the identified missed entry with trade,
quantity, current price, age and leader status. Offer explicit Join current trade,
Skip this trade or Continue paused choices. Joining creates a fresh policy-checked
command. Skipping establishes an exclusion for that trade, so periodic
reconciliation cannot later enter it. No entry follows a timer expiry alone.

A missed leader exit for an already held follower trade is an exit reconciliation
subject to the captured exit policy. A command that would establish fresh opposite
exposure is classified as an entry requiring the reconnect choice.

Known order rejection can isolate its route while attribution remains sound.
Uncertain account net, unknown orders or external follower fills can require
pausing new entries for every strategy using that follower account/contract.
Continue observation and only attributable existing-order management. Healthy
accounts continue. No automatic follower error closes unrelated accounts or the
leader.

## 9. Resource and responsiveness budget

Index active state by account, contract, strategy, trade and order ID. A normal
order event should process only that logical order and its followers. Expected
processing is proportional to affected followers. Startup/recovery snapshot work
is proportional to relevant broker history and active state.

SDK `Items` returns a copy. Build the relevant indexes once per recovery snapshot,
then update from events. Avoid per-chart/per-follower full-history copies and
linear searches. Keep closed history out of the active object graph.

Use bounded input, command and persistence queues. Prioritize fills, cancellation
outcomes and exit reconciliation. Coalesce only revisions proven equivalent for
execution, never across a fill, withdrawal, OCO transition or side change. Bound
work per host callback and rotate healthy profiles fairly. On queue overload,
pause new entries, preserve known unresolved state and initiate snapshot recovery.
If complete reconstruction cannot be established, expose uncertainty rather than
discarding it as successful synchronization.

Export throttled UI status and rotated audit records. Record causal order events
and commands once. Quote updates, timers and unchanged state must not produce
unbounded logs or durable writes. Dispose subscriptions when registrations leave,
while recovery ownership persists for live orders. Detect duplicate coordinators
and routing cycles. Initial scope is one MultiCharts process, with exclusive
router ownership of its configured follower destinations across processes.

M0 records the actual Windows VM hardware and ordinary chart baseline. M8 measures
incremental private memory, allocation/GC, CPU time, callback duration, queue age,
dispatch latency and broker acknowledgement latency separately. The following
are proposed qualification targets, subject to the documented VM baseline.

- Representative load of 10 strategy instances, 10 followers and 100 active
  leader orders in total, yielding up to 1,000 mapped follower orders.
- Sustained 100 leader changes per second and a 10-second burst at 1,000 per
  second, including fills and cancellations. Respect actual broker rate limits.
- Incremental active coordinator memory below 64 MiB at representative load and
  bounded retained state as settled trades accumulate during a two-hour soak
  after warm-up. Record memory growth and archive progress across the interval.
- Idle coordinator CPU below 1% of one logical core. Sustained CPU below 10% of
  one core at representative load, with bounded GC pauses.
- Reducer callback p99 below 2 ms. Eligible event-to-dispatch p99 below 100 ms
  under sustained load, including durability and event-pump delay. Report broker
  blocking/acknowledgement separately. Configured grace periods are also separate.
- Primary chart callback candidate p99 minus matched baseline p99 at most
  1,000 ms. Report total callback p99, CPU contention, measurement resolution
  and the paired-callback differences separately.

The user approved the two-hour retention interval and subsequently allowed a
one-second p99 increase on December 4. This revision interprets that allowance
as replacing the previous 10 ms total cap and 2 ms increase limit. Earlier
eight-hour and 5% criteria are also superseded for new release assessments.
Earlier measured results and their original verdicts remain historical. Compute
the added time as candidate p99 minus baseline p99 and report paired differences
as a separate diagnostic.

These are acceptance targets, not measured results or unlimited capacity claims.
Measure overload separately. Publish the qualified instance/follower/order limits
and refuse additional registrations above the measured envelope until expanded
qualification demonstrates acceptable behavior.

## 10. Implementation stages and acceptance evidence

| Stage | Deliverable | Required evidence |
| --- | --- | --- |
| M0 | Installed SDK/host capability and attribution probe | Actual source attribution, manual edit/cancel/close traces, native exit IDs, replacement chains, pump/thread behavior, broker capabilities and VM baseline |
| M1 | Versioned identities, desired order sets and reducer | Duplicate/out-of-order events produce one state transition, identical resubmissions produce one order, instance identity survives reload and detects chart duplication |
| M2 | Coordinator, SDK event adapter and atomic profile dispatch | One active pump owner, safe ownership transfer, no wrong-account/symbol submission, bounded collection reload recovery |
| M3 | General create/modify/cancel and OCO execution | Market/limit/stop/qualified stop-limit, TIF/expiry, partial acknowledgement, unsupported-field replacement and fill/cancel races |
| M4 | All five signal adapters and manual-action exclusions | Strategy lifecycle traces match leader orders, native exits correlate, manual edits/cancel/Close Position produce no follower action or indirect correction |
| M5 | Per-strategy overlapping fill ledger and corrections | Same-side/opposing trades, account net reconciliation, independent exits/OCO, policy-controlled catch-up and early follower fills/exits |
| M6 | Journal, recovery and failure isolation | Crash at each command boundary, no blind retry, missed-trade choice persists, affected account pauses while healthy accounts continue |
| M7 | Existing picker extension and operational status | Per-route correction settings, separate order/exposure status, recover/join/skip controls and correlated audit export in the actual host |
| M8 | Paper qualification, performance and deployment package | Broker-specific scenario results, November 30 regression, load/soak measurements, source/DLL hashes, installation and recovery instructions |

M0 precedes dependence on a specific attribution mechanism. If a native order or
manual-action distinction cannot be established, extend the strategy adapter or
execution gateway and qualify the revised path before claiming coverage. Any
primary-execution change needs fresh host parity evidence for timing, quantities,
order linkage and strategy state. Unsupported cases remain explicitly reported.

M5 depends on M3/M4, and M6 is required before deployed order transmission.
Production deployment occurs only after the complete applicable M0-M8 journey.
Earlier milestones can use captured event playback and isolated paper fixtures.

Planned code ownership follows the existing layout. Keep the public function and
picker in `multicharts/AQMultiAccountRouting.cs`, with coordinator/reducer/journal
components compiled into the same shared function assembly where required by
PowerLanguage Editor. M0 determines whether supporting source files are supported
by the actual installation or shared code must live in that function source.
Integrate the five existing `multicharts/signals/...` files and extend the
`tests/multicharts_account_routing` harness. Update `multicharts/README.md` with
implemented versus planned capabilities after each applicable milestone.

## 11. Required scenario matrix

| Scenario | Expected observation |
| --- | --- |
| Market entry without SL/TP | Follower entry mirrors and fills reconcile, zero invented exit orders |
| Limit/stop/stop-limit entries | Correct type, prices, quantity, TIF and parent relationships |
| Strategy price/quantity change | One qualified modification or resolved replacement, correct remaining quantity |
| Manually edit/cancel leader order | No corresponding follower edit/cancel or corrective market order |
| Manual leader Close Position | Follower trade and mapped orders are retained, intervention status is visible |
| Strategy SL/TP appears later | Appears only at the authored revision, no earlier bracket |
| Strategy cancels an optional SL/TP | Correct mapped withdrawal without imposing a replacement |
| Leader TP/SL partial/full fill | Attributed exposure target changes, correction follows the captured policy |
| Partial entry, cancel and late fill | Every execution is allocated once, replacement/correction size accounts for it |
| Follower fills or exits first | Divergence is visible, no duplicate entry or unbound exit, re-entry follows policy |
| A long 4, B short 2, then A exits | Net progresses +4 to +2 to -2, B's orders remain associated with B |
| Both sides of an OCO fill | Account/trade discrepancy is detected and corrected only under attributable policy |
| Duplicate/reordered events | No duplicate placement, correction or cumulative fill allocation |
| Disconnect with Saved/deleted order | Exchange outcome remains unresolved until reconciled |
| Crash after broker acceptance | Existing order recovered or explicit uncertainty, no blind resubmission |
| Reconnect with missed entry | Join/Skip/Continue paused requires explicit choice and survives restart |
| Rejection or journal/queue fault | Affected scope isolates, existing known state remains observable |
| Native exit replaced by named exit | No doubled effective close quantity or lost trade linkage |
| Session close or reversal | Authored transitions and actual late outcomes reconcile without stale entry revival |

For the November 30 VWAP regression, replay the supplied entry fills and leader
TP fill with missing follower exits. With exit correction enabled and within its
limits, the follower must close exactly its attributed four-contract remainder
after conflicting commands resolve. With correction disabled or outside limits,
it must show the four-contract discrepancy and reason. A manual leader close
must never trigger that automatic exit path. A leader TP that never existed must
never be created by the router.

## 12. Completion and rollout

Start with the focused capture checks and the saved Paper Trader replays. They
can run as soon as the candidate compiles, including outside a trading window.
For a fresh paper test of router mechanics, use the dedicated controlled source
on a one-minute chart to issue one authored action at a time. Verify the
physical leader and follower orders and strategy ledgers before advancing to the
next action. Start the case as soon as the market and verified paper workspace
are available. Record the exact source and distinguish controlled commands from
entries and exits generated by the installed strategy.

For a strategy-specific case, a separately pinned paper workspace can use
earlier test-only trading hours while retaining the same strategy, sizing and
exit criteria. Fresh physical fills still require the corresponding setup and
market movement. The full callback timing and retention gates retain their
declared sample counts and durations.

Use focused router and actual signal tests for each implementation stage. Retain
applicable existing regression cases, updating obsolete exclusive-account cases
to assert overlapping behavior. Add meaningful race/recovery and resource cases.
Compile against the installed SDK and the supported C# language version. Run the
paper matrix through the existing chart/picker/Auto Trading workflow and save
actual Output, order/fill exports, journal excerpts and measured resource results.

The rollout package lists qualified broker profiles, order features, overlapping
position semantics and workload limits. It includes exact reproduction steps and
expected results. Use a versioned routing configuration so an existing workspace
selection does not silently enable new correction policies. Initial correction
settings remain disabled until explicitly configured. Persist selected values
and recovery choices with their implementation version.

Cutover requires reconciled existing orders and explicit ownership transfer.
Prevent the old router and coordinator from transmitting to the same destinations
at once. Rolling back with active orders first suspends new entries and reconciles
or explicitly transfers the recorded live orders. A code rollback alone cannot
discard active execution ownership.

Completion means all five adapters, agreed manual-action exclusions, overlapping
trade behavior, optional SL/TP, correction controls, durable recovery, failure
isolation and measured performance have applicable saved evidence. Documentation
and SDK compilation are separate from installed-host and broker qualification.

## 13. December 4 reassessment of remaining qualification

Section 14 supersedes this section's latency and retention criteria and refines
the evidence-reuse and execution tasks. This section retains the earlier review.

This reassessment replaces the scheduling approach in the earlier reservations.
Qualification is paused at the user's request. These tasks describe the work to
perform on resumption. Historical captures and their original verdicts remain
unchanged. A scheduled case is still pending evidence.

Use one selected release candidate and one checklist. Retire superseded waiting
candidate runs from the active schedule. Associate every result with the tested
source, DLL, installed SDK and profile identities. Compare source changes before
reusing evidence from an earlier build, replay relevant captures through the
candidate, and repeat installed cases affected by changed behavior. A successful
replay establishes the replayed behavior; retain the installed capture's original
runtime identity.

### Work packets and completion observations

| Packet | Concrete task | Completion observations |
| --- | --- | --- |
| 1. Candidate and evidence audit | Select the runtime to qualify. Map each scenario in section 11 to an existing receipt or a remaining case. Check all five study bindings and the source lineage of the 842 reducer checks, 297 SDK checks and 15 crash boundaries recorded in the fast pass. Reuse applicable installed manual-intervention, optional-exit, missed-entry and five-signal captures. | A single candidate manifest and scenario checklist identify proven behavior, outstanding installed behavior and unsupported profile features. Changed components have targeted checks and necessary installed retests. |
| 2. Scripted entry and exit lifecycle | Extend `AQMirrorQualificationRoutingSource` with named stop/limit exits using the same `MirrorStop`, `MirrorLimit`, `MirrorSend` and decision-frame APIs as VWAP. Exercise both directions, a market entry, delayed exits, amendments and withdrawal, target settlement and stop settlement. Retain the existing native-exit mode for the native bracket path. | Record accepted leader/follower order terms and the causal sequence. Both follower exits must be working before the tested exit fills. Correct attributed exposure settles, unused exits cancel, and subsequent observations cause no duplicate close. Optional absent or withdrawn exits follow authored intent. |
| 3. Divergence and overlapping strategies | Script the held-exit correction case with one follower enabled and another disabled. Cover eligible correction, expired delay and excessive price deviation. Run two sources on one follower with unequal opposing quantities, independent exits and a combined reversal. | Corrections honor quantity, delay and price limits. Disabled or ineligible correction leaves a visible discrepancy. For A long four and B short two, account net progresses +4, +2, -2 as A enters, B enters and A exits. B retains its orders. Reversal reconciles the entire attributed transition without leaving the previous position or reviving stale entries. |
| 4. Installed recovery and controls | Disconnect/reconnect with resting orders and exposure, stop the source while another registered chart services the router, and observe a subsequent native child/fill. Exercise the installed duplicate-identity recovery controls. Recheck missed-entry decisions and manual exclusions if these paths change. | Rebuilt working orders retain proven ownership or stay visibly unresolved pending explicit review. Recovery cannot blindly duplicate them. Existing exposure and orders continue to reconcile while the affected follower is isolated. A healthy follower continues. Late fills allocate once, pump ownership transfers, and the operator controls resolve the intended identity only. |
| 5. Execution races and profile capabilities | Review existing deterministic Windows SDK fixtures for partial fills during amendment/cancel, late/reordered/duplicate fills, follower-first execution and both OCO legs filling. Fill any uncovered ordering using injected acknowledgements at the actual adapter boundary. Attempt controlled installed cases where the paper provider supports them. Verify the intended deployment profile's contract mapping, TIF capabilities and modification/replacement behavior in its supported test environment. | Every execution is allocated once and remaining quantities reflect actual fills. Uncertainty isolates the affected follower without a blind resubmission. Fixture results and physical provider results retain their distinct scope. Unsupported actions are rejected visibly before transmission. A claim of GTD support requires accepted working expiry and natural expiry on a capable provider. Unavailable required provider evidence remains open. |
| 6. Performance and retention | Measure one final candidate with the existing idle, sustained, burst and journal/GC workloads. Collect one matched 101-bar installed primary-chart comparison at representative process priority and workload. Use the staged chart-role crossover if the comparison fails or remains confounded. Run the matching settlement executable continuously for eight hours. | Apply section 9's declared targets, including <=5% primary p99 increase, <2 ms reducer p99, <100 ms eligible dispatch p99, memory/CPU limits and bounded retained state. Diagnose and fix a missed target, then repeat the affected measurement. The partial 257-sample soak is diagnostic evidence. A complete qualifying soak requires its own terminal capture and executable identity. |
| 7. Release and recovery package | Assemble the existing source/deployment/recovery archive for the selected candidate and reproduce its checks from clean extraction. Record supported profiles, order features, overlap semantics, workload limits, correction settings and unresolved limitations. Verify cutover/rollback with dedicated paper orders and the documented operator controls. | Inspectable hashes, order/fill exports, journals and test verdicts match the release package. Existing selections cannot silently opt into corrections. Cutover has explicit order ownership and one transmitter per destination. The applicable scenario checklist is closed for the declared release scope. |

### Changes to the testing process

The router lifecycle case uses scripted strategy orders in the installed host.
A naturally occurring VWAP setup is unnecessary for that case. Keep the existing
actual-strategy captures for adapter integration; add an actual-strategy retest
when changes affect its order timing, quantities, linkage or strategy state.
The scripted source must retain production routing behavior, apart from its
dedicated paper-account restriction and external test commands. Demonstrate that
equivalence before counting its captures toward the lifecycle requirement.
Its current command parser admits at most two contracts per command. The
four-contract overlap and incident cases need an explicitly bounded paper-only
extension with checks for account scope, quantity admission and command replay.

Rare execution races need deterministic control over acknowledgement order.
Repeatedly waiting for chance market events is inefficient. Existing reducer
and SDK fixtures provide that control; expand only for a concrete uncovered
ordering. Preserve any remaining host/provider integration gap explicitly.
Scripted paper entries still depend on the paper simulator's price feed for
fresh fills. If an installed fill cannot be elicited, record the case as pending
or unsupported rather than treating a synthetic acknowledgement as a physical
fill. The original all-supported-order-types objective remains in force.

Use a single sequential controller for cases sharing paper accounts. Advance
after verified order/position/ledger outcomes and a flat handoff. Bound each
attempt with a cleanup boundary and record an inconclusive attempt if the
required fill never occurs. Start the next ready case immediately. Expired
calendar reservations need fresh preflight and rescheduling on resumption.

Run the isolated soak alongside functional work only with sufficient resource
isolation. Keep competing qualification load out of the installed chart timing
measurement, or explicitly measure and justify the contention. The fixed
durations remain eight continuous hours and 101 one-minute chart decisions.
They set lower bounds on individual tests. They do not establish a completion
date for fixes, provider qualification or market-dependent physical fills.

The user's current pause remains in effect. This reassessment does not activate
paper trading, restart qualification tasks or authorize real-broker orders.

## 14. User-approved latency and retention revision

The current primary-callback criterion allows candidate p99 minus matched
baseline p99 <=1,000 ms. This replaces the previously approved <=10 ms total and
<=2 ms increase limits. The soak interval is two hours. The 101 matched
one-minute decisions, <2 ms reducer p99 and <100 ms sustained eligible
event-to-dispatch p99 remain applicable. The shorter retention interval provides
less observation time for slow growth. It does not change order correctness,
recovery or isolation requirements. The user subsequently resumed qualification
on December 4 against these revised criteria.

### Specific remaining work

| Task | Required implementation or test | Completion evidence |
| --- | --- | --- |
| A. Candidate and policy assessment | Select one release candidate and map all existing receipts to its source/component identities. Add an explicitly versioned assessment for the 1,000 ms callback increase limit while preserving the existing historical `within_5pct` output and old verdicts. Make the two-hour duration explicit in the run/verification arguments. Support assessment of an authenticated captured interval if reusing the interrupted soak. | Candidate manifest, requirement-to-evidence checklist, and focused checks at and above the callback boundary, insufficient duration, altered sample streams and incompatible builds. Existing checks are reused where they already cover a boundary. |
| B. Scripted lifecycle and corrections | Extend the paper study with named stop/limit exits through the VWAP order APIs, and bounded four-contract commands for the incident/overlap cases. Execute market entry, delayed named bracket, confirmed-working target and stop cases, relevant amendments/withdrawals, native bracket and reversal. Exercise correction enabled, disabled, outside price limits and after the permitted delay. | Independent paper order/fill exports and router ledger agree. Both exits work before the tested fill, unused exits cancel, attributed residual quantity closes only under its captured policy, and repeated callbacks produce no extra order. Existing priced-entry and manual-exclusion captures are reused when their implementation remains applicable. |
| C. Shared exposure and recovery | Execute unequal opposing sources on one follower, each source's exit, working-order reconnect and explicit recovery, source/pump transfer with subsequent fills, healthy-follower continuity and duplicate-identity recovery through the installed controls. | Correct per-strategy and account quantities, no duplicated order or fill, preserved peer orders, continued reconciliation during isolation, and recovery decisions applied only to their intended route/identity. Combine cases where a shared capture proves each required observation. |
| D. Race and provider coverage | Audit existing partial-fill, amendment/cancel, late/duplicate/reordered, follower-first and OCO-race fixtures. Add only uncovered sequences. Exercise the actual deployment profile's order capabilities and SDK behavior in its supported test environment. | Deterministic fixtures establish execution accounting. Physical captures establish host/provider integration. Remaining provider gaps stay explicit. GTD requires a capable provider for accepted working expiry/natural expiry; unsupported profile features visibly reject before dispatch. |
| E. Installed timing and retention | Run one 101-bar matched comparison for the release candidate using the 1,000 ms increase limit and a controlled chart/account comparison. Diagnose via crossover if needed. Reuse verified idle/sustained/burst results where executable/component lineage applies; otherwise repeat affected workloads. Assess existing retention evidence first, then run a new two-hour soak only if needed. | The callback increase limit passes; sustained processing/dispatch, CPU and memory targets pass. Retention evidence covers at least two continuous hours with stable active membership, progressing archival/journal state and bounded memory. Report burst dispatch delay and drain behavior separately, with measured capacity limits. |
| F. Final package and cutover | Reuse and update the existing deployment/recovery package for the selected candidate, current policy and completed evidence. Reproduce the package checks and verify the remaining paper cutover/rollback path. | Hashes, qualified profiles/features, workload limits, correction settings and unresolved limitations match the package. Existing working orders have explicit ownership and one transmitter per destination. Every applicable scenario is resolved. |

### Reuse the saved retention interval where applicable

The authenticated paused sample stream covers 256.008 minutes. At elapsed
7,200.498 seconds it retained 990 active tickets, had settled 1,210 synthetic
ledgers, used 30,171,136 private bytes and reported cumulative CPU of 0.179% of
one core. The full saved interval had only 12 KiB difference between the first
and last quarter's private-memory medians. This is usable measured input for
the shorter policy, subject to candidate compatibility and interval verification.

The captured executable hash is
`eae3449b5d0432689e1ae7601457dbb31fe17603c91938a8bdd6c890ce01d03d`.
The fast-pass executable hash is
`dac27fcaffe5f51615a6935f4de8eb8b5f55036cacbcccd96d1ba53f2b4c69f5`.
They differ. Compare the relevant engine, journal, retirement code and workload
before accepting the interval for the selected candidate. Reuse can be justified
by verified component equivalence; a different full fixture hash alone does not
prove different retention behavior. Changed retention behavior needs fresh
measurement.

The existing full-run verifier requires a successful terminal sample and a
matching declared duration. Preserve its historical meaning. A new interval
assessment must authenticate the captured bytes and run identity, verify sample
continuity and both elapsed/UTC duration, and explicitly record that the original
eight-hour run was interrupted. Do not edit its `complete` flags or fabricate a
successful two-hour process exit. This task may remove the need for another soak.

### Reassess earlier callback results without rewriting history

| Archived comparison | Baseline p99 ms | Candidate p99 ms | Increase ms | New limits |
| --- | --- | --- | --- | --- |
| 1 | 4.1414 | 4.8809 | 0.7395 | Pass |
| 2 | 4.2122 | 7.2331 | 3.0209 | Pass |
| 3 | 1.4217 | 3.7317 | 2.3100 | Pass |

All three satisfy the revised 1,000 ms increase criterion. Comparisons 2 and 3
failed the earlier 2 ms increase criterion; all three failed the original 5%
criterion. Preserve those original verdicts in their evidence packages.

These comparisons use earlier runtimes and fixed chart/account assignments.
They do not establish a pass for the selected release candidate or isolate the
routing contribution. The new matched measurement and any necessary crossover
remain required. A one-minute chart does not establish one-minute tolerance for
late order submission; retain actual dispatch and order-sequence measurements.

### Execution order and elapsed time

Audit candidate/evidence identity first and extend the controlled test source.
Run the installed cases through one controller, advancing after observed
outcomes and reconciled handoffs. Reuse applicable deterministic and installed
evidence instead of repeating complete suites or earlier candidate schedules.
Collect a fresh 101-bar timing interval as soon as the selected candidate is
ready. Run a new soak only when the interval audit cannot close retention.
Isolate resource-heavy qualification from the chart timing measurement.

The chart interval spans approximately 100 minutes plus setup and collection.
A needed new soak adds two hours of observation and may overlap functional work
if adequately isolated. These durations do not include implementation, recovery,
provider access, an inconclusive physical fill, or a failed timing retest.
The previous December 9 calendar queue does not determine this plan's finish.

[Saved soak receipt](../build/vps-qualification/paper-fast-verification-20261204/verified-paused-soak-partial.json) · [Archived chart comparisons](../build/vps-qualification/paper-callback-role-crossover-20261204/verified-archived-tail-pairs.json) · [Fast Windows checks](../build/vps-qualification/paper-expiry-provider-options-20261204/cancellation-cause-check/verified-fast-windows-checks.json)


## 15. Installed persistence finding and completed binding contract

The stopped duplicate-ID action worked, but its first native reopen discarded
runtime PersistData and generated another identity. That failed case is retained.
The release requires the existing MultiAccountInstanceId input before production
registration; missing, invalid, zero or mismatched values reject before SDK access.
Copy the displayed strategy ID into the stopped chart's input, then save. A new
independent copied chart needs its own pin; an existing strategy retains its ID.

Picker selections use the existing journal under that stable ID, including first
save and explicit empty selection. MultiAccountFollowers seeds a first selection;
subsequent picker choices restore from the journal. PersistData is a runtime
cache, not the durable workspace guarantee. No new store, background service,
per-bar polling or protection obligation is added. Actual installed native-input,
picker and close/reopen checks passed with unchanged paper history and no broker
commands. The final stopped-state Save/Verify/Restore also passed.

The revised A–F checklist and M0–M8 delivery are closed for the recorded Paper
Trader scope. Source/component reuse preserves the measured callback, sustained
load and two-hour retention identities. Startup and stopped configuration are
qualified separately. See the current implementation status for exact results,
source/DLL identities, clean replay archives and provider/workload limits.
