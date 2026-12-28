# M5 · Generated strategies through reviewed rules

**28 December 2026 · D18 · AAR-M5-001–006 · AT10–11 verified for synthetic development.** [Protocol](../../milestones/M5_strategy_generation.md) · [Session IDs and seals](sessions.json) · [File hashes](SHA256SUMS.txt) · [Capacity and rollback](capacity.json)

A saved opening study advanced under the synthetic routing policy. The offline planner translated its condition, time and primary horizon into a protected one-MNQ strategy. In the first trade the study observed a positive five-minute reference move. Native execution stopped the strategy first, losing **USD 7**. A favorable reference return alone cannot justify an execution claim.

## What ran

Chrome opened five sessions at `27bebfc`. All were running when checked after closing the tab. Each reopened from Job history. The same downloads matched byte for byte after restart. All temporary servers stopped. The [synthetic price generator](../../../../tests/recipe_fixture.py) has no random draws. The separate [browser test](../../../../tests/test_recipe_browser.py) checks exported signal levels, bar numbers, fills, expense, net cash, definition reload, count and file hashes.

| Session | Expected and observed |
|---|---|
| [Study](study.png) · [archive](study.zip) | 24 development days, 12 matched pairs. Mean gross +2 versus +1 point. Net advantage +1, stressed candidate net +1. Advance to review. |
| [Protected long](native.png) · [archive](native.zip) | 12 trades. Two stops and ten time exits. Gross +USD 28, commission USD 12, net **+USD 16**. Ending equity USD 50,016. |
| [Unsupported sizing](refused.png) · [archive](refused.zip) | One rejected percentage-risk proposal. No dispatch. No account or parity evidence. |
| [Revision preview](preview.png) · [earlier deadline](late.png) · [archive](late.zip) | First proposal rejected. Explicit one-MNQ revision accepted. Six signals after 09:10 excluded. Six trades, gross +USD 4 and net **−USD 2**. |
| [Verified reuse](reuse.zip) | Identical effective rule and inputs. Reopened the sealed original with no new execution. |

The four strategy sessions recorded five proposals, including the two refusals and the repeated rule. Two native executions, one verified reuse, no uncertain charges or deadline overruns. The initial study was an additional measurement. No paid API, signed-in model request, external discovery, validation, OOS, final assessment or automated campaign activity. The earlier Codex reversal remains inconclusive. This demonstration starts from a different synthetic study.

## Independent expectations

Use [the input](SYNTHETIC-recipe.csv), [signal trace](native-trace.csv) and [native trades](native-trades.csv). Bar labels use the end of the minute. CSV evidence is UTC and the portal shows Chicago time.

* Each day from 08:31 through 09:00 has high 99 and low 97. On the first control day the close following the upside break is 98, so there is no entry. On Feb 24 the 09:01 close breaks above 99. The 09:02 close is 100 and the low is 99.25. The one-tick buffer places the initial long stop at 99.
* The open of bar 88, labeled 09:03, is 102. Bar 89 reaches 99 without an opening gap. One MNQ yields (99 − 102) × USD 2 = −USD 6 gross. Two sides at USD 0.50 give −USD 7 net. The 09:07 close at 104 is irrelevant to the stopped position.
* On Feb 26 the same stop is hit on the entry bar, number 203. The ten remaining entries hold to 104. Each earns (104 − 102) × USD 2 − USD 1 = USD 3 net. The total is 10 × 3 − 2 × 7 = USD 16.
* In the [earlier trace](late-trace.csv), the 09:12 and 09:15 submissions are too late in all three cycles. Both losses remain and only four wins survive. The [six trades](late-trades.csv) sum to 4 × 3 − 2 × 7 = −USD 2. Both designs share history. The comparison tests sensitivity and supplies no independent selection evidence.

## Reproduce in the product

