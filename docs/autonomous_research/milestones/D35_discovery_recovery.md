# D35 · Priority 5.10 · Independent discovery and recovery studies

31 December 2026 · AAR-M21-010 · AT45 · baseline d34f8d7

The operator requested the D34 follow-up. Freeze the following two studies before generating cases. They have independent verdicts. No historical prices, protected data, model calls, trading, promotion or priority 6. Keep earlier evidence and the historical selector unchanged.

## Common design

Each study uses one fresh bank of 99 seeds plus a disjoint rehearsal namespace. Draws use `discovery-recovery-v1/{experiment}/{bank}/{seed}`. Pair daily shocks within each experiment and seed. Retain D34's synthetic clock, order engine, cash, costs, coverage tests, 2,160 adjustment, monthly train then validation then test with first-day embargo in validation and test, and terminal fit. Report complete paths only. No tuning or repeat for better results. The banks may run independently in separate isolated libraries.

Use individual 95% Wilson bounds (z = 1.96) across seeds. For each bank require an upper bound ≤5% for any trade on noise in every approach. Cash has zero trades and net. A clean detection requires an on-time correct capture, positive stressed net on captures and overall, and no inactive or mistimed entries before expiry. One seed is INCONCLUSIVE. Any missed check means RESEARCH FURTHER for that study. All checks met allows QUALIFIED FOR REVIEW only. Show paired gains and losses without joint confidence or significance claims.

## Discovery · no pause

Compare the original 11-month, ten-proposal search, 23 months alone, 11 months plus the D33 within-band rules, and 23 months plus those rules. Freeze the D34 opening split. A morning impulse occurs at 08:37 (+16 ticks) or 08:40 (+20 ticks), with equal probability. Use the day's half-width of 1–6 ticks until the trigger. Enter at the next open and apply the move a minute later. Draw width, early or late, fair sign and shock magnitude of 8 or 14 ticks in this order. Use the same sign with 16 ticks in the high-volatility cases. The true labels and trigger times are available only for retrospective scoring.

Test noise and five cases per side. Persistent gross drifts of 9 and 15 ticks give +4 and +10 after stress. Also test +4 under high volatility. Plant +10 selectively on narrow long or wide short openings, reversing D34's side assignment. Then shift to the narrowest two widths for long or widest two for short without changing the selector. Score active capture and contamination by trigger time.

For each side require the combined clean detection lower bound ≥80% on the two ordinary persistent cases and ≥50% on high volatility and aligned conditional cases. Require more aligned clean detections than either single change. On shifted bands require at least 50% of opportunities captured and at least 80% of entries correct and active, with positive stressed net. Do not count abstention as successful discrimination.

## Recovery · fixed combined selection

Use D34's fixed 08:37 trigger and ±12 tick shocks on fresh draws of width then signed shock. Freeze 23-month within-band selections once per market. Compare no suspension, D34's monthly pause and the following recovery rule. Charge all logical evaluations. No replacement or refitting inside the month.

Pause after the latest six executed trades total at most −36 stressed ticks. Keep the trigger. While paused, observe each completed opportunity on the same frozen session-flat schedule as a hypothetical trade. After three such observations, resume on the **next** opportunity if the latest three sum positive under stressed costs and at least two are positive. Otherwise continue monitoring a rolling three. Never book skipped P&L. Start a new six-trade window upon resumption. Allow another pause. Reset at each monthly fit. Track alerts, confirmation dates, actual restarts, skips and cash separately.

Test noise and seven cases per direction. Include persistent +4, D34's wide long or narrow short +10, and all four crossings of every opening versus the declared band with expiry on March 1 or March 15. Expiry removes +10 before the first bar of the indicated date. Also interrupt an unconditional +10 from February 1 through 14 inclusive and restore on February 15. Keep captures and losses during the interruption distinct from profitable-period outcomes.

For each direction require the following.

* On persistent +4 and conditional controls retain ≥95% of unpaused captures and stressed net, with positive denominators and at most five clean detections lost. On +4 skip fewer entries and earn higher aggregate stressed net than the monthly pause.
* For each expiry crossing require positive unpaused post-expiry trades, at least 20% fewer post-expiry trades, strictly better post-expiry net, ≥75% of any positive monthly-pause savings retained, no full-net decline from unpaused and ≥95% of earlier captures retained.
* For temporary interruptions require more February captures after restoration and more full net than the monthly pause, with positive savings during the interruption against no pause.

Verify native timing and prefix causality, identical frozen choices between monitors, separate browser launches and sealed readback, independent reconstruction and earlier evidence. Report failures without changing goals or historical defaults.
