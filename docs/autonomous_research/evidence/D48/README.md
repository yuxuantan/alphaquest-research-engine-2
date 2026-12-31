# D48 · Google Drive handoff for development research

31 December 2026 UTC · AAR-M23-005 · AT57 · [Scope](../../milestones/D48_drive_sync.md) · [Continuity plan](../../research_continuity.md) · [Windows snapshot verification](../D47/README.md)

**At D48 the VPS was connected for synthetic testing only.** [D49](../D49/README.md#private-generation-1) records the later private activation. Google sign-in, refresh from Windows Credential Manager, quota lookup and a single encrypted synthetic upload, SHA-256 comparison, download and decryption succeeded against the dedicated account. A small test file remains in an AQ folder. Its temporary test key was discarded. No historical files, source code or private workspace were sent. No ongoing service was installed. No new authorization for historical experiments, external models, merging old attempts or protected data follows from storage access.

## What to expect

Use the managed launcher on both machines. Open [Research storage](http://127.0.0.1:8765/storage) on the machine running the command. Startup looks up the latest published generation, verifies it, checks ownership, then opens a local working copy in the ordinary AQ portal. The **Research storage** link is in Research. An occupied or unverifiable workspace stays closed. Select **Sync and open** after the other machine finishes. Check the generation and owner before starting work.

- Leave the launcher running. After the last new session settles and requests and other jobs drain, AQ closes the portal, takes a full [D47 snapshot](../D47/README.md), encrypts it, verifies the upload, publishes the new generation and releases ownership. Closing a browser tab is fine. Open tabs return to storage. There is no need to synchronize live SQLite files.
- **Back up now** closes, saves and reopens the same workspace under the current owner. **Back up and switch machine** saves and releases it. Use this after changing notes or viewing data without running a session. Wait for **Ready for handoff**, **Unclaimed** and the expected new generation before switching. After handoff use Ctrl+C to stop the local launcher. Stopping it early retains ownership. Restart the same profile on the same machine.
- Only a closed, self-contained development workspace is eligible. Keep the exact D46 handoff files if present, the entire `library` and private decision notes in `notes` under the working directory identified by `active` in the local profile's `state.json`. Never include credentials. Do not edit during backup. Preserve code, the original Mac evidence, other files and an independent offline copy separately.
- This launcher accepts development market studies and research calibration sessions. It blocks ordinary non-research edits, final holdout launches and enabling recurrence. D47 rejects unsettled work, OOS records, unsupported external dependencies and Prop Sim recovery. A manual AQ server, old workspace or different profile initialized independently is outside the ownership check. Never run it alongside the managed copy.

## Prepare both machines

The VPS already has the optional packages and a dedicated sign-in under its current Windows user. Run commands from the project root. For a new installation, recover the correct Git tree **and exact runtime bytes**, including line endings. Use the [local recovery kit procedure](../D47/README.md#separate-checkout-drill--31-december-2026-utc) with a kit containing D48. Verify the code.json and helper digests independently before using the helper. Never send a key or desktop client in chat.

Install the optional packages into a separate target. Adding them to the AQ virtual environment changes numerical provenance. AQ_DRIVE_DEPS can point to a different private dependency directory. On this VPS the existing interpreter and default dependency directory are ready.

```powershell
$p = (Resolve-Path 'build/aar43/venv/Scripts/python.exe').Path
$env:ALPHAQUEST_PROP_BACKEND = "python"
$profileDir = "$env:LOCALAPPDATA\AQSync"
# Fresh Windows installation only
& .tools/uv/uv.exe pip install --python $p --target build/aar43/drive-deps -r scripts/aq_drive/requirements.txt
```

On the Mac use a separate checkout and virtual environment. This example targets the Windows D48 package list. Check it against the kit's environment.json. The example assumes Git, uv, the matching Python and a verified D48 checkout.

```sh
uv venv --python 3.12.16 .venv
export ALPHAQUEST_PROP_BACKEND=python
p=.venv/bin/python
uv pip install --python "$p" -e '.[dev,browser]' -c requirements.lock colorama==0.4.6 tzdata==2026.6 psutil==7.2.2
uv pip install --python "$p" --target build/aar43/drive-deps -r scripts/aq_drive/requirements.txt
"$p" -m scripts.aq_drive.connect --client "$HOME/Downloads/your-desktop-client.json"
```

Use the same desktop OAuth client and dedicated Google account on both devices. Sign in separately and type CONNECT only after verifying the account shown locally. The [desktop flow](https://developers.google.com/identity/protocols/oauth2/native-app) uses PKCE, state and a temporary loopback callback. The requested [drive.file scope](https://developers.google.com/workspace/drive/api/guides/api-specific-auth) covers files available to this app. Reconnect on authorization expiry. Google's [testing-mode expiry rules](https://developers.google.com/identity/protocols/oauth2#expiration) can require this after seven days. On Windows the reconnect command is `& $p -m scripts.aq_drive.connect --client $clientPath` with the actual local client path.

## Activate once, only after a separate data decision

1. Rehearse the handoff with synthetic material first. Reconcile the original Mac session history, later attempts and access records with the Windows D46 receipt. The reviewed 720 grids are still unmerged. Preserve both originals. Select a single eligible, closed, authoritative workspace and verify an independent D47 backup. Obtain permission for its contents to be stored off-machine. The Google test approved here covers synthetic data only.
2. The following command **uploads the chosen development workspace**. Run it once on the authoritative machine only. Enter the path to the parent of `library`. Keep the new profile private, outside Git, outside synced folders and separate from the original. On failure after profile creation, restart with `serve` on the same profile.

```powershell
$source = Read-Host 'Authorized closed workspace folder'
& $p -m scripts.aq_drive --profile $profileDir initialize --source $source --publish-development-only
if ($LASTEXITCODE) { throw 'Check the profile before retrying' }
& $p -m scripts.aq_drive --profile $profileDir recovery-code
```

3. Save the recovery code immediately in independent secure storage. It contains the encryption key and a history checkpoint. Avoid terminal logs, screen sharing and clipboard history. Retrieve it again after stopping the supervisor to update the checkpoint. On the second machine pair with the code at the hidden terminal prompt. Never copy a profile or initialize a second master.

```sh
profile="$HOME/Library/Application Support/AQSync"
"$p" -m scripts.aq_drive --profile "$profile" pair
```

4. On the machine where you intend to work, run the applicable command. Set ALPHAQUEST_PROP_BACKEND to python again in each fresh shell on both machines. Keep the port on loopback. There is no inbound public service or Google Drive desktop sync requirement.

```powershell
& $p -m scripts.aq_drive --profile $profileDir serve --allow-platform-handoff
```

```sh
"$p" -m scripts.aq_drive --profile "$profile" serve --allow-platform-handoff
```

Without the flag, D47 requires the original engine. With it, only a new development working copy may cross Windows and macOS with matching Python implementation and patch version, package names and versions, lock bytes, all engine source hashes, calendar and two Python backend identities. File order, platform path separators and interpreter build text can differ. Historical seals and reuse checks remain unchanged. Native binary differences or other mismatches block the move. This comparison was simulated on Windows in D48 and exercised on a physical Mac in D49.

## Failure recovery and privacy

| Situation | What AQ does and what to check |
|---|---|
| Lost connection or expired consent | New sessions require a current ownership check. When local settlement succeeds, the backup stays in the profile vault. The managed launcher retries pending post-session publication up to three times after 15, 30 and 45 seconds. Reconnect if needed and select **Retry pending sync** on the same device. An interrupted initial publish may also need **Sync and open**. |
| Other machine owns the workspace | Return to that machine and complete handoff. There is no timeout takeover. If it is lost, isolate it, revoke its access and preserve all evidence. Pair a trusted profile for inspection. Reconcile outstanding jobs and access history before authorizing a replacement authority. |
| Need an earlier report | Select **Restore copy**. The application downloads, authenticates and restores to a new local `recovery-*` folder under strict D47 compatibility. Use the matching source environment. The current generation and its ownership stay unchanged. Leave this copy passive. Never use it to restore consumed grants. |
| Corruption, disagreement or unsettled local job | Preserve the entire profile, local generations, original machine and other copies. Check the original runtime and ledger offline. There is no automatic database merge, deletion or recovery of uncommitted in-flight work. A missing key requires another enrolled device or the saved recovery code. Losing both makes cloud decryption unavailable. |
| Quota warning | Usage is account-wide. The launcher checks a ceiling of 12 decimal GB or the reported limit if lower, with a small reserve. It shows warnings at 75%, 90% and 98% of that ceiling. Every generation is a full compressed copy. No pruning, paid plan upgrade or fallback is implemented. Free unrelated space or plan a separately verified migration before hitting the ceiling. Monitor local disk too, including retained working directories and staging. |

**Protection boundaries.** The app uses [libsodium authenticated streaming encryption](https://doc.libsodium.org/secret-key_cryptography/secretstream) with a random workspace key. Records and archives bind to the account, history, folder, object ID and purpose. Drive can see sizes, timing, opaque names and the folder. Workspaces, staging files and local ZIPs are plaintext on the host. Use private disk permissions and disk encryption. The key and refresh credential reside in Windows Credential Manager or macOS Keychain. A compromised logged-in machine may be able to use both and access or delete app files. Keep independent offline backups and the recovery code off the VPS.

Each claim, publication or release uses the preceding record's [pre-generated Drive ID](https://developers.google.com/workspace/drive/api/guides/create-file). Clients check the winner by reading and authenticating that exact ID. The linked records carry ownership and parent hashes. A saved checkpoint detects missing previously accepted history on a fresh replay. Files are create-only by client convention. Google Drive does not enforce immutability here. A fresh device cannot independently discover an entire missing suffix newer than its trusted checkpoint. Save updated checkpoints separately. Long histories take more requests to replay. [Resumable uploads](https://developers.google.com/workspace/drive/api/guides/manage-uploads) use 8 MiB chunks and bounded status probes. After process loss the client checks the reserved file ID and verifies any completed transfer before proceeding. Partial uploads may be sent again.

## Verification

Implementation `a960e6c`. [Chrome screenshot](storage.png) · [Dashboard response](status.json) · [Checksums](SHA256SUMS.txt). These artifacts show synthetic data with a simulated provider. The 11.6 GB of 15 GB warning is a test value. The live Google test was limited to the small synthetic file described above.

From the [Windows test environment](../D43/README.md), with the separate dependencies installed, use a fresh short temporary directory. No Google sign-in is needed to run the tests.

```powershell
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = 'chrome'
$env:PYTEST_ADDOPTS = "--basetemp=build/aar43/t$([guid]::NewGuid().ToString('N').Substring(0,8))"
& $p -m pytest -q --tb=short tests/test_drive_sync.py tests/test_drive_sync_browser.py tests/test_research_backup.py tests/test_research_code_backup.py
```

39 passed in 73.27 seconds. One Starlette test-client deprecation warning. All temporary servers stopped. The AQ engine digest remained `0029e6ea2c144a987554ca46208996956f76bc122fb686f1a319af85b907e0b5`.

- Chrome opened the existing Research screen and returned to storage. Back up now advanced generation 1 to 2. Handoff published 3 and removed the owner. The second profile saw 11,760 synthetic rows and zero sessions. Restoring 1 produced a fresh copy while 3 stayed current.
- A separate synthetic qualification ran through the normal API without browser polling. After automatic publication the second profile returned the same REJECT verdict, 30 inventory rows, one session and a downloadable ZIP. Restart after settlement also triggered handoff.
- Competing claims produced one owner. Tests covered changed history during startup, offline publication and restart, quota refusal, lost archive, publication and release responses, damaged content, account and key mismatches, scope and callback checks, and runtime incompatibility. Wrong-owner operations failed. No real two-device contention, long-running transfer, private data upload, live Mac, VPS-loss drill or measured off-host recovery objective was tested.

**Next drill.** After separate authorization, use a disposable synthetic workspace with both physical machines and the dedicated account. Compare generation, source, verdict and ZIP seals in both directions, exercise refusal while the other owner is active, then restore with only the recovery code and a clean profile. Measure elapsed time and data loss before adopting this for the reconciled private history.
