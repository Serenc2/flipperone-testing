"""Offline verdict for one reserved Linux station and an independent routed receiver."""
from ipaddress import IPv4Address, IPv4Network
import re
from hashlib import sha256

SIZE = 256 * 1024


def assert_data_path(path):
    assert path['carrier'] == '1'
    assert path['address'] in path['addresses']
    assert len(path['routes']) == 1 and path['route_device'] == path['interface']


def assert_payload_exchange(item):
    for direction, prefix in [('up', 'upload'), ('down', 'download')]:
        block = sha256((item['nonce'] + direction).encode()).digest()
        expected = sha256(block * (SIZE // len(block))).hexdigest()
        for end in ('client', 'server'):
            peer = item[end]
            assert peer['status'] == 'passed' and peer['nonce'] == item['nonce']
            count = peer[prefix + '_bytes']
            assert type(count) is int and count == SIZE
            assert peer[prefix + '_sha256'] == expected
        if direction == 'down':
            assert item['server']['download_ack_sha256'] == expected


PHASES = ('before', 'outage', 'local', 'after')


def _host_pair(network, left, right):
    assert left != right
    for value in (left, right):
        address = IPv4Address(value)
        assert address in network and address not in (network.network_address, network.broadcast_address)


def assert_forwarding(plan, observations, reporting):
    """Check an externally pinned plan. The observations must come from the same isolated run."""
    with reporting.step('Require separate data segments, interfaces and fresh controller nonces'):
        assert plan['profile'] == 'Router' and plan['policy'] in ('routed', 'nat')
        lan, wan = IPv4Network(plan['subnet']), IPv4Network(plan['uplink_subnet'])
        assert not lan.overlaps(wan)
        station, gateway = plan['station'], plan['address']
        receiver, uplink = plan['receiver'], plan['uplink']
        _host_pair(lan, station, gateway)
        _host_pair(wan, receiver, uplink)
        for role in ('station_interface', 'receiver_interface', 'lan_interface'):
            assert isinstance(plan[role], str) and plan[role].strip()
        tokens = [plan['nonces'][phase] for phase in PHASES]
        assert all(re.fullmatch('[0-9a-f]{32}', value) for value in tokens)
        assert len(set(tokens)) == len(tokens)
        assert set(observations) == set(PHASES)

    for phase in PHASES:
        local = phase == 'local'
        target = gateway if local else receiver
        item = observations[phase]
        with reporting.step(f'Check {phase} station route, selected listener and uplink carrier'):
            nonce = plan['nonces'][phase]
            assert item['nonce'] == nonce
            carrier = '0' if phase in ('outage', 'local') else '1'
            assert item['uplink_carrier'] == carrier
            path = item['station_path']
            assert_data_path(path)
            assert path['interface'] == plan['station_interface'] and path['address'] == station
            route, = path['routes']
            assert route['dev'] == path['interface'] and route['dst'] == target
            assert route.get('type', 'unicast') == 'unicast'
            assert route.get('from', station) == station
            assert route.get('gateway') == (None if local else gateway)
            assert item['listener'] == target
            assert item['listener_interface'] == plan['lan_interface' if local else 'receiver_interface']
        if phase == 'outage':
            with reporting.step('Require an attempted transfer and no payload at the ready receiver'):
                client, server = item['client'], item['server']
                assert client['nonce'] == server['nonce'] == nonce
                assert client['attempted'] is True and client['status'] == 'failed'
                assert client['reason'] in ('timeout', 'unreachable')
                assert server['ready'] is True and server['status'] == 'no-connection'
                for field in ('upload_bytes', 'download_bytes'):
                    count = server.get(field)
                    assert type(count) is int and count == 0, f'Expected an integer zero for {field}'
            continue
        with reporting.step('Require the source address for the selected forwarding policy'):
            source = station if local or plan['policy'] == 'routed' else uplink
            assert item['peer_address'] == source
        assert_payload_exchange(item)
