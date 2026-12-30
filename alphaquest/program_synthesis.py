"""Generate bounded, declarative sequences from verified early feedback only."""
from itertools import product

from .market_discovery import identity
from .research import ResearchConflict
from .strategies import research_sequence as seq

FAMILIES = ('breakout', 'rejection')
POLICY = dict(
    version='ordered-sequence-v1', operators=list(seq.OPERATORS.values()), depth=seq.MAX_DEPTH,
    ranges=list(seq.WINDOWS), holds=list(seq.HOLDS),
    setup='Read one condition per consecutive minute, oldest first. Volume and range compare to the preceding minute.',
    entry='08:31–11:00 Chicago closes. Use the preceding range only. Submit once per day at the next minute open. '
          'A missing open or an open at or beyond the stop cancels the entry.',
    exit='Stop one tick beyond the adverse signal extreme, active on fill. Otherwise exit at the horizon close '
         'measured from the signal. A missing held minute rejects the replay.',
    feedback='With fewer than 20 training trades, try a simpler setup. Otherwise, add a condition after '
             'positive stressed profit or try the opposite side after a loss or break-even. '
             'Skip previous attempts and fall back to the next untried sequence.')


def encode(pattern, lookback, long):
    # The final digit selects one range and direction. The prefix is an ordered program.
    return 10*pattern + 2*seq.WINDOWS.index(lookback) + int(not long)


def compile_rule(family, design):
    if family not in FAMILIES or type(design) is not int or design < 0:
        raise ResearchConflict('Unknown sequence proposal.')
    pattern, suffix = divmod(design, 10)
    if suffix >= 2*len(seq.WINDOWS):
        raise ResearchConflict('Unknown range or direction.')
    p = seq.Parameters(pattern=pattern, lookback=seq.WINDOWS[suffix//2],
                       long=suffix%2 == 0, breakout=family=='breakout')
    steps = [seq.OPERATORS[x] for x in seq.decode(pattern)]
    side = 'long' if p.long else 'short'
    if p.breakout:
        event = 'close above the prior high' if p.long else 'close below the prior low'
        thesis = 'A close outside the range after this sequence may continue.'
        contrary = 'A wick alone fails the trigger. A close back inside after entry can trap the breakout.'
    else:
        event = ('trade below the prior low' if p.long else 'trade above the prior high') + ' and close strictly inside the range'
        thesis = 'A failed range break after this sequence may reverse as the move loses support.'
        contrary = 'A close on the boundary fails the trigger. A renewed break can stop out the reversal.'
    overrides = dict(pattern=pattern, lookback=p.lookback, long=p.long, breakout=p.breakout)
    axes = {key:[value] for key,value in overrides.items()}
    axes['hold_minutes'] = list(seq.HOLDS)
    return dict(strategy=seq.STRATEGY_ID, axis='hold_minutes', values=list(seq.HOLDS),
                label=f'{family.title()} · {side} · {p.lookback} min · ' + ' → '.join(steps),
                setup=steps, trigger=f'On the next bar, {event}. Use the previous {p.lookback} completed minutes as the range.',
                thesis=thesis, contrary=contrary, overrides=overrides, design=design,
                rule=identity(dict(strategy=seq.STRATEGY_ID,axes=axes)))


def proposals(family, previous):
    if previous:
        design, outcome = previous['sequence'], previous['early']['outcome']
        params = compile_rule(family, design)['overrides']
        pattern, window, long = params['pattern'], params['lookback'], params['long']
        if outcome == 'positive' and len(seq.decode(pattern)) < seq.MAX_DEPTH:
            steps = seq.decode(pattern)
            for step in sorted((3, 6, 1, 2, 5, 4), key=steps.count):
                yield encode(pattern*10+step, window, long), 'Test an additional confirmation minute.'
        if outcome == 'nonpositive':
            yield encode(pattern, window, not long), 'Nonpositive early stress. Test the opposite side.'
        if outcome == 'sparse':
            if pattern >= 10:
                yield encode(pattern//10, window, long), 'Sparse early trades. Remove the final condition.'
            for step in (1, 2, 3, 4, 5, 6):
                yield encode(step, seq.WINDOWS[0], long), 'Sparse early trades. Try a single condition on a short range.'
    # Lazy breadth-first enumeration guarantees progress even with no usable outcomes.
    for depth in range(1, seq.MAX_DEPTH+1):
        for steps in product(seq.OPERATORS, repeat=depth):
            pattern = int(''.join(map(str, steps)))
            for window in seq.WINDOWS:
                for long in (family=='breakout', family!='breakout'):
                    yield encode(pattern, window, long), 'Explore the next untried sequence in increasing order of length.'


def choose(prior):
    used = {row['rule'] for row in prior}
    choices, rules, reasons, parents = {}, {}, [], {}
    for family in FAMILIES:
        previous = next((row for row in reversed(prior) if row.get('family')==family
                         and 'sequence' in row and row['same_engine']
                         and row['early']['outcome']!='incomplete'), None)
        if previous and compile_rule(family, previous['sequence'])['rule'] != previous['rule']:
            raise ResearchConflict('Prior sequence does not match its verified grid.')
        if previous:
            early = previous['early']
            parents[family] = dict(session=previous.get('session'), rule=previous['rule'],
                                   label=previous.get('label'), outcome=early['outcome'],
                                   trades=early.get('trades'), stressed_net=early.get('stressed_net'))
        for design, reason in proposals(family, previous):
            rule = compile_rule(family, design)
            if rule['rule'] not in used:
                choices[family] = design
                rules[family] = rule
                reasons.append(reason)
                break
        else:
            raise ResearchConflict('No untried sequence pair remains on this development window.')
    return dict(choices=choices, rules=rules, reasons=reasons, parents=parents)
