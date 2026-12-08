# MultiCharts VPS handover — December 8, 2026

## Runtime switched, paper order verification blocked, 06:34 Central

Study Editor replaced the ordinary `AQMultiAccountRouting` reference and compiled the Function and its five dependent signals. The reopened [configured Live workspace](../build/mc-install-20261208/interactive-110855/configured/Live.wsp) loaded `AQOrderMirrorRuntime_27c1c6c8e0dc.dll` from the permanent v7 deployment directory. Its SHA-256 is `f953ba2a19e35bd17f8f82c0d8ab5c3103bb05b38266c9877ac9181bced21a2b` and its MVID is `41e998f8-de8e-4ea1-836a-519882e2e9ed`. The preceding DLL and backups are available. [Editor build](../build/mc-install-20261208/interactive-110855/switchover-121638/corrected-editor-build.json), [Live host identity](../build/mc-install-20261208/interactive-110855/switchover-121638/live-final-loaded.json), [workspace backup](../build/mc-install-20261208/interactive-110855/switchover-121638/Live-before.wsp), [pre-switch study backup](../build/multicharts-preservation-20261208T121906Z/preservation-manifest.json), [stopped router backup](../build/mc-install-20261208/interactive-110855/switchover-121638/stopped-router-state/router-backup.json).

The allocation and IDs in the table below apply to this deployment. All five NQ charts have Auto Trading off, activation on reopen off, mirror preview on and order mirroring off. The reopened pickers confirmed no followers for Noise and Overnight. Rel Strength, Twin and VWAP each showed TEST002 at 1.000 and requested broker-order recovery. No real route was resumed. All three broker profiles were connected with zero active traders, open positions, working orders and emulated orders after reopening Live. [Saved inputs](../build/mc-install-20261208/interactive-110855/switchover-121638/live-inputs-before-reopen.json), [Noise](../build/mc-install-20261208/interactive-110855/switchover-121638/live-picker-Noise.txt), [Overnight](../build/mc-install-20261208/interactive-110855/switchover-121638/live-picker-Overnight.txt), [Rel Strength](../build/mc-install-20261208/interactive-110855/switchover-121638/live-route-RelStrength.json), [Twin](../build/mc-install-20261208/interactive-110855/switchover-121638/live-route-Twin.json), [VWAP](../build/mc-install-20261208/interactive-110855/switchover-121638/live-route-Vwap.json), [broker inventory](../build/mc-install-20261208/interactive-110855/switchover-121638/live-final-broker.json).

**Paper order verification is blocked.** The ordinary Noise chart loaded the corrected DLL on MNQZ6. Only the dedicated paper primary acquired an active trader. Its sole selected follower, AQ QUAL FOLLOWER A, showed multiplier 1.000. The router isolated the route on historical order 606. The SDK and archived receipt identify it as a completed one-contract sell from a previous paper cleanup. Normal Resume required restarting the source with its existing ID. Restarting the paper host with that ID and retrying returned the same refusal. Both attempts recorded a change in the broker order baseline during reconciliation. No new test orders were sent. Expected versus filled quantities, working exits, amendments and cancellation still need a paper order cycle after the source can reconcile. The test chart was stopped and closed. [Paper runtime](../build/mc-install-20261208/interactive-110855/switchover-121638/paper-loaded.json), [paper broker history](../build/mc-install-20261208/interactive-110855/switchover-121638/review-paper-history.json), [recovery evidence](../build/mc-install-20261208/interactive-110855/switchover-121638/paper-recovery-evidence.json), [normal Resume result after restart](../build/mc-install-20261208/interactive-110855/switchover-121638/paper-restart-recovery.txt), [post-test inventory](../build/mc-install-20261208/interactive-110855/switchover-121638/after-paper-stop.json).

## Reopened Live workspace and corrected mapping candidate, 05:40 Central

