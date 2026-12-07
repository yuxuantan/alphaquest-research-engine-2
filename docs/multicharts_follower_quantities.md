# Per-follower contract quantities

December 5, 2026 source update to the redesigned order-mirroring mode. The
implementation and local verification are separate from the sealed December 4
Paper Trader release. That archive and the ordinary production Function have not been
updated by this change. The corrected v6 candidate completed scoped installed
Paper Trader qualification on December 8: 31 functional boundary receipts,
101 matched primary decisions and the required two-hour observation passed.
The isolated qualification host is now safely closed; production is unchanged. See the [installed qualification log](multicharts_installed_quantity_qualification.md).
SDK compilation is not evidence of broker execution.

## Configure quantities

1. Open **Follower Accounts**, then **Mirroring settings**. The existing
   Ctrl+left-click chart fallback still opens Follower Accounts.
2. Select the strategy's follower in **Follower route**. Each strategy–follower
   pair has its own saved settings, including when strategies share an account.
3. Select **Quantity mode (future trades)**:

   | Mode | Setting | Example when the initial leader quantity is 4 |
   | --- | --- | --- |
   | Copy leader | None; default for existing configurations | Follower 4 |
   | Fixed initial quantity | Initial contracts, 1–100,000 | Setting 2 gives follower 2 |
   | Multiplier | 0.001–1,000, in steps of 0.001 | Setting 1.5 gives follower 6 |

4. Review the sizing preview and select **Save for future trades**. Repeat for
   other follower routes. The trade list displays **leader**, **expected
   follower**, and **actual follower** quantities. Intentional sizing differences
   no longer count as an exposure discrepancy.

The policy is captured when the strategy episode first enters the router's
ledger. Editing settings does not resize an existing episode, including an
already captured pending entry. Existing trades remain under their saved
policy; a new episode uses the new settings. Account selection remains separate
from sizing, and the legacy exclusive-owner routing mode is unchanged.

## What the settings mean

Fixed initial quantity freezes a ratio against the first verified accepted
leader entry. Leader 4 with follower 2 establishes 2/4 for that episode. A later
authored increase to 6 maps to 3; a decrease to 2 maps to 1. The initial quantity
is not a maximum exposure cap. Simultaneous initial entry alternatives with
different leader quantities also use that episode's first accepted reference;
the setting does not independently reset to N on each order. The multiplier
instead retains its exact rational value, e.g. 1.5 is 1500/1000.

Order type, side, prices, time in force, revisions, withdrawals and attribution
continue to come from the strategy. Original leader quantities are retained for
verification separately from the projected follower orders. Sizing does not
convert instruments, change stop/target prices or recalculate a strategy's risk
budget from the follower's equity.

Whole contracts round down at cumulative boundaries, not independently for
every broker partial fill. Quantities that round to zero produce no order;
there is no implicit minimum-one override. Entries and deliberate partial exits
use stable authored order sequence, retained through journal recovery. For example,
leader 4 / follower 1 with two half-position targets allocates 0 contracts to
the first and 1 to the second. Three one-contract targets for leader 3 /
follower 2 allocate 0, 1, 1. Broker OCO stop/limit alternatives share their
tranche allocation; distinct tranches consume successive boundaries. Multiple
targets of the same kind partition their group's allocation.

An authored full-position exit covers the actual remaining contracts belonging
to that follower's strategy episode. A native stop or target uses its verified
leader price and the follower's actual remaining quantity. This prevents a
rounding remainder from being stranded at a full exit. Each exit is capped to
the remaining attributed position; separate physical fills and broker OCO races
can still require reconciliation. No SL or TP is created unless the strategy authored one.
A reversal retains its existing lifecycle barriers: close the attributed old
quantity and open a separately sized new episode. Opposing resting entry
acknowledgements do not determine the eventual filled direction.

Synchronization and market corrections compare actual follower exposure with
its sized expected exposure, rather than raw leader exposure. For leader 4,
expected follower 2 and actual follower 1, the correction is 1 contract. Existing
correction delay/deviation limits and explicit missed-entry Join/Skip choices
still apply. The expected exposure scales cumulative executions; different
physical fill timing can still cause a temporary discrepancy.

