# Installed follower-quantity qualification

## Final scoped paper checkpoint: December 8, 2026, 06:00 SGT

The scoped installed-paper qualification is complete. Production studies and
runtime remain unchanged. The tested qualification runtime is
`AQMirrorQualificationRuntime_c829886b708a.dll`, SHA-256
`a3772e49b6b78b9ab9264d73a17c24d92b4f4f56c805b8cb91838f6491853c54`,
MVID `36aad5a3-f133-48bf-a308-63ca80329667`. The dated entries below retain
earlier failures and superseded candidates; they are not a current release verdict.

Current-build paper evidence includes Copy leader, fixed/multiplier sizing,
frozen open-trade policy after future-setting edits, cumulative partial exits,
fresh-episode sizing, reversal, full native brackets and native partial-exit
cancel-replacement. The stricter same-physical-ID native reduction case remains
unexercised. The original fractional-average incident has not been reproduced.

The second working-order reconnect test preserved all three unfilled limits
at quantities 4/1/2 and their prices. Paper Trader retained local/broker IDs but
changed generation metadata and removed strategy ownership tags. Both follower
routes isolated, with no duplicate orders or fills. This passes preservation and
isolation, **not transparent automatic rebinding**. Only the three restored
orders were then explicitly cancelled. Normal-UI cancellation reconciliation
recorded verified zero-fill cancellations for episode A9/20 on both followers;
all three accounts were independently flat, with zero working/emulated orders
and zero router commands.

An initial normal-UI Resume after that review returned
`Await the archived physical order review before copying.` The routes remained
paused; no new entries or Join decisions followed. A later attempt stopped at
its chart-ownership guard before reaching Resume. Both subsequent normal-UI
Resume requests succeeded at 04:19 SGT. A fresh independent census and journal
check then established synchronized/unpaused routes, physical positions zero,
no working/emulated orders, no unsettled commands, unchanged future quantities,
and the retained episode high-water mark. This completes the explicit
cancelled-entry recovery path; it does not qualify automatic identity rebinding.
Receipt: `verified-case8-r2-recovered-flat.json`, archive SHA-256
`98a2443f5fa67de7cb6f906f7886d6c5507e8adcdac3bd09fc9377c9df386e86`.

The archived warning about
source order 374 belongs to older journal sequences: offline checks of its two
immutable version-22 records accept their combined reversal relationship under
the current decoder. It is not established as the cause of the earlier refusal.
No history was deleted and no review guard was bypassed.

Evidence is under `revision24-final-v6-20261208/` in the working evidence root:
`verified-case8-r2-isolation.json`, `case8-r2-reconciled.json`,
`case8-r2-after-resume-attempt.json`, and the independently checksummed native
censuses. Reconnect restoration archive SHA-256:
`f8c801f4f4378aa1f9579bc7715e075d1a569b713d5337e22620cd1484a09deb`.
Reviewed-cancellation archive:
`f0db3cc12824f8e47a1b5981a949fd570410a9e0346de3a16fe7cb26d9692b48`.
The first unsuccessful disconnect attempt remains a failed attempt.

The current exact synthetic core fixture passed all six resource gates on the
Windows host: sustained reducer p99 0.831 ms, event-to-dispatch p99 64.010 ms,
CPU 8.372% of one core, and incremental private-commit upper bound 26.6 MiB.
Idle CPU was 0.052%. The separately declared burst recorded dispatch p99
3,068.633 ms; it is outside the sustained envelope and is not hidden by that
pass. The process-scoped trace recorded 68 GC suspensions, maximum 8.6117 ms.
See `verified-current-resource-gates.json`; raw resource archive SHA-256:
`61e531e79b36fe2bac20f4f934063e32b59a45986602bd5bfd883cd4c08ca258`.
These synthetic component measurements do not measure installed chart latency.
The same exact core executable subsequently passed 1,158 complete checks on
Windows, 153 focused quantity checks (included in the complete checks), and all
15 Place/Modify/Cancel process-crash boundaries. Receipt:
`revision24-v6-windows-core-final.json`; these use synthetic broker fixtures.

The installed two-hour process/CLR observation completed (details below).
The matched no-entry comparison passed **101 exact corresponding one-minute
decisions** in the declared 04:10–05:50 SGT interval, with recorded decisions on
both sides. Baseline primary callback p99 was **1.8590 ms**, candidate **1.9854 ms**,
an increase of **0.1264 ms** against the user-approved **1,000 ms** limit.
The older 5% diagnostic was not met (+6.799%); it remains in the raw assessment
and is not the current release criterion. Auxiliary timer capture was clipped,
so no complete-window timer p99 is claimed; primary decisions were complete.

Both actual VWAP qualification charts had transmission disabled and equal
entry start/end times. They used Normal process priority over the measured
interval. The timestamped supplement permitted controlled A9/B9/C9 functional
activity during that interval, including isolation and recovery. This is a
matched comparison under that declared concurrent load, not an exclusively idle
router or real-provider order-latency certification. Inputs/runtime and the
predeclared interval were unchanged. Assessment: `paired-timing/verified.json`;
raw archive SHA-256
`60e6de2b74061dc6a7d6a5471e2e8b44f95b770292f2213c8ccaaba1882e12f2`.

Both charts stopped at 05:51:20/25 SGT. The baseline was closed/flushed first;
MultiCharts then renumbered the candidate's native chart ID from 2 to 1. The
original task stopped at that identity guard and restored BelowNormal priority
at 05:51:27, after the observation interval. An independently guarded supplement
confirmed the already-open deletion prompt for the same pinned candidate HWND;
it closed/flushed at 05:53:05 without reactivation. The original failed receipt
is preserved and checksummed by `timing-v6-safe-stop-completion.json`. Neither
the 101-decision requirement nor the latency threshold was relaxed.

The current overlap case subsequently passed: strategy C held leader/follower
long1, while strategy B held primary/follower short2 on the same follower.
The account net was -1, with both logical allocations retained. Closing C
changed the follower to -2 and preserved B; closing B left all accounts flat,
without resting orders or commands. Receipts: `verified-overlap-both-open.json`,
`verified-overlap-first-closed.json`, `verified-overlap-flat.json`. Flat archive:
`e7f00b8037321ce75d63c31bd228158d15555fccd8eb3008f3bd3989f0767c5f`.
The test guard preserves three exact unrelated historical zero-exposure recovery
records; it does not relabel or delete them. Initial guard refusals and the
zero-default serialization correction are retained. No filled entry was repeated.

The installed process observation completed 7,200.368 seconds with 241 samples
and active desktop coverage throughout. The sample-to-sample span is
7,199.822 seconds; all four pinned process identities persisted. The whole
six-chart qualification process averaged 50.609% of one CPU core, private
memory 331.621→402.367 MiB (peak402.434), and managed heap88.732→107.221 MiB.
Private growth after the first ten minutes was48.762 MiB. Handles2015→2334
(peak2395), with49 generation-2 collections and no additional induced GC.
The workload activated additional chart/SDK/UI contexts during observation;
these endpoints do not isolate router costs or establish a fixed-workload leak
rate. The standalone settlement/resource gates above retain their separate scope.
Receipt: `verified-installed-resource-observation.json`; raw archive SHA-256:
`2237bb6a312737804f71efb1ef909caa5389e326566dbc3e9ef6d1eea98adf84`.

All nine current-build priced-order boundaries passed: limit, stop and stop-limit
entries at 4/1/2, amendments to 2/0/1 with changed prices, and unfilled
withdrawals. Stop-limit amendments changed both prices. A new two-contract
unfilled episode then sized 2/1/1, independently proving denominator reset.
The current named bracket also passed: six working exits before target fills,
exact 4/1/2 exits, sibling cancellations and healthy all-flat completion.
Its first final verifier incorrectly included unchanged detached historical
episodes; the corrected verifier checks retained history strictly and the
current episode independently, including legitimate settled-episode retirement.
The original failed verifier receipt remains saved.

A missed-entry test helper then serialized 25470.75 as 25470.8 using Python
general-format default precision. The SDK parser rejected the non-tick price
before claiming/executing the request; a fresh native census remained all-flat,
with no working orders or router commands. The malformed request was archived,
not retried. The two disabled observers were restarted through exactly
account-bound normal status controls at an independently flat boundary. A
read-only Report acknowledgement and fresh single-start, host-stamped journals
confirm recovery. The old cohort remains recorded in
`functional-sdk-cohort-before-helper-recovery.json`; later cases use the new
segment declared in `observer-recovery-segment.json`. An intervening read-only
properties operation also restarted follower B; its new journal is explicitly
included. No trade interval crosses those observer restarts. The measured VWAP
charts and runtime were unchanged. This is a qualification-helper failure,
not a newly observed copying failure.

Explicit missed-entry **Skip and Join both passed**. Resume alone left follower
A flat and awaiting a choice, while B retained two contracts. Skip kept A flat;
explicit Join entered exactly one contract. Both source episodes closed all
accounts flat, and independent journal replay authenticated both retirements.
The temporary 400-tick explicit-Join allowance was then restored to 4 ticks;
automatic entry/exit correction remained off. Receipt:
`verified-missed-entry-final-flat.json`, archive SHA-256
`0cc1f749ae1ce1ffef95c0746347569b456775f2e3734e28223d7faa87c4d5a0`.
A policy-reset guard initially read the exit decision's pre-fill chart position;
the following completed-bar log confirmed zero and the reset then passed.

Manual leader-close exclusion also passed: actual positions changed 4/1/2 to
0/1/2, with exactly one new manual primary sell4 fill and no new follower orders
or fills. The strategy ledgers retained leader4 and follower1/2, rather than
misclassifying the manual close as an authored exit. The controlled source was
then stopped, retaining those followers for explicit cleanup. Receipt:
`verified-manual-leader-unmirrored.json`, archive SHA-256
`1525ed4f42bfd82ef8fda0b73257c213d34ce776227219e841ed590ec579f7e3`.
The initial inspect-only COM helper found `ITC_PositionItemEx` unsupported and
sent no command. The actual close used normal Chart Trading after a read-only
witness proved the selected primary account belonged uniquely to the dedicated
Paper Trader profile. Its one owned Buy4 MNQZ6 position-confirmation was
acknowledged once, without changing the confirmation preference. The failed
inspection and all request/confirmation receipts remain preserved.

The manual case cleanup is now complete. Actual manual sell1/sell2 orders
606/607 closed only the retained followers. Normal-UI attribution allocated
each fill once to A9/28 and explicitly detached both zero-follower-exposure
ledgers. The ledgers retain source4, follower0 and terminal/detached status:
the excluded manual primary close was not rewritten as a strategy exit.
Independent final proof: `verified-manual-final-flat.json`; archive SHA-256
`ccf93176245e44780762345954c04edc6e8143149996421593f35a05ef5e7e33`.