The configured working workspace is [Live.wsp](../build/mc-install-20261208/interactive-110855/configured/Live.wsp). Its source was the five-chart Live save from the user’s shutdown. The older Desktop copy recorded Auto Trading on. MultiCharts reopened the configured copy, and Study Editor reopened on the ordinary Function. All five data charts retain NQ. Strategy Properties confirmed the following Rithmic primaries after reopening. The product picker and quantity controls confirmed the three TEST002 routes and the two empty selections. Preview is on, order mirroring is off, and both Auto Trading flags are off on every chart. Noise and Overnight received new IDs because their saved inputs were empty and neither has a follower route. The other three IDs came from **Copy strategy ID**.

| Strategy | Primary | MNQ quantity | Follower | Durable ID |
| --- | --- | ---: | --- | --- |
| Noise | TEST002 | 2 | None | `1dd596d455314ab2828ac9f2848bc782` |
| Overnight | TEST001 | 2 | None | `fe15ce3b78714d9c8ef9ad084e48c2f8` |
| Rel Strength | TEST001 | 1 | TEST002 × 1.000 | `d9890fb53bd34d42acd5dae6a7a3c603` |
| Twin | TEST001 | 2 | TEST002 × 1.000 | `088bff5118094a118938745499289f68` |
| VWAP ADX | TEST001 | 4, volume sizing off | TEST002 × 1.000 | `588715898f274000a518b93c81610957` |

The resumed Live host still loaded the original reviewed runtime. The three copied routes showed **Follower isolated** and requested broker-order recovery on reopen. Their policies remained saved. No route was resumed. The broker inventory reported all three profiles connected with zero active traders, positions, native orders and emulated orders. [Saved inputs](../build/mc-install-20261208/interactive-110855/post-reopen-inputs.json), [Twin](../build/mc-install-20261208/interactive-110855/reopened-Twin.json), [Rel Strength](../build/mc-install-20261208/interactive-110855/reopened-RelStrength.json), [VWAP](../build/mc-install-20261208/interactive-110855/reopened-Vwap.json), [loaded DLL](../build/mc-install-20261208/interactive-110855/post-reopen-loaded.json), [broker inventory](../build/mc-install-20261208/interactive-110855/broker-post-reopen.json).

**Correction to the earlier mapping interpretation.** The user approved preserving NQ data and mapping the shared Rithmic NQ symbol to MNQZ6. The MultiCharts dialog already contained that mapping. The earlier `NQ.CME` result was from `AutoFitBrokerSymbol`, the method the original runtime used. The vendor’s private `SymbolMapping.SymbolMappingObj` reader independently returned NQ → MNQZ6 from the saved profile. The correction reads the saved table, checks chart feed, name, category and exchange, resolves the dated catalogue record, and checks its direct mapping. Missing or inconsistent evidence prevents contract binding. [Mapping dialog](../build/mc-install-20261208/20261208T111141806Z-10592-click.png), [saved vendor table](../build/mc-install-20261208/interactive-110855/vendor-mapping.json), [automatic lookup](../build/mc-install-20261208/interactive-110855/sdk-auto-fit.json).

The candidate `AQOrderMirrorRuntime_27c1c6c8e0dc.dll` has SHA-256 `f953ba2a19e35bd17f8f82c0d8ab5c3103bb05b38266c9877ac9181bced21a2b` and MVID `41e998f8-de8e-4ea1-836a-519882e2e9ed`. It compiled with the ordinary Function, monitor and five signals. Three separate-process checks on the installed SDK exercised Rithmic NQ → MNQZ6.CME, the dedicated paper MNQZ6 mapping, and automatic resolution of an unmapped dated NQU7. The checks verified identity, expiry, point value, tick, direct resolution, and rejection of missing, duplicate, wrong-exchange and undated catalogue records. Four synthetic SDK regression cases passed 26 assertions. These tests issued zero orders. A dedicated-paper order cycle through the corrected chart Function and any switch of the ordinary editor reference are separate outstanding steps at this checkpoint. [Candidate DLL](../build/mc-install-20261208/interactive-110855/verified-runtime/AQOrderMirrorRuntime_27c1c6c8e0dc.dll), [installed-SDK results](../build/mc-install-20261208/interactive-110855/verified-runtime/installed-sdk-verification.json), [fixture results](../build/mc-install-20261208/interactive-110855/verified-runtime/contract-regressions.json).

