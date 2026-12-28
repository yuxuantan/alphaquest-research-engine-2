# M5 · Generated strategies through reviewed rules

**Verified 28 December 2026 under D18.** [AT10–11 evidence, downloads and reproduction](../evidence/M5/README.md). The implementation uses a local deterministic planner, synthetic development data and an operator-confirmed preview. No new model transfer or M6 authority.

**G2, G3, G5 · R07–08, R11 · AT10–11.** Requires M4. Deliver the first research strategy absent from the hand-written strategy list. No executable text, dynamic module installation, C# deployment or fabricated parity.

## Implemented opening grammar

The [M5 demonstration](../evidence/M5/README.md) covers a deterministic translation of a sealed synthetic study. A long requires the immediately following close to remain above the range. Shorts use a later close inside the range or below cumulative typical-price VWAP. The active submission deadline comes from the study or is tightened to 09:10. The first signal consumes the opportunity even if the next open invalidates it. The strategy skips a long open at or below the stop or a short open at or above it. Use a one to four tick stop buffer and either no target or 4, 8 or 12 ticks from the fill. Protection activates on fill through native OHLC execution. The time exit is the earlier of the signal plus 3, 5 or 10 minutes inherited from the study, 09:25 and the calendar cutoff. Require consecutive positive-volume Chicago minutes from 08:31. Fixed size is one MNQ. No account sizing, discretionary extension or overnight carry.

## Original design

One instrument, one-minute completed bars, session-flat, one position and at most one accepted entry per reset day. Allow a bounded opening range, directional close crossing, optional completed-bar filter, next-open market entry, causal stop fixed from a known level, optional target and time exit. Require explicit timezone, reset, warm-up, last submission, flatten, early close and missing-observation policies. Start with whole fixed contracts. Reject any unimplemented branch. Extend by reviewed version only.

**Example candidate.** For an approved Chicago session form a range from bars closing after 08:30 through 09:00. Remember an upside close above that range. On a later close back inside and strictly below its high, propose a short at the next observed open. The initial protective level is the signal bar high plus one tick. Use no target and a declared calendar exit for the first fixture. Validate adverse direction, gap policy, same-bar protection and cutoff through native execution. This is an example for development, with no claim of edge.

| Task | Depends on | Required work | Done when |
|---|---|---|---|
| AAR-M5-001 | M4 | Version primitive contracts, static types, grammar bounds, units, time availability and fixtures for every operation. | Unrecognized fields, executable expressions, recursion, invalid levels and future dependencies reject deterministically. |
| AAR-M5-002 | 001 | Create a reviewed strategy adapter under the ordinary registry contract. Canonicalize recipe, effective parameters, definition, primitive and compiler identities. Describe numeric versus categorical refinement and all sizing modes. | Two same-name recipes with different rules never share cache or report identity. Unsupported sizing has an explicit reason. |
| AAR-M5-003 | 002 | Execute with existing StrategyDefinition, prepared features, ordinary intents, protection and order engine. Verify worker serialization, warm-up and cost handling. | AT10 hand positions and cash match direct and worker execution. No generated rule sees a private price handle. |
| AAR-M5-004 | 003 | Add independent fixtures for entries, invalid signals, stops, schedule, resets, session boundaries and append-only decisions. Preserve original trace and counterexamples. | AT11 rejects flawed variants. Two generated descriptions agreeing with one another cannot certify the logic. |
| AAR-M5-005 | 003–004 | Bind definition and checksums to normal reports, exports, rehydration, deletion safeguards and an exploratory-only review action. | Missing or incompatible definition blocks reuse. Historical display remains readable and cannot unlock campaign gates. |
| AAR-M5-006 | 005 | Let planner translate a supported thesis into a bounded recipe, run checks, propose repairs under a new revision or abstain. | Demonstrate a previously unspecified supported combination through the portal. Retain rejected versions and exact count. |

**Demonstration.** Generate from a saved thesis, inspect rule and decision trace, run a native backtest, reopen after restart and compare original bytes. Include a late-signal negative case and unsupported capability. Run sizing registration checks and the affected normal strategy journey. For any later production port, follow the separate signal, audit, parity and human qualification contracts.
