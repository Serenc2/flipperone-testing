"""Synthetic observations only. No device, network socket or router is touched."""
from contextlib import nullcontext
import hashlib
from types import SimpleNamespace

import pytest

from forwarding import PHASES, SIZE, assert_forwarding


@pytest.fixture
def reporting():
    return SimpleNamespace(step=lambda title: nullcontext())


def payload(token, direction):
    return hashlib.sha256((token + direction).encode()).digest() * 8192


@pytest.fixture
def plan():
    return dict(profile='Router', policy='routed', subnet='192.0.2.0/24', station='192.0.2.10',
                address='192.0.2.1', uplink_subnet='198.51.100.0/24', uplink='198.51.100.1',
                receiver='198.51.100.20', station_interface='wlan0', receiver_interface='eth0',
                lan_interface='br-lan', nonces={phase: f'{i:032x}' for i, phase in enumerate(PHASES, 1)})


def sample(plan, phase):
    token = plan['nonces'][phase]
    local = phase == 'local'
    destination = plan['address' if local else 'receiver']
    route = dict(dev='wlan0', dst=destination)
    if not local:
        route['gateway'] = plan['address']
    path = dict(interface='wlan0', address=plan['station'], addresses=[plan['station']],
                routes=[route], route_device='wlan0', carrier='1')
    record = dict(nonce=token, station_path=path, listener=destination,
                  listener_interface='br-lan' if local else 'eth0',
                  uplink_carrier='0' if phase in ('local', 'outage') else '1')
    if phase == 'outage':
        record['client'] = dict(nonce=token, status='failed', attempted=True, reason='timeout')
        record['server'] = dict(nonce=token, status='no-connection', ready=True, upload_bytes=0, download_bytes=0)
    else:
        values = dict(nonce=token, status='passed', upload_bytes=SIZE, download_bytes=SIZE,
                      upload_sha256=hashlib.sha256(payload(token, 'up')).hexdigest(),
                      download_sha256=hashlib.sha256(payload(token, 'down')).hexdigest())
        record['client'] = values.copy()
        record['server'] = dict(values, download_ack_sha256=values['download_sha256'])
        record['peer_address'] = plan['station' if local or plan['policy'] == 'routed' else 'uplink']
    return record


@pytest.fixture
def run(plan):
    return {phase: sample(plan, phase) for phase in PHASES}


@pytest.mark.parametrize('policy', ['routed', 'nat'])
def test_independent_receiver_and_local_control(plan, policy, reporting):
    plan['policy'] = policy
    assert_forwarding(plan, {phase: sample(plan, phase) for phase in PHASES}, reporting)


@pytest.mark.parametrize('missing', PHASES)
def test_all_phases_required(plan, run, reporting, missing):
    del run[missing]
    with pytest.raises(AssertionError):
        assert_forwarding(plan, run, reporting)


@pytest.mark.parametrize('path,value', [
    ('before.listener', '192.0.2.1'),
    ('before.listener_interface', 'management0'),
    ('before.peer_address', '198.51.100.1'),
    ('after.station_path.routes', [dict(dst='198.51.100.20', dev='wlan0')]),
    ('after.station_path.routes', [dict(dst='198.51.100.20', dev='wlan0', gateway='192.0.2.2')]),
    ('after.station_path.routes', [dict(dst='192.0.2.1', dev='wlan0', gateway='192.0.2.1')]),
    ('after.station_path.routes', [dict(dst='198.51.100.20', dev='management0', gateway='192.0.2.1')]),
    ('after.station_path.routes', [{'dst': '198.51.100.20', 'dev': 'wlan0', 'gateway': '192.0.2.1',
                                    'from': '192.0.2.99'}]),
    ('after.station_path.routes', [dict(dst='198.51.100.20', dev='wlan0', gateway='192.0.2.1',
                                        type='unreachable')]),
    ('local.station_path.routes', [dict(dst='192.0.2.1', dev='wlan0', gateway='192.0.2.9')]),
    ('after.server.download_ack_sha256', 'mismatched'),
    ('after.client.nonce', '1' * 32),
    ('outage.client.attempted', False),
    ('outage.client.reason', 'invalid-config'),
    ('outage.server.ready', False),
    ('outage.server.upload_bytes', 1),
    ('outage.server.status', 'passed'),
    ('outage.server.nonce', 'f' * 32),
    ('outage.uplink_carrier', '1'),
    ('local.uplink_carrier', '1'),
    ('local.server.status', 'failed'),
    ('local.client.upload_bytes', SIZE - 1),
    ('after.uplink_carrier', '0'),
])
def test_invalid_evidence(plan, run, reporting, path, value):
    *parents, field = path.split('.')
    row = run
    for parent in parents:
        row = row[parent]
    row[field] = value
    with pytest.raises(AssertionError):
        assert_forwarding(plan, run, reporting)


def test_previous_success_cannot_prove_restoration(plan, run, reporting):
    run['after'] = run['before']
    with pytest.raises(AssertionError):
        assert_forwarding(plan, run, reporting)


def test_nonce_reuse_rejected_even_when_digests_match(plan, reporting):
    plan['nonces']['after'] = plan['nonces']['before']
    with pytest.raises(AssertionError):
        assert_forwarding(plan, {phase: sample(plan, phase) for phase in PHASES}, reporting)


@pytest.mark.parametrize('change', [
    {'profile': 'Desktop'}, {'policy': 'unspecified'},
    {'receiver': '198.51.100.1'}, {'station': '192.0.2.1'},
    {'uplink_subnet': '192.0.2.0/24', 'uplink': '192.0.2.4', 'receiver': '192.0.2.5'},
])
def test_unusable_plan(plan, reporting, change):
    plan.update(change)
    with pytest.raises(AssertionError):
        assert_forwarding(plan, {phase: sample(plan, phase) for phase in PHASES}, reporting)


@pytest.mark.parametrize('direction', ['upload_bytes', 'download_bytes'])
@pytest.mark.parametrize('invalid', [False, 0.0, '0', None])
def test_outage_requires_explicit_integer_byte_counters(plan, run, reporting, direction, invalid):
    run['outage']['server'][direction] = invalid
    with pytest.raises(AssertionError):
        assert_forwarding(plan, run, reporting)


@pytest.mark.parametrize('field,wrong', [
    ('download_bytes', 262144.0), ('upload_bytes', 0),
    ('upload_sha256', 'incorrect'), ('download_sha256', 'incorrect'),
])
@pytest.mark.parametrize('side', ['server', 'client'])
def test_success_needs_complete_data_from_each_end(plan, run, reporting, field, wrong, side):
    run['after'][side][field] = wrong
    with pytest.raises(AssertionError):
        assert_forwarding(plan, run, reporting)
