# MultiCharts targeted live-readiness checks

## December 8, 2026, 10:10 SGT checkpoint

The exact staged production DLL passed additional standalone checks on the
VPS's installed Windows CLR. **Live qualification remains incomplete.** No
production studies were installed or activated, no broker orders were sent,
and no connection was changed. The completed dedicated Paper Trader verdict
in the [installed qualification log](multicharts_installed_quantity_qualification.md)
remains unchanged.

| Targeted check | Result | Evidence boundary |
| --- | --- | --- |
| VPS access and desktop | SSH succeeded; Administrator desktop session 2 was Active | Read-only preflight; qualification host remained closed |
| Installed SDK identity | All six SDK DLLs matched the reviewed build | Does not establish provider order behavior |
| Exact production activation guards | 12 checks passed | No source/default/preview transmission; explicit opt-in and durable-ID checks; no SDK constructors or connections |
| Exact production native-price matching | 340 checks passed | Synthetic metadata against the actual production DLL, rather than another compilation of the router source |
| Ordinary host preservation | Paper, Live, StudyServer and TradingServer process IDs, start times and priorities unchanged | Compared before and after both standalone checks |
| Production cutover assets | Prepared and independently checksum-verified | Not installed; no Auto Trading or assembly-reference changes |

The checked production runtime is `AQOrderMirrorRuntime_80b6d84902a3.dll`,
SHA-256 `d8d4a29ca4421de6636ed237fc16809fbc5f0a2810f31defd9c0352d458e4b04`.
Both standalone verifiers exited zero at 10:10:52 SGT. The native-price harness
references this exact DLL, uses fabricated immutable transport records, and
calls its price-validation helpers through reflection. It never constructs
native Orders, TradeManager or studies. Its checks cover long/short,
stop/target, per-contract/per-position amounts, rounding, partial exposure,
manual price differences, mismatched instruction identity and unsupported
chart-price contexts. These are synthetic checks, not new installed trades.

The harness was adapted from the reviewed SDK fixture. Its preparation first
hit a local Python import-path error and then a missing C# namespace import;
both were corrected before any VPS execution. No router source was changed.

Evidence directory:
[`build/vps-qualification/live-readiness-targeted-20261208-64036175/`](../build/vps-qualification/live-readiness-targeted-20261208-64036175/).
The [verified summary](../build/vps-qualification/live-readiness-targeted-20261208-64036175/verified-summary.json)
pins the worker, harness source/executable, Windows results and cutover assets.
The [Windows receipt](../build/vps-qualification/live-readiness-targeted-20261208-64036175/windows-results.json)
retains both verifier outputs and the before/after process census. These are
preserved ignored build artifacts, not supplied by a source-only checkout.

## Remaining installed and provider checks

The user's existing instruction keeps the shared Lucid/Rithmic connection
**read-only**. The user subsequently confirmed that no isolated provider test
connection is available. Provider execution and forced-reconnect qualification
therefore remain unavailable. This does not authorize real orders or
disconnection of the shared connection.

| Remaining check | Required environment and observations | Current status |
| --- | --- | --- |
| Provider order lifecycle | Isolated provider test accounts; market, limit, stop and supported stop-limit entries, unequal quantities, amendments, withdrawals, partial/full exits, broker rejections and supported durations. Compare accepted terms, fills and final ledgers. | No isolated test connection available |
| Provider bracket behavior | Observe both intended follower exit legs working before an exit fills; verify account-local sibling cancellation and partial remaining quantities. Exercise the provider's actual modification/replacement behavior, including same-ID native reduction if it occurs. | Not exercised on Lucid/Rithmic |
| Installed fractional-average incident | Capture a single attributed entry ticket filling at multiple prices, actual chart and broker averages, authored native amounts, generated exit prices and follower acknowledgements. A guessed chart average or synthetic replay cannot close this case. | Original installed incident remains unreproduced |
| Provider recovery | On an isolated connection only, reconnect with working orders and with owned exposure. Verify retained identities, no duplicate submissions, correct quantities and continuing reconciliation. Changed identity must isolate and support explicit review; automatic rebinding is not a requirement of the supported recovery path. | Shared connection cannot be forced offline |
| Production installation and smoke check | Agree a maintenance window, stop affected charts, independently reconcile flat/no-orders/settled commands, preserve workspace/state, install one exact shared runtime, verify loaded bindings and exercise the normal production Function on dedicated paper accounts first. | Assets prepared; installation not performed |
| Unattended desktop continuity | Verify chart and router callbacks continue across the intended VPS session lifecycle, at a controlled boundary that cannot affect active ordinary trading. | Not established by standalone CLR checks or active-desktop observations |

