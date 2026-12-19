# MultiCharts .NET signals

[Telegram fill alerts](../docs/multicharts_telegram_alerts.md) use one read-only
indicator across all accounts. A new chart needs no Telegram setup. Basic fill
alerts work with existing studies. For decision values on new signals use the
[shared recording pattern](templates/SignalDecision.cs.txt) and the signal audit
build, which checks order names and generates offline notification previews.

The [December 16 execution safeguards](../docs/multicharts_execution_safeguards.md)
are staged for paper verification. Review contract mapping, restart behavior,
the Twin cutoff and manual-close recovery before using this build.

Each C# signal lives in `multicharts/signals/<alphaquest_strategy_id>/`. The ID
also identifies its Python strategy, and each signal header points to that
source and its guide. [Shared routing function](AQMultiAccountRouting.cs)

The [deployment and recovery guide](../docs/multicharts_order_mirroring_release.md)
describes the redesigned shared router, explicit activation inputs, account
selection, correction policies and recovery. Revised implementation and dedicated
Paper Trader qualification are complete. The release requires explicit
`MultiAccountOrderMirroring=true`, `MultiAccountMirrorPreview=false` and a saved
`MultiAccountInstanceId`. Picker selections restore from the existing journal.

The five production signals default to the legacy routing described below.
Setting `MultiAccountMirrorPreview=true` on a production chart records
observations and suppresses legacy follower transmission. The separate
qualification studies can transmit on the dedicated Paper Trader profile.
Installed VWAP Pullback ADX and Twin Continuation paper charts have now
completed overlapping trades on one follower, including resting exits and
account-local OCO cancellation. The current status records the completed paper
scope and its provider/workload limits.
[Implementation status and paper evidence](../docs/multicharts_order_mirroring_status.md)

The December 4 scripted source now demonstrates the required resting-bracket
sequence on four contracts: leader and both followers have both named exits
working before their targets fill. Every account ends flat, both follower
routes remain available, and settled ledgers retire. Unequal overlapping
strategies and a native combined reversal also have saved physical evidence.
A reload exposed and fixed a separate combined-reversal archive ambiguity;
its regression and exact recorded replay pass. Callback, recovery and native
identity/picker persistence qualification passed; their component identities are
tracked in the status document.
[Four-contract target evidence](../build/vps-qualification/revised-oco-retest-20261204/verified-named-target.json) ·
[Shared follower evidence](../build/vps-qualification/revised-shared-native-20261204/verified-unequal-opposing-overlap.json)

The earlier December 3 actual VWAP fast-target trial is retained separately.
Both accounts exited at the same limit price, but its stop appeared after the
target filled. It does not establish the stricter both-exits-working case.
[Historical fast-target evidence](../build/vps-qualification/morning-shared-primary-20261203/vwap/extracted-fast-target-review.json)

Paper Trader can cancel both legs of a follower OCO when the router asks to
cancel just one. The router retains the pair while the exit that filled on the
primary can still close the remaining follower exposure. A configured market
correction can cancel the pair after passing its delay and price checks. The
router rechecks eligibility before sending the cancellations and checks the
remaining quantity before sending a market order. The order and exposure
statuses remain separate, including when the follower is still waiting for a
fill. The recorded ORB failure and its recovery are included in the review.
[ORB paper evidence and replay](../build/vps-qualification/paper-review-orb-exit-revalidation-20261203.zip)

A correction that needs to cancel a working follower order checks authorization
again immediately before sending the cancellation. If the correction expires,
the quote moves outside the configured limit or the ledger comes back into
sync, the router keeps the order working. A subsequent strategy-authored
withdrawal follows normal cancellation rules. An expired Join requires a new
operator choice while the entry is still missed. An attributable fill on the
preserved order can clear that choice when the two strategy quantities match.

In the corrected ORB paper trial, both accounts closed through their mapped
stop orders. The router sent both follower exits before the leader stop filled
and cancelled the unused follower target after the follower stop filled. All
five signals now have matched paper round trips. The later scripted four-contract case also verifies both follower exits
acknowledged working before the leader target fills.
[Corrected ORB round trip](../build/vps-qualification/paper-review-orb-matched-stop-exit-20261203.zip)