## VPS installation checkpoint, December 8, 2026, 04:37 Central

The ordinary Study Editor saved the reviewed `AQMultiAccountRouting` Function and all five ordinary signal sources. Its targeted Compile command produced study group `5pikehxy_CS.dll`. Inspection of that group found the ordinary Function derived from the production `AQRoutingRuntime`, and each of the five signals held a field of that exact Function type. The dedicated paper preview host mapped the production DLL from the permanent deployment directory. Its SHA-256 was `d8d4a29ca4421de6636ed237fc16809fbc5f0a2810f31defd9c0352d458e4b04` and its MVID was `17aa5c14-c5e9-416a-ac95-8d1714d61817`. [Editor build receipt](../build/mc-install-20261208/editor-build-1020.json) and [paper host mapped path](../build/mc-install-20261208/paper-host-loaded-files.json).

The fresh Save Workspace As backup captured all five ordinary charts with Auto Trading and activation on reopen off. The preserved copy has SHA-256 `d17b6f6561a7184b6cc0500d9e00a0a0f17c9cc2ff88fbefdf0496448cfb91b8`. The active chart quantity inputs already matched the requested allocation, including VWAP volume sizing off. All five strategy profiles in the saved workspace were Paper Trader. The shared Rithmic profile resolved the charts' NQ data symbol to `NQ.CME`. Its catalogue mapped the separate December micro contract to `MNQZ6.CME`, expiring December 18, 2026. A shared NQ mapping change affects other charts using the same profile and symbol. The five ordinary primary accounts, durable IDs and follower policies still need configuration and a stopped save/reopen check once the user chooses the mapping scope. [Preserved Live workspace](../build/multicharts-preservation-20261208T091924Z/Live-open-state-1014.wsp) and [contract mapping inventory](../build/mc-install-20261208/rithmic-mapping-inventory.json).

The ordinary Noise signal opened on a stopped 15-minute MNQZ6 paper chart with 40 days of history. Its follower picker showed only AQ QUAL FOLLOWER A checked. The production settings dialog accepted Multiplier 1.000 for that paper route. The dedicated workspace saved with preview on and order mirroring off. The first test workspace used a one-minute chart and the Noise signal rejected that interval. All temporary paper hosts were closed. The stopped router backup preserved the paper settings, and all three profiles subsequently reported zero active traders, positions, working orders and emulated orders. No orders were submitted. The production Function still needs a bounded paper order test covering actual 1× quantities, working exits, amendment, cancellation and final reconciliation. Study Editor also raised a recurring GDI+ exception in its icon-rendering code after compilation. It used 9,997 of the configured 10,000 GDI handles. [Paper quantity controls](../build/mc-install-20261208/20261208T103440147Z-4304-click.png), [stopped router backup](../build/mc-install-20261208/paper-stopped-router-state/router-backup.json) and [broker inventory](../build/mc-install-20261208/after-paper-preview.json).

## Start here

Continue the requested installation/configuration locally in **VS Code/Codex on
the Windows VPS**. The user has checked out remote branch
`codex/multicharts-order-mirroring`. The source checkpoint used to produce the
reviewed artifacts is **`8a64f91d2b30da0465cfd9c365bfbbe164a367e6`**.

## Get everything through Git

The user requested Git delivery of the handover and deployment assets. From
the existing VPS checkout on this branch, pull without discarding local work:

```powershell
git pull --ff-only origin codex/multicharts-order-mirroring
```

