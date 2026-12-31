# D47 · Backup and recover a closed AQ development workspace

31 December 2026 UTC · AAR-M23-003/004 · AT56 · [Scope](../../milestones/D47_closed_backup.md) · [Continuity plan](../../research_continuity.md) · [Synthetic seals](synthetic.json) · [Checksum](SHA256SUMS.txt)

**Windows backup and restore verified.** The first private snapshot is in `%LOCALAPPDATA%\AlphaQuest\Research\Backups\NQ-D31\00000001`. The original is still `NQ-D31\library`. Leave the drill copy `Recovery-D47` closed. The private workspace, code package and recovery copies remain on the same VPS. No off-machine protection, encryption, automatic schedule or distributed ownership mechanism has been enabled.

## Backup after a session

1. Finish or stop work through the normal portal, check settlement, disable calendars and stop the isolated portal. Preserve any newer research and reservations on other copies. Use a dedicated, development-only workspace. Leave protected and mixed libraries under their existing controls.
2. Store AQ data in the workspace's `library` directory. Keep the original six D46 files at the workspace top level, if present. Put private research notes, external evidence and the next permitted action under `notes`. Include failed hypotheses, prior work on other machines, pending charges and exhausted grants. Never include credentials, trading accounts, virtual environments or unrelated files. Files elsewhere require separate preservation.
3. From a clean feature checkout, use the locked Python environment. Replace the example paths as necessary. The first generation already exists on the VPS. Keep a separate trusted record of each accepted digest. Obtain the previous pin from that record. An adjacent checksum alone cannot establish who created an archive.

```powershell
$p = (Resolve-Path 'build/aar43/venv/Scripts/python.exe').Path
$base = "$env:LOCALAPPDATA\AlphaQuest\Research"
$vault = "$base\Backups\NQ-D31"
$parent = Read-Host 'Last accepted workspace SHA-256'
& $p -m scripts.research_backup backup "$base\NQ-D31" $vault --development-only --parent $parent
```

## Separate checkout drill · 31 December 2026 UTC

The `Code-D47-v2` package captured commit `2e0fba1` and the full local branch. The packaged helper verified the bundle and recovered a clean checkout in a new directory. A fresh Python 3.12.16 virtual environment used 32 cached packages plus the existing matching psutil 7.2.2 installation, which was absent from the cache. AQ project metadata was regenerated using cached build dependencies. All 33 installed dependencies passed the environment check. No dependency binaries are bundled.

That checkout reported an exact engine match for generation one. Restoring to another temporary directory reproduced the first drill's entire file inventory and catalogue summaries. The private receipt is `%LOCALAPPDATA%\AlphaQuest\Research\Backups\D47-recovery.json`. It names the current code and data packages and their pins. Keep an independently trusted copy of those pins. Use the v2 kit for recovery. The earlier `Code-D47` and the two test checkouts are test artifacts. Only the original NQ-D31 workspace is the working library. This drill reused the Windows host and base interpreter.

Omit `--parent` only for the first generation in an empty, separate vault. Record the new generation number and SHA-256 after success. The previous generation remains available. A new generation is a complete ZIP with a manifest and a sibling checksum. Budget room for two expanded copies plus the ZIP while saving. Verification unpacks one copy into temporary storage. Operate only on a trusted machine with private local temporary storage.

4. Save the branch and exact runtime files again when the code or environment changes. Use a fresh output directory outside the checkout. The command requires Git, the project environment, a local branch and a clean working tree. Record the printed SHA-256 of `code.json` separately. Retain this entire directory together with the data generations that use it.

```powershell
& $p -m scripts.research_code_backup save "$base\Backups\Code-new"
```

## Recover on another compatible Windows installation

Bring the accepted workspace ZIP, matching code directory and independently recorded pins to trusted local storage. Keep the old writer stopped. Use a new destination with an existing parent. The recovery helper needs Python 3.12 and Git. Verify the helper before executing it. The example uses the latest D47 code package.

```powershell
$base = "$env:LOCALAPPDATA\AlphaQuest\Research"
$code = "$base\Backups\Code-D47-v2"
$checkout = "$env:LOCALAPPDATA\AQ-restored"
$cpin = Read-Host 'Trusted code.json SHA-256'
if ((Get-FileHash -LiteralPath "$code\code.json").Hash -ne $cpin) { throw 'Wrong code receipt' }
$m = Get-Content -Raw -LiteralPath "$code\code.json" | ConvertFrom-Json
$helper = "$code\research_code_backup.py"
if ((Get-FileHash -LiteralPath $helper).Hash -ne $m.helper) { throw 'Changed recovery helper' }
py -3.12 $helper restore $code $checkout --sha256 $cpin
if ($LASTEXITCODE) { throw 'Restore stopped' }
Set-Location -LiteralPath $checkout
```

This clones the local branch bundle, removes the temporary remote, checks Git objects and restores only tracked runtime files that agree with Git after normalizing line endings. It verifies both the resulting bytes and the Git tree. Keep the original remote URL separately. Restore credentials independently. No push or pull is required.

