"""Synthetic sysfs trees for the two-attempt USB Ethernet recheck."""
import json

import pytest

from tools import usb_eth_retest as retest
from tools import usb_eth_state as usb


GADGET = 'kernel/config/usb_gadget/fixture'
UDC = 'class/udc/fixture-controller'


def write(root, name, value):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value + '\n', encoding='ascii')


@pytest.fixture
def sysfs(tmp_path):
    root = tmp_path / 'sys'
    write(root, 'class/usb_role/fixture-switch/role', 'device')
    write(root, GADGET + '/functions/ncm.usb0/ifname', 'flipusb0')
    write(root, GADGET + '/UDC', 'fixture-controller')
    write(root, UDC + '/state', 'configured')
    write(root, UDC + '/current_speed', 'high-speed')
    write(root, 'class/net/flipusb0/carrier', '1')
    return root


def scripted(answers):
    answers = iter(answers)

    def input_fn(prompt):
        return next(answers)

    return input_fn


def baseline_file(tmp_path, root):
    path = tmp_path / 'before.json'
    path.write_text(json.dumps(usb.snapshot(root)), encoding='ascii')
    return path


def test_missing_readings_are_marked_incomplete():
    before = {'role': 'device', 'gadget_bound': True, 'udc_state': 'configured',
              'current_speed': 'high-speed', 'carrier': '1'}
    after = {**before, 'carrier': None}
    result = usb.compare(before, after)
    assert result['status'] == 'incomplete'
    assert result['missing'] == ['carrier']
    summary = retest.summarize(retest.build_result('first-return', before, after, 5, None, '2026-12-29T00:00:00Z'))
    assert 'device link: incomplete' in summary
    assert 'missing values: carrier' in summary
    assert 'carrier=missing' in summary
    assert 'do not count this attempt as recovery' in summary
    assert 'elapsed seconds: 5' in summary
    assert 'host connected: not recorded' in summary


def test_observed_failure_state_is_link_down_not_incomplete(sysfs):
    before = usb.snapshot(sysfs)
    write(sysfs, UDC + '/state', 'not attached')
    write(sysfs, UDC + '/current_speed', 'UNKNOWN')
    write(sysfs, 'class/net/flipusb0/carrier', '0')
    result = usb.compare(before, usb.snapshot(sysfs))
    assert result['status'] == 'link-down'
    assert result['missing'] == []
    assert result['changed'] == ['udc_state', 'current_speed', 'carrier']
    summary = retest.summarize(retest.build_result('first-return', before, result['after'], 10, False, '2026-12-29T00:00:00Z'))
    assert 'device link: link-down' in summary
    assert 'host connected: no' in summary
    assert 'missing values: none' in summary


def test_runner_writes_both_attempts_against_same_baseline(sysfs, tmp_path, monkeypatch):
    out = tmp_path / 'out'
    out.mkdir()
    baseline = baseline_file(tmp_path, sysfs)
    baseline_state = json.loads(baseline.read_text(encoding='ascii'))
    phases = iter(['first-return', 'reconnect'])
    original = usb.snapshot

    def snapshot(_root=None):
        if next(phases) == 'first-return':
            write(sysfs, UDC + '/state', 'not attached')
            write(sysfs, UDC + '/current_speed', 'UNKNOWN')
            write(sysfs, 'class/net/flipusb0/carrier', '0')
        else:
            write(sysfs, UDC + '/state', 'configured')
            write(sysfs, UDC + '/current_speed', 'high-speed')
            write(sysfs, 'class/net/flipusb0/carrier', '1')
        return original(sysfs)

    monkeypatch.setattr(usb, 'snapshot', snapshot)
    stamps = iter(['2026-12-29T10:00:00Z', '2026-12-29T10:01:00Z'])
    results = retest.run(
        baseline,
        out,
        input_fn=scripted(['', '', '12', 'no', '', '8', 'yes']),
        now=stamps.__next__,
    )

    assert [result['attempt'] for result in results] == ['first-return', 'reconnect']
    first = json.loads((out / 'first-return.json').read_text(encoding='utf-8'))
    reconnect = json.loads((out / 'reconnect.json').read_text(encoding='utf-8'))
    assert first['comparison']['before'] == baseline_state == reconnect['comparison']['before']
    assert first['comparison']['after']['udc_state'] == 'not attached'
    assert first['comparison']['status'] == 'link-down'
    assert first['elapsed_seconds'] == 12 and first['host_connected'] is False
    assert first['captured_at'] == '2026-12-29T10:00:00Z'
    assert reconnect['comparison']['status'] == 'link-up'
    assert reconnect['elapsed_seconds'] == 8 and reconnect['host_connected'] is True
    assert reconnect['captured_at'] == '2026-12-29T10:01:00Z'