A post-stop `Auto Trading Warning` was owned by the qualifier main window but
hosted by the pre-existing shared TradingServer process. After a fresh all-flat
census, only its **Do Not Close Position** action was selected; no extra exit
or preference change was requested and TradingServer was preserved. Initial
selector refusal and the final verifier's asynchronous pre-fill stop snapshot
are retained; final stopped-state proof uses the subsequent authenticated
source log, rather than the request-time snapshot.

All **31 listed current-build functional boundary receipts pass**; see
`functional-evidence-index.json`. A 05:43:50 SGT native preflight again proved
all accounts flat, no working/emulated orders, all three controlled sources
stopped and no source inboxes. Only the two exactly claimed completed SDK
cleanup inboxes were archived; all SDK inboxes are empty. At that preflight the RDP session was
Active, qualification priority was Normal, and the stop/flush task was
scheduled for 05:51:15 SGT. Receipt: `pre-timing-safe-boundary.json`.

The final safe-close audit passed. At 05:55:20 SGT the isolated qualification
host was closed without saving, after a fresh all-flat/no-working-orders census
and the zero-command/manual-cleanup proof. The saved workspace checksum is
unchanged. Ordinary Paper 3468, Live 8752, StudyServer 7976 and TradingServer
9044 retain their original starts and priorities. The subsequent task audit
found no running or future qualification job. Production studies/runtime were
not installed or activated. Current-pass required tests are complete.

Final machine-readable index: `final-qualification-summary.json`; custody:
`final-host-custody.json`, `final-native-inventory.json` and
`final-task-and-process-custody.json`. This is a **scoped Paper Trader pass**, not
live Lucid/Rithmic certification or an unrestricted native-order support claim.
Shared Lucid/Rithmic was read-only; no forced reconnect or real-provider order
certification was performed.

## Requested progress and time report: December 8, 2026, 05:23 SGT

New test actions were paused for this report. The fresh 05:22:53 SGT native
census confirmed all three qualification accounts flat, zero working/emulated
orders and zero router commands. Passive callback capture was left running so
its declared interval was preserved. This report is a dated snapshot, not a
final qualification verdict. Production studies/runtime remain unchanged.

The market-open observation began December 7 at 07:00 SGT: about 22 hours
23 minutes of elapsed calendar time by this report. This is not 22 hours of
active test execution. Recorded phase windows are:

| Recorded window (SGT) | Elapsed | Activity |
| --- | --- | --- |
| Dec 7 07:00–09:00 | 2h | Initial scheduled process, component and read-only provider observations; initial matched timing later proved incomplete |
| Dec 7 09:00–19:08 | 10h08 | Functional workspace preparation, then a long access interruption and eventual Wi-Fi/SSH recovery. The records do not prove every minute was offline or active work |
| Dec 7 19:08–20:20 | 1h12 | Recover existing UI, verify bindings, save/reopen sizing controls, desktop/feed preflight |
| Dec 7 20:20–21:14 | 54m | First market, bracket, frozen-policy, partial and reversal paper cases |
| Dec 7 21:14–Dec 8 02:22 | 5h08 | Actual amendment/cancellation, OCO/late-ack and native-price-basis findings; regression fixes, SDK compilation, guarded installation, failed-attempt cleanup and repeated paper checks |
| Dec 8 02:22–05:23 | 3h01 | Current v6 qualification pass, detailed below |

These are wall-clock windows from dated receipts, not metered engineering hours.
Earlier compatibility/setup work before the 07:00 run is outside this table.

| Current v6 stage (SGT) | Approximate elapsed | Result / where time went |
| --- | --- | --- |
| 02:22–02:31 | 9m | Install/binding, host startup and flat preflight |
| 02:31–02:40 | 9m | Full native brackets and partial native cancel-replacement passed; same-ID reduction not exercised |
| 02:40–02:52 | 12m | Copy, frozen policy, partial exit, next-episode sizing and reversal passed |
| 02:52–04:20 | 88m | Working-order reconnect, owned Windows confirmation, changed-generation attribution, explicit cancellation/reconciliation and Resume. Largest block; includes diagnostic/guard/UI work and concurrent timing preparation, not an 88-minute broker reconnect |
| 04:21–04:37 | 16m | Opposing overlapping strategies passed; test guards/serialization and source restart/resume handled |
| 04:38–04:47 | 9m | All nine limit/stop/stop-limit enter/amend/withdraw boundaries passed |
| 04:48–04:56 | 8m | Fresh denominator and named bracket passed; retained-history verifier corrected |
| 04:56–05:22 | 26m | Explicit Skip and Join both passed and closed flat. Approximately 13m involved correcting a helper price-format error and restoring SDK observers; further guard/verifier corrections were retained. Final policy restoration stopped at a pre-action source-state guard |

The two-hour installed process observation (02:27–04:27) and the callback
comparison (04:10–05:51 planned stop) overlap these stages and must not be
added to the sequential elapsed total. The callback result is not yet available:
101 exact corresponding decisions and before/after coverage must pass after
flush. The current two-hour run completed with 241 active-desktop samples.

Completed current-build checks also include 1,158 Windows core checks (153
quantity checks included), 978 SDK checks, 147 guards, 12 activation checks,
15 crash boundaries and all six declared synthetic resource gates. These
fixture results have separate scope from installed paper executions.

Remaining work:

1. Restore the temporary explicit-Join deviation allowance from 400 to 4 ticks
   and independently verify the future policy. The attempted reset sent no
   order: it read the source's pre-fill `virtualNet=4` trace. The next 05:22
   completed-bar trace now reports `virtualNet=0`, consistent with the native
   flat census. Refresh the existing settings rather than repeat a trade.
2. Run manual leader-close exclusion, explicitly clean up and attribute the
   retained follower positions, and stop the controlled source: approximately
   10–20 minutes if no new defect appears.
3. Finish the already-running matched callback window. The guarded stop/flush
   is scheduled at 05:51:15 SGT; assess p99 increase against the approved
   1,000 ms limit. No additional two-hour soak is planned for an unchanged build.
4. Final flat/order/command audit, safe qualification-host close, preserve the
   ordinary processes, and publish final evidence/status: approximately
   5–15 minutes after the last necessary capture.

Estimated completion is **06:00–06:15 SGT on December 8**, conditional on the
manual case and complete timing pair passing. A genuine new runtime defect or
missing timing decision would require a revised estimate; this is not a release
promise. Same-ID native reduction and the original fractional chart/broker-average
incident remain explicit coverage limits. Shared Lucid/Rithmic remains read-only;
real-provider order or forced-reconnect certification is outside this pass.

Report evidence root: `revision24-final-v6-20261208/`.
Pause archive: `85ec33ed4808e40278d875b02036d1a92e29d2f3cd48fd0324f9ae6f303e0d8b`.
After issuing this report, resume the remaining authorized checks.

## Original qualification declaration and dated execution log

December 6, 2026. Current candidate: source commit
`1db58d11f132c8753c5f4c23d7b8049ad5b30af6`, production runtime
`AQOrderMirrorRuntime_8d8073e50853.dll`. This record concerns the December 5
sizing update; the sealed December 4 1:1 release is separate evidence.

The user requested market-independent cases first, followed by market-dependent
cases after **December 7, 2026, 07:00 Singapore time**. Times below are Singapore
time unless explicitly UTC. Scheduled time alone is not proof of a functioning
feed: the second phase must first observe fresh quotes and active callbacks.

## Execution boundaries

Use the dedicated paper MultiCharts process and named qualification accounts.
Keep ordinary trading studies, profiles, orders and account state untouched.
The user explicitly selected read-only Lucid/Rithmic observations for this pass;
no real-account orders or forced shared-provider disconnects are included.
Forced Rithmic recovery is outside this pass and would require an isolated
connection. Never reinterpret Paper Trader acceptance as Rithmic certification.

The installed production Function remains unchanged. Any new candidate uses
the separate qualification runtime/Function and a saved pre-upgrade backup.
All charts participating in a test must reference the same candidate runtime.
Verify DLL/source/SDK hashes, stopped switches, account identity and flat
positions before enabling a bounded paper case.

## Cases before the market opens

| Case | Required evidence | Current status |
| --- | --- | --- |
| Historical simulator compatibility | Actual replay; accessible SDK profile/accounts; attributed leader order and follower fill. A panel or historical chart alone is insufficient. | Blocked for current router/harness; no orders sent |
| Installed SDK identity | Compare installed DLL hashes with candidate compile references. | All six installed vendor DLL hashes matched |
| Windows adapter and guards | Current SdkChecks and QualificationGuards executed on installed CLR; no native orders. | Passed: 307 adapter, 147 updated harness guards, 12 activation checks |
| Sizing and recovery fixtures | Complete reducer, quantity checks, durable crash boundaries and quantity workload on Windows; synthetic broker explicitly identified. | Passed: 999 reducer, 152 sizing checks and 15 crash boundaries |
| Installed controls | Copy leader, Fixed and Multiplier; per-route independence, preview, save, close/reopen. No Auto Trading. | Passed on December 7; independent journal and native inventory verified |
| Frozen-policy persistence | Reopen stored pending/open episodes; future edits leave their ratios unchanged. Fixture coverage is distinct from installed broker recovery. | Windows fixture passed; installed broker/UI case pending |
| Scripted order lifecycle | Market/limit/stop/stop-limit, revisions, withdrawals, resting bracket legs, optional exits, partial targets, full exits, reversal and overlapping strategies at unequal follower sizes. | Replay blocked; moved to open-market paper phase |
| Manual and recovery behavior | Exclude leader manual changes/close; explicit missed-entry Join/Skip; affected-follower isolation; working-order reconciliation. | Replay blocked; moved to open-market paper phase |

If replay cannot drive the current router, retain that result and run all other
independent cases. Move only actual-price/fill cases to the open-market paper
phase. Do not weaken attribution or profile guards to obtain a replay pass.

## Cases after the market opens

| Case | Required evidence | Current status |
| --- | --- | --- |
| Fresh-feed preflight | Exact contract and profiles, advancing quote timestamps, active desktop callbacks, flat paper accounts, approved candidate identity. | Passed replacement dated Default-close preflight December 7 at 20:25 SGT; original failed attempt retained |
| Remaining scripted paper cases | Actual SDK order-event chronology and attributed quantities; both follower bracket legs working before target fill; no stranded remainder or duplicate correction. | Failed pending limit amendment; four earlier physical case boundaries recorded, with a bracket OCO attribution issue also found |
| Matched chart latency | Same decision sequence with/without router; p99 callback increase <=1,000 ms under the latest approved policy. Measure order dispatch/acknowledgement separately. | Inconclusive: baseline 101, candidate 100; candidate's 17:44 Chicago decision record missing |
| Two-hour resource observation | At least 7,200 seconds of wall time on the candidate with active observations; CPU, private commit, managed memory, GC, queue/mapping/route growth and coverage gaps recorded. | Completed and verified; standalone settlement component and installed process observations remain distinct |
| Lucid/Rithmic observations | Visible expected accounts/contracts, profile connection-state changes if naturally observed, fresh quotes; no provider-specific order certification without actual scoped order evidence. | Completed 7,200 seconds, accounts stable, no connection transitions; read-only scope |
| Safe close and audit | Stop new entries; reconcile existing paper orders/exposure; disable arming/transmission/AT; archive receipt hashes and verify ordinary process unchanged. | Pending |