For an existing dedicated paper installation, the batch source updater checks
the eight named paper studies against two reviewed build directories. With
the dedicated workspace stopped, select the new shared DLL reference in
Study Editor. Run the script with the previous build, the replacement build,
and a backup directory outside the study folder. The default action previews
the affected files. `Apply` saves their original bytes and updates the changed
studies. `Restore` restores those bytes; select the previous Function DLL
reference when rolling back. Check the compiled module identities before
reopening the paper workspace. A Windows disposable-directory test exercised
all three actions. The dedicated VPS Study Editor then loaded five changed
source files through this updater. A readback verified all eight installed
files, and the compiled module check identified the same runtime for the five
signals and controlled paper source.
[Batch updater](../scripts/update_multicharts_paper_sources.ps1) · [Installed update receipt](../build/vps-qualification/cancelled-market-entry-recovery-20261203/batch-source-update.json) · [Installed module receipt](../build/vps-qualification/cancelled-market-entry-recovery-20261203/verified-compiled-bindings.json) · [MultiCharts external-editor and assembly-reference behavior](https://www.multicharts.com/trading-software/index.php?title=Integration_with_Microsoft_Visual_Studio)

The redesign's **Mirroring settings** also includes **Attribute filled follower
close** for explicit recovery. Select the retained trade, enter the actual
`Profile|Account|OrderID` of a fully filled external follower close, and invoke
that action. It verifies the account, dated contract, physical identity,
quantity, direction and execution reference before recording the fill in that
trade's ledger. It sends no orders, changes no leader target and does not resume
copying. Resolve remaining discrepancies, then explicitly detach or resume as
appropriate. This control is implemented in the unfinished preview; its installed
host qualification is recorded separately in the status document.

**Resume selected follower** checks the current broker working orders against
their recorded physical identities, accepted terms, OCO membership and
cumulative fills. Reconnect and Resume also verify each
working leader order for the strategy against its original identity, terms,
fills and order name. An unallocated, missing or unverified order keeps the
affected route isolated. Resolve the discrepancy and refresh the route. When a
trade shows a pending missed entry, select that trade and
choose **Join selected trade** or **Skip selected trade**. The router checks that
the decision is still pending when it receives the click. An ordinary working
order keeps its original terms if a stale dialog submits a recovery request.

If the strategy reports a capture fault, the watcher continues reconciling its
retained orders and fills. Restart the source study with its existing strategy
identity to re-establish capture. The follower stays paused through the restart.
Review its current broker state before choosing **Resume selected follower**.

A shared **Journal queue capacity reached** fault pauses copying for all
routes using that journal. Preserve the state files and capture current
orders and positions for the affected accounts. Use the backup and comparison
steps in **Save and verify router state** before reopening the journal. After
restart, reconcile each recovered working order against its broker identity
and cumulative fills. A submitted order without a verified outcome stays
isolated. Resume only after the broker state and the corresponding strategy
ledger agree.
[Windows overload and restart verification](../build/vps-qualification/reconnect-journal-overload-20261204/verified-windows-overload.json)

The source candidate also opens this choice after a withdrawn entry is
confirmed cancelled with zero fills and the follower entirely missed the
strategy trade. An exact late fill on the original mapped order can resolve
the choice by bringing the strategy and follower quantities back into sync.

In the preview, Noise's same-bar reversal assigns the closing order to its
current strategy trade and the opposite entry to the next trade. After a
connection gap, a complete broker snapshot can restore participation in an
already mirrored working entry. The router checks the order identities,
states and fills on both accounts before it applies a pending amendment to
the mapped follower order. Missing entry evidence keeps the trade pending
for operator review. Both changes have passed local checks and their installed evidence is recorded
in the current qualification status.

In a working-order reconnect on the dedicated Paper Trader profile, the
three orders returned with the same local and broker IDs, new generation
times, and a manual label without a strategy tag on the restored leader order.
The router kept both followers isolated and submitted no replacement orders.
The original journal and the confirmed paper cancellations preserve what was
known before and after the interruption.
[Working-order reconnect evidence](../build/vps-qualification/working-order-profile-cycle-20261203/verified-working-profile-working-reconnect-verified-0.json) · [Independent settlement](../build/vps-qualification/working-order-profile-cycle-20261203/verified-restored-limits-settled.json)

Use **Reconcile cancelled entries** after both accounts are flat on the dated
contract and the mapped entry orders are confirmed cancelled with zero fills.
Stop Auto Trading on the source chart, keep an SDK observer running, and refresh
**Mirroring settings**. Select the isolated follower and trade, then review and
confirm the listed leader and follower order IDs. The router verifies the current
broker rows and records the cancellation evidence alongside the original
mappings. It sends no orders and leaves the route paused. Use **Resume selected
follower** as a separate decision after reviewing current orders and exposure.
The control covers terminal unfilled entry orders. A rebuilt order that is still
working requires separate ownership review. The captured reconnect and both
cancellations passed replay against a copy of the VPS journal.
[Recorded cancellation replay](../build/vps-qualification/paper-activation-and-terminal-recovery-20261203/recorded-terminal-recovery-verified/verified-result.json)

The archive preserves a reviewed cancellation identity after the trade leaves
the active ledger. An exact repeat can stay archived. Changed broker evidence
brings the affected trade back into review and blocks Resume. The reviewed
identity can establish a cancellation without authorizing copies or allocating
an execution.
[Recorded archive lookup](../build/vps-qualification/reviewed-cancellation-retention-20261203/recorded-terminal-and-archive-recovery/verified-result.json)

The cancellation review writes journal version 19. Keep the complete stopped
state backup taken before upgrading if you may roll back to a build that reads
through version 18. Restore that backup into a separate directory first and
verify the broker's current orders and positions before reattaching charts.

In the source candidate, **Refresh** shows the latest attributed leader fill
price and the correction reference time for a missed entry. The
trade row includes the follower bid, ask, observation time and quote age at
refresh. An unavailable or stale price displays the permitted quote age.
You can review these prices while automatic corrections are off. **Join
selected trade** authorizes the router to check the price again before sending.

In the source candidate, an approved Join can expire before a market order
is submitted. The trade returns to **Missed trade needs a choice**. Refresh
the dialog to see the current trade, then choose Join or Skip. A new Join
starts its own delay and maximum-age window and still uses the attributed
leader execution price for the deviation check. A correction already working
at the broker continues to count toward the follower's outstanding quantity.
If the leader closes or changes quantity during a working correction, the
router withdraws a remainder that exceeds or differs from the new quantity.
It accounts for fills received during cancellation before submitting another
order for that trade. A follower fill that leaves the discrepancy in the same
direction preserves the original automatic correction deadline. A fresh leader
execution can supply a new price and time reference. A follower fill that
creates or reverses a discrepancy starts a new grace window.

The candidate checks the executable bid or ask on the follower's broker
profile and dated contract. Two accounts on the same profile can use the
same quote subscription. Each additional profile needs its own price. Up to
ten subscriptions can run together, with priority given to unequal positions.
When a price is unavailable, the settings dialog shows the correction waiting.
The SDK quote event supplies bid and ask with a local receipt time. The
router discards a batch after a callback gap or an SDK call longer than
250 ms. Paper Trader can also expose changing native bid/ask values without
delivering that event. While a trade's exposure differs, the candidate reads
the selected contract twice and checks that the pair agrees. Each side must
have changed since a previous read. The older of those two observation bounds
sets the quote age. Repeated cached prices expire. Balanced routes perform
zero native price reads.

The router checks a correction's bounds after the adapter binds the follower
account and contract, immediately before the SDK submission. If the choice
to join expires during that setup, the missed-trade decision becomes available
again. If a correction expires before it can withdraw a working mapped exit
that can still reduce that strategy's follower exposure, the exit stays working.

After a market correction, refresh **Mirroring settings** and select its
follower. The trade row shows the executable bid or ask used at submission
and the average fill when the broker supplies it. Slippage is in ticks,
positive for an adverse fill on either side. **Export route audit** retains
the checked time, quote time, decision window, leader reference and limits
with the ticket. Earlier journal versions have no recorded submission quote.
The new reader accepts earlier batches. An older runtime cannot read version
18 batches, so preserve the journal and use a compatible reader for recovery.

To remove a follower in the preview, turn off Auto Trading, open **Follower
Accounts**, clear its checkbox and save. A pending command, unresolved
recovery choice, open exposure or working follower order can prevent the
change. The picker displays the reason and retains the previous selection.
After the last follower is cleared, the chart can still observe retained
physical orders. It can also continue the shared event pump for other strategies.

In the redesigned settings dialog, select a follower route, click **Refresh**,
then **Export route audit** and choose a new filename. The JSON Lines header
identifies the route and durable journal boundary at refresh. Later rows carry
the retained revisions, mapped physical orders, execution totals, command IDs
and acknowledgements for that strategy and follower. The first retained
sequence marks the start of available journal history after any checkpoint.
MultiCharts Order and Position Tracker supplies the independent broker-order
export for comparison.

For the dedicated Paper Trader qualification package, run
`scripts/stage_multicharts_paper_runtime.ps1 -Package <verified-build-directory>`
on Windows. It checks the frozen source and binary hashes and prints the
versioned runtime and inspector paths. Select that runtime in the qualification
Function's study references when installing it in the isolated workspace.
Create the five generated `AQQual_*` studies as Signals in Study Editor, save
each reviewed source and compile its own tab with F7. Run
`scripts/verify_multicharts_paper_signals.ps1 -Manifest <path-to-AQMirrorQualificationRouting.manifest.json>`
on the VPS to check all five installed source files against the reviewed package.
On Windows PowerShell, the same script accepts `-CompiledAssembly` for the
Study Editor's generated `*_CS.dll`, `-RuntimeDirectory` for the staged paper
DLL, `-SdkDirectory` for the installed SDK dependencies and `-BuildResults`
for the reviewed `results.json`. With those four arguments it also verifies
the controlled source and all five compiled signals bind to the same Function
and reviewed runtime. After a targeted rebuild, compare the compiled module ID
with the module reported by the running paper study.
In **Format Signals → Add**, search for the exact `AQQual_` study and verify
**Ready Status** is **Yes**. The chart's **QualificationTransmit** input and
**Strategy Properties → Auto Trading** broker profile apply to that paper copy.
With Auto Trading off, select the dedicated paper profile under **Select Broker
Plug-in**. Open the adjacent gear, then **Default Order Settings → Account**
and select this strategy's primary. Save and reopen both settings to verify
them. Chart Trader has a separate account selector. In a qualification run it
displayed B while the strategy actually registered on LEADER. The Auto Trading
confirmation named only the broker profile. Before a scheduled paper signal,
check the router's recorded primary and dated contract as well.
[MultiCharts strategy account selection](https://www.multicharts.com/trading-software/index.php?title=How_to_Select_a_Broker_Account_For_Trading)

To select a chart in the dedicated paper workspace from its Windows session, run
`scripts/select_multicharts_paper_chart.ps1 -PaperProcessId <pid> -ProcessStartUtc <utc> -WorkspacePath <staged-wsp> -WorkspaceSha256 <sha256> -ChartWindow <index>`.
The receipt identifies the chart whose native caption and geometry match the saved
workspace. Add `-Activate` to make that chart active. The returned `active`
handle should then match `handle`. If the layout has changed or a dialog is open,
inspect the chart in MultiCharts before proceeding. Account and runtime checks
still apply before enabling a strategy.

### Save and verify router state

After the router's studies and monitor have stopped, use Windows PowerShell
to save the journal, previous checkpoint if present, and settled-order history
together. The source directory for the dedicated paper build is shown below.
Keep the printed manifest hash with the workspace and exact runtime DLL.

```powershell
$state = Join-Path $env:LOCALAPPDATA 'AlphaQuest\MirrorRoutingQualification'
$copy = '.\scripts\copy_multicharts_router_state.ps1'
$saved = & $copy Save $state 'C:\AQBackup\paper-01' | ConvertFrom-Json
& $copy Verify -Source $saved.directory -ExpectedManifestSha256 $saved.manifest_sha256
& $copy Restore $saved.directory 'C:\AQBackup\recovered-01' $saved.manifest_sha256
```

Choose an existing parent directory and a new folder name for each Save or
Restore. Save takes the same exclusive file lease as the router. Restore checks
file membership and every SHA-256 digest and publishes the recovered directory
only when those checks succeed. Inspect its `orders.journal` with the matching
`InspectRouter.exe` and compare the open orders and fills with each selected
paper account before resuming. The workspace, DLL and broker account records
should be preserved separately. This copy can establish what state was saved
on disk at that time.

To find a settled order in a verified backup, the updated inspector accepts
the broker key and the full fingerprint from the captured order event. Use
`leader` for the primary order and `follower` for its copy. The result includes
the owning strategy instance, trade, order terms and fill quantities. Run
this command against the backup with its adjacent `orders.journal.history` directory.

```powershell
& $inspector 'C:\AQBackup\paper-01\orders.journal' --archived follower $brokerKey $fingerprint
```

The verified December 3 recovery example resolves follower A's paper order
258 to VWAP Pullback ADX, trade 1, **Long TP**. The inspector exits with an
error for an unmatched fingerprint or a trade still present in the active journal.
[Windows inspector and recovery receipt](../build/vps-qualification/read-only-archived-ownership-20261203)

To review a profile disconnect and reconnect between two immutable captures,
run the inspector against the later journal and pass the earlier one as the
baseline. Each change includes its sequence number, route and connection state.

```powershell
.\InspectRouter.exe after\capture.snapshot.journal --connections-since before\capture.snapshot.journal
```

The captures must share a continuous journal prefix. For the dedicated flat
profile case, save the result as `<after>.connections.json` in the scenario
directory. Check it together with the native profile receipt and three paper
account histories using `python3 scripts/verify_multicharts_mirror_scenario.py
<scenario-directory> --flat-profile-cycle <before> <receipt-filename> <after>
--connection-inspector <reviewed-inspector-build>`. The inspector verifies
that the two original journals contain the recorded transitions.

For a scheduled qualification run, verify the saved workspace, loaded build,
registered route and three account baselines together. From the repository root run
`python3 scripts/verify_multicharts_mirror_scenario.py <scenario-directory> --preflight <callback-trace.json>`.
The output identifies the actual study module, selected accounts, contract,
journal boundary and any other flat, isolated trades awaiting a choice.
For a one-contract authored bracket, run the same script with
`--native-bracket entered`, `--native-bracket working` and `--native-bracket exited`
on the corresponding captures. The exit check accepts a matched stop or target
fill with its sibling cancelled, or a matched scheduled market exit with both
resting legs cancelled. It compares each account's full sequence of accepted
physical order terms, including any intermediate price, quantity or duration
changes. For an entry window that ends flat without orders, `--no-entry`
checks the unchanged account journals and records the scenario as inconclusive.
Pass `--no-entry-window <scenario-directory>` to
`scripts/package_multicharts_paper_review.py` to include the workspace, runtime
binding and independent account and router journals in a paper review archive.
The extracted archive includes the command to reproduce the window result.

For broker-free resource measurements on Windows, run the verified package's
`CoreLoad.exe --idle-load 60`, `CoreLoad.exe --dispatch-load 40`,
`CoreLoad.exe --mixed-sustained` and `CoreLoad.exe --mixed-burst` in sequence. Each starts with 1,000 acknowledged
physical mappings in a standalone fixture. To measure primary chart impact,
set `QualificationMeasureCallbacks` on the dedicated baseline and candidate
paper study copies and predeclare the same bar interval. Stop the studies to
save the traces, then run `scripts/compare_multicharts_callback_timing.py`
with the two trace files and the first and last bar ticks. The comparator
matches the actual strategy decisions by completed bar, including decisions
delivered on timer callbacks. It reports other timer work separately. Allow
at least one measured decision before and after the chosen interval.
For a predeclared paired workspace, pass `--paper-pair <directory>` in
place of the tick bounds. It checks the workspace hash, study, two pinned
chart identities, runtime module and minimum number of matched decisions.
Pass `--installed-bindings <verified-compiled-bindings.json>` to compare the
module recorded on both charts with the reviewed Study Editor runtime.
When the declaration pins a runtime SHA-256, this receipt is required and
must match the pinned binary.
To record CPU contention, run `scripts/measure_multicharts_callback_host.ps1`
on the VPS with the dedicated MultiCharts process ID, a new output path and
a UTC end time. Start before the measured interval and finish after it. Add
`--host-counters <output.jsonl>` to the paired comparison. The result reports
whole-guest CPU use across all cores and the paper process's CPU use as a
percentage of one core, with the actual sample times. Process memory includes
the chart application and all loaded studies.
When the declaration specifies a priority-matched run, keep the priority
fields in the counter export and the accompanying restoration receipt.

To audit several strategies sharing one paper account, run
`python3 scripts/verify_multicharts_mirror_scenario.py <case> --shared-orders <flat-baseline> <stage>`.
The result lists the primary and follower physical order IDs for each strategy
and compares their revisions, fills and OCO groups with the account totals.
For a partial-fill case, use `--signal-orders <signal> <flat-baseline> <stage>
--require-partial-fill`. The report identifies the account and physical order,
its intermediate cumulative fill, and its state and fill at the final capture.
Take the baseline before submitting the strategy order and preserve the
continuously running account observers through that capture.

To measure follower order observations, use the same initial and final
captures used to prepare the replay on the first command below. The second
command measures a saved, direct SDK driver capture independently.

```sh
python3 scripts/verify_multicharts_order_receipts.py --replay <replay.json> <ready.json> <final-capture.json>
python3 scripts/verify_multicharts_order_receipts.py --sdk-capture <follower-a-capture-directory>
```

The replay report separates command preparation, router claim, physical order
generation, and the first observed working state, fill, or cancellation. Its
claim-to-observation interval includes the independent observer's callback
delay. The SDK driver figure measures claim to return, including its local
guards and preparation. A failed driver call retains its outcome without a
return time.

To replay a stopped-source handoff from a recorded native bracket, use
`scripts/prepare_multicharts_mirror_replay.py <case> --stopped-native <MirroringCheck/Check.dll> --output <new-input.json>`.
Run `SdkChecks.exe --replay-stopped-native <new-input.json>` beside the reviewed
Windows SDK assemblies. This fixture copies the captured ledger through the
parent fill and delivers the recorded native orders to the monitor. A running
chart handoff requires its own Paper Trader observation.

The preview now persists the admitted primary account and dated contract with
its follower routes. With Auto Trading off, a retained chart can continue
observing mapped follower orders on its timer while source publication and
transmission remain suspended. A stopped or removed source can also be observed
through another remaining callback owner. The observation path does not infer
ownership from an account's net position or create SL/TP orders. Keep a
reconciliation chart present: removing the last supported callback is still an
unqualified lifecycle boundary. Source account/contract changes with retained
order history require explicit identity recovery rather than rebinding that
history. See the status document for fixture versus installed-host evidence.

### Release cutover and rollback

Use the completed M0–M8 qualification record to choose the release build.
Match its source and DLL hashes, installed SDK version, broker profile,
qualified order features and workload limits. The current candidate is for
Paper Trader qualification. [Release requirements](../docs/multicharts_order_mirroring_plan.md#12-completion-and-rollout) · [Current evidence](../docs/multicharts_order_mirroring_status.md)

1. Identify every chart and route that sends to the accounts being migrated.
   Record the study instance, primary and follower profiles/accounts, dated
   contract, loaded module, and follower and correction settings. Export working
   orders and executions for the primary and every affected follower. Compare
   each order and trade with the old router's records. Account net position alone
   can hide opposing positions held by two strategies.
2. Suspend new entries for the affected routes and reconcile outstanding
   commands, working orders and exposure. Allow the existing owner to finish
   reconciliation. A cutover with open orders requires an explicitly verified
   transfer of their ownership, including linked exit orders. Otherwise use a
   settled boundary with zero pending commands and verified flat trade ledgers.
3. Stop the affected studies and save the workspace, old compiled studies and
   runtime, settings, and verified router-state backup together. With Auto
   Trading off, install the reviewed references and compile the affected studies.
   Verify their actual module bindings before reopening the workspace. Recheck the
   saved strategy identity and broker account/contract mapping on each chart.
4. Verify that only one router can send to each migrated destination. Review
   each route against current broker records before resuming. Corrections start
   disabled and require an explicit delay and price policy. Review any missed
   trade separately through Join or Skip.

For rollback, suspend new entries and keep the active runtime and journal
available for reconciliation. Record current broker orders and executions
before switching builds. At a verified settled boundary, restore the prior
workspace, compiled study references and settings, and check their actual
bindings with Auto Trading off. A saved journal records the broker evidence
known at the time of the backup. Compare it with current broker records before
resuming. If working orders, exposure or unresolved commands remain, keep the
owning runtime available until the orders settle or their ownership is explicitly
verified and transferred. Preserve the newer journal and order exports for
recovery review.

| Strategy | AlphaQuest Python | MultiCharts .NET | Guide |
| --- | --- | --- | --- |
| Noise | [`noise.py`](../alphaquest/strategies/noise.py) | [`OFB_Noise_Signal.cs`](signals/noise/OFB_Noise_Signal.cs) | [Noise](../docs/strategies/noise.md) |
| Overnight Bias ORB | [`overnight_bias_orb.py`](../alphaquest/strategies/overnight_bias_orb.py) | [`OFB_OvernightBiasORB_Signal.cs`](signals/overnight_bias_orb/OFB_OvernightBiasORB_Signal.cs) | [Overnight Bias ORB](../docs/strategies/overnight_bias_orb.md) |
| Relative Strength | [`relative_strength.py`](../alphaquest/strategies/relative_strength.py) | [`OFB_RelStrength_Signal.cs`](signals/relative_strength/OFB_RelStrength_Signal.cs) | [Relative Strength](../docs/strategies/relative_strength.md) |
| Twin Continuation | [`twin_continuation.py`](../alphaquest/strategies/twin_continuation.py) | [`OFB_TwinContinuation_Signal.cs`](signals/twin_continuation/OFB_TwinContinuation_Signal.cs) | [Twin Continuation](../docs/strategies/twin_continuation.md) |
| VWAP Pullback ADX | [`vwap_pullback_adx.py`](../alphaquest/strategies/vwap_pullback_adx.py) | [`OFB_VwapPullbackADX_Signal.cs`](signals/vwap_pullback_adx/OFB_VwapPullbackADX_Signal.cs) | [VWAP Pullback ADX](../docs/strategies/vwap_pullback_adx.md) |

For charts that use `Twin_Continuation` or `ORB_VWAP_CONT__NQ_1M_PIVOT_V01`,
create and compile the corresponding newly named Signal in PowerLanguage .NET
Editor. With Auto Trading off, replace the old study on the chart, transfer its
Inputs (including follower accounts), and recalculate before comparing results.

## One chart with multiple broker accounts

The [architecture diagram](../docs/multicharts_order_mirroring_plan.md#architecture-diagram)
shows the shared runtime, follower sizing and broker reconciliation flow.

In the strategy-scoped source candidate, resolving an uncertain submission
leaves the follower isolated. Check its physical orders and account position
in MultiCharts, then use **Resume selected follower** in **Mirroring settings**.
An entry missed while isolated still requires its own join or skip decision.

After a manual primary edit, select the affected trade and choose **Review
strategy revision**. The candidate offers adoption when all mapped working
orders have fresh strategy-authored terms confirmed by the primary broker
records. The review shows revisions, prices in ticks, quantities and physical
order IDs. Confirming records the choice and keeps the route isolated until
resume. A changed proposal, an unmatched fill or an unresolved OCO leg blocks
adoption. **Detach trade; retain followers** preserves the follower's existing
orders and exposure. The installed paper build and the qualification status
of each recovery action are recorded in the status document above.

For the strategy-scoped preview, the router identifies a chart by a 32-digit
hexadecimal strategy instance ID. The December 2 paper workspace reopened
with a newly generated ID even though the original trade remained in the
journal. The source candidate adds `MultiAccountInstanceId` to each signal's
Inputs. To preserve an established binding, copy the exact **Strategy instance
ID** from the original chart's **Mirroring settings**, enter it in that same
signal's Inputs while Auto Trading is off, then save the workspace. If recovery
is already necessary, use the original instance from its verified route audit.
On reopening, check that Mirroring settings shows the same ID, follower, trade
and orders. Conflicting saved and entered identities stop capture. A blank
input retains the earlier host-managed behavior.

A copied chart can inherit the original identity. With the
original registered and Auto Trading off on the copy, open **Follower Accounts
→ Mirroring settings → Refresh** on the copy. If a copied input pins the
original ID, assign the intended separate ID on a fresh stopped copy. For an
unpinned copy, if MultiCharts reports another
chart owns the identity, choose **Assign new identity to this chart copy**,
verify the saved followers, and save the workspace. The new identity starts
with an empty ledger. The original chart continues to own its orders.
This recovery control is in the source candidate from December 2 and requires
its matching shared runtime.

All five signals open a **Follower Accounts** dialog when you hold **Ctrl**
and left-click the plot area of the chart. Select followers from the connected
broker profiles. The strategy-scoped candidate admits up to ten followers per
strategy instance. The account in
**Strategy Properties → Auto Trading** drives the strategy decisions. Each
follower has its own order and fill tracking through MultiCharts .NET
`TradeManager`.

The following setup and paper exercise use the default legacy router. Use the
dedicated qualification studies and the strategy-scoped evidence below to
review the new router's overlapping-trade behavior.

1. Generate the shared runtime source and thin Function wrapper with
   `python3 scripts/build_multicharts_router.py --shared-runtime --output build/AQMultiAccountRouting.cs`.
   For an exported installed SDK, `scripts/check_multicharts_mirroring.py`
   builds the release DLL, wrapper and five signals together and records their
   source and SDK identities. Use the exact versioned runtime DLL from the
   verified package. Keep one runtime version for all cooperating studies in
   the process. Never overwrite a loaded DLL.
   In PowerLanguage .NET Editor, create a C# **Function** named
   `AQMultiAccountRouting` and insert the generated thin wrapper. Use
   **Add Reference** for this study to select the shared runtime DLL. Add
   per-study framework references to
   `System.Runtime.Serialization.dll` and `System.IO.Compression.dll`, and compile.
   Keep the current trading studies in place while the redesign is being qualified.
   In the isolated paper workspace, compile only the intended qualification
   Function and signals. Preserve each chart's saved mirror identity during
   reload. An independently recompiled study must still reference the same
   runtime DLL as its peers. Embedded coordinator copies can split static state
   when MultiCharts recompiles only modified studies. **Recompile All** recreates
   unrelated studies and can stop their Auto Trading; it is unsuitable for
   updating an isolated qualification workspace alongside live charts.
   If MultiCharts disabled the study after a
   toolbar error, set its **Status** to **On** in **Format Signals** with
   Auto Trading off. [MultiCharts .NET assembly lifecycle, page 87](https://download.multicharts.com/downloads/MultiCharts.NET-ProgrammingGuide-v1.1.pdf#page=87)
2. For a paper check, connect a Paper Trader profile with three flat accounts,
   for example a profile named `Paper Trader Test` with accounts `SIM-A`,
   `SIM-B` and `SIM-C`. Use the chart's data source in the paper profile and a
   tradable dated futures contract. Select `SIM-A` in the chart's Auto Trading
   properties. Clear **Require Order Confirmation** for the paper run.
   [Paper Trader setup](https://www.multicharts.com/trading-software/index.php?title=Paper_Trader)
3. With Auto Trading off, **Ctrl+left-click** inside the chart to open
   **Follower Accounts**. The primary appears above the scrollable checklist
   when MultiCharts exposes it. If the picker says it will check the primary
   at startup, select only the followers. The router checks the chart's actual
   primary when Auto Trading starts and rejects a selection that includes it.
   Check `SIM-B` and `SIM-C` and
   verify that the count shows **2 selected · 3 accounts including the
   primary**. Select **Save 2 followers**. Reopen the dialog and confirm both
   accounts are checked. Save the MultiCharts workspace to keep this
   selection on this signal after reopening it.
4. For an availability check, disconnect the paper profile or remove a paper
   follower from the profile, then click **Refresh**. A selected account that
   is missing appears as **Unavailable**. Reconnect it or uncheck it before
   saving. **Cancel** discards the edits. **Save without followers** selects
   single-account mode.
5. Reconnect the paper profile, restore the two followers, and enable Auto
   Trading. Use **Output** and **Order and Position Tracker**.
   Start both the primary and followers flat with no working orders. Expect an
   armed message per follower and one order of the signal's quantity per
   account on a qualifying entry. For Twin breakout, expect the eligible stop
   entries grouped as OCO on each account. Compare order submission with
   confirmed fills and protective quantities on each account. Run through a
   bracket exit, a timed flatten and, for Noise, a reversal. On reversal,
   each follower clears its working orders, closes its own position and waits
   for confirmed flat before entering in the opposite direction.

Before the first picker save on a signal, `MultiAccountFollowers` still accepts
the prior `profile|account` format separated by semicolons, for example
`Paper Trader Test|SIM-B;Paper Trader Test|SIM-C`. A saved picker selection
takes precedence over the text on that signal, including an explicitly
empty selection. The picker carries forward an existing optional broker
symbol suffix such as `Other Profile|SIM-C|MNQZ6`. Configure order mapping in
MultiCharts' **Symbol Mapping** for that broker.

### Share a follower across strategies

The December 5 source update adds per-follower **Copy leader**, **Fixed initial
quantity** and **Multiplier** controls under **Follower Accounts → Mirroring
settings → Follower route**. The same account can use different quantities for
different strategies. See [follower quantities](../docs/multicharts_follower_quantities.md)
for the UI, cumulative whole-contract rounding, frozen settings and upgrade
compatibility. This update is separate from the earlier sealed paper release.

The redesigned order-mirroring mode supports overlapping trades with shared
strategy ledgers. It still depends on the primary strategy's decisions and has
no configurable account-wide one-trade rule or follower-specific DLL controller.
It can see participating peer strategies' attributed trades; account exposure
reconciliation does not provide account-level entry admission. See
[leader dependence and account policy limits](../docs/multicharts_order_mirroring_release.md#limits-leader-dependence-and-account-policies)
for the distinction from the legacy exclusive-ownership mode below.

On each chart in the same MultiCharts .NET instance, select the same follower
under the same connected broker profile. Use the same compiled routing
Function and shared runtime for every participating signal. Reserve the shared
follower for routed orders. [MultiCharts .NET programming guide, compilation and assembly handling](https://download.multicharts.com/downloads/MultiCharts.NET-ProgrammingGuide-v1.0.pdf)

#### Strategy-scoped Paper Trader qualification

The dedicated qualification studies record a separate order and trade ledger
for each strategy on the shared follower. When both strategies have fills, the
follower's account position is the sum of their attributed quantities. Compare
each trade's entries, exits and OCO groups with the independent account history.
When one strategy exits, verify that its quantity closes and the peer's orders
and exposure remain associated with the peer. The captured opposing-trade
reproduction includes both closes and the final flat account.
[Shared-follower paper evidence](../build/vps-qualification/shared-follower-close-windows-20261204/verified-clean-extraction.json) · [Qualification status](../docs/multicharts_order_mirroring_status.md#required-scenario-evidence)

#### Default legacy routing

The first strategy to submit an entry owns the follower while it has working
orders or an open position. This applies across symbols. Only that strategy
can manage the follower's working orders and exits. Output logs any competing
entry as **Multi-account entry skipped**, with the follower and the strategy
currently using it. Skipped entries are discarded. The next fresh signal can use
the account after the broker confirms it is flat and all orders have cleared.
Each chart continues to run its primary and any other available followers.
Use separate primaries for charts trading the same symbol in synchronous mode
to keep their positions in sync. [MultiCharts Auto Trading modes](https://www.multicharts.com/trading-software/index.php?title=Auto_Trading_Modes)

For a paper check, set `SIM-A` as the first chart's primary and `SIM-B` as the
second chart's primary. Use **Ctrl+left-click** on each chart and save `SIM-C`
as the follower on both. Enable Auto Trading and look for **Multi-account
armed** for each strategy. When both send entries while the first order is
working or `SIM-C` has a position, expect one strategy's orders in **Order and
Position Tracker** and a busy skip in **Output**. After that position closes and
all orders clear, check that a fresh entry from the second strategy reaches
`SIM-C` and uses that strategy's protection.

Flatten and confirm that all working orders have cleared before disabling
automation, removing a signal or changing followers. Unmanaged orders can
remain working after a chart stops. The router halts an active follower on
unexpected outside orders, uncertain status or connection loss. Other accounts
can continue. If the owner is removed while a submission is uncertain or its
fills cannot be reconciled to flat, the router keeps the follower reserved.
Verify with the broker that the follower is flat and has no working orders
before restarting MultiCharts to clear such a reservation.

Follower market orders are submitted at the signal's live decision callback.
Actual fill times and prices can differ from both the managed account and the
backtest. Noise, Overnight Bias ORB and Twin's immediate mode submit
protection after each confirmed follower fill. Relative Strength, VWAP and
Twin's delayed mode wait until an eligible completed bar. Fill-relative
levels use the follower's fill; absolute VWAP and Overnight Bias ORB prices
are taken from the signal. The follower requests OCO handling through its
broker profile. The fill-to-protection interval and whether the profile
handles OCO at the broker depend on the installed connection. Rejections,
partial fills, order cancellation and callback timing need a paper check on
each intended broker profile.

The follower router is active only in real-time Auto Trading. Keep broker
trade copiers off for the same followers to avoid duplicate orders. The
primary signal retains its own account-dependent decisions even when a
follower is filled differently. The chart's performance report covers the
managed strategy, while the follower orders and fills appear in Order and
Position Tracker. [MultiCharts TradeManager](https://www.multicharts.com/trading-software/index.php?title=4.7.5.3_Trading_Functionality._TradingProfiles)

The isolated router checks run with the .NET 9 SDK using
`dotnet run --project tests/multicharts_account_routing/RoutingCheck.csproj`.
They exercise multiple profiles and accounts, shared-account handoffs and
competing entries, partial fills, OCO order requests, cancel acknowledgements,
rejection isolation and callbacks using test doubles. Picker cases cover a
dynamic inventory, unavailable accounts, workspace reload and attempts to
change a route with Auto Trading on or with outstanding orders. Confirm the
dialog, workspace reopen and paper fills in the MultiCharts host using the
steps above.

## Signal setup

Current minute-bar fill assumptions and matching chart settings are documented in
[MultiCharts execution](../docs/multicharts_execution.md). New AQ backtests use the
same nearest-extreme-first path (Low first on ties), with post-entry protection.
Older stop-first notes and dated numerical examples below remain historical.

[Relative Strength](../docs/strategies/relative_strength.md) uses
[OFB_RelStrength_Signal.cs](signals/relative_strength/OFB_RelStrength_Signal.cs) on a synchronized
one-minute NQ Data1 and ES Data2 Globex chart in Exchange time. Turn on
`showValidation` for the decision inputs, gate results, stop and target levels,
and exit submissions in Output and on the chart.

[Noise](../docs/strategies/noise.md) uses
[OFB_Noise_Signal.cs](signals/noise/OFB_Noise_Signal.cs) on a close-stamped 15-minute NQ
chart with one-minute Bar Magnifier and the Exchange clock. Turn on
`showValidation` for the bands, EMA and protective levels on the chart. Use
Output for the timestamped gates, daily limits and next-open submissions.

[Overnight Bias ORB](../docs/strategies/overnight_bias_orb.md) uses the
[OFB_OvernightBiasORB_Signal.cs](signals/overnight_bias_orb/OFB_OvernightBiasORB_Signal.cs) signal on a
15-minute NQ Globex chart with one-minute Bar Magnifier. Set
`showValidation=true` for the decision gates, submitted brackets and observed
position changes in the Output window and on the chart.

[Twin Continuation](../docs/strategies/twin_continuation.md) is implemented in
[`OFB_TwinContinuation_Signal.cs`](signals/twin_continuation/OFB_TwinContinuation_Signal.cs): the supplied Swing Breakout and
Morning Momentum signal, with setup-owned exits and all original Inputs.
`ImmediateProtection=true` now prepares native fill-relative TP/SL and
conditional BO swing stops before entry; entries/indicators stay at bar close.
Set it false only to reproduce the original delayed mode. Python exposes the
matching `immediate_protection` flag, also true by default.
Its guide covers installation, matching Python configuration, compiled-core
checks, saved product examples and the remaining MultiCharts qualification.

To inspect entries directly on the price chart, set the signal's single
`ShowTradeValidation=true` Input. It draws confirmed open swing levels and
one compact three-line summary.
For full BO/MO eligibility, frozen risk values and order context, use the
**Twin Continuation Find Bar** window that opens with validation. Search by
Chicago timestamp or chart bar number. The window reads the validation journal
without requesting a chart recalculation.
The signal adds no historical text labels; native MC trade markers remain.
Set `ValidationHistoryLimit=0` for current swing lines only, a positive count
for bounded history, or `-1` for every segment across loaded history. See the
[validation instructions](../docs/strategies/twin_continuation.md#chart-trade-validation).
Set `ShowTradeValidation=false` for live use. No separate indicator is required; its former
source has been removed. Previously saved qualification artifacts are retained.

## VWAP Pullback ADX in AQ and MultiCharts .NET

The repository contains the two maintained implementations of this strategy:

| Platform | Active source |
| --- | --- |
| AlphaQuest | [`alphaquest/strategies/vwap_pullback_adx.py`](../alphaquest/strategies/vwap_pullback_adx.py) |
| MultiCharts .NET | [`OFB_VwapPullbackADX_Signal.cs`](signals/vwap_pullback_adx/OFB_VwapPullbackADX_Signal.cs) |
| Shared scheduled NQ closures | [`calendars/cme_nq_closures.csv`](../calendars/cme_nq_closures.csv) |

The attached original C# is preserved byte-for-byte in
[`reference/ORB_VWAP_CONT__NQ_1M_PIVOT_V01.supplied.cs.txt`](reference/ORB_VWAP_CONT__NQ_1M_PIVOT_V01.supplied.cs.txt),
SHA-256 `13c2d1d20699fe89d8cc9be8d7207dc4abd4417b862d8777970fa7da34a01562`.
The original PowerLanguage source remains in `docs/strategies/` as well.
The active C# retains its original signal, ADX, sizing, order names and brackets.
EOD exits now default to chart-session handling without a CSV; the earlier
calendar and fixed-weekday modes remain explicit alternatives.

## ORB / VWAP chart validation

The ORB signal has a `ShowTradeValidation` Input, default **false**. Enable it
to inspect its own calculations directly on the price chart; no separate
indicator is needed. `PlotTradeLevels` retains its existing meaning: Output
window logging only. It does not control these drawings.

For minimum live overhead, leave `ShowTradeValidation=false`: no drawing API
calls, per-bar validation text, snapshots or event strings are generated.
`PlotTradeLevels=false` separately disables the existing trade-level Output
logging. With `ShowTradeValidation=true`, **all calculated VWAP history** is
retained as gold line segments across the loaded chart. `ValidationHistoryBars`
controls only the other overlays and commentary: the default 1 keeps up to four
ORB/SL/TP segments, one event label and one summary. You do not need to increase
that Input to see older VWAP lines. VWAP segments accumulate with the calculated
chart history; load fewer chart days to reduce the drawing count. Updates happen
once per completed bar, never per tick, and repeat callbacks do not redraw.
Recalculation clears the old drawings before rebuilding them; turning validation
off and recalculating removes them. No live-host performance guarantee is implied
by local checks.

| Visual | Meaning |
| --- | --- |
| Blue lines | Developing opening-range high/low during ORB, then the completed range until the strategy resets it. |
| Gold line | All calculated history of the signal's HLC3, `Bars.Ticks` weighted VWAP, only within its configured VWAP window. Consecutive closes connect; gaps and separate windows do not. Retained independently of `ValidationHistoryBars`. |
| Red / green lines | Frozen intended SL / TP at entry submission, and the exact bracket prices submitted on observed-position bars. They do not follow subsequent pivots. |
| Text above a bar | LONG/SHORT entry submission, EOD flatten submission, or an observed position change. Submissions are not fills. |
| Summary below latest bar | Color key, observed position and instructions for inspecting individual bars. |

Horizontal segments start at the completed bar where the level is known and
extend one minute. The signal now pre-submits both SL/TP linked to the pending
entry with `OrderExit.FromEntry`, preserving their absolute prices across gaps.
They activate with that entry, including its fill bar. Held-position calculations
renew the same order objects and use the remaining open quantity. No pivot is drawn
back on its earlier candidate candle. Flatten-submission bars do not display
a newly submitted bracket. Chart labels deliberately omit routine bracket
refreshes, which remain visible in the per-bar readout.

To use and validate:

1. Replace the **entire** signal source with
   [`OFB_VwapPullbackADX_Signal.cs`](signals/vwap_pullback_adx/OFB_VwapPullbackADX_Signal.cs)
   in PowerLanguage .NET Editor and compile. Follow the installation steps below
   for the calendar, Chicago chart time and full-session one-minute bars.
2. In the chart's **Format Signals**, select the signal, open its Inputs and
   set `ShowTradeValidation=true`. Leave `ValidationHistoryBars=1` to show the
   full calculated VWAP history with only the latest other overlays/readout.
   Recalculate. To inspect older entry diagnostics too, set
   `ValidationHistoryBars=1000` (or another positive limit) and recalculate.
   Other overlays/commentary outside that limit are deleted; VWAP remains.
   Inspecting an expired bar explicitly reports that its snapshot is unavailable.
3. Enable **View → Expert Commentary**, then click an entry's **decision bar**,
   usually one bar before the native entry marker. The readout shows ORB
   readiness/break, retest latch/reclaim, time/calendar eligibility, enabled
   directions, ADX elevation/decay, known stop/target, candidate distance/RR,
   quantity and the daily allowance **before** submission consumes it. This
   captures the actual local gates before the strategy clears its latches.
4. Inspect a blocked setup: a failed ADX gate, invalid pivot/risk, zero size,
   exhausted daily allowance or closed entry/calendar window must show no entry
   submission. `reclaim signal=True` alone is insufficient. Compare the listed
   distance/reward with the close and candidate SL/TP. Inspect a successful
   setup and verify the red/green prices match the submitted bracket readout
   on the decision bar and later held-position bars. Confirm entry-bar activation
   separately in native order/fill records; drawings alone do not establish it.
5. Inspect a cutoff bar with an open position: expect `EOD.L` or `EOD.S`
   flatten submission, `flatten submitted=True`, `bracket submitted=False`.
   A later observed transition to zero is labeled separately. Use native MC
   trade markers and the Strategy Performance Report for actual fill time,
   price and exit order/reason. The overlay does not infer which bracket filled
   from OHLC touches, including a bar touching both levels or an entry/exit
   completed between two position observations.
6. Save/export the MC trades, turn `ShowTradeValidation=false`, recalculate with
   identical data/settings and compare trades. Expected: identical submissions
   and trades; owned drawings and saved commentary are cleared. Historical
   commentary inspection reads snapshots without resending orders or advancing
   the signal. Leave visuals off during optimization.

The drawing and inspection APIs follow the vendor's
[signal drawing example](https://www.multicharts.com/discussion/viewtopic.php?t=58967)
and [Expert Commentary instructions](https://www.multicharts.com/trading-software/index.php?title=Output,_Alerts_and_Expert_Commentary).
Compile/render and fill behavior must still be checked in the installed Windows
MultiCharts host. The local check uses explicit **test doubles**, not its SDK:

```sh
dotnet run --project tests/multicharts_orb_validation/ValidationCheck.csproj -- calendars
```

It compiles the actual full signal with C# 5 syntax and checks long/short,
both retest/stop modes, independent HLC3 VWAP, risk sizing and frozen bracket prices, rejected
entry gates, calendar cutoff/flatten, visual on/off order equality, bounded
history, cleanup and inspection without state/order changes. These synthetic
checks do not establish native SDK compatibility, rendering or fill parity.

## Shared session policy

The MultiCharts default is now `UseEODFlat=true`, `UseChartSessionExit=true`,
`UseExternalCalendar=false`. It calls `GenerateExitOnClose()` using the chart
session and retains `EODFlatTime=1555` as a fixed Chicago next-bar exit cutoff.
It reads **no CSV**. Chart mode ignores `UseExternalCalendar`,
`SessionCalendarDirectory` and `CloseBufferMinutes`. Configure the chart session's
holiday closes explicitly. New entries are blocked on `Bars.LastBarInSession`;
followers receive a flatten request through the existing router on that bar.
No additional next-bar EOD order is submitted on the chart closing bar.

A noon chart close uses the host session exit, rather than the CSV mode's 11:55
next-bar submission. AlphaQuest still defaults to the buffered CSV law, so this
choice does not preserve holiday trade-for-trade parity. See the
[chart-session timing and verification steps](../docs/strategies/vwap_pullback_adx.md#multicharts-chart-session-exits-2026-11-30).
The [official .NET guide](https://download.multicharts.com/downloads/MultiCharts.NET-ProgrammingGuide-v1.0.pdf)
warns that a live session-close order may reach an already closed market and
recommends configuring an earlier session end. Chart settings, bar arrival and
broker acceptance determine live behavior; the CSV-free mode is not a guaranteed
holiday liquidation service.

The remaining policy below applies to AlphaQuest and to MultiCharts with
`UseChartSessionExit=false`. With `UseEODFlat=true` and `UseExternalCalendar=true`, load
the CSV when calculation starts. To run without a CSV, set
`UseExternalCalendar=false` and keep `UseEODFlat=true`. In AlphaQuest the
equivalent is `use_external_calendar=false` with `use_eod_flat=true`. Both
assume a 16:00 Chicago weekday close and apply the buffer and EOD time cap.
Fixed mode has no holiday exceptions or coverage requirement. **Output Window**
shows the selected mode and cutoff inputs.

Both modes use the current bar's Chicago local session-ending date:
17:00 and later belongs to the next date; a close-labelled 17:00 bar itself is
in maintenance. Weekends and `full_close` sessions prohibit entries. Within
reviewed coverage an absent exception means a regular 16:00 close. Beyond the
explicit coverage, reject the calculation rather than assume regular hours.

Calendar selection now follows the explicit instrument symbol: AQ uses the
saved dataset symbol and MC uses `Bars.Info.Name`, the symbol-name API documented
in the [official .NET FAQ](https://www.multicharts.com/discussion/viewtopic.php?p=115164&view=show).
The MultiCharts CSV mode accepts the reviewed NQ mapping, including
`NQ`, `@NQ`, `NQ1!`, `NQZ26`, `NQ.CME`, and the exact chart alias `NQ TIP`. AlphaQuest also maps MNQ in
CSV mode. Fixed hours have no symbol mapping on either platform.

AQ displays the resolved calendar before Run and exposes **Close buffer
minutes** (`close_buffer_minutes`, default 5). MC exposes `CloseBufferMinutes`,
also default 5. Both accept positive whole minutes from 1 through 1440; the
buffer reserves time for next-bar execution. A large buffer can block all
entries in a session. Record the same buffer and EOD time on both platforms.

```text
cutoff = min(EODFlatTime, scheduled_close - CloseBufferMinutes)
flatten = first observed bar Close at/after cutoff -> MarketNextBar
entry signal = current label and next one-minute label strictly before cutoff
```

With buffer 5, the default regular cutoff is 15:55; a configured 15:45 remains
15:45 on regular days. A noon scheduled close gives 11:55; 12:15 gives 12:10.
With buffer 10, noon gives 11:50 and regular 16:00 still caps at a configured
15:45. A missing cutoff
bar does not backdate submission to the previous observed bar. Both versions
block later submissions until an eligible next session, subject to the original
23:00 crossing reset and entry window. Those original rules are not replaced
by a new midnight reset. Setting EOD flattening off disables the calendar rules.

No future price bars, `SessionLastBar`, negative historical indices or inferred
last daytime bars establish the cutoff. A strict point-in-time historical
calendar claim still needs dated advance announcements; `verified_on` is the
review date, not announcement time. Read the [calendar maintenance guide](../calendars/README.md).

## Install and reproduce in MultiCharts .NET

1. For the default CSV-free mode, no calendar copy is needed. Only for optional
   CSV reproduction (`UseChartSessionExit=false`, `UseExternalCalendar=true`),
   copy the CSV into Windows, for example
   `C:\AlphaQuest\calendars\cme_nq_closures.csv`. Preserve its bytes and compare
   `Get-FileHash -Algorithm SHA256` with `shasum -a 256` on the repository file.
   Current delivered SHA-256:
   `a71258719fdd433586250e242f5d10c78b49ea700a5312a24dc870307a05f81a`.
2. In the PowerLanguage .NET Editor create a Signal named
   `OFB_VwapPullbackADX_Signal` and replace its source with the **entire**
   active `.cs` file, including the calendar helper namespace at the end.
   Preserve your old signal separately first. Compile with the installed MC
   SDK. No additional CSV package is required. Do **not** define
   `AQ_CALENDAR_ONLY` in MC; it exists only for the standalone helper check.
3. Use full-session NQ one-minute close-labelled bars. Set the **chart timezone
   to Chicago exchange time**, including DST. `Bars.Time` is interpreted as
   that local wall time; the strategy does not infer/convert an NY/PC-local
   chart. AQ instead converts its saved source timezone through UTC to Chicago.
4. Use the supplied signal's bar-close calculation with IOG disabled. Match
   history/Maximum Bars Back to AQ's `max_bars_back` (42 for the current
   comparison), plus session template, data/roll mapping, volume, costs,
   initial capital and all signal Inputs. Keep trade volume consistent with
   the supplied C# `Bars.Ticks` series and AQ `Volume`. Do not change stop/target
   activation or fill priority while measuring the calendar change.
5. For CSV-free chart-session exits, explicitly set `UseEODFlat=true`,
   `UseChartSessionExit=true`. Keep `EODFlatTime=1555` or your intended earlier
   cutoff. Configure regular and shortened holiday session ends on the chart.
   Output must report **Chart-session EOD exits** and **No CSV is read**.
   The calendar directory and close-buffer Inputs are ignored in this mode.
   To reproduce the earlier reviewed CSV schedule, set
   `UseChartSessionExit=false`, `UseExternalCalendar=true` and
   `SessionCalendarDirectory` to `C:\AlphaQuest\calendars`. For fixed hours,
   set both `UseChartSessionExit=false` and `UseExternalCalendar=false`.
   Keep `UseEODFlat=true` in both legacy modes
   and match AQ's `CloseBufferMinutes` and `EODFlatTime`.
   The NQ chart symbol automatically selects `cme_nq_closures.csv` inside that
   directory. This directory Input replaces the earlier `SessionCalendarFile`;
   enter the containing directory, not the full filename. Recalculate from a
   flat start. The Output log prints symbol, selected file, buffer,
   coverage and SHA-256 even if trade-level logging is off. A missing, malformed
   or uncovered CSV stops the calculation. Preserve that log with your export.
6. For the earlier CSV comparison, select CSV mode explicitly and re-run the
   existing **2021–2024 IS** with the actual comparison Inputs
   (including stop pivot 10, target pivot 5, ADX elevation threshold 0,
   ADX decay enabled and EOD 15:45). The other trading Inputs retain the supplied
   C# defaults; entering these comparison values is required. Inspect
   the four rows below, then export trades and reconcile the entire report.

| Session-ending date | Independently reviewed schedule | Expected MC change |
| --- | --- | --- |
| 2021-01-18 | Close 12:00, cutoff 11:55 CT | Former late MC-only entry blocked |
| 2021-09-06 | Close 12:00, cutoff 11:55 CT | Held exposure submits flatten at 11:55, fills next Open |
| 2024-01-15 | Close 12:00, cutoff 11:55 CT | Held exposure submits flatten at 11:55, fills next Open |
| 2024-09-02 | Close 12:00, cutoff 11:55 CT | Former late MC-only entry blocked |

With complete one-minute bars, the next Open is recorded against the 11:56
close-labelled bar and ordinarily occurs around 11:55 CT. Do not compare that
label to a tick execution timestamp as though they were identical. The new AQ
IS report `030f3b33449b43b2b31d1b140be29267` has 486 trades, 28,155.00 gross,
1,934.28 commissions and 26,220.72 net. These are **AQ measured/reference
values**, not a measured result of the new MC signal. Matching them in a fresh
MC export remains the platform qualification step. Do not run new OOS to
resolve an IS calendar discrepancy.

## Data gaps and live automation boundary

The strict scheduled-cutoff guards below describe CSV and fixed-weekday mode
(`UseChartSessionExit=false`). Default chart-session mode delegates the close
to MultiCharts and cannot apply those independent CSV deadlines or coverage
checks. It retains the fixed `EODFlatTime` entry cutoff, but has no independent
scheduled-holiday or missing-liquidation guarantee.

AQ checks pending entries **before** filling them and cancels entries crossing
the cutoff or session boundary. In bar-close MC calculation, a next-bar order
can fill before `CalcBar` observes the next completed bar. The C# signal detects
an observed entry at/after cutoff or in a later session and throws; it also
rejects held exposure crossing the scheduled close, including a late bracket
that has already made the strategy flat. These are **backtest rejection
guards**, not broker-side cancellation or protection against a live fill.
MC's documented [per-bar calculation order](https://www.multicharts.com/trading-software/index.php?title=4.6.6_Calculation_per_Bar)
and [programming guide, section 4.6.9](https://download.multicharts.com/downloads/MultiCharts.NET-ProgrammingGuide-v1.1.pdf)
explain why current-bar signal code cannot undo orders already processed.

The calendar supplies known shortened-session deadlines automatically when
usable bars arrive. It does not discover new closures or supply a wall-clock
watchdog, broker acknowledgement, position reconciliation or outage handling.
An exception stops calculation; it does not guarantee cancellation/liquidation
of broker orders. A separate live execution design would be needed to cover
those cases. This change preserves bar-close timing for backtest comparison;
it has not been qualified for unattended live trading.

For CSV mode, the delivered coverage ends **2026-11-02**. Extend and verify the calendar
before any later session, copy the same version to Windows, and deliberately
reload/recalculate. A running calculation keeps its initial snapshot.

At dataset EOF AQ explicitly closes remaining exposure at the last actual
Close with reason `end_of_data`. MC's end-of-history/report policy must be
matched or excluded from a platform comparison. It is not an early-close fill.
Decimal arithmetic versus MC doubles/ADX, volume provenance and the configured
modeled OHLC path remain platform qualification boundaries; see the current
[execution contract](../docs/multicharts_execution.md).

## Reproduce the compiled calendar comparison

With the .NET 8 SDK available, from the repository root:

```sh
.venv/bin/python tests/review_multicharts_calendar.py \
  --output artifacts/calendar-csharp-review-NEW
```

Use `--dotnet /path/to/dotnet` if it is not on PATH. The check compiles the
**same helper source in the active `.cs` file** with C# 5 syntax, excluding the
MC signal through `AQ_CALENDAR_ONLY`. It needs no MC substitutes or SDK.
It compares every covered date, including ordinary weekdays/weekends, for
15:45 and 15:55 cutoffs, each with buffers 1, 5, 10 and 1440:
**31,672 matching plans** and **126,688 boundary checks**.
Twelve malformed/uncovered/invalid-buffer cases reject in both languages, and
16 symbol-selection probes agree. UTF-8 BOM, quoted
commas, escaped quotes and embedded newlines are accepted. Actual outputs are
`artifacts/calendar-options-csharp-20261102/{build.txt,csharp-plans.csv,verification.json}`.

The compiled helper check does **not** compile the full PowerLanguage signal,
execute an MC backtest or submit a live order. Those require the installed
Windows MC SDK/host and fresh exports. No user's VM was accessed for this work.