The fractional chart-average and ambiguous per-entry cases can refuse native
attribution. That avoids guessing prices, but does not ensure follower exit
orders have been submitted. The intended entry/protection patterns must be
qualified before live use. Neither the new 340 checks nor the earlier paper
passes waive that boundary. The [quantity guide](multicharts_follower_quantities.md#installed-support-boundaries)
records the current restrictions.

Provider fills need not match between independent accounts. Acceptance means
correct strategy-owned instructions, configured quantities, reconciliation and
the declared isolation/recovery behavior; it does not mean identical execution
prices or guaranteed fills.

## Prepared cutover package

The [asset archive](../build/vps-qualification/live-readiness-targeted-20261208-64036175/production-cutover-assets.zip)
contains the exact production DLL, thin Function source, five production
signals, monitor, existing guides and an explicit cutover/rollback plan.
Archive SHA-256:
`17b12a720fa0fd7e2c04f810afcb6ceec9bda6031e31e9c09bca8b53b48c3480`.
Its manifest records source commit
`8a64f91d2b30da0465cfd9c365bfbbe164a367e6` and all eleven asset hashes.
The archive was reopened and every asset digest verified.

The package is reviewable preparation, not an installer or live authorization.
Do not update a shared Function while its charts are trading. Rollback also
requires reconciliation: older runtimes may not read version-24 journals, and
restoring a pre-cutover journal over later executions would lose ownership
history. Preserve both states and all executions; return to a verified flat,
settled boundary before restoring an earlier installation.

No additional soak or broad test rerun is required solely because these
standalone checks were added. The router and strategy sources remain identical
to the previously qualified candidate. Completion timing for provider tests
depends on the isolated environment and observed outcomes; no completion time
is committed while that prerequisite is unavailable.

## Requested production deployment: December 8, 2026, 15:36 SGT

The user requested implementation of the latest shared runtime and follower
multiplier controls for the ordinary signals, including `OFB_Noise_Signal`.
The first VPS SSH preflight rejected the existing public key; the diagnostic
retry timed out. No installed files, broker settings or Auto Trading state were
changed. The current public HTTPS source address differs from recorded earlier
SSH source addresses. A source restriction is a hypothesis, not a confirmed
diagnosis. Windows App reachability and desired follower multipliers have been
requested from the user.

The [deployment preparation directory](../build/vps-qualification/production-deployment-20261208-3937e380/)
contains the immutable cutover archive, `Prepare-Upgrade.ps1`, a read-only
`Read-SSH-Access.ps1` diagnostic and `deployment-state.json`. The staging helper
was executed locally under PowerShell against a new temporary directory; all
eleven packaged asset hashes verified. It only extracts verified files to a
new directory and produces `staged.json`; it does not install a Function,
compile a study or activate trading. Local staging is not VPS installation.

Once access is restored, remaining deployment work is the current stopped/flat
inventory, backups, shared runtime/Function reference update, matching signal
compilation and installed verification. Preserve current quantities unless the
user specifies replacements. Keep real-account Auto Trading off during setup;
the lack of provider qualification remains explicit.

The user subsequently confirmed Windows App remains connected and supplied the
following fixed MNQ allocation. Only Rel Strength, Twin and VWAP are copied,
with follower multiplier `1.000`; Noise and Overnight have no followers.

| Account | Noise | Overnight | Rel Strength | Twin | VWAP ADX |
| --- | ---: | ---: | ---: | ---: | ---: |
| LFE050-SDHQ6271-TEST001 | — | 2 | 1 | 2 | 4 |
| LFE050-5964YKDN-TEST002 | 2 | — | 1 | 2 | 4 |

Apply `ContractsPerTrade=2` for Noise on TEST002, `NumContracts=2` for Overnight
on TEST001, `NumContracts=1` for Rel Strength, `Qty=2` for Twin and
`PositionSize=4`, `UseVolSizing=false` for VWAP. Preserve other strategy inputs
and established single-leader assignments. If no leader is established, use
TEST001 as leader and TEST002 as follower for the three copied strategies.
Do not leave a second independent source trading the same follower allocation.
Clear Noise/Overnight's persisted follower membership through the stopped
picker; a blank text input alone may not replace the saved selection.

These choices are saved in
[`requested-account-layout.json`](../build/vps-qualification/production-deployment-20261208-3937e380/requested-account-layout.json)
and the prepared deployment bundle. They are **not applied on the VPS**: the
new SSH retry still timed out. A read-only service/listener/firewall/key-source
diagnostic was requested through the working RDP session. No password or
private key is needed.

The user then reported that `sshd` is running and listening on port 22, but the
existing key is restricted to source `116.15.201.11`. The Mac's newly checked
public HTTPS address was `210.10.1.33`. No access rule was changed. The user
paused Mac deployment and checked out the branch in VS Code directly on the
VPS, so local continuation need not repair Mac SSH. The requested Git-delivered
handover is `docs/multicharts_vps_handover.md`, with its compact verified asset
archive under `multicharts/deployment/`. The reviewed trading sources and
production installation remain unchanged by publishing those documents/files.