Rebuild the environment using the [Windows setup](../D43/README.md), `requirements.lock` and the saved `environment.json`. Use the recorded Python build, package versions and backend identities. The package inventory supplies version information only. Wheels, Python binaries and native build tools are separate dependencies. Set `$p` to the absolute path of the recovered virtual environment's Python executable. Ensure the active checkout is on the import path. A fresh checkout in the Windows drill lacked the local AQ distribution metadata. With the matching environment and build dependencies already cached, this regenerated it without installing build tools into the runtime.

```powershell
$env:PYTHONPATH = $checkout
uv run --offline --no-project --python $p --with 'setuptools>=75' --with 'Cython==3.3.0' python setup.py egg_info
```

Inspect a trusted snapshot with no portal running. Select the latest accepted generation from your independent record. These examples use the first generation.

```powershell
$archive = "$base\Backups\NQ-D31\00000001\workspace.zip"
$pin = Read-Host 'Trusted workspace SHA-256'
& $p -m scripts.research_backup inspect $archive --sha256 $pin
if ($LASTEXITCODE) { throw 'Inspection stopped' }
& $p -m scripts.research_backup restore $archive "$base\Recovered-new" --sha256 $pin
```

Inspect reports compatibility separately. Restore blocks on a mismatched engine, dependency lock or Python version, future snapshot timestamp, existing target or newer sibling generation in the numbered vault. An isolated file cannot reveal a missing later snapshot. A matching digest and runtime do not grant ownership, research authorization or access to withheld history. Keep older copies offline. Check all external attempts, commitments and newer access records before selecting the restored `library` as the sole working root. Portal startup may run recovery handlers. This tool does not start the portal.

## What is checked

* The workspace must have an AQ lease marker. The backup takes the portal's exclusive root lease and attempts exclusive SQLite transactions without DML. It refuses live journals, WAL-mode databases, active decisions, observations, enabled schedules, protected reservations, OOS plans, external tick dependencies and portal Prop Sim recovery. Finish work and close cleanly. Never delete sidecars to force acceptance.
* The backup uses SQLite online backup on the fenced, closed databases. It recursively preserves the workspace layout including replay caches, evidence and notes. A new empty lock marker replaces the transient lease file. Source files are hashed before and after capture. Linked files, ambiguous names, unsafe archive members and unexpected workspace entries reject. The tool checks database integrity, foreign keys, raw dataset hashes, access-event digests, normal session ledger and report seals, linked trials, programme inventory and D46 handoff records.
* The archive contains file sizes and hashes, catalogue counts, session and report identities, prior attempts, code revision, dirty flag, engine identity and parent digest. A full offline extraction and reconciliation precedes publication. Each new numbered folder is published in one rename. Snapshot files are ordinary local files. No storage-level immutability, power-loss certification or automatic pruning is claimed. Restore validates in temporary storage before publishing a new directory. Failures leave earlier generations intact.
* This milestone covers self-contained, settled development libraries. It cannot recover missing Mac history, interpret arbitrary note attachments, detect invented external records, synchronize two writers or restart unfinished work. Platform differences can prevent execution even with matching source files. Mac recovery is unverified.

## Results

* The private D46 generation at `bd99d22` contains ten files plus the recreated lease marker. Its ZIP is 75,063,799 bytes. Backup took 6.85 seconds and restoration to a fresh Windows folder took 2.23 seconds, excluding environment setup and the separate inspection. All four SQLite table definitions and row streams matched. The six handoff files matched byte for byte. One dataset has 2,281,650 bars. The 720 prior grids remain reviewed only. Zero merges, jobs, model calls or historical launches. The private evidence remains outside Git.
* The synthetic portal created three datasets, completed the flat 12-run comparison with four child grids, rejected a 30-grid qualification and cancelled a further study before dispatch. Expect seven sessions, 32 grids, 12 backtests, five access events and 216 files in this run. The cancelled session released all 1,103,080 evaluations. Reopened with research disabled, all three parent ZIP downloads matched. The restored registry equalled the original after a separate controlled reopen. Seven archived and restored report and ZIP seals were independently matched in [synthetic.json](synthetic.json). Its dirty flag records the in-progress test checkout. The private snapshot was made from a clean commit.
* The first fixed-grid test correctly refused a fixture with a saved OOS split. The replacement uses a development-only market study. A long Windows test path also broke nested worker files. The fixture now uses a shorter temporary directory. The current generation remained intact on corruption, interrupted writing, missing files, stale pins, conflicting scope, clock rollback, changed source and runtime mismatch. The Python test client issued one Starlette deprecation warning. No persistent server was started. Peak memory and off-host recovery time were not measured.

Run the focused checks with the [D43 test environment](../D43/README.md) and a fresh short temporary path. The two files passed all 18 tests in 30.28 seconds.

```powershell
& $p -m pytest -q tests/test_research_code_backup.py tests/test_research_backup.py --tb=short
```