1. In a fresh PowerShell window at the repo root follow [the isolated loopback launch](../M3/README.md#reproduce-without-consuming-chatgpt-usage). Retain the printed pilot directory. Leave the CLI setting absent. Keep the normal production data directory separate.
2. In **Datasets**, import [SYNTHETIC-recipe.csv](SYNTHETIC-recipe.csv) unchanged, name beginning SYNTHETIC, symbol MNQ, America/Chicago, tick 0.25, point value 2, metadata-only disclosure. The exact bytes include LF endings.
3. In **Research → Event study**, select the import and **Long · next close still above range**. Choose latest 09:15, primary five minutes, endpoint 09:25, commission USD 0.50 per contract per side and zero slippage. Development is Feb 23–Mar 26, 2026, with Mar 27 excluded. Use 180 seconds, 15 seconds reserve, 1,024 MiB worker memory and 64 MiB storage. Preview and start. A repeated measurement can produce a receipt. Follow its original study link.
4. Open the advancing study and expand **Generate a research strategy**. Keep the study deadline, one tick, target off and one MNQ. **Preview strategy** shows the generated definition and one native execution. Inspect the source, limits and sizing exclusions. Select **Run exploratory backtest**, close the tab and keep the server running.
5. Return via **Job history → Research sessions → View results → Open research session**. Inspect the fills and expand **Signal decisions**. Download the signal trace, trades, equity and ZIP. The ZIP contains the compact native report in `native.json`, the frozen `definition.json`, execution decisions, modeled risk, session ledger and CSVs. Read `session.status` and `session.reason` inside `report.json` for execution status. Publication success alone cannot authorize qualification.
6. Follow **Open source study**. Request percentage risk with **Stop** on rejection. Preview and save the refusal. Repeat with **By 09:10** and **Propose one MNQ revision**. Inspect both proposals before running. Finally repeat step 4 with original choices and **Record reuse**. Reopen the original via the receipt.
7. Stop the temporary server with Ctrl+C and restart on the same pilot root. Download again and compare SHA-256 checksums to the first downloads from that root. Fresh runs have different IDs and timestamps. Preserve the entire root and stop the server. Omit the root opt-in to disable new sessions.

## Verification and limits

[Strategy tests](../../../../tests/test_opening_recipe.py) cover strict keys, invalid stops and clocks, future fields, gap cancellation, immediate stops, target, slippage, both short conditions, prefix invariance, calendar cutoff, coverage, private inputs and unsupported sizing. [Session checks](../../../../tests/test_recipe_sessions.py) rehydrate the exported definition and match direct and spawned trade, equity, execution-decision and signal files byte for byte. They also check stale requests, protected roles, abstention, removal or corruption, deletion, rejection, explicit repair and reuse. The six manual strategies remain unchanged. No generated recipe can supply an operator confirmation. A short tested directly on a constructed path has no approval to bypass the study gate.

The 128 focused checks passed in 136.87 s. The last change widened the preview controls. A repeat of the Chrome test passed in 14.59 s with unchanged numerical CSVs. No skips. One existing Starlette TestClient deprecation warning per pytest invocation. Use Chrome, the project environment, psutil and the same test overlay.

```powershell
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:PYTHONUTF8 = "1"
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = "chrome"
Remove-Item Env:ALPHAQUEST_CODEX_CLI -ErrorAction SilentlyContinue
$run = [guid]::NewGuid().ToString("N")
$env:M5_EVIDENCE = "$PWD\build\m5-downloads-$run"
.\.venv\Scripts\python.exe -m pytest -q --tb=short --basetemp="build/m5-$run" tests/test_opening_recipe.py tests/test_recipe_sessions.py tests/test_strategy_interface.py tests/test_strategy_sizing_contract.py tests/test_event_study.py tests/test_event_sessions.py tests/test_research_sessions.py tests/test_research_access.py tests/test_job_history.py tests/test_event_browser.py tests/test_job_history_browser.py::test_running_job_survives_navigation_and_history_links_to_results tests/test_workflow_navigation_browser.py::test_main_navigation_and_campaign_details tests/test_recipe_browser.py
git archive --format=zip -o "build/m5-base-$run.zip" 5fa2dc6 alphaquest calendars
Expand-Archive -LiteralPath "build/m5-base-$run.zip" -DestinationPath "build/m5-base-$run"
.\.venv\Scripts\python.exe tests/review_recipes.py "build/m5-base-$run" "build/m5-capacity-$run.json"
```

The [probe](../../../../tests/review_recipes.py) used three independent temporary roots, 1,320 selected minutes and one worker. Maximum cold elapsed was 2.750 s, warm 2.469 s with a four-tick target forcing a fresh run. Maximum queue delay was 0.018287 s and verified child CPU 0.109375 s. Peak sampled process tree RSS was 273,756,160 bytes, largest child 129,310,720 bytes. Maximum metered native writes were 54,015 bytes, retained strategy report 113,606 bytes and root growth per strategy run 146,374 bytes. Each post-dispatch stop drained within 2.446 s and retained one uncertain charge. The portal reserves 16 MiB including publication, with a 2 MiB worker output limit and 1 MiB checkpoint cap. Shared journals, interpreter startup and allocator behavior limit extrapolation. Sampling every 50 ms can miss peaks. Other tests ran concurrently.

The test overlay engine moved from `1ab424fbe2349f6fcdf8605a3a493a4743a81501c47ce6bc18ffc6de9756ff4e` to `24862eaea8d20eb6229b6d87f53c1d404f3eaa49e3f47ab25010a2f8d9c8eb74`. Preserve old environments for incompatible cache and restart identities. A pre-M5 reader verified SQLite integrity and the six original manual trade hashes on a cold copy. The current disabled reader reopened all four probe reports and refused fresh admission. Never use older applications against active work.

The supported grammar remains small. The operator confirms each launch. The offline planner does not invent new primitives or invoke Codex. Synthetic prices, OHLC ordering and fixed costs establish no real trading opportunity, broker behavior, desktop parity, prospective reliability or overnight readiness. M6 awaits separate approval.