If that reports divergent history or local conflicts, preserve the VPS changes
and inspect them; do not reset or force checkout. The versioned asset archive is
`multicharts/deployment/multicharts-vps-handover-20261208.zip`, with its sibling
`.zip.sha256.txt` checksum file. This is an intentional small deployment
artifact; the large raw qualification tree remains excluded from Git.

Verify the archive digest against that checksum file, then extract into a new
directory within the checkout's ignored `build` folder:

```powershell
Expand-Archive -LiteralPath .\multicharts\deployment\multicharts-vps-handover-20261208.zip -DestinationPath .\build\vps-handover
& .\build\vps-handover\multicharts-vps-handover-20261208\Verify-Handover.ps1 -RepositoryRoot (Get-Location).Path
```

Do not add `-Force` to overwrite an earlier extracted handover. Choose a new
extraction directory if needed. If execution policy blocks the read-only
verifier, use an appropriately permitted PowerShell process rather than
changing machine-wide policy. All 43 payload files and 57 reviewed source
files were verified from a fresh extraction before publication. A newer
documentation/package commit does not change the source checkpoint or tested
runtime identity above.

The Mac agent is paused. This handover does not resume Mac automation. Work
locally on the VPS; fixing Mac SSH, widening its firewall rules, installing WSL
or controlling Windows App from the Mac is unnecessary for this continuation.

The remaining implementation task is **deploy the latest shared runtime,
update the ordinary production signals, and configure the requested MNQ account
allocation**. Most development and the agreed dedicated-paper qualification are
already complete. Do not restart the nine implementation stages or repeat the
two-hour observation merely to reconstruct context.

At handover, no latest production Function/runtime/signal installation or real
account input change has been performed by the Mac agent. Installation assets
and requested settings are prepared. Reinspect the actual VPS before acting:
historical all-flat/process observations are not a current trading baseline.

## Exact user-requested account allocation

These are **MNQ contracts**, not NQ contracts, percentages or dollar risk.
The screenshot and subsequent instruction establish:

| Account | Noise | Overnight | Rel Strength | Twin | VWAP ADX |
| --- | ---: | ---: | ---: | ---: | ---: |
| `LFE050-SDHQ6271-TEST001` | — | 2 | 1 | 2 | 4 |
| `LFE050-5964YKDN-TEST002` | 2 | — | 1 | 2 | 4 |

- Copy **Rel Strength, Twin and VWAP only**, with follower quantity mode
  **Multiplier**, value **1.000** for each strategy–follower route.
- Noise runs only on TEST002, with **no followers**.
- Overnight runs only on TEST001, with **no followers**.
- Preserve an established single leader for each copied strategy. If none is
  established, use TEST001 as leader and TEST002 as follower. This fallback is
  an implementation choice, not a separate leader assignment from the user.
- One independent source chart per copied strategy: do not leave a second
  native strategy independently trading the follower account and double entries.
- Discover the exact connected profile name and dated MNQ broker contract on
  the VPS. Do not guess `Profile|Account` strings or convert an existing NQ
  research/data chart into a different instrument without inspecting its mapping.

Set these **chart inputs**, preserving all other strategy settings:

| Signal | Quantity inputs |
| --- | --- |
| `OFB_Noise_Signal` | `ContractsPerTrade=2` |
| `OFB_OvernightBiasORB_Signal` | `NumContracts=2` |
| `OFB_RelStrength_Signal` | `NumContracts=1` |
| `OFB_TwinContinuation_Signal` | `Qty=2` |
| `OFB_VwapPullbackADX_Signal` | `PositionSize=4`, `UseVolSizing=false` |

Do not hardcode this user's account names or quantities as global C# defaults.
The bundle's `assets/requested-account-layout.json` records the same request.

## Authorization and limits

The user asked to implement the upgrade and settings. Perform ordinary
reversible inspection, staging, backups, compilation and stopped-chart
configuration without repeatedly asking for already specified quantities.

