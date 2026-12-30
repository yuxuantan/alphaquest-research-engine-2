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

## Original observation and correction

Both original observations recorded at least eight hours. The program stopped in round four when the saved-trade owner refused a sizing decision in a different session from the eventual entry. It retained 48 completed trials, 24 account reports and all three refusal reasons. The browser test also assumed a full allocation panel. Its timeout and the incomplete ZIP are preserved. The separate complete signed study and the partial program both reopened byte-identically with new starts disabled.

The [predeclared correction](../../milestones/D25_endurance.md) limits the exception to that precise pre-reservation DecisionRisk rejection. Four focused cases under the corrected checkout passed. Commit 5f9d09d leaves sizing, trade logic and multiplicity unchanged. Its engine is f0a64e985c677c9ba8da887f4ba20c8c25f106fd2237558f99db5c2d0708690b. D25's second one-shot job local.alphaquest.d25mac2 runs offline. Its log is build/d25mac2.log, its error stream build/d25mac2.err. Evidence stays in build/d25mac1. The corrective program has its own root under repeat/1. Keep original and corrective results separate. The original job was already unregistered at the first readback check.

## Closure · 30 December 2026

**Closed by operator.** Further idle waits are no longer required. The owner stopped the final observation after the program finished. The Mac job local.alphaquest.d25mac3 was unregistered by 17:24:21 Singapore. Its Python processes, port 50048 listener and caffeinate assertion were gone. Neither subsequent case started. There is no standing job or restart instruction. The earlier launch instructions describe the historical procedure.

| Mac observation | Chrome closed to last sample, Singapore UTC+8 | Wall / monotonic seconds | Sampled CPU seconds | Peak tree MiB | Minimum free disk GiB |
|---|---|---:|---:|---:|---:|
| [Original](productive.zip) | Dec 29 22:15:31 to Dec 30 06:15:46 | 28,814.603 / 28,814.644 | 885.6 | 924.6 | 28.46 |
| [First correction](interrupted-repeat.zip) | Dec 30 06:18:31 to 10:41:58 | 15,806.618 / 15,806.636 | 1,321.2 | 588.8 | 28.22 |
| [Final correction](final-repeat.zip) | Dec 30 15:52:57 to 17:24:09 | 5,472.099 / 5,472.105 | 1,262.2 | 594.8 | 36.55 |

The original includes two independent portals. CPU is a sampled cumulative process-tree delta. Short-lived workers can escape sampling. The corrected observations ended at operator request. Their last stored heartbeat status was observing. Neither qualifies as a complete observation or a cold portal readback. The local analysis archives were sealed before shutdown. No durations were combined.

| Research | Results | Time and disposition |
|---|---|---|
| [Original reconciliation](productive.json) | Signed M8 completed 115 executions, two studies and seven economic proofs. The independent program stopped after 48 executions and 24 phase reports. | Both terminal by 410.45 seconds after closure. 28,404 seconds idle. Two turns reported 691 tokens with 10.52 seconds between reservation and settlement in total. |
| [First corrected reconciliation](interrupted-repeat.json) | 10 rounds, 20 designs, 120 backtests, 30 phase reports, empty shortlist | 902.03 seconds of program time. Observation interrupted for Mac restart. |
| [Final corrected reconciliation](final-repeat.json) | Same counts and financial results in a separate root. No model calls. | 905.74 seconds of program time, about 477 backtests per active hour. Research finished at 16:08:03 Singapore. The last 76 minutes were idle. |

Each correction exhausted the 20-design catalogue. Of 60 parameter choices, 39 had no trades, six had unsupported cross-session sizing and 15 went through both account phases. Each correction used 2,220 of 8,880 economic units. Both monthly comparisons considered ten allocations and chose three momentum contracts and one reclaim contract. The two selected months summed to $85,565 base and $83,990 stressed. No strategy passed all criteria. Synthetic profits imply no market edge. The finite catalogue exhausted well before hour eight.

The signed study reproduced twelve $299 wins on synthetic data. The estimate showed $178 acquisition cost, $34,500 in receipts across 16 paths and $9,000 pending. The separate qualified fixture showed 15/16 then 16/16 Evaluation passes and $34,000 then $53,000 in Funded receipts. The combined portfolio improved by $20. Paper execution remains unverified. The standard library readers checked seals, linked reservations, fills, commissions, phase outcomes, multiplicity, allocation and budgets. No duplicate spending or paid fallback was observed.

| Requirement | Disposition |
|---|---|
| AT17 productive signed journey, separate economics and browser closure | PASS in the original M8 arm. Original companion program completion FAIL. Both corrected programs completed. |
| AT17 overall | PARTIAL against the original benchmark. Remaining duration checks waived. Long negative and failure cases NOT VERIFIED. Prior short controls remain separate. |
| AT18 | PARTIAL. Original downloads matched after disabled cold reopen. Following-night readback NOT VERIFIED. Earlier controlled calendar results remain unchanged. |
| AT29 | PARTIAL. Original heartbeat continuity and evidence reconciliation passed. The original program was partial and corrected programs have incomplete elapsed coverage. No operational release. |

The M7 manual workflow required individual assessment and comparison actions. The program made ten rounds and two allocation decisions after one approval. Human review time and time saved remain unmeasured. Recommended next work is one operator-assigned development study with a specific question, approved data and budget. Review its usefulness and actual effort before considering routine operation. No new research was started.

### Inspect the saved evidence

[Checksums](SHA256SUMS.txt) · [Supervisor logs including the failed readback](supervision.zip). For the original portal, Job history → Research sessions → Open research session showed the complete M8 report or the incomplete program. The ZIP downloads and screenshots are under the respective role directories in the original archive. For the final correction, open the sealed local export inside the final archive at `resumed/1/program/research_sessions/5bf3b54e7e8242d0855867f2d6c4a367/analysis.zip`. No server is required to inspect it.

```sh
cd docs/autonomous_research/evidence/D25
shasum -a 256 -c SHA256SUMS.txt
```

Local commits through resumption were ee94646 (protocol), 7a037bc (implementation), 38bbc6c (preflight), 5f9d09d (cross-session correction) and dc9abcf (offline restart). The closure commit contains these archives and the independent readers.
