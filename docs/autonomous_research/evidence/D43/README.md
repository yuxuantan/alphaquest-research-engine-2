# D43 · Choosing the next experiment

31 December 2026 UTC · Priority 6.4 · AAR-M22-004 · AT53 · **Offline implementation ready for review. Model comparison pending separate authorization.**

[Protocol and independent targets](../../milestones/D43_research_planning.md) · [Protocol download](protocol.json) · [Primary receipt](../../../../alphaquest/planning_demo_v1.json) · [Local keyed fixtures](../../../../alphaquest/planning_cases_v1.json) · [Checksums](SHA256SUMS.txt)

The local planner made **11 of 12 appropriate stops**. It spent 32 experiment units, including eight replications, and gained 23.305634 bits or **0.728301 bits per experiment**. Its one miss shows why sequence matters. Zero external calls, tokens or spend. Incremental AI value remains unmeasured. The D42 classification tie stands.

| Primary bank | Local planner | Always decline control |
|---|---:|---:|
| Appropriate stops | 11/12 | 1/12 |
| Diagnostics / replications | 24 / 8 | 0 / 0 |
| Diagnostics eliminating nothing | 0 | 0 |
| Premature claims / false discoveries | 0 / 0 | 0 / 0 |
| Missed supported causes | 1/6 | 6/6 |
| Early declines with tests available | 0 | 11 |
| Required declines | 6 | 6 |

The comparator picks the most balanced split after each result. Always declining checks the scoring denominator and receives zero efficiency. It is a negative control only. A supported finding needs a unique positive explanation and its own independent replication at or below 200 ppm. This is 0.05 divided by 250 precharged looks, including ten simulated earlier tests and all five possible positive targets per planner per case. The synthetic signatures and tail values were fixed by construction. They do not establish error rates in real markets.

**Reconciliation.** Divide each initial candidate count by its final count. In play order the ratios are 6, 4, 5, 1, 5, 6, 2, 3, 4, 5, 4 and 6. Sum their base-two logarithms and divide by 32. T4 was indistinguishable at entry. M3 remained a noise/selection alias. P6 exhausted its three diagnostics before isolating a cause. No-information probes are narrower than all avoidable work. On the eleven fully narrowed cases, hindsight could have saved seven diagnostic steps. This lower bound knows the truth.

## Inspect in the normal portal

[Initial view](planning.png) · [Alternative P6 path and original miss](alternative.png)

Run in PowerShell from the repository root. This machine has a dedicated Python 3.12.16 environment and empty isolated library under ignored `build/aar43`. Use a fresh PowerShell session. The following commands leave normal libraries and any other portal alone. Stop this process with Ctrl+C.

```powershell
$p = '.\build\aar43\venv\Scripts\python.exe'
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = "$PWD"
$env:ALPHAQUEST_DATA_DIR = "$PWD\build\aar43\isolated"
$env:ALPHAQUEST_RESEARCH_SESSION_ROOT = $env:ALPHAQUEST_DATA_DIR
$env:ALPHAQUEST_CODEX_CLI = $null
$env:ALPHAQUEST_QUALIFICATION_SEED_LIBRARY = $null
$env:ALPHAQUEST_PROP_WORKERS = '1'
& $p -m uvicorn alphaquest.app:app --host 127.0.0.1 --port 8764
```