A failed gate is an investigation item. An unexecuted case is pending or blocked,
not passed. Resource, latency and provider results retain their exact build and
profile identities. A synthetic resource run does not replace installed chart
or live-feed observations.

## Evidence

Working compatibility receipts are under
`build/vps-qualification/playback-compatibility-20261206/`. These generated local
files are ignored and are not included in a source-only checkout. Final results
will list individual receipt names, hashes and executed/blocked cases here.

### Compatibility result

Standard simulation was entered on a signal-free MNQZ6/Rithmic chart at the
December 4 recorded time, then stopped. Advanced mode explicitly reported
unavailable historical L2. The Standard startup screenshot still showed
**Waiting for detailed data**. Its Simulated Trading Profile was visible in the
UI, but a bounded read-only workspace-zero probe emitted only the ordinary two
Paper Trader profiles. The probe did not finish SDK unsubscribe before its
timeout; those rows are partial evidence, not a successful complete census.
The qualification harness independently requires the exact named paper profile
and accounts, so it would reject this simulation profile. No leader or follower
order was submitted, and replay fills were not qualified. This finding does not
claim that MultiCharts itself cannot trade in historical simulation.

Receipt: `compatibility-result.json`; raw UI/profile receipts and their hashes
are retained in the working evidence directory. Actual-price/fill scenarios
move to the open-market paper phase; standalone Windows cases continue now.

The preflight found that the December 5 local build used a different SDK export
from the VPS. The existing VPS export was independently matched to all six
installed vendor DLL hashes (installed build `30471.400`). A fresh build against
that export completed under `build/vps-qualification/quantity-installed-20261206/`.
The source-derived runtime filename is unchanged, but its DLL hash differs with
its SDK/compiler inputs; candidate evidence must use the new artifact hash.

### Windows fixture results

The current source passed the fresh installed-CLR fixture run: 307 SDK adapter
assertions, 130 qualification guards, 12 production activation controls, 999
reducer/journal checks, 152 quantity-specific checks and all 15 disposable child
process crash boundaries. These cases use synthetic profiles/broker outcomes;
none constructs a live trading object or sends a broker order.

The Windows synthetic quantity workload retained 1,000 mappings and settled
10,000 follower amendments from 1,000 source updates: p99 0.927 ms, maximum
1.896 ms, retained managed-memory delta 237,656 bytes. It excludes disk, native
SDK dispatch and broker time; it is neither installed chart latency nor the
two-hour observation. Process identities and priorities for the paper and
ordinary Live processes were unchanged before and after each fixture batch.

Raw receipts: `windows-adapter.json`, `windows-core.json`,
`windows-recovery-quantity.json`, and `staged-vps-fixtures.json` in the working
evidence directory. The compiled package report is
`build/vps-qualification/quantity-installed-20261206/results.json`.

Before the installed upgrade, the stopped qualification state was saved and
verified: 149 journal/history files, backup manifest SHA-256
`1f247ac058fe5a7cce52f26466f89164dbe8f0030f3912b102150e17738f3a38`. The backup is under the VPS working directory's
`pre-quantity-state/`; the existing version-22 state remains recoverable.

### Installed candidate binding

The qualification Function and all five copied signal sources passed installed
reflection verification against `AQMirrorQualificationRuntime_7ecc735e7491.dll`,
SHA-256 `25b8e253d4052fd6df572c0247ddce60721afffb4ef09296f3e214400fe56b7d`,
runtime MVID `d20cfee3-dfce-4906-9b32-166d1713afe9`. The compiled group at that
verification step had MVID `72976c32-0300-4292-a945-035dc7b28f83`; the platform
can compile a separate group when a workspace loads. The source startup trace
subsequently confirmed the same runtime MVID and versioned DLL path.

Opening a workspace in this installation launches another MultiCharts process.
The first unarmed candidate was PID 14612, start UTC
`2026-12-06T15:58:11.1257708Z`, workspace `QuantityQualificationOne`. An extra
unarmed instance created during workspace activation was closed without saving;
its confirmation prompt was checked before answering No.
Original Live PID 8752 and original paper PID 3468 were preserved.
That temporary candidate was subsequently closed without saving. It is not the
current test process.

The settings control check remains pending: this unarmed chart completed its
historical calculations with `IsRealTimeCalc=False`, then no further source
callbacks were recorded. Repeated guarded Ctrl-click gestures did not expose
the account picker. This is not a successful installed UI result; determine
whether initialization/fresh-feed callbacks restore the control before
accepting save/reopen evidence.

The source's Default callback log does not record ordinary timer callbacks, so
absence of new Default lines alone is not proof that every callback stopped.
After unarmed chart activation, the actual Win32 follower dialog opened; its
initial broker-profile lookup and the settings request remained pending. The
quantity controls rendered, but Save/reopen has not passed. Native window
enumeration is required here: the desktop UI Automation root omitted the owned
WinForms dialogs, and their child controls were reported as generic panes.

The standalone two-hour job is registered for **December 7, 07:00 SGT**
(`2026-12-06T23:00:00Z`), task `AQ-Mirror-Quantity-TwoHours-20261207`. Its scope
is the exact current Windows fixture's synthetic settlement/retirement law,
including 990 acknowledged resting tickets and repeated round trips. It does
not substitute for live-feed latency or broker execution. The saved registration
receipt is `scheduled-two-hours.json`. Its output directory is `two-hours/`
under the VPS working evidence directory; completion still requires the terminal
7,200-second receipt and local verification.

### Extended market-independent resource cases

| Current Windows synthetic case | Measured result |
| --- | --- |
| Idle, 1,000 acknowledged mappings, 10 seconds | 0.156% of one core; zero idle growth and zero dispatches |
| Real journal, 100 source changes/s, 10 seconds | Reducer p99 0.750 ms; durability p99 63.061 ms; 2.328% of one core; no undrained changes |
| Mixed sustained, 100 changes/s, 40 seconds | Reducer p99 0.821 ms; dispatch p99 70.366 ms; CPU 5.220%; 1,000 settled tickets, no pending commands or paused routes |
| Mixed burst, 1,000 changes/s, 10 seconds plus drain | All settled; dispatch p99 3,280.603 ms, outside sustained envelope; CPU 17.382% |
| Process-scoped CLR trace | 67 observed GC suspensions; p99/max 8.9707 ms; no dropped trace events accepted by the script |
| Traced workload private commit | Upper-bound active increase 27,852,800 bytes, below 64 MiB |

The GC archive and every member hash were verified locally. Receipts:
`windows-idle.json`, `windows-journal.json`, `windows-sustained.json`,
`windows-burst.json`, `gc-result.json`, `gc-archive.json`,
`gc-evidence.zip`, and `verified-gc-private-commit.json`. These are standalone
synthetic results and do not certify installed callbacks or Rithmic execution.

The full predeclared Normal-priority series subsequently completed, including
the required one-minute idle run. All six resource gates in
`verify_multicharts_resource_measurements.py` passed against the exact fixture
and saved GC trace. The first declared sustained run is used; the second remains
visible as a repetition, not a replacement selected for its result.

| Full Normal-priority case | Result |
| --- | --- |
| Idle, 60.051 seconds | CPU 0.104% of one core; 960 timers; zero dispatches; 17,567,744-byte private increase after mapping; idle private delta -94,208 bytes |
| First sustained run, 4,000 changes at 100/s | CPU 4.636%; reducer p99 0.424 ms; dispatch p99 63.207 ms; all 39,800 amendments, 100 cancellations and 100 follower fills accounted for; no pending commands or paused routes |
| Second declared sustained run | CPU 4.946%; reducer p99 0.468 ms; dispatch p99 62.706 ms; same complete settlement |
| Burst, 10,000 changes at 1,000/s | All 99,800 amendments settled; dispatch p99 3,115.165 ms; CPU 21.888%, outside the sustained envelope |

Receipts: `normal-resource-plan.json`, `started-normal-resource-series.json`,
`normal-resource-series-complete.json`, the three `normal-*-measurement.json`
wrappers, and `verified-resource-gates.json`. The wrappers retain the complete
four-run series and the raw Windows receipt checksum; they do not alter measured
output. GC priority remains explicitly BelowNormal in the saved trace.

### Bounded partial exits and observer startup

The controlled test source now accepts a bracket quantity smaller than its
initial position. A two-contract tranche against a four-contract leader retires
after those two contracts exit; it must not submit that tranche again against
the remaining position. Full-position brackets retain their prior behavior.
This is a qualification-harness change, not a production router change, and does
not add mandatory SL/TP orders.

The updated harness passed 147 guards on the installed Windows CLR, including
partial-fill retirement, full-bracket decrement and invalid growth rejection.
The source and all five copied signals passed installed binding verification
against `AQMirrorQualificationRuntime_e4c40cc0d4fe.dll`, SHA-256
`5939005ebb1d773834176e990c0f8c6fc845b434afd2b75edfd7d5fb7d1fa7ae`, runtime
MVID `1e4c573a-8b89-4a0b-a01e-c93138b00dd9`. The production router source and
`CoreLoad.exe` are byte-identical to the preceding build, so the scheduled
resource component retains its exact executable identity. Receipts:
`verified-partial-bindings.json`, `windows-partial-guards.json`, and
`installed-partial-source.json`. The build report is
`build/vps-qualification/quantity-partial-harness-20261207/results.json`.

The installed SDK observer queried the native symbol catalogue during StartCalc
and raised a NullReferenceException before live context was available. Its
test-only startup now defers instrument binding until a real-time Default
callback; no command is admitted before binding. The old observer source was
preserved. Its refreshed source SHA-256 is
`62e5649466d10f9fdb65db3c3327fa46c4f4ed487cd2146c6f54c1bf749b7886`.
The focused rebuild and 63 capture checks passed. Live startup and event capture
still require installed verification after fresh callbacks.

