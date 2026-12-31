# D46 · Mac to Windows VPS

31 December 2026 UTC · AAR-M23-002 · AT55 · [Scope](../../milestones/D46_portable_development.md) · [Full recovery plan](../../research_continuity.md) · [Chrome](review.png) · [Portal receipt](download.json) · [Checksums](SHA256SUMS.txt)

**Private transfer verified on 31 December 2026 UTC.** After the synthetic rehearsal, the operator made the ZIP available via redirected Mac Downloads. The original Mac library remains the archive for old jobs, reports and access records. The ZIP contains private unencrypted data. Keep it within your authorized devices.

## Completed operator transfer

The VPS calculated SHA-256 directly from the redirected Mac ZIP during the copy and independently checked the Windows download. Both matched. An export-time digest was not separately supplied. The receiver at commit `84484b5` ran from `9616f79` and verified the sealed D31 reference and whole D26 file. The private receipt is in `%LOCALAPPDATA%\AlphaQuest\Research\NQ-D31\review.json`. The active data directory is its sibling folder `library`. Keep the ZIP and originals. Skip steps 1–3 for this completed import.

* The 2,281,650 bars covered 1,680 Chicago sessions from 2017-06-01 through 2023-11-29. The review confirmed 60 earlier grids and 660 D31 grids, or 2,160 prior variations. The D31 verdict remains REJECT.
* All three SQLite databases passed quick and foreign-key checks. The ordinary application reopened with launches disabled and returned one metadata-only source with an empty price preview. Reading stored chunks in order reproduced the archived CSV digest and receipt. The three JSON exports matched the archive byte for byte.
* The recipient had zero sessions and zero merged attempts. Check for later attempts and reservations before step 4. No historical execution, model call, release, persistent server or full library restore. The linked screenshot and download above remain synthetic. Private evidence stays outside Git.

## 1 · Send one helper to the Mac