**Keep real-account Auto Trading off during installation and verification.**
The deployment request is not authorization to send diagnostic real-account
orders or switch real trading on as part of a smoke test. Report the completed
configuration and any activation step left for the user.

The shared **Lucid/Rithmic connection remains read-only for qualification**.
The user explicitly selected read-only observation and confirmed there is
**no isolated provider test connection**. Do not disconnect/reconnect it, send
provider test orders, alter credentials or represent provider tests as passed.
Use the existing dedicated Paper Trader accounts for controlled test orders:
`AQ Mirror Qualification` / `AQ QUAL LEADER`, `AQ QUAL FOLLOWER A`,
`AQ QUAL FOLLOWER B`. This profile restriction does not forbid saving the user's
requested ordinary account selections while their Auto Trading is off.

Do not flatten real positions, cancel their protection, close ordinary host
processes, or broadly recompile while active trading/exposure makes that unsafe.
If the affected deployment cannot reach a stopped/reconciled boundary, report
the precise live obstruction and arrange that boundary with the user. Keep
making independent progress on preparation and verification.

Preserve all datasets, backtests, reports, original strategy parameters,
workspaces, prior runtime DLLs, journals and historical failed receipts.
Do not delete or rewrite routing state to bypass an isolation/recovery guard.

## Bundle and exact reviewed artifacts

The companion ZIP is self-contained for **deployment preparation and evidence
indexes**, not a replacement for the full raw qualification archive already on
the VPS. Extract it into a new directory outside MultiCharts' installation.
Paths below are relative to the extracted handover directory, not the Git root:

```text
README.md                         this handover
START_HERE.txt                    prompt for the VPS Codex session
Verify-Handover.ps1               read-only checksum verification
handover-manifest.json            payload file hashes
assets/
  production-cutover-assets.zip   pinned production deployment files
  Prepare-Upgrade.ps1             extract/verify only; not an installer
  requested-account-layout.json
  cutover-manifest.json
  cutover-plan.txt                earlier conservative plan; scope clarified here
reports/
  multicharts_live_readiness_checks.md
  multicharts_order_mirroring_status.md
evidence/
  paper/                         completed-paper indexes and custody receipts
  targeted/                      exact-production-DLL fixture receipts
  build/                         original build results and reviewed sources
tools/                           verified inspectors/checkers and source helpers
```

The inner deployment archive has SHA-256:
`17b12a720fa0fd7e2c04f810afcb6ceec9bda6031e31e9c09bca8b53b48c3480`.
It contains the production DLL, thin Function source, monitor source, all five
production signal sources and guides. Verify its eleven assets before use.

| Artifact | Exact identity |
| --- | --- |
| Production runtime | `AQOrderMirrorRuntime_80b6d84902a3.dll` |
| Production DLL SHA-256 | `d8d4a29ca4421de6636ed237fc16809fbc5f0a2810f31defd9c0352d458e4b04` |
| Tested paper runtime | `AQMirrorQualificationRuntime_c829886b708a.dll` |
| Paper DLL SHA-256 | `a3772e49b6b78b9ab9264d73a17c24d92b4f4f56c805b8cb91838f6491853c54` |
| Paper runtime MVID | `36aad5a3-f133-48bf-a308-63ca80329667` |
| Original build results SHA-256 | `b795735e1b0b394a9adf033dfdd3e92e26a1a599fb4f500a6b28430831e757b8` |

**Use production `OFB_*` signals and the production runtime for the ordinary
installation.** Do not substitute `AQQual_*` studies or
`AQMirrorQualificationRouting`; those are separate paper-only artifacts.

The standalone checks and paper runtime have different scopes and DLL identities.
Do not claim the production DLL itself executed every installed paper case.

## Known VPS locations and historical identities

Verify locations and process ownership afresh; never click stale coordinates.

