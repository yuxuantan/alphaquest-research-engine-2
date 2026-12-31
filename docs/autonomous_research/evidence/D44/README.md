# D44 · Prepare a development library

31 December 2026 UTC · AAR-M23-001 · AT54 · [Prospective checks](../../milestones/D44_library_transfer.md) · [Verified handoff](transfer.json) · [Chrome](check.png) · [Checksums](SHA256SUMS.txt)

**The Windows workflow passed with synthetic data.** The private D26 file and D31 exports were unavailable on this machine. No historical program was run. The shortest path to research is the existing Mac library if it still has the development copy and prior inventory. Windows can also take a four-file transfer. No database copy or paid model access is needed.

## Option A · Keep using the Mac library

The original portal already supports **Research → Market research → Autonomous program → Qualification against cash**. On the Mac, check the original isolated library, the [D26 source](../D26/README.md), [D31 review](../D31/README.md) and current inventory. Account for every subsequent attempt. A new historical session needs separate operator approval.

To bring local code and evidence to the Mac without a push, copy the optional Git bundle from this machine to the Mac. It contains commits after 7a0340c, with synthetic evidence only. In the original Mac repository, check for local work and the current branch first. The following example assumes a clean feature branch still at 7a0340c. Use the actual bundle path. If the checkout has diverged or has uncommitted edits, preserve it and reconcile separately. Stop only the isolated research portal before updating its code. Keep the existing Mac environment and library paths.

```sh
git status --short --branch
git bundle verify ~/Downloads/alphaquest-research-d45.bundle
git fetch ~/Downloads/alphaquest-research-d45.bundle refs/heads/feature/autonomous-research
git merge --ff-only FETCH_HEAD
```

Restart that isolated portal for the new views. No transfer or merge of research inventory is needed on the original machine. No Mac upgrade was performed in this exercise.

## Option B · Move development inputs and memory to Windows

1. On the Mac, locate the original isolated AQ portal and its actual loopback port. Verify the original exports in `build/nq-h1-2023/d31` using the D31 instructions. Check for newer research, withheld intervals or reservations on all copies. A second library does not inherit access records. Use only the authorized development file.
2. If the exact development CSV is already available, copy it and `report.json`, `readiness.json`, `after.json` from the D31 evidence directory. Keep private files outside Git. Leave CSV bytes unchanged. Do not export a combined IS/OOS source.
3. If the CSV is only in AQ, copy [this standalone Python helper](../../../../scripts/export_development_handoff.py) to the Mac. With the original isolated portal running, execute the following from the Mac repository root after confirming the development-only source. Replace PORT with the actual port. The helper checks the original sealed report against the running portal and downloads that dataset through AQ's normal local CSV route. The portal records the download. It checks the CSV hash and requires a new output directory. No browser automation, database reads from the helper or research launches.

```sh
python3 ~/Downloads/export_development_handoff.py --port PORT --output ~/Desktop/AQ-development-transfer
```

4. Transfer that private folder locally. From the Windows repository use the [D43 launch instructions](../D43/README.md) to run the isolated server. In **Datasets**, import `development.csv` with the original timezone printed by the helper, NQ, tick 0.25 and point value 20. Choose metadata-only disclosure. Keep the name distinct from synthetic fixtures.
5. Under **Research → Market research → Check a transferred research library**, select that file. Attach the original report, readiness and immediate post-run inventory in that order. Confirm local development eligibility and click **Check transfer**. A check alone does not merge history or start a job. Download and inspect the reconciliation.
6. Expect the D26 copy to have 2,281,650 bars, 1,680 Chicago sessions from June 1, 2017 through November 29, 2023. Expect 60 prior grids plus 660 D31 grids. With an empty destination the total is 720 grids and 2,160 variations. Stop on discrepancies. **Merge checked inventory** persists only the registry entries after rechecking their identities and the destination. Rechecking a completed transfer reports zero new grids. Use the ordinary inventory workflow for additional authorized, verified attempts before any fresh preview. Never ignore later research.
7. **Fill rolling research settings** populates an editable proposal. A fresh development confirmation is required. The normal Preview action checks budget, admission and prior work. It is separate from launch. The proposal covers November 2021 through October 2023 with a rolling year and 12 review months, plus a final refit. The partial month after October is outside the search. With exactly D31 memory this counts 2,550 variations. Six control methods with 999 searches each require up to 4,819,980 logical evaluations. The two-hour limit is a ceiling, not a runtime prediction. Obtain separate authorization before any historical execution.