The final prepared matrix uses unique source-chart positions for guarded chart
selection; all nine charts are saved with Auto Trading off and all arming and
transmission inputs false. The earlier matrix export added a UTF-8 BOM and was
rejected as an unrecognized file format, without activating charts. The
corrected `QuantityQualificationMatrix2.wsp` preserves the original encoding;
SHA-256 `ac5bd9f2cdae2fd7d63b1f238b088eb88e4af29af5b6a6c8d80b87f8755a421a`.
Its declaration is `matrix2-workspace-manifest.json`. Successful loading is
recorded in `matrix2-census.json` and `matrix2-source-state.json`: PID 7236,
start UTC `2026-12-06T17:13:21.4716445Z`. Its loaded compiled group MVID is
`43678225-08a9-4fa9-8895-1f62cabdc676`; the current runtime remains the pinned
`e4c40cc0d4fe` binary above. `verified-matrix2-bindings.json` confirms the source
and all five copied signal bindings after the final load.

The declared live timing window is 07:05–08:45 SGT, 101 corresponding completed
one-minute decisions, with total primary callback p99 increase at most 1,000 ms.
Both charts use an impossible entry window and cannot create a strategy entry.
Functional order cases run after both timing charts stop, avoiding shared paper
account exposure confounding native chart synchronization. Both timing charts
were activated without enabling qualification transmission or any controlled
test source. Their activation receipts are `matrix2-baseline-enabled.json` and
`matrix2-candidate-confirmed.json`. Fresh-feed coverage and actual picker
membership still require verification: the stopped-market inventory request
remained pending and its dialog was cancelled without changes.

Two additional Windows tasks are registered for 07:00 SGT:

- `AQ-Mirror-Installed-Observation-20261207`: 7,200 seconds of read-only process
  and CLR counters for the test process, original paper process, ordinary Live
  process and shared StudyServer. It records CPU, private commit, managed heap,
  allocations, GC collection counts, handles, threads and desktop connection
  coverage every 30 seconds. GC counters are not a pause-duration histogram.
- `AQ-Mirror-Quantity-TimingHost-20261207`: paired timing host counters through
  09:02 SGT. It matches only test-process priority to the unchanged Live Normal
  priority, then restores its original BelowNormal priority with a receipt.

Readbacks: `scheduled-installed-observations.json` and
`scheduled-installed-observation-v2-verified.json`. The resource sampler's
five-second smoke passed with two samples and four correctly identified CLR
instances (`installed-host-smoke-v2.json`); this is not two-hour evidence.
The native frontend hosts its own CLR, so StudyServer-only counters would have
missed its managed heap. Each process remains separately identified; total
process growth cannot be described as isolated incremental router allocation.
Scheduling these jobs does not pass fresh-feed, latency, fill or provider gates.

The unarmed controlled Source A was also activated for diagnostics with
qualification transmission still false. `sourceA-unarmed-enabled.json` records
its activation. A one-time read-only preflight is scheduled for 07:03 SGT
(`AQ-Mirror-FreshFeed-20261207`): it requires a real-time callback, a recent
dated chart bar, the expected source identity and stopped arming switch, then
requests Report and saves the current route snapshot. It cannot issue an order.
Its readback is `scheduled-fresh-preflight.json`. Timing interval endpoints
refer to **bar timestamps**; retain a completed decision after the 08:45 bar
before stopping the comparison, approximately 08:48 SGT with uninterrupted feed.

### Predeclared installed sizing examples

The working declaration `planned-installed-cases.json` contains nine case groups.
These are planned expectations, not measured results. Counts below are whole
contracts and are independent expected outcomes to compare with actual SDK
events, fresh inventory and trade-owned ledgers.

| Case | Expected observation |
| --- | --- |
| Copy leader; optional exits | Leader 2, followers 2/2; explicit full close returns all to zero without requiring SL/TP |
| Unequal resting bracket | Leader 4, fixed follower 1, 0.5× follower 2; both exits working before target execution |
| Partial exit and future edits | Leader 4, followers 3/2; a two-contract leader partial exits followers 1/1, leaving 2/1. Future settings edits do not resize this episode |
| New episode and reversal | New leader 2 maps to followers 1/3 under the newly saved settings; reversal to leader -1 ends followers -1/-1 |
| Limit, stop and stop-limit revisions | Initial 4 maps to 1/2; pending reduction to 2 maps to 0/1 under captured ratios. Zero gets no order; withdrawal leaves no working generation |
| Opposing sources on one follower | Logical follower +1 and -2 produce account net -1; closing the first logical trade changes net to -2, then the second returns it to zero |
| Native exits | Native SL/TP ownership and full exits at 4 versus 1/2, with no stranded quantity |
| Working paper reconnect | Preserve sizing and complete physical identities; isolate ambiguous rebuilt fingerprints, with no blind order replay |
| Recovery and manual exclusion | Explicit missed-entry Join/Skip, affected-follower isolation, no follower action caused by a manual leader close |

Stop the earlier Source A before enabling the two overlapping sources: each
primary account must have only its intended active chart during that case.
Do not confuse account net with the quantity belonging to one logical trade.
No shared Rithmic reconnect or real-account order is part of this declaration.

A fresh private-consumer inventory witness passed and disposed cleanly before
opening: three qualification accounts, 348 historical orders, zero working or
emulated orders and zero positions. Receipts `inventory-smoke.json`,
`inventory-smoke-data.json`, and `verified-inventory-smoke.json`. It reads actual
positions independently rather than treating the last order-event Net value as
a fresh position query. Its binary SHA-256 is
`43d54733ba66d4d3e0428bdc8a68a165cf3feeabde81ee98ccfa7220af3ea53d`.

### Provider availability and read-only observation

The pre-market SDK census observed connected AQ qualification Paper Trader,
ordinary Paper Trader, and Rithmic profiles, with two Rithmic accounts visible.
The qualification and ordinary Paper Trader native counts were zero for active
orders, open positions and locally emulated orders. The bounded study-key probe
enumerated all three profile rows, then exceeded its SDK unsubscribe deadline;
the saved rows are observations, not a successful probe shutdown. Receipt:
`broker-profile-census-before-market.json`.

A separate observer using the public SDK consumer completed a five-second smoke
and disposed cleanly: exit 0, nine profile rows, zero connection notifications.
Receipt `profile-observer2-smoke.json`; binary SHA-256
`9e01014410dfb593644dafd58e183fcacf977fe68cf2bc62942ea08393bb58d2`.
Task `AQ-Mirror-Provider-Observation-20261207` is registered for 07:00 SGT,
7,200 seconds, with minute inventory snapshots and local SDK connection
notifications. It makes no account/symbol selection, connection request, order
command or collection-filter change. A notification is not automatically a
state transition; initial/repeated connected states must not count as recovery.

The Rithmic profile is shared with the ordinary Live workspace. Forced Rithmic
disconnect/reconnect and broker-specific order/rejection tests remain outside
this read-only case. The user confirmed read-only use of this shared connection;
an isolated connection is not part of this pass. Fresh chart callbacks measure
installed strategy timing, not exchange-to-VPS network latency: the relevant SDK
quote interface supplies no exchange timestamp. Preserve that distinction.

## December 7 completed observations and remaining execution

The following results supersede the scheduled/pending descriptions above for
those specific observations. They do not pass the unexecuted quantity cases.
All four scheduled observation jobs completed with exit 0; the test process's
temporary Normal priority was restored to BelowNormal at 09:02:05 SGT. The
ordinary Live process retained its original identity and Normal priority.

### Two-hour results: 07:00–09:00 SGT

| Observation | Measured result | Limit of the evidence |
| --- | --- | --- |
| Standalone journal/retirement workload | 7,200.02 seconds, 121 samples, 1,200 settled ledgers, 990 hot tickets; first/last-quarter private-memory medians both 33,308,672 bytes; final post-warmup delta -393,216 bytes | Synthetic broker; real journal/retirement component, not installed SDK order load |
| Installed process and CLR counters | 7,200.70 seconds, 242 samples, longest gap 30.61 seconds; all sampled desktop states Active and all four pinned processes/CLR instances preserved | Whole-process measurements include charts and qualification instrumentation; no isolated router allocation or GC pause histogram |
| Qualification process memory/handles | Private bytes 356,696,064 → 359,870,464, peak 363,298,816; handles 2,299 → 2,177 | Observation on PID 7236, not the later functional process |
| Read-only profile availability | 7,200.04 seconds, 369 rows, 123 per profile; stable account sets of 3 qualification, 2 ordinary Paper Trader and 2 Rithmic accounts; clean observer disposal | All profiles remained Connected; zero notifications/transitions, so no reconnect recovery was observed |

The separately recorded matched-window host counters covered 201 intervals:
24.93% guest CPU across four cores and 42.73% of one core for the complete
qualification process. The latter includes nine charts, timers and synchronous
test logging; it is not the router's incremental CPU cost. The separate bounded
synthetic load measurements above retain their own scope.

Verified receipts: `verified-two-hours.json`,
`verified-installed-observations.json`, `timing/verified-host-load.json`, and
`soak-error-file.json`. The actual native workload error file was separately
downloaded and verified empty; an omitted archive member was not reconstructed.
The completed observation archive SHA-256 is
`c7a4416e8ff0455ab0d31c1ef6c1e0d778c1f23a05d3de11c0c773f7ab16722f`.
Use the transfer receipt as the authoritative archive identity.

### Matched callback comparison: inconclusive

The original declaration required 101 corresponding one-minute decisions from
07:05 through 08:45 SGT. Baseline captured all 101; candidate captured 100,
missing the 07:44 SGT bar (`2026-12-06T17:44:00` chart/Chicago time). The strict
comparison rejected differing membership. The 100 common rows had diagnostic
p99 values of 2.3964 ms baseline and 2.0803 ms candidate. Those values do not
turn the incomplete interval into a passing comparison. The approved limit
remains a p99 increase of at most 1,000 ms; coverage was not relaxed.

Auto Trading was stopped on both temporary timing charts, then those charts
were closed to flush their traces; stopping Auto Trading alone did not flush
the callback collector. The original saved workspace was preserved unchanged.
The raw trace archive SHA-256 is
`758c4dbd8ca6e2ae39df7a71d174e2a683bc83d043cb6f307f8d15d586c99303`.
Receipts: `timing/paired-coverage-failure.json`, the unchanged declaration in
`timing/manifest.json`, and `paired-traces.zip`.

An executable local regression subsequently demonstrated that a synchronous
nested callback can clear the generated wrapper's outer decision flag. The
measurement-only generator now saves/restores that flag for every invocation,
including excluded callbacks and exception paths. The same executable cases
fail with the original wrapper and pass with the correction, for both ordinary
and optional phase instrumentation. The 65 focused capture/instrumentation
checks passed. A fresh build also compiled the wrappers and all five copied
signals against the exported VPS SDK. These local checks neither prove the
cause of the installed missing row nor replace a new complete matched run.
The correction has **not** been deployed on the VPS.

Reproduce the focused local regression with:

```sh
.venv/bin/python -m pytest -q tests/test_multicharts_callback_instrumentation.py tests/test_multicharts_capture.py
```