```text
SDK:
  C:\Program Files\TS Support\MultiCharts .NET64
Editor sources / compiled study groups:
  C:\ProgramData\TS Support\MultiCharts .NET64\StudyServer\Techniques\CS
  C:\ProgramData\TS Support\MultiCharts .NET64\StudyServer\Techniques\CompAssms
Existing complete qualification evidence root:
  C:\ProgramData\AlphaQuest\MirrorQualification\playback-compatibility-20261206
Existing reviewed v6 package (with private SDK copies for standalone verifiers):
  ...\playback-compatibility-20261206\revision24-v6-candidate
Final v6 paper evidence:
  ...\playback-compatibility-20261206\revision24-final-v6-20261208
Exact-production-DLL targeted evidence:
  C:\ProgramData\AlphaQuest\MirrorQualification\live-readiness-targeted-20261208-64036175
Isolated paper runtime directory:
  C:\ProgramData\AlphaQuest\MirrorQualification\runtime
Ordinary router state under the actual MultiCharts user's LocalAppData:
  C:\Users\Administrator\AppData\Local\AlphaQuest\Mirroring
Separate paper router state:
  C:\Users\Administrator\AppData\Local\AlphaQuest\MirrorRoutingQualification
```

The last observed ordinary processes were Paper `3468`, Live `8752`,
StudyServer.NET `7976`, TradingServer `9044`. Their start times/priorities are in
the custody receipts. The isolated qualification host `11220` was closed
without saving at **05:55 SGT December 8**, flat with zero orders/commands;
no future qualification job remained scheduled. Those facts are historical,
not current pins. Do not reuse old helpers' hardcoded PID/HWND/session IDs.

Windows sandbox commands may run as another user or session. Inspect identity
and session before using COM or desktop automation. Do not mistake a sandbox
user's `%LOCALAPPDATA%` for the actual MultiCharts journal directory.
Native VS Code access does not automatically confer interactive UI access.
Use the appropriate permitted context for each step, and verify the target
window/process immediately before an action.

## Remaining installation work, in order

1. **Inspect current state.** Read `AGENTS.md`, this handover, the quantity and
   deployment guides. Check the checkout and preserve any local user changes.
   Inventory ordinary workspaces/charts, sources, input values, primary/follower
   assignments, actual positions, working/emulated orders, existing runtime
   references, journals and registered coordinators. Confirm MNQ mapping. Do
   not treat old qualification receipts as proof today's accounts are flat.
2. **Establish the affected stopped/reconciled boundary and save backups.**
   Preserve the workspace, chart settings, installed Function/signal sources,
   assembly references, old DLLs and complete ordinary routing state. Inventory
   actual broker exposure independently. A disabled chart is not proof of flat.
   `scripts/copy_multicharts_router_state.ps1` has a writer-lease-aware stopped
   journal backup/verification path; use it rather than copying a changing
   journal. Preserve any separate legacy settings too. Do not terminate shared
   StudyServer or TradingServer to manufacture a stopped boundary.
3. **Stage and install one shared production runtime.** The bundled
   `Prepare-Upgrade.ps1` only extracts/verifies into a new directory. Choose a
   stable permanent DLL path; do not reference a temporary download folder.
   In PowerLanguage .NET Editor, update Function **AQMultiAccountRouting** with
   the thin wrapper from the inner archive's `function/` directory and replace
   its old router-DLL reference with the exact new DLL. Include the framework
   references `System.Runtime.Serialization.dll` and `System.IO.Compression.dll`.
   All participating signals must inherit the same shared runtime. Do not paste
   the entire runtime into each signal or leave two transmitters/coordinators
   owning the same state/destination. Compile only the intended Function/studies;
   **Recompile All can stop unrelated trading studies**.
