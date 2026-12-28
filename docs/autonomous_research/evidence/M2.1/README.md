# M2.1 · Codex planner review

**27 December 2026, Chicago · Synthetic development pilot · Code f69647f and 6da3f6b**

[Decision](../../09_decision_log.md) · [Milestone](../../milestones/M2.1_codex.md) · [Permissions](../../06_ai_permissions.md) · [Checksums](SHA256SUMS.txt)

## What was verified

The existing Research screen now supports Codex through the host's ChatGPT sign-in. Scripted planning remains the default. The direct API connector has been removed. The new path uses the [Codex app server](https://developers.openai.com/codex/app-server/) over private standard input and output so the server can check identity, isolation and ordinary usage before sending a proposal request.

An installed CLI preflight with `codex-cli 0.180.0-alpha.5.1` confirmed ChatGPT authentication, an affirmative included-usage response and a fresh isolated, ephemeral, read-only thread with model `gpt-6.3-astra` and approvals disabled. It sent no research prompt. The account status can change. AlphaQuest uses experimental protocol fields and pins the CLI binary at preview. Other versions require verification.

**[The signed-in Codex comparison passed under D15](signed-in/README.md).** That separate run used both authorized requests. It selected G3 for the follow-up. The earlier browser comparison below used simulated responses and made no model requests. The original evidence remains unchanged. Neither run establishes strategy viability or overnight readiness.

## Inspect the product evidence

[Preview](simulated/preview.png) · [Scripted report](simulated/scripted.png) · [Simulated Codex report](simulated/codex.png) · [Quota pause](simulated/pause.png) · [Trace](simulated/trace.json)

Both Chrome sessions ran on the same [public fixture](../M1/SYNTHETIC-MNQ.csv). The browser closed while each was running. A fresh page reopened the result through Job history, verified the claim links and opened the third claim's ordinary backtest at phone width. Offline replay reproduced two decisions each with zero provider calls.

| Planner | Session | Time to settle | Download |
|---|---|---:|---|
| Scripted | `6d4b7d0c68c0491eb7eba5554ee6243b` | 3.11 s | [ZIP](simulated/scripted.zip) |
| Simulated Codex | `d25bdfd3f24541a395c9f38465704aa9` | 3.31 s | [ZIP](simulated/codex.zip) |

Each run used two proposals and four verified executions with zero uncertain or unused executions. Check `report.json` for the policy, exchanges, ledger and evidence, and `trials.csv` for measurements. The simulated transport deliberately supplied scripted responses and 30 tokens per turn. The displayed 60 tokens and CLI digest belong to that fixture. They do not measure a real model or classify account charges. Source IDs are local to the temporary catalogues.

| Claim | Approved configuration | Trades | Net USD |
|---|---|---:|---:|
| D1 | G2, hold 2 minutes | 30 | −30 |
| D2 | G2, hold 3 minutes | 24 | +120 |
| D3 | V1, swing length 4 | 0 | 0 |
| D4 | V1, swing length 5 | 0 | 0 |

The first two rows match the [M1 reference](../../../../tests/test_research_sessions.py). The second decision cited both including the loss. The two zero-trade results provide no performance evidence. No held-out or prop evaluation was run. The product rejected an unauthorized operation in the [M2 journey](../M2/README.md). That check also passed with the new planner selection.

A third browser session encountered simulated exhaustion before its first turn. It showed zero requests, zero dispatches, a retry time and a working Stop button. Separate restart tests withdrew capacity **after** G2. After reopening the same database, a positive check allowed V1 exactly once. Stop and expiry each preserved both G2 results without dispatching V1. Tests advanced the clock to the retry boundary. There was no reset or purchase.

## Run the pilot

Use a dedicated PowerShell window and a trusted, single-user host. Keep the portal on loopback. The host setting enables Codex for anyone with access to that pilot. Use the existing ChatGPT sign-in and review [account usage and credits](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business) before enabling it. The CLI executable must be a trusted absolute path to `codex.exe` or `codex`. No keys or configuration files should be copied into AlphaQuest.

```powershell
$pilot = Join-Path $env:TEMP ("AlphaQuest-M21-" + [guid]::NewGuid().ToString("N"))
$env:ALPHAQUEST_DATA_DIR = $pilot
$env:ALPHAQUEST_RESEARCH_SESSION_ROOT = $pilot
$env:ALPHAQUEST_CODEX_CLI = (Get-Command codex.exe -CommandType Application -ErrorAction Stop).Source
Write-Output $pilot
.\.venv\Scripts\python.exe -m uvicorn alphaquest.app:app --host 127.0.0.1 --port 8765
```

