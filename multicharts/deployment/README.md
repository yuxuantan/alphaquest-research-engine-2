# VPS deployment handover

Read [`docs/multicharts_vps_handover.md`](../../docs/multicharts_vps_handover.md)
after pulling `codex/multicharts-order-mirroring` on the VPS.

`multicharts-vps-handover-20261208.zip` is the compact, deliberately tracked
deployment bundle. Its sibling `.zip.sha256.txt` records the archive digest.
It contains the pinned production runtime, matching source files, requested
account layout, read-only verification helper and evidence indexes. It does
not contain credentials, SSH private keys, the vendor SDK or the complete raw
qualification archive.

Extract into a new ignored `build` directory and run `Verify-Handover.ps1`
against the checkout before installing. All 43 payload files and 57 reviewed
source files were verified from a fresh extraction. The tested source
checkpoint remains `8a64f91d2b30da0465cfd9c365bfbbe164a367e6`; publishing this
handover does not change router logic or extend its qualification scope.

The bundle does not automatically install studies, change account selections,
send orders or enable Auto Trading. Follow the handover's stopped-state,
backup, installed-verification and provider-scope instructions.
