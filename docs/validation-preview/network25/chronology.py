"""Optional, offline controller event-order check. No data collection."""
from typing import NamedTuple


PHASES = ('before', 'outage', 'local', 'after')
TRANSITIONS = ('down_confirmed', 'restored_confirmed')
BOUNDARIES = ('start', 'finish')


class Result(NamedTuple):
    status: str
    reason: str


def check_chronology(events, *, active_run, expected_nonces):
    """Use independent controller state. Never infer ordering from phase labels."""
    if not isinstance(active_run, str) or not active_run.strip():
        return Result('unverified', 'no trusted active run')
    if not isinstance(expected_nonces, dict) or set(expected_nonces) != set(PHASES):
        return Result('unverified', 'incomplete controller plan')
    reverse = {}
    for phase, nonce in expected_nonces.items():
        if not isinstance(nonce, str) or not nonce.strip() or nonce in reverse:
            return Result('unverified', 'missing or ambiguous controller nonce')
        reverse[nonce] = phase
    if events is None or events == []:
        return Result('unverified', 'no event log')
    if not isinstance(events, list):
        return Result('invalid', 'expected an ordered event list')

    positions = {}
    previous = None
    for event in events:
        if not isinstance(event, dict) or event.get('run') != active_run:
            return Result('invalid', 'missing or different run')
        seq = event.get('seq')
        if type(seq) is not int or (previous is not None and seq <= previous):
            return Result('invalid', 'sequence must strictly increase')
        previous = seq
        kind = event.get('kind')
        if kind in BOUNDARIES:
            nonce = event.get('nonce')
            if not isinstance(nonce, str) or nonce not in reverse:
                return Result('invalid', 'unexpected exchange nonce')
            phase = reverse[nonce]
            if event.get('phase', phase) != phase:
                return Result('invalid', 'phase contradicts controller nonce')
            key = (phase, kind)
        elif kind in TRANSITIONS and 'nonce' not in event and 'phase' not in event:
            key = kind
        else:
            return Result('invalid', 'unexpected event')
        if key in positions:
            return Result('invalid', 'duplicate event')
        positions[key] = seq

    required = [*TRANSITIONS, *((p, k) for p in PHASES for k in BOUNDARIES)]
    missing = [str(key) for key in required if key not in positions]
    if missing:
        return Result('unverified', 'missing events: ' + ', '.join(missing))

    down, restored = (positions[t] for t in TRANSITIONS)
    if down >= restored:
        return Result('invalid', 'restoration precedes outage')
    for phase in PHASES:
        start, finish = (positions[phase, k] for k in BOUNDARIES)
        if start >= finish:
            return Result('invalid', phase + ' ends before it starts')
        if phase == 'before':
            valid = finish < down
        elif phase == 'after':
            valid = restored < start
        else:
            valid = down < start and finish < restored
        if not valid:
            return Result('invalid', phase + ' outside required interval')
    return Result('consistent', 'all boundaries agree with the active plan')
