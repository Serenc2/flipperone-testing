"""Test planned reboot observations without issuing a reboot or opening a transport."""
from contextlib import nullcontext
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from fone_testing.platforms.linux.client import Linux
from tests.fixtures.workloads import PlannedReboot
from tests.linux.boot import actions
from tests.linux.boot.assertions import completed_reboot


@pytest.fixture
def probe(tmp_path, monkeypatch):
    clock = SimpleNamespace(now=0)

    def advance(seconds):
        clock.now += seconds

    monkeypatch.setattr(actions, 'time', SimpleNamespace(time=lambda: clock.now, sleep=advance))
    reporting = SimpleNamespace(step=lambda title: nullcontext())
    resources = SimpleNamespace(reporting=reporting, output=tmp_path, deadline=15, shell=Mock())
    linux = Linux(resources)
    linux.request_reboot = Mock()

    def observe(*ids):
        resources.shell.run.side_effect = [
            SimpleNamespace(stdout=json.dumps(dict(BUILD_ID='test', kernel='test', profile='Desktop',
                                                   arch='aarch64', boot_id=value)).encode())
            for value in ids
        ]

    return SimpleNamespace(linux=linux, reporting=reporting, observe=observe, clock=clock)


@pytest.mark.parametrize('invalid', [None, '', '  ', 123])
def test_invalid_boot_id_prevents_reboot(probe, invalid):
    probe.observe('new')
    with pytest.raises(AssertionError, match='before reboot'):
        actions.reboot_linux(probe.linux, invalid, probe.reporting)
    probe.linux.request_reboot.assert_not_called()
    probe.linux.resources.shell.run.assert_not_called()


@pytest.mark.parametrize('transient', ['', '  ', None, 123, 'old'])
def test_wait_for_the_first_valid_changed_id(probe, transient):
    probe.observe(transient, 'new')
    after = actions.reboot_linux(probe.linux, 'old', probe.reporting)
    assert after.boot_id == 'new'
    assert probe.linux.resources.shell.run.call_count == 2
    probe.linux.request_reboot.assert_called_once_with()


@pytest.mark.parametrize('observed', ['', 'old'])
def test_invalid_or_unchanged_id_exhausts_existing_budget(probe, observed):
    probe.observe(observed, observed, observed)
    with pytest.raises(AssertionError, match='reboot budget'):
        actions.reboot_linux(probe.linux, 'old', probe.reporting, timeout=10)
    assert probe.clock.now == 10
    probe.linux.request_reboot.assert_called_once_with()


@pytest.mark.parametrize('before,after', [('', 'new'), ('old', ' '), ('old', None), ('old', 'old')])
def test_downstream_checks_reject_incomplete_reboot_records(probe, before, after):
    record = PlannedReboot(before=SimpleNamespace(boot_id=before), after=SimpleNamespace(boot_id=after))
    with pytest.raises(AssertionError, match='boot ID'):
        completed_reboot(record, probe.reporting)


@pytest.mark.parametrize('timeout,resource_deadline,polls', [(5, 15, 0), (15, 7, 1)])
def test_no_poll_at_or_after_deadline(probe, timeout, resource_deadline, polls):
    probe.linux.resources.deadline = resource_deadline
    probe.linux.identity = Mock(return_value=SimpleNamespace(boot_id='old'))
    with pytest.raises(AssertionError, match='reboot budget'):
        actions.reboot_linux(probe.linux, 'old', probe.reporting, timeout=timeout)
    assert probe.clock.now == min(timeout, resource_deadline)
    assert probe.linux.identity.call_count == polls
