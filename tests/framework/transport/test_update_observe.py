"""Wi-Fi observation deadlines with a simulated clock and no device access."""
from itertools import chain, repeat
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

from tests.e2e.user_update import session


@pytest.fixture
def polling(monkeypatch):
    def sleep(seconds):
        if seconds < 0:
            raise ValueError(f'Negative sleep: {seconds}')

    clock = SimpleNamespace(time=Mock(), sleep=Mock(side_effect=sleep))
    monkeypatch.setattr(session, 'time', clock)
    scenario = SimpleNamespace(resources=SimpleNamespace(deadline=200), _probe=Mock())
    return scenario, clock


def test_wifi_deadline_crossed_between_clock_reads(polling):
    scenario, clock = polling
    # The 60-second observation window expires between two clock reads.
    clock.time.side_effect = chain([100, 159.75], repeat(160.25))
    last = {'active_wifi': []}
    scenario._probe.return_value = last

    assert session.UserUpdateScenario.observe(scenario, expected_wifi=['saved']) is last
    scenario._probe.assert_called_once_with('observe')
    assert scenario.resources.deadline == 200


def test_wifi_returns_before_deadline(polling):
    scenario, clock = polling
    clock.time.side_effect = chain([100], repeat(101))
    connected = {'active_wifi': ['saved']}
    scenario._probe.side_effect = [{'active_wifi': []}, connected]

    assert session.UserUpdateScenario.observe(scenario, expected_wifi=['saved']) is connected
    clock.sleep.assert_called_once_with(2)
    assert scenario._probe.call_args_list == [call('observe'), call('observe')]
    assert scenario.resources.deadline == 200


def test_earlier_outer_deadline_prevents_another_probe(polling):
    scenario, clock = polling
    scenario.resources.deadline = 101
    clock.time.side_effect = [100, 101]
    scenario._probe.return_value = {'active_wifi': []}

    session.UserUpdateScenario.observe(scenario, expected_wifi=['saved'])
    clock.sleep.assert_not_called()
    scenario._probe.assert_called_once_with('observe')
    assert scenario.resources.deadline == 101
