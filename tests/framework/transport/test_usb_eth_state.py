"""Synthetic sysfs trees for USB Ethernet handoff observations."""
import json

import pytest

from tools import usb_eth_state as usb


GADGET = 'kernel/config/usb_gadget/fixture'
UDC = 'class/udc/fixture-controller'


def write(root, name, value):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value + '\n', encoding='ascii')


@pytest.fixture
def sysfs(tmp_path):
    write(tmp_path, 'class/usb_role/fixture-switch/role', 'device')
    write(tmp_path, GADGET + '/functions/ncm.usb0/ifname', 'flipusb0')
    write(tmp_path, GADGET + '/UDC', 'fixture-controller')
    write(tmp_path, UDC + '/state', 'configured')
    write(tmp_path, UDC + '/current_speed', 'high-speed')
    write(tmp_path, 'class/net/flipusb0/carrier', '1')
    return tmp_path


def test_first_return_can_lose_attachment_without_losing_gadget_binding(sysfs):
    before = usb.snapshot(sysfs)
    assert before == {'role': 'device', 'gadget_bound': True, 'udc_state': 'configured',
                      'current_speed': 'high-speed', 'carrier': '1'}
    write(sysfs, UDC + '/state', 'not attached')
    write(sysfs, UDC + '/current_speed', 'UNKNOWN')
    write(sysfs, 'class/net/flipusb0/carrier', '0')
    result = usb.compare(before, usb.snapshot(sysfs))
    assert result['changed'] == ['udc_state', 'current_speed', 'carrier']
    assert result['after'] == {'role': 'device', 'gadget_bound': True, 'udc_state': 'not attached',
                               'current_speed': 'unknown', 'carrier': '0'}


def test_empty_binding_differs_from_unavailable_observation(sysfs):
    write(sysfs, GADGET + '/UDC', '')
    state = usb.snapshot(sysfs)
    assert state['gadget_bound'] is False
    assert state['udc_state'] is state['current_speed'] is None
    (sysfs / GADGET / 'UDC').unlink()
    assert usb.snapshot(sysfs)['gadget_bound'] is None


def test_absent_sysfs_does_not_imply_failure(tmp_path):
    assert set(usb.snapshot(tmp_path).values()) == {None}


def test_multiple_switches_or_owners_do_not_guess(sysfs):
    write(sysfs, 'class/usb_role/another/role', 'host')
    write(sysfs, 'kernel/config/usb_gadget/other/functions/ncm.usb1/ifname', 'flipusb0')
    state = usb.snapshot(sysfs)
    assert state['role'] is state['gadget_bound'] is state['udc_state'] is None


def test_unrelated_gadget_and_unexpected_text_are_never_exported(sysfs):
    write(sysfs, 'kernel/config/usb_gadget/other/functions/ncm.usb1/ifname', 'other')
    write(sysfs, GADGET + '/strings/0x409/serialnumber', 'private-example')
    write(sysfs, UDC + '/state', 'private-example')
    state = usb.snapshot(sysfs)
    assert state['gadget_bound'] is True and state['udc_state'] is None
    assert 'private-example' not in json.dumps(state)
    assert 'fixture' not in json.dumps(state)


@pytest.mark.parametrize('change', [{'gadget_bound': 1}, {'unexpected': 'extra'}, {'role': 'invalid'}])
def test_reject_unrecognized_saved_fields(sysfs, change):
    state = usb.snapshot(sysfs)
    with pytest.raises(ValueError):
        usb.compare({**state, **change}, state)


def test_cli_uses_only_supplied_baseline_and_current_observation(sysfs, monkeypatch, capsys):
    saved = sysfs / 'baseline.json'
    state = usb.snapshot(sysfs)
    saved.write_text(json.dumps(state), encoding='ascii')
    monkeypatch.setattr(usb, 'snapshot', lambda: state)
    monkeypatch.setattr('sys.argv', ['usb_eth_state.py', '--before', str(saved)])
    usb.main()
    assert json.loads(capsys.readouterr().out)['changed'] == []


def test_same_speed_with_different_case_is_not_a_change(sysfs):
    state = usb.snapshot(sysfs)
    saved = {**state, 'current_speed': 'HIGH-SPEED'}
    assert usb.compare(saved, state)['changed'] == []
    assert saved['current_speed'] == 'HIGH-SPEED'


def test_duplicate_carrier_is_rejected():
    with pytest.raises(ValueError, match='Duplicate'):
        json.loads('{"carrier":"1","carrier":"0"}', object_pairs_hook=usb.unique_fields)
