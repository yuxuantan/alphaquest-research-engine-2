# D25 · Mac endurance qualification

[Prospective checks](../../milestones/D25_endurance.md) · [acceptance](../../08_acceptance_criteria.md) · [preparation](preflight-capacity.json) · [short process interruptions](preflight-restarts.jsonl)

## Before the observations

The audit started at 51eb803. ee94646 records the criteria before implementation. 7a037bc adds the ten-pair option, implements Mac spawned-worker checks and retains chained heartbeat samples in the existing backtest catalogue. The original summary format remains readable. The global Python source identity changes as designed. No historical calculation or seal was rewritten. The Mac RSS high-water guard samples every 25 ms and checks before returning results. A dedicated test exceeded its ceiling and exited 78. It can overshoot during an allocation or a long native call. The original M1 fixed-grid platform gate remains in place.

The offline integrated Chrome check ran for 97.612 seconds including interaction. Its 5.22-second repeat reused the studies and recipe. The fault rehearsal actually exited at the three declared boundaries. The final application recovered the original archive. Neither rehearsal earns elapsed credit. [22 focused passes](d25-check1.log) and [one process case](d25-fault1.log) emitted a Starlette TestClient warning. From the checkout on the Mac, with the test-only psutil wheel in build/aar-deps and Chrome installed, reproduce the checks with fresh temporary roots.

```sh
unset ALPHAQUEST_CODEX_CLI ALPHAQUEST_QUALIFICATION_SEED_LIBRARY
export PYTHONPATH="$PWD:$PWD/build/aar-deps"
export ALPHAQUEST_TEST_BROWSER_CHANNEL=chrome ALPHAQUEST_PROP_WORKERS=1
.venv/bin/python -m pytest -q tests/test_endurance.py tests/test_overnight.py tests/test_research_program.py tests/test_overnight_browser.py tests/test_research_program_browser.py
```

The launch shell cleaned up the first detached process during fixture preparation at build/d25-mac. Zero research sessions existed and the signed lock was absent. Retain that root. Use the one-shot launchd job local.alphaquest.d25mac1 with RunAtLoad and LaunchOnlyOnce, no KeepAlive, no permanent schedule or login item. The ignored job description is outside any automatic load directory. The system powers down its temporary idle-sleep assertion when the runner exits.

## Inspect without dispatch

```sh
tail -12 build/d25mac1.log
tail -8 build/d25mac1.err
launchctl print "gui/$(id -u)/local.alphaquest.d25mac1" | grep -E 'state =|pid =|runs =|exit code'
find build/d25mac1 -name samples.jsonl -exec tail -1 {} \;
```

Do not open a second portal on a root in use. Each window writes sessions.json after the browser closes. The outer supervisor only coordinates the two normal journeys per case, samples processes, injects the declared failures, and reopens reports. Research and heartbeat collection continue in the existing app. If monitoring or a normal portal stops, preserve the failed attempt and record the gap. Never restart the signed job automatically. The offline resume switch skips only finished windows and refuses a partial window. A new signed attempt requires a separate operator decision.

The first browser closed at 2026-12-29T14:15:31.850373Z. The first study session is 941d9f4edc9c40bd86467bc27618c5ae and the program is a286f6011d624a3faa1bbc57c98ddd78. The runner PID at launch was 54381. Do not use saved PIDs as authority to signal processes. The source at launch is 7a037bc07f79949571944572b8a8cd312352b95d with engine 206db3fe2099232a34c52caa0c7d0415aec827e79b8a9825aafabf6baae5cec0. Source files under alphaquest and the Python dependency path must stay fixed during work.

The fresh isolated signed-in study selected a two-tick stop and the result-dependent critique chose estimate with a small-sample concern. This matches D21's parameter choice. Fresh construction and execution in an empty library do not establish global design novelty. The two new requests are spent.