Local receipts: `callback-reentry-regression.json`,
`callback-reentry-before-fix.txt`, and
`build/vps-qualification/callback-reentry-harness-20261207/results.json`.
The production router implementation is unchanged by this measurement fix.

### Functional setup, not an executed quantity case

The source's dated Default-close logging correction was compiled and its source
plus all five copied signals were verified against the same qualification
runtime MVID `1e4c573a-8b89-4a0b-a01e-c93138b00dd9`. The refreshed source
SHA-256 is `23cad4ef09e48747ecd0c42685c60fe90f865a68d80927c3f7cb3b7defa638b1`.
Receipt: `verified-date-bindings.json`. The original failed fresh-feed preflight
is retained; a replacement preflight has not passed.

Inspection found that the saved observer inputs all used the placeholder label
`InactiveSource`. Actual journal prefixes prove that their live contract
binding did occur with Realtime-History Matching still enabled; the earlier
hypothesis that this setting prevented binding is unsupported. That setting
was left unchanged. Only old SDK inboxes with exact matching durable claims
were archived. No unclaimed command was discarded or retried.

After a fresh inventory proved flat accounts and zero active/emulated orders,
PID 7236 was closed without saving workspace changes. A corrected copy,
`QuantityFunctionalDec07.wsp`, was loaded in a separate functional cohort:

- Workspace SHA-256:
  `dd767731ce2b51fb60827905716c1f33521accd95207fece8de963ce071e108d`.
- PID 13020, start UTC `2026-12-07T01:30:03.9580329Z`.
- All nine saved Auto Trading switches and activation-on-load switches off.
  The three controlled sources' arming/transmission inputs and SDK followers'
  arming inputs are prepared true; SDK leader observer remains unarmed.
  No order command inbox was present at load.
- Three distinct `SdkSource`, `SdkA` and `SdkB` journals each contain a start
  and completed baseline on the correct account, process and MNQZ6 contract.
- Initial native inventory at 09:32:52 SGT: flat accounts, zero active/emulated
  orders, 348 historical orders unchanged. No new trade was submitted.

Receipts: `functional-host.json`, `functional-workspace-manifest.json`,
`archived-claimed-sdk-inboxes.json`, `functional-initial.json`,
`functional-initial-inventory-receipt.json`, and
`functional-initial-inventory.json`. Capture helpers and the independent native
inventory witness are separately pinned to this new process identity. They do
not relabel the completed observations as belonging to the new cohort.

The settings-open action timed out. Do not repeat it blindly: inspect the
existing task result and native windows first. The picker uses an em dash in
its title; the original exact hyphen match was incorrect. The current settings
dialog/result could not be read back before SSH became inaccessible. A later
06:14 UTC connection probe and its retry also timed out. Consequently the nine
installed case groups, quantity UI Save/reopen, replacement preflight and final
safe-close audit remain unexecuted or incomplete. No live-readiness claim is
made. The last confirmed trading state was Auto Trading off with flat test
accounts; a fresh native inventory and switch readback are required when access
returns. The functional workspace may still be open. No shared Rithmic
disconnect, real-broker order, production Function update, commit or push was
performed in this qualification pass.

### Wi-Fi recovery and installed settings result: December 7, 19:08–19:29 SGT

SSH access worked again after the Mac returned to Wi-Fi. The original Live,
paper, StudyServer and functional test process identities were preserved.
Windows still reported session 2 as disconnected, so order-entry cases were
not enabled. The current compiled study group is MVID
`6d0feb55-f1a6-4178-8341-484d7bf3aa9a`; independent verification again matched
the source and all five copied signals to the unchanged approved qualification
runtime. Receipt: `verified-functional-bindings.json`.

The existing settings dialog was minimized. It was restored and operated using
bounded native control messages in its own Windows session, without keyboard
or mouse input on the Mac. The following actual installed case completed with
Auto Trading off:

1. Saved **Fixed initial quantity 1** on follower A and **Multiplier 0.500**
   on follower B, independently for the selected Source A strategy.
2. Closed and reopened the dialog. Selecting A restored Fixed/1; selecting B
   restored Multiplier/0.500, with the correct input enabled in each case.
3. Independently read the durable router journal and verified the literal
   quantity policies, unchanged correction settings and unchanged other state.
4. Saved **Copy leader** on both routes, verified persistence again, then
   closed both settings and picker dialogs without changing follower membership.

The independent verifier checked journal sequences 8343 → 8345 → 8347,
unchanged SDK event prefixes, zero broker commands and unchanged state outside
the two selected policies across all 51 retained routes. Fresh native inventory
at 19:28:37 SGT showed flat accounts, zero active/emulated orders and the same
348 historical orders. No new paper trade was submitted. The source's latest
runtime record also showed Auto Trading off, virtual position zero and zero
open lots. Changing the inactive multiplier field is not required when returning
to Copy leader; its retained value is ignored in that mode.

Receipts: `quantity-ui-cases-declaration.json`,
`quantity-ui-saved-v2-native.json`, `quantity-ui-reopened-native.json`,
`quantity-ui-copy-restored-native.json`, `quantity-ui-closed.json`,
`quantity-ui-saved.json`, `quantity-ui-final.json`, their fresh inventory
receipts and `verified-installed-quantity-ui.json`. Reproduce the evidence check:

```sh
.venv/bin/python build/vps-qualification/playback-compatibility-20261206/verify_installed_quantity_ui.py
```

These ignored working artifacts are local/VPS evidence, not files distributed
by a source-only checkout. This case qualifies installed configuration and
persistence, not unequal-size order execution. The nine order case groups,
fresh active-source preflight and complete matched timing rerun remain pending.
The next order test requires the Windows App desktop to reconnect and remain
idle; the workflow has not bypassed that activation guard.

A supplementary current whole-process counter snapshot was retained at
19:28:55 SGT after the long access interruption: functional process private
bytes 2,313,510,912, working set 148,135,936, managed heap 91,514,768 and managed
commit 98,140,160. This later point is not the earlier two-hour cohort and
does not isolate router allocation from native chart/platform memory. Preserve
it when reviewing resource use; do not describe it as an incremental router
measurement or a new stability pass. Receipt: `wifi-restored-clr-resources.json`.

### Active paper execution: December 7, from 20:20 SGT

After the user reconnected Windows App, session 2 was confirmed active. Only
Source A Auto Trading was enabled in the isolated paper process. Its native
confirmation named the exact qualification profile/account; both reconciled
follower routes were explicitly resumed. The replacement preflight passed at
20:25:30 SGT with a dated current Default-close callback, correct switches,
exact runtime identity, flat inventory and no unsettled command. Receipt:
`functional-ready-preflight-receipt.json`.

The first actual case passed both independently declared boundaries. Market
buy 2 filled on the leader and both Copy-leader followers; a strategy-authored
full close then filled 2 on each account. At 20:40:19 SGT all three accounts
were flat with zero active/emulated orders and zero router commands; the
historical native order count advanced from 348 to 354. No SL/TP was required
or introduced. Receipts: `verified-case1-entered.json`,
`verified-case1-flat.json`, `case1-entered.json`, `case1-flat.json`, and their
separately captured native inventory receipts. Raw archive SHA-256 values:

- Entry: `88ab1b43209a5a739b440505a4b99664ac27da82a53b208bc48b5878f759bdec`.
- Flat: `07ee8438869df7fa8c0c23f697604fb370d3ecdddd0bd205e75c497cde25b1e2`.

The installed older SDK observer stamps process/thread on its start and control
records but omits both fields on order notifications. Its exact source hash
`62e5649466d10f9fdb65db3c3327fa46c4f4ed487cd2146c6f54c1bf749b7886`
was independently verified on the pinned host. A strict validator now accepts
that known order-only omission within the stamped, completed account/contract
cohort; foreign process IDs, unstamped controls or incomplete baselines reject.
Raw rows are never rewritten. Twelve focused validator checks passed. The
observer source also now stamps order records for future deployments; that
logging correction has not been installed into this running cohort.

The bracket case is next: future policies were saved through the installed UI
as Fixed 1 for A and Multiplier 0.500 for B. This UI step alone is not an order
case pass. The router policies and flat native census must independently match
before publishing the next bounded source command. All remaining groups,
complete matched latency and final safe-close audit remain required.

At 20:53:36 SGT the unequal named-bracket case also completed successfully.
The leader's 4-contract entry mapped to Fixed 1 on A and Multiplier 0.500 → 2
on B, with the exact ratios captured in the durable ledger. A fresh native
census and SDK chronology independently verified all **six** acknowledged
working exit legs before any target execution: a stop and limit on each
account, priced from the observed current entry reference, quantities 4/1/2
and GTC. A subsequent strategy-authored target amendment filled exactly those
quantities; all sibling stops cancelled without fills. No additional market
correction was needed, no remainder or working/emulated order remained, and
router commands were zero. Historical order count 363 includes the same exit
generations, which were amended in place.

Receipts: `verified-case2-entered.json`, `verified-case2-working.json`,
`verified-case2-brackets-complete.json`, `case2-entered-settled.json`,
`case2-brackets-working.json`, `case2-flat.json` and their independent native
inventory receipts. An earlier capture named `case2-entered` preceded the
next-minute source decision and correctly showed flat accounts; it is retained
as a pre-fill observation, not a passed entry boundary. A first entry-publisher
attempt was refused before publication because the helper treated an empty
position sum as null; the fresh saved census proved flat and the guard now
converts that empty sum to zero. No uncertain broker command was retried.

The observer stamping correction compiled successfully against the exact VPS
SDK export (`build/vps-qualification/sdk-observer-stamping-20261207/result.json`),
and all 77 focused capture, nested-callback and host-context checks passed.
This logging change remains undeployed in the running functional cohort.

The third group passed at 21:02 SGT: entry 4/3/2; installed future-policy
edit to Fixed 1 and Multiplier 1.500 with **no native order event or change to
held exposure/ratios**; partial target fills 2/1/1 leaving 2/2/1; a following
ordinary strategy decision without any repeat tranche; and strategy full close
of the actual remainder to flat. The held episodes retained Fixed 3/4 and
Multiplier 500/1000 despite the future-setting edit. Native working/emulated
orders and router commands were zero at final capture. Receipts:
`verified-case3-entered.json`, `verified-case3-future-edit.json`,
`verified-case3-partial.json`, `verified-case3-partial-retired.json`,
`verified-case3-flat.json`, and the corresponding stage/native inventory files.
Later boundaries collect the same checksummed SDK/router prefixes and fresh
private native census in one read-only desktop task, reducing transport trips;
they additionally save the actual source TSV prefix. No verification threshold
or physical attribution rule changed.