Shared-account reconciliation still sums actual attributed follower ledgers.
This feature does not implement account-wide entry restrictions, a hard contract
cap, DLL management or independent follower strategy decisions. See the
[existing design limits](multicharts_order_mirroring_release.md#limits-leader-dependence-and-account-policies).

## State and upgrade compatibility

Settings, the frozen ratio, cumulative executions, target allocation order and
queued exit semantics are saved in the existing journal. The new writer uses
typed batch version 24 in the corrected qualification candidate. Version 23
introduced quantities; version 24 additionally retains authored-order and OCO
fill-credit attribution. The reader supports formats 1–24, including immutable
fixtures emitted by the previous version-22 and version-23 writers. Historical
routes and trades default to Copy leader; changing future settings does not
reinterpret their quantities.

All participating charts must use the same rebuilt shared runtime. Preserve the
stopped workspace and complete state directory before an upgrade. Old binaries
cannot read newer state batches: a rollback needs the corresponding
pre-upgrade stopped backup, followed by reconciliation of actual broker state.
Do not put a new journal into an old runtime or delete state to bypass recovery.
The pinned strategy ID and saved follower membership continue unchanged.

## Reproduce local verification

Build using the verified installed SDK export and a new output directory:

```sh
.venv/bin/python scripts/check_multicharts_mirroring.py \
  --sdk-root build/multicharts-sdk --output <new-build-directory>
.venv/bin/python -m pytest tests/test_multicharts_capture.py -q
```

The focused C# reducer run includes unequal sizes in both directions, resting
brackets, partial targets and fills, OCO tranches, amendments, corrections,
native exits, separate/combined reversals, shared followers, reconnects, explicit
Join, historical state, policy freezing and allocation after peer retirement.
The build compiles the runtime, wrapper and all five signals against the SDK.
It also compiles Windows adapter checks; executing those checks requires Windows.

The compiled local reducer supports two focused commands:

```sh
/opt/homebrew/opt/dotnet@9/bin/dotnet <new-build-directory>/MirroringCheck/Check.dll --quantity-sizing
/opt/homebrew/opt/dotnet@9/bin/dotnet <new-build-directory>/MirroringCheck/Check.dll --quantity-benchmark
```

The benchmark requires 1,000 mapped sized orders, 1,000 source amendments and
10,000 settled follower amendments, with no pending commands or paused routes.
Its JSON reports local p99/max processing and retained managed-memory change;
it excludes disk persistence, native SDK dispatch and broker latency. It is not
an installed-chart latency comparison or a replacement for paper qualification.

Initial December 5 local results, preserved as historical evidence:

| Check | Result |
| --- | --- |
| Quantity-specific reducer checks | 152 passed |
| Complete focused mirroring reducer checks | 999 passed |
| Legacy routing checks | 181 passed |
| Qualification guards | 129 passed |
| Python capture/qualification checks | 63 passed |
| Runtime, wrapper and five signals | C# 5 compilation against the exported installed SDK passed |
| Synthetic sized-order profile | 1,000 mappings, 10,000 settled amendments, p99 2.863 ms, max 5.364 ms |
| Profile retained managed-memory delta | 443,288 bytes; a short local measurement, not a soak |

The [build and hash report](../build/multicharts-quantity-20261205-delivery/results.json)
and [profile JSON](../build/multicharts-quantity-20261205-delivery/quantity-benchmark.json)
are saved with the generated `AQOrderMirrorRuntime_8d8073e50853.dll` under
`build/multicharts-quantity-20261205-delivery/`. These generated artifacts are
local ignored build outputs, not files supplied by a source-only checkout.
That report's source hashes identify the December 5 snapshot, not the later
corrected v6 build. Its original standalone report leaves installed qualification
false; the separate December 8 installed record supplies the later paper evidence.
The current measured qualification runtime is
`AQMirrorQualificationRuntime_c829886b708a.dll`; primary callback p99 increased
from 1.8590 to 1.9854 ms (+0.1264 ms). Real Lucid/Rithmic orders and forced
shared-connection recovery were not tested.

For the installed paper check, use dedicated accounts and the existing scripted
qualification study. Configure leader 4 and followers 1, 2 and 3. Verify both
resting bracket legs before a target fill; amendments and a full stop/target exit
must retain the selected follower quantities. Repeat a partial target, reversal,
reconnect and overlapping strategy close. Verify actual order histories and
positions, not only the dialog's expected numbers. Inspect the frozen settings
after restart and verify that changing a future setting does not resize the
open trade. Keep this evidence separate from the earlier 1:1 qualification.

## Installed support boundaries

The current native-protection attribution uses the captured chart position and
whole-tick strategy average. Per-contract native attribution requires one owned
entry ticket; fractional chart averages or ambiguous entry children fail closed.
The installed partial-native test exercised cancel-and-replace. Same-ID reduction
of native generated protection retains fixture coverage only; authored priced
stop/stop-limit amendments were exercised separately. The original fractional
broker/chart-average incident was not reproduced with the new logger.

Paper reconnect changed physical generation metadata, so both routes isolated
without duplicates. Explicit cancellation, zero-fill review and Resume passed;
transparent automatic rebinding after a changed generation is not qualified.
Manual leader close left followers untouched. Their subsequent manual cleanup
fills were explicitly attributed and detached, preserving the distinction
between strategy-authored and manual actions. See the installed log for receipts.
