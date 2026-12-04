# MultiCharts strategy order mirroring implementation plan

Original plan prepared on December 1, 2026 after the user's policy decisions.
Implementation is in progress. The current delivery and qualification boundaries
are recorded in [implementation status](multicharts_order_mirroring_status.md).
The plan below defines the acceptance requirements; it is not completion evidence.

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
  no growth with settled-trade count during an eight-hour soak after warm-up.
- Idle coordinator CPU below 1% of one logical core. Sustained CPU below 10% of
  one core at representative load, with bounded GC pauses.
- Reducer callback p99 below 2 ms. Eligible event-to-dispatch p99 below 100 ms
  under sustained load, including durability and event-pump delay. Report broker
  blocking/acknowledgement separately. Configured grace periods are also separate.
- No more than 5% deterioration in measured p99 primary chart callback latency
  against the matched baseline. Report CPU contention and measurement resolution.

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
