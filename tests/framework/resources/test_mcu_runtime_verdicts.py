"""MCU runtime acceptance checks over decoded CLI replies, without a device lease."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from fone_testing.platforms.mcu import boot_response, compute_response, firmware_response
from tests.framework.fakes.mcu import REPLIES, TOP_ROW
from tests.mcu import test_runtime as runtime


@pytest.fixture
def observe(reporting):
    def check(operation, reply, *, mode='linux'):
        dut = SimpleNamespace(mcu=Mock(spec=['heap', 'desktop', 'threads', 'apps']))
        read = getattr(dut.mcu, operation)
        read.return_value = reply
        begin = Mock()
        args = dict(reporting=reporting, dut=dut, checkpoint='before', begin_mcu_observations=begin)
        checks = runtime.TestMcuRuntime()
        if operation == 'threads':
            checks.test_thread_stack_headroom(**args)
        elif operation == 'apps':
            checks.test_cpu_control_apps_registered(**args)
        else:
            checks.test_mcu_runtime(operation, mcu_log_evidence=None, mcu_runtime_mode=mode, **args)
        begin.assert_called_once_with()
        read.assert_called_once_with(checkpoint='before')

    return check


@pytest.mark.parametrize('mode,allowed', [
    ('mcu-standalone', {None}),
    ('mcu', {None, 'cpu_app_start', 'cpu_app_maskrom'}),
    ('linux', {'cpu_app_start', 'cpu_app_maskrom'}),
])
@pytest.mark.parametrize('app', [None, 'cpu_app_start', 'cpu_app_maskrom', 'unrelated'])
def test_desktop_depends_on_runtime_mode(observe, mode, allowed, app):
    output = 'no app is running' if app is None else f'running app: {app}'
    reply = boot_response.desktop(output + '\n')
    with nullcontext() if app in allowed else pytest.raises(AssertionError):
        observe('desktop', reply, mode=mode)


@pytest.mark.parametrize('free,total,minimum,block,accepted', [
    (1, 1, 1, 1, True),
    (8, 16, 2, 8, True),
    (8, 16, 0, 4, False),
    (8, 16, 9, 4, False),
    (8, 7, 2, 4, False),
    (8, 16, 2, 0, False),
    (8, 16, 2, 9, False),
])
def test_heap_accounting(observe, free, total, minimum, block, accepted):
    reply = compute_response.heap(
        f'Free heap size: {free}\nTotal heap size: {total}\n'
        f'Minimum heap size: {minimum}\nMaximum heap block: {block}\n')
    with nullcontext() if accepted else pytest.raises(AssertionError):
        observe('heap', reply)


@pytest.mark.parametrize('headroom,accepted', [
    ([], False),
    ([64], True),
    ([65, 128], True),
    ([128, 63], False),
    ([64, 129], False),
])
def test_each_thread_has_at_least_64_bytes_free_within_stack(observe, headroom, accepted):
    output = f'Threads: {len(headroom)}, ISR Time: 0.10%, Uptime: 0h1m40s\n'
    for index, free in enumerate(headroom):
        output += TOP_ROW % ('app', f'worker{index}', 'Ready', 16, 0x20001000 + 128 * index,
                             128, free, 0, 0.0)
    reply = compute_response.threads(output)
    with nullcontext() if accepted else pytest.raises(AssertionError):
        observe('threads', reply)


@pytest.mark.parametrize('absent', ['cpu_app_start', 'cpu_app_maskrom'])
def test_both_control_apps_must_be_registered(observe, absent):
    apps = firmware_response.apps(REPLIES['desktop list_apps'])
    observe('apps', apps)
    with pytest.raises(AssertionError, match=absent):
        observe('apps', [app for app in apps if app != absent])
