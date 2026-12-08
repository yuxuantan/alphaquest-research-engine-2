# MultiCharts strategy-scoped mirroring deployment and recovery

This guide covers the redesigned router shared by the five C# signals. The
current qualification verdict and selected build are recorded in
[implementation status](multicharts_order_mirroring_status.md). A build whose
production qualification gate is disabled cannot transmit through the new mode.
The dedicated `AQQual_*` studies and their paper-only transmitter are separate
qualification artifacts; install the production `OFB_*` studies for normal use.

See the [architecture diagram](multicharts_order_mirroring_plan.md#architecture-diagram)
for the capture, sizing, durable submission and reconciliation flow.

## What follows the strategy

The router captures the selected strategy's authored market, limit, stop and
stop-limit instructions, their quantity/price revisions and withdrawals. Native
exits are attributed to the strategy episode before being copied. A strategy
can omit either or both protective exits. The router does not invent protection.

Manual leader trades, edits, cancellations and Close Position are excluded.
A manual change to an owned leader order can leave the follower's original
order working and require review. Leader account net exposure is therefore not
the target for synchronization. Each strategy has its own execution ledger;
the shared follower's physical position is the sum of its attributed ledgers.
Opposing strategies can consequently offset physically while remaining open
in their individual ledgers. A combined reversal can use separate follower close
and opening legs: the installed case mapped one leader sell of three contracts
into a follower close of one and short entry of two, with two-contract exits.
Mirroring preserves attributed instructions and exposure; physical ticket counts
can differ for those logical legs.

An instruction copy does not guarantee identical fills or prices. Each account
receives its own physical order and broker acknowledgement. The router checks
executions, accepted terms, replacements and remaining quantities continuously.
Uncertain ownership or a discrepancy isolates the affected follower. Retained
orders and exposure continue to reconcile, and healthy followers continue.

## Limits: leader dependence and account policies

These are limitations of the current design, recorded on December 5, 2026.
The completed qualification covers strategy order mirroring, not independent
strategy execution or portfolio risk management for each account.

**Followers depend on the leader's decisions and accepted orders.** Each strategy
runs once on its primary chart and reads that chart's managed strategy state.
The router copies the resulting authored instructions after verifying the
leader order; it does not rerun the strategy with each follower's position,
fills, profit/loss, daily loss limit (DLL) or entry allowance. If primary-side
strategy logic suppresses an entry because its position or limit blocks it,
there is no entry for followers to copy. If a primary broker/account restriction
rejects an order, that rejected order does not authorize a follower copy either.
For example, a leader blocked by its DLL prevents a fresh mirrored entry even
when a follower still has loss allowance. This example is conditional on a
strategy or broker actually enforcing that DLL; the router does not itself
implement a provider DLL. Follower differences are reconciled against the
leader's strategy ledger, not used to generate independent opportunities.

**The redesigned mode has shared visibility, but no account policy controller.**
It retains separate trade/order ledgers for participating strategies in the
same process and shared runtime, aggregates attributed exposure by follower
account and contract, and compares that total with broker positions. It can
therefore see peer strategies' attributed trades; the limitation is not a
complete lack of visibility. That reconciliation detects discrepancies rather
than deciding whether a new trade is allowed under account-wide business rules.
There is no configurable one-open-trade-per-account rule across strategies and
symbols, account-wide entry priority, shared risk budget or follower-specific
DLL controller. Overlapping trades are intentionally supported. Opposing open
strategy trades can net to a flat broker position, so net position alone cannot
implement a one-trade rule. Pending entries also need to count or reserve a slot
to prevent simultaneous admissions.

This visibility covers participating strategies and retained router state, not
a complete attributed portfolio across separate runtimes/processes, unrelated
strategies or manual trading. Outside activity can cause isolation/review; it is
not incorporated automatically into an account allocation policy.

The **legacy routing mode** described in the README does have exclusive follower
ownership across strategies and symbols until orders and exposure clear. That
is a separate mode with competing entries discarded, not a configurable policy
of the redesigned overlapping-trade router. It also retains leader dependence.

Independent follower eligibility would require strategy opportunities produced
before primary-account gating, followed by separate account execution state and
decisions. Account-wide restrictions would require a shared admission controller
with explicit priorities and reservations for open trades and pending entries,
including recovery of those reservations. Skipping a leader entry on just one
account also requires an explicit lifecycle policy for its later amendments and
exits. These are future design changes, not implemented features or guarantees
of the current release.

Implementation references: the VWAP signal's `CalcBar()` reads
`StrategyInfo.MarketPosition` before `MirrorSend()`; `MirrorEngine.Tick()` in
`AQOrderMirrorCore.cs` requires verified leader acceptance and excludes rejected
or unknown leader orders; `AccountExposures()` and `ReconcileAccount()` aggregate
and check follower ledgers; `ReconcilePositions()` in
`AQOrderMirrorHost.cs` compares those totals with broker positions. Legacy
ownership is implemented by `SharedFollower` in `AQMultiAccountRouting.cs`.

## Follower quantities (December 5 source update)

The updated source adds **Copy leader**, **Fixed initial quantity** and
**Multiplier** to the existing Mirroring settings dialog, independently for
each strategy–follower route. Existing trades keep their captured policy;
corrections and status compare actual exposure with the sized follower target.
See [quantity settings, rounding and state compatibility](multicharts_follower_quantities.md).
The sealed December 4 release does not contain this update; its installed paper
qualification does not cover the new sizing behavior.

## Install one runtime for all participating signals

1. Stop Auto Trading on every participating chart and stop the router monitor.
   Reconcile existing orders and positions. The simplest cutover starts with
   the selected accounts flat and no working orders. Preserve the old workspace,
   runtime and complete state directory before changing references.
2. Use the reviewed production `AQOrderMirrorRuntime_<hash>.dll` and matching
   thin `AQMultiAccountRouting.cs` wrapper. Keep the versioned DLL in a stable
   directory. In PowerLanguage .NET Editor create/update the C# Function named
   **AQMultiAccountRouting**, paste that wrapper and add the single shared DLL
   to its assembly references, together with the framework references
   `System.Runtime.Serialization.dll` and `System.IO.Compression.dll`. Compile
   only the intended tabs; Recompile All can stop unrelated trading studies.
3. Update and compile the five reviewed `OFB_*` Signal sources. All participating
   studies must reference the same Function/runtime. Do not paste a complete
   copy of the runtime into each signal; that creates independent coordinators.
   The declared coordinator limit is ten registered strategy instances and ten
   followers per instance. Use one strategy signal per chart for the qualified
   native-exit/reversal path. A chart-level aggregate price cannot establish an
   individual signal's reversal basis; ambiguous native ownership stays isolated.
4. Save a nonzero 32-character strategy ID in the existing
   `MultiAccountInstanceId` input before enabling the redesigned transmitter.
   **Copy strategy ID** in Mirroring settings supplies it. A resuming strategy
   must keep its own ID. On a stopped duplicate, use **Assign new identity to
   this chart copy**, then copy that ID into the copy's `MultiAccountInstanceId`
   input and save the workspace. If the copy already has the original's pinned
   input, clear that copied input while stopped and reopen the copy first; then
   copy its distinct ID into the input. Apply this only to a new independent
   copy with no unresolved owned orders. The installed host discarded runtime
   `PersistData` on reopening; saving a workspace alone did not retain an
   unpinned ID. Missing or mismatched saved IDs now reject before SDK source
   registration. Do not edit a running identity or bypass unresolved orders.
5. With Auto Trading off, set the primary under **Strategy Properties → Auto
   Trading → Select Broker Plug-in → Default Order Settings → Account**.
   Reopen those properties to verify it. Chart Trader's account selector is
   separate and can show a different account.

The reproducible source build command is:

```sh
python3 scripts/check_multicharts_mirroring.py --sdk-root <verified-sdk-export> --output <new-build-directory>
```

The build checks C# 5 compatibility, emits the shared runtime, Function and all
five compiled Signal assemblies, and freezes source/artifact/SDK hashes in
`results.json`. Qualification copies live under `routing-qualification/`.
Changing source after building invalidates that build's reviewed identity.

## Select and activate followers

1. Set `MultiAccountMirrorPreview=true` for observation while reviewing setup.
   Open **Follower Accounts** on the chart, or hold **Ctrl** and left-click the
   plot area if
   the host toolbar cannot be created. The title and Primary line identify the
   strategy and primary account. Select up to ten available follower rows per
   strategy instance, then save. Account membership changes
   require Auto Trading off.
2. Open **Mirroring settings** and refresh. Check the dated contract, primary,
   selected followers, route state, working-order mapping and strategy exposure.
   The same follower may be selected by multiple strategies using the same
   shared runtime. Reserve its orders for this router; manual follower trading
   creates an attribution discrepancy requiring explicit review.
3. Once the installed build is qualified and the routes are reconciled, set
   `MultiAccountOrderMirroring=true` and `MultiAccountMirrorPreview=false`.
   Enable Auto Trading on the intended strategy. The new input defaults false;
   an old chart does not automatically opt into the redesigned transmitter.
   Preview true takes precedence even if the new input is true.
4. Refresh after activation and verify the actual recorded primary and contract.
   An unavailable account, incomplete broker baseline, unsupported contract/TIF
   or unresolved prior submission must remain visible and isolated. Do not
   remove the journal to make activation succeed.

`MultiAccountFollowers` remains a text-compatible input for saved chart settings;
the picker supplies the same qualified `Profile|Account` identities. This input
seeds a first configuration. Later picker choices are saved in the existing
journal under the pinned strategy ID and restored at startup, including an
explicit empty selection. Change an existing selection through the stopped
picker. Preserve the journal together with the workspace. Simulated
accounts can be selected when their connected profile exposes the required SDK
capabilities. The primary cannot also be its own follower.

## Corrections and missed entries

Automatic market entry and exit corrections default off. Review the follower's
saved settings before enabling either: permitted delay, maximum correction age,
maximum adverse price deviation, maximum quote age and acknowledgement timeout.
They are independently configurable per follower route. Eligibility is checked
again at dispatch and before cancelling a conflicting working order. A stale
quote, expired window or excessive deviation does not authorize a market order.

A missed entry requires an explicit **Join selected trade** or **Skip selected
trade** decision. Join is bounded by the displayed policy and expires; an old
approval does not authorize an unlimited later entry. A subsequent attributable
fill on the preserved order can resolve the discrepancy without an extra order.
Optional SL/TP remains a strategy decision regardless of correction policy.

## Recovery and stopping

Stopping a source is not equivalent to closing its followers. Review the host's
working-order warning and retain/cancel the intended leader orders explicitly.
Keep another participating chart or the router monitor running when retained
orders need continued observation. A tested observer transfer retained the
original limits, copied a second strategy's independent entry/exit and recorded
a later cancellation while the original source study was disabled.

After a disconnect, compare recorded physical identities, accepted terms and
cumulative fills with the returned broker inventory. Some profiles rebuild
orders with new fingerprints even when numeric IDs are unchanged. Such orders
stay isolated; reconnect alone does not authorize replacements or a blind
resubmission. Terminal unfilled entries have **Reconcile cancelled entries**.
An external filled follower close has **Attribute filled follower close**.
These actions record reviewed evidence and send no orders. **Resume selected
follower** remains a separate decision after reconciliation.

Export a route audit from Mirroring settings and preserve the independent
MultiCharts Order and Position Tracker export. The journal command IDs and
physical fingerprints distinguish an uncertain submission from a new request.
Do not retry an uncertain Place manually without establishing the broker outcome.

## Save state and roll back

Stop all participating sources and the monitor before saving. Production state
is under `%LOCALAPPDATA%\AlphaQuest\Mirroring`; the dedicated paper build uses
`MirrorRoutingQualification`. Preserve `orders.journal`, its previous checkpoint
when present, and the adjacent `orders.journal.history` tree as one set.

```powershell
$copy = '.\scripts\copy_multicharts_router_state.ps1'
$state = Join-Path $env:LOCALAPPDATA 'AlphaQuest\Mirroring'
$saved = & $copy Save $state 'C:\AQBackup\router-01' | ConvertFrom-Json
& $copy Verify -Source $saved.directory -ExpectedManifestSha256 $saved.manifest_sha256
& $copy Restore $saved.directory 'C:\AQBackup\restored-01' $saved.manifest_sha256
```

Save/Restore require a new destination. The tool verifies complete membership
and checksums. Keep the printed manifest hash with the exact DLL and workspace.
Restore into a separate directory for review first. The current journal schema
includes version 19 cancellation reviews; an older reader may require its own
pre-upgrade backup. Never replace current state with an old backup while broker
orders or positions have progressed. Reconcile that difference explicitly.

For a code rollback, stop all participants, select the previous shared DLL and
matching Function/signals, verify their identities and reconcile the retained
broker orders before resuming. Run only one transmitter/coordinator for a
destination. The exclusive state lease is also enforced across processes.

## Qualification scope and measured limits

The saved installed evidence uses the dedicated Paper Trader profile and MNQZ6.
All five real strategy adapters have paper round trips. Scripted cases establish
resting four-contract brackets, a partial target fill, unequal opposing ledgers,
combined reversal/native exits, observer handoff and bounded correction. SDK
fixtures control rare partial/amendment/cancel/OCO/reordered-event sequences;
their acknowledgements are synthetic and are identified separately.

The resource workload used 1,000 mapped orders and 100 source changes/s. Reducer
p99 was 1.388 ms, eligible dispatch p99 64.901 ms and CPU 6.58% of one core.
Measured incremental private commit stayed below 27,660,288 bytes. At a burst of
1,000 changes/s all mappings settled, but dispatch p99 reached 3,092.114 ms.
That burst is outside the measured sub-100-ms operating envelope. These are
standalone router measurements, not total MultiCharts application memory.

The revised retention requirement is two hours; its completed run covers
7,200.030 seconds. Reuse is by verified retirement/workload component identity,
with the original measured executable preserved. The callback allowance is a
p99 increase of at most 1,000 ms over the matched baseline across 101 decisions.
The measured callback p99 was 2.1155 ms with routing and 2.5143 ms for the
baseline. The release adds startup and stopped-configuration persistence checks;
reuse retains the measured candidate identity and the exact reviewed source
patch. It does not claim that the final full DLL ran the earlier observation.

Paper Trader's observed capability gate rejects GTD for these copied orders.
Accepted working GTD and natural expiry on a capable broker are not qualified.
The router rejects unsupported features instead of silently substituting a TIF.
The work sent no real-broker orders and does not certify Lucid/Rithmic or another
provider's live order semantics. Validate that intended profile's capabilities
and order behavior in its supported test environment before live cutover.