From File Explorer on the VPS, copy [export_development_handoff.py](../../../../scripts/export_development_handoff.py) from the checkout's `scripts` folder. Paste it into Downloads in Finder on your Mac. Use file copy and paste only if allowed by your Remote Desktop policy. [Microsoft's Windows App redirection guide](https://learn.microsoft.com/en-us/windows-app/device-audio-folder-redirection-teams) covers clipboard directions and individual folders.

If clipboard file copying is unavailable, create an empty `~/AQ-Transfer` on the Mac. In Windows App select Devices → your VPS (…) → Edit → Folders. Enable folder redirection and add only that folder. Save and reconnect to the same session without signing out. Copy the helper to that folder from This PC in the VPS, then move it into Mac Downloads. The initial copy needs write access. You can switch to read-only for the return trip. Remove the mapping after transfer. Never redirect the original research directory.

## 2 · Make one ZIP on the Mac

Use the original Mac checkout, with the original D31 exports at `build/nq-h1-2023/d31`. Check the original [D31 evidence](../D31/README.md) and confirm no withheld data or later reservations affect the file. If using the original isolated AQ portal, find its port in the Mac browser address. Use only the number following `127.0.0.1:` or `localhost:`. In Terminal at the **Mac repository root**, use the following commands.

```sh
(cd build/nq-h1-2023/d31 && shasum -a 256 -c SHA256SUMS.txt) &&
  python3 ~/Downloads/export_development_handoff.py --port PORT
```

Replace `PORT` with the number. The helper checks the D31 assignment, original report seal and inventory, then requests that CSV through the loopback portal. The normal access log records this download. No database copy, model call or job launch. If the original development-only CSV already exists locally, you can use the following offline command after the same checksum check.

```sh
python3 ~/Downloads/export_development_handoff.py --csv "/absolute/path/to/the/exact/D26/development.csv"
```

Do not supply a combined source, a fresh reconstruction or a protected file. If D31 evidence is missing or checks fail, preserve what is available and reconcile the original Mac library first. The helper creates `~/AQ-development-transfer.zip` and prints its SHA-256. Keep the digest separately. If that name exists, use `--archive` with a fresh path. Copy the ZIP into Windows Downloads via the clipboard or via the redirected folder. Keep the Mac originals.

## 3 · Verify and import on the VPS

Use the isolated Windows environment in this checkout. Run in a fresh PowerShell window at the repository root. The destination must be new. The example uses local application data outside the repository. Enter the digest printed on the Mac when prompted.

```powershell
$p = 'build/aar43/venv/Scripts/python.exe'
$zip = "$HOME\Downloads\AQ-development-transfer.zip"
$work = "$env:LOCALAPPDATA\AlphaQuest\Research\NQ-D31"
$hash = Read-Host 'SHA-256 from the Mac'
& $p -m scripts.receive_development_handoff $zip --sha256 $hash --destination $work
```

Stop on any error. The receiver checks a local copy against the supplied digest, admits only four named members and verifies the report, readiness and inventory before handling CSV content. It checks raw CSV identity, validates the whole source, saves through the ordinary AQ dataset store with metadata-only disclosure and repeats the D44 checks against the new library. It publishes `library` last after closing the temporary application. It also saves the ZIP, checksum, three original JSON files and `review.json`. The digest detects changed bytes. It cannot authenticate a malicious source. Only use the original trusted Mac exports.

Expect **2,281,650 bars and 1,680 Chicago sessions**, 2017-06-01 through 2023-11-29. D31 selected only 1,659 sessions through October 2023. Expect 60 earlier grids plus 660 D31 grids, 2,160 variations, `merged: null` and `execution_authorized: false`. The receiver leaves the registry empty for review.

## 4 · Verify memory separately

After a successful import, open only this new isolated library. Use an unused port. The project settings below apply to this PowerShell session.

```powershell
$env:ALPHAQUEST_DATA_DIR = "$work\library"
$env:ALPHAQUEST_RESEARCH_SESSION_ROOT = $env:ALPHAQUEST_DATA_DIR
$env:ALPHAQUEST_CODEX_CLI = $null
$env:ALPHAQUEST_QUALIFICATION_SEED_LIBRARY = $null
& $p -m uvicorn alphaquest.app:app --host 127.0.0.1 --port 8764
```

Open `http://127.0.0.1:8764/#research` → Market research → Check a transferred research library. Select the NQ development dataset and attach `report.json`, `readiness.json` and `after.json` from the new workspace. Confirm eligibility and click **Check transfer**. Compare the downloaded review with `review.json`. Account for all later attempts and external restrictions. Use **Merge checked inventory** only after review. Rechecking after a successful merge should show zero additions. A historical program requires separate authorization. Stop this temporary server with Ctrl+C and close this shell. Leave any rejected workspace intact while investigating.

## Synthetic evidence

Implementation `84484b5`. The [D44 synthetic CSV and records](../D44/README.md) produced a 48,615-byte ZIP on Windows. The receiver checked 11,760 bars and 560 sessions. A cold reopen showed metadata only and zero research sessions. Chrome saw 30 new grids, 90 variations and no merge. Its downloaded review equalled the receiver receipt. The prior negative verdict remained unchanged. The additional D44 browser case separately exercised its existing synthetic merge and diagnostic. No private data, real Mac portal, VPS file redirection, historical execution, model call, spend, release or complete library recovery was tested. CPU and peak memory were not benchmarked. All temporary servers closed.

Use the [D43 Windows test environment](../D43/README.md) with a new pytest temporary path. The initial Chrome harness conflicted with Playwright's event loop. Moving the receiver call to a separate thread in the test fixed it. The final run passed all 24 checks in 31.68 seconds with one Starlette test-client deprecation warning. These include altered ZIP, wrong digest, duplicate name, traversal, report change, changed CSV, missing registry row, old destination, wrong historical assignment before portal contact and cold reopen.

```powershell
& $p -m pytest -q --tb=short tests/test_development_archive.py tests/test_development_archive_browser.py tests/test_research_handoff.py tests/test_research_handoff_browser.py
```
