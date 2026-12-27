# M1 operating envelope · 27 December 2026

[Final observations](capacity-final.json) · [Earlier calibration at 967ec35](capacity.json) · [Review script](../../../../tests/review_research_sessions.py) · [Reproduction and review](README.md)

## Scope and method

Each run used the public fixed-session API with the real optimization queue, reports, Job Object limits and worker writers on this Windows x64 host. Only two exact synthetic CSVs qualify. They contain 60 or 360 daytime bars per date across 5–7 January 2026 in America/Chicago. The first two dates are development. The later split is held out. The larger fixture represents the largest M1 input. Neither models the scale or cost of a production archive.

For each size and worker count, three fresh roots each received a cold grid, a second grid in the same app, and a grid stopped after dispatch. All use the same six combinations and costs as the [browser control](control.json), 180 seconds including 15 seconds for reporting, 1,024 MiB per compute worker and 64 MiB for artifacts. Cold means first use of a newly imported dataset in a new catalogue. No host cache flush. Warm keeps the catalogue and process. Both spawn fresh workers with computation reuse disabled. There were 24 completed grids and 12 stops per calibration. External spend was USD 0.

The table gives maxima from the **final** 36 sessions. Elapsed seconds cover Start through terminal polling. Queue measures creation to coordinator start. Drain measures persisted Stop to terminal settlement, before final export. CPU measures the compute call in one worker, excluding spawn. RSS samples the process tree every 50 ms, including the parent and multiprocessing helpers. Sampling may miss short peaks and count shared pages in multiple processes. Byte totals distinguish metered Python writes from file sizes retained in the entire temporary root. SQLite journals and unrelated host activity can vary. Free disk at launch was at least 163,963,899,904 bytes.

| IS bars | Workers | Cold s | Warm s | Queue s | Stop drain s | Trial CPU s | Tree RSS bytes | Trial writes bytes | Root growth bytes |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 120 | 1 | 4.282 | 4.375 | 0.094 | 1.870 | 0.0625 | 386,883,584 | 73,829 | 561,514 |
| 120 | 2 | 3.390 | 3.672 | 0.099 | 1.837 | 0.0625 | 513,261,568 | 73,829 | 561,517 |
| 720 | 1 | 4.734 | 4.703 | 0.083 | 1.989 | 0.171875 | 389,947,392 | 316,097 | 2,170,193 |
| 720 | 2 | 3.781 | 3.735 | 0.155 | 1.648 | 0.171875 | 518,320,128 | 316,097 | 2,170,387 |

Queue and drain rounded upward to milliseconds. Use **one worker** for this small pilot unless deliberately testing parallelism. Two reduced the worst elapsed time on the larger case while increasing peak observed tree RSS by about 128 MB.

## Admission and enforcement

- One active session per pilot root, one registered strategy, one exhaustive action, one contract, at most six executions, one or two shared Runtime slots. One cold grid took at most 4.734 s. The capacity rule allows 10 worker-seconds **per trial**, more than twice that whole-grid elapsed observation. Available executions are bounded by the minimum of the explicit count, six, floor of available worker-seconds divided by ten, and floor of remaining artifact bytes divided by the per-trial charge. Reject a plan that cannot fit in full. No stress, implicit prop, model, schedule, prepared cache, warm-start result reuse or speculative retries.
- Duration is at most 12 hours, with at least five seconds reserved for reporting. UTC and a running monotonic clock fence dispatch. A stop prevents new admissions and drains owned work cooperatively. The reserve is not a hard guarantee on publication latency. Time waiting for shared capacity consumes the original interval. An uncertain dispatch retains its charge. Restart does not reset the deadline. The scheduler cannot establish elapsed time across a powered-off host with an unreliable clock. A detected backwards timestamp blocks restart.
- The Windows Job Object limits private committed memory per dedicated compute child before trials begin. Each may request 512–4096 MiB. The largest child RSS sample was 126,926,848 bytes. The minimum limit gives more than four times that RSS measurement, though committed memory and RSS are different accounting measures. Keep additional RAM available for the portal, manager, imports and OS. A denied limit assignment fails the worker. The Linux address-space path is unverified here.
- Reserve the snapshot size, 2 MiB for the export and 2 MiB per small trial or 8 MiB per large trial. Both per-trial allowances exceed measured writes by over 25 times. Check a separate 256 MiB free-space floor. Private workers confine and meter the compact Python writers, including temporary files, before writing. The session export has a separate seal size limit. These limits cover the reviewed artifact paths. Shared SQLite, the interpreter, other processes and arbitrary native writes remain outside that quota. Keep the source allowlist closed. Recalibrate and establish suitable isolation before any extension to unreviewed writers, strategies, real sources or larger counts.
- Shared jobs remain independent. A session waits when slots are occupied at preflight. A lost slot race at the final Runtime claim fails closed. A queued Stop releases all six units. A dispatch without verified publication counts as uncertain even if cancellation likely prevented execution. All outcomes retain their original reports. No automatic retry after partial or uncertain execution.

## Identities and rollback

| Environment | Engine SHA-256 |
|---|---|
| Before Python changes, project environment | `ba0b0fd8525cf8e3b2a445e9443cff00fd82d6c7c4073f808f51478f736183f2` |
| Before Python changes, original test overlay | `d4b3e21185b7a528bc4406117b99ac10bef04d6a782a9080e7bbf728e812784c` |
| First calibration, 967ec35 test overlay | `2d03eefb8ef6a27e00ba9c9e91b1b261336aee4d57be0d0afbfbdee08638c0d5` |
| Final test overlay including psutil, 2a3f512 | `f62fb10276d17fb4d61d0589429cce6417811578fe2deafc17d5e64a06ccc7d7` |
| Final project environment, 2a3f512 | `261d6e3b1364b485c4e41addc7aff874c040415d3ada61882c75acce0cf26b8a` |

Engine identity covers application source bytes, the session calendar and installed dependencies. Different checkout line endings or environments can change it. Keep previously captured identities on old reports. The [rollback record](rollback.json) covers original-reader compatibility on a verified backup copy. No production rollout, process changes or credentials were required.