The fourth group passed at 21:08 SGT. A **new** leader entry of 2 adopted the
edited future policies, giving follower A 1 and follower B 3. A strategy reversal
closed the old allocations and opened newly sized short episodes of -1/-1/-1.
A strategy full close then flattened all accounts; native working/emulated
orders and router commands were zero. The verifier checked fresh physical
positions, every cumulative fill change, complete native generation fingerprints
and the separately captured new episode policies. Receipts:
`verified-case4-entered.json`, `verified-case4-reversed.json`,
`verified-case4-flat.json` and the corresponding actual stage/native inventories.
Four of nine groups are complete; priced revisions, overlapping sources, native
exits, dedicated-paper working reconnect and missed/manual cases remain.

### December 7, 21:14 SGT: pending-limit amendment failed

**The installed candidate has not passed qualification.** Initial pending limits
were acknowledged at leader/A/B quantities 4/1/2 and limit 25,654.25. A committed
strategy amendment requested leader quantity 2 and limit 25,654.00; frozen sizing
required follower working quantities 0/1. MultiCharts cancelled old leader ID 430
and acknowledged the replacement as ID 433. Both followers instead retained
the old orders (A ID 432 quantity 1, B ID 431 quantity 2) at the old price. Both
trade ledgers reported `Leader changed outside its authored revision`. The
predeclared verifier rejected the boundary. No trade filled in this scenario.

The exact SDK order chronology spans separate notifications: old cancellation
and new PreSubmitted at 21:14:00.989, replacement Submitted at 21:14:01.326.
The reducer rejected the first cancellation before the new physical acceptance
was available. A separate offline replay of the immutable journal located the
first external flags at sequences 8573/8574, after committed revision 8572.
This is an implementation failure, not a changed acceptance criterion.

A source Withdraw was explicitly published and claimed. Each of the two
independently identified, unfilled follower limits was then cancelled through
the existing guarded paper SDK driver, after a fresh exact-account/contract/ID/
quantity/price check. Cleanup capture `case5-cleanup-cancelled.json` verified
all three accounts flat, zero active/emulated orders and zero router commands.
Its raw archive SHA-256 is
`7ff759e9f3f2724629d19b03b2d47b1d667ded5d2a76ba725b5a8757e91c9297`.
No journal/history was reset or deleted. The native Source A Stop auto trading
confirmation was accepted at 21:26:47; subsequent dated source readback at
21:33:20 confirmed Auto Trading false and inactive-source observation.

Receipts: `failed-case5-limit-resize.json`, `case5-limit-working.json`,
`case5-limit-resized.json`, `case5-cleanup-withdraw-published.json`,
`case5-cleanup-followers-published.json`, `case5-cleanup-cancelled.json`,
`case5-stop-confirmed.json` and `case5-stopped-context-after-confirm.json`.
The refused amendment verifier is not listed as a pass.

The local cancellation fix reuses the existing durable bounded attribution
wait. A committed changed priced slot can wait for the replacement's actual
matching acknowledgement; cancellation alone never changes a follower. If no
replacement is acknowledged by the deadline, the episode requires review.
No new polling thread, worker or queue is added. The new executable regression
fails on the original code and passes 66 checks with the local correction,
covering all three priced kinds, Fixed and Multiplier sizes, both event delivery
orders, durable replay and cancellation with no replacement. It is **not yet
installed or paper-qualified**. Receipts are in
`build/vps-qualification/case5-authored-revision-investigation-20261207/`.

Offline review also found that the earlier bracket's correct physical fills
were followed by a terminal attribution flag at journal sequences 8436/8437.
The primary's partial target execution automatically reduced its sibling stop
from 4 to 1 before cancelling it, with the same actual OCO group. The installed named
order path did not prove that reduction. Consequently, the earlier physical
bracket result does **not** establish healthy post-fill attribution.

The local candidate now retains acknowledged authored terms separately from
actual accepted quantities and accounts for reductions using mapped peer-fill
credit in the same physical OCO group. Credit cannot be reused; price, group
and ownership changes still require attribution. The existing bounded inbox
handles notifications delivered before their peer fills. Full-position exits
cover each follower's owned remainder; partial OCO alternatives share their
tranche allocation. No mandatory protective order is introduced.

### December 7, 22:15 SGT: corrected candidate Windows fixtures

The corrected candidate passed **1,140 reducer/journal checks on the actual
Windows CLR**, plus 307 SDK adapter checks, 147 qualification guards and 12
activation checks. These are synthetic fixtures, with no native broker orders.
Local routing checks passed 181. All five copied signal adapters and the
qualification runtime compile against the six hash-matched installed SDK DLLs.
Receipts: `revision24-windows-core.json`, `revision24-windows-adapter.json`,
`revision24-fixtures-staged.json`; compiled package:
`build/vps-qualification/source-oco-and-replacement-fixes-v3-20261207/`.

This candidate writes state format **24** and reads formats 1–24. Immutable
version-22 and version-23 fixtures remain covered. It is **not yet installed
or paper-qualified**. Back up the complete stopped state before migration;
older binaries require that backup for rollback. Named-bracket and priced-order
cases must be repeated, followed by remaining paper groups, a complete matched
latency comparison and final-build two-hour observation. Earlier observations
retain their original build identity.

At 22:18 SGT the stopped qualification journal and settled history were saved
and verified: **193 files**, manifest SHA-256
`13e74bb20996f18cfeca9c240fa4b992c1e0c98420dc5383a18ba8da0df29c09`,
VPS `pre-revision24-state/`. The previous functional cohort was closed after a
fresh independent all-flat/zero-working-order census and Auto Trading false
readback. Only exactly claimed inbox commands were archived. At 22:19 SGT the
qualification sources and immutable runtime
`AQMirrorQualificationRuntime_a08430f37655.dll` were staged, DLL SHA-256
`0dfb94eb00f9a0deb1af41615952541c44afb88c1379edee70e12e8e0a935cbe`.
Compiler reference update and fresh chart binding are still required; staging
is not a paper-test pass. The ordinary production Function is unchanged.

### December 7, 22:28 SGT: native startup failure

All five copied adapters and the controlled source passed final installed
binding checks against the corrected runtime, MVID
`2785c5d6-67fc-4229-b4b4-87034f02ea66`. The new nine-chart workspace nevertheless
raised a **native access violation in OLEAUT32.dll** during stopped startup.
Its process was 14052, started 14:28:13 UTC; the error timestamp was
14:28:29 UTC. No controlled order had been submitted and all Auto Trading
switches were off. The cause is unconfirmed; this is not a qualified host run.

A fresh independent census found all three accounts flat, zero native working
or emulated orders and zero router commands. All three SDK journals passed the
strict current host-stamp verifier without the historical omission exemption.
Raw archive SHA-256:
`03ebd8006fb19cd15dd00f9c9b9d9b9cc628fd87f781a630990d921f5b842690`.
The faulted workspace was closed without saving at 22:32 SGT. The original
Live, ordinary paper and StudyServer process identities were unchanged.
Receipts: `revision24-app-error.json`, `revision24-error-diagnostics.json`,
`revision24-faulted-closed.json`; capture in `revision24-20261207/startup-error-flat.json`.

The next startup attempt uses the same compiled candidate with four charts:
three account witnesses on one chart and controlled sources A, B and Overlap
on three charts. Unrelated and timing charts were omitted from this functional
workspace. Timing qualification remains a separate required case. This reduces
startup complexity; it does not establish the cause or cure of the native fault
and does not relax an acceptance requirement.

### December 7, 22:39 SGT: qualification setup correction

Source A had been prepared with `MultiAccountMirrorPreview=false`. This was a
test-workspace mistake: the dedicated qualification runtime requires its
isolated preview-mode path and uses **`QualificationTransmit` independently**
for authorized paper orders. Its existing guard therefore stopped Source A
before registration; B and Overlap remained inactive and responsive. This
configuration does not qualify any order case. The earlier native OLE fault
is still not causally explained by a native stack trace.

The smaller startup's intervening dialog was explicitly a **previous-session**
error-report notice; it was dismissed using **Don't Send**, with no report sent
externally. It was not evidence of a second native crash. The smaller workspace
subsequently loaded. A fresh census again confirmed all accounts flat, zero
working/emulated orders and zero router commands. Archive SHA-256:
`1d87898774454e949dd5ec7c6bbfac2f05c3ba6df104c7459b482534ee8979fd`.
It was closed without saving at 22:40 SGT; ordinary process identities/priorities
were unchanged.

The corrected four-chart workspace asserts all AT/activation switches false
and preview true for all three controlled sources before export. Transmission
still requires the independent arming/qualification input, active primary
Auto Trading and a uniquely claimed explicit command. The binary candidate is
unchanged. Its separate synthetic two-hour settlement observation began at
22:33:55 SGT; a running task is not yet a completed observation or installed
chart evidence.

### December 7, 22:54 SGT: corrected pending-limit amendment passed

The corrected four-chart cohort (PID 6200, start 14:41:25.8453745 UTC) has
advancing callbacks. Its source startup trace binds the exact corrected runtime
MVID and all three SDK witnesses pass strict PID stamping. Only Source A is
Auto Trading on, with LEADER as primary and A+B selected. Settings were saved
through the installed UI: A Fixed 1; B Multiplier 0.500. A fresh independent
census confirmed flat accounts, no working orders and no queued commands.

The resting buy limits were acknowledged at leader/A/B sizes **4/1/2**, price
25,544.00. The strategy then amended the leader to **2** at **25,543.75**. Its
physical broker ID changed **434 → 437**. The router correctly cancelled A
(no zero-quantity order), and amended B's existing ID 435 to **1** at the new
price. Both trade ledgers retained the original sizing denominator and stayed
healthy, with no External/Detached/AwaitingJoin/Correcting flags. All accounts
remained flat; no existing or new order filled, and no market correction was
submitted. This is the direct installed retest of the earlier failed amendment.

Receipts under `revision24-corrected-20261207/`:
`verified-limit-working.json`, `verified-limit-amended.json`, with immutable
source/SDK/router prefixes and native generation fingerprints. Working archive
SHA-256 `301c5ed3f714d9ca3a2e3702764b0a880894e708c7e9c97707e699fefb14f16d`;
amendment archive SHA-256
`087cbc673441ddc860254763ec4c12ec29e579d1151c6fccd75f7f8c6a6bb6b1`.
The final withdrawal and other priced kinds still require verification.

### December 7, 22:57 SGT: withdrawal lifecycle gate failed

The limit withdrawal physically succeeded: all accounts flat, no working or
emulated orders, no queued commands. Its predeclared verifier nevertheless
rejected the boundary because both never-filled sizing episodes remained
nonterminal. `CurrentEpisode` would therefore retain the first quantity's
denominator for a later entry. The physical amendment pass remains valid;
the complete priced lifecycle has **not** passed. Raw withdrawal archive
SHA-256 `05984015ae738811ddab7121f7244949af36a48e7354e43f8f07629cd2ff39bd`.
Receipt: `revision24-corrected-20261207/failed-limit-withdrawn.txt`.