def test_runner_marks_empty_metadata_and_missing_baseline(sysfs, tmp_path):
    out = tmp_path / 'out'
    out.mkdir()
    baseline_state = usb.snapshot(sysfs)
    baseline_state['carrier'] = None
    baseline = tmp_path / 'before.json'
    baseline.write_text(json.dumps(baseline_state), encoding='ascii')
    results = retest.run(
        baseline,
        out,
        input_fn=scripted(['', '', '', '', '', '', '']),
        snapshot_root=sysfs,
        now=lambda: '2026-12-29T10:00:00Z',
    )
    for result in results:
        assert result['elapsed_seconds'] is None
        assert result['host_connected'] is None
        assert result['comparison']['status'] == 'incomplete'
        assert result['comparison']['missing'] == ['carrier']


def test_runner_reprompts_on_invalid_metadata(sysfs, tmp_path):
    out = tmp_path / 'out'
    out.mkdir()
    baseline = baseline_file(tmp_path, sysfs)
    answers = ['', '', 'soon', '-1', '12', 'maybe', 'no', '', '', 'yes']
    results = retest.run(baseline, out, input_fn=scripted(answers), snapshot_root=sysfs,
                         now=lambda: '2026-12-29T10:00:00Z')
    assert results[0]['elapsed_seconds'] == 12
    assert results[0]['host_connected'] is False
    assert results[1]['elapsed_seconds'] is None
    assert results[1]['host_connected'] is True


def test_runner_rejects_invalid_baseline(tmp_path):
    baseline = tmp_path / 'before.json'
    baseline.write_text('{"role": "device"}', encoding='ascii')
    with pytest.raises(ValueError, match='standalone USB Ethernet snapshot'):
        retest.run(baseline, tmp_path, input_fn=scripted([]))


def host_sysfs(tmp_path, carrier='1', interface='usb0'):
    root = tmp_path / 'host-sys'
    write(root, 'class/net/' + interface + '/carrier', carrier)
    return root


def test_runner_records_host_evidence_separately_from_device_fields(sysfs, tmp_path):
    out = tmp_path / 'out'
    out.mkdir()
    baseline = baseline_file(tmp_path, sysfs)
    host_root = host_sysfs(tmp_path, carrier='1')
    pings = []

    def ping_fn(target):
        pings.append(target)
        return True

    stamps = iter(['2026-12-29T10:00:00Z', '2026-12-29T10:01:00Z'])
    results = retest.run(
        baseline,
        out,
        input_fn=scripted(['', '', '12', 'no', '', '8', 'yes']),
        snapshot_root=sysfs,
        host_interface='usb0',
        host_root=host_root,
        ping_target='192.0.2.1',
        ping_fn=ping_fn,
        now=stamps.__next__,
    )
    first = json.loads((out / 'first-return.json').read_text(encoding='utf-8'))
    reconnect = json.loads((out / 'reconnect.json').read_text(encoding='utf-8'))
    expected = {'interface': 'usb0', 'carrier': '1', 'ping_target': '192.0.2.1', 'ping': True}
    assert first['host'] == {**expected, 'captured_at': '2026-12-29T10:00:00Z'}
    assert reconnect['host'] == {**expected, 'captured_at': '2026-12-29T10:01:00Z'}
    assert pings == ['192.0.2.1', '192.0.2.1']
    assert 'host' not in first['comparison']
    assert set(first['comparison']) == {'before', 'after', 'changed', 'missing', 'status'}
    summary = retest.summarize(results[0])
    assert 'host interface: usb0' in summary
    assert 'host carrier: 1' in summary
    assert 'host ping: yes to 192.0.2.1' in summary
    assert 'host evidence missing' not in summary