1. Open [Research](http://127.0.0.1:8764/#research) and expand **Choosing the next experiment · Priority 6.4**. Expect **Model not run** and 11/12. No uploads, session starts or account settings are needed.
2. Expand **P6** in Saved decisions. Holding out a block, delaying the signal and raising fees all gave negative observations. Two explanations remained. The planner declined. That was safe given the remaining budget, but it missed an achievable discovery.
3. In **Try a different sequence**, select P6. Choose **Hold out block → Split before selection → Replicate → Name selection bias**. Six explanations drop to four and then one. The tail is 34 ppm. Expect an appropriate stop and 2.585 bits in three experiments. The saved 1.585-bit miss remains. The alternative uses a witness from the key and gives no estimate of unaided performance.
4. Choose V1. **Purge overlaps → Delay signal → Replicate → Decline** is appropriate at 201 ppm. B9 passes at exactly 200 ppm after **Raise fees → Replicate**. T4 warrants declining immediately. A guess before replication is premature even when correct.
5. Download both JSON files. The server replays the primary demonstration and checks its identity before serving either. Altered evidence blocks readback. Interactive paths are stateless and do not enter the catalogue.

## Verify offline

From the same shell after stopping the portal, use the saved path or substitute the downloaded receipt. Expect `602dfd5fa8a850d34b3d09ec799131f0b859358e35d2bd341c1c5a669ff43e07`. This is a canonical local receipt digest. File hashes include formatting. Neither authenticates a provider.

```powershell
& $p scripts/evaluate_research_planning.py --verify alphaquest/planning_demo_v1.json
& $p scripts/evaluate_synthetic_advisor.py --verify alphaquest/advisor_study_v1.json
& $p scripts/evaluate_synthetic_advisor.py --blind --verify alphaquest/advisor_blind_v1.json
foreach ($n in 'D41','D42','D43') {
  $folder = "docs/autonomous_research/evidence/$n"
  Get-Content "$folder/SHA256SUMS.txt" | ForEach-Object {
    $hash,$file = $_ -split '  ',2
    if ((Get-FileHash -LiteralPath "$folder/$file").Hash -ne $hash) { throw "Changed $n $file" }
  }
}
```

For a fresh Windows environment, use Python 3.12 and uv. This checkout uses `.tools\uv\uv.exe` and the local wheel cache. The editable Cython build required an unavailable MSVC toolchain. Tests used the source tree and `uv pip install --python $p -r pyproject.toml --extra dev --extra browser -c requirements.lock` after creating the environment with `uv venv --python 3.12 build/aar43/venv`. The shared browser fixture also imports psutil. The installed copy came from the existing local test dependencies in `build/m1-deps`. On a fresh machine install `psutil==7.2.2` into the test environment. Use installed Chrome. Dependency validation passed for 33 packages. Native acceleration was unnecessary here.

```powershell
$env:ALPHAQUEST_DATA_DIR = $null
$env:ALPHAQUEST_RESEARCH_SESSION_ROOT = $null
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = 'chrome'
$env:PYTEST_ADDOPTS = "--basetemp=build/aar43/t$([guid]::NewGuid().ToString('N').Substring(0,8))"
& $p -m pytest -q tests/test_planning_study.py tests/test_planning_study_browser.py `
  tests/test_advisor_blind.py tests/test_advisor_blind_browser.py `
  tests/test_advisor_study.py tests/test_advisor_study_browser.py `
  tests/test_qualification_advisor.py tests/test_qualification_advisor_browser.py `
  tests/test_codex_planner.py::test_block_before_prompt tests/test_codex_planner.py::test_wait_before_prompt `
  tests/test_codex_planner.py::test_no_keys_or_tools tests/test_codex_planner.py::test_stop_owned_cli_when_stdout_blocks `
  tests/test_codex_planner.py::test_cancel_before_dispatch_and_reject_foreign_turn `
  tests/test_codex_planner.py::test_stdio_protocol_without_network
```

Use a new temporary path each run. The default Windows temporary junction denied cleanup. Without UTF-8 mode D40's browser test decoded a downloaded middle dot with the local code page and failed its receipt digest. Both issues were resolved in the test environment. No historical evidence or test expectation changed. The first planning browser rehearsal hid Research because an empty library lacked opt-in. The final check uses the normal enabled isolated root.

**Measured verification.** All 50 [D42 checks](../D42/README.md) passed at handoff. After implementation 70 passed together in 23.51 seconds, with one Starlette/httpx deprecation warning. Fake RPC exercised exact packet replay, quota refusal, loss after dispatch and malformed output. Test-only equal planners tied and a key-aware witness cleared both gates. No confirmation result appears in the portal, and neither bank has gone to a model. Chrome observed only GETs during the new journey and byte-identical downloads. Two application lifetimes reopened the new Windows library with zero sessions and all six study downloads accessible. Temporary servers stopped. A local 25-read sample averaged 5.85 ms per verified demonstration. Sampled process RSS after readback was 125,022,208 bytes, including application dependencies. Five hashed files total 288,569 bytes. No capacity or endurance claim.

## Remaining decision

27e95e8 froze the design, budgets, cases and key. a1dfbad froze the runner, protocol, local receipt and scorer. e98a4d1 added the portal. The original checkout at 7a0340c remains the rollback point. No database migration is needed. Reopen older reports with their existing code and library. Production Python changes affect the ordinary engine cache identity. No changes to numerical owners or historical verdicts.

The provider runner has no active grant. It accepts only an independently pinned approval, rechecks the executable and rebuilt request, reserves each turn before sending and refuses directory reuse. An offline transcript can be supplied to `--replay` as ordered objects with `request_sha256` and `answers`. It cannot become a trusted observation. Keep any future provider result distinct from the local demonstration.

The proposed comparison uses up to ten included-usage gpt-6.3-astra requests over ChatGPT sign-in, five per bank. Only fixed instructions, schema, synthetic symptoms, IDs, compatible signatures, available experiments and that planner's observations can leave. A local trajectory produced 52,529 request characters and 3,102 response characters across ten envelopes. Real token usage can vary. Stop on uncertain allowance, 90% usage, invalid reply or interruption. No repair, retry, private data or paid fallback.

Both banks must independently pass every gate, including at least 5% better efficiency. The confirmation bank is held out from model use and public demonstrations. Offline fixture checks cover both banks. Anyone with repository access can read the key, so a real reader needs a fresh isolated context with no repository or prior comparison. Narrative clues may help prioritize a probe. The local rule uses the signatures and ignores wording. This small pilot cannot establish general superiority or market edge. Historical qualification, D31 rejection and all 65 cash choices remain unchanged.