1. Omit the Codex environment line to run entirely offline. In [Datasets](http://127.0.0.1:8765/#datasets) import the linked CSV unchanged, named **SYNTHETIC MNQ minute research**, symbol MNQ, Chicago time, tick size 0.25, point value 2 and metadata-only holdout. The server checks the bytes. No private input is eligible.
2. Open [Research](http://127.0.0.1:8765/#research). Choose **Adaptive planner** and **Scripted · offline**. Select both strategies. Set January 5–6, 2026 for development and January 7 for holdout. Use USD 50,000 capital, zero slippage, USD 0.50 per side, 2 proposals, 0 repairs, 4 executions, 1 worker, 180 seconds including 15 for reporting, 1,024 MiB per worker and 64 MiB storage.
3. Preview 120 development bars and four possible runs. Start, close the tab and keep the host running. In **Job history → Research sessions → View results → Open research session**, replay and download the ZIP. Expect the scripted rows above.
4. Only for an authorized real comparison, repeat with **Codex · ChatGPT**. Review the permissions and transfer fields before Start. Choosing Start authorizes up to two requests in this setup. Inspect the first decision, its claims and the subsequent decision. A valid model can choose another grid or stop. Regeneration may differ. A missing executable disables the choice. A failed authentication or isolation check ends the attempt without a fallback.
5. Stop the server with Ctrl+C after settlement. Preserve the root. To resume after a restart use the exact saved path and unchanged environment. To disable generative planning, drain work first, clear `ALPHAQUEST_CODEX_CLI` and restart. Replay and historical reports require no CLI. Keep a full cold backup before downgrading. Never resume an active session with an older binary.

## Boundaries and recovery

* The operator's question stays local. The model gets the fixed synthetic objective and projected development context listed in [AI permissions](../../06_ai_permissions.md). A fresh thread has no inherited instructions, built-in, MCP or dynamic tools. AlphaQuest owns all trials. It rejects unknown fields, fabricated claims, duplicate grids and stale responses.
* At most four attempts, one optional repair per action inside the same cap and a 60-second timeout per connector invocation. Allow more than 60 seconds before the reporting reserve. These are upper limits. A short session can end before every attempt is used.
* Each turn requires explicit ordinary usage permission and at least one valid window, with every reported window under 90% used. Missing permission, exhaustion or the safety margin defers a prompt and releases its attempt. Recheck after 60 seconds within the original deadline. The 10% margin and one-minute interval are local pilot choices. A clock reset alone never enables dispatch.
* Failed transport, unexpected tools, model changes and ambiguous delivery end planning. A pending attempt found at restart is never sent again. The report distinguishes requested turns and unknown usage. Dollar fields measure external API spend only. CLI token counts are informational. There is no guaranteed account spending cap, exclusive quota reservation or control over concurrent ChatGPT use, account billing, CLI internals or remote retention.
* This is an interactive synthetic pilot. No recurring schedule, real market data, generated strategy code, production access, broker actions or capital decisions are enabled.

## Reproduce the checks

The focused run passed **78 tests in 125.45 seconds**, including the M1 and M2 browser journeys, adjacent job-history and navigation cases, queue cancellation, holdout access and [connector tests](../../../../tests/test_codex_planner.py). Starlette emitted one TestClient deprecation warning for httpx. Temporary servers asserted shutdown. An earlier run correctly blocked changed engine identity during a restart. The final run kept the checkout fixed.

Use the project's test environment with Chrome. This workstation uses a local dependency overlay in `build/m1-deps`. The output folder must be new. The following command exercises the simulated path only.

```powershell
$env:PYTHONPATH = "$PWD;$PWD\build\m1-deps"
$env:ALPHAQUEST_TEST_BROWSER_CHANNEL = "chrome"
$run = [guid]::NewGuid().ToString("N")
$env:M21_EVIDENCE = "$PWD\build\m21-$run"
.\.venv\Scripts\python.exe -m pytest -q --tb=short --basetemp="build/session-test-$run" tests/test_session_planner.py tests/test_session_planner_browser.py tests/test_research_sessions.py tests/test_research_sessions_browser.py tests/test_job_history.py tests/test_job_history_browser.py::test_running_job_survives_navigation_and_history_links_to_results tests/test_workflow_navigation_browser.py::test_main_navigation_and_campaign_details tests/test_cancel_queued_activities.py tests/test_optimization_parallel.py::test_parallel_stop_signals_workers_and_resumes_missing_trials tests/test_research_access.py::test_timezone_alias_must_not_disclose_reserved_identical_rows tests/test_codex_planner.py
```

The [signed-in browser review](../../../../tests/review_codex_browser.py) is excluded from ordinary discovery. Only following explicit authorization, configure the trusted CLI as above, set `M21_ALLOW_CODEX` to `synthetic-two-turns` in a fresh shell, choose fresh output and scratch paths and explicitly select that file alone. It uses the normal product and disposable server. Never rerun an uncertain attempt automatically. Keep signed-in results separate from this simulated evidence.