4. **Update matching ordinary signals and configure the allocation above.**
   Use the inner archive's five `signals/OFB_*.cs` files. Preserve strategy
   logic inputs, data series, session/timezone, exact broker instrument and
   existing nonzero unique 32-character `MultiAccountInstanceId` values.
   Primary selection is in **Strategy Properties → Auto Trading → Select
   Broker Plug-in → Default Order Settings → Account**, not Chart Trader.
   Use one strategy signal per chart for qualified native attribution.
5. **Configure follower membership and quantities through the product.**
   Start with `MultiAccountMirrorPreview=true`. Open **Follower Accounts**;
   **Ctrl + left-click on the plot** is the tested fallback for the clipped
   toolbar. Select only the opposite account for each copied strategy. Open
   **Mirroring settings → Follower route → Quantity mode (future trades) →
   Multiplier → Quantity multiplier=1.000 → Save for future trades**. Configure
   each strategy separately. On Noise/Overnight, explicitly save **no followers**
   in the picker, clear the follower text input and keep
   `MultiAccountOrderMirroring=false`. Persisted picker selections can override
   a blank text input. Preview true also prevents old copying from being
   inadvertently activated during this configuration.
6. **Pin identities and verify persistence.** Preserve existing valid IDs. For
   a genuinely new independent chart, use **Copy strategy ID** and save it in
   `MultiAccountInstanceId`. Assign a distinct ID to a stopped duplicate only
   when no unresolved orders belong to it. Save/reopen the affected workspace
   at a safe boundary and verify the ID, account, route membership and 1.000
   policy persist. The installed host previously discarded unpinned runtime
   PersistData on reopen. Never rename a running route to evade old exposure.
7. **Verify the actual installed build and perform a bounded paper smoke check.**
   Confirm loaded DLL path/SHA/MVID and compiled Function/signal references,
   not just source-file hashes. Verify the quantity controls in the real UI.
   First exercise the normal production Function on dedicated paper accounts,
   with no real account selected. Verify 1× expected/actual quantities, working
   exits before an exit fills, amendment/cancellation, and final flat ledgers.
   Keep the existing paper-only guard on `AQQual_*` helpers; do not repoint them
   to real accounts. Any source change requires the smallest relevant regression
   and installed retest; keep prior evidence intact.
8. **Return a concrete completion report.** List each strategy's primary,
   followers, quantity, multiplier, durable ID, installed runtime identity,
   saved workspace, backup location, paper results and outstanding limitations.
   Leave real-account Auto Trading off and preview on for review. For the three
   copied strategies, eventual transmission requires
   `MultiAccountOrderMirroring=true`, `MultiAccountMirrorPreview=false`, and
   chart Auto Trading enabled. Preview true overrides opt-in. Do not turn this
   on for real accounts merely to prove an installation succeeded.

The user wants this installation completed, not another broad redesign or test
campaign. Do not wait for a naturally occurring VWAP setup to establish a
scriptable order-lifecycle check. Reuse immutable evidence where its exact
source/runtime scope matches; do not label synthetic inputs as installed fills.

## Completed evidence to preserve and reuse

- Current exact-source Windows fixtures: **1,158 core checks**, including
  **153 quantity checks**, **15 crash boundaries**, **978 SDK checks**,
  **147 qualification guards**, **12 activation checks**. Fourteen focused
  callback/capture Python checks passed. These are fixtures, not all live trades.
- Corrected v6 dedicated-paper run: **31 passed functional boundary receipts**
  (not 31 independent scenarios). Includes 4/1/2 brackets, actual native partial
  cancel-replacement, Copy mode, frozen policies, partial exits/no repeat,
  reversal, priced limit/stop/stop-limit changes, fresh sizing denominators,
  unequal opposing strategies on a shared follower, explicit missed Join/Skip,
  manual leader-close exclusion and explicit follower cleanup attribution.
- Working-order reconnect preserved orders but changed generation metadata.
  Followers isolated with no duplicate submissions. Explicit cancellation,
  zero-fill review and Resume passed. This is **not seamless automatic rebinding**.
