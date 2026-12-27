"""Synthetic events only, with no device timestamps or observed results."""
from itertools import permutations

import pytest

from chronology import check_chronology


RUN = 'synthetic-run'
NONCES = {phase: f'{index:032x}' for index, phase in enumerate(('before', 'outage', 'local', 'after'), 1)}


def order(events):
    return [dict(event, seq=10*i) for i, event in enumerate(events, 1)]


@pytest.fixture
def events():
    def exchange(phase):
        return [dict(run=RUN, kind=kind, nonce=NONCES[phase]) for kind in ('start', 'finish')]
    return order([*exchange('before'), dict(run=RUN, kind='down_confirmed'),
                  *exchange('outage'), *exchange('local'),
                  dict(run=RUN, kind='restored_confirmed'), *exchange('after')])


def check(log):
    return check_chronology(log, active_run=RUN, expected_nonces=NONCES)


@pytest.mark.parametrize('indices', list(permutations((3, 4, 5, 6))))
def test_outage_and_local_are_independent(events, indices):
    # Either exchange may start first. They can overlap or be fully nested.
    events[3:7] = [events[i] for i in indices]
    ordered = indices.index(3) < indices.index(4) and indices.index(5) < indices.index(6)
    assert check(order(events)).status == ('consistent' if ordered else 'invalid')


@pytest.mark.parametrize('index', range(10))
def test_missing_event(events, index):
    events.pop(index)
    result = check(events)
    assert result.status == 'unverified' and 'missing' in result.reason


@pytest.mark.parametrize('index', range(10))
def test_duplicate_event_even_with_new_sequence(events, index):
    events.insert(index, events[index])
    assert check(order(events)).reason == 'duplicate event'


@pytest.mark.parametrize('i,j', [(1, 2), (2, 3), (2, 5), (4, 7), (6, 7), (7, 8), (2, 7)])
def test_transition_crossing(events, i, j):
    events[i], events[j] = events[j], events[i]
    assert check(order(events)).status == 'invalid'


@pytest.mark.parametrize('seq', [10, 9, True, 20.0, '20', None])
def test_sequence_not_increasing_or_wrong_type(events, seq):
    events[1]['seq'] = seq
    assert check(events).status == 'invalid'


@pytest.mark.parametrize('change', [dict(run='stale'), dict(nonce='wrong'),
                                    dict(phase='outage'), dict(kind='unknown')])
def test_wrong_binding(events, change):
    events[0].update(change)
    assert check(events).status == 'invalid'


def test_different_controller_plan_rejects_replay(events):
    assert check(events).status == 'consistent'
    updated = dict(NONCES, local='f' * 32)
    assert check_chronology(events, active_run=RUN, expected_nonces=updated).status == 'invalid'
    assert check_chronology(events, active_run='another-run', expected_nonces=NONCES).status == 'invalid'


@pytest.mark.parametrize('log', [None, []])
def test_no_log(log):
    assert check(log).status == 'unverified'


def test_no_independent_plan(events):
    assert check_chronology(events, active_run=None, expected_nonces=NONCES).status == 'unverified'
    assert check_chronology(events, active_run=RUN, expected_nonces={}).status == 'unverified'
    ambiguous = dict(NONCES, local=NONCES['outage'])
    assert check_chronology(events, active_run=RUN, expected_nonces=ambiguous).status == 'unverified'