The shell runner lacked fail-fast handling and published the next bounded
stop case after that verifier failed. This was a test-runner mistake. Its own
native preflight still proved flat accounts and zero working orders, and its
authorized stop sizes were 4/1/2 at 27,544.00. No fills occurred. A controlled
strategy Withdraw was published and claimed at 23:01 SGT, and an independent
census verified flat accounts, zero working/emulated orders and zero commands.
Cleanup archive SHA-256:
`6f6edf250214b4dc85aa5a24c60b9ee3b81594a12e34acaa0a46be6bebe4d94c`.
No stop-amendment pass is claimed. Subsequent dependent shell steps use
`set -e`. Source A's native stop was confirmed at 23:09 SGT, with later fresh
readback showing Auto Trading false; all four chart AT switches are off.

The new local regression reproduces the unfinished source episode, independently
of broker order placement. Its initial correction now passes **18 focused checks**
and the complete reducer run passes **1,158 checks**. It also passes installed-SDK
compilation for all five adapters. At 23:38 SGT the VPS Windows CLR passed
1,158 reducer checks, 307 SDK adapter checks, 147 qualification guards and
12 activation checks. These fixtures create no native trading objects.

A fresh 23:38 SGT census confirmed flat accounts, zero working/emulated orders
and zero queued commands. The stopped workspace was closed at 23:40 SGT.
All 193 journal/history files were saved and verified before the qualification-only
v4 source/runtime installation at 23:41 SGT; the backup manifest is
`cdb696bb54a0de486044a00784828dd4b4c0b129a1ac8c9926bae65b17c0a3a4`.
The v4 runtime SHA-256 is
`826133193490d1e7cf9c9f01ee259c790cb00805a7f266ee9e8ec2b9a8b97473`.
Installed editor binding, final-host loading and paper requalification remain
pending. Production studies and the ordinary paper/Live processes are unchanged.
Evidence: `revision24-v4-core-result.json`, `revision24-v4-adapter-result.json`,
`revision24-v4-closed-v2.json`, `revision24-v4-installed.json`, and
`revision24-corrected-20261207/v4-preupgrade-stopped.json`.

The design reuses the existing bounded SDK collection and journal. The elected
timer obtains current cancellation proof for **every retained source generation**,
including aliases from amendments, and requires the latest strategy-authored
revision of every source slot to be withdrawn with no recorded source fills.
Only then does the source episode end and a future attempt get a fresh sizing
denominator. A manual cancellation with unchanged strategy intent cannot do
this. Source settlement retains follower working orders, actual exposure and
isolation for ordinary reconciliation; a disconnected follower cannot keep the
healthy follower's source sizing episode open. Late fills retain physical
ownership and require review, with no fabricated market correction.

The review runs at most once per second, only after relevant journal activity
or while cancellation proof remains pending, using the existing timer. It adds
no service, worker, store or persisted schema field; the writer remains format
24. The earlier running resource task still measures its original v3 executable
and cannot qualify this later correction. Evidence: local
`build/vps-qualification/cancelled-episode-investigation-20261207/`.

At 23:51 SGT, the final editor group passed binding verification for the
controlled source and all five copied signals against runtime module
`cb91c5cb-156a-4036-88a2-8649dc4d22a1`. The SDK witness was closed, reloaded
from the updated installed file, and compiled. The six-chart successor opened
with every AT switch off, PID 5208, start `2026-12-07T15:51:55.0121909Z`.
The loaded source diagnostics confirm the v4 runtime; all newly captured SDK
rows require that exact host PID, with no legacy omission exemption.

The initial stopped census at 23:53 SGT again found flat accounts, no working
or emulated orders, and no queued commands. Its immutable archive hash is
`344a7f36fb09f26ee4e535b23af5e627464ea2a023414c4c11e3ce3527dddb9b`.
The recovered old A9 episode is now terminal with its original frozen ratio
retained. Restart had already marked its former pending recovery choice;
through the normal UI, each flat route was resumed and its ended, unfilled
attempt was explicitly skipped. No join or market correction was requested.
Both route statuses became Orders Synchronized / Exposure Equal.

Fresh v4 resource observations started at 23:57 SGT December 7: a 120-minute
standalone component, pinned installed-process/CLR sampling, and a read-only
profile observer. The profile observer's five-second smoke passed. These are
new observations for this build; they do not relabel earlier completed or
running observations. Evidence: `revision24-v4-resources-started.json`,
`revision24-v4-provider-started.json`, and `revision24-v4-progress-first.json`.
The installed host's first six-minute sample showed about 2.77 MB private-memory
growth and 65.2% of one CPU core for the whole six-chart process. This includes
chart/data/UI work and is neither an isolated router CPU result nor a completed
stability verdict. All three profiles were connected in that sample.

An additional sizing regression was declared before publication: a new
2-contract unfilled limit must allocate A Fixed 1 with denominator 2 and B
0.500× = 1, using new source episode 2. The original 19 literal expectation
files remain unchanged. The first publication attempt stopped before creating
a command because its helper still checked the previous runtime MVID. That
literal was corrected to the independently verified loaded module; the same
unique wire was published once at 00:04:28 SGT December 8. The failed guard
receipt is preserved. Result verification is pending. Dependent test steps now
also treat a returned top-level UI `error` as a failing process exit, so shell
fail-fast handling cannot advance past such a result.

The additional regression passed both boundaries. At 00:05 SGT December 8,
the new source episode 2 had native GTC limits of **2/1/1** on leader/A/B,
all unfilled at 25,470.75, with A's independently read frozen ratio **1/2**.
A strategy Withdraw completed at 00:07 SGT. The fresh native census and SDK
histories agree that all three orders were cancelled with zero fills; there
are no working/emulated orders, exposure, commands or nonterminal source trades.
Both follower ledgers stayed healthy; no manual recovery action was needed for
this new episode. Evidence in `revision24-final-observation-20261207/`:
`verified-fresh-denominator-working.json`, `verified-fresh-denominator-flat.json`.
Their raw archive SHA-256 values are respectively
`783f8c9b0cb4560c1cc50f529dc9b2c4b2e6b874da036352f71a3d758235089b`
and `85e7f0685c5bd984c5d955d4e2de4f4fe436bce8fccf043389f382b24d604bc9`.

The finite priced-case runner now starts from that verified flat boundary.
Each unique source command is published once, then independently observed and
checked before the next mutation. Only a timeout observing the same wire may
retry that observation. Any failed publication, native census, source frame or
literal verifier stops advancement. Its `priced-runlogs/` retains per-step
stdout, stderr and chronological return codes. Test expectations are unchanged:
all three native priced kinds must show initial **4/1/2**, revised **2/0/1**
at the amended price, then full unfilled withdrawal and ended source episode.
No completion of that sequence is claimed until its individual gates pass.


### December 8: priced cases passed; late native acknowledgement correction

All nine priced-order boundaries passed on v4: Limit, Stop and StopLimit each
showed 4/1/2 working quantities, amendment to 2/0/1 at the revised price, then
unfilled withdrawal and a healthy ended source episode. The independently
checked summary is `revision24-final-observation-20261207/verified-priced-matrix-summary.json`.
The named bracket also passed: both legs worked on all three accounts before
the target filled 4/1/2, sibling stops cancelled and all accounts became flat.
See `verified-case2-healthy-flat.json`. That particular target fill did not
produce a source stop quantity reduction; it is not evidence for that race.

The native bracket reached the same physical cleanup but failed its terminal
health gate. After the native stop filled, MultiCharts acknowledged the authored
target-price amendment, reduced its quantity and cancelled it. The host had
already observed the source position as flat and misclassified the late authored
amendment as an external change. All paper accounts closed and all orders
cancelled, but this is a failed qualification case, not a pass. The failed trace
and `case7-native-flat` archive are preserved unchanged (archive SHA-256
`392384db03dff4d0424e990618adbc56812adb05ceb228d590b8a89476090dff`).
The source was stopped. A fresh independent inventory again proved zero exposure,
working/emulated orders and queued commands before explicit UI detachment of the
ended failed episode. The v4 qualification host closed at 00:58 SGT December 8.
Ordinary Live, ordinary paper and StudyServer processes were preserved.

The v5 host correction accepts a late native acknowledgement only for an already
mapped terminal child, with unchanged physical/OCO identity, no child fill or
quantity increase, and sufficient recorded strategy-owned peer exit fills. It
still validates the current authored native price and duration. It does not
reopen exposure or synthesize protection. The regression was reproduced as a
failure before the fix. The expanded fixture covers 331 checks, including both
directions, native amount modes, either closing leg, batched acknowledgements,
quantity reduction and cancellation, and adverse attribution guards. The entire
Windows SDK suite passes 638 checks; the core suite passes 1,158 checks.
The exact packaged Windows checks also pass 147 qualification guards and 12
production-activation checks; these fixtures create no native orders.
Evidence: `native-terminal-amendment-investigation-20261208/`, and
`revision24-v5-adapter-result.json` under the compatibility evidence directory.

At 01:01 SGT, v5 qualification sources and immutable runtime were installed after
another verified stopped-state backup (`pre-revision24-v5-state` and
`pre-revision24-v5-sources`). Runtime
`AQMirrorQualificationRuntime_b19d9b9df5dd.dll` SHA-256 is
`7d4877b9d8bd14c038ecfb2500ccd64d0d45c635fbdff9aa4c10cf3418b97a72`.
Editor binding, installed native retest and remaining functional qualification
are pending at this checkpoint. Production studies/runtime were not installed.
The v4 component observer remains applicable only to its unchanged CoreLoad.exe
bytes (identical in v5); its old installed-host observation cannot qualify the
new host. A new installed-host observation and matched 101-decision timing
comparison are still required.


At 01:05 SGT, installed binding verification passed for the controlled source and
all five copied strategy adapters. The runtime MVID is
`2c1a8df6-484a-4701-af6f-d2d78a6b9061`. The new host is PID 4216, start
`2026-12-07T17:06:03.6436568Z`, with all six chart switches initially off.
The 249-file stopped-state backup manifest is
`5e9cb42b21497a0d768cd6bf75624327b49d7749c9c8531c44818e5b72c70c99`.
The fresh independent starting census again proved all-flat, working/emulated
orders zero and commands zero. Its immutable archive is
`4d85e58a62796e7e0e27db54d133a8bf03214dcde1040bfd8dbc635c68276c58`.
Strict new-host SDK journals are used with no legacy stamp exemption. The new
installed-process/CLR observation started at 01:07:50 SGT for 7,200 seconds.