These exports are locally checked evidence, without an external signature. The recipient trusts their origin. The check reconstructs the old observed-session inventory by substituting only the original dataset ID and matches the content, bounds, counts, raw file identity and original selection. The review verifies earlier inventory membership by digest and reconstructs the later grids from the sealed fit records. New research can use these counts and exclusions under existing policy. It receives no prior outcome feedback from the imported inventory. Transfers do not restore old sessions, databases, jobs, charts, account state or independent final rights. Keep the Mac originals. There is no destructive rollback operation. To abandon a test library leave its records intact and reopen the earlier library separately.

## Reproduce with public synthetic data

Use an empty isolated test root. Import [SYNTHETIC.csv](SYNTHETIC.csv) as **SYNTHETIC multi-year development** with NQ, America/Chicago, tick 0.25, point value 20. The label must start with SYNTHETIC. Use [report.json](report.json), [readiness.json](readiness.json) and [after.json](after.json) in the transfer form. The fixture is sparse and deliberately artificial. Do not mix its inventory into an operator library.

* The source spans 560 sessions and 11,760 bars. The initial six-month reference 580123db40a54f779050395ea5af0a5c produced 30 grids. Expect 90 prior variations after merge. No session is created in the recipient by the transfer.
* Fill the proposal and preview. The [full preview](full-preview.json) and [screen](preview.png) show 13 fits, 480 total counted variations and 4,819,980 maximum evaluations. We stopped at preview for this setting.
* For the synthetic diagnostic only, change controls to matched exposure and 19 paths. The large approval disappears. [Preview again](diagnostic-preview.json) and authorize up to 16,080 evaluations. This fixed diagnostic cannot establish a positive qualification. Reopen the program from Job history. [Sealed ZIP](program.zip) · [Readiness](checks.json).
* Session 33856920b5704190a9b749a5eff4205d used 5.67 seconds. All 12 monthly decisions held cash. Zero stressed net yielded REJECT. Twenty paths × 13 fits × 60 evaluations account for 15,600 verified. The unused 20 × 12 × 2 tests account for 480 released. Zero uncertain, no model calls, spend, follow-on research or release. The local registry now has 30 + 130 = 160 grids. A third isolated root reconciled and merged all 160 with no research start. Cold reopen with launches disabled preserved the original download. Eleven hashed files occupy 835,959 bytes.
* The full-scale Mac export and cross-OS private transfer were not measured. The standard-library export helper was run against a Windows synthetic portal. The second library had a new source ID. Synthetic results cannot establish market performance. The D31 historical rejection and D25 waiver remain intact.

## Focused checks

Use the [Windows environment and new pytest temporary path](../D43/README.md) from the repository root. Eighteen checks passed. The browser case also passed again with the third-library check. The checks cover altered reports, outcomes, prior history, paths, seals, duplicated or missing rows, wrong source, stale preview and merge, disabled consent, stop accounting and the regular multi-year program. All temporary servers exited.

```powershell
& $p -m pytest -q tests/test_research_handoff.py tests/test_research_handoff_browser.py `
  tests/test_program_safeguards.py::test_import_conflict_and_overlapping_exclusion `
  tests/test_qualification_session.py::test_qualified_limits_and_stop `
  tests/test_multi_year_research.py::test_window_binding `
  tests/test_multi_year_research_browser.py::test_multi_year
```