- **101 exact matched one-minute decisions**: baseline p99 **1.8590 ms**,
  candidate **1.9854 ms**, increase **0.1264 ms**, within the user-approved
  **+1,000 ms** allowance. Former 5% diagnostic failed and remains recorded.
- Required **two-hour** observations completed. The user replaced the original
  eight-hour requirement with two hours. Installed-host measurements covered
  a changing six-chart workload: private memory 331.621→402.367 MiB and average
  CPU 50.609% of one core. Do not call that growth an isolated router leak rate.
  Standalone steady load passed its separate resource gates; the retained
  burst dispatch p99 was about **3.07 seconds**, outside that steady envelope.
- Additional **12 activation + 340 synthetic native-price checks against the
  exact production DLL** passed on the VPS CLR at **10:10 SGT December 8**.
  These did not create native studies, broker objects, connections or orders.
- The reviewed build's **57 source files** were independently rehashed without
  changes. Final receipt hashes were verified. Do not invalidate these by
  silently substituting another DLL or changing production logic for deployment.

## Open qualification boundaries, not permission to start over

**Live Lucid/Rithmic readiness is not established.** Shared-provider observation
was read-only. Provider order/rejection/OCO behavior and forced reconnect tests
remain unverified because no isolated provider connection is available. Record
that external prerequisite; do not promise to close it with synthetic tests.

The original native-exit incident filled four leader contracts at average
**26,514.3125** and generated stop **25,514.50**. The original chart average was
not measured. Corrected v6 captures a bounded chart-price basis, but the exact
installed fractional broker/chart-average incident remains unreproduced.
Fractional chart averages or ambiguous per-entry children can refuse native
attribution, which can leave follower exits unsubmitted. Noise and Twin use
native special orders, so this boundary matters. Do not substitute an inferred
chart average as measured proof or relax attribution guards to make a test pass.

The installed native partial case exercised **cancel-and-replace**, not native
same-physical-ID reduction. The latter retains fixture coverage only. Desktop
continuity after RDP disconnect is also unqualified; earlier chart callbacks
stopped after disconnect. Local Codex does not itself cure that. Do not induce
session disconnection while ordinary trading could be affected.

The router copies strategy-authored intent; manual leader close/edit/cancel is
excluded by user choice. A manual leader close therefore does not close its
followers. It does not invent SL/TP. Followers remain dependent on primary
strategy decisions and accepted orders. Shared allocation visibility is not a
follower DLL controller or a one-open-trade-per-account policy.

## Rollback and evidence custody

Current writer format is **24**; readers support earlier formats, but older
runtimes may not read the new journal. Never restore a pre-upgrade journal
over later broker executions or erase state. Preserve both states, actual fills
and all ownership evidence, return to a verified reconciled boundary, and use
the matching old runtime/workspace/state only when actual exposure agrees.

The bundle includes receipt indexes, not all raw functional captures. Full
captures already reside under the VPS evidence root above. Hashes and references
identify them. Do not delete them or represent this compact bundle alone as a
complete paper replay archive.

Relevant repository references, in reading order:

1. `docs/multicharts_follower_quantities.md` — settings and rounding semantics.
2. `docs/multicharts_order_mirroring_release.md` — installation and recovery.
3. `docs/multicharts_installed_quantity_qualification.md` — read the final
   checkpoint first; later historical sections retain superseded failures.
4. `reports/multicharts_live_readiness_checks.md` in the extracted bundle —
   later checks and requested deployment context, not yet in remote checkpoint.
5. `docs/multicharts_order_mirroring_plan.md` — architecture diagram/design.

The later status/readiness documentation is published alongside this handover;
portable snapshots are also included in `reports/`. Raw local build paths in
those dated reports describe the original execution environment, not files
automatically created by the VPS checkout. Save new deployment evidence in a
new dated directory and update current documentation without rewriting
historical receipts.
