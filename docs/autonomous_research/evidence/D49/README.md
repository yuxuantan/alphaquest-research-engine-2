# D49 · Mac and Windows Drive rehearsal

31 December 2026 UTC · AAR-M23-005 / AT58 · [Scope](../../milestones/D49_machine_drill.md) · [Managed portal](../D48/README.md) · [Live synthetic recovery receipt](windows.json)

**Windows → Mac → Windows verified with synthetic data. [Private generation 1](#private-generation-1) subsequently passed Mac publication and Windows recovery.** The operator ran the helper on macOS. Windows verified the Mac receipt against the encrypted Drive history. The [round-trip receipt](roundtrip.json) records 57.33 seconds for the Mac leg and 32.11 seconds for the Windows return. These timings exclude environment setup, operator time and sign-in. They do not predict recovery times for a full historical library.

Generation 2 came from a different enrolled device with a macOS runtime manifest. Its encrypted return record bound generation 1 to the original proof. A second client saw ownership and refused a claim. The Mac released its publication and restored it. Windows reopened both downloads, published and released generation 3, then restored it with a separate pairing from a fresh local folder. The 11,760 bars, one REJECT verdict, 30 attempted grids and the source, access, registry, ZIP and report hashes matched. This exercises refusal after an observed claim. A simultaneous live contention race remains untested.

## Find the original development library

The first [finder](../../../../scripts/aq_drive/find_d31.py) found the original report. After the ownership check cleared, its single-dataset rule stopped the inspection. The [updated comparator](../../../../scripts/aq_drive/reconcile.py) handles the earlier [M9 development extract](../M9/README.md). Use the new two-file Python archive alongside the original kit. Close the original development portal. Run in Mac Terminal with the existing D49 environment.

```sh
"$HOME/Library/Application Support/AlphaQuest/D49/venv/bin/python" -I "$HOME/Downloads/AQ-D49/find_d31_v2.pyz" --search "$HOME/alphaquest-research-engine-2/build/nq-h1-2023/library"
```

The helper searches accessible folders under the user's home and AQ's application data folders, skipping symlinks, common private and dependency folders and the rehearsal. It matches the archived session ID and report SHA-256 before opening any catalogue. An optional `--search "/absolute/path/to/project"` narrows the search. Multiple matches stop for review. The operator must still account for inaccessible libraries, other machines and later work. The helper stages the closed eligible library on the Mac. The path stays in `d31-review.json` under the private D49 work folder. Only the comparison receipt with counts and digests goes into the shared folder. No network call or historical launch.

**Source review v2.** The original verified D31 inventory contains 712 grids on the longer NQ development file and eight on the earlier extract across four saved reports. Windows reproduced the earlier SHA-256 from D26 using the original header, line endings and New York timestamps from January 1, 2023 at 18:00 inclusive through June 30 at 18:00 exclusive. All 176,550 rows of that subset are already within the longer development period. The two counts must never be added together as independent evidence.

Require D31's original dataset ID and source hash. The only permitted companion is the exact M9 digest and row count with the saved instrument and timezone. Verify its four original report seals when present, every prior grid and the full inventory. Reject unrelated datasets before copying. Keep the originals intact. Refresh the Windows comparison from the closed library for the v2 receipt. Do not substitute the old review digest.

The archive contains `find_d31.py` as `__main__.py` and `reconcile.py` as `aq_d31_reconcile.py`. Its SHA-256 on the Mac matched `4b6f9900996a1200bbdbfbe363bf34f36d2bb159348d20fba8635afe432a40d2`. Four focused checks in `tests/test_drive_rehearsal.py` passed in 11.27 seconds with one existing Starlette warning. They cover interval endpoints, unexpected sources, mismatched IDs, changed seals, duplicate matches, staging and repeat checks. Use the comparison in step 5 after receiving history.json. The synthetic return has already completed.

## Observed evidence

The existing AQ API accepted a newly generated flat development control in an isolated library. The research program produced 11,760 bars, one REJECT report and 30 attempted grids. The dedicated Google account accepted an encrypted 149,597-byte generation plus claim, publish and release records. A second reader with a fresh local directory replayed Drive, downloaded and decrypted generation 1, restored a passive copy and reopened the application in 5.41 seconds including setup. The report, ZIP, dataset, access history and inventory digests matched. No owner remained. No real Mac runtime, real simultaneous claim or historical upload is implied by this measurement.

The separate closed Windows inspection verified the D46 package against the original dataset and reviewed 720 prior grids. This library has zero merged attempts, research sessions, report runs or access events. Its comparison receipt stays outside Git. The original Mac library is a candidate for authority because it holds historical reports and access records that the D46 recipient lacks. No import, raw database merge, historical research, external model request or Git push. Keep both originals and the separate D47 backup.

Implementation `a37f626`. Run from the [D48 environment](../D48/README.md#verification) with a fresh short test directory and ALPHAQUEST_PROP_BACKEND set to python.

```powershell
& $p -m pytest -q --tb=short tests/test_drive_rehearsal.py tests/test_drive_sync.py tests/test_research_backup.py tests/test_research_code_backup.py
```

40 passed in 64.34 seconds with one Starlette test-client deprecation warning. The two rehearsal tests passed again after adding a final source and staged copy check. Bash syntax passed on Windows. The simulated round trip used separate credential stores and a Drive double. It checked occupied-owner refusal, recovery, return to generation 3, stable repeat verification and rejection of missing proof and wrong platform. The generated library comparison preserved the source, ignored unrelated siblings and rejected missing grids, altered receipts, additional attempts and new Windows notes. The Mac shell and Keychain still require a real run.

## Resume the existing rehearsal

These instructions document the completed synthetic transfer. Keep its profiles separate from any historical workspace.

**Transfer update.** All eight files were copied over the dedicated `\\tsclient\AQ-D49` mapping. The VPS compared seven files to the local kit. The received Git bundle had the expected 269,032,512 bytes. Its independent readback was interrupted by the Remote Desktop disconnect. On a fresh Mac checkout the recovery helper verifies the bundle SHA-256 against the pinned manifest before cloning. No need to run prepare, generate another ticket or extract the fallback ZIP. Run the following command in Mac Terminal from the account that owns Downloads.

```sh
bash "$HOME/Downloads/AQ-D49/mac_rehearsal.sh" 31480e86e8afc55c21d44d961a38a67b3cc00c5863628635b3b729d9f1e6ee5f
```

Follow steps 3 and 4 below. Reconnect the same Remote Desktop session to make the receipts visible to Windows. Use the dedicated kit path in step 5.

**Do not run prepare again.** On Windows start in the feature checkout. The sender profile and synthetic proof already exist. Do not paste any ticket, credential, key, or private receipt in chat.

The approved kit is already prepared under `%LOCALAPPDATA%\AlphaQuest\Research\D49\AQ-D49` on the VPS. Its sibling `AQ-D49.zip` contains the same eight verified files under one AQ-D49 folder. Keep it private. Skip invitation generation for this kit. The trusted SHA-256 of Code-D49/code.json for the packaged `9b2901c` checkout is `31480e86e8afc55c21d44d961a38a67b3cc00c5863628635b3b729d9f1e6ee5f`. Further documentation commits do not change the kit.

If the Mac Downloads mapping is read-only, create `~/Downloads/AQ-D49` on the Mac and redirect only that empty folder with write access. In that case use `\\tsclient\AQ-D49` for the Windows kit path. Alternatively, transfer the ZIP via Windows App file copy and paste if enabled, extract it in Mac Downloads and check the script digest before running it. The Mac can write its own receipts into the extracted directory even when Windows only has read access. Never place a private research recovery code there.

```powershell
$p = (Resolve-Path 'build/aar43/venv/Scripts/python.exe').Path
$env:ALPHAQUEST_PROP_BACKEND = 'python'
$base = "$env:LOCALAPPDATA\AlphaQuest\Research"
$drill = "$base\D49"
$kit = '\\tsclient\AQ-D49'
```

1. After transfer approval, use a new private Mac Downloads/AQ-D49 folder containing the verified Code-D49 directory, the [Mac helper](../../../../scripts/aq_drive/mac_rehearsal.sh), the dedicated desktop OAuth **client configuration only** as desktop.json and an invitation generated with the following command. The invitation contains a disposable synthetic key. Never reuse this procedure for a private recovery key. Do not copy the Windows refresh token, vault, or profiles. The code kit is private and includes local branch history. Transfer directly over the authorized Remote Desktop path.

```powershell
& $p -m scripts.aq_drive.rehearsal invite $drill --ticket "$kit\synthetic.ticket"
```

2. Compare the Mac script hash to `bd7367ef8218bd6b1001c84414ab8c7f13f138f3f94705d4d2a64810adfc6c08`. Supply the trusted Code-D49 code.json SHA-256 from Windows to the script. It restores to a separate local checkout under the Mac user's Library/Application Support/AlphaQuest/D49 and installs the matched Python environment. It requires Git, uv or Python 3 with venv, and access to the package repositories. No original checkout or library is overwritten.

```sh
shasum -a 256 "$HOME/Downloads/AQ-D49/mac_rehearsal.sh"
bash "$HOME/Downloads/AQ-D49/mac_rehearsal.sh" TRUSTED_CODE_JSON_SHA256
```

3. Sign in to the same dedicated account and type CONNECT after checking the account locally. The Mac must receive generation 1, compare the actual report and ZIP downloads, observe a refused competing claim, publish generation 2 with an encrypted receipt and recover it independently. The helper saves mac.json in the kit after recovery. If consent expires, add `reconnect` after the digest. Preserve the existing profile if anything fails.
4. The optional Mac history prompt accepts the absolute path to the **closed original development library** containing datasets.sqlite3 and backtests.sqlite3. Leave blank if uncertain. The helper uses the original AQ-development-transfer.zip in Downloads. It checks the isolated library, creates a separate local staged copy, validates the report, dataset, inventory and all prior grid digests, and emits history.json containing counts and digests. It never uploads the library. Retain this receipt privately. The selected root must contain only eligible development material.
5. On the VPS, verify the Mac receipt and the Drive return against the Windows proof. A fresh pairing also has to recover generation 3. Then recheck the original Windows library against the Mac history receipt.

```powershell
& $p -m scripts.aq_drive.rehearsal finish $drill --receipt "$kit\mac.json"
if ($LASTEXITCODE) { throw 'Rehearsal incomplete' }
& $p -m scripts.aq_drive.reconcile --receipt "$kit\decision.json" compare "$base\NQ-D31" "$kit\history.json"
if ($LASTEXITCODE) { throw 'Keep both originals separate' }
```

## Closed library decision

31 December 2026 UTC. The Mac v2 receipt matched the fresh Windows handoff reference. The longer source has 2,281,650 bars. Both development sources were verified. The Mac copy accounts for 23 sessions, 48 saved backtest runs, 67 access events and all 720 reviewed grids, with zero additional grids. Windows checked the original package, the earlier extract and the empty recipient history. Windows also verified the returned decision file by SHA-256 in the redirected folder. The private receipts and source paths stay outside Git.

Select the complete staged Mac copy. Keep both originals and the D47 independent backup. There is no reason to merge the 720 attempts into an empty Windows database. The comparison covers these two libraries only. Windows compared the Mac evidence by receipt. A separate cold restore must still verify the full backup on Windows.

## Before private activation

Review additional work, external attempts, original and staged file contents, reservations and access events. A hash comparison cannot account for unseen libraries. Preserve independent backups. Do not upload a mixed library or any protected final history. A successful rehearsal cannot grant a historical research run. Keep originals closed and recheck the staged copy immediately before approved publication. In the Mac shell set `original` to the same absolute library path.

```sh
work="$HOME/Library/Application Support/AlphaQuest/D49"
cd "$work/checkout"
export ALPHAQUEST_PROP_BACKEND=python
p="$work/venv/bin/python"
"$p" -m scripts.aq_drive.reconcile --receipt "$HOME/Downloads/AQ-D49/decision.json" recheck "$original" "$work/staged"
```

Only after a successful recheck and approval of the actual contents, use the [one-time D48 initialization](../D48/README.md#activate-once-only-after-a-separate-data-decision) with the Mac staged workspace as the source and a **new** private profile. Store its recovery code independently and pair a new Windows profile privately. Verify the first cold restore before retiring any originals. Keep the rehearsal and private profiles separate. A failed check leaves private activation pending.

## Approved activation

The operator separately authorized encrypted backup of the reconciled development copy, future managed backups and pairing for VPS decryption. Use the private D49 directory with the completed three-generation drill. Keep credentials, private receipts, paths, bundles and recovery codes out of Git. The redirected directory is only a file exchange.

1. On the VPS use the D49 environment with the Python backend. Run `& $p -m scripts.aq_drive.activate_d31 $drill` where `$drill` contains the local rehearsal and review receipts. It rechecks the original closed Windows workspace, rehearsal and account. It saves a new recipient private key in Credential Manager and packs the public key, review and helper in `activate_d31.pyz`. Copy only this bundle to the redirected kit and compare its SHA-256 against the independent VPS value before running it on the Mac.
2. Close the original Mac portal. Use the D49 interpreter with the trusted digest supplied separately. The new Mac profile is beside D49 in the local AlphaQuest application support directory.

```sh
kit="$HOME/Downloads/AQ-D49/activate_d31.pyz"
[ "$(shasum -a 256 "$kit" | cut -d' ' -f1)" = "$expected" ] &&
  "$HOME/Library/Application Support/AlphaQuest/D49/venv/bin/python" -I "$kit" --publish-development-only
```

3. Expect a released generation 1 and a public pairing receipt SHA-256. Keep the local Keychain and independent recovery code private. The helper seals the D48 pairing material to the VPS recipient using PyNaCl SealedBox. Only the ciphertext crosses the share. After an interruption, preserve the profile and reuse the same verified bundle. Stop on a changed source or profile. Never start another independent generation.
4. On Windows copy `pairing.enc` into the private drill folder without replacing an existing different file. Supply the printed Mac digest as `$responseSha`. Run `& $p -m scripts.aq_drive.activate_d31 $drill --restore $responseSha`. Expect the verified local generation and a private `private-restore.json` with two datasets, 23 sessions, 48 saved runs, 720 grids and 67 events. The temporary restore must match the bytes and inventory of the reviewed Mac stage. The unclaimed profile retains the verified local ZIP. No portal starts. Local working copies and vault ZIPs need local disk protection. Encryption on Drive cannot protect against a compromised enrolled device.
5. Store a separate offline recovery code using the [D48 interactive recovery command](../D48/README.md#activate-once-only-after-a-separate-data-decision) on a trusted machine. Use only the managed `NQ-Drive` profiles with the platform handoff flag for future work. After an idle session wait for **Ready for handoff** and an unclaimed owner before moving machines. A still-running session has local progress until it settles. Preserve the computer holding unpublished work.

### Verification and remaining work

The five focused cases in `tests/test_drive_rehearsal.py` passed on Windows. The new generated control used the same SQLite capture as the Mac stage. A direct filesystem copy in the initial fixture had different SQLite headers. Using the actual capture path preserved strict file checks. A changed stage and wrong account blocked publication. A lost archive response followed by retries produced exactly one archive with claim, publish and release records. A damaged pairing response failed before enrollment. Two passive restores matched all 30 synthetic attempts and left the workspace unclaimed.

The private VPS preparation checked the dedicated account and Windows history again. The transferred activation bundle matched on readback. The private verification below followed the synthetic rehearsal.

**Proposed next pilot.** After storage verification, exercise one bounded development session with an advisory planner on generated inputs. Persist the proposals, accepted and rejected choices, budget and stop reason. Verify recovery after interruption and cross-host readback without repeating completed work or restoring consumed allowances. Keep deterministic selection and rejection authoritative. Recurring schedules are blocked by the managed launcher. Historical execution and model calls each require separate authorization. D45 did not qualify autonomous AI selection.

## Private generation 1

31 December 2026 UTC · AAR-M23-005 / AT58 · eaf58ac. The Mac published and released generation 1 on the dedicated Drive. On Windows the activation bundle and sealed response matched their independently supplied SHA-256 values. The helper rechecked the closed Windows recipient, paired a new profile, downloaded the encrypted archive, authenticated it and restored a temporary working copy under the Windows/macOS compatibility check. Pairing and verification took 27.28 seconds on the VPS, excluding the redirected file transfer and Mac publication.

All 1,564 restored files and the closed catalogue matched the reviewed Mac stage. The inventory contained two datasets, 23 sessions, 48 saved backtest runs, 720 grids and 67 access events. The temporary restore closed and the verified local ZIP remained in the profile vault. A separate process reopened the profile and checked the local archive, Mac runtime manifest, Drive metadata and claim → publish → release history. Generation 1 was unclaimed with no pending work. No portal started. No original was replaced, merged or used for new research.

Drive recorded 61,205,690 encrypted bytes. Account usage was 68,000,374 bytes against AQ's 12,000,000,000-byte ceiling at the check. Full snapshots accumulate. Review available storage before long programs. The private restore receipt stays outside Git. The following commands assume the existing D49 installations and paired profiles. Do not repeat initialization.

### Save a recovery code privately

Use a trusted Mac terminal without recording or screen sharing. Store the output securely offline, separate from Drive, the redirected folder and the machines. Never paste it into chat. Independent storage of that code has not been confirmed.

```sh
work="$HOME/Library/Application Support/AlphaQuest/D49"
cd "$work/checkout" && ALPHAQUEST_PROP_BACKEND=python "$work/venv/bin/python" -m scripts.aq_drive --profile "$work/../NQ-Drive" recovery-code
```

### Start one managed portal

In PowerShell from the Windows repository root use the following.

```powershell
$env:ALPHAQUEST_PROP_BACKEND = "python"
& .\build\aar43\venv\Scripts\python.exe -m scripts.aq_drive --profile "$env:LOCALAPPDATA\AlphaQuest\Research\NQ-Drive" serve --allow-platform-handoff
```

For macOS use the following from Terminal.

```sh
work="$HOME/Library/Application Support/AlphaQuest/D49"
cd "$work/checkout" && ALPHAQUEST_PROP_BACKEND=python "$work/venv/bin/python" -m scripts.aq_drive --profile "$work/../NQ-Drive" serve --allow-platform-handoff
```

Visit [Research storage](http://127.0.0.1:8765/storage) locally. Starting the launcher claims the workspace when available. Leave it running through settlement and backup. For manual handoff select **Back up and switch machine**. Wait for **Ready for handoff**, **Unclaimed** and the expected published generation before stopping the launcher with Ctrl+C or opening it elsewhere. Automatic post-session publication has synthetic coverage. The private verification used passive restore only. A running session still depends on its current machine. No always-on synchronization service, historical research run or model request was started.
