"""Exercise the Linux battery baseline with synthetic power_supply inventory."""
from unittest.mock import MagicMock

import pytest

from tests.linux import board_expectations as board
from tests.linux.power import test_baseline as baseline


def battery(name, capacity):
    return {'type': 'Battery', 'name': name, 'capacity': capacity}


def check(*supplies, model=board.MODEL):
    devices = {'model': model, 'power_supply': list(supplies)}
    baseline.test_battery_status_is_available(devices, MagicMock())


def test_peripheral_cannot_replace_board_battery():
    with pytest.raises(AssertionError, match=board.BATTERY_NAME):
        check(battery('peripheral', '87'))


@pytest.mark.parametrize('capacity', ['0', '100'])
def test_peripheral_without_capacity_does_not_break_board_check(capacity):
    check(battery('peripheral', None), battery(board.BATTERY_NAME, capacity))


@pytest.mark.parametrize('capacity', [None, '', 'bad', '-1', '101'])
def test_peripheral_cannot_mask_invalid_board_capacity(capacity):
    with pytest.raises(AssertionError, match='capacity|percentage'):
        check(battery('peripheral', '87'), battery(board.BATTERY_NAME, capacity))


@pytest.mark.parametrize('model', ['another revision', None])
def test_generic_baseline_still_validates_all_batteries(model):
    check(battery('other-gauge', '50'), model=model)
    with pytest.raises(AssertionError):
        check(battery('other-gauge', '50'), battery('second', None), model=model)
