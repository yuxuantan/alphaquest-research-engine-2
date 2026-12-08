# MultiCharts order mirroring implementation status

## December 5 source update: follower quantities

The December 5 source introduced per-strategy/follower Copy leader, Fixed initial quantity
and Multiplier settings, frozen trade mappings, sized exposure reconciliation
and corrections, and version-23 journal persistence with historical 1:1 readers.
The corrected current candidate writes version 24.
See [usage, semantics and reproduction](multicharts_follower_quantities.md).
The initial update was locally verified against the exported Windows SDK.
The corrected v6 candidate subsequently completed the scoped installed-paper
qualification described below; ordinary production studies remain unchanged. The earlier sealed
release and its evidence below remain unchanged and do not qualify new sizing.
The saved local run passed 152 quantity-specific checks, 999 complete reducer
checks, 181 routing checks, 129 qualification guards and 63 Python checks.
Its synthetic 1,000-mapping profile settled 10,000 amendments at p99 2.863 ms,
excluding disk, SDK and broker time. The exact source/build report and profile
are linked in the quantity guide; this is not an installed latency or soak result.

## December 6-8 installed sizing qualification

**Scoped installed-paper qualification is complete.** The controlled source
and five copied strategy adapters were verified against the exact v6 runtime. Its full native
bracket passed at 4/1/2 with six working exits before execution and healthy flat
cleanup. The partial-native case passed its actual cancel-replace path, leaving
1/1/1 with three acknowledged one-contract stops, then closing flat. A stricter
same-ID quantity-reduction check was not exercised by this platform behavior;
its failed coverage receipt is retained, separately from the replacement pass.

The earlier v5 fractional broker-average case remains a saved failure. V6 uses
a bounded captured chart-price context; its SDK tests pass, but that original
fractional/chart-average difference has not been reproduced with the logger.
The current exact package passes 978 Windows SDK checks (340 focused on chart
price context), 147 guards and 12 activation checks. Core checks total 1,158;
14 focused callback/capture Python checks pass. The 31 listed current-build functional
boundaries passed on the dedicated qualification accounts. Production
studies and runtime are unchanged.

The unchanged standalone component completed two hours (0.218% of one CPU core;
private memory +68 KiB after warmup). A separate two-hour read-only connection
observation recorded 369 connected rows and no connection-change notifications.
The v6 installed-host observation completed two hours with 241 samples and
continuous active-desktop coverage. The six-chart process averaged 50.609%
of one core; private memory increased from 331.621 to 402.367 MiB while
additional test contexts were activated. These whole-host figures do not
isolate router overhead or establish a fixed-workload leak rate. The new
101-decision matched callback comparison passed under the declared no-entry interval and concurrent functional
load: baseline p99 1.8590 ms, candidate 1.9854 ms, increase 0.1264 ms against
the approved 1,000 ms limit. The former 5% diagnostic failed (+6.799%) and is
retained separately. Both charts stopped and flushed; their identity-renumbering
close guard and exact completion supplement are retained. Current Windows
synthetic resource gates pass (sustained reducer p99 0.831 ms, dispatch p99
64.010 ms, CPU 8.372% of one core, incremental private commit at most 26.6 MiB).
The separate burst dispatch p99 was 3,068.633 ms. These component results do not
replace installed callback measurements.

Working-order reconnect preserved the three 4/1/2 resting limits. Paper Trader
changed physical generation metadata, so the router isolated both followers
without duplicates. Explicit cancellation and normal-UI zero-fill cancellation
reconciliation completed, with all physical accounts/orders/commands zero.
An initial Resume was refused pending archived physical review. Both later
normal-UI Resume requests succeeded and a fresh all-flat/no-orders/no-commands
boundary verified explicit recovery. No history was discarded or guard bypassed.
This qualifies cancellation review and recovery, not automatic rebinding after
physical generation changes. Copy leader,
frozen policy, partial targets and reversal also passed on v6. See the current
checkpoint in the [installed qualification log](multicharts_installed_quantity_qualification.md).
These scopes do not certify real Rithmic orders or
forced reconnect recovery on the shared connection.

V6 subsequently passed all nine priced-order boundaries and the fresh 2/1/1
denominator check. Its named bracket passed with six exits observed working
before target fills, exact 4/1/2 executions and healthy flat cleanup. Explicit
missed-entry Skip and Join subsequently passed, with the temporary Join allowance
restored. Manual primary close left both followers untouched; explicit cleanup
and attribution also passed, with all physical accounts/orders/commands zero.
All 31 listed current-build functional boundary receipts pass. The matched
timing assessment and final safe-close audit also passed. Qualification host
11220 closed without saving at 05:55 SGT December 8, all physical accounts
flat and no working orders/commands. Original Live/Paper/StudyServer/TradingServer
identities and priorities were preserved, the saved test workspace is unchanged,
and no qualification task remains running or scheduled for a future run.
Production installation and real-provider orders were not performed. See the
current installed qualification checkpoint.

The [December 8 targeted live-readiness checks](multicharts_live_readiness_checks.md)
subsequently passed 12 activation and 340 synthetic native-price checks against
the exact staged production DLL on the installed Windows CLR. All six SDK
identities matched and ordinary processes were preserved. Cutover assets are
prepared, but production installation, provider execution/recovery and the
original installed fractional-average reproduction remain incomplete. These
standalone checks do not extend the dedicated Paper Trader qualification to
live Lucid/Rithmic trading.

The following paragraphs retain earlier qualification checkpoints; they do not
qualify the current runtime.

All three priced kinds passed the installed
4/1/2 → 2/0/1 → unfilled withdrawal sequence, including fresh episode sizing.
Named brackets passed with six working exits before target fills and flat cleanup.
The native bracket physically closed all accounts, but a late authored target
acknowledgement after its peer stop filled was misclassified as external. Its
terminal health gate failed; that evidence is retained as a failure.

The v5 correction requires exact mapped order/OCO identity and recorded owned
peer fills before accepting such a late native acknowledgement. The regression
failed before the fix. Windows SDK checks now pass 638, with 1,158 core checks,
147 qualification guards and 12 activation checks. The qualification-only v5
runtime/sources were installed at 01:01 SGT December 8 after a verified stopped
backup. Editor binding and installed native retest are next. The previous host
is safely closed with paper accounts flat and no working orders. Production
studies remain unchanged. Current-build installed resource observation, matched
101-decision callback comparison and the remaining functional cases are pending.
See the [dated installed qualification log](multicharts_installed_quantity_qualification.md).

The following paragraphs retain earlier qualification checkpoints; their completed
observations and passes do not qualify a later changed runtime.

The qualification-only runtime is now installed and its binding to the controlled
source and all five copied adapters was verified against the exact VPS SDK.
Windows adapter, quantity, reducer, crash, load and GC results are recorded in
the [installed qualification log](multicharts_installed_quantity_qualification.md).
The two-hour component, installed-process and read-only provider observations
completed. The matched comparison is inconclusive: one of the candidate's 101
declared decisions is missing from its trace. Installed sizing save/reopen
subsequently passed with independent journal and native-inventory checks.
Paper order testing resumed after the user reconnected the Windows desktop.
The Copy-leader case passed with entries/exits 2/2/2. The unequal-size named
bracket case reached its physical exit boundary: entries 4/1/2, all six exits working before target
execution, exact target fills, cancelled sibling stops and flat accounts.
The held-policy/partial-exit case also passed: future edits left the open trade
unchanged, partial fills left 2/2/1, no tranche repeated, and the remainder closed.
The new-episode/reversal case also passed: edited settings produced 2/1/3,
new short episodes reached -1/-1/-1, then all accounts closed flat. Five groups,
requalification of the affected bracket, the complete matched timing rerun,
final-build two-hour observation and safe-close audit remain. The ordinary production Function
and the sealed release are unchanged. See the qualification log for the last
confirmed test state and the distinction between observation and order testing.

## Previously qualified December 4 release

The revised M0–M8 implementation and dedicated Paper Trader qualification are
complete for the scope below. The production bundle is
[alphaquest-multicharts-router-release-20261204-v2.zip](../build/vps-qualification/alphaquest-multicharts-router-release-20261204-v2.zip).
The selected build is `revised-persistent-qualified-release-20261204`.
Its production runtime is `AQOrderMirrorRuntime_9df5b478f538.dll`,
SHA-256 `6503a8c95cefe371279cee5717772dd8e21e322b9b007be6d780aa8a7bf25f5d`.
Production transmission requires explicit opt-in, preview off, a saved nonzero
`MultiAccountInstanceId`, a qualified contract/profile and reconciled route state.
No live-account installation or real-broker orders were performed.

Scope clarification recorded December 5, 2026: this release mirrors the leader's
strategy orders, not independent per-account strategy decisions. A leader-side
entry restriction can therefore block followers that would otherwise qualify.
Shared strategy ledgers provide visibility and exposure reconciliation, but the
redesigned mode has no configurable account-wide entry admission, one-trade rule
or follower-specific DLL controller. These limits do not change the historical
mirroring qualification results. See
[leader dependence and account policy limits](multicharts_order_mirroring_release.md#limits-leader-dependence-and-account-policies).

The final persistence check recovered the exact assigned copy ID
`a98f958d6b2a4fcb9f1ba364f4ee415d`. Its native input and the owner's original ID
survived close/reopen. The owner restored picker selections A+B from the existing
journal while its input fallback remained A; the copy retained A. All Auto Trading,
arming and transmission switches stayed off. Independent paper order histories
were unchanged, exposure and working orders were zero, and the complete reviewed
journal windows contained no broker commands. The ordinary study source is
restored and the dedicated workspace is closed. Save, Verify and Restore passed
for all 149 final stopped journal/history files.

The final build passed 181 routing checks, 847 reducer checks, 307 Windows SDK
adapter checks, 129 qualification guards and all 15 Windows command crash
boundaries. Twelve isolated Windows production controls verify default-off
activation, preview precedence and rejection of missing/mismatched durable IDs
before native SDK access. The focused Python capture/qualification checks passed
63 cases. The compilation report's `host_attribution_verified=false` and
`paper_execution_verified=false` fields describe that standalone compile tool;
the separate sealed installed evidence establishes the qualification scope.

| Revised release criterion | Saved result |
| --- | --- |
| 101 matched completed-bar decisions; p99 increase <=1,000 ms | Candidate 2.1155 ms, baseline 2.5143 ms; increase -0.3988 ms; pass |
| Sustained 100 changes/s, 1,000 mappings | Reducer p99 1.388 ms, eligible dispatch p99 64.901 ms, CPU 6.58% of one core; pass |
| Incremental active private commit | Upper bound 27,660,288 bytes; pass |
| GC suspension | p99/max 6.4458 ms |
| Two-hour retention | 7,200.030 seconds, 121 samples, stable membership and bounded memory; pass |
| Burst 1,000 changes/s | All mappings settled; dispatch p99 3,092.114 ms, outside the sustained latency envelope |

The callback interval measured the earlier selected candidate. The final changes
are limited to startup identity/selection restoration, stopped-picker saving,
operator instructions and explicit activation. Its active `ServiceMirror` source
is unchanged; the standalone engine workload is byte-identical. The exact
[reviewed source policy](../scripts/multicharts_router_release_source_policy.json)
and [patch](../scripts/multicharts_router_release_changes.patch) document this
component reuse. Retention also preserves its original measured executable and
reviewed retirement-path lineage; the final full DLL is not claimed to have run
the earlier two-hour observation. The installed persistence candidate and final
build have identical runtime source, SDK inputs and all 1,410 managed methods;
their differing DLL hashes/MVIDs are retained separately.

The [paper matrix archive](../build/vps-qualification/revised-qualified-paper-review-20261204.zip)
reproduced all nine commands from clean extraction, including scripted resting
brackets, unequal overlap, combined reversal, independent observer transfer,
bounded correction, callback assessment, retention and resource checks.
The [installed persistence archive](../build/vps-qualification/revised-persistence-review-20261204.zip)
also replayed successfully from clean extraction. It preserves the initial
unpinned-reopen failure and the successful explicit native-pin/journal repair.
Earlier immutable archives supply all-five adapter, priced amendment, manual
intervention, reconnect, missed-entry and overlapping-close evidence with their
original identities and verdicts. All are included in the release package.

The declared provider scope is dedicated Paper Trader on MNQZ6. GTD is rejected
before follower dispatch on this profile; accepted working/natural GTD expiry
and Lucid/Rithmic live semantics are not certified. Independent accounts can fill
at different times/prices. Combined reversals can use separate close/open
physical orders for their logical legs. The measured 1,000-changes/s burst is
outside the sub-100-ms dispatch envelope. Use one signal per chart for the
qualified native-exit/reversal path.

[Deployment and recovery guide](multicharts_order_mirroring_release.md) ·
[Clean paper replay](../build/vps-qualification/revised-qualified-paper-review-20261204.reproduced.json) ·
[Clean persistence replay](../build/vps-qualification/revised-copy-recovery-retry-20261204/verified-clean-copy-review.json) ·
[Final stopped-state review](../build/vps-qualification/revised-stopped-state-review-20261204.zip)

## Revised M0–M8 closure

The implementation and dedicated Paper Trader qualification are complete for the declared scope. The release remains an explicit opt-in; no real-account installation or orders are part of this qualification.

| Stage | Completed evidence |
| --- | --- |
| M0 | Installed SDK export and compilation, source attribution and manual edit/cancel/close observations, native exits and physical identities. |
| M1 | Stable persisted strategy/trade/order identities, revision sets and deterministic duplicate/out-of-order handling. |
| M2 | Shared runtime/coordinator, atomic profile dispatch and independent observer transfer while the original source is disabled. |
| M3 | Market/limit/stop/supported stop-limit lifecycle, priced amendments/withdrawals, partial execution and account-local OCO; unsupported GTD rejected. |
| M4 | All five actual strategy adapters completed installed paper round trips; manual leader actions excluded. |
| M5 | Unequal opposing strategies, independent exits, combined reversal, optional SL/TP and one bounded automatic named-exit correction. |
| M6 | Journal and physical-history recovery, archived combined reversal, 15 command crash boundaries, explicit missed-entry Join/Skip, affected-follower isolation. |
| M7 | Installed picker/settings/audit controls and actual duplicate-ID assignment with exact assigned identity retained through its native input across workspace save/reopen, plus journal-restored picker selections; no commands sent. |
| M8 | 101 matched chart decisions, sustained/idle/burst/GC workload review, completed two-hour retention run, source/SDK/DLL lineage, clean package replay and stopped-state recovery instructions. |

The original A–F checklist is closed for this scope. The declared provider and workload limits below remain part of the release; the older historical open-item tables are preserved rather than retroactively rewritten.


## Historical checkpoints before the persistence retest

The checkpoints below retain their original open items and verdicts.

Qualification resumed at the user's request on December 4. The selected installed
candidate is `build/vps-qualification/revised-mode-final-20261204`. The remaining
101-decision callback comparison runs from 19:00 through 20:40 UTC, with host
counters through 20:42 and guarded flat shutdown/collection afterward. The
production transmitter gate remains disabled pending its result and final release
packaging. No real-broker orders have been sent by qualification.

The revised functional cases have passed: four-contract resting named brackets,
partial target execution and OCO settlement, unequal opposing strategy ledgers,
combined reversal/native exits, archived reversal recovery, stopped-source
observer transfer and one bounded automatic market correction. The completed
two-hour retention assessment and measured standalone resource workload have
verified component/executable reuse for this candidate. Installed SDK checks
passed 307 assertions, the reducer 847, routing 172 and qualification guards 129;
all 15 Windows command crash boundaries passed.

The [functional review archive](../build/vps-qualification/revised-functional-review-20261204.zip)
reproduced all eight included commands from a clean extraction. That archive is
a functional evidence package, not the final production release verdict. Its
physical cases retain their original runtime identities. The final comparison
and explicit production activation are still outstanding. The evidence audit
also found that the forced duplicate-identity operator action had only been
staged. That stopped, non-transmitting UI case must run after the comparison;
the ordinary native-copy result alone does not close it.
[Clean reproduction](../build/vps-qualification/revised-functional-review-20261204.reproduced.json) ·
[Deployment and recovery guide](multicharts_order_mirroring_release.md)

The user approved revised release criteria on December 4. Primary chart callback
p99 may increase by <=1,000 ms over its matched baseline. This latest allowance
is interpreted as replacing the previous 10 ms total and 2 ms increase limits.
Retention observation is two hours. The [current remaining-work checklist](multicharts_order_mirroring_plan.md#14-user-approved-latency-and-retention-revision)
supersedes earlier 5% and eight-hour requirements in this historical status log.
The new completed two-hour run supersedes the earlier interrupted interval for
the current retention assessment. The measured executable and compatible
components are identified separately. Historical verdicts are retained.

Qualification was safely paused on December 4 at the user's request. The
previously listed waiting controllers and future soak launches were stopped or
disabled. Dated reservations below are historical and require fresh preflight
and scheduling before reuse. The [remaining-work reassessment](multicharts_order_mirroring_plan.md#13-december-4-reassessment-of-remaining-qualification)
consolidates the next tests into one candidate and seven work packets, including
scripted paper entries for the VWAP order lifecycle. It does not mark pending
installed cases as passing or change historical results.
[Verified Windows pause](../build/vps-qualification/paper-fast-verification-20261204/verified-windows-qualification-paused.json)

### Historical checkpoint before the revised scripted retests

The following December 4 checkpoint and stage table retain their original open
items. The latest dated sections and current header supersede those statuses.

Updated December 4, 2026. The nine-stage implementation is **incomplete**. The
production transmitter is disabled. All five actual signals have completed
matched paper round trips. Overnight Bias ORB and its follower both exited the
corrected trade through their mapped stops. The stricter resting-bracket case,
reconnect with working orders, reversal and full resource qualification remain
open. An explicit price-bounded Join has a verified paper fill.

Evidence links under `build/vps-qualification` refer to local qualification
outputs. A fresh checkout contains the source and verification scripts. The
captured journals, binaries and paper workspaces are kept with the local
qualification package.

## December 4 bounded automatic exit correction

The dedicated named-target correction case passed. With one long contract on
leader and both followers, the scripted strategy submitted a marketable `Long TP`
limit at 26,000 and no stop. A qualification-only hook withheld that exact target
only on follower A before command preparation. The hook is absent from the release
runtime. Follower B retained the strategy's limit with automatic corrections off.

Leader target 392 and follower B target 393 filled. Follower A exited through one
automatic market correction, order 394. Both policies were saved and independently
verified from the journal before entry. A allowed exit corrections with zero grace,
30,000 ms maximum age, eight-tick maximum adverse deviation, 1,000 ms quote age and
10,000 ms acknowledgement timeout. B retained both correction switches off.
The recorded check used a 218.1361 ms-old quote, and recorded slippage was four
ticks. All three accounts ended flat; no working orders or commands remained.
The normal engine still required attributable leader execution, fresh quotes,
correct exposure and its saved bounds. No protection order was invented.
[Correction receipt](../build/vps-qualification/revised-named-correction-case-20261204/verified-automatic-named-exit-correction.json)

## December 4 independent observer transfer

The installed archive-fix runtime passed the dedicated working-order transfer.
Source A initially owned one leader limit (383) and its follower copy (384), both
one-contract buys at 26,000 with no fills. Source B was then enabled as standby.
Source A was stopped with its leader limit explicitly retained and its study
was disabled. Source B copied its own one-contract entry and exit on the same
follower while both original physical limits retained their identities and terms.
The new observer then recorded the exact cancellation of follower order 384.
Leader cleanup cancelled only order 383. All three dedicated accounts ended
flat with no working orders or commands.

Source A's entire callback-log inventory and latest-file checksum stayed
unchanged from 18:10:06 through 18:25:16 UTC. Its former callback therefore did
not service the tested fills or cancellation. The source-stop warning's older
accessibility helper rejected the current row structure; a reviewed exact visual
selection retained the order with “Remember my decision” off. The rejected
cleanup filename was corrected before its worker could open an SDK connection.
[Independent transfer receipt](../build/vps-qualification/revised-pump-transfer-20261204/verified-independent-owner-transfer.json)

## December 4 explicit release activation interface

The production signals now expose `MultiAccountOrderMirroring`, default false.
It requests the strategy-scoped router without changing existing chart defaults.
`MultiAccountMirrorPreview=true` always retains observation-only behavior, even
when the new input is true. Six focused gating checks cover an absent source, defaults, explicit
opt-in, preview precedence and removal of permission. The production qualification
gate is still disabled while the remaining installed cases finish.

`revised-mode-final-20261204` compiles against the installed SDK and
passes 172 routing checks, 847 reducer checks, 307 Windows SDK adapter checks and
all 15 Windows crash boundaries. Its standalone resource executable is byte
identical to the measured archive-fix candidate; reuse is recorded separately.
The final installed comparison will exercise the new input with preview false.

## December 4 archived combined-reversal recovery

A later reload exposed a distinct recovery defect: physical source order 374
closed one contract and opened two in the opposite direction, but its two
retired logical owners were rejected as ambiguous. All dedicated accounts were
flat and no next entry was sent. The original archive bytes and failure remain
in `revised-archive-reversal-20261204`.

The lookup now permits only a mutually authored market reversal pair with the
same physical fingerprint and compatible accepted terms and total quantity.
Follower physical ownership stays singular. The SDK archive reviewer compares
the cumulative physical fill against both logical legs and the retained aggregate
fill value. Unchanged terminal pairs stay cold; changed pairs restore opening
before closing for isolated review, without new orders.

The new SDK regression failed against the preceding code with the original
ambiguity error and passed with the fix. Exact recorded order 374 and both
checksummed archive files also replayed successfully: no restored trades,
isolation or commands. The selected candidate is
`revised-archive-reversal-release-20261204`; installed Windows fixtures passed
847 reducer checks, 307 SDK adapter checks and all 15 crash boundaries. Its
installed reload, owner-transfer case and final callback comparison are pending.
The installed candidate runtime is `AQMirrorQualificationRuntime_1e250fbc09c8.dll`
(SHA-256 `657ce76be418e21435aeec67c18f58979330f4cae8236c96810f8957443d5f81`),
with function/source/all-five compiled module `1971df08-dfc7-4553-81e8-46c1f102058a`.
The final-build standalone workload passed all resource limits: at 100 changes/s
and 1,000 mapped orders, reducer p99 was 1.388 ms, dispatch p99 64.901 ms and
CPU 6.58% of one core. Incremental private commit was bounded by 27,660,288
bytes; GC p99/max was 6.4458 ms. The 1,000-changes/s burst settled every mapping
without paused routes or pending commands, with dispatch p99 3,092.114 ms;
that burst rate is outside the low-latency envelope.

The completed two-hour settlement-retirement measurements are reused only for
the unchanged workload, retirement write path, queue/cache lifetimes and persisted
layout. The changed archive-lookup branch has separate regression and recorded
replay evidence; the new build is not described as having its own measured
two-hour run. See
[component lineage](../build/vps-qualification/revised-archive-reversal-release-20261204/verified-retention-component-lineage.json).

## December 4 scripted release retest

The current installed candidate is
`build/vps-qualification/revised-oco-coalesced-release-20261204`.
Its dedicated paper runtime is `AQMirrorQualificationRuntime_19779c512c7d.dll`
(SHA-256 `94e5208e5b2b0eb09bf0eefa41d5ab2280397ade917ac98b28edb7bdcf7c3ff4`).
Installed binding checks identify the function and all five signals using that
runtime. No production transmitter has been enabled.

The first scripted four-contract run physically settled the leader and both
followers through named limit targets, with both exits working before execution.
However, both routes isolated during coalesced target fills and OCO stop-size
reductions. That run is an operational failure even though all accounts ended
flat. The failure capture is retained in
`revised-release-evidence-20261204/oco-coalesced-failure.json`.

The reducer now consumes confirmed sibling-fill credit by the actual OCO
quantity reduction. It retains unused credit for subsequent coalesced updates.
Price, group, ownership and cumulative-fill checks remain in force. A red/green
regression fails against the exact earlier core and passes against the fix.
The fixed Windows build passes 847 reducer checks, 301 installed-SDK fixture
checks, 129 qualification guards and all 15 synthetic broker crash boundaries.
The installed retest retains the original strategy IDs and durable journal;
recovery requires explicit operator Resume before further test entries.

The fixed installed retest passed after an explicit recovery of a separate
primary-identity availability pause. Leader entry 355 and follower entries
356/357 each filled four. Both named exits were acknowledged working on all
three accounts for a common 116.842-second interval before the first target
fill. Leader target 358 and follower targets 361/363 filled four; stops
359/360/362 cancelled unfilled. The SDK observer recorded an intermediate
three-contract fill on follower A target 363. Both follower routes remained
unpaused through target settlement, then retired all hot trades/tickets.
[Working brackets](../build/vps-qualification/revised-oco-retest-20261204/verified-named-working.json) ·
[Target settlement](../build/vps-qualification/revised-oco-retest-20261204/verified-named-target.json) ·
[Retirement](../build/vps-qualification/revised-oco-retest-20261204/verified-target-retirement.json)

The fixed standalone executable also completed its predeclared idle,
sustained/sustained/burst series at Normal priority. The first sustained result
had reducer p99 1.040 ms, event-to-dispatch p99 64.034 ms and CPU 6.932% of
one core. Idle CPU was 0.078%. The separately traced workload had an upper
bound of 23.59 MiB incremental private commit and maximum/p99 GC pause
8.2901 ms. All declared idle/sustained/memory targets passed. At 1,000
source changes per second the burst drained all 1,000 mappings with zero
pending commands, but dispatch p99 was 3,117.553 ms and CPU 29.531% of one
core. This is a burst capacity limitation, not a sustained-target pass.
[Fixed-build resource verification](../build/vps-qualification/revised-oco-coalesced-release-20261204/verified-windows-behavior.json)

The completed retention run covers 7,200.030 seconds and 121 authenticated
samples, with 1,200 settled ledgers and 990 active tickets. Peak private commit
above startup was 17,305,600 bytes. First- and last-quarter private-memory
medians were both 33,181,696 bytes, and final CPU averaged 0.206% of one core.
The measured executable and reviewed retention-component reuse are separately
identified in the receipt.
[Completed two-hour evidence](../build/vps-qualification/revised-release-evidence-20261204/verified-completed-two-hour-retention.json)

The installed unequal opposing-source test also passed on the fixed build.
Source A held four long and source B held two short on the same follower A.
The follower progressed +4, +2, -2 and zero as each source entered and exited.
Each boundary independently checks both strategy ledgers and all three physical
account inventories, with no pending commands and both active routes unpaused.
[Unequal opposing-source evidence](../build/vps-qualification/revised-shared-native-20261204/verified-unequal-opposing-overlap.json)

The two-hour standalone run used the first scripted executable and completed
at 17:14 UTC. Its retention components and settlement workload are byte-identical
to the fixed build, with the core delta reviewed and pinned in
`verified-retention-component-lineage.json`. Any reuse will explicitly identify
the measured executable and compatible components rather than claim that the
fixed executable itself ran for two hours. The retention verdict is complete; installed timing remains open.

## Stage boundaries

| Stage | Implementation and observed evidence | Open qualification |
| --- | --- | --- |
| M0 | Compiled against the installed SDK. Paper captures cover source attribution, manual Close Position with its cancellation cascade, individual limit edit/cancel/reissue, native SL/TP and session exit. A manual edit to native target 264 left both followers' working orders intact. Stop, limit and stop-limit quantity changes from one to two reached both paper followers. Independent captures recorded intermediate partial fills on a follower entry and the combined leader reversal. | Remaining contract and host-baseline cases |
| M1 | Versioned authored sets, reducer and replacement histories. Installed Relative Strength reopened its pinned identity and original episode. A duplicate paper chart ID was rejected with the original route intact. With a distinct ID, the repaired copy and original independently registered the same paper follower | The unpinned copy recovery control is tracked under M7 |
| M2 | Private host-thread SDK context, complete-scope feed, atomic profile bindings, installed all-stopped reload/baseline and SDK-fixture recovery of a new native exit after the source stops | Installed late-fill and native-child handoff, pump transfer and gap recovery |
| M3 | Coupled paper market round trip, stop/limit/stop-limit amendments/withdrawals, native pair-to-single replacement and SL/TP exits. The installed GTC limit and both follower copies have matching accepted terms. Direct SDK evidence shows a GTD stop-limit amendment and the retained expiry in its terminal history. The installed router reconciled a partial follower entry from zero to one to two contracts on one physical order. | Working strategy-authored GTD expiry on both followers, natural expiration, broker TIF replacements, and competing fill/cancel/OCO events |
| M4 | Five installed Study Editor bindings and matched paper round trips. Twin replaced a native stop with a named stop. VWAP exited through both a stop and a target in separate trades. On the target trade, the follower exited before it placed a stop. Corrected ORB sent the follower exit pair before the leader stop filled and cancelled the unused target after the follower stop filled. Controlled manual leader closes and limit edits and cancellations were excluded. | Both ORB brackets acknowledged working before the first exit, combined market reversal attribution and remaining native manual-intervention cases, and a VWAP TP with both exits resting before the fill. The November 30 four-contract incident has a separate reducer regression. |
| M5 | Same-side and opposing paper sources shared a follower. Actual VWAP and Twin exits took that follower from two contracts to one to flat. The recovery inspector reproduced all three inventories. Windows fixtures distinguish an unexplained size change from a delayed peer fill. An explicit bounded Join filled on Paper Trader. | Automatic policy-driven market correction on Paper Trader and physical partial/early-fill races. |
| M6 | Durable command barriers, 15 Windows synthetic-broker process-kill boundaries, installed cleanup-fill allocation/detachment, blocked Resume, explicit Skip, healthy-follower continuity, and two expired Join approvals. A price-bounded Join filled and the flat routes resumed after a native reconnect. A working-order reconnect changed the order fingerprints and isolated both routes. The installed cancellation review recorded both rebuilt zero-fill cancellations and kept both routes paused. A separate fresh SDK session confirmed the exact three terminal orders. | Ownership of rebuilt orders that remain working, installed late-fill and pump handoff |
| M7 | Installed picker/settings, fill allocation, order/exposure status and route audit. Follower A independently adopted a new native bracket revision. Follower B rejected a superseded confirmation, then accepted the current revision through the installed dialog. Native Copy Window gave the stopped unpinned VWAP copy a distinct observation-only identity and retained the original's route. | Installed duplicate-identity recovery through the operator controls |
| M8 | Frozen paper packages, independent paper replays, standalone soaks on earlier builds and paired installed chart measurements. Both the reconnect and GTD-admission builds passed all three sustained targets with 1,000 mappings at the trading process's Normal priority. The recovery inspector found both settled native targets in the archived strategy ledgers. | Remaining paper cases, the final build's eight-hour retention evidence, and primary-chart timing. Below Normal sustained runs exceeded the 2 ms reducer limit. Three completed ordinary chart comparisons exceeded the 5% latency limit. |

## Required scenario evidence

The [plan's scenario matrix](multicharts_order_mirroring_plan.md#11-required-scenario-matrix)
maps to the checks below. Paper captures retain their original runtime identity.
The latest build's Windows fixtures and archived replays cover the behavior
stated in each result. A reservation identifies an installed case still pending.

| Required case | Evidence and remaining scope |
| --- | --- |
| Market entry with no SL/TP | Paper Trader recorded one contract on all three accounts, an authored market close and zero priced exits. [Order and ledger checks](../build/vps-qualification/coupled-lifecycles-20261202-0603/verified.json) |
| Limit, stop and stop-limit entry terms | Earlier paper runs recorded matched GTC types, quantities and prices on both followers. The exact build's Paper Trader capability probe refused GTD before dispatch. A capable simulator is still needed for an accepted strategy GTD and natural expiry. [Captured lifecycles](../build/vps-qualification/coupled-lifecycles-20261202-0603/verified.json) · [Installed preflight](../build/vps-qualification/gtd-admission-verified-20261204/installed-preflight/verified-installed-gtd-admission.json) |
| Strategy price and quantity amendment | Paper Trader confirmed both followers' working revisions for each priced order type. The installed SDK fixture covers cancel-and-replace with late fills during a partial amendment. That race still needs a physical occurrence. [Limit amendment](../build/vps-qualification/paper-coupled-amendment-timings-20261204/limit.verified.json) · [Stop amendment](../build/vps-qualification/paper-coupled-amendment-timings-20261204/stop.verified.json) · [Stop-limit amendment](../build/vps-qualification/paper-coupled-amendment-timings-20261204/stop-limit.verified.json) · [Partial amendment fixture](../build/vps-qualification/follower-partial-amendment-20261204/verified-windows-partial-amendment.json) |
| Manual leader edit or cancel | Recorded manual edits and cancellations retained their original follower orders. The portable review includes the manual limit edit and separate Twin cancellation, and the native review reproduces independent adoption decisions after a manual target edit. [Current package replays](../build/vps-qualification/paper-review-gtd-admission-installed-evidence-20261204.zip) · [Native intervention review](../build/vps-qualification/paper-review-native-interventions-20261203.zip) |
| Manual leader Close Position | Both follower positions and original brackets remained working. All 14 durable records through the intervention contain zero follower commands or receipts. [Independent command audit](../build/vps-qualification/manual-close-command-window-20261204/verified-clean-extraction.json) |
| Strategy SL/TP appears later | The Noise capture ties both physical exits to the same authored trade after the entry. The stricter VWAP target and ORB stop checks require both follower exits acknowledged working before the leader fills. [Noise working bracket](../build/vps-qualification/native-noise-primary-afternoon-host-20261202/working-verified.json) · [Noise authored replay](../build/vps-qualification/native-noise-primary-afternoon-host-20261202/native-working-replay.json) |
| Strategy removes an optional SL/TP | Paper Trader cancelled both native pairs and acknowledged the replacement standalone stops at the original price with no new target. The old journal is missing two ordinals. [Independent physical chronology](../build/vps-qualification/optional-native-peer-withdrawal-20261204/verified-optional-native-peer-withdrawal.json) |
| Leader stop or target fills | Earlier VWAP and ORB captures cover matched physical fills. The bounded automatic exit correction has fixture evidence and an installed held-target trial pending. A physical partial leader SL/TP fill remains unverified. [Leader-first stop](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/observed-201502665343-verified-leader-first-stop.json) · [Scheduled held-target trial](../build/vps-qualification/paper-withheld-target-armed-20261204/verified-held-target-trial-reservation.json) |
| Partial entry, cancellation and late fill | A physical follower entry progressed from zero to one to two contracts on the same ID. The Windows adapter fixtures cover intervening and late fills across cancellation and replacement. A combined physical race remains open. [Installed partial fills](../build/vps-qualification/paper-partial-fill-census-20261203/verified-installed-partial-fills.json) · [Partial-cancel reservation](../build/vps-qualification/paper-partial-cancel-reconnect-20261208/verified-partial-cancel-reservation.json) |
| Follower fills or exits first | Reducer fixtures cover early execution and a fresh divergence window without duplicate entry. The captured leader-first trial confirms the opposite chronology. A verified first-follower case covering the divergence and its eventual settlement remains open. [Reducer fixtures](../tests/multicharts_order_mirroring/Program.cs) |
| A long four, B short two, then A exits | The reducer fixture verifies +4 and −2 exposure and A's full four-contract close. Paper Trader verified independent closes with one contract on each side. The unequal-size installed case is reserved. [Installed close audit](../build/vps-qualification/shared-follower-close-windows-20261204/verified-clean-extraction.json) · [Unequal-size reservation](../build/vps-qualification/paper-unequal-overlap-20261208/verified-trial-reservation.json) |
| Both OCO sides fill | Reducer fixtures independently execute both leader legs and both follower legs and check attribution and correction policy. An installed two-leg fill remains unverified. [Both-leg fixture cases](../tests/multicharts_order_mirroring/Program.cs#L828) |
| Duplicate or reordered observations | Reducer and installed SDK fixtures check repeated callbacks, cumulative fill watermarks, out-of-order OCO evidence and mapped replacement fills. [Latest Windows fixture result](../build/vps-qualification/gtd-admission-verified-20261204/verified-windows-gtd-admission.json) |
| Disconnect with Saved or deleted orders | Installed reconnect audit covers rebuilt working and cancelled copies with unchanged numeric IDs, changed physical fingerprints and zero follower commands. A separate capture kept the Saved leader order unresolved. Installed ownership transfer with working orders remains pending. [Reconnect command audit](../build/vps-qualification/working-reconnect-complete-command-audit-20261204/verified-reconnect-command-absence.json) · [Saved order evidence](../build/vps-qualification/paper-stopped-cancellation-review-20261204/verified-saved-leader-after-open.json) |
| Crash after broker acceptance | The exact Windows build passed all 15 synthetic-broker process-crash points for place, modify and cancel, with durable recovery and no blind retry. [Crash boundary report](../build/vps-qualification/gtd-admission-verified-20261204/verified-windows-process-crashes.json) |
| Missed entry after reconnect | Earlier installed captures prove a bounded Join fill, Skip and expired Join with no commands, plus independent operator review of the affected routes. The reducer persists decisions through restart. [Durable command and recovery review](../build/vps-qualification/paper-review-missed-entry-command-history-20261204.zip) |
| Rejection or journal/queue failure | Installed intervention and reconnect captures isolate the affected followers. Separate Windows synthetic overload evidence proves blocked dispatch, retention of uncertain submissions and continued fill reconciliation. [Installed reconnect audit](../build/vps-qualification/working-reconnect-complete-command-audit-20261204/verified-reconnect-command-absence.json) · [Windows overload receipt](../build/vps-qualification/reconnect-journal-overload-20261204/verified-windows-overload.json) |
| Native exit replaced by named exit | The installed Twin replay preserves linkage through its native-to-named stop sequence. [Five-signal installed captures and replay](../build/vps-qualification/paper-review-gtd-admission-installed-evidence-20261204.zip) |
| Session close or reversal | Paper Trader proved the native session close with matching one-contract fills. A prior combined reversal left followers long. The corrected reducer handles the actual leader fill with synthetic follower acknowledgements. The joint reversal and native-exit retest remains scheduled. [Native session close](../build/vps-qualification/controlled-native-session-close-20261202/session-close-result.json) · [Scheduled reversal](../build/vps-qualification/paper-combined-native-single-source-armed-20261204/verified-reversal-reservation.json) |
| November 30 VWAP regression | Windows reproduced the 23 checks for the supplied log, including exactly four attributable contracts with eligible correction, disabled or out-of-price correction and excluded manual close. [Incident result](../build/vps-qualification/gtd-admission-verified-20261204/verified-windows-november-incident.json) |

The Twin closing orders 254 and 255 illustrate the distinction between observer
timestamps and router behavior. The independent follower observer timestamped
its fill 1 ms before the leader observer. The durable replay applied the leader
fill at sequence 1911 and the follower fill at 1914. This capture proves matched
settlement and leaves the follower-first divergence case open.
[Archived Twin order attribution](../build/vps-qualification/evening-runtime-observed-signals-20261203/twin/observed-025534077563-signal-orders.json) · [Replay with durable sequence](../build/vps-qualification/paper-review-gtd-admission-installed-evidence-20261204.zip)

## December 4 evidence

An earlier one-contract VWAP paper workspace passed saved-layout verification.
Its reserved activation is 12:30–12:48 UTC, with a 12:55 UTC entry boundary and
13:45 UTC flatten boundary. It uses the same runtime and requires both leader
and follower brackets to be observed working before the target fill. The VPS
SSH connection timed out before staging. The original 14:35 UTC controller
remains in place. Independently, the local SDK build, all 59 capture tests and
34 archived-evidence commands completed without waiting for either window.
[Earlier workspace verification](../build/vps-qualification/paper-vwap-early-resting-target-20261204/verified-early-case.json) · [Archived evidence verification](../build/vps-qualification/quick-paper-preflight-20261204/verified-clean-installed-evidence-review.json)

SSH access returned at 13:09 UTC. The stopped VWAP observer's last callback
preceded the VPS desktop disconnect by less than three seconds. The exact
workspace and flat paper account inventories remained readable. After Windows
App reconnected, fresh callbacks returned with the same module, all three
accounts flat, and zero pending commands. The 14:35 UTC activation reservation
remains in place.
[Stale observer and paper inventory](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/ssh-restored-preflight-20261204.json) · [Reconnected preflight](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/verified-rdp-restored-paper-preflight.json)

The settlement verifier now requires the terminal Windows UTC sample to cover
the declared duration from the recorded process start. It also rejects
non-finite elapsed counters. Twelve completed eight-hour captures reproduced
under this check, as did the latest build's one-minute smoke test. The latest
build's eight-hour reservation still needs its own terminal capture.
[Archived duration audit](../build/vps-qualification/retention-clock-validation-20261204/verified-full-utc-duration-20261204.json) · [Exact build reservation](../build/vps-qualification/gtd-admission-verified-20261204/soak-123cbd8116bb/verified-reservation.json)

Both selected **Reconcile cancelled entries** confirmations completed in the
stopped workspace. Follower B and then follower A each recorded its exact
rebuilt cancellation fingerprints in the router journal and stayed paused. The
peer route was unchanged through each confirmation. The journal recorded no
broker commands and all three account positions remained flat. The chart
observer still showed the original leader generation as Saved. The installed
review's accepted fingerprints matched the independently recorded terminal
generation from the previous workspace. A fresh SDK context then independently
confirmed the three exact rebuilt orders cancelled with zero fills, no working
orders and no positions across all 282 paper order rows. All six saved chart
Auto Trading switches and the paper transmission inputs were off. The dedicated
workspace closed flat, and the next case made and verified a 67-file router
backup before changing its paper assembly reference.
[Installed operator reviews](../build/vps-qualification/paper-stopped-cancellation-review-20261204/verified-installed-rebuilt-cancellations.json) · [Fresh SDK terminal inventory](../build/vps-qualification/paper-stopped-cancellation-review-20261204/stopped.json) · [Workspace closure](../build/vps-qualification/paper-stopped-cancellation-review-20261204/closed-paper-workspace.json) · [Handoff backup](../build/vps-qualification/paper-automatic-exit-correction-20261204/verified-previous-router-backup.json)

The timer's guarded position read now supplies the coverage result for the
same pass. The host previously made the same private order and position filter
checks again immediately before reading positions. Missing coverage still
requests a full snapshot and disconnects the affected mirrors until recovery.
The build compiled all five signals against the installed SDK export and passed
767 reducer checks and 257 SDK checks on Windows. The standalone workload binary
is byte-identical to the earlier candidate's workload. This change needs an
installed chart timing result before it can count toward the 5% gate.
[Build and local fixtures](../build/vps-qualification/one-scope-position-read-20261204/results.json) · [Windows adapter fixtures](../build/vps-qualification/one-scope-position-read-20261204/windows-sdk-checks.txt) · [Staged test runtime](../build/vps-qualification/one-scope-position-read-20261204/staged-paper-runtime.json)

A read-only test in a private SDK context compared 128 alternating pairs.
The same coverage and position snapshot agreed in every pair. The single
check was faster in 123 pairs, with a median paired saving of 0.128 ms.
Lookup-plus-snapshot p99 was 1.268 ms with two checks and 1.143 ms with one.
This measures the SDK position-read path in isolation from chart callbacks.
[Verified position-read timing](../build/vps-qualification/one-scope-position-read-20261204/verified-windows-position-scope-cost.json)

The exact timer build has a separate matched 101-bar run queued for December 7
from 09:00 to 10:40 UTC. Its Windows receipt verifies the two fresh chart
identities, the staged runtime and the stopped workspace. Both entry windows
are empty. The local controller waits for the prior comparison to close flat
before loading this workspace. The 5% primary-chart gate still needs a result.
[Timing declaration](../build/vps-qualification/paper-one-scope-position-matched-callbacks-20261207/scheduled-priority-measurement.json) · [Windows staging receipt](../build/vps-qualification/paper-one-scope-position-matched-callbacks-20261207/staged-workspace.json) · [Verified runner](../build/vps-qualification/paper-one-scope-position-matched-callbacks-20261207/verified-runner.json)

A standalone Windows SDK comparison measured 192 samples per profile lookup
method, alternating through all six call orders and recording wall time and
executing-thread cycles. With the scope checks enabled, the managed
catalogue scan measured 0.785 ms p99. The unique native catalogue scan and
native lookup by name measured 3.274 ms and 0.915 ms, respectively. The
qualification guard keeps the managed lookup.
[Windows profile lookup measurements](../build/vps-qualification/paper-profile-catalogue-cost-20261204/verified-windows-profile-lookup.json)

A blank source decision can skip the reducer frame and second native-state
read when all its routes are empty. The host still publishes empty frames
that withdraw managed orders or native instructions, and continues to
restore the retained history of deselected followers. In a local host-double
comparison, empty decisions fell from 928 to about 149 allocated bytes and
from 0.479 to 0.363 microseconds at the median. Retained-frame allocation
was 1,464 bytes in both builds, with medians of 0.789 and 0.821 microseconds.
The updated build passed the 166 host-double routing checks, 834 reducer
checks and 265 Windows SDK checks. Its standalone soak executable is
byte-identical to the reserved build. The two-chart Windows timing workspace
is staged stopped with fresh identities and both entry windows closed. The
5% installed p99 gate still needs a matched result on this build.
[Local host comparison](../build/vps-qualification/quiet-host-frames-verified-20261204/quiet-host-frame-timing.json) · [Windows fixture receipt](../build/vps-qualification/quiet-host-frames-verified-20261204/verified-windows-reversal-native-price.json) · [Build lineage](../build/vps-qualification/quiet-host-frames-verified-20261204/verified-host-only-build-lineage.json) · [Stopped timing workspace](../build/vps-qualification/paper-quiet-frame-matched-callbacks/staged-workspace.json)

The exact quiet-frame candidate now has a 101-bar installed comparison
declared for December 7 from 12:00 to 13:40 UTC. Windows verified the dated
copy of the stopped workspace and its pinned runtime. The local controller
is waiting for the preceding timing workspace to close flat and for the
opening window. The paired charts use the same one-minute MNQZ6 data and
closed entry windows. The candidate has one follower and the baseline has
an empty selection. Offline controls rejected enabled transmission, an
opened entry window, a duplicate identity and a changed follower selection.
The Windows CPU sampler will run at matched priority during the measurement.
The installed p99 result remains pending.
[Timing declaration](../build/vps-qualification/paper-quiet-frame-matched-callbacks-20261207/scheduled-priority-measurement.json) · [Windows custody receipt](../build/vps-qualification/paper-quiet-frame-matched-callbacks-20261207/staged-workspace.json) · [Controller readback](../build/vps-qualification/paper-quiet-frame-matched-callbacks-20261207/verified-runner.json) · [CME trading hours](https://www.cmegroup.com/trading-hours)

The automatic exit-correction setup saved and verified both follower policies
with Auto Trading off. Follower A has exit corrections enabled with an
eight-tick deviation limit. Follower B has market corrections disabled. The
installed Windows Forms checkbox rendered checked while its native state query
still reported unchecked. A guarded read of the exact settings dialog verified
the visible controls before saving. Journal sequence 3310 and independent SDK
captures confirmed the policies, flat accounts and zero queued commands.
An independent journal comparison found that only follower A's policy changed.
The paper order histories remained byte-equivalent and the settings workspace
closed flat before the separately staged execution trial opened.
[Stopped settings receipt](../build/vps-qualification/paper-automatic-exit-correction-20261204/verified-disarmed-policy.json) · [Verified save action](../build/vps-qualification/paper-automatic-exit-correction-20261204/scoped-policy-save.json) · [Independent journal comparison](../build/vps-qualification/paper-automatic-exit-correction-20261204/verified-authorized-policy-only-transition.json) · [Flat closure](../build/vps-qualification/paper-automatic-exit-correction-20261204/closed-paper-workspace.json)

On reopen, the two freshly configured routes were paused for inactive-source
observation. The installed settings resumed each empty, connected route after
the authenticated paper chart bound its primary and contract. The independent
journal and SDK histories recorded one market entry in each of the three
accounts. Leader native target 332 and follower limits 334 and 333 shared a
limit of 27,625.25 and all filled at higher prices. The
attribution observer linked the native target to the exact chart and strategy.
All three accounts ended flat with zero commands. Both followers exited through
the copied target, so the automatic market-correction case remains open. The
execution workspace closed flat. The
whole-trade audit uses a separate retirement interval from the exit-only audit.
[Three verified entry fills](../build/vps-qualification/paper-automatic-exit-armed-20261204/entered-coverage.json) · [Independent native target and ledger verification](../build/vps-qualification/paper-automatic-exit-armed-20261204/verified-matched-native-target-control.json) · [Stopped paper account capture](../build/vps-qualification/paper-automatic-exit-armed-20261204/stopped.json) · [Flat closure](../build/vps-qualification/paper-automatic-exit-armed-20261204/closed-paper-workspace.json)

The next exit-correction case uses a separate Paper Trader build that withholds
one native target from follower A before a broker command is prepared. Its
guard matches the dedicated Paper Trader source, pinned strategy, first trade,
MNQZ6 contract, target terms and one-contract follower exposure. Follower B
still receives the authored target. The original correction rules still
require the attributable leader fill, reconciled exposure, fresh quote, and
the captured delay and price limits. The verifier binds the exact withheld
target receipt to the installed correction and physical fills.

The 18 focused synthetic checks verified the guard, follower B's unchanged
target, one eligible market close for A, and flat ledgers after the simulated
fill. Both closed workspaces and the exact paper DLL are staged and verified
on Windows. Generated production sources and the standalone workload match
the ordinary build. Windows also verified the exact policy and empty-route
resume controls for the two staged workspaces. The installed held-target
execution is pending.
[Focused fixture](../build/vps-qualification/paper-withheld-target-20261204/verified-held-target-controls.json) · [Build and scope comparison](../build/vps-qualification/paper-withheld-target-20261204/verified-workspace-scope.json) · [Windows workspace receipt](../build/vps-qualification/paper-withheld-target-armed-20261204/staged-workspace.json)
[Policy save control](../build/vps-qualification/paper-withheld-target-settings-20261204/staged-reviewed-save-controls.json) · [Empty-route resume control](../build/vps-qualification/paper-withheld-target-armed-20261204/staged-empty-resume-controls.json)

The held-target evidence collector now binds the exact Paper Trader source,
runtime, and one-shot receipt path. Windows verified the staged files and
confirmed that the receipt does not exist before the trial. The scoring
step requires the installed source trace at entry, the settled account
captures, the leader's native target attribution, and an exact hold receipt
for follower A. It checks A's market correction against the configured
delay and price-deviation limits and verifies B's own copied limit fill.
Local controls accepted the earlier witnessed entry, rejected a different
runtime, and kept the unopened held-target trial out of scoring. The
physical held-target correction remains pending.
[Read-only Windows preflight](../build/vps-qualification/paper-withheld-target-armed-20261204/verified-held-target-reader-preflight.json) · [Settled capture controls](../build/vps-qualification/paper-withheld-target-armed-20261204/verified-settled-correction-controls.json)

The settings-only stage is now reserved for December 8, with opening from
01:15 to 01:40 UTC and a 02:00 UTC configuration cutoff. The waiting
controller requires the combined-reversal workspace's verified flat
closure. The installed strategy menus established the available GTC and
Default options on this profile, so the correction procedure can proceed
independently of the separate strategy-authored GTD case. The settings
stage verifies follower A's saved exit-correction policy and follower B's
existing defaults, then closes the workspace flat. It requires unchanged
physical order histories and checks the full journal interval for commands.
The policy verifier reproduced the earlier installed settings-only
transition and rejected a reversed interval and an expired opening.
Windows verified both staged correction workspaces and the policy controls.
[Settings reservation](../build/vps-qualification/paper-withheld-target-settings-20261204/verified-held-target-settings-reservation.json) · [Windows custody](../build/vps-qualification/paper-withheld-target-settings-20261204/verified-current-settings-custody.json) · [Policy transition controls](../build/vps-qualification/paper-withheld-target-settings-20261204/verified-policy-handoff-controls.json)

Windows validated four scoped action forms for the held-target test and
rejected nine altered requests. The one-time markers and source inbox were
empty after validation. The entry and target packet builder checks the
closed settings receipt, unchanged starting order inventory, active policies,
fresh account captures, and the exact callback binding before release. The
entry uses one contract, and the target packet requires the independently
mapped entry fills on all three accounts.
[Windows action controls](../build/vps-qualification/paper-withheld-target-armed-20261204/verified-held-target-actions.json) · [Packet preparation](../build/vps-qualification/paper-withheld-target-armed-20261204/prepare_held_target_action.py)

The held-target trial controller is waiting for December 8, 02:15–02:40 UTC
and the verified flat closure of the settings workspace. It allows one
one-contract market entry and a 50-cent-per-contract native target. It can
withdraw a timed-out target only when all three accounts are still long one
contract and every new exit order has verified ownership and zero fills.
A cleanup close also requires all target orders to be terminal. The
controller closes the dedicated workspace only after a fresh flat capture
and unchanged physical histories across the source stop. Nine offline
checks covered the direct target, permitted cleanup, and rejection paths
for missing ownership, a fill, a changed target price, or unmatched exposure.
Windows confirmed the frozen workspace and action worker hashes and the
empty source inbox. The installed order and correction outcomes are pending.
[Trial reservation](../build/vps-qualification/paper-withheld-target-armed-20261204/verified-held-target-trial-reservation.json) · [Offline checks](../build/vps-qualification/paper-withheld-target-armed-20261204/verified-held-target-controller-controls.json) · [Windows custody](../build/vps-qualification/paper-withheld-target-armed-20261204/verified-trial-remote-custody.json)

Native Copy Window created one new stopped VWAP chart and retained all six
existing charts. A separate native activation confirmed the exact new chart
handle after the first control could only verify the chart inventory. The settings
dialog gave the copy a distinct strategy ID with follower A and observation
only. The original kept its route. Independent account captures and journal
replay verified identical order histories and zero broker commands across copy
and closure. The saved workspace has both VWAP charts and all seven Auto
Trading switches off. It closed with all three accounts flat. The
duplicate-identity action did not appear in this native copy.
[Native copy and activation](../build/vps-qualification/paper-unpinned-copy-recovery-20261204/native-copy-activated-ui.json) · [Copied settings](../build/vps-qualification/paper-unpinned-copy-recovery-20261204/new-identity-on-native-copy-ui.json) · [Verified copy and closure](../build/vps-qualification/paper-unpinned-copy-recovery-20261204/verified-native-distinct-copy-and-closure.json)

A dedicated stopped fixture is staged to reproduce the missing
duplicate-identity case. A one-time seed puts the original's identity
into the unpinned copy's in-memory settings. The seed is limited to the
qualification study and requires an exact approval file. Its claim
prevents reseeding on reload, so the native save and reopen can establish
whether the newly assigned identity persists. The fixture compiled against
the installed SDK export, reuses the current runtime DLL, and has a
checksummed package to restore the ordinary paper study. Windows passed
15 isolated seed checks and parsed the two native settings controls.
Seven local controls checked the conflict and assignment receipts.
The workspace is still unopened, and the live operator flow and reopen
outcome remain pending.
[Staged fixture and Windows seed checks](../build/vps-qualification/paper-copy-conflict-retest-20261208/verified-windows-copy-fixture.json) · [Install and restore identities](../build/vps-qualification/paper-copy-conflict-retest-20261208/verified-editor-fixture-pair.json) · [Native controls](../build/vps-qualification/paper-copy-conflict-retest-20261208/verified-windows-copy-ui-controls.json)

The duplicate-copy controller is waiting for December 8, 06:15–06:40 UTC,
and the independently verified flat closure of the monitor retest. It
installs only the scoped paper source variant, claims the original chart's
unchanged follower while stopped, and records the conflict and assignment
on the separate copy. It checks the assigned identity after saving and
reopening, then restores the ordinary source after the dedicated workspace
closes. The stopped owner claim passed Windows syntax validation. Five
offline sequence checks covered the full flow, an expired opening, a
failed seed, and failed assignment. The native assignment and saved
identity result are still pending.
[Copy reservation](../build/vps-qualification/paper-copy-conflict-retest-20261208/verified-copy-retest-reservation.json) · [Sequence checks](../build/vps-qualification/paper-copy-conflict-retest-20261208/verified-copy-schedule-controls.json) · [Stopped owner claim](../build/vps-qualification/paper-copy-conflict-retest-20261208/verified-windows-owner-claim.json)

An independent Paper Trader audit checked 2,445 checksummed capture prefixes
from 202 observer streams through December 4 at 05:16 UTC. It found nine
distinct physical OCO pairs whose fill notification preceded the sibling's
cancellation. It found zero live receipts of an increased fill after an
observed cancellation or pending cancellation, zero OCO pairs with both legs
reporting fills, and zero pairs with the sibling cancellation observed first.
The audit checks journal sequence and complete observer baselines. It matches
physical order generations within each stream and excludes cached reports.
Thirteen synthetic controls exercised the detector. Repeating the audit with
the frozen input list reproduced the findings. The advanced race cases still
require installed paper evidence. These counts describe SDK notifications in
the captured sample.
[Frozen capture inventory and findings](../build/vps-qualification/paper-order-race-census-20261204/frozen-census.json) · [Audit script](../build/vps-qualification/paper-order-race-census-20261204/census.py) · [Synthetic controls](../build/vps-qualification/paper-order-race-census-20261204/frozen-census-controls.json)

The reconnect fix checks an unverified follower identity before attempting
to explain changed terms through OCO reduction. It records the affected
account's pause once and continues reconciling executions with verified
physical identities. On Windows, replaying 100 copies of the recorded rebuilt
follower A row previously grew the journal by 2,500 records across its 25
retained routes. The revised candidate added zero records after the initial
pause. With the original leader identity, follower B remained available.
When the replay restored the actual rebuilt leader, both routes stayed
isolated and no broker commands were queued. The build compiled all five
signals and passed 835 reducer checks and 267 Windows SDK fixture checks.
The scheduled chart trials retain their pinned builds. Working orders with
ambiguous rebuilt ownership still require reconciliation.
[Windows replay and fixture result](../build/vps-qualification/rebuilt-follower-idempotent-isolation-20261204/verified-windows-reconnect-replay.json) · [Build results](../build/vps-qualification/rebuilt-follower-idempotent-isolation-20261204/results.json)

The exact reconnect candidate also reproduced eight archived Paper Trader
replays and all 23 November 30 incident checks locally. Its standalone
resource executable has a new checksum. Both Normal-priority sustained runs
settled 1,000 mappings at 100 source changes per second, using 6.929% and
7.870% of one core. Reducer p99 was 0.898 and 1.079 ms. Dispatch p99 was
63.661 and 63.845 ms. Mapped idle used 0.078% of one core and 13.54 MiB
incremental private memory. The 1,000-change/s burst settled every mapping in
12.819 seconds with no pending commands. Its dispatch p99 was 3,070.781 ms.
These broker-free measurements leave installed primary-chart p99 and
this executable's eight-hour retention result open.
[Exact candidate archive replays](../build/vps-qualification/rebuilt-follower-idempotent-isolation-20261204/verified-local-paper-replays.json) · [Windows workload receipts](../build/vps-qualification/rebuilt-follower-idempotent-isolation-20261204/verified-normal-priority-reconnect-resources.json)

An independent process-scoped trace on that executable completed the same
100-change/s workload. Its lifetime peak private commit was 26.63 MiB above
the pre-load baseline, below the 64 MiB target. The trace recorded 69 GC
suspensions with a 12.952 ms maximum measured pause. Windows passed all 15
synthetic crash boundaries and the 23 November 30 incident checks. The
review archive includes the memory counters, trace, recovery receipts and two
historical paper cases. Clean extraction verified 177 members and reproduced
all eight documented offline commands. The active allocation and crash tests
used the standalone fixture, without broker orders.
[Windows resource and recovery evidence](../build/vps-qualification/rebuilt-follower-idempotent-isolation-20261204/verified-windows-active-commit-and-gc.json) · [Review archive](../build/vps-qualification/paper-review-reconnect-resources-20261204.zip) · [Clean extraction](../build/vps-qualification/rebuilt-follower-idempotent-isolation-20261204/verified-clean-reconnect-resource-review.json) · [Windows process memory counters](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters_ex)

The archived December 2 Paper Trader amendments now have separate claim and
working-acknowledgement timings. For each stop, limit and stop-limit buy, the
verifier matched the durable strategy command to both followers' original
order IDs and generation fingerprints. It required both the original and
revised terms in the independent working-order event stream before the final
cancellation. The six amendments took 92–115 ms from preparation to claim and
695–1,769 ms from claim to observed working acknowledgement. The latter
includes SDK work, Paper Trader processing and observer delivery. These
observations belong to the original installed paper build. The updated
portable review includes the raw captures, exact reconnect resources and
commands for reproducing all three checks from a clean extraction.
[Stop](../build/vps-qualification/paper-coupled-amendment-timings-20261204/stop.verified.json) · [Limit](../build/vps-qualification/paper-coupled-amendment-timings-20261204/limit.verified.json) · [Stop-limit](../build/vps-qualification/paper-coupled-amendment-timings-20261204/stop-limit.verified.json) · [Review archive](../build/vps-qualification/paper-review-reconnect-and-amendments-20261204.zip) · [Clean extraction](../build/vps-qualification/paper-coupled-amendment-timings-20261204/verified-clean-package.json)

The exact reconnect production DLL also passed a separate overload test in
the Windows CLR. A standalone fixture held the journal writer at its queue
boundary and filled the 4,096-record queue in 8 ms. The next append, an
observed fill on an existing exit, paused every route sharing that journal.
The writer drained every accepted record, and dispatch remained blocked.
Reopening the journal recovered the original working exit and a different
follower's uncertain submitted order. Applying the leader and follower
exit observations settled the first trade flat and counted a repeated fill
once. The other follower's pending order retained its uncertain status and
was never retried. The test used synthetic observations and the real journal
writer, with both installed chart processes retaining their start identities
and priorities.
[Windows overload receipt](../build/vps-qualification/reconnect-journal-overload-20261204/verified-windows-overload.json) · [Standalone qualification fixture](../build/vps-qualification/reconnect-journal-overload-20261204/JournalOverload.cs)

The current reconnect review archive combines the frozen source and binaries
with the earlier installed round trips for all five signals. Each round trip
retains its own observed runtime and Study Editor binding. The archive includes
two manual intervention checks, six amendment acknowledgements, the November
30 replay, current standalone resource and crash measurements, and the stopped
paper journal for recovery. A clean extraction checked 525 files, reran all 33
offline commands, reproduced the five installed module receipts, and verified
and restored the 41-file stopped backup. It also reproduced the archived
callback result that exceeded the 5% gate. The exact reconnect build still
needs its scheduled chart timing, soak, and open physical paper scenarios.
[All-five-signal reconnect review](../build/vps-qualification/paper-review-reconnect-all-five-signals-20261204.zip) · [Clean extraction and restored state](../build/vps-qualification/reconnect-all-five-paper-review-20261204/verified-clean-all-five-review.json)

Use the updated deployment archive for staging. The earlier review archive
omitted the `AQMirrorQualificationRouting.manifest.json` file required by the
Windows staging and study verification scripts. The packager now includes it
and checks its runtime, Function and five signal references against the frozen
build before writing the archive. A clean extraction verified 526 members,
reproduced 33 offline commands, and restored the 41-file historical backup.
Windows staged the exact runtime and inspector twice in a disposable directory
and verified all five source copies. Both MultiCharts process identities
matched before and after staging. The archive retains the same qualification
runtime and has a new archive hash.
[Updated deployment archive](../build/vps-qualification/paper-review-reconnect-all-five-signals-deployment-20261204.zip) · [Clean extraction receipt](../build/vps-qualification/reconnect-paper-deployment-20261204/verified-clean-paper-deployment.json) · [Windows staging receipt](../build/vps-qualification/reconnect-paper-deployment-20261204/verified-windows-archive-staging.json)

The exact reconnect executable settled 120 synthetic ledgers in its
one-minute Windows soak check and retained 990 working tickets. Windows
confirmed the eight-hour task for December 6 at 00:10 UTC, after the existing
retention reservations. The collector is waiting on that task and will
verify the exported sample stream when it completes.
[Smoke result](../build/vps-qualification/rebuilt-follower-idempotent-isolation-20261204/soak-30a14e67d8c2/smoke-verified.json) · [Windows task readback](../build/vps-qualification/rebuilt-follower-idempotent-isolation-20261204/soak-30a14e67d8c2/verified-retention-waiting.json)

The reconnect build has its own matched MultiCharts chart run reserved for
December 8, 08:10–09:50 UTC. Windows verified the new stopped workspace and
versioned runtime. Both charts use the same one-minute MNQZ6 bars and closed
entry windows. The baseline has an empty follower selection, and the candidate
has one paper follower. The local controller waits for the stopped chart-copy
test to close flat, then checks the ordinary source and binds the new runtime.
The sampler matches the existing trading-process priority and restores the
paper priority after collection. The 101 paired callback samples and 5% p99
verdict are pending.
[Timing declaration](../build/vps-qualification/paper-reconnect-matched-callbacks-20261208/scheduled-priority-measurement.json) · [Windows workspace custody](../build/vps-qualification/paper-reconnect-matched-callbacks-20261208/staged-workspace.json) · [Controller and scope checks](../build/vps-qualification/paper-reconnect-matched-callbacks-20261208/verified-runner.json) · [CME Micro E-mini trading hours](https://www.cmegroup.com/articles/faqs/micro-e-mini-equity-index-futures-frequently-asked-questions.html)

The three completed ordinary comparisons reproduced all 303 matched callbacks.
The candidate was slower on 55, 55 and 77 of 101 bars, with median paired
increases of 0.0555, 0.0555 and 0.3140 ms. Each comparison's baseline and
candidate p99 came from different bars. All three put the selected follower
on the VWAP chart whose primary was AQ QUAL LEADER, so the comparisons alone
cannot separate follower overhead from a fixed primary-account or chart effect.
The crossover workspace moves follower A's selection to the other chart,
keeps each primary on its original chart, and uses two fresh strategy IDs.
Verification reproduced the four workspace edits byte for byte, kept all six
Auto Trading switches off, and rejected changes to the entry window, transmit
setting, follower and identity. Windows verified the stopped clone and the
exact reconnect runtime in a separate qualification directory. Opening and
timing the crossover still require a dedicated window and picker checks for
the swapped selections. The crossover provides a diagnostic control if the
exact reconnect build misses its gate.
[Archived callback pairs](../build/vps-qualification/paper-callback-role-crossover-20261204/verified-archived-tail-pairs.json) · [Stopped crossover verification](../build/vps-qualification/paper-callback-role-crossover-20261204/verified-stopped-crossover.json) · [Windows staging receipt](../build/vps-qualification/paper-callback-role-crossover-20261208/staged-workspace.json)

After both windows finish, the crossover verifier reproduces their timing and
host-load reports from the raw captures. It checks the pinned installed runtime,
four distinct study identities, the confirmed follower picker selections and
the restored process priority. It reports whether the p99 and the per-bar
median slowdown follow the selection or stay on the same chart. Each window
retains its original timing verdict. The crossover is diagnostic because the
windows are separate and chart or host load can vary over time. Synthetic
controls reproduced both directions and rejected a changed native picker
receipt and a changed p99 report. The verifier accepted the two staged
declarations as a valid role swap. Installed measurements are pending.
[Crossover verifier](../scripts/compare_multicharts_callback_crossover.py) · [Ordinary declaration](../build/vps-qualification/paper-reconnect-matched-callbacks-20261208/manifest.json) · [Crossover declaration](../build/vps-qualification/paper-crossover-matched-callbacks-20261208/manifest.json)

```sh
python3 scripts/compare_multicharts_callback_crossover.py \
  build/vps-qualification/paper-reconnect-matched-callbacks-20261208 \
  build/vps-qualification/paper-crossover-matched-callbacks-20261208 \
  build/vps-qualification/rebuilt-follower-idempotent-isolation-20261204/verified-compiled-bindings.json
```

The guarded picker reader now stages with the stopped crossover. A grouped
WinForms list in a disposable Windows session returned the selected account A
and then the empty selection after a controlled clear. The reader rejected a
handle whose process did not match. It pairs native checkbox state with the
accessibility row label and rejects incomplete or changing readbacks. The
staged dialog wrapper requires the dedicated MultiCharts process and verified
foreground study before reading the list. Its live picker check remains
pending until the crossover opens.
[Windows checkbox fixture](../build/vps-qualification/paper-callback-role-crossover-20261208/picker/native-picker-fixture.json) · [Staged picker reader](../build/vps-qualification/paper-callback-role-crossover-20261208/picker/verified-staged-reader.json) · [Windows list-view state](https://learn.microsoft.com/en-us/windows/win32/controls/lvm-getitemstate) · [Windows accessibility labels](https://learn.microsoft.com/en-us/windows/win32/winauto/list-view-control)

The crossover now has a conditional December 8 window from 14:10 to 15:50 UTC.
The waiting controller reproduces the exact ordinary result before opening the
stopped Windows clone. An ordinary pass leaves that clone stopped. An ordinary
miss still requires the preceding partial-fill trial's verified flat closure,
the identical stopped account inventory, and the staged picker checks. Both
VWAP entry windows remain closed and follower transmission stays off. The
controller collects 101 paired callbacks at the original trading-process
priority and verifies priority restoration after sampling. This is a diagnostic
run for the chart and account effect on the timing comparison.
[Timed Windows clone](../build/vps-qualification/paper-crossover-matched-callbacks-20261208/staged-workspace.json) · [Window and sampler declaration](../build/vps-qualification/paper-crossover-matched-callbacks-20261208/scheduled-priority-measurement.json) · [Conditional checks](../build/vps-qualification/paper-crossover-matched-callbacks-20261208/verified-conditional-controls.json) · [CME Micro E-mini trading hours](https://www.cmegroup.com/articles/faqs/micro-e-mini-equity-index-futures-frequently-asked-questions.html)

The exact four-long, two-short case now has a staged Windows workspace with
six stopped charts, two scoped sources and their shared paper follower. The
paper fixture admits one declared four-contract market entry for strategy A.
Windows passed 25 parser and scope checks, including changed account, contract,
strategy identity, quantity and order terms. The source variant leaves the
ordinary paper study and production runtime in place during staging. The
checkpoint verifier expects the shared follower to move through +4, +2, −2
and flat, and checks that A's close leaves both of B's working OCO orders
unchanged. Nine synthetic checkpoint controls passed. The physical trial has
yet to run.
[Stopped workspace and declared order sequence](../build/vps-qualification/paper-unequal-overlap-20261208/manifest.json) · [Windows parser checks](../build/vps-qualification/paper-unequal-overlap-20261208/verified-windows-fixture.json) · [Synthetic checkpoint controls](../build/vps-qualification/paper-unequal-overlap-20261208/verified-overlap-verifier-controls.json)

The unequal-overlap actions are pinned to December 8 after the reconnect
timing run. The one-shot release path checks both live paper strategy callbacks,
the preceding command claims, the exact mapped exposure, and fresh independent
checksummed account captures before permitting a new command. Windows
recognized the four declared packets, rejected 15 altered packets and confirmed
that it refused a release outside the declared window. Seven local controls
covered the packet's strategy callback and time checks. The separate armed
input workspace is staged with all six native Auto Trading switches off.
The publisher's two live inboxes are empty. The native activation sequence
and physical order results remain pending.
[Pinned actions and window](../build/vps-qualification/paper-unequal-overlap-20261208/release-plan.json) · [Windows publisher controls](../build/vps-qualification/paper-unequal-overlap-20261208/verified-action-guard.json) · [Armed input custody](../build/vps-qualification/paper-unequal-overlap-20261208/verified-armed-input-copy.json) · [Local preparation checks](../build/vps-qualification/paper-unequal-overlap-20261208/verified-overlap-preparation-controls.json)

The unequal-overlap controller is waiting for December 8, 11:00–11:25 UTC,
and the timing workspace's verified flat closure. It saves a router backup,
compiles the one scoped paper study, and checks both chart registrations
before the first release. It advances after each independently verified order
checkpoint, including the unchanged B bracket after A's close. Windows
parsed the restricted empty-route Resume control. Nine offline sequence and
admission checks covered the four-action path and held later releases after an
unsettled order. After the paper test closes flat, the controller restores the
ordinary paper study. The physical orders and closure are pending.
[Controller reservation](../build/vps-qualification/paper-unequal-overlap-20261208/verified-trial-reservation.json) · [Native control readback](../build/vps-qualification/paper-unequal-overlap-20261208/verified-native-overlap-controls.json) · [Offline controller checks](../build/vps-qualification/paper-unequal-overlap-20261208/verified-controller-sequence-controls.json)

The independent close audit can run after the unequal-position trial closes.
It checks consecutive durable records through both closes and every physical
observation of B's surviving bracket while A exits. The expected evidence is
one four-contract close on A's route, followed by B's two bracket cancellations
and two-contract close on B's route. The verifier rejects a clipped A close and
a transient change to B's bracket even when its final terms match. The same
decoder reproduced the earlier installed one-contract close windows. The sealed
controller and checkpoint verifier still match their reservation hashes.
[Post-trial close audit](../build/vps-qualification/paper-unequal-overlap-20261208/verify_close_windows.py) · [Shared-follower receipt verifier](../scripts/verify_multicharts_order_receipts.py) · [Focused controls](../tests/test_multicharts_capture.py)

An offline collector is waiting for the unequal-overlap closure and the
conditional callback crossover decision. It runs the close audit after the
trial has closed and restored its study, then independently checks the
crossover's archived callback streams or the verified unopened case. A
partial receipt remains pending. A missing closure or failed verification
produces a separate failure receipt. The collector uses local files.
[Collector](../build/vps-qualification/post-trial-review-20261208/collect.py) · [Offline controls](../build/vps-qualification/post-trial-review-20261208/check.py)

The observer-transfer fixture opened on the installed paper runtime with
separate strategy, account-observer, and NQ monitor charts. The disarmed
workspace closed flat. The test-input copy reopened with Auto Trading off,
the exact compiled source and runtime bindings, and identical independently
captured order inventories. A fresh source callback confirmed the test inputs
and stopped trading status after the chart finished loading.
[Stopped three-chart scope](../build/vps-qualification/paper-observer-transfer-independent-charts-20261204/verified-stopped-opening.json) · [Test-input baseline](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-stopped-armed-inputs.json) · [Stopped source readback](../build/vps-qualification/paper-observer-transfer-armed-20261204/stopped-source-ui-preflight.json)

With only the test source in Auto Trading, the router bound the declared
leader, follower A, and MNQZ6 contract. One strategy-authored GTC buy limit
resulted in leader order 335 and follower A order 336, each for one contract
at 27,347. Independent broker views acknowledged both working with zero fills.
All three paper accounts remained flat and the router had no pending command.
Format Objects then showed the monitor study enabled on the separate NQ
chart. That chart's Auto Trading was left off. Both orders filled before
the source could be stopped with working orders. A single strategy-authored
market exit filled as leader order 337 and follower A order 338. Independent
account histories and journal replay reconciled all four physical orders to
one strategy trade and zero exposure across all three paper accounts. The
dedicated workspace closed flat. The monitor-only cancellation still needs a
working-order trial.
[Active callback and binding](../build/vps-qualification/paper-observer-transfer-armed-20261204/armed-flat-PumpTransferDec04-runtime.json) · [Working limit pair](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-working-pair.json) · [Monitor study status](../build/vps-qualification/paper-observer-transfer-armed-20261204/monitor-study-toggle-ui.json)
[Matched entry and exit fills](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-filled-pair-flat.json) · [Independent order and ledger reconciliation](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-matched-limit-and-market-round-trip.json) · [Flat closure](../build/vps-qualification/paper-observer-transfer-armed-20261204/closed-paper-workspace.json)

A new monitor takeover retest is staged on Windows with a fresh source
identity and the current paper runtime. Both saved copies open with Auto
Trading off. The test will use one MNQZ6 buy limit 250 points below a fresh
bid, 100 points farther away than the prior trial. This gives the stop and
retention checks more room before the limit fills. The original test and
its order history remain intact. The new SDK workers passed 16 Windows
request-validation checks, including rejection of a wrong account, native
order identity, price grid, and expired request. The native retention helper
passed five label and order-ID checks, and uses a one-time marker before it
can retain an order. Both workspaces remain unopened. The monitor-only
cancellation and journal proof still require the installed retest.
[Frozen retest scope](../build/vps-qualification/paper-monitor-transfer-retest-20261208/manifest.json) · [Windows custody and request checks](../build/vps-qualification/paper-monitor-transfer-retest-20261208/verified-windows-retest-custody.json) · [Retention helper checks](../build/vps-qualification/paper-monitor-transfer-retest-20261208/verified-retention-helper.json)

The retest entry now requires a fresh independent quote after the flat
account capture, an exact installed source callback, and the reviewed
one-contract limit price. Windows accepted the exact validation packet
and rejected 14 changed packets, including an expired quote and mismatched
source or runtime. The source inbox and the one-time release marker were
absent after validation. Eight local controls also reproduced the earlier
two accepted working order IDs and rejected a changed limit or source
receipt. The controller will require both exact broker acknowledgements
before the monitor handoff.
[Windows release controls](../build/vps-qualification/paper-monitor-transfer-retest-20261208/verified-windows-limit-controls.json) · [Quote and working-order controls](../build/vps-qualification/paper-monitor-transfer-retest-20261208/verified-local-entry-controls.json)

The handoff controls now bind the native retention warning to the exact
leader order ID and price. Follower cancellation requires the retained
order generations, a saved workspace showing the source disabled, and a
fresh capture of the stopped source callbacks. Scoring requires the
monitor journal to advance through the exact follower cancellation over
a full minute without source callbacks or router commands. Leader cleanup
then requires the original leader limit to be the sole working order.
Fifteen checks covered the earlier physical orders and rejected changed
generations, an expired capture, repeated cancellation, and premature
cleanup. Windows parsed all three action templates. The installed test
still needs to exercise them in sequence.
[Handoff controls](../build/vps-qualification/paper-monitor-transfer-retest-20261208/verified-local-handoff-controls.json) · [Windows syntax receipt](../build/vps-qualification/paper-monitor-transfer-retest-20261208/verified-windows-handoff-templates.json)

The retest controller is waiting for December 8, 04:15–04:40 UTC, and a
verified flat closure of the held-target test. It will restore the exact
paper runtime reference and verify the compiled binding before opening
the new copy. The mutable copy is separate from the staged original. The
controller checks that the native source status control is accessible
before it can send the limit. After retention it saves and verifies a
workspace with only the monitor study enabled. The controller requires the
monitor proof before leader cleanup and compares final account histories
before closing. Five offline controls verified the sequence and blocked
entry after an unverified status control, cleanup after a failed handoff,
and opening after its cutoff. The installed retest remains pending.
[Reservation](../build/vps-qualification/paper-monitor-transfer-retest-armed-20261208/verified-retest-reservation.json) · [Sequence controls](../build/vps-qualification/paper-monitor-transfer-retest-20261208/verified-monitor-reservation-controls.json) · [Windows study status control](../build/vps-qualification/paper-monitor-transfer-retest-20261208/verified-retest-study-controls-v2.json)

### Market reversal combined by the installed host

The dedicated Paper Trader case reconciled a two-contract limit entry on all
three accounts. Its authored reversal requested a two-contract close and a
one-contract short entry. MultiCharts combined both into one three-contract
market sell under the opening order's identity. The router left both legs
unmapped. The leader became short one and both followers stayed long two. Auto
Trading was stopped on the dedicated source and the independent capture
confirmed those balances, zero working orders and zero router commands.
[Confirmed entry](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/verified-entered-reversal-stage.json) · [Combined reversal evidence](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/verified-combined-reversal-divergence.json) · [Stopped account capture](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/stopped-after-combined-reversal.json)

The updated census checked 2,439 saved physical-account captures and found
two intermediate fills. Follower B's two-contract entry received one
contract and then the second. The installed router journal records
cumulative quantities zero, one and two on the same mapped order. The
leader's earlier combined reversal moved from one of three filled to all
three filled after 76 ms, going from long one to short one. Both followers
remained long two in that earlier run. The new replay uses the actual
partial and full leader events and the original journal timestamps for
the authored frame and its later withdrawal. It verifies that a working
reversal releases no follower command, then simulates each follower
closing before opening the opposite position. The local and Windows
fixtures passed 13 checks for the partial and complete path and 10 for
the original captured replay. Only the test harness changed. The installed
three-account reversal remains open.
[Updated capture census](../build/vps-qualification/paper-partial-fill-census-20261203/refreshed-through-dec04-20261204.json) · [Installed order and ledger verification](../build/vps-qualification/paper-partial-fill-census-20261203/verified-installed-partial-fills.json) · [Captured partial-reversal replay](../build/vps-qualification/paper-partial-fill-census-20261203/captured-partial-combined-reversal.json) · [Windows replay receipt](../build/vps-qualification/paper-partial-fill-census-20261203/verified-windows-partial-reversal-replay.json)

Three individually scoped native paper closes then brought all three accounts
flat with no working orders. Independent captures verified each account's
new physical fill and unchanged peer order inventories. Journal comparisons
recorded zero router commands across the cleanup. Each stopped follower route
then allocated its own physical close to episode 1 through the installed
recovery dialog. Both follower ledgers returned to zero and stayed isolated.
The leader target remained two in the retained episode because the native
manual close did not change strategy intent. Both failed episodes were detached
on each follower, with the audit history retained and no new broker command.
A fresh flat capture preceded closure of the dedicated workspace.
[Verified account-by-account paper cleanup](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/verified-reversal-manual-paper-cleanup.json) · [Verified follower ledger allocations](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/verified-both-paper-follower-close-allocations.json) · [Verified episode detachment](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/verified-detached-reversal-paper-episodes.json) · [Workspace closure](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/closed-paper-workspace.json)

The local router journals both legs of the authenticated physical reversal
together for each follower. It records the old episode's closing fills before
allocating the remaining fills to the new episode. Each follower must finish
closing its own old exposure before its opposite entry can dispatch. An
expired opening requires a missed-entry decision. The match survives a later
empty chart frame, a terminal partial fill and recovery of the physical key.
The aggregate fill value stays in the journal. When one physical update fills
both legs, the candidate withholds unproved leg prices from market correction
and priced native-exit matching.

The offline replay used the actual three-contract Paper Trader leader fill
and both previously verified follower ledgers. It produced a close for each
follower and released each one-contract entry only after that follower's
synthetic close receipt. The updated build still needs an installed Paper
Trader reversal and an independent opening price basis for native SL/TP when
one physical update crosses both legs.
The captured replay and SDK adapter fixtures also passed on Windows. The
new runtime and journal inspector were staged by checksum for a later Paper
Trader test. No active chart references were changed to this reversal build.
[SDK compilation and reducer fixtures](../build/vps-qualification/combined-reversal-ledger-verified-20261204/results.json) · [Captured leader replay](../build/vps-qualification/combined-reversal-ledger-verified-20261204/verified-captured-combined-reversal-replay.json) · [Windows fixture results](../build/vps-qualification/combined-reversal-ledger-verified-20261204/verified-windows-combined-reversal-fixtures.json) · [Staged paper runtime](../build/vps-qualification/combined-reversal-ledger-verified-20261204/staged-paper-runtime.json)

The next candidate reads MultiCharts' broker average for the owning chart
strategy during a timer callback after a live, attributed combined fill. It
requires one signal on that chart strategy and the exact signed opening
position before and after the average is read. The journal records the
verified opening basis and derives the closing allocation from the physical
cumulative fill value. A strategy's native stop or target declared in the
reversal frame can follow the authenticated opening episode. An early priced
native order waits in the existing bounded inbox for the independent basis.
The prior trade remains in active history while an authored native
instruction depends on its closing proof. Healthy followers continue to match
the leader's native orders while an affected follower is isolated for review.

All five signals compiled against the installed SDK export. Windows passed
834 reducer checks and 265 SDK adapter checks. The replay of the recorded
Paper Trader leader fill passed with synthetic follower receipts. The
candidate runtime and inspector were staged by checksum in separate files.
An installed combined reversal with native exits still needs physical
acknowledgements on both follower accounts and independent confirmation of
the strategy broker average on the operating chart.
[Exact build](../build/vps-qualification/combined-reversal-native-retention-verified-20261204/results.json) · [Windows fixtures and replay](../build/vps-qualification/combined-reversal-native-retention-verified-20261204/verified-windows-reversal-native-price.json) · [Staged paper runtime](../build/vps-qualification/combined-reversal-native-retention-verified-20261204/staged-paper-runtime.json)

The installed trial has a staged stopped workspace with one saved signal on
the source strategy, a dedicated Paper Trader leader and two followers. The
trial checks the two-contract entry, then the combined reversal to short one.
Once both follower ledgers agree and the recorded strategy price reconciles
to the physical fill, the next authored frame requests a native stop and
target. The verifier requires both exits to be acknowledged working at the
declared prices on all three accounts before the final market close. It then
checks that the same resting exits were cancelled and the accounts are flat.
The expected physical order counts are 3, 8, 14 and 17 across the four stages.
The new capture checks cover both a target-only trade and an OCO pair.
Windows validated the four permitted command forms and rejected four altered
packets while the stopped case's order inbox remained empty.
[Trial declaration](../build/vps-qualification/paper-combined-native-single-source-20261204/manifest.json) · [Stopped Windows workspace receipt](../build/vps-qualification/paper-combined-native-single-source-20261204/staged-workspace.json) · [Windows action guard checks](../build/vps-qualification/paper-combined-native-single-source-20261204/verified-post-action-worker.json) · [Capture verifier](../scripts/verify_multicharts_mirror_scenario.py)

A second workspace stages the same sequence on the build that skips empty
decision frames. Windows verified the pinned source, the stopped chart
switches and the empty order inbox. The sequence controller accepted the
matched entry from the earlier paper run and withheld both reversal settlement
and the next native-exit stage when given the captured divergent positions.
The new workspace awaits its installed Paper Trader run.
[Stopped runtime receipt](../build/vps-qualification/paper-combined-native-single-source-armed-20261204/staged-workspace.json) · [Archived settlement controls](../build/vps-qualification/paper-combined-native-single-source-armed-20261204/verified-sequence-controls.json)

The staged trial controller requires an independently opened workspace
before activation. After the reversal and native-exit stages, it checks all
three paper accounts are flat and their orders are terminal. The closure
checks require identical physical order histories before and after stopping
the source, then verify the dedicated window has closed. Local controls
accepted the earlier settled accounts and rejected the captured divergent
reversal. The unopened case also stopped before activation or any order
action.
[Controller readback](../build/vps-qualification/paper-combined-native-single-source-armed-20261204/verified-opened-trial-controller.json) · [Archived close controls](../build/vps-qualification/paper-combined-native-single-source-armed-20261204/verified-archived-close-controls.json)

The installed reversal controller first checks an opening window from 21:00
to 21:09 UTC on December 7, with activation due by 21:16 UTC. This follows the
verified ORB closure and allows settlement time before the 22:00 UTC daily
break. It uses the original 23:15–23:40 UTC slot if the earlier opening window
expires while still waiting for a verified closure. An opening attempt or
uncertain state requires recovery before another attempt.
[Running controller](../build/vps-qualification/paper-combined-native-single-source-armed-20261204/verified-first-available-controller-running.json) · [Earlier window](../build/vps-qualification/paper-combined-native-single-source-armed-20261204/verified-first-available-reversal.json) · [Original reservation](../build/vps-qualification/paper-combined-native-single-source-armed-20261204/verified-reversal-reservation.json) · [CME session notice](https://www.cmegroup.com/notices/electronic-trading/2021/06/20210621.html)

The test still requires verified flat closures for the strict VWAP case, the
callback timing pair and the dated ORB case. The handoff takes its backup and
physical account baseline from the closed ORB workspace. It arms only after
the compiled runtime and unchanged paper inventories verify. The Windows
custody check confirmed the workspace, manifest and runtime hashes and an
empty order inbox.
[Windows custody readback](../build/vps-qualification/paper-combined-native-single-source-armed-20261204/verified-windows-reserved-reversal-custody.json)

The candidate review archive includes the five signal sources, the staged
paper runtime, a verified stopped-state backup, and the earlier Paper Trader
captures and separate fixture results. The combined-reversal replay uses
the physical leader fill and synthetic follower receipts. A clean extraction
verified 218 archive members and reproduced all six documented commands.
The installed reversal, latest chart timing and final retention result
remain open.
[Candidate review archive](../build/vps-qualification/paper-review-quiet-host-native-reversal-candidate-20261204.zip) · [Clean extraction receipt](../build/vps-qualification/quiet-host-frames-verified-20261204/verified-clean-reversal-candidate-review.json)

The exact Windows standalone fixture passed all 15 simulated process-crash
boundaries. Place, Modify and Cancel each passed crashes after preparation,
command claim, broker acceptance, SDK return and acknowledgement. Windows
also reproduced all eight archived cases and the 23-check November 30
four-contract incident regression. The latter uses the supplied orders and
assumes explicit attribution of the existing follower entry. The exact
Windows inspector recovered ownership of the archived ORB fill from a
stopped Paper Trader backup, rejected a different side and fingerprint, and
verified the same 41 backup members before and after the checks.
[Windows crash results](../build/vps-qualification/quiet-host-frames-verified-20261204/order-crash-matrix-2772c5bd6c4e42e189a399af11d8a377.json) · [Archived case replays](../build/vps-qualification/quiet-host-frames-verified-20261204/verified-windows-all-five-archived-replays.json) · [November 30 regression](../build/vps-qualification/quiet-host-frames-verified-20261204/verified-november-incident-windows.json) · [Windows stopped-state recovery](../build/vps-qualification/quiet-host-frames-verified-20261204/orb-archive-lookup/orb-archived-close.json)

Two sequential local synthetic runs used 1,000 mappings across ten strategies
and ten followers. The candidate measured 0.394 ms reducer p99 and 40.038 ms
event-to-dispatch p99. It used 14.859% of one logical core against the 10% target.
The earlier candidate used 15.779% in the same local workload. The new
reversal-price build settled all 1,000 mappings and measured 0.306 ms reducer
p99, 37.245 ms event-to-dispatch p99 and 15.570% of one logical core in a separate
local run.
[Local sustained comparison](../build/vps-qualification/combined-reversal-ledger-verified-20261204/local-sustained-comparison.json)
[Latest local sustained fixture](../build/vps-qualification/combined-reversal-native-retention-verified-20261204/local-sustained-workload.json)

The exact quiet-frame fixture passed both Windows sustained runs at Normal
priority. Each processed 4,000 source changes at 100 per second and settled
all 1,000 mappings. The first and second runs used 6.35% and 6.58% of one
logical core. Reducer p99 was 0.885 and 0.889 ms, and dispatch p99 was
63.225 and 63.261 ms. Idle used 0.182% of one core and 16.78 MiB of
incremental private memory. The 1,000-change/s burst settled all 1,000
mappings in 12.91 seconds with no paused routes or pending commands.
Burst dispatch p99 was 3.12 seconds. The process-scoped trace measured a
maximum GC pause of 7.793 ms across 69 suspensions. The independent
verifier recomputed all five numerical thresholds and rejected a receipt
substituting the second sustained run for the first. These are standalone
synthetic workloads, and the installed primary-chart callback gate is
still open.
[Exact Windows workload series](../build/vps-qualification/quiet-host-frames-verified-20261204/exact-mapped-windows-resources/verified-series.json) · [Independent resource and GC verification](../build/vps-qualification/quiet-host-frames-verified-20261204/verified-windows-behavior.json)

The updated review archive adds the raw Windows load and GC receipts, crash
matrix, November 30 fixture, stopped-state recovery example, and the exact
dated timing declaration. Clean extraction verified 235 members by checksum
and reproduced nine commands.
[Resource and recovery review archive](../build/vps-qualification/paper-review-quiet-host-resources-and-recovery-20261204.zip) · [Clean extraction result](../build/vps-qualification/quiet-host-frames-verified-20261204/verified-clean-resources-and-recovery-review.json)

The candidate's one-minute Windows retention smoke settled 120 ledgers with
990 working mappings retained. Windows reserved the eight-hour run for
December 4 at 09:20 UTC, using the older unopened candidate's slot. The earlier
worker was independently observed running with a fresh sample and a scheduled
completion before that slot. The replacement task is ready and requires the
earlier worker to finish before starting.
[Verified smoke](../build/vps-qualification/combined-reversal-native-retention-verified-20261204/soak-f7d99fd93fc9439d88545858d91b7bd8/smoke-verified.json) · [Windows schedule](../build/vps-qualification/combined-reversal-native-retention-verified-20261204/soak-f7d99fd93fc9439d88545858d91b7bd8/scheduled-retention.json)

A read-only collector is watching the earlier run and the scheduled candidate
run. It verified the active fixture process, the scheduled wrapper, and the
executable checksum shared with the current router candidate. After Windows
records a completed task, the collector checks all four downloaded file
hashes, all 481 minute records, and the terminal ledger count. It reports
hourly private and managed memory alongside the settled-ledger counts.
Eight controls reproduced the hourly profile from an archived Windows run
and rejected a mismatched worker, a wrong scheduled wrapper, a missing
completion export, and a replaced sample file. The current candidate's
eight-hour result is still pending.
[Collector controls](../build/vps-qualification/quiet-host-frames-verified-20261204/verified-settlement-watcher-controls.json) · [Earlier worker readback](../build/vps-qualification/pump-cleanup-lease-20261203/soak-b8fd5bd9d2404fd59dd2f9b9aa0ca2b6/verified-retention-running.json) · [Candidate task readback](../build/vps-qualification/combined-reversal-native-retention-verified-20261204/soak-f7d99fd93fc9439d88545858d91b7bd8/verified-retention-waiting.json)

At 08:16 UTC a read-only Windows check captured all 432 flushed samples from
the earlier pump-cleanup worker after 7 hours and 11 minutes. The standalone
fixture had archived 4,320 synthetic trade ledgers, retained 990 working
tickets, and reached a peak incremental private-memory reading of 16.58 MiB.
The first and last quarters of this prefix had identical median private
memory. The saved sample bytes can be matched against the terminal export
after the scheduled collector verifies completion. The same verifier
recomputed all 11 previously completed eight-hour results with the tighter
process-clock and CPU checks. Their peak incremental private memory ranged
from 13.40 to 16.53 MiB. The pinned reconnect executable still has its
separate December 6 reservation.
[Verified live prefix](../build/vps-qualification/retention-clock-validation-20261204/verified-live-prefix.json) · [Rechecked archived runs](../build/vps-qualification/retention-clock-validation-20261204/verified-historical-clocks.json) · [Prefix and terminal verifier](../build/vps-qualification/retention-clock-validation-20261204/verify_live_prefix.py)

Windows completed the preceding pump-cleanup run at 09:05 UTC. An independent
readback verified all four VPS export hashes and the exact 432-row live prefix
within the terminal file. All 481 samples passed the one-minute clock checks.
The run settled 4,800 ledgers, retained 990 working tickets and peaked at 16.59
MiB of incremental private memory. The first and last sample quartiles had the
same median private memory. The final sample was 80 KiB above warm-up and used
0.188% of one logical core. The final samples belong to the pump-cleanup fixture
with hash `36beae34a716`; the later GTD-admission build keeps its own reservation.
[Independent terminal receipt](../build/vps-qualification/retention-clock-validation-20261204/verified-terminal-independent.json) · [Retention samples](../build/vps-qualification/retention-clock-validation-20261204/finished-windows-export/samples.jsonl)

Windows started the separate combined-reversal retention fixture at 09:20 UTC
after the pump-cleanup worker exited. The pinned `eae3449b5d04` executable was
running at Below Normal under PID 5440. A read-only export verified its first
two samples and their checksums. At minute one the fixture had settled 20
ledgers, retained 990 working tickets and used 0.543% of one logical core. The
full result is due after 17:20 UTC. The GTD-admission fixture has a separate
December 6 reservation.
[Verified first live samples](../build/vps-qualification/combined-reversal-native-retention-verified-20261204/soak-f7d99fd93fc9439d88545858d91b7bd8/verified-first-live-samples.json) · [Raw sample prefix](../build/vps-qualification/combined-reversal-native-retention-verified-20261204/soak-f7d99fd93fc9439d88545858d91b7bd8/first-live-samples.jsonl)

The reserved VWAP resting-bracket workspace reopened with its own pinned
runtime and Auto Trading off. The chart inspection now reads the saved data
series interval where it differs from the stale strategy caption. The verified
one-minute VWAP chart and the 15-minute observer matched their saved geometry.
The observer proved the installed binding and the three independent paper
accounts remained flat. The reserved VWAP activation and fills are pending.
[Verified stopped VWAP opening](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/verified-stopped-opening.json)

## December 3 evidence

The Windows SDK fixture reproduced a price event arriving after the quote
context had switched to another delivery month during the SDK drain. The
previous quote reader could publish that pair under the original contract.
The quote reader now confirms the contract after receiving or sampling prices
and clears the pair if the selection has changed. Quote and order selection
share the same checks for feed, dated symbol, root, exchange, category,
currency, tick size and point value. The updated fixture covers both an event
after a month switch and a sampled price after a root change under the same
display symbol. All 254 Windows SDK checks passed and all five signals compiled.

The revised DLL is staged separately. The eight generated paper study sources
and standalone workload executable are byte-identical to the prior build, so
the exact workload's existing eight-hour reservation still applies. A
read-only observation of the two versions is reserved for December 3 at
23:02 UTC after the CME reopen and ahead of the 23:13 UTC chart sampler. A fresh
snapshot of the running paired charts verified continuous paper histories,
identical terminal order inventories, flat accounts and zero pending commands.
[Prior Windows failure](../build/vps-qualification/quote-contract-after-delivery-prior-20261203/windows-quote-contract-after-delivery.json) · [Updated Windows fixture](../build/vps-qualification/quote-contract-after-delivery-20261203/windows-quote-contract-after-delivery.json) · [Exact build](../build/vps-qualification/quote-contract-after-delivery-20261203/results.json) · [Unchanged standalone fixture](../build/vps-qualification/quote-contract-after-delivery-20261203/verified-unchanged-standalone-fixture.json) · [Quote reservation](../build/vps-qualification/quote-contract-after-delivery-20261203/paper-quote-check/launch.json) · [Chart baseline check](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/verified-prewindow-quote-review.json) · [CME trading hours](https://www.cmegroup.com/markets/equities/sp-500-and-nasdaq-100-futures.html)

A follow-up Windows regression showed that a contract change on the first
poll could still seed the freshness baseline before any usable quote existed.
The check now runs before retaining the first sample as well. After a failed
selection, the restored contract needs its own fresh two-sided price. The
exact candidate passed all 257 Windows SDK checks. A short read-only probe is
reserved for 23:05 UTC, after the earlier comparison. The unopened December 7
02:30–04:10 UTC chart slot was rebound to this runtime with its original
predecessor and timing rules. Its standalone executable still matches the
reserved eight-hour fixture.
[Prior first-sample failure](../build/vps-qualification/quote-contract-cold-sample-prior-20261203/windows-quote-contract-after-delivery.json) · [Exact compile](../build/vps-qualification/quote-contract-cold-sample-20261203/results.json) · [Windows SDK checks](../build/vps-qualification/quote-contract-cold-sample-20261203/windows-quote-contract-after-delivery.json) · [Short probe reservation](../build/vps-qualification/quote-contract-cold-sample-20261203/paper-quote-check/launch.json) · [Unopened slot rebinding](../build/vps-qualification/paper-quote-cold-sample-matched-callbacks-20261207/verified-unopened-slot-rebinding.json)

After the session reopened, the exact candidate's private MNQZ6 quote
context returned a fresh pair on 322 of 381 pumps, including 33 quote
transitions. Pump median was 1.500 ms, p99 was 9.317 ms and the probe used
1.627% of one logical core. The two earlier baseline observations measured
6.923 and 6.783 ms pump p99. The shorter samples cover separate quote windows.
The installed primary-chart latency gate still requires the matched chart
measurement.
[Earlier comparison](../build/vps-qualification/quote-contract-after-delivery-20261203/paper-quote-check/verified-read-only-quote-results.json) · [Exact read-only probe](../build/vps-qualification/quote-contract-cold-sample-20261203/paper-quote-check/verified-read-only-quote-results.json)

The independent account histories remained continuous and flat through both
quote observations. The exact candidate's Windows inspector resolved the
archived ORB fill owner, rejected the wrong side and fingerprint, and left
all 41 restored files byte-identical. Its portable review includes this
recovery example, both pre-fix failures, the exact runtime and the verified
quote and inventory receipts. A clean extraction verified 226 files and
reproduced seven commands.
[Post-probe account check](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/verified-after-cold-quote-review.json) · [Windows recovery check](../build/vps-qualification/quote-contract-cold-sample-20261203/orb-archive-lookup/orb-archived-close.json) · [Paper review archive](../build/vps-qualification/paper-review-quote-contract-cold-sample-candidate-20261203.zip) · [Clean extraction](../build/vps-qualification/quote-contract-cold-sample-20261203/verified-clean-paper-review.json)

The refreshed partial-fill census verified 2,046 saved account captures
through 22:45 UTC. They contain 29 distinct multi-contract orders, six with
observed executions, and zero intermediate partial-fill observations. The
installed partial-fill case still requires a physical event. Windows also
confirmed the two upcoming measurement tasks and the standalone retention
reservation. An earlier retention fixture was still running at Below Normal
priority.
[Refreshed census](../build/vps-qualification/paper-partial-fill-census-20261203/refreshed-prewindow-2246-20261203.json) · [Windows task readback](../build/vps-qualification/quote-contract-after-delivery-20261203/paper-quote-check/verified-qualification-task-readback.json)

The earlier ordinary chart comparison's CPU sampler started at 23:13 UTC.
The independent readback confirmed advancing samples and Normal priority on
both the dedicated paper process and the original trading process. Its
declared 101-bar interval ran from 23:15 UTC to December 4 at 00:55 UTC.
The earlier working-leader build measured 1.4217 ms baseline p99 and 3.7317 ms
with one follower, an increase of 162.48% against the 5% limit. The medians
were 0.4691 and 0.8102 ms. The complete order histories for all three paper
accounts were unchanged across the measurement. Both test charts stopped
flat and the dedicated workspace closed. Windows restored its original
Below Normal priority at 00:56:02 UTC. The exact newer build retains its
separate scheduled comparison.
[Verified timing reproduction](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/verified-ordinary-timing-and-probe.json) · [Unchanged paper order inventories](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/verified-ordinary-window-account-inventory.json) · [Priority restoration](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/timing/host-cpu.priority.json)

The preceding GTD-validation build finished its standalone eight-hour Windows
soak at 23:45 UTC. The checksummed stream has all 481 samples, 4,800 settled
ledgers and 990 retained working tickets. Peak incremental private memory was
13.54 MiB. Final private memory was 12 KiB above warm-up, and final CPU was
0.183% of one logical core. The verifier reproduced the result from the raw
samples and terminal Windows receipt. The latest candidate uses a different
workload hash and retains its own scheduled soak.
[Verified eight-hour receipt](../build/vps-qualification/validated-gtd-expiry-20261203/soak-19dd1874a4c74d5eaf5e1b38e70d621c/eight-hours-verified.json)

A queued cancellation to make room for an explicit Join could still claim a
working follower entry after the Join expired. The router now journals the
reason for a correction-driven cancellation and checks current eligibility
before claiming it and again immediately before the SDK call. Losing the
window, losing the permitted price, or matching exposure through a concurrent
fill leaves the working order intact. A later strategy-authored withdrawal
can still cancel that order. The router marks a displaced order for recovery
when it observes the physical cancellation. If the preserved order later fills
and brings the confirmed strategy and follower quantities into sync, the
router clears the stale Join decision without submitting a market order.

The candidate compiled all five signals against the installed SDK and passed
767 Windows reducer checks, 250 Windows SDK adapter checks and all 15 Windows
command crash boundaries. The reducer reproduced all eight preserved paper
capture inputs and the 23-check November 30 VWAP incident locally and on
Windows. The candidate DLL is staged separately on the VPS.
[Prior cancellation failure](../build/vps-qualification/correction-cancellation-authorization-20261203/verified-prior-correction-cancellation-failure.json) · [Prior stale Join failure](../build/vps-qualification/correction-cancellation-retained-fill-20261203/verified-prior-retained-fill-failure.json) · [Exact build](../build/vps-qualification/correction-cancellation-retained-fill-20261203/results.json) · [Windows fixtures](../build/vps-qualification/correction-cancellation-retained-fill-20261203/verified-windows-retained-fill-and-replay.json) · [Preserved paper replays](../build/vps-qualification/correction-cancellation-retained-fill-20261203/verified-all-five-archived-replays.json) · [Staged runtime](../build/vps-qualification/correction-cancellation-retained-fill-20261203/staged-paper-runtime.json)

Both standalone Windows sustained runs with 1,000 mapped orders met the
resource targets at Normal priority. Reducer p99 was 0.404 and 0.359 ms,
dispatch p99 was 62.206 and 62.348 ms, and CPU was 4.867% and 5.413% of one
logical core. Mapped idle used 13.32 MiB and 0.052% of one core. All 1,000
mapped orders settled in the burst with zero pending commands. The fixture's
maximum GC pause was 10.940 ms. The full retention and installed chart timing
results are still open.
[Windows workload measurements](../build/vps-qualification/correction-cancellation-retained-fill-20261203/exact-mapped-windows-resources/verified-series.json) · [Recomputed resource and GC checks](../build/vps-qualification/correction-cancellation-retained-fill-20261203/verified-windows-behavior.json)

The retention smoke test settled 120 ledgers in one minute while retaining
990 mapped working orders. Windows reserved this build's independent
eight-hour test for December 5 at 14:55 UTC, after the preceding run. The
dedicated chart comparison for the same build is staged for December 7 from
02:30 to 04:10 UTC. Both charts have an empty entry window. The guarded
runner is waiting for the earlier comparison to close flat and requires
the unchanged paper inventories and the exact compiled runtime.
[Smoke result](../build/vps-qualification/correction-cancellation-retained-fill-20261203/soak-a095d25561bb4dc5b02b72770524a3aa/smoke-verified.json) · [Retention reservation](../build/vps-qualification/correction-cancellation-retained-fill-20261203/soak-a095d25561bb4dc5b02b72770524a3aa/launch.json) · [Chart timing declaration](../build/vps-qualification/paper-correction-retained-fill-matched-callbacks-20261207/manifest.json) · [Verified runner](../build/vps-qualification/paper-correction-retained-fill-matched-callbacks-20261207/verified-runner.json)

The matching Windows inspector recovered the original archived ORB fill
owner, rejected a different side or fingerprint, and left all 41 backup
files byte-identical. The portable paper review includes that recovery
example, the five signal sources, the staged runtime, the November incident,
and recorded ORB and VWAP cases. A clean extraction verified all 221 member
checksums and reproduced all eight commands.
[Windows capture replays](../build/vps-qualification/correction-cancellation-retained-fill-20261203/verified-windows-all-five-archived-replays.json) · [Recovery check](../build/vps-qualification/correction-cancellation-retained-fill-20261203/orb-archive-lookup/orb-archived-close.json) · [Paper candidate review](../build/vps-qualification/paper-review-correction-retained-fill-candidate-20261203.zip) · [Clean extraction](../build/vps-qualification/correction-cancellation-retained-fill-20261203/verified-clean-extraction.json)

The Windows SDK fixture reproduced a follower placement reaching the native
order method when the test profile kept the previous month's contract. The
SDK adapter now reads back the selected data feed, symbol, root, exchange,
category, currency and expiry under the profile lock before submitting an
order. The updated fixture isolated that follower and let the healthy follower
on the same profile continue. The exact SDK build compiled all five signals
and passed 250 Windows adapter checks. On the installed Paper Trader profile,
20 immediate managed readbacks of MNQZ6 matched the native results. The
managed getter took 0.102 ms at the median and 0.590 ms at the maximum in this
read-only sample. The standalone workload fixture is byte-identical to the
one used for the existing Windows stress, crash and scheduled retention runs.
[Prior fixture failure](../build/vps-qualification/follower-contract-readback-prior-20261203/windows-contract-readback-regression.json) · [Windows SDK checks](../build/vps-qualification/follower-contract-readback-20261203/windows-contract-readback-regression.json) · [Actual Paper Trader readback](../build/vps-qualification/paper-follower-contract-readback-20261203/verified-private-paper-contract-readback.json) · [Exact build](../build/vps-qualification/follower-contract-readback-20261203/results.json) · [Unchanged standalone fixture](../build/vps-qualification/follower-contract-readback-20261203/verified-unchanged-standalone-fixture.json)

The exact contract-readback runtime has its own 101-bar chart comparison
reserved for December 6, 23:45 UTC through December 7, 01:25 UTC. The two
charts use the same MNQZ6 data request and have fresh strategy IDs. Both entry
windows are empty. Windows verified the untouched staged copy and the exact
DLL. The waiter requires Friday's dedicated workspace to close flat before it
can open this copy during the reserved window. The retention run and the next
ORB workspace retain their declared slots. The paired chart result is pending.
[Timing declaration](../build/vps-qualification/paper-contract-readback-matched-callbacks-20261207/manifest.json) · [VPS staging](../build/vps-qualification/paper-contract-readback-matched-callbacks-20261207/staged-workspace.json) · [Verified runner](../build/vps-qualification/paper-contract-readback-matched-callbacks-20261207/verified-runner.json) · [CME Micro E-mini schedule](https://www.cmegroup.com/articles/faqs/micro-e-mini-equity-index-futures-frequently-asked-questions.html)

The installed Windows SDK fixture reproduced a Join that was still eligible
before the broker adapter selected the account and symbol, then expired during
selection and reached `PlaceOrder` on the earlier build. The router now checks
current authorization after account, contract and order parameter preparation,
immediately before the native call. The same boundary covers OCO placement,
amendment and cancellation. A market correction that loses its authorization
remains unsent and retains no submission audit. The fixture confirmed that
expiry restores the explicit Join choice, while an unexpired approval can
send once when its quote returns within bounds.

All five signals compiled against the exported SDK. Windows passed 248 SDK
adapter checks, and the candidate reproduced all eight archived signal replay
inputs and the 23-check November 30 incident fixture. The separately staged
DLL leaves installed chart cases on their declared versions.
[Prior Windows failure](../build/vps-qualification/correction-final-sdk-boundary-prior-20261203/windows-sdk-boundary-result.json) · [Updated Windows fixture](../build/vps-qualification/correction-final-sdk-boundary-20261203/windows-sdk-boundary-result.json) · [SDK compilation](../build/vps-qualification/correction-final-sdk-boundary-20261203/results.json) · [Archived replays](../build/vps-qualification/correction-final-sdk-boundary-20261203/verified-all-five-archived-replays.json) · [Staged DLL](../build/vps-qualification/correction-final-sdk-boundary-20261203/staged-paper-runtime.json)

The earlier reducer would still dispatch a queued cancellation of a standalone
target after the market correction had expired. The same order-retention check
now covers a mapped standalone exit that can settle the follower position.
The regression prepares the cancellation while eligible, waits through expiry,
and confirms that the still-working target can settle the follower without a
market order. The existing timely and post-dispatch expiry cases still pass.
The combined build passed 743 reducer checks and 248 SDK adapter checks on
Windows. All eight archived replays and the November 30 case reproduced their
original results on Windows. All 15 synthetic command crash boundaries passed.
Windows staged the separate runtime and reserved its
standalone eight-hour test for December 5 at 06:40 UTC, after the earlier
retention slot. The installed chart comparisons retain their existing
runtime versions and measurement windows.
[Prior standalone-exit failure](../build/vps-qualification/correction-retain-standalone-exit-20261203/standalone-exit-before-fix.json) · [Combined SDK build](../build/vps-qualification/correction-retain-standalone-exit-20261203/results.json) · [Windows verification](../build/vps-qualification/correction-retain-standalone-exit-20261203/verified-windows-standalone-exit-and-replay.json) · [Windows archive replays](../build/vps-qualification/correction-retain-standalone-exit-20261203/verified-windows-all-five-archived-replays.json) · [Crash tests](../build/vps-qualification/correction-retain-standalone-exit-20261203/order-crash-matrix-a640f2797475475093d84aa7f13fd277.json) · [Staging receipt](../build/vps-qualification/correction-retain-standalone-exit-20261203/staged-paper-runtime.json) · [Scheduled retention run](../build/vps-qualification/correction-retain-standalone-exit-20261203/soak-018f02faeba6435196a4b11c0045fa60/launch.json)

The combined Windows build's one-minute retention smoke settled 120 ledgers
while retaining 990 mapped working orders. The two standalone sustained runs
at Normal priority covered 1,000 mappings and 100 source changes per second.
They measured 0.356 and 0.352 ms reducer p99, 62.393 and 62.517 ms dispatch p99,
and 4.984% and 4.205% of one logical core. Mapped idle used 0.052% of one core
and 16.59 MiB of incremental private memory. The 1,000-change/s burst settled
every mapping in 12.721 seconds from the start of input, with no paused routes
or pending commands and 3.074 seconds dispatch p99. The process-scoped GC trace
recorded a maximum pause of 6.665 ms across 69 suspensions. These standalone
results use synthetic fills. The eight-hour and installed chart gates remain
open.
[Smoke receipt](../build/vps-qualification/correction-retain-standalone-exit-20261203/soak-018f02faeba6435196a4b11c0045fa60/smoke-verified.json) · [All four Windows workload results](../build/vps-qualification/correction-retain-standalone-exit-20261203/exact-mapped-windows-resources/verified-series.json) · [Independently recomputed resource evidence](../build/vps-qualification/correction-retain-standalone-exit-20261203/verified-windows-behavior.json)

A startup regression reproduced an exact order-ownership lookup waiting
behind the complete scan of 160 archive directories. The archive index now
yields between bounded batches when another cold-history request is queued.
Exact reads and retirement retain their relative order, and index misses
remain conservative until the rebuild finishes. The same test now retrieves
the exact result in three writer steps while the index is still rebuilding.
All five signals compiled against the installed SDK export. Windows passed
740 reducer checks, 236 SDK adapter checks, and the recorded ORB exit replay
with 21 transitions, four dispatches and both ledgers flat. The new shared
runtime is staged separately on the VPS. The installed chart tests retain
their declared builds.
[Startup regression](../build/vps-qualification/cold-index-yield-20261203/startup-index-regression.json) · [Exact SDK build](../build/vps-qualification/cold-index-yield-20261203/results.json) · [Windows verification](../build/vps-qualification/cold-index-yield-20261203/verified-windows-cold-index-and-replay.json) · [Staged runtime](../build/vps-qualification/cold-index-yield-20261203/staged-paper-runtime.json)

The exact candidate reproduced eight verified inputs from the all-five-signal
paper archive, including seven flat lifecycle replays and the recorded ORB
cancellation counterfactual. The November 30 VWAP fixture passed all 23 checks.
Windows reproduced all nine results with the same inputs and verified all 15
placement, modification and cancellation crash boundaries on the staged
fixture. The replays used archived order histories and issued no SDK commands.
[Local replays](../build/vps-qualification/cold-index-yield-20261203/verified-all-five-archived-replays.json) · [Windows replays](../build/vps-qualification/cold-index-yield-20261203/verified-windows-all-five-archived-replays.json) · [Windows synthetic crash matrix](../build/vps-qualification/cold-index-yield-20261203/order-crash-matrix-f540b3a4cfff458dbddca26b78951169.json)

Windows scheduled the exact candidate's standalone eight-hour retention run
for December 4 at 22:20 UTC, after the preceding retention run and the Friday
chart comparison. The one-minute smoke run settled 120 ledgers, retained 990
working tickets, and peaked at 13.43 MiB above process startup. The retention
reader now verifies one sample in each scheduled minute. A checksummed control
with two samples in the first minute and none in the second failed the new
check. All 21 archived reports reproduced exactly, including eight full
eight-hour runs. The exact candidate's eight-hour result remains open.
[Scheduled task](../build/vps-qualification/cold-index-yield-20261203/soak-b0b59c56cbaf4a4eb840ea9e489ec191/launch.json) · [Verified smoke run](../build/vps-qualification/cold-index-yield-20261203/soak-b0b59c56cbaf4a4eb840ea9e489ec191/smoke-verified.json) · [Archived report controls](../build/vps-qualification/cold-index-yield-20261203/verified-retention-cadence-archive-controls.json)

The exact candidate passed two standalone Windows sustained tests at Normal
priority with 1,000 mappings across ten strategies and ten followers per
strategy. At 100 source changes per second, reducer p99 was 0.775 and 0.749 ms,
dispatch p99 was 63.257 and 62.974 ms, and CPU was 5.101% and 4.828% of one
logical core. Idle used 0.052% of one core and 16.61 MiB of incremental private
memory. The 1,000-change/s burst settled every mapping in 12.907 seconds from
the start of input, with no paused routes or pending commands and 3.105
seconds dispatch p99. The process-scoped GC trace measured a maximum 9.752 ms
pause across 68 suspensions. Both installed chart processes retained their
start identities and priorities during these synthetic measurements. The
installed whole-chart latency test remains open.
[Raw Windows workloads](../build/vps-qualification/cold-index-yield-20261203/exact-mapped-windows-resources/verified-series.json) · [Recomputed resource results and GC trace](../build/vps-qualification/cold-index-yield-20261203/verified-windows-behavior.json)

The checksummed installed capture for each signal was also measured against
its original router and account journals. Across 18 placements, the router
claim preceded physical Paper Trader order generation by 3–108 ms. The first
independent working or fill observation followed the claim by 412–2,020 ms.
Ten first observations showed a working order and eight showed a fill. For
eight cancellations, the independent terminal observation followed the claim
by 419–1,247 ms. These wall-clock intervals include observer callback delay.
Separate direct SDK driver captures contained 16 returns, spanning 2–25 ms
from claim through local preparation and synchronous SDK work, and one
uncertain modification without a return. The driver runs were calibration
cases on Paper Trader. Installed chart callback qualification remains open.
[Five-signal order receipt timings](../build/vps-qualification/cold-index-yield-20261203/verified-paper-order-receipts.json) · [Direct SDK driver timings](../build/vps-qualification/cold-index-yield-20261203/verified-direct-sdk-driver-timings.json) · [Reproduction commands](../multicharts/README.md)

The chart adapter restores native SL, TP and session-exit instructions in
one pass over its retained follower routes. It reuses the chart dictionary
and keeps the latest numeric trade episode, then the latest revision within
that episode. The Windows fixture confirmed that a withdrawn target on an
inactive route still wins by revision and that mutating the chart's copy leaves
the retained instruction intact. An isolated local benchmark measured 360 to 40 bytes per
refresh with an empty instruction set and 2,048 to 280 bytes with three
instructions on each of two routes. This measures allocations in the refresh,
and the 5% whole-chart latency gate still requires an installed comparison.
All five signals compiled against the exported SDK. Windows passed 163 host
fixture checks, 225 SDK adapter checks and the archived stopped-source Noise
replay. The standalone reducer-load executable is byte-identical to the
previous candidate. The eight generated paper study sources also match. The
new runtime is staged separately on the VPS, and the ongoing paper runs
retain their declared bindings.
[Benchmark](../build/vps-qualification/native-instruction-refresh-20261203/native-refresh-local-allocation.csv) · [Compiled candidate](../build/vps-qualification/native-instruction-refresh-20261203/results.json) · [Windows verification](../build/vps-qualification/native-instruction-refresh-20261203/verified-windows-host-and-replay.json) · [Staging receipt](../build/vps-qualification/native-instruction-refresh-20261203/staged-paper-runtime.json)

The isolated Paper Trader build also reuses a follower-list validation while
the source account, saved selection and input are identical. Every ordinary
callback still verifies the native primary, plugin, connection, confirmation,
application and contract root before it consults the per-study cache. The
Windows fixture loaded the exact staged DLL and passed 11 checks, covering
changed primaries, saved and fallback lists, symbol overrides, duplicate
followers and malformed settings. In two pairs of 100,000 isolated calls,
the unchanged selection allocated zero measured bytes per call, versus about
2,576 bytes when changing the raw input forced validation. Generated production
sources and the standalone load fixture match the preceding build. The versioned
DLL is staged separately. This result covers the selection check and the 5%
whole-chart qualification still requires a matched native run.
[Windows fixture and allocation measurements](../build/vps-qualification/paper-follower-selection-cache-20261203/verified-windows-follower-selection.json) · [Exact SDK build](../build/vps-qualification/paper-follower-selection-cache-20261203/results.json) · [Staging receipt](../build/vps-qualification/paper-follower-selection-cache-20261203/staged-paper-runtime.json)

The updated paper review contains the exact staged DLL, source snapshot, SDK
build manifest and recovery tools. A clean extraction verified 492 member
checksums and reproduced all 27 commands. Two replays were also rebuilt from
the saved physical account journals. On Windows the matching inspector found
the strategy owner of archived ORB fill 290 without changing any of the 41
files in the restored example. Lookups with a changed fingerprint or order
side were rejected. The archived chart comparisons still exceed the 5% limit.
The archive identifies the historical retention fixture separately from the
current fixture and records the earlier ORB divergence. The corrected ORB
exit, current retention result and matched chart timing remain open.
[Candidate review archive](../build/vps-qualification/paper-review-follower-cache-candidate-20261203.zip) · [Clean extraction receipt](../build/vps-qualification/paper-follower-selection-cache-20261203/extracted-candidate-paper-review.json) · [Windows recovery receipt](../build/vps-qualification/paper-follower-selection-cache-20261203/orb-archive-lookup/orb-archived-close.json)

A new ordinary 101-bar comparison pins that runtime and the same one-minute
MNQZ6 data request on two fresh study identities. The baseline has no
followers and the candidate has follower A. Both use an empty entry window,
and Windows verified the staged copy with all six Auto Trading switches and
25 arming inputs saved off. Offline controls rejected changed transmission,
entry window, follower and strategy identity. The eight installed paper
study files matched the candidate's generated sources at preflight.
[Timing declaration](../build/vps-qualification/paper-follower-cache-matched-callbacks-20261204/manifest.json) · [VPS workspace receipt](../build/vps-qualification/paper-follower-cache-matched-callbacks-20261204/staged-workspace.json) · [Workspace controls](../build/vps-qualification/paper-follower-cache-matched-callbacks-20261204/verified-layout-controls.json)

The reserved measurement window is December 4 from 14:10 to 15:50 Chicago
time. It follows the strict VWAP test and ends before the Friday CME close.
The guarded runner waits for the exact VWAP workspace to close flat, confirms
its dedicated recovery backup and checks the compiled DLL before opening the
timing copy. The sampler matches the original trading process's Normal priority
for the isolated paper chart interval and verifies restoration afterward. The
runner checks all 101 matched bars, the running module and the unchanged
independent physical order inventories. It was started in wait mode. The
5% gate still requires the actual comparison.
[Guarded runner](../build/vps-qualification/paper-follower-cache-matched-callbacks-20261204/run_declared.py) · [Verified runner hashes](../build/vps-qualification/paper-follower-cache-matched-callbacks-20261204/verified-runner.json) · [Sampler declaration](../build/vps-qualification/paper-follower-cache-matched-callbacks-20261204/scheduled-priority-measurement.json) · [CME trading hours](https://www.cmegroup.com/trading-hours) · [CME equity index session notice](https://www.cmegroup.com/notices/electronic-trading/2021/06/20210621.html)

The timing verifier now checks the declared runtime SHA-256 against the
installed binding receipt. It also requires scheduling counters and the
restoration receipt when the declaration specifies a priority-matched run.
Both archived 101-bar reports reproduced byte-for-byte. On copies of those
cases, the verifier rejected a changed binary hash with the same module ID,
a missing binding receipt and missing priority evidence. The queued runner
and workspace still match their saved hashes. The new timing result remains
open.
[Archived timing controls](../build/vps-qualification/paper-follower-cache-matched-callbacks-20261204/verified-archived-timing-proof-controls.json) · [Timing verifier](../scripts/compare_multicharts_callback_timing.py)

For a timing window that declares every one-minute bar, the verifier checks
each expected minute in order. A duplicated timestamp can have a different
chart bar ID and leave the count unchanged on both charts. It now fails
when it replaces a missing minute. The isolated controls reproduced that
case using both archived chart comparisons. Their original reports
reproduced byte-for-byte. When a separate priority schedule is present,
the host check requires the sampled paper and trading process identities
to match the schedule tied to the exact timing declaration.
[Full-window archive controls](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/verified-complete-minute-archive-controls.json) · [Focused rejection checks](../tests/test_multicharts_capture.py)

The eight generated paper study sources match between the timing build and
the staged Resume-guard build. In both the production and paper runtime
sources, the only difference is in `WorkingOrderBlocker`. Its two callers
review new routes and explicit Resume requests. The source comparison supports
using the scheduled run to assess ordinary completed-bar decisions. The
installed measurement will identify the binary it actually ran.
[Build comparison with both runtime hashes and source diffs](../build/vps-qualification/paper-follower-cache-matched-callbacks-20261204/verified-timing-build-lineage.json)

A host fixture exposed a source fault recovery gap. An incomplete strategy
decision paused the follower route. The prior Resume action could unpause it
while that study was still unable to capture orders. The router now blocks
submission and Resume for that source registration while still observing
its retained orders. Restarting the study recreates capture under the same
strategy identity and keeps the route paused. Resume still requires the
broker reconciliation checks. The strategy can then publish fresh decisions.
The guard latches before the diagnostic write.
[Prior host-fixture failure](../build/vps-qualification/source-capture-fault-regression-prior-20261203/regression.log) · [Compiled candidate](../build/vps-qualification/latched-source-capture-fault-20261203/results.json)

Windows passed 160 host fixture checks, 225 SDK adapter fixture checks and
the recorded stopped-source Noise replay. The candidate also reproduced all
six paper-derived replays from the consolidated archive. The reducer load
fixture is byte-identical to the fixture in the existing resource and soak
receipts. All eight generated paper studies also match their earlier sources.
The new shared DLL is staged separately on the VPS. The active and queued
cases keep their declared bindings, and the new guard still needs installed
chart evidence.
[Windows fixture receipt](../build/vps-qualification/latched-source-capture-fault-20261203/verified-windows-host-and-replay.json) · [Reproduced paper-derived replays](../build/vps-qualification/latched-source-capture-fault-20261203/verified-archived-signal-replays.json) · [Paper source comparison](../build/vps-qualification/latched-source-capture-fault-20261203/verified-paper-source-delta.json) · [VPS staging receipt](../build/vps-qualification/latched-source-capture-fault-20261203/staged-paper-runtime.json)

At 10:00 UTC the Overnight Bias ORB sold one MNQZ6 on the dedicated leader
and follower A. Both accounts had a 27,218.25 buy stop and 27,211.75 buy limit.
The primary stop filled, then the router requested cancellation of follower
limit 288. The follower broker cancelled both 288 and stop 289. The router
issued one cancellation. Both orders belonged to the same follower OCO.
Follower A remained short one with no resting orders. The trade's exit market
correction setting was off. A separate manual paper buy, order 290, restored
the physical account to flat at 10:04 UTC. Follower B stayed flat. The installed
recovery dialog allocated 290 to the ORB trade. A new capture confirmed that
all three accounts and the strategy ledger were flat with zero router commands.
[Observed order and router state](../build/vps-qualification/morning-shared-primary-20261203/observed-100011328457.json) · [Independent manual closing fill](../build/vps-qualification/morning-shared-primary-20261203/orb/manual-residual-close-fill.json)

The source candidate now retains the mapped local OCO when cancelling one leg
could remove the already-submitted exit that filled on the leader. It checks
the trade, side, physical group and remaining follower position. A market
correction that satisfies its captured policy can still cancel conflicting
orders and reconcile their fills before closing the remaining quantity. The
offline replay matched the three recorded placements and withheld the original
cancellation at journal sequence 2239. A subsequent follower fill requires
fresh paper evidence. The reducer regression also exercises a price move after
an eligible correction prepares cancellations. The queued cancellations expire
and both original exits remain available.
[Paper archive and candidate source](../build/vps-qualification/paper-review-orb-exit-20261203.zip) · [Extracted replay and 144 verified checksums](../build/vps-qualification/morning-shared-primary-20261203/orb/extracted-exit-review.json)

The corrected ORB paper test now has a dedicated exit verifier. It requires
both account-local OCO pairs to be working before the leader exits, the
same mapped exit to fill on the follower afterward, no router cancellation
of either follower leg before that fill, and matched flat settlement. The
verifier accepts the archived VWAP stop round trip with a 59 ms gap between
the two SDK fill observations. It rejects the prior ORB run at the unmatched
stop. The read-only verifier watches the active ORB monitor's captures and
preserves any qualifying evidence for replay. A follower-first fill leaves
this leader-first case open. A clean extraction of the VWAP control archive
verified 129 files and reproduced the installed runtime binding, the physical
order sequence and the reducer replay.
[Scoped paper controls](../build/vps-qualification/retained-exit-paper-controls-20261203/receipt.json) · [Portable review archive](../build/vps-qualification/retained-exit-paper-controls-20261203/vwap-portable-paper-review.zip) · [Clean extraction receipt](../build/vps-qualification/retained-exit-paper-controls-20261203/portable-extraction-receipt.json)

At 20:00:40 UTC the corrected ORB workspace's companion trace had recorded
the 20:00 close and advanced to bar 4010. The three independent paper account
journals still matched their armed byte boundaries, as at 19:45:53 UTC. The
order and exit verifiers remained running. This checks the observation
through the third eligible bar. The declared entry window runs through 20:30 UTC.
[Entry-window declaration](../build/vps-qualification/orb-exit-pair-retest-20261203/verified-entry-decision-clock.json) · [19:45 VPS receipt](../build/vps-qualification/orb-exit-pair-retest-20261203/observer-continuity-194553.json) · [20:00 VPS receipt](../build/vps-qualification/orb-exit-pair-retest-20261203/observer-continuity-200040.json)

An independent mid-window capture confirmed the ORB's registered leader,
follower and MNQZ6 contract. All three accounts were flat with no working
orders. The router had zero pending commands and no activity since arming.
[Mid-window registration and account proof](../build/vps-qualification/orb-exit-pair-retest-20261203/verified-midwindow-scope.json)

The paper review packager can include an inconclusive closed window alongside
completed trade cases. The archive keeps the saved workspace, installed binding,
and the three account journals and router journal at the start and end. A
clean extraction verified 163 files, reproduced two archived ORB and VWAP
empty-window results, and rejected a final capture taken before either entry
window ended.
[Closed-window review](../build/vps-qualification/paper-review-closed-no-entry-windows-20261203.zip) · [Clean extraction receipt](../build/vps-qualification/verified-closed-no-entry-review-20261203.json)

At 20:15 UTC the corrected ORB bought one MNQZ6 on the leader and follower A,
with market orders 320 and 323. Both held the same 27,658.50 stop and 27,668.50
target terms. The router sent the follower stop 325 and target 324 before the
leader stop 321 filled. The follower stop fill was observed 885 ms after the
leader stop fill. The router sent the follower target cancellation after that
follower fill. The leader target 322 and follower target 324 both ended
cancelled with zero fills. Both strategy ledgers were flat, follower B stayed
flat, and no market correction or manual close was needed.

The follower stop was observed as sent and then filled. The follower target's
working acknowledgement arrived after the leader stop fill. The stricter
test requiring both follower legs confirmed working before that leader fill
therefore remains open. The actual matched round trip passed 21 recorded
transitions and four dispatches on both the observed and latest staged reducers
on Windows and locally. The portable review reproduced all five commands after
checking the 134 packaged members.
The local monitor resumed from the captured trade using the declared build's
journal inspector after its earlier reader rejected the journal format.
[Installed ORB order attribution](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/observed-201502665343-signal-orders.json) · [Leader-first stop and dispatch proof](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/observed-201502665343-verified-leader-first-stop.json) · [Windows replay verification](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/observed-201502665343-verified-windows-replays.json) · [Portable review](../build/vps-qualification/paper-review-orb-matched-stop-exit-20261203.zip)

The earlier ORB build also reproduced the later trade's recorded dispatches.
That sequence leaves the cause of the later successful exit unresolved. Two
counterfactual replays insert a pump after the observed leader stop fill and
after the follower target acknowledgement. Both corrected reducers kept the
pair at each boundary with the follower stop fill still ahead. The archived
morning ORB divergence remains the independently observed premature-cancellation
case. The complete later journal interval independently accounted for all 12
command records across the four placements or cancellations and their sends
and acknowledgements.
[Recorded and counterfactual replay results](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/observed-201502665343-verified-extra-pump-controls.json) · [Complete command interval](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/observed-201502665343-verified-command-coverage.json)

The companion chart advanced through the last eligible close at 20:30 UTC.
The three account journals remained unchanged from the matched stop exit.
The window monitor continued to its scheduled flat audit and workspace closure.
[End-of-entry-window VPS receipt](../build/vps-qualification/orb-exit-pair-retest-20261203/observer-continuity-203042.json)

The dedicated Paper Trader window displayed a low-memory warning reporting
395.68 MB available. The warning blocked chart selection. Subsequent Windows
readbacks measured about 4.5 GiB available and confirmed both chart processes
under their original identities and priorities. At 20:45 UTC the observer
was still advancing and all three paper order journals remained unchanged
from the matched stop exit. These measurements leave the cause of the
temporary memory pressure unresolved.
[Native warning](../build/vps-qualification/orb-exit-pair-retest-20261203/dialog-inspect-f99420686487407397082eba365ba024.json) · [Windows process and memory readback](../build/vps-qualification/orb-exit-pair-retest-20261203/low-memory-readback.json) · [Flat-time observer receipt](../build/vps-qualification/orb-exit-pair-retest-20261203/observer-continuity-204508.json)

The scheduled audit verified the same ORB leader and follower order history,
with all three paper accounts flat and zero working orders or queued commands.
After the audited capture, the paper process accepted its own stop prompt.
The ORB chart's Auto Trading control matched the saved stopped control, and
the stopped account captures had the same three checksums as the trade and
final-audit captures. The dedicated workspace closed at 20:57 UTC. The
final journal included a later session-exit instruction for a different
episode with zero new tickets or commands. The original verifier stopped
at that untimed update. The updated verifier follows the recorded retirement
of the flat episode and reproduces the same 21 transitions and four dispatches
through the final audit. It still requires a recorded decision time for an
instruction change affecting a trade that can have live orders or exposure.
Both Windows reducers passed this replay. The strict resting-pair check now
reaches the order evidence and still finds missing pre-exit acknowledgements.
[Final order history](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/final-verified-order-history.json) · [Complete account history comparison](../build/vps-qualification/orb-exit-pair-retest-20261203/verified-physical-history-through-stop.json) · [Terminal journal delta](../build/vps-qualification/orb-exit-pair-retest-20261203/verified-final-tail-delta.json) · [Closed workspace](../build/vps-qualification/orb-exit-pair-retest-20261203/closed-paper-workspace.json)
[Final replay and strict result](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/final-audit-replay-verification.json) · [Windows replay receipts](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/final-audit-verified-windows-replays.json) · [Archived VWAP and earlier ORB controls](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/final-audit-archived-controls.json)

The standalone fixture from the build actually used in the ORB round trip
completed its eight-hour Windows retention run. All 481 samples verified.
The fixture settled 4,800 synthetic trade ledgers while retaining 990 mapped
orders. Peak private memory above startup was 16.53 MiB. At completion it
was 80 KiB above the warm-up baseline, and the first-to-last-quarter median
increase was 12 KiB. The latest staged build has a different fixture and
its own reserved retention run.
[Exact observed build and verified soak](../build/vps-qualification/orb-exit-pair-retest-20261203/verified-observed-build-eight-hour-soak.json) · [Windows soak evidence](../build/vps-qualification/paper-activation-and-terminal-recovery-20261203/soak-b8e386d524e840a69f75aec14923dd68/eight-hours-verified.json)

The latest sampler frames project one older soak to overlap the first 30
minutes of the queued 101-bar timing test. That sampler reported 0.20% of
one logical core and 28.73 MiB private memory. The paired test has its own
host scheduling counters and retains the original window. The projected
overlap depends on the soak's actual finish.
[Task status and sample readback](../build/vps-qualification/orb-exit-pair-retest-20261203/verified-soak-timing-overlap.json)

A separate stopped ORB workspace is staged on the VPS for the resting-bracket
test. It uses the same one-contract strategy and paper follower, a fresh
strategy identity, and an `ATR_k` of 0.12 compared with 0.03 in the observed
trade. The wider paper-only bracket gives both exits more opportunity to
receive working acknowledgements. Validation output is enabled so the next
window records decisions even if no entry occurs. The exact runtime and
workspace hashes verified. All six saved Auto Trading switches and 23 arming
and transmission inputs in that original copy are off.
[Stopped retest declaration](../build/vps-qualification/paper-orb-resting-pair-20261204/manifest.json) · [VPS staging receipt](../build/vps-qualification/paper-orb-resting-pair-20261204/staged-workspace.json) · [Workspace rejection checks](../build/vps-qualification/paper-orb-resting-pair-20261204/verified-workspace-controls.json)

The same ORB decision and flat times would overlap Friday's reserved chart
comparison. A separate dated copy is staged on the VPS for Monday,
December 7. Its ORB decisions start at 13:15 Chicago time, the flat cutoff
is 14:45, and the final audit is at 14:54. All six charts are saved with
Auto Trading off. The only configured transmission switch is on the named
paper ORB study. The waiting runner requires the Friday timing workspace
to have closed flat, verifies the compiled runtime and fresh paper account
baselines, and checks the exact leader and follower before enabling the
single chart. The reservation and staged readback leave the installed
bracket result open.
[Dated ORB declaration](../build/vps-qualification/paper-orb-resting-pair-20261207/manifest.json) · [VPS staged readback](../build/vps-qualification/paper-orb-resting-pair-20261207/staged-workspace.json) · [Verified runner and scope controls](../build/vps-qualification/paper-orb-resting-pair-20261207/verified-runner.json) · [Study source comparison](../build/vps-qualification/paper-orb-resting-pair-20261207/verified-predecessor-source-lineage.json) · [CME Micro E-mini trading hours](https://www.cmegroup.com/articles/faqs/micro-e-mini-equity-index-futures-frequently-asked-questions.html) · [CME holiday schedule](https://www.cmegroup.com/trading-hours)

The resting-pair verifier now follows the specific physical stop and target
that were present at the fill. Earlier physical pairs remain in the same
replay, including when a replacement retains a logical order key. The reader
uses the retired order's accepted terms, fill total and physical identity when
the terminal observation clears its active key. Synthetic controls preserved
that terminal observation, accepted cancellation of the retired target and
rejected early cancellation of the current target. The archived VWAP and ORB
replays reproduced byte-for-byte. The original ORB divergence and the later
ORB round trip without both working acknowledgements still fail this strict
check for separate reasons.
[Resting-pair verifier](../scripts/prepare_multicharts_mirror_replay.py) · [Archived compatibility checks](../build/vps-qualification/paper-orb-resting-pair-20261204/verified-resting-and-retired-order-compatibility.json)

The November 30 VWAP export now has a standalone regression command. With the
existing four-contract follower entry attributed to the strategy, the
permitted market correction closes four once. Disabled, late and adverse-price
cases retain four and report the reason. The manual-close control leaves the
position open even with correction enabled. The stop-only control mirrors
one stop for four contracts and creates no target. The fixture passed 23
checks locally and on Windows. The generated router and study sources match
the staged candidate. A clean extraction reproduced the incident checks and
the separate recorded VWAP OCO case. The export fixture is counterfactual and
does not establish attribution of the original account entry.
[Incident review archive](../build/vps-qualification/november-incident-scope-20261203/paper-vwap-correction-review.zip) · [Windows fixture receipt](../build/vps-qualification/november-incident-scope-20261203/verified-november-incident-windows.json) · [Clean extraction receipt](../build/vps-qualification/november-incident-scope-20261203/portable-extraction-receipt.json)

The two-fill OCO regressions exercise both follower execution orders, including
a second fill reported after cancellation and a repeated notification. The
follower's unintended short remains visible even when another strategy's long
makes the broker account net flat. Only a price-eligible, explicitly enabled
exit correction covers the short, and the peer strategy's ledger is preserved.
A separate regression reproduced the router reopening follower exposure after
a second leader exit reversed an already closed episode. Entry corrections now
reject terminal trades while the unexpected leader position remains visible
for reconciliation. Windows passed 731 reducer checks, 225 SDK adapter fixture
checks and the recorded stopped-source replay. The archived ORB and VWAP
lifecycle replays passed locally. The corrected DLL is staged on the VPS.
These are fixture and replay results. The staged paper cases retain their
declared runtimes.
[Prior failure](../build/vps-qualification/terminal-double-oco-20261203/leader-double-oco-prior.log) · [Windows fixture results](../build/vps-qualification/terminal-double-oco-20261203/verified-windows-race-and-replay.json) · [Recorded replay receipts](../build/vps-qualification/terminal-double-oco-20261203/recorded-replays.json) · [VPS DLL staging receipt](../build/vps-qualification/terminal-double-oco-20261203/staged-paper-runtime.json)

The exact double-OCO correction build passed both sustained Windows runs at
the trading process's Normal priority. At 100 source changes per second with
1,000 mapped orders, reducer p99 was 1.029 and 1.096 ms, event-to-dispatch p99
was 64.161 and 63.697 ms, and CPU use was 9.115% and 7.828% of one logical
core. Both runs stayed below the 2 ms, 100 ms and 10% targets. All four runs
in the predeclared previous–corrected–corrected–previous sequence settled the
same 1,000 mappings with zero paused routes and zero pending commands. The
independent verification matched both build hashes, recomputed the results
from the raw receipts, and confirmed that both chart processes kept their
original identities and priorities. The workload used a synthetic broker.
[Verified sustained comparison](../build/vps-qualification/terminal-double-oco-20261203/matched-normal-sustained/recomputed-series.json)

The same build used 0.130% of one logical core and 13.47 MiB of incremental
private memory at mapped idle. The ten-second burst at 1,000 source changes
per second settled all 1,000 mappings with zero paused routes or pending
commands. It drained in 12.858 seconds from the start of input, with a
3.106-second event-to-dispatch p99 under burst load. The process-scoped GC
trace recorded a 9.487 ms maximum pause across 68 suspensions. All 15 Windows
process-crash cases passed. The exact inspector recovered follower fill 290,
which had manually flattened the earlier ORB paper trade, with all 41 backup
files matching before and after inspection. A changed fingerprint and a lookup
on the leader side both failed.
[Verified resources](../build/vps-qualification/terminal-double-oco-20261203/verified-windows-behavior.json) · [Windows crash matrix](../build/vps-qualification/terminal-double-oco-20261203/order-crash-matrix-08a9b91620fe4867882f2bc108cdaaee.json) · [Archived ORB fill lookup](../build/vps-qualification/terminal-double-oco-20261203/orb-archive-lookup/orb-archived-close.json)

The frozen production runtime also passed a separate exit-reserve check in
the Windows CLR. Ten synthetic strategies shared ten follower accounts and
filled 1,000 entry mappings. An extra route and an extra entry were rejected
without adding journal records or withdrawing an admitted order. The reducer
then admitted 1,000 authored exit mappings. It rejected one further exit and
settled the admitted exits. Reopening the journal recovered every trade flat
with zero pending commands. Private memory was 20.33 MiB above startup at
entry capacity and 21.77 MiB above startup at the exit-reserve boundary. These
are point measurements from an unpaced standalone fixture. The paced load and
installed chart timing retain their own acceptance requirements.
[Fixture source](../build/vps-qualification/exit-reserve-capacity-20261203/ExitReserve.cs) · [Frozen runtime identity](../build/vps-qualification/exit-reserve-capacity-20261203/declaration.json) · [Windows capacity receipt](../build/vps-qualification/exit-reserve-capacity-20261203/verified-windows-capacity.json)

The same fixture ran against the exact production DLL compiled with the
Resume-guard source. Windows settled 1,000 entry and 1,000 exit mappings across
100 routes and recovered flat with zero pending commands. All three capacity
rejections passed. Incremental private memory reached 21.72 MiB at the reserve
boundary. The running paper and trading processes kept their original start
times and priorities during this standalone synthetic run.
[Exact build and fixture hashes](../build/vps-qualification/working-follower-resume-terms-20261203/exit-reserve/declaration.json) · [Windows capacity verification](../build/vps-qualification/working-follower-resume-terms-20261203/exit-reserve/verified-windows-capacity.json)

The paper review package for this build passed all 224 member checksums after
clean extraction. The extracted tools independently reproduced both recorded
paper replays, the resource report and archived ORB fill ownership. The
packager also reran all 15 crash outcomes against its matching reducer.
[Reviewed paper package](../build/vps-qualification/paper-review-terminal-double-oco-resources-and-recovery-20261203.zip) · [Extraction receipt](../build/vps-qualification/terminal-double-oco-20261203/extracted-current-recovery-review.json)

The consolidated paper review keeps the original account journals, strategy
binding receipts and replay inputs for the Noise, Relative Strength, Twin and
VWAP round trips. A clean extraction verified all 492 files and reproduced
all 27 documented commands on the double-OCO correction build. The extracted
Noise and Relative Strength account journals also reproduced their replay
inputs. The archive retains the earlier ORB divergence and manual recovery,
both completed chart latency comparisons, and the earlier completed soak.
For the second chart comparison it uses the independently captured 06:43 UTC
registration after Resume. That capture shows the candidate connected and all
three paper accounts flat before the 06:45 UTC first bar. Both completed
comparisons still exceed the 5% latency target.
[Consolidated paper review](../build/vps-qualification/paper-review-terminal-double-oco-signal-evidence-20261203.zip) · [Clean extraction results](../build/vps-qualification/terminal-double-oco-20261203/extracted-consolidated-signal-review.json)

Windows registered the exact build's eight-hour retention task for December 4
at 09:20 UTC, after the matched chart timing and the preceding retention task.
The worker checks the fixture and chart process identities before running at
Below Normal priority. The one-minute smoke run passed with 120 settled
ledgers, 990 retained tickets and 13.46 MiB peak incremental private memory.
The later Resume-guard fixture took this appointment. Windows retains the
earlier task and its files with the task disabled.
[Windows task receipt](../build/vps-qualification/terminal-double-oco-20261203/soak-159ef141784d46cf9fc0f4ab595dd0ac/launch.json) · [Verified smoke run](../build/vps-qualification/terminal-double-oco-20261203/soak-159ef141784d46cf9fc0f4ab595dd0ac/smoke-verified.json)

A fresh one-contract ORB paper copy was staged with its own strategy ID and
working-order observers. The next declared Chicago window is December 3,
13:15–14:30, with scheduled flattening at 14:45. The earlier diagnostic workspace
must finish and settle before the corrected runtime can be bound and the new
chart armed. The staged copy is all Auto Trading off.
[Retest declaration](../build/vps-qualification/orb-exit-pair-retest-20261203/manifest.json) · [Archive with the correction-price revalidation](../build/vps-qualification/paper-review-orb-exit-revalidation-20261203.zip)

The 1,000-mapping Windows fixture for the initial ORB fix finished a sustained
100-change/s run with a 1.714 ms reducer p99 and a 72.940 ms dispatch p99. Both
met their targets. It consumed 10.049% of one core against the 10% target.
The 1,000-change/s burst settled all 1,000 mappings with zero paused routes
and a 3,479.715 ms dispatch p99. The standalone eight-hour run finished at
18:40 UTC with 481 verified samples, 4,800 settled ledgers and 990 retained
working tickets. Peak incremental private memory was 13.48 MiB, and the
median private memory increased 64 KiB between the first and last sample
quarters. The Windows task returned exit code zero. These measurements cover
the fixture before cancellation revalidation. The current candidate's fixture
has a different hash and its own scheduled run.
[Windows resource receipts](../build/vps-qualification/oco-exit-with-correction-regression-20261203/resource-series-outcomes.json) · [Verified eight-hour result](../build/vps-qualification/oco-exit-with-correction-regression-20261203/soak-439a18f83715416e9758e185f25aec23/eight-hours-verified.json) · [Cancellation revalidation build and reducer checks](../build/vps-qualification/revalidated-oco-cancellation-20261203/results.json)

The current source keeps one native journal append handle open between
batches. The writer still flushes every batch to disk before advancing the
durable sequence. It closes the handle before atomic checkpoint replacement.
In two Windows runs of the trial, the reducer p99 was 1.503 and 1.489 ms,
CPU was 7.087% and 6.658% of one core, and dispatch p99 was 77.213 and
76.464 ms. The two comparison runs of the previous writer measured 2.146
and 2.114 ms reducer p99. All four runs settled 1,000 mappings with zero
pending commands. The Windows file-system regression held a live reader open
across a checkpoint, verified the archived tail and confirmed that the next
write advanced the replacement file. The trial passed the 15 process-crash
checks. The exact current build has its own qualification run.
At 100 changes/s it recorded 1.796 ms reducer p99, 74.515 ms dispatch p99
and 7.667% of one core, meeting all three sustained targets. The burst
settled the 1,000 mappings with no paused routes or pending commands.
All 15 crash boundaries and 206 installed SDK fixture checks passed on
this build. Its standalone eight-hour run ended at 18:51 UTC with 481 verified
samples, 4,800 settled ledgers and 990 retained working tickets. Peak
incremental private memory was 16.47 MiB, and the last-quarter median was
80 KiB above the first-quarter median. The fixture hash belongs to this
journal-writer build. The current candidate still has its own retention run.
[Alternating Windows runs](../build/vps-qualification/open-journal-writer-sustained-comparison-20261203) · [Exact build and source hashes](../build/vps-qualification/durable-open-journal-writer-20261203/results.json) · [Windows resource results](../build/vps-qualification/durable-open-journal-writer-20261203/resource-series-outcomes.json) · [Windows live checkpoint result](../build/vps-qualification/durable-open-journal-writer-20261203/windows-live-journal-checkpoint.json) · [Verified eight-hour result](../build/vps-qualification/durable-open-journal-writer-20261203/soak-e4d6687d4f0b403aaa6c75b9e352794a/eight-hours-verified.json)

The extracted journal-writer archive passed all 178 file checksums. It
reproduced the ORB and VWAP replays, the five Windows idle and sustained
resource checks, and the 15 process-crash cases. The unopened 101-bar callback
workspace was restaged on the exact missed-entry repair. The two chart
configurations and 17:15 through 18:55 Chicago measurement window remain in
the new declaration. Its callback measurements use the ordinary runtime.
The Windows updater fixture verified all eight paper study files, applied
the five reviewed source changes, rejected an external edit and restored the
original bytes. The real chart run follows the settled ORB retest.
[Journal-writer archive](../build/vps-qualification/paper-review-orb-vwap-and-resource-20261203.zip) · [Archive verification](../build/vps-qualification/durable-open-journal-writer-20261203/extracted-current-candidate-review.json) · [Exact-build callback declaration](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/manifest.json) · [Windows updater verification](../build/vps-qualification/cancelled-market-entry-recovery-20261203/watched-file-update-fixture.json)

The stopped morning workspace backup contains 41 verified journal and history
files. A Windows restore into a separate directory recovered the full archived
ORB ledger and identified paper fill 290 as the manual close allocated to
that episode. The same lookup matched after extracting the 224-member review
archive. A changed fingerprint and a leader-side lookup both failed. The new
bounded Join workspace then reopened with two isolated routes. Both resumed
through the installed settings with independently verified flat accounts,
empty ledgers and zero working orders.
[Candidate and recovery archive](../build/vps-qualification/paper-review-orb-vwap-with-recovery-20261203.zip) · [Windows restore receipt](../build/vps-qualification/morning-shared-primary-20261203/verified-vps-orb-restore.json) · [Two resolved paper routes](../build/vps-qualification/bounded-join-and-paper-reconnect-20261203/flat-resume-complete.json)

At 11:23:17 UTC the installed dialog approved a Join for follower A after it
missed the leader's one-contract buy. Follower B had already entered. The
attributed leader fill was 27,255.75. The router used a 408 ms-old ask of
27,255.25 at submission, within the declared four ticks. Paper order 294
filled one MNQZ6 at 27,255.00. The independent journals confirm one new order
on A and no new orders on the leader or B during the Join. The next authored
Flat closed all three accounts through orders 295–297. The original entry
and exit mappings remained available in both retired strategy ledgers.
[Verified installed Join](../build/vps-qualification/bounded-join-and-paper-reconnect-20261203/verified-join-outcome.json) · [Settled round trip and retained ledgers](../build/vps-qualification/bounded-join-and-paper-reconnect-20261203/verified-join-flat-ledgers.json)

An independent audit verified all four durable records of the filled Join,
2386 through 2389. The operator's approval preceded preparation, and the
exact submitted correction kept the same order terms, quote check and route
through completion. The claim followed preparation by 100 ms. Paper Trader
generated order 294 five milliseconds after the claim, and the independent
observer recorded the fill 924 ms after generation. These times include the
observed paper processing and event delivery. The separate installed Skip
and expired Join captures each contain their complete decision interval and
zero follower commands. The review archive preserves the original filled-Join
runtime and raw account histories. Clean extraction verified 320 checksummed
members and reproduced all ten documented offline commands. The audit also
rejected four altered inputs including a missing approval, an extra command,
a substituted quote and a claim after the order was generated.
[Paper recovery review](../build/vps-qualification/paper-review-missed-entry-command-history-20261204.zip) · [Clean extraction and verified command windows](../build/vps-qualification/missed-entry-command-history-20261204/verified-clean-extraction.json) · [Order receipt verifier](../scripts/verify_multicharts_order_receipts.py)

The staged Resume-guard build reproduced the recorded Join from a copy of the
original journal and the independent paper fill. It matched the persisted
correction audit, issued one replay dispatch for follower A and left follower B's
ledger unchanged. The no-consent, expired and adverse-price controls produced
zero dispatches. The archived expired Join and explicit Skip each left the
follower flat with no commands. The exact Windows executables matched the local
results. The same build's inspector reproduced the earlier flat and working
reconnect audits from saved paper records, including unresolved ownership of
the rebuilt working orders. These checks replay captured and counterfactual
inputs. The installed cancellation-review control remains open. Clean
extraction checked 16 archive members and reproduced all three replay commands.
[Recovery replay archive](../build/vps-qualification/working-follower-resume-terms-20261203/recorded-join-recovery/recorded-recovery-review.zip) · [Windows results](../build/vps-qualification/working-follower-resume-terms-20261203/recorded-join-recovery/verified-windows-join-replay.json) · [Reconnect audit](../build/vps-qualification/working-follower-resume-terms-20261203/recorded-join-recovery/verified-reconnects.json) · [Clean extraction receipt](../build/vps-qualification/working-follower-resume-terms-20261203/recorded-join-recovery/clean-extraction.json)

The dedicated Paper Trader profile disconnected at 11:24:44.490 UTC and
reconnected at 11:24:59.781 UTC. The durable journal recorded both transitions
on each follower route. Each route stayed isolated after reconnection until
an explicit Resume in the installed settings. Independent order histories
confirmed that the leader and both followers stayed flat with zero working
orders, new physical orders or router commands. After both routes resumed, the
chart's Strategy Automation control was off. The working-order reconnect case
remains open.
[Native and durable connection evidence](../build/vps-qualification/bounded-join-and-paper-reconnect-20261203/verified-native-route-cycle.json) · [Post-Resume capture](../build/vps-qualification/bounded-join-and-paper-reconnect-20261203/after-profile-cycle-90.json) · [Paper review archive](../build/vps-qualification/paper-review-bounded-join-and-flat-reconnect-20261203.zip) · [Extracted replays and 152 verified checksums](../build/vps-qualification/bounded-join-and-paper-reconnect-20261203/extracted-join-and-reconnect-review.json)

The current build's inspector reopened four captured journals at the Join
decision, Join fill, flat settlement and post-Resume boundaries. Each replay
matched the original Windows state. The stopped paper backup verified 51 files,
including its retained order history.
[Current-build recovery comparison](../build/vps-qualification/bounded-join-and-paper-reconnect-20261203/current-inspector-join-reconnect-recovery.json) · [Stopped paper backup receipt](../build/vps-qualification/bounded-join-and-paper-reconnect-20261203/stopped-router-backup.json)

At 11:47 UTC the controlled reversal case filled two MNQZ6 contracts on the
leader (order 298) and follower B (299). Follower A's mapped market order 300
stayed submitted through the next completed strategy decision. That decision
withdrew the pending entry and the router cancelled 300 once. The order
ended with zero fills. The existing build showed exposure divergence without a
Join or Skip choice for this cancelled order. The reversal was withheld. An
authored Flat sold two on the leader and B (orders 301 and 302). A stayed flat,
and all three accounts settled with zero working orders and router commands.
[Captured divergence and settlement](../build/vps-qualification/controlled-reversal-and-paired-callback-phases-20261203/verified-entry-divergence-flat.json)
[Journal withdrawal and broker events](../build/vps-qualification/controlled-reversal-and-paired-callback-phases-20261203/verified-withdrawn-market-entry.json)

The source now requires an explicit Join or Skip when the strategy withdraws
an attributed entry and the follower's mapped order is definitively cancelled
with its entire trade unfilled. An exact late fill on the original order can
reconcile the open exposure without another order. The regression fails on the
prior core. The new build passed 666 reducer assertions and 206 Windows SDK
adapter checks. The amended callback diagnostic uses the independently flat
accounts and the original paired chart settings. The installed reversal and
the new cancellation-recovery behavior still need paper results. The repaired
runtime is staged on the VPS and its exact eight-hour settlement run started at
11:56 UTC.
[Prior-core regression result](../build/vps-qualification/cancelled-market-entry-recovery-20261203/missed-entry-prior-core-regression.json) · [New build](../build/vps-qualification/cancelled-market-entry-recovery-20261203/results.json) · [Diagnostic amendment](../build/vps-qualification/controlled-reversal-and-paired-callback-phases-20261203/timing/settled-entry-divergence-amendment.json)

The diagnostic charts captured 25 matched one-minute decisions from 12:04
through 12:28 UTC with verified empty and one-follower selections and follower
transmission disabled. The baseline p99 was 1.305 ms and the candidate p99 was
1.649 ms, an increase of 26.37%. The largest paired delays were concentrated
in the qualification scope check. Its connected-profile, plugin, account and
contract checks still run on ordinary callbacks. The paper-only generator now
reads the broker's full account list only to describe a rejected scope.
Eight deterministic production DLL rebuilds and the Windows load fixture were
byte-identical. Hashes verified all eight installed paper study files before
the unopened 101-bar scenario was pinned to the optimized paper runtime.
[Paired diagnostic result](../build/vps-qualification/controlled-reversal-and-paired-callback-phases-20261203/timing/matched-callback-result.json) · [Callback phases](../build/vps-qualification/controlled-reversal-and-paired-callback-phases-20261203/timing/paired-phase-differences.json) · [Identical production build](../build/vps-qualification/paper-scope-fast-check-20261203/verified-unchanged-production.json) · [Pinned ordinary comparison](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/manifest.json)

Reproducing the 25 raw phase pairs gives a diagnostic estimate of which part
of those callbacks shaped the tail. Capping each candidate scope check at that
bar's baseline scope time moves the calculated p99 from 1.649 to 1.094 ms.
Capping all work after scope instead moves it to 1.581 ms. The measured baseline
was 1.305 ms. The latest guard already reads the full account list only on
rejection and caches the deterministic follower selection check. Its native
scope checks still run on each ordinary live callback. The estimates describe
the older instrumented run. The current build's acceptance uses its installed
101-bar whole-callback measurement.
[Reproduced diagnostic sensitivity](../build/vps-qualification/controlled-reversal-and-paired-callback-phases-20261203/timing/verified-phase-sensitivity.json) · [Exact current build](../build/vps-qualification/gtd-admission-verified-20261204/results.json)

The repaired reducer also passed seven archived paper replays covering
native exits, the ORB cancellation, opposing strategy positions and a manual
limit edit. For the separate working-order reconnect case, the workspace used
three scoped paper observers. Its native probe compiled against the installed
SDK and required one verified unfilled MNQZ6 limit per named paper account
before the connection cycle.
[Exact-build recorded replays](../build/vps-qualification/cancelled-market-entry-recovery-20261203/captured-case-replays.json) · [Working-order declaration](../build/vps-qualification/working-order-profile-cycle-20261203/manifest.json) · [Compiled probe](../build/vps-qualification/working-order-profile-cycle-20261203/compiled-observer.json)

The handoff installed the repaired runtime after the diagnostic charts stopped
flat and the exact-build Windows checks returned. The reversal, reconnect and
ORB scenarios use that runtime. The 101-bar comparison requires a separate
paper-only assembly reference after ORB. Each workspace transition
requires the preceding paper accounts flat, all physical orders terminal
and zero pending router commands. The ORB and timing windows retain their
original dates and chart settings.
[Exact-build sequence and input hashes](../build/vps-qualification/working-order-profile-cycle-20261203/declared-repaired-build-paper-sequence.json)

At 12:44 UTC the repaired reversal trial submitted a two-contract MNQZ6
market buy on each of the three paper accounts. Follower orders 304 and 305
were cancelled unfilled after the next authored decision. Leader order 303
stayed submitted with zero fills. The controller withheld the reversal. A
single manual cancellation of 303 remained scoped to the paper leader. The
independent account histories confirmed all three original orders cancelled
unfilled, all three accounts flat, and zero pending router commands. This
settled the attempted market test and admitted the separate working-limit
reconnect test. A reversal fill remains open.
[Continuous account and journal verification](../build/vps-qualification/working-order-profile-cycle-20261203/verified-reversal-initial-miss-flat.json) · [Single-order cancellation receipt](../build/vps-qualification/working-order-profile-cycle-20261203/paper-order-303-cancel-atomic-result.json)

A separate reversal case starts with one authored two-contract buy limit on
the leader and both selected followers. The verifier requires a matched long
position on all three accounts before the reversal. The reversal itself has
two market legs, closing two and opening one short in the next strategy
episode. The final market exit closes that short. Expected physical inventory
is three orders at the matched entry, nine after reversal, and twelve at flat.
The verifier preserves the earlier market-entry declaration and exercises
both directions. Substituting a limit on either reversal leg fails.

The new paper workspace is staged with a distinct strategy identity and an
empty command inbox. Windows verified its workspace and runtime hashes. All
six saved Auto Trading switches and 25 arming or transmission inputs are off.
The case opens after the dedicated paper accounts are available and verified
flat. It has yet to place an order.
[Reversal declaration](../build/vps-qualification/paper-limit-seed-reversal-20261204/manifest.json) · [Windows staging receipt](../build/vps-qualification/paper-limit-seed-reversal-20261204/staged-workspace.json)

The reversal controller prepares the two-contract buy limit at the verified
offer and rejects a stale quote. Before reversing, it checks the physical
fill, accepted limit and strategy trade allocation on all three accounts.
Before the final close, it also proves that the two-contract exit belongs to
the original trade and the short entry belongs to the next trade. It checks
that the current callback still has the same paper identity, runtime and
signed strategy position before posting. An earlier action's receipt and
source claim are required for each later action. The quote check reproduced
the offer in an archived independent capture and rejected it after expiry.
Windows accepted three synthetic action requests and rejected seven changes,
including an off-tick price, wrong reversal side, missing previous action,
and changed source, runtime or workspace. Validation left the command inbox
empty. The installed reversal remains pending.
[Guarded reversal controller](../build/vps-qualification/paper-limit-seed-reversal-20261204/prepare_action.py) · [Archived quote control](../build/vps-qualification/paper-limit-seed-reversal-20261204/verified-archived-offer-control.json) · [Windows validation receipt](../build/vps-qualification/paper-limit-seed-reversal-20261204/verified-post-action-worker.json)

The newer reversal copy is staged on the source-capture fault guard build.
Its only changed workspace settings are the two controlled source inputs and
the attribution directory. All six chart Auto Trading switches and all three
independent account observers' arming inputs are off. Windows verified the
new workspace and runtime hashes and reran the three accepted and seven
rejected action requests. The action inbox stayed empty. A guarded opening
process is waiting for the observer-transfer workspace to close with all
three accounts flat and no working orders or commands. It compares that
closure with the opened reversal workspace's independent order inventories.
[Verified workspace changes](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/verified-armed-layout.json) · [VPS staging receipt](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/staged-workspace.json) · [Windows action controls](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/verified-post-action-worker.json) · [Opening checks](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/verified-opening-helpers.json)

The new activation controller selects only the declared source chart after
that opening. It requires a fresh, unchanged flat inventory, an empty
source inbox, a stopped source callback with the exact compiled module and
the expected paper identity, and a matching native confirmation dialog.
The later source receipt requires the same active chart and both follower
registrations. Offline validation accepted an archived physical paper
callback and rejected nine altered or stale inputs. Activation and the
three order phases still require the installed run.
[Activation controller](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/activate_source.py) · [Archived-callback controls](../build/vps-qualification/paper-limit-seed-reversal-armed-20261204/verified-activation-controls.json)

The separate reconnect trial verified resting buy limits 306, 308 and 307
for one MNQZ6 at 26,876.75 on the leader, A and B. MultiCharts held the
disconnect at its unfilled-order warning. The guarded **Do Not Cancel
Order(s)** response left the leader limit active. The independent observer
recorded the profile disconnected at 13:02:24.106 UTC and reconnected at
13:02:39.306 UTC. The three histories show each order change from Submitted
to Saved to Submitted. The local order IDs, broker IDs, quantity and price
matched, and the recovered rows carried new generation times. The leader
row lost its strategy wire tag. Both follower routes remained isolated with
zero pending commands and no replacement orders. This verifies isolation
through an actual working-order reconnect. The restored order identities
still require reconciliation.
[Native observer receipt](../build/vps-qualification/working-order-profile-cycle-20261203/working-profile-observe-working-qualification-profile-result-1b15593149a9491d9cd0448bd9bb1800.json) · [Recomputed order fingerprints and route transitions](../build/vps-qualification/working-order-profile-cycle-20261203/verified-working-profile-working-reconnect-verified-0.json) · [Working reconnect review archive](../build/vps-qualification/paper-review-working-reconnect-isolation-20261203.zip) · [Independent extraction and replay](../build/vps-qualification/working-order-profile-cycle-20261203/extracted-working-reconnect-isolation-review.json)

At 13:11 UTC a dedicated Paper Trader SDK worker cancelled the three exact
restored limits. The independent account histories confirmed the same three
physical identities terminal with zero fills. The router journal had zero
pending commands and retained both affected routes in isolation. Reopening
the saved journal with the exact build reproduced the Windows inspector state.
This settled the paper accounts for the next scenario while preserving the
unresolved ownership records.
[Independent terminal account audit](../build/vps-qualification/working-order-profile-cycle-20261203/verified-restored-limits-settled.json) · [Reopened journal comparison](../build/vps-qualification/working-order-profile-cycle-20261203/restored-limits-terminal-local-recovery.json)

The **Reconcile cancelled entries** action verifies current broker evidence for
the selected unfilled entry while its source has Auto Trading off. It retains the
original physical references, records the observed cancellations, and leaves each
follower paused. The replay loaded a copy of the installed journal and the three
independently verified SDK rows. Both follower ledgers reopened with the terminal
proof and zero queued commands. The replay exercises the reducer and journal.
See the December 4 evidence above for the installed confirmations.
[Recorded cancellation replay](../build/vps-qualification/paper-activation-and-terminal-recovery-20261203/recorded-terminal-recovery-verified/verified-result.json)

The installed review workspace opened at 01:01 UTC after the timing charts
closed. The fresh observer reported leader order 306 as Saved with its original
authored fingerprint. The preceding paper workspace had recorded the same
broker ID cancelled under its rebuilt fingerprint. Followers 307 and 308
remained cancelled with zero fills. An independent native profile inspection
reported zero active orders, open positions or emulated orders. The router
retained the Saved state as unresolved, kept both affected routes paused and
queued zero commands. The startup review stopped at its terminal-order check.
[Verified live Saved-order evidence](../build/vps-qualification/paper-stopped-cancellation-review-20261204/verified-saved-leader-after-open.json)

The first ORB retest stopped during historical recalculation at 13:19 UTC.
MultiCharts reported Auto Trading active before providing a primary account.
The paper guard now defers account admission until a live callback and requires
the exact paper identity before transmission. Study Editor compiled the new shared
paper reference at 13:28 UTC after the previous workspace closed flat. The saved
60-file journal backup was verified before the reference changed. The updated
reference has 680 passing reducer assertions and 206 passing installed SDK fixture
checks. The fixture rerun corrected the argument count of a reflected test call.
[Warm-up trace](../build/vps-qualification/orb-exit-pair-retest-20261203/activation-without-primary/orb/registration-trace-1322.json) · [Installed reference](../build/vps-qualification/paper-activation-and-terminal-recovery-20261203/verified-compiled-bindings.json) · [SDK fixture rerun](../build/vps-qualification/paper-activation-and-terminal-recovery-20261203/windows-sdk-fixture-corrected/windows-sdk-checks.txt)

The exact paper activation build passed Windows sustained and idle thresholds
and all 15 synthetic crash cases. At 100 changes/s across 1,000 mappings the
reducer p99 was 1.072 ms, dispatch p99 was 73.434 ms, and CPU was 5.531% of one
logical core. Incremental mapped memory was 13.40 MiB. All 1,000 mappings also
settled after the burst. The observed maximum GC suspension was 121.305 ms in
the separate process trace. The eight-hour measurement started at 13:25 UTC.
The installed ordinary chart comparison is still pending.
[Exact activation build resource verification](../build/vps-qualification/paper-activation-and-terminal-recovery-20261203/verified-windows-behavior.json)

The cancellation lookup now verifies the leader through its connected strategy
profile and retained physical order. The follower still requires an exact account
match in the manual-trading catalogue. This allows a strategy primary outside that
catalogue to supply cancellation evidence. The new build compiled all five signals
and passed 209 installed SDK fixture checks, including exact terminal-row selection,
duplicate terminal rows, and collection reload during review. Its standalone load
fixture is byte-identical to the one used for the ongoing soak. The active ORB
retest remains pinned to its declared paper assembly.
[Updated source build](../build/vps-qualification/terminal-review-verified-source-20261203/results.json) · [Installed SDK fixture](../build/vps-qualification/terminal-review-verified-source-20261203/windows-sdk-checks.txt) · [Load fixture identity](../build/vps-qualification/terminal-review-verified-source-20261203/verified-identical-load-binary.json)

ORB registered on the 07:45 Chicago bar with the declared paper leader and
follower A. The preflight confirmed all three accounts flat, zero working orders
and zero pending commands. It also compared the prior reconnect routes against
their earlier settlement capture. Both ledgers remained paused and unchanged,
and every physical order mapped to those two episodes remained cancelled with
zero fills. The verifier rejected a receipt that substituted another cancelled
order. The independent observers are monitoring the declared ORB entry window.
[Verified ORB registration and preflight](../build/vps-qualification/orb-exit-pair-retest-20261203/orb/preflight-verified-cancelled-peers.json)

At 19:09 UTC, the dedicated case's observer was still recording callbacks
from the pinned module. The three monitored Paper Trader journals still
matched their pre-entry byte counts. A fresh router and account snapshot
confirmed the declared route was connected and unpaused, all three accounts
were flat, and there were zero working orders or pending commands before the
19:15 UTC entry window. The 19:16 UTC snapshot confirmed the same connected
route and continuous account histories, with no new orders or executions yet.
[VPS observer continuity](../build/vps-qualification/orb-exit-pair-retest-20261203/observer-continuity-190958.json) · [Verified pre-window snapshot](../build/vps-qualification/orb-exit-pair-retest-20261203/verified-prewindow-readback.json) · [Verified early-window snapshot](../build/vps-qualification/orb-exit-pair-retest-20261203/verified-early-window-readback.json)

The pinned ORB chart uses 15-minute MNQZ6 bars in CME exchange time. The
strategy evaluates at bar close and requires the bar time to be strictly
after the 19:15 UTC range end. Its first possible entry decision is therefore
the 19:30 UTC close. The observer advanced one bar across the range boundary.
The 19:31 UTC check observed the next bar on the same pinned module, with all
three account journal lengths still at their opening values.
[Chart and decision-time check](../build/vps-qualification/orb-exit-pair-retest-20261203/verified-entry-decision-clock.json) · [First eligible bar follow-up](../build/vps-qualification/orb-exit-pair-retest-20261203/observer-continuity-193126.json)

Retirement now indexes the exact fingerprints from a cancellation review
alongside the original order identities. A repeated terminal observation leaves
the ledger on disk. Changed state, quantity or execution evidence retrieves the
ledger and blocks Resume for the affected route until the orders are reviewed.
The new identity supplies cancellation evidence only. It cannot authorize a
copied order or allocate a fill. The copied VPS journal replay found all three
recorded cancellation identities after retirement, including the leader identity
shared by the two follower ledgers. The build passed 682 reducer checks and 217
installed SDK fixture checks.
[Exact archive replay](../build/vps-qualification/reviewed-cancellation-retention-20261203/recorded-terminal-and-archive-recovery/verified-result.json) · [Windows SDK fixture](../build/vps-qualification/reviewed-cancellation-retention-20261203/windows-sdk-checks.txt)

The first sustained Windows run of this candidate settled all 1,000 mappings
at 1.877 ms reducer p99 and 73.351 ms dispatch p99. Its 10.131% CPU use exceeded
the 10% sustained target. The burst settled all mappings with zero pending
commands. The separate idle, GC, crash and soak checks were started for the same
load executable. Installed chart timing remains a separate gate.
[Sustained and burst measurements](../build/vps-qualification/reviewed-cancellation-history-20261203/resource-series-outcomes.json) · [Verified load-binary identity](../build/vps-qualification/reviewed-cancellation-retention-20261203/windows-resource-build-equivalence.json)

The declared four-run comparison alternated the earlier and archive builds.
The archive build used 8.292% and 7.786% of one core, with reducer p99 at
1.768 and 1.595 ms and dispatch p99 at 73.898 and 69.221 ms. Both repeat runs
met the three sustained thresholds and settled all 1,000 mappings. The first
10.131% CPU result remains part of the record. All 15 process-crash checks
passed, and the exact eight-hour soak started at 13:52 UTC and passed its
one-minute smoke check.
[All four sustained reruns](../build/vps-qualification/reviewed-cancellation-history-20261203/sustained-alternating-repeat/completed-series.json) · [Exact resource and crash log](../build/vps-qualification/reviewed-cancellation-history-20261203/windows-exact-checks.log)

Reconnect baselines, newly attached strategies and explicit Resume now check
each retained working leader order before copying. The check requires the mapped
fingerprint, authored name, dated contract, OCO link, terms and cumulative fills.
If the platform relabels a restored working leader as manual, the affected
strategy routes remain isolated. An independent strategy on the same follower
can continue when its own attribution remains sound. The installed SDK fixture
exercises a valid working order, the relabelled reconnect, and an order with the
original fingerprint but altered terms. All 219 fixture checks passed. The test
and host-only change uses the same standalone load binary as the archive build.
[Source and installed SDK compilation](../build/vps-qualification/working-leader-resume-proof-20261203/results.json) · [Windows SDK fixture](../build/vps-qualification/working-leader-resume-proof-20261203/windows-sdk-checks.txt)

A read-only installed SDK check of the same settled orders confirmed that
leader 306 now belongs to the native **Manual Trading** context, with no
workspace or wire tag. Both restored follower orders report the same native
strategy and chart IDs as 306. The original authored control from the same
source, order 303, retains its workspace, wire tag and different native ID.
The ORB control 286 also retains its authored context. The shared native ID on
the restored rows cannot prove that 306 still belongs to the selected strategy.
This reconnect requires explicit reconciliation while the independent fills and
orders remain observable.
[Native ownership readback with authored controls](../build/vps-qualification/working-order-profile-cycle-20261203/rebuilt-native-attribution/interactive-retry/verified-native-order-ownership.json)

The Windows replay loaded the original working-order journal and the exact
before and after broker rows. Both original leader/follower pairs passed
the current guard. Substituting the actual rebuilt leader while retaining the
original follower rows independently blocked both routes. With all three
rebuilt rows, the complete baseline left both routes isolated with zero
commands. This replay used copied state and exercised the installed SDK types.
[Recorded Windows guard replay](../build/vps-qualification/working-leader-resume-proof-20261203/recorded-reconnect/verified-windows-working-leader-replay.json)

The follower's fresh-order review now compares each working row with its
accepted terms, cumulative fills and account-local OCO group as well as its
physical fingerprint. The old check passed a changed stop price when the
fingerprint was unchanged. The new check rejects that case and the matching-ID
controls for changed quantity, fill, OCO membership and time in force. Windows
passed all 236 installed-SDK fixture checks. The recorded reconnect still
accepted the original working pairs and isolated both routes when the leader
was rebuilt. Replaying only the rebuilt follower A row through the follower
observer isolated A while B stayed available. Both replays used copies of the
journal and issued zero broker commands. The versioned runtime is staged on
the VPS. Active and scheduled paper cases retain their declared bindings.
[Before-and-after Windows checks](../build/vps-qualification/working-follower-resume-terms-20261203/verified-windows-follower-resume-terms.json) · [Recorded reconnect replay](../build/vps-qualification/working-follower-resume-terms-20261203/recorded-reconnect/verified-windows-working-leader-replay.json) · [Exact SDK build](../build/vps-qualification/working-follower-resume-terms-20261203/results.json) · [VPS staging receipt](../build/vps-qualification/working-follower-resume-terms-20261203/staged-paper-runtime.json)

The exact Resume-guard fixture passed both Windows sustained runs with 1,000
mapped orders at Normal priority. At 100 source changes per second, reducer
p99 was 1.151 and 1.159 ms, dispatch p99 was 63.937 and 64.203 ms, and CPU was
7.592% and 9.426% of one logical core. Mapped idle used 0.052% of one core and
16.63 MiB incremental private memory. The 1,000-change/s burst settled every
mapping in 13.051 seconds from the start of input, with zero paused routes or
pending commands and 3.228 seconds dispatch p99. The process-scoped GC trace
recorded a 7.259 ms maximum pause across 68 suspensions. The exact build also
passed all 15 crash boundaries. These standalone results cover synthetic
fills. Both installed chart processes kept their original priorities and start
identities during the measurements. Installed chart timing remains open.
[All four Windows workload runs](../build/vps-qualification/working-follower-resume-terms-20261203/exact-mapped-windows-resources/verified-series.json) · [Independently verified resource report](../build/vps-qualification/working-follower-resume-terms-20261203/verified-windows-behavior.json) · [Windows crash matrix](../build/vps-qualification/working-follower-resume-terms-20261203/order-crash-matrix-9722a89569db4f5e8cde80eddd7a566b.json)

The exact Resume-guard fixture has the December 4 09:20 UTC retention slot.
Windows verified the uploaded fixture and reported the replacement scheduled
and the earlier qualification task disabled with its files preserved. The
eight-hour worker verifies the existing chart process identities and that the
earlier retention task has finished before starting at Below Normal priority.
The one-minute check settled 120 ledgers, kept 990 working tickets and reached
13.49 MiB peak incremental private memory. The eight-hour result is pending.
[Replacement task receipt](../build/vps-qualification/working-follower-resume-terms-20261203/soak-b126ae4ba0ee4395ae5b606d0a02c68f/launch.json) · [Verified smoke measurement](../build/vps-qualification/working-follower-resume-terms-20261203/soak-b126ae4ba0ee4395ae5b606d0a02c68f/smoke-verified.json)

Windows readback confirmed the exact scheduled task is Ready for 09:20 UTC,
with the same fixture, build manifest, sampler and launcher hashes. The
superseded task remains disabled. The preceding task is set for 01:05 UTC,
leaving 15 minutes between its planned eight-hour run and the new start.
The launcher checks that the preceding task has actually finished.
[Scheduled task and fixture readback](../build/vps-qualification/working-follower-resume-terms-20261203/soak-b126ae4ba0ee4395ae5b606d0a02c68f/verified-scheduled-slot-200438.json)

The consolidated Resume-guard review verifies the exact staged runtime,
source snapshot, standalone measurements and crash cases, four observed paper
round trips, and the earlier ORB divergence. A clean extraction verified 510
members and reproduced all 30 commands. The matching Windows inspector
recovered the original strategy owner of archived ORB fill 290. All 41 restored
files matched before and after the lookup, and the wrong-side and fingerprint
controls failed. The archive retains both prior chart measurements and their
missed 5% threshold, alongside the earlier journal-writer build's retention run.
[Resume-guard review archive](../build/vps-qualification/paper-review-follower-resume-candidate-20261203.zip) · [Clean extraction receipt](../build/vps-qualification/working-follower-resume-terms-20261203/extracted-resume-candidate-paper-review.json) · [Windows recovery receipt](../build/vps-qualification/working-follower-resume-terms-20261203/orb-archive-lookup/orb-archived-close.json)

The updated paper package includes the recorded Join and Skip replays, the
exact-build reconnect audit, and the cutover and rollback steps for an accepted
release. Both input archives use the same build manifest and fixture binaries.
A clean extraction checked all 522 members and reproduced 33 commands,
including the three additional recovery replays. The archive remains scoped to
paper review while the installed cases and resource gates are open.
[Updated paper package](../build/vps-qualification/paper-review-follower-resume-and-recovery-20261203.zip) · [Combined extraction receipt](../build/vps-qualification/working-follower-resume-terms-20261203/extracted-resume-and-recovery-paper-review.json) · [Cutover and rollback](../multicharts/README.md#release-cutover-and-rollback)

The all-five-signal paper review combines the installed round trips, historical
ORB failure and recovery, two inconclusive entry windows, exact build and
cutover and rollback instructions. It includes the Windows ORB replay receipt
and the two separate extra-pump inputs. A clean extraction verified 636
members, reproduced 42 commands and identified each of the five installed
study bindings. The remaining qualification gates are open.
[All-five-signal paper package](../build/vps-qualification/paper-review-all-five-signals-20261203.zip) · [Clean extraction receipt](../build/vps-qualification/working-follower-resume-terms-20261203/verified-all-five-paper-review.json)

The 101-bar timing declaration pins the previous leader-proof build.
The saved chart pair, account choices, and December 3 17:15–18:55 Chicago
window are unchanged. The staged reference switch waits for the ORB workspace
to close flat, verifies all eight paper study sources, and saves the router
state before compiling. A separate disarmed Paper Trader workspace for the
installed two-route cancellation review is staged for after the timing run.
All six saved Auto Trading flags and all 25 arming and transmission inputs in
that copy are off.
[Exact timing handoff](../build/vps-qualification/working-leader-resume-proof-20261203/ordinary-working-leader-transition.json) · [Staged cancellation-review workspace](../build/vps-qualification/paper-stopped-cancellation-review-20261204/manifest.json)

After the ORB workspace closed, the timing handoff verified all eight study
sources and the 67-file recovery backup. The Study Editor title check expired
with compilation still visible. A subsequent read of the compiled Function
confirmed its write followed that submission, verified the staged runtime
hash, and checked all six Function and signal bindings. The timing runner
continued from this compiled result with the original measurement window.
[Verified compiler recovery](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/verified-compiled-handoff-recovery.json)

The opened workspace initially showed the MNQ chart establishing a data
connection. The first readiness deadline passed without fresh paper account
observers. All three started while the same workspace remained open, and
the runner captured a fresh independent flat baseline before checking the
two chart selections. The baseline picker was empty, the candidate had
follower A, and the installed candidate registration confirmed the same
account and contract. All three accounts remained flat. The sampler passed
its smoke check and was scheduled to start two minutes before the first
completed bar of the declared comparison.
[Initial observer readback](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/timing-stream-readback-2105.json) · [Fresh observer readback](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/fresh-observers-after-chart-load.json) · [Timing baseline](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/baseline.json)
[Installed registration](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/timing/confirmed-running-candidate.json) · [Scheduled host sampler](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/host-cpu-schedule.json)

The installed cancellation-review runner is waiting for the timing workspace
to close flat. It verifies the stopped chart, route, trade, and exact leader
and follower IDs before confirming each dialog. The installed controls passed
Windows syntax and hash verification. For each confirmation, the independent
verifier checks the original mappings and captured cancellations, checks that
the accounts remain flat and the route remains paused, and scans the complete
journal interval for commands. The inspector found six command records in the
original placement interval and zero during the isolated reconnect interval.
The staged runner has yet to exercise either installed confirmation.
[Review handoff](../build/vps-qualification/paper-stopped-cancellation-review-20261204/operator-review-handoff.json) · [Journal inspector controls](../build/vps-qualification/paper-stopped-cancellation-review-20261204/inspector/verified-controls.json)

The exported installed SDK exposes `TIFDate` on a returned order. The managed
priced and stop-limit `Send` overloads take no TIF or expiry argument. The order
state enum has `Cancelled` and `PartiallyFilled`. The order row has no explicit
expiry state or cancellation-reason field. MultiCharts sets the authored
strategy's TIF per order type in Strategy Properties, subject to broker support.
A GTD date alone cannot establish that an unlabelled cancellation was caused
by expiry. The paper check needs an independent broker or platform receipt
to classify its terminal event.
[Installed SDK metadata](../build/vps-qualification/expiry-platform-capability-20261203/installed-order-api.json) · [MultiCharts Auto Trading guide](https://www.multicharts.com/trading-software/index.php?title=Auto_Trading&oldid=20976)

A separate read-only Windows worker checked both the explicit GTD withdrawal
and the recent cancellation of three restored limits. The installed SDK log
filter accepted the dedicated Paper Trader profile and rounded each interval to
its local calendar day. The recent day returned 35 rows for that profile. The
worker exported only exact-profile rows within the declared four-minute
cancellation interval, which yielded zero rows. The earlier GTD window also
yielded zero rows. Both workers reached the supervisor's timeout after producing
their scoped output. These samples leave cancellation-cause coverage unverified.
[Read-only Windows log receipts](../build/vps-qualification/paper-order-tif-20261204/log-capability/known-cancellation-log-observations.json) · [MultiCharts log collection fields](https://www.multicharts.com/trading-software/index.php?title=4.7.5.2.1_Collections_elements)

The checksummed direct SDK paper capture shows stop-limit 43 working as GTD,
changing from one to two contracts with both prices amended, then ending
cancelled after an explicit withdrawal. The exact same physical order carries
its expiry in the later terminal history. The older working capture did not
record the expiry field. Paper reports price and quantity as modifiable, and
the attempted DAY order TIF edit did not reach the broker. The isolated
strategy-authored GTC control confirms working limit 306 and copies 308 and 307
with exact GTC terms and all accounts flat. Declaring those captures as DAY or
GTD fails verification.
[Direct SDK evidence](../build/vps-qualification/expiry-platform-capability-20261203/verified-captured-tif.json) · [Routed GTC control](../build/vps-qualification/expiry-platform-capability-20261203/verified-routed-gtc-tif.json)

A new workspace with a fresh strategy ID is staged on the VPS for the routed
TIF case. All saved Auto Trading flags and arming and transmission inputs are
off. Use the installed Strategy Properties to set and read back the TIF before
enabling the dedicated one-contract paper source after the preceding test closes
flat. Verify the accepted working terms and exact expiry across the strategy
order and both copies with `--shared-orders <before> <working> --working-tif
GTD --expiry-date <Chicago ISO date>`. A separate no-withdrawal observation is
required for the expiration result. MultiCharts documents broker-dependent TIF
choices and a fallback to the broker profile's default. A saved GTD setting
therefore needs a matching accepted broker order on each paper account.
[MultiCharts Auto Trading guide](https://www.multicharts.com/trading-software/index.php?title=Auto_Trading#Set_Time_in_Force_for_Order_Types)
[Workspace declaration](../build/vps-qualification/paper-order-tif-20261204/manifest.json) · [VPS staging receipt](../build/vps-qualification/paper-order-tif-20261204/staged-workspace.json)

The reducer previously accepted `DateTime.MinValue` because the expiry field
was present. A regression reproduced a serialization failure when trying to
persist that value in the fixture journal. The source now rejects both an
absent expiry and the default timestamp before resolving the leader order or
preparing a follower submission. A valid GTD date persists in the follower
command and through journal replay. The Windows SDK fixture verifies that a
GTD stop-limit sends the expiry and both prices together, and that expiry
amendments require the profile's TIF capability.
The build passed 692 reducer and 225 Windows SDK adapter checks, compiled all
five signals, and reproduced the recorded VWAP target and ORB exit cases.
The paper assembly is staged. The scheduled workspaces keep their declared
runtimes, and a strategy-authored GTD round trip still needs physical evidence.
[Prior failure](../build/vps-qualification/paper-order-tif-20261204/default-gtd-prior-regression.json) · [Build](../build/vps-qualification/validated-gtd-expiry-20261203/results.json) · [Windows adapter checks](../build/vps-qualification/validated-gtd-expiry-20261203/windows-sdk-checks.txt) · [VPS staging](../build/vps-qualification/validated-gtd-expiry-20261203/staged-paper-runtime.json)

The routed GTD workspace was verified read-only on the VPS against this exact
staged build. The workspace, runtime and inspector hashes match their local
receipts. All six saved chart Auto Trading switches and 25 saved arming or
transmission inputs are off. This records the build for the later GTD run
without changing any queued workspace. Opening it follows the native chart-copy
case's verified flat closure. Before arming, verify the installed module,
flat paper accounts and the accepted TIF settings in Strategy Properties.
[Exact candidate preflight](../build/vps-qualification/paper-order-tif-20261204/verified-exact-candidate-preflight.json)

Windows also compiled the Strategy Properties reader for this case. It checks
the saved workspace hash, paper process and desktop session, active native
chart, modal ownership, selected Auto Trading tab and paper profile. The reader
reports visible control values without focusing the window or modifying a
setting. Windows rejected both a wrong workspace hash and a noninteractive
session. The first native readback will follow the preceding case's flat
closure. The broker-accepted order terms and expiry remain the qualification
evidence because MultiCharts can fall back to broker defaults.
[Windows reader verification](../build/vps-qualification/paper-order-tif-20261204/verified-strategy-properties-reader.json) · [MultiCharts time-in-force settings](https://www.multicharts.com/trading-software/index.php?title=Auto_Trading&oldid=20976#Set_Time_in_Force_for_Order_Types)

The option reader now has a version that can read the full list of
recognized TIF choices from the native ComboBox. It verifies the chart,
paper account profile, Auto Trading tab, dialog ownership and combo ancestry.
Reading the list leaves the selected value in place. The reader and hidden
cross-process Windows fixture compile against the exported framework. The
fixture is queued behind the current chart sampler's priority restoration
so it runs outside the latency measurement. The SSH launcher checks the
matching staged workspace, freshly identified chart and unchanged flat paper
inventories before calling the interactive reader. The actual installed menu
and accepted strategy order terms still require their own observations.
[Time-in-force option reader](../build/vps-qualification/paper-order-tif-20261204/read-tif-option-list.ps1) · [Hidden Windows fixture](../build/vps-qualification/paper-order-tif-20261204/GtdOptionsFixture.cs) · [Scoped SSH launcher](../build/vps-qualification/paper-order-tif-20261204/read_installed_options.py)

The dedicated Paper Trader profile's native `GetSupportedTIFs` call returned
GTC alone for market, limit, stop and stop-limit. The result matched in a fresh
private SDK context and after selecting MNQZ6. The second query read back CME,
Rithmic and the December 18 contract expiry from the native selector. It did
not place any orders. The earlier direct SDK GTD order establishes a separate
submission capability. The strategy settings still need their own readback
and accepted-order evidence before any routed GTD claim.
[Unbound profile query](../build/vps-qualification/paper-order-tif-20261204/native-tif-capability/verified-paper-profile-tif-options.json) · [Dated-contract query](../build/vps-qualification/paper-order-tif-20261204/native-tif-capability/verified-native-symbol-binding/verified-paper-profile-tif-options.json)

The installed Strategy Properties readback on the stopped VWAP chart
confirmed the same paper profile and dated contract. Each of the four
strategy order menus, Market, Limit, Stop and StopLimit, offered exactly
Default and GTC, with Default selected. Both dialogs were canceled. Fresh
independent captures before and after the inspection matched the baseline
order histories, with all three accounts flat and zero pending commands.
The direct SDK GTD order remains evidence for that separate API path.
An installed strategy-authored GTD case needs a paper profile that exposes
GTD for the strategy order type.
[Installed menu screenshots and account evidence](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/verified-installed-paper-tif-choices.json)

The combined verification checks the raw profile catalogue, eight exact adapter
preflight pairs, seven chart screenshots and all three before-and-after order
streams against their receipts. It also independently computes the interval
from the direct SDK cancellation to the recorded expiry timestamp. That earlier
driver called `PlaceOrder` through its scoped standalone wrapper. The chart's
native strategy menu and the router's admission checks use the advertised
capabilities recorded separately.
[Reproduced GTD evidence](../build/vps-qualification/paper-expiry-provider-options-20261204/verified-combined-gtd-evidence.json) · [Verifier](../build/vps-qualification/paper-expiry-provider-options-20261204/verify_gtd_evidence.py)

The SDK metadata verifies that the native order exposes the expiry date and
terminal timestamp, and its order-state enum has a cancellation state without
a distinct expiry state. The log record exposes a message and a generic ID.
Correlating a provider expiry event to the exact physical order remains a
qualification requirement. A focused reducer control presented an unclassified
cancellation at the exact GTD deadline. The route retained the follower's
working order, marked the leader action for review, and issued zero commands.
[SDK metadata audit](../build/vps-qualification/paper-expiry-provider-options-20261204/verified-sdk-expiry-cause-metadata.json) · [Focused reducer control](../tests/multicharts_order_mirroring/Program.cs)

A fresh read-only Windows catalogue found two connected built-in Paper Trader
profiles, both without advertised GTD in the four order categories. It found
no configured profiles under the Rithmic Paper Trading or TradeStation Paper
Trading plug-in names. The dedicated profile still advertises GTC only. The
older direct SDK GTD order was explicitly withdrawn 46.06 hours before its
saved expiry. MultiCharts lists DAY, FOK, GTC and IOC for the separate Rithmic
Paper Trading plug-in. Strategy-authored GTD still needs a simulated profile
that returns matching accepted GTD orders and an independent expiry receipt.
[Windows catalogue receipt](../build/vps-qualification/paper-expiry-profile-catalogue-20261204/verified-paper-expiry-catalogue.json) · [Rithmic Paper Trading options](https://www.multicharts.com/trading-software/index.php?title=Rithmic_Paper_Trading_Broker_Plug-in&oldid=18688) · [MultiCharts strategy TIF settings](https://www.multicharts.com/trading-software/index.php?title=Auto_Trading#Set_Time_in_Force_for_Order_Types)

The December 4 08:28 UTC Windows probe again found two connected built-in
Paper Trader profiles with GTC only. It also found zero configured profiles
under the checked CQG, Interactive Brokers, Trading Technologies, TradeStation,
Rithmic Paper Trading and TradeStation Paper Trading plug-in names, and zero
native playback profiles. It exported only aggregate connector counts and the
dedicated profile's supported TIFs. Both MultiCharts process start identities
matched after the readback.
[Windows provider options](../build/vps-qualification/paper-expiry-provider-options-20261204/verified-provider-options.json) · [Offline receipt reader](../build/vps-qualification/paper-expiry-provider-options-20261204/parse_catalogue.py)

MultiCharts documents GTD in the Trading Technologies plug-in. TT documents
a simulation environment and an audit-trail **Expired** event distinct from
**Canceled** and **Done For Day**. MultiCharts also documents a CQG **Sim**
connection option. CQG documents that expiry can appear as **Canceled** or
**Expired**, depending on the source, so a CQG cancellation without a separate
cause would still leave the expiry unverified. These are provider options for
a future isolated test. An installed pass requires an independently verified
simulation connection, matching accepted GTD and date on all three scoped
orders, and an explicit expiry outcome for each physical identity. It also
requires continuous order and command histories through the expiry boundary
to check for a local withdrawal or a fresh replacement. No such connector is
available in the checked VPS catalogue.
[MultiCharts TT plug-in](https://www.multicharts.com/trading-software/index.php?title=Trading_Technologies_Broker_Plug-in) · [TT simulation environment](https://library.tradingtechnologies.com/wp-content/tt/tt-net-sdk/api/tt_net_sdk.TTAPIOptions.html) · [TT audit event meanings](https://library.tradingtechnologies.com/trade/order-management/audit-trail/task-audit-trail/filtering-the-contents-of-the-audit-trail/) · [MultiCharts CQG profile](https://www.multicharts.com/trading-software/index.php?title=CQG_Broker_Profile) · [CQG expiry reports](https://help.cqg.com/apihelp/Documents/executionreportconfirmationacknowledgement8.htm)

The new candidate checks native GTD support for the follower's selected
contract and order category before routed submission or amendment. If a
capability check refuses any leg, the reducer records the whole unsent batch
as finished and pauses routes on the affected destination. It retains every
previously acknowledged physical order and continues allocating observed fills.
A missed entry on that follower still requires an explicit choice after Resume.
Actual submission failures retain their existing uncertainty and recovery
behavior. An SDK check with the real installed Paper Trader profile accepted
the GTC preflight and refused the GTD preflight for both dedicated followers
in all four order categories. The private probe invoked no order methods.
The candidate compiled all five signals. Windows passed 840 reducer
checks, 290 SDK adapter checks and all 15 synthetic process-crash boundaries.
The prior reducer failed the new explicit-choice regression. The scheduled
paper workspaces keep their pinned runtimes. Natural expiry still requires an
independent order record on a GTD-capable simulation connection.
[Exact candidate build](../build/vps-qualification/gtd-admission-verified-20261204/results.json) · [Installed GTD preflight](../build/vps-qualification/gtd-admission-verified-20261204/installed-preflight/verified-installed-gtd-admission.json) · [Windows fixtures](../build/vps-qualification/gtd-admission-verified-20261204/verified-windows-gtd-admission.json) · [Prior reducer failure](../build/vps-qualification/gtd-admission-before-submission-20261204/prior-core-regression/verified-prior-regression.json)

The exact GTD-admission reducer reproduced eight archived paper replays and
all 23 checks for the November 30 VWAP incident. Both Windows Normal-priority
synthetic runs settled 1,000 mappings at 100 source changes per second. Reducer
p99 was 0.842 and 0.809 ms, event-to-dispatch p99 was 63.240 and 63.512 ms,
and CPU was 6.972% and 5.842% of one logical core. Mapped idle used 0.026%
of one core and 13.47 MiB of incremental private memory. The separate
1,000-change/s burst settled every mapping in 12.796 seconds and recorded
3,092.344 ms dispatch p99. The standalone fixture has a new checksum. Its
full retention and primary-chart measurements require the exact candidate.
[Archived replays](../build/vps-qualification/gtd-admission-verified-20261204/verified-local-paper-replays.json) · [Independent resource verification](../build/vps-qualification/gtd-admission-verified-20261204/verified-exact-windows-resource-series.json)

The exact Windows standalone process used at most 26.32 MiB of additional
private commit above its pre-run baseline during sustained activity. Its
process-scoped ETW trace recorded 69 CLR suspensions across warm-up, load and
drain, with a p99 suspension of 8.625 ms. The verified trace covers only the
synthetic fixture process. The independent crash matrix reproduced all 15
crash boundaries, and the November 30 incident replay passed all 23 checks.
[Windows trace and commit receipt](../build/vps-qualification/gtd-admission-verified-20261204/verified-windows-active-commit-and-gc.json) · [Windows crash matrix](../build/vps-qualification/gtd-admission-verified-20261204/verified-windows-process-crashes.json) · [Incident replay](../build/vps-qualification/gtd-admission-verified-20261204/verified-windows-november-incident.json)

The portable review includes the exact GTD-admission source and deployment
files alongside earlier Paper Trader captures with their original runtime
identities. Clean extraction verified 526 members and reproduced 33 offline
commands, five installed study bindings and a 41-file backup restore. The
latest candidate's installed callback result and eight-hour soak are pending.
[Paper review archive](../build/vps-qualification/paper-review-gtd-admission-exact-five-signals-20261204.zip) · [Clean extraction and restore receipt](../build/vps-qualification/gtd-admission-paper-review-20261204/verified-clean-all-five-review.json) · [Installed GTD preflight](../build/vps-qualification/gtd-admission-verified-20261204/installed-preflight/verified-installed-gtd-admission.json)

The expanded archive bundles the raw installed preflight, Windows SDK fixture
results and the exact candidate's one-minute retention smoke. A clean
extraction verified 545 members and reproduced all 34 offline commands. The
smoke completed 120 settled ledgers with 990 working tickets retained. Both
followers passed GTC preflight and refused GTD in all four order categories.
The smoke proves the fixture and short run on this build. The full retention
and natural GTD expiry cases still require their own installed observations.
[Expanded paper review archive](../build/vps-qualification/paper-review-gtd-admission-installed-evidence-20261204.zip) · [Clean extraction and restore receipt](../build/vps-qualification/gtd-admission-paper-review-20261204/verified-clean-installed-evidence-review.json)

An independent Windows rehearsal extracted the checksum-pinned deployment and
recovery files from the expanded archive. The bundled stager published the same
versioned runtime and inspector on both passes in a private directory. All five
study source hashes matched. The bundled recovery command restored the 41-file
backup, and the exact inspector recovered the original ORB ownership for
follower order 290. A different side and a different fingerprint both failed.
The restored backup passed all hashes after the lookup. Both running MultiCharts
processes retained their start identities, sessions and priorities. This rehearsal
used seeded study files and a stopped journal copy.
[Windows deployment and recovery receipt](../build/vps-qualification/gtd-admission-paper-review-20261204/verified-windows-expanded-archive-deployment.json) · [Rehearsal script](../build/vps-qualification/gtd-admission-paper-review-20261204/verify_windows_deployment.py)

The Windows review addendum pairs the rehearsal and 297-check shared-account
SDK fixture with the immutable expanded archive. Its verifier checks both file
manifests, all 13 router sources compiled into the later fixture and the
restored journal identity. The fixture changes add assertions while keeping
the staged runtime pinned to the expanded archive.
[Windows review addendum](../build/vps-qualification/paper-review-gtd-admission-windows-addendum-20261204.zip) · [Independent addendum verification](../build/vps-qualification/shared-primary-manual-cascade-20261204/verified-review-addendum.json)

Windows reserved the exact GTD-admission retention fixture for December 6
at 09:25 UTC, after the reconnect build's separate run and before the next
declared chart comparison. The one-minute smoke settled 120 synthetic trade
ledgers, retained 990 working tickets and used 13.52 MiB peak incremental
private memory. The collector verified the scheduled action and executable
hash and is waiting to check the full 481-sample result. The versioned
Paper Trader DLL and inspector were also staged and verified twice. Both
MultiCharts processes retained their start identities and priorities.
[One-minute check](../build/vps-qualification/gtd-admission-verified-20261204/soak-123cbd8116bb/smoke-verified.json) · [Windows reservation and collector](../build/vps-qualification/gtd-admission-verified-20261204/soak-123cbd8116bb/verified-retention-waiting.json) · [Versioned paper build](../build/vps-qualification/gtd-admission-verified-20261204/verified-stage-custody.json)

The exact eight-hour fixture also has an earlier Windows reservation at
22:20 UTC on December 4. It uses the earlier cold-index fixture slot after
the Friday chart measurement. Windows confirmed the older waiting task is
disabled and the December 6 exact-build reservation is available as a
fallback. The earlier task uses the same executable, SDK build receipt and
smoke proof. Its independent collector will verify the terminal export.
[Earlier exact-build reservation](../build/vps-qualification/gtd-admission-earlier-retention-20261204/soak-50b1755d2e5f/verified-reservation.json)

The GTD-admission build has a separate Windows-staged, stopped workspace for
its guarded 101-bar ordinary comparison on December 8, 17:00–18:40 UTC.
The saved charts retain the earlier baseline and candidate account assignments,
use two fresh strategy IDs, and have all six Auto Trading switches and 25
arming or transmission inputs off. The validator rejected changed follower
membership, a repeated strategy ID, an entry-window change and enabled
transmission. The waiting controller can open during 16:20–16:45 UTC after
verifying the crossover's flat closure or its recorded unopened skip and
the preceding trial's flat closure. It reproduces the earlier timing verdict
from the raw callback and CPU streams, verifies the dedicated paper source
bindings, and compares the three independent paper order inventories before
enabling chart measurement. Controls reproduced an archived 101-bar result,
verified both synthetic handoff paths and rejected seven altered handoffs.
The Windows CPU sampler will register after the paired charts have registered
with the pinned selections. The controller will verify the sampler's paper
priority restoration before accepting a timing result.
[Windows workspace custody](../build/vps-qualification/paper-gtd-admission-matched-callbacks-20261208/staged-workspace.json) · [Handoff checks](../build/vps-qualification/paper-gtd-admission-matched-callbacks-20261208/verified-handoff-controls.json) · [Waiting controller](../build/vps-qualification/paper-gtd-admission-matched-callbacks-20261208/declared-window.log) · [Timing declaration](../build/vps-qualification/paper-gtd-admission-matched-callbacks-20261208/scheduled-priority-measurement.json) · [CME Micro E-mini trading hours](https://www.cmegroup.com/articles/faqs/micro-e-mini-equity-index-futures-frequently-asked-questions.html#8)

The preceding host adapter passed eight new synthetic checks for a follower
reporting GTC in place of the requested GTD or returning a different GTD date.
In each case the mismatch paused the affected account and its other strategy
and left the original request unresolved. A subsequent mapped partial fill
was counted once, the second follower received the next exact strategy
amendment, and restarting with the recorded journal retained the affected
exposure without resubmission. All 275 checks passed in the Windows SDK
fixture. The inputs test the response to a mismatch after order submission.
[Windows mismatch fixture receipt](../build/vps-qualification/follower-expiry-mismatch-20261204/verified-windows-expiry-mismatch.json) · [Adapter fixture](../tests/multicharts_order_mirroring/SdkProgram.cs)

The Windows SDK fixture now covers a quantity and price amendment after both
followers have partially filled the same authored GTC limit. The in-place
amendment retains the physical ID and leaves two contracts working after the
first fill. On the other follower, simulated unsupported modification requires
cancel-and-replace. A fill before the cancellation receipt reduces its
replacement to one contract. A further late fill on the cancelled physical ID
is counted once and prevents that replacement from reaching the SDK. Journal
replay preserves both followers' fill totals and no stale command. All 285
checks passed on Windows. Production and qualification study sources match
the frozen reconnect build. Physical amendment during a partial-fill race
still requires Paper Trader evidence.
[Windows partial-fill amendment fixture](../build/vps-qualification/follower-partial-amendment-20261204/verified-windows-partial-amendment.json)

A reducer regression reproduced a follower partial fill reopening the automatic
market correction window while an exit cancellation was settling. The scenario
starts with four follower contracts and a strategy-attributed leader exit. One
contract fills during the follower limit's cancellation. After the original
two-second deadline the candidate keeps the three remaining contracts visible
and queues no market order. When the same acknowledgement arrives in time,
the candidate permits exactly a three-contract correction using the original
deadline. Replay retains that deadline, using the existing journal format.
A follower fill that creates a fresh divergence still starts a new window.

The candidate passed 690 reducer checks, including the cancellation race and a
fresh follower-created divergence. All five signals compiled against the
exported SDK. The 219 Windows SDK adapter checks and both the recorded VWAP
target and ORB exit-pair replays passed. The updated verifier reproduced the installed
explicit Join receipt. The new assembly is staged separately on the VPS.
The running ORB and planned callback and stopped-review scenarios retain their
previously declared assemblies. The automatic correction paper check and
qualification of the newly staged assembly remain open.
[Prior failure](../build/vps-qualification/correction-deadline-20261203/prior/result.log) · [Frozen build](../build/vps-qualification/correction-deadline-20261203/exact-runtime/results.json) · [VPS staging receipt](../build/vps-qualification/correction-deadline-20261203/exact-runtime/staged-paper-runtime.json)

The first standalone sustained Windows run on this assembly settled 1,000
mappings with no pending commands or paused routes. Dispatch p99 was 77.272 ms
and CPU was 9.698% of one core. Reducer p99 was 2.648 ms, exceeding the 2 ms
target. The burst settled all 1,000 mappings. A four-run comparison with the
previous build ran previous, corrected, corrected, previous. The two corrected
runs measured 2.828 and 2.680 ms reducer p99, 70.527 and 76.149 ms dispatch p99,
and 8.921% and 9.028% of one core. The previous runs also missed the reducer
target, at 3.281 and 2.815 ms. The last previous run reached 10.196% CPU.
[First sustained and burst results](../build/vps-qualification/correction-deadline-20261203/exact-runtime/resource-series-outcomes.json) · [Alternating comparison](../build/vps-qualification/correction-deadline-20261203/exact-runtime/sustained-alternating-repeat/completed-series.json)

The correction build's standalone eight-hour soak started at 14:52 UTC. Its
one-minute smoke check settled 120 ledgers, retained 990 hot mappings, and
measured 13.45 MiB peak incremental private memory. The full duration is still
running. The separate idle run measured 0.026% of a logical core, 16.57 MiB
incremental private memory after mapping 1,000 orders, and zero dispatches.
The process-scoped GC trace recorded 67 suspensions with a maximum of 21.882 ms.
All 15 synthetic-broker Windows crash cases passed with the live host process
start identity unchanged. The sustained reducer p99 remains above target.
[Soak launch](../build/vps-qualification/correction-deadline-20261203/exact-runtime/soak-02da4f990e9d4da9b70b4633d3d5f4b3/launch.json) · [Verified smoke sample](../build/vps-qualification/correction-deadline-20261203/exact-runtime/soak-02da4f990e9d4da9b70b4633d3d5f4b3/smoke-verified.json)
[Exact Windows resource and crash verification](../build/vps-qualification/correction-deadline-20261203/exact-runtime/verified-windows-behavior.json)

A separate timing trace recorded 4,000 callbacks for the correction build.
Of the 71 lasting at least 2 ms, 53 spent half their wall time or more in the
authored-frame stage. Eleven coincided with a generation-zero collection. The
slow callbacks had a 2.896 ms median and about 806,000 median active-thread
cycles. Callbacks below 0.2 ms had a 0.074 ms median and about 286,000 median
active-thread cycles. The journal queue was shorter at the median of the slow
group, so queue length alone does not explain those delays.
[Trace and analysis](../build/vps-qualification/correction-deadline-20261203/exact-runtime/windows-mixed-stage-trace/stage-analysis.json)

A separate breakdown measured 42 compact authored frames at or above 2 ms.
Follower validation took at least half of the frame time in 24. Frame setup
did so in 12, and journal enqueue did so in three. The median follower
validation time in that group was 1.855 ms, versus 0.003 ms to enqueue. These
are wall-time measurements from the instrumented fixture and include time when
the callback thread may have been descheduled.
[Authored-frame timing breakdown](../build/vps-qualification/correction-deadline-20261203/exact-runtime/windows-frame-detail/frame-analysis.json)

An isolated allocation trial kept full frame validation, copied the changed
order at the point of durable publication, and reused the validated ticket
references. The local fixed-journal diagnostic used the same dictionary-value
input shape as a chart. Per-revision allocation fell from 5,240 to 1,896 bytes
there. The trial passed the 690 reducer checks, five independent input ownership
and replay controls, and both recorded target and exit-pair replays. On the VPS,
its two sustained reducer measurements were 2.255 and 2.642 ms p99. Both missed
the 2 ms target. The two baseline runs measured 2.695 and 2.253 ms. The first
trial and last baseline exceeded the CPU target, at 10.816% and 10.315%. All
four runs settled 1,000 mappings with zero pending commands. The production
source has not adopted this trial.
[Allocation diagnostic](../build/vps-qualification/frame-allocation-trial-20261203/allocation-probe.json) · [Ownership controls](../build/vps-qualification/frame-allocation-trial-20261203/ownership-checks.log) · [VPS comparison](../build/vps-qualification/frame-allocation-trial-20261203/sustained-alternating-repeat/completed-series.json)

A separate flat-decision trial avoids preparing an empty order frame when its
enabled routes have no retained order, trade or relevant native instruction. A
candidate always inspects retained state when an empty frame can withdraw an
authored order. Both the baseline and trial passed 690 reducer checks and
produced identical nine-record journals in a differential case covering
explicit native withdrawal, an omitted native frame, an iterator-provided
instruction, a stopped follower and a retained episode. The local one-follower
probe measured 888 versus 48 allocated bytes per decision, with median batch
time per decision moving from 1.64 to 0.17 microseconds. This measures the
isolated reducer and episode lookup on the local .NET runtime. The trial also
compiled all five signals against the installed SDK export.
Its standalone Windows load binary matched the SDK build's load binary
byte for byte. The original and trial reducers reproduced both captured
VWAP and ORB cases.
[Local comparison and journal hash](../build/vps-qualification/empty-decision-frame-trial-20261203/local-comparison.json) · [Compiled SDK build](../build/vps-qualification/empty-decision-frame-trial-20261203/sdk-compile/results.json) · [Recorded replays](../build/vps-qualification/empty-decision-frame-trial-20261203/verified-recorded-replays.json)

In the declared Windows comparison, the two trial runs measured reducer
p99 of 2.984 and 2.561 ms. The baseline measured 3.027 and 3.022 ms. All
four runs exceeded the 2 ms reducer limit and met the dispatch limit. Trial
CPU was 9.968% and 8.565% of one core. The last baseline reached 10.898%.
All four settled 1,000 mappings with zero pending commands or paused routes.
The original MultiCharts process start identity was the same across all
measurements. The standalone trial remains separate from the production
source and the installed paper assemblies. The matched chart test is the
measurement for the 5% primary callback limit.
[Verified Windows comparison](../build/vps-qualification/empty-decision-frame-trial-20261203/sustained-alternating-repeat/completed-series.json)

Reanalysis of both ordinary 101-bar matches reproduced the declared p99
results from the checksummed raw callbacks. The median paired increase was
0.0555 ms in each test. Removing any single paired bar left the first
comparison between 16.91% and 32.12%, and the second between 29.46% and
90.79%. The first pair used only Default decisions. In the second pair,
the diagnostic limited to the 99 Default-to-Default matches measured a
147.99% p99 increase. The qualification rule still uses every declared
matching decision, including the two Timer decisions in the second pair.
[Verified callback sensitivity](../build/vps-qualification/validated-gtd-expiry-20261203/callback-tail-diagnostics.json)

The separate diagnostic build now records Windows thread cycles for each
completed decision alongside its elapsed time and existing phase marks. The
reader matches each sample to the original bar, callback reason and wall-time
record. It reproduced all 25 decisions in each earlier chart trace. Windows
passed 122 guard checks, including a positive cycle sample for every one of
2,048 retained synthetic decisions. Generated production routing sources and
the deterministic resource fixture matched the frozen candidate. The queued
acceptance measurement uses its original build. The diagnostic DLL is staged
separately on the VPS. It reports cycles without converting them to elapsed
time.
[Diagnostic SDK build](../build/vps-qualification/phase-thread-cycles-verified-20261203/results.json) · [Windows guard results](../build/vps-qualification/phase-thread-cycles-verified-20261203/verified-windows-phase-guards.json) · [Staged diagnostic identity](../build/vps-qualification/phase-thread-cycles-verified-20261203/staged-paper-runtime.json) · [Microsoft thread-cycle measurement](https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-querythreadcycletime)

Recomputing the 25 archived pairs gives a 1.370 ms p99 ceiling at the 5% limit.
Subtracting the candidate's entire measured decision setup, commit and native
state refresh would still leave 1.602 ms p99. Subtracting only the candidate's
positive scope-phase excess would give 1.094 ms. These calculations use the
original wall-clock observations, which include descheduling in each phase.
The installed benchmark and its build stay as declared. The separately
instrumented diagnostic can measure thread cycles if the new pair still
exceeds the limit.
[Recomputed callback phase budget](../build/vps-qualification/phase-thread-cycles-verified-20261203/callback-budget.json) · [Reproduction script](../build/vps-qualification/phase-thread-cycles-verified-20261203/review_callback_budget.py)

In the slowest of the 25 archived candidate callbacks, 1.544 of 1.649 ms
elapsed before the paper scope check returned. On the paired baseline bar,
that interval was 0.334 of 0.372 ms. The elapsed samples include scheduling
delay. The next diagnostic build records executing-thread cycles through the
scope boundary as well as for the full decision. The reader rejects missing
scope samples or counts greater than the full decision's count, and still
reads the previous capture formats. Windows verified the ordering and positive
counts across all 2,048 retained synthetic samples. Nine ordinary paper
sources, both generated production sources and the load fixture match the
double-OCO correction build byte for byte.
[Windows guard results](../build/vps-qualification/scope-thread-cycles-20261203/verified-windows-phase-guards.json) · [Unchanged build inputs](../build/vps-qualification/scope-thread-cycles-20261203/verified-unchanged-ordinary-and-production.json)

The diagnostic workspace has two fresh VWAP chart identities and keeps the
empty baseline and one-follower candidate on the same dated paper contract.
Windows verified its separate workspace and runtime hashes with all six Auto
Trading switches and all 11 activation inputs off. Local verification rejected
a changed Auto Trading switch, transmission setting or strategy identity.
The workspace is unopened. The scheduled ordinary 101-bar pair keeps its
declared runtime and remains the acceptance measurement.
[Diagnostic workspace declaration](../build/vps-qualification/paper-scope-cycle-diagnostic-20261203/manifest.json) · [Windows staging receipt](../build/vps-qualification/paper-scope-cycle-diagnostic-20261203/staged-workspace.json)

The latest quote-contract candidate now has a matching diagnostic build against
the same installed SDK export. Removing the timing instrumentation reproduces
all six changed generated paper sources byte for byte. Both generated
production sources and the standalone load fixture also match. The paired
reader reproduced 25 archived wall-time decisions and checked the cycle
summaries and rejection paths using synthetic counters. It reports elapsed
time and Windows executing-thread cycles separately for the scope check and
the complete decision. The unopened workspace has two fresh chart identities,
empty entry windows and all activation switches off. Windows staging and
synthetic validation wait for the ordinary timing process to restore priority.
The diagnostic has no measurement reservation and does not establish the 5%
release result.
[Build scope proof](../build/vps-qualification/quote-contract-cold-sample-phases-20261204/verified-diagnostic-scope.json) · [Reader controls](../build/vps-qualification/quote-contract-cold-sample-phases-20261204/verified-cycle-reader-controls.json) · [Diagnostic workspace](../build/vps-qualification/quote-contract-cold-sample-phases-20261204/diagnostic-workspace.json)

The current reconnect candidate now has its own diagnostic build staged on
Windows. The source comparison reproduced the diagnostic runtime by applying
only the phase instrumentation to the frozen ordinary runtime. Removing the
instrumentation from each generated signal reproduced its ordinary source.
Both production source bundles and the Windows load executable matched exactly.
Windows passed the 122 synthetic driver checks with the diagnostic workspace
closed. The diagnostic records elapsed time and raw Windows callback-thread
cycles for scope and total decision time. This can show whether a slow elapsed
sample also did more thread work. The separate ordinary 101-bar run remains the
measurement for the 5% gate.
[Exact source comparison](../build/vps-qualification/reconnect-scope-cycles-diagnostics-20261204/verified-diagnostic-scope.json) · [Windows diagnostic staging receipt](../build/vps-qualification/reconnect-scope-cycles-diagnostics-20261204/staged-diagnostic-workspace.json) · [Microsoft thread-cycle measurement](https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-querythreadcycletime)

A separate read-only SDK probe tests whether direct profile-name lookup can
reduce work in the paper scope check. The installed interop compilation exposes
the two-argument `ProfileByName` property. Within one private study context,
the probe checks that the named lookup and the existing native catalogue scan
resolve the same profile ID, then compares 128 alternating measurements with
the current managed scan. Each observation still validates the connected Paper
Trader profile, and the probe checks all three account names before sampling.
It never selects an order account or symbol. Two builds against the exported
SDK produced identical hashes. The local checks reproduced the paired timing
arithmetic, rejected six bad inputs and parsed the Windows workers. The VPS
probe completed after chart priority restoration and verified the same native
profile ID. The managed and direct readings measured 0.9752 and 0.4747 ms p99,
with a median paired saving of 0.01155 ms. The two measurement orders had
different tail distributions. This private-context sample supports testing the
lookup in the chart scope check while the installed whole-chart gate stays open.
[Read-only lookup probe](../build/vps-qualification/paper-profile-lookup-cost-20261204/ReadPaperProfile.cs) · [Installed Windows measurement](../build/vps-qualification/paper-profile-lookup-cost-20261204/verified-windows-profile-lookup.json) · [Local measurement controls](../build/vps-qualification/paper-profile-lookup-cost-20261204/verified-profile-probe-controls.json)

The exact GTD validation build completed four sustained runs on the VPS.
The dedicated paper chart process reported Below Normal priority in every
run, so both the fixed-priority and paper-matched fixture runs used Below
Normal. The reducer p99 ranged from 2.693 to 3.510 ms. Dispatch p99 ranged
from 76.444 to 81.290 ms. Three runs met the 10% CPU target and one used
11.987% of one logical core. All four settled 1,000 mappings with no pending
commands or paused routes. The original trading host reported Normal priority.
The priority diagnostic uses only separate synthetic processes to compare
those scheduling classes. The installed chart process identities and priorities
were verified before and after each run.
[Same-priority controls](../build/vps-qualification/validated-gtd-expiry-20261203/sustained-priority-comparison/verified-series.json)

The same exact build then ran Below Normal, Normal, Normal and Below Normal
on the VPS. The two Normal runs passed all three sustained targets, with
reducer p99 of 1.423 and 1.258 ms, dispatch p99 of 64.546 and 64.184 ms, and
CPU use of 8.837% and 8.334% of one core. The Below Normal controls measured
3.046 and 3.254 ms reducer p99. All four runs settled the same 1,000 mappings.
Only the standalone fixture changed priority. The installed trading process
remains Normal and the dedicated paper process remains Below Normal. These
sustained measurements establish the latest fixture's performance in the
trading process's scheduling class. The installed primary-chart latency
comparison and final eight-hour retention evidence remain separate checks.
[Exact-build priority comparison](../build/vps-qualification/validated-gtd-expiry-20261203/sustained-live-priority-diagnostic/verified-series.json)

At Normal priority the same exact build used 0.078% of one core at idle
and 13.31 MiB incremental private memory after mapping 1,000 working orders.
The separate 1,000-changes/s burst settled all mappings with zero pending
commands or paused routes. The burst took 13.12 seconds including its
10-second input window and drain. Event-to-dispatch p99 was 3.249 seconds
during the burst. The sustained dispatch target applies to the 100-changes/s
case documented above.
[Normal-priority idle and burst receipts](../build/vps-qualification/validated-gtd-expiry-20261203/idle-and-burst-live-priority/verified-series.json)

The same build passed all 15 Windows process-crash cases across Place, Modify
and Cancel. Its Normal-priority workload recorded 67 garbage-collection
suspensions, with a p99 and maximum pause of 9.895 ms. The exact-build
eight-hour retention run started at 15:45 UTC on December 3. The separate
one-minute smoke test settled 120 ledgers and kept 990 active tickets, with
16.42 MiB peak incremental private memory. The eight-hour Windows worker was
observed running at 15:51 UTC. Its nominal end is 23:45 UTC, and its final
sample and outcome still need verification.
[Windows crash matrix](../build/vps-qualification/validated-gtd-expiry-20261203/order-crash-matrix-0b8c35d8d3d44a0e9ea96b71cce58fa1.json) · [GC and resource verification](../build/vps-qualification/validated-gtd-expiry-20261203/verified-windows-behavior.json) · [Eight-hour launch](../build/vps-qualification/validated-gtd-expiry-20261203/soak-19dd1874a4c74d5eaf5e1b38e70d621c/eight-hours-active.json) · [Smoke verification](../build/vps-qualification/validated-gtd-expiry-20261203/soak-19dd1874a4c74d5eaf5e1b38e70d621c/smoke-verified.json)

The candidate's matching Windows inspector recovered paper fill 290 from the
restored ORB backup. The full strategy-ownership record matched the earlier
inspection, all 41 backup files matched before and after, and both wrong-side
and wrong-fingerprint lookups failed. A clean extraction of the new candidate
archive verified 224 member checksums, reproduced both recorded ORB and VWAP
replays and five Windows resource checks, independently recovered the same
archived order, and reran all 15 crash cases. The archive includes the matching
Windows crash receipt and the stopped-state restore instructions. Its paper
captures are from the earlier installed cases. The fresh ORB exit, routed GTD
expiry, installed chart-timing result and full retention result remain open.
[Candidate review archive](../build/vps-qualification/paper-review-gtd-candidate-resources-and-recovery-20261203.zip) · [Windows archived-order verification](../build/vps-qualification/validated-gtd-expiry-20261203/orb-archive-lookup/orb-archived-close.json) · [Clean extraction report](../build/vps-qualification/validated-gtd-expiry-20261203/extracted-current-recovery-review.json)

The queued ordinary 101-bar comparison now has a scheduling declaration.
After the ORB workspace closes and the two timing charts register against
independently flat paper accounts, the existing sampler is scheduled to match
only the dedicated paper process to the trading process's Normal priority.
It samples both identities and priorities from 23:13 UTC through at least
00:56 UTC, then restores the paper process to Below Normal. The timing
window remains 23:15 to 00:55 UTC on the frozen working-leader runtime.
The sampler uses the same Windows task account as the disposable control.
That control restored Below Normal after successful sampling and after the
reference process exited unexpectedly. The result reader and review package
require the restoration receipt and preserve the matching priority samples.
The dedicated paper process is still waiting for the ORB prerequisite.
[Timing priority declaration](../build/vps-qualification/cancelled-entry-matched-paper-callbacks-20261203/scheduled-priority-measurement.json) · [Windows sampler controls](../build/vps-qualification/validated-gtd-expiry-20261203/paper-callback-priority-controls/windows-result.json)

The automatic exit-correction workspace is staged separately on the VPS. Its
saved Auto Trading, arming and transmission settings are off. The guarded
preparation waits for the preceding cancellation review to close flat, verifies
the eight installed paper study sources, saves router state, loads the staged
paper reference and verifies the disarmed policies. Follower A has exit
corrections enabled for the dedicated one-contract test. Follower B keeps the
default exit policy and should execute the copied target. The working paper
scenario must capture the attributed native target and both independent exits.
A synthetic positive check and four rejected substitutions exercise the
verifier. Those controls do not establish an installed automatic correction.
[Staged workspace](../build/vps-qualification/paper-automatic-exit-correction-20261204/staged-workspace.json) · [Guarded setup](../build/vps-qualification/paper-automatic-exit-correction-20261204/preparation-handoff.json) · [Verifier controls](../build/vps-qualification/paper-automatic-exit-correction-20261204/verified-synthetic-controls.json)

The next paper copy uses the same saved strategy identity. Only its controlled
source's two qualification inputs are armed, and all six chart Auto Trading
flags are off. The next preflight waits for the policies to be recorded, verifies
that all paper accounts are flat, closes the setup workspace, and reopens the
new copy with the same build and settings. Its independent attribution observer
writes to the new case's folder. The preflight issues no order. A separate
bounded execution runner waits for that proof and the reviewed host bindings.
It can post one one-contract market entry. It posts the authored native target
only after the leader and both followers hold that same contract and no orders
or unresolved commands remain. Two ordinary target fills are inconclusive for
automatic correction. The runner checks independent attribution and order
histories before recording the outcome, and closes the workspace only after
independent flat verification. Neither the entry nor the target has run yet.
[VPS staging receipt](../build/vps-qualification/paper-automatic-exit-armed-20261204/staged-workspace.json) · [Stopped preflight handoff](../build/vps-qualification/paper-automatic-exit-armed-20261204/stopped-preflight-handoff.json) · [Bounded execution handoff](../build/vps-qualification/paper-automatic-exit-armed-20261204/bounded-execution-handoff.json)

The VPS rechecked the hashes of ten pinned files for the queued timing,
cancellation review, exit-correction setup and execution, and unpinned-copy
workspaces. Both installed process identities and priorities were unchanged.
The automatic-exit acceptance logic matches the pinned verifier. Its two
updated readers accept a partial acknowledgement in addition to working and
filled rows. The same synthetic positive and rejection controls reproduced
exactly. The four local handoff runners passed compile-only checks.
[Queued VPS file verification](../build/vps-qualification/queued-paper-assets-20261203T200316Z.json) · [Pinned verifier compatibility](../build/vps-qualification/paper-automatic-exit-armed-20261204/verified-handoff-verifier-compatibility.json)

The unpinned duplicate-chart case is staged separately on the VPS. Its only
enabled strategy signal is VWAP Pullback ADX with an empty entry window and
its chart-session exit off. All six chart Auto Trading switches are off. The
workspace verifier rejected automatic activation, a nonempty entry window, a
pinned identity and an enabled qualification transmitter in four independent
copies with recalculated checksums. Windows compiled both control scripts.
The opening runner waits for the preceding automatic exit case to close flat,
then verifies the exact paper build, the three account histories and the
original chart handle. It issues no chart-copy shortcut or order. The separate
copy control requires the active original chart and records the single new
native chart handle before any identity assignment can be verified. The
installed copy and recovery remain pending.
[Staged workspace](../build/vps-qualification/paper-unpinned-copy-recovery-20261204/staged-workspace.json) · [Workspace rejection checks](../build/vps-qualification/paper-unpinned-copy-recovery-20261204/verified-workspace-controls.json) · [Compiled copy guard](../build/vps-qualification/paper-unpinned-copy-recovery-20261204/staged-native-copy-control.json)

The native copy runner now re-saves the original chart's already checked
paper follower while Auto Trading stays off. It requires the original's
retained, empty observation route before sending the native Copy Window and
Paste Window shortcuts. The settings opener checks which chart owns the
visible plot point and rechecks the selected chart when its picker and
settings open. After a verified conflict and assignment, a separate runner
backs up the isolated workspace, saves it through MultiCharts, then reopens
and reads both identities from their actual charts. It requires unchanged
physical account histories, zero new router commands and a flat closure.
A native copy that already receives a distinct identity closes flat with the
recovery action reported as inconclusive. Local checks compiled the native
interop declarations and rejected four invalid ownership states. The guarded
sequence is waiting for the installed stopped-original receipt.
[Native copy runner](../build/vps-qualification/paper-unpinned-copy-recovery-20261204/run_native_copy_recovery.py) · [Save and reopen runner](../build/vps-qualification/paper-unpinned-copy-recovery-20261204/finish_native_copy_recovery.py) · [Local controls](../build/vps-qualification/paper-unpinned-copy-recovery-20261204/verified-copy-host-launch-controls.json)

The repaired Windows fixture processed 39,800 amendments, 100 cancellations
and 100 follower fills at 100 changes per second. It settled all 1,000 mapped
orders with zero pending commands or paused routes. CPU was 8.605% of one
logical core, reducer p99 was 1.417 ms, and eligible dispatch p99 was 75.192 ms.
The separate 1,000-change/s burst settled all mapped orders and recorded
3,369.190 ms dispatch p99. At its 78-minute sample the repaired build's
eight-hour run was still active, with 790 synthetic trade ledgers settled,
990 hot mappings, 0.194% of one core and 64 KiB additional private memory
since warm-up.
[Sustained and burst receipts](../build/vps-qualification/cancelled-market-entry-recovery-20261203/resource-series-outcomes.json) · [Windows soak progress](../build/vps-qualification/cancelled-market-entry-recovery-20261203/verified-soak-progress-1316.json)

The repaired build used 0.182% of a logical core at idle and 13.34 MiB of
incremental private memory after mapping 1,000 orders. Its process-scoped GC
trace recorded 68 suspensions and an 11.003 ms maximum pause. All 15 Windows
crash boundaries passed. A fresh archive extraction verified 234 file hashes
and reproduced all 12 documented offline commands.
[Exact Windows resource verification](../build/vps-qualification/cancelled-market-entry-recovery-20261203/verified-windows-behavior.json) · [Repaired build review archive](../build/vps-qualification/paper-review-repaired-entry-and-exact-windows-20261203.zip) · [Independent extraction results](../build/vps-qualification/cancelled-market-entry-recovery-20261203/extracted-exact-windows-paper-review.json)

The source candidate blocks **Resume** when the SDK returns two rows with
the same physical order ID on the follower or on an order owned by its primary
strategy. The review includes terminal rows, so cancelling one of the two
records cannot make the other record appear unique. A reload during the order
read also blocks the decision. The full-history check runs on admission and
operator recovery. Windows fixtures exercised the actual Resume request and
kept the unaffected follower available. All five signals compiled against the
exported SDK and 206 Windows SDK fixture checks passed. The running paper
workspace used its previously declared build.
[Source and compilation](../build/vps-qualification/verified-scoped-order-recovery-20261203/results.json) · [Windows results](../build/vps-qualification/verified-scoped-order-recovery-20261203/windows-sdk-checks.txt)

At 09:07 UTC on December 3 the installed VWAP signal bought one MNQZ6 on
the dedicated leader and follower A. On its next one-minute bar, it submitted
a 27,386.75 target and 27,363.25 stop on the leader. The target filled at
27,389.50. The independent observer first reported the stop working 753 ms
after the target fill, then reported its OCO cancellation. Follower A exited
at 27,394.25 with the same 27,386.75 limit, 1,763 ms after the reported leader
fill. The follower had no stop order during this trade. Both accounts ended
flat with zero pending commands. This satisfies the target-execution check.
The strict two-resting-orders comparison reports a lifecycle difference.

The paper archive includes the three physical account streams, strategy
attribution, router captures, and a replay with 15 recorded transitions and two
follower commands. Replaying the extracted archive reproduced the outcome.
[Paper review archive](../build/vps-qualification/paper-review-vwap-target-race-20261203.zip) · [Checksums and replay result](../build/vps-qualification/morning-shared-primary-20261203/vwap/extracted-fast-target-review.json)

A dedicated one-contract VWAP retest is staged for December 4, with the
09:00–11:25 Chicago entry window, 11:30 flat cutoff and the signal's default
five-bar target pivot. Windows verified the copied workspace, runtime and
inspector hashes. The workspace has a fresh strategy ID, six stopped chart
automation switches and 23 disabled activation inputs. It can open after
the preceding paper cases are verified flat and closed.
[Retest declaration](../build/vps-qualification/paper-vwap-resting-target-20261204/expected-native-lifecycle.json) · [Windows staging receipt](../build/vps-qualification/paper-vwap-resting-target-20261204/staged-workspace.json)

The separate handoff copy keeps Auto Trading off on all six charts. Only the
VWAP study has its paper transmission input set. A disarmed observer with no
followers records the loaded module. Windows verified the handoff copy, the
same runtime and inspector, and the observer's unused input and log paths.
The preflight checks that this exact observer supplied the callback and that
the loaded DLL and source match the declared workspace. The VWAP strategy's
registration and orders still require their own evidence. The observer and
runtime checks reproduced the current ORB preflight and the dated Relative
Strength correction, then rejected substitution of the wrong build or a late
correction. All 27 capture verifier checks passed.
[Handoff declaration](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/verified-stopped-handoff.json) · [Windows handoff receipt](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/staged-workspace.json) · [Runtime identity checks](../build/vps-qualification/paper-vwap-resting-target-20261204/runtime-identity-controls.json)

The guarded opening runner is active. It waits for the reversal to close
flat. If the reversal's opening window expires without that workspace opening,
it can use the observer-transfer case's verified flat closure. The runner
backs up the stopped paper journal, verifies the eight installed sources,
binds the declared runtime and opens with Auto Trading off. Fresh order
inventories on all three independent accounts must match the preceding
settlement, and the disarmed observer must identify the running module.
Archived flat inventories passed the opening check and an account with a
working order failed it. The deadline to open is December 4 at 08:32 Chicago
time, ahead of the 09:00 first VWAP decision.
[Guarded opener](../build/vps-qualification/paper-vwap-resting-target-20261204/open_handoff.py) · [Opening checks](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/verified-opening-helpers.json) · [Inventory controls](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/verified-opening-inventories.json)

The strict retest requires the mapped stop and target to be observed working
at the same time on both accounts before the first target execution is
reported. It uses ordered independent streams and absolute observation times
on the same Windows host. A stop working only after the target fill, disjoint
working intervals and an observer restart fail verification. The archived
09:07 round trip failed on both accounts. The leader's stop was acknowledged
late and the follower never had two distinct resting orders. The staged retest
has yet to place an order.
[Archived negative control](../build/vps-qualification/paper-vwap-resting-target-20261204/archived-fast-target-negative-control.json) · [Verifier](../scripts/verify_multicharts_mirror_scenario.py)

The strict VWAP lifecycle observer is waiting for the verified, armed
registration. It uses the verified pre-entry ready capture as the start of
each continuous account history. This allows the host to initialize its
observers during activation while requiring continuity throughout the trade.
The archived fast target still failed from that ready capture on both accounts.
The observer reads the independent account logs, collects native chart
attribution and retired mappings for the terminal audit, and records the
actual overlap of the working stop and target intervals. A clean close
requires flat physical accounts, flat ledgers for the tested strategy and
unchanged order inventories when Auto Trading stops. Its installed run still
requires the guarded VWAP activation.
[Lifecycle observer](../build/vps-qualification/paper-vwap-resting-target-20261204/observe_lifecycle.py) · [Verified helper hashes](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/verified-lifecycle-runner.json) · [Archived ready-capture rejection](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/verified-ready-capture-negative.json)

The strict VWAP activation runner is also waiting. It can enable only chart 1
between 08:35 and 08:53 Chicago time, after verifying the stopped opening,
unchanged independent physical inventories and a fresh callback from the exact
paper runtime. It reads the native picker and confirms follower A before
accepting the Auto Trading warning. The readiness check then requires the
declared strategy and account binding before 08:57. If confirmed activation
does not reach that state, the runner can stop and close the case before the
first decision only while independent flat inventories remain unchanged.
The picker check accepted the archived one-follower form and rejected the
empty-selection form. Installed activation and bracket evidence are pending.
[Guarded activation](../build/vps-qualification/paper-vwap-resting-target-20261204/activate_vwap.py) · [Verified activation controls](../build/vps-qualification/paper-vwap-resting-target-20261204/handoff/paper-vwap-resting-target-20261204/verified-activation-controls.json)

The source candidate now records Noise's same-bar reversal as a close of the
existing strategy trade and an entry in the next trade. In the adapter tests,
closing two and opening one worked in both directions. The reducer retained
the correct exposure when the two fills arrived in the opposite order and
after journal replay. The restored adapter also renewed both original wire tags when the source reloaded while the reversal was pending. The installed Paper Trader shape of this reversal still needs a capture.
[Reversal checks and SDK compilation](../build/vps-qualification/pending-reversal-reload-and-phase-timing-20261203/results.json)

The candidate also restores participation after a coverage gap when a complete
broker snapshot confirms the physical orders, their identities, execution
states and cumulative quantities on both accounts and the trade ledgers agree.
In a four-contract stop test with one contract filled on each account, a price
change amended the existing follower order. Missing evidence, reused order
identity, different fill quantity and an uncopied sibling entry each retained
the explicit recovery choice. The tests cover reconnect and journal restart.
The installed reconnect check and a separate paper callback diagnostic are pending.
[Combined source, focused checks and SDK compilation](../build/vps-qualification/verified-reversal-and-recovered-orders-20261203/results.json)

The December 3 diagnostic build and its stopped paper workspace are staged.
The Windows SDK fixture passed 191 checks. The focused build passed 643
reducer and 150 routing assertions. A disposable Windows directory verified
all eight paper source names, six updates, repeated application, rejection of
an external edit and byte-exact restoration. The eight-hour standalone
settlement measurement started at 09:14 UTC. The one-minute smoke result
does not satisfy the soak requirement.
[Build](../build/vps-qualification/pending-reversal-reload-and-phase-timing-20261203/results.json) · [Source updater test](../build/vps-qualification/pending-reversal-reload-and-phase-timing-20261203/watched-file-update-fixture.json) · [Staged scenario](../build/vps-qualification/controlled-reversal-and-paired-callback-phases-20261203/manifest.json)

The December 3 frozen diagnostic build processed all 39,800 expected amendments,
100 cancellations and 100 follower fills in the sustained 100 Hz Windows fixture.
All 1,000 mappings settled. Reducer p99 was 2.445 ms, CPU was 11.214% of one
core, and eligible event-to-dispatch p99 was 76.973 ms. The first two values
exceeded the agreed limits. The 1,000 Hz burst also settled all mappings,
with 99,800 amendments and a dispatch p99 of 3,401.638 ms. These measurements
use synthetic physical bindings and a durable journal. Production transmission
remains disabled. [Frozen measurements](../build/vps-qualification/pending-reversal-reload-and-phase-timing-20261203/resource-series-outcomes.json)

In the December 3 recovery candidate, the full SDK order snapshot is indexed
before processing fills. If two rows have the same profile, account and order
ID, neither row can change the ledger. A Windows SDK fixture placed a filled
and a working row under the same ID on follower A. A retained zero exposure and
was isolated, while B acknowledged its own working order. Repeated incremental
fill notifications still book exactly once. The build compiled all five signals
and passed 192 Windows SDK fixture checks. The morning paper charts and the
staged reversal scenario retain their previously declared builds.
[Build and source](../build/vps-qualification/duplicate-physical-baseline-20261203/results.json) · [Windows fixture](../build/vps-qualification/duplicate-physical-baseline-20261203/windows-sdk-checks.txt)

The coordinator now reads the initial order collection once, after checking its
order and position filters. A reload during enumeration invalidates the offer.
On acknowledgement it removes only notifications covered by that snapshot, so
a fill queued during reconciliation is delivered on the next pump. Independent
observers retain their initial collection read. The Windows SDK fixture passed
199 checks, including a native invalidation from inside the collection getter,
rejection of a superseded offer and retention of a later fill.
[Source and compilation](../build/vps-qualification/ordered-broker-baseline-recovery-20261203/results.json) · [Windows results](../build/vps-qualification/ordered-broker-baseline-recovery-20261203/windows-sdk-checks.txt)

The recovery inspector can now report each durable route connection change
between two checksummed journal prefixes. It found 540 earlier transitions
through sequence 2,201 and rejected an end capture that preceded the start.
The upcoming flat-profile case will compare these transitions to the native
disconnect/reconnect receipt and all three independent account histories.
[Historical inspector verification](../build/vps-qualification/connection-transition-inspector-20261203/historical-review.json)

On the installed build, leader order 275 and follower B order 276 each bought
one contract. Follower A missed the entry and stayed flat after **Resume**.
Twice the operator chose **Join**. Each 30-second approval expired and the
dialog required a new decision. The settings showed no current bid/ask within
the configured one-second quote age. After **Skip**, A stayed flat while the
strategy closed the leader and B through orders 277 and 278. The successful
market-correction path still needs an observed eligible quote and fill.
[Approval and expiry receipts](../build/vps-qualification/controlled-native-intervention-and-join-20261203/two-expiries-skip-and-flat.json) · [Quote and source observations](../build/vps-qualification/controlled-native-intervention-and-join-20261203/join-source-window-062001.json)

Both expiry decisions can now be replayed from their original UI receipt,
router journal and three account histories with `--join-outcome BEFORE
CHOICE_FILE AFTER`. The verifier rejected the first receipt paired with the
second expiry and a capture taken while the first approval was still active.
A later source build also shows the attributed leader reference, position
change time and the follower's bid/ask age before an operator joins. It
compiled for all five signals and passed 599 reducer checks and 191 Windows SDK
fixture checks. The unopened bounded-Join case now pins that staged build. Its
workspace, selected accounts and price/time limits retain their original hashes
or values. The new dialog text awaits installed observation.
[Recorded decision comparisons](../build/vps-qualification/controlled-native-intervention-and-join-20261203/replayed-two-distinct-join-decisions.json) · [Compiled recovery display](../build/vps-qualification/review-missed-entry-prices-20261203/results.json)

The December 3 matched VWAP run measured 101 decisions during the prespecified
06:45–08:25 UTC window. With all paper accounts flat, the p99 was 4.2122 ms with
zero followers and 7.2331 ms with one, a 71.7% increase. Medians were 0.7398
and 0.7347 ms. The six slowest candidate decisions arrived on Default callbacks.
The capture measured the whole callback. It cannot identify which operation
caused the delay. The guest averaged 16.39% CPU across four logical processors
and the entire dedicated chart process averaged 31.57% of one core.
[Matched result](../build/vps-qualification/controlled-native-intervention-and-join-20261203/timing/matched-callback-result.json) · [Individual callback comparisons](../build/vps-qualification/controlled-native-intervention-and-join-20261203/timing/callback-pair-diagnostics.json)

A follow-up read-only quote observation completed and exited on the VPS. Across
365 pumps it observed 30 price changes and 262 quotes fresh enough for the
one-second correction limit. The active observer used 1.887% of one core in its
separate process. A dedicated profile inspection also found zero orders,
emulated orders and positions. The bounded-Join and disconnect/reconnect
scenarios still need their own installed results.
[Quote observation](../build/vps-qualification/read-only-paper-quotes-20261203/on-demand-observation/result-300685e6f9de47409679fcfc3d4d288c.json) · [Profile inspection](../build/vps-qualification/bounded-join-and-paper-reconnect-20261203/profile-inspect-result-4f187ce8971d4432baf0b672000b2787.json)

A second eight-hour standalone measurement finished at 06:29 UTC for the
December 2 dispatch build. Its 481 samples cover 4,800 settled ledgers with
990 tickets retained in memory. Peak incremental private memory was 16.22 MiB,
first- and last-quarter medians were both 32,915,456 bytes, and final CPU
usage averaged 0.182% of one core. The December 3 core has a separate run.
[Verified measurement and fixture hash](../build/vps-qualification/verified-dispatch-cadence-20261202/soak-40ff1568aec44bc39679863acb590472/eight-hours-verified.json)

The Paper Trader quote diagnostic selected the dated MNQZ6 contract on the
dedicated profile. In 22 seconds, 336 native reads returned bid and ask and
37 pairs changed. No RT events arrived. The standalone diagnostic printed its
result and disposed its context. Its process did not exit before the supervisor
timeout. The new candidate reads two matching native pairs and timestamps
each side conservatively from its own observed change. Repeated cached reads
cannot extend the correction window. Eight new Windows fixture checks passed.
The follow-up build reads native prices only while an eligible trade has
unequal leader and follower exposure. A settled route continues receiving
events and performs zero native price reads. Its standalone reducer fixture
is byte-identical to the preceding build. The host timing pair remains on its
original recorded DLL.
[On-demand build and hashes](../build/vps-qualification/verified-on-demand-paper-quotes-20261203/results.json) · [Quote observation](../build/vps-qualification/read-only-paper-quotes-20261203/result-6dce198253c54aeb90fe7a9fe14e2f10.json) · [Windows fixture](../build/vps-qualification/sampled-quote-after-20261203/windows-sdk-checks.txt) · [Five-signal candidate build](../build/vps-qualification/verified-sampled-paper-quotes-20261203/results.json)

A closed trade may have left the active router snapshot before its paper
orders are reviewed. The offline reader replays two checksummed captures with
the production decoder and reads the ledger immediately before each durable
removal. For the two independently recovered native targets, all four tickets
and the complete trade matched the Windows archive on each follower. The
removals were at sequences 2093 and 2094. This replay does no work in the
chart process. Run the following in the Windows host timezone with the two
captured journal files, then use the normal shared-order verifier. Use the
armed-flat snapshot as the start when the account observers restarted.
[Comparison with both archived targets](../build/vps-qualification/controlled-native-intervention-and-join-20261203/journal-retirement-vs-windows-archive.json)

```sh
dotnet build scripts/multicharts_router_inspector/RouterInspector.csproj
TZ=America/Chicago dotnet scripts/multicharts_router_inspector/bin/Debug/net9.0/RouterInspector.dll \
  "$end_journal" --retired-since "$start_journal" > "$case_directory/$ending_stage.retirements.json"
python3 scripts/verify_multicharts_mirror_scenario.py "$case_directory" --shared-orders baseline "$ending_stage"
```

At the 04:45 UTC ORB check, the dedicated leader and both paper followers
were flat, with zero working orders and no pending router commands. ORB
remained registered to follower A. The same-primary paper workspace for
the next VWAP and ORB session was staged with all six chart Auto Trading
switches off. Its two one-contract signals have distinct instance IDs and
the same declared leader and follower. A simultaneous position and a VWAP
target fill each require an observed execution in that session.
[04:45 paper inventory](../build/vps-qualification/evening-runtime-observed-signals-20261203/orb-second-eligible-bar.json) · [Staged workspace and input declaration](../build/vps-qualification/morning-shared-primary-20261203/manifest.json)

The revised runtime was loaded in the isolated MultiCharts process. Its first
controlled one-contract trade opened on the leader and followers A and B.
All three accounts had a working sell stop at 27,276.25 and a working sell
limit at 27,776.25. Each pair had a distinct broker OCO ID. Manually raising
leader target 264 to 27,776.50 left both follower targets (267 and 269),
both follower stops and all positions unchanged. Both route ledgers flagged
trade 1 for intervention review. [Native bracket inventory](../build/vps-qualification/controlled-native-intervention-and-join-20261203/native-working-order-inventory.json) · [Primary edit and both follower histories](../build/vps-qualification/controlled-native-intervention-and-join-20261203/manual-native-target-264-result.json)

Follower A adopted the next strategy revision and resumed. Its original stop
and target moved to 27,276.75 and 27,776.75. Follower B kept its original
prices. While B's confirmation dialog still displayed revision 2, the strategy
published revision 3. The leader and A amended both orders. Confirming the
open dialog left B's two orders and intervention flag intact. **Refresh**
reloaded the available routes. Reviewing and accepting revision 3 recorded
the explicit choice and kept B paused for the separate Resume action.
[Follower A inventory](../build/vps-qualification/controlled-native-intervention-and-join-20261203/only-a-resumed.json) · [Stale confirmation and physical B inventory](../build/vps-qualification/controlled-native-intervention-and-join-20261203/rejected-superseded-paper-revision.json) · [B after accepting revision 3](../build/vps-qualification/controlled-native-intervention-and-join-20261203/adopted-b-061225.json)

After B resumed, all three stops were 27,277.25 and all targets were
27,777.25, with their original order IDs and OCO groups. The strategy's
market close filled once on each account (leader 271, A 273, B 272).
All six resting orders were canceled. Both follower ledgers retired trade 1
on the running host. At sequence 2094 the Windows recovery inspector found
targets 267 and 269 in the corresponding archived ledger using each order's
original fingerprint. The downloadable package replays the independent native
revision decisions and includes the archive records needed to repeat both
lookups. Eight offline checks passed from a clean extraction.
[Three closing fills](../build/vps-qualification/controlled-native-intervention-and-join-20261203/native-independent-recovery-flat.json) · [Archived target lookups](../build/vps-qualification/controlled-native-intervention-and-join-20261203/installed-native-archive-ownership.json) · [Review package](../build/vps-qualification/paper-review-native-recovery-20261203.zip) · [Extraction receipt](../build/vps-qualification/verified-quote-drain-20261203/extracted-native-recovery-review.json)

The ORB window finished at 05:30 UTC. Continuous account histories showed
zero new orders through 05:31. All three accounts were flat and the journal
had zero pending commands. The ORB lifecycle result is inconclusive. The
dedicated workspace then closed and its stopped-state backup passed digest
verification. [Window result](../build/vps-qualification/orb-after-twin-intervention-20261203/window-observation.json) · [Stopped-state backup receipt](../build/vps-qualification/evening-runtime-observed-signals-20261203/stopped-router-backup.json)

### December 3 — correction prices after a stalled SDK call

The Paper Trader SDK's RT callback supplies only bid and ask. A Windows
fixture delayed delivery for two seconds inside an otherwise regularly
scheduled SDK poll. The preceding build timestamped the delivered quote
as fresh. The revised adapter discards that batch and the first drain after
the stall. Regular delivery then restored an eligible quote. An unsolicited
event outside the validated poll left that quote unchanged. The revised
build passed 181 Windows SDK fixture checks and compiled all five signals.
The updated DLL is staged for the two-follower paper run. Its successful
corrective fill still requires a paper order trace.
[Reproduction](../build/vps-qualification/quote-drain-before-20261203/windows-sdk-checks.txt) · [Revised build](../build/vps-qualification/verified-quote-drain-20261203/results.json) · [Windows checks](../build/vps-qualification/verified-quote-drain-20261203/windows-sdk-checks.txt)

A clean extraction of the revised review package reproduced seven offline
checks and verified all eight files from the saved paper router state.
[Download the revised paper package](../build/vps-qualification/paper-review-quote-drain-20261203.zip) · [Extraction receipt](../build/vps-qualification/verified-quote-drain-20261203/extracted-vwap-state-review.json)

The revised standalone resource executable is byte-identical to the one
used for the five-strategy load cohort. Recompiling the current product
sources with the historical soak driver also reproduced the previously
verified deterministic executable. The eight-hour observation retains its
original driver identity. The chart's quote polling runs in the separate
SDK adapter.
[Resource executable identities](../build/vps-qualification/verified-quote-drain-20261203/frozen-resource-driver-proof.json)

### December 3 — restoring the VWAP target's physical ownership

The downloadable recovery inspector can now look up an archived broker order
by its full physical key and fingerprint. On Windows it found follower A's
order 258, **Long TP**, in VWAP trade 1 at journal sequence 1934. Using the
leader side or a different fingerprint returned no owner. All eight backup
files had the same hashes before and after inspection. The package includes
the inspector source, Windows receipt and PowerShell reproduction command.
The dedicated running chart had zero archived trades at 05:08 UTC, so the
saved-state result still leaves automatic retirement on the chart open.
[Recovery package](../build/vps-qualification/paper-review-with-order-lookup-20261203.zip) · [Windows lookup](../build/vps-qualification/read-only-archived-ownership-20261203/saved-order-258-windows-result.json) · [Running inventory](../build/vps-qualification/evening-runtime-observed-signals-20261203/cold-history-inventory-before-transition.json)

Using an isolated copy of the VPS journal at sequence 1933, the Windows
reducer archived the settled VWAP trade. The recovery utility saved eight
files, restored them to a new directory, and the reopened history mapped
follower A's target order 258 back to VWAP episode 1 using its physical
fingerprint. The active journal reopened at sequence 1934 with zero pending
commands. A held writer lease blocked Save. A missing physical index file or
an existing restore destination blocked Restore. This ran in a standalone
Windows process. Retirement and recovery on a running chart remain open.
[Recovery receipt](../build/vps-qualification/paper-state-recovery-copy-1d597b4ebc/verified-vwap-target-recovery.json) · [Recovery instructions](../multicharts/README.md#save-and-verify-router-state)

The downloadable paper build includes that eight-file example, its original
manifest digest, and the recovery utility. A clean extraction verified 206
members and reproduced the seven portable review commands, including the
VWAP and Twin order records. The VPS also replayed the recorded Noise native
exits and Twin's invalid primary sample against this build.
[Paper review and recovery bundle](../build/vps-qualification/paper-review-vwap-state-recovery-20261203.zip) · [Extraction results](../build/vps-qualification/verified-native-quantity-attribution-20261203/extracted-stopped-state-result.json)

### December 3 — sustained load on the frozen candidate

The frozen candidate and a trial that reused price-validation results ran on
the same Windows VPS at the same process priority. Each 40-second run processed
39,800 amendments, 100 cancellations and 100 follower fills across 1,000 mapped
orders. All four ended with zero pending commands. In run order:

| Run | Reducer p99 | CPU, one core | Dispatch p99 |
| --- | ---: | ---: | ---: |
| Candidate | 1.904 ms | 10.904% | 72.051 ms |
| Trial | 2.390 ms | 10.277% | 89.162 ms |
| Trial | 1.721 ms | 9.424% | 76.282 ms |
| Candidate | 2.074 ms | 9.620% | 76.487 ms |

The trial missed both thresholds in its first measurement. The paper build
keeps its original validation. The 100-changes-per-second capacity remains
unqualified. [Predeclared comparison and raw Windows measurements](../build/vps-qualification/trial-single-validation-of-confirmed-prices-20261203)

The standalone fixture also accepts explicit strategy and follower counts.
For five strategies sharing two followers, with 100 mapped orders in total,
each of three Windows runs delivered all 7,980 amendments, ten fills and ten
cancellations. Dispatch p99 ranged from 67.801 to 68.934 ms. CPU ranged from
5.567% to 6.071% of one core. Reducer p99 was 1.848, 2.074 and 1.837 ms, so
one run exceeded the 2 ms target even at this smaller scale. These measurements
exclude broker acknowledgement and chart callback latency.
[Five-strategy measurements and fixture identity](../build/vps-qualification/five-strategies-two-followers-20261203)

Two earlier instrumented runs help narrow the latency investigation. In the
4,000-update trace, calls under 0.2 ms had a median wall time of 64 µs and
255,374 callback-thread cycles. Calls of at least 2 ms had medians of 2,926 µs
and 569,762 cycles. In the separate trace that timed the stages of an authored
revision, 42 revisions took at least 2 ms. Journal enqueue accounted for half
the callback in zero of those cases, while validation across followers did so
in 17. These observations leave scheduling and runtime pauses as possible
contributors. Neither trace establishes the cause of an individual stall.
[Trace hashes and group measurements](../build/vps-qualification/verified-native-quantity-attribution-20261203/existing-slow-callback-analysis.json)

### December 3 — native size changes and delayed partial executions

The Windows adapter fixture reproduced a case in which an early size reduction
on a native stop and the target's partial fill arrived on opposite sides of an
acknowledgement deadline. When the callback resumed, the fill was already in
the delivered batch. The previous adapter threw on the older size record
before it reached the fill. The revised adapter retries the mapped stop after
processing the peer. In the two-contract fixture, the stop then reduced to one
and the trade stayed active. In a separate case, a target reduced to one with
no corresponding execution. The router waited through the deadline, retained
the original target and marked that trade for review. The existing reused-ID
and unseen-cancellation checks also passed. These 177 Windows SDK checks
used transport fixtures. An intermediate partial fill on a physical paper
order still needs its own capture.
[Original deadline exception](../build/vps-qualification/native-quantity-inbox-before-20261203/windows-sdk-checks.txt) · [Corrected quantity and identity checks](../build/vps-qualification/native-quantity-inbox-after-physical-scope-20261203/windows-sdk-checks.txt)

A census verified 1,968 saved captures from the three dedicated Paper Trader
account observers, including every journal record checksum. It found 29
multi-contract order key and fingerprint pairs, six of which had a fill.
None of the captures showed a native partial state or a cumulative fill
strictly between zero and the recorded order quantity. The captures establish
what was observed on this profile. The partial-fill scenario still needs an
installed result. MultiCharts documents partial execution in its separate
historical-data simulator. The current qualification uses the dedicated
live-data Paper Trader profile. The inspected native manual quote interface
exposes bid and ask prices. Its property and method lists contain no quote-size
value for targeting a one-contract quote with that same observer.
[Capture inventory and findings](../build/vps-qualification/paper-partial-fill-census-20261203/receipt.json) · [Reproduce the census](../build/vps-qualification/paper-partial-fill-census-20261203/census.py) · [Installed SDK metadata](../build/vps-qualification/paper-partial-fill-census-20261203/sdk-metadata/verified-quote-capabilities.json) · [MultiCharts simulated trading](https://www.multicharts.com/traders-blog/multicharts-15-0-release/)

The evidence reader now retains accepted revisions reported on native
`PartiallyFilled` rows and binds them to the router's working observation
using the physical fingerprint, order terms and exact cumulative fill. The
prior parser recognized only `Submitted` for a working replay observation.
The new control retains an intermediate one-of-two fill on each side and
rejects a follower row with the wrong cumulative fill. The archived VWAP
round trip produced the same replay input under the updated parser. These
checks prepare the reader for a physical partial-fill capture, which remains
open. The ORB replay watcher uses a frozen copy of the updated reader.
[Partial-fill parser checks](../tests/test_multicharts_capture.py) · [Archived VWAP compatibility control](../build/vps-qualification/working-follower-resume-terms-20261203/partial-aware-vwap-control.json)

The signal-order verifier now has a `--require-partial-fill` option. It requires
an intermediate nonzero cumulative fill below the submitted quantity on an
exact physical order already reconciled to the selected strategy. It reports
the account, fingerprint, observed quantity and latest captured fill. A
duplicate notification counts once, and a recycled physical ID fails. A first
acknowledgement already marked `PartiallyFilled` can establish the chart and
strategy owner through the same native attribution checks as `Submitted`.
The regular VWAP and Twin reports reproduced byte-for-byte and both failed
this option because their paper histories contained only full fills. The
positive partial-fill and first-acknowledgement controls are synthetic. The
installed fill remains open.
[Scenario verifier](../scripts/verify_multicharts_mirror_scenario.py) · [Actual paper controls](../build/vps-qualification/paper-partial-fill-census-20261203/verified-partial-attribution-controls.json)

The installed SDK does expose size on the chart's `IStatusLine`. It also
exposes a chart calculation mode with `None`, `Standard` and `Advanced`,
and a native profile flag for playback. The existing connected-account
capability capture identifies the dedicated Rithmic-backed Paper Trader
profile as non-playback. The vendor confirms partial executions in its
historical simulator, which uses a simulated Paper Trader profile. A physical
result on that profile still needs its own scope and order evidence.
[Status Line API](https://www.multicharts.com/trading-software/index.php?title=4.2_Data_Access) · [MultiCharts playback behavior](https://www.multicharts.com/whats-new/) · [Installed SDK metadata](../build/vps-qualification/paper-partial-fill-census-20261203/installed-replay-capabilities/members.json) · [Non-playback account check](../build/vps-qualification/paper-order-tif-20261204/native-tif-capability/verified-native-symbol-binding/verified-paper-profile-tif-options.json)

A read-only C# 5 indicator now samples the dedicated MNQZ6 chart's two-sided
prices, displayed sizes and calculation mode. It is opt-in and keeps at most
256 observations from at most 60 seconds, with one file write on stop. The
VPS verified the indicator, source and installed SDK fingerprints in its
scratch folder. The ongoing paper cases keep their current studies. The
refreshed census reproduced the same 1,968 account captures and still found
zero intermediate fills. A displayed one-contract quote can guide a future
two-contract test, and only independent order events can establish its fill.
[Read-only indicator](../build/vps-qualification/paper-partial-fill-census-20261203/installed-replay-capabilities/AQPaperLiquidityObservation.cs) · [VPS staging receipt](../build/vps-qualification/paper-partial-fill-census-20261203/installed-replay-capabilities/verified-vps-staging.json) · [Refreshed account census](../build/vps-qualification/paper-partial-fill-census-20261203/installed-replay-capabilities/refreshed-partial-census.json)

The partial-acknowledgement workspace has a fresh strategy identity, the
dedicated leader and both paper followers, and an empty order-instruction
inbox. VPS fingerprints matched the stopped workspace, the staged Resume-guard
runtime and the read-only quote observer. All six saved Auto Trading switches
and 25 arming or transmission inputs are off. Local controls rejected changed
arming, transmission and strategy identity. The workspace is staged for a
two-contract buy limit and awaits a window after the other paper cases close
flat. The one-contract quote sample can guide the attempt. Only the account's
own partial-fill event can qualify it.
[Paper declaration](../build/vps-qualification/paper-partial-acknowledgement-20261204/manifest.json) · [VPS staging receipt](../build/vps-qualification/paper-partial-acknowledgement-20261204/staged-workspace.json)

The quote-checked trial now uses a separate Paper Trader source compiled
against the latest candidate's runtime. The source waits for an eligible
completed-bar decision and requires a fresh, changed one-contract MNQZ6 ask.
It reads the two-sided quote within 100 ms, limits the approval to 500 ms
from the observed ask change, and rechecks the deadline after the durable
one-attempt claim and before authoring the two-contract buy limit. Quote
size guides the trial price. The independent account history must still
contain an intermediate cumulative execution on the attributed order to
qualify a partial fill. Eighteen synthetic quote checks covered freshness,
repeated snapshots, off-tick prices, crossed quotes and clock rollback. The
separate workspace saves all six Auto Trading switches and 25 activation
inputs off. Its files are queued for Windows hash verification after the
current timing run. The installed order attempt has yet to run.
[Exact trial declaration](../build/vps-qualification/paper-quote-checked-partial-20261204/manifest.json) · [Quote checks](../build/vps-qualification/paper-partial-acknowledgement-20261204/verified-partial-quote-controls.json) · [MultiCharts simulator documentation](https://www.multicharts.com/traders-blog/multicharts-15-0-release/)

The new study's native-editor installer requires a recent flat closure, an
empty dedicated Paper Trader workspace and the exact compiled shared Function
before creating the uniquely named study. After compilation it verifies the
saved source and reflects the installed study's router field and runtime
module. The armed-input copy changes only the controlled source's two study
inputs and keeps all six saved Auto Trading switches off. The separate
submission helper requires the exact running study, fresh proof of three
flat accounts and an empty inbox. Its local filesystem test posted a single
85-second request and rejected a duplicate inbox, an existing native claim
and a changed runtime hash. Windows installation, Auto Trading activation
and the physical trial remain pending.
[Native installer](../build/vps-qualification/paper-quote-checked-partial-20261204/install_partial_study.py) · [Armed-input copy](../build/vps-qualification/paper-quote-checked-partial-20261204/verified-armed-input-copy.json) · [Submission controls](../build/vps-qualification/paper-quote-checked-partial-20261204/verified-native-partial-launch-controls.json)

The partial-fill verifier now requires matching accepted order terms and
reconciles each follower's executions to its own strategy ledger. The
leader's physical order and exposure must agree across both ledgers.
A working order with an independently recorded nonzero cumulative fill below
its submitted quantity can establish a partial execution. A terminal-only
fill cannot establish that intermediate observation. Synthetic cases covered
leader one, follower A two and follower B zero, plus wrong-price and
misallocated-fill failures. The default archived VWAP and Twin reports
reproduced byte for byte and still fail the physical partial-fill gate.

For the quote-checked trial, the final reader also ties the accepted buy
limit on all three accounts to the native quote claim and the single
completed authored frame. Local controls rejected a changed claim, repeat
frame, stale quote and wrong follower price. Actual installed evidence remains
pending.
[Independent settlement controls](../build/vps-qualification/paper-partial-fill-census-20261203/verified-independent-partial-outcomes.json) · [Quote claim controls](../build/vps-qualification/paper-quote-checked-partial-20261204/verified-partial-claim-controls.json) · [Trial verifier](../build/vps-qualification/paper-quote-checked-partial-20261204/verify_partial_trial.py)

The partial-fill trial has a separate cleanup verifier. It keeps the three
original order IDs through withdrawal, reconciles any additional executions
to each paper account, and requires terminal entry orders before an authored
market close can be verified. If a follower holds more than the leader, the
assessment calls for review of that follower's remaining position. If a
follower is already flat, the close check requires zero orders on that account.
The physical-account checks reproduced three recorded GTC cancellations and
two recorded close batches with starting positions of one, zero and one and
one, one and one. A fill reported after cancellation, unequal close quantities,
and refusal of a replacement order during withdrawal were checked with local
controls. The quote-checked native trial and its cleanup still await a run.
[Cleanup verifier](../build/vps-qualification/paper-quote-checked-partial-20261204/verify_partial_cleanup.py) · [Reproduced paper histories and controls](../build/vps-qualification/paper-quote-checked-partial-20261204/verified-partial-cleanup-controls.json)

The dedicated source now has a compiled variant for bounded withdrawal and
close requests. The native study requires the original persisted entry claim,
the exact active paper scope, and an unexpired approval. It checks again
after writing the command claim. A market close uses the approved quantity
only while it matches the strategy's open lots. The posting helper requires
a recent independent three-account capture and atomically replaces only the
exact previously claimed inbox request. Local PowerShell exercises covered
both replacements and rejected changed requests, stale inventory, missing
claims, wrong module hashes and duplicate posts. Twenty-two local C# controls
passed. Two deterministic compilations against the installed SDK export
produced the same DLL hash. The additional study files are queued for VPS
staging after the active paired chart measurement, ahead of native installation.
[Exact compiled source](../build/vps-qualification/paper-quote-checked-partial-20261204/bounded-cleanup-source/compile.json) · [Native authorization controls](../build/vps-qualification/paper-quote-checked-partial-20261204/bounded-cleanup-source/verified-native-authorization.json) · [Posting and installation controls](../build/vps-qualification/paper-quote-checked-partial-20261204/verified-bounded-cleanup-binding-controls.json)

The trial capture now records the independently checksummed account and
router journals, native chart attribution, authored callback log, and exact
native command claims for the same paper stage. It compares each stream
with the armed baseline and can finish publishing a verified stage after an
interruption. Close and withdrawal verification require the exact prior
assessment, live source binding and one completed authored callback for the
posted command. If the router has already retired a settled trade, the local
inspector reconstructs ownership from the saved interval. The capture checks
reproduced the saved transition from three one-contract paper positions to
flat and the two retired follower ledgers. Local controls also rejected a
restarted feed, a wrong opening quantity, an expired callback and a repeated
authored frame. The physical partial-fill trial remains pending.
[Capture controller](../build/vps-qualification/paper-quote-checked-partial-20261204/capture_partial_case.py) · [Evidence and publication controls](../build/vps-qualification/paper-quote-checked-partial-20261204/verified-partial-case-publication-controls.json)

The native opening controller verifies the dedicated `MNQZ6` chart, its
paper leader and the exact installed study before opening the prepared copy.
Only the two trial inputs are armed in that copy. All six chart Auto Trading
switches are saved off. Activation then requires unchanged flat inventories
on the three paper accounts, an empty command inbox, the exact native chart
selected, and matching Paper Trader account and confirmation controls. The
capture confirms the strategy callback changed from Auto Trading off to on
and compares the two flat initializations before a trial can post. The
archived three-account initialization replay passed, and local controls
refused a different workspace, an incorrect native chart handle and an
unexpected newer trading state. After the timing run, the VPS verified the
staged source and the armed-input workspace hashes. Opening and activation
have yet to take place on Windows.
[Opening and activation controller](../build/vps-qualification/paper-quote-checked-partial-20261204/open_partial_case.py) · [Workspace, native chart and flat account controls](../build/vps-qualification/paper-quote-checked-partial-20261204/verified-partial-case-opening-controls.json)

The trial runner posts one entry request after the active baseline, waits
through its approval window, and classifies the resulting physical orders.
An expiry without an order is inconclusive only after a later completed
strategy frame and continuous flat captures on all three paper accounts.
The same boundary validates an explicit native quote expiry after claim or
before authoring. A working remainder is withdrawn before any authored
market close. Excess follower exposure stays under review. For a verified
flat result, the close controller rechecks all three inventories and then
guards the native stop and discard confirmations for the dedicated clone.
The local tests reproduced unchanged real paper histories and exercised both
expiry paths, a missed publication receipt, and refusal to close with
exposure or pending commands. The live trial and closure remain pending.
[Trial runner](../build/vps-qualification/paper-quote-checked-partial-20261204/run_partial_attempt.py) · [Expiry evidence controls](../build/vps-qualification/paper-quote-checked-partial-20261204/verified-partial-case-outcome-controls.json) · [Runner and close controls](../build/vps-qualification/paper-quote-checked-partial-20261204/verified-partial-attempt-controls.json)

The partial-entry trial has a new stopped clone built against the exact
reconnect runtime. The clone uses a fresh strategy ID and attribution stream.
The VPS verified all nine uploaded files and both stopped workspace copies.
The trial checks independent order and ledger evidence as soon as a fill
arrives and can then request withdrawal of the remaining quantity. A working
entry with no fills keeps its original approval window. The withdrawal
review records incremental fills before cancellation, while cancellation is
pending, and after an acknowledged cancellation as separate outcomes. Three
recorded ordinary withdrawals reproduced, and synthetic controls exercised
all three fill sequences and a repeated late fill. The controller is running
and waits for the December 8 unequal-overlap case to close flat and restore
its ordinary paper source. It may open the new clone only with that verified
handoff before 12:18 UTC, activate before 12:25 UTC, and publish its one entry
before 12:30 UTC. Before closing, it replays the cancellation evidence and
checks the terminal account and journal inventories. The physical result is
pending.
[Exact runtime and workspace proof](../build/vps-qualification/paper-partial-cancel-reconnect-20261208/verified-stopped-rebind.json) · [VPS staging receipt](../build/vps-qualification/paper-partial-cancel-reconnect-20261208/verified-vps-stopped-clone.json) · [Early withdrawal controls](../build/vps-qualification/paper-partial-cancel-reconnect-20261208/verified-early-withdrawal-controls.json) · [Cancellation sequence controls](../build/vps-qualification/paper-partial-cancel-reconnect-20261208/verified-partial-cleanup-controls.json)
[Scheduled handoff and file hashes](../build/vps-qualification/paper-partial-cancel-reconnect-20261208/verified-partial-cancel-reservation.json) · [Timed publication and settlement controls](../build/vps-qualification/paper-partial-cancel-reconnect-20261208/verified-scheduled-safety-controls.json)

The portable review of the preceding candidate now includes the physical
account journals around two operator actions. A one-tick change to primary
limit 209 left follower limit 210 working at its original price. Cancelling
Twin primary stop 260 left follower stop 261 working. Extending the same
check through the later, separate cancellation of 261 correctly fails the
unchanged-follower assertion. The archive also contains the VWAP and Twin
round trips and the Windows adapter replay of the recorded Noise native exits.
[Review archive](../build/vps-qualification/paper-review-native-interventions-20261203.zip) · [Clean extraction and negative controls](../build/vps-qualification/verified-native-intervention-scope-20261203/extracted-intervention-review.json)

The next paper candidate passed all 177 Windows SDK checks and compiled
all five studies against the exported VPS assemblies. Its standalone load
executable is byte-identical to the preceding deterministic build. Its
runtime DLL is staged. The ORB chart continued on its previously installed
runtime while these checks ran.
[Frozen build](../build/vps-qualification/verified-native-quantity-attribution-20261203/results.json) · [Staged DLL](../build/vps-qualification/verified-native-quantity-attribution-20261203/staged-paper-runtime.json)

The qualification runner can now select a paper chart by native window
handle. On the VPS it selected the stopped VWAP chart and returned to the
active ORB chart. It verifies the process start time, workspace hash, chart
caption and saved geometry, then reads back the active chart handle. The
observation-only NQ chart failed the dated-MNQ scope check. The selector
only changes the active chart in the dedicated MultiCharts window.
[VWAP selection](../build/vps-qualification/evening-runtime-observed-signals-20261203/chart-select-1-05711b4c97b04672b3c4893b5814e9b5.json) · [ORB selection](../build/vps-qualification/evening-runtime-observed-signals-20261203/chart-select-4-8cf1a9de15f94633b2ea3ba807142e16.json) · [Rejected chart](../build/vps-qualification/evening-runtime-observed-signals-20261203/chart-inspect-0-ec65b0db34994859a31724c9e3f5ae1b.json)

### December 3 — manual edits to a mapped native target

An installed Windows SDK fixture changed a mapped native target by one tick
while retaining its physical identity and `IsManual=false`. The original
handler threw and stopped processing that batch. The revised handler records
the discrepancy against the identified trade, retains its accepted native
terms and continues processing the batch. A duration change also triggers
intervention because the native strategy instruction supplies no new TIF.
In both cases, a repeated observation produced no amendment or adoptable
strategy revision. The 160 Windows SDK fixture checks passed. The revised
paper DLL is staged for the running-host intervention test.
[Original exception](../build/vps-qualification/native-intervention-transport-regression-20261203/windows-sdk-checks.txt) · [Corrected SDK results](../build/vps-qualification/verified-native-intervention-scope-20261203/windows-sdk-checks.txt) · [Staged runtime](../build/vps-qualification/verified-native-intervention-scope-20261203/staged-paper-runtime.json)

The standalone resource fixture now builds reproducibly. Two clean builds
produced the same SHA-256 as the fixture in the new paper package. Changing
the dispatch cadence changed the hash. The two preceding executables had
identical code, references and resources, with differences confined to the
COFF timestamp and CLR module ID. Their measurements retain their original
identities. This allows future chart-only edits to reuse measurements of the
same executable. Installed chart timing still requires its own runtime identity.
[Binary and source comparison](../build/vps-qualification/verified-source-identity-loss-20261203/resource-fixture-equivalence.json)

### December 3 — Twin stopped on an invalid primary profile sample

At 03:10 UTC, on a real-time Default callback, MultiCharts returned an
unrecognized profile string for Twin's paper chart. The account still read
AQ QUAL FOLLOWER B and the dedicated Paper Trader profile was connected.
The installed qualification guard threw. While MultiCharts waited for an
operator response to its unfilled-order dialog, Twin's router ledger still
showed its route as available. Both accounts had a working one-contract sell
stop at 27,204.25 and neither held a position.

Cancelling just the primary order, 260, left follower A's order 261 working.
After a separate cancellation of 261, independent SDK inventories showed all
three accounts flat, all orders terminal and zero pending commands. Twin's
route recorded an external cancellation and remained isolated. ORB kept its
own registered route on the same follower.
[Primary cancelled, follower working](../build/vps-qualification/evening-runtime-observed-signals-20261203/observed-031925968630.json) · [Flat inventories](../build/vps-qualification/evening-runtime-observed-signals-20261203/post-twin-flat.json)

The new paper guard blocks transmission and isolates the registered source
before propagating a scope error. When a valid paper account reports a
profile name absent from the host catalogue, the chart holds its decision
until it receives a fresh valid identity. A previously active route that
lost its identity requires reconciliation and explicit Resume. All five
paper studies compiled against the VPS SDK. This build is staged for its
running-host checks.
[Compiler and fixture results](../build/vps-qualification/verified-source-identity-loss-20261203/results.json)

Three prespecified Windows runs on this build each processed 4,000 source
changes, 39,800 follower amendments, 100 cancellations and 100 follower fills.
All 100 routes settled with zero pending commands. In run order, reducer p99
was 2.041, 2.010 and 2.148 ms, above the 2 ms target each time. CPU was
9.231%, 10.080% and 9.773% of one core. Dispatch p99 was 74.183, 72.537
and 92.135 ms. The separate ten-second burst completed all 99,800 amendments
and measured 3.245 seconds dispatch p99. At idle, the fixture used 0.026% of
one core and 13.29 MiB of incremental private memory after mapping 1,000
orders. These are standalone measurements. The build has no qualified
production workload limit.
[Measurement protocol](../build/vps-qualification/verified-source-identity-loss-20261203/standalone-resource-protocol.json) · [All five measurements](../build/vps-qualification/verified-source-identity-loss-20261203/standalone-resource-series.json)

### December 3 — VWAP Pullback ADX and Twin Continuation shared a follower through both exits

Two actual strategy charts entered one MNQ contract each on the same Paper
Trader follower. At 02:51 UTC VWAP entered long. On the next minute it
submitted a sell limit at 27,520 and a sell stop at 27,505.25. Each account
had its own working OCO pair. At 02:54:51 both VWAP stops filled and both
targets cancelled. Follower A still had Twin's one long contract and working
sell stop. That stop filled at 02:55:32. The two primary accounts and A
then had zero contracts, zero working orders and zero pending commands.
The independent account journals cover all 14 physical orders in the two
episodes. The VWAP primary and follower entry fills differed by 3.50 points.
The November 30 incident involved a VWAP target fill. This installed VWAP
episode exercised the opposite OCO outcome.

The paper charts ran DLL `de0c5c605fd9…`. The review archive also
contains the compatible recovery candidate and can replay these observations
offline against it. Reconstructing the two replay inputs from the packaged
journals reproduced all 24 VWAP transitions and 35 Twin transitions.
[Verified account inventories](../build/vps-qualification/evening-runtime-observed-signals-20261203/observed-025534077563-verified.json) · [Download the paper review](../build/vps-qualification/paper-review-vwap-and-twin-round-trips-20261203.zip) · [Extracted-package checks](../build/vps-qualification/verified-historical-recovery-20261203/extracted-vwap-and-twin-round-trips.json)

### December 3 — Twin Continuation and the current review build

At 02:45 UTC the actual Twin Continuation paper chart submitted a one-contract
GTC sell stop at 27,204.25 on account B. Its follower A submitted the same
terms. At 02:50 both breakout stops had cancelled, both accounts filled the
momentum long, and both held a one-contract native sell stop at 27,496.50.
The independent account histories matched all six physical orders. The
separate VWAP primary was flat at both observations. These charts used the
earlier installed runtime. [Breakout orders](../build/vps-qualification/evening-runtime-observed-signals-20261203/observed-024501295869-verified.json) · [Momentum entry and working stop](../build/vps-qualification/evening-runtime-observed-signals-20261203/observed-025001052069-verified.json)

The compatible recovery candidate passed 596 reducer checks, 146 routing
checks and 144 Windows SDK checks. Its Windows workload used 13.2 MiB of
additional private memory after mapping 1,000 orders and 0.130% of one core
at idle. Across 4,000 sustained source events it reconciled 39,800
amendments, 100 cancellations and 100 follower fills. Reducer p99 was
1.923 ms and dispatch p99 was 75.500 ms. CPU was 10.240% of one core,
above the 10% limit. The ten-second burst drained with dispatch p99 of
3,373.110 ms. These timings used the standalone Windows fixture.
The extracted review package reproduced the five historical journal
restarts, six captured-case replays and all 15 crash boundaries.
[Paper package](../build/vps-qualification/paper-review-historical-recovery-20261203.zip) · [Extraction and restart results](../build/vps-qualification/verified-historical-recovery-20261203/extracted-compatible-paper-review.json)

Windows reported successful completion of that compatible-recovery build's
eight-hour retention task. The downloaded result matched the raw sample
checksum, fixture and terminal record. The 481 samples covered 4,800 settled
ledgers with 990 working tickets retained. Peak incremental private memory
was 13.40 MiB and the first and last quarter medians were both 29,917,184 bytes.
The four then-completed soak receipts each reverified against their original
fixture. At that scheduler check, the follower-selection-cache build matched
the fixture scheduled for December 4 at 09:20 UTC. The later Resume-guard
fixture took that slot.
[Historical eight-hour result](../build/vps-qualification/verified-historical-recovery-20261203/soak-d5da8674a852458384a8d76fce8518cd/eight-hours-verified.json) · [Earlier fixture and scheduler verification](../build/vps-qualification/paper-follower-selection-cache-20261203/verified-retention-lineage.json)

### December 3 — restart validation against retained paper histories

Removing a complete checksummed record from a test journal exposed a recovery
gap. The reader accepted the two surrounding records. It now rejects a
missing sequence inside or between modern typed batches, including the first
retained batch after compaction. Historical formats through binary version 9
could merge adjacent route updates. Two original version 6 paper envelopes
advance from sequence 2 to 5 and are covered by a compatibility regression.

The corrected inspector reopened five saved VPS journals, through sequences
1,280 to 1,835. The order, route and command states matched their original
Windows audits after normalizing serialization of otherwise identical
timestamps and omitted nulls. The intermediate build named
`verified-consecutive-recovery-20261203` rejected the real legacy prefix and
is unsuitable for deployment. `verified-historical-recovery-20261203` contains
the compatible reader.
[Replay of retained paper journals](../build/vps-qualification/verified-historical-recovery-20261203/historical-recovery-compatibility.json) · [Corrected build](../build/vps-qualification/verified-historical-recovery-20261203/results.json)

### December 3 — working market corrections and follower quote selection

An outstanding Join could still buy its original quantity after the leader
had closed. The reducer now cancels the identified working remainder, counts
any fills received during the cancellation, and sizes the strategy exit to
the confirmed follower position. Five synthetic fill sequences cover no fill,
a partial fill, and a completed fill crossing the cancellation. These are
reducer tests. The installed paper Join below produced no follower order.

The candidate obtains correction prices from the follower's broker profile.
In a two-profile replay fixture both accounts held the same contract and
chose Join. Only the profile with an eligible ask could proceed. Removing
that quote blocked its prepared command while the second profile became
eligible on its own price. The five signals compiled against the exported
SDK with 589 reducer checks and 146 routing checks. A two-chart fixture
also verified that a standby can service its timer while the shared reducer
is occupied. Following the owner's explicit retirement, its next timer
acquired the lease and resumed the 50 ms cadence. The standby requests
100 ms between checks while another owner serves the SDK.
[Source and SDK build results](../build/vps-qualification/verified-follower-quote-scope-20261203/results.json)

The preceding working-correction build processed all 39,800 amendments,
100 withdrawals and 100 follower fills with zero pending commands in the
sustained Windows fixture. CPU was 8.373% of one core, dispatch p99 was
71.102 ms and reducer p99 was 2.104 ms, above the 2 ms target. The burst
also completed all admitted operations and measured dispatch p99 of
3,229.658 ms. Both measurements used the standalone synthetic broker.
[Sustained result](../build/vps-qualification/verified-working-join-remainder-20261203/mixed-sustained-e3f5b0a829f042449377d5aad13de8d6.json) · [Burst result](../build/vps-qualification/verified-working-join-remainder-20261203/mixed-burst-4b686a7090974a57a2a09b71fc652ac1.json)

The follower-profile candidate passed 144 Windows SDK checks, all 15 Windows
process-crash boundaries and six captured-case replays. Its standalone sustained
run measured 2.028 ms reducer p99, 74.551 ms dispatch p99 and 11.369% of one
core. Reducer latency and CPU both exceed the targets. The separate ten-second
burst reconciled 99,800 amendments, 100 cancellations and 100 follower fills.
Dispatch p99 was 3,557.716 ms. The new DLL is staged separately on the VPS.
[Sustained result](../build/vps-qualification/verified-follower-quote-scope-20261203/mixed-sustained-e83cc5f9df7a4c86a747e84f5f4603af.json) · [Burst result](../build/vps-qualification/verified-follower-quote-scope-20261203/mixed-burst-b37b0bf66ffa4bd882cb91d51d182fcb.json) · [Staged DLL](../build/vps-qualification/verified-follower-quote-scope-20261203/staged-paper-runtime.json)

### December 3 — isolated follower and explicit missed-trade choices

On two one-contract paper trades, an unallocated limit on follower A isolated
that account. The settings dialog identified the exact working order when
Resume was attempted. After each limit was cancelled unfilled, the strategy
entered on the leader and on follower B. Resuming A left it flat. Skip kept A
flat through the first exit. On the second trade the operator chose Join with
a 30-second window and a four-tick limit. No corrective order was sent. The
running build later displayed “Maximum correction age exceeded” and its ledger
still held the expired approval. All three accounts ended flat. The SDK evidence
establishes the absence of a fill or order on A throughout both episodes.
[Installed observations](../build/vps-qualification/controlled-two-follower-recovery-20261203/verified-two-follower-recovery.json)

The updated candidate reports “Leader trade skipped” while the leader holds a
skipped position. Replaying the two recorded operator choices against it
reproduced the exposure display and restored the choice after Join expired.
The archive includes the three paper account histories, router journals,
operator receipts, identities of the observed and candidate builds, and the
commands to reproduce both results. Extraction verified 255 checksummed files,
14 installed observations and both candidate replays. The candidate also
passed 144 installed SDK fixture checks and the 15 Windows crash boundaries.
A successful corrective fill and an installed test of the corrected expiry
dialog remain open.
[Recovery review archive](../build/vps-qualification/paper-review-two-follower-recovery-20261203.zip) · [Extraction receipt](../build/vps-qualification/verified-paper-recovery-status-20261203/extracted-recovery-review.json)

### December 3 — independent registration of a repaired chart copy

The original and repaired paper charts registered distinct strategy IDs on
the same MNQZ6 follower. The original used the dedicated leader account. The
copy used paper account B. After resuming the original route, both routes were
available with zero pending commands. The independent paper order histories
retained all 48 leader, 58 follower A and 50 follower B orders with identical
terms and no new execution. The extracted 219-member review archive includes
this result, the rejected duplicate, shared-order traces and measured callback
latency. It reproduces four recorded trade cases and the crash matrix.
[Repaired identity evidence](../build/vps-qualification/two-day-paper-identity-repaired-20261203/identity-result.json) · [Paper review archive](../build/vps-qualification/paper-review-matched-charts-and-shared-orders-20261203.zip) · [Independent extraction](../build/vps-qualification/verified-pending-recovery-choice-20261202/extracted-matched-shared-review.json)

### December 3 — matched primary chart latency

The installed VWAP charts completed all 101 corresponding one-minute decisions
in the prespecified window. The chart with an empty follower selection measured
4.1414 ms p99. The chart with one selected follower measured 4.8809 ms p99,
a 17.86% increase against the 5% maximum. Both ran the same study and runtime
outside the entry window. All three observed paper accounts were flat with no
working orders before and after stopping the charts. Guest CPU averaged
16.58% across four logical processors. The measurements cover whole strategy
callbacks and do not identify which operation caused the increase.
[Matched callbacks and host counters](../build/vps-qualification/matched-two-day-paper-callbacks-20261202/matched-callback-result.json)

The subsequent correction-audit candidate passed 144 installed Windows SDK
adapter checks, all 15 Windows synthetic-broker crash boundaries, and a replay
of the recorded Noise entry and its two native exits. The new paper DLL was
staged separately. The latency measurement above belongs to the earlier runtime.
[SDK fixture](../build/vps-qualification/verified-correction-execution-audit-20261203/windows-sdk-checks.txt) · [Windows crash results](../build/vps-qualification/verified-correction-execution-audit-20261203/order-crash-matrix-366f596debfb4b35877a3de2c4de9de5.json) · [Staged DLL identity](../build/vps-qualification/verified-correction-execution-audit-20261203/staged-paper-runtime.json)

The candidate's sustained Windows fixture reconciled 39,800 amendments,
100 withdrawals and 100 follower fills across 1,000 mapped orders. It ended
with zero pending commands. Dispatch p99 was 76.406 ms and CPU averaged 9.928%
of one logical core. Reducer p99 was 2.487 ms against the 2 ms limit.
A separate instrumented run recorded every callback. Of 4,000 updates,
48 took at least 2 ms. In 32 of those, committing the authored frame took
at least 65% of elapsed time. Seven coincided with a generation-zero collection.
[Sustained workload](../build/vps-qualification/verified-correction-execution-audit-20261203/mixed-sustained-c88ddd09851549f7b8bb99876aec3ce3.json) · [Instrumented Windows measurements](../build/vps-qualification/verified-correction-execution-audit-20261203/windows-mixed-stage-trace/measurement.json)

### December 3 — explicit Join expiry and correction execution evidence

A focused test reproduced a missed trade that remained flat after Join expired
and could no longer be joined or skipped. The candidate reopens the choice
after the submission window expires. A late quote by itself produces zero
orders. A partially filled correction keeps its working remainder and a later
fill updates the same trade. A stale settings dialog cannot renew an earlier
Join after another decision.

The final check before a corrective market order now records the executable
bid and ask, the leader reference and the policy timing and deviation limits.
The fixture changed the quote during the broker capability check, then
verified that the later quote appeared on the ticket. For a buy and a sell,
the reported slippage was 1.5 ticks adverse. A revised cumulative average
changed the result to 0.25 ticks favorable and added zero contracts. The
binary journal round-trip retained these measurements. All five signals
compiled against the exported SDK and the reducer passed 563 checks.
The matched paper charts use the earlier frozen build.
[Candidate verification](../build/vps-qualification/verified-correction-execution-audit-20261203/results.json) · [Recorded order replays](../build/vps-qualification/verified-correction-execution-audit-20261203/captured-case-replays.json)

### December 3 — replay of the recorded Noise native exits

The Windows adapter reopened a copy of the actual Noise paper journal through
sequence 1,321. At that boundary the primary entry had filled one contract and
the router had yet to identify either native exit. With source observation
transferred to the monitor in the fixture, the entry and the original working
stop and target records arrived twice. Both children acquired their original
physical IDs, quantities, prices and OCO membership. The replay retained one
primary contract, zero follower contracts and zero commands. The stop boundary
was introduced in replay. A running-chart handoff remains open.
[Replay input](../build/vps-qualification/verified-recorded-sdk-handoff-20261203/recorded-noise-handoff.json) · [Windows receipt](../build/vps-qualification/verified-recorded-sdk-handoff-20261203/recorded-handoff-c16f3a8141774ab4a86f7658bf8603f5.json)

The coordinator now keeps the old observer's ownership through SDK disposal
when the observer stops between timer callbacks. The same guard covers the
decision to release an active callback and a concurrent stop. A standby can
open its SDK session after the retiring order and quote contexts close.
Windows passed 696 reducer checks and 225 SDK adapter fixture checks. The
regression holds the retiring lease through an idle stop, rejects repeated
stops and competing callbacks during cleanup, and confirms that the standby
receives a new lease afterward. The candidate also replayed the captured Noise
parent and both native exits, attributed each exit once and left the follower
isolated. The new DLL is staged separately on the VPS. The running-chart
transition remains a separate qualification case.
[Source and SDK build](../build/vps-qualification/pump-cleanup-lease-20261203/results.json) · [Windows regressions and recorded replay](../build/vps-qualification/pump-cleanup-lease-20261203/verified-windows-pump-and-replay.json) · [Staged runtime identity](../build/vps-qualification/pump-cleanup-lease-20261203/staged-paper-runtime.json)

An alternating Windows load comparison ran each exact fixture twice at the
original trading process's Normal priority. Both handoff-fix runs passed at
100 changes per second with 1,000 mappings. Reducer p99 was 1.334 and 1.263 ms,
dispatch p99 was 64.476 and 64.131 ms, and CPU was 8.527% and 7.589% of one
core. Both preceding-build controls also passed. Every run settled 1,000
mappings with zero pending commands and paused routes. The original trading
and paper processes kept their recorded identities and priorities.
The same handoff-fix fixture at Normal priority used 0.052% of one core and
16.58 MiB incremental private memory at idle. All 1,000 mappings settled in
the 1,000-changes-per-second burst, with no paused routes or pending commands.
The burst ended 12.965 seconds after start, including the 10-second input
window. Event-to-dispatch p99 was 3.182 seconds in that burst.
[Recomputed sustained comparison](../build/vps-qualification/pump-cleanup-lease-20261203/matched-normal-sustained/recomputed-series.json) · [Idle and burst receipts](../build/vps-qualification/pump-cleanup-lease-20261203/idle-and-burst-live-priority/verified-series.json)

The exact build's garbage-collection trace recorded 68 suspensions and a
maximum and p99 pause of 7.7781 ms. The verified resource report passed all
five idle and sustained gates. Its verifier rejected moving a candidate run in
the predeclared sequence, selecting a later candidate result, and changing
the baseline priority. Windows also passed all 15 command crash cases. Its
matching inspector recovered archived ORB fill 290 with all 41 backup files
matching before and after inspection. The candidate archive passed 224 file
checksums from a clean extraction and reproduced both recorded paper replays,
the resource report, archived ownership, and the 15 crash outcomes.
[Candidate review archive](../build/vps-qualification/paper-review-pump-cleanup-resources-and-recovery-20261203.zip) · [Windows resource report](../build/vps-qualification/pump-cleanup-lease-20261203/verified-windows-behavior.json) · [Extraction receipt](../build/vps-qualification/pump-cleanup-lease-20261203/extracted-current-recovery-review.json)

Windows scheduled this build's eight-hour retention run for 01:05 UTC on
December 4, after the installed chart timing window. Before starting the
fixture the task verifies the original process identities, checks that the
paper process has its Below Normal priority, and verifies all package hashes.
Its worker also runs at Below Normal. The one-minute smoke run has a separate
Windows task. It passed with 120 settled ledgers, 990 retained tickets and
13.46 MiB peak incremental private memory. The eight-hour result remains pending.
A read-only Windows check confirmed the latest task was ready for its scheduled
01:05 UTC start. The earlier GTD validation task was still running after 86
minutes with 870 settled ledgers, 990 hot tickets and private memory 184 KiB
below its warm-up level. Both fixture hashes and host process identities matched.
[Windows task and progress receipt](../build/vps-qualification/pump-cleanup-lease-20261203/soak-b8fd5bd9d2404fd59dd2f9b9aa0ca2b6/verified-schedules-and-progress-1711.json)
[Retention schedule](../build/vps-qualification/pump-cleanup-lease-20261203/soak-b8fd5bd9d2404fd59dd2f9b9aa0ca2b6/launch.json) · [Verified retention smoke run](../build/vps-qualification/pump-cleanup-lease-20261203/soak-b8fd5bd9d2404fd59dd2f9b9aa0ca2b6/smoke-verified.json)

A separate paper workspace is staged for the installed observer transfer.
The standby monitor starts disabled so the source can establish ownership
first. The case calls for one resting order on the leader and follower A,
then enabling the monitor with its Auto Trading off. After stopping the
source study and retaining both working orders, a scoped follower cancellation
must reach the router through the monitor. The evidence must show no source
callbacks or new router commands during this interval, an unchanged primary
order and zero exposure. All six saved Auto Trading switches and 25 activation
inputs are off. The workspace and runtime match their Windows hashes, the
source inbox is empty, and the installed transfer is pending.
[Observer transfer declaration](../build/vps-qualification/paper-observer-transfer-20261204/manifest.json) · [Windows staging receipt](../build/vps-qualification/paper-observer-transfer-20261204/staged-workspace.json)

The observer-transfer verifier checks the stopped workspace and both original
working order identities before the controller cancels the scoped follower order.
Save a separate `source-stopped.wsp` showing the source disabled and the
monitor enabled, then run `verify_multicharts_observer_transfer.py <case-dir>
--before-cancel` against the captured `armed-flat`, `working` and
`source-stopped` stages. Both original one-contract buy limits must still be
working with the same accepted terms. The records from all three independent
observers must remain continuous while the source stops, and the inspector
must find zero router commands across that handoff. After the cancellation,
the full verifier checks the independent account histories, unchanged source
log across a one-minute decision interval, and the separate command journal
window for the cancellation. The earlier installed attempt still fails because
primary paper order 166 was cancelled when its source stopped. The exact
candidate inspector rejected an archived interval containing six command
records and accepted an archived interval that contained none. The new
installed handoff is pending.
[Observer-transfer verifier](../scripts/verify_multicharts_observer_transfer.py) · [Recorded order and journal controls](../build/vps-qualification/paper-observer-transfer-20261204/continuous-handoff-controls.json)

The observer-transfer verifier also accepts `--complete-command-history`.
It requires every durable ordinal in the handoff and cancellation intervals,
in addition to the inspector's before/after hash and command checks. An archival
reconnect reproduced all 96 records through the rebuilt working orders and all
30 subsequent records through separate cleanup, with zero router command
records. The independent SDK histories showed three unfilled limits with the
same numeric IDs and changed physical fingerprints after reconnect. Both
follower routes stayed isolated while the rebuilt orders worked and through
their zero-fill cancellation. A known placement interval and a synthetic gap
in a legacy journal both failed the complete check. The upcoming installed
monitor trial still uses its pinned quiet-frame build. Its pump-election
source matches the current reconnect build. The current build adds the earlier
follower identity check and idempotent isolation to the observation path.
[Complete reconnect audit](../build/vps-qualification/working-reconnect-complete-command-audit-20261204/verified-reconnect-command-absence.json) · [Archived input verifier](../build/vps-qualification/working-reconnect-complete-command-audit-20261204/verify.py)

The earlier stop also restarted all three independent account streams. The
replacement workspace puts the paper source on chart 5, the three account
observers on chart 1 and the standby router monitor on chart 0. It preserves
the exact source identity and runtime. All six charts and 25 activation inputs
are saved off. Windows verified the unopened replacement, runtime and
cancellation-worker hashes. The stopped-layout verifier accepted the generated
control and rejected six changes, including a missing or armed observer, an
incorrect account, and an observer sharing the source chart. The later
cancellation request uses only evidence from the replacement workspace.
[Replacement staging receipt](../build/vps-qualification/paper-observer-transfer-independent-charts-20261204/staged-workspace.json) · [Stopped-layout controls](../build/vps-qualification/paper-observer-transfer-independent-charts-20261204/workspace-layout-controls.json)

The guarded opening runner is waiting for the preceding chart-copy workspace
to close flat. It checks the independent broker histories and command journal,
keeps a verified recovery backup, and switches only the dedicated paper DLL
reference. The eight installed study sources have the same hashes in both
frozen packages. The runner opens the replacement with Auto Trading off and
records fresh flat account histories and the three verified chart handles.
Its opening checks and local helper compilation passed. The installed opening
has yet to run.
[Guarded opening runner](../build/vps-qualification/paper-observer-transfer-independent-charts-20261204/open_stopped.py) · [Frozen opening checks](../build/vps-qualification/paper-observer-transfer-independent-charts-20261204/verified-opening-helpers.json)

The next workspace copy has only the controlled strategy's two paper inputs
armed. Auto Trading is off on all six charts, and Windows verified that the
source inbox and callback logs are absent. The entry controller requires a
fresh independent flat capture, an exact active source and runtime match,
and a verified quote. It prepares one buy limit 150 points below the observed
bid and refuses to post it after 30 seconds. Replaying a recorded quote at
its original time reproduced 26,876.75 from a 27,026.75 bid. The old quote
failed the freshness check at current time. Windows parsed the controller
template without executing it. All 28 capture verifier checks passed.
[Armed-copy staging receipt](../build/vps-qualification/paper-observer-transfer-armed-20261204/staged-workspace.json) · [Recorded quote control](../build/vps-qualification/paper-observer-transfer-armed-20261204/archived-quote-control.json) · [Windows parsing receipt](../build/vps-qualification/paper-observer-transfer-armed-20261204/entry-controller-syntax.json)

The second handoff runner waits for the separate observer charts to establish
their first stopped baseline. It then captures the three accounts again,
closes the settled workspace and opens the armed-input copy with Auto Trading
off. It requires identical terminal order inventories across the switch and
the exact paper DLL binding. The offline controls compared two independently
captured flat paper inventories and rejected an earlier working-order capture.
The runner is waiting for the stopped opening before taking any native action.
[Second handoff checks](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-opening-helpers.json) · [Recorded inventory controls](../build/vps-qualification/paper-observer-transfer-armed-20261204/opening-inventory-controls.json)

The stop-warning control binds the one-time **Do Not Cancel Order(s)** action
to the original leader order from a fresh, verified working pair. It requires
the exact order ID and displayed one-contract MNQZ6 limit in the inspected
dialog, the same foreground window at invocation, and an unchecked
**Remember my decision** option. Windows compiled the control and ran five
synthetic order-label checks, covering mismatched order IDs, prices and
contracts. The installed warning still needs to expose the matching row and
button before the control can act. Windows did not inspect or invoke a native
dialog in this check.
[Warning control](../build/vps-qualification/paper-observer-transfer-armed-20261204/keep-verified-paper-order.ps1) · [Windows compile receipt](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-keep-order-control.json)

The stopped-source callback reader now captures the exact registered log and
the complete inventory for that source label on both sides of the follower
cancellation. It checks the paper process and runtime fingerprints and
rechecks the copied log's checksum before saving the receipt. The verifier
requires an unchanged inventory and log across a full decision minute. This
also detects a restarted source that creates a new log while leaving the
original bytes intact. Windows reproduced that case in an isolated directory,
and the local verifier rejected it. The installed observer-transfer case
still needs its two capture receipts and the physical cancellation evidence.
[Callback capture](../build/vps-qualification/paper-observer-transfer-armed-20261204/capture_stopped_callbacks.py) · [Windows reader control](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-callback-snapshot-worker.json)

The exact follower-cancellation worker compiled against the exported installed
SDK. Its request comes from the verified stopped-source capture. The worker
checks the complete connected Paper Trader inventory, both original unfilled
GTC limits, flat paper accounts, the dated MNQZ6 mapping and the target
account before claiming one cancellation of follower A's verified order. The
leader limit must remain working. The claim prevents a second call from the
same case. Windows verified the staged binary and its SDK dependencies. Its
validation mode accepted one synthetic request and rejected seven variants,
including the wrong account, a changed source tag, duplicate order IDs and an
expired request. No SDK session opened in validation mode, and the installed
cancellation path has yet to run.
[Request preparation](../build/vps-qualification/paper-observer-transfer-20261204/prepare_cancel_request.py) · [Windows validation receipt](../build/vps-qualification/paper-observer-transfer-20261204/verified-exact-follower-cancel-worker.json)

The one-shot cancellation runner now waits for the stopped native workspace,
the original working pair and the stopped-source capture. Immediately before
starting the reviewed worker, it rechecks the complete stopped callback log
inventory and the exact SDK binaries in the dedicated Paper Trader session.
After the worker runs, the observer checks the original leader limit is still
working, the monitor has recorded the follower cancellation, and the stopped
source has emitted no callbacks during a full decision minute. Synthetic
controls rejected wrong, ambiguous and out-of-scope receipts. They also
verified that an incomplete case sends zero requests and a repeat observation
uses the original attempt. The local waiter is running. Native execution and
monitor acknowledgement remain pending.
[One-shot runner](../build/vps-qualification/paper-observer-transfer-armed-20261204/run_verified_follower_cancellation.py) · [Synthetic launch and wait controls](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-native-cancel-launch-with-waiter.json)

The working-pair reader ties the handoff baseline to the armed strategy,
the queued request and the independent Paper Trader histories. It waits for
one accepted, unfilled GTC buy limit at the requested price on the leader
and follower A, with follower B clear and all accounts flat. It requires the
router ledger to account for both orders before saving the working baseline.
Replaying a prior installed capture recovered three known one-contract GTC
limits. The two-account control rejected an extra follower, a wrong price and
a different order type. This case's new working pair has yet to be placed.
[Working-pair reader](../build/vps-qualification/paper-observer-transfer-armed-20261204/capture_working_pair.py) · [Recorded and negative controls](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-working-pair-capture-controls.json)

The leader cleanup worker compiled twice with matching hashes against the
exported installed SDK. It requires the original follower cancellation claim,
the same cancelled follower limit, and the original leader limit as the only
working order on three flat paper accounts. A separate claim allows one
leader cancellation. The closeout reader rechecks the completed handoff and
continuous account histories, then requires all orders to be terminal and no
new router commands. It recovered the two cancellation transitions from a
separate recorded Paper Trader order and rejected a wrong account and an
unrelated fill. Synthetic launch controls also rejected a foreign receipt,
a different claim, ambiguous completion and a second call. Windows request
validation is queued behind the chart latency run. The cleanup waiter
requires both that validation and the physical observer takeover receipt.
[Compiled cleanup worker](../build/vps-qualification/paper-observer-transfer-armed-20261204/leader-cleanup-compile.json) · [Recorded history controls](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-leader-cleanup-history-controls.json) · [Scoped launch controls](../build/vps-qualification/paper-observer-transfer-armed-20261204/verified-leader-cleanup-launch-controls.json)

The shared-account verifier also replayed all four recorded overlap stages.
Across the two opposing paper strategies it accounted for 12 distinct orders
while both were open, 14 after closing the first, and 16 after closing both.
Deliberately merging the two follower OCO groups or removing the second
strategy's ledger caused verification to fail.
[Physical order coverage](../build/vps-qualification/controlled-sources-manual-and-oco-20261202/shared-physical-order-coverage.json) · [Negative controls](../build/vps-qualification/controlled-sources-manual-and-oco-20261202/shared-order-negative-controls.json)

### December 3 — clearing the final follower

The stopped-chart picker now applies the retained order and exposure checks
before saving the new selection. The routing fixture reproduced a prohibited
account-property read on a Timer callback before the fix. On the new build,
clearing the last flat follower disabled its route, retained its ledger and
allowed the elected event pump to run again with the empty saved selection.
A separate removal attempt after an entry fill preserved the previous selection
and its one-contract ledger.

All five signals compiled against the installed SDK export. The candidate
passed 143 routing checks, 546 reducer checks, 144 Windows SDK checks, four
recorded paper replays and 15 local process-crash cases. The paper chart
timing run uses the earlier installed build.
[Build results](../build/vps-qualification/verified-stopped-follower-selection-20261203/results.json) · [Windows SDK results](../build/vps-qualification/verified-stopped-follower-selection-20261203/windows-sdk-checks.txt) · [Paper replays](../build/vps-qualification/verified-stopped-follower-selection-20261203/captured-case-replays.json)

### December 3, 00:09 UTC — stopped-source native exit recovery

With a paper monitor still running, a stopped strategy can receive a new
native exit. The source candidate binds the child to an accepted tagged entry
on the same installed chart activation, verifies its physical fingerprint and
dated contract, then uses the ordinary native-instruction matcher. An entry
fill that arrives after its child can supply the missing evidence. A later
unmapped execution on the terminal trade identifies the physical order for
operator review.

After a journal restart, the Windows SDK fixture delivered a target's working
and filled states ahead of its parent's fill. The ledger counted the exit once
and the follower stayed isolated. Earlier, manual and unrelated-chart orders
left that ledger untouched. The candidate passed 144 Windows adapter checks,
546 reducer checks, 15 process-crash cases and four recorded paper replays.
Its paper DLL is staged under its own filename. The installed release is
still the one used for the matched chart timing run.
[Windows fixture](../build/vps-qualification/verified-stopped-native-handoff-20261202/windows-sdk-checks.txt) · [Staged module identity](../build/vps-qualification/verified-stopped-native-handoff-20261202/staged-paper-runtime.json) · [Replayed captures](../build/vps-qualification/verified-stopped-native-handoff-20261202/captured-case-replays.json)

### December 2, 23:46 UTC — chart-host settlement and late receipts

The source candidate now schedules settled-trade retirement on the elected
chart timer. A completed archive write and a recheck of the live ledger are
required before removing its working state. On restart the writer indexes
existing physical identities in bounded slices. A possible match requires an
exact disk lookup. A pending lookup holds dispatch for the affected account
while other accounts can continue. A changed terminal order or late execution
restores its original ledger and isolates the affected route for reconciliation.

The SDK fixture restarted from an actual journal, repeated a terminal receipt,
then delivered a late fill twice. The follower ledger gained one contract.
An unreadable archive retained the receipt through repair while an unrelated
account continued. A separate case verified that a cancelled order with a
changed stop price is reopened for review. The candidate also validates an
entire strategy decision before publishing its accepted order terms.
All five signals compiled against the exported installed SDK. There were
546 passing reducer checks, 139 Windows SDK fixture checks, 15 local crash
boundary cases and four successful replays of earlier Paper Trader captures.
The candidate has yet to run on an installed chart.
[Candidate build](../build/vps-qualification/verified-host-archive-recovery-20261202/results.json) · [Windows fixture](../build/vps-qualification/verified-host-archive-recovery-20261202/windows-sdk-checks.txt) · [Paper replays](../build/vps-qualification/verified-host-archive-recovery-20261202/captured-case-replays.json)

The installed paper release and its matching sources are frozen in the
[paper review archive](../build/vps-qualification/paper-review-pending-recovery-and-resources-20261202.zip).
Its independent extraction verified all 129 members. The matched VWAP
callback comparison uses that installed release.
[Extracted package results](../build/vps-qualification/verified-pending-recovery-choice-20261202/extracted-paper-review-result.json)

### December 2, 23:22 UTC — eight-hour settlement measurement

The standalone Windows process completed all 481 scheduled observations and
retired 4,800 strategy/follower ledgers. It retained 990 working tickets.
Peak private memory above the initial process baseline was 13.66 MiB. The
first and last quarter medians were 27.22 and 27.32 MiB, and the final
measurement was 1.70 MiB above the post-warm-up baseline. Cumulative CPU
averaged 0.99% of one core. The fixture explicitly calls the retirement API.
The installed chart host still needs automatic retirement with recovery of
late broker events before this result can establish host retention behavior.
[All samples and verified fixture identity](../build/vps-qualification/settlement-soak-source-20261202/soak-8b022b86529748d187b7a4cedb525180/eight-hours-verified.json)

### December 2, 23:17 UTC — missed-trade choice and copied chart identity

With entry corrections disabled, a stale Join request on a still-working limit
entry could generate a two-contract market order after a partial leader fill.
Join and Skip now require an outstanding missed-trade decision on that specific
trade. The original reproduction and both rejection regressions pass. The
dedicated Paper Trader runtime includes the fix and all five signal bindings.
The independent Windows fixtures passed 541 reducer checks, 130 SDK adapter
checks and 15 process-crash cases. The partial fill in this regression was
supplied by the fixture.
[Installed runtime and bindings](../build/vps-qualification/verified-pending-recovery-choice-20261202/verified-compiled-bindings.json)

On the dedicated host, a second chart with the same strategy instance ID
displayed the ownership conflict in the picker. The first chart retained its
registration. All three paper account histories and the router journal tail
were unchanged during the rejected request.
[Picker and broker evidence](../build/vps-qualification/copied-paper-identity-collision-20261202/identity-result.json)

On this build, the 100-changes/second fixture measured 2.047 ms reducer p99
against a 2 ms target, 75.565 ms dispatch p99 and 8.488% of one core.
Replacing repeated dirty-state queries with explicit dictionary iteration
gave mixed reducer timings across the four-run comparison. The trial change
was discarded. Burst dispatch p99 on the installed source was 3.516 seconds.
[Resource measurements](../build/vps-qualification/verified-pending-recovery-choice-20261202/resource-result.json) · [Comparison in execution order](../build/vps-qualification/dirty-state-sustained-comparison-20261202)

### December 2, 22:48 UTC — follower admission and verified resource measurements

A Windows SDK fixture reproduced an unsafe Resume on a flat follower that
still had an unallocated working order. Source `07bb3d222a9b` now checks
the current working-order identities, mappings and broker coverage on the
SDK owner thread. A missing mapped working order also blocks Resume. A
confirmed cancellation allows the operator to resume the selected route.
Other affected routes retain their own recovery state. All 130 Windows SDK
fixture checks passed. The dedicated paper-host exercise is pending.
[Regression and build](../build/vps-qualification/verified-follower-admission-20261202/windows-sdk-checks.txt)

On the same build, the isolated Windows fixture with 1,000 acknowledged
synthetic mappings measured 0.026% of one core at idle and 16.22 MiB of
incremental private memory after mapping. At 100 changes/second it recorded
1.298 ms reducer p99, 71.415 ms dispatch p99 and 7.126% of one core.
At 1,000 changes/second for ten seconds, dispatch p99 was 3.385 s, and the
fixture drained all 99,800 amendments, 100 cancellations and 100 follower
fills. The process-scoped ETW trace for a separate sustained run recorded
71 GC suspensions with a maximum of 7.19 ms and 509.24 MiB of sampled
cumulative allocation including setup and drain. The eight-hour retention
and matched chart-callback checks have separate acceptance evidence.
[Resource results](../build/vps-qualification/verified-follower-admission-20261202/resource-result.json)

The earlier installed native session-close case also has independently
verified generation and fill-receipt timestamps. Follower entry and exit
were generated 750 ms and 648 ms after the corresponding primary orders.
From follower generation to the observer's first filled event took 530 ms
and 255 ms respectively. The market entry filled at 27,371.50 on the primary
and 27,370.75 on the follower. These two pairs measure Paper Trader and its
observer; the timestamps do not expose blocking time inside the SDK method.
[Physical orders and timing](../build/vps-qualification/controlled-native-session-close-20261202/timestamped-paper-result.json)

### December 2, 22:28 UTC — dispatch under load and paper review package

On the four-core VPS, a full command batch now requests its next timer in
8 ms. The normal timer and batch size are unchanged. In the predeclared
control–candidate–candidate–control comparison, event-to-dispatch p99 under
the ten-second burst fell from 10.250 and 10.431 seconds to 3.383 and 3.357
seconds. The candidate used about 27% of one core during the burst. At 100
source events/second its two 40-second runs recorded reducer p99 of 1.526 and
1.688 ms, dispatch p99 of 67.733 and 74.906 ms, and 9.032% and 7.400% of one
core. Each sustained run accounted for 39,800 amendments, 100 cancellations
and 100 follower fills, with zero commands pending. The fixture uses 1,000
simulated physical mappings. The installed chart and actual broker have
separate timing measurements.
[Burst comparison](../build/vps-qualification/full-dispatch-batch-comparison-20261202) · [Sustained comparison](../build/vps-qualification/full-dispatch-sustained-comparison-20261202)

The paper review archive for the installed `fdc8a96602a7` build contains
109 verified members. Independent extraction reproduced 537 reducer checks,
four recorded order replays and all 15 process-crash scenarios. The extracted
paper DLL SHA-256 matches the installed DLL. The package also verifies the
earlier installed native session exit and four opposing-bracket stages against
their original evidence. The faster dispatch candidate is a subsequent build.
[Review archive](../build/vps-qualification/paper-review-native-exit-and-process-recovery-20261202.zip) · [Extraction and runtime hashes](../build/vps-qualification/verified-crash-matrix-20261202/extracted-paper-review-result.json)

### December 2, 22:09 UTC — native session exit and crash recovery

The controlled source bought one MNQZ6 on the primary and follower A with
only its native session-exit instruction. At 22:05:00.862 UTC MultiCharts
generated primary market order 230, `End of Day Exit`. It generated follower
order 231 at 22:05:01.510 UTC. Both sold one at 27,375.50. There were zero
price-based exits, unrelated account events or pending commands. The three
dedicated accounts were flat after both chart strategies stopped. The order
generation difference was 648 ms on this run.
[Session-exit order mappings](../build/vps-qualification/controlled-native-session-close-20261202/session-close-result.json) · [Stopped account audit](../build/vps-qualification/controlled-native-session-close-20261202/stopped.json)

A restart regression found that one strategy's unresolved command could
leave another strategy eligible to send on the same follower. The revised
coordinator applies uncertainty to every existing strategy on that follower
at startup and to new registrations while the command is unresolved. A timed-out
acknowledgement uses the same isolation. A matching late acknowledgement
clears the command. Affected strategies require explicit resumption and each
missed entry retains its own choice. Other destinations continue.

The Windows fixture terminated an isolated coordinator process at five points
for placement, modification and cancellation. The points were durable intent,
dispatch selection, independent broker acceptance, persisted return and
persisted acknowledgement. All 15 restarts recovered the expected broker
and journal state with zero blind retries after reconnect. The fixture uses
the real journal and a synthetic broker. Run `CoreLoad.exe --process-crash-matrix`
from the Windows verification build. The earlier installed session-exit case
used runtime source `782920508be8`. The crash suite used `fdc8a96602a7`.
[Windows process-crash results](../build/vps-qualification/verified-crash-matrix-20261202/order-crash-matrix-0cc1137f4bd44333b509b762c82ef462.json)

The four-run mixed-load comparison measured reducer p99 of 2.164 and 1.157 ms
for the reviewed build, and 2.328 and 1.883 ms for the experimental frame-key
cache. All four runs reconciled their orders. The cache did not produce a
repeatable reduction and was left out. The sustained 2 ms requirement remains open.
[Complete run order and measurements](../build/vps-qualification/mixed-frame-membership-comparison-20261202)

### December 2, 21:53 UTC — two opposing strategies with independent native brackets

Two actual one-minute paper charts used different primary accounts and shared
follower A on MNQZ6. The first went long one contract and placed a sell stop at
27,213 and target at 27,563. The second went short one contract and placed a
buy stop at 27,536 and target at 27,136. The follower was physically flat
while its strategy ledgers held +1 and −1. All four follower orders were
working. The long bracket used `local-34361943` and the short bracket used
`local-34361945`. Each belonged to a separate primary OCO group.

The first strategy's market exit cancelled only its own two legs. The
remaining follower position was short one, with the same working stop and
target at the same prices and with the same physical identities. The second
strategy's exit closed the remaining short. All 16 new physical orders on
three dedicated accounts were accounted for. The final audit found zero open
positions, working orders or pending commands. Checking the complete observer
streams also excluded transient changes to the surviving bracket.
[Opposing positions and four follower legs](../build/vps-qualification/controlled-sources-manual-and-oco-20261202/opposing-working-result.json) · [First strategy closed](../build/vps-qualification/controlled-sources-manual-and-oco-20261202/first-closed-result.json) · [Both settled](../build/vps-qualification/controlled-sources-manual-and-oco-20261202/both-closed-result.json)

Recheck each saved stage with `python3 scripts/verify_multicharts_mirror_scenario.py "$case_dir" --overlapping-brackets STAGE`
using the case directory below and `first-working`, `opposing-working`,
`first-closed` and `both-closed` in order. The review archive includes the
exact installed runtime and five generated studies, their installed module
evidence, and the newer offline verifier under a separate directory.
Extraction verified 104 file hashes, all 530 reducer checks and four independent
capture replays. The new Windows adapter fixture passed 122 checks with fixture
profiles. Remaining host and resource cases are tracked below.
[Paper review archive](../build/vps-qualification/paper-review-manual-and-overlapping-brackets-20261202.zip) · [Extracted archive checks](../build/vps-qualification/verified-manual-order-replay-20261202/extracted-paper-review-result.json)

The complete close-window audit verified all 36 durable records across both
closes. Each close prepared and sent two cancellations and one market order,
with every command and completion scoped to the closing strategy. For each
close, Paper Trader confirmed both zero-fill cancellations before the router
prepared the market order. After the first close, the shared account was
short one with the short strategy's original orders 222 and 223 still working. After the
second close the account was flat. The updated review includes the five raw
router snapshots, independent account streams and both installed source
bindings. A clean extraction verified 164 file checksums and reproduced the
reducer and the complete close-window audit. Substituting the other strategy's
route or preparing the market close before the last cancellation both failed.
The separate four-long/two-short installed case remains scheduled.
[Shared-follower close review](../build/vps-qualification/paper-review-shared-follower-close-windows-20261204.zip) · [Clean extraction and order receipts](../build/vps-qualification/shared-follower-close-windows-20261204/verified-clean-extraction.json)

### December 2, 21:48 UTC — individual manual edit and cancellation on the installed build

On the installed `782920508be8` Paper Trader build, the controlled strategy
placed a one-contract MNQZ6 buy limit at 27,000. The primary accepted order
209 and follower A accepted order 210. An operator changed 209 to 27,000.25
using the Order and Position Tracker, then cancelled that individual order.
MultiCharts reissued the primary intent at 27,000 as order 211. Through the
edit, cancellation and reissue, the independent follower stream recorded zero
changes to 210, zero fills and zero additional orders. The router recorded
external intervention on just the affected episode. Follower B had no order
events. The paper strategy subsequently withdrew 211. A separate operator
action cancelled 210. All three accounts finished flat with zero working or
pending orders. The operator then detached the settled episode.
[Paper account histories and replay result](../build/vps-qualification/controlled-sources-manual-and-oco-20261202/verified-manual-cancellation-and-replay.json) · [Retirement audit](../build/vps-qualification/controlled-sources-manual-and-oco-20261202/manual-retired.json)

To repeat the audit, set `case_dir=build/vps-qualification/controlled-sources-manual-and-oco-20261202`
and run `python3 scripts/verify_multicharts_mirror_scenario.py "$case_dir" --manual-limit cancel-observation`.
The offline fixture starts from the empty registered route, submits the
recorded initial order, binds its actual follower and replays the three
subsequent accepted primary observations. It checks for unintended follower
commands after every observation and in the complete replay journal.

```sh
replay_dir=$(mktemp -d)
python3 scripts/prepare_multicharts_mirror_replay.py "$case_dir" --manual-limit --output "$replay_dir/manual.json"
dotnet run --project tests/multicharts_order_mirroring -- --replay-capture "$replay_dir/manual.json"
```

### December 2, 21:18 UTC — ORB observation and sustained mixed load

The 15-minute ORB paper signal produced no new orders in its entry window.
The final audit verified the complete three account streams against the ready
capture. After Auto Trading stopped all three accounts remained flat with zero
working orders and zero pending router commands. The ORB order lifecycle
remains untested by this window.
[Verified window](../build/vps-qualification/native-orb-primary-afternoon-host-20261202/empty-window-result.json) · [Stopped audit](../build/vps-qualification/native-orb-primary-afternoon-host-20261202/stopped.json)

Two 40-second Windows runs of candidate `782920508be8` each settled 40,000
amendments across 1,000 mapped orders. Reducer p99 was 1.986 and 1.929 ms,
dispatch p99 was 75.406 and 75.553 ms, and CPU was 9.693% and 8.520% of one
core. These were runs one and four in a predeclared comparison. The experimental
writer in runs two and three had higher reducer p99 at 2.040 and 2.228 ms.
The reviewed candidate retains the original stream lifetime.
[Run order and measurements](../build/vps-qualification/draining-stream-comparison-20261202)

Using the same router source, the 100-changes-per-second mixed case distributed
ten source fills and ten withdrawals through 4,000 updates. The synthetic
broker received 39,800 amendments and 100 cancellations, and returned 100
follower fills. All 100 routes reconciled and zero commands remained. Dispatch
p99 was 74.774 ms and CPU was 9.305% of one core. Reducer p99 was **2.430 ms**,
above the 2 ms target. Run `CoreLoad.exe --mixed-sustained` to reproduce.
[Windows mixed result](../build/vps-qualification/verified-mixed-sustained-measurement-20261202/mixed-sustained-390dbfeb6483495f8b2d52abc5995999.json)

The same fixture published all 10,000 source events in 10.004 seconds at the
1,000-per-second burst rate, then completed the outstanding follower commands
at 21.507 seconds. It delivered 99,800 amendments and 100 cancellations,
received 100 follower fills and had zero pending commands. The measured
event-to-dispatch p99 was **11.516 seconds** during this burst. The sustained
dispatch target is measured at 100 source events per second. The burst result
quantifies how far a follower can lag even when the final orders reconcile.
[Windows burst timings](../build/vps-qualification/verified-mixed-sustained-measurement-20261202/mixed-burst-63c83879aa554bfba026cf75f51f5d96.json)

### December 2, 21:09 UTC — VWAP cancellation attribution

The VWAP signal submits its open quantity on both the target and stop. The
November 30 export reports four filled on the target and three on the cancelled
stop. It has no intermediate stop observations. The incident fixture now
submits **four on both legs** and delivers the reported three-contract
cancellation. With corrections enabled, an eligible quote produces exactly one
four-contract follower exit. The same discrepancy with corrections disabled or
the price outside its limit leaves the follower open and reports the reason.
These are counterfactual reducer results using the supplied log.

A negative control uncovered a defect. Changing the stop price on the terminal
notification could still allow a follower correction. The candidate verifies
the cancelled order's terms and the executing peer's physical OCO identity.
It handles the cancellation arriving first and an unbound platform TIF on a
stop first observed at cancellation. An unexplained price change, a new fill
on mismatched terms or a different OCO group isolates the affected trade.

The candidate compiled against the exported installed SDK, passed 530 reducer
checks, and replayed the recorded Noise, Relative Strength and opposing-source
paper scenarios. It has been staged separately on the VPS. The ongoing ORB
case uses its previously verified runtime. Full VWAP target-fill qualification
with the actual signal remains open.
[Reviewed sources and paper replays](../build/vps-qualification/paper-review-first-terminal-observation-20261202.zip) · [Build results](../build/vps-qualification/verified-first-terminal-observation-20261202/results.json) · [Staging hashes](../build/vps-qualification/verified-first-terminal-observation-20261202/staged-paper-runtime.json)

The previous review package independently reproduced all three cases after
extraction into a clean directory. All 92 member hashes matched.
[Extracted replay results](../build/vps-qualification/verified-frame-membership-20261202/extracted-package-replay-result.json)

### December 2, 20:45 UTC — Noise round trip completed

The scheduled Noise market sell filled on primary order 207 and follower A
order 208. Both previously working OCO pairs cancelled. The physical accounts
and the strategy ledger finished flat, follower B remained unchanged and the
durable journal had zero pending commands at sequence 1351. The current
reducer reproduced all six dispatches from 31 recorded transitions. The
physical exit generation gap was 2,201 ms. This case exercises a scheduled
market exit with a native stop and target already working.
[Independent account and owner evidence](../build/vps-qualification/native-noise-primary-afternoon-host-20261202/complete-native-round-trip.json) · [Reducer replay result](../build/vps-qualification/native-noise-primary-afternoon-host-20261202/confirmed-round-trip-replay.json)

### December 2, 20:43 UTC — callback measurement and resource checks

The timed paper copies now record the full calculation that reaches a strategy
decision on a completed bar, including decisions delivered on a timer. They
retain up to 2,048 decisions independently of 8,192 other callback samples.
The declared comparison uses two one-minute VWAP charts on MNQZ6 with identical
trading inputs. The baseline uses an empty follower selection and the candidate
selects follower A. The declared 17:30–19:10 Central interval is outside the
strategy's entry window. No paired host timing result is available yet.
[Stopped workspace and declaration](../build/vps-qualification/matched-primary-paper-callbacks-20261202/manifest.json)

On Windows, 34 of 75 callbacks lasting at least 2 ms spent the largest portion
of their time checking the orders against the registered routes. Only one spent
the largest portion enqueueing the journal record. The journal writer spent
1.20 s opening files, 1.26 s encoding, 2.46 s flushing and 0.45 s closing files
across 2,727 batches in a separate 40-second run. These are elapsed stage times.
An experimental 8 ms urgent batch window delivered all 40,000 amendments with
78.8 ms dispatch p99, 2.80 ms reducer p99 and 9.96% of one core. The reducer
limit remains open.
[Callback profile](../build/vps-qualification/standalone-frame-segments-20261202) · [Writer profile](../build/vps-qualification/standalone-writer-segments-20261202) · [Batch-window experiment](../build/vps-qualification/trial-urgent-window-8ms-20261202)

### December 2, 20:27 UTC — Noise native bracket on the dedicated Paper Trader

Noise bought one MNQZ6 on each account. The primary filled at 27,527.25 and
follower A filled at 27,526.00. Both accounts had a working sell stop at
27,477.25 and a working sell limit at 27,552.25. Each had a distinct physical
OCO group. The independent primary observer recorded the same workspace, chart
and native strategy identity for the tagged entry, Stop Loss and Profit Target.
The third account stayed flat. [Working orders and verified owner](../build/vps-qualification/native-noise-primary-afternoon-host-20261202/working-verified.json)

The recorded order-generation gap from primary to follower was 1,065 ms for
the entry and 2,212–2,217 ms for the exits. The follower fill observation arrived
after both native source exits. Once the router prepared the placements, it
claimed the entry in 64 ms and the OCO pair in 109 ms. Paper Trader generated
the physical follower orders 6–10 ms after the respective claim.
[Recorded timestamps](../build/vps-qualification/native-noise-primary-afternoon-host-20261202/working-latency.json)

The current reducer replayed 16 recorded transitions through the working
bracket, matched all three placements and had attributed exposure +1/+1.
Changing the stop instruction or replacing the native source name in a copy
caused the matcher to reject the replay. This checkpoint ends before the exit.
[Native replay](../build/vps-qualification/native-noise-primary-afternoon-host-20261202/native-working-replay.json) · [Negative controls](../build/vps-qualification/native-noise-primary-afternoon-host-20261202/native-replay-negative-controls.json)

Four predeclared 40-second Windows runs compared the previous writer with one
that reuses its serialization buffers. The order was previous, buffered,
buffered, previous. All four delivered 40,000 amendments. For the buffered
build, generation-zero collections fell to 65 and 66 from 80 and 81.
Reducer p99 was 2.244 and 2.787 ms for the buffered build versus 2.724 and
2.844 ms for the previous build. Buffered CPU was 9.891% and 10.696% of one
core. All four dispatch p99 measurements were below 78 ms. The CPU and reducer
targets are still open. [Predeclared comparison and individual runs](../build/vps-qualification/writer-buffer-comparison-20261202)

### December 2, 20:01 UTC — VWAP paper entry window

The checksummed primary and two follower SDK streams contained no new physical
orders between the ready capture before 13:05 Central and the final audit after
14:00 Central. All three accounts were flat with no working orders, and the
router had no outstanding commands. This window is inconclusive for VWAP
stop/target mirroring. Reproduce the comparison using
`scripts/verify_multicharts_mirror_scenario.py <scenario-directory> --no-entry`.
[VWAP window evidence](../build/vps-qualification/native-vwap-primary-afternoon-host-20261202/empty-window-result.json)

### December 2, 19:55 UTC — paper review build and Windows measurements

The paper review runtime `39913c111e27` retains each confirmed revision to
price, quantity, time-in-force and expiry while its follower acknowledgement is
outstanding. If the broker requires a replacement, the reducer waits for the
old physical order's terminal acknowledgement and accounts for its fills before
placing the replacement. The revised journal writes format 17 and reads older
supported formats. Preserve a matching journal, history and runtime for recovery.

The Windows fixture with 1,000 mapped orders delivered all 40,000 amendments at
100 leader changes per second. It measured 8.407% of one logical core and
76.464 ms event-to-dispatch p99. The combined decision-frame and accepted-order
reducer callback took 2.229 ms at p99, above the 2 ms target. The ten-second
mixed burst delivered 99,800 amendments, 100 cancellations and 100 follower
fills with zero pending commands. Elapsed time including drain was 21.960 s.
Both fixtures use synthetic broker acknowledgements. [Sustained load](../build/vps-qualification/verified-working-order-revisions-20261202/dispatch-08b25e00e85b4c67abad9bf87a3c5e64.json) · [Mixed burst](../build/vps-qualification/verified-working-order-revisions-20261202/mixed-burst-61444db583ca41d08e2b8cae94cc7c75.json)

A 60-second idle run of the same router source kept 1,000 acknowledged working
orders, ran 956 adaptive dispatcher callbacks, submitted zero commands and used
0.130% of one core. Process private memory rose by 13.0 MiB from before the
journal and coordinator were constructed to the warmed, mapped state. It fell
by 84 KiB during the idle interval. These measurements cover the standalone
coordinator. Primary chart callback timing and its installed SDK subscription
cost require the separate chart measurement. To reproduce on Windows, run
`CoreLoad.exe --idle-load 60` from the idle-measurement build.
[Idle Windows result](../build/vps-qualification/verified-idle-measurement-20261202/idle-650e7a27a0924d1894292e734a88e899.json)

The review archive was extracted to a fresh directory. All file checksums
matched. Its executable passed 519 reducer checks and reproduced the two
included captures. A separate Windows run passed 122 installed-SDK adapter
checks using fixture profiles. The afternoon paper charts still use the earlier
`48325ca05ccf` runtime. [Paper review package](../build/vps-qualification/paper-review-39913c111e27-20261202.zip) · [Windows adapter results](../build/vps-qualification/verified-working-order-revisions-20261202/windows-sdk-checks.txt)

### December 2, 19:30 UTC — offline reproduction of the installed Relative Strength trade

The current reducer reproduced the paper entry, stop/target pair and scheduled
exit from 32 captured transitions. It issued four placements and two
cancellations, matching physical order identities and terms, and finished with
both strategy ledgers flat and no pending commands. The original SDK streams
also show both OCO legs simultaneously working after the entry on each account.
The source account's accepted OCO identifier is checked at placement. The
follower has its own physical OCO identifier. This was a scheduled market exit.
[Original paper captures](../build/vps-qualification/native-relative-transient-host-20261202/complete-relative-round-trip.json)
· [Reducer replay input](../build/vps-qualification/native-relative-transient-host-20261202/managed-bracket-replay.json)

To reproduce, run the commands below from the repository root after building the
focused package. Set `reducer` to its `MirroringCheck/Check.dll`. The preparer
reads the checksummed original SDK and router journals and requires contiguous
writer ordinals. Use a fresh temporary directory for its output.

```sh
case_dir=build/vps-qualification/native-relative-transient-host-20261202
reducer=build/vps-qualification/verified-private-checkpoint-20261202/MirroringCheck/Check.dll
replay_dir=$(mktemp -d)
python3 scripts/prepare_multicharts_mirror_replay.py "$case_dir" \
  --bracket-reducer "$reducer" --output "$replay_dir/bracket.json"
dotnet "$reducer" --replay-capture "$replay_dir/bracket.json"
```

The earlier controlled target-fill capture independently identifies filled limit
orders and cancelled stops on all three paper accounts. Its older router writer
omitted intermediate ordinals. That capture cannot establish a complete reducer
replay of the target-fill interval.
[Controlled target-fill evidence](../build/vps-qualification/completed-bar-native-tp-20261202-0706/evidence.json)

The 40-second Windows load fixture dispatched all 40,000 expected amendments
at a sustained 100 leader changes/s. Dispatch p99 was 78.785 ms. CPU was 10.546%
of one logical core and reducer p99 was 2.556 ms, both above their targets.
The ten-second mixed burst validated the price sequence for every physical
order, with 99,800 amendments, 100 cancellations and 100 fills. It drained in
22.356 seconds including the burst. Both measurements use synthetic
acknowledgements. The installed paper charts ran the earlier frozen build.
[Sustained Windows result](../build/vps-qualification/verified-amendment-command-lifecycle-20261202/dispatch-6ec8dee407f7461b92576aaddfb23cac.json)
· [Mixed Windows burst](../build/vps-qualification/verified-amendment-command-lifecycle-20261202/mixed-burst-47759748ea5047b290a8e22e8df59c3c.json)

### December 2, 19:03 UTC — Windows amendment burst and VWAP preflight

The previous Windows reducer fixture delivered 44,736 of 99,800 expected price
amendments despite matching final positions. A source candidate retains each
confirmed working-price revision for its mapped follower until acknowledgement.
It also preserves cancellation eligibility if a withdrawal overtakes an unsent
amendment. In the same 1,000-mapping broker-free test, 10,000 mixed leader events
arrived in 10.004 s. The candidate delivered 99,800 amendments, 100 cancellations
and 100 follower fills. All 1,000 tickets settled with zero pending commands or
paused routes. Total elapsed time including drain was 22.336 s. The source
callback p99 was 1.728 ms. This checks burst delivery counts. Installed SDK
dispatch timing, actual broker acknowledgements and the sustained resource
targets require separate measurements.
[Previous burst](../build/vps-qualification/verified-single-primary-sample-20261202/mixed-burst-6918b7d935264495bb984e92e93da7c2.json)
[Ordered revision burst](../build/vps-qualification/verified-ordered-price-revisions-20261202/mixed-burst-a753e9e3bd6b44de9dc65528888613a4.json)

The installed VWAP paper scenario uses the same runtime as the completed Relative
Strength episode. Before its 13:05 Central window the chart was bound to the
declared instance, MNQZ6 and one selected follower A with primary AQ QUAL LEADER.
The independent SDK monitors showed all three paper accounts flat with zero
working orders. The router had no outstanding commands at sequence 1299.
[Scenario declaration](../build/vps-qualification/native-vwap-primary-afternoon-host-20261202/expected-native-lifecycle.json)
[Registration and physical account captures](../build/vps-qualification/native-vwap-primary-afternoon-host-20261202/ready.json)

### December 2, 18:51 UTC — Relative Strength paper round trip

On the installed Paper Trader, Relative Strength episode 3 opened one short MNQZ6
on B and A, placed a one-contract buy stop at 27,935.50 and buy target at
26,754.75 on both accounts, and bought back one contract on each at the scheduled
12:50 Central exit. Each account had its own working OCO group. Both legs on each
account were cancelled, both attributed ledgers returned to zero, and all three
paper accounts were flat with no outstanding commands after stopping the chart.
The entry filled at 27,492.75 on B and 27,490.75 on A. The exits filled at
27,475.75 on B and 27,476.00 on A. SDK order-generation timestamps on A followed B
by 347 ms for entry, 1,828 ms for the stop, 1,824 ms for the target and 1,939 ms
for the scheduled exit. Those intervals include host and Paper Trader processing.
This episode exercised a scheduled market exit. November's VWAP target-fill case
still requires its own paper execution. [Independent replay of all three phases and shutdown](../build/vps-qualification/native-relative-transient-host-20261202/complete-relative-round-trip.json)

The paper charts ran the reviewed `48325ca05ccf` runtime. A subsequent source build
uses a single ordinary-callback primary identity sample for registration, follower
selection and identity validation. Its paper guard waits for the timer to observe
orders if a Default callback reports an empty primary. The shared routing checks
include a getter-count regression for the initial registration callback.
[Subsequent source build](../build/vps-qualification/verified-single-primary-sample-20261202/results.json)

### December 2, 18:37 UTC — transient primary account and Windows load test

At 18:24:08 UTC the installed Relative Strength paper study received a blank primary account
on a realtime Default callback after registering on B. The prior qualification guard stopped
the study before the scheduled decision. All three paper accounts stayed flat. The paper
build now withholds strategy orders and follower transmission during that specific identity
gap while continuing observation. A mismatched identified account still fails the guard.
The next dedicated chart loaded the reviewed DLL and compiled study module. Its 12:46
Central entry and 12:50 scheduled exit have a separate predeclared scenario.
[Prior run](../build/vps-qualification/native-relative-calibrated-host-20261202/exited.json) ·
[Compiled bindings](../build/vps-qualification/verified-transient-primary-20261202/verified-compiled-bindings.json) ·
[Next scenario](../build/vps-qualification/native-relative-transient-host-20261202/expected-native-lifecycle.json)

The Windows dispatcher fixture settled 20,000 amendments with 1,000 mapped orders.
Dispatch p99 was 67.810 ms, reducer p99 was 3.181 ms and CPU was 16.540% of one core.
A bounded string-table experiment settled the same amendments at 81.778 ms, 3.045 ms and
15.762% respectively. Both runs exceeded the CPU and reducer limits. The reviewed source
retains journal format 11. The separate settlement fixture had retired 1,940 ledgers after
193 minutes with 990 hot tickets and 72 KiB of private memory growth since warm-up.
[Current Windows measurement](../build/vps-qualification/verified-transient-primary-20261202/dispatch-e1bfc72f3e6f4b659e46f771e99f6b15.json) ·
[String-table experiment](../build/vps-qualification/verified-bounded-batch-text-20261202/dispatch-8647d801914840569a40b3787347a1c5.json)

### December 2, 18:24 UTC — recovered paper commands, revision adoption and shared journal writes

The three dedicated accounts reopened flat. The older preview build had four
uncertain placements. The primary had withdrawn each one, and the follower's
physical order history was identical before and after restart. Using the
installed settings dialog to resolve all four created zero physical orders.
The flat calibration trade was then detached. The separately selected Relative
Strength route registered on paper B with only A selected for MNQZ6.
[Recovery evidence](../build/vps-qualification/native-relative-calibrated-host-20261202/preview-recovery-proof.json)

The chart callback's module IDs matched the installed five-signal compiler
output and the reviewed runtime DLL. The initial Relative Strength scenario
file inherited the previous run's source hash. Its dated addendum corrects
that field before the decision time and retains the original scenario.
[Running modules](../build/vps-qualification/native-relative-calibrated-host-20261202/running-runtime-proof.json) ·
[Scenario correction](../build/vps-qualification/native-relative-calibrated-host-20261202/runtime-identity.json)

A subsequent source candidate keeps the follower isolated after resolving
its last uncertain command. It also offers explicit adoption of identified
fresh revisions on already mapped working orders. The operator sees the
proposed terms and physical IDs. A subsequent manual edit invalidates a
proposal, and an unmatched partial fill blocks adoption. The original
broker-confirmed orders remain observable while isolated. The new reader
reconstructed all eight routes in the earlier paper journal through sequence
1,226. Adoption in the installed settings dialog is still pending.
[Historical replay](../build/vps-qualification/verified-confirmed-working-revisions-20261202/historical-replay.json)

For a single managed order amendment shared by several unchanged subscriptions,
the candidate journals the authored revision once with the recipient routes.
Each follower retains its own physical acknowledgements and fills. Existing
per-route audit exports reconstruct the original ticket delta and omit other
account names. In sequential 15-second local runs with 1,000 mappings, both
builds dispatched all 15,000 amendments. Reducer p99 changed from 1.558 to
0.746 ms, event-to-dispatch p99 from 56.219 to 68.031 ms, and CPU from 23.358%
to 22.779% of one core. The CPU target is below 10%. These measurements use
synthetic broker acknowledgements. [Earlier run](../build/vps-qualification/verified-calibrated-stop-limit-20261202/local-amendment-comparison-1824.json) ·
[Candidate run](../build/vps-qualification/verified-shared-authored-revision-20261202/local-amendment-comparison-1824.json)

### December 2, 18:03 UTC — eight installed price cases and compiled study bindings

Paper Trader B accepted and then cancelled orders 185–192, each for one MNQZ6.
All three accounts remained flat. A and the other paper account had zero new
orders. Four untaken placements remained in the older observation-only router's
journal. The six initial cases and two additional cases have separate frozen
input files. [Raw submissions, accepted prices, withdrawals and outstanding command IDs](../build/vps-qualification/fractional-source-host-20261202/all-prices.json)

| Raw primary order | Paper Trader working prices |
| --- | --- |
| Buy limit 26,000.19 / sell limit 28,900.04 | 26,000.00 / 28,900.25 |
| Buy stop 28,900.04 / sell stop 26,000.19 | 28,900.25 / 26,000.00 |
| Buy stop-limit 28,900.04 / 28,901.19 | 28,900.25 / 28,901.25 |
| Sell stop-limit 26,000.19 / 25,999.04 | 26,000.00 / 25,999.00 |
| Buy stop-limit 28,900.25 / 28,903.04 | 28,900.25 / 28,903.25 |
| Sell stop-limit 26,000.00 / 25,997.19 | 26,000.00 / 25,997.00 |

The runtime candidate now expects both stop-limit fields to round in the stop
direction on this host. It keeps the primary Send arguments intact. The
independent verifier's `matches_candidate` refers to the expectation frozen
**before each case**. Cases 5 and 6 correctly report false against the original
specification. Use `--probe-case 1` through `--probe-case 8` to reproduce the
physical evidence. [Input extension](../build/vps-qualification/fractional-source-host-20261202/additional-cases.json) ·
[Reviewed build](../build/vps-qualification/verified-calibrated-stop-limit-20261202/results.json)

Study Editor compiled the controlled source and the five signals into the same
module. The deployment verifier checks each private field's CLR type, the
Function's runtime module ID, the reviewed runtime's SHA-256, and all five
installed source hashes. One targeted rebuild can therefore be checked across
the five signals. The source adapter also removes a duplicate dictionary of
current orders and repeated wire-tag hashing during an authored Send.
[Installed binding report](../build/vps-qualification/verified-directional-prices-20261202/verified-compiled-bindings.json)

### December 2, 17:53 UTC — paper price calibration and observation-mode command preparation

The dedicated one-contract MNQZ6 source on B submitted buy limit 185 at a
raw 26,000.19 and sell limit 186 at a raw 28,900.04. Paper Trader accepted
26,000.00 and 28,900.25 respectively. The strategy withdrew each order.
The three paper accounts stayed flat and neither other account received an
order. The installed controlled source and the loaded runtime matched their
reviewed hashes. The saved workspace has one enabled study on the tested chart,
B as its strategy order account, and follower transmission off.
[Frozen cases](../build/vps-qualification/fractional-source-host-20261202/plan.json) ·
[Buy limit](../build/vps-qualification/fractional-source-host-20261202/case-1-result.json) ·
[Sell limit](../build/vps-qualification/fractional-source-host-20261202/case-2-result.json)

The first withdrawal left a durable, untaken follower placement in the
observation-only route. The captured SDK records show zero physical follower
orders. The next source candidate checks transmission eligibility before preparing
commands. Observation still tracks actual acknowledgements and fills. A leader
entry filled while the follower was observing requires a join decision. The
candidate passed 471 reducer checks and compiled against the VPS SDK. The
Windows standalone adapter fixture passed 122 checks. These price cases use
the preceding frozen runtime.
[Withdrawal evidence](../build/vps-qualification/fractional-source-host-20261202/case-1-withdrawn.json) ·
[Candidate results](../build/vps-qualification/verified-observation-command-gate-20261202/results.json)

Replay a completed case with `python3 -O scripts/verify_multicharts_mirror_scenario.py
build/vps-qualification/fractional-source-host-20261202 --probe-case 1` on one
line. The verifier checks the raw command and exact strategy wire tag against
the journal, the working and cancelled SDK fingerprints, the account nets and all
pre-existing physical orders on each of the three accounts. To reproduce the
second Relative Strength incident recovery, use `--recovered-close "AQ Mirror
Qualification|AQ QUAL FOLLOWER A|184" --recovery-stages after-incident confirmed
final-audit` with the native-relative-pinned-host-20261202 captures.

### December 2, 17:28 UTC — Relative Strength copied entry and stop, missed target and exit

On the pinned paper instance, episode 2 entered short one dated MNQ on B
(order 178 at 27,396.75) and A (179 at 27,397.75). On the next bar B
submitted OCO buy stop 180 at 27,839.50 and buy limit 181 at 26,658.75.
A submitted standalone stop 182 at the same stop price. Its target was
absent. The router's candidate limit was 106,636 ticks (26,659.00), one
tick higher than B's acknowledged price. It marked the trade externally
changed. The primary's first pre-submitted and accepted limit already had
the same 26,658.75 price. No fractional-price exception was logged.

At the scheduled exit B filled buy 183 at 27,439.50 and cancelled both
siblings. A remained short with 182 working. After verifying the sole
working order's physical identity and zero pending commands, the operator
cancelled 182, verified cancellation, and bought one on A (184 at 27,457).
All three dedicated accounts were flat with no working orders. The operator
allocated fill 184 to episode 2, bringing its attributed nets to zero.
The qualification chart was stopped. The exit phase failed.
[Entry](../build/vps-qualification/native-relative-pinned-host-20261202/entered-verification.json) ·
[Working orders](../build/vps-qualification/native-relative-pinned-host-20261202/working.json) ·
[Primary exit](../build/vps-qualification/native-relative-pinned-host-20261202/exited.json) ·
[Physical cleanup](../build/vps-qualification/native-relative-pinned-host-20261202/after-incident.json) ·
[Allocation](../build/vps-qualification/native-relative-pinned-host-20261202/confirmed.json)

The subsequent source candidate forms fractional price candidates using
the first tick satisfying the authored buy/sell stop or limit threshold.
Each separately tagged primary acceptance still has to match that one
candidate exactly. The primary receives the original raw price. The candidate
also holds the first working OCO leg for the second authored leg's acceptance
and distinguishes confirmed independent placements. A one-contract,
observation-only paper source probe can compare raw fractional orders to the
installed host's normalization before another coupled run. The installed
paper incident above used the earlier pinned build. [Candidate package](../build/vps-qualification/verified-directional-prices-20261202/results.json)

### December 2, 17:11 UTC — installed workspace recovery

The reopened paper Relative Strength chart selected the original instance
`99b3d363915d4ce19cff88737023110a` and displayed its original episode 1.
The operator allocated existing Paper Trader buy fill 175 on A through the
chart picker. Its follower ledger moved from short one to flat. Detaching the
episode then marked it terminal and preserved its historical leader ledger at
short one. All three paper accounts were physically flat throughout. The
before, allocation and detach captures have identical physical order membership
and zero pending router commands. This qualifies the specific installed
workspace recovery and leaves the preceding missing-bracket incident on record.

Reproduce with `python3 scripts/verify_multicharts_mirror_scenario.py
build/vps-qualification/native-relative-pinned-host-20261202 --recovered-close
"AQ Mirror Qualification|AQ QUAL FOLLOWER A|175"` on one line.
[Baseline](../build/vps-qualification/native-relative-pinned-host-20261202/baseline.json) ·
[Allocated](../build/vps-qualification/native-relative-pinned-host-20261202/allocated.json) ·
[Detached](../build/vps-qualification/native-relative-pinned-host-20261202/detached.json)

The saved-workspace check now reads the paper plugin's **default order
account** straight from the selected strategy's broker settings. It also
checks the effective signal inputs, pinned instance, dated symbol and saved
Auto Trading switches. Use the same scenario command with
`--workspace build/vps-qualification/native-relative-price-fix-host-20261202/pinned-relative-20261202-1122/AQMirrorQualification.wsp`.
The installed plugin's dropdown independently showed B. After explicit
resume, journal sequence 1108 confirmed B → A on MNQZ6 with no pending
commands. [Ready capture](../build/vps-qualification/native-relative-pinned-host-20261202/ready.json)

### December 2, 16:55 UTC — strategy identity on workspace reopen

The restarted SDK observers reported zero physical positions and zero working
orders on all three paper accounts. A's new history included manual cleanup
fill 175. The original Relative Strength route remained isolated with its
one-contract discrepancy. Refreshing that chart's settings created a different
instance (`14f37e73d88b41e9b06d14d94909a1a3`) with zero trades and no
admitted primary. This is a failed workspace-persistence check. Assigning
the fill to that empty route would leave the original discrepancy unresolved.
[Connected baseline](../build/vps-qualification/native-relative-price-fix-host-20261202/baseline.json) ·
[Journal after refresh](../build/vps-qualification/router-captures/54a8d52093ba449aa34d31db0521272d/audit.json)

The next frozen build adds an explicit `MultiAccountInstanceId` signal input
to all five signals, displays the retained ID in Mirroring settings and rejects
conflicts with the chart's existing identity or another registered owner.
It passed 136 routing checks, 453 reducer checks, 101 paper guard checks and
122 standalone Windows SDK checks. An isolated workspace copy specifies the
verified original Relative Strength ID and the 11:22/11:26 Central test times.
All six charts in the copy have Auto Trading off on disk.
[Package](../build/vps-qualification/verified-pinned-instance-20261202/results.json) ·
[Workspace and original hashes](../build/vps-qualification/native-relative-price-fix-host-20261202/pinned-relative-20261202-1122/manifest.json)

### December 2, 16:43 UTC — installed paper rebuild and independent order check

The qualification Function now references `AQMirrorQualificationRuntime_d208bf39a88a`.
The monitor, controlled source and five separately named paper strategies were
individually submitted for compilation in the installed Study Editor. The newest
compiled study assembly references that version. All five saved signal sources
match the reviewed manifest. The runtime has module ID
`f948dd13-98ac-45dd-b4c8-e8f0f1636ca3`. The original trading process retained
its start time. The dedicated workspace reopened with Relative Strength Auto
Trading off. Its first journal snapshot still reflects the disconnected route.
The SDK snapshot reader found the earlier capture files. A new connected baseline
and a fresh mapped execution are required for installed execution qualification.
[Installed references](../build/vps-qualification/verified-fractional-managed-orders-20261202/installed-reference-evidence.json) ·
[Five installed sources](../build/vps-qualification/verified-fractional-managed-orders-20261202/installed-source-verification.json)

`scripts/verify_multicharts_mirror_scenario.py` now checks a one-contract
market entry, a resting stop/limit OCO and a scheduled market exit from
checksummed SDK captures and retained logical order IDs. Run it on
`build/vps-qualification/native-relative-host-20261202` with
`--native-bracket entered` to reproduce the mapped entry. With
`--native-bracket working`, the same evidence rejects the missing follower
stop and limit, including under optimized Python. The two saved shared-follower
overlap cases continue to pass.

### December 2, 16:22 UTC — actual Relative Strength paper trade

The native paper strategy entered short one MNQZ6 on B at 27,427.50. Its
mapped follower A filled at 27,426.25. On the next bar B submitted an OCO
buy stop at 27,870.25 and buy limit at 26,689.50. A had no working exit.
The study recorded an off-tick authored-price exception at 16:16:00 UTC.
At 16:19 B flattened at 27,402.75 and cancelled both siblings. A remained
short one. The separately issued paper cleanup buy (175) filled at
27,405.75. All three dedicated accounts then reported zero net and zero
working orders. The old runtime rejected allocation of that external fill
through the selected source's SDK lookup. Its trade ledger still requires
recovery. This is a failed native qualification case.
[Entry](../build/vps-qualification/native-relative-host-20261202/entered.json) ·
[Working exits](../build/vps-qualification/native-relative-host-20261202/working.json) ·
[Capture fault](../build/vps-qualification/native-relative-host-20261202/faults-working.json) ·
[Primary exit](../build/vps-qualification/native-relative-host-20261202/incident.json) ·
[Cleanup](../build/vps-qualification/native-relative-host-20261202/after-incident.json)

The candidate uses the installed chart SDK's `Round2Fraction` for an off-grid
managed price before comparing it with the accepted, tagged physical order.
The primary Send still receives the original price. A host-double regression
checks the two raw and normalized prices of a stop-limit and requires separate
physical acceptance. The package passed 452 reducer checks, 131 routing checks,
101 paper scope checks, and 122 Windows SDK adapter checks. Its dedicated
runtime DLL is staged for installed-host retesting.
[Verified package](../build/vps-qualification/verified-fractional-managed-orders-20261202/results.json) ·
[VPS staging hashes](../build/vps-qualification/verified-fractional-managed-orders-20261202/staged-paper-runtime.json)

The same native run exposed a configuration difference before its decision.
Chart Trader showed B while the first strategy registration recorded LEADER.
Changing the strategy's paper broker gear → Default Order Settings → Account
and resuming that flat route produced B → A at journal sequence 1039. Rerun
the capture check with `python3 scripts/verify_multicharts_mirror_scenario.py
build/vps-qualification/native-relative-host-20261202 --registration ready
--instance 99b3d363915d4ce19cff88737023110a --primary "AQ QUAL FOLLOWER B"
--follower "AQ QUAL FOLLOWER A" --contract MNQZ6`. Substituting
`--registration registered` reproduces the wrong-primary rejection.

The full ten-second mixed burst remains outside measured capacity. The local
synthetic run began with 1,000 acknowledged mappings and a drained journal.
After 364 completed source events it reached the 4,096-record queue bound
before the first scheduled fill. All 100 routes sharing the failed journal
were marked paused immediately. The test reported 1,353 follower amendments
and 649 pending commands. This does not qualify the requested burst rate.
[Burst output](../build/vps-qualification/verified-full-journal-batch-20261202/mixed-burst.stdout)

The installed Windows CLR repeated the mixed burst using the frozen
price-fix package and a standalone synthetic broker. It completed 894
source events and 1,369 follower amendments before hitting the same queue
bound, with 781 commands pending, ten follower fill receipts and all 100
routes isolated. Source callback p99 was 6.686 ms over this incomplete
run. The original MultiCharts process retained its start time.
[Windows burst](../build/vps-qualification/verified-fractional-managed-orders-20261202/mixed-burst-5a5a21e55a9d4cc485d030dba516015d.json)

### December 2, 15:58 UTC checkpoint

The candidate routes a mapped primary order directly to its strategy. A
renamed manual cancellation still reaches the original owner. New or native
orders remain visible to subscribers on the matching primary so a fill and its
new child can be correlated within one SDK batch. Mapped follower fills update
the combined account/dated-contract position. Each strategy keeps its individual
signed ledger. Startup, a fresh broker baseline and a periodic one-minute audit
independently sum the retained ledgers. A mismatch isolates the affected routes.

On the VPS, 1,000 standalone SDK fixture samples of ten unchanged working
orders across ten strategies measured **0.7605 ms → 0.0605 ms p99** for
source delivery. Reading a ten-ledger account total measured **0.0012 ms →
0.0001 ms p99**. These are isolated path timings. The 5% primary-chart
latency gate still needs a matched chart run. Reproduce with
`SdkChecks.exe --profile-observations` from the fixture package on Windows
with the installed SDK assemblies alongside the executable.
[Measurement](../build/vps-qualification/observation-profile-20261202/windows-observation-profile.txt)

An explicit follower-close allocation now checks archived physical ownership
on the journal worker, then rechecks the exact broker ID, fingerprint and
observer lease before applying the fill. The Windows SDK fixture rejects a
close already allocated to a retired strategy and accepts a separate close
on that same follower. The scoped delivery and recovery fixtures passed 122
checks. Settled-trade retirement now invalidates an outstanding disk snapshot
when that ledger changes and removes just its mapped physical IDs. Shared
leader IDs remain available to the other participating followers.
[Windows checks](../build/vps-qualification/account-exposure-sdk-20261202/windows-sdk-checks.txt)

A trial journal string table completed 20,000 synthetic amendments with no
unsettled tickets, 78.634 ms dispatch p99, 3.914 ms reducer p99 and 20.126%
of one core. It did not resolve the CPU or reducer budgets. The candidate
retains the existing version-9 journal encoding.
[Trial measurement](../build/vps-qualification/journal-text-table-20261202/dispatch-8a7ebe9f9baa4d61b2f89e80a568862b.json)

The last Twin paper capture before rotating its primary shows zero working
orders, zero open commands and all three dedicated accounts flat. The new
Relative Strength chart has one-minute MNQZ6 and ESZ6, both with 15 days of
history. Its dedicated test configuration uses one contract, a 10:15 Central
decision, a zero Z threshold and a 10:19 flatten. The baseline alone proves
no new executions.
[Twin before rotation](../build/vps-qualification/native-twin-host-20261202/before-rotation.json) ·
[Relative Strength baseline](../build/vps-qualification/native-relative-host-20261202/baseline.json)

### December 2, 15:12 UTC checkpoint

The installed VWAP and Twin paper copies registered distinct strategy IDs on
MNQZ6. Both select AQ QUAL FOLLOWER A. VWAP uses AQ QUAL LEADER and Twin uses
AQ QUAL FOLLOWER B as its primary. The sequence-1033 capture records zero open
commands, zero working orders and flat positions on all three paper accounts.
Neither new route had an execution in this capture.
[Paper SDK and router evidence](../build/vps-qualification/native-twin-host-20261202/armed.json)

A send-time regression reproduced a four-contract stop retaining its old size
after a sibling target filled during the SDK capability check. The candidate now
rechecks the selected trade's remaining size before placement or modification.
A two-contract sibling fill leaves a two-contract stop. A full fill suppresses
the unsent stop and requests cancellation of any still-working independent exit.
Quantity is computed from this strategy's ledger even when accounts overlap.
The focused suite passed 440 reducer checks and 117 installed-CLR adapter
fixtures. The installed paper charts still use the earlier shared DLL.
[Source and compilation results](../build/vps-qualification/verified-trade-exit-recheck-20261202/results.json)

The same candidate requests a 15 ms follow-up while a newly prepared command
awaits dispatch. Ordinary timers use 50 ms. The Windows standalone dispatcher
completed all 10,000 physical amendments with 1,000 fixture-mapped orders and
no unsettled tickets. Event-to-dispatch p99 was **86.223 ms**, reducer p99 was
**5.815 ms**, and CPU was **20.825% of one core**. The first measurement met
the 100 ms target in this run. The latter two exceeded 2 ms and 10%.
Broker calls have zero simulated blocking in this measurement. The result
does not establish native latency, memory, burst or eight-hour soak acceptance.
[Windows measurement](../build/vps-qualification/verified-trade-exit-recheck-20261202/dispatch-3d4eec5ba1cc465cb2e4b1022ec83aa9.json)

At 15:21 UTC the Windows standalone smoke test finished 120 settled follower
ledgers in 60.044 seconds. An eight-hour measurement then started on the same
frozen executable, SHA-256
`865c4b83343cdd70e536e049ab93b6edd427aea0fffca9139fb8798cf81478a8`.
The harness maintains 990 long-lived physical mappings across 100 routes,
admits one additional leader entry for ten followers, fills and exits it, and
checks that all ten ledgers retire before the next cycle. Peak authored entry
admission now reserves bounded capacity for a strategy to issue its exit.
Each minute produces process private bytes, managed bytes, CPU, durable
sequence and active order count. Reproduce on Windows from the checkout with
`scripts/measure_multicharts_settlement_soak.ps1 -Package <verified-package>
-OutputDirectory <new-directory>`. This exercises explicit retirement on the
standalone reducer. Automatic native host retirement and chart latency require
their own checks. The final result requires the complete eight-hour sample.
[Frozen executable and run manifest](../build/vps-qualification/settlement-soak-source-20261202/soak-8b022b86529748d187b7a4cedb525180/manifest.json)

`MultiAccountMirrorPreview=true` currently observes authored orders and SDK
outcomes with production transmission disabled. The default `false` still uses
the legacy router. Do not install the unfinished router over active trading studies.

December 2 continuation: the coordinator now contains a private host-thread SDK
context, order/position coverage checks, SDK binding restoration and a timer-only
dispatch connection. Production transmission remains disabled by a compile-time
qualification gate. The separately named qualification Function additionally
requires an explicit `QualificationTransmit` input and rejects accounts outside
the dedicated Paper Trader profile. Controlled-source stop/limit/stop-limit lifecycles, a market round trip and a native pair-to-single replacement now have bounded paper evidence. The complete native-exit, all-five-signal, overlap, recovery and resource matrix remains pending. Original trading-study source files have not been edited on the VPS, and their
running chart instances have not been replaced or restarted by this workflow.
The installed editor emits composite C# assemblies.

An earlier complete source/SDK verification package is
`build/vps-qualification/verified-route-audit-20261202/`:
419 core checks, 125 routing checks, 101 paper harness guards and the
focused five-signal checks pass. Normal/isolated Functions, all five
normal/renamed signals, qualification sources and the read-only inspector compile
against the exported installed DLLs. Compact tags are deterministic 31-character
ASCII values over the complete logical key; logical names remain in the journal.
The 110 SDK adapter fixtures pass on Windows in this frozen package
(`windows-sdk-checks.txt`), including the terminal-inbox regression;
these instantiate fixture profiles/orders, not native trading objects.
A route detachment cannot advance an episode that is still active on another
retained route. These checks do not establish coupled execution qualification.

## December 2 monitor, restart and route-audit results

On the installed paper profile, episode 15 produced one leader stop (168) and
one follower A stop (169), one MNQZ6 each at 30,000. With both source studies
disabled, the monitor observed the externally requested cancellation of 169.
The route remained isolated and connected. The journal advanced from 1017 to
1018, with zero outstanding commands, zero net on each test account and no
working orders at the end. Run `python3 scripts/verify_multicharts_mirror_monitor.py
build/vps-qualification/monitor-shared-runtime-live-20261202-1330` to verify
the saved captures. Live fills during a handoff still need a separate case.

The Windows standalone reducer now retains settled physical identities on disk
before removing hot order state. It rechecks the settled snapshot before
removal. The regression injects a late follower fill during the write and a late
leader fill after a full restart. Both land on the original ledger, including a
duplicate notification of the second fill. The original archive failed on the
installed CLR's path-length limit. The shortened paths passed on that same CLR.
Automatic retirement in the chart host awaits full broker-baseline integration.

The order journal now batches durable writes while retaining each accepted state
transition in order. Manual compaction preserves its sequence high-water mark.
The local settings dialog exports the selected route's retained journal as JSON
Lines. Its regression interleaves another strategy on the same account, command
issuance and completion, withdrawals and resubmissions. Ordinary settings reads
capture trade summaries and order status without copying every ticket through a
JSON serializer on a chart callback.

Two Windows standalone runs at 100 changes/s with 1,000 fixture-mapped orders
drained all updates. The shortened-path build measured callback p99 1.551 ms,
durability p99 49.768 ms and 4.042% of one core. The subsequent route-audit
build measured 2.370 ms, 50.890 ms and 4.349%, respectively. The latter exceeds
the 2 ms callback target. Inputs and measurements are in
`verified-retirement-windows-path/` and `verified-route-audit-20261202/`.
These runs exclude native dispatch and use a ten-second measurement window.
The primary-chart latency comparison and eight-hour soak are outstanding.

The dedicated qualification Function, controlled source and monitor subsequently
loaded the staged route-audit build. Source A's Report identifies
`AQMirrorQualificationRuntime_d8d8dddf98e9.dll`. Its binary SHA-256 is
`27e6bf764725234a565661748f0aa7444a5a180ae235afbba1b607317f525ee4`.
The installed version-9 inspector reproduced all previous fields of the
version-8 sequence-1018 capture. Its new entry-correction allocation defaulted
to zero for each historical ticket.

With Auto Trading off, the operator journey **Follower Accounts → Mirroring
settings → Refresh → Export route audit** produced the 2,936,948-byte
`route-audit-host-20261202/route.jsonl`. Independent replay reconstructed all
38 tickets and 15 trades of the selected route through sequence 1027 from 449
retained records, with zero pending commands. The independent SDK captures
also agree on the price, zero fills and cancellations of leader stop 168 and
follower stop 169. Reproduce from the checkout root with:

```sh
python3 scripts/verify_multicharts_route_audit.py \
  build/vps-qualification/route-audit-host-20261202/route.jsonl \
  build/vps-qualification/router-captures/2155738ef9804b36a7dc1bc46ab6c07c \
  '0ab5a2261a844e4da22e5966c4b9d936@AQ Mirror Qualification|AQ QUAL FOLLOWER A'
```

The subsequent local candidate indexes routes by strategy and rejects account
cycles on the same dated contract before registering any member of a proposed
selection. The regressions exercise self, reciprocal and longer cycles, shared
followers, a different expiry, deselection and reactivation after restart. The
Windows standalone suite passes 426 checks. Its ten-second mapped-load run
measured reducer p99 2.232 ms and still exceeds the target. This candidate also
keeps a reopened leader exposure in active reconciliation after a late fill.
These changes were made after the installed route-audit build.

## Native strategy copies and operator-close recovery

All five separately named paper signals were saved in the installed MultiCharts
Study Editor and compiled individually against its current shared-runtime
reference. The post-compile Errors panes were empty. Each saved source matched
the reviewed copy after normalizing the editor's BOM, CRLF and final newline.
The local composite compile also checks that the five ordinary and five isolated
signals can coexist. That check caught duplicate helper definitions in the VWAP
calendar and Twin namespaces. The paper copies now have their own helper
namespaces. The source hashes, exact SDK reference and per-study captures are in
`build/vps-qualification/native-signal-install-20261202/`. This establishes
installation and compilation. Per-strategy chart executions are a separate step.

In a subsequent source candidate the elected SDK observer handles explicit
operator requests to allocate a filled manual follower close. The request still
belongs to the selected strategy and trade. The SDK lookup runs on the elected
timer after order dispatch, outside the reducer lock. The reducer rechecks the
request identity, observer lease, broker baseline and ledger before allocating
the fill. The Windows regression gives the selected strategy no SDK context
and elects a separate monitor. It checks that the selected ledger falls from
one to zero, the shared-account strategy receives no allocation, copying
remains paused and a stale lookup cannot consume a newer request. The
`verified-recovery-monitor-fixture-20261202/windows-sdk-checks.txt` fixture
run passes 116 checks. The installed paper runtime still uses the earlier
route-audit build.

The subsequent journal-buffer candidate passed the 426 reducer checks. At
1,000 mappings and 100 revisions/s its ten-second Windows fixture measured
2.294 ms callback p99, 49.604 ms durability p99 and 7.450% of one core. All
updates drained. The result still exceeds the 2 ms callback target.

The first unarmed `0114` isolated startup created no orders and isolated both
followers after an SDK read returned `Value does not fall within the expected
range`. The verified state capture is `router-captures/322c7fc0dfa848a8865a0b6a6c373233/`.
The isolated fault stack subsequently identified `ITC_DateIntervalFilter.set_to`
as the failing call: this installed SDK rejected the requested year-2100 end
date. The later package uses a finite future interval, preserves broad history,
and keeps copying disconnected while scope remains incomplete. Avoiding scalar
reads of All filters is retained as a separate diagnostic precaution. The
complete-scope host result is recorded below. The read-only journal inspector shares the production
replay/checksum validator and exports state without opening a writer or SDK.

Direct SDK paper evidence is recorded under `sdk-driver-captures/` with unique
capture IDs and verified complete-line journals. On follower A, orders 41–49
establish accepted stop and limit price/quantity changes, stop-limit price/quantity
changes with retained GTD expiry, CancelOthers OCO and ReduceSize closing OCO.
Changing DAY to GTC is unsupported by this profile's modification flags and was
rejected before the SDK modify call. Market buy 46 filled two contracts without
SL/TP; target 48 subsequently sold one contract and stop 47 automatically reduced
from two to one. This is a **partial-position exit**, not evidence of a partial
fill of a two-contract physical order. Stop 47 was withdrawn and market sell 49
closed the remaining contract. The final verified capture is
`sdk-driver-captures/SdkA-3d62c11216654d5cb776793e5901e26d/` (net zero).
These were explicitly commanded SDK harness orders, not router-generated copies.
Follower B and the paper leader remain flat at this checkpoint.

## Shared runtime required after partial recompilation (December 2)

The installed monitor case failed. Both source studies were disabled and a
manual cancellation of the sole remaining paper follower stop 167 succeeded,
while the router journal remained at sequence 999 with that stop still marked
working. All three dedicated paper accounts were flat with no resting orders
after cleanup. This is retained as failure evidence, not a monitor qualification.

Metadata inventory shows the running source module `fd954245f51848bb98c135dcedfed4dc`
contains its own coordinator and no monitor type. Later modules contain separate
coordinator and monitor types. The first monitor also lacked its initial timer;
adding the same StartCalc timer used by the controlled source did not repair the
split coordinator. MultiCharts documents that F7 replaces modified studies while
unmodified study objects continue using their previous assembly, splitting static
state. Its global recompilation workaround recreates all studies, including
unrelated automated signals. [Programming guide, page 87](https://download.multicharts.com/downloads/MultiCharts.NET-ProgrammingGuide-v1.1.pdf#page=87)

The packaging change moves the shared router implementation into one referenced
runtime DLL and emits a thin study Function wrapper. The prototype compiles the
runtime, wrapper, five signal adapters, controlled source and monitor against the
installed SDK. A local fixture separately compiles two study assemblies and a
replacement for only one study. Both publish through the real entry points to
one coordinator/journal, retain their individual source identities, and changing
one source quantity preserves its peer. This is host-double evidence; installed
reference/loading and observation handoff are still being checked.

The subsequent installed shared-runtime baseline check succeeded. The monitor,
with both source study statuses still off, advanced the journal from 999 to
1003 and reconciled follower stop 167 as cancelled at 13:16:36 UTC. Restoring
source callbacks with Auto Trading off retained both saved source identities.
Their Reports identify the same external runtime MVID
`19401efaafde4764963b7c649337caeb`, source SHA
`d8fabd62cd12c39ab8ef92ab602eb4a28130a4eea0d43ad0c9b2b3de1b5e3001`
and uploaded binary SHA
`728a8285a2bee7726c3249ebe39ca92045c5ff5cd2a88d4e72067c4673aa1ea1`.
Evidence is `monitor-callback-handoff-20261202-1210/shared-runtime-baseline-reconciliation.json`.
This is startup baseline reconciliation after migration. Continuous live
callback handoff, late source fills and all production strategy cases remain
separate qualification requirements. The installed prototype does not yet
contain the later local recovery changes described below.

Use `scripts/build_multicharts_router.py --shared-runtime` to generate the runtime
source and forwarding Function. The new
`scripts/check_multicharts_shared_runtime.py --output UNIQUE_DIRECTORY` exercises
the multi-assembly fixture and labels its DLL with a Fixture prefix. Native SDK
prototype outputs are in `shared-runtime-prototype-20261202-1236/`; local fixture
outputs are in `shared-runtime-cross-assembly-20261202-1240/` under
`build/vps-qualification/`. Install the exact versioned runtime DLL reference
through the PowerLanguage editor as required by MultiCharts.
[Assembly references](https://www.multicharts.com/trading-software/index.php?title=Integration_with_Microsoft_Visual_Studio)

## Connected isolation and missed-entry choice (local, December 2)

A new reducer regression reproduced a gap when a follower was paused while its
connection remained healthy. A leader entry fill could previously leave that
trade eligible for automatic entry after a generic route resume. The engine now
marks the unbound missed entry as requiring its own explicit trade choice. An
unsent queued placement is retired at dispatch eligibility when that choice is
pending; an already taken/uncertain command retains its explicit recovery path.
Healthy followers continue and skipping the affected trade preserves their
allocations. The focused core suite passes 364 checks, including pauses before
and after the authored frame and a durable queued entry that has not entered a
broker call. These changes remain local during the frozen monitor paper case.
Recovery of partially filled entries with still-working remainders needs its
separate lifecycle review and qualification.

The later local implementation covers that remainder. An explicit join of an
unfilled working entry copies its resting terms. A partially filled source is
joined only for its confirmed missing quantity under the selected correction
limits, then its remaining stop/limit quantity is restored. Confirmed entry
correction fills are separately allocated against the original entry ticket.
The same allocation prevents an automatic correction from replaying a fully
executed original entry. Both failures were reproduced before the fixes.
Regressions cover an existing follower partial fill, cancellation before
correction, remainder replacement, later price amendment and the final exact
exposure. Binary journal version 9 persists the allocation and retains readers
for versions 1 through 8. These changes are in the 376-check frozen package,
not yet in the running paper prototype.

A retained-source observer now reconciles only previously fingerprinted source
physical orders after their original study is inactive or absent. It uses the
saved account and dated contract, excludes unrelated manual closes, and marks
manual edits of mapped orders for reconciliation. It creates no new attribution
or broker command. Six installed-CLR adapter fixtures cover warm and cold cases;
actual host late-fill qualification remains pending.

The controlled release-compiler comparison in
`compiler-optimization-20261202-1326/` uses identical frozen sources, 1,000
acknowledged synthetic mappings and 100 updates/second for ten seconds. Callback
p99 was 2.792 ms unoptimized and 2.327 ms optimized; CPU was 5.293% and 5.137% of
one core, respectively. Both drained every update. The package compiler now
explicitly emits optimized C# 5 release assemblies. The 2 ms callback requirement
still fails in this short fixture and the full native dispatch/primary-impact
measurement and eight-hour soak remain outstanding.

## Local capture replay and monitor feasibility (December 2)

`prepare_multicharts_mirror_replay.py` verifies the saved SDK captures and scenario,
then extracts new accepted market-order terms, physical identities, actual fills
and per-strategy/account net expectations. The focused C# reducer executable
accepts `--replay-capture FILE`. The captured episode-12 round trip passes six
checks across two orders and opposing overlap passes twelve across four orders.
A deliberately incorrect account-net expectation rejects. These replays cover
settled accepted market transitions from the reconciled baseline, not the full
native SDK notification stream or restart qualification. They require no VPS
or broker objects and can expose reducer regressions before another paper run.

Reproduce with the `MirroringCheck/Check.dll` in frozen package
`verified-status-replay-20261202-1136` and the .NET runtime. Supply
`episode-after-deselection-20261202-1122/replay-v2.json` or
`overlap-opposing-20261202-1128/replay.json` under `build/vps-qualification/`.
Results and the labeled synthetic rejection input remain beside each capture.

Local status refresh now derives every registration's selected-route status
from current engine state once per second, even if its SDK order batch is empty.
All registrations share the elected consumer's SDK scope diagnostic. This
addresses stale "Awaiting complete broker coverage" and old exposure messages,
while keeping repeated full status scans out of the 50 ms path. A new callback
regression covers the empty-event case. Installed-host verification is pending.

A dedicated `AQOrderMirrorMonitor` study is being tested locally. It keeps Auto
Trading off, publishes no strategy frames and uses the existing elected
host-supported SDK pump and durable follower context. The lifecycle regression
removes the final source registration, then observes retained state from the
monitor without reading a primary identity or placing an order. Enabling Auto
Trading on that study rejects before SDK work. Only one monitor is admitted per
process; it does not consume one of the ten strategy-source slots. Closing that
monitor after all source callbacks are gone still removes the last observation
callback. The monitor chart must remain loaded. Exact-SDK and installed-host
feasibility verification are in progress; no monitor has been installed yet.

## Opposing strategies passed (December 2, 11:32 UTC)

The installed episode-fix candidate ran the prespecified opposing case through
a guarded command sequence. Each command was sent once. Subsequent commands
waited for independently captured broker exposure and selected-route health.
The shared follower moved through 0, +1, 0, -1 and 0 contracts. At the middle
zero, Source A retained its +1 strategy ledger and Source B retained its -1
ledger. Source A's independent close left the shared follower short one;
Source B's close returned every dedicated paper account to flat. Exactly eight
new one-contract market orders filled, with no resting orders or financial
cleanup. Source A used episode 13 and Source B used episode 2.

Run `python3 scripts/verify_multicharts_mirror_scenario.py build/vps-qualification/overlap-opposing-20261202-1128`
to check the saved evidence. Outputs and immutable intermediate observations
are in that directory. This case covers opposing market trades, with optional
SL/TP absent and correction disabled; simultaneous native OCO still needs its
own case.

## Episode fix passed on the installed host (December 2, 11:24 UTC)

The frozen `verified-episode-final-20261202-1113` package passes 350 core,
120 routing and 101 qualification guard checks, all five signal compiles against
the exported installed SDK, and 104 Windows adapter fixture checks. Its installed
Function/source normalized hashes match the frozen package. The original Live
process identity was independently checked and preserved.

Loaded module `87ec28b0f0ef4ca18bedc789bcb40b51` opened Source A trade **12**,
following completed trade 11 while the deselected historical B route remained at
10. Physical primary/follower exposures were 1/1 and then 0/0. Both logical
ledgers closed trade 12 and all three dedicated paper accounts finished flat.
No manual cleanup or automatic correction was used. Saved independent evidence
is `build/vps-qualification/episode-after-deselection-20261202-1122/evidence.json`;
run the scenario verifier against that directory. This qualifies the candidate
before the later local frame-processing optimization.

A ten-second synthetic Windows run of that candidate, with 1,000 acknowledged
fixture mappings and 100 updates/s, measured callback p99 **2.843 ms**, durability
p99 **50.812 ms**, CPU **5.901% of one core**, zero undrained updates. It fails the
2 ms callback target. Timing instrumentation in a copied fixture measured commit
p99 2.234 ms versus observation p99 0.163 ms in a separate run. The next local
candidate reuses the frame's membership set across destinations and performs a
global authored-ticket capacity scan only when admitting new tickets. Its 353
core checks include full-capacity updates, atomic over-capacity rejection and
preservation of episode IDs after the existing settled-history archival API.
Runtime archival still requires the outstanding physical-history retention work.
The copied-fixture ten-second repeat measured callback p99 2.622 ms,
commit p99 2.380 ms, observation p99 0.999 ms, CPU 6.227% of one core and
zero undrained updates. These short runs show substantial timing variation and
establish no performance gain. The 2 ms target remains unmet. Evidence is in
`build/vps-qualification/profile-frame-reuse-20261202-1126/`; the optimization
has not been installed.

## Same-side overlapping strategies passed (December 2, 11:13 UTC)

Two independently configured controlled strategy sources used the same follower
account, with optional SL/TP absent and correction disabled. Independent SDK
captures and the router journal confirm primary-A / primary-B / shared-follower
positions of `(1,0,1)`, `(1,1,2)`, `(0,1,1)` and `(0,0,0)`. Each source exit closed
only its own follower ledger. Selected routes remained connected and unpaused.
No unexpected resting orders, recovery choices or additional orders appeared.
All three dedicated paper accounts finished flat. The original installed module
`067c1289eed14bb4956fa29005aa02af` ran the case, before loading the episode fix.

Evidence is `build/vps-qualification/overlap-same-side-20261202/evidence.json`.
Reproduce the saved verification from the repository root with
`python3 scripts/verify_multicharts_mirror_scenario.py build/vps-qualification/overlap-same-side-20261202`.
The verifier checks original SDK capture sequence and per-record SHA256, captured
file hashes, exact Paper Trader profile/accounts/contract, every stage's physical
net and logical exposure, route health, absence of resting orders, and the exact
2 / 2 / 4 new one-contract filled market orders. Intermediate unsettled captures
remain under `observations/`. No financial command was retried and no manual
cleanup was used. Opposing trades and independent simultaneous native OCO remain
separate pending cases.

## Resumed qualification and episode ownership (December 2, 11:09 UTC)

The resumed run first read the retained paper state before issuing commands.
The original Source A episode 11 still held one contract on its primary and
shared follower, with no resting orders or pending commands. Source B was flat.
No cleanup, journal reset or automatic correction was used to establish this
baseline.

A local regression reproduced the suspected episode defect before the fix:
`EpisodeTerminal` included disabled destinations with no participation in the
current episode. Source completion could therefore remain false indefinitely.
The core now calculates the next episode in one place, retaining the maximum
historical episode across destinations while testing completion only for actual
participants. The host uses this same calculation at decision boundaries and
registration. Adding a follower after a completed trade cannot reopen that trade.
Physical mappings and disabled-route history remain available for late fills.
The focused suite passes 350 core checks, including journal replay and distinct
next-entry identity. Installed-host verification of the changed build is pending.

The existing installed candidate is being used to finish the already-open
same-side overlap case before any reload. Saved intermediate observations are
retained separately from settled stages. `scripts/verify_multicharts_mirror_scenario.py`
checks the prespecified account nets, per-strategy ledgers, selected-route health,
absence of resting orders and exact final physical-order counts. Run it against
`build/vps-qualification/overlap-same-side-20261202` after all stages settle.
This case qualifies the existing installed candidate; the local episode fix
requires a separate frozen build and repeat-trade check.

## Coupled lifecycle progress (December 2, 05:52–06:03 UTC)

The installed `570739558457451dab8a51ee9dc8b394` candidate now passes the
controlled-source Paper Trader creation, same-ID amendment and authored
withdrawal for stop (leader 65, followers A/67 and B/66), limit (74, A/76,
B/75), and stop-limit (77, A/79, B/78). Quantities changed from one to two;
stop/limit terms and GTC matched on both followers. Every final order is
cancelled with zero fills. No direct SDK-driver cleanup was used for these
three lifecycles. Final router captures are respectively
`7760c4a0cb184f7a96d670b05e58ee68`, `c83ec576cf49400a8145d26fd1552b16`
and `5afcbc1a225c46fdbff254229a687bbd` under `router-captures/`.

A market entry without protection (leader 68, A/70, B/69) and its strategy-authored
market exit (71, A/73, B/72) also filled exactly one contract each. Each account
progressed from flat to long one to flat; there were no SL/TP or extra physical
orders during this trade. Final capture `6f9a7dde697547359bd51c88a4e934c8`
records terminal, non-external trade 4, healthy routes and zero pending commands.
`coupled-lifecycles-20261202-0603/verified.json` contains 64 explicit validations
with SHA256-pinned independent SDK and router inputs; `verify.py` reproduces them
from the checkout root. The raw source callback prefix is retained under
`source-callback-captures/baf0a363c1794c7799fa61924cd77bf3/`.

This is bounded controlled-source execution evidence, not all-five-signal,
native-exit, overlap, recovery or resource qualification. The market Flat command
queued at 05:55:28 was claimed at 05:57:00 rather than 05:56; the source trace
retains that delayed decision. Several follower order generation timestamps
lag the leader by roughly 0.6–1.1 seconds. These observations do not satisfy or
replace the primary-callback and dispatch-latency acceptance targets.

## Native optional-peer replacement defect (December 2, 06:04–06:08 UTC)

The controlled native bracket was actually accepted and copied: leader entry 80,
SL 81 and TP 82; follower A entry 84, SL 87 and TP 88; follower B entry 83,
SL 85 and TP 86. The USD100 per-contract orders matched leader prices
27,265.25 / 27,365.25 and had separate physical OCO IDs per account. An authored
change to USD80 amended all six exits in place to 27,275.25 / 27,355.25.
Router captures `99d0855b342449368503c439c6c3a508` and
`f6b01ab6159f4e05a3e0681dd0e9954b` preserve those two accepted states.

Optional target removal **failed**. At 06:06, MultiCharts cancelled both old
native OCO legs and created standalone replacement stop 89 at the retained
27,275.25 price. Cancelling each follower target also cancelled its old stop.
The router attempted logical native revision 1 for the new source physical ID,
conflicting with retained revision 2; its diagnostic is preserved by Report
`a20fee6b28334aefb4a360ed4e645d4d`. The retained stops were not recreated and both
routes isolated. `router-captures/631591c7c08e4f8cbab42d6a19d91799/`
and the independent SDK captures retain the failure. This is not a successful
native optional-withdrawal or native-fill qualification.

Cleanup was explicit: source Flat command `29856c0cc37c4617b36ca8f7d69ba627`
created market exit 91 and cancelled standalone stop 89. Account-scoped SDK
commands `2735ec44c8c4413b95cb83dd1168a56d` and
`c5636e6a978b4eb389daa89349f1dbee` closed followers with orders 90 and 92.
The independent final captures `SdkSource-0cb1e6efe2934a478d5cfbe6f948fae9`,
`SdkA-6207f9f72ae54f8ca2ff41fd578eafdb` and
`SdkB-80e863d8517b4bf6b264914b067a644b` each show net zero and all physical
orders terminal. Source callbacks are retained under
`source-callback-captures/2e71599ac8a54ce29b41795bddfae5f5/`.

The candidate in `verified-native-topology-20261202-0621/` fixes continuing
native logical revisions across physical replacements, checks an OCO topology
change against current authored native instructions, and retires/replaces the
retained follower leg only after its old physical order settles. Source physical
lookups retain the actual retired terms for late executions. A focused regression
first failed on the missing replacement; 314 core checks now pass, including
four source/follower cancellation orderings, unexplained-group rejection,
once-only late-fill allocation and journal recovery. All five signals compile
against the exported installed SDK; 80 SDK fixtures pass on Windows. Installation
and an actual repeat of optional-peer removal are still required.

The later `verified-native-recovery-20261202-0631/` candidate adds an explicit
**Attribute filled follower close** action in the existing settings dialog.
It verifies a current fully filled external follower order on the exact account
and dated contract, then records its physical mapping and execution value in the
selected retained trade. No financial command, leader-target change or automatic
resume results. Incorrect account/contract/side/quantity, missing identity/price,
reused IDs and absent explicit operator choice reject; duplicate allocation is
idempotent. The full focused build passes 327 core checks, 110 routing checks,
72 harness guards and all five SDK signal builds; 80 SDK fixtures pass on Windows.
The installed Function and dependent Source are verified after native compilation
(`routing-qualification/installed-source-verification.json`), and runtime Report
`aece88a83cf94a5c821d904163136a55` confirms complete private SDK coverage and the
shared module `15c25f7eb3884fcba6aea8ddf9d9982a` (`nnnpboiy_CS.dll`).
The original Live PID 8752 and creation time are unchanged.

The actual settings controls allocated cleanup orders A/90 and B/92 to retained
trade 5 at 06:29–06:30. Capture `cf7b1607f6de452fbafe3ca34ba776d0` records
both explicit physical mappings, verified execution values, net-zero ledgers and
zero commands; B remains isolated at that intermediate checkpoint. The preserved
`operator-allocation-host-evidence.json` validates those facts. Explicit detach
and resume on both routes then produced capture
`94828f3ada624f46829cabb61f59c433`: both routes connected/unpaused, trade 5
detached/terminal/flat and no commands. The journal was not reset and no new
financial order was generated by allocation. This is a bounded host recovery
qualification; broader uncertain-command, reconnect and missed-entry recovery
remains pending. A fresh native optional-peer rerun follows.

## Rerun: replacement passed; completed-bar handling still fails

On module `15c25f7eb3884fcba6aea8ddf9d9982a`, fresh trade 6 entered through
leader 93 and followers A/97, B/96. Its native OCO exits were 94/95 on the
leader, 101/100 on A and 98/99 on B. Target removal command
`d34ad4a8cdc04054bb1b2d1883969f47` cancelled the pairs and successfully
created standalone stop 102, A/104 and B/103 at 27,251. Capture
`0fb035f1cade4e158acf9704573cdc47` records matched standalone terms, the
cancelled optional targets, healthy routes and zero commands. This establishes
that bounded pair-to-single replacement step; it does not qualify its subsequent
maintenance or the complete native lifecycle.

Independent SDK order histories establish the sequence on each follower.
Follower A's standalone stop 104 was generated 97 ms after both original legs
were observed cancelled. Follower B's standalone stop 103 was generated 93 ms
after both cancellations. Each retained the 27,251 stop, stayed long one and
had its new stop acknowledged working without a new target. The retained journal
records corroborate cancellation completion before replacement preparation on
both routes. The older journal has two missing ordinals, 495 and 496, so this
receipt is scoped to the observed replacement sequence.
[Verified physical chronology](../build/vps-qualification/optional-native-peer-withdrawal-20261204/verified-optional-native-peer-withdrawal.json) · [Read-only verifier](../build/vps-qualification/optional-native-peer-withdrawal-20261204/verify.py)

The later native-fill attempt **failed**. The raw callback trace shows bar 404
closing at 06:34:00.290 UTC on a Timer callback (`Bars.Status=Close`, chart time
00:34, source lastBar=403). No Default/Close callback exists for that bar in the
captured trace. `ServiceMirror` returned true and the controlled source skipped
its ordinary completed-bar decision. Source stop 102 was cancelled at
06:34:01.391. The subsequent .5/.5 instruction was queued at 06:34:20 and
claimed at 06:35, so it did not cause that prior cancellation. New native target
106 then filled and stop 105 was cancelled; the router retained the follower
intent because trade 6 had already become external after the unexplained
cancellation. Capture `005c18ee0fb6492fb2ebbe162fa73f15` retains that state.

This is direct evidence of a missed strategy close decision, rather than proof
that a manual leader action should be copied. The callback adapter must preserve
the host's first actual completed-bar decision when its reason is Timer, while
still suppressing inspection/repeated timer decisions and avoiding SDK work on
that primary decision callback. All five adapters already have once-per-bar
closed-bar guards. This change and installed-host primary timing parity remain
unimplemented at this checkpoint; do not relax external-action exclusion to make
the failed native-fill case appear synchronized.

Cleanup cancelled A/104 and B/103 with scoped paper SDK commands
`613502800ab045569fc706dc13706e91` and `331070dea72740bdb5c24ac386efced5`.
After both cancellations were confirmed, explicit SDK closes
`8b07dfada1634f48b98b87dd19e31e91` and `e5e06a07ae914c559f08e6918c1ae769`
filled as A/107 and B/108. Source instruction
`eb7a51e09ac74230a6e3bc1d018b9d2a` cleared native SL/TP generation. The final
independent SDK captures `SdkSource-88079003af5e4339b679e7745e028fd6`,
`SdkA-e939d47544e84c2da91cc5cbb8d20399` and
`SdkB-c5515165aef64421b993340a612c1e37` verify all physical test orders terminal
and all dedicated accounts flat. The router's retained trade 6 still requires
explicit allocation of those cleanup fills before release; no ledger reset was
performed. `native-topology-rerun-20261202-0639/evidence.json` freezes the actual
replacement, failed native-fill and physical-cleanup evidence with source hashes.
The complete callback prefix is under
`source-callback-captures/361a60d89dbf493a8b02f2611f2fb7e0/`.

The `verified-completed-bar-20261202-0647/` candidate now preserves the first
actual realtime completed-bar callback even when its calculation reason is
Timer. It uses the ordinarily captured primary identity, performs no SDK drain
or settings lookup on that primary Timer/Close, and leaves repeated/inside timers
as reconciliation callbacks. Each signal retains its own once-per-bar guard;
StartCalc resets the shared callback boundary. The controlled Source now accepts
that primary Timer/Close rather than filtering it a second time. A new fixture
first reproduced the dropped decision, then passed identical-order renewal,
repeat/intrabar suppression and unsafe Timer identity guards. The complete
focused build passes 327 core checks, 117 routing checks, all five installed-SDK
signal builds and the 72 harness guards; 80 SDK fixtures pass on Windows.
Its installed refresh and bounded native TP rerun are recorded below; the
remaining full qualification matrix is still required.

The previous trade 6 cleanup fills A/107 and B/108 were explicitly allocated
through the installed settings controls. Intermediate capture
`0873205591404cfeb7877e3409ff03eb` records both retained ledgers at zero and no
commands, with A detached/resumed and B still awaiting explicit release. No
financial order or history reset resulted from those allocations.

## Completed-bar renewal and native TP passed; fast SL exposed stale attribution

The `0647` candidate was installed and verified in the isolated Function and
Source; runtime Report `84b136ab333b463683a7e6da7806be29` identifies their shared
module `ce53710121a944ca8494492a3355a55d` (`5poszfgx_CS.dll`). On trade 7,
leader entry 109 and its native exits 110/111 were copied to A 113/117/116 and
B 112/114/115. At 07:05 UTC, the first close callback for held-position bar 435
was Timer/Close. The source processed it once and all original exits remained
working with the same physical IDs. An authored .5/.5 amendment at 07:06
modified those same orders. All three native targets then filled, all sibling
stops cancelled and both routes remained healthy with terminal, non-external,
net-zero ledgers and no commands. No cleanup or correction was used.
`completed-bar-native-tp-20261202-0706/evidence.json` pins the independent SDK,
router, installed-source and callback evidence. This is a controlled-source TP
case, not all-five-signal or latency qualification.

Trade 8's fast short native stop also filled on the leader (118/119) and both
followers (A 122/124, B 121/123), without cleanup. All three physical accounts
and retained ledgers ended flat. However, both routes incorrectly isolated:
source target 120 first became working after the stop had flattened the leader,
then cancelled unfilled. Its earlier working snapshot remained deferred after
the cancellation and expired. Capture `89dd84f893674938a58c570da5cd8e42`
contains the exact attribution-deadline reason; the failed qualification is
preserved in `native-stop-stale-inbox-20261202-0710/evidence.json`.

The `0720` candidate retires that earlier unfilled native snapshot only when a
final zero-fill cancellation/rejection in the same combined attribution inbox
has the exact physical fingerprint, native source identity and label. Parent
identity is resolved first. Mapped lifecycles and every nonzero-fill observation
remain subject to ordinary reconciliation. The installed-SDK regression first
failed, then passed both separate-batch and same-batch cancellation, native-stop
flatness, reused-ID protection and unresolved-fill retention. The complete build
passes 327 core, 117 routing and 72 harness guards and all five signal SDK builds.
The 92 Windows fixture checks pass. Its isolated installed sources match the
frozen package, and runtime Report `48a45b2ae69640aa9b38633285e58e46` confirms
Source and router share module `7bf7cec683c547aea9e5676292c64c44`
(`1uet3ibo_CS.dll`), with complete private SDK coverage. After explicit resumes,
trade 9 repeated the same fast-SL ordering: leader 125 entered, native stop 126
filled, target 127 first became working afterward and then cancelled unfilled.
Followers A 129/131 and B 128/130 entered and closed through their copied native
stops. All accounts and ledgers ended flat with no cleanup/correction; capture
`74a517190db544c090b26076e4eb50aa` records healthy routes, terminal non-external
trade 9 and no commands 48.5 seconds after target cancellation. The executable
verifier and pinned independent inputs are in
`native-stop-inbox-rerun-20261202-0730/`. Production transmission stays disabled.

## Actual manual leader Close Position (December 2, 07:34–07:40 UTC)

Trade 10 entered through leader 132 and followers A/136, B/135. Its authored
USD500 native exits were leader 133/134, A/140/139 and B/137/138. All three
accounts were long one with the same stop/target prices and working pairs.
The actual dedicated chart's **Close** control and **Close Position Confirmation**
created leader-only manual market sell 141 at 07:36:28.886 UTC. The independent
SDK observer recorded its fill at 07:36:29.100 UTC with `IsManual=true`,
`Name=Close Position`, role Exit, exact dedicated profile/account/contract and
a fully filled quantity of one. Original leader exits 133/134 cancelled.
Both follower positions stayed long one and all four
original follower exits remained working with their original physical IDs and
terms. The router retained leader/follower attribution at +1/+1 and marked the
trade external/isolated after the unexplained source cancellation; no follower
close, cancellation, replacement or correction command was produced.

MultiCharts retained the strategy's virtual long position after the broker
account became flat, and recreated leader-native exits 142/143. Those new orders
were **not** adopted or copied. Subsequent source frames still report
`virtualNet=1`, `openLots=1`; a manual broker close does not establish a strategy
fill or an authored revision. The read-only verifier and pinned SDK/router/UI/
callback inputs are in `manual-leader-close-20261202-0736/`. This qualifies this
bounded GUI close/cancellation-cascade case; distinct source-instance ownership,
individual manual edits/cancels and the full overlapping-strategy matrix remain
pending.

Cleanup was explicit: authored Native 0/0 command
`b76ae22b233e48c0b6c463915eaf741b` withdrew the recreated leader exits without
sending a market order from its stale virtual position. Account-scoped SDK
CancelAll commands then cancelled each follower's retained exits before explicit
market sell closes A/144 and B/145. Independent captures in the verifier confirm
all physical test orders terminal and all three dedicated accounts flat. Those
cleanup actions are not router mirroring passes. The installed recovery controls
explicitly allocated those actual cleanup fills and detached both retained
trades. Capture `599063fd49e34267b6d25841ab2a304b` verifies the physical mappings,
execution values, follower net zero, retained excluded leader target +1 and no
commands; both routes remain isolated. The independent allocation verifier is
`manual-leader-close-20261202-0736/recovery-evidence.json`. No journal reset or
real-broker action was used. The test chart was stopped afterward. Its native
Auto Trading Warning still referenced stale virtual entry 132; **Do Not Close
Position** was explicitly selected, since another sell would incorrectly open
short exposure in the already-flat broker account.

An offline check with the December 4 journal reader confirmed that the before
capture is an exact prefix of the after capture. All 14 durable records from
769 through 782 are present. They contain zero follower commands, send receipts
or completions. Checksummed independent SDK observations preserve the original
stop at 27,003.25 and target at 27,503.25 on both followers, with one contract
long on each after the manual close. The archive also verifies the separately
allocated cleanup and both detached routes. Run `python3 verify.py` after
extracting the archive with .NET 9 on `PATH`.
[Portable review](../build/vps-qualification/manual-close-command-window-20261204/paper-manual-close-review.zip) · [Verified result](../build/vps-qualification/manual-close-command-window-20261204/verified-clean-extraction.json)

An installed-SDK fixture extends this check to two strategies that share both
primary and follower accounts. The manual market close belongs to neither
strategy. Each relabeled stop cancellation isolates only its owner, and a
duplicate callback plus empty decisions leave both follower positions and
working stops intact with zero follower commands. Windows passed all 297 SDK
assertions with the exact candidate's router sources. This is a transport
fixture; the paper capture above remains the installed single-strategy case.
[Windows regression receipt](../build/vps-qualification/shared-primary-manual-cascade-20261204/verified-windows-shared-manual-close.json) · [Shared-primary fixture](../tests/multicharts_order_mirroring/SdkProgram.cs)

The paper recovery also exposes an operational display defect: terminal detached
orders still contributed a false managed-order mismatch, and the composite
status included their deliberately excluded historical leader target. The local
`verified-detached-status-20261202-0755/` candidate fixes those measurements while
explicitly displaying **Detached orders retained** for still-working detached
physical orders. Active mismatches and disconnected-state guards remain visible.
A focused regression first failed, then passed all 331 core checks; the complete
five-signal/SDK build and 117 routing/72 harness checks also pass. Its 92 SDK
fixtures pass on Windows. The isolated Function and Source are now installed
and normalized-hash verified; Report `c440761e040b416fb98848627936c1f6`
confirms their shared module `6f86e16489644c5aa15581070ef196a4`
(`3tsl0zin_CS.dll`), complete private SDK coverage, the same persisted instance
`0ab5a2261a844e4da22e5966c4b9d936` and a recalculated virtual/open-lot position
of zero. Original Live PID/creation time is unchanged. Actual settings screenshots
`ui/ui-2d25b92cfd3f4a89935bbb6ba95f2312.png` (A) and
`ui/ui-968c89526069416a9184714d8d8051ba.png` (B) show **Orders: Synchronized**,
**Exposure: Equal** and **Follower isolated**, with retained detached trade 10
still visible. Capture `c6209fd0bf5c491cb56d88eee8cefd5e` confirms the persisted
allocations/detachments and zero commands after reload. These are read-only
host UX checks; no new financial command or automatic resume was used.

## Supported timer sample (December 2, 08:04 UTC)

`scripts/measure_multicharts_paper_timer.ps1` performs only bounded, atomic
**Report** requests against the exact dedicated source instance. It refuses to
overwrite any unclaimed command and reads the concurrent source log with shared
write access. All 32 requests were claimed and reported on Timer thread 32,
with virtual position zero, in 3.218 seconds. Source report intervals were
75.666–128.239 ms (median 95.777 ms); observed request-to-claim round trips had
median 94.731 ms and maximum 128.212 ms. Raw timestamps, script hash and summary
are saved in `timer-cadence-20261202-0804/`.

This intrusive file-protocol sample includes polling and claim fsync. It proves
that supported timer callbacks service read-only requests; it is not an eligible
event-to-dispatch or primary-callback performance result. The source requests
50 ms recalculation, while the three SDK observers on the same chart request
100 ms. Whether those requests share chart scheduling, and how SDK work affects
the interval, still requires a controlled measurement; no causal claim is made.
The source chart was stopped after sampling, with no additional close warning
now that its recalculated virtual position is zero. No financial command was
sent by this probe.

## Retained follower observation when a source stops (December 2)

The installed two-source setup reproduced an M2 defect: a known follower order
could not be acknowledged without its original source's live registration,
even if another SDK callback owner was present. The regression in
`red-stopped-source-20261202/windows-sdk-checks.txt` fails at that boundary.

The latest candidate durably snapshots the validated source profile/account and
dated futures metadata per route. Binary version 8 adds this pure context;
versions 1–7 remain readable. The qualification inspector exactly reproduces
the **entire** preserved version-7 state through sequence 818, including every
physical mapping and trade, after normalizing only the new absent context
field. The pinned legacy input and comparison are in
`verified-retained-observer-final-20261202-0950/legacy-v7-inspector-replay.json`.
The previous qualification inspector was backed up before replacement.

Mapped follower acknowledgements and fills now use the retained contract
context, without a live source object. A legacy journal can use another exact
qualified contract binding on the same profile for observation only; it cannot
borrow strategy ownership, a submission binding or account identity. Wrong dated
contracts reject. New source admission validates all retained history before
changing follower membership; a different account/contract cannot reinterpret
old mappings. A source with no authored/mapped history can correct its account.

A source may suspend publication while retaining its supported timer pump.
Stopped chart callbacks can reopen retained state for observation after reload,
without starting Auto Trading. Source observations and dispatch are disabled for
that inactive registration. Per-route connection state prevents a stopped source
from disconnecting another active strategy sharing the same follower. Order
and position observations remain bounded and unchanged state does not append a
source-stop record repeatedly. No protective orders or automatic missed entries
are introduced.

Fixture evidence covers an acknowledgement after its original registration
leaves, duplicate late fills, journal recovery of an acknowledged physical order
with no source registrations, wrong-contract rejection, immutable source-context
copies and retained-account/contract admission. A submission without a durable
physical acknowledgement remains an explicit uncertain-command recovery case;
the context does not certify it. The full C# build passes 343 core checks,
120 routing checks, 101 qualification guards and all five SDK signal builds;
104 SDK fixtures pass on Windows. Installed observation, pump transfer and
actual overlapping paper trades still require execution evidence. Removing the
last supported calculation callback also remains unqualified; this change does
not create an unsupported SDK worker thread or independently running monitor.

Installed follow-up: the final candidate was compiled in the isolated native
editor, its saved Function/Source hashes match the frozen package, and the
original Live PID 8752/creation time/command line remain unchanged. Dedicated
source A and B were briefly initialized with their correct individual primary
accounts using only already-claimed/read-only Report inboxes; no financial
command was queued. Both were then stopped and the isolated Source recompiled.
Fresh module `067c1289eed14bb4956fa29005aa02af` (`bcfabyi3_CS.dll`) started with
**both Auto Trading flags off**. Captured complete callback prefixes contain no
authored source frame, only read-only Report claims. Source B's fresh private
SDK context completed its order/position baseline without an active source.

Actual snapshot `c6a7693377ba4478952b7fc3537f3831` at 10:04:50 UTC and
`800fd367c2e54729b629d39efed900c9` at 10:05:46 UTC have **identical full state and
tail sequence 863** (56.416 seconds apart). The original 60 tickets/20 trades,
physical mappings, cumulative fill allocations and disabled B membership remain;
all three routes have broker coverage and zero pending commands. Existing
operator isolation remains in force and no route was automatically resumed.
Pure source account/contract context survived the reload. Independent before/after
SDK captures match every physical order identity, state, quantity, fill, price,
TIF/expiry and OCO value: leader 54 orders, follower A 37, follower B 28, all
terminal and each account net zero. The reproducible, SHA256-pinned assertions
and inputs are in `stopped-observer-reload-20261202-1004/verify.py` and
`evidence.json`; run the script from the checkout root.

This qualifies the bounded installed reload/observation path with settled test
history. A live order/fill while its source is stopped, ownership transfer during
SDK work, last-callback removal, and overlapping paper positions still need
separate checks. The current per-registration diagnostic headline can retain
“Awaiting complete broker coverage” on an inactive/non-owning registration even
when the private scope and durable route coverage are complete. The captured
scope and audit establish the result above; that status presentation remains to
be corrected in M7 rather than relabeling the contradictory headline as healthy.

## Follower selection and overlap admission (December 2)

Preparing two independent paper sources exposed a retained-route defect: the
picker's saved selection did not remove a historical route from subsequent
CommitFrame/native acceptance subscriptions. A removed account could therefore
receive a future strategy order. The `verified-overlap-admission-20261202-0835/`
candidate persists explicit deselection without dropping its physical mappings,
fill ledger or audit history. Deselected routes receive no new authored/native
slots, corrections or dispatch. Existing physical observations still reconcile;
a late fill of a previously cancelled remainder updates the retained ledger and
isolates only that destination. Membership changes require reconciled orders,
exposure and recovery choices for the source and reject before adding any route
when that condition fails. The settings label retained deselected routes.

Binary journal version 7 stores selection metadata; v1–v6 remain readable with
the former selected default until the saved picker selection is reapplied. The
new read-only inspector successfully reads the actual unchanged v6 host journal
through sequence 806 with all 60 tickets and 20 trade records retained. Its
captured hash is in `legacy-host-journal-read.json`. The qualification-folder
inspector was backed up before replacement; this does not replace a trading
component or mutate the journal.

The candidate passes 337 core checks, 117 routing checks, the complete five-signal
SDK build, 101 paper-harness guards and 94 SDK fixtures on Windows. Native host
fixtures put a deselected route first and verify that ownership matching still
uses the selected route and creates no inactive native children. The paper guard
permits the existing dedicated account B as a second primary, with follower A
as its only destination; other profiles/accounts remain rejected. The controlled
source has a bounded, released inbox-label lease, preventing duplicate chart
labels from consuming the same test command. Its isolated installed source is
hash verified, and stopped-host settings applied the saved A-only membership.
Capture `e77b76d6f5fc4fb494eb8ffd9c88984d` (sequence 807) verifies A selected,
B deselected, all 60 retained tickets and 20 trades, unchanged cumulative fills
and zero commands. `installed-selection-evidence.json` records those assertions.
Two-source same/opposing-side overlap checks remain pending at this checkpoint.

A subsequent SDK fixture reproduced a second overlap-admission defect: an account
released as a follower still inherited the old destination's account-net and
unmapped-activity checks when reused as another source primary. The
`verified-overlap-released-account-20261202-0901/` candidate excludes destinations
with no selected routes from those new-activity checks, while continuing to
observe retained physical mappings. For a still-selected destination, aggregate
position reconciliation retains every strategy ledger, including disabled
historical routes. The regression failed before the fix; all 96 SDK fixtures
pass on Windows afterward. The frozen complete build retains 337 core checks,
117 routing checks, 101 qualification guards and all five SDK signal builds.

At 09:11 UTC the dedicated Function and controlled Source were compiled in the
installed editor with an empty error list, and their saved source matched this
candidate (`routing-qualification/installed-source-verification.json`). The
original Live PID 8752, command line and creation time were unchanged. Fresh
independent snapshots `SdkSource-4d95fce71c6f4987be4c973f1a39f5dd`,
`SdkA-bfa5855d1af94c218859c2a76cfeaf2e` and
`SdkB-4cd9674c6df04cfd8dba5e398165df60` show zero net positions and no nonterminal
dedicated paper orders before the two-source setup. These are setup checks;
they do not establish a successful overlapping-trade case.

The second controlled chart is now MNQZ6, one minute, on the same dedicated
workspace. Its `RouteSourceB` startup report uses distinct persisted ID
`77be752bc89b44049d8439d13a4f5dcd`, shared module
`19457a130c55432da38d205360f26d15` and follower A only. The installed picker
independently showed that sole checked destination and saved it while Auto
Trading was off (`ui-1f8e095de8ba4ef09abd54dd458cfd84.png`,
`ui-3bf878d98d964c5da19962d660f20a50.png`). The source was unarmed and its virtual
position/open lots were zero. The complete startup report is saved as
`verified-overlap-released-account-20261202-0901/second-source-startup.json`.
The observed Auto Trading confirmation names only `AQ Mirror Qualification`;
its runtime primary-account/coverage verification follows before any test entry.
The first unarmed runtime Report (`26ac70f6cf8a482d98221411dbc782e6`) caught an
actual mismatch: `owner.Account` was `AQ QUAL LEADER` although the Chart Trading
panel showed B. The chart was stopped without issuing a financial command;
these are separate account settings and the Chart Trading dropdown is not proof
of the strategy account. The same report also reproduced the remaining M2 gap:
with source A stopped, retained A follower mappings require its source contract
registration and isolate A rather than reconcile through the other source. Both
conditions remain explicit qualification blockers until corrected and retested.

Source B's chart-specific account was corrected under **Strategy Properties →
Auto Trading → broker gear → Default Order Settings → Account**. MultiCharts'
[account-selection documentation](https://www.multicharts.com/trading-software/index.php?title=How_to_Select_a_Broker_Account_For_Trading)
identifies this as an individual strategy setting. Report
`d0c38da7f91c4a92b02dfe7c863a9a8c` then showed primary B, and correctly refused
reuse of the earlier registration captured for LEADER. With both qualification
charts stopped, recompiling only the isolated Source created fresh module
`dc3896c820d44ec9abfbdeff6aeabb3c` (`a5fm4jif_CS.dll`). Its saved source still
matches the frozen candidate and Live PID 8752 remains unchanged. Report
`bb7e94eea00e4e4c997f80c98e1cb903` verifies primary B, sole follower A,
`Armed=false`, virtual net/open lots zero and complete private SDK coverage,
without the prior account-change error. Existing isolated history remains
blocked for recovery; this report is not an overlap execution pass. The pre-refresh
installed-source verification is retained separately beside the refreshed record.

Capture `ea629f4ee8514ce4984f7b40797c4453` (sequence 818) retains the original
60 tickets and 20 trades, adds only B's empty A-destination route, preserves the
old B follower deselection and contains zero pending commands. Every retained
follower trade net is zero; the deliberately detached manual-leader trade keeps
its historical leader net separately. The pinned setup assertions are saved in
`verified-overlap-released-account-20261202-0901/installed-two-source-setup-evidence.json`.
Source B was then stopped and the workspace saved at 09:26 UTC
(`ui-d642dec5fcb84908a735e0229cafb37f.png`); source A remained stopped throughout.
No financial source or SDK-driver command was queued during this setup.

During chart setup, Ctrl+N unexpectedly spawned a new `/cleanstart` instance
rather than a chart. Its PID 5732, parent 3468 and command line were verified,
then only that newly spawned child was closed. The original Live PID 8752,
qualification PID 3468 and shared servers were preserved. Chart creation now
uses the explicitly displayed **File → New → Chart** command (Insert). No trading
workspace was opened in the extra instance by this workflow.

## First coupled paper run: failed correlation, now diagnosed

At 02:12 UTC on December 2 the controlled source bought one MNQZ6 on
`AQ QUAL LEADER` (physical order 50). Neither follower received an order. The
verified raw observer capture
`sdk-driver-captures/SdkSource-df57138c85044126a8649d60e2579018/`
shows the SDK name `Q.Long~AQaaa387957b874932a5648f`, exactly 31 characters;
the original longer strategy tag was truncated. The router could not correlate
that name and therefore sent no copies. The router state is preserved in
`router-captures/8c2d0fadd3684211a318e161ff441680/`.

The controlled source subsequently stopped on its qualification scope guard.
The pending authored Flat command was never claimed. The dedicated test position
was closed through MultiCharts' stopped-study warning at 02:29:03 UTC; screenshot
`ui/ui-d83c00566f2f4aee9ea48b1ea7642f54.png` confirms the account is flat.
Followers remained flat. This is a failed qualification, not a successful copy.
A third SDK observer (`SdkSource`, Armed=false) now captures the dedicated leader
without executing SDK commands. The compact-tag Function compiled and its exact
installed source was verified in `installed-compact-tags-0234.json`. However,
after restarting the Signal, primary stop 52 at 02:41 still used the old long
name (`sdk-driver-captures/SdkSource-6c285edb9a5b4da6844ca94ff5eaf5c1/`).
This proves Function source/compile verification alone did not refresh the
running dependent Signal. A strategy-authored withdrawal was queued at 02:42:37;
the dependent Signal is being refreshed with runtime assembly MVID/location and
virtual-position diagnostics. No follower orders were created in this attempt.
The detailed scope failure still requires a new host trace.

## First successful coupled creation (December 2, 03:43 UTC)

The controlled source and router now execute from the same installed module,
`59756a040a9f458d80c8bff03e93bed6` (composite assembly `lmifdbcj_CS.dll`).
The runtime report in
`router-source-commands/b949ba1f3db54251a4a8a2db963ce38b.json` verifies the dedicated
Paper Trader primary, complete SDK coverage and zero virtual/open lots.
The source-only startup diagnostic fix in `qualified-startup-diagnostics-0330/`
avoids reading `CurrentPosition` in StartCalc; this SDK permits that property only
in CalcBar. The routing sources are unchanged from the complete 0315 verification.

Leader stop 54 uses the intact 31-character name
`AQpxa4cn_47JtEpFviM_j29G3mgBjAw`. The router created follower A order 55 and
follower B order 56, each Buy Stop 1 MNQZ6 at 28,600, GTC. All three are acknowledged
working with zero fills. Router capture
`router-captures/b9dd21d307d84d7d8dc97e3f9ddb3794/` verifies exact physical mappings,
matching terms, connected/unpaused routes and zero unresolved commands. Raw leader
evidence is `sdk-driver-captures/SdkSource-8a12a1dfa0aa4100be7b6481eca3392c/`.
This proves coupled resting-stop creation only, not the complete qualification.

The source instance ID changed during the code reload, from `aaa387...` to
`0ab5a2261a844e4da22e5966c4b9d936`. Persistence across an unchanged-code reload and
explicit code-upgrade identity recovery remain qualification requirements.
Before this run, both followers and the leader had verified flat, complete SDK
snapshots, with all 27 prior physical test orders terminal. The failed qualification
ledger had no commands, follower mappings or exposure and was archived under
`failed-qualification-history/a8f6e15dbae841fc9351d9b696a95a9d/`, retaining SHA256
`fcbe275607a40ee8221623d38c2489edfe289ec0d83d0c41944d9d51ffee0928`.
Its local verified capture is `router-captures/d3496cd5330942c6a6b4b29713e190f9/`.
This was a qualification-only reset, not a production recovery procedure.

The dedicated workspace was saved before restarting only its test instance.
The current qualification PID is 3468; the user's Live instance (PID 8752) remains
running. Source transfers now use SSH with backups rather than the shared RDP
clipboard. The requested session-only rdpclip restart completed successfully
(PID 16592). The clipboard contents were not read.

## Coupled modification passed; withdrawal failed (December 2)

Command `7ae173e99c204f74800b34fe8f026d1c` changed leader stop 54 and
follower stops 55/56 to two contracts at 28,601, preserving GTC and all three
physical IDs. `router-captures/48363a4621d54daa9417e9b91d690bb7/` records
matching accepted terms and zero unresolved commands.

The subsequent withdrawal did **not** pass. Leader 54 was cancelled at
03:54:00 UTC, before the explicit withdrawal was queued at 03:54:36 and
claimed at 03:56:00. The router treated that earlier cancellation as external
and left follower stops 55/56 working. Capture
`router-captures/09f5f66e328c49e2b5a576f2a8e31a12/` preserves that failure;
`router-source-timeline-20261202-0408.tsv` preserves the source timestamps.
The cause of the early leader cancellation is not yet established. Qualification
must establish the completed-bar resubmission and SDK callback sequence before
further market-entry tests.

Both leftover follower orders were explicitly cancelled with the account-scoped
paper SDK driver at 04:07–04:08 UTC. Verified captures
`sdk-driver-captures/SdkA-5268a14f51004ec08d4de41d7ee641e2/` and
`sdk-driver-captures/SdkB-b0c20d6c419b43a3aaefe6bd9023c41e/` show cancelled
physical orders 55/56 with zero fills and net zero. This cleanup is not evidence
of a successful strategy-authored cancellation copy.

The read-only callback handoff samples in
`callback-cadence/86994dd063d34762924d1c13defa8f95/results.json` span approximately
49–119 ms. They include command-file polling and report I/O, and do not prove
the event-to-order-dispatch latency target. The first coupled creation's native
generation timestamps differ by approximately 766–773 ms; performance qualification
remains open.

The 0417 change confines SDK event draining to Timer callbacks while preserving
primary-account validation on every callback. Its host fixture injects an SDK
pump that changes the calculation reason: primary decision callbacks retain their
context, still record the first authored order before any timer baseline, and
transmit no SDK orders. Timer callbacks continue to drain events. This proves the
callback boundary in the fixture, not the cause of the earlier native failure.

`source-callback-diagnostics-0411/` contains the first actual before/after trace.
Its later paper leader stop 57 was authored at 04:15, reissued at 04:16 and
withdrawn at 04:17. The recorded completed-bar context stayed unchanged in that
short run; the original unexpected cancellation has not been reproduced.
`timer-complete-callback-diagnostics-0418/` compiles the same checked router plus
expanded bounded source diagnostics against the installed SDK. Its
`base-verification.json` verifies that only the controlled-source diagnostics
differ from the 0417 source freeze. Both installed isolated sources now match
the checked package (`installed-source-verification.json`), and runtime Report
`5ebfc3d3d5ce4721b81b99bc3b8f1558` confirms the source and router share module
`59a03c0502d24da39a811629a04125d2`, with complete SDK coverage.

The installed editor initially retained the older diagnostic Source text while
compiling the Function. Hash verification detected that mismatch before the
paper restart. Staging/reloading the Source **after** the Function compile
corrected it. Future installation must verify the saved sources and loaded
module identity, not rely on a successful compile alone.

The actual settings controls explicitly detached the settled failed episode on
both followers and resumed both routes. Verified capture
`router-captures/1105b67689b84835923b38b76356500c/` records both routes connected
and unpaused, both previous trades detached/terminal with net zero, and no pending
commands. This is bounded operator-recovery evidence; it does not qualify crash
recovery, missed-entry joining or full lifecycle copying. A fresh coupled stop
lifecycle was attempted next.

### Second coupled run: scope guard halted before withdrawal

Leader 58 and followers A/60 and B/59 acknowledged creation of one-contract
stops at 28,600 at 04:26. Capture
`router-captures/d3676ebb028940a69106e5775dc857dc/` records the exact mappings.
At 04:27 all three physical orders were modified in place to two contracts at
28,601, GTC (`router-captures/2ec22f1772754541befdcb5082b5ad93/`).

The source then stopped at 04:27:31 on `Qualification routing scope mismatch`,
before the queued withdrawal could execute. Screenshot
`ui/ui-05208070ea724c21a432d7638ccc36ab.png` records the error and the stopped-study
warning for leader order 58. The displayed profile, account, plugin, connection,
confirmation, application and root appear valid. Account-list membership was not
included in that older error, and native properties were reread while formatting
it. The 0434 package snapshots each checked property once and records the complete
rejected scope, including account membership, in at most 32 diagnostic files.
It retains the same strict scope requirements. This diagnoses the **latest study
halt**, not the earlier unexpected cancellation of leader 54.

Order 58 was cancelled through its explicit stopped-study warning; followers
60/59 were cancelled through their account-scoped SDK drivers. Verified captures
`sdk-driver-captures/SdkSource-1c27a313339b4cd1ab87910ce02cf703/`,
`sdk-driver-captures/SdkA-12cc2fbbfa744a61b85644bca334259a/` and
`sdk-driver-captures/SdkB-c478223ba9d94c9c93336cec1f2fde23/` show every observed
order terminal and each account net zero. The unclaimed harness withdrawal was
archived as cancelled, without fabricating a claim or execution; its manifest is
`timer-complete-callback-diagnostics-0418/cancelled-unclaimed-withdrawal.json`.
Automatic coupled withdrawal and subsequent market/native-exit checks remain
unqualified. Scope diagnostics must run disarmed and without transmission before
another order-bearing attempt.

### SDK account-catalogue correction and bounded diagnostics

The 0434 diagnostic loaded as module `c0713881eb1d430e9ab17de601526a83`.
The six-minute disarmed run completed without a scope rejection
(`scope-watch/f85124f462314fac8fb67abdf267ff3b/summary.json`), and an explicit
timer Report confirmed it was still active with complete SDK coverage. This
does not reproduce or resolve the earlier scope failure.

The subsequent leader-only run kept `QualificationTransmit=false`. Leader stop
61 was submitted at 04:55 and its authored withdrawal completed at 04:59;
`sdk-driver-captures/SdkSource-c22d44b196404e7591b4065ab6d0354d/` confirms cancellation,
zero fills and net zero. Source command frames are saved in
`verified-scope-snapshots-20261202-0434/leader-only-completed-commands.json`;
the bounded monitor is `scope-watch/755e2b6a3a6d4f318058d3486b016de4/`.
This is source-only evidence; no follower lifecycle qualification is claimed.

Inspection of the installed implementation in
`profile-account-metadata-0445/metadata.txt` establishes that
`ITradingProfile.Accounts` calls `CProfile.ManualTrading.Accounts`. The 0502
correction separates connected strategy-source profiles from manual follower
account admission. A source remains subject to its configured account identity
and attributed accepted orders; each follower still requires exact manual-account
membership on its connected profile. An immutable availability snapshot preserves
that distinction, including null catalogues and disconnected/unknown profiles.
Six additional SDK fixtures verify those cases. The qualification guard retains
its exact source profile/account, Paper Trader plugin, connected profile, MNQ,
charting, confirmation and quantity restrictions; it no longer treats presence
in the manual-account catalogue as primary-strategy authorization. This fixes an
API mismatch, without asserting that it was the sole cause of the earlier halt.

`source-account-timer-boundaries-0508/` contains the same checked routing bundle
plus separately compiled, bounded source-only timer-close diagnostics. The
source trace lacked a Default close callback at 04:54 before the 04:55 submission;
the new diagnostics record at most one Timer/Close pair per bar to investigate
scheduling. No timer-related cause has been established. The paper chart is
stopped and flat while this candidate is installed. Production transmission
remains compile-disabled and the full coupled matrix/performance/soak remain open.
Both installed candidate sources now match their compiled package after
BOM/newline normalization (`source-account-timer-boundaries-0508/installed-source-verification.json`).
Runtime Report `ca47a7f9ca2d468585e7677a7f082cd6` confirms both source and router
loaded module `41255f10464f40c78e81c0d331ed255c` (`wara1u11_CS.dll`). Auto Trading
is off, qualification follower transmission remains false, and the last harness
command is a claimed read-only Report. The Live process remains PID 8752 with
its original creation time. The next coupled run must explicitly retire the
settled failed episode 2 through the existing recovery controls before resuming
the two routes; no current ledger reset is authorized by this checkpoint.

## Captured Timer identity corruption and fast priced-exit fix (December 2)

After explicitly detaching settled episode 2 on both routes, leader stop 62 and
followers A/64 and B/63 acknowledged a one-contract stop at 28,600. Capture
`router-captures/ece261b32c4a49cc939ce0a8a1300f9e/` records those mappings.
At 05:21:19 the source halted again. The complete rejected snapshot now proves
the observed failure: `SignalObject.Profile` returned `PbÑ7` on Timer thread 32,
while account, plugin, connection, root and the complete account list were valid.
The snapshot is preserved in
`source-account-timer-boundaries-0508/coupled-third-callbacks.json`, with the
native warning in `ui/ui-b3fa55fd5fdd4538b8cf701251e7a276.png`.
The account-catalogue correction alone did not resolve this separate failure.

The 0541 candidate admits a source registration only on a normal Default
calculation and validates its identity there. Timer callbacks use captured
identity, cannot register before that context is ready, and no longer read the
signal's native profile/account strings. Recalculation clears readiness; picker
requests use the captured identity and diagnostic logging caches it too. The
host fixture throws on any native identity read during Timer and verifies both
initial and registered Timer paths, including rejection of direct Timer
registration. Installed-host requalification of this fix remains pending.

Orders 62/64/63 were explicitly cancelled after the halt. Verified captures
`sdk-driver-captures/SdkSource-f05ec304f376414b8f0c786b89afeffd/`,
`sdk-driver-captures/SdkA-4470ecd6696d43d09f518c158fa296e4/` and
`sdk-driver-captures/SdkB-c61d5b67e2ea464b9e0d830a6c0c1314/` show all observed
orders terminal and every account net zero. The unclaimed modification is
archived without a fabricated claim or retry; see
`verified-captured-source-identity-20261202-0535/cancelled-unclaimed-modification.json`.

The reducer also had a reproducible fast-exit gap: an authored priced exit
filled before its follower placement was suppressed by the terminal leader
trade. The fix preserves the authored stop/limit/stop-limit action during its
fresh continuous-coverage window even when corrections are disabled. It waits
for cancellation of competing follower exits, accounts for cancellation-race
fills, preserves expired/recovered missed-action boundaries and keeps optional
market corrections subject to their existing grace/quote/deviation policy.
Sixteen additional core assertions cover those behaviors, including the
existing November regression. This is fixture evidence, not native paper-fill
qualification; no protective order obligation has been introduced.

The complete 0541 package is installed only in the isolated Function and Source.
`routing-qualification/installed-source-verification.json` matches both saved
sources to the checked package and confirms the original Live process. Runtime
Report `d162a72d66b84434ba2448f4b715a593` verifies source and router module
`570739558457451dab8a51ee9dc8b394` (`2z2ij3lh_CS.dll`). The study is active for
read-only checks with Auto Trading off; its latest command is a claimed Report,
and no financial command remains queued. All dedicated accounts are flat and
their observed orders terminal. Episode 3 still needs explicit operator
detachment/recovery before the next fresh coupled test. These state-preserving
steps do not qualify the newly fixed Timer path or fast priced exits on paper.

## Latest installed-host startup and picker evidence

`qualified-all-strategy-sentinel-0136/` is installed only in the separately named
qualification Function/source. `installed-routing-reviewed-0142/` verifies both
installed sources against that compiled package after BOM/newline normalization.
The cached source report in `router-source-commands/874a8d09c25f4e71a0483d3d4c9a6e25.json`
confirms all order and position filters are All, the 2000-to-2027 interval is
accepted, neither collection is reloading and the order baseline was acknowledged.
The private SDK context is on supported source timer thread 32.

Ctrl-click opens the actual follower picker with both paper followers checked.
The settings dialog correctly retained the earlier isolation. Both empty routes
were explicitly resumed there; `router-captures/4c7538ab9caa454cbf675ab793da57e6/`
confirms connected/unpaused routes, zero commands and no trades. Source arming and
qualification transmission are still off at this checkpoint. This is startup
and operator-control evidence, not a coupled order-copy result.

`windows-guards-sdk-0133/results.json` records 68 SDK fixture checks and all 72
paper-command guards passing on Windows. The latest focused core count is 258,
including idempotent persistent net-drift isolation; the current small SDK compile
is `qualified-status-idempotence-sdk-0140/`. These latter source changes have not
been installed in the paper Function yet.

## Verified evidence

- Key-authenticated SSH and one-time interactive tasks work directly on the VPS.
  Mac keyboard, mouse and clipboard sharing are unnecessary for this workflow.
- The installed product is MultiCharts .NET 17.0.30471.400. Exported SDK and
  framework assemblies were checksummed. The routing Function, five signals and
  both probe forms compile separately against those exact assemblies as C# 5.
- The focused local checks pass: 226 mirroring checks, 94 legacy routing checks,
  and the existing five signal checks. These are fixtures, not broker qualification.
- Thirty-nine adapter/feed fixture checks pass on the Windows runtime, including
  exact physical-ID modification, partial OCO candidate retention, explicit
  collection-baseline acknowledgement and stale/oversized baseline rejection.
  Pending submission/change/cancellation states cannot admit a revision; Saved
  remains unresolved. Production event handling reads the public native chart/strategy identity.
  Extra event-source IDs and native cache-refresh diagnostics remain qualification-only.
  Nine Python capture-integrity checks reject incomplete baselines, corruption
  and overwritten exports. The qualification drivers' 54 local guard/parser
  checks reject other accounts, profiles and plugins.
- `AQMirrorQualificationProbe` was created and compiled in the installed editor
  with per-study references to `System.Runtime.Serialization.dll` and
  `System.IO.Compression.dll`. Existing Function and signal sources were not
  replaced or recompiled there.
- A separate clean workspace contains a signal-free NQ one-minute chart. The
  read-only probe captured 92 actual Paper Trader / SIM 001 order snapshots.
  Every exported journal envelope passed its sequence and SHA-256 checks.
  Truncation, checksum corruption and a missing sequence all reject without
  publishing an export.
- A separate `AQ Mirror Qualification` Paper Trader profile uses Rithmic quotes
  and contains `AQ QUAL LEADER`, `AQ QUAL FOLLOWER A` and `AQ QUAL FOLLOWER B`.
  Its chart selects the dedicated paper leader. The separate workspace is saved
  as `C:\ProgramData\AlphaQuest\MirrorQualification\AQMirrorQualification.wsp`.
  It contains the read-only Indicator and a separate guarded
  `AQMirrorQualificationDriver` Signal. The new workspace and
  profile remain open for subsequent controlled checks; they do not authorize
  changes to the existing Live workspace or real-broker orders.

The immutable initial capture and all its matching source/manifest hashes are
under `build/vps-qualification/evidence-20261201-181125/`. Current evidence under
`build/vps-qualification/` also includes `sdk-inventory.json`,
`sdk-export/manifest.json`, `compiled/results.json`, `sdk-adapter-current.txt` and
`metadata-capture.verified.jsonl`. These snapshots are observations of existing
orders. Subsequent controlled source paper orders are recorded separately below.

The first capture establishes two concrete constraints:

1. `get_SrcEventID` source-owner values occur across several strategy names and
   manual records. They cannot serve as unique strategy-instance attribution.
   Installed interface parameter names are `srcProcessID` and `srcEventID`.
   The controlled trace identifies process 7764 as the shared ATCenterServer;
   its event ID changes between notifications for one physical order. Neither
   value is a strategy-instance or physical-order identity.
2. This chart reports `Bars.Info.MinMove=25` and `Bars.Info.PriceScale=100`.
   Its tick is `25 / 100 = 0.25`. Multiplying gives 2,500 and is incorrect here.
   Local router/preview code, VWAP tick buffers and risk calculations, and Noise
   diagnostic rounding now use a validated chart-denominator helper. The local
   doubles now reproduce the installed settings. These corrections have not
   been deployed to the running signals. Published SDK examples describing a
   fractional scale must not be substituted for the observed chart property.

A later capture contains 89 snapshots with additional metadata. It confirms the
native `ASymbolInfo2` structure uses `MinMove=25`, `PriceScale=0.01`, while the
chart properties use `25` and `100`. Available SDK strategy-filter IDs were
captured, but their relationship to individual chart instances remains to be
qualified. These snapshots were read on process 1540, managed thread 5. The
capture explicitly reports incomplete event coverage after a collection reload;
it cannot establish a complete action sequence.

The capture contains snapshots, not a controlled sequence of manual edits,
cancellations, native exits and replacement races. It does not qualify copying.

## Controlled source paper evidence

`build/vps-qualification/paper-20261201-1957/` preserves two complete-line
diagnostic journal snapshots, matching installed source, durable command claims,
source TSV logs, manifests, verified JSONL exports and `review.json`. All 18
initial evidence hashes and both installed-source hashes verify. The second
installed Indicator source matches the saved fresh-view bundle after newline
normalization. Its successful working-order observations show no discrepancy
between the SDK event cache and the fresh native view; extra native reads remain
off the normal router path.

The source scenarios establish:

- A two-contract revision was rejected for simulated margin while the original
  one-contract order remained working. A submitted strategy revision is not an
  acknowledgement of changed leader terms.
- The accepted price-only revision replaced local physical order 20 with 21
  while preserving the authored logical name.
- A timestamped manual one-tick price change on order 22 kept `IsManual=false`
  and the same ATCenterServer process. Manual cancellation of that order was
  followed by platform recreation as order 23 at the authored original price.
- Native stop 25 and target 26 appeared before the entry-filled notification in
  their delivered batch. OCO membership was initially empty and arrived with
  working acknowledgements. Target 26 filled; sibling stop 25 then cancelled.
- A separate entry 27 had no SL or TP. The manual Close Position order 28 was
  independently marked `IsManual=true`. After it filled, the actual paper
  account was flat while the strategy's subsequent report retained virtual
  position 1. Stopping Auto Trading prompted about that retained source position;
  it must not trigger another close of the already flat account.

These are controlled **source-host** observations. They do not establish
end-to-end follower execution, native cash/EOD attribution, distinct-instance
strategy-filter mapping, restart recovery or load/soak qualification. The
new follower transmitter remains disconnected.

The later immutable batch, `build/vps-qualification/paper-20261201-2024/`,
contains 26 checksummed input files, matching installed-source hashes and a
43-record continuation capture with a complete collection baseline. Its saved
review independently checks cash-native entry 29, stop 30 and target 31: USD 100
and USD 10 per contract produce five-point and half-point distances for NQ's
USD 20 point value. Target 31 fills and stop 30 cancels. Stop-limit 32 accepts
both prices, changes from 28,600/28,601 to 28,602/28,603 under one physical ID,
then cancels when limit 33 replaces the slot. Limit 33 is finally withdrawn.
All observed source orders are terminal; the dedicated paper account is flat
and its chart's Auto Trading was stopped. Existing trading studies remain intact.

Installed-host diagnostics also establish that `IStrategy.CurrentPosition` is
available inside `CalcBar` only. The qualification logger now observes that
restriction. Account selection can clear before the Auto Trading flag during
deactivation; the guarded source now refuses generation/submission during that
transition rather than treating the temporary selection as a valid destination.
The restored read-only source reports chart HWND 267132 and calculation thread 5.
That HWND differs from available strategy-filter ID 22659873; it must not be
substituted for the native strategy-filter identity. Its persisted instance GUID
survived the qualification study's recompilations.

The latest complete C# verification is source-hashed under
`build/vps-qualification/verified-typed-source-20261201-2101/` (168 core checks,
39 Windows adapter fixtures, 94 legacy routing checks and all five signal compiles).
The newer optional background read-only probe is separately SDK-compiled under
`build/vps-qualification/background-probe/`; its host experiment is in progress.
The router Function and five real signals were not installed over the running
studies. Remaining host cases include distinct instances, native EOD and manual
close cancellation cascades, positive quantity changes, partial fills and contract
mapping. The 39 Windows fixtures are not those paper cases.

## Additional source attribution and journal work

The immutable `build/vps-qualification/paper-native-identity-20261201-2055/`
batch contains a complete 14-order baseline. All 27 downloaded input hashes
matched its manifest. Public `ITC_StrategyInfo.ID` and `ChartID` agree for these
records. Native exits 25/26 share entry 24's activation ID, while native cash
exits 30/31 share entry 29's later activation ID. The same persisted source
instance used both IDs across activation changes. Neither ID is the chart HWND
or the `StrategyIDFltr` value. The bounded identity registry therefore requires
an accepted, exactly matching GUID-tagged authored order to establish ownership;
a native identity alone cannot authorize a native exit. Concurrent instances and
complete native instruction correlation still require qualification.

The preview adapter now ignores unrelated manual orders instead of marking all
trades on the symbol externally changed. SDK observations preserve actual order
category, side, entry/exit role, both prices, quantity, TIF and GTD expiry. An
unresolved platform TIF blocks dispatch; the first exactly matched acceptance
resolves it durably, while a later unmatched TIF edit remains external.

New journal batches and automatic checkpoints use bounded, typed `AQM1` binary
records, with shared immutable order references, checksums, compression and the
existing fsync barrier. Legacy JSON, binary XML and `AQP1` batches remain readable.
The round-trip fixture compares every populated field with the independent
DataContract JSON reference and rejects unknown versions, truncation and trailing
data. The focused Windows runtime checks pass. The 30-second Windows synthetic
measurement (100 leader changes/s, 1,000 maps) drained all 3,000 changes: callback
p99 3.630 ms, durability p99 53.527 ms and CPU 6.913% of one core. It excludes SDK
work, broker orders, burst and soak qualification, and **still fails the 2 ms
callback target**. Raw evidence and source hashes are in
`build/vps-qualification/typed-journal-focused/`.

A new one-day MNQZ6 chart in the isolated workspace selects `AQ QUAL LEADER` and
contains only the read-only probe. Auto Trading is off on that chart. Its optional
independent STA consumer obtained the same 14-order baseline on thread 48, while
the chart probe ran on thread 28. The later controlled stop 35 was observed by the independent consumer in
pending, accepted, revised and canceled states on thread 48, alongside chart
threads 5 and 28. Recompilation recorded a clean worker stop and a complete new
consumer baseline. A controlled no-order selection test used two private SDK
consumers: one retained AQ QUAL FOLLOWER A / MNQZ6 while the other selected
AQ QUAL FOLLOWER B / NQ. Their native profile IDs differed, selections restored
without errors and the visible chart account remained AQ QUAL LEADER. This
resolves the concern raised by inspecting the SDK wrappers: selection belongs
to each consumer context; transmission must retain a private owner context. The native mapping API returns a synthetic broker-symbol key and
placeholder expiry even for MNQZ6, although the chart metadata reports its actual
root and expiry; a catalogue lookup resolves MNQZ6 to root MNQ, CME expiry December 18, 2026,
quarter-point tick and USD 2 point value. The new resolver requires explicit dated
contract metadata and checks that submitting the resolved contract cannot apply
a second different mapping. It is not yet connected to transmission.

Grouped source cancellations now retain prior follower intent for a bounded
attribution wait when their OCO execution can arrive in a later pump. New
commands/corrections for the affected trade wait; confirmed sibling fills resolve
the wait, while the trade's captured acknowledgement deadline quarantines an
unproven cancellation. The pure fixture also checks that the original clock
survives replay. Current focused core checks total 183; the last complete
SDK/source-hashed build before this latest cancellation change totals 176
(`build/vps-qualification/verified-contracts-20261201-2130/`).

The subsequent read-only resolver-probe update coincided with the dedicated
qualification MultiCharts instance exiting. The original Live process remained
running. All controlled qualification orders were terminal and no EOD entry had
been submitted. The independent-consumer lifecycle is therefore **not qualified**
for production, despite its successful baseline/event/selection observations.
Windows exit records and recovery are under investigation in
`build/vps-qualification/desktop-health/`. Do not enable a background SDK consumer
in a trading workspace based on the earlier bounded checks alone.

The safe normal probe now excludes the experimental independent SDK worker at
compile time (`AQ_EXPERIMENTAL_SDK_WORKER` is undefined). The stuck qualification
editor was restarted after preserving every open saved study source and the
qualification workspace. Its startup report and the shared server's notice were
restricted to the qualification Indicator; no trading service was restarted.
The original Live process remained running. A source-hashed safe-probe build is
under `build/vps-qualification/verified-safe-probe-20261201-2230/`.

The immutable `paper-thread-20261201-2205/` snapshot has 48 verified input hashes,
including all three installed qualification sources. Its reviewed worker trace
contains stop 35's creation, accepted price revision and cancellation on the
same worker thread, followed by an explicit worker-stop record. That bounded
success does not override the later reload crash.

Native acceptance now has a separate typed logical origin and instruction
matcher. It requires exact owner, native category/name, trade direction and
quantity, and cash-mode prices computed from attributed entry fills. Unqualified
rounding remains unresolved. Complete managed frames retain independently
accepted native orders; withdrawing a native instruction withdraws only that
native order. Typed journal schema 3 retains the origin, while readers preserve
schemas 1 and 2. Fifteen new fixtures cover admission, per-position short targets,
manual/unmatched fields, optional withdrawal and replay. The complete source-hashed
SDK build `verified-native-match-20261201-2240/` passes 206 core checks, 94 legacy
routing checks, 25 qualification guards and all five actual SDK signal compiles.
Native matching is not yet connected to the host's physical-order observations;
these fixtures do not constitute follower execution or native EOD qualification.

The restored dedicated MultiCharts process is 6184, launched with `/cleanstart`
after verifying the original Live process 7316 and its command line. The preserved
workspace was inspected before opening: it contains only the read-only Indicator,
no qualification or real trading Signal. It produced a new bounded capture under
the saved diagnostic directory. GUI evidence and recovery source backups are in
`build/vps-qualification/desktop-health/` and `ui/`. The older saved workspace
predates the later explicit-contract and EOD test charts; those are not restored
by loading this file.

Physical fingerprints now persist broker ID, MultiCharts ID, profile/account,
broker symbol and generation timestamp separately from local order numbers.
Reused identities cannot contribute fills to the retained trade. An affected
follower account pauses while proven existing observations continue to reconcile.
SDK recovery requires an exact current fingerprint and accepted terms. Production
replay rejects old mappings without fingerprints until an explicit verified
binding; binding neither resumes copying nor approves a missed entry. Generic
pure fixtures explicitly opt out of physical-identity admission; dedicated strict
fixtures cover the production default. Typed journal schema 4 retains both
fingerprint books and still reads schemas 1–3. The complete source-hashed build
`verified-physical-recovery-20261201-2257/` passes 216 core checks, 94 legacy checks,
25 qualification guards and all five installed-SDK signal compiles. Installed-host
restart recovery and SDK rebinding remain unqualified.

The passive restored capture `paper-passive-eod-20261201-2300/` has 70 verified
records and a complete collection baseline. It observes existing simulated native
`End of Day Exit` market fills for Twin Continuation and Overnight Bias ORB,
with the matching deployed sources calling `GenerateExitOnClose()`. All five
input hashes verify. This establishes the installed native label; it is not a
controlled GUID-parent EOD test or follower qualification.

The separate Windows replay/fixture executable passes 216 core checks and the
adapter fixtures pass 39 checks. Its controlled 30-second journal measurement
at 100 changes/s and 1,000 maps drains all 3,000 changes: reducer callback p99
1.672 ms, durability p99 50.561 ms and CPU 5.409% of one core. These preliminary
pure-journal targets pass in this sample; earlier samples varied. This excludes
SDK dispatch, broker acknowledgements, burst, matched primary-chart impact and
soak. Exact sources and output are in `physical-recovery-focused/`.

The preview host now uses one elected supported callback to pump its SDK feed
for every registered source. Reentrant/competing callbacks cannot acquire an
active lease. Retiring an active owner defers transfer until its call and feed
cleanup complete. A source stop pauses new copying; losing all active callbacks
marks observation coverage disconnected, requiring recovery. Healthy source
observation continues when another source's record cannot be decoded. No SDK
thread is created. Pure ownership/transfer/contention fixtures pass, and the
source-hashed `verified-shared-pump-lifecycle-20261201-2315/` build passes 226 core
checks, 94 legacy routing checks, 25 qualification guards and all five signal
SDK compiles. The shared callback lifecycle is not yet installed-host qualified.

Contract registration now resolves actual dated source and follower contracts
outside the shared state lock. It compares exchange/expiry/currency/tick/point
value and caches each private profile binding. The lookup narrows the catalogue
to the mapped symbol instead of loading its full inventory. Generic follower
SDK observations retain their durable strategy exit allocation separately from
the platform's manual-entry classification; source observations still read the
actual platform role. This requires the forthcoming direct SDK paper trace.

A separate `AQMirrorQualificationSdkDriver` Indicator is being prepared for those
API checks. Its isolated support namespaces do not replace the real routing
Function. It accepts only AQ QUAL FOLLOWER A/B in the exact connected AQ Mirror
Qualification / Paper Trader profile, requires explicit arming, caps market
exposure and quantities at two MNQ, durably claims commands before submission and
never retries them. This is a qualification transmitter, not the read-only
attribution probe. The source-hashed `verified-sdk-paper-driver-install-20261201-2336/`
build passes 226 core checks, 44 qualification guard/parser checks, the existing
94 legacy checks and all SDK study compiles; its adapter fixture executable
includes 41 checks. Direct SDK follower orders have not yet been submitted.

## Historical load measurement scope

Correction to the earlier preliminary load descriptions: their setup created
1,000 desired follower tickets but never dispatched/acknowledged follower
orders. Their `mapped_orders=1000` label did not prove physical mapping load.
Retain those measurements as historical reducer/journal diagnostics only.

The corrected setup calls Tick/Ready/Sent and applies simulated SDK working
acknowledgements for all 1,000 physical follower keys, retained terms and ownership
indexes before timing. It asserts the actual acknowledged mapping count. These
are synthetic bindings, not native broker orders. The local five-second journal
run at 100 leader changes/s drains all 500 changes with callback p99 3.483 ms,
durability p99 42.652 ms and CPU 15.715% of one core. It **does not meet** the
callback/CPU targets, excludes SDK dispatch and measures retained growth after
warm-up rather than total active coordinator memory. The reducer-only run has
p99 0.989 ms. Inputs/results are in
`build/vps-qualification/mapped-load-local-20261202-0728/`. A separately compiled
Windows .NET Framework repeat is saved in
`build/vps-qualification/mapped-load-windows-20261202-0732/`: 327 core checks
pass; reducer-only p99 is 0.373 ms. The ten-second real-journal run drains all
1,000 source updates with 1,000 acknowledged synthetic physical mappings:
callback p99 2.678 ms, durability p99 51.001 ms and CPU 5.443% of one core on
four reported processors. Its callback p99 still exceeds the 2 ms target.
Full dispatch, burst, host callback comparison and eight-hour settled-history
soak remain required.

## Reproduce the read-only probe

Generate an isolated Indicator bundle:

```sh
python3 scripts/build_multicharts_router.py --qualification-probe \
  --output build/AQMirrorQualificationProbe.cs
```

The adjacent manifest records original source hashes and the generated bundle
hash. The Indicator has separate support namespaces and no dependency on the
installed routing Function. Create an Indicator named
`AQMirrorQualificationProbe` in the editor, insert this generated source and add
the two framework references above using **Add Reference** for this study.
Compile this Indicator only.

Insert it on a new signal-free chart with Auto Trading off. Set `CaptureProfile`
and `CaptureAccount` explicitly. `CaptureHistoryDays` defaults to seven and accepts
1–30. `CaptureStrategyId=-1` reads all strategy IDs; a nonnegative value applies
the SDK strategy filter for controlled identity checks. It is a diagnostic filter,
not a proven instance identity. `CaptureDirectory` defaults to
`%LOCALAPPDATA%\AlphaQuest\MirrorQualification`.
The probe only reads TradeManager orders; it does not place, modify, cancel or
close them. Its journal stops accepting records at its 64 MiB diagnostic limit;
queue overflow or a collection reload produces an incomplete-coverage warning.

Snapshot the journal's complete lines, retaining the original. Export it with a
new output filename:

```sh
python3 scripts/read_multicharts_capture.py capture.snapshot.journal \
  --output capture.verified.jsonl
```

The exporter validates every envelope, rejects gaps/corruption, preserves existing
exports and explicitly reports `host_attribution_qualified: false`. Inspect the
source identities, quantities, accepted terms and OCO membership against the
scenario record before treating any capability as qualified.

Run the focused checks and exact-SDK compilation with:

```sh
python3 scripts/check_multicharts_mirroring.py \
  --sdk-root build/vps-qualification/sdk-export \
  --output build/vps-qualification/compiled
```

The subsequent `verified-sdk-paper-driver-final-20261201-2341/` build retains 226
core checks and 41 adapter fixtures, and extends the qualification guards to 54,
including finite whole-position exposure, the two-MNQ boundary and explicit
reversal quantities. No direct SDK follower test order had been sent at this
source freeze. The separate Indicator is being installed with its inputs unarmed.

The installed editor exposed ambiguous imports between the new SDK test harness
and the earlier read-only probe. The harness guard/parser types now use
`AlphaQuest.SdkQualification.Harness`, and the isolated SDK compile explicitly
references the coexisting probe assembly. The installed build then succeeded.
`build/vps-qualification/sdk-paper-driver-namespaces/` preserves the bundle,
manifest, coexistence compile and actual installed source; it matches after only
BOM/newline normalization. Its 54 guard checks also pass on Windows. The SDK
test Indicator remains separate from every real trading study.

Native owner collisions now invalidate ownership for every claimant instead of
leaving the first registrant able to claim ambiguous native children. Reasserting
that first claim does not erase the ambiguity. The focused core checks total 227;
the last complete SDK package before this isolated registry change remains the
226-check source freeze above. Distinct-instance host qualification is pending.