The v5 native retest passed at 01:15 SGT: entries 4/1/2, six acknowledged GTC
native exits working at the leader's prices before the trigger, exact fills on
the same native leg, cancelled siblings, all-flat/zero orders/zero commands,
and healthy current-episode state including terminal flags. The previously
failed, explicitly detached episode remains unchanged as historical failure.
The strengthened verifier initially stopped because it also inspected unrelated
historical strategies. The guard was scoped to the three predeclared current
source IDs; its failed receipt is retained, no duplicate entry was published,
and the same captured entry passed before proceeding. Current-source historical
failure is accepted only if its complete saved trade value remains unchanged.
Evidence: `revision24-final-v5-20261208/verified-case7-entry-reviewed.json`,
`verified-case7-native-working.json`, `verified-case7-native-flat.json`.
The working and flat raw archive hashes are respectively
`2a9bc6d8fa7d4a0126edb2e0cc674bcbc9f7601c88b101c34ef3f6bf420ddbe4`
and `5ff5dee763b19afde73593f61580d1ad48e5279cfc61e5f1a70dc435012ec89e`.
The partial native remainder, further functional cases and matched timing are
still pending. This checkpoint does not declare live readiness.


At 01:17 SGT, the supplemental partial-native case failed before triggering its
partial target. A four-contract market entry filled first one contract, then
three more, with actual average **26,514.3125**. The leader generated native SL
**25,514.50**, whereas the router required an exact grid price from the broker's
fractional average. Both follower routes isolated with the explicit native-price
mismatch. The fresh census showed only the leader's native stop and named target;
no follower exits had been submitted. This is a failed functional case and an
open release blocker, not a successful partial-reduction test.

The exact leader case was closed through its strategy, cancelling both known
exits. The isolated followers were then explicitly reduced by one/two contracts
using the guarded paper SDK driver. Actual fully filled close orders **489/490**
were allocated through normal recovery UI to failed source episode **A9/9**,
then that zero-exposure episode was explicitly detached. The UI action receipts
retain two harmless failures involving refreshed trade selection and picker
cleanup; the independent journal audit confirms both allocations and detachments.
At 01:28 SGT, the fresh audit found physical nets0/0/0, working/emulated orders0,
commands0 and both failed A9/9 ledger exposures0. Source Auto Trading is off;
ordinary Live/paper/StudyServer and all historical failures remain preserved.
The immutable recovery archive SHA-256 is
`ddb060ece857c25e1d6e33c43c286c7fafd61280c23db8a76bff992c70b6e691`.

Investigation now distinguishes installed `IStrategyPerformance.AvgEntryPrice`
from `AvgEntryPriceAtBrokerForTheStrategy`. The inferred 26,514.50 reference is
not yet proven to be the chart strategy average. Qualification-only source
logging now records both values and their positions plus signal count at frame
completion/report. Its installed SDK compilation and live diagnostic are pending;
production attribution logic has not been relaxed to accept an approximate price.


At 01:30–01:59 SGT, qualification-only diagnostics were compiled and measured in
leader-only paper probes, with both follower routes paused. Long and short
single-entry native stop/target instructions of USD 2,000.10, 2,000.40 and
2,000.25 each produced the next whole tick away from entry. All probes were
closed and a fresh native census confirmed flat accounts and zero orders.
The earlier fractional broker-average/chart-average difference was not
reproduced with the new logger, so the original A9/9 chart average remains
unmeasured. A staged-entry probe was not admitted by this workspace's pyramiding
settings; it is retained as an unsuccessful probe, not a qualification pass.

The v6 candidate captures only the latest stop and target's exact instruction,
source-chart quantity and whole-tick strategy average before native generation,
and refreshes this bounded context once per second. Price validation uses this
attributed chart basis while preserving the original monetary instruction and
all exact identity, tick-price, mode and quantity checks. An absent basis defers
new attribution through the existing bounded inbox; a mapped unauthorized edit
still isolates immediately. PerContract attribution currently requires one owned
entry ticket. Fractional chart averages and ambiguous entry children fail closed.
This follows the documented distinction between chart and broker strategy
averages and [native special-order semantics](https://www.multicharts.com/trading-software/index.php?title=Special_Orders);
installed probes, rather than inferred chart prices, supply the rounding oracle.

The exact v6 package passed **978 Windows SDK checks**, including **340** focused
native chart-basis checks, **147** qualification guards and **12** activation
checks. Local core checks remain **1,158**. Qualification runtime SHA-256 is
`a3772e49b6b78b9ab9264d73a17c24d92b4f4f56c805b8cb91838f6491853c54`.
The package SHA-256 is
`e4efde31753ab2c0d707ed5b955a7405618d92adf5119c0fe69b9e5cba7c23c6`.
It was installed at 02:22 SGT after a verified stopped-state backup;
editor binding and installed functional retests are still pending.
Production runtime and production study sources were not installed.

The unchanged standalone CoreLoad.exe completed **7,200.055 seconds**:
1,200 settled ledgers, 990 hot tickets, final private memory 33,607,680 bytes,
post-warmup private-memory increase 69,632 bytes (68 KiB), and **0.218% of one
CPU core**. Errors output was empty. These exact executable bytes are unchanged
in v6; this is component evidence, not installed-host CPU or callback latency.
The independent read-only profile observer completed 7,200.192 seconds with
369 rows and zero connection notifications. It did not force a Rithmic reconnect
or submit real-broker orders. Their combined immutable archive is
`481bc2f70a96b3c390b78977e2956c37ad1cc462f8cc14a2b5528af4483a59d3`.
The interrupted v5 whole-host observation includes compilation/module loading
and is retained as a partial diagnostic; it does not qualify v6 resource stability.


At 02:25 SGT, installed binding verification passed for the controlled source and
all five copied adapters against v6 runtime MVID
`36aad5a3-f133-48bf-a308-63ca80329667`. Its compiled study group SHA-256 is
`c1713ded6cd992293ea3b20dcf27779ca20c317b17d33e9e71799057c06435fa`.
The 263-file stopped-state backup manifest is
`91644ce6913b6972547e6eb5ccf664514f821f120a1f6320f5ac92f83783e91e`.
The fresh stopped census again proved all accounts flat and working/emulated
orders and pending commands zero; archive SHA-256
`1f9cf874b29f06317a4d1475fdfb7ab711d49828bfc996ebeb3b7006b062af68`.
A fresh two-hour installed-host/CLR observation started at 02:27:50 SGT.
The ended leader-only probes A9/10, A9/11 and A9/12 were explicitly skipped on
both followers through normal recovery UI. Two UI guards first stopped on the
pending-choice status and the separate empty close-allocation list; no order was
sent by those guarded steps. After identifying the populated trade list, both
routes reported Orders Synchronized / Exposure Equal at 02:31 SGT. Earlier
failed detached episodes A9/7 and A9/9 remain preserved unchanged. Native paper
retests are now running; no readiness conclusion follows from this checkpoint.


At 02:34 SGT, v6 native full-bracket qualification passed: exact entries 4/1/2,
six GTC resting exits at the primary prices before the trigger, the same native
exit kind filled at exact quantities on all accounts, siblings cancelled,
terminal health correct and physical accounts/orders/commands zero. Working
and flat archive hashes are respectively
`ec5011110b6b4a577a11b0cdcc3eee1d159a7171cf54efbf00bbc8f8acff4bde`
and `6d342403ba9e530597c9b634abfd7173ea455cfe2da17031e510c24ebce0930d`.

The next supplemental partial-native case established five working exits before
trigger: leader stop4/target3, follower A stop1/no target, follower B stop2/target1.
After the target fills, physical nets were 1/1/1 with three exact-price one-contract
stops and healthy ledgers. The stricter same-physical-ID 4-to-1 assertion failed:
MultiCharts cancelled primary stop515 (quantity4, filled0) and submitted a new
one-contract stop520. Followers cancelled old stops518/517 and submitted521/522.
This does **not** exercise a same-ID native quantity amendment.

A separate verifier retained that failed receipt and proved the actual
cancel-replace branch: each old generation cancelled unfilled at its original
quantity, each new generation acknowledged at quantity1 and the same stop price,
no additional working orders, no route isolation or unattributed ledger exposure.
The exact remaining strategy-owned positions were then closed normally, with all
physical accounts/orders/commands zero at 02:39 SGT. The replacement boundary and
flat archive hashes are respectively
`0ff53948f07c74fce419dd897f42e5bc9593b3ff24b444923b1058701e670d07`
and `0c5b96d3507a0d01e16921ec8d75c7365fda9f8a23570764448995f541323041`.
Evidence: `revision24-final-v6-20261208/verified-partial-native-replacement.json`
and `verified-partial-native-flat.json`; the original
`partial-native-oco-runlogs/verified-partial-native-reduction.err.txt` remains a
coverage failure. Same-ID native reduction retains fixture coverage only.
The original A9/9 fractional average was not reproduced by these v6 entries.

The focused SDK-host capture and callback instrumentation Python checks also
passed (14 checks). Copy-leader optional-exit paper qualification subsequently
passed entry2/2/2 and complete normal flat cleanup. Other current-build functional
cases and the matched 101-decision timing comparison remain pending.


V6 Copy leader passed entry/exit2/2/2 with protective orders absent. The next
fixed/multiplier trade entered4/3/2. Normal-UI future edits to fixed1 and1.5×
left its frozen4/3/2 allocation and physical orders unchanged. Its partial target
left2/2/1, remained2/2/1 through a following ordinary bar without repeating the
tranche, then closed flat. A new episode used the edited2/1/3 sizing, reversed
into independent short episodes−1/−1/−1 and closed flat. Each boundary has fresh
SDK/router prefixes and native census receipts under
`revision24-final-v6-20261208/verified-case1-*`, `verified-case3-*` and
`verified-case4-*`. No open-policy settings were silently rewritten. The final
quantity policy is being restored to fixed1 / multiplier0.5 before reconnect.


The first v6 working-order profile-cycle attempt did not observe its required
offline state before the 20-second bound. Its trace records the disconnect
request and a still-connected terminal observation; this is **not** a reconnect
pass. A fresh census proved the original4/1/2 limit IDs552/554/553 unchanged,
no positions and no commands. Normal authored withdrawal cancelled the follower
limits, while a qualifier-owned MultiCharts unfilled-order confirmation retained
primary limit552. The physical flat gate correctly failed with that one working
leader order. A second observation confirmed the same outcome; no placement or
withdrawal was repeated.

The owned native warning listed exactly buy4 MNQZ6 at25,470.75, ID552. Its single
selected row, native account/order census and unchecked Remember decision were
verified before acknowledging only that cancellation at03:04 SGT. A first UI
guard stopped because this custom list does not expose standard state-image
checkbox flags; the actual Select All/Clear All controls and row count supplied
the selection proof. Connection and all-flat verification remain pending at
this checkpoint. Neither the failed cycle nor unchanged-inventory diagnostic is
relabeled as offline recovery evidence. Shared Rithmic received no commands.