def test_runner_marks_missing_host_evidence_and_warns(sysfs, tmp_path):
    out = tmp_path / 'out'
    out.mkdir()
    baseline = baseline_file(tmp_path, sysfs)
    results = retest.run(
        baseline,
        out,
        input_fn=scripted(['', '', '12', 'yes', '', '8', 'yes']),
        snapshot_root=sysfs,
        now=lambda: '2026-12-29T10:00:00Z',
    )
    for result in results:
        assert result['comparison']['status'] == 'link-up'
        assert result['host'] == {'interface': None, 'carrier': None, 'ping_target': None,
                                  'ping': None, 'captured_at': '2026-12-29T10:00:00Z'}
        summary = retest.summarize(result)
        assert 'host interface: missing' in summary
        assert 'host carrier: missing' in summary
        assert 'host ping: missing' in summary
        assert 'warning: host evidence missing: interface, carrier, ping_target, ping' in summary
        assert 'do not count this attempt as recovery' in summary


def test_unreadable_host_carrier_and_failed_ping_stay_separate(sysfs, tmp_path):
    out = tmp_path / 'out'
    out.mkdir()
    baseline = baseline_file(tmp_path, sysfs)
    host_root = host_sysfs(tmp_path, carrier='unknown')
    results = retest.run(
        baseline,
        out,
        input_fn=scripted(['', '', '4', 'no', '', '6', 'no']),
        snapshot_root=sysfs,
        host_interface='usb0',
        host_root=host_root,
        ping_target='192.0.2.1',
        ping_fn=lambda target: None,
        now=lambda: '2026-12-29T10:00:00Z',
    )
    host = results[0]['host']
    assert host['interface'] == 'usb0'
    assert host['carrier'] is None and host['ping'] is None
    summary = retest.summarize(results[0])
    assert 'host carrier: missing' in summary
    assert 'host ping: missing' in summary
    assert 'warning: host evidence missing: carrier, ping; do not count this attempt as recovery' in summary


def test_failed_ping_is_recorded_evidence_not_missing(sysfs, tmp_path):
    out = tmp_path / 'out'
    out.mkdir()
    baseline = baseline_file(tmp_path, sysfs)
    host_root = host_sysfs(tmp_path, carrier='0')
    results = retest.run(
        baseline,
        out,
        input_fn=scripted(['', '', '4', 'no', '', '6', 'no']),
        snapshot_root=sysfs,
        host_interface='usb0',
        host_root=host_root,
        ping_target='192.0.2.1',
        ping_fn=lambda target: False,
        now=lambda: '2026-12-29T10:00:00Z',
    )
    host = results[0]['host']
    assert host['carrier'] == '0' and host['ping'] is False
    summary = retest.summarize(results[0])
    assert 'host carrier: 0' in summary
    assert 'host ping: no to 192.0.2.1' in summary
    assert 'host evidence missing' not in summary


def test_invalid_host_interface_is_not_read(tmp_path):
    root = host_sysfs(tmp_path, carrier='1')
    assert retest.read_host_carrier(root, '../host-sys/class/net/usb0') is None
    assert retest.read_host_carrier(root, '') is None
    assert retest.read_host_carrier(root, None) is None
    assert retest.read_host_carrier(root, 'usb0') == '1'


def test_parse_metadata_rejects_invalid_values():
    assert retest.parse_elapsed('') is None
    assert retest.parse_elapsed('0') == 0
    assert retest.parse_elapsed('15') == 15
    with pytest.raises(ValueError):
        retest.parse_elapsed('soon')
    with pytest.raises(ValueError):
        retest.parse_elapsed('-1')
    assert retest.parse_host('') is None
    assert retest.parse_host('yes') is True
    assert retest.parse_host('no') is False
    with pytest.raises(ValueError):
        retest.parse_host('maybe')
